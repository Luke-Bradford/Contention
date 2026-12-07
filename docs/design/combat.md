# Combat rules (v0, #12)

*Direct fire is in `simcore/src/world.cpp` (`updateCombat`). Every number it uses comes from
`data/weapons.csv` and `data/units.csv`. This page states the rules, so the balance data can be read
against them.*

## Units in the world
- A `SpawnSquad` command can name a **unit type**, an index into `data/units.csv`. The squad then
  gets the unit's `size`. Each member gets the unit's `hp`, and one weapon:
  - everyone carries the first weapon;
  - each further weapon goes to one of the last members, so a 9-man `rifle_556;lmg_556` squad is
    8 rifles and 1 LMG;
  - a one-crew vehicle uses only its first (main) weapon for now.
- A spawn without a unit type is a generic, unarmed 1 hp soldier. The movement benchmark uses these.

## Each tick
1. **Cooldown.** After a shot a weapon waits `60 × 20 / rof_per_min` ticks, rounded, at least 1.
   At 60 rounds/min that is a shot every 20 ticks (1 s).
2. **Target.** A soldier keeps its target while that target is alive and in range. Otherwise it
   picks the **nearest living enemy** within `range_m`; a tie goes to the lower soldier index. Ground
   direct fire ignores drones and helicopters.
3. **Hit roll.** The chance to hit falls linearly with distance, from `acc_short` at 0 m to
   `acc_long` at `range_m`. The roll uses the world `Rng`.
4. **Penetration.** A hit does damage only if `max(ke_pen, he_pen)` reaches the target's armour.
   Front armour is always used for now, because the sim has no vehicle heading yet. A hit that does
   not penetrate is still reported as a `Hit` event.
5. **Damage.** `damage` is subtracted from the target's `hp`, and at 0 hp the target is dead. All
   shots in a tick resolve against the state at the start of the tick, then all damage lands at once.
   So two riflemen can kill each other in the same tick, and a lower soldier index never gets to
   shoot first.

The dead stay where they fell. They do not move, shoot or hold targets.

## Which weapons fire directly
Kinds `small_arms`, `mg`, `cannon` and `atgm` fire directly. Kind `he` (mortars, howitzers, rockets,
grenade launcher, breaching charge) and kind `sam` need their own systems: indirect fire, air defence
and demolition.

## Events
`World::events()` lists what happened in the last step: `Shot`, `Hit` and `Kill`, each with the
shooter, target and weapon. Presentation uses them for tracers, impacts, sounds and deaths. They are
output only, never read by the sim, and not part of the state hash.

## Replays
`Replay::dataHash` records `DataTables::contentHash()`, because unit types in commands are indices
into that data. `World::stateHash()` includes it, so the same commands run on different data give a
different hash.

## Cost
Re-picking a target is a scan over every soldier, so the worst case grows with the square of the
soldier count. Armed reference battle with 2,073 soldiers (`simcli --data data`):

| Map | Cost per tick | Share of the 50 ms tick budget |
| --- | --- | --- |
| 8 km, few contacts, many searches | 1.25 ms | 2.5% |
| 2 km | 0.43 ms | under 1% |

A spatial grid comes when numbers demand it.

## Not yet
Suppression, cover and line of sight, armour facing, hit locations, crew and component damage,
vehicles firing all their weapons, indirect fire, air defence, morale. The `suppression` column is
loaded but not used yet.
