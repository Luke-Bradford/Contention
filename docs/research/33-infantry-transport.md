# 33 — Infantry transport: carriers, mounting and dismounting (#324)

Background for `docs/design/transport.md`. Question from #324 (a gap found by the slice, `slice.md` §3): the
slice gives each side an APC and an IFV, but nobody can ride in them. How many men do real carriers take,
where do real mechanised infantry get out, and what happens to the men inside when the carrier is hit?

## 1. How many men a carrier takes
| Real vehicle class | Crew | Passengers | Notes |
| --- | --- | --- | --- |
| US tracked IFV (Bradley-class, M2A0/A1) | 3 | 6 | the first version |
| US tracked IFV (Bradley-class, M2A2/A3) | 3 | 7 | stowage rearranged for a seventh seat |
| Soviet/Russian tracked IFV (BMP-2-class) | 3 | 7 | the larger turret cost a seat (BMP-1: 8) |
| Russian 8x8 APC (BTR-82A-class) | 3 | 7 | |
| US 8x8 infantry carrier (Stryker-class) | 2 | 9 | carries a whole 9-man squad |
| European 8x8 (Boxer-class) / tracked IFV (CV90-class) | 3 | 8 | typical western figures, not checked for this note |

Sources: FAS BMP-2 page (crew 3, 7 passengers; 8 → 7 with the bigger turret); globalmilitary.net BTR-82A (3 + 7);
Wikipedia and the Defense Post Bradley guide (6, then 7); RAND RR184 (2013).

**The squad does not fit the IFV.** A US mechanised infantry squad is 9 men, and a Bradley seats 6–7, so the squad
is split across two vehicles. RAND RR184 says that this split broke squads apart and hurt how they fought, and that
the Army has wanted a carrier that takes a whole nine-man squad ever since. Soviet doctrine made the squad fit the
vehicle (a BMP section of 7–8 men).

**For the game (fun first):** one squad in one carrier, whole. Splitting a squad over two vehicles would make the
player manage half-squads, which the game has no orders for and would not be fun. So each carrier gets enough seats for one
rifle squad of its own faction (`max(real passengers, own rifle squad size)`), and a squad boards whole or not at
all. Where that is more than the real seat count, the design says so (the Warden's 9 is two more than the M2A3's 7).

## 2. Where mechanised infantry get out
- **Soviet doctrine** wanted the riflemen to stay inside and fire through the side ports as long as possible, and
  to get out *before* the line of attack, going in on foot right behind the tanks (US Army FM 100-2-1, the
  Soviet Army: operations and tactics, and the CIA reading-room paper "The cutting edge: Soviet mechanized
  infantry in combined-arms operations"). In practice where they got out depended mostly on the enemy's anti-tank
  weapons; ~300 m, the reach of unguided anti-tank rockets, is the usual figure quoted, and a defence with heavy
  ATGMs pushed the dismount out to 1 km (Battlefront forum thread: low reliability, a wargamers' summary).
- **Western doctrine** dismounts at the last covered position short of the objective, out of the reach of
  the enemy's direct fire if it can, and uses the carrier's gun to support the men on foot.
- #324's "200–400 m short of the objective" fits both. The game's AI already stages its attack 200 m from a point
  (`opponent-ai.md` §5.3), so its stage line is the natural place for the AI to get out.

**For the game (fun first):** the *player* decides where to get out. A carrier that drives into the village
street dies to the first rocket team (`opponent-ai.md` §5.5, stand-off); the rules make that risk visible (the
whole squad is at stake) instead of forbidding it.

## 3. Getting in and out
A rear ramp drops in a few seconds; a drilled squad is out and moving within about 10 seconds. The game uses
the garrison door's numbers (`buildings.md` §2: one man every 0.5 s), plus a short ramp delay, so a 9-man squad
is out in about 6 s once the carrier has stopped. Men do not get in or out of a moving carrier.

## 4. When the carrier is hit
- A penetration into the troop compartment kills and wounds passengers as well as crew; a burning carrier with a
  full compartment is the worst case of mechanised war (the reason later western designs were made bigger and
  heavier, RAND RR184's background).
- No good open figures give passenger loss rates per hit. The game reuses the crew rule it already has
  (`vehicles.md` §8.6: each man survives a knock-out with 0.75 and a brew-up with 0.25), so a knocked-out
  APC costs a 9-man squad about 2 men and a brewed-up one about 7. **Fun first:** one rule for crew and passengers,
  and the loss is big enough that the player learns to get out before the AT team sees the carrier.
- Penetrations that do not kill the carrier do not hurt passengers (fun first; real spall would), so a hit
  carrier is a warning, not a lottery.

## 5. What other games do
- **Company of Heroes 2/3:** infantry load into half-tracks and APCs by right-clicking them, get out with an
  "unload" button or by being ordered to move; a destroyed transport kills some of the men inside. Fast to
  learn; the model followed here.
- **Steel Division / WARNO / Wargame:** every infantry unit comes in its own transport; unloading takes a
  few seconds and a destroyed transport kills everyone inside. Harsh, so players unload early.
- **Combat Mission:** passengers can be hurt by penetrations, and a squad can split; realistic, slow to play.

The game takes CoH's orders and Wargame's lesson (a carrier full of men is a juicy target) with a survival
roll so a knock-out does not always wipe the squad.

## Sources
- [FAS: BMP-2](https://man.fas.org/dod-101/sys/land/row/bmp-2.htm)
- [globalmilitary.net: BTR-82A vs IAV Stryker](https://www.globalmilitary.net/compare/vehicles/btr-82a-vs-iav-stryker)
- [Wikipedia: M2 Bradley](https://en.wikipedia.org/wiki/M2_Bradley)
- [The Defense Post: Bradley IFV guide](https://thedefensepost.com/2026/06/30/bradley-ifv-guide/)
- [RAND RR184: Understanding why a ground combat vehicle that carries nine dismounts is important to the Army](https://www.rand.org/pubs/research_reports/RR184.html)
- [US Army FM 100-2-1: The Soviet Army, operations and tactics (FAS)](https://irp.fas.org/doddir/army/fm100-2-1.pdf)
- [CIA reading room: The cutting edge: Soviet mechanized infantry in combined-arms operations](https://www.cia.gov/readingroom/document/cia-rdp89t00296r000400390001-3)
- [Battlefront forum: how close to the target did Soviet motor rifle squads dismount?](https://community.battlefront.com/topic/142404-how-close-to-the-target-did-soviet-motor-rifle-squads-dismount/)
