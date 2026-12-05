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
| **PR process** (Claude review gate, issue-link gate, protected `main`) (#22) | Repo settings **applied** (protection with admins included, auto-delete branches, read-only token). Workflows in PR #23; `review` fails closed until **PO sets `ANTHROPIC_API_KEY`** |
| CSV data loader in simcore (#4) | PR #16, CI green, awaiting review gate |
| Gameplay grid with cost layers (#7) | PR #21, CI green, awaiting review gate |
| Nightly backups (#6) | PR #24; **installed and running** (03:00 as SYSTEM), restore drill passed |
| Home server Part A: toolchain (#1) | Done except **UE 5.8 (needs PO's Epic sign-in)**. VS 2026 18.12 / MSVC 14.52 / SDK 26100, Epic Launcher, P4V, Python + jsonschema. Hash matches. Reboot pending (not required for builds). |
| Home server Part B1: Perforce | **Done.** P4D 2026.2 service `Perforce`, root `D:\p4root`, port 1666 (firewall: local subnet only), `//contention/main` stream + typemap, super user `luke`, `security=3` |
| Home server Part B2: self-hosted runner | **Deferred to #5** (security: see Blockers) |
| Home server Part B3: shares | **Done.** `\\GHASSTSERVERV2\contention-builds` (read-only), `\\GHASSTSERVERV2\ue-ddc` (read/write), both on D: NVMe, PO account only |
| Home server Part B4: backups | **Done** (see #6 above). Offsite (B2) later |
| Part D: protect `main` | **Done** (see PR process). $0 budgets: **PO** (billing UI only) |
| Gaming PC (#1, Parts A + C) | **To do (PO)** |
| Unreal 5.8 C++ project + `USimSubsystem` bridge drawing capsules | Next (Claude, after UE installed) |
| Cross-platform determinism check (Linux vs Windows hash) | Passing in CI **and on the home server** (MSVC 19.52). Reference: `simcli --seed 1 --squads 250 --size 8 --ticks 2400` → `6c22d025bcad9a2d` |

## Log
### 2026-12-05 (session 2, home server)
- Home server Part A: installed VS 2026 Community (UE 5.8 workloads), Epic Games Launcher and
  P4V via winget; Python jsonschema. Built clean `main` with the guide's commands:
  tests pass, `final hash 6c22d025bcad9a2d` (matches CI). Results posted on #1.
- Setup guide names VS 2026 explicitly (Epic: VS 2019 unsupported for 5.8, VS 2026
  recommended) with versions and tested winget commands; Part B records what was built.
- Ran `seed-backlog` → issues #1–#15. PRs: #16 (CSV loader, #4), #21 (grid, #7).
- PR process ported from eBull (#22 → PR #23), hardened after two automated security-review
  rounds (comment filtering, nonce-delimited untrusted blocks, parser from `main` only).
- Home server is administered by Claude unattended: the PO account is an admin and UAC
  elevates without prompting. Built Part B1 (Perforce), B3 (shares), B4 (backups, #6 → PR #24).
- Tech debt raised: #17 (doctest C5285 on MSVC 19.52), #18 (clang-format in CI), #20 (terrain
  rules from data).

### 2026-12-05
- Ran 7 research spikes; wrote master plan; PO decisions: name **Contention**, public repo,
  fictionalised factions (Europe/Asia/Russia/USA analogues), generic Eastern-European first
  map, slice target 800 soldiers / 80 vehicles, home server is Windows.
- Created simcore skeleton with determinism + replay tests and `simcli` benchmark.

## Next up
1. PO: `gh secret set ANTHROPIC_API_KEY -R Luke-Bradford/Contention`, which unblocks every PR.
   Then Claude drives #23 → #16/#21/#24/this PR through the review gate and merges.
2. PO: Epic Launcher sign-in → install UE 5.8 to `D:\Epic Games` with editor symbols
   (or link GitHub to the Epic account so Claude can build UE from source unattended).
3. Claude: A* pathfinding (#8) after #21 merges; terrain rules from data (#20) after #16.
4. Claude: Unreal project scaffold (#2) + sim bridge (#3) once UE 5.8 is installed; then the
   UE build workflow + runner (#5) with the runner isolation design.
5. PO: gaming PC Parts A + C (P4V → `GHASSTSERVERV2:1666`, user `luke`).

## Blockers / questions for PO
- **`ANTHROPIC_API_KEY` repo secret** (only the PO can provide it; secrets can't be copied
  from eBull).
- **UE 5.8** needs an Epic login (Launcher) or a GitHub↔Epic account link.
- Perforce password for `luke`: Windows Credential Manager on the home server → *Windows
  Credentials* → `Perforce:contention`. Change it in P4V if you like.
- Self-hosted runner deferred: on a public repo, a fork PR can add a workflow that targets
  `self-hosted`. GitHub's "require approval for all outside collaborators" didn't apply to
  this repo via the API (stays at first-time contributors), so an idle runner would expose the
  server. To be designed with #5 (likely: ephemeral runner + job label only used by
  push/dispatch workflows + approval for all forks set in the UI).
- Faction names in `data/factions.json` are placeholders: please review.
- Observation: `C:\` and `D:\` are shared over SMB in their entirety (`D` = Everyone: Full),
  and `D:\` grants Authenticated Users Modify to everything under it (pre-existing). The
  Perforce root, shares, backups **and `D:\Repos\Contention`** now have explicit ACLs (SYSTEM,
  Administrators, PO), because the nightly backup runs git as SYSTEM on the repo. Your other
  repos under `D:\Repos` still inherit the open ACL; consider removing the two whole-drive
  shares.
