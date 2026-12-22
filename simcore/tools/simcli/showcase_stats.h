#pragma once
// simcli --showcase-stats 1 (#1353): the counters of the showcase fight's five items
// (docs/design/showcase.md 4), for any scenario. Read-only: the final hash is the same with or without it.
//
// The line, printed once after the run:
//   showcase hole T storey T ko T fire T both_windows N cover T cover2 T cover_squads N smoke T wreck_men N
//   attacker P
// (one line). T is World::tick() after the step that showed it, or -1 when it never happened. The attacker P
// is the player of the scenario's first force. Counting stops after the step whose events hold MatchEnded;
// that step still counts. "Sample" below is a step after which the tick is a multiple of 20 (one second).
//
//   hole          first SectionDamaged with sectionState >= 1
//   storey        first FloorLost, or BuildingDamaged with buildingState >= 2 (it drops the upper storey
//                 without a FloorLost)
//   ko            first VehicleDamaged with outcome KnockedOut or BrewedUp
//   wreck_men     foot soldiers, either side, each counted once, who were alive within 20 m of a wreck at a
//                 sample; a wreck is the point where the vehicle stood after the step of its death fate
//   both_windows  10 s windows (tick / 200) in which the attacker and somebody else fired a Shot
//   fire          the first sample t at which window (t - 1) / 200 is such a window
//   cover_squads  the attacker's rifle, engineer and recon squads that arrived in cover: at a sample the
//                 leader had moved 100 m or more in total, the squad was not `moving`, and half or more of
//                 its living men had soldierCoverRank >= 1 (when a leader dies, the way from him to the
//                 man who takes over counts as moved)
//   cover, cover2 the earliest and the second earliest of those arrivals
//   smoke         first SmokeLaunched, or Impact of a smoke shell

#include <array>
#include <cstddef>
#include <cstdint>
#include <span>
#include <string>
#include <vector>

#include "simcore/types.h"
#include "simcore/world.h"

namespace simcli {

// What the counters read of the World after one step. Soldiers and squads are in the World's index order,
// which never changes: both lists only grow at the end.
struct ShowcaseSoldier {
    simcore::Vec2 at{};
    bool attacker = false;
    bool alive = false;
    bool vehicle = false;
};
struct ShowcaseSquad {
    bool counted = false; // the attacker's, with a rifle, engineer or recon unit
    bool moving = false;
    std::uint32_t leader = simcore::kNoSoldier;
    std::size_t living = 0, inCover = 0; // living members, and those with soldierCoverRank >= 1
};
struct ShowcaseFrame {
    simcore::Tick tick = 0; // World::tick() after the step
    std::span<const simcore::CombatEvent> events;
    std::vector<ShowcaseSoldier> soldiers;
    std::vector<ShowcaseSquad> squads; // read on samples only
};

class ShowcaseStats {
  public:
    explicit ShowcaseStats(simcore::PlayerId attacker) : attacker_(attacker) {}
    // Call once after every World::step. `data` is the World's.
    void afterStep(const simcore::World& w, const simcore::DataTables& data);
    // afterStep's two halves: the World as this step left it (the events point into it), and the counting.
    ShowcaseFrame read(const simcore::World& w, const simcore::DataTables& data) const;
    void add(const ShowcaseFrame& f);
    // The "showcase ..." line, without the newline.
    std::string line() const;

  private:
    struct SquadWalk {
        bool started = false;
        simcore::Vec2 last{}; // the leader's position at the last sample
        simcore::Scalar moved = 0;
        simcore::Tick arrived = simcore::kNeverTick;
    };
    void sample(const ShowcaseFrame& f);

    simcore::PlayerId attacker_;
    bool over_ = false;
    simcore::Tick hole_ = simcore::kNeverTick, storey_ = simcore::kNeverTick, ko_ = simcore::kNeverTick,
                  fire_ = simcore::kNeverTick, smoke_ = simcore::kNeverTick;
    std::vector<std::array<bool, 2>> windows_; // per window: somebody else fired, the attacker fired
    std::vector<simcore::Vec2> wrecks_;
    std::vector<bool> nearWreck_;  // per soldier
    std::vector<SquadWalk> walks_; // per squad
};

} // namespace simcli
