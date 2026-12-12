"""Use disposable commits and synthetic, nonfunctional data. No API calls."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from check import classify
from install_tools import TOOLS, unpack
from scan import Finding, scan, tool


CHECK = Path(__file__).with_name("check.py").resolve()
FLOW = """name: Example
on: [pull_request]
permissions: {permissions}
jobs:
  test:
    runs-on: ubuntu-24.04
    steps:
      - run: echo ok
"""


class PolicyTests(unittest.TestCase):
    def test_archive_tampering_stops_before_unpack(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            unpack(b"unexpected response", "0" * 64, "scanner")

    def test_scanner_failures_are_not_empty_results(self):
        for code, data in [(1, b"[]"), (42, b"[]"), (0, b"bad input"), (0, b"{}")]:
            with patch("scan.subprocess.run", return_value=subprocess.CompletedProcess([], code, data)):
                with self.assertRaises((RuntimeError, ValueError)):
                    tool(["scanner"], ".", codes=(0, 42))

    def test_compare_multiplicity_not_line_numbers(self):
        old = Finding(0, "rule", True, "same", 1)
        moved = Finding(0, "rule", True, "same", 10)
        other = Finding(1, "rule", False, "other", 11)
        self.assertEqual([kind for kind, _ in classify([old], [moved, moved, other])],
                         ["existing", "blocked", "review"])

    def test_real_scanners_and_inert_source(self):
        rows = scan({
            0: (".github/workflows/test.yaml", FLOW.format(permissions="write-all")),
            1: (".github/workflows/job.yml", FLOW.format(permissions="{}").replace(
                "    steps:", "    permissions: write-all\n    steps:")),
            2: ("scripts/release.ps1", "throw 'must never run'\niwr $uri -SkipCertificateCheck"),
            3: ("game/save.gd", 'FileAccess.open("user://a", FileAccess.READ).get_var(true)'),
            4: ("game/review.gd", "stream.get_var(true)"),
            5: ("game/safe.gd", "stream.get_var(false)"),
            6: ("scripts/ok.ps1", "Invoke-WebRequest $uri -SkipCertificateCheck:$false"),
            7: (".github/workflows/ok.yml", FLOW.format(permissions="{}")),
        })
        self.assertCountEqual([(row.file, row.rule) for row in rows if row.block], [
            (0, "excessive-permissions"), (1, "excessive-permissions"),
            (2, "ps-skip-certificate"), (3, "gd-object-deserialization"),
        ])
        self.assertIn((4, False), [(row.file, row.block) for row in rows])

    def test_permission_scope_and_multiline_expression(self):
        job_grant = FLOW.format(permissions="{}").replace(
            "    steps:", "    permissions: write-all\n    steps:")
        root_grant = FLOW.format(permissions="write-all")
        run = 'run: |\n          echo "${{ github.event.pull_request.title }}"'
        old = job_grant.replace("run: echo ok", run)
        new = root_grant.replace("run: echo ok", run + "\n          echo done")
        before = scan({0: (".github/workflows/check.yml", old)})
        after = scan({0: (".github/workflows/check.yml", new)})
        results = [(label, item.rule) for label, item in classify(before, after)]
        self.assertIn(("blocked", "excessive-permissions"), results)
        self.assertIn(("existing", "template-injection"), results)


class RevisionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")

    def git(self, *args):
        return subprocess.check_output([
            "git", "-c", "user.name=CI", "-c", "user.email=ci@example.invalid",
            "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", "-c", "core.fsmonitor=false", *args,
        ], cwd=self.repo).decode().strip()

    def commit(self, **files):
        for name, body in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(body.encode() if isinstance(body, str) else body)
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def check(self, base, expected, *, ci=True):
        env = dict(os.environ, GGB_SECURITY_TOOLS=str(TOOLS), GITHUB_ACTIONS="true" if ci else "")
        result = subprocess.run([sys.executable, str(CHECK), base, "--details"],
                                cwd=self.repo, capture_output=True, text=True, env=env, timeout=60)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, expected)
        for sentinel in ("private-marker", "discord.com/api/", "ghp_", "Traceback"):
            self.assertNotIn(sentinel, output)
        if ci:
            self.assertNotIn("token.txt", output)
        return output

    def test_renamed_file_existing_replacement_and_local_detail(self):
        token = "ghp_" + "aB3dF9hL" * 4 + "J7uM"
        body = f"private-marker = {token}\n" + "unchanged content\n" * 8
        base = self.commit(**{"token.txt": body})
        (self.repo / "token.txt").rename(self.repo / "new token.txt")
        self.commit(**{"new token.txt": "\n\n" + body})
        self.assertIn("existing=1 review=0 blocked=0", self.check(base, 0))
        self.commit(**{"new token.txt": body.replace("J7uM", "Z4qT")})
        self.assertIn("blocked=1", self.check(base, 1))
        self.assertIn('github-pat "new token.txt":1', self.check(base, 1, ci=False))

    def test_ignores_and_config_from_the_target_have_no_effect(self):
        base = self.commit(**{"readme.md": "ok"})
        webhook = "https://discord.com/api/webhooks/" + "1" * 18 + "/" + "Ab_9zX" * 11
        self.commit(**{
            "token.txt": f"private-marker = {webhook} # gitleaks:allow",
            ".gitleaks.toml": "invalid [",
            ".gitleaksignore": "*",
            "image.bin": b"\x00binary",
            "texture.png": "version https://git-lfs.github.com/spec/v1\noid sha256:demo\n",
        })
        output = self.check(base, 1)
        self.assertIn("skipped=2", output)
        self.assertIn("blocked=1", output)

    def test_review_passes_but_missing_history_and_tool_errors_do_not(self):
        base = self.commit(**{"notes.md": "ok"})
        self.commit(**{"game/review.gd": "stream.get_var(true)"})
        self.assertIn("review=1 blocked=0", self.check(base, 0))
        self.assertIn("incomplete", self.check("private-marker", 2))
        bad = self.commit(**{".github/workflows/bad.yml": "private-marker: [\n",
                             ".github/workflows/good.yml": FLOW.format(permissions="{}")})
        self.assertIn("incomplete", self.check(base, 2))
        self.commit(**{".github/workflows/bad.yml": FLOW.format(permissions="{}")})
        self.assertIn("unreadable_base=1", self.check(bad, 0))
