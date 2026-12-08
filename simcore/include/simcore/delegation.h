#pragma once
// Player-side delegation (#317, docs/design/delegation.md 2-5 and 8): a human player hands groups of their
// own squads to group commanders (the opponent Commander in group mode, commander.h) with a task, Take(Q) or
// Hold(Q), and takes squads back at any time.
//
// Host-side, like the opponent commander (opponent-ai.md 2): it lives outside the World, reads a const World,
// acts only through World::submit (each group commander holds its commands until their tick, 3.3) and is not
// in World::stateHash() (Delegation::stateHash() covers it). The World never knows which squads are
// delegated, so World::fromReplay reproduces a match without running any commander.
//
// Host order per tick (3.1): the human's input (a human order to a delegated squad calls release(squad)
// first, then submits it), then opponent commanders in ascending player id, then each Delegation in
// ascending player id (update()), then World::step(). A player has a Delegation or an opponent commander,
// never both.

#include <cstdint>
#include <optional>
#include <span>
#include <vector>

#include "simcore/commander.h"
#include "simcore/data.h"
#include "simcore/types.h"

namespace simcore {

class World;

inline constexpr std::uint32_t kMaxDelegationGroups = 9;

// Why handOver returned 0 (delegation.md 2: the cursor flash).
enum class HandOverRefusal : std::uint8_t {
    None = 0,
    NoSquads = 1,     // nothing left after the filter (P's squads with a living member, not Idle)
    NoRifleSquad = 2, // a Take with no line squad that is not spent
    NoFreeGroup = 3,  // 9 groups exist
    BadPoint = 4,     // no such point (or no victory scenario)
};

// delegation.md 7.4's toasts.
struct DelegationEvent {
    enum class Type : std::uint8_t { TakeDone = 0, TakeFailed = 1, GroupDestroyed = 2 } type = Type::TakeDone;
    std::uint32_t group = 0;
    std::uint32_t point = kNoPoint;    // TakeDone, TakeFailed: Q
    std::uint32_t fallback = kNoPoint; // TakeFailed: R, or kNoPoint (the group dissolved)
    Vec2 at{};                         // GroupDestroyed: the mean position of the last squad's members
};

// One group as the HUD reads it (delegation.md 8).
struct DelegationGroup {
    std::uint32_t number = 0; // g
    AiTask task = AiTask::None;
    std::uint32_t point = kNoPoint;
    bool hasHoldDir = false;
    Vec2 holdDir{};                    // u_h (Hold)
    std::vector<std::uint32_t> squads; // ascending
    const AiIntent* intent = nullptr;  // its commander's intent (valid until the next update or hand-over)
};

class Delegation {
  public:
    // `level` is copied; `matchSeed` is WorldConfig::seed.
    Delegation(PlayerId player, const AiLevel& level, std::uint64_t matchSeed);

    // delegation.md 2: makes a group of `squads` (P's, with a living member, not Idle; others are left out
    // without comment) with Take(point) or Hold(point) by the point's owner now. Returns its number g (the
    // lowest free in 1..9), or 0 with lastRefusal() set and nothing changed. Squads already in another group
    // leave it first (a group left empty is dissolved). The squads must exist (World::squads()), so a
    // hand-over of tick-0 spawns is made after the first step.
    std::uint32_t handOver(const World& world, std::span<const std::uint32_t> squads, std::uint32_t point);
    HandOverRefusal lastRefusal() const { return refusal_; }

    // delegation.md 5: the squad goes back to the player at once; its held commands are discarded unsent.
    // A group left with no squad is dissolved. No-op for a squad that is not delegated.
    void release(std::uint32_t squad);
    // The squad's group number, or 0 when it is under player control.
    std::uint32_t groupOf(std::uint32_t squad) const;

    // Host step 2, once per tick: squads with no living member are released (rule 3; a group whose last
    // squad died emits GroupDestroyed), then each group commander updates in ascending g.
    void update(World& world);

    PlayerId player() const { return player_; }
    // Each group's number and commander hash in ascending g (delegation.md 3.4).
    std::uint64_t stateHash() const;
    std::vector<DelegationGroup> groups() const;
    // Events of the last update() (delegation.md 8).
    const std::vector<DelegationEvent>& events() const { return events_; }

    // Save games (#265, delegation.md 3.4; in snapshot.cpp): the player, match seed and every group with its
    // commander's whole state (Commander::save), so a loaded Delegation resumes with the AI still running.
    // loadSnapshot() takes the same AiLevel again and refuses another (nullopt), or a bad blob. events() and
    // lastRefusal() start empty (they belong to the last update and hand-over before the save).
    std::vector<std::uint8_t> saveSnapshot() const;
    static std::optional<Delegation> loadSnapshot(std::span<const std::uint8_t> bytes, const AiLevel& level);

  private:
    struct Group {
        std::uint32_t number = 0;
        Commander commander;
    };

    void dropEmpty();

    PlayerId player_;
    AiLevel level_;
    std::uint64_t seed_;
    std::vector<Group> groups_; // ascending number
    std::vector<DelegationEvent> events_;
    HandOverRefusal refusal_ = HandOverRefusal::None;
};

} // namespace simcore
