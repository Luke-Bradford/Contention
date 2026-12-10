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
| sim | (idle: no M5 role:sim issue left) | | #564 vehicles avoiding each other, #571 flank-draw rule (Post-slice) |
| unreal | (idle) | place Codex round 11 (ash on burnt cars, clutter kit, puddle shapes), then M5 role:unreal | #209 (needs #234); look-dev street waits for the PO's look |
| design | (idle: no M5 role:design issue left) | | #570 broken-squad docs as built (Post-slice) |
| art | Codex round 11: ash and soot on burnt cars, clutter kit, irregular puddle masks | smoke plume (VFX), roof over the torn corner | #558 facade family, #562 base z | asset method: Codex builds, Claude lanes integrate (below); PR #509 |
| lead | #603 STATUS and review lessons after art rounds 9-10 | review-gate flake (approving review with no Verdict heading failed `review` once) | #470: no merge queue (re-reviews after branch updates, below) |

Merged 2026-12-09 (lanes): #513 (#95), #515 (#212), #516/#521/#524 (#462 material, #507 exposure: 59 stacked post-process volumes, #485), #522 (#96), #523 (#506 slice roster), #526 (#518), #527 (#496), #528 (#512), #531 (#517), #532 (#97), #536 (#530 mortars vs MBT roofs), #537 (#519), #538 (#462 ground), #540 (#98), #544 (#462 grass, road water), #546 (#545), #552 (#161), #553 (#151 vehicle damage shown), #554 (#541 barriers, yard wall, fences), #555 (#539 docs), #559 (#550 `play.ps1 -Street`), #560 (#547, #162), #561 (#548), #565 (Part of #557 ground), #567 (#566 lead), #568 (#563 vehicle docs), #569 (#121 broken squads, rule B), #572 (#539: slice ADC 50.5% on 1,800 seeds, inside the band, no lever), #575 (#388 missiles), #577 (#425 sight ring eye), #578 (#450 breach order UI).

Merged 2026-12-09/10 overnight (lanes, look-dev street #462): #582 (#574 rubble kit), #584 (#583 damaged bays, cones), #586 (#573 winter trees), #587 (#585 whole-block damage), #589 (#588 burnt corner, dark debris, roof damage), #591 (#590 craters, clutter, ruts). Game camera 102 fps uncapped, close 80 fps after #591. Filed for later: #581 breach-gap rubble (Post-slice).

Merged 2026-12-10 (lanes, look-dev street #462): #595 (#592 yard ground from use and damage), #597 (#596 tree halos, crater colour, flecks), #598 (#543 car family, #542 poles and cables), #601 (#600 wet ground, puddles, road sheen), #602 (#599 burnt cars in rust, scorch, 34 m debris field). #601's full rebuild lost the brick house's round-7 roof (two models shared one asset id); #602 fixed it and made the rebuild check compare each actor's model. Game camera 96.7 fps, close 78.7 after #602.

**Art pipeline (2026-12-09).** The PO's verdict on the look-dev street: it "still looks like a game from late 90s"; the cause is the self-built assets, not the renderer.
- **Bake-off.** One brief, two contestants (Codex on the PO's ChatGPT quota, Claude on Sonnet), judged blind by Opus. Codex won both assets (31-21, 35-25 of 50) and was faster (30 min against 43).
- **Ruling.** Codex builds assets; the Claude lanes import and integrate them.
- **Codex research and loop probes.**
  - Scans give the largest realism gain per effort.
  - Budgets: props 1-6k triangles, a 10 m facade bay 4-12k, a car 12-25k.
  - Batch repeats with ISM.
  - Destruction as mesh states the sim selects.
  - Authored LODs.
  - Interchange auto-Nanite broke a damage mesh (#557 note).
- **Round 2: car and facade families in damage states.** Volume is cheap (one more state 7-15 min); realism is the gap.
- **Round 3:** photo-matched passes against real reference packs (process in `D:\build\art-process\REFERENCE-MATCH.md`). The car got close; the buildings were far too mild. At 150 m, shape, damage severity, rubble volume and contrast matter; the texture source made almost no difference.
- **Round 4:** rubble kit (#574) and `gutted` / `collapsed` facade states, 33 GLBs, 1 h 18 min. Heaps and gutted floors now read at 150 m. Still milder than the concept (one bay, roofline intact); the collapsed state (74k triangles) and the large heap (40k) are over budget, so the integration lane measures frame time.
- **Rounds 5-8:** winter trees (#573), damage states for the nine-storey block (#585), burn, dark debris and roof damage (#588), craters, yard clutter and ruts (#590): 247k-864k tokens each, each placed by an Unreal lane on Sonnet. Rounds 9-10: car family and poles (618k tokens, over its 400k cap), burnt cars in rust and the wide debris field (262k). Codex checks debris brightness against the reference photos (rubble median luma 83, photo 82). The progress is on the look-check page.
- **Open:** burnt cars need ash with the rust, sparse clutter, long regular puddles (round 11 running); no smoke plume; the roof over the torn corner; yards blue-grey at 5 m.
- **PO feedback (evening):**
  - the car is basic;
  - the game needs many facades and cars, from new to husk;
  - the terrain is "garishly basic and clean";
  - the bar is realistic, on par with Company of Heroes 3 or better, in a modern setting.
- **Check-ins:** the claude.ai page "Contention look check".

**PO taste calls for the slice playtest:** (1) missile warning reaction 1.0 s or 2.5 s (vehicles.md 10.6; 2.5 s changed no winner in 100 seeds); (2) should the guided mortar kill tanks at all (vehicles.md 11.6; now no); (3) broken-squad orders, rules A/B/C (#569 built B); (4) the flank-draw rule (slice.md 11 item 13, #571).

**Lead config changes pending (need the PO present: `.claude/` and `CLAUDE.md` edits prompt):**
1. PR #509 (art lane): its CLAUDE.md line has a corrupted path (the shell ate `\b` and `\462`); fix it to `D:\build\462-assets\manifest.json`, then merge.
2. Lanes report [PREVENTION] items in the PR description and the lead files them (lanes race on `docs/review-lessons.md`); change the CLAUDE.md rule and role files to match. Lane prompts and the review-lessons header already say so.
3. `.claude/settings.json`: the deny rules `Write(.claude/settings.json)` and `Write(scripts/merge_pr.sh)` are never matched (only `Edit(...)` rules cover file edits); change both to `Edit(...)`.
4. Lane models (PO 2026-12-09: never Fable for lanes; Sonnet builds, Opus plans and tests). Lead launches pass `--model sonnet` for sim, unreal and art and `--model opus` for design and review agents; the CLAUDE.md launch line should say so.
## Review rounds
2026-12-08 baseline (PRs merged that UTC day): 122 PRs, 305 review rounds, **median 2**, max 10, 27 above 3.
2026-12-09: 32 PRs, 113 review rounds, **median 3**, max 12, 11 above 3. But only 23 rounds asked for changes (median 0; 19 of 32 PRs were never asked to change anything): the rest are fresh APPROVEs after `main` moved and the branch was updated (strict up-to-date rule, no merge queue, #470). Code quality is not the bottleneck; the update churn is.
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
- **Playtest the slice** when ready: `tools/playtest/play.ps1` (from #473), note in `docs/playtests/`. The look-dev street opens with `play.ps1 -Street` (#550; keys untested, the server has no desktop).
- **ADR-0012 amendment:** may we use an approved short list of free CC0 scanned meshes (Poly Haven) for clutter and parts? Our own buildings and vehicle bodies stay self-built. Codex's research found scans give the largest realism gain per effort.
- **GPU volume fault on the server:** Cycles GPU volumes crash the 2080 Ti driver; Blender renders stay on
  CPU until you want to try a newer NVIDIA driver.
- Home server reboot still pending from the VS install (not needed for builds; your call).
- Self-hosted runner deferred to #5: on a public repo a fork PR could target it (approval for all
  outside collaborators must be set in the UI).
- Faction names in `data/factions.json` are placeholders: review when you like.
- Taste calls pending: see the "PO taste calls" lines in `docs/log/2026-12.md`.

## Done PO actions
- `claude setup-token` run 2026-12-08 (`CLAUDE_CODE_OAUTH_TOKEN` user env var); headless lanes use it.
