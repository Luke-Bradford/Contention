#!/usr/bin/env python3
"""Check that every GitHub Action in .github/workflows is pinned to a commit
SHA, and that the SHA is what the version tag in its trailing comment points
to upstream (git ls-remote; annotated tags are dereferenced).

    uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4.4.0

Which refs exist comes from parsing the YAML (jobs.*.uses and
jobs.*.steps[*].uses), so text inside `run:`/`script:` blocks or comments can
never add or hide one. YAML drops comments, so each ref's version comment is
then read from the source line(s) that carry it; a ref whose line cannot be
found is an error, never a skip. Local actions (./...) and docker:// images
are not checked. Exit 1 on any problem. Needs PyYAML. (#25)
"""
from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys

import yaml

# owner/repo[/path]@sha. Strict charset: these strings become URL parts.
PINNED = re.compile(r"^(?P<repo>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)(?:/[A-Za-z0-9_./-]+)?@(?P<sha>[0-9a-f]{40})$")
VERSION = re.compile(r"^v\d+(?:\.\d+){0,2}$")


class LookupFailed(Exception):
    pass


def uses_line(ref: str) -> re.Pattern[str]:
    """A source line whose `uses:` value is exactly `ref` (optionally quoted)."""
    return re.compile(
        r"""^\s*(?:-\s*)?uses:\s*(?P<q>["']?)""" + re.escape(ref) + r"""(?P=q)"""
        r"""(?:\s+#\s*(?P<comment>\S+).*)?\s*$"""
    )


def refs_in(doc: object) -> list[str]:
    refs: list[str] = []
    jobs = doc.get("jobs", {}) if isinstance(doc, dict) else {}
    for job in (jobs or {}).values():
        if not isinstance(job, dict):
            continue
        if isinstance(job.get("uses"), str):  # reusable workflow call
            refs.append(job["uses"])
        for step in job.get("steps") or []:
            if isinstance(step, dict) and isinstance(step.get("uses"), str):
                refs.append(step["uses"])
    return refs


def tag_commit(repo: str, tag: str) -> str | None:
    ref = f"refs/tags/{tag}"
    try:
        out = subprocess.run(
            ["git", "ls-remote", f"https://github.com/{repo}", ref, ref + "^{}"],
            capture_output=True, text=True, timeout=60, check=False,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},  # never block on a credential prompt
        )
    except subprocess.TimeoutExpired as e:
        raise LookupFailed(f"timed out after {e.timeout}s") from e
    if out.returncode != 0:
        # Network/auth failure, not "tag missing": report it as such.
        raise LookupFailed(out.stderr.strip() or f"git ls-remote exited {out.returncode}")
    refs = dict(reversed(line.split("\t", 1)) for line in out.stdout.splitlines() if "\t" in line)
    return refs.get(ref + "^{}") or refs.get(ref)  # peeled commit wins for annotated tags


def main(root: str) -> int:
    problems: list[str] = []
    # (repo, tag) -> commit sha, None (tag missing) or LookupFailed; cached either way.
    cache: dict[tuple[str, str], str | None | LookupFailed] = {}
    files = sorted(pathlib.Path(root).glob("*.y*ml"))
    for path in files:
        text = path.read_text(encoding="utf-8")
        try:
            doc = yaml.safe_load(text)
        except yaml.YAMLError as e:
            problems.append(f"{path.as_posix()}: not valid YAML: {e}")
            continue
        lines = text.splitlines()
        for ref in sorted(set(refs_in(doc))):
            if ref.startswith("./") or ref.startswith("docker://"):
                continue
            pattern = uses_line(ref)
            hits = [(n, m) for n, line in enumerate(lines, 1) if (m := pattern.match(line))]
            if not hits:
                problems.append(f"{path.as_posix()}: `uses: {ref}` is not on a line of its own; "
                                "write it as `- uses: owner/repo@<sha> # vX.Y.Z`")
                continue
            p = PINNED.match(ref)
            for n, m in hits:
                where = f"{path.as_posix()}:{n}"
                if not p:
                    problems.append(f"{where}: not pinned to a 40-hex commit SHA: {ref}")
                    continue
                comment = m["comment"]
                if not comment or not VERSION.match(comment):
                    problems.append(f"{where}: needs a trailing '# vX.Y.Z' comment naming the tag")
                    continue
                key = (p["repo"], comment)
                if key not in cache:
                    try:
                        cache[key] = tag_commit(*key)
                    except LookupFailed as e:
                        cache[key] = e
                actual = cache[key]
                if isinstance(actual, LookupFailed):
                    problems.append(f"{where}: could not query {p['repo']} (network?): {actual}")
                elif actual is None:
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
