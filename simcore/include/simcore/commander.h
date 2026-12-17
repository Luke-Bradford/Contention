#pragma once
// The opponent commander AI for skirmish, control mode (#207, docs/design/opponent-ai.md sections 2-6, 8;
// smoke grenades, vehicle dischargers and mortar HE of section 7: #208. Mortar smoke waits for #196).
//
// A Commander plays one player P by the player's rules: it reads a const World only through what P's side
// may know (section 3: its own squads, enemy soldiers while spottedBy(P, i), points' owner, meter and the
// contested flag, the map's size and the public data) and acts only through World::submit, so its orders
// land in the replay like a human's and World::fromReplay reproduces an AI match without it.
//
// It lives outside the World: its state is not in World::stateHash() (Commander::stateHash() covers it).
// Host order each tick (section 2): the human's commands, then every commander in ascending player id
// (update()), then World::step(). Randomness only from its own Rng (one draw per new attack plan); maths in
// Scalar, no trig; squads, points and soldiers in index order, ties to the lower index.
//
// Group mode (#317, docs/design/delegation.md): the same Commander run for some of a human player's squads
// (its scope) with a task, Take(Q) or Hold(Q), in place of section 5's jobs and goals; built and run by
// simcore::Delegation (delegation.h).

#include <cstdint>
#include <optional>
#include <span>
#include <vector>

#include "simcore/building.h"
#include "simcore/command.h"
#include "simcore/data.h"
#include "simcore/rng.h"
#include "simcore/types.h"

namespace simcore {

class World;
class SnapshotWriter; // snapshot.h
class SnapshotReader;

inline constexpr std::uint32_t kNoPoint = UINT32_MAX;

// Section 5.1. Stored value (hashed); append only.
enum class AiJob : std::uint8_t {
    None = 0, // not assigned yet, or the squad has no living member
    Guard = 1,
    Hold = 2,
    Reinforce = 3,
    Spent = 4,
    Attack = 5,
    Support = 6,
    Vehicle = 7,
    Mortar = 8,
    Idle = 9
};

// The attack plan's phase (5.3). Stored value (hashed); append only.
enum class AiPhase : std::uint8_t { None = 0, Stage = 1, Assault = 2 };

// One of P's squads as the commander sees it at its last think (read API, section 9).
struct AiSquadIntent {
    std::uint32_t squad = 0; // index into World::squads()
    AiJob job = AiJob::None;
    std::uint32_t point = kNoPoint; // Guard, Hold, Reinforce, Spent: the point (file order)
    AiPhase phase = AiPhase::None;  // Attack squads: the plan's phase
    bool hasGoal = false;
    Vec2 goal{};
    bool resting = false; // R4: holds until the rest after a fall-back or a rally is over
    // 5.7 (#1061): the garrison building of record (the commander sent the squad there), kNoBuilding none.
    std::uint32_t building = kNoBuilding;
};

struct AiPlanIntent {
    bool active = false;
    std::uint32_t target = kNoPoint;
    AiPhase phase = AiPhase::None;
    Vec2 stage{};                   // S
    Vec2 dir{};                     // u' (unit vector from S toward the target)
    Tick firstArrival = UINT32_MAX; // the think that first saw a group squad at its stage goal
};

// The commander's memory of one enemy squad (3.2).
struct AiContact {
    std::uint32_t squad = 0;
    Vec2 pos{};
    std::uint32_t men = 0;
    bool vehicle = false;
    Tick seen = 0;
};

// Section 5.6: P's standing on points at the last think (mine vs theirs; neutral counts for nobody;
// stalemate: level with a point still neutral from stalemate_after_s on, #361). Stored value (snapshot);
// append only.
enum class AiStanding : std::uint8_t { Even = 0, Behind = 1, Ahead = 2, Stalemate = 3 };

struct AiIntent {
    std::vector<AiSquadIntent> squads; // P's living squads, index order
    AiPlanIntent plan;
    std::vector<AiContact> contacts; // squad order
    AiStanding standing = AiStanding::Even;
};

// Section 1's squad classes. Shared with Delegation's hand-over filter (delegation.md 2).
enum class AiSquadKind : std::uint8_t { Line, Team, Mortar, Vehicle, Idle };

// One squad as section 1 classifies it at this tick (no commander state involved).
struct AiSquadClass {
    AiSquadKind kind = AiSquadKind::Idle;
    bool alive = false;
    bool spent = false; // line squads and teams with living <= spent_frac x size
    bool antiTank = false;
    std::uint32_t living = 0;
    Vec2 centroid{};   // of the living members
    Scalar rangeM = 0; // longest weapon range_m
};
AiSquadClass aiClassify(const World& w, std::uint32_t squad, Scalar spentFrac);

// docs/design/delegation.md 4: a group commander's task. Stored value (hashed); append only.
enum class AiTask : std::uint8_t { None = 0, Take = 1, Hold = 2 };

// A group commander (delegation.md 1, 2): the player's own squads handed over with a task.
struct AiGroupSpec {
    std::uint32_t number = 0;          // g, 1..9
    Tick made = 0;                     // t0: the tick of the hand-over
    std::vector<std::uint32_t> squads; // its scope, ascending squad index
    AiTask task = AiTask::Take;        // Take or Hold
    std::uint32_t point = kNoPoint;    // Q (file order)
    Vec2 g0{};                         // mean centroid of the squads at hand-over (4.2 rule 3)
};

// What a group commander's last think did to its task (delegation.md 4.1), for Delegation's events.
struct AiTaskOutcome {
    enum class Kind : std::uint8_t { None, Done, Failed } kind = Kind::None;
    std::uint32_t point = kNoPoint;    // the Take's Q
    std::uint32_t fallback = kNoPoint; // Failed: R, or kNoPoint when the group dissolved
};

class Commander {
  public:
    // `level` is copied. `seed` is the match seed (WorldConfig::seed): the Rng is seeded
    // seed ^ (0x9E3779B97F4A7C15 * (player + 1)).
    Commander(PlayerId player, const AiLevel& level, std::uint64_t seed);
    // A group commander (delegation.md 3.2): scope, task and seed from `group`; the Rng is seeded
    // seed ^ (0x9E3779B97F4A7C15 * (player + 1)) ^ (0xD1B54A32D192ED03 * (t0 * 16 + g)).
    Commander(PlayerId player, const AiLevel& level, std::uint64_t seed, AiGroupSpec group);

    // Call once per tick, before world.step() (section 2). Thinks only on its cadence ticks (4.1) while the
    // match runs; reads `world` as const and submits Commands with tick = think tick + reaction (4.2).
    // A group commander instead holds them (delegation.md 3.3) and submits each one here on its own tick,
    // before thinking.
    void update(World& world);

    // Group commanders (delegation.md 4, 5). An opponent commander has no group: number() == 0.
    std::uint32_t number() const { return number_; }
    const std::vector<std::uint32_t>& scope() const { return scope_; }
    bool inScope(std::uint32_t squad) const;
    AiTask task() const { return task_; }
    std::uint32_t taskPoint() const { return taskPoint_; }
    bool hasHoldDir() const { return hasHoldDir_; }
    Vec2 holdDir() const { return holdDir_; } // u_h, once the Hold task has fixed it (4.2)
    // True once a failed Take found no point to fall back on (4.1): the host drops the group.
    bool dissolved() const { return dissolved_; }
    // What the last update did to the task (reset every update).
    const AiTaskOutcome& outcome() const { return outcome_; }
    // Commands decided but not yet given to the World (delegation.md 3.3).
    const std::vector<Command>& outbox() const { return outbox_; }
    // delegation.md 5: forget `squad` (its memo) and discard its held commands unsent.
    void release(std::uint32_t squad);

    PlayerId player() const { return player_; }
    // Every piece of commander state, the level's numbers included (section 2).
    std::uint64_t stateHash() const;
    // Jobs, goals, the plan and contacts as of the last think (section 9: the Unreal debug overlay).
    const AiIntent& intent() const { return intent_; }
    // Its Rng (the seed rule of 3.2 here and delegation.md 3.2; a save game carries it, #265).
    const Rng& rng() const { return rng_; }
    // Commands submitted so far.
    std::uint64_t commandsIssued() const { return commandsIssued_; }
    // Ticks between thinks and the think offset (4.1).
    Tick thinkTicks() const { return thinkTicks_; }
    Tick thinkOffset() const { return thinkOffset_; }

    // Save games (#265, snapshot.h; in snapshot.cpp). Everything stateHash() covers plus the outbox and the
    // last think's intent(), so a loaded commander updates exactly as the saved one would. The level is not
    // stored: loadSnapshot() takes the same AiLevel again and refuses another (nullopt), or a bad blob.
    std::vector<std::uint8_t> saveSnapshot() const;
    static std::optional<Commander> loadSnapshot(std::span<const std::uint8_t> bytes, const AiLevel& level);
    // The same without the blob header, for Delegation's snapshot.
    void save(SnapshotWriter& out) const;
    static std::optional<Commander> load(SnapshotReader& in, const AiLevel& level);

  private:
    friend struct CommanderTestAccess; // tests only (test_helpers.h): set one memo field
    using Kind = AiSquadKind;

    // Per squad of P (indexed by squad index; entries of other players' squads stay default and unhashed).
    struct Memo {
        bool owned = false;
        AiJob job = AiJob::None;
        std::uint32_t point = kNoPoint;
        bool hasLastMove = false; // the last order that placed the squad was our Move (4.3)
        Vec2 lastGoal{};
        MovePace lastPace = MovePace::Normal;
        Tick lastCmdTick = UINT32_MAX; // execution tick of our last command to it
        bool faced = false;            // 6.4: the Face check ran since the last Move
        // arcs.md 8 (#929): the tick of the last Face the commander sent this squad for facing (the arrival
        // Face or a directed team's re-face); kNever before the first. Hashed and saved like `faced`.
        Tick lastReface = UINT32_MAX;
        bool running = false; // R1: broken or falling back at the last think (or a FallBack sent)
        Tick restUntil = 0;   // R4
        bool smoked = false;  // 6.2: a pinned squad off its point threw smoke at its last think
        // Transport (transport.md 12, #401), used on carrier squads only: the squad it carries (kNoSquad =
        // none), the think it was paired, and whether its one ride of the match is over.
        std::uint32_t rider = kNoSquad;
        Tick pairedAt = 0;
        bool rideDone = false;
        // Engineers (engineers.md 11 R4b, #449): a Breach of ours is out and not yet accounted for, the
        // squad's charges when it was sent, and the first tick another may be tried after a failed one.
        bool breachSent = false;
        std::uint32_t sentCharges = 0;
        Tick noBreachUntil = 0;
        // Garrisons (5.7, #1061; opponent commander only): the building our Garrison went to (kNoBuilding =
        // no record), the point the squad held then, the threat point T of that think (the Face target),
        // whether the World ever had it Entering / Garrisoned / Exiting since, whether the once-per-entry
        // Face went out (6.4's `faced` is not touched), and the first tick a refused squad may be sent again.
        std::uint32_t garrisonBuilding = kNoBuilding;
        std::uint32_t garrisonPoint = kNoPoint;
        Vec2 garrisonT{};
        bool garrisonEntered = false;
        bool garrisonFaced = false;
        Tick noGarrisonUntil = 0;
        // 5.7: the record cleared (noGarrisonUntil stays: it is the wait after a refusal, not the record).
        void clearGarrison() {
            garrisonBuilding = kNoBuilding;
            garrisonPoint = kNoPoint;
            garrisonT = {};
            garrisonEntered = false;
            garrisonFaced = false;
        }
    };

    struct PointMemo {
        bool seen = false;          // lastMeter is valid
        std::int32_t lastMeter = 0; // 5.4: the meter at the last think
        bool threatened = false;
        Tick clearSince =
            UINT32_MAX; // first think of the current not-threatened run (kNever while threatened)
    };

    struct Plan {
        bool active = false;
        std::uint32_t target = kNoPoint;
        AiPhase phase = AiPhase::None;
        Vec2 stage{}, u{}, v{};
        Tick firstArrival = UINT32_MAX;
    };

    // Derived each think from the World (scratch, not state).
    struct View {
        Kind kind = Kind::Idle;
        bool alive = false;
        bool spent = false;
        bool antiTank = false;
        std::uint32_t living = 0;
        Vec2 centroid{};
        Scalar rangeM = 0; // longest weapon range_m
        bool hasGoal = false;
        Vec2 goal{};
        MovePace pace = MovePace::Normal;
    };

    void think(World& world);
    void readSquads(const World& w);
    void updateContacts(const World& w);
    void updatePoints(const World& w);
    // 5.6: behind / ahead / even from the points' owners now (no victory: even).
    AiStanding computeStanding(const World& w) const;
    void assignJobs(const World& w);
    void choosePlan(const World& w);
    // Sets plan_ to a new plan on `target` from G, with its one draw (5.3).
    void newPlan(const World& w, std::uint32_t target, Vec2 G);
    // The point owned by P nearest `from` (squared distance, ties file order), or kNoPoint.
    std::uint32_t nearestOwned(const World& w, Vec2 from) const;
    // Group mode (delegation.md 4): Take done / failed at the start of a think; false when dissolved.
    bool updateTask(const World& w);
    Vec2 holdDirection(const World& w, std::uint32_t point) const; // 4.2's u_h rules 1-4
    void assignTaskJobs(const World& w);
    void holdGoals(const World& w); // 4.2's table and slots
    // `vehiclesWait`: 5.5's hold, decided once at the start of the think (plan in Stage, no arrival yet).
    void computeGoals(const World& w, bool vehiclesWait);
    // True on the think the plan goes Stage -> Assault (5.3); section 7's mortar smoke fires at that think.
    bool updatePhase(const World& w, bool vehiclesWait);
    // transport.md 12: release, pair and ride for each carrier (after updatePhase, before tactics).
    void rideStep(World& world);
    // The carrier squad whose rider `s` is, or kNoSquad.
    std::uint32_t carrierOf(std::uint32_t s) const;
    // 5.5's stand-off: `goal` moved out to vehicle_standoff_m from the first point not owned by P it is near.
    Vec2 standOff(const World& w, Vec2 goal) const;
    // 6.1's R2 measure: mean suppression over the living suppressible members (0 without combat rules).
    Scalar meanSuppression(const World& w, std::uint32_t s) const;
    void tactics(World& world, bool assaultStarted);

    Scalar known(Vec2 q, Scalar r, bool freshOnly) const;
    bool arrived(const World& w, std::uint32_t s) const;
    bool ownedByMe(const World& w, std::uint32_t point) const;
    Vec2 clampToMap(Vec2 p) const;
    std::vector<std::uint32_t> group() const; // Attack squads, index order
    void submit(World& world, Command c, std::uint32_t squad);
    // 6.2's threat point T of a pinned squad, if any.
    bool threatPoint(const World& w, std::uint32_t s, Vec2& out) const;
    // Section 7: a Vehicle's dischargers (true when it fired them this think), a Mortar's smoke mission at
    // the Stage -> Assault think (true when it sent one) and its HE mission.
    bool dischargers(World& world, std::uint32_t s);
    bool mortarSmoke(World& world, std::uint32_t s);
    void mortarFire(World& world, std::uint32_t s);
    // engineers.md 11, R4b for engineer squad `s` with job Attack: true when R5 must send it nothing this
    // think (its breach runs, its charge waits for the fuse, or a Breach went out now).
    bool breachTactic(World& world, std::uint32_t s);
    // arcs.md 8.2: a halted directed team turns to a fresh contact outside its arc when none is inside.
    bool refaceTeam(World& world, std::uint32_t s);
    // 5.7, R4c for squad `s` (opponent commander only): true when R5 must send it nothing this think (a
    // Garrison or the entry's Face went out, our last command has not run, or it stays inside or on the way).
    bool garrisonTactic(World& world, std::uint32_t s);
    // 5.7: `s` is a holder (Guard or Hold, its unit's role in garrison_roles; never a generic squad).
    bool isHolder(const World& w, std::uint32_t s) const;
    // 5.7: the threat point T for point `p`, if any (fresh contact, remembered contact, another player's
    // point, a neutral point other than p; each the nearest to p's centre).
    bool garrisonThreat(const World& w, std::uint32_t p, Vec2& out) const;
    // 5.7 rules 1-6 and the choice: the building holder `s` takes at point `p` against threat T, or
    // kNoBuilding.
    std::uint32_t chooseGarrison(const World& w, std::uint32_t s, std::uint32_t p, Vec2 T) const;

    PlayerId player_;
    AiLevel level_;
    Rng rng_;
    Tick thinkTicks_ = 1, thinkOffset_ = 0, reactionTicks_ = 1;
    Tick memoryTicks_ = 0, freshTicks_ = 0, regroupTicks_ = 0, maxWaitTicks_ = 0, restTicks_ = 0;
    Scalar assaultRatio_ = 0, threatCostM_ = 0;

    std::vector<Memo> memo_;
    std::vector<PointMemo> points_;
    std::vector<AiContact> contacts_;
    Plan plan_;
    std::uint64_t commandsIssued_ = 0;
    bool done_ = false;

    // Group mode (delegation.md). number_ == 0: an opponent commander, none of these used or hashed.
    std::uint32_t number_ = 0;
    Tick made_ = 0;
    std::vector<std::uint32_t> scope_; // ascending
    AiTask task_ = AiTask::None;
    std::uint32_t taskPoint_ = kNoPoint;
    Vec2 g0_{};
    bool hasHoldDir_ = false;
    Vec2 holdDir_{};
    bool dissolved_ = false;
    std::vector<Command> outbox_; // decision order
    AiTaskOutcome outcome_;       // scratch for the host (not hashed)

    // Scratch, rebuilt every think (not hashed).
    std::vector<View> view_;
    Tick now_ = 0;
    Scalar mapM_ = 0; // map edge in metres; 0 = no grid (no clamping)
    Scalar mapH_ = 0;
    AiStanding standing_ = AiStanding::Even; // 5.6, recomputed from the World at each think
    AiIntent intent_;
};

} // namespace simcore
