# 23 — Combat effects: what the real thing looks like (#245)

Background for `docs/design/combat-vfx.md`. Engine-side research (Niagara, Data Channels, six-way smoke,
overdraw, significance) is spike 04 (`04-combat-vfx-weather-audio.md`); this note covers the real-world
look the numbers start from, and how sure we are of each.

## 1. Tracers
- **Ratio.** Machine-gun belts are normally loaded one tracer in five rounds ("4 ball : 1 tracer", "4B1T")
  in both 5.56 mm and 7.62 mm; 1 in 4 is less common. Sources: Wikipedia "Tracer ammunition"; army.ca forum
  threads (soldiers' accounts, not an official specification). Riflemen carry ball; some load a few
  tracers at the end of a magazine as a "nearly empty" cue (ar15.com forum, anecdotal). Design: MG 1 in 2
  sim Shots ≈ 1 in 6 rounds (one Shot ≈ 3 rounds, see the design §3.2); rifles none.
- **Colour.** Strontium salts burn red: the basis of standard NATO tracers (RUAG tracer catalogue:
  "red tracer charge"). Soviet/Russian and Chinese tracers burn green from barium salts; the 7.62×54R T-46
  is green-tipped and burns about 3 s (Wikipedia 7.62×54mmR; Soviet headstamp guides). Exceptions exist
  (Nammo sells a green NATO-qualified 7.62×51 tracer). Design: red-orange for the western-heritage
  factions, green for the Soviet/Chinese-heritage ones; cosmetic only.
- **Burn-out.** No published figure was found for 5.56 or 7.62 NATO tracers; one first-hand account gives
  about 900 m for .50 calibre. **Unverified**; the design does not depend on it (the HMG reaches 1,500 m in
  data, and the drawn tracer simply runs to the end point).
- **Muzzle velocities** (general reference values, not re-verified for this note): 5.56 mm ≈ 900–950 m/s,
  7.62 mm ≈ 830–850 m/s, 12.7 mm ≈ 850–900 m/s, 30 mm autocannon ≈ 1,000–1,400 m/s, 120 mm APFSDS ≈
  1,650–1,750 m/s, unguided anti-tank rocket ≈ 120–300 m/s, ATGMs ≈ 150–300 m/s, 40 mm high-velocity
  grenade ≈ 240 m/s. The design's speeds are round numbers inside these ranges and are then capped
  (`max_flight_s`) because the sim resolves every shot at once.

## 2. Craters and blasts
- Crater depth is generally about half the crater radius, varying strongly with soil (Armament Research
  Services, "An Introduction to Crater Analysis"). Crater size predicts charge size only to a factor of two
  or more, so a fixed decal size per weapon is as good as a formula.
- 81 mm mortar on ice/snow: mean apparent crater radius 1.15 m, depth 0.16 m (US Army CRREL SR 95-02).
  On soil it will differ; the design uses 1.2 m for the 81 mm scorch decal and scales up with calibre
  (120 mm 1.8 m, 122 mm rocket 2.0 m, 152/155 mm 2.5 m). **Fun first** for the bigger ones: no 155 mm
  soil figure was found; 2.5 m is a judgement.
- Dirt column heights and camera-shake amplitudes are judgement, picked so the biggest shell's column
  (20 m) stays readable at the far camera (≥ 12 px at 1.13 px/m) and the smallest (40 mm, 3 m) stays a
  minor event.

## 3. Smoke
- Hand and discharger smoke is greyish-white; white phosphorus (WP) bursts throw burning white streamers
  and then a very white, quickly building cloud. The design gives mortar smoke shells the WP look and
  keeps the sim's no-wind disc (`combat.md` §6.2).

## 4. Sources
- [Tracer ammunition (Wikipedia)](https://en.wikipedia.org/wiki/Tracer_ammunition)
- [army.ca: how common are tracer rounds](https://army.ca/forums/threads/how-common-are-tracer-rounds.145365/page-2)
- [accuratereloading.com .50 cal forum (burn-out, anecdotal)](https://forums.accuratereloading.com/eve/forums/a/tpc/f/619104082/m/9581001652)
- [7.62×54mmR (Wikipedia)](https://en.wikipedia.org/wiki/7.62%C3%9754mmR)
- [RUAG tracer ammunition catalogue](https://issuu.com/ruagcom/docs/tracer_ammunition_en_low)
- [Nammo 7.62 mm NATO tracer, non-toxic (green)](https://www.nammo.com/products/ammunition/small-caliber-ammunition/7-62mm-series/7-62-mm-x-51-nato-tracer-non-toxic-9/)
- [Soviet 7.62×54R headstamps (T-46 green tip)](https://sks-files.com/Pictures/Russian/FAQ/Russian_Soviet_7_62x54r_headstamps.pdf)
- [ARES: An Introduction to Crater Analysis](https://armamentresearch.com/an-introduction-to-crater-analysis/)
- [US Army CRREL SR 95-02 (81 mm craters on ice)](https://coldregionsresearch.tpub.com/SR95_02/SR95_020018.htm)
