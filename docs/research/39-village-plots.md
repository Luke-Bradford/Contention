# 39. Village plots: boundaries, gates, gardens, yards (#682)

*Why map 01's houses get the plots in `docs/design/map01-plots.md`. Proportions and how a plot works only;
no real place is copied (PO 2026-12-11, ADR-0008).*

## 1. The problem
After #667 the village's buildings have real sizes, but they stand on one sheet of grass (lead review of
#677). From the game camera (40–150 m) a village block is mostly plot: boundary, garden, trees, a shed, a
yard, a path. That ground is also where infantry fight, so it belongs in the map, not only in the picture.

## 2. How a plot in a lowland Central European street village is laid out
A street village (German *Straßendorf*, the *Reihendorf* family) is a row of rectangular plots on each side of
one road. Each plot runs back from the street: the house at the front, the yard and outbuildings beside or
behind it, then the vegetable garden, then fruit trees, and at the back the fields or a hedge onto them
([Reihendorf](https://en.wikipedia.org/wiki/Reihendorf), [Zeilendorf](https://en.wikipedia.org/wiki/Zeilendorf);
the planned-plot definition, Klaar 1942, is summarised in
[CORP 2026 paper 139](https://archive.corp.at/cdrom2026/papers2026/CORP2026_139.pdf)). A village further
south-east described the same order front to back: house on the street, yard and sheds, hay barn, plum
orchard, a line of walnut trees ([Viscri](https://artsandculture.google.com/asset/viscri-aerial-view/fwHJ7LNWsteCRQ)).
The same order works for map 01 because its houses already stand at the front of each plot, on the street line
(`map01-buildings.md` §3).

| Part | What it is | Typical size (used as a range, not a measurement) |
| --- | --- | --- |
| street front | a fence on the street line, with a drive gate and a wicket; today often metal or wood panels on a low brick or concrete plinth | drive gate about 4 m, wicket at least 0.9 m clear ([Murator](https://muratordom.pl/ogrod/ogrodzenia/jakie-wymiary-powinna-miec-furtka-okreslaja-to-przepisy-aa-GxVr-GSQk-Bc4k.html); a 4.0 m gate with a 0.9 m wicket, both 1.5 m high, is a stock set: [Adeo catalogue](https://media.adeo.com/media/5543089/media.pdf)) |
| front garden | grass and flowers between the fence and the house | 3–8 m deep |
| yard | worked ground beside or behind the house: woodpile, shed, car, washing line | as wide as the plot, 5–15 m deep |
| vegetable garden | dug beds in rows; bare soil and stalks in late autumn | the middle third of the plot |
| orchard | apple, plum or walnut trees at the back | 2–6 trees, 5–8 m apart |
| side boundaries | between neighbours: a mesh or wooden fence, or a hedge | the plot's full depth |
| back boundary | the hedge or ditch onto the fields | shared by the whole row |
| outbuildings | garden shed, outhouse, woodpile under a tin sheet | 2–3 m square, 0–2 per plot |
| path | slabs or worn earth from the gate to the front door | 1–1.5 m wide |

A farmstead does the same round a yard: the house, the barn and the sheds face a muddy worked yard that the
track enters by a gate; the kitchen garden and a few fruit trees sit behind the house, fenced off from the
animals and the tractor.

## 3. What this means for the game
- **Boundaries are cover and concealment.** A hedge blocks sight (`combat_rules.json` → `features.hedge`,
  opacity 1.0) and gives light cover; a garden fence hides almost nothing (concealment 0.1, opacity 0) but
  stops wheels and slows men (props.md §2). A side boundary between neighbours therefore decides whether a
  squad can see down the row of gardens.
- **Gates are where the boundaries open.** In the sim a road or track cuts a gap in a hedge or wall
  (`maps.md` §3, step 3), and a fence is kept 2 cells clear of tracks (props.md §4.1). A path from the street
  to the door is therefore also the gate: it is the gap that the map draws.
- **A vegetable plot in late autumn hides little and covers nothing.** Dug beds and stalks are like the
  map's fields (`field`: no cover, concealment 0.25, slower going), not like the clutter of built-up ground
  (`urban`: light cover). The yards and front gardens keep `urban`.
- **Trees do not change the fight until they fall.** A standing lone tree has no effect on sight, cover or
  movement (`destruction.md` §9); a felled one lays a trunk that is heavy cover and stops wheels (§10).

## 4. Sources
- Reihendorf: https://en.wikipedia.org/wiki/Reihendorf
- Zeilendorf: https://en.wikipedia.org/wiki/Zeilendorf
- Street-village plot definition (Klaar 1942, cited): https://archive.corp.at/cdrom2026/papers2026/CORP2026_139.pdf
- Plot order in a village (aerial view and caption): https://artsandculture.google.com/asset/viscri-aerial-view/fwHJ7LNWsteCRQ
- Wicket width rule: https://muratordom.pl/ogrod/ogrodzenia/jakie-wymiary-powinna-miec-furtka-okreslaja-to-przepisy-aa-GxVr-GSQk-Bc4k.html
- Drive gate and wicket set sizes: https://media.adeo.com/media/5543089/media.pdf
