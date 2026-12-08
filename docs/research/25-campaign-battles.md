# 25. Campaign battles: attacking into and defending held territory (#270)

*Background for `docs/design/campaign-battles.md`. What other games and real doctrine do, which numbers we
took, and which ones we bent for fun. Searched 2026-12-08; where a source is a player report rather than an
official one, it says so.*

## 1. The Total War model (ADR-0011's reference)
What the series does, and what we keep:

| Total War | Source quality | Contention |
| --- | --- | --- |
| A battle starts when an army moves into an enemy army or settlement on the campaign map. The mover attacks. | well known | Same (§3.1). |
| Armies close enough on the campaign map join as **reinforcements**. Since Warhammer's Update 3 they enter from the map edge that matches their campaign position (earlier versions used random edges). | patch notes and forum reports ([CA blog](https://totalwar.com/?p=8054), [Steam](https://steamcommunity.com/app/594570/discussions/0/2447091420208241342)) | Same: adjacent regions only, edge = the border they share (§6). |
| A unit cap per battle: above it (player-reported as 40 units in the field), extra units wait off map and enter as others die or rout. | forum, not official ([Steam](https://steamcommunity.com/app/594570/discussions/0/2447091420208241342), [wiki](https://totalwarwarhammer.gamepedia.com/Embark)) | Same idea, counted in soldiers, from our performance budget (slice: 800 soldiers, 80 vehicles in total). |
| Time limits (20/40/60 min or unlimited, by setting). A defender who survives the limit wins. | well known | A per-battle limit; the defender keeps what it holds at the end (§5.2). |
| Auto-resolve from a "balance of power"; results graded decisive / close / pyrrhic. The formula is **unpublished**; players report losses and ammunition spent feed the grade. | forum reports only ([Steam](https://steamcommunity.com/app/1142710/discussions/0/3781372783242014093)) | We write our own simple, published formula (§10) and grade played and auto battles the same way (§9.4). |
| Defenders of a settlement get walls and towers; a besieged army attrits each turn. | well known | Our "walls" are prepared positions that grow with turns held (§4.3). Siege attrition is campaign economy: out of scope. |

What we do **not** take: rout of individual units off the map as the main end (our squads already break and
rally, `combat.md` §4.4), and generals/heroes.

## 2. Force ratios: the 3:1 rule
The planning rule that an attacker needs about **3:1 local combat power** to break through a prepared
defence. Mearsheimer, "Assessing the Conventional Balance: The 3:1 Rule and Its Critics", *International
Security* 13(4), 1989, pp. 54–89, defends it against Epstein and Dupuy, who argue the historical data are
looser ([MUSE](https://muse.jhu.edu/journals/international_security/v013/13.4.mearsheimer.pdf),
[Dupuy Institute](https://dupuyinstitute.org/2018/11/23/the-great-3-1-rule-debate/)). It is about breakthrough
battles at the point of attack, not whole campaigns.

**How we use it:** not as a rule in code, but as a check on the numbers that make a defence strong. A rifleman
in a foxhole is hit by small arms 0.6 × (1 − 0.5) = **0.30** as often as one in the open (heavy cover,
`combat.md` §3), and by mortar blast 0.35 × 0.4 / 0.6 = **0.23** as often as one crouched in the open
(`indirect-fire.md` §5.2). A garrisoned man: 0.4 × 0.4 = **0.16** against rifles (`buildings.md` §7.3). So
a prepared defender is worth roughly 3–4 men in the open, which is about where the 3:1 rule says it should be.
Auto-resolve's defence multipliers (1.25 / 1.75 / 2.25) are lower than that because armour and artillery
gain less from foxholes than riflemen do.

## 3. Killed and wounded
A casualty in the sim (infantry hp 1) is "out of the fight", not dead. Historical ratio of wounded to killed:
about **3:1** in older wars, **7–8:1** for the US in Iraq and Afghanistan, where body armour and fast
evacuation helped ([Wikipedia summary](https://www.wikipedia.org/wiki/Relative_costs_of_American_wars),
[Strategypage](https://www.strategypage.com/htmw/htlead/articles/202410250927.aspx); figures differ between
data sets). A 2030s near-peer war has contested skies and slow evacuation, so we take the older **1 killed :
3 wounded** (`kia_pct` 25). Half the wounded come back after two campaign turns (**fun first**: returning
veterans give the player a reason to win the field, the side that keeps the field recovers its wounded).

## 4. Off-map artillery
Tube artillery fires from kilometres behind the line; `indirect-fire.md` already gives it a 1.5 km
minimum range, which is why map 01 (1 km) can only have it off map. Real 155 mm guns sit 3–8 km behind the
forward line; we put an off-map gun 4 km behind its map edge (`standoff_m`), rockets 6 km. Real "call for
fire" to first round takes minutes; we use 30 s (**fun first**, like the shortened mortar mission).

## 5. Large maps and the map table
Supreme Commander's strategic zoom and WARNO's tactical map both show a whole large map as symbols. Military
map symbols (APP-6 / MIL-STD-2525 frames: rectangle friendly, diamond hostile) are an open standard, not a
trademark, and read at a glance by anyone who has played a wargame. At FOV 50° a camera needs about 8.8 km of
height to fit an 8 km map across the screen: far past the 1.5 km operational band of `hud.md` §3, so the
map table is its own band (design §11).
