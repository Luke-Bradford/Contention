# 10 — Vehicle chassis: why the numbers

Status: short design spike for #79 (Dec 2026). The rules are in `docs/design/vehicles.md`; the numbers
go into `data/mobility.csv` (one row per chassis type) and the `mobility` column of `data/units.csv`.
The model itself (kinematic mover, pure pursuit, tracked pivot vs wheeled loop-around) comes from
`05-vehicles-air-logistics.md` §2.2 and is built in `simcore/src/vehicle.cpp` (#13).

Confidence labels as in research 05: **[verified]** = from a source found for this spike;
**[community]** = forum or game figures, approximate; **[design]** = our choice.

## Acceleration
- Modern Western MBTs: about **0–32 km/h in 6–7 s** on paved road, i.e. 1.3–1.5 m/s² average.
  **[community]** (lightly sourced article on the Leopard-2-class powertrain).
- Older designs are much slower: an early Merkava-class MBT **0–32 km/h in 13 s** (≈0.7 m/s²); a
  T-72-class MBT about **0–32 km/h in 25 s** in one magazine account (≈0.35 m/s², probably from a
  standing start in a low gear). **[community]** (Frag Out! magazine).
- A hybrid-electric drivetrain demonstrator: **0–32 km/h in 7.8 s vs 10.5 s** baseline. **[community]**
  (Armada compendium excerpt; vehicle not named).
- No good public figures for tracked IFVs or 8x8s turned up. Wheeled vehicles of the same weight have
  lower rolling resistance and usually a better gearbox spread on road, so we give them a little more.

**Choice [design]:** tracked **1.2 m/s²** (0–32 km/h in 7.4 s; between the modern and the older
figures), wheeled **1.5 m/s²** (0–32 km/h in 5.9 s). The #13 placeholder for wheeled was 1.8; 1.5 keeps
wheeled quicker off the line without letting an 8x8 out-sprint a light car. Real acceleration falls off
as speed rises; we use a constant rate (fun first: a constant rate is readable and the difference is
small over the 0–50 km/h band where fights happen).

## Braking
Tracked vehicles stop hard (steel tracks on soil dig in); heavy wheeled vehicles on tyres are similar or
slightly better on road. 0.4–0.5 g is a comfortable service stop for both. **[design]**

**Choice:** tracked **4.0 m/s²**, wheeled **5.0 m/s²** (the #13 placeholders, kept).

## Turning: tracked
- Tracked vehicles can neutral-steer (one track forward, one back) and spin in place. **[verified]**
  (Wikipedia, "Tank steering systems").
- No authoritative public pivot rate turned up. Wargame-community estimates for modern MBTs are
  **5–10 s for a 90° pivot** (9–18°/s). **[community]** (Battlefront forum threads on pivot speed).

**Choice [design, fun first]:** **20°/s** (90° in 4.5 s). That is at the quick end of the estimates, and
slower than the #13 placeholder of 30°/s: 30°/s made a 60 t tank snap round like a car. Hull facing
decides armour (front vs side), so a pivot you can see happening is a gameplay feature: it gives a
flanking ATGM team a window. Playtest knob; flagged for the PO in the PR.

**Pivot angle 45°** (the #13 placeholder, kept): goal more than 45° off the nose → stop and pivot;
less → drive an arc. Below about 30° a tank would stop for every small path bend; above about 60° it
would swing wide arcs through buildings.

## Turning: wheeled
- 8x8 APCs and IFVs: minimum turning **radius about 8–8.5 m**, roughly the vehicle length.
  **[community]** (manufacturer figures quoted by army-technology.com, EDR Magazine and Singapore's
  defence site for several 8x8 designs). One 8x8 lists a 22–24 m turning circle (11–12 m radius).
- Light 4x4s turn tighter (about 7–8 m radius); 6x6 trucks wider (about 10–11 m). **[design]** estimate.

**Choice:** one wheeled radius, **9 m** (the #13 placeholder, kept): the middle of the range. At a 2 m
grid cell the 7–11 m spread is 1–2 cells and does not change how a unit plays, so no per-unit override
yet (`vehicles.md` §5 says when to add one).

## Cornering speed (new)
The #13 mover lets a wheeled vehicle take its 9 m minimum radius at full speed: 60 km/h (16.7 m/s) on a
9 m radius is 31 m/s² sideways, more than 3 g. Real heavy vehicles roll over or slide well before that;
tall 8x8s and trucks are the most at risk, and military drivers slow to about 0.3 g in a hard turn.
**[design]**, standard vehicle dynamics: lateral acceleration a = v² / r.

**Choice:** **3.0 m/s² (≈0.3 g)** for both chassis. A wheeled vehicle then takes its tightest turn at
≤ 5.2 m/s (19 km/h), which reads right: vehicles slow for corners and visibly speed up on straights.
Tracked vehicles are already slowed by their turn rate in tight turns; the lateral cap only bites on
wide, fast arcs (see the worked examples in `vehicles.md` §4).

## Which units are tracked
Per-unit, from each unit's `reference_class` (generic real-world class, ADR-0008). The interim #13 map
by class was wrong for 10 units: three tracked self-propelled howitzers, two tracked gun-missile air
defence vehicles, a tracked command post on an APC class row, and four 8x8 wheeled IFV-class rows
(two wheeled IFVs, an assault gun, a tank destroyer). Full table in `vehicles.md` §3.

## Sources
- [Tank steering systems (Wikipedia)](https://www.wikipedia.com/wiki/Tank_steering_system)
- [Leopard 2 modern powertrain and mobility (historyrise.com)](https://historyrise.com/article/a-comparative-analysis-of-leopard-2-moderns-powertrain-and-mobility-features/)
- [Frag Out! Magazine, MBT mobility article](https://fragout.uberflip.com/i/1308154/15)
- [Armada compendium, Oct/Nov 2013](https://issuu.com/vishmeh/docs/armada_oct_nov_2013_-_compendium_if)
- [PARS 8x8 (army-technology.com)](https://www.army-technology.com/projects/pars-8x8-wheeled-armoured-vehicle/)
- [FNSS 8x8 proposal (EDR Magazine)](https://www.edrmagazine.eu/the-fnss-8x8-proposal-for-the-turkish-land-forces-new-gen-vehicles-competition)
- [Agile and spacious troop carrier (Pioneer, Singapore MINDEF)](https://www.defencepioneer.sg/pioneer-articles/AGILE-AND-SPACIOUS-TROOP-CARRIER)
- [Mbombe 8 (army-technology.com)](https://www.army-technology.com/projects/mbombe-8-infantry-combat-vehicle/)
- [Do tank pivot speeds need quickening up? (Battlefront forum)](https://community.battlefront.com/topic/112926-do-tank-pivot-speeds-need-quickening-up/)
