# 40. Village density: outbuildings, uneven plots, tree groups, yard clutter (#696)

*Why `docs/design/map01-village-density.md` fills map 01's plots the way it does. Sizes and habits only; no
real place is copied (PO 2026-12-11, ADR-0008). Builds on research 39 (the plot order).*

## 1. The problem
A blind judge scored the in-game village after #693 at 3.4 of 10: "a tidy model railway layout, not a real
village". Its first gap was layout and density, its second trees. Seen from the game camera (frames
`D:/build/692/after2`, pairs `D:/build/692/pairs`), every plot was one rectangle: a straight fence or hedge
on each side parallel to the road, one brown vegetable rectangle of 65-300 cells, one or two bare fruit trees,
one shed, and grass everywhere else. Next to an aerial photo of a real street village the difference is
plain:
- **Real plots are full.** Each holds a cluster of small roofs (garage, shed, privy, wood store, hen house,
  sometimes a second small dwelling), a worked yard of gravel, concrete or mud, and only a small lawn.
- **Real plots are uneven.** Side boundaries are not parallel to each other or to the road, and they change
  material along their length (a hedge, then a fence, then a wall, then a gap).
- **Trees come in groups:** a small orchard block at the back, one big yard tree near the house, conifers in
  corners and along the field edge. Bare deciduous trees alone make a winter village look dead; the
  evergreens carry it.
- **Gardens are small and mixed:** several beds of different sizes and crops, not one dug field.

## 2. Sizes used
| Thing | Size used | Source / reasoning |
| --- | --- | --- |
| Single garage | 3 × 6 m, 2.4 m eaves | UK council minimum internal size 3.0 × 6.0 m ([Buckinghamshire](https://www.buckinghamshire.gov.uk/planning-building-and-environment/policy/local-planning-guidance/parking-guidance-for-new-developments/garage-provision-and-size/), [New Forest](https://newforest.gov.uk:443/article/2871/5-Car-Parking-Space-Size-Guide-on-Private-Developments)); a German precast maker gives about 3 × 6 m as the classic single ([Zapf](https://www.zapf-garagen.de/en/?p=13838)). The map draws it as 3 × 2 cells (6 × 4 m), the nearest whole-cell shape that holds 3 × 6 m. |
| Privy (now a store) | 1.2 × 1.5 m, about 2.1 m high, on one 2 m cell | typical outhouse 3-4 ft square, about 7 ft high ([Farmers' Almanac](https://www.farmersalmanac.com/outhouse-trivia)); 4 × 4 ft common build ([University of Alaska Fairbanks](https://www.uaf.edu/ces/publications/database/housing/outhouses-alaska.php)) |
| Hen house | 2 × 2 m on low posts, a run in the same cell | own estimate for a 6-10 bird village flock |
| Lean-to | 4 × 2 m on posts | own estimate |
| Small barn | 12 × 8 m, eaves 4 m, ridge 7 m | own estimate, half the farm's barn (26 × 12 m, `map01-buildings.md`) |
| Second small dwelling on a farm plot | 9 × 7 m, one storey and a loft | Central European farmsteads often kept a small house for the retired owners beside the main one (Czech *výminek*); a listed example has two rooms below and a granary above ([Trchalík homestead, Sumice](https://slovacko.cz/en/misto/sumice-the-trchalik-homestead)). Size is our own estimate. |
| Fruit trees in a block | 6 m apart | traditional standard plums 6-8 m, apples 8-10 m ([Natural England](https://publications.naturalengland.org.uk/file/81049), [PTES](https://ptes.org/campaigns/traditional-orchard-project/orchard-practical-guides/planting-fruit-trees/)); village gardens plant tighter than commercial orchards, so the lower end |
| Windbreak conifers | one row, 12 m apart along a hedge | farm windbreaks set large conifers 16-25 ft (5-8 m) apart in rows of three or more ([Iowa State](https://naturalresources.extension.iastate.edu/forestry/planning/windbreaks.html)); a village field-edge row is a thinner, older version, so wider spacing in one row |
| Scots pine as the yard evergreen | 10-16 m, crown from 4-6 m up | Scots pine is light-demanding and sheds its shaded lower branches, leaving a bare trunk under a high crown ([Saarinen et al. 2022](https://www.frontiersin.org/articles/10.3389/fpls.2022.817792/full)); orange upper bark ([Maine Forest Service](https://www.maine.gov/DACF/mfs/publications/handbooks_guides/forest_trees/pdf/scots_pine.pdf)) |

## 3. What this means for the game
- **Small roofs are cover the infantry can use.** Garages, privies, hen houses and lean-tos are the existing
  `shed` prop (light cover, blocks sight, no entry): nothing new in the sim. A barn and a cottage are
  buildings: garrisonable like any other.
- **The evergreen must not lie.** A spruce or yew is dense to the ground and would hide a man the sim can see
  (a standing lone tree has no sight effect, `destruction.md` §9). A Scots pine's crown starts above head
  height, so the picture and the rule agree. Dense evergreens appear only where the sim already blocks sight:
  thuja in a garden hedge, pines in the field-edge hedge.
- **Uneven boundaries cost nothing in rules.** The sim rasterises any line; a boundary at 5° to the street is
  as valid as a straight one. Gaps in a hedge are cells with no feature.
- **Clutter stays under the dressing caps** (`map01-dressing.md` §2): water butts, bins, compost bins, log
  stacks and wheelbarrows are `small` (under 1.2 m and 0.8 m across); a backless plank bench (0.45 m) is
  `soft`, stepped over; a washing line is two thin posts.

## 4. Sources
- Buckinghamshire garage size: https://www.buckinghamshire.gov.uk/planning-building-and-environment/policy/local-planning-guidance/parking-guidance-for-new-developments/garage-provision-and-size/
- New Forest parking guide: https://newforest.gov.uk:443/article/2871/5-Car-Parking-Space-Size-Guide-on-Private-Developments
- Zapf single garage: https://www.zapf-garagen.de/en/?p=13838
- Outhouse size: https://www.farmersalmanac.com/outhouse-trivia
- Outhouses in Alaska (UAF): https://www.uaf.edu/ces/publications/database/housing/outhouses-alaska.php
- Trchalík homestead, Sumice: https://slovacko.cz/en/misto/sumice-the-trchalik-homestead
- Natural England traditional orchards: https://publications.naturalengland.org.uk/file/81049
- PTES planting fruit trees: https://ptes.org/campaigns/traditional-orchard-project/orchard-practical-guides/planting-fruit-trees/
- Iowa State windbreaks: https://naturalresources.extension.iastate.edu/forestry/planning/windbreaks.html
- Saarinen et al. 2022, Scots pine crowns: https://www.frontiersin.org/articles/10.3389/fpls.2022.817792/full
- Maine Forest Service, Scots pine: https://www.maine.gov/DACF/mfs/publications/handbooks_guides/forest_trees/pdf/scots_pine.pdf
