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
| sim | #161 vehicle path clearance (tight cells) + map 01 gateways, then #162 corner speed / K-turn / back-off | #121 (needs #85) | |
| unreal | #462 grass repeat and road wet patches, then #151 vehicle damage and crew bail-out shown in game | #388 missiles, #425 sight ring, #450 breach UI | #209 (needs #234) |
| design | #539 re-centre slice ADC share (42.3% at e85ea6c; target 46-50%) | | |
| art | #541 barriers/yard wall/fences, then #542 poles and cables, #543 burnt car (headless lane, role file read from PR #509's branch) | #491 remainder (collapse, rubble cone, streaks) | PR #509 (below) |
| lead | #545 hashes, CI step for tools/unreal, lessons regrouped | review-gate flake (approving review with no Verdict heading failed `review` once) | #470: no merge queue (one sim PR needed 7 update-branch rounds) |

Merged 2026-12-09 (lanes): #513 (#95), #515 (#212), #516/#521/#524 (#462 material, #507 exposure: 59 stacked post-process volumes, #485), #522 (#96), #523 (#506 slice roster), #526 (#518), #527 (#496), #528 (#512), #531 (#517), #532 (#97), #536 (#530 mortars vs MBT roofs), #537 (#519), #538 (#462 ground), #540 (#98).

**PO taste calls for the slice playtest:** (1) missile warning reaction 1.0 s or 2.5 s (vehicles.md 10.6; 2.5 s changed no winner in 100 seeds); (2) should the guided mortar kill tanks at all (vehicles.md 11.6; now no).

**Lead config changes pending (need the PO present: `.claude/` and `CLAUDE.md` edits prompt):**
1. PR #509 (art lane): its CLAUDE.md line has a corrupted path (the shell ate `\b` and `\462`); fix it to `D:\build\462-assets\manifest.json`, then merge.
2. Lanes report [PREVENTION] items in the PR description and the lead files them (lanes race on `docs/review-lessons.md`); change the CLAUDE.md rule and role files to match. Lane prompts and the review-lessons header already say so.
3. `.claude/settings.json`: the deny rules `Write(.claude/settings.json)` and `Write(scripts/merge_pr.sh)` are never matched (only `Edit(...)` rules cover file edits); change both to `Edit(...)`.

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
