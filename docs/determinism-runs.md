# Determinism reference runs

*Moved out of STATUS.md (#474). The lead updates this file after hash-changing merges.*

`main` requires PR branches to be up to date before merging (strict status checks, set 2026-12-08 after two green PRs combined into a red main, #404). A PR whose base moved must update and pass review and CI again.

CI runs each on Linux and Windows and fails if the two differ; it does not assert these values. The lead
re-runs them on the home server after hash-changing merges. Recent moves (each ablation restored the old values):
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
`simcli_snapshot_*` ctests check this. Snapshot format version 7 (#460).

`M` = `--seed 1 --data data --map-file data/maps/greybox_01/map.json --scenario` (so
`$M demo` is the workflow's `MAP` array).

| Run | Command | Hash | Since |
| --- | --- | --- | --- |
| movement | `simcli --seed 1 --squads 250 --size 8 --ticks 2400` | `b24a0d3b8a47a760` | #445 |
| armed | `simcli --seed 1 --squads 250 --ticks 2400 --map 2000 --data data` | `3a9c538f171e773f` | #471 |
| pathbench | `pathbench --size 512 --queries 50 --seed 1` (result hash) | `19d95e23d212954e` | #156 |
| demo | `simcli --seed 1 --ticks 2400 --data data --demo 1` (same in UE) | `8cb1cba7775a7c76` | #471 |
| map 01 | `simcli $M demo --ticks 2400` | `c8cceaeb3a976183` | #471 |
| map 01 battle | `simcli $M demo --ticks 4800 --advance-to 512,520` | `24079ee99c9cbead` | #471 |
| hold_wall | `simcli $M hold_wall --ticks 9600 --advance-to 620,428` | `eebade2bb2d0302b` | #471 |
| mortar duel | `simcli --seed 1 --data data --duel 1 --ticks 2400` | `6b70bee496c9e059` | #471 |
| smoke | `simcli $M demo --ticks 4800 --advance-to 512,520 --smoke-at 600` | `4c73aacff4fed96d` | #471 |
| AI vs AI | `simcli $M demo --ticks 36000 --ai 0,1` | `a6b83a6438e72796` | #471 |
| village garrison | `simcli --seed 1 --data data --map-file data/maps/greybox_01/map.json --village 2 --ticks 9600` (sends Garrison) | `c003f86909bc42dc` | #471 |
| slice | `simcli $M slice --ticks 36000 --ai 0,1` (M5 slice, #322) | `2a7fe24e4b20fea8` | #471 |
| delegate | `simcli $M demo --ticks 6000 --ai 1 --delegate 0:1,2,4,6:village` (#317; the flag came with PR #346) | `8ed49b61f3806b64` | #471 |
