# 46. Destruction v2: why each number (for `docs/design/destruction-v2.md`, #833)

*Sources, reasoning and the map 01 oracle behind damage-where-it-lands and ground deformation. v1's reasoning
(points, few states, model swaps; crater sizes; why only HE knocks houses down) is `37-destruction.md` and stays.*

## 0. The problem the playtest found
The PO, 2026-12-13 (`docs/playtests/2026-12-13-slice-demo.md`): "buildings turn into blocky buildings when they get
hit, not demolished versions". The sim already knew which face was hit (v1 `destruction.md` §8), but the engine drew
one mesh per whole-building state (#760, `SM_<id>_s<state>`), so a house hit twice by a tank on its east wall
changed everywhere at once. Two things were missing: **sim state at the scale a hit has** (a 2 m bay, a storey, a
2 m square of roof), and **a contract** that lets the art redraw only what changed. Codex, which builds the models,
said the same from the art side (`docs/art/claude-brief.md`, on Codex's branch `feature/757-benchmark-mcp`, not yet
on `main`, 2026-12-13): its house study supplies whole state
meshes; for local damage it asked for stable section ids, a building-local frame, cumulative state per section,
restore and reset.

## 1. Weapons against masonry
- **Shaped charges make small holes.** US Army urban doctrine treats light anti-armour rockets (LAW, AT4) as having
  "little effect" on buildings, and recoilless rounds punch holes "often too small to use as a loophole"; a 1975
  Army test fired LAW, Dragon and TOW into masonry and frame buildings ([FM 3-06.11 ch. 7][fm7]; [armystudyguide][asg];
  [GlobalSecurity, recoilless weapons][rcl]). Hence an RPG (`at_rocket`, 8 points) **holes** a section in one hit
  (worse cover at that window) but takes five to **breach** it (a gap a man passes).
- **Breaching masonry is hard; HE and charges do it.** FM 3-06.11 ch. 8 calls masonry and reinforced concrete walls
  "one of the most difficult breaching operations" and gives the standard breach hole as about 50 × 30 inches
  (1.27 × 0.76 m) ([FM 3-06.11 ch. 8][fm8]). Marines in Fallujah used the tank's main gun to blast large openings in
  house walls ([MCWP 3-12 draft ch. 9][mcwp]; [USMC History Division, Fallujah][usmcu]). So: tank HE (20) holes a bay
  with one round and breaches it with two; one breaching charge (60) breaches its bay and holes the two beside it.
- **Thresholds** (holed 8, breached 40) are the smallest round numbers that put those weapons in that order with
  the v1 matrix unchanged: 8 = one RPG or one 81 mm bomb; 40 = two tank rounds, five RPGs, fourteen 30 mm struck
  rounds, forty HMG struck rounds, one charge. Construction factors (`construction.md` §5.3) then make the church
  (60 cm, 50 % for bullet and shaped) need ten RPGs to breach a bay and the board walls of the barns three.

## 2. Roofs and floors
- **The roof stops the first bomb.** A point-detonating mortar fuze fires on the first hard surface it meets; tiles
  and battens are enough, so the burst is above the room, and the room below takes fragments through the ceiling.
  The second bomb through the same hole bursts in the room. We model that as × 0.5 on an intact 2 m roof cell
  (`roof.intact_burst_mult`) and × 1 once the cell is holed. One 81 mm bomb holes a cell (8 points); three open it.
- **A floor splits a blast.** Timber joists and boards stop most fragments of a burst on the floor above; × 0.3 per
  storey between (`floors.between_mult`) is a fun-first round number: the ground floor under a mortar attack is
  three times safer than the top floor, which is the real advice (go down, or get out) and gives the player a
  choice.
- **The top storey can go first.** v1 lost the upper floor only when the whole house reached `structural`. Shellfire
  on a roof wrecks the roof and the upper storey long before the ground floor walls go; a storey falls when its own
  points reach half its share of SP (`collapse_pct` 50). Five 81 mm bombs on a village house's roof take the upper
  storey; the house is still `light`.
- **Balance note:** the storey factor halves the first bomb's effect upstairs and cuts it to under a third
  downstairs. Mortars against a held house get weaker at first and stronger once the roof is open; T-DV2-14 measures
  it on the slice.

## 3. Hand grenades
- The US M67 fragmentation grenade: killing radius about 5 m, casualty radius about 15 m, thrown about 40 m by an
  average soldier ([FAS][fas]; [Wikipedia][m67]). Our `frag_grenade`: inner 3 m (f = 1), outer 10 m, throw 10-25 m:
  inside a room the walls hold the blast, so 10 m on one storey is "the room and the next one"; 25 m is a throw at a
  window you can hit, not the longest throw.
- **In the window:** 0.7 for the ground floor, 0.4 for the first floor: fun-first numbers; a ground-floor window is a
  large target at 10-25 m, a first-floor one is a lob. A grenade that misses drops at the foot of the wall and
  bursts outside, which is why the minimum throw is 10 m (from 5 m, a miss would hit the thrower about one throw in
  six: 0.3 out × f(3.5 m) 0.93 × halted 0.6).
- **No structural damage.** A grenade does not hole a brick wall; it breaks glass and furniture. The design keeps
  the outside of the house unchanged (`interior` flag) and adds no points.

## 4. Tanks and houses
Doctrine for tanks in towns pairs them with infantry and uses the main gun to open walls for the infantry
([MCWP 3-12 draft ch. 9][mcwp]; Gott, *Breaking the Mold: Tanks in the Cities*, CSI). Driving through a wall is the
cruder version; it is in the design because the PO asked for it and it is easy to read. Limits from the same
reasoning: only MBTs (an IFV is too light and too precious), only walls up to 40 cm (houses, not the church's 60
cm), and the tank stays outside (a tank in a house is immobilised and blind). The ram gives the same as two tank
rounds on a bay (40 points), over three bays at once, with the storey above holed.

## 5. Ground: craters and ruts
- **Crater depth:** `37-destruction.md` §3: a 155 mm crater 3-5 m across and 1-1.5 m deep, an 81 mm crater about 1 m
  across and a few tens of centimetres deep. A 2 m cell holds a crater's centre, so the cell's offset is the
  centre depth: −30 cm (`crater`) and −100 cm (`crater_large`); the bowl and the rim are drawn by the presentation.
- **Why the offset is kept out of the slope rule:** the grid's slope rule (`maps.md` §4, `rebuildCosts`) would read a
  1 m drop over a 2 m cell as a 50 % grade and shut the cell to wheels. The crater overlay already gives the crater's
  cost; counting it twice would make shelled ground impassable.
- **Ruts:** NATO's reference mobility model rates soft soil by the vehicle cone index for one pass and for fifty
  passes (VCI1, VCI50): soil that carries a vehicle once fails after many passes, and rut depth grows with load and
  pass count; tracked vehicles cross weaker soil than wheeled ones ([NATO STO TM-AVT-308 annex F][nrmm]; [DTIC
  AD0883199][dtic1]). Our rule: points per pass by mobility (wheeled 10, tracked 15: more weight, but tracks spread
  it, so tracks rut a little more per pass and are slowed less by ruts), scaled by terrain (field 100 %, marsh 150 %,
  road 0) and wetness (dry 25 %, wet 100 %, frozen 0). Thresholds 30 and 120: a farm track becomes "rutted" after a
  few trucks and "churned" after a column, which is what slows the next convoy.

## 6. Map 01 oracle
Rasterises map 01 by `maps.md` rule P, then builds facade cells (`buildings.md` §1), faces (`destruction.md` §8.1),
bays (`destruction-v2.md` §1) and the per-storey share FS. Save the block below as `oracle.py` and run it from the
repo root: `python oracle.py .` (it is not in the repo; this note is its home).

| b | id | cells | floors | facade | sections | roof cells | FS (one floor) | floor lost at | bays per face |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | farmhouse | 44 | 2 | 25 | 50 | 44 | 88 | 44 | 4 / 2 / 4 / 3 / 7 / 5 |
| 1 | farm_barn | 78 | 2 | 34 | 68 | 78 | 156 | 78 | 13 / 5 / 12 / 4 |
| 2 | farm_shed | 24 | 1 | 16 | 16 | 24 | 48 | - | 6 / 3 / 5 / 2 |
| 3 | village_house_1 | 36 | 2 | 23 | 46 | 36 | 72 | 36 | 10 / 3 / 5 / 0 / 4 / 1 |
| 4 | village_house_2 | 39 | 2 | 25 | 50 | 39 | 78 | 39 | 9 / 5 / 3 / 2 / 5 / 1 |
| 5 | village_church | 63 | 3 | 32 | 96 | 63 | 126 | 63 | 3 / 1 / 8 / 0 / 3 / 2 / 2 / 1 / 8 / 0 / 3 / 1 |
| 6 | village_house_3 | 45 | 2 | 27 | 54 | 45 | 90 | 45 | 5 / 5 / 9 / 2 / 4 / 2 |
| 7 | village_house_4 | 36 | 2 | 23 | 46 | 36 | 72 | 36 | 6 / 0 / 4 / 2 / 9 / 2 |
| 8 | village_shop | 51 | 2 | 27 | 54 | 51 | 102 | 51 | 5 / 2 / 4 / 3 / 8 / 5 |
| 9 | village_house_5 | 37 | 2 | 24 | 48 | 37 | 74 | 37 | 6 / 3 / 2 / 5 / 0 / 5 / 3 |
| 10 | village_workshop | 72 | 1 | 33 | 33 | 72 | 144 | - | 13 / 5 / 9 / 1 / 3 / 2 |
| 11 | village_cottage | 12 | 1 | 10 | 10 | 12 | 24 | - | 4 / 2 / 2 / 2 |
| 12 | village_barn | 24 | 2 | 16 | 32 | 24 | 48 | 24 | 6 / 3 / 5 / 2 |

Totals: 603 sections (= the slot total of `buildings.md` §3), 561 roof cells (= building cells), 24 storeys. Facade
and slot counts match `buildings.md` §3, which checks the rasteriser. `village_house_1`'s bays: face 0 (239..248,
231); face 1 (248, 232), (248, 233), (248, 234); face 2 (247..243, 234); face 3 none; face 4 (242..239, 233); face 5
(239, 232). The corner (248, 231) is face 0's (a tie with face 1 goes to the lower index).

```python
"""Destruction v2 oracle (#833): sections, bays, roof cells, floor shares for map 01."""
import json, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
m = json.load(open(f"{ROOT}/data/maps/greybox_01/map.json"))
cr = json.load(open(f"{ROOT}/data/combat_rules.json"))
G = cr["garrison"]; BD = cr["building_damage"]


def inside(px, py, poly):                      # maps.md rule P
    ins = False
    for i in range(len(poly)):
        xi, yi = poly[i]; xj, yj = poly[(i + 1) % len(poly)]
        if (yi > py) != (yj > py):
            lhs = (px - xi) * (yj - yi); rhs = (py - yi) * (xj - xi)
            if (lhs < rhs if yj > yi else lhs > rhs): ins = not ins
    return ins


def seg_d2(px, py, a, b):                      # squared point-to-segment distance
    ax, ay = a; bx, by = b; dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2)) if L2 else 0
    return (px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2


blds = [f for f in m["features"] if f["type"] == "building"]
print("| b | id | cells | floors | facade | sections | roof cells | FS (one floor) | floor lost at | bays per face |")
for bi, f in enumerate(blds):
    poly = f["polygon"]; nf = len(poly)
    xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
    cells = {(x, y) for y in range(min(ys) // 2 - 1, max(ys) // 2 + 2)
             for x in range(min(xs) // 2 - 1, max(xs) // 2 + 2) if inside(2 * x + 1, 2 * y + 1, poly)}
    facade = [c for c in cells if any((c[0] + dx, c[1] + dy) not in cells
                                      for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
    floors = max(1, min(G["max_floors"], int(f["height_m"] // G["floor_height_m"])))
    face = {c: min(range(nf), key=lambda i: (seg_d2(2 * c[0] + 1, 2 * c[1] + 1, poly[i], poly[(i + 1) % nf]), i))
            for c in facade}
    bays = []
    for fi in range(nf):
        a, b = poly[fi], poly[(fi + 1) % nf]; dx, dy = b[0] - a[0], b[1] - a[1]
        bays.append(sorted((c for c in facade if face[c] == fi),
                           key=lambda c: ((2 * c[0] + 1 - a[0]) * dx + (2 * c[1] + 1 - a[1]) * dy, c[1], c[0])))
    fs = len(cells) * BD["points_per_cell_floor"]
    lost = (fs * 50 + 99) // 100 if floors > 1 else "-"
    print(f"| {bi} | {f['id']} | {len(cells)} | {floors} | {len(facade)} | {len(facade) * floors} | {len(cells)} "
          f"| {fs} | {lost} | {' / '.join(str(len(x)) for x in bays)} |")
```

The B0 numbers of T-DV2 (faces 10 / 5 / 9 / 4 bays, the exposures 0.28 / 0.0812 / 0.56 / 0.1623, the grenade rates
0.9 / 0.7714 / 0.2571 / 0) come from the same functions on B0's polygon with `indirect-fire.md` §5.1's f(d).

## 7. Codex's request, item by item
| Codex asked for (2026-12-13) | v2 gives (`destruction-v2.md` §11) |
| --- | --- |
| stable building and section ID | map id + index; section (face, bay, storey); roof cell |
| building-local coordinate frame | origin v_0, x along face 0, z up; a section frame per bay |
| saved, cumulative damage per section, restore and reset | WP / RP / FP and states in the hash and snapshot; the read API rebuilds everything; a new World is intact |
| event ID, tick | `(tick, seq)` on every event |
| storey, room | storey on every event; no rooms in the sim (a room blast is "this storey, within 10 m"), `interior` flag |
| point, normal and tangent, footprint and orientation | I, the section frame, the canonical opening per state |
| affected layers, visual material class | from the building's construction record and the storey's course |
| effect class | group (`bullet`, `shaped`, `blast`, `charge`, `ram`, `grenade`) and weapon |
| resulting surface state, revision | `SectionDamaged` / `RoofDamaged` state; `buildingRevision(b)` |
| opening outline or coverage mask | a canonical outline per state, placed by the stored `u` |
| interior-only flag | `Impact.interior` for a grenade in a window |
| stable cosmetic seed from IDs | `hash(map id, building id, section id)` |
| ground: signed heights, origin, spacing, units, revision, changed rectangles or snapshot | `heightAt + groundOffsetCm` at cell centres, 2 m, origin (0, 0), `groundRevision`, `CellDamaged` cells, the read API |
| ruts: track paths, widths, accumulated depth | depth and direction per cell from the sim; continuous paths from vehicle positions (presentation) |

## 8. Choices not taken
- **Real doors and rooms as map data.** Would make breaches as doors mean more (a house with two doors), but needs
  door and room data for every building and changes every garrison test. A breach door instead makes entry faster
  and lets the player choose where; rooms are a storey and a radius.
- **Height in line of sight.** The sim's LOS has no height (`combat.md` §1); a crater 1 m deep would matter to sight
  only with it. The overlay's concealment and cover already carry the effect.
- **Physics or voxel destruction.** Golden rules 2 and 3: determinism and nothing read back from visuals. Every
  shape the player sees is a picture of a sim state.
- **Damage per section without whole-building states.** v1's D(b) and states 0-4 are built, tuned on the slice and
  tested; v2 adds where the points land and keeps when the house falls.

[fm7]: https://www.theblackvault.com/documents/fm/fm30611/ch7.pdf
[fm8]: https://www.globalsecurity.org/military/library/policy/army/fm/3-06-11/ch8.htm
[asg]: https://armystudyguide.com/content/army_board_study_guide_topics/AT4/effects-of-the-m136-at4-and-m72-series-law-on-field-fortifications-and-buildings.shtml
[rcl]: https://www.globalsecurity.org/military/systems/ground/recoilless.htm
[mcwp]: https://www.globalsecurity.org/military/library/policy/usmc/mcwp/3-12/cdraft_ch9.pdf
[usmcu]: https://www.usmcu.edu/portals/218/fallujah.pdf
[fas]: https://man.fas.org/dod-101/sys/land/m67.htm
[m67]: https://en.wikipedia.org/wiki/M67_grenade
[nrmm]: https://www.sto.nato.int/publications/STO%20Technical%20Reports/STO-TM-AVT-308/TM-AVT-308-ANN-F.pdf
[dtic1]: https://apps.dtic.mil/sti/pdfs/AD0883199.pdf
