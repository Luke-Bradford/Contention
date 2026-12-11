# Scale and proportion: Central and Eastern European village and small town, modern era

Tags and gates: see SKILL.md. Sizes are [estimate] starting values unless tagged otherwise; a dimension gate compares against the issue's own reference sheet. Measure from the reference photos as well: count brick courses, or use a door (about 2.0 m)
or a carriageway as the ruler. Record which source each dimension in `target.md` came from. Units: Blender 1 unit
= 1 m; Unreal 1 unit = 1 cm.

## People and the reference figure

- Calibration figure 1.80 m beside a 1 m staff with 0.1 m bands, in calibration frames only.
- Adults in a scene 1.55-1.90 m [estimate]. Soldier eye height about 1.65 m; kneeling about 1.1 m; prone about
  0.35 m tall and 1.9-2.1 m long [estimate].

## Buildings

| Item | Size | Tag |
|---|---|---|
| Door leaf | 0.86 x 1.985 m (DE); 0.84 x 1.98 m (UK external) | [doc] |
| Door opening | 0.885 x 2.005 m; old town-house entrance with transom: head at 2.4-2.8 m | [doc] / [estimate] |
| Storey, post-war house | 2.8-3.0 m floor to floor | [estimate] |
| Storey, pre-1914 town house | 3.3-3.8 m | [estimate] |
| Storey, shop ground floor | 3.5-4.5 m (commercial about 3.9 m) | [doc] |
| Plinth above ground | 0.35-0.70 m visible | [estimate] |
| Window opening (house) | 0.9-1.3 m wide x 1.2-1.5 m tall; sill 0.85-0.95 m above floor; head level with door heads | [estimate] |
| Window reveal, sill | reveal 10-25 cm (18-25 cm solid masonry); sill projects 3-7 cm | [estimate] |
| Facade bay | 2.5-3.5 m, one window per bay; shopfront bays 3-5 m | [estimate] |
| Grid snap | 0.25 m (octametric, DIN 4172, 12.5 cm base) | [doc] |
| Brick | DE NF 240 x 115 x 71 mm, 3 courses per 0.25 m; UK 215 x 102.5 x 65 mm, 75 mm per course | [doc] |
| Roof pitch | village default 40-50 degrees; up to 60 in the north; about 30 in the south; 35 is the slate and clay minimum; town-edge target 30-45 | [doc] / [estimate] for the target |
| Eave, verge, fascia | eave 0.30-0.55 m; verge 0.15-0.3 m; fascia 0.12-0.23 m | [estimate] |
| Chimney | 0.5-0.8 m square, top 0.8-1.2 m above or near the ridge | [estimate] |
| Village house | footprint 8-12 x 9-14 m, 1.5-2 storeys plus attic | [estimate] |
| Detached or paired town-edge house | 8-13 x 9-16 m, 6-9 m to ridge | [estimate] |
| Two-storey town house | 12-19 x 9-14 m | [estimate] |
| Larger house or low block | 14-23 x 10-15 m, 9-12 m to ridge | [estimate] |
| Barn | 10-20 x 20-40 m, eaves 4-6 m, doors 3.5-4.5 m tall | [estimate] |
| Village church | nave 10-15 m wide, 22-28 m long; eaves 8-11 m; tower 25-45 m (the town-edge target: 27-32 m) | [estimate] |
| Shop row | 7-11 m deep, 4-7 m to parapet or eave | [estimate] |
| Industrial hall | 32-48 x 15-25 m, 6-9 m to ridge | [estimate] |
| Panel slab block | 45-100 x 11-17 m, 5-9 storeys, 15-27 m tall | [estimate] |

## Streets, plots, ground

| Item | Size | Tag |
|---|---|---|
| Village road | 5-6.5 m carriageway; lane 2.75-3.5 m | [estimate] |
| Two-lane town carriageway | 6.5-7.5 m | [estimate] |
| Crossfall or crown | 1.5-2.5% | [estimate] |
| Kerb | 0.10-0.15 m up; 0.15-0.30 m wide | [estimate] |
| Gutter | 0.25-0.50 m | [estimate] |
| Lane marking | 0.10-0.15 m wide | [estimate] |
| Pavement or walk | 1.5-3 m (villages often have verges instead) | [estimate] |
| Field track | 3-3.5 m; two ruts about 1.6-1.8 m apart, about 0.3 m wide, grass centre | [estimate] |
| Furrows; winter wheat drill rows | 0.3-0.4 m; 0.12-0.17 m | [estimate] |
| Ditch | 0.5-1.5 m deep, 1-3 m wide | [estimate] |
| Plot (near town edge) | 12-24 x 20-45 m | [estimate] |
| Garden wall; fence; hedge | 1.0-1.8 m; 1.0-1.5 m; 1.0-2.0 m high, 0.8-1.6 m deep | [estimate] |
| Shed, lean-to, greenhouse | 3-6 x 2-4 m | [estimate] |
| Worked garden beds; access strips | 1-2 x 4-9 m; 0.6-1.2 m | [estimate] |
| Setts on a square | 0.10-0.20 m | [estimate] |

## Street furniture and services

| Item | Size | Tag |
|---|---|---|
| Power or telecom pole | 8-10 m, spans 30-50 m | [estimate] |
| Street light | 6-9 m, spaced 22-36 m along a road; slim square lamps 3.5-5 m | [estimate] |
| Overhead wire | 0.015-0.03 m diameter, sag 0.3-0.9 m per 22-36 m span | [estimate] |
| Bollard | 0.10-0.18 m diameter, 0.7-1.1 m tall | [estimate] |
| Fence post | 0.10-0.22 m diameter by class | [estimate] |
| Bench | 1.7-2.2 x 0.5-0.7 m, seat about 0.45 m | [estimate] |

Wires: a 1.5-3 cm wire is under one pixel at every play distance (`distance-read.md`); it shimmers under temporal
anti-aliasing. Keep a minimum on-screen thickness, or switch to a texture or support-only fallback where it
flickers, about 60 m and beyond [estimate]. Static wires are catenary meshes, not simulated cables.

## Vehicles (fictional, real-size envelopes)

| Class | L x W x H (m) | Tag |
|---|---|---|
| Small car | 3.8-4.8 x 1.65-1.9 x 1.4-1.6 | [estimate] |
| Hatchback | 4.0 x 1.75 x 1.45 | [estimate] |
| Saloon or estate | 4.6-4.9 x 1.8 x 1.45-1.5 | [estimate] |
| Panel van | 4.8-6.0 x 1.9-2.1 x 2.0-2.6 | [estimate] |
| Canvas-covered utility truck | 5.8-7.2 x 2.2-2.5 x 2.7-3.3 | [estimate] |
| Box lorry (7.5 t) | 7-8 x 2.5 x 3.3-3.6 | [estimate] |
| City bus | 12 x 2.55 x 3.0 | [estimate] |
| Wheeled APC 8x8 | 7.5-8 x 2.9-3.0 x 2.3-2.9 (hull top) | [estimate] |
| IFV, tracked | 6.5-7 x 3.2-3.5 x 3.0 | [estimate] |
| MBT | hull 7.5-8 (gun 9.5-10.5 overall) x 3.6-3.8 x 2.4-3.0 | [estimate] |

## Trees and density

Heights and crowns come from `data/maps/*/dressing.json` and `vegetation.md` section 1. Typical mature heights
[estimate]: oak 18-25 m; birch 15-20 m; pine 20-30 m; lime 15-25 m; fruit tree 3-6 m.

Count buildings, plots and trees per hectare from the target and record them in `target.md`. A block plan states
family counts, setbacks, courtyard depths, canopy counts per eligible hectare and plan cover; a village that is 13
buildings in a square kilometre [disk: audit.md, not re-verified] cannot read as the target.
