"""Compare committed changes only. 0 = pass, 1 = new violation, 2 = incomplete."""

import argparse
import json
import os
import subprocess
import sys
from collections import Counter

from scan import scan


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, check=True, timeout=60).stdout


def commit(ref):
    return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip().decode("ascii")


def changed_files(base, head):
    """Use raw object IDs, never a checkout, path filters or executable Git drivers."""
    delta = git("diff", "--raw", "-z", "--no-abbrev", "--no-ext-diff", "--no-textconv",
                "--find-renames", "--diff-filter=AMRT", commit(base), commit(head), "--")
    fields = iter(delta.rstrip(b"\0").split(b"\0")) if delta else iter(())
    before, after, skipped = {}, {}, []
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as reader:
        for index, header in enumerate(fields):
            old_mode, new_mode, old_oid, new_oid, status = header[1:].split()
            old_name = next(fields).decode("utf-8", "surrogateescape")
            new_name = next(fields).decode("utf-8", "surrogateescape") if status.startswith(b"R") else old_name
            for side, mode, oid, name in (
                (before, old_mode, old_oid, old_name),
                (after, new_mode, new_oid, new_name),
            ):
                if not mode.startswith(b"100"):  # absent, symlink or submodule
                    if side is after:
                        skipped.append(name)
                    continue
                reader.stdin.write(oid + b"\n")
                reader.stdin.flush()
                actual, kind, size = reader.stdout.readline().split()
                if actual != oid or kind != b"blob":
                    raise ValueError("Missing Git blob")
                data = reader.stdout.read(int(size))
                if reader.stdout.read(1) != b"\n":
                    raise ValueError("Truncated Git blob")
                if data.startswith((b"\xff\xfe", b"\xfe\xff")):
                    text = data.decode("utf-16", "replace")
                elif b"\0" in data or data.startswith(b"version https://git-lfs.github.com/spec/v1\n"):
                    if side is after:
                        skipped.append(name)
                    continue
                else:
                    text = data.decode("utf-8-sig", "replace")
                side[index] = name, text
        reader.stdin.close()
        if reader.wait(timeout=30):
            raise RuntimeError("Git read failed")
    return before, after, skipped


def classify(before, after):
    # Match occurrences one for one, not just rule counts or line numbers.
    known = Counter(before)
    for finding in after:
        if known[finding]:
            known[finding] -= 1
            yield "existing", finding
        else:
            yield "blocked" if finding.block else "review", finding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="known base commit")
    parser.add_argument("head", nargs="?", default="HEAD")
    parser.add_argument("--details", action="store_true", help="local rule IDs and locations only")
    args = parser.parse_args()
    details = args.details and not os.getenv("GITHUB_ACTIONS")
    stage = "reading the two Git revisions"
    try:
        before, after, skipped = changed_files(args.base, args.head)
        stage = "checking changed files"
        unavailable = []
        results = list(classify(scan(before, unavailable_base=unavailable), scan(after)))
        counts = Counter(label for label, _ in results)
        if details:
            for label, item in results:
                print(label, item.rule, f"{json.dumps(after[item.file][0])}:{item.line}")
            for name in skipped:
                print("not scanned", json.dumps(name))
            for index in unavailable:
                print("unreadable base workflow", json.dumps(before[index][0]))
        print(f"Security: text={len(after)} skipped={len(skipped)} "
              f"unreadable_base={len(unavailable)} "
              f"existing={counts['existing']} review={counts['review']} blocked={counts['blocked']}")
        return int(counts["blocked"] > 0)
    except Exception:
        # Never forward a scanner's report, stderr, paths or source into public logs.
        print(f"Security check incomplete while {stage}. See SECURITY.md.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
