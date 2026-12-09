# 29. Sizing the M5 slice battle (#322)

*Background for `docs/design/slice.md`. Question: how big should each side be on a 1 km map, how long should
a match last, and which unit types make a "vertical slice" of a modern combined-arms RTS?*

## 1. Real scale on 1 km of ground
Typical doctrinal figures (Western and Soviet-heritage field manuals agree within a factor of two):

| Echelon | Men | Vehicles | Frontage in attack | Frontage in defence |
| --- | --- | --- | --- | --- |
| Rifle platoon (3–4 squads) | 30–45 | 3–4 carriers | 200–300 m | 300–500 m |
| Mechanised company | 100–150 | 10–14 carriers | 500–1,000 m | 1,000–2,000 m |
| Company team (company + tank platoon + attachments) | 130–180 | 14–18 | about 1 km | 1.5–2 km |

Map 01 is 1,024 m wide, so the *realistic* force is one company team a side. That is about twice what the slice
uses (62 and 58 soldiers since #506, 62 and 63 after the balance pass #327, 62 and 71 before; 4 vehicles each, `slice.md` §4). Reasons to go smaller:
- **The campaign cap.** `campaign_rules.json` → `side_cap` allows 100 living soldiers a side on map 01 (and
  400 a side on an 8 km map, half the master plan's 800-soldier battle size each). A slice force under the cap can be written by the
  campaign unchanged (`slice.md` §5).
- **Attention.** One player micro-manages: 13–15 squads is the top of what Company of Heroes (8–12 squads at
  its peak in a 1v1) and Steel Division / Warno players handle at the tactical zoom without pausing. More
  units become a blob that is ordered as one.
- **Ten types need only one or two of each.** A slice is about showing every piece working, not mass.

**Fun first:** the slice is a reinforced platoon-and-a-half with one of each vehicle, not a company team.
Realism comes back on 8 km maps (master plan: 800 soldiers, 80 vehicles), where the frontages above fit.

## 2. Match length
| Game | Typical 1v1 match |
| --- | --- |
| Company of Heroes 2 / 3 (victory points, 500 tickets) | 20–40 min |
| Steel Division 2 / Warno (conquest) | 20–40 min (time limit 40–60) |
| Men of War (frontline) | 15–30 min |

Our control mode bleeds 1 ticket per 2 s per point of lead; from 300 tickets a 2–1 lead ends the match in
10 min (`scenarios.md` §4). The slice's 30-minute limit and 300 tickets give **15–25 min** matches when one side
takes the village around minute 8 and holds it: measured AI vs AI median 16:40 (seeds 1–20) and 18:12
(seeds 21–40) with #322's forces, about 18:10 for both after the balance pass (#327), `slice.md` §6 and §9. That is at the short end of the genre, which is right for a playtest: a
tester plays two or three matches in an hour, both sides.

## 3. Which ten
The master plan asks for "2 factions × ~10 unit types". The genre's core set (CoH, Steel Division, Broken
Arrow, Regiments) is: line infantry, a machine gun, an anti-tank weapon, a scout, an indirect-fire support
weapon, an engineer, a light vehicle, a carrier, a fighting vehicle, a tank. Off-map artillery, air defence,
drones and logistics are the next ring: they matter on big maps and in long matches, and each needs a whole
system (counter-battery, air, supply) the slice does not have. `factions.md`'s 14 core roles minus those four
gives exactly ten, the same ten for both factions, so the difference between factions is in the numbers
(doctrine), not the roster shape.

## 4. Starting owned points or a race?
CoH maps start each side next to its own point; the demo scenario gives each side a home point. Measured on
the slice (`slice.md` §9.2): with home points owned at tick 0, 5 of 20 AI vs AI matches end in a 30-minute draw
with nobody ever taking the village; with all three neutral, 0 of 40 do, and every side takes its near point
in the first 3–6 minutes (a race that gives minutes 0–5 something to do). Neutral points also match a
campaign *meeting engagement*, where posts start neutral (`campaign-battles.md` §5.2).

## 5. Where the vehicles start (#492)
**Question:** v1 and v2 parked each side's four vehicles in a box astride the main road. Is that where a
real unit, or a good scenario, puts them?

**General practice (from search excerpts of the two sources below; not checked against the manuals' full
text).** A road is the fastest way forward and the most watched ground on the map: a straight
one is a ready-made field of fire for every long-range weapon that can see along it. Vehicles waiting to
advance sit in an assembly area or attack position that has cover and concealment from the objective and
is off the obvious avenue of approach, and they take a covered route forward. In a platoon attack the
support element (machine guns, vehicle weapons) fires from a position to a flank of the assault's axis
and fires until the assaulting men would mask it (Ranger Handbook, machine-gun employment; the USMC
Basic School's "Rifle Platoon in the Attack" on support-by-fire positions and flanking attacks). The
second point is our inference from the first: a support position on the assault's own axis is masked
soonest.

**In the sim.** Spot range is eye × signature × posture (`combat.md` §2.1). A vehicle's signature is 2.0–2.5
against a man's 1.0, so on open ground an infantry eye (400 m) sees a moving APC at 800 m and a tank's
eye (600 m) sees a moving tank at 1,500 m; tank guns and missiles reach further than map 01 is long. The
main road runs the whole 1,023 m with nothing on it that blocks sight. Measured (`slice.md` §9.7, main `f1f1bcc`, seeds
1–600): with the boxes on the road the first kill comes at 48 s and 17 soldiers a match die inside their
own start zone in the first two minutes; with the boxes 158–248 m off it, on the side each side advances
on, the first kill comes at 119 s and no tank is lost in the first two minutes.

**Decision (fun first, and realistic):** the boxes start off the road, each on the side of the point its
side takes first (`slice.md` §4). A deployment phase where the player chooses is not in the slice
(`slice.md` §12), so the scenario has to make the sensible choice for him.

## Sources
- Ranger Handbook (US Army TC 3-21.76), machine-gun employment: support fires continue until the assault
  element masks them. USMC The Basic School, B3J3718 "Rifle Platoon in the Attack": support-by-fire
  positions and flanking attacks. Only search excerpts of both were read for §5 (2026-12-08), and the ATP 3-21.8 (2024) text on attack
  positions was not retrieved, so §5 states general practice, not a quoted rule.
- US Army FM 3-21.10 (rifle company) and FM 3-21.8 (platoon and squad): frontages and organisation.
- Soviet-heritage motor rifle company organisation (three platoons of three squads in carriers plus a tank
  platoon attached), as summarised in open-source order-of-battle references.
- Match lengths: community match statistics and tournament rules of CoH 2/3, Steel Division 2 and Warno
  (typical values, not exact numbers).
- `docs/research/13-victory-conditions.md` (CoH victory points), `docs/research/22-ai-vs-ai-balance.md`.
