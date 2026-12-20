#pragma once
// Win condition, M1 "control" mode (docs/design/scenarios.md, #116, #128).
//
// A scenario's optional `victory` block becomes a VictoryConfig (map.h loads it; tests build one
// directly). The World reads it through WorldConfig::victory and keeps the match state: per capture point
// an integer meter and an owner, per side tickets, and the outcome. Everything is integer except the
// presence test (one Scalar square compare per soldier per point), so it is cheap and deterministic.

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

#include "simcore/types.h"

namespace simcore {

struct VictoryPointConfig {
    std::string id;   // unique within the scenario
    std::string name; // HUD label; presentation only, not hashed
    Vec2 centre{};    // whole map metres
    Scalar radius = 0;
    std::optional<PlayerId> owner; // at tick 0: side A's or side B's player, or none
};

struct VictoryConfig {
    PlayerId sideA = 0;               // scenario sides[0]: pushes the meter up
    PlayerId sideB = 1;               // sides[1]: pushes it down
    std::uint32_t tickets = 300;      // each side's tickets at tick 0
    std::uint32_t captureTicks = 600; // C = capture_s x 20 (>= 20)
    std::uint32_t bleedTicks = 40;    // bleed_interval_s x 20 (>= 20)
    std::uint32_t timeLimitTicks = 36000;
    std::vector<VictoryPointConfig> points; // file order

    // Everything a rule reads (sides, numbers, point centres, radii, starting owners); not id or name.
    // The World hashes it once at construction, like the grid.
    std::uint64_t contentHash() const;
};

// The crossing objective (#1255, docs/design/crossing.md 4): side S must get its listed vehicles and its
// listed wounded into the exit zone. A scenario has this or a VictoryConfig, never both. map.h loads it from
// the scenario's `crossing` block and its forces' `wounded` counts; tests build one directly.
struct CrossingWounded {
    std::uint32_t squad = 0;  // the force's squad (scenario forces spawn in file order: force k = squad k)
    std::uint32_t member = 0; // index into that squad's members (member order)
};

struct CrossingConfig {
    PlayerId side = 0;  // S, crossing.side
    PlayerId other = 1; // B, the scenario's other side: it wins when the crossing fails
    // Polygon in whole map metres. A position is in it when the centre of its 2 m cell is (rule P, maps.md).
    std::vector<MapPoint> exitZone;
    std::vector<std::uint32_t> vehicles; // listed vehicles: squad indices; each squad's one soldier
    // W1 .. Wn in order (crossing.md 1): for each force of S in file order with `wounded` k, the squad's last
    // k members in member order. deadlineTicks[i] = deadlines_s[i] x 20 for wounded[i]; 0 = never.
    std::vector<CrossingWounded> wounded;
    std::vector<Tick> deadlineTicks;
    std::uint32_t woundedNeeded = 0;
    Tick timeLimitTicks = 0; // time_limit_s x 20

    // Everything a rule reads. The World hashes it once at construction, like the victory config.
    std::uint64_t contentHash() const;
};

// One listed wounded man's crossing state (crossing.md 1). Treated and lost are final. Stored value; append
// only.
enum class CrossingWoundedState : std::uint8_t { Pending = 0, Treated = 1, Lost = 2 };
struct CrossingWoundedStatus {
    CrossingWoundedState state = CrossingWoundedState::Pending;
    Tick tick = 0; // tick() after the step that set the state; 0 while pending
};

// Point owner as a side (scenarios.md 3.3). Stored value; append only.
enum class PointOwner : std::uint8_t { None = 0, A = 1, B = 2 };

enum class MatchState : std::uint8_t { Running = 0, Won = 1, Draw = 2 };
// Crossed, VehicleLost and WoundedLost end a crossing (crossing.md 4.2); Time ends either mode. Stored value;
// append only.
enum class MatchEndReason : std::uint8_t {
    None = 0,
    Annihilation = 1,
    Tickets = 2,
    Time = 3,
    Crossed = 4,
    VehicleLost = 5,
    WoundedLost = 6,
};

struct MatchOutcome {
    MatchState state = MatchState::Running;
    PlayerId winner = 0; // valid when state == Won
    MatchEndReason reason = MatchEndReason::None;
    Tick endTick = 0; // tick() after the step that set it; valid when state != Running
};

// One point's live state, for the HUD (scenarios.md 7). `present*` are this tick's counts (3.1), so the HUD
// can show "contested" and who is capturing without recomputing presence. They freeze with the rest once
// the match is over.
struct PointStatus {
    std::int32_t meter = 0; // in [-C, +C]; side A pushes up
    PointOwner owner = PointOwner::None;
    std::uint32_t presentA = 0;
    std::uint32_t presentB = 0;
};

} // namespace simcore
