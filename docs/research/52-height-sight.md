# 52. Height in line of sight: ground, eye heights, cost (#1317)

Background for `docs/design/height-sight.md`: what real ground does to sight, the heights the rule uses, and a
prototype measured on `main` a35811a (2026-12-21). The expected values of the design's worked examples and tests are
reproduced by `52-height-sight-examples.py` in this folder.

## 1. What the ground does (the tactics the rule must produce)
- **Dead ground** is ground an observer cannot see from where he is because the ground in between rises above his
  line of sight. A defender must watch it or patrol it; an attacker uses it to close.
- **Convex slopes hide their foot.** The *military crest* is "the highest contour of elevation from which the base
  of its slope can be seen without defilade": the shoulder of a hill, below the topographic crest, from which
  observation and direct fire reach down to the bottom. A man on the very top of a rounded hill sees less of its
  slope than a man part-way down. Observation posts are put there when the main position is on the reverse slope.
- **Reverse slope defence.** The defender sits on the side of the high ground away from the attacker, out of the
  attacker's sight and direct fire, and fights him as he comes over the crest, where he is silhouetted and close.
  The attacker's long-range weapons and observed artillery cannot reach the defender until then.
- **Hull-down.** A tank behind a crest shows only its turret: it can see and fire, and presents a smaller target
  with its thickest armour.

The design's ridge example (§8.2) shows all three with map 01's ridge shape: from the crest of an 8 m, 320 m wide
parabolic ridge a crouched man sees 100 m down the slope and not its foot; 60 m down the forward slope he sees the
foot and the flat beyond; and a tank 200 m out on the flat sees a standing man no further than 20 m behind the top.

Sources (secondary; the field-manual wording itself was not opened):
- Military crest: https://en.wikipedia.org/wiki/Military_crest (citing the US Army's FM 101-5-1), and the Canadian
  Soldiers glossary, https://www.canadiansoldiers.com/glossary/glossaryh.htm ("the shoulder of a hill or ridge
  rather than its topographic or actual crest").
- Older US Army topographical terms: https://etc.usf.edu/clipart/56100/56115/56115_milit_topog.htm.
- Reverse slope defence: https://en.wikipedia.org/wiki/Reverse_slope.

## 2. Eye heights of a man
- **Standing:** anthropometric surveys put the mean standing eye height of adult men at about 1.63–1.64 m (eye
  height standing: floor to the outer corner of the eye, standing erect; e.g. the table in
  https://pmc.ncbi.nlm.nih.gov/articles/PMC7767597). The design uses **1.6 m**.
- **Kneeling or crouched, prone:** no survey value was found in the time given; the design's **1.1 m** (a kneeling
  man's eye, about two thirds of his standing eye height) and **0.4 m** (a man lying behind a rifle, propped on his
  elbows) are estimates, chosen to make three clearly different heights. They are game numbers, and the rule's
  feel depends more on their order and spacing than on the centimetres.
- One height is used both for the eye and for the point that must be seen. A man is seen when his eyes would be,
  so a crest that hides him to the brow hides him (the design's §2.1 "realism vs fun").

## 3. Vehicle heights
Published overall heights of current vehicles (to the turret or hull roof, without antennas and remote weapon
stations) are roughly: main battle tanks 2.2–2.5 m; tracked infantry fighting vehicles 2.4–3.0 m; wheeled 8×8
armoured personnel carriers 2.3–2.7 m; military trucks 2.9–3.4 m to the cab roof (the driver's eye about 2.3–2.6
m); self-propelled guns 3.0–3.3 m; tracked air defence vehicles 2.6–3.0 m with their radar stowed. The sights sit at
or just below the roof. The design takes `sight_m` a little below the roof (MBT 2.4, IFV 2.6, APC 2.3, truck 2.5,
artillery 2.3, AA 2.6) and `hull_m` as the hull deck (MBT 1.6, IFV 1.9, APC 1.9, truck 2.0, artillery 1.8, AA 1.9).
These are approximations for fictional vehicles (ADR-0008), in the right order and within a few decimetres.

## 4. The prototype
A scratch copy of `simcore` with scratch scripts, kept outside the repo (the design lane's scratch folder for
#1317: a setup script, a patch script, a timing script, a reference-run script, the slice soak and an oracle tool
linked against the patched simcore). The patch adds the relief test of the
design's §2.2 to `losOpacity`, the stance and class heights of §2.1, the height pairs of §2.4 at every call site,
and environment switches: `HLOS=1` turns the test on (off: every reference run returns `main`'s value, checked for
all 14 simcli runs); `HSHADOW=1` computes the test on every cell and ignores its result (a cost upper bound with the
same battle); `HSTAT=1` counts rays and cells. Its heights are the design's. It differs from the final design in
small ways that a cold read of the spec found after the measurements: no hull-down (design §6) and no `Hmax`
shortcut (§5); the open-crossing test's `coverRank` and the casualty crawl and drag read crouched (the design:
standing and prone, §2.4); a broken squad's men count by their ordered pace (the design: fast); and the cue's
projected posture was not projected. The figures below are the prototype's; S-HLOS-1 (#1323) re-measures the
slice on the final rule.

### 4.1 Cost
The timing script: slice (`--scenario slice --ticks 36000 --ai 0,1`) and the Brodek Vale advance
(`--scenario valley --ticks 6000 --advance-to 510,512`), seeds 1–4, two repetitions, the three builds interleaved,
one run at a time; simcli's own "ms/tick".

| Run | build | mean ms/tick | median | LOS calls (4 seeds) | cells walked per call |
| --- | --- | --- | --- | --- | --- |
| slice | main (2D) | 0.2525 | 0.2170 | | |
| slice | test on every ray, result ignored | 0.3235 | 0.2935 | 16,791,791 | 160.3 |
| slice | rule on | 0.2757 | 0.2225 | 17,298,247 | 135.8 |
| Vale advance | main (2D) | 0.5824 | 0.4865 | | |
| Vale advance | test on every ray, result ignored | 0.7174 | 0.6080 | 5,271,238 | 218.7 |
| Vale advance | rule on | 0.5663 | 0.4420 | 4,388,882 | 201.6 |

The shadow build costs +28 % (slice) and +23 % (Vale), about 4 ns per cell walked. With the rule on, relief-blocked
rays stop early: 2.9 % of the slice's rays and 8.2 % of the Vale's are relief-blocked, and the Vale fight is cheaper
than in 2D (it is also a different battle). Every figure is far inside the 50 ms tick; no cache was tried because
none is needed.

### 4.2 How much ground hides (the oracle's `pairs` mode)
20,000 random pairs per row, 50–400 m apart, both ends anywhere on the map; the share of pairs that the 2D rule
leaves clear and the relief blocks (the design's §9.2 table). 2D blocks 59.0 % of map 01's pairs and 66.1 % of the
Vale's (woods, hedges, buildings). Lying flat matters most on the Vale: 39 % of the clear lines between two prone
men are hidden by its ground.

### 4.3 The crossing lane (the oracle's `line` mode)
From the crossing tank at (900, 680) (ground 7.52 m, sights 2.4 m above it) to the main road at x = 513, sampled
every metre from y = 600 to 760, 2D and with relief:

| Target height | 2D: seen at y | With relief: seen at y |
| --- | --- | --- |
| any | 620–657, 664–741, 750–751 (woods and hedges hide the rest) | |
| APC 2.3 m | | 620–637, 670–671, 678–681, 686–689, 696–697 |
| standing 1.6 m | | 620–627 |
| crouched 1.1 m | | 620–621 |
| prone 0.4 m | | none |

The ridge's west end, between the tank and the road, hides the lane. In the game today the player sees that ridge
drawn (map 01's ground is the sim's heights) and the tank still shoots through it.

### 4.4 Reference runs
The reference-run script: the 14 simcli runs of `docs/determinism-runs.md` with `main`'s data, `main`'s binary against the
prototype with the rule on. The prototype has no data block, so these are play changes only (the design's §10
adds the content-hash move).

| Run | main | rule on | relief-blocked rays / LOS calls | dead ADC:EDP, main → rule on |
| --- | --- | --- | --- | --- |
| movement | `dc884321ebf1f2ee` | same | 0 / 0 | |
| armed | `e721f8d926df5fea` | same | 0 / 331,011 | 793:674 both |
| demo | `dee99ee5143e4370` | same | 0 / 14,912 | 29:38 both |
| map 01 | `ff5b3faced7ce213` | same | 0 / 0 | 0:0 |
| map 01 battle | `21d69923383f2462` | `517e92f3b74ff51c` | 43,135 / 635,660 | 2:36 → 37:1 |
| hold_wall | `c583294f0b130296` | `38c0104cb588715a` | 54,948 / 514,399 | 0:25 → 0:22 |
| mortar duel | `600bbec45db95598` | same | 0 / 160,012 | 9:5 both |
| smoke | `bcec30e5ecf4768b` | `e361ef9f06933414` | 43,095 / 635,583 | 2:36 → 37:1 |
| AI vs AI | `8c78f3719cdab2fa` | `b8feccbaef8f0450` | 47,316 / 2,509,726 | 24:31 → 40:28 |
| village garrison | `db38bfc5a242d5c6` | `c5be206867e2afe6` | 190,868 / 373,850 | 16:20 → 16:14 |
| slice | `10cc8d939d4da23d` | `34ce9cfc4a0f40a3` | 106,833 / 5,148,239 | 49:57 → 38:62 |
| delegate | `4f0371c3d075e9b6` | `5cab679f5acd7dad` | 29,126 / 239,350 | 16:9 → 14:13 |
| breach | `49c1e5a57e2b9c17` | same | 3,840 / 8,059 | 0:0 |
| crossing | `bff32b17f7a2b304` | same | 68,441 / 68,441 | 4:0 both |

### 4.5 The slice
The slice AI against AI over seeds 1–1,800 (`--seed N --data data --map-file data/maps/greybox_01/map.json
--scenario slice --ticks 36000 --ai 0,1`), `main` a35811a against the prototype (rule on); all 1,800 games decided
in both:

| Build | ADC wins | EDP wins | ADC % of decided (95 %) | seeds 1–600 / 601–1,200 / 1,201–1,800 | median end | mean dead ADC / EDP |
| --- | --- | --- | --- | --- | --- | --- |
| `main` (2D) | 838 | 962 | 46.6 (± 2.3) | 46.2 / 45.8 / 47.7 | 15.8 min | 53.8 / 51.2 |
| height in sight | 830 | 970 | 46.1 (± 2.3) | 46.3 / 46.8 / 45.2 | 15.7 min | 53.6 / 51.3 |

Every hash changes and 742 of 1,800 winners flip, but the share moves 0.4 points, well inside the noise: the rule
re-rolls the slice's battles and does not tilt them. (`main`'s 46.6 % is the figure `docs/determinism-runs.md`
records for these seeds after #1212.)

## 5. What it means for the design
- The cost is small enough that the rule needs no cache; the `Hmax` shortcut (design §5) makes flat maps free.
- The slice's balance is not a reason to hold the rule back or to pair it with a lever (4.5).
- Map 01's one ridge already changes fights on its flanks; the crossing test sits on that ridge and must move.
- The Vale is where height matters most, and where the drawn ground and the sim's ground disagree (#944): fix that
  before any Vale scenario plays with height in sight.
