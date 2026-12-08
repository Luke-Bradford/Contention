# STATUS

*Updated by Claude at the end of every session. Newest first.*

## Current milestone: M5 vertical slice: playable, not yet playtested by the PO

### PO direction, 2026-12-08 evening (relayed by session contention-2a)
1. **Look: depth before breadth.** Current frames "look like an N64 game". There is still no spend and everything
   is self-built, but the method changes: #462 takes one ruined street, one soldier, one vehicle and one building family to
   visual-target shots 1 and 2, using a scripted high-to-low bake pipeline, a reference-compare loop and an overcast grade.
   It replaces the scanned-asset route of #39. Lead ruling: build #462 on a **look-dev level** (Unreal only, scripted), not a
   sim map. The unreal lane does #461 + #462 next, ahead of #409, #331, #330, #275, #228 and any roster-wide model or
   field-dressing pass.
2. **Engine runs off the desktop (#461):** capture runs use `-RenderOffScreen`, BelowNormal priority, a small look-dev
   map and batched named shots. Every unreal lane launch uses it.
3. **Breadth freeze:** nothing past the slice until the PO has playtested it and finds it fun (master plan
   section 11). No new design specs beyond the slice (campaign #281-#287, wire/mines #451 paused). The sim lane works
   only on slice items and open bugs. Lanes in flight finish their current issue.
4. Stale background-session record `sim-295` (#295 closed, state `blocked`) has no process behind it, and `claude stop`
   cannot confirm it. It is left in place rather than risking `claude rm` (see CLAUDE.md, 2026-12-07).


| Item | State |
|---|---|
| Research spikes 01–07 | Done (`docs/research/`) |
| Master plan v0.2 | Done (`docs/00-master-plan.md`) |
| ADRs 0001–0009 | Done (accepted) |
| Repo (public, MIT), CLAUDE.md, CI, issue/PR templates | Done; CI green on Linux + Windows |
| `simcore` skeleton: fixed tick, commands, seeded RNG, state hash, replay, squads, simple movement, `simcli` | Done; 14 tests passing; 2,000 soldiers ≈ 0.005 ms/tick (movement only) |
| Data schemas + placeholder factions/units | Done |
| Backlog seeded into GitHub Issues (#1–#15, milestones M0/M1/M1.5) | Done |
| **PR process** (Claude review gate, issue-link gate, protected `main`) (#22) | **Done** (#23, #26). Required checks: build-test ×2, cross-platform-determinism, validate, verify-issue-link, review, action-pins. Actions pinned by SHA |
| CSV data loader in simcore (#4) | **Merged** (#16) |
| Gameplay grid with cost layers (#7) | **Merged** (#21) |
| A* pathfinding + per-tick request queue (#8) | **Merged** (#28). 512² map ≈ 3.7 ms/query; `pathbench` hash checked Linux = Windows in CI. HPA* next (#27) |
| Terrain pipeline v0 (#30) | Parts 1–2 **merged** (#31, #32): OSM detail scoring, anonymous layer extraction, buildings authoritative over roads/trees. Shortlist: **Sochaczew 57.1, Skierniewice 56.1, Łowicz 52.2**. 3D preview artifact for the PO. Next: elevation (GUGiK NMT), rasterise to CGRD, simcore loader |
| Nightly backups (#6) | **Merged** (#24); installed and running (03:00 as SYSTEM), restore drill passed |
| Home server Part A: toolchain (#1) | Done. **UE 5.8.4 from source** at `D:\UE\5.8` (GitHub↔Epic link; deps fetched through the bandwidth cap; registered; editor compiling). VS 2026 18.12 / MSVC 14.52 / SDK 26100, Epic Launcher, P4V, Python + jsonschema. Hash matches. Reboot pending (not required for builds). |
| Home server Part B1: Perforce | **Done.** P4D 2026.2 service `Perforce`, root `D:\p4root`, port 1666 (firewall: local subnet only), `//contention/main` stream + typemap, super user `luke`, `security=3` |
| Home server Part B2: self-hosted runner | **Deferred to #5** (security: see Blockers) |
| Home server Part B3: shares | **Done.** `\\GHASSTSERVERV2\contention-builds` (read-only), `\\GHASSTSERVERV2\ue-ddc` (read/write), both on D: NVMe, PO account only |
| Home server Part B4: backups | **Done** (see #6 above). Offsite (B2) later |
| Part D: protect `main` | **Done** (see PR process). $0 budgets: **PO** (billing UI only) |
| Gaming PC (#1, Parts A + C) | **To do (PO)** |
| Unreal 5.8 C++ project + sim bridge (#2, #3) | **Merged** (#69). `-ContentionBattle` runs the demo skirmish in UE; tick 2400 hash = `simcli --seed 1 --ticks 2400 --data data --demo 1` (**M0 exit criterion met**; current value in the determinism row). 149 fps on the server (2080 Ti) |
| Cross-platform determinism check (Linux vs Windows hash) | Passing in CI **and on the home server** (MSVC 19.52). Thirteen runs compared every push (#165, #190, #203, #217, #206, #259, #328, #347); commands and current hashes in **Determinism reference runs** below |
| M1 sim | Merged: formations (#77), vehicle movement (#86), LOS + spotting (#103), map 01 loader (#114), cover (#124), suppression (#142), A* paths (#156), HUD read API (#158), map 01 battle run (#160), victory (#166), move paces (#169), fire modes + Engage (#176), take cover on halt (#182), Face + Fall back (#193), mortar fire missions + HE (#202), smoke S1 (#216), opponent AI core (#229), direct HE (#239), take-cover zone guess + no walking over features (#241), buildings in World (#247), garrison S2 enter/exit/fire from buildings (#259), AI vs AI balance soak T-AI-12 (#264), garrison S3 elevated LOS + cover + HE (#276), AI grenades/dischargers (AT trigger only)/mortar HE (#294), map props loader (#306), AI vehicle waits for its infantry (#319), vehicle damage by facing (#366). Running: AI stalemate standing #361. Next: crew bail-out #150, spawn heading #363. Queued: #208 mortar-smoke part, discharger data read #300, building damage #295, #121, #174, #149/#150, AI smoke/mortars #208, mortar smoke #196, broken orders #121, #174, vehicle damage #149/#150, chassis loader #97, formations loader #104-#106 |
| M1 design | Merged: combat rules (#78), map 01 (#89), chassis (#99), formations (#107), orders (#117), scenarios/victory (#130), HUD (#141), vehicle damage (#146), narrow gaps (#163), cover-seeking (#172), HE + indirect fire (#183), smoke (#191), opponent AI (#205), taking-cover wording (#215), garrisoning buildings (#220), cover threat guess (#235), AI vs AI balance (#243), AI wording (#246), map 01 dressing plan (#249), combat VFX spec (#256), garrison S2 rulings (#262), map props (#272), campaign battles (#280, ADR-0011), building damage states (#290), discharger rule (#301), map georeference (#304), AI vs lone MBT overwatch (#312), VFX readability knobs (#370). top-attack ATGM balance (#389), power-line tree clearance (#390). Next: missiles block + scenario face key #383 (after validator #382), transport #324. Sim specs filed: missile flight #384, warning + smoke reflex #385, spawn heading #386, toy-demo spacing #387; Unreal missiles #388. Queued: props.json doc line #313. Campaign build #281-#287 waits for the slice (ADR-0011) |
| M1 Unreal | Merged: RTS camera (#81), selection + orders (#94), debug overlays (#127), map 01 draw + east-west mirror fix (#147), squad icons/cards/order bar (#168), victory HUD (#185), taking-cover HUD + CoverHit impacts (#204), fog of war + ghosts + right-click Engage (#232). **Visual track (PO priority 2026-12-08):** lit landscape, sky and haze (#250), map dressing (#278), dressing pass 2 + 100 m camera (#310, 78 fps), combat effects readable at RTS distance (#356), unit models pass 1 (#381, 70.8 fps full slice). Running: vfx keys from data #369, then trees out of power-line corridors #372. Follow-ups: combat anims #378, vehicle pass 2 #379, soldier LODs #380. Earlier plan: then props draw #307, building damage draw #297, crown fade #309; then, combat effects #223, models #43. Also queued: pass scenario sides to the sim #234 (until then UE scenario runs differ from simcli), toasts #140, smoke draw #197, HE UI #188, AI switches #209 |
| Data validator (lead) | Checks combat rules, vehicle damage, HE (#189), smoke (#198), opponent AI default level (#214), garrisons: shared cells, doors, window slots (#236), map dressing plans (#254), map props (#277), vfx.json (#279), building damage (#298), victory zones, formations; 141 tests; pyflakes over tools/ in CI (#302). georeference with pyproj 3.8.0 (#365), vfx readability keys (#375). Queued: CI dead-code lint #373, campaign files #281 |

### Determinism reference runs
`main` requires PR branches to be up to date before merging (strict status checks, set 2026-12-08 after two green PRs combined into a red main, #404). A PR whose base moved must update and pass review and CI again.

CI runs each on Linux and Windows and fails if the two differ; it does not assert these values. The lead
re-runs them on the home server after hash-changing merges. Recent moves (each ablation restored the old values):
- #460 AI rides carriers (#401, with ride_wait_s 90 from #457): only slice (100 seeds 40/60 to 47/53; snapshot format version 7). Lead re-ran all 13 at 181a064: only slice moved.
- #445 infantry mount, ride and dismount (transport, #400): every run except pathbench (new hashed state; dead counts identical; snapshot format version 6). Lead re-ran all 13 at a4cff90: all match.
- #408 toy-demo spacing and MBT hold (#387, design #416): only demo.
- #436 nearest-man formation slots and heading snap on a big turn (60 deg): every run except pathbench (100-seed walk-backs 9,126 to 6,140; slice 40/60; snapshot format version 5). Lead re-ran all 13 at 4f832ee: all match.
- #419 formation heading follows the route, turns at most 90 deg/s (PO saw troops walk back and forth): every run with a moving squad (slice 100 seeds 37/63 to 42/58). Lead re-ran all 13 at 5028c1c: all match.
- #407 spawn heading toward the enemy: map runs, AI, slice, delegate (snapshot format version 4).
- #389 one launcher per AT team, SACLOS light ATGM, softer top row: every `--data` run (100-seed slice: MBT survival 446 to 592 s, wins 39/61 to 47/53). Lead re-ran all 13: all match.
- #366 vehicle damage by facing: every run except movement and pathbench (vehicle_damage joins contentHash; snapshot format version 3). Lead re-ran all 13 on the home server: all match.
- #357 AI second wave: AI vs AI and slice (it also bumped the snapshot format to version 2; see Saves).
- #339 slice balance pass: only the slice run.
- #335 building damage states: every run (new hashed state and data).
- #323 mortar smoke shell: every `--data` run (new hash inputs).
- #319 AI vehicle waits for its infantry: only AI vs AI.
- #306 map props: every map run.

Saves (#265, PR #351): `simcli --snapshot-at TICK` saves and reloads mid-run and must end on the same hash; the
`simcli_snapshot_*` ctests check this. Snapshot format version 7 (#460).

`M` = `--seed 1 --data data --map-file data/maps/greybox_01/map.json --scenario` (so
`$M demo` is the workflow's `MAP` array).

| Run | Command | Hash | Since |
| --- | --- | --- | --- |
| movement | `simcli --seed 1 --squads 250 --size 8 --ticks 2400` | `b24a0d3b8a47a760` | #445 |
| armed | `simcli --seed 1 --squads 250 --ticks 2400 --map 2000 --data data` | `789f2335a9fa28d9` | #445 |
| pathbench | `pathbench --size 512 --queries 50 --seed 1` (result hash) | `19d95e23d212954e` | #156 |
| demo | `simcli --seed 1 --ticks 2400 --data data --demo 1` (same in UE) | `9738c931a729888a` | #445 |
| map 01 | `simcli $M demo --ticks 2400` | `1cec34f3bf8ed12b` | #445 |
| map 01 battle | `simcli $M demo --ticks 4800 --advance-to 512,520` | `9eb9e6b6893d7004` | #445 |
| hold_wall | `simcli $M hold_wall --ticks 9600 --advance-to 620,428` | `ae2f60fef67f64fb` | #445 |
| mortar duel | `simcli --seed 1 --data data --duel 1 --ticks 2400` | `2169509d09b76b51` | #445 |
| smoke | `simcli $M demo --ticks 4800 --advance-to 512,520 --smoke-at 600` | `2e0885af5542095a` | #445 |
| AI vs AI | `simcli $M demo --ticks 36000 --ai 0,1` | `5e918ce3330a4d76` | #445 |
| village garrison | `simcli --seed 1 --data data --map-file data/maps/greybox_01/map.json --village 2 --ticks 9600` (sends Garrison) | `d4c02744521da819` | #445 |
| slice | `simcli $M slice --ticks 36000 --ai 0,1` (M5 slice, #322) | `4f700c6d099ce132` | #460 |
| delegate | `simcli $M demo --ticks 6000 --ai 1 --delegate 0:1,2,4,6:village` (#317; the flag came with PR #346) | `e5fc3e566c4bd861` | #445 |

## Log
### 2026-12-08 (session 5f: AI opponent, smoke, HE; visuals next)
- **PO direction:** the game still looks like a debug view (flat ground, no lighting, mannequins, debug shot
  lines). The Unreal lane now works visuals back to back: lit landscape, sky, haze (#221) -> map dressing (#222)
  -> combat effects (#223) -> models (#43). Design writes the specs that feed them (#244 dressing, #245 VFX).
  The Unreal lane builds terrain as a runtime mesh from the sim grid (not a baked Landscape), so heights always
  match the sim; Lumen support on that mesh is to be verified in #221.
- **Merged:** smoke S1 (#216), opponent commander AI (#229) with AI vs AI in CI (#238), direct HE for tank guns
  and grenade launchers (#239), take-cover guess toward the enemy start zone and no walking over walls/hedges to
  reach cover (#241, fixes the men-over-the-wall seen in #211), fog of war (#232), garrison design (#220) and its
  validator (#236), buildings in World (#247; hashes the `garrison` rules, so eight reference hashes
  moved), AI balance review (#243: 20 seeds ADC 10 / EDP 9 / 1 draw; tank support-by-fire intended).
- **Fab/Megascans licence (#39):** summary terms allow commercial use and sharing via a private repository; still
  unconfirmed whether Megascans stay free. CC0 only until checked.
- **Lane permission note:** a design lane's session was refused `gh pr merge` on a doc-only PR; the PO approved the
  lead merging it (#246), and standing: the lead merges any lane PR a lane cannot (APPROVE or doc-only skip,
  all checks green).
- **Lanes run headless from 2026-12-08 (PO request):** `claude -p --worktree <lane>-<N> --agent <lane>
  --permission-mode auto "<prompt>"`, started by the lead as a background task, logging to `D:/build/lanes/`. Each
  exit notifies the lead, which reviews, merges or rules, and launches the next issue. A `claude --bg` lane sat
  blocked for 6 h on a permission prompt; `-p` cannot wait for one. **PO actions:** (1) update CLAUDE.md's lane
  command from `claude --bg` to the line above (lead may not edit CLAUDE.md); (2) run `claude setup-token` before
  the sign-in expires (2026-12-11..14), or the headless lanes stop.
- **Lead config changes pending (need the PO present):** PR #251 adds a committed `.claude/settings.json` so lanes
  can self-merge, plus a CLAUDE.md note. Editing `.claude/**` or `CLAUDE.md` always raises a permission prompt,
  so the review's last fix (also deny `gh pr merge -R`) waits until the PO is at the keyboard. Never edit these
  files in an unattended session.
- **PO taste calls added:** garrison capacity 40 m²/man (house ~ squad + MG team), garrison cover hit 0.4 /
  block 0.6 (HMG goes through), 0.5 s per man at the door.
### 2026-12-07 (session 5e: playable grey-box, M1 reached)
- **M1 playable grey-box reached:** map 01 in Unreal with selection, orders (paces, fire modes, Engage, Face,
  Fall back), A* paths, cover, suppression, soldiers taking cover when their squad halts (#182), mortar fire
  missions with HE blast (#202), smoke that blocks sight (#216), and the victory HUD (tickets, points, clock).
  Launch: `UnrealEditor.exe Contention.uproject /Game/Maps/Battle -game -windowed -ContentionBattle`
  (`-ContentionAdvanceTo=512,520` starts the fight; `slomo 5`; `Contention.Overlay`).
- **Cover finding resolved:** hold_wall now shows cover hits (8 on seed 1; over 10 seeds 75 vs 109 dead).
- **Found in play (#211):** in hold_wall some squads stay "moving" long after advance-to, and some men take
  cover on the enemy side of the wall. Sim lane triaging.
- **Designed:** opponent commander AI (`docs/design/opponent-ai.md`): reads only its side's spotted knowledge,
  emits ordinary commands, own RNG. Sim core #207 next, then Unreal switches #209.
- **Lead rulings:** broken run uses Normal pace; sticky pace kept after rally; ContactHalt keeps Engage focus;
  `take_cover` in contentHash; T-ORD-8 = 250 ticks; Face keeps a fire mission and resets set-up; interim HE vs
  vehicle armour step until vehicle damage §8 (#149).
- **Housekeeping:** lane cleanup stops ~40 leftover UnrealBuildTool `dotnet` servers per Unreal lane. One old
  worktree folder (`.claude/worktrees/sim-120`) stays locked by no visible process (likely antivirus); harmless.
- **PO taste calls pending:** broken-squad rule (default B); tank pivot 20°/s; vehicle front arc ±40°; brew-up
  crew survival 0.25; 9-damage one-hit vehicle kills; HUD tracer 40 m, ghosts 120 s, half-squad rule;
  defeat/draw banner wording; fire mission ~30 s; friendly fire on; artillery minimum range 1.5 km; broken
  squads cannot throw smoke; AI village-capture bound 12,000 ticks (hand estimate, #207 will measure);
  antivirus exclusions for `simcore\build` and `.claude\worktrees` (not changed without your OK); combat VFX:
  no gore, tracer colour by heritage (not a faction cue), MG tracer every 2nd shot (#256); design-bible
  supplement P1 globe as camera-transitioned scene vs seamless, P2 slice first vs handover spike now, P3 UI
  accents (`docs/architecture/proposals/`, #260); P1 decided by the PO: Total War model, ADR-0011. ADR-0011
  defaults: turn-based campaign, engineers dig in battle, campaign map look, campaign "build" scope. Props
  (#272): cars heavy cover, high seat cosmetic, marsh reeds deferred. Campaign battles (#280 §16): one map per
  region, rout below 25%, 2-min hold of key posts, prep tiers by turns held, intel ghosts 20-80%, reinforcements
  at march speed, artillery always off-map, 1 killed : 3 wounded, raiders left on the map captured,
  auto-resolve defender ×1.75. Damage (#290): no eviction when room shrinks, collapse kills 0.2/0.5, tank HE 20
  points (7 rounds ruin a house). Dischargers: AT trigger only, no hit trigger (#301). AI tank arrives with its
  attack, not ahead (#312). Map 01 nominal anchor 52.0N 20.0E (#304). T-AI-12: ADC 7 wins, exactly on bound 2.
### 2026-12-07 (session 5d: combat core on map 01)
- **Combat core built on map 01:** map loader (#114), directional cover (#124), suppression/pinned/broken (#142),
  A* path following with MoveFailed (#156), HUD read API (#158). Unreal draws map 01 and the east-west mirror is
  fixed (#147; farm SW, ridge NE checked on screenshots). Validators: formations (#110), victory (#134), vehicle
  damage (#153). CI now compares six runs across platforms (#165).
- **Finding (#131):** a 410-shot map-01 battle has **zero cover hits**: soldiers halt on their formation slot
  and never seek cover, so walls and buildings barely matter. Design #159 (cover-seeking) running; this is the
  biggest realism gap.
- **Design added:** orders (normal/fast/careful, fire modes, Engage, Face, Fall back), control-mode victory
  (farm/village/ridge, 300 tickets), player HUD, vehicle damage by facing, vehicle clearance in narrow gaps.
- **Lead rulings:** broken squads default to option B "steer the run" (orders.md §6.2; PO may change);
  #131's acceptance amended to CoverHit via unit tests until cover-seeking exists.
- **PO taste calls pending:** broken-squad rule (default B above); tank pivot 20°/s; vehicle front arc ±40°;
  brew-up crew survival 0.25; one penetrating 9-damage hit kills vehicles with hp ≤ 9; HUD tracer clip 40 m,
  ghosts 120 s, squad state shown when half or more are in it.
### 2026-12-07 (session 5c: lanes running)
- **Merged since #74:** #86 kinematic vehicle movement (closes #13), #89 grey-box map 01 as data (closes #73),
  #88 combat-rules validator (closes #82), #94 selection and orders (closes #11; WASD pans, X stops),
  #93 map 01 validator (closes #92), #99 vehicle chassis data (closes #79; placeholder values),
  #100 AndroidFileServer plugin off (closes #80; no more SecurityToken in `DefaultEngine.ini`),
  #103 LOS + spotting on the gameplay grid (closes #83). Hashes in the determinism row.
- **Lead rulings:** formation spacing 5/5/4 m; design data may merge before its validator, but the validator
  merges before any sim code reads that data (#102 for `formations.csv`); T-SPOT-2 tests the intent and design
  fixes the spec (#101); the sim lane owns the `SimCore_*.cpp` wrappers.
- **GitHub Actions outage** lost some PR events; close + reopen re-triggers the checks.
- **Housekeeping:** finished lane sessions are stopped with `claude stop <id>` before their worktree folders are
  removed (the folders stay locked while the session lives).
- **PO taste calls pending:** broken squads ignoring orders while they fall back (`combat.md` §4.4); tank pivot
  slowed from 30 to 20°/s.
### 2026-12-07 (session 5b: sim in Unreal, lanes)
- **Sim bridge merged (#69, closes #3):** `UContentionSimSubsystem` steps simcore at 20 Hz; `AContentionBattleView`
  draws it with placeholder mannequins, block tanks and debug tracers. Hash parity with simcli. Map built by script:
  `tools/unreal/setup_battle_map.py` (needs `CONTENTION_CC0`). Template mannequins/weapons copied into `Content/`
  (Perforce). `-ContentionSeconds=N` logs real fps; `-ContentionCapture=DIR` saves frames (slow: ~5 fps).
- **PO feedback:** the visual is a placeholder grey-box with nothing to playtest yet; aim is a *playable grey-box*
  (orders, cover, LOS, suppression on a blocked-out map) before more art. No abstract replay pages; show it in game.
- **Lanes (#71, closes #70):** work now runs as parallel background sessions (sim, unreal, design) plus a lead;
  rules in `CLAUDE.md` "Lanes", role files in `.claude/agents/`. Merged: #77 squad formations (closes #9; leader + slots, line/wedge/column; follow-ups #75, #76). Running: `design-72`
  (#72 LOS/cover/suppression rules, PR #78), `unreal-10` (#10 RTS camera), `sim-13` (#13 vehicle movement).
  Also merged: #78 LOS/spotting/cover/suppression rules (closes #72; `docs/design/combat.md` §1-5,
  `data/combat_rules.json`; sim work queued as #83 LOS -> #84 cover -> #85 suppression after the validator #82),
  #81 RTS camera (closes #10; WASD/QE/wheel/F). Open: #86 vehicle movement (#13; demo hash becomes
  `ff35178d2133511d`), #88 combat-rules validator (#82). Running: `design-73` (#73 grey-box map),
  `unreal-11` (#11 selection and orders; Stop = X, WASD pans).
- **Lane incident:** all background sessions died at once around a `claude rm` call; restarted. Lessons in
  `CLAUDE.md` "Lanes" (junction-safe worktree removal, role memory now user-scoped).
- **PO taste call pending:** should broken squads ignore player orders while they fall back (`combat.md` §4.4)?
### 2026-12-07 (session 5: art direction, hybrid pipeline proof)
- **PO direction:** the GPT concept frames set the *realism level* only (not HUD, economy or objectives);
  **free only**; build our own models, textures and sounds. Six factions from the PO's guide (ADC, EDP, PSA, SCU,
  DSA, IOF). **Re-baselined** (#43 part): `data/factions.json` v2, unit ids re-prefixed, `docs/design/factions.md` v2; Valdorian and Sable kept as non-playable forces in the setting.
- **Image generation works from here:** `codex exec -m gpt-6.2-sol` on the PO's ChatGPT account (recipe in
  Claude's memory; Codex CLI >= 0.174). Generated images live in `D:\Tools\gen` and `D:\Tools\refs`, never in git.
- **Hybrid pipeline proven (#52):** a facade spec draws an exact layout -> GPT repaints it photoreal on the same
  grid -> `facade_grid.check` confirms the painted joints (1-2 px off) -> Blender builds the block from the spec
  and maps the painting panel by panel. Street look-dev (`tools/art/buildings/street_scene.py`): intact + ruined
  blocks, CC0 ground with puddles, Poly Haven props, self-grown bare trees (`tools/art/vegetation/bare_tree.py`).
  Facades read real at street level; the gap to the concept frame is scene density (cables, walls, smoke,
  clutter, haze, broken edges with rebar), which is UE-side work (#39).
- Merged #47 (fetch_cc0 hardening), #49 (soldier prototype tooling + self-built decision), #51 (Poly Haven fetcher).
- **Damage states (#58, #60 → #59, #61):** blown-out openings show a room backdrop; ruined blocks get ragged slab
  edges, drooping rebar and a rust material. Follow-up nit #62.
- **Faction roster pass 1 (#63, part of #43):** 96 units (14 core roles + signature units per faction), 27 weapons,
  new `role` column, `sam` weapon kind, unarmed units allowed, and `validate.py` enforces core-role coverage.
  Each faction has a naming theme (`docs/design/factions.md`). Stats are a first pass; #12 (direct fire) retunes them.
  Not modelled yet: sensors, helicopter insertion, jamming radius, HQ aura, supply.
- **M1 sim:** basic direct fire from data (#65, closes #12): typed spawns, target acquisition, range-based hit rolls,
  penetration vs armour, two-phase damage, Shot/Hit/Kill events; armed reference battle in simcli and in the CI
  cross-platform hash check (2,073 armed soldiers: 1.25 ms/tick worst case). Rules: `docs/design/combat.md`.
  Terrain rules from `data/terrain.csv` + `data/mobility.csv` (#66, closes #20). clang-format 22.1.3 enforced on
  simcore in CI (#67, closes #18).
- **Next:** #43 remaining (one soldier and one vehicle per faction in UE, art ADR), #39 UE street with haze, cables
  and clutter, M1 sim work (#13 vehicle movement, #9 formations, #27 HPA*; suppression and LOS after that). Tech debt: #45, #46, #48, #53, #55, #57, #62.
- **PO housekeeping:** stray test PNGs in `C:\build` can be deleted.
### 2026-12-06 (session 4: after the server crash)
- **Server hard reset at 14:19, cause found.** BIOS 4003 flashed (microcode 0x10E -> 0x133, ME 16.1.40.2765),
  verified from Windows. Separately: Cycles **GPU** rendering of volumes (smoke/fire) on the 2080 Ti fails with
  "illegal address" on CUDA and OptiX and resets the NVIDIA driver (nvlddmkm 13/153). The same signature appeared
  6 min before the hard reset. `tools/lookdev` now renders on **CPU** by default (~2.5-4 min a 1080p frame);
  26 min of CPU batch rendering ran with no faults.
- **Look bible (#36):** scripted Blender scene from the Sochaczew extract, staging (two fireteams, breaches,
  burnt car, craters, fire, smoke), 5 moods x 2 shots, `docs/art/look-bible.md`, and a comparison page
  for the PO (artifact "Contention look bible").
- **Merged #38** (look bible v0 + Blender tooling; #36 closed). **PO verdict:** the bible is fine, but the renders
  are not realistic enough. **Decision:** photoreal, scan-based assets, mock-ups built in **UE 5.8** with free
  Fab/Megascans assets (Perforce only) → **#39**. The Blender path is kept as tooling but is no longer the look target.
- Look-dev bugs found with test renders: a volume box coplanar with the ground made grass render white
  (found by elimination); the HDRIs differ 8x in brightness (now measured); haze absorbed 97% of the golden-hour
  sun; night lights were 100x too bright; rubble looked like paving; smoke was a solid pillar.

### 2026-12-06 (session 3)
- **Bandwidth:** UE downloads saturated the PO's ~35 Mbit/s line. All bulk downloads on the home
  server now go through a local throttle proxy (`D:\UE\tools\throttle_proxy.py`, 127.0.0.1:3128:
  1 MB/s by day, 2.5 MB/s 03:00–07:00). Use `HTTPS_PROXY=http://127.0.0.1:3128` for any big fetch.
- UE 5.8.4 built from source (shallow clone of the release tag; GitDependencies without
  Mac/iOS/Android/Linux). Setup.bat's git hooks deliberately **not** installed (they would re-run
  GitDependencies outside the cap).
- Merged #26 (review incremental diff scoped to PR files; actions pinned by SHA; `action-pins` check),
  #28 (A*), #31 + #32 (terrain pipeline parts 1–2).
- **PO visual direction** (mock-up feedback): angled camera, not top-down; realistic, detailed,
  atmospheric; layouts modelled on real places (main/back roads, gardens, fences, walls, lamps,
  woods, high-rises, shops, alleys) but generic, no landmarks; free assets only for now; buildings
  must never sit across roads.
- Preview bug: polygon layers were mirrored north-south against line layers; the PO spotted it,
  fixed (renderer only; the extracted data was right).
- Overpass API is often at capacity: the tools back off and retry; expect a few minutes per area.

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
0. Lanes (see the M1 rows above): playable grey-box first (map 01 in sim and UE, LOS/cover/suppression,
   orders, debug overlays), then art. The list below predates the lanes and is kept for the art track.
1. Claude: **#462 look proof** (self-built, replacing the scanned-asset route of #39), with **#461** off-screen captures first.
2. Claude: **spike #33**: seamless globe-to-street world (Europe/Russia), free data, multi-scale
   sim, destructible generated buildings → `docs/research/08-globe-to-street.md` + draft ADR for the
   PO. The map-source decision (real blueprints vs a style-learning generator) waits on it.
3. Claude: terrain part 3 (#30): elevation, rasterise to CGRD, simcore loader; then a graybox in
   Unreal from the chosen town with free assets.
4. Claude: HPA* (#27), terrain rules from data (#20).
5. PO: gaming PC Parts A + C (P4V → `GHASSTSERVERV2:1666`, user `luke`).

## Blockers / questions for PO
- **#39:** you'll need to claim the free scanned-asset packs in Fab (Claude will write click-by-click steps once the
  licence terms are checked). The slice mood is assumed to be overcast unless you say otherwise.
- **GPU volume fault on the server:** try a newer NVIDIA driver or a minimal GPU volume test? Untested
  idea: the coplanar volume boundary (now fixed) may have caused it. Until you say so, GPU rendering stays off.
- Home server reboot still pending from the VS install (not needed for builds; PO's call).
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
