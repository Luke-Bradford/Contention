# ADR-0013: Small-unit objective missions instead of an army RTS

- **Status:** Proposed. Waiting for the PO's answers to the four questions at the end.
- **Date:** 2026-12-21
- **Deciders:** PO; written up by Claude (#1315)
- **Would supersede:**
  - the pitch and pillars in master plan §2;
  - ADR-0011's campaign map, for v1;
  - ADR-0004's 8×8 km map size, for v1.
- **Keeps:** ADR-0001 to 0003 and 0005 to 0010, and ADR-0012's "depth before breadth".

## Context
On 2026-12-21 the PO said the game has no real play model yet. It started as a combined-arms RTS: armies, logistics,
zooming from a map table down to a squad. Many people are now making RTS games, so the PO wants to use the engine and
the visuals for a different kind of game instead. The player commands a unit or a few soldiers and completes
objectives, rather than running an army. The PO's example of the genre is Cannon Fodder. It is a reference for the
genre and its mechanics only: we recreate no game's names, characters, art or levels.

What we already know:
- **The crossing test (#1248, `docs/design/crossing.md`) is already this kind of game.** One platoon must get its
  wounded and a carrier across a lane that one tank watches. Kills score nothing. It plays today:
  `tools/playtest/play.ps1 -Scenario crossing`.
- **The PO judged the targeting-and-damage loop "doesn't sound like fun"** (20 December). The crossing test was the
  answer to that, and nobody has played it yet.
- **The visual work of the last week was spent at the RTS camera.** That covered ground textures at 150 m and the
  frame cost of eight tanks. The PO's top look complaint is the infantry (13 December), and the feel target is
  Defilade: behaviour, animation, cover, explosions.
- **Nobody plays the game.** Lanes capture scripted stills. A play model nobody tests can't be judged.

## Options
| | A. Small unit, objective missions (recommended) | B. Stay an army RTS | C. One soldier the player drives, plus an AI squad |
|---|---|---|---|
| Player controls | a section of about 8 named soldiers in two fireteams, sometimes with one vehicle | companies, armour, artillery | one man directly; orders to the rest |
| A mission | one objective on a 1–2 km area, 10–25 minutes | a battle on 8×8 km | as A |
| Camera | 20–60 m, out to about 150 m for planning | map table down to squad | over the shoulder or close top-down |
| Fits our sim | fully: cover, suppression, sight, smoke, armour, wounded, carrying, drills | fully | partly: the sim is not a shooter (no aiming, fire is rolled) |
| New work | enemy AI as content, mission scripting, section control, persistence | logistics, economy, campaign map, 2,000-soldier rendering | a shooter controller, aiming, close animation, everything in A |
| Market | far fewer modern-realistic games than RTS | crowded, as the PO says | crowded (tactical shooters) |
| Art budget | goes to few soldiers, close up | spread thin across armies | as A, and closer still |

**Recommendation: A.** It keeps everything the sim already does well, and it puts the art where the PO's
complaints are: soldiers and their animation, seen close. It drops the most expensive parts of the old plan
(logistics, the campaign map, 2,000 soldiers on screen). C asks the sim to become a shooter, which it was never
designed to be.

## Proposed decision (A)
1. **The player commands a section of about 8 named soldiers in two fireteams**, and some missions attach one vehicle
   (a carrier, or an anti-tank team instead). The fireteams are two squads of 4 in the data, so the sim needs no new
   squad rule.
2. **Control is real time, with slow time for giving orders.**
   - Clicking the ground moves the whole section (the simple default).
   - Selecting a fireteam gives it its own orders, using the existing set (`orders.md`): move, fast, careful, stop,
     face, fall back, fire at will, return fire, hold fire, smoke, screen, carry.
   - Soldiers keep their own drills: they return fire, take cover and drag the wounded without being told
     (`drills.md`).
3. **Missions, not battles.** Each mission has one main objective, and kills score nothing in it. Objectives might
   be: cross, recover the wounded, demolish, recon and report, hold until relieved, or stop a convoy. The crossing
   test becomes mission 1.
4. **A campaign is a run of missions with the same soldiers.**
   - Each soldier keeps his name, rank and experience.
   - Wounds take missions to heal, and the dead stay dead and are remembered.
   - Replacements arrive green.
   - This replaces ADR-0011's campaign map of regions, armies and recruiting, for v1.
5. **The enemy is the content.** The existing opponent commander (`opponent-ai.md`) already attacks, holds points
   and garrisons buildings. Missions add enemy behaviours it doesn't have yet: patrol, ambush, react to noise, and
   counter-attack. A mission is mostly its ground and its enemy plan.
6. **The camera sits at 20–60 m**, and zooms out to about 150 m to plan. The NATO-symbol map table is dropped.
7. **Maps are mission areas of 1–2 km**, built with the same real-terrain pipeline. Brodek Vale becomes a region
   that holds several missions.

## Consequences
- **Art** moves to soldiers first: their look, animation, ragdolls and gear. Ground and buildings matter at 20–60 m,
  and polish aimed only at 150 m stops. Look trials of Codex's work restart only against shots from this camera.
- **Sim:** height must block sight, because it decides fights at this range (crests, ditches, sunken lanes). Today
  sight is 2D (`maps.md`), which is why the crossing test runs on the flat map 01. That becomes the first sim
  priority.
- **Pillars change.**
  - Kept: "believable combat", "living terrain" and "contrast".
  - Replaced: "scale with clarity" becomes "a few men you know by name".
  - Dropped for v1: "logistics as strategy".
- **The M5 slice is redefined** as a short run of 2–3 missions with one section, instead of one RTS battle. The
  milestone still closes on the PO's playtest note.
- **Nothing built is thrown away.** The determinism, data, effects, destruction, weather, maps, the Unreal
  presentation and the crossing HUD all carry over. The opponent AI and the slice scenario's armies become the enemy
  side.
- **Risk:** a small-unit game lives or dies on how soldiers move and react up close. That is where we are weakest
  (animation). This is the reason to test it early with the crossing mission, before any new building.

## Questions for the PO
Defaults are shown in bold. A "yes" to all four accepts the ADR as written.
1. **Section size:** **about 8 men in two fireteams**, or one squad of 4–6, or a platoon of about 30?
2. **Control:** **section moves together by default, with fireteam orders when wanted**, or always per fireteam, or
   Cannon-Fodder-style direct (the group follows the cursor and fires where you click)?
3. **Persistence:** **names, wounds and experience carry over, and the dead stay dead**, or independent missions?
4. **Camera:** **20–60 m, out to about 150 m to plan**, or closer still?

## First steps once accepted
1. The PO plays the crossing test for 15 minutes and notes what felt right and wrong.
2. Section control on the crossing mission: two fireteams, move together by default, slow time.
3. Height in sight lines (sim), so a mission can run on the Vale.
4. Mission 2 on the Vale, with a different objective: recon and report, or recover the wounded.

Each step is its own issue, written after the PO accepts this ADR.
