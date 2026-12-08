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

#include <cstdint>
#include <vector>

#include "simcore/data.h"
#include "simcore/rng.h"
#include "simcore/types.h"

namespace simcore {

class World;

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

struct AiIntent {
    std::vector<AiSquadIntent> squads; // P's living squads, index order
    AiPlanIntent plan;
    std::vector<AiContact> contacts; // squad order
};

class Commander {
  public:
    // `level` is copied. `seed` is the match seed (WorldConfig::seed): the Rng is seeded
    // seed ^ (0x9E3779B97F4A7C15 * (player + 1)).
    Commander(PlayerId player, const AiLevel& level, std::uint64_t seed);

    // Call once per tick, before world.step() (section 2). Thinks only on its cadence ticks (4.1) while the
    // match runs; reads `world` as const and submits Commands with tick = think tick + reaction (4.2).
    void update(World& world);

    PlayerId player() const { return player_; }
    // Every piece of commander state, the level's numbers included (section 2).
    std::uint64_t stateHash() const;
    // Jobs, goals, the plan and contacts as of the last think (section 9: the Unreal debug overlay).
    const AiIntent& intent() const { return intent_; }
    // Commands submitted so far.
    std::uint64_t commandsIssued() const { return commandsIssued_; }
    // Ticks between thinks and the think offset (4.1).
    Tick thinkTicks() const { return thinkTicks_; }
    Tick thinkOffset() const { return thinkOffset_; }

  private:
    enum class Kind : std::uint8_t { Line, Team, Mortar, Vehicle, Idle };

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
        bool running = false;          // R1: broken or falling back at the last think (or a FallBack sent)
        Tick restUntil = 0;            // R4
        bool smoked = false;           // 6.2: a pinned squad off its point threw smoke at its last think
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
    void assignJobs(const World& w);
    void choosePlan(const World& w);
    // `vehiclesWait`: 5.5's hold, decided once at the start of the think (plan in Stage, no arrival yet).
    void computeGoals(const World& w, bool vehiclesWait);
    // True on the think the plan goes Stage -> Assault (5.3); section 7's mortar smoke fires at that think.
    bool updatePhase(const World& w, bool vehiclesWait);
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

    // Scratch, rebuilt every think (not hashed).
    std::vector<View> view_;
    Tick now_ = 0;
    Scalar mapM_ = 0; // map edge in metres; 0 = no grid (no clamping)
    Scalar mapH_ = 0;
    AiIntent intent_;
};

} // namespace simcore
