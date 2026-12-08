# Determinism reference runs

*Moved out of STATUS.md (#474). The lead updates this file after hash-changing merges.*

`main` requires PR branches to be up to date before merging (strict status checks, set 2026-12-08 after two green PRs combined into a red main, #404). A PR whose base moved must update and pass review and CI again.

CI runs each on Linux and Windows and fails if the two differ; it does not assert these values. The lead
re-runs them on the home server after hash-changing merges. Recent moves (each ablation restored the old values):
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
`simcli_snapshot_*` ctests check this. Snapshot format version 9 (#483).

`M` = `--seed 1 --data data --map-file data/maps/greybox_01/map.json --scenario` (so
`$M demo` is the workflow's `MAP` array).

| Run | Command | Hash | Since |
| --- | --- | --- | --- |
| movement | `simcli --seed 1 --squads 250 --size 8 --ticks 2400` | `b24a0d3b8a47a760` | #445 |
| armed | `simcli --seed 1 --squads 250 --ticks 2400 --map 2000 --data data` | `5ed9925f1ce8992d` | #481 |
| pathbench | `pathbench --size 512 --queries 50 --seed 1` (result hash) | `19d95e23d212954e` | #156 |
| demo | `simcli --seed 1 --ticks 2400 --data data --demo 1` (same in UE) | `71a775735b4167a8` | #481 |
| map 01 | `simcli $M demo --ticks 2400` | `18e5c4c8b7d636b9` | #481 |
| map 01 battle | `simcli $M demo --ticks 4800 --advance-to 512,520` | `0164cba22e55be9f` | #481 |
| hold_wall | `simcli $M hold_wall --ticks 9600 --advance-to 620,428` | `709a0f6a690476c7` | #481 |
| mortar duel | `simcli --seed 1 --data data --duel 1 --ticks 2400` | `99477786401de94f` | #481 |
| smoke | `simcli $M demo --ticks 4800 --advance-to 512,520 --smoke-at 600` | `8d344891280589cb` | #481 |
| AI vs AI | `simcli $M demo --ticks 36000 --ai 0,1` | `8a6c1e2f83de06c4` | #481 |
| village garrison | `simcli --seed 1 --data data --map-file data/maps/greybox_01/map.json --village 2 --ticks 9600` (sends Garrison) | `9251069a48a138d2` | #481 |
| slice | `simcli $M slice --ticks 36000 --ai 0,1` (M5 slice, #322) | `636be5499b30330b` | #481 |
| delegate | `simcli $M demo --ticks 6000 --ai 1 --delegate 0:1,2,4,6:village` (#317; the flag came with PR #346) | `f19d9f9fbcc43e1a` | #481 |
| breach | `simcli $M slice --breach 400,301 --ticks 4800` (#448, engineers.md 14.1; prints `breach dropped 0 placed 1 blasts 1 gaps 1 cells 3`) | `237dd79db3bacb5a` | #481 |
