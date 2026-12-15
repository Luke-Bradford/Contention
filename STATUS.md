# STATUS

*One screen: now, next, blockers, PO actions. The lead updates it. History: `docs/log/` and git.
Reference hashes: `docs/determinism-runs.md`.*

## Current milestone: M5 Slice (playable, not yet playtested by the PO)
M1 (playable grey-box) was reached 2026-12-07. The slice is scoped in `docs/design/slice.md`. Lanes start
only `M5 Slice` issues; `Post-slice` waits for the PO's playtest note in `docs/playtests/` (CLAUDE.md
"Lanes" rule 4). Art follows ADR-0012 as the PO's 2026-12-12 direction (below) amends it: depth before breadth,
and the PO accepts visual work.

## Now (2026-12-15)
**Governing PO direction (12-15): combat must read on screen before more sim.** The demo was rejected. New sim
features wait until combat presentation reads; the order is effects, then destruction, then infantry (Epic's
motion-capture sets are allowed). Codex owns the look, Claude the engine and systems, and the lead looks at every
frame before recording work as done.
- **Effects (#904).** Merged: the layered Niagara shell impact with one crater per shell and no plaster puffs on
  open ground (#918); muzzle flashes and impact puffs from Codex's flipbooks (#950). Open: the tank gun's dust
  ring, six-way lit smoke, building and water blasts.
- **Vehicle kills (#907).** Step 1 merged (#956): wrecks burn and smoke from the sim's death fate, knocked-out
  vehicles smoke and may catch fire, burning wrecks light the ground; five burning wrecks cost 0.5 ms a frame.
  Step 2: Codex's burnt models (the burnt tank is 637k triangles and needs a lighter version), the turret thrown,
  fires at each model's own hatch points.
- **Brodek Vale in battle.** Ground relief and blend (#933, #934) and 30,595 plants (#935) merged. Lead's eye:
  more organic ground; a gravel yard lost under grass (#934), scrub dotted on kept lawns (#935), cottages and
  barns still boxes and the far tree line a row of clones (Codex's brief).
- **Weather (#913, design merged).** Presets and a gentle schedule: fog lifts and rain eases over minutes, and
  the slice opens in lifting fog. Weather is not fog of war. Build issues #937-#940 are Post-slice.

| Track | Running | Next | Waiting |
|---|---|---|---|
| sim | frozen (PO 12-15) | #909 order preview, #910 final facing and line spread (#911 draws them) | presentation to read first |
| unreal | #957 (damage-shot staging fires across a hedge) | | |
| lead (engine) | #907 step 2 | #904 remainder, #908 infantry | |
| Codex | atlas repairs #951; gallery and Vale passes #946, #947, #949, #959, #960 | infantry look; Vale cottages, barns, tree line | |

History before 2026-12-15 (art pipeline, town edge, the village passes, earlier PO directions): `docs/log/2026-12.md`.

## Review rounds
2026-12-08 baseline (PRs merged that UTC day): 122 PRs, 305 review rounds, **median 2**, max 10, 27 above 3.
2026-12-09: 32 PRs, 113 review rounds, **median 3**, max 12, 11 above 3. But only 23 rounds asked for changes (median 0; 19 of 32 PRs were never asked to change anything): the rest are fresh APPROVEs after `main` moved and the branch was updated (strict up-to-date rule, no merge queue, #470). Code quality is not the bottleneck; the update churn is.
Target: median 1, none above 3.
Rule and checklist: `docs/review-lessons.md` (from #474).

## PO direction (2026-12-12, still in force)
AAA standard; licensed professional or scanned assets where practical, no purchase without approval; one benchmark
scene before breadth; real engine renders checked every round. Codex leads visual production.

## Blockers / questions for the PO
- **Playtest the slice** when ready: `tools/playtest/play.ps1` (from #473), note in `docs/playtests/`. The look-dev street opens with `play.ps1 -Street` (#550; keys untested, the server has no desktop).
- **`.claude/settings.json`:** the deny rules `Write(.claude/settings.json)` and `Write(scripts/merge_pr.sh)` are never matched (only `Edit(...)` rules cover file edits; every lane log warns). The `Edit(...)` rules beside them already guard both files. Deleting the two dead lines needs you: the same deny rule stops the lead's edit tools (#961).
- **GPU volume fault on the server:** Cycles GPU volumes crash the 2080 Ti driver; Blender renders stay on
  CPU until you want to try a newer NVIDIA driver.
- Home server reboot still pending from the VS install (not needed for builds; your call).
- Self-hosted runner deferred to #5: on a public repo a fork PR could target it (approval for all
  outside collaborators must be set in the UI).
- Faction names in `data/factions.json` are placeholders: review when you like.
- Taste calls pending: see the "PO taste calls" lines in `docs/log/2026-12.md`.

## Done PO actions
- `claude setup-token` run 2026-12-08 (`CLAUDE_CODE_OAUTH_TOKEN` user env var); headless lanes use it.
