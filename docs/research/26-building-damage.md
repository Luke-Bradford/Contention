# 26. Building damage states (#267)

*Background for `docs/design/buildings.md` §19. Why five states, why these thresholds, why HE points scale
the way they do, and what is fun-first rather than realistic.*

## 1. How real damage is graded
Two established scales describe buildings by visible damage, which is what a player sees and what a
swapped model can show:

- **EMS-98** (European Macroseismic Scale, Grünthal 1998), masonry buildings: grade 1 negligible to slight
  (hairline cracks, bits of plaster); grade 2 moderate (cracks in many walls, chimneys partly down);
  grade 3 substantial to heavy (moderate structural damage, between 2 and 4; the full wording is in the
  EMS-98 text, not re-checked for this note); grade 4 very heavy (serious failure of walls, roofs and floors partly fail); grade 5 destruction
  (total or near-total collapse). Five grades above "none": our states 1–4 squeeze grades 1–2 into
  `light` (nothing changes for the man inside), and match 3 → `structural`, 4 → `partial_collapse`,
  5 → `ruined`.
- **UNOSAT / IWG-SEM conflict damage assessment** (satellite mapping of war damage, e.g. Gaza and
  Ukraine): possible damage, moderate, severe, destroyed; "destroyed" = total or largely (> 50 %)
  collapsed. Same four steps above intact, so a war-damage analyst and the game would sort the same houses
  the same way.

So: five states including intact is the standard resolution, and it is also what one modular house asset
can reasonably ship (one mesh per state). The reconciliation proposal (#260, C7) asked for 0–4 plus a
later `cleared` (5), which needs engineers.

## 2. Points per hit (fun first, scaled by explosive filler)
Real structural damage depends on wall type, where the round hits, fuze setting and luck; modelling that is
out of scope. One number per weapon, roughly proportional to the explosive filler, is readable and lets
the player learn "two howitzer hits wreck a house, a mortar needs a long time":

| Weapon | Filler (public figures) | Points | Notes |
| --- | --- | --- | --- |
| 81 mm mortar | about 0.7–0.9 kg Comp B (M821 family; sources differ) | 8 | 17 hits in the footprint ruin a village house |
| 120 mm mortar | Comp B; weight not confirmed (estimate 2–3 kg) | 24 | estimate; tune in playtest |
| 152/155 mm howitzer | 6.6–7.0 kg TNT/Comp B (M107) | 45 | anchor value: 3 hits ruin a house |
| 122 mm rocket | not confirmed (estimate ~6 kg) | 40 | estimate; slightly below a 155 |
| 105–125 mm tank HE | not confirmed (estimate 2–3 kg) | 20 | above its filler on purpose: point-detonating on the wall, not bursting on the roof. Fun: tanks empty houses |
| 40 mm grenade | tens of grams | 0 | chips plaster; never changes the state |

The ratio 81 mm : 155 mm is 8 : 45 ≈ 1 : 5.6, against a filler ratio of about 1 : 8. The mortar is made a
little stronger than its filler so a long mortar shoot still shows on the houses (fun).

Structure points per cell-floor (1 per 4 m² of floor) make bigger and taller buildings last longer without
a per-building number to author: a village house 132, the church 384, a shed 48.

## 3. Thresholds and effects
- **15 % `light`:** a warning. Real light damage (EMS-98 grades 1–2) does not change how a house protects
  its occupants; the player gets the visual cue that the house is being worked over.
- **40 % `structural`:** loses a floor. Upper floors and roofs go first when shells burst on and through
  them; doctrine already says upper floors are for observation and are the most exposed. Losing the view
  over hedges is a clear, readable cost.
- **70 % `partial_collapse`:** ground floor only, half the room, cover about as good as a wall; a 20 %
  chance per man of being caught by the collapse. Real collapses kill more often than that when people are
  inside; 0.2 keeps a squad usable (fun).
- **100 % `ruined`:** a 50 % chance per man, the survivors pinned (60 points) in the rubble. Real ruins are
  excellent infantry positions (Stalingrad, Ortona, Cassino), so ruin cells are heavy cover with
  peek-through opacity, walkable on foot and by tracks (slowly), not by wheels.
- **No eviction for lack of room:** realistic (men crowd into what is left of a house) and fun (no
  surprise pushing a squad into the open on a threshold the player cannot see). Room limits only stop new
  squads entering.
- **State never drops in battle; no repair in v1:** repair is engineer work; persistence across campaign
  battles makes the region's map tell the story of the fighting.

## Sources
- EMS-98 (Grünthal, ed.), masonry damage grades: https://sid.ipe.muni.cz/ems-98_eng.pdf ; summary:
  https://www.icgc.cat/en/European-Macroseismic-Scale-1998-EMS-98
- IWG-SEM building damage assessment guidelines (UNOSAT classes, "destroyed" > 50 % collapsed):
  https://www.un-spider.org/sites/default/files/IWG_SEM_Guidelines_Building%20Damage%20Assessment_v1.0.pdf
- UNOSAT Gaza damage assessment one-pager (destroyed / severe / moderate / possible):
  https://unhabitat.org/sites/default/files/2025/08/ocha-opt-027_unosat_onepager_gaza_strip_building_cda_08july2025.pdf
- M107 155 mm HE filler: https://en.wikipedia.org/wiki/M107_projectile ;
  https://bulletpicker.com/projectile_-155mm-he_-m1072.html
- M821 81 mm HE (Comp B): https://man.fas.org/dod-101/sys/land/m821.htm ;
  https://www.inetres.com/gp/military/infantry/mortar/81mm.html
- M933 120 mm HE (Comp B): https://man.fas.org/dod-101/sys/land/m933.htm
- Research 02 §4.3 (state-swapped models as gameplay truth): `docs/research/02-terrain-and-world.md`
