# 49. Building fire: what lights a building, how long it burns, what is left (#714)

Background for `docs/design/building-fire.md`. What is measured or published is marked with its source; what
is our judgement is marked **judgement**. Fun-first departures are in the design page, next to each rule.

## 1. What lights a building in a fight
- **High explosive is not an incendiary, but it lights what burns.** A shell or bomb that bursts in a roof space
  or a hay loft throws burning fragments and hot gas into dry timber, hay and furniture. Buildings with masonry
  walls and timber roofs and floors burn from the roof and floors down; the walls stand as a shell
  (`docs/research/41-building-construction.md` §5, the burnt column of `data/constructions.json`).
  **Judgement:** whether one round starts a fire is chance in reality; the design counts points instead (one
  deterministic threshold per class), as the damage states do.
- **What burns decides how easily.** A barn's upper walls are boards on a frame and it is full of hay and
  straw: one shell can light it. A brick house with a tiled roof needs the roof opened and the attic or a room
  set alight: several hits. A concrete-floored shop under a felt-on-slab roof has little structural fuel (its
  contents burn; the building stands). **Judgement**, from the material list of research 41 §2 and §5.
- **Wartime record.** Villages fought through by artillery and tanks burned in large part (Normandy 1944, the
  villages of the Donbas since 2014 and 2022); much of the burning in the towns of 1944 came with air bombing,
  which this design does not model. The search for a published rate of "fires per HE hit on a house" found
  none ([Bombing of Normandy](https://en.wikipedia.org/wiki/Bombing_of_Normandy) gives the scale, not the
  mechanism). The thresholds below are tuned for play and checked by the slice soak (design §14).

## 2. How fast a building burns
- **Room to flashover.** UL's furnished-room tests: modern rooms reach flashover in about 3-4 min, rooms with
  older ("legacy") furnishings in about 8 to 29 min depending on the test
  ([CBS, UL modern vs legacy](https://www.cbsnews.com/colorado/news/demonstrate-why-fires-burn-so-fast/),
  [UL/FSRI 2010 report](https://technicalpanels.fsri.org/docs/UL-FSRI-2010-DHS-Report_Comp.pdf)). A village house
  of the map is closer to legacy furnishing.
- **Floors and roofs fall.** UL furnace tests of floor systems: dimensional-lumber floors collapsed at about
  12 min on average, engineered floors at about 7 min; older 2 × 8 joists held to about 18 min, and an unprotected
  legacy assembly to nearly 19 min in UL's 2008 study
  ([FSRI, engineered floors](https://fsri.org/research/structural-stability-engineered-lumber-fire-conditions),
  [Collapse time for different assemblies](https://my.firefighternation.com/profiles/blogs/collapse-time-for-different)).
  Exposed timber roof members fail in 5-10 min once involved
  ([Fire Engineering, structural collapse](https://www.fireengineering.com/fire-prevention-protection/structural-collapse-under-fire-conditions/)).
- **Hay barns burn for hours.** Fire services leave hay barns to burn out; crews stay 3 to 12 hours, and a large
  hay barn may smoulder for days ([Firehouse, eight-hour barn fire](https://firehouse.com/operations-training/news/21159569/multiple-mi-departments-battle-massive-barn-fire-for-eight-hours),
  [Columbian, Ridgefield hay barn](https://columbian.com/news/2017/jul/19/hay-barn-destroyed-in-fire-at-ridgefield-dairy-complex)).
  A board barn's walls and roof timber go within minutes of full involvement; what is left is the brick base and
  the steel sheets slumped on the ash (research 41 §5).

**What the design uses (fun first, judgement):** the slice battle lasts about 15-18 minutes, so every real
time is shortened to fit one phase of it. A house: unsafe to stay in after 30 s, the roof and upper floor fall at
4 min, smoke until 8 min. A barn: 10 s, 2 min, 10 min (the hay burns long). A shed: 10 s, 1 min, 4 min.

## 3. When fire jumps to the next building
- **Radiation is the main mechanism between buildings** (Australian NCC, C fire-resistance verification
  ([NCC 2016 vol. 1](https://ncc.abcb.gov.au/editions/2016/ncc-2016-volume-one/section-c-fire-resistance/section-c-fire-resistance-verification))).
  Its table of incident flux by separation from a burning facade: 0 m 80 kW/m², 2 m 40, 6 m 20, 12 m 10.
- **Timber ignites from radiation at about 20 kW/m² with a spark (pilot) and 35 without** (same NCC page). Design
  practice keeps facades below about 12.5 kW/m² (Canadian Building Digest 216,
  [cbd216](https://web.mit.edu/parmstr/Public/NRCan/CanBldgDigests/cbd216_e.html); BRE 187 about 12.6 kW/m²,
  [UCLan study](https://clok.uclan.ac.uk/53854/1/53854%20Cameron%20%26%20Asimakopoulou%20et%20al.%20VOR.pdf)).
- **Reading:** by the table, a fully involved facade gives 20 kW/m² at 6 m: boards and hay catch there when a
  spark or ember is the pilot; without one (35 kW/m²) only at about 2-3 m. A masonry house with a tiled roof
  catches only when it nearly touches (eaves within a few metres, embers into a holed roof). **Judgement,
  generous (fun first):** `spread_m` 12 for board and shed receivers, twice the 6 m the table supports, because
  embers from a falling roof carry further than its radiation (no published distance found); 4 for masonry
  shells.

## 4. Smoke
- A burning building puts up a dense, dark column that drifts downwind and lies along the ground in still,
  damp air; the cosmetic layer draws the column. The sim keeps the built smoke model (`combat.md` §6.2: a disc,
  no wind) and gives the fire one disc the size of the building plus a margin, density 1, that grows over the
  first 30 s and fades over the last minute. **Fun first:** a burning barn hides the farm from the near side,
  as the issue asks, and the player can see exactly what it hides.

## 5. Map 01: classes and gaps (oracle)
Fire class from each building's construction (design §4), its smoke disc (design §9) and the gaps between
buildings (design §10). Output of the oracle below on `main` at 88bf47e:

| b | id | class | bbox (m) | cloud centre cell | rc |
| --- | --- | --- | --- | --- | --- |
| 0 | farmhouse | shell | 176-192 × 394-408 | (92, 200) | 7 |
| 1 | farm_barn | upper | 208-234 × 364-376 | (110, 185) | 10 |
| 2 | farm_shed | whole | 178-190 × 362-370 | (92, 183) | 6 |
| 3 | village_house_1 | shell | 478-498 × 462-470 | (244, 233) | 8 |
| 4 | village_house_2 | shell | 480-498 × 486-498 | (244, 246) | 8 |
| 5 | village_church | shell | 464-494 × 524-534 | (239, 264) | 11 |
| 6 | village_house_3 | shell | 478-498 × 556-568 | (244, 281) | 8 |
| 7 | village_house_4 | shell | 526-546 × 468-476 | (268, 236) | 8 |
| 8 | village_shop | none | 526-544 × 494-508 | (267, 250) | — |
| 9 | village_house_5 | shell | 528-549 × 522-538 | (269, 265) | 9 |
| 10 | village_workshop | shell | 526-552 × 562-574 | (269, 284) | 10 |
| 11 | village_cottage | shell | 444-453 × 566-573 | (224, 284) | 6 |
| 12 | village_barn | upper | 556-568 × 536-544 | (281, 270) | 6 |
| 13 | field_barn_e | upper | 800-812 × 500-508 | (403, 252) | 6 |
| 14 | field_barn_n | upper | 540-552 × 770-778 | (273, 387) | 6 |

Gaps under 20 m: farm_barn – farm_shed 18.00; village_house_1 – village_house_2 16.00; village_house_4 –
village_shop 18.00; village_shop – village_house_5 14.32; **village_house_5 – village_barn 11.40**;
village_workshop – village_barn 18.44. Every other pair is 20 m or more apart. With `spread_m` 12 (upper,
whole) and 4 (shell), one pair spreads, one way: village_house_5's fall lights village_barn.

```python
# python oracle.py REPO   (prints the table above and the gaps)
import json, math, os, sys
repo = sys.argv[1]
m = json.load(open(os.path.join(repo, "data/maps/greybox_01/map.json")))
c = json.load(open(os.path.join(repo, "data/constructions.json")))
mat, walls = c["materials"], c["walls"]
bs = [f for f in m["features"] if f["type"] == "building"]

def con(b): return b.get("construction") or c["defaults"][b["kind"]]
def burns(mid): return mat[mid]["burns"]
def fire_class(b):                                    # design §4
    k = con(b); up = k.get("upper_walls")
    struct = up if up and c["aim_height_m"] >= k["upper_from_m"] else k["walls"]
    if burns(walls[struct]["structure"]): return "whole"
    if up and burns(walls[up]["structure"]): return "upper"
    fl = k.get("floors")
    if burns(c["roofs"][k["roof"]]["structure"]) or (fl and burns(c["floors"][fl]["structure"])): return "shell"
    return "none"
def seg_d2(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return (p[0] - a[0] - t * dx) ** 2 + (p[1] - a[1] - t * dy) ** 2
def edges(P): return [(P[i], P[(i + 1) % len(P)]) for i in range(len(P))]
def gap(A, B):                                        # design §10
    return math.sqrt(min([seg_d2(p, a, b) for p in A for a, b in edges(B)] +
                         [seg_d2(p, a, b) for p in B for a, b in edges(A)]))
for i, b in enumerate(bs):
    xs = [p[0] for p in b["polygon"]]; ys = [p[1] for p in b["polygon"]]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    centre = (int((min(xs) + max(xs)) // 4), int((min(ys) + max(ys)) // 4))   # design §9
    rc = math.ceil(max(w, h) / 4) + 6 // 2                                     # margin_m 6
    print(i, b["id"], fire_class(b), centre, rc)
for i in range(len(bs)):
    for j in range(i + 1, len(bs)):
        g = gap(bs[i]["polygon"], bs[j]["polygon"])
        if g < 20: print(bs[i]["id"], bs[j]["id"], round(g, 2))
```
