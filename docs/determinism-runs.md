# Determinism reference runs

*Moved out of STATUS.md (#474). The lead updates this file after hash-changing merges.*

`main` requires PR branches to be up to date before merging (strict status checks, set 2026-12-08 after two green PRs combined into a red main, #404). A PR whose base moved must update and pass review and CI again.

CI runs each on Linux and Windows and fails if the two differ; it does not assert these values. The lead
re-runs them on the home server after hash-changing merges. Recent moves (each ablation restored the old values):
- #704 map 01 village density (#696: 0-4 outbuildings per plot, a cottage and a small barn that can be garrisoned, off-square and kinked boundaries, hedge gaps, smaller vegetable beds, orchard blocks, pines; 139 trees): the nine map 01 runs. Slice seeds 1-1,800: ADC 45.4% to 51.1% of decided games (design lane's measurement, PR #701). Lead re-ran all 14 at 25a67b5: all match the PR's table; movement, armed, demo, mortar duel and pathbench unchanged.
  - Values before it: map 01 `3a62a9e9ee46088c`, map 01 battle `242d14789d086059`, hold_wall `582fd3d203eb75e1`, smoke `46a01b2894511612`, AI vs AI `379354c50fe5ada6`, village garrison `5ebb60c7e3392a4a`, slice `f2dd03f2cf79321b`, delegate `69e02a5b105d3a9a`, breach `ae4b8cd8f34ef9b3`.
- #689 map 01 plots (#682: garden fields, paths, plot hedges, 18 fence and 2 shed props, 12 fruit trees; four village fences removed): the nine map 01 runs (map 01, map 01 battle, hold_wall, smoke, AI vs AI, village garrison, slice, delegate, breach). Slice seeds 1-1,800: ADC 52.2% to 45.4% of decided games. Lead re-ran all 14 at 17335d0: all match the PR's table; movement, armed, demo, mortar duel and pathbench unchanged.
- #679 map 01 building outlines at real proportions (#667) with `garrison.m2_per_soldier` 40 to 24 and `building_damage.points_per_cell_floor` 1 to 2: every `--data` run (the rule numbers are hashed). Slice seeds 1-1,800: ADC 46.6% to 52.2%. Lead re-ran all 14 at 7f80267: all match; movement and pathbench unchanged. Values at that commit, where #689 moved them again: map 01 `bb80447f5dccc2ba`, map 01 battle `b02446bdf2637e0e`, hold_wall `e24d5857c287bff7`, smoke `b09521930230c706`, AI vs AI `fb2277c0f6c9d29f`, village garrison `8d81b12459e261cc`, slice `326699a705456e66`, delegate `801356b79a6e6ed3`, breach `b5eb996b68c8f491`.
- #643 lone trees and felled trunks (#617): all 12 `--data` runs moved; movement and pathbench held. A data copy without the `tree` class returns all 12 old values (hash inputs; map 01 now has 111 trees). Slice seeds 1-300: ADC 48.0% to 48.7%, median end tick 21,340 to 21,320; trees fell in 113 games and 18 seeds play differently, all among those 113. Snapshot format 15 to 16. Lead re-ran all 14 at f1024a0: all match the sim lane.
- #638 destruction C, building faces, holed faces, the half that falls (#614): all 12 `--data` runs moved; movement and pathbench held. Hash inputs only: the PR's ablation (the removed content-hash terms back as constants, the faces hash off) returns all 12 old values with identical dead counts, and slice seeds 1-300 play identically (0 winner changes, same end ticks). Snapshot format 14 to 15. Lead re-ran all 14 at 4bf56d8: all match the sim lane.
- #631 destruction B, cells, lines, woods and craters (#613): 7 runs moved (map 01 battle, mortar duel, smoke, AI vs AI, village garrison, slice, breach); the other 7 held. Ablation in PR #631: with the hash term off and rules on, battle, duel, smoke, village and breach return to their old values (only the new table moves them); AI vs AI and slice change behaviour (craters are cover, tanks open lanes, walls wear). Snapshot format 13 to 14. Slice seeds 1-300: ADC 49.0% to 48.0%, median end tick 21,220 to 21,340. Lead re-ran all 14 at 31349ee: all match the sim lane.
- #623 destruction A, loader and prop states (#612): all 12 `--data` runs moved (the `destruction` block joins the content hash); movement and pathbench held. Ablation: a data copy with the block removed gives main's values on all 12 and the no-data run. Behaviour changes only in map 01 battle, smoke, AI vs AI and slice (struck and blasted cars); the other 8 move by content hash only. Snapshot format 12 to 13. Slice seeds 1-300: ADC 51.7% to 49.0% of decided games, median end tick 21,200 to 21,240, 1.43 prop state changes per game. Lead re-ran all 14 at 357b936: all match the sim lane.
- #569 broken squads and player orders, rule B (#121): 6 hashes moved (armed, demo, smoke, AI vs AI, village garrison, slice); the other 8 held. Slice seeds 1-100: 57/43 before and after. Snapshot format stays 12. Lead re-ran all 14 at 639ee4b: exactly the 6 the sim lane listed moved, and the values match.
- #560 vehicles keep out of cells they cannot pass (#547, #162): guard, back-off and MoveFailed, steering V2, corner speed V3, K-turn V4, brake before a K-turn, and the last-path-segment fix (the 7.4 / 6.6 m/s final-leg cap was a bug against vehicles.md 9.4). 12 hashes moved; movement and pathbench held. The sim lane's ablation: with every rule off and both hash terms off, all 14 give main 8e51610; with the rules on and the hash terms off, 5 runs change behaviour (map 01 battle, smoke, AI vs AI, slice, delegate). Snapshot format 11 to 12. Slice seeds 1-48: vehicle-ticks inside a blocked cell 142,869 to 0, failed moves 1 in 1 seed. Slice ADC share of decided games 48.3% to 52.1% (seeds 1-1,200; #539 re-measures). Lead re-ran all 14 at abd91c0: all match the sim lane.
- #552 vehicle path clearance, tight-cell cost V1, and map 01 gateways (#161): 12 hashes moved (the 9 map 01 runs by the grid fingerprint, the mortar duel because its open grid's edge cells became tight, armed and demo by the content hash only). Slice ADC 42.3% to 48.3% (1,200 seeds). Values in PR #552's body; superseded by #560 the same day.
- #540 vehicle cornering cap, `max_lateral_accel_ms2` (#98): 12 hashes moved, every `--data` run (new column in the content hash); the sim lane's ablation (PR #540 body, "cap on, hash term off" column) shows the other 7 move by content hash only, and the 5 that change behaviour are map 01 battle, smoke, AI vs AI, slice and delegate. Slice ADC share of decided games 45.1% to 42.3% (1,200 seeds; re-centring in #539). Lead re-ran all 14 at e85ea6c: all match the sim lane.
- #536 mortars against MBT top armour (#530, data only): 12 hashes moved, every `--data` run. Mortars 35.5% to 9.2% of MBT losses; slice ADC 45.6% to 45.1%. Values superseded by #540 the same day.
- #532 vehicle chassis and mobility from data (#97): 12 hashes moved; behaviour changed in map 01 battle, smoke, AI vs AI, slice and delegate (tracked turn 30 to 20 deg/s, wheeled accel 1.8 to 1.5 m/s^2), the other 7 by content hash only. Slice ADC 47.4% to 45.6%. Superseded by #536.
- #523 slice roster: EDP force 13 becomes an MG team (#506, data only): slice and breach moved; ADC 36.6% to 48.1% (1,800 seeds). Superseded by #532.
- #501 slice vehicle boxes off the main road (#492): data only, `scenario_slice.json`; slice and breach moved. Lead re-ran both with the pre-#501 scenario file on the same binary: slice `f468d0f7caa692a5`, breach `7913bc7d07341749` (the #505 values), so #501 alone moved them.
- #505 path snap nearest the leader, breadcrumbs reach back four waypoints (#174): 4 hashes moved (hold_wall, AI vs AI, village garrison, slice); breach and the other 9 held. Measured by the lead against a build of 81a17b0 (after #500, before #505).
- #500 crew bail-out as a squad (#150): 12 hashes moved, every `--data` run; movement and pathbench read no data and held. Snapshot format stays 11. Lead re-ran all 14 at 9745ad1 and at 81a17b0 to split #500, #505 and #501.
- #495 missile launch warning and discharger smoke reflex (#385): 3 hashes moved (map 01 battle, smoke, slice); snapshot format version 10 to 11. Ablation: with the one `warnOfMissile` call removed, every run and 100 slice + 100 AI-demo seeds return to their #494 values. Lead re-ran all 14 at 29c9660: all match the sim lane.
- #494 missile flight time, minimum range, smoke loses guidance (#384): 12 hashes moved, every `--data` run (content hash of the `missiles` block; behaviour changes only in demo, map 01 battle, smoke, AI vs AI and slice); movement and pathbench unchanged; snapshot format 9 to 10. Ablation: a data copy without the `missiles` block gives main's hash on all 13 simcli runs and 100 slice + 100 AI-demo seeds. Slice MBT median survival 182 s to 468 s (603 s after #495), wins 46/54 to 48/52.
- #483 AI engineers breach a held house (#449): no run moved (the 13 earlier runs, and the new breach run, all equal their #481 values); snapshot format version 8 to 9. Lead re-ran all 14, breach included, at b1656bc: all match.
- #481 Breach order (#448): 11 hashes moved, every earlier `--data` run (content hash and new hashed state). Movement and pathbench read no data and did not move; the breach run is new. With state and content hash ablated and section 8 (the charge carrier's rifle) off, the 11 moved runs give their pre-#481 hashes again; section 8 alone moves only the slice (dead 56:54 to 52:55; 100 seeds 50/50 to 46/54). Snapshot format version 8. New 14th run `breach` added to the cross-platform list.
- #471 formations from `data/formations.csv` (Part of #104): every `--data` run, 11 of the 13 (content hash; with the content hash ablated, the 1.5707964 rad vs 1.5708 rounding of 90 deg still changes 7 of the 12 simcli runs; dead counts identical; slice 100 seeds 49/51 to 50/50). Lead re-ran all 13 at 9806d21: all match the sim lane.
- #468 recon optics (#423): every `--data` run (content hash); only the slice changes behaviour (100 seeds 47/53 to 49/51). Ablation: `optics.units {}` restores all 12 simcli runs (pathbench reads no data) and 100 slice seeds.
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
`simcli_snapshot_*` ctests check this. Snapshot format version 12 (#560).

`M` = `--seed 1 --data data --map-file data/maps/greybox_01/map.json --scenario` (so
`$M demo` is the workflow's `MAP` array).

| Run | Command | Hash | Since |
| --- | --- | --- | --- |
| movement | `simcli --seed 1 --squads 250 --size 8 --ticks 2400` | `b24a0d3b8a47a760` | #445 |
| armed | `simcli --seed 1 --squads 250 --ticks 2400 --map 2000 --data data` | `6bd185dfacae334a` | #679 |
| pathbench | `pathbench --size 512 --queries 50 --seed 1` (result hash) | `19d95e23d212954e` | #156 |
| demo | `simcli --seed 1 --ticks 2400 --data data --demo 1` (same in UE) | `cc5221c141bd80a7` | #679 |
| map 01 | `simcli $M demo --ticks 2400` | `d34557ea0577943f` | #704 |
| map 01 battle | `simcli $M demo --ticks 4800 --advance-to 512,520` | `c45c48b05dc22bbe` | #704 |
| hold_wall | `simcli $M hold_wall --ticks 9600 --advance-to 620,428` | `a45c554c4539158d` | #704 |
| mortar duel | `simcli --seed 1 --data data --duel 1 --ticks 2400` | `29240ac58bb6398b` | #679 |
| smoke | `simcli $M demo --ticks 4800 --advance-to 512,520 --smoke-at 600` | `88be013de6d68ce0` | #704 |
| AI vs AI | `simcli $M demo --ticks 36000 --ai 0,1` | `1377dbc6f45307f1` | #704 |
| village garrison | `simcli --seed 1 --data data --map-file data/maps/greybox_01/map.json --village 2 --ticks 9600` (sends Garrison) | `974515e9e8a1b339` | #704 |
| slice | `simcli $M slice --ticks 36000 --ai 0,1` (M5 slice, #322) | `898127dab43453a0` | #704 |
| delegate | `simcli $M demo --ticks 6000 --ai 1 --delegate 0:1,2,4,6:village` (#317; the flag came with PR #346) | `e40d2503f359f56d` | #704 |
| breach | `simcli $M slice --breach 400,301 --ticks 4800` (#448, engineers.md 14.1; prints `breach dropped 0 placed 1 blasts 1 gaps 1 cells 3`) | `f886b78c125e3284` | #704 |
