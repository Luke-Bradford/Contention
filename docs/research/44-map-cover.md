# 44. Cover to fight through on map 01 (#811)

*Why `docs/design/map01-cover.md` adds the field boundaries, copses, orchards, paddock walls, field barns,
wrecks and bale stacks it does, and how "too open" was measured. Habits and sizes only; no real place is
copied (ADR-0008). Builds on research 17 (taking cover), 40 (village density) and 43 (soldier movement).*

## 1. The problem
PO playtest 2026-12-13: "Map is too open, wont play well." Research 43 §5 had already measured it from the
soldiers' side: on the slice, half of the halted men under fire had no cell that protects them within 16 m.
Map 01 was laid out in #73 as a test map for the combat rules: a few large features (two woods, five hedged
fields, a farm, a village, a marsh) with open meadow between them. Between the start zones and the three
control points that leaves long stretches with nothing to stop behind:

| Approach (cheapest foot path, start-zone edge to 30 m short of the point) | Within 15 m of cover | Longest open crossing |
| --- | --- | --- |
| ADC west, to the farm | 17.8 % | 194 m |
| ADC centre, to the village (up the road) | 36 % | 157-162 m |
| ADC east, to the ridge | 25.5 % | 391 m |
| EDP west, to the farm | 65.1 % | 126 m |
| EDP centre, to the village (down the road) | 18.1 % | 315-316 m |
| EDP east, to the ridge | 39.0 % | 58 m |

(Measure: `map01-cover.md` §2. Main `f1330de`.) At the 1.6 m/s walk of today's sim a 300 m crossing is three
minutes in the open; at #810's 2.2 m/s it is still well over two.

## 2. How infantry use ground (what the map must offer)
- **Bounds go from cover to cover.** Squad doctrine moves by bounding overwatch: one element moves while
  another, halted in a covered position, watches and fires; the moving element's next stop is the next
  covered position (US Army ATP 3-21.8, *Infantry Platoon and Squad*, 2024, ch. 3; its 2007 predecessor
  FM 3-21.8 gives the same three movement techniques). Individual rushes are taught as the fastest and least
  protected way to cross open ground, used where there is no covered route. So a map plays as a firefight
  when the gaps between covered positions are about one bound long; it plays as a shooting gallery when they
  are several.
- **The covered route matters as much as the cover.** A ditch or a hedge that runs *along* the advance hides
  movement from the flanks but does not protect against fire from the front; one that runs *across* it is a
  firing line and a place to stop. Good ground has both: lines across the axis every bound, and screens along
  it.
- **Defenders like the same ground.** Everything that shelters an attacker in front of a village shelters
  the village's outposts too. The map adds cover on both sides of every point, in kind, so neither side gets
  a free covered run the other lacks.

## 3. What Central European farmland actually has
The map is set in the central Polish lowland (`maps.md` "Georeference"). Its open fields are real, but they
are seldom empty:
- **Mid-field tree rows and shelterbelts** (Polish *zadrzewienia śródpolne*): lines of trees and shrubs along
  field boundaries, balks and drainage ditches, one to six rows deep, planted in Wielkopolska since the 19th
  century and still a policy target ([Kędziora, *Academia* 2004](https://journals.pan.pl//Content/129917/PDF/16_ACADEMIA_EN_3_3_2004_Kedziora_Keepieng.pdf);
  [Kujawa, PAN](https://journals.pan.pl/Content/116550/PDF/26-31%20Kujawa_Czytelnia_ang.pdf);
  [shelterbelt rows, agro.icm.edu.pl](https://agro.icm.edu.pl/agro/element/bwmeta1.element.agro-4fb8f4ac-c6f7-40d2-b654-272e26ec7fba/c/zajaczkowscy9-1-1.pdf)).
  Field fragmentation leaves a mesh of balks, paths, ditches and shelterbelts
  ([Quaestiones Geographicae 2013](https://qg.web.amu.edu.pl/qg/archives/2013/quageo-2013-0001.pdf)); the woody
  lines along drainage ditches are the ones being lost fastest ([Baltic Forestry 2021](https://balticforestry.lammc.lt/bf/PDF_Articles/2021-27%5B1%5D/Baltic%20Forestry%202021.1_105-113.pdf)),
  so a map may show them either way. **On the map:** E-W boundary rows across the long fields, as the
  existing `hedge` feature (light cover, blocks sight).
- **Balks between strips** (uncultivated strips between fields,
  [Czasopisma PAN](https://czasopisma.pan.pl/Content/129996)): too low to stop a bullet; drawn by the
  dressing only, not a rule.
- **Copses** (small field woods, often on wet corners or poor ground) and **orchards** at the edge of a farm
  or village (research 40 §2: standard fruit trees 6-10 m apart). **On the map:** `forest` polygons of
  0.16-0.45 ha. An orchard is more open than a wood; ruling it as forest is a stand-in (light cover, sight
  through 50 m), noted in `map01-cover.md` §7.
- **Field barns, paddock walls, bale stacks and wrecks:** a barn on the field away from the farm, a stone
  wall round a paddock behind the village, round bales left at a field edge, a burnt car pushed onto the verge
  after the fighting started. **On the map:** a 12 × 8 m `barn` building (research 40 §2's small barn), `wall`
  lines, `bales` and `vehicle` props. The wrecks also answer the Defilade reference (#811 comment, #820):
  soldiers use wrecks as cover.
- **Ditches, sunken lanes and ground folds** are the most common cover of all in real lowland fighting, and
  the sim has none of them: features are hedge, wall, building and hulk, and line of sight is 2D (the ridge
  is drawn, not ruled; `maps.md` "Why each feature is there"). `map01-cover.md` §7 lists what each would need
  and files it after the slice.

## 4. How long a bound
No number in doctrine fits a grid map directly; we chose by game time:
- the longest open crossing on any approach is **at most 60 m**: 27 s at #810's 2.2 m/s walk (`formations.md`
  §13.3), 20 s at the 3 m/s run, a short dash under fire, never a long walk;
- **at least 70 %** of each approach is within 15 m (about 7 s at a walk) of a covered cell, so a squad that
  comes under fire almost anywhere has somewhere to go. 15 m sits between #810's 6 m re-cover search
  (`formations.md` §13.4) and #159's 16 m cover-take radius (`take_cover.radius_cells` 8).

**Realistic vs fun:** realistic in kind (every element is ordinary farmland). The density (a row across the long
fields every 70-90 m) is our choice for play, not a measured figure for the region. Fun first in placement:
the elements sit where the cheapest foot paths run, so the AI's own routes get the cover, and each side gets
the same kind of help on each approach.
