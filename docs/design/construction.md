# Construction: what each building part is made of, for the sim and the art (v1: #706 designed, not built)

*One construction record per building part, in data, read by both the sim and the art: what the walls, roof,
floors and openings are made of, how each resists each kind of weapon, how each fails step by step, and what
each step shows. Numbers: `data/constructions.json` (records) and `construction` on each building of a map
(assignment). Background, sources and why each number: `docs/research/41-building-construction.md`. Nothing
here is built; the issues are in §11.*

**PO, 2026-12-11:** "surely the texture, what the objects are built out of, dictates how they would be
demolished or destroyed, bit by bit."

Read with: `destruction.md` §3 (the matrix), §8 (faces, holed faces, the half that falls), §11 (sections and
the cosmetic layer); `buildings.md` §7.3 (garrison cover), §19 (states 0-4); `combat.md` §3.2-§3.3 (cover rows,
struck rounds); `map01-buildings.md` §2 (parts); `map01-dressing.md` (looks and assets).

**Design aim: one record, so the look and the rules cannot drift.** A board barn plays and looks like boards: the
loft is a hide, not a fort, and it splinters and burns; a 60 cm church wall shrugs off mortars and is drawn
with a 60 cm reveal in every hole. **Fun first:** the sim gets two small, countable rules (a wall caps the cover
row, a wall scales the points per hit) and nothing new to track; the village house, which the balance is tuned
on, is the 100 % reference and plays exactly as before. **Realism:** the walls, thicknesses and failure orders
are the real ones of a Central European village (research §2, §4); what stops a bullet follows the field
manuals (research §3).

---

## 1. Terms
| Term | Meaning |
| --- | --- |
| record | an entry of `data/constructions.json`: a material, wall, roof, floor or opening |
| material | one layer's stuff: `layer` (skin, structure, frame, covering, glazing), what a hit shows, what falls, dust, whether it burns and what is left (§3.1) |
| wall | a wall build: its structure material and thickness, an optional frame, the sim numbers (§3.2) and the failure steps (§6) |
| construction | what one building (or part, or asset) is made of: `walls`, optional `upper_walls` from `upper_from_m`, `skin`, `upper_skin`, `roof`, `floors`, `openings` (§4) |
| con(b) | building b's construction: its map entry's `construction`, else `defaults[kind]` |
| course | the ground wall (`walls`, up to `upper_from_m`) or the upper wall (`upper_walls`, from `upper_from_m` up) |
| wallAt(b, h) | the course of b at height h m above the ground: `upper_walls` if con(b) has it and `h ≥ upper_from_m`, else `walls` |
| aim height | `aim_height_m` (1.0): the height above his floor at which a garrisoned man fires |
| slot wall | for a man on floor f of b: `wallAt(b, f × garrison.floor_height_m + aim_height_m)` (3.5 m storeys: 1.0, 4.5, 8.0 m) |
| structure wall | `wallAt(b, aim_height_m)`: floor 0's slot wall, the wall that carries the building |
| weapon group | which column of a wall's `points_pct` a hit reads: **bullet** (a struck round of a weapon of kind `small_arms`, `mg` or `cannon`), **shaped** (a struck round of kind `atgm`), **blast** (an HE impact, `destruction.md` §3.3), **charge** (the blast of `breach.weapon`) |

## 2. What changes and what stays
| Thing | Today (built) | With this design |
| --- | --- | --- |
| Building points per hit | `destruction.matrix[W].building` for every building | the same, × the wall's `points_pct` for the hit's group / 100, rounded down (§5.3). `brick_380` is 100 % for all four groups |
| Garrison cover row | the state's row (or a holed face's), the same for every building | the same row, with `block_chance` capped by the slot wall and `block_pen` set by it (§5.2). `brick_380` gives 0.6 / 2: no change |
| SP, states 0-4, floors, capacity, collapse rolls, faces, holed faces, the half that falls, ruin cells | `buildings.md` §19, `destruction.md` §8 | unchanged |
| Walls, hedges, fences, props as map features | `destruction.md` §4-§5 rows and states | unchanged in the sim; each gets a record for the art (§9.2) |
| What is drawn at each step | one ruin kit (render, brick, stone) for every building | each part draws its own construction's steps, materials and rubble (§6, §7) |
| Fire | props only (`destruction.md` §4) | buildings: which constructions burn and what is left is data (§8); drawn on ruins in v1; a sim fire rule waits (§8.2) |

On map 01 the sim changes for five buildings only: the two barns, the farm shed, the workshop and the church
(§9.1). The six houses, the cottage and the shop read `brick_380` and play exactly as before.

## 3. Data: `data/constructions.json`
New file, schema `data/schema/constructions.schema.json`. The sim reads `aim_height_m` and `walls[*].sim`; the
art reads the rest. Absent file (test tables, older data): every building plays as today (§5.5).

### 3.1 Materials (art)
| id | layer | burns | what falls |
| --- | --- | --- | --- |
| `lime_render` | skin | no | render plates 1-3 cm, pale dust |
| `cement_render` | skin | no | flat grey slabs |
| `whitewash_render` | skin | no | white plates (church) |
| `tar_coat` | skin | yes | black boards with pale broken ends |
| `brick` | structure | no | whole and half bricks, mortar lumps, a 35-40° mound |
| `fieldstone` | structure | no | rounded stones, spread low |
| `concrete_block` | structure | no | block halves with open cores |
| `timber_boards` | structure | yes | boards, splinters |
| `timber_frame` | frame | yes | snapped beams with splintered ends |
| `steel_frame` | frame | no | bent members |
| `reinforced_concrete` | structure | no | slab pieces with bent bars |
| `clay_pantile` | covering | no | curved red shards, slid tiles |
| `fibre_cement_sheet` | covering | no | brittle grey corrugated shards |
| `steel_sheet` | covering | no | whole sheets folded over beams |
| `roofing_felt` | covering | yes | torn black sheets |
| `glass` | glazing | no | shards |

Each material also says what a hit shows (`struck`), its dust colour and what is left after a fire (`burnt`):
the file holds the words the art lane builds to.

### 3.2 Walls (sim and art)
| id | build | cm | `block_chance` | `stops_pen` | `points_pct` bullet / shaped / blast / charge | used by (map 01) |
| --- | --- | --- | --- | --- | --- | --- |
| `brick_380` | solid brick, 1½ bricks | 38 | 0.6 | 2 | 100 / 100 / 100 / 100 | houses, shop, cottage; churchyard wall, piers (art) |
| `brick_250` | solid brick, 1 brick | 25 | 0.6 | 2 | 125 / 125 / 125 / 100 | barn and shed bases; wings and the shop's store (art); garden walls (art) |
| `brick_600` | solid brick | 60 | 0.6 | 3 | 50 / 50 / 60 / 100 | church |
| `block_200` | hollow concrete block | 20 | 0.6 | 0 | 150 / 125 / 125 / 100 | workshop; garages (art) |
| `boards_on_frame` | boards on a timber frame | 3 | 0.0 | 0 | 200 / 200 / 200 / 150 | barn upper walls, the farm shed; garden sheds, privies, hen houses, lean-tos (art) |
| `fieldstone_600` | dry fieldstone | 60 | — | — | — | farmyard and field walls (art) |
| `concrete_panel_160` | precast concrete panel | 16 | — | — | — | bus shelter (art) |
| `timber_pickets` | picket or mesh fence | 2 | — | — | — | garden fences (art) |

"—": no `sim` block. A wall a building reads must have one (validator, §11); the line features (walls, fences)
read their class rows (`destruction.md` §5) and their record is for the art.

- `block_chance` 0.6 and `stops_pen` 2 are `garrison.cover`'s values (`buildings.md` §2): `brick_380` changes
  nothing.
- **Why these:** research §3 and §6. Board walls stop no round (the man is hidden, not protected); hollow
  block stops rifles (pen 0) but not the 7.62 mm GPMG (pen 1); 38 cm brick stops up to the GPMG, as today; 60 cm
  stops the 12.7 mm HMG (pen 3) too.

### 3.3 Roofs, floors, openings (art)
| Roofs | covering on structure | burns |
| --- | --- | --- |
| `pantile_on_timber` | clay pantiles on timber rafters | the timber |
| `fibre_cement_on_timber` | fibre-cement sheets on timber purlins | the timber |
| `steel_sheet_on_timber` | corrugated steel on timber trusses | the timber |
| `felt_on_boards` | felt on boards on timber joists | all of it |
| `felt_on_slab` | felt on a concrete slab, parapet | the felt only |

Floors: `timber_joists` (burns), `rc_slab` (does not). Openings: `timber_casement`, `pvc_casement`,
`shopfront`, `steel_strip`, `church_window`, `timber_door`, `steel_door`, `roller_door`, `barn_door`.

### 3.4 Defaults by building kind
| kind | walls | skin | roof | floors |
| --- | --- | --- | --- | --- |
| house | `brick_380` | `lime_render` | `pantile_on_timber` | `timber_joists` |
| shop | `brick_380` | `cement_render` | `felt_on_slab` | `rc_slab` |
| church | `brick_600` | `whitewash_render` | `steel_sheet_on_timber` | `timber_joists` |
| barn | `brick_250` to 2.5 m, `boards_on_frame` above | — | `steel_sheet_on_timber` | `timber_joists` |
| shed | `brick_250` to 0.6 m, `boards_on_frame` above (`tar_coat`) | — | `felt_on_boards` | — |

## 4. Assigning constructions
- **Buildings** (sim and art): optional `construction` on a building entry of `map.json` (`map.schema.json`
  `$defs/construction`): `walls` and `roof` required; `upper_walls`, `upper_from_m` and `upper_skin` come
  together (`upper_skin` needs `upper_walls`); `skin`, `floors`, `openings` optional. Absent: `defaults[kind]`.
  Map 01 names every building's construction explicitly (§9.1). The sim's map loader does not read the key
  until the sim issue (§11): until then it is ignored, and no hash moves.
- **Parts** (art only): optional `construction` on a part of `dressing.json` → `buildings[].parts[]`: any of the
  keys, each overriding con(b)'s key for that part. The sim never reads parts (`map01-buildings.md` §2), so a
  part override changes only the picture: a wing in one brick (`brick_250`) behind a main range in 1½.
- **Assets** (art only): optional `construction` on a `dressing.json` asset that draws a shed prop, a wall, a
  pier or a fence (§9.2).

## 5. Sim rules (the sim issue of §11)
### 5.1 Which wall a man is behind
A man on a slot of floor f of b reads his **slot wall** (§1). A building without `upper_walls` reads `walls`
everywhere. Map 01 (storeys 3.5 m, aim 1.0 m): a barn's floor 0 reads `brick_250` (1.0 < 2.5) and floor 1
`boards_on_frame` (4.5 ≥ 2.5); the farm shed's floor 0 reads `boards_on_frame` (1.0 ≥ 0.6: the 0.6 m brick base
is below a kneeling man's rifle).

### 5.2 Cover (changes `buildings.md` §7.3 and `destruction.md` §8.2)
Let R be the row a man inside reads as built: the state's row, a holed face's row, or `garrison.cover`. He now
reads R with two numbers from his slot wall w:
```
block_chance = min(R.block_chance, w.sim.block_chance)   (damage only makes a wall worse: a cap)
block_pen    = w.sim.stops_pen                           (what the wall stops is its material: set)
hit_mult, supp_mult, recovery_mult = R's
```
Every row of R has `block_pen` 2 today (`garrison.cover`, `building_damage.states[2..3].cover`), so `stops_pen`
2 changes nothing; a set value lets the church's 60 cm stop the HMG, which a cap could not. The validator keeps
every row's `block_pen` equal to `garrison.cover.block_pen` (§11) so the rule stays a pure material rule.
- `block_chance` 0 (boards): no round is ever struck: no `CoverHit`, no struck points; the man still gets R's
  `hit_mult` (hard to see, hard to hit) and suppression multiplier.
- The `u2` draw of `combat.md` §3.3 happens only when `block_chance > 0`, as built: a board slot draws one number
  fewer per hit.
- `he_inside` (blast exposure inside, `buildings.md` §8, §19.2) is unchanged: blast inside boards is as bad as
  inside brick in v1.
- Ruin cells (state 4) read `building_damage.ruin` as built: a ruin is a ruin.

### 5.3 Points per hit (changes `destruction.md` §3.3 and §8.4)
```
P = floor(matrix[W].building × w.sim.points_pct[group] / 100)
```
- **Struck round** on a man inside b: w = his slot wall; group `shaped` when W's kind is `atgm`, else `bullet`.
  P goes to D(b) and to his slot cell's face, as built.
- **Impact** (HE in b's footprint) and a **charge**: w = b's structure wall; group `charge` when W is
  `breach.weapon`, else `blast`. P goes to D(b) and the face nearest I, as built.
- P may be 0 (an HMG struck round on the church: ⌊1 × 50 / 100⌋): no points, no face points, no
  `lastDamager` change.
- SP(b), the thresholds and the face threshold (`face_holed_points` 20) do not change: a weaker wall means more
  points per hit, so it reaches each state in fewer hits.

### 5.4 What stays
Everything else in `buildings.md` §19 and `destruction.md` §8: states and their rows, floors lost, capacity,
collapse rolls, faces, holed faces, the half that falls, ruin cells, the order of a tick, events, the battle
file's `buildings[]`. Props, lines, woods, ground and trees are untouched. No RNG draw is added.

### 5.5 Edge cases
| Case | Rule |
| --- | --- |
| No `constructions.json` in the data folder | every building has no construction: rows uncapped, P = matrix points (as today); a map `construction` key is not checked |
| A map `construction` naming an unknown record, or a building wall without `sim` | load error naming the building and the key |
| `defaults` missing the building's kind | load error |
| `upper_from_m` at or above `height_m` | the upper course is never read by a slot; validator error (§11) |
| A slot height exactly at `upper_from_m` | the upper course (`h ≥ upper_from_m`) |
| A man dropped to a lower floor (`buildings.md` §19.5 step 4) | reads that floor's slot wall from then on |
| A holed face on a board course | R is the holed row (block 0.5); the cap keeps it at 0: boards are already "holed" |
| Battle file damage at load | as built; constructions only change future points |

### 5.6 State, read API, hash
- **No new state.** The slot wall of every (b, floor) and the structure wall are static, derived at load.
- **Read API:** `buildingWall(b, floor)` (the slot wall's index, or none without the file) and
  `buildingStructureWall(b)`, for the debug overlay and tests; `wallId(index)`.
- **Data hash:** `aim_height_m`, each wall's `sim` numbers and each building's resolved walls and
  `upper_from_m` join `DataTables::contentHash()` (the art keys do not). Every `--data` reference hash moves
  once; runs where a garrison sits in a barn, the shed, the workshop or the church, or HE lands on one, also
  play differently. The lead re-records them (`docs/determinism-runs.md`).

## 6. Failure, step by step
Every step below is triggered by sim state that is already built; the construction only decides what it looks
like. Golden rule 3 holds: the sim decides, Unreal shows; nothing here is read back.

| Step | Trigger (built) | What it is |
| --- | --- | --- |
| `struck` | a 2 m section with one impact mark (`destruction.md` §11 "Building sections"); bullet chips at the slot window on `CoverHit` and struck `Hit` | the skin's and structure's `struck` look |
| `holed` | a section with two marks (the hole piece) | the wall's `holed` step: hole shape, reveal depth = `thickness_cm`, what is seen inside |
| `light` | building state 1 | the roof's `light` step |
| `structural` | state 2 (one floor lost) | the wall's, roof's and floor's `structural` steps |
| `partial_collapse` | state 3, on the fallen half (`destruction.md` §8.3) | the wall's and roof's `partial_collapse` steps; the standing half keeps its sections |
| `ruined` | state 4 | the rubble mound (§7.3) with the wall's, roof's and floor's `ruined` look |

A section draws the steps of the course it is in: a hit on a barn's boards splinters boards, a hit on its base
chips brick. Per construction (the file's `steps` hold the full words):

| | brick (`brick_380`, `brick_250`, `brick_600`) | hollow block (`block_200`) | boards on a frame |
| --- | --- | --- | --- |
| `struck` | render pocks; plates of render fall round each pock and show the brick | chips; face shells crack off, cores show | clean holes, splinters out the far side, light through |
| `holed` | ragged hole 1-1.5 m, edge stepped along the joints, the reveal shows the bond; the room behind | stepped edge of broken blocks, open cores in the reveal | boards gone in a patch, posts and rails standing in the gap |
| `structural` | gable top and wall heads lose bricks, window heads drop; the church's walls stand to the eaves | panels crack in a stair pattern along the joints | boards hang and fall, the frame shows |
| `partial_collapse` | bays fall into a brick mound, standing walls end in toothed edges at first-floor level; the church tower stands | panels fall in large pieces | the frame leans and falls, boards scattered |
| `ruined` | brick mound with stubs 0.5-2 m and maybe a chimney stack; the church tower a shell to the belfry floor | broken blocks, a few panels standing | the brick base, a few posts, boards and sheets |

| | tiles on timber | sheets on timber (steel, fibre-cement) | felt on a slab | timber floor | concrete floor |
| --- | --- | --- | --- | --- | --- |
| `light` | holes ringed by cracked, slid tiles; dark battens | holes (steel: petalled; fibre-cement: jagged) | felt holed, parapet chipped | | |
| `structural` | tiles stripped from half the slope, bare rafters, sagging ridge | sheets torn off and hanging, trusses or purlins show | the slab cracks, one bay sags | the upper floor falls: joists hang from one wall | the slab drops at one end and hangs on its bars |
| `partial_collapse` | over the fallen half the roof is gone, rafters hang into the room | sheets lie folded with the trusses | the slab drops and hangs on its bars | | |
| `ruined` | tile shards and rafters on the heap | sheets draped over the heap | slab pieces with bars | joists sticking out | slab pieces with bars |

Openings: `struck` takes the glass out (a casement hangs, a shutter buckles); `holed` takes the frame with the
hole (a door blown in, a barn door leaf hanging).

## 7. The art (the Unreal issue of §11)
### 7.1 Layers
A part is drawn as layers, each from its record: the **skin** over the **structure** (thickness from the wall
record, so every hole has a reveal of the right depth), a **frame** where the wall has one, the **roof covering**
on the **roof structure**, the **floors**, the **openings**. Each material id maps to one material set in Unreal
(the texture sources stay in `dressing.json` → `looks`, which name the CC0 and own sets already).

### 7.2 Holes and sections
The section pieces of `destruction.md` §11 become per-construction pieces: one `struck` and one `holed` piece per
(wall, skin) pair, the hole's reveal `thickness_cm` deep, its edge the wall's (stepped brick, broken block, torn
boards). Inside a hole the interior the record names (a plastered room, a dark loft, a hall).

### 7.3 Rubble
The state-3 heap (on the fallen half) and the state-4 mound are made of the building's own materials: about
**70 % by volume the structure wall's rubble**, 20 % the roof covering's, 10 % the frame and floor pieces; the
dust at the collapse is the skin's colour first, then the structure's. A brick house leaves a red-brown brick
mound with pale render plates on it; the workshop grey block halves and fibre-cement shards; a barn a low brick
base with boards and folded steel sheets. Mound height follows the existing ruin kit; only the content changes.

### 7.4 Rule of truth
Unreal draws only from sim state (states, faces, sections, events) and the static records. It never decides a
step on its own; nothing it draws is read back (golden rule 3).

## 8. Fire
### 8.1 Which constructions burn, and what is left
A layer burns when its material has `burns: true` (`tar_coat`, `timber_boards`, `timber_frame`,
`roofing_felt`). What is left is each material's `burnt` (research §5):

| Construction | Burns | What is left |
| --- | --- | --- |
| brick walls, timber roof and floors (houses, cottage, church) | roof and floors | a brick shell, black above every window; roof and floors fallen inside; the church tower stands |
| brick walls, slab roof and floor (shop) | felt and contents | the building stands, black inside, felt gone |
| block walls, sheets on timber (workshop) | roof timber | block walls stand spalled; sheets cracked and fallen in |
| brick base, boards on a frame, sheets on timber (barns, farm shed) | everything above the base | the brick base, charred stubs, steel sheets slumped on the ash |
| board sheds, privies, hen houses, lean-tos | all | a black patch and a few posts |

### 8.2 In v1
The art draws the `ruined` mound of a building whose roof or floor structure burns with charred timbers and soot,
as most such ruins are. **The sim fire rule is designed** in `building-fire.md` (#714, not built): HE lights a
building whose roof, floors or walls burn, the fire class comes from these records (its §4), and the fall raises
the building to a burnt state: a shell (state 2) for brick and block buildings, the brick base (state 2) for the
barns, a ruin (state 4) for the farm shed, whose 0.6 m base is all that is left (the table above lists it with
the barns for its materials).

## 9. Map 01
### 9.1 The 15 buildings (`map.json` → `construction`)
| b | id | walls (slot wall by floor) | skin | roof | floors | sim change |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | farmhouse | `brick_380` (0, 1); wing `brick_250` (art) | `lime_render` | `pantile_on_timber` | `timber_joists` | none |
| 1 | farm_barn | `brick_250` (0), `boards_on_frame` (1) | — | `steel_sheet_on_timber` | `timber_joists` | yes |
| 2 | farm_shed | `boards_on_frame` (0) over a 0.6 m `brick_250` base | `tar_coat` on the boards | `felt_on_boards` | — | yes |
| 3 | village_house_1 | `brick_380`; wing `brick_250` (art) | `lime_render` | `pantile_on_timber` | `timber_joists` | none |
| 4 | village_house_2 | `brick_380`; wing `brick_250` (art) | `lime_render` | `fibre_cement_on_timber` | `timber_joists` | none |
| 5 | village_church | `brick_600` (0, 1, 2) | `whitewash_render` | `steel_sheet_on_timber` | `timber_joists` | yes |
| 6 | village_house_3 | `brick_380`; wing `brick_250` (art) | `lime_render` | `pantile_on_timber` | `timber_joists` | none |
| 7 | village_house_4 | `brick_380`; wing `brick_250` (art) | `lime_render` | `fibre_cement_on_timber` | `timber_joists` | none |
| 8 | village_shop | `brick_380`; store `brick_250` with `steel_sheet_on_timber` (art) | `cement_render` | `felt_on_slab` | `rc_slab` | none |
| 9 | village_house_5 | `brick_380`; wing `brick_250` (art) | `lime_render` | `pantile_on_timber` | `timber_joists` | none |
| 10 | village_workshop | `block_200` (0); office roof `felt_on_slab` (art) | `cement_render` | `fibre_cement_on_timber` | — | yes |
| 11 | village_cottage | `brick_380` (0) | `lime_render` | `pantile_on_timber` | — | none |
| 12 | village_barn | `brick_250` (0), `boards_on_frame` (1) | — | `steel_sheet_on_timber` | `timber_joists` | yes |
| 13 | field_barn_e | `brick_250` (0), `boards_on_frame` (1) | — | `steel_sheet_on_timber` | `timber_joists` | yes |
| 14 | field_barn_n | `brick_250` (0), `boards_on_frame` (1) | — | `steel_sheet_on_timber` | `timber_joists` | yes |

Houses 2 and 4 have `pvc_casement` windows, the others `timber_casement`; the shop `shopfront`, the workshop
`roller_door` and `steel_strip`, the barns `barn_door`, the church `church_window` (the map entries list them).
The houses keep the looks' mix of pantile and fibre-cement roofs; which house has which is now data.

### 9.2 Props, walls and fences (`dressing.json` → `assets[].construction`, art only)
| Asset | Map class | Construction |
| --- | --- | --- |
| `garden_shed` | `shed` prop | `boards_on_frame`, `tar_coat`, `felt_on_boards` |
| `garage` | `shed` prop | `block_200`, `cement_render`, `felt_on_boards`, `steel_door` |
| `privy`, `hen_house` | `shed` prop | `boards_on_frame`, `felt_on_boards` |
| `lean_to` | `shed` prop | `boards_on_frame`, `steel_sheet_on_timber` |
| `bus_shelter` | `shed` prop | `concrete_panel_160`, `felt_on_slab` |
| `wall_fieldstone` | `wall` line | `fieldstone_600` |
| `wall_brick_garden` | `wall` line | `brick_250`, `lime_render` |
| `wall_churchyard` | `wall` line | `brick_380`, `whitewash_render` |
| `wall_pier` | wall end | `brick_380` |
| `fence_garden` | `fence` line | `timber_pickets` |

Vehicles, piles and bales are not built things and keep their own looks and states (`destruction.md` §4). The
shed props' states (`holed`, `flattened`) draw their construction's `holed` and `ruined` steps.

### 9.3 Two places where look and rules had drifted (fixed in this PR's data)
- **`wall_brick_garden`** was "a brick plinth 0.6 m with a steel railing to 1.2 m, or a rendered block wall". The
  sim reads every wall cell as heavy cover to 1.2 m (`destruction.md` §5); a railing over a plinth is not. It is
  now a solid rendered brick wall to 1.2 m with a coping.
- **The shop's roof** was "flat sheet-metal behind a parapet"; a two-storey shop with a concrete upper floor has
  a felt roof on a slab. The look now says so.

## 10. Worked examples
### 10.1 Cover (GPMG and HMG at 300 m: base hit 0.19 and 0.188, `buildings.md` §14.2; intact rows)
Chance a shot hurts the man = base × `hit_mult` × (1 − `block_chance` when the round stops).

| Where | GPMG (pen 1) | HMG (pen 3) | rifle (pen 0) |
| --- | --- | --- | --- |
| a house, a barn's ground floor (`brick_380`, `brick_250`) | 0.19 × 0.4 × 0.4 = **0.030** (stops) | 0.188 × 0.4 = **0.075** (goes through) | stops, as the GPMG |
| a barn loft, the farm shed (boards) | 0.19 × 0.4 = **0.076** | **0.075** | goes through |
| the workshop (`block_200`) | **0.076** (goes through) | **0.075** | stops |
| the church (`brick_600`) | **0.030** | 0.188 × 0.4 × 0.4 = **0.030** (stops) | stops |

A loft is a hide, not a fort: two and a half times as dangerous as the floor below against an MG.

### 10.2 Hits to each state (map 01; `structural` / `partial_collapse` / ruined is states 2 / 3 / 4)
Only the five buildings that change; houses, shop and cottage as `buildings.md` §19.4 and `destruction.md` §8.5.

| Building (SP; states 1-4 at) | Weapon (points before → after) | Hits to states 1 / 2 / 3 / 4, before → after |
| --- | --- | --- |
| farm_barn (312; 47 / 125 / 219 / 312) | tank HE 20 → 25 | 3 / 7 / 11 / 16 → 2 / 5 / 9 / 13 |
| | 155 mm 45 → 56 | 2 / 3 / 5 / 7 → 1 / 3 / 4 / 6 |
| | 81 mm 8 → 10 | 6 / 16 / 28 / 39 → 5 / 13 / 22 / 32 |
| | breaching charge 60 | 1 / 3 / 4 / 6 (unchanged) |
| village_barn (96; 15 / 39 / 68 / 96) | tank HE 20 → 25 | 1 / 2 / 4 / 5 → 1 / 2 / 3 / 4 |
| farm_shed (48; 8 / 20 / 34 / 48) | tank HE 20 → 40 | 1 / 1 / 2 / 3 → 1 / 1 / 1 / 2 |
| | 81 mm 8 → 16 | 1 / 3 / 5 / 6 → 1 / 2 / 3 / 3 |
| village_workshop (144; 22 / 58 / 101 / 144) | tank HE 20 → 25 | 2 / 3 / 6 / 8 → 1 / 3 / 5 / 6 |
| | 30 mm struck 3 → 4 | 8 / 20 / 34 / 48 → 6 / 15 / 26 / 36 |
| village_church (378; 57 / 152 / 265 / 378) | tank HE 20 → 12 | 3 / 8 / 14 / 19 → 5 / 13 / 23 / 32 |
| | 155 mm 45 → 27 | 2 / 4 / 6 / 9 → 3 / 6 / 10 / 14 |
| | 81 mm 8 → 4 | 8 / 19 / 34 / 48 → 15 / 38 / 67 / 95 |
| | breaching charge 60 | 1 / 3 / 5 / 7 (unchanged) |
| | HMG struck 1 → 0 | 57 / 152 / 265 / 378 → never |

The church becomes the strongpoint it looks like: mortars do not bring it down, a battery takes a long mission,
and engineers take the same seven charges as today. Points: `floor(matrix × pct / 100)`; hits: `ceil(threshold /
points)`, both from the data (thresholds `ceil(min_pct × SP / 100)`, `buildings.md` §19.3).

### 10.3 Measured: the slice
Slice AI vs AI soak (`docs/research/29-slice-battle.md` recipe; research §7) on main at 25a67b5, against a
scratch build of the same commit with §5's rules on map 01. Shares are of decided games.

| Run (seeds 1-1,800) | ADC wins | EDP wins | draws | ADC share of decided | mean length |
| --- | --- | --- | --- | --- | --- |
| main | 920 | 880 | 0 | 51.1 % | 18.41 min |
| §5 (cover and points) | 920 | 880 | 0 | 51.1 % | 18.41 min |

Per seed: 690 of the 1,800 games play differently (their final World hash differs), **no winner changes**, and one
game's end tick changes. The demo scenario (`scenario_demo.json`, seeds 1-200, 60.1 % ADC of decided games on main)
does not change at all (every hash equal). The new walls change how fights at those five buildings go, not who
wins. **No balance shift; no value needs to move.** The prototype applied §5.2 and §5.3 to map 01's
buildings by index (no data loading), so #712 measures it again on its own build (T-CON-8).

## 11. Build order and issues
All four are in `Post-slice`, not `ai-ready`: nothing in the slice waits on them. The lead may pull #711-#713 in.
1. **#711, lead (validator), `role:lead`:** wire `constructions.json` and its schema into `tools/data/validate.py`, and
   add the cross-file checks: every material a wall, roof, floor or opening names exists and has the right
   layer (structure; frame; covering; frame or structure; skin for `skin` / `upper_skin`); `defaults` and every
   map building's `construction` (and every part and asset override, merged with the building's) name existing
   records; every wall a building's construction or a default names has a `sim` block; `upper_from_m <
   height_m`; every `building_damage.states[k].cover.block_pen` equals `garrison.cover.block_pen` (§5.2). Oracle: research §8. As with every new data file, this lands after the file (the design PR carries
   the schema; the schema already checks map 01's keys).
2. **#712, sim, `role:sim`:** the loader for `constructions.json` (optional file), the map key, §5.1-§5.3, the read
   API and hash of §5.6, T-CON-1 to 7; reference hashes re-recorded by the lead; T-CON-8 reported.
3. **#713, Unreal / art, `role:unreal`:** §6-§7 and §8.2: material sets per material id, per-construction section
   pieces with reveals, rubble by materials, the charred ruin, part overrides, the prop, wall and fence assets of
   §9.2; captures of one brick house, the barn and the workshop at states 0-4 beside photos, accepted by the PO
   (ADR-0012).
4. **#714, `role:design`:** a sim fire rule for buildings (§8.2): designed in `building-fire.md`; its build issues are
   in that page's §17.

## 12. Tests the sim must pass (T-CON)
B0 of `buildings.md` §15 (60 cells, floors 2, SP 120, states at D = 18 / 48 / 84 / 120; the man of T-BLD-2 on
slot (55, 55), floor 1; the T-BLD-5 rifle) with a `constructions.json` copy of this PR's and B0 given the
construction named in each test. Impacts use the T-HE hook (`indirect-fire.md` §10). "Share" is over 20,000 shots.
- **T-CON-1 (loader):** the file loads; each fails naming the path: a map `construction.walls` that is not a wall;
  a building wall without `sim`; `upper_walls` without `upper_from_m`; a kind missing from `defaults`. Without
  the file, B0 with `"construction": {"walls": "boards_on_frame", "roof": "felt_on_boards"}` plays T-BLD-5 with
  the same event stream as without the key.
- **T-CON-2 (courses):** B0 with `walls` `brick_250`, `upper_walls` `boards_on_frame`, `upper_from_m` 2.5:
  `buildingWall(0, 0)` = `brick_250`, `buildingWall(0, 1)` = `boards_on_frame`, structure wall `brick_250`. With
  `upper_from_m` 4.5: floor 1 still boards (4.5 ≥ 4.5); 4.6: floor 1 `brick_250`. No `upper_walls`: `walls` on
  every floor.
- **T-CON-3 (cover):** the T-BLD-5 rifle at the T-BLD-2 man (floor 1), B0 intact.
  `brick_380`: `CoverHit` / (`Hit` + `CoverHit`) = 0.6 ± 0.02, as built. Courses of T-CON-2 (he is behind boards):
  0 `CoverHit`, `Hit` / shots = 0.3473 × 0.4 = **0.1389** ± 0.01, and D stays 0. `block_200` with the rifle: share
  0.6 ± 0.02 (stopped); with a `gpmg_762` shooter: 0 `CoverHit`, struck `Hit`s / all `Hit`s = 0.6 ± 0.02 (struck,
  gone through). `brick_600` with an `hmg_127` shooter: `CoverHit` share 0.6 ± 0.02 (stopped; `brick_380` lets it
  through). B0 at damage 48 (state 2, he is on floor 0, row block 0.5) with `walls` `boards_on_frame`: 0
  `CoverHit`; with `brick_380`: share 0.5 ± 0.02.
- **T-CON-4 (points):** empty B0, one impact at (111, 107) each, fresh B0 per row:

  | B0 walls | W | D after 1 | after 5 | state after 5 |
  | --- | --- | --- | --- | --- |
  | `brick_380` | `cannon_120` | 20 | 100 | 3 |
  | `brick_250` | `cannon_120` | 25 | 120 (125 capped) | 4 |
  | `brick_600` | `cannon_120` | 12 | 60 | 2 |
  | `brick_600` | `mortar_81` | 4 | 20 | 1 |
  | `boards_on_frame` | `mortar_81` | 16 | 80 | 2 |
  | `block_200` | `breach_charge` | 60 | 120 | 4 |
  | `boards_on_frame` | `breach_charge` | 90 | 120 | 4 |

  `brick_250`, `cannon_120`: states after impacts 1-5 are 1, 2, 2, 3, 4 (25, 50, 75, 100, 120). Struck rounds on the
  T-BLD-2 man: `autocannon_30` with `block_200` gives 4 per struck round to D and his face (`floor(3 × 150 / 100)`);
  `atgm_light` with `brick_250` gives 12; `hmg_127` with `brick_600` gives 0 to D and the face, and
  `lastDamager` stays unset. The face nearest I gets each impact's P (`destruction.md` §8.1).
- **T-CON-5 (no change for brick_380):** map 01 with every building's construction set to the `house` default:
  the slice seeds 1-20 give the same winners, end ticks and event counts as the same build without
  `constructions.json`.
- **T-CON-6 (map 01):** `buildingWall` for (b, floor): farm_barn (1, 0) `brick_250`, (1, 1) `boards_on_frame`;
  farm_shed (2, 0) `boards_on_frame`; village_church (5, 0..2) `brick_600`; village_workshop (10, 0) `block_200`;
  village_barn (12, 1), field_barn_e (13, 1) and field_barn_n (14, 1) `boards_on_frame` (floor 0 `brick_250`);
  every other building `brick_380` on each of its floors.
- **T-CON-7 (hash):** changing one `points_pct` changes `contentHash()`; changing a material's words does not. Two
  runs agree; `fromReplay` matches; Linux = Windows.
- **T-CON-8 (slice soak, reported, not a gate):** §10.3's table on the PR's main and the PR, seeds 1-1,800.

## 13. Not yet
Per-part sim walls (the sim reads one construction per building, the art reads parts); blast exposure by wall
(`he_inside` by construction); wall cells (line features) by construction, e.g. a railing
that is light cover; interior partitions; rubble volume by construction in the sim (a ruin row per material);
repair.
