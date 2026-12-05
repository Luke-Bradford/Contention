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
| Backlog seeded into GitHub Issues (#1–#15, milestones M0/M1/M1.5) | Done |
| CSV data loader in simcore (#4) | PR #16 open, awaiting review |
| PO: toolchain on **home server** (#1, Part A) | Done except **UE 5.8 download (PO: Epic sign-in)** and a pending reboot. VS 2026 18.12 / MSVC 14.52 / SDK 26100, Epic Launcher, P4V, Python + jsonschema. Hash matches. |
| PO: toolchain on **gaming PC** (#1, Parts A + C) | **To do (PO)** |
| PO: Perforce server on home server (Part B1) | **To do (PO)**; P4V/`p4` already installed |
| PO: register server as self-hosted runner (locked down, Part B2) | **To do (PO)** |
| PO: GitHub $0 budgets + protect `main` (Part D) | **To do (PO)** |
| Unreal 5.8 C++ project + `USimSubsystem` bridge drawing capsules | Next (Claude, after UE installed) |
| Cross-platform determinism check (Linux vs Windows hash) | Passing in CI **and on the home server** (MSVC 19.52). Reference: `simcli --seed 1 --squads 250 --size 8 --ticks 2400` → `6c22d025bcad9a2d` |

## Log
### 2026-12-05 (session 2, home server)
- Home server Part A: installed VS 2026 Community (UE 5.8 workloads), Epic Games Launcher and
  P4V via winget; Python jsonschema. Built clean `main` with the guide's commands:
  tests pass, `final hash 6c22d025bcad9a2d` (matches CI). Results posted on #1.
- Setup guide now names VS 2026 explicitly (Epic: VS 2019 unsupported for 5.8, VS 2026
  recommended) with versions and a tested winget one-liner.
- Ran `seed-backlog` → issues #1–#15. Implemented #4 (CSV loader) → PR #16.
- Tech debt raised: #17 (doctest C5285 warning on MSVC 19.52), #18 (enforce clang-format in CI).
- Note: no automated review workflow exists in this repo; PRs wait for PO review/merge.

### 2026-12-05
- Ran 7 research spikes; wrote master plan; PO decisions: name **Contention**, public repo,
  fictionalised factions (Europe/Asia/Russia/USA analogues), generic Eastern-European first
  map, slice target 800 soldiers / 80 vehicles, home server is Windows.
- Created simcore skeleton with determinism + replay tests and `simcli` benchmark.

## Next up
1. PO: reboot the home server, install UE 5.8 from the Epic Launcher (to D:), then Part B
   (Perforce, runner, shares) and Part D. Gaming PC: Parts A + C.
2. PO: review/merge PR #16 (CSV loader) and this STATUS PR.
3. Claude: M1 sim work that needs no Unreal: grid with cost layers (#7), A* (#8), formations (#9).
4. Claude: Unreal project scaffold (#2) + sim bridge (#3) once UE 5.8 is installed.

## Blockers / questions for PO
- Faction names in `data/factions.json` are placeholders: please review.
- Part B needs your choices: Perforce root drive (guide suggests `E:\p4root`; this server
  has C, D, T, V, X, Y; which one is for bulk data?) and the external backup drive letter.
