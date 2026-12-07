#pragma once
// The authoritative game state and its fixed-step update.
//
// Layout is data-oriented: soldiers live in parallel arrays (structure of
// arrays), squads reference their members by index. This keeps thousands of
// units cheap to update and trivially hashable. The engine never writes here;
// it reads snapshots/events and sends Commands (ADR-0002, ADR-0005).

#include <cstdint>
#include <utility>
#include <vector>

#include "simcore/command.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/rng.h"
#include "simcore/types.h"
#include "simcore/vehicle.h"

namespace simcore {

inline constexpr std::uint32_t kNoSoldier = UINT32_MAX;

struct Squad {
    PlayerId owner = 0;
    std::vector<std::uint32_t> members; // soldier indices, ascending
    Vec2 destination{};
    bool moving = false;
    // Formation movement (#9). The leader walks to the destination; everyone else aims for a slot placed
    // relative to the leader. The leader is always the lowest-index living member (kNoSoldier once all
    // are dead). `heading` is a unit vector, the way the formation faces.
    std::uint32_t leader = kNoSoldier;
    Vec2 heading{0, 1};
    Formation formation = Formation::Wedge;
};

// What happened during the last step, for presentation (tracers, sounds, death animations). Output
// only: derived from state, rebuilt every step, never read by the sim and not part of stateHash().
// CoverHit (#84, combat.md 3.3): the shot would have hit, but struck the target's hard cover and was stopped
// by it (no damage). Presentation puts the impact on the cover, not on the soldier.
enum class CombatEventType : std::uint8_t { Shot, Hit, Kill, CoverHit };

struct CombatEvent {
    CombatEventType type = CombatEventType::Shot;
    std::uint32_t shooter = 0; // soldier index
    std::uint32_t target = 0;  // soldier index
    std::uint32_t weapon = 0;  // index into DataTables::weapons
};

inline constexpr std::uint32_t kNoWeapon = UINT32_MAX;
inline constexpr std::uint32_t kNoTarget = UINT32_MAX;
inline constexpr Tick kNeverTick = UINT32_MAX; // "never" for tick-valued state (last shot, spotted until)

struct WorldConfig {
    std::uint64_t seed = 0;
    // Balance tables for typed spawns and direct fire. Not owned: must outlive the World. Null = no
    // unit types (every spawn is a generic unarmed soldier).
    const DataTables* data = nullptr;
    // The battlefield for line of sight, cover and concealment (#83). Not owned: must outlive the World.
    // Null = an endless open plain (no forest, no features): until the map loader (#90) feeds a real
    // grid, that is every World. Soldiers outside the grid stand on open ground.
    const GameplayGrid* grid = nullptr;
    Scalar soldierSpeed = Scalar(1.6); // metres per second, steady walk/jog
    Scalar arriveRadius = Scalar(0.25);
    // Formations (#9). Spacing in metres; wide enough that area fire does not catch the whole squad.
    // Placeholder numbers until they move to data (design follow-up).
    Scalar lineSpacing = Scalar(5);          // between neighbours abreast
    Scalar wedgeSpacingSide = Scalar(5);     // per rank, to each side
    Scalar wedgeSpacingBack = Scalar(5);     // per rank, behind the leader
    Scalar columnSpacing = Scalar(4);        // between files
    Scalar formationLeadSeconds = Scalar(2); // slots are placed where the leader will be this far ahead
    Scalar catchUpDistance = Scalar(2);      // further behind the slot than this: hurry
    Scalar catchUpSpeedFactor = Scalar(1.25);
    Scalar slowDownSpeedFactor = Scalar(0.75); // ahead of the slot: ease off
    // Vehicles (#13): units whose class drives (vehicleMobility()) use the kinematic mover in vehicle.h.
    // PLACEHOLDER chassis numbers until they move to data (#79). maxSpeed is not set here: it comes per
    // unit from speed_offroad_kmh (the World has no terrain yet). Turn rate 30 deg/s = 0.5236 rad/s.
    ChassisParams tracked{.accel = Scalar(1.2), .decel = Scalar(4), .turnRate = Scalar(0.5236)};
    ChassisParams wheeled{.accel = Scalar(1.8), .decel = Scalar(5), .minTurnRadius = Scalar(9)};
    Scalar vehicleArriveRadius = Scalar(1); // metres; a vehicle halts within this of its goal
};

// Where slot `slot` of a formation sits relative to the leader, in the formation's own frame: x metres to
// the right, y metres forward (negative = behind). Slot 0 is the leader at {0, 0}. Followers fill slots
// 1, 2, ... in member order; Line and Wedge alternate right, left, further right, ...
Vec2 formationOffset(Formation formation, std::uint32_t slot, const WorldConfig& config);

class World {
  public:
    explicit World(const WorldConfig& config = {});

    // Queue a command. It runs at the start of `cmd.tick` (or the next tick
    // if that tick is already past). Commands are also kept for replays.
    void submit(const Command& cmd);

    // Advance the simulation by exactly one fixed tick.
    void step();
    void stepN(std::uint32_t ticks);

    std::uint64_t stateHash() const;
    Tick tick() const { return tick_; }
    const Replay& replay() const { return replay_; }

    // Read-only views for the presentation layer and tests.
    std::size_t soldierCount() const { return posX_.size(); }
    Vec2 soldierPosition(std::uint32_t i) const { return {posX_[i], posY_[i]}; }
    // Vehicles: hull centre is soldierPosition(), hull facing is soldierHeading() (unit vector, x east,
    // y north) and soldierSpeed() is forward speed in m/s. Infantry keep their spawn heading and speed 0.
    Vec2 soldierHeading(std::uint32_t i) const { return {headX_[i], headY_[i]}; }
    Scalar soldierSpeed(std::uint32_t i) const { return speed_[i]; }
    bool soldierIsVehicle(std::uint32_t i) const { return drives_[i] != 0; }
    PlayerId soldierOwner(std::uint32_t i) const { return owner_[i]; }
    bool soldierAlive(std::uint32_t i) const { return hp_[i] > 0; }
    Scalar soldierHp(std::uint32_t i) const { return hp_[i]; }
    std::uint32_t soldierUnitType(std::uint32_t i) const { return unitType_[i]; }
    std::uint32_t soldierWeapon(std::uint32_t i) const { return weapon_[i]; }
    std::uint32_t soldierTarget(std::uint32_t i) const { return target_[i]; }
    // Spotting (#83, combat.md 2.2): soldier i is spotted by side p while spottedUntil(p, i) >= tick().
    // kNeverTick if p has never spotted it (or p has no squads). Without combat rules nothing is tracked
    // and every enemy counts as visible.
    Tick spottedUntil(PlayerId p, std::uint32_t i) const {
        return p < spottedUntil_.size() ? spottedUntil_[p][i] : kNeverTick;
    }
    bool spottedBy(PlayerId p, std::uint32_t i) const {
        const Tick until = spottedUntil(p, i);
        return until != kNeverTick && until >= tick_;
    }
    // Tick of soldier i's last shot, or kNeverTick.
    Tick soldierLastShotTick(std::uint32_t i) const { return lastShotTick_[i]; }
    const std::vector<CombatEvent>& events() const { return events_; }
    const std::vector<Squad>& squads() const { return squads_; }

    // Re-run a recorded match from scratch to `untilTick`.
    static World fromReplay(const Replay& replay, Tick untilTick, const WorldConfig& base = {});

  private:
    void applyCommands();
    void apply(const Command& cmd);
    void spawnSquad(PlayerId player, Vec2 centre, std::uint32_t count, std::uint32_t unitType);
    void orderMove(std::uint32_t squad, Vec2 target, Formation formation);
    void updateFormations();
    void updateMovement();
    void moveOne(std::uint32_t soldier, Scalar baseStep, Scalar arriveSq);
    // Chassis for a driving unit (maxSpeed filled from its data row), or nullopt on foot or in the air.
    std::optional<ChassisParams> chassisFor(std::uint32_t soldier) const;
    bool atGoal(std::uint32_t soldier) const;
    void updateSpotting();
    void updateCombat();
    std::uint32_t findTarget(std::uint32_t shooter, Scalar rangeSq);
    // combat.md 2.3: with combat rules, a target must be spotted by the shooter's side and in its LOS.
    bool canEngage(std::uint32_t shooter, std::uint32_t target) const;
    UnitClass classOf(std::uint32_t soldier) const; // a generic soldier counts as infantry
    void fire(std::uint32_t shooter, std::uint32_t target, Scalar distance);

    WorldConfig config_;
    const CombatRules* rules_ = nullptr; // config_.data->combat, if there is one
    std::uint64_t gridHash_ = 0;         // config_.grid->contentHash(), taken once at construction
    Rng rng_;
    Tick tick_ = 0;

    // Soldiers (structure of arrays).
    std::vector<Scalar> posX_, posY_;
    std::vector<Scalar> goalX_, goalY_;
    std::vector<Scalar> headX_, headY_; // facing, unit vector (vehicles turn it; infantry keep spawn's)
    std::vector<Scalar> speed_;         // forward speed, m/s (vehicles only; 0 for infantry)
    // 1 if the unit type drives (vehicleMobility()). Derived from the hashed unit type at spawn, cached so
    // the per-tick paths skip the data lookup for infantry; not separately hashed.
    std::vector<std::uint8_t> drives_;
    std::vector<PlayerId> owner_;
    std::vector<std::uint32_t> squadOf_;
    std::vector<std::uint32_t> unitType_; // index into data units, or kNoUnitType
    std::vector<Scalar> hp_;              // <= 0 means dead
    std::vector<std::uint32_t> weapon_;   // index into data weapons, or kNoWeapon
    std::vector<std::uint32_t> cooldown_; // ticks until the weapon can fire again
    std::vector<std::uint32_t> target_;   // soldier index, or kNoTarget
    std::vector<Tick> lastShotTick_;      // kNeverTick until it fires (#83: the firing posture)
    std::vector<std::uint8_t> moved_;     // 1 if its position changed in the previous tick's movement
    // spottedUntil_[side][soldier] (combat.md 2.2): one row per PlayerId up to the highest squad owner.
    std::vector<std::vector<Tick>> spottedUntil_;
    // Combat scratch: always zero / kNoTarget between steps, so not part of the state hash.
    std::vector<Scalar> pendingDamage_;
    std::vector<std::uint32_t> lastHitBy_;
    // Movement scratch: rebuilt at the start of every movement update, so not part of the state hash.
    std::vector<Scalar> speedFactor_;
    // Spotting and targeting scratch: rebuilt every use, so not part of the state hash.
    std::vector<Scalar> spotSignature_; // signature x posture per soldier, 0 = cannot be spotted
    std::vector<std::pair<Scalar, std::uint32_t>> candidates_;

    std::vector<Squad> squads_;

    std::vector<Command> pending_; // not yet executed, kept sorted
    Replay replay_;
    std::vector<CombatEvent> events_; // last step only
};

} // namespace simcore
