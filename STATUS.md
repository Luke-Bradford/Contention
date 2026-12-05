# STATUS

*Updated by Claude at the end of every session. Newest first.*

## Current milestone: M0 — Foundations

| Item | State |
|---|---|
| Research spikes 01–07 | Done (`docs/research/`) |
| Master plan v0.2 | Done (`docs/00-master-plan.md`) |
| ADRs 0001–0009 | Done (accepted) |
| Repo (public, MIT), CLAUDE.md, CI, issue/PR templates | Done; CI green on Linux + Windows |
| `simcore` skeleton: fixed tick, commands, seeded RNG, state hash, replay, squads, simple movement, `simcli` | Done; 14 tests passing; 2,000 soldiers ≈ 0.005 ms/tick (movement only) |
| Data schemas + placeholder factions/units | Done |
| PO: install toolchain on server + gaming PC (`docs/setup/windows-setup.md`) | **To do (PO)** |
| PO: Perforce server on home server | **To do (PO)** |
| PO: register server as self-hosted runner (locked down) | **To do (PO)** |
| Unreal 5.8 C++ project + `USimSubsystem` bridge drawing capsules | Next (Claude, after UE installed) |
| Cross-platform determinism check (Linux vs Windows hash) | Passing in CI. Reference: `simcli --seed 1 --squads 250 --size 8 --ticks 2400` → `6c22d025bcad9a2d` |

## Log
### 2026-12-05
- Ran 7 research spikes; wrote master plan; PO decisions: name **Contention**, public repo,
  fictionalised factions (Europe/Asia/Russia/USA analogues), generic Eastern-European first
  map, slice target 800 soldiers / 80 vehicles, home server is Windows.
- Created simcore skeleton with determinism + replay tests and `simcli` benchmark.

## Next up
1. PO follows `docs/setup/windows-setup.md`.
2. Claude: Unreal project scaffold + sim bridge (M0 exit: same scenario runs in `simcli` and in Unreal).
3. Claude: M1 issues (formations, grid pathfinding, selection/orders, RTS camera).

## Blockers / questions for PO
- Faction names in `data/factions.json` are placeholders: please review.
