# 31 — Anti-tank missiles: launchers per team, guidance, flight time, smoke (#367)

Background for `docs/design/vehicles.md` §10. Question from #367: after vehicle damage by facing (#149,
PR #366) light ATGMs looked decisive ("MBTs die at tick 0"). What do real light ATGMs do, and what in our
data made them so strong?

## 1. What the measurement showed first
Runs on the home server, 2026-12-08: `simcli` from PR #366's head (`f7e19c1`) and from `main` before it
(`07b4764`), with a trace patch (scratch only) that logs every Shot/Hit/Penetration/Kill on an MBT.

- **The tick-0 kills are older than #149.** In the toy demo (`--demo 1`, `submitDemoSkirmish`), both sides
  spawn on an open plain with MBTs 620 m apart: every unit is inside every AT weapon's range and spotted on
  the first spotting pass (a stationary MBT is seen at 600 × 2.5 × 0.6 = 900 m by another MBT). On `main`,
  79 of 80 MBTs (40 seeds) already died in the first second, mostly to the 120/125 mm guns. #149 changed
  which weapon kills them, not when.
- **Every member of an AT team carried a launcher.** `combat.md` "Units in the world": everyone carries the
  unit's first weapon and each further weapon goes to one of the last members. `adc_at_team` listed only
  `atgm_light`, so its 3 men were 3 launchers (6 missiles a minute); `edp_at_team` (`atgm_light;at_rocket`)
  was 2 ATGMs + 1 RPG. A real ATGM team is one launcher (gunner) plus an assistant carrying reloads.
- **Top attack mattered less than launcher count.** 100-seed slice, PR #366 code: removing `atgm_light`
  from `top_attack_weapons` alone moved MBT median survival 446 → 474 s; one launcher per team moved it
  446 → 576 s.

## 2. Real light ATGMs
| system class (real) | guidance | attack | speed / time of flight | min range | notes |
| --- | --- | --- | --- | --- | --- |
| Javelin-class (US) | fire-and-forget, imaging IR, lock before launch | top (default) or direct | ~4.6 s to 1,000 m, ~14.5 s to 2,000 m (soft launch, lofted) | 150 m top attack, 65 m direct | passive: no laser for a warner to detect |
| Metis-M-class (RU) | SACLOS, wire | direct | ~200 m/s; ~5.6 s to 1,000 m (original Metis) | 80 m | the gunner must keep the sight on the target until impact |
| Kornet-class (RU) | SACLOS, laser beam riding | direct | ~300 m/s (subsonic) | 100–150 m | the beam can trip a tank's laser warning receiver |

- Top attack is a feature of some modern fire-and-forget missiles (Javelin, Spike in top-attack mode, NLAW
  overfly, HJ-12-class), not of light ATGMs in general. Much of the world's stock is command guided
  (SACLOS) and strikes the facing it sees.
- **Countermeasures.** Shtora-type suites pair a laser warning receiver with smoke grenades that make a
  screen 50–80 m from the tank in 1.5–3 s. Smoke defeats command guidance by breaking the gunner's line of
  sight; a fire-and-forget seeker that has locked can keep tracking, but multispectral smoke can break the
  lock. Effectiveness against modern missiles is debated, and no independent trial data was found: our
  numbers are game numbers.
- **Kill shares for top hits.** A roof hit by a tandem warhead penetrates every MBT roof. What it does next
  depends on the layout: carousel autoloaders under the turret burn; tanks with separated ammunition and
  blow-out panels often lose mobility or firepower with the crew alive. A single kill share for "top"
  is a blend; 55% (#136) read as "every hit kills" once every hit penetrates.

## 3. Variants measured (100 seeds unless noted; PR #366 code)
Slice = `simcli $M slice --ticks 36000 --ai 0,1`; AI demo = `simcli $M demo --ticks 36000 --ai 0,1`
(`$M = --seed N --data D --map-file data/maps/greybox_01/map.json --scenario`). "Survival" = median over
all MBTs of the death tick, or the match end for survivors. "MBT kill share" = kills by MBTs / all kills.

| variant | slice MBT survival | slice ATGM kills of MBTs | slice MBT kill share | slice wins ADC/EDP | AI demo survival | AI demo kill share |
| --- | --- | --- | --- | --- | --- | --- |
| `main` before #149 (`07b4764`) | 523 s | 61 | 19% | 53 / 47 | 239 s | 27% |
| PR #366 as is | 446 s | 68 | 16% | 39 / 61 | 242 s | 26% |
| #366, `atgm_light` not top attack | 474 s | 63 | 17% | 39 / 61 | – | – |
| #366, one launcher per team | 576 s | 36 | 18% | 41 / 58 (1 draw) | 245 s | 28% |
| one launcher + not top attack | 610 s | 31 | 18% | 45 / 55 | 252 s | 28% |
| one launcher + softer top row | 593 s | 33 | 18% | 45 / 55 | 245 s | 28% |
| **chosen:** one launcher + SACLOS split + softer top row | **592 s** | **29** (23 `atgm_command`, 6 `atgm_light`) | **19%** | **47 / 53** | **255 s** | **28%** |

- Slice ATGM-kill counts are MBT deaths whose killing hit was a missile; slice has about 1.9 MBTs per match.
- The slice win split under PR #366 (39/61) moved from `main`'s 53/47 for reasons other than missiles (the
  "not top attack" row is still 39/61); the chosen data brings it back inside the lead's 40/60 bar.
- 20- and 40-seed splits swing ±5–8 between harmless variants (`docs/research/22-ai-vs-ai-balance.md`), so
  only the 100-seed rows are balance claims.

## 4. Toy demo spacing (prototype, scratch patch of `submitDemoSkirmish`)
40 seeds, 2,400 ticks, chosen data. "≤ 1 s" = MBT deaths in the first 20 ticks.

| spawn rows | MBT gap | MBT deaths ≤ 1 s | MBT deaths ≤ 60 s | MBT survival median |
| --- | --- | --- | --- | --- |
| as built | 620 m | 32 | 43 | 30 s |
| each side moved back 150 m | 920 m | 0 | 40 | 63 s |
| each side moved back 250 m | 1,120 m | 0 | 41 | 48 s |

Moving back takes every unit out of stationary spotting range, so the first shot follows a visible advance.
The tanks still meet early: a moving MBT is seen at 600 × 2.5 × 1.0 = 1,500 m, so this is a spacing fix,
not a balance fix (the toy demo has no terrain to hide in).

## Sources
- US Army FM 3-21.71 / 3-21.94 appendix F (Javelin: ToF ~4.6 s at 1,000 m and ~14.5 s at 2,000 m; ranges
  150 m top attack, 65 m direct), via globalsecurity.org:
  https://www.globalsecurity.org/military/library/policy/army/fm/3-21-71/appf.htm
- Australian Army, Javelin: https://army.gov.au/equipment/support-weapons/javelin
- FGM-148 Javelin (CSIS Missile Threat): https://missilethreat.csis.org/missile/fgm-148-javelin/
- 9K115-2 Metis-M (speed ~200 m/s, min range 80 m): https://en.wikipedia.org/wiki/Metis-M ;
  Rosoboronexport Metis-M1: https://roe.ru/en/production/land-forces/missile-systems-multiple-rocket-launchers-mrl-atgm-systems-and-field-artillery-guns/atgm-systems/metis-m1-anti-tank-guided-missile-system/
- Original 9K115 Metis time of flight (~5.6 s to 1,000 m): https://en.valka.cz/topic/view/26889
- 9M133 Kornet family (speed ~300 m/s, min range 100–150 m): https://www.wikipedia.org/wiki/Kornet-EM ;
  https://old.weaponsystems.net/weaponsystem/BB06%20-%20AT-14%20Spriggan.html
- Shtora-1 (laser warning, smoke screen 50–80 m out in 1.5–3 s): https://en.wikipedia.org/wiki/Shtora ;
  Army Recognition analysis of its limits: https://armyrecognition.com/focus-analysis-conflicts/army/analysis-defense-and-security-industry/focus-shtora-aps-an-outdated-russian-response-to-guided-missile-threats
- Crew-loss and kill-category background: `docs/research/15-vehicle-damage.md`.
