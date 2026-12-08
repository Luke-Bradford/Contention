# STATUS

*One screen: now, next, blockers, PO actions. The lead updates it. History: `docs/log/` and git.
Reference hashes: `docs/determinism-runs.md`.*

## Current milestone: M5 Slice (playable, not yet playtested by the PO)
M1 (playable grey-box) was reached 2026-12-07. The slice is scoped in `docs/design/slice.md`. Lanes start
only `M5 Slice` issues; `Post-slice` waits for the PO's playtest note in `docs/playtests/` (CLAUDE.md
"Lanes" rule 4). Art follows ADR-0012: self-built, depth before breadth, and the PO accepts visual work.

## Now
| Track | Running | Next | Blocked / waiting |
|---|---|---|---|
| sim | #448 breach order (PR #481), then #449 AI engineers breach | missiles #384, #385; crew bail-out #150; #174, #212, #95, #96, #97 | #98 (needs #97), #162 |
| unreal | #462 look proof: horizon, sky, ground, wet street, asset importer (street shell and #461 merged) | #388 missiles, #425 sight ring (eye from #423), #450 breach UI | #209 (needs #234) |
| design | none (idle is fine); art pipeline #479 runs in session contention-2a | #336 slice balance re-measure, after engineers (#448/#449) | |
| lead | #474 rules and STATUS (#251 merge wrapper merged) | #470 merge queue, CI hash summary (#474 item 3) | |

## Review rounds
2026-12-08 baseline (PRs merged that UTC day): 122 PRs, 305 review rounds, **median 2**, max 10, 27 above 3.
Target: median 1, none above 3.
Rule and checklist: `docs/review-lessons.md` (from #474).

## PO direction (2026-12-08 evening)
1. **Depth before breadth.** "Looks like an N64 game." #462 takes one ruined street, one soldier, one vehicle
   and one building family to visual-target shots 1-2 on an Unreal-only look-dev level. No roster-wide or
   map-wide art pass until the PO accepts it.
2. **Quiet engine runs (#461):** off-screen, below-normal priority, small look-dev map, named shot lists.
3. **Breadth freeze:** nothing past the slice until the PO playtests it. Parked: wire/mines #451, campaign
   #281-#287 (milestone `Post-slice`).

## Blockers / questions for the PO
- **Playtest the slice** when ready: `tools/playtest/play.ps1` (from #473), note in `docs/playtests/`.
- **GPU volume fault on the server:** Cycles GPU volumes crash the 2080 Ti driver; Blender renders stay on
  CPU until you want to try a newer NVIDIA driver.
- Home server reboot still pending from the VS install (not needed for builds; your call).
- Self-hosted runner deferred to #5: on a public repo a fork PR could target it (approval for all
  outside collaborators must be set in the UI).
- Faction names in `data/factions.json` are placeholders: review when you like.
- Taste calls pending: see the "PO taste calls" lines in `docs/log/2026-12.md`.

## Done PO actions
- `claude setup-token` run 2026-12-08 (`CLAUDE_CODE_OAUTH_TOKEN` user env var); headless lanes use it.
