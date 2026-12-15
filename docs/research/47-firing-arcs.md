# 47. Firing arcs, traverse and set-up: real values and what games do (#912)

Background for `docs/design/arcs.md`. Each number below says where it came from and how much to trust it. Where
no source was found, the design's value is marked an estimate there. Searched 2026-12-15; manufacturer and
encyclopedia figures are claims, not trial results.

## 1. Gun traverse (turrets and weapon stations)
| System (real) | Figure | Source | Trust | Used for |
| --- | --- | --- | --- | --- |
| M1 Abrams turret | 9 s per 360° (40°/s) | Wikipedia, M1 Abrams infobox ("traverse 9 seconds/360 degrees") | medium (encyclopedia, widely repeated) | `adc_mbt` 40 |
| Leopard 2 turret | about 9–10 s per 360° | War Thunder forum posts (a 2A4 table at ~40°/s; a video of a Spanish Leopard 2 at ~10 s) | low (user reports) | confirms the western MBT figure only |
| T-72 / T-90 turret | 24°/s maximum (15 s) | WION photo article "why US tanks can spin their turrets faster" (no citation, AI-labelled photos) | low | `edp_mbt`: real would be 24; design uses 30 (fun first, `arcs.md` §2.1) |
| M2/M3 Bradley turret | 6 s per 360°; maximum slew 60°/s (TOW launcher 15°/s) | Wikipedia M3A2 infobox; US Army ordnance course OD1609, turret equipment data | medium-high (Army training text) | `adc_ifv` 60; floor for remote weapon stations |
| BMP-2 turret | 360° in 10.28 s (35°/s) | Wikipedia BMP-2 | medium | `edp_ifv` 36 |
| Remote weapon stations (CROWS class) | not found in this search | — | — | 60°/s used as a floor (any modern station slews at least as fast as the Bradley turret); **estimate** |

**Hull turn rate.** No primary source gave a neutral-steer or pivot rate for a modern MBT in this search. The built
tracked rate (`mobility.csv` → `turn_rate_degs` 20°/s, `vehicles.md` §2.1, #97) stays: it is slower than every
turret above, so "turn the gun, not the hull" is the fast answer, as it is in reality.

## 2. Machine guns
| Item | Figure | Source | Trust |
| --- | --- | --- | --- |
| M122 tripod traverse-and-elevation (T&E) mechanism | 100 mils total traverse (50 right, 50 left; about ±2.8°), 1 mil per click | armystudyguide.com, M122 tripod; US Army TM extracts (bartonccc.edu mounts) | medium-high |
| USMC traversing bar on the same tripod family | about 450 mils left, 425–430 right of centre (free traverse across the bar, ±25°) | USMC machine-gun gunnery manual extract | medium |
| GPMG sustained-fire role | tripod, C2 optical sight, two-man team; light role on the bipod | British Army, General Purpose Machine Gun page; Forces News | high (role); no time given |
| Time to bring a GPMG or M240 into action | not found | FM 3-22.68 table of contents only | — |

**What this means for the design.** A tripod gun is laid on a narrow sector (a few degrees on the T&E, about ±25°
across the bar) and is slow to bring into action; a bipod gun is fast and the gunner turns with it. The design
takes the bipod's speed (3 s set-up, 2 s to pack) and a 90° arc, wider than the traversing bar: **fun first**, so
that a team covers a whole street or field edge and the arc still decides what it watches.

## 3. Anti-tank missiles
| Item | Figure | Source | Trust |
| --- | --- | --- | --- |
| Metis-M (tripod, wire-guided) | travelling to firing position, and back, in 15–20 s; 3–4 launches a minute | Wikiwand, 9K115-2 Metis-M | medium |
| Kornet (tripod) | set-up and breakdown under a minute | War Thunder forum (uncited) | low |
| Javelin launch unit and seeker | battery-coolant unit: 4 minutes of operating time, argon cooled; the seeker must cool before lock; no seconds figure found | GlobalSecurity Javelin design page; inetres.com technical data | medium (no time) |

`edp_at_team`'s LT-3 is a Metis-class weapon: 15 s set-up (the real low end), packing 5 s (**fun first**). The
ADC LT-2 is a Javelin-class shoulder weapon: no arc; 8 s set-up stands for power-up and seeker cool-down,
an **estimate** (no source gives seconds).

## 4. Mortars
| Item | Figure | Source | Trust |
| --- | --- | --- | --- |
| M252 81 mm, traverse from centre | about 100 mils right or left (10 handwheel turns) | FM 23-90 ch. 4 (GlobalSecurity) | high |
| M252 traverse moving the mount, baseplate fixed | 190 mils | same table | high |
| M3A1 baseplate | 6,400 mils (all round) by moving the bipod round the baseplate | same table (M29A1 data) | high |
| Self-propelled 120 mm, first round after halting | under 30 s to the first round on target (Cardom, maker's claim, quoted in trade press); about 30 s, "80 % faster than the towed mortar" (SRAMS Mk II, Janes); under 20 s to deploy (EMOC, maker's claim) | StrategyPage; Janes; Army Recognition | medium (claims) |
| US Army aim for a vehicle mortar | stop, emplace and fire the first round within one minute | army.mil, Yuma Proving Ground article | medium (a requirement, not a result) |
| Towed 120 mm emplacement | not found; the SRAMS figure implies about 2.5 minutes | inferred | low |

**What this means for the design.** The built set-up times (`indirect-fire.md` §3.2: 8 s for the 81 mm, 15 s for
the 120 mm) are already **fun first**, faster than any ground mortar is really brought into action. The laid sector
is the new rule: within the traverse mechanism (±100 mils, about ±5.6°) a shift is a few handwheel turns; beyond it
the crew moves the bipod (a large deflection change). The design's ±15° is the mechanism plus one bipod shuffle,
and a re-lay costs one built set-up.

## 5. What games do
- **Company of Heroes** (Relic): heavy machine guns and anti-tank guns have a visible firing arc, a set-up and a
  tear-down; the player sets the facing when he orders the move; a gun turns slowly when a target is outside its
  arc. Turreted vehicles turn their turret on their own; turret speed differs by vehicle. The arc on the ground is
  the most legible part of the system, which is why `arcs.md` §10 draws it.
- **Combat Mission** (Battlefront): covered arcs are an order (the player draws a sector or a radius); crews of
  heavy weapons must deploy before firing, and deploying takes longer for heavier weapons; turret rotation is
  simulated per vehicle.
- **Taken:** the CoH shape (arcs drawn on the ground, set-up and tear-down, facing set by the move) with CM's per-unit
  real traverse values, no covered-arc order (the facing is the arc), and re-aim only when the team is shot at
  (`arcs.md` §5.3). These are descriptions of how the games play, from player-facing knowledge; no timings from them
  are used.

## 6. Sources
- [M1 Abrams, Wikipedia](https://wikiwand.com/EN/M1_Abrams)
- [Leopard 2A7 turret rotation speed, War Thunder forum](https://forum.warthunder.com/t/leopard-2a7-turret-rotation-speed/56375)
- [Why US tanks spin their turrets faster, WION](https://www.wionews.com/photos/why-us-tanks-can-spin-their-heavy-turrets-much-faster-than-russian-tanks-1788476068796)
- [M3 Bradley, Wikipedia](https://Www.Wikipedia.org/wiki/M3A2)
- [M2/M3 Bradley turret equipment data, OD1609](https://armyordnance.tpub.com/Od1609/Equipment-Data-15.htm)
- [BMP-2, Wikipedia](https://EN.wikipedia.com/wiki/BMP-2)
- [M122 tripod, Army Study Guide](https://www.armystudyguide.com/content/army_board_study_guide_topics/m249/m122-tripod.shtml)
- [Machine guns and machine gun gunnery (USMC), archive.org](https://archive.org/download/MManuals/UsMarinesMachineGunsAndMachineGunGunnery1996.pdf)
- [General Purpose Machine Gun, British Army](https://www.army.mod.uk/learn-and-explore/equipment/small-arms-and-support-weapons/general-purpose-machine-gun)
- [GPMG, Forces News](https://www.forcesnews.com/technology/weapons-and-kit/gpmg-worlds-deadliest-machine-gun)
- [9K115-2 Metis-M, Wikiwand](https://www.wikiwand.com/en/articles/AT-13_Metis-M)
- [9M133 Kornet history and stats, War Thunder forum](https://forum.warthunder.com/t/9m133-kornet-history-and-stats/160690)
- [Javelin design, GlobalSecurity](https://www.globalsecurity.org/military/systems/munitions/javelin-design.htm)
- [Javelin technical data, inetres.com](https://inetres.com/gp/military/infantry/antiarmor/Javelin.html)
- [FM 23-90 Mortars, chapter 4, GlobalSecurity](https://www.globalsecurity.org/military/library/policy/army/fm/23-90/ch4.htm)
- [Truck-mounted 120 mm mortar, StrategyPage](https://www.strategypage.com/htmw/htart/20230115.aspx)
- [Singapore Army self-propelled 120 mm mortar, Janes](https://www.janes.com/defence-intelligence-insights/defence-news/singapore-army-showcases-new-self-propelled-120-mm-mortar-system)
- [EMOC 120 mm mortar carrier, Army Recognition](https://www.armyrecognition.com/news/army-news/2026/spains-em-e-group-unveils-emoc-120mm-mortar-carrier-with-20-second-deploy-and-precision-strike)
- [Yuma Proving Ground tests advanced mortar system, army.mil](https://www.army.mil/article/280820/us_army_yuma_proving_ground_tests_advanced_mortar_system)
