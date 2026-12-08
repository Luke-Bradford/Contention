# 32 — Tree clearance under power lines (#371)

Background for `docs/design/map01-dressing.md` §2.6.1. PO feedback 2026-12-08: in game the wires on map 01
run through tree crowns. Cause: `dressing.json` put avenue limes every 15 m on both sides of `main_road`
(trunks 7 m from the centre line) and the pole line 8 m west of it, with no clearance rule, so every west
avenue tree stood 1 m from the wires.

## What real networks do
Clearances are set per country and per utility; they are minimums kept by cutting on a cycle, so a real
line usually has more room than the minimum just after a cut.

| source | line | clearance (crown to conductor) |
| --- | --- | --- |
| Polish line norm, quoted in a PIIB training deck | up to 1 kV | at least 1 m from any point of the crown, no wind, normal sag |
| PGE Dystrybucja (PL) cutting rules | MV (15 kV) | cut strip at least 8 m wide, and at least 3 m from the vertical projection of the outer conductors |
| Essential Energy (NSW, AU) | urban LV / 11–22 kV | 1.0 m / 1.5 m (spans ≤ 50 m); 2.0 m around poles |
| Electra / WEL Networks (NZ, tree regulations) | 230–400 V / 11 kV | growth limit 0.5 / 1.6 m; cut-back zone 1.5 / 2.6 m; notice zone 2.5 / 3.6 m |
| NIE Networks (Northern Ireland) | 11 and 33 kV | keep trees at least 5 m each side of the line |
| Western Australia guidance | LV and HV to 33 kV | 3.0 m danger zone |

Read for map 01 (a rural low-voltage line on 9 m poles, `power_pole`):
- **Crown gap** `wire_clear_m` = **2 m**: above every LV minimum (0.5–1.5 m), inside the "cut-back"
  bands; generous on purpose so a bare winter crown never looks touching from the RTS camera.
- **Woods corridor** `woods_corridor_m` = **10 m**: between PGE's 8 m MV strip and NIE's 5 m each side,
  so a line through a wood reads as the familiar cleared ride.
- **Layout:** central European roads very often carry the avenue on one side and the line on the other
  (or behind the trees in the field). Map 01 keeps the line where it is (west; the village's street
  lamps hang on those poles) and the avenue east.
- **Service drops** are insulated cable, but utilities still trim around them; the same crown rule applies.

## Crown radii chosen (`crown_radius_m`, typical mature, bare)
birch 3, oak 6, hornbeam 4, Scots pine 3 (high, narrow crown), alder 3, pollard willow 3, avenue lime 4
(avenues are pruned), yard walnut/lime 5, fruit tree 2.5, dead snag 1.5, hedge standard (oak/ash) 5.
Rough field-guide values: the rule needs the order of magnitude, not the species maximum.

## Sources
- PIIB training deck on easement strips (J. Strzałka), quoting the line norm for ≤ 1 kV:
  https://old.map.piib.org.pl/uploads/pliki/materiały%20szkoleniowe/2018/11Strzałka%20J_ZASADY%20WYZNACZANIA%20PASÓW%20SŁUŻEBNOŚCI-popr_2.pdf
- PGE Dystrybucja cutting leaflet (MV strip ≥ 8 m, ≥ 3 m from outer conductors):
  https://loniow.pl/wp-content/uploads/2026/04/2026-03-23_pge-one-pager-wycinka-a4-dl-_NEW-4.pdf
- Essential Energy vegetation management brochure:
  https://www.essentialenergy.com.au/-/media/Project/EssentialEnergy/Website/Files/Our-Network/VegMgmntBrochure.pdf
- Electra tree regulations 2024: https://electra.co.nz/wp-content/uploads/2024/11/2024-Tree-Regulations-1.pdf ;
  WEL Networks clearances: https://wel.co.nz/safety/power-trees-and-vegetation/clearances/
- NIE Networks, trees near lines: https://www.nienetworks.co.uk/treecutting
- Western Australia, guidelines for vegetation near power lines:
  https://wa.gov.au/system/files/2024-10/guidelines_for_the_management_of_vegetation_near_power_lines.pdf
