# 13. Victory conditions: what other games and doctrine do (#116)

Background for `docs/design/scenarios.md`. Sources are player-facing manuals, guides and forum
consensus for the games (no official design notes); exact numbers below are community consensus, not
official figures. Doctrine terms are from public field manuals.

## 1. What games use
| Game | Mode | How a match ends | What it does to play |
| --- | --- | --- | --- |
| Company of Heroes 1–3 (Relic) | Victory points | Each side starts with 500 points. While one side holds more of the (usually three) VP flags, the other loses points over time; first to 0 loses. Annihilation (no units, no base) also ends it. | Constant pressure to move: sitting back loses. Flags are small circles; capture is a timer that stops while an enemy is also on the flag ("contested"). Taking an enemy flag first neutralises it, then captures it. |
| Steel Division / Wargame (Eugen) | Conquest | Command zones on the map; each zone held scores points per tick; first to the target score (or most at the time limit) wins. A zone is held by a command unit inside it with no enemy command unit. | Zones are large areas, not flags. Only specific units capture, which makes those units precious targets. |
| Combat Mission (Battlefront) | Terrain objectives + casualties | Fixed-length scenario. At the end, points for occupied/touched terrain objectives, casualty ratios and unit objectives decide a victory level (draw → total victory). | Realistic and tense, but the score is hidden arithmetic at the end: the player cannot see who is winning. |
| Close Combat (Atomic) | Victory locations | Each map has flagged locations; holding them all, or the enemy's retreat/surrender, ends the battle; else the timer. | Simple and readable; the "all flags" win rewards a breakthrough. |
| Men of War (Best Way) | Flag points / tickets | Flags give a ticket income or bleed; first to 0 (or to the target) wins. | Same family as CoH. |

## 2. Doctrine
- **Key terrain:** "any locality or area, the seizure or retention of which affords a marked advantage
  to either combatant" (US/NATO usage). A crossroads village, a covered farm and a ridge with
  observation are classic key terrain, which is exactly what map 01 has (`maps.md`).
- **Seize / retain / secure** are the tactical tasks for taking and holding it. A company attack rarely
  ends in annihilation; it ends when one side holds the ground and the other has withdrawn or can no
  longer fight (broken, in our suppression model).
- Real engagements have no ticket counter, but they do have a time frame (the higher commander's
  timeline). A time limit with "who holds what at the end" is the realistic version; a running score
  is the game version.

## 3. Taken for M1
- **One mode: control** (Company of Heroes' victory points) on three points, because it is the one the
  player can *read* while playing (a bar going down) and it forces movement, which the grey-box needs to
  test the combat rules. **Fun first**; realism kept by the doctrine-shaped points (key terrain) and by
  only infantry being able to hold ground.
- **Not taken:** Combat Mission's hidden end score (unreadable in a grey-box with no UI yet); Steel
  Division's command units (we have no command units); Close Combat's "hold all" sudden win (with three
  points, two of them near the starts, it would end matches on a single lucky rush).
- **Kept from CoH:** contested points freeze, an enemy point is neutralised before it is captured, and
  annihilation ends the match. **Changed:** the bleed is per point of *difference*, not per enemy flag,
  so a 1–1 split costs no one anything and the middle point decides the game.
