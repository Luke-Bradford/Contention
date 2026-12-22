# STATUS

*One screen: now, next, blockers, PO actions. The lead updates it. History: `docs/log/` and git.
Reference hashes: `docs/determinism-runs.md`.*

## PROJECT STOPPED (2026-12-22, PO decision)
The PO stopped the project: after weeks of work the firefights do not look convincing. Soldiers bunch up, stop and go
prone in the open and show little awareness of their surroundings; tracers read as laser beams; the battle map looks
far below the target. No playtest note was ever recorded. Everything below this section describes the project as it
was when it stopped.

**Works:** the deterministic simulation (`simcore/`), its tests, data and tools; some vehicles; the court street scene.
**Lessons:** the simulation was built deep before one small fight looked and felt right; art was judged asset by asset
instead of as a whole frame; every small visual change went through the full review and test process.

**Unfinished work on GitHub**
- `wip/1365-group-dash`: squads dash to cover (#1365). Part-written, not built or tested.
- `archive/*`: ten local branches that never merged under that name. Most are earlier copies of merged work.
- PR #1289 (Vale field margins) and PR #509 (art lane role) are open and unmerged.

**Gone:** the Unreal assets (`Content/`), the art sources, the captures and the playable builds. The PO had them deleted
on 2026-12-22. They were never backed up, and some were Epic or other licensed material that could not go in a public
repo. The Unreal project no longer opens with its art; `simcore` builds and runs from this repo alone. Paths such as
`D:/Contention` in these docs no longer exist.

**Notes kept:** `docs/log/lead-handoff-2026-12.md` (the lead's running notes) and `docs/art/claude-brief-lead-copy.md` (the
lead's local copy of the art brief, which had diverged from `claude-brief.md`).

## Current milestone: M5 Slice (playable, not yet playtested by the PO)
M1 (playable grey-box) was reached 2026-12-07. The slice is scoped in `docs/design/slice.md`. Lanes start
only `M5 Slice` issues; `Post-slice` waits for the PO's playtest note in `docs/playtests/` (CLAUDE.md
"Lanes" rule 4). Art follows ADR-0012 as the PO's 2026-12-12 direction (below) amends it: depth before breadth,
and the PO accepts visual work.

## Now (2026-12-21, clean stop: nothing running)
**Governing PO direction (12-21): feel first, game model open (ADR-0013).** The PO is moving away from an
army-scale RTS toward something like small-unit objective play, but the model is not fixed and no fixed soldier
names. Every piece of work is judged against five wishes: **destruction and demolition; seeing shots and
impacts; explosions that really affect vehicles and buildings; squads moving in tight formations; squads using
terrain and wrecks for cover.** The lead decides model questions and shows results in play; it judges fights from
films (`tools/unreal/run_film.ps1`, #1321) and headless plays (`simcli --orders`, #1318), not single stills.
150 m look trials are paused. Codex is out of credits until next week.

Merged 2026-12-21: ADR-0013 (#1316); `simcli --orders` headless play (#1328); film tool (#1341); height in line
of sight: design (#1329), validator (#1333), relief blocks LOS (#1340), hull-down (#1349), LOS overlay (#1348);
wrecks as cover: design (#1338), validator (#1355); showcase fight on map 01 (#1356: all five wishes in one match
on 24 of 40 seeds); crossing cue (#1307, #1327); red band and edge smear fix (#1331); engine test fix (#1347).
Reference hashes: 16 runs, all re-verified after #1340 and #1349 (`docs/determinism-runs.md`).

**Lead playtest findings (12-21).** Crossing played headless: the way-round plan wins 40/40 without contact;
risky plans are decided by one tank shot (#1326 re-sites the tank). Film of the slice battle, 5:00-7:00: fire is
invisible at 45 m although 693 muzzle flashes, 672 impacts and 173 tracers were logged; a mortar round that
killed 7 shows as a small puff; a squad lay prone in an open street beside a wall; no building damage. Filed
#1344 (small-arms readability), #1345 (HE bursts), #1346 (cover use).

| Track | Stopped mid-way | Next, in order |
|---|---|---|
| unreal | #1344: work on branch `feature/1344-small-arms-readable`, never built after the last edits, no PR | #1344 (resume the branch), #1345 HE bursts, #1337 wrecks drawn (after #1335) |
| sim | #1335 wrecks as cover: not committed; start fresh | #1335, #1353 showcase stats |
| design | | #1346 cover use, #1326 crossing re-site and height-sight wording |
| Codex | out of credits this week | |

Held until the model settles: #1310 (Fallow default), #1302 (Rivet). Filed for later: #1351 demolition
charges, #1352 AI rams and breaches (Post-slice).

History before 2026-12-21 (effects, vehicle kills, Brodek Vale, weather, look trials): `docs/log/2026-12.md`.

## Review rounds
2026-12-08 baseline (PRs merged that UTC day): 122 PRs, 305 review rounds, **median 2**, max 10, 27 above 3.
2026-12-09: 32 PRs, 113 review rounds, **median 3**, max 12, 11 above 3. But only 23 rounds asked for changes (median 0; 19 of 32 PRs were never asked to change anything): the rest are fresh APPROVEs after `main` moved and the branch was updated (strict up-to-date rule, no merge queue, #470). Code quality is not the bottleneck; the update churn is.
2026-12-21: 31 PRs, **median 2**, max 11, 5 above 3 (counted from the review's verdict comments, so a reply quoting a verdict can add one).
Target: median 1, none above 3.
Rule and checklist: `docs/review-lessons.md` (from #474).

## PO direction (2026-12-12, still in force)
AAA standard; licensed professional or scanned assets where practical, no purchase without approval; one benchmark
scene before breadth; real engine renders checked every round. Codex leads visual production.

## Blockers / questions for the PO
- **Playtest the slice** when ready: `tools/playtest/play.ps1` (from #473), note in `docs/playtests/`. The look-dev street opens with `play.ps1 -Street` (#550; keys untested, the server has no desktop).
- **GPU volume fault on the server:** Cycles GPU volumes crash the 2080 Ti driver; Blender renders stay on
  CPU until you want to try a newer NVIDIA driver.
- Home server reboot still pending from the VS install (not needed for builds; your call).
- Self-hosted runner deferred to #5: on a public repo a fork PR could target it (approval for all
  outside collaborators must be set in the UI).
- Faction names in `data/factions.json` are placeholders: review when you like.
- Taste calls pending: see the "PO taste calls" lines in `docs/log/2026-12.md`.

## Done PO actions
- `claude setup-token` run 2026-12-08 (`CLAUDE_CODE_OAUTH_TOKEN` user env var); headless lanes use it.
