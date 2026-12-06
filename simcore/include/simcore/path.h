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
// Movement is 8-connected. A diagonal step needs both orthogonal neighbours
// passable (no cutting corners past walls or between two blocked cells).

#include <array>
#include <cstdint>
#include <deque>
#include <vector>

#include "simcore/grid.h"

namespace simcore {

struct GridCell {
    std::uint32_t x = 0, y = 0;
    friend bool operator==(const GridCell&, const GridCell&) = default;
};

inline constexpr std::uint32_t kStraightStep = 10;
inline constexpr std::uint32_t kDiagonalStep = 14; // ~ 10 * sqrt(2)

enum class PathStatus : std::uint8_t {
    Pending = 0,      // queued or still searching
    Found = 1,
    NoPath = 2,       // goal unreachable from start
    InvalidEndpoints = 3, // out of bounds, or goal impassable for this mobility
    ExpansionLimit = 4,   // gave up after maxExpansions (request's own cap)
};

struct PathRequest {
    GridCell start, goal;
    Mobility mobility = Mobility::Foot;
    // Hard cap on nodes expanded for this request, so an unreachable goal on a
    // big map cannot search the whole grid. 0 = no cap.
    std::uint32_t maxExpansions = 0;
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
    explicit Pathfinder(const GameplayGrid& grid);

    void refreshCosts(); // recompute the cheapest cell per mobility (heuristic)

    void begin(const PathRequest& request);
    // Expand at most `budget` nodes. Returns the number actually expanded;
    // done() turns true when the search finished (any status but Pending).
    std::uint32_t step(std::uint32_t budget);
    bool done() const { return result_.status != PathStatus::Pending; }
    bool active() const { return active_; }
    // Moves the result out; the finder is idle afterwards.
    PathResult take();

    // Convenience: begin + run to completion + take.
    PathResult find(const PathRequest& request);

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

    const GameplayGrid* grid_;
    std::uint32_t width_;
    std::array<Cost, kMobilityCount> minCost_{};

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
    explicit PathQueue(const GameplayGrid& grid) : finder_(grid) {}

    // Returns a ticket; tickets count up from 1 in submission order.
    std::uint32_t submit(const PathRequest& request);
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

  private:
    Pathfinder finder_;
    std::deque<std::pair<std::uint32_t, PathRequest>> pending_;
    std::uint32_t activeTicket_ = 0;
    std::uint32_t nextTicket_ = 1;
    std::vector<Completed> completed_;
};

} // namespace simcore
