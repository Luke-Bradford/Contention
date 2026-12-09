# Review lessons

*Checks that reviews keep finding. Read your diff against this list before the first push (CLAUDE.md
"Workflow"). When a review gives a `[PREVENTION]` item, add one line here in the same PR: the check, and
the PR it came from, unless it's already here. The lead prunes this to one screen.*

Seeded from 2026-12-08 (122 PRs merged, 305 review rounds, median 2): the top themes (#474). Finding counts are from the PO session's tally.

1. Comments, doc lines and the PR description say what the code does now. Re-read each after the last
   code change; every factual claim in the PR body is checked in the diff (39 findings that day).
2. Anything that reaches a command line, a file path, an index or a size is validated where it enters
   (pattern, range, finite, on-map) (31 findings).
3. Each new rule has a test that fails without the change, and the test name says the rule. No test that
   only checks the happy path of a branchy rule (27 findings).
4. A number that appears twice is a named constant or a data key.
5. New sim state is in `World::stateHash()` and the snapshot round trip.
6. An allow rule in `.claude/settings.json` is a convenience, not a security boundary: a shell can rewrite
   any file. Say so, and rely on server-side checks (#251).
7. Every path a doc names exists (`git ls-files <path>`) or says "arrives in #N" where it is mentioned (#478).
8. Recount every "N runs" / "N rows" claim in prose against the table in the same file (#478).
9. A folder or file name from the command line is checked with `re.fullmatch(r"[A-Za-z0-9_]+", ...)`, never
   `str.isalnum` (it accepts non-ASCII) (#487).
10. Parse and validate every argument before the first long-running stage, so a typo does not fail after
    the four-minute bake (#487).
11. A file another lane reads is written to a temp file and moved into place with `os.replace` (#487).
12. Argument checks and file-format helpers live in a module CI can import (no `bpy`, no `unreal`), with a
    test per rule (#487).
13. When one full-length element becomes a loop of segments, check the segments still cover the whole
    span (end posts, gables) and compare an unchanged-options run against the previous version (#497).
14. A claim about a mesh ("closed", "manifold") needs a test on its topology: split the face list out of
    the Blender call into a pure function and count faces per edge (#504).
15. After re-measuring on a new main, every figure in the section names its main and seed range, or is
    re-measured: grep the section for each number before pushing (#501).
16. When a doc calls a key optional (or required), a test loads the input with that key removed (#490).
17. A tool that replaces earlier output validates the new output first, then deletes the old; a loop that
    replaces several outputs validates all of them before it replaces any (#490).
18. When a tolerance or other constant changes, grep the docstrings and the PR description for the old
    number (#490).
19. After writing a doc with Windows paths through a shell, grep the diff for non-ASCII and for `D:[^\\/]`:
    `\b` and `\NNN` in an unquoted string become control or octal characters (#509).
