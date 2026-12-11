# 24. Map props: what cars, sheds, woodpiles, bales and fences do to bullets, sight and feet (#248)

*Research behind `docs/design/props.md`. Sources are mixed: US Army range-safety and fortification
manuals for soil and wood, police and gun-press tests for cars (informal, but they all agree on the
main point). Numbers here pick the sim's **cover class**, not exact penetration depths: the sim has
three classes (`combat.md` §3.2), so the question for each prop is "none, light or heavy?".*

## 1. The sim's yardsticks
- **Heavy** cover = a stone wall: hit ×0.6, half the hits strike the cover, which stops anything with
  pen ≤ 2 (rifles, the 7.62 GPMG) and lets the 12.7 HMG and heavier through.
- **Light** cover = a hedge or a wood: hit ×0.7, stops nothing.
- **Opacity** in the 2D LOS: hedge and building 1.0 (blocks), a 1.2 m wall 0 (low, see over it).
  Something 1.4–1.6 m tall sits between the two: it hides a crouching or prone man but not the head and
  shoulders of a standing one, nor a vehicle.

## 2. Cars
- Doors and body panels are **concealment, not cover**: centreline rifle rounds and slugs go straight
  through doors; some pistol rounds stop. The **engine block** stops small arms, and wheels/axles give
  some protection low down. Every source says the same: crouch behind the front wheel, by the engine.
  ([Safariland CADRE](https://inside.safariland.com/blog/cover-and-concealment-what-your-vehicle-offers/),
  [US Concealed Carry door test](https://www.usconcealedcarry.com/blog/vehicle-ballistics-experiment-putting-a-car-door-to-the-test/),
  [Athlon: bullets vs cars](https://athlonoutdoors.com/article/bullets-vs-cars-cover/),
  [Officer.com patrol SUV](https://www.officer.com/vehicles-fleet/article/53081819/cover-vs-concealment-on-a-police-patrol-suv)).
- **Choice: heavy.** A soldier using a car (the sim puts him in a cell next to it) uses the engine end:
  "half the hits strike the cover and rifles stop" matches "engine block yes, doors no" better than light
  cover's "stops nothing". The HMG goes through, as it does through a car. Tractors (big cast engine,
  huge wheels) and a steel farm trailer bed fit the same class.
- **Height 1.4–1.6 m → opacity 0.5** (peek): one car halves what is seen through it; two in a row block.

## 3. Woodpiles and manure heaps
- Earth: US range-safety tables give packed earth of about 81 cm against 5.56 mm and 122 cm against
  7.62 mm for positive protection from single rounds; a fortification course gives 30 cm of earth, logs or
  sandbags as resisting small arms in practice ([DA PAM 385-63](https://www.marines.mil/Portals/1/Publications/DA%20PAM%20385-63.pdf),
  [EN0065 Field fortifications](https://ia601608.us.archive.org/5/items/military-field-manuals-and-guides/FieldFortificationsEn0065.pdf)).
- Wood: older British engineering tables give soft wood around 120 cm and oak around 70 cm as
  "rifle-bullet proof" ([Frontline Ulster summary](https://frontlineulster.co.uk/field-fortifications-how-thick-was-thick-enough/)).
- A farm woodpile is 1–2 m deep of split logs (gaps in it); a manure heap is metres of packed dung and
  straw, as dense as wet soil. Both stop most rifle rounds most of the time, neither stops a .50.
- **Choice: heavy.** Same class as a wall; the sim's 0.5 "struck" share covers the gaps in a woodpile.
  Height 1.2–1.8 m → opacity 0.5, like a car.

## 4. Hay and straw bales
- No good rifle data found. Archery sources: baled straw (3–8 lb/ft³) is too loose even to stop arrows
  reliably ([US patent 5290042](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/5290042));
  a dense round bale stops more, but nobody fights behind one for its armour.
- **Choice: light** (hides you, stops nothing), as the issue asked: "hay stops nothing, an engine block
  does". Fun reason too: bales are the field's hiding place, not its bunker. Stacked two high (2.4 m)
  they block sight (opacity 1.0, peek, like a hedge).

## 5. Sheds, outhouses, bus shelters
- Boards and corrugated tin stop nothing from a rifle; they are walls you can't see through.
- A precast concrete bus shelter would be real cover on three sides, but it has an open front and a glass
  or mesh panel; one per map, so it joins sheds rather than adding a type.
- **Choice: light, opacity 1.0, no peek** (a solid wall 2 m+ high: you cannot look over it), impassable
  on foot like a building but **not** garrisoned (too small for the floor-area-per-man rule of `buildings.md` §3).
  A tank pushes through (×3.0).

## 6. Garden fences
- Picket, mesh or chain-link at 1.0–1.5 m: see-through, stop nothing, but a man in kit must climb it
  (a few seconds) and a car can't drive along a garden through them. A tank flattens it.
- **Choice: cover none, concealment 0.1, opacity 0;** foot ×2.0 (half the wall's 3.0: lower, but it
  sways and has no top to grip), wheeled impassable (keeps wheels on roads, as walls do), tracked ×1.0.

## 7. Marsh reeds (looked at, deferred)
Common reed (*Phragmites*) grows 2–3 m and a dense bed hides a standing man at a few metres. A
marsh `opacity_per_m` of about 0.025 (40 m of reed bed blocks, forest is 0.02 / 50 m) would let reeds be
drawn at full height. Deferred: it changes every LOS across map 01's marsh and the AI balance of #243;
props first, then measure. Until then the dressing caps reeds at 1.2 m (`map01-dressing.md` §4).

## Sources
- [Safariland CADRE: cover and concealment, what your vehicle offers](https://inside.safariland.com/blog/cover-and-concealment-what-your-vehicle-offers/)
- [US Concealed Carry: vehicle ballistics, car door test](https://www.usconcealedcarry.com/blog/vehicle-ballistics-experiment-putting-a-car-door-to-the-test/)
- [Athlon Outdoors: bullets vs cars](https://athlonoutdoors.com/article/bullets-vs-cars-cover/)
- [Officer.com: cover vs concealment on a patrol SUV](https://www.officer.com/vehicles-fleet/article/53081819/cover-vs-concealment-on-a-police-patrol-suv)
- [DA PAM 385-63 Range Safety](https://www.marines.mil/Portals/1/Publications/DA%20PAM%20385-63.pdf)
- [Subcourse EN0065 Field Fortifications](https://ia601608.us.archive.org/5/items/military-field-manuals-and-guides/FieldFortificationsEn0065.pdf)
- [Frontline Ulster: field fortifications, how thick was thick enough?](https://frontlineulster.co.uk/field-fortifications-how-thick-was-thick-enough/)
- [US patent 5290042, archery target (straw bale density)](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/5290042)
