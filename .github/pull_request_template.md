## What & why
Closes #

## How to verify (PO)
1.
2.

## Gates (see `.claude/skills/quality-gates/SKILL.md`)
| Gate | Verdict | What changed as a result |
|---|---|---|
|  |  |  |

## Checklist
- [ ] simcore has no engine headers; determinism rules followed (CLAUDE.md)
- [ ] New sim state is included in `World::stateHash()`
- [ ] Tests added/updated, CI green (incl. cross-platform determinism)
- [ ] No stats hard-coded (data/ instead); no real trademarks
- [ ] No binary/marketplace content committed
- [ ] Docs / STATUS.md / ADR updated if behaviour or a decision changed

## Playtest checklist (if `needs-editor` or visible change)
- [ ] Builds and launches on the gaming PC
- [ ] Feature behaves as described above
- [ ] No new errors in the log; fps comparable to before
