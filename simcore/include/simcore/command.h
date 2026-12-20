#pragma once
// Commands are the only way anything outside the simulation changes it
// (player input, AI decisions, scripted events). They are recorded, so a
// match can be replayed exactly from (seed + command log). ADR-0003.

#include <cstddef>
#include <cstdint>
#include <vector>

#include "simcore/types.h"

namespace simcore {

// SpawnSquad without a unit type: generic unarmed soldiers (movement-only scenarios and benchmarks).
inline constexpr std::uint32_t kNoUnitType = UINT32_MAX;

// Squad formation shapes (#9; slot layout: formationOffset() in world.h). Stored values; append only.
// Auto lets the sim pick: a wedge for now; later by terrain (column on roads, wedge in the open).
enum class Formation : std::uint8_t {
    Auto = 0,
    Line = 1,   // abreast, leader in the centre
    Wedge = 2,  // V with the leader at the point
    Column = 3, // single file behind the leader
};

// How a squad moves (#118, docs/design/orders.md 3): speed, how easily it is seen, whether it may shoot on
// the move, whether it halts on contact. Numbers are data (combat_rules.json -> orders.pace). Stored value;
// append only.
enum class MovePace : std::uint8_t {
    Normal = 0,
    Fast = 1,    // sprint, no shooting on the move
    Careful = 2, // half speed, hard to see, halts on contact
};
inline constexpr std::size_t kMovePaceCount = 3;

// When a squad's members may pick targets (#119, docs/design/orders.md 4). Stored value; append only.
enum class FireMode : std::uint8_t {
    FireAtWill = 0, // default: anything allowed
    ReturnFire = 1, // only enemies that shot at this squad in the last return_fire_s
    HoldFire = 2,   // never
};
inline constexpr std::size_t kFireModeCount = 3;

// What a FireMission fires (#196, combat.md 6.5). Stored value; append only. A value outside this list makes
// the FireMission ignored (orders.md 7).
enum class Shell : std::uint8_t {
    HE = 0,    // blast (indirect-fire.md 5): the default, so old replays are unchanged
    Smoke = 1, // one cloud per round (combat.md 6.5); the weapon needs a smoke.shells entry
};
inline constexpr std::size_t kShellCount = 2;

// "No squad" for squad-valued fields (Command::targetSquad, Squad::focusSquad, a soldier's lastShotSquad).
inline constexpr std::uint32_t kNoSquad = UINT32_MAX;

// Stored value (replays); append only. A value outside this list makes the command ignored (orders.md 7).
enum class CommandType : std::uint8_t {
    SpawnSquad = 0,  // spawn `count` soldiers around `target` for `player`
    Move = 1,        // squad moves to `target`
    Stop = 2,        // squad halts
    SetFireMode = 3, // squad's fire mode = `fireMode` (orders.md 4)
    Engage = 4,      // squad shoots `targetSquad` first, fire mode becomes FireAtWill (orders.md 4.3)
    Face = 5,        // squad turns to face `target` where it stands (orders.md 5)
    FallBack = 6,    // squad runs fallback_m away from the threat, pace fast, no fire (orders.md 6)
    FireMission = 7, // indirect squad shells the point `target` (indirect-fire.md 3.1)
    Smoke =
        8, // squad throws a smoke grenade at, or fires its dischargers toward, `target` (combat.md 6.3-6.4)
    Garrison = 9,  // squad enters the building whose cell holds `target`, at `pace` (buildings.md 4)
    Mount = 10,    // rider squad boards the carrier squad `targetSquad`, walking at `pace` (transport.md 4.1)
    Dismount = 11, // passenger squad, or every squad of carrier `squad`, gets out (transport.md 4.2)
    Breach = 12,   // engineer squad places a charge on the wall, hedge or building at `target`, walking at
                   // `pace` (engineers.md 4)
    SetScreen = 13, // squad's screenMoves option = `on` (drills.md 5)
    Ram = 14,       // a tank drives to the house wall at `target` and noses into it (destruction-v2.md 8)
    SetCarry = 15,  // squad's carry option = `on`: its men carry its wounded (crossing.md 5.2)
};

struct Command {
    Tick tick = 0; // tick on which the command executes
    PlayerId player = 0;
    CommandType type = CommandType::Move;
    std::uint32_t squad = 0; // squad index; ignored for SpawnSquad
    // SpawnSquad: centre; Move: destination; Face: the point to face; FireMission and Smoke: the point P;
    // Garrison: a point on the building; Breach: a point on the wall, hedge or building.
    Vec2 target{};
    // SpawnSquad without a unit type only (a typed squad uses the unit's size). Above kMaxSquadSize (data.h)
    // the whole command is ignored, as is any spawn that would pass kMaxSoldiers or kMaxSquads (world.h,
    // #96).
    std::uint32_t count = 0;
    // SpawnSquad only: index into DataTables::units of the World's data, or kNoUnitType.
    std::uint32_t unitType = kNoUnitType;
    // SpawnSquad only: the direction the squad spawns facing (vehicles.md 10.7, #386). The World normalises
    // it; a zero-length or non-finite heading spawns facing (0, 1), as before #386.
    Vec2 heading{0, 1};
    // Move only: the shape the squad marches and halts in.
    Formation formation = Formation::Auto;
    // Move, Garrison, Mount and Breach: the pace (orders.md 3). A value outside MovePace makes the whole
    // command ignored (orders.md 7).
    MovePace pace = MovePace::Normal;
    // SetFireMode only. A value outside FireMode makes the command ignored (orders.md 7).
    FireMode fireMode = FireMode::FireAtWill;
    // Engage: the enemy squad to shoot first; Mount: the carrier squad.
    std::uint32_t targetSquad = kNoSquad;
    // FireMission only: the shell (combat.md 6.5). A value outside Shell makes the command ignored.
    Shell shell = Shell::HE;
    // SetScreen: the squad's screenMoves option (drills.md 5); SetCarry: its carry option (crossing.md 5.2).
    bool on = false;
    // Move only (orders.md 5.1, #910): the way the squad faces on arrival. (0, 0) = none (the default, so old
    // replays are unchanged). The World normalises it; a value that is not finite or is shorter than 1e-6 is
    // taken as none (the Move itself still runs). Appended to the snapshot's command layout (version 27).
    Vec2 finalHeading{0, 0};
    // SpawnSquad only (crossing.md 5.1, #1256): this many of the squad's last members (highest soldier
    // indices) spawn wounded and the squad spawns with carry on. 0 = none (the default, so old replays are
    // unchanged). A count the squad cannot have (not below its size, a member that is not infantry or
    // engineer class, or no combat rules) wounds nobody; the squad still spawns. Appended to the snapshot's
    // command layout (version 34).
    std::uint32_t wounded = 0;

    friend bool operator==(const Command&, const Command&) = default;
};

// A replay is everything needed to reproduce a match bit-for-bit.
struct Replay {
    std::uint64_t seed = 0;
    // DataTables::contentHash() of the balance data the match ran with (0 = none). Unit types in
    // commands are indices into that data, so a replay is only valid against data with this hash.
    std::uint64_t dataHash = 0;
    std::vector<Command> commands;
};

} // namespace simcore
