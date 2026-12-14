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
| sim | destruction v2: #848 wall sections, roof cells, storeys, then #849 Ram, #850 grenades into windows, #851 crater depth and spill | then the unreal side, #852 and #853 | #769, #564, #571, #629 (Post-slice) |
| unreal | #840 bounding label and rusher animations (the rest of the drills HUD), then #876 (the `DrillHud.ContactNews` test fails on main) | #852 and #853 after the sim side | #875 mortar art (Codex, Post-slice); #802 sound files need the PO to download them in a browser (Post-slice); #353 closed, waiting on the PO listening pass |
| design | #873 slice balance re-tune after the M5 combat batch (starts after the sim queue) | | the slice is at ADC 38.3% after #837, below the 44-52% band |
| art | **Codex owns visual production** (PO 2026-12-12): its session works in the main checkout on `feature/757-benchmark-mcp`; coordination in `docs/art/claude-brief.md` (Codex's file). Claude lanes do engine, gameplay and integration only | | PR #509 (old paths, needs rebase) |
| lead | #781 this update | CLAUDE.md and skills from what worked on the benchmark (directive); sort `D:\Contention\work` | #470: no merge queue |

Merged 2026-12-14 (lanes): #858 (#821 tighter squads), #846 (#816 fire at men), #870 (#837 bounding; #866 closed because #836 landed in #871), #871 (#838, #836), #872 (#839), #874 (Part of #840). Closed: #812 (rest in #875), #353, #835 (already fixed on main). Reference hashes re-run at c3d35d4: all 14 match (#877).

Merged 2026-12-09 (lanes): #513 (#95), #515 (#212), #516/#521/#524 (#462 material, #507 exposure: 59 stacked post-process volumes, #485), #522 (#96), #523 (#506 slice roster), #526 (#518), #527 (#496), #528 (#512), #531 (#517), #532 (#97), #536 (#530 mortars vs MBT roofs), #537 (#519), #538 (#462 ground), #540 (#98), #544 (#462 grass, road water), #546 (#545), #552 (#161), #553 (#151 vehicle damage shown), #554 (#541 barriers, yard wall, fences), #555 (#539 docs), #559 (#550 `play.ps1 -Street`), #560 (#547, #162), #561 (#548), #565 (Part of #557 ground), #567 (#566 lead), #568 (#563 vehicle docs), #569 (#121 broken squads, rule B), #572 (#539: slice ADC 50.5% on 1,800 seeds, inside the band, no lever), #575 (#388 missiles), #577 (#425 sight ring eye), #578 (#450 breach order UI).

Merged 2026-12-09/10 overnight (lanes, look-dev street #462): #582 (#574 rubble kit), #584 (#583 damaged bays, cones), #586 (#573 winter trees), #587 (#585 whole-block damage), #589 (#588 burnt corner, dark debris, roof damage), #591 (#590 craters, clutter, ruts). Game camera 102 fps uncapped, close 80 fps after #591. Filed for later: #581 breach-gap rubble (Post-slice).

Merged 2026-12-10 (lanes, look-dev street #462): #595 (#592 yard ground from use and damage), #597 (#596 tree halos, crater colour, flecks), #598 (#543 car family, #542 poles and cables), #601 (#600 wet ground, puddles, road sheen), #602 (#599 burnt cars in rust, scorch, 34 m debris field). #601's full rebuild lost the brick house's round-7 roof (two models shared one asset id); #602 fixed it and made the rebuild check compare each actor's model. Game camera 96.7 fps, close 78.7 after #602.
Then #607 (#605 smoke plume), #608 (#606 Codex round 11: ash wrecks, 1,773 clutter pieces, puddle stamps; frame time fell to 82.5 / 72.0), #621 (#609: the cost was 143 non-Nanite trees and their shadows; trees now Nanite, `r.TSR.History.ScreenPercentage=100` and `r.Shadow.Virtual.SMRT.RayCountDirectional=4` in DefaultEngine.ini; game camera 100-105 fps, close 88-91; puddles read as water). Destruction: #619 (#610 design: a weapon x scenery damage matrix in `combat_rules.json`, `docs/design/destruction.md`), #620 (#611 validator), #623 (#612 sim: prop states, struck rounds, blasts, crushing; 12 reference hashes moved, see `docs/determinism-runs.md`). Lead: #604 (#603).

Merged 2026-12-10 afternoon and evening: #624 (Part of #297: building states 0-4 drawn in battle; the Unreal sim world now gets the map's buildings), #626 (#622 validator check 9), #627 (#625 lead), #631 (#613 destruction B: walls, hedges, fences, woods, craters per cell), #632 (#628 civilian fleet and run-13 army vehicles placed, model by sim state), #636 (#635 validator), #637 (#634 wreck materials, gun pitch and wheel spin; RTS 103.9 / close 95.5 fps on a quiet machine), #638 (#614 destruction C: building faces, holed faces, the half that falls), #640 (#639 tree validator), #642 (Part of #617), #643 (#617 lone trees: 111 on map 01, felled trunks stop wheels). Reference hashes after #643: `docs/determinism-runs.md` (lead re-ran all 14 at f1024a0). Slice seeds 1-300 after #643: ADC 48.7% of decided games.

Merged 2026-12-10 late: #644 (#633 ruin kit draws building states 1-4 in battle, darker wrecks; battle 82.4 fps), #648 (#647 shadowing warnings are errors in the simcore build, as they already were in the Unreal build), #649 (#641 lone trees shown from the sim: standing, felled, trunk; 81.8 fps at 150 m), #652 (#651 the game's sim world now gets the map props; a test compares its WorldConfig with the map), #655 (#654 the `photoreal-art` skill and `docs/research/art/`). Filed: #653 HE against trees (Post-slice).

Merged 2026-12-11 night (Unreal lane, one issue at a time): #658 (#650 run 15-b infantry imported, model by role), #660 (#659 soldier kit brightness to the Blender sheet on the look-dev pad, side tint as a cap and rim, slice shot cameras; still blue-grey at 40 m on the slice map), #661 (#615 destruction A: prop, wall, hedge, fence, wood and crater states drawn from the sim), #662 (Part of #616: dust, capped debris, fire, building walls marked and holed in 2 m sections; 83 fps on or off), #663 (#297 closed: building badge, enter cursor with room left, collapse toasts, overlay; toasts unit-tested only), #664 (#228 garrison paces, men at windows, labels, toasts, enemy marker), #666 (#330 strategic symbols from 200 m camera height; 84.6 against 84.5 fps). Filed: #668 (Post-slice).

**House benchmark (2026-12-11).** The PO on run 17 and the battle map: "kids drawings of buildings... no soul, looks like a human spent 2 minutes making a shape and called it a building"; keep making our own; one detailed house from a process, destructible dynamically; benchmark, test, iterate.
- **Test:** `D:\Contention\work\house-bench\BENCH.md`: fixed frames (eye level, 40 m, 150 m, damaged, three seeds) each beside a real photo; a blind Opus judge scores 0-10 against anchors (3 = run 17, 10 = a photograph); pass is 7 on every frame.
- **Whole-house rounds 1-3:** 3.1, 3.4, 3.1 (`rounds\SCORES.md`). The house is built as construction (brick under a render skin, rafters, battens, single tiles, rooms behind glass), from a generator, with damage computed from a hit list. From the game camera it reads as "ordinary indie game, model railway".
- **Patch studies** (one 3 m wall piece, then a gable slice from above): study 1 rejected (stacked procedural noise; the brief's variation number became the goal); study 2 scored 4-4.5 and settled the texture method (our own generated texture sets with true displacement beat downloaded scans); study 3 scored 4.5-5.5.
- **Finding, from every judge:** the gap at 40-150 m is ground, vegetation, materials and light, not house shapes; close-up gains did not carry to the whole scene, and each rebuild dropped earlier wins. The lead's own guesses ran about 1.5 points above the judge.
- **Decision:** Blender look rounds stopped (about 2.3 million Codex tokens that night). The look benchmark moves into the engine (#665: before and after captures at the game camera, same judge).
- **Map 01 at real proportions (2026-12-11).** Run 19 built the 11 buildings on the old sim footprints (houses 20-22 m by 12-14 m under a 7-8 m ridge) and every one read as a low shed. #667 (PRs #678, #679) re-proportioned them: houses 9-12 m by 7-9 m, an L-shaped farmhouse, a church with nave, tower and chancel; building cells 959 to 525; `garrison.m2_per_soldier` 40 to 24 and `building_damage.points_per_cell_floor` 1 to 2 keep capacity and toughness. #682 (PRs #687, #689) gave every building a plot: boundary hedges (west row) or fences (east row), gate gaps, paths, gardens, fruit trees, sheds. Slice seeds 1-1,800: ADC 46.6% before, 52.2% after outlines, 45.4% after plots. Reference hashes: `docs/determinism-runs.md`. Run 20 rebuilt the 11 models on the new outlines (44 GLBs, checks pass); import is #683.
- **Engine look passes on the village (#665, PRs #677, #684):** fixed shot cameras and a low-sun preset; ground from the map (field rows, tramlines, margins, worn strips), hedges with mass, denser grass, darker walls; 84.2 to 82.8 fps. The picture changed little; the issue stays open. One judged set of captures follows #683.
- **Village in the game, judged (2026-12-11 day).** #688 (#683) draws the 11 buildings from the run-20 models; #693 (#692) gave 587 trees the street's winter models, tiled roofs without the stretched mask, and gardens as dug rows (they were hidden by a verge bug); #702 (#695) added weathering masks computed from each building's geometry. Blind judge, same four frames: 3.4 after #693, 3.6 after #702 (pass is 7): "a tidy model railway layout"; the weathering "reads as blotches and stickers". Frame rate held at 82 fps throughout.
- **The PO on those frames:** "a simple asset, no texture, no feeling of what it is made of"; what a thing is built of should also dictate how it is destroyed.
- **Outside review of the method** (a different model read the frames, the texture files, the material script and the art skill): texture sets at 512 px with near-constant roughness and one pattern shared by four sets; relief that stops at a normal map; an overcast preset with hard sun shadows and no bounce in low sun; reveals and sills too thin; scores and histograms can be fooled by fog and grading. The `photoreal-art` skill got engine gates for material and light (#707).
- **Next, in this order:** light rigs and new material sets proven on one house and the church (#705); one construction record per building part read by the sim and by art (#706); the denser village (#696 spec, #698 data merged; drawing it is #699).
- **City target.** The PO accepted eight generated concept frames of one fictional district (intact, early war in rain, heavy fighting, late war in snow, fog, storm, town edge, night) as "what I would hope to see in game". Target only; a city is built after the village reaches the bar.
- **Material and light proof (#705, PR #722 merged):** fixed exposure and measured light (grey card 1.5:1 overcast, 3.0:1 low sun), new surface sets, gutters and eaves on one house and the church; 81 fps. The PO on the frames: "not really seeing any differences, still a bit clean and modelly". Not judged. The lane's own verdict: not ready; the church roof reads as muddy pink at 40 m, stain blobs remain, the wall hole is only a coat-loss switch. Two automation tests (`Contention.Dressing.Ground`, `Contention.Trees.Map01`) fail on map-data checks, cause not yet known.
- **Walls from construction records (#712, PR #718):** each wall caps cover, sets penetration and scales points per hit from `data/constructions.json` (validated since #716). Slice seeds 1-1,800: 920/880 before and after, no winner changes. 12 of 14 reference hashes moved; re-run on main, recorded in `docs/determinism-runs.md`.
- **Why the look stalled (2026-12-11 evening).** Seven reviews, in `docs/research/art-2026-12/`: an audit of our pipeline and an independent check of it (1 of 11 claims wrong, 5 partly), Unreal and Blender practice, an inventory of the installed engine, community practice, and an outside plan. They agree we worked in the wrong order: one building's surface first, when from 40-150 m the cost runs layout and depth, vegetation mass, light, ground, then surfaces. Found in code: grass gone by 170 m (the 150 m view is 190 m away); automatic exposure and a 1-8 lux sun on the battle map; one colour per building; no bevels, flat roofs with a tile picture; stains as stencils; no landform but one 8 m ridge; a ground mesh that Lumen may not see (#721); downloaded dressing props against the own-work rule (#720).
- **Skill rewritten (#723):** scene before asset polish; what reads at the game camera; starting values per layer with their source; binding gates; a table of the tools the gates need (most are missing); hand-off tests; a second agent lists faults before the judge. A second agent attacked the first draft (6 blocking faults, among them an invented console variable) before it was applied.
- **Next: the town-edge target frame rebuilt like for like (#719).** The PO wants spot the difference, not an impression: every building, tree group, road and vehicle in the target registered and matched one to one from a frozen camera, side by side on the look page from the first rough pass. Order: missing tools first (own issue), then #719; then #699, #713, #708.
- **Own-work rule (PO 2026-12-11):** no third-party models, ever (the free-library option is closed); generic CC0 or self-generated textures are fine; reference photos are for looking at only; nothing in the game that someone could point at and name its source; places are like real ones, never copies. ADR-0012 gets this as a note in the next ADR pass.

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
- **Round 3:** photo-matched passes against real reference packs (process in `D:\Contention\work\art-process\REFERENCE-MATCH.md`). The car got close; the buildings were far too mild. At 150 m, shape, damage severity, rubble volume and contrast matter; the texture source made almost no difference.
- **Round 4:** rubble kit (#574) and `gutted` / `collapsed` facade states, 33 GLBs, 1 h 18 min. Heaps and gutted floors now read at 150 m. Still milder than the concept (one bay, roofline intact); the collapsed state (74k triangles) and the large heap (40k) are over budget, so the integration lane measures frame time.
- **Rounds 5-8:** winter trees (#573), damage states for the nine-storey block (#585), burn, dark debris and roof damage (#588), craters, yard clutter and ruts (#590): 247k-864k tokens each, each placed by an Unreal lane on Sonnet. Rounds 9-10: car family and poles (618k tokens, over its 400k cap), burnt cars in rust and the wide debris field (262k). Codex checks debris brightness against the reference photos (rubble median luma 83, photo 82). The progress is on the look-check page.
- **Round 11** (222k tokens): ash on burnt cars, clutter kit, puddle stamps, all placed (#608).
- **Run 12** (PO 2026-12-10 asked for variety and polish in one go): civilian fleet of nine bodies in seven states each (parked, abandoned, shot up, burnt, husk, crushed, flipped; 276k + 229k for a fix pass) and the eight slice army vehicles in three states (363k + 218k). Built in Blender; Unreal placement follows #297.
- **Realism A/B and form research** (PO: "should look realistic"; 271k + 207k): judging in an outdoor overcast scene is the largest lever, CC0 scanned material layers next; high-to-low baking helps close up only; generated masks and higher model effort barely move it. The remaining gap is form: part density (stowage, hatches, fittings). Standard now: photo-matched blockout, per-family parts kits, scanned layers, outdoor acceptance (`D:\Contention\work\art-process\LESSONS.md` 11-12). Run 13 applies it to the army.
- **Run 13** (304k tokens): the eight army vehicles rebuilt with parts kits (hatches, stowage, slat cages, ERA) and burnt knocked-out states; placed by #632, wreck materials fixed by #637.
- **Run 14 and 14-b** (292k + 188k): a modular ruin kit for building damage states 1-4 in render, brick and stone (279 pieces x 3 LODs, decals): rubble mounds, debris-filled interiors, torn rafters, shell scars, scanned brick. In battle via #633.
- **Run 15 and 15-b** (296k + 222k): the slice infantry, two factions x four roles, rigged on the game skeleton; 15-b accepted (values 51-57 against photos 44-61). Import is #650.
- **Run 16** (detail): damaged trees kept as stand-ins; crushed cars and ragged roof holes rejected by the lead (one photo reused for 11 trees; the car luma gap grew and the run still passed itself). Not placed.
- **PO 2026-12-10 evening:** the battle map looks like "a 4 year old's drawing". Research (`docs/research/art/`) became the `photoreal-art` skill (#655): photo reference per subject, a fixed camera rig, scripted tripwires, and an independent blind judge instead of the author's own pass. The judge was calibrated on three rejected frames and the concept (failed the three, passed the concept).
- **Run 17** (village kit and battle ground, two runs): the blind judge failed all five frames and passed both real photos, with no answer changing on swapped order. Village: 58 houses from 40 facade types, real roof forms, but "model railway" (lime lawn, empty plots, even spacing). Ground: blurred fields, dotted hedges, box stand-ins. Verdict and ranked fixes: `D:\Contention\work\art-process\log\judge-r17\judge.md`.
- **Run 18** (village and ground as one scene): stopped after ten minutes on the PO's verdict below; not judged.
- **Open:** crushed cars ripple like fabric; the roof over the torn corner; TSR 1x and 4 shadow rays may soften thin twigs (not yet compared).
- **PO feedback (evening):**
  - the car is basic;
  - the game needs many facades and cars, from new to husk;
  - the terrain is "garishly basic and clean";
  - the bar is realistic, on par with Company of Heroes 3 or better, in a modern setting.
- **Check-ins:** the claude.ai page "Contention look check".

**PO taste calls for the slice playtest:** (1) missile warning reaction 1.0 s or 2.5 s (vehicles.md 10.6; 2.5 s changed no winner in 100 seeds); (2) should the guided mortar kill tanks at all (vehicles.md 11.6; now no); (3) broken-squad orders, rules A/B/C (#569 built B); (4) the flank-draw rule (slice.md 11 item 13, #571).

**Lead config changes pending (need the PO present: `.claude/` and `CLAUDE.md` edits prompt):**
1. PR #509 (art lane): its CLAUDE.md line has a corrupted path (the shell ate `\b` and `\462`); fix it to `D:\Contention\work\462-assets\manifest.json`, then merge.
2. Lanes report [PREVENTION] items in the PR description and the lead files them (lanes race on `docs/review-lessons.md`); change the CLAUDE.md rule and role files to match. Lane prompts and the review-lessons header already say so.
3. `.claude/settings.json`: the deny rules `Write(.claude/settings.json)` and `Write(scripts/merge_pr.sh)` are never matched (only `Edit(...)` rules cover file edits); change both to `Edit(...)`.
4. Lane models (PO 2026-12-09: never Fable for lanes; Sonnet builds, Opus plans and tests). Lead launches pass `--model sonnet` for sim, unreal and art and `--model opus` for design and review agents; the CLAUDE.md launch line should say so.
**Server folders (2026-12-12, #738).** Everything of ours outside the repo and the engine moved under `D:\Contention` (`work`, `tools`, `perforce`, `shares`; layout in CLAUDE.md "Machines" and `D:\Contention\README.txt`). The 02:15 restart on 2026-12-12 was Windows Update (KB5143579), not a crash; it killed the #737 lane 30 minutes in (its uncommitted work is still in worktree `unreal-737`). Windows Update now downloads and waits: install and restart by hand when no lane runs. Open worktrees (`unreal-737`, `lead-art`) still carry the old paths until rebased. Perforce holds no depot files yet, so `Content/` (5.1 GB) is in neither store and not in the nightly backup.

**Town edge and the sheet method (2026-12-12).** Passes 5 and 6 of the town-edge target build merged (#735/PR #736 light, thin trees, far field; #737/PR #740 the eleven buildings, written as code); the PO on the result: not happy with the buildings or the light, no more blob-then-refine. Method test #743: per-wall orthographic sheets from the image model on correct geometry, relief from the sheet. Four blind judges ranked the sheet house above the code-built ones alone and in the scene (#744, PR #745: 5 against 4 and 3; pass mark 7). Batch 1 (#746, PR #747): four sheet houses at 2,600-4,340 triangles; none passes (2-4), and the sheet version ranked first on only two of four.

**Lead ruling after #746.** The order was wrong, and the fault is the lead's. #746 tuned each sheet's colour gain until shaded pixels matched the target while the scene light still missed its gate (plaster wall lit/shaded 2.07 against 4.63): an albedo multiplier compensating for light, which the photoreal-art skill forbids. Forms came from the register, which disagrees with the target (the yellow house's roof is too low and it has too few bays (corrected 2026-12-13: an earlier version of this line said it was half the target's length, which was wrong); `house_sw` is one block where the target is a stepped terrace; `house_brick_r` has two storeys, the target one). From here the skill's order binds: light gate (#748), then footprints and forms from the target, then ground and yard dressing of the foreground block, then building surfaces at gain 1.0. Nothing goes on the PO's look page until a house passes beside its crop.

**2026-12-12/13: the PO's directive, Codex on visuals, lanes on everything else.** The PO set a governing directive (AAA standard; professional or scanned assets where practical, no purchase without approval; audit, then one 100 x 100 m benchmark scene, then destruction; real engine renders checked every round). Codex's code-modelled brick block (Court 12) beat the lead's kit street, and the PO gave Codex ownership of visual production; Claude does engine, gameplay and Unreal integration. Engine side merged: #759 (#758 shared importer, checked against the art record before anything is saved; window-ID proof 3,024 readings, 0 wrong), #773 (#760 hand-made model per damage state, footprint sockets, `proof_court` test map; Court 12 state 2 against state 0 at 90 m: 90.1 against 90.4 fps). Lanes overnight: #765 (#726 two engine tests fixed, yard pines drawn), #770 (#234 scenario start zones in the game; UE and simcli hashes equal at ticks 1,200, 2,400 and 4,800), #771 (#122 pace, fire-mode and engage inputs), #774 (#123 Face and Fall back inputs), #777 (#178 order bar width budget), #768 (#104, #469 formation table required), #778 (#767 engine self-test hash equals simcli, 127 of 127 engine tests), #772 (#105 formation pacing), #775 (#106 followers keep their side), #776 (#681), #779 (#486), #780 (#113), design #761 (#570), #763 (#529), #766 (#630). #772 and #775 moved all 13 simcli reference hashes; the lead re-ran all 14 at 6be4b98 and they match (`docs/determinism-runs.md`). New lane rule: a PR that touches `Source/`, `Config/` or `data/` pastes the counts of `Automation RunTests Contention`.

**Lane sign-in (#741, PR #742).** Lanes started from a session shell ran on the stored sign-in (ends 2026-12-14) because the shell lacked `CLAUDE_CODE_OAUTH_TOKEN`; the launch line in CLAUDE.md now sets it from the user environment. `Content/` joins the nightly backup with #750.

**Ops note.** A reboot clears the session scratchpad (2026-12-10: lane rules, pending notes and the look-page builder were lost and rebuilt from the transcript). Lane rules and pending lead notes now live in `D:\Contention\work\lanes\` (`R.txt`, `pending-lead.md`); the look page is edited in place. The download throttle proxy does not start at boot: start it before any Codex run. Lanes started with `claude -p` cannot message the lead by session name; their final report in the log is the channel.
## Review rounds
2026-12-08 baseline (PRs merged that UTC day): 122 PRs, 305 review rounds, **median 2**, max 10, 27 above 3.
2026-12-09: 32 PRs, 113 review rounds, **median 3**, max 12, 11 above 3. But only 23 rounds asked for changes (median 0; 19 of 32 PRs were never asked to change anything): the rest are fresh APPROVEs after `main` moved and the branch was updated (strict up-to-date rule, no merge queue, #470). Code quality is not the bottleneck; the update churn is.
Target: median 1, none above 3.
Rule and checklist: `docs/review-lessons.md` (from #474).

## PO direction (2026-12-10)
1. **Everything reacts to fire.** "Can't have a war game with indestructible terrain... Everything needs to react
   and show damage. Might want to take out a building that is fortified or providing cover." Destruction is slice
   scope: #610 design, #612-#617 build. Rules are sim data; the picture swaps prebuilt states; physics only for
   capped cosmetic debris.
2. **Variety and polish in one delivery**, not small iterations: vehicle families in every state; the armies to the
   same bar as the street. Breadth for asset families is open again for the slice.
3. **Look page** shows the latest frame per asset type only (no history).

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
