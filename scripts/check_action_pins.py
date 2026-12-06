#!/usr/bin/env python3
"""Check that every GitHub Action in .github/workflows is pinned to a commit
SHA, and that the SHA is what the version tag in its trailing comment points
to upstream (git ls-remote; annotated tags are dereferenced).

    uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4.4.0

Local actions (./...) and docker:// images are skipped. Exit 1 on any
problem. Network: one `git ls-remote` per distinct (repo, tag). (#25)
"""
from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys

# Any line mentioning `uses:` must match this, or it is an error (never a
# silent skip). Optional quotes; the comment's first word is the tag and any
# text after it is ignored.
ANY_USES = re.compile(r"\buses\s*:")
USES = re.compile(
    r"""^\s*(?:-\s*)?uses:\s*(?P<q>["']?)(?P<ref>[^\s"'#]+)(?P=q)"""
    r"""(?:\s+#\s*(?P<comment>\S+).*)?\s*$"""
)


class LookupFailed(Exception):
    pass
# owner/repo[/path]@sha. Strict charset: these strings become URL parts.
PINNED = re.compile(r"^(?P<repo>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)(?:/[A-Za-z0-9_./-]+)?@(?P<sha>[0-9a-f]{40})$")
VERSION = re.compile(r"^v\d+(?:\.\d+){0,2}$")


def tag_commit(repo: str, tag: str) -> str | None:
    ref = f"refs/tags/{tag}"
    out = subprocess.run(
        ["git", "ls-remote", f"https://github.com/{repo}", ref, ref + "^{}"],
        capture_output=True, text=True, timeout=60, check=False,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},  # never block on a credential prompt
    )
    if out.returncode != 0:
        # Network/auth failure, not "tag missing": report it as such.
        raise LookupFailed(out.stderr.strip() or f"git ls-remote exited {out.returncode}")
    refs = dict(reversed(line.split("\t", 1)) for line in out.stdout.splitlines() if "\t" in line)
    return refs.get(ref + "^{}") or refs.get(ref)  # peeled commit wins for annotated tags


def main(root: str) -> int:
    problems: list[str] = []
    cache: dict[tuple[str, str], str | None] = {}
    files = sorted(pathlib.Path(root).glob("*.y*ml"))
    for path in files:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not ANY_USES.search(line.split("#", 1)[0]):
                continue  # no `uses:` outside a comment
            where = f"{path.as_posix()}:{n}"
            m = USES.match(line)
            if not m:
                problems.append(f"{where}: cannot parse this `uses:` line; write it as `- uses: owner/repo@<sha> # vX.Y.Z`")
                continue
            ref, comment = m["ref"], m["comment"]
            if ref.startswith("./") or ref.startswith("docker://"):
                continue
            p = PINNED.match(ref)
            if not p:
                problems.append(f"{where}: not pinned to a 40-hex commit SHA: {ref}")
                continue
            if not comment or not VERSION.match(comment):
                problems.append(f"{where}: needs a trailing '# vX.Y.Z' comment naming the tag")
                continue
            key = (p["repo"], comment)
            if key not in cache:
                try:
                    cache[key] = tag_commit(*key)
                except (LookupFailed, subprocess.TimeoutExpired) as e:
                    problems.append(f"{where}: could not query {p['repo']} (network?): {e}")
                    continue
            actual = cache[key]
            if actual is None:
                problems.append(f"{where}: tag {comment} not found in {p['repo']}")
            elif actual != p["sha"]:
                problems.append(f"{where}: {p['repo']} {comment} is {actual}, workflow pins {p['sha']}")
            else:
                print(f"ok  {where}: {p['repo']}@{p['sha'][:12]} = {comment}")
    if not files:
        problems.append(f"no workflow files under {root}")
    for msg in problems:
        print(f"::error::{msg}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ".github/workflows"))
