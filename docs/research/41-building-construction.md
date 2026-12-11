# 41. Building construction: what village buildings are made of, and how each kind breaks (#706)

*Why `docs/design/construction.md` gives each wall, roof and floor the numbers and failure steps it does. Building
habits and orders of size only; no real building is copied (ADR-0008). Builds on research 26 (building damage)
and 37 (destruction).*

## 1. The problem
PO, 2026-12-11: "surely the texture, what the objects are built out of, dictates how they would be demolished
or destroyed, bit by bit." The sim damages every building the same way (`destruction.md` §8, one `building`
column of the matrix), and the art has one ruin kit (render, brick and stone). Nothing records what a wall or
a roof is made of, so a barn with board walls can be drawn as a brick ruin, a garden wall drawn as a railing can
play as heavy cover, and the sim cannot tell the farm shed from the church.

## 2. What rural Central European buildings are made of
| Part | Common build | Notes |
| --- | --- | --- |
| House walls, older | solid fired brick in lime mortar, one and a half bricks thick, lime render outside | the old German "Reichsformat" brick was 25 × 12 × 6.5 cm, standard from 1872 and made mostly 1850-1950 ([baunetzwissen](https://www.baunetzwissen.de/glossar/r/reichsformat-726000)); walls were laid one, one and a half or two brick lengths thick ([Chest of Books, brick walls](https://chestofbooks.com/architecture/Pottery/2-Dimensions-Forms-Colours-Ornamentations-And-Qualities-Of-Bricks-Hollow.html)), which with that brick gives about 25, 38 and 51 cm (our arithmetic: lengths plus joints) |
| Rear wings, outbuildings, barn bases | one brick (25 cm) | lighter loads, single storey |
| Church | brick or stone 60 cm and more, whitewashed | tall walls carrying a wide roof span |
| Barn upper walls | vertical boards on a timber frame, gaps for air | hay needs ventilation; the brick base keeps the boards out of the wet |
| Workshops, garages (post-war) | hollow concrete block 20 cm, part rendered | cheap, quick |
| Roofs | clay pantiles on battens on timber rafters; or corrugated fibre-cement or steel sheet on timber purlins; flat roofs on newer shops are felt on a concrete slab | the map's looks already mix pantile and fibre-cement on the houses (`dressing.json` → `looks.house_rendered`) |
| Floors | timber joists with boards and a lath-and-plaster ceiling in older houses; concrete slabs in newer ones | |

## 3. What stops a bullet
- **US Army FM 3-06.11, chapter 7** ([copy](https://www.theblackvault.com/documents/fm/fm30611/ch7.pdf)): most
  structural materials stop single 5.56 mm rounds, but **wooden frame buildings and single cinder-block walls
  give little protection**; interior partitions (plaster, drywall, panelling) stop nothing. Concentrated fire
  breaches common walls over time.
- **Round counts** reported from training material (secondary, rough;
  [StrategyPage 2003](https://www.strategypage.com/htmw/htinf/articles/20030627.aspx),
  [SPMAGTF MOUT programme](https://www.oocities.org/Pentagon/6453/moutpoi24.html)): dozens of 5.56 mm rounds to
  hole block with brick veneer; well over a hundred 7.62 mm rounds for a small hole in a triple-brick wall; the
  .50 calibre machine gun is the most effective small-calibre weapon against walls, about 15 rounds for a small
  hole in 30 cm of brick.
- **What the game already says** (`combat.md` §3.2): heavy cover has `block_pen` 2, so a brick wall stops rifles
  (pen 0) and the GPMG (1) and lets the HMG (3) through. That matches the sources for a 38 cm brick wall at one
  round; the round counts above are what `destruction.md` turns into points (the HMG wears a wall slowly).
- **So:** board walls stop nothing (`block_chance` 0: the man is hidden, not protected). Hollow block stops rifles
  but not the 7.62 mm GPMG (`stops_pen` 0). 38 cm brick stops up to the GPMG (2, today's value). 60 cm of church
  wall stops the HMG too (3).

## 4. How each construction breaks
From the same manuals (breaching chapters), photographs of shelled villages and our own reasoning:
- **Render on brick:** the skin goes first: pocks, then plates of render fall away round each hit and show the
  brick. A shell or a tank round makes a ragged hole whose edge steps along the mortar joints. Bays fall as
  heaps of whole and half bricks with mortar lumps; walls left standing end in toothed edges.
- **Hollow block:** the face shells crack off and show the cores; holes have stepped edges of broken blocks;
  panels crack in a stair pattern along the joints and fall in large pieces.
- **Boards on a frame:** each round makes a clean hole with splinters on the far side; HE strips boards in patches
  and leaves the frame; the frame leans and falls when the roof goes.
- **Clay tiles:** a hit cracks and slides the tiles round it; blast strips them by the slope and leaves bare
  rafters and battens; the roof falls in when the rafters break.
- **Sheet roofs:** steel sheets hole with petalled edges, tear off and drape; fibre-cement sheets crack into
  brittle shards.
- **Floors:** timber joists hang from one wall when the other end loses its bearing; a concrete slab drops at one
  end and hangs on its bars from the other.

## 5. Fire
Firefighting sources agree that masonry is not fuel: in a brick building the roof timbers and timber floors
burn and fall in, and the walls usually stand as a shell, blackened above the openings
([Fire Engineering](https://www.fireengineering.com/firefighting/built-like-a-brick-outhouse-or-is-it/),
[Firehouse](https://firehouse.com/operations-training/article/55039620/identifying-ordinary-vs-wood-frame-dangers)).
A timber-clad barn burns to its brick base, with its steel sheets slumped on the ash. Concrete slabs and block
stand, spalled. Steel frames sag and twist. That is the `burns` / `burnt` column of each material.

## 6. Game numbers and why
- **Points per hit (`points_pct`).** `destruction.md` §3.2's building column is tuned on the village house
  (`brick_380`): it stays 100 % for every weapon group. A one-brick wall takes 125 % (thinner, about two thirds
  of the brick), boards 200 %, hollow block 150 % from bullets (they break the face shells) and 125 % from
  blast and shaped charges. The church's 60 cm wall takes 50-60 % (more than one and a half times the brick).
  Charges stay 100 % (150 % on boards): demolition is engineers' work and the counts in `destruction.md` §8.5
  stay. **Fun first:** the numbers are rounded steps, not a penetration model; they keep the counts a player can
  read from the badge (§10 of the design gives them).
- **Course per floor.** Real barns are brick below and boards above; the man at the loft hatch is behind boards.
  A slot reads the wall at its floor's aim height (1.0 m above the floor: a man firing from a window).
- **The sim reads walls only.** Roofs, floors and openings already have their rules (state 2 loses a floor, state
  3 half the building, `buildings.md` §19); what they are made of changes what is drawn, not what is played.

## 7. Measured effect on the slice
Scratch prototype of `construction.md` §5 (map 01's buildings by index, on or off by an environment switch, off
equal to main's hash), the slice AI vs AI soak of `docs/research/29-slice-battle.md` on seeds 1-1,800 and the demo
on seeds 1-200, on main at 25a67b5. Slice: 920 / 880 / 0 both ways (51.1 % ADC of decided games); 690 games play
differently, none changes its winner, one its end tick. Demo: identical. Table: `construction.md` §10.3.

## 8. Oracle (the cross-file checks of `construction.md` §11, as run on this PR's data)
```python
# every reference resolves to a record of the right section and layer; every wall a building reads has a
# sim block; upper_from_m is below the building's height_m; part and asset overrides resolve the same way.
for k, w in walls.items():
    layer(w["structure"], ("structure",)); "frame" in w and layer(w["frame"], ("frame",))
for k, r in roofs.items(): layer(r["covering"], ("covering",)); layer(r["structure"], ("frame", "structure"))
for k, f in floors.items(): layer(f["structure"], ("frame", "structure"))
for k, c in defaults.items(): cons(c, need_sim=True)
for b in map_buildings: cons(b.get("construction", defaults[b["kind"]]), building=b, need_sim=True)
for part in dressing_parts_with_construction: cons({**building_construction, **part["construction"]})
for asset in dressing_assets_with_construction: cons(asset["construction"])
# cons(): walls/upper_walls in walls (with "sim" when need_sim), roof in roofs, floors in floors,
#         skin/upper_skin materials of layer skin, openings in openings, upper_from_m < height_m.
assert all(s.get("cover", garrison_cover)["block_pen"] == garrison_cover["block_pen"]
           for s in building_damage["states"])   # construction.md 5.2: the wall sets block_pen
```
Result on this PR: no errors.
