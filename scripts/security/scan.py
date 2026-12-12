"""Analyze Git blobs as data. Keep raw tool reports out of Actions output."""

import hashlib
import json
import os
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import gdscript
from install_tools import executable


HERE = Path(__file__).resolve().parent
BLOCKING_SECRETS = {
    "ggb-discord-webhook", "discord-api-token", "discord-client-secret",
    "github-pat", "github-fine-grained-pat", "github-oauth", "github-app-token",
    "github-refresh-token", "openai-api-key", "private-key",
}


@dataclass(frozen=True)
class Finding:
    # Git renames use a common file ID. A line move must not create a new issue.
    file: int
    rule: str
    block: bool
    key: str = field(repr=False)
    line: int = field(compare=False)


def tool(command, cwd, payload=None, codes=(0,)):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GITLEAKS_", "ZIZMOR_")) and k not in ("GH_TOKEN", "GITHUB_TOKEN")}
    result = subprocess.run(command, cwd=cwd, capture_output=True, input=payload,
                            env=env, timeout=120)
    if result.returncode not in codes:
        raise RuntimeError("Scanner failed")
    if result.returncode == 3:  # zizmor: no auditable inputs
        return None
    records = json.loads(result.stdout)
    if not isinstance(records, list) or (result.returncode == 42 and not records):
        raise ValueError("Invalid scanner report")
    return records


def secret_findings(root):
    # Hash inside Gitleaks. Its private pipe contains neither secrets nor excerpts.
    # Byte offsets change across lines and --redact would hash a constant instead.
    records = tool([
        executable("gitleaks"), "dir", "--config", HERE / "gitleaks.toml",
        "--no-banner", "--log-level=error", "--ignore-gitleaks-allow", "--exit-code=42",
        "--report-format=template", "--report-template", HERE / "gitleaks.tmpl",
        "--report-path=-", ".",
    ], root, codes=(0, 42))
    for row in records:
        file = int(Path(row["file"]).stem)
        rule = row["rule"]
        yield Finding(file, rule, rule in BLOCKING_SECRETS, row["key"], row["line"])


def workflow_findings(root, path, unavailable):
    # One input at a time: a valid workflow must not mask a malformed sibling.
    records = tool([
        executable("zizmor"), "--offline", "--no-config", "--no-ignores",
        "--persona=pedantic", "--no-exit-codes", "--format=json-v1", path.relative_to(root),
    ], root, codes=(0, 3) if unavailable is not None else (0,))
    file = int(path.stem)
    if records is None:  # An invalid *old* workflow must not prevent its repair.
        unavailable.append(file)
        return
    for row in records:
        rule, verdict = row["ident"], row["determinations"]
        # The existing documentation check owns Action pinning. Skip style advice.
        if rule == "unpinned-uses" or (
            verdict["persona"] == "Pedantic" and rule != "excessive-permissions"
        ):
            continue
        location = next(loc for loc in row["locations"] if loc["symbolic"]["kind"] == "Primary")
        symbol, concrete = location["symbolic"], location["concrete"]
        line = concrete["location"]["start_point"]["row"] + 1
        write_all = rule == "excessive-permissions" and symbol["annotation"] == "uses write-all permissions"
        block = write_all or (rule == "template-injection"
                              and verdict["confidence"] == verdict["severity"] == "High")
        # Keep the owning job, ignore reordered steps and unrelated run-block edits.
        route = [part["Key"] for part in symbol["route"]["route"] if "Key" in part]
        kind = symbol["feature_kind"]
        feature = "write-all" if write_all else concrete["feature"].strip()
        if isinstance(kind, dict) and "Subfeature" in kind:
            feature = kind["Subfeature"]["fragment"]
        key = hashlib.sha256(json.dumps([route, feature], sort_keys=True).encode()).hexdigest()
        yield Finding(file, rule, block, key, line)


def scan(files, *, unavailable_base=None):
    """files maps stable integer IDs to (repository path, UTF-8 text)."""
    if not files:
        return []
    findings, powershell = [], []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        workflows = root / ".github" / "workflows"
        for index, (name, text) in files.items():
            # Synthetic names prevent traversal, symlinks, local ignore files and
            # scanner configuration from the source revision changing the policy.
            path = PurePosixPath(name)
            target = root / f"{index}.txt"
            if path.parent.as_posix() == ".github/workflows" and path.suffix in (".yml", ".yaml"):
                workflows.mkdir(parents=True, exist_ok=True)
                target = workflows / f"{index}.yml"
            if name.startswith(("game/", "scripts/")):
                if path.suffix.lower() == ".gd":
                    for rule, line, block, key in gdscript.findings(text):
                        findings.append(Finding(index, rule, block, key, line))
                if path.suffix.lower() in (".ps1", ".psm1", ".psd1"):
                    powershell.append({"id": index, "text": text})
            target.write_bytes(text.encode("utf-8"))

        findings.extend(secret_findings(root))
        for path in workflows.glob("*.yml"):
            findings.extend(workflow_findings(root, path, unavailable_base))
        if powershell:
            rows = tool(["pwsh", "-NoProfile", "-NonInteractive", "-File",
                         HERE / "check_powershell.ps1"], root, json.dumps(powershell).encode())
            for row in rows:
                findings.append(Finding(row["id"], row["rule"], row["block"], row["key"], row["line"]))
    return findings
