# 38. Village building massing: plan sizes, heights, roofs (#667)

*Why map 01's buildings get the outlines in `docs/design/map01-buildings.md`. Proportions and how the
buildings fit together only. No real place is copied (PO 2026-12-11, ADR-0008).*

## 1. The problem in one number
Map 01's six houses were 18–22 m × 12–14 m blocks under a 7 m ridge. Run 19's house generator built them
exactly as written (its export check sheet, 2026-12-11, is a build-machine file and not in git), and they read as sheds. The roof
explains it. On a gable roof, rise = half the span × tan(pitch). With a 13 m span and a 7 m ridge over a
3.5 m wall, the rise is 3.5 m over 6.5 m, which is a **28°** pitch. The roof covers more than half of what
the camera sees, and a big shallow roof on a low wall is how a shed or a barn looks, not a house. At the game
camera (40–150 m) the outline and roof are read before any window or texture, so no amount of texture
detail fixes it.

## 2. What the buildings of a lowland Central European village are like
These are the proportions the issue sets (lead, from the region's rural building), checked against the
geometry in §3. They are typical ranges, not measurements of any one building:

| Building | Plan | Height | Form |
| --- | --- | --- | --- |
| village house | one main range 9–12 m × 7–9 m | ridge 8–10 m; 1½–2 storeys | gable roof 35–45°, ridge on the long axis; the gable often faces the street; a lower rear wing or a lean-to outbuilding in the yard (an L) |
| farmhouse | a longer range (14–18 m) plus a wing | as a house | the house and an attached stable or store make an L around the yard |
| barn | 20–30 m × 10–14 m | eaves 4–6 m, ridge 9–12 m | one big gable roof; the span sets the height: a 12 m span at 40–45° rises 5–6 m |
| implement shed | 10–14 m × 6–8 m | 3–5 m | one-slope (mono-pitch) roof, open front |
| village church | nave 16–22 m × 9–12 m, a narrower chancel at the east end | nave ridge 11–14 m; west tower 5–7 m square, 20–30 m to the spire tip | steep (45–50°) nave roof; the tower is the landmark |
| shop | a street plot, 10–14 m front | 2 storeys, 7–8 m | flat or low roof behind a parapet; a store or yard building at the back |
| workshop or garage | 15–20 m × 10–12 m | 5–6 m | low-pitched sheet roof; a small office at the street |

The ethnographic sources found while writing this note (open-air museum pages for peasant cottages) describe
layouts and roof types, but not dimensions in metres (sources at the end). They agree with the forms above:
hipped or gabled roofs, one-and-a-half-bay plans, separate or attached farm buildings. The table is the
issue's brief, which the geometry in §3 checks. It is not a citation.

## 3. Geometry that fixes the heights
Everything below follows from rise = (span / 2) × tan(pitch):

- **House, 8 m span, ridge 9 m, eaves 6 m:** rise 3 m over 4 m, **37°**. A storey is 3.5 m (`buildings.md`
  §2), so the upper floor's window (sill 3.5 + 0.9 = 4.4 m, head 4.4 + 1.4 = 5.8 m, `map01-dressing.md` look
  `house_rendered`) still fits under 6 m eaves. With 5.5 m eaves the upper-floor windows would have to move
  into the gables. Ridge 9 m gives `floor(9 / 3.5) = 2` floors, so the sim is unchanged.
- **Rear wing, 6 m span, eaves 3 m, ridge 6 m:** 45°. One storey. It reads as a lower outbuilding.
- **Barn, 12 m span, eaves 5 m, ridge 10 m:** 40°. A 10 m ridge gives 2 floors (a hay loft); 10.5 m
  would give 3.
- **Church nave, 10 m span, eaves 9 m, ridge 14 m:** 45°. The eaves have to clear the church look's upper
  window tier (7.2–8.6 m), which lights the third-floor slots. The tower is 6 m square, its belfry top 18 m,
  its spire tip 26 m. The sim keeps 3 floors (14 / 3.5 = 4, capped by `max_floors` 3).
- **Implement shed, 8 m deep, mono-pitch 3 → 4.5 m:** 11°, sheet roof.
- **Workshop hall, 12 m span, eaves 4 m, ridge 6 m:** 18°, sheet roof.

## 4. Floor area per defender
`m2_per_soldier` 40 (`docs/research/21-garrisoning.md` §4) was chosen so that the old 250–300 m²
footprints held 12–15 men: a squad plus a gun team, which is the doctrine size and the CoH feel. With
real-sized houses (a 12 × 8 m range plus a wing, 140–180 m² of plan, two floors) the same rule gives 7.
A rifle squad could not enter a house.

The doctrine point does not depend on the footprint. The US urban-operations manuals and lessons-learned
reports describe the squad's fight as one floor or one small building. What changes is how many square
metres each man has. 24 m² of floor per man puts squad + team (12) in a 12 × 8 m house with a 6 × 8 m wing
(36 cells × 4 m² × 2 floors = 288 m², 288 / 24 = 12). That is about two rooms per fire team, which is
plausible for a defended house. **Fun first:** the number is chosen to keep "one squad and a gun team per
house", which the design promises (`buildings.md` §3). It is not a measured density.

## 5. Structure points
Building damage counts points per cell and floor (`buildings.md` §19): SP = cells × floors ×
`points_per_cell_floor`. Halving the footprints would halve SP, and a tank would bring a house down in four
rounds instead of seven. Setting `points_per_cell_floor` to 2 keeps every building between −2 % (church)
and +29 % (house_3) of its old SP. `village_house_1`, the worked example in `destruction.md` §8.5, goes from
132 to 144 (+9 %). **Fun first:** the rounds-and-charges cost
of taking out a strongpoint (`destruction.md` §8.5) was tuned on purpose, and the new outlines leave it as it
was. Realism has little to say either way: a smaller house of the same brick takes about as many hits per
wall.

## Sources
- Peasant cottage from Chrobrze (open-air museum page; plan and roof type, no dimensions):
  https://mwk.com.pl/aktualnosci/151-obiekty-qr/6870-peasant-cottage-from-chrobrze
- Residential architecture in Poland (overview): https://en.wikipedia.org/wiki/Houses_in_Poland
- FM 3-06.11, Combined Arms Operations in Urban Terrain (2002; superseded by ATTP 3-06.11):
  https://www.globalsecurity.org/military/library/policy/army/fm/3-06-11/ch3.htm
- CALL 01-9 (squad-level urban fight: a floor or a single small building):
  https://www.globalsecurity.org/military/library/report/call/call_01-9_karagosian.htm
