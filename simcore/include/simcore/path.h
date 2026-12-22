#pragma once
// Deterministic grid pathfinding (A*), plus a request queue that spends a
// fixed number of node expansions per tick (issue #8; HPA* is the follow-up).
//
// Determinism (ADR-0003):
// - Integer costs only. A step costs the destination cell's Cost times 10
//   (straight) or 14 (diagonal); g and f are uint64, so no float rounding and
//   no overflow even across a 65,536-cell map.
// - The open list is ordered by (f, h, cell id): a strict total order, so the
//   pop sequence, and therefore the path, is identical with every standard
//   library's heap implementation. Ties never depend on insertion order.
// - Neighbours are visited in a fixed order. The per-tick budget counts node
//   expansions, never wall-clock time, so splitting a search across ticks gives
//   exactly the same path as running it at once.
//
// Covered routes (#1364, formations.md 14.2): a request with `covered` pays open_penalty_pct more, in integer
// division, for each step into open ground. The penalty only adds cost, so the heuristic stays admissible.
//
// Movement is 8-connected. A diagonal step needs both orthogonal neighbours
// passable (no cutting corners past walls or between two blocked cells).

#include <array>
#include <cstdint>
#include <deque>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/hash.h"
#include "simcore/los.h"

namespace simcore {

class SnapshotWriter; // snapshot.h
class SnapshotReader;

struct GridCell {
    std::uint32_t x = 0, y = 0;
    friend bool operator==(const GridCell&, const GridCell&) = default;
};

inline constexpr std::uint32_t kStraightStep = 10;
inline constexpr std::uint32_t kDiagonalStep = 14; // ~ 10 * sqrt(2)

enum class PathStatus : std::uint8_t {
    Pending = 0, // queued or still searching
    Found = 1,
    NoPath = 2,           // goal unreachable from start
    InvalidEndpoints = 3, // out of bounds, or goal impassable for this mobility
    ExpansionLimit = 4,   // gave up after maxExpansions (request's own cap)
};

struct PathRequest {
    GridCell start, goal;
    Mobility mobility = Mobility::Foot;
    // Hard cap on nodes expanded for this request, so an unreachable goal on a
    // big map cannot search the whole grid. 0 = no cap.
    std::uint32_t maxExpansions = 0;
    // formations.md 14.2 (#1364): a step into a cell that is not covered ground costs
    // cover_use.route.open_penalty_pct more. No effect in a finder made without those rules. Only a request
    // on foot is covered (World::coveredRoute()); a save with any other is refused.
    bool covered = false;
};

struct PathResult {
    PathStatus status = PathStatus::Pending;
    std::vector<GridCell> cells; // start .. goal inclusive when Found
    std::uint64_t cost = 0;      // sum of step costs when Found
    std::uint32_t expansions = 0;
};

// One search at a time over one grid. Reusable: per-cell scratch is reset by a
// generation counter, not by clearing arrays. The grid must outlive this and
// must not change while a search is active; call refreshCosts() after a
// rebuildCosts() on the grid. If the grid object is reassigned (even with
// other dimensions), the next begin() resizes the scratch to match.
class Pathfinder {
  public:
    // `rules` gives the sight rows and cover_use.route for covered requests (#1364); null, or rules without
    // the cover_use block: `covered` changes nothing. They must outlive this and not change.
    explicit Pathfinder(const GameplayGrid& grid, const CombatRules* rules = nullptr);

    // Recompute what is derived from the grid: the cheapest cell per mobility (heuristic) and the covered
    // ground.
    void refreshCosts();

    void begin(const PathRequest& request);
    // Expand at most `budget` nodes. Returns the number actually expanded;
    // done() turns true when the search finished (any status but Pending).
    std::uint32_t step(std::uint32_t budget);
    bool done() const { return result_.status != PathStatus::Pending; }
    bool active() const { return active_; }
    // The request being searched (valid while active()) and the nodes expanded for it so far. Together
    // they fix the whole search state (the search is a pure function of the two), which is what
    // PathQueue::hashInto() records.
    const PathRequest& request() const { return req_; }
    std::uint32_t expansions() const { return result_.expansions; }
    // Moves the result out; the finder is idle afterwards.
    PathResult take();

    // Convenience: begin + run to completion + take.
    PathResult find(const PathRequest& request);

    // Save games (#265, snapshot.cpp): the search in progress exactly (request, result so far, heuristic
    // floor, open list in heap order, and g / parent / closed of every cell it has seen), so a loaded
    // search continues bit-identically even if the grid's costs changed under it (a ruin, buildings.md
    // 19.6). load() needs the same grid dimensions; false (finder left idle) on a bad snapshot.
    void save(SnapshotWriter& out) const;
    bool load(SnapshotReader& in);

  private:
    struct OpenEntry {
        std::uint64_t f, h;
        std::uint32_t id;
    };
    struct OpenAfter { // min-heap on (f, h, id)
        bool operator()(const OpenEntry& a, const OpenEntry& b) const {
            if (a.f != b.f) return a.f > b.f;
            if (a.h != b.h) return a.h > b.h;
            return a.id > b.id;
        }
    };

    std::uint64_t heuristic(std::uint32_t x, std::uint32_t y) const;
    void finish(PathStatus status);
    void newGeneration();
    bool syncDimensions();
    void scanCosts();
    void scanCovered();

    const GameplayGrid* grid_;
    const CombatRules* rules_;
    std::uint32_t width_;
    std::array<Cost, kMobilityCount> minCost_{};
    // formations.md 14.2: 1 = covered ground, by cell id; empty = no penalty (no rules, or a penalty of 0).
    // A function of the grid and the rules, so it is neither hashed nor saved: a load rebuilds the World's
    // grid and calls refreshCosts() before it reads the search in progress.
    std::vector<std::uint8_t> coveredGround_;

    // Per-cell scratch, valid only where seen_[id] == gen_.
    std::vector<std::uint64_t> g_;
    std::vector<std::uint32_t> parent_;
    std::vector<std::uint32_t> seen_, closed_;
    std::uint32_t gen_ = 0;

    std::vector<OpenEntry> open_; // binary heap via std::push_heap/pop_heap
    PathRequest req_{};
    PathResult result_{};
    bool active_ = false;
};

// FIFO of path requests sharing one expansion budget per tick. Requests finish
// in submission order; the budget may carry one search across many ticks.
class PathQueue {
  public:
    // `rules`: as Pathfinder's.
    explicit PathQueue(const GameplayGrid& grid, const CombatRules* rules = nullptr) : finder_(grid, rules) {}

    // Returns a ticket; tickets count up from 1 in submission order.
    std::uint32_t submit(const PathRequest& request);
    // Drop a request that has not started yet (true if it was queued). A request already being searched
    // runs on and its result still arrives; the caller ignores it.
    bool cancel(std::uint32_t ticket);
    // Spend up to `expansionBudget` node expansions. Returns how many were used.
    std::uint32_t tick(std::uint32_t expansionBudget);

    struct Completed {
        std::uint32_t ticket;
        PathResult result;
    };
    // Results finished since the last call, in completion (= submission) order.
    std::vector<Completed> takeCompleted();

    std::size_t pending() const { return pending_.size() + (finder_.active() ? 1u : 0u); }
    Pathfinder& finder() { return finder_; }
    // Read-only (#1286): World::previewRoute() searches a copy, so its heuristic floor is this one's.
    const Pathfinder& finder() const { return finder_; }

    // Adds everything that decides future results to a state hash: queued requests, the active request
    // and its progress, results not yet taken, and the next ticket.
    void hashInto(StateHasher& h) const;

    // Save games (#265, snapshot.cpp): queued requests, the active search (Pathfinder::save), results not
    // yet taken and the next ticket. load() replaces this queue's state; false on a bad snapshot.
    void save(SnapshotWriter& out) const;
    bool load(SnapshotReader& in);

  private:
    Pathfinder finder_;
    std::deque<std::pair<std::uint32_t, PathRequest>> pending_;
    std::uint32_t activeTicket_ = 0;
    std::uint32_t nextTicket_ = 1;
    std::vector<Completed> completed_;
};

// True if a walker may go in a straight line from the centre of cell `a` to the centre of cell `b`: every
// cell the combat.md 1.1 walk visits after `a` (corner cells included, so a diagonal never squeezes
// between two blocked cells) is inside the grid and passable for `m`. `a` itself is not checked: a unit
// may stand on an impassable cell and walk off it.
bool walkClear(const GameplayGrid& grid, CellXY a, CellXY b, Mobility m);

// World-metre waypoints for a found path (#143). `cells` is start .. goal (PathResult::cells) and
// `destination` a point inside the goal cell; the walker starts somewhere in the first cell. Keeps, as
// cell centres, the second cell, every cell where the step direction changes (collinear runs collapse;
// no string-pulling) and the second-to-last cell, then ends with `destination` itself. So each segment
// is a hop to a neighbouring cell or one straight / diagonal run of path cells, and never leaves the
// cells A* allowed. A one-cell path gives just {destination}.
std::vector<Vec2> pathWaypoints(const std::vector<GridCell>& cells, Vec2 destination);

} // namespace simcore
