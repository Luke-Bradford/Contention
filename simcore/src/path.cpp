#include "simcore/path.h"

#include <algorithm>
#include <limits>
#include <utility>

namespace simcore {
namespace {

// Fixed neighbour order: 4 straight, then 4 diagonal. Changing it changes
// which of several equal-cost paths is chosen (still deterministic).
constexpr int kDx[8] = {0, 1, 0, -1, 1, 1, -1, -1};
constexpr int kDy[8] = {-1, 0, 1, 0, -1, 1, 1, -1};

constexpr std::uint32_t kNoParent = std::numeric_limits<std::uint32_t>::max();

} // namespace

Pathfinder::Pathfinder(const GameplayGrid& grid, const CombatRules* rules)
    : grid_(&grid), rules_(rules), width_(0) {
    refreshCosts();
}

// Size the scratch to the grid as it is NOW. The grid is held by reference
// and could be reassigned with other dimensions; indexing with a stale width
// would read or write out of bounds, so every search re-checks. Returns true
// if it had to resize (the caller then rescans costs for the heuristic).
bool Pathfinder::syncDimensions() {
    const std::size_t n = std::size_t(grid_->width()) * grid_->height();
    if (width_ == grid_->width() && g_.size() == n) return false;
    if (active_ && !done()) { // a search over the old grid can't continue
        open_.clear();
        result_ = PathResult{};
        result_.status = PathStatus::InvalidEndpoints;
    }
    width_ = grid_->width();
    g_.assign(n, 0);
    parent_.assign(n, kNoParent);
    seen_.assign(n, 0);
    closed_.assign(n, 0);
    gen_ = 1; // stamps are all 0, so generation 1 marks nothing as seen
    return true;
}

void Pathfinder::refreshCosts() {
    syncDimensions();
    scanCosts();
}

void Pathfinder::scanCosts() {
    for (std::size_t m = 0; m < kMobilityCount; ++m) {
        Cost lowest = 255;
        for (std::uint32_t y = 0; y < grid_->height(); ++y)
            for (std::uint32_t x = 0; x < grid_->width(); ++x) {
                const Cost c = grid_->costAt(x, y, static_cast<Mobility>(m));
                if (c != kImpassable && c < lowest) lowest = c;
            }
        minCost_[m] = lowest;
    }
    scanCovered();
}

// formations.md 14.2 (#1364): a cell is covered ground when its terrain class gives cover, or a cell within
// Chebyshev near_cells of it, itself included, holds a feature whose sight row gives cover. The class's own
// row, not cellTerrainSight(): a crater or spilled rubble gives a man cover but is no route.
void Pathfinder::scanCovered() {
    coveredGround_.clear();
    if (!rules_ || !rules_->coverUse.present || rules_->coverUse.openPenaltyPct == 0) return;
    const std::int64_t w = grid_->width(), h = grid_->height(), reach = rules_->coverUse.nearCells;
    coveredGround_.assign(std::size_t(w * h), 0);
    for (std::int64_t y = 0; y < h; ++y)
        for (std::int64_t x = 0; x < w; ++x) {
            const auto ux = std::uint32_t(x), uy = std::uint32_t(y);
            if (rules_->terrainSight(grid_->terrainAt(ux, uy)).cover != CoverClass::None)
                coveredGround_[std::size_t(y * w + x)] = 1;
            if (rules_->featureSight(grid_->featureAt(ux, uy)).cover == CoverClass::None) continue;
            for (std::int64_t j = std::max<std::int64_t>(0, y - reach); j <= std::min(h - 1, y + reach); ++j)
                for (std::int64_t i = std::max<std::int64_t>(0, x - reach); i <= std::min(w - 1, x + reach);
                     ++i)
                    coveredGround_[std::size_t(j * w + i)] = 1;
        }
}

std::uint64_t Pathfinder::heuristic(std::uint32_t x, std::uint32_t y) const {
    // Octile distance times the cheapest step anywhere on the map: never more
    // than the true remaining cost, so A* stays optimal.
    const std::uint64_t dx = x > req_.goal.x ? x - req_.goal.x : req_.goal.x - x;
    const std::uint64_t dy = y > req_.goal.y ? y - req_.goal.y : req_.goal.y - y;
    const std::uint64_t lo = std::min(dx, dy), hi = std::max(dx, dy);
    return std::uint64_t(minCost_[static_cast<std::size_t>(req_.mobility)]) *
           (kStraightStep * (hi - lo) + kDiagonalStep * lo);
}

void Pathfinder::newGeneration() {
    if (++gen_ == 0) { // wrapped after 4 billion searches: wipe the stamps
        std::fill(seen_.begin(), seen_.end(), 0u);
        std::fill(closed_.begin(), closed_.end(), 0u);
        gen_ = 1;
    }
}

void Pathfinder::begin(const PathRequest& request) {
    if (syncDimensions()) scanCosts(); // new grid: rescan the heuristic's floor too
    req_ = request;
    result_ = PathResult{};
    open_.clear();
    active_ = true;
    newGeneration();

    const auto& s = req_.start;
    const auto& t = req_.goal;
    // Cell ids are uint32 with kNoParent reserved; a full 65,536^2 grid would
    // collide with it (and needs ~70 GB of scratch, so HPA* handles it).
    const bool tooBig = std::uint64_t(width_) * grid_->height() >= kNoParent;
    if (tooBig || !grid_->inBounds(s.x, s.y) || !grid_->inBounds(t.x, t.y) ||
        !grid_->passable(t.x, t.y, req_.mobility)) {
        finish(PathStatus::InvalidEndpoints);
        return;
    }
    // The start may be impassable (a unit caught by a terrain change); it
    // can still walk off it.
    const std::uint32_t id = s.y * width_ + s.x;
    seen_[id] = gen_;
    g_[id] = 0;
    parent_[id] = kNoParent;
    const std::uint64_t h = heuristic(s.x, s.y);
    open_.push_back({h, h, id});
}

std::uint32_t Pathfinder::step(std::uint32_t budget) {
    std::uint32_t used = 0;
    const Mobility m = req_.mobility;
    const std::uint32_t goalId = req_.goal.y * width_ + req_.goal.x;
    const bool penalise = req_.covered && !coveredGround_.empty();
    const std::uint64_t penaltyPct = penalise ? std::uint64_t(rules_->coverUse.openPenaltyPct) : 0;
    while (!done() && used < budget) {
        if (open_.empty()) {
            finish(PathStatus::NoPath);
            break;
        }
        if (req_.maxExpansions != 0 && result_.expansions >= req_.maxExpansions) {
            finish(PathStatus::ExpansionLimit);
            break;
        }
        std::pop_heap(open_.begin(), open_.end(), OpenAfter{});
        const OpenEntry cur = open_.back();
        open_.pop_back();
        if (closed_[cur.id] == gen_) continue; // stale duplicate entry
        closed_[cur.id] = gen_;
        ++used;
        ++result_.expansions;

        if (cur.id == goalId) {
            finish(PathStatus::Found);
            break;
        }
        const std::uint32_t cx = cur.id % width_, cy = cur.id / width_;
        const std::uint64_t gCur = g_[cur.id];
        for (int k = 0; k < 8; ++k) {
            const std::int64_t nx = std::int64_t(cx) + kDx[k], ny = std::int64_t(cy) + kDy[k];
            if (!grid_->inBounds(nx, ny)) continue;
            const auto ux = std::uint32_t(nx), uy = std::uint32_t(ny);
            const Cost c = grid_->costAt(ux, uy, m);
            if (c == kImpassable) continue;
            const bool diagonal = k >= 4;
            if (diagonal && (!grid_->passable(ux, cy, m) || !grid_->passable(cx, uy, m))) continue;
            const std::uint32_t nid = uy * width_ + ux;
            if (closed_[nid] == gen_) continue;
            std::uint64_t cost = std::uint64_t(c) * (diagonal ? kDiagonalStep : kStraightStep);
            if (penalise && !coveredGround_[nid]) cost += cost * penaltyPct / 100; // formations.md 14.2
            const std::uint64_t gNew = gCur + cost;
            if (seen_[nid] == gen_ && g_[nid] <= gNew) continue;
            seen_[nid] = gen_;
            g_[nid] = gNew;
            parent_[nid] = cur.id;
            const std::uint64_t h = heuristic(ux, uy);
            open_.push_back({gNew + h, h, nid});
            std::push_heap(open_.begin(), open_.end(), OpenAfter{});
        }
    }
    return used;
}

void Pathfinder::finish(PathStatus status) {
    result_.status = status;
    open_.clear();
    if (status != PathStatus::Found) return;
    const std::uint32_t goalId = req_.goal.y * width_ + req_.goal.x;
    result_.cost = g_[goalId];
    for (std::uint32_t id = goalId; id != kNoParent; id = parent_[id])
        result_.cells.push_back({id % width_, id / width_});
    std::reverse(result_.cells.begin(), result_.cells.end());
}

PathResult Pathfinder::take() {
    active_ = false;
    PathResult out = std::move(result_);
    result_ = PathResult{};
    return out;
}

PathResult Pathfinder::find(const PathRequest& request) {
    begin(request);
    while (!done())
        step(std::numeric_limits<std::uint32_t>::max());
    return take();
}

std::uint32_t PathQueue::submit(const PathRequest& request) {
    const std::uint32_t ticket = nextTicket_++;
    pending_.emplace_back(ticket, request);
    return ticket;
}

std::uint32_t PathQueue::tick(std::uint32_t expansionBudget) {
    std::uint32_t used = 0;
    while (used < expansionBudget) {
        if (!finder_.active()) {
            if (pending_.empty()) break;
            activeTicket_ = pending_.front().first;
            finder_.begin(pending_.front().second);
            pending_.pop_front();
        }
        used += finder_.step(expansionBudget - used);
        if (finder_.done()) completed_.push_back({activeTicket_, finder_.take()});
    }
    return used;
}

std::vector<PathQueue::Completed> PathQueue::takeCompleted() {
    std::vector<Completed> out;
    out.swap(completed_);
    return out;
}

bool PathQueue::cancel(std::uint32_t ticket) {
    for (auto it = pending_.begin(); it != pending_.end(); ++it)
        if (it->first == ticket) {
            pending_.erase(it);
            return true;
        }
    return false;
}

namespace {
void hashRequest(StateHasher& h, const PathRequest& r) {
    h.add(r.start.x);
    h.add(r.start.y);
    h.add(r.goal.x);
    h.add(r.goal.y);
    // `covered` (#1364) is the mobility byte's top bit: distinct for every request, and a request that is not
    // covered hashes as it did before.
    static_assert(kMobilityCount <= 0x80);
    h.add(static_cast<std::uint8_t>(static_cast<std::uint8_t>(r.mobility) | (r.covered ? 0x80 : 0)));
    h.add(r.maxExpansions);
}
} // namespace

void PathQueue::hashInto(StateHasher& h) const {
    h.add(nextTicket_);
    h.add(static_cast<std::uint64_t>(pending_.size()));
    for (const auto& [ticket, request] : pending_) {
        h.add(ticket);
        hashRequest(h, request);
    }
    h.add(static_cast<std::uint8_t>(finder_.active()));
    if (finder_.active()) {
        h.add(activeTicket_);
        hashRequest(h, finder_.request());
        h.add(finder_.expansions());
    }
    h.add(static_cast<std::uint64_t>(completed_.size()));
    for (const auto& c : completed_) {
        h.add(c.ticket);
        h.add(static_cast<std::uint8_t>(c.result.status));
        h.add(static_cast<std::uint64_t>(c.result.cells.size()));
    }
}

bool walkClear(const GameplayGrid& grid, CellXY a, CellXY b, Mobility m) {
    bool clear = true;
    walkRay(a, b, [&](CellXY c) {
        clear = grid.inBounds(c.x, c.y) && grid.passable(std::uint32_t(c.x), std::uint32_t(c.y), m);
        return clear;
    });
    return clear;
}

std::vector<Vec2> pathWaypoints(const std::vector<GridCell>& cells, Vec2 destination) {
    std::vector<Vec2> out;
    const std::size_t n = cells.size();
    // Keep cell i (1 <= i <= n - 2) if it is the second cell, the second-to-last, or a turn.
    for (std::size_t i = 1; i + 1 < n; ++i) {
        const auto dir = [&](std::size_t from) {
            return std::pair<std::int64_t, std::int64_t>{std::int64_t(cells[from + 1].x) - cells[from].x,
                                                         std::int64_t(cells[from + 1].y) - cells[from].y};
        };
        if (i == 1 || i + 2 == n || dir(i - 1) != dir(i))
            out.push_back(GameplayGrid::cellCentre(cells[i].x, cells[i].y));
    }
    out.push_back(destination);
    return out;
}

} // namespace simcore
