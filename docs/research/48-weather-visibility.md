# 48. Weather and visibility as sim state (#913)

Research behind `docs/design/weather.md`. Question: which few weather rules make fog, mist and rain matter
on the slice's 1 km map, can be built deterministically on the built LOS walk (`combat.md` §1, §6.6), and
let Unreal draw fog and dust that never hides what the sim shows (CLAUDE.md golden rule 3)? And: is the
dust a shell throws up sim smoke or cosmetic only?

## 1. Real numbers (and where they are bent)
| Fact | Real | Game | Source |
| --- | --- | --- | --- |
| How visibility is measured | meteorological optical range (MOR): the path over which light from a source falls to 5 % of its strength | `sight_m`: the distance at which the weather alone blocks sight (opacity 1) | MOR definition, Montero-Martínez et al., *Atmósfera* (rain and MOR) |
| Fog | horizontal visibility < 1 km (WMO) | `fog` 300 m, `dense_fog` 120 m | WMO Cloud Atlas, "fog compared with mist" |
| Mist | droplets, visibility ≥ 1 km, relative humidity > 95 % ("light fog") | `mist` 1,000 m | WMO Cloud Atlas; Met Office, "difference between mist, fog and haze" |
| Haze | dry particles (dust, smoke), visibility usually a few km | `haze` 2,000 m | Met Office (same page) |
| Fog that warrants a public warning (UK) | below 180 m | `dense_fog` 120 m | Met Office (same page) |
| Rain | visibility falls with rain rate as a power law; the fitted constants differ between studies; heavy rain is > 7.6 mm/h | `rain` 2,000 m, `heavy_rain` 600 m | FOGDEW 2010 rain-visibility parameterisation; Montero-Martínez et al. |
| Thermal sights in fog | long-wave thermal sees much further than the eye in light to moderate fog; the advantage shrinks in dense fog; rain and a wet window cut it too | **v1: weather blocks every sight alike** (as smoke does, `combat.md` §6.6) | FLIR, "Can thermal imaging see through fog and rain?"; Axis thermal camera white paper; *J. Imaging* 2022 (thermal pedestrian detection in fog) |
| Dust raised by HE | test programmes on artillery-raised dust (US Dusty Infrared Tests I-III, 1978-80, live 155 mm fire) measured the clouds for several tens of seconds after a burst | 81 mm: 12 s (thick for about 6 s); 120 mm: 15 s; 152/155 mm: 20 s | DTIC reports on DIRT and on dust from surface explosions (no clean "seconds of obscuration" figure found) |
| Smoke and weather | (no primary figure found in this pass) Smoke hangs low and long in still, stable air (fog, mist, early morning); rain washes smoke and dust out of the air; wet ground throws up mud, not dust | smoke life × 1.25 in mist, × 1.5 in fog; dust life × 0.5 in rain, × 0.25 in heavy rain | design judgement from standard micrometeorology; the numbers are ours |

**Opacity grows linearly with distance, not exponentially.** Real contrast falls as `exp(−3.0 L / MOR)`
(5 % at the MOR). The built LOS sums opacity linearly and spotting multiplies the range by
`1 − opacity` (`combat.md` §2.1), so a weather term `L / sight_m` keeps the same shape as forest and smoke:
at half of `sight_m` a target is half as visible (real: 22 %). **Fun first:** the linear term is kinder at
mid range, so a fog battle still has firefights at 100-200 m instead of only at bayonet range.

**`sight_m` is the real MOR of each preset**, not a compressed number. The game's eye is compressed
(infantry spot a man walking in the open at 400 m, `combat.md` §2.1), but the camera is at real scale: the
fog Unreal draws must thin out at the same distance in metres as the sim's, so the preset's distance is
the one the picture shows.

## 2. How other games do it
- **Combat Mission** (Battlefront): weather and time set per scenario (fog, rain, snow, dusk); they cut the
  maximum sight distance and spotting, and wet ground affects mobility. Lesson kept: a scenario-set state
  that every spotting check reads.
- **Company of Heroes 2** (Relic): blizzards cut sight radius on some winter maps, plus a cold mechanic;
  most weather is look only. Lesson kept: sight reduction must be shown to the player (a readout).
- **Steel Division / WARNO** (Eugen): weather is look only in most modes. Lesson: easy to read, but fog
  the picture shows and the rules ignore makes rule 3 impossible.
- **Close Combat**: no weather in sight rules. Shell bursts leave short smoke/dust on the tile grid that
  blocks sight for a few seconds. Lesson kept: dust as a short cloud on the same per-cell walk as smoke.

## 3. Why these shapes
- **One uniform term on the ray** (`L / sight_m`), added where smoke is read (`World::sightOpacity`), costs
  one division per ray and reaches every rule that reads sight: spotting, engaging, hit chance, observed
  fire, missile guidance, the smoke-on-the-move drill's "screened" check. Cover choice reads the grid only, as
  for smoke (smoke and weather are not cover).
- **Weather is a schedule, not state.** A scenario sets a starting preset and timed changes; every number
  is a function of the tick, so nothing new needs hashing except the schedule itself (as the victory
  rules are hashed only when present, `world.cpp`).
- **Smoke and dust life are set at the cloud's birth.** A cloud's life and fade come from data times the
  weather's multiplier at that tick, then stay fixed: the cloud list stays as built, and a later weather
  change does not rewrite clouds in the air.
- **Dust as sim smoke, not cosmetic.** The effects rebuild (#904) draws shell bursts with a dust hang that
  lasts seconds. If that dust is cosmetic, either it hides men the sim says are seen (rule 3 broken) or it
  must stay thin and short (no punch). A short, half-density sim cloud lets the drawn hang be thick where
  the sim's disc is, and it gives fire and manoeuvre with mortars a real cost: the barrage blinds the
  position for seconds. Only indirect HE makes sim dust: a tank's HE round would blind its own next shot at
  the same target, and its burst is small (`vfx.json` column 3 s).

## 4. Measured on the slice (prototype)
See `docs/design/weather.md` §9 for the tables; scratch copy of simcore on `123913b` with switches for
each rule (outside the repo, not in git), AI vs AI, seeds 1-600, 36,000 ticks.

## 5. How fast a morning fog lifts (#1066)
Radiation fog (the still, clear-night ground fog of a valley morning) usually clears soon after sunrise as the
ground warms; in colder, calmer weather it can last into the afternoon (Met Office, types of fog). Thin, shallow
fog lifts first; a deep fog lasts longer (Smith, UEA thesis). Real fog clears over the morning, not in
minutes. **Fun first:** the slice's fog thins to mist in two minutes and to haze by six (`weather.md` §2.3), so a
16-minute battle sees the whole change. The order is the real one, fog then mist then haze, one step at a
time, as the PO asked (2026-12-15).

## Sources
- [WMO International Cloud Atlas: fog compared with mist](https://cloudatlas.wmo.int/en/fog-compared-with-mist.html)
- [Met Office: what is the difference between mist, fog and haze?](https://metoffice.gov.uk/learning/fog/difference-mist-and-fog)
- [Montero-Martínez et al., the influence of rainfall on the extinction coefficient and the meteorological optical range, *Atmósfera*](https://www.revistascca.unam.mx/atm/index.php/atm/article/view/53491)
- [FOGDEW 2010: rain and visibility parameterisation (abstract 112)](https://meetingorganizer.copernicus.org/FOGDEW2010/FOGDEW2010-112-1.pdf)
- [FLIR: can thermal imaging see through fog and rain?](https://www.flir.com/discover/rd-science/can-thermal-imaging-see-through-fog-and-rain/)
- [Axis: thermal cameras white paper](https://whitepapers.axis.com/thermal-cameras)
- [Thermal pedestrian detection in fog, *Journal of Imaging* (2022), DOAJ](https://doaj.org/article/b52f28fd6abb4a6da4c9ac6e24915ef8)
- [DTIC ADA073330 (Dusty Infrared Test I)](https://apps.dtic.mil/sti/pdfs/ADA073330.pdf)
- [DTIC ADA111994 (crater and dust comparisons)](https://apps.dtic.mil/sti/tr/pdf/ADA111994.pdf)
- [Met Office: what are the different types of fog?](https://weather.metoffice.gov.uk/learn-about/weather/types-of-weather/fog/types-of-fog)
- [D. Smith, radiation fog life cycle, PhD thesis, University of East Anglia (2020)](https://ueaeprints.uea.ac.uk/id/eprint/79753/1/2020SmithDPhD.pdf)
