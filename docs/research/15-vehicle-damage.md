# 15. Vehicle damage by facing and subsystem

Background for `docs/design/vehicles.md` §8 (#136). It builds on `05-vehicles-air-logistics.md` §3
(how shipped games do armour) and `10-vehicle-chassis.md` (hull facing). Values in the game are
fictional (ADR-0008). Sources are listed at the end. Tags: **[sourced]** = backed by a source below,
**[game]** = how shipped games do it, **[design]** = our choice.

## 1. Kill categories
Armies sort a hit vehicle into a few outcomes **[sourced]**:
- **Mobility kill (M-kill):** the vehicle can no longer move (thrown track, engine, running gear). It
  can often still fire.
- **Firepower kill (F-kill):** the main armament or its fire control (gun, optics, electronics) is out.
  The vehicle can still move.
- **Catastrophic kill (K-kill):** the vehicle can no longer fight at all. It may be destroyed outright,
  or its crew or systems may be put out of action. A K-kill does not mean the crew died, but most
  historical armour casualties came from K-kills.
- M- and F-kills can be partial. A "total kill" is one that can neither move nor fire.

Our six outcomes come straight from these: `mobility` = M-kill, `firepower` = F-kill, `knocked_out`
= K-kill where the crew gets out, and `brewed_up` = K-kill with fire or ammunition cook-off. We add
two lighter results: `shaken` (the crew is stunned, the vehicle is otherwise fine) and `no_effect`
(the round goes through empty space).

## 2. Facing
- Tank designers give the frontal 60° arc (±30° off the nose) the heaviest protection, because most
  fire arrives from there **[sourced]**. Sides and rear are much thinner, and the roof thinnest.
- Wargame/WARNO, Broken Arrow and Company of Heroes all use per-facing armour values (front, side,
  rear, top) **[game]** (research 05 §3.1). They pick the facing from the angle between the hull and
  the shooter, usually with ±45° arcs.
- **[design]** Front is ±40°, between the real ±30° protected arc and the usual game ±45°. A tank
  angled slightly toward a threat still takes it on the front plate, so facing the enemy reads as
  safe. The rear is ±30°: only a shooter truly behind gets the thinnest plate. Everything else is the
  side (2 × 110°). Fun first: wide sides reward flanking, which is the lesson we want the player to learn.
- Top-attack missiles (fire-and-forget light ATGMs, loitering munitions) strike the roof whatever the
  hull heading **[sourced, research 05 §3.3]**.

## 3. Penetration
- Wargame-style games use a small integer armour scale with a lookup curve on the margin
  (pen − armour) **[game]**. `units.csv` and `weapons.csv` already use that scale (front 18–26 on
  MBTs, cannons 20–26, ATGMs 28–32 CE).
- The built v0 rule is a hard step: pen ≥ armour always penetrates, otherwise nothing happens.
  **[design]** We keep "pen < armour never penetrates", so a tooltip can say "can't penetrate" and
  be right. Near-equal matches become a gamble: at margin 0 a round penetrates 1 time in 4, and each
  extra point adds another quarter (`pen_band` 3). Real penetration varies a lot with impact angle,
  hit location and the round, so a soft edge is more honest than a step.
- Non-penetrating hits from big rounds still hurt the crew (spall, concussion, smashed optics), which
  is our `shaken` **[sourced in spirit; game: CoH "crew shocked"]**.

## 4. Crew survival
- US WWII loss data (Dupuy, *Attrition*) **[sourced]**: on average 0.78 crew casualties per destroyed
  tank that did not burn, and 1.28 per tank that burned (crews of 5). Zaloga's summary: about 1 crewman
  killed per knocked-out Sherman, and most of the rest got out, often wounded.
- **[design]** Each crewman survives a `knocked_out` with chance 0.75, so a 4-man crew loses 1 on
  average, which matches the data. For `brewed_up` the chance is 0.25: an average of 3 lost.
  **Fun first:** real fires killed fewer than that, but a brew-up has to feel and play worse than a
  knock-out.
- Crew size by class **[design]**: MBT 4 (some 3-man autoloader tanks; a per-unit override comes
  later), IFV 3 (vehicle crew only; carried infantry are not modelled yet), APC 2, truck 2, SP artillery
  4, air defence 3.

## 5. Hit points
Research 05 §3.2 keeps hp as a coarse structural pool. **[design]** We do the same: a penetration still
does the weapon's `damage` to hp (built), so light weapons wear down light vehicles, and hp at 0 is a
knock-out. One consequence for the current placeholder data: a 120/125 mm penetration (damage 9)
destroys any vehicle with hp ≤ 9 (every IFV and APC, and the 9-hp MBTs). Against 10–11 hp MBTs, the
outcome roll decides. That is realistic for IFVs. Whether MBT hp should rise so that subsystem
outcomes show up more in tank duels is a balance question for after the first playtest, not a rule
change.

## Sources
- [Catastrophic kill (Wikipedia)](https://en.wikipedia.org/wiki/Catastrophic_kill): M-kill, F-kill and
  K-kill definitions.
- [weaponsandwarfare.com: anti-tank warfare](https://weaponsandwarfare.com/?p=4054): firepower kill =
  gun or fire control; partial kills.
- [Main battle tank (Wikipedia)](https://en.wikipedia.org/wiki/Main_battle_tank): frontal 60° arc weighting.
- [Dupuy Institute: U.S. tank losses and crew casualties in WWII](https://dupuyinstitute.org/2016/08/26/u-s-tank-losses-and-crew-casualties-in-world-war-ii/):
  0.78 vs 1.28 casualties per tank.
- [Military Machine: Tiger vs Sherman](https://militarymachine.com/tiger-vs-sherman-tank): summary of
  Zaloga, about 1 killed per knocked-out tank.
- `docs/research/05-vehicles-air-logistics.md` §3: Wargame/WARNO, Broken Arrow, CoH, Men of War models.
