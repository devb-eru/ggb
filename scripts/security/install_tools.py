"""Install just the pinned scanner executables. No package managers or tokens."""

import hashlib
import io
import os
import platform
import tarfile
import urllib.request
import zipfile
from pathlib import Path


TOOLS = Path(os.environ.get("GGB_SECURITY_TOOLS", "outputs/security-tools")).resolve()
RELEASES = {
    "Linux": (
        ("gitleaks/gitleaks", "v8.30.1", "gitleaks_8.30.1_linux_x64.tar.gz",
         "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"),
        ("zizmorcore/zizmor", "v1.33.1", "zizmor-x86_64-unknown-linux-gnu.tar.gz",
         "3e6a301c7a820a2501915f5a9de8c0486da82bdec7965f068477538a98743d43"),
    ),
    "Windows": (
        ("gitleaks/gitleaks", "v8.30.1", "gitleaks_8.30.1_windows_x64.zip",
         "d29144deff3a68aa93ced33dddf84b7fdc26070add4aa0f4513094c8332afc4e"),
        ("zizmorcore/zizmor", "v1.33.1", "zizmor-x86_64-pc-windows-msvc.zip",
         "f02ebeedf651da468b4de19d31f0609050af74e11be41dc46d82e355cf44f68b"),
    ),
}


def executable(name):
    return TOOLS / (name + (".exe" if os.name == "nt" else ""))


def unpack(data, digest, name):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch for {name}")
    # Never let the archive choose where to write.
    if name.endswith(".exe"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            return archive.read(name)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        member = next(m for m in archive if m.isfile() and Path(m.name).name == name)
        return archive.extractfile(member).read()


if __name__ == "__main__":
    if platform.machine().lower() not in ("x86_64", "amd64") or platform.system() not in RELEASES:
        raise SystemExit("Use Linux x64 or Windows x64.")
    TOOLS.mkdir(parents=True, exist_ok=True)
    for repo, version, asset, checksum in RELEASES[platform.system()]:
        target = executable(repo.split("/")[1])
        url = f"https://github.com/{repo}/releases/download/{version}/{asset}"
        with urllib.request.urlopen(url, timeout=60) as response:
            binary = unpack(response.read(), checksum, target.name)
        target.write_bytes(binary)
        target.chmod(0o755)
        print(f"Verified {repo} {version}")
