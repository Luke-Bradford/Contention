// Lone trees (#617, docs/design/destruction.md 10, 12, 13): a tree is a map point with points, a state and,
// once it falls, a trunk that lies on the cells along its fall direction. A trunk is a grid feature (the row
// of the `snapped` or `felled` state, wheels cannot cross it), so the cell costs, line of sight and cover
// follow from the rows as for props. The one rule here that closes a passable cell is the felled trunk on a
// road, so the wheeled squads whose route crosses a closed cell plan again (repathBlocked). No rule here
// draws a random number.
#include <algorithm>
#include <cmath>
#include <utility>

#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/path.h"
#include "simcore/world.h"

namespace simcore {

namespace {

// The eight fall directions, index 0..7 = E, NE, N, NW, W, SW, S, SE (x east, y north); the cell step of
// each.
constexpr std::int32_t kStepX[8] = {1, 1, 0, -1, -1, -1, 0, 1};
constexpr std::int32_t kStepY[8] = {0, 1, 1, 1, 0, -1, -1, -1};
// The unit vectors of the eight directions. 0.70710678 is 1 / sqrt(2) to float precision.
constexpr Scalar kDiag = Scalar(0.70710678);
constexpr Scalar kUnitX[8] = {1, kDiag, 0, -kDiag, -1, -kDiag, 0, kDiag};
constexpr Scalar kUnitY[8] = {0, kDiag, 1, kDiag, 0, -kDiag, -1, -kDiag};

} // namespace

CellXY World::fallStep(std::int32_t dir) {
    return {kStepX[dir], kStepY[dir]};
}

// destruction.md 10: the direction nearest to `away` (a vector from where the blast fell, or a crusher's
// step, to the tree). The largest dot product with the eight unit vectors; a tie goes to the lower index (the
// loop replaces the best only when strictly larger), so a vector of length 0, or one that is not finite,
// gives E. The sums are two products each, so the build's flags decide their rounding; simcore/CMakeLists.txt
// has
//   MSVC:  target_compile_options(simcore PRIVATE /W4 /permissive- /fp:precise)
//   other: target_compile_options(simcore PRIVATE -Wall -Wextra -Wpedantic -ffp-contract=off)
// (no fused multiply-add), so every platform rounds them alike. Only a vector exactly on a sector edge could
// tell compilers apart, and the tests keep clear of the edges.
std::int32_t World::fallDirection(Vec2 away) {
    std::int32_t best = 0;
    Scalar bestDot = away.x * kUnitX[0] + away.y * kUnitY[0];
    for (std::int32_t k = 1; k < 8; ++k) {
        const Scalar d = away.x * kUnitX[k] + away.y * kUnitY[k];
        if (d > bestDot) {
            best = k;
            bestDot = d;
        }
    }
    return best;
}

// Construction (after the props and cells, before the path queue exists): the static tree table, the
// cell -> tree lookups and an empty state for each tree. Needs the destruction rules' tree class.
void World::initTrees() {
    if (!config_.trees || config_.trees->empty() || !rules_ || !rules_->destruction.enabled || !ownGrid_ ||
        rules_->destruction.treeSnapped < 0 || rules_->destruction.treeFelled < 0)
        return;
    const GameplayGrid& grid = *ownGrid_;
    const std::size_t cells = std::size_t(grid.width()) * grid.height();
    treeFirst_.assign(cells, kNoTree);
    trunkOwner_.assign(cells, kNoTree);
    for (const MapTree& mt : *config_.trees) {
        TreeInfo info;
        info.at = {mt.x, mt.y};
        info.cell = cellOf(info.at);
        // The map loader keeps every point inside the map; a hand-made config is clamped to the grid.
        info.cell = {std::clamp(info.cell.x, 0, std::int32_t(grid.width()) - 1),
                     std::clamp(info.cell.y, 0, std::int32_t(grid.height()) - 1)};
        info.heightM = mt.heightM;
        const auto t = std::uint32_t(treeInfo_.size());
        std::uint32_t& head = treeFirst_[std::size_t(info.cell.y) * grid.width() + std::size_t(info.cell.x)];
        if (head == kNoTree) {
            head = t;
        } else { // append, so a cell's trees stay in file order
            std::uint32_t last = head;
            while (treeInfo_[last].next != kNoTree)
                last = treeInfo_[last].next;
            treeInfo_[last].next = t;
        }
        treeInfo_.push_back(info);
    }
    trees_.assign(treeInfo_.size(), TreeState{});
    treeBest_.assign(treeInfo_.size(), 0);
    treeFrom_.assign(treeInfo_.size(), Vec2{});
}

// 10, impacts: like the cells (3.3), a tree in cell(I) takes matrix[W].tree and a tree in any other cell
// within splash_cells[W] cells (Chebyshev, clipped to the grid) half, rounded down. Each tree remembers the
// heaviest impact of the tick (the first one on a tie): the direction it falls away from. No draw.
void World::addTreeImpact(std::uint32_t weapon, Vec2 at) {
    if (!treesOn() || weapon >= destrMatrix_.size()) return;
    const CellXY ic = cellOf(at);
    const GameplayGrid& grid = *config_.grid;
    if (!grid.inBounds(ic.x, ic.y)) return;
    const std::int32_t full = destrMatrix_[weapon][static_cast<std::size_t>(DestructionClass::Tree)];
    if (full <= 0) return;
    const std::int32_t k = destrSplash_[weapon];
    const auto w = std::int64_t(grid.width()), h = std::int64_t(grid.height());
    for (std::int64_t y = std::max<std::int64_t>(0, ic.y - k); y <= std::min<std::int64_t>(h - 1, ic.y + k);
         ++y)
        for (std::int64_t x = std::max<std::int64_t>(0, ic.x - k);
             x <= std::min<std::int64_t>(w - 1, ic.x + k); ++x) {
            const std::int32_t pts = (x == ic.x && y == ic.y) ? full : full / 2;
            if (pts <= 0) continue;
            for (std::uint32_t t = treeFirst_[std::size_t(y * w + x)]; t != kNoTree; t = treeInfo_[t].next) {
                trees_[t].points = std::min(trees_[t].points + pts, rules_->destruction.maxPoints);
                if (treeBest_[t] == 0) treeDirty_.push_back(t);
                if (pts > treeBest_[t]) {
                    treeBest_[t] = pts;
                    treeFrom_[t] = at;
                }
            }
        }
}

Feature World::trunkFeature(std::uint32_t t) const {
    const auto& states = rules_->destruction.cls(DestructionClass::Tree).states;
    return destructionFeature(std::size_t(states[std::size_t(trees_[t].state)].slot));
}

// Puts the trunk of tree t on the grid for `state` (snapped: the top half, height / 2 long; felled or beyond:
// the whole height). The trunk is the walk from the tree's own cell along its fall direction, n =
// ceil(length / 2 m) cells counting that cell, stopping before the grid's edge and a cell that has a feature
// of its own (a building or its ruin, another trunk, a wall, a hedge, a prop: every one of them is a grid
// feature); the tree's own earlier trunk cells are not in the way (snapped to felled keeps its cells). Each
// cell reads the row of the state's slot. Cells the trunk no longer covers are cleared (none in practice: a
// felled trunk is longer than a snapped one in the same direction). Costs per cell; the caller refreshes the
// path finder.
void World::layTrunk(std::uint32_t t, std::int32_t state) {
    TreeState& ts = trees_[t];
    const TreeInfo& info = treeInfo_[t];
    const DestructionRules& d = rules_->destruction;
    GameplayGrid& grid = *ownGrid_;
    const auto width = std::size_t(grid.width());
    const Scalar length = state == d.treeSnapped ? info.heightM / Scalar(2) : info.heightM;
    const auto n = std::max<std::int32_t>(1, std::int32_t(std::ceil(length / kCellSizeM)));
    std::vector<CellXY> cells;
    for (std::int32_t k = 0; k < n; ++k) {
        const CellXY c{info.cell.x + kStepX[ts.dir] * k, info.cell.y + kStepY[ts.dir] * k};
        if (!grid.inBounds(c.x, c.y)) break;
        const std::size_t at = std::size_t(c.y) * width + std::size_t(c.x);
        if (grid.featureAt(std::uint32_t(c.x), std::uint32_t(c.y)) != Feature::None && trunkOwner_[at] != t)
            break;
        cells.push_back(c);
    }
    for (const CellXY c : ts.trunk)
        if (std::find(cells.begin(), cells.end(), c) == cells.end()) {
            trunkOwner_[std::size_t(c.y) * width + std::size_t(c.x)] = kNoTree;
            grid.setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::None);
            settleCell(c);
        }
    for (const CellXY c : cells) {
        trunkOwner_[std::size_t(c.y) * width + std::size_t(c.x)] = t;
        grid.setFeature(std::uint32_t(c.x), std::uint32_t(c.y), trunkFeature(t));
        settleCell(c);
    }
    ts.trunk = std::move(cells);
    ts.cleared = false;
    trunkLaid_ = true;
}

// A crusher has driven over the trunk: every cell of it reads its terrain again (a crater under it shows).
void World::clearTrunk(std::uint32_t t) {
    TreeState& ts = trees_[t];
    GameplayGrid& grid = *ownGrid_;
    for (const CellXY c : ts.trunk) {
        trunkOwner_[std::size_t(c.y) * grid.width() + std::size_t(c.x)] = kNoTree;
        grid.setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::None);
        settleCell(c);
    }
    ts.trunk.clear();
    ts.cleared = true;
}

// 12 step 6, after the cells: the trees that took points this tick, in tree index order, rise to the highest
// state their points have reached, if higher. A tree that reaches snapped or felled for the first time fixes
// its fall direction (away from the heaviest impact of the tick) and lays its trunk. One TreeDamaged per
// tree.
void World::updateTrees(bool& changed) {
    if (treeDirty_.empty()) return;
    std::sort(treeDirty_.begin(), treeDirty_.end());
    const DestructionRules& d = rules_->destruction;
    const DestructionClassRules& cr = d.cls(DestructionClass::Tree);
    for (const std::uint32_t t : treeDirty_) {
        TreeState& ts = trees_[t];
        const Vec2 from = treeFrom_[t];
        treeBest_[t] = 0;
        const std::int32_t best = highestState(cr, ts.points);
        if (best <= ts.state) continue;
        ts.state = best;
        changed = true;
        events_.push_back({.type = CombatEventType::TreeDamaged, .tree = t, .treeState = best});
        if (best < d.treeSnapped) continue; // stripped: the picture only
        if (ts.dir < 0) ts.dir = fallDirection(treeInfo_[t].at - from);
        layTrunk(t, best);
    }
    treeDirty_.clear();
}

// 12 step 8, after movement: a crusher whose cell changed from `from` into `now` first clears the trunk that
// lies on `now`, then fells the tree standing in `now` along its step (the sign of each coordinate's change,
// rounded like any other direction), keeping the direction a snapped tree has already fixed.
void World::crushTrees(CellXY from, CellXY now, bool& changed) {
    const auto at = std::size_t(now.y) * config_.grid->width() + std::size_t(now.x);
    if (const std::uint32_t t = trunkOwner_[at]; t != kNoTree) {
        clearTrunk(t);
        changed = true;
        events_.push_back({.type = CombatEventType::TreeCleared, .tree = t});
    }
    const DestructionRules& d = rules_->destruction;
    const std::int32_t crush = d.cls(DestructionClass::Tree).crush;
    for (std::uint32_t t = treeFirst_[at]; t != kNoTree; t = treeInfo_[t].next) {
        TreeState& ts = trees_[t];
        if (crush <= ts.state) continue;
        const auto sign = [](std::int32_t v) { return Scalar(v > 0) - Scalar(v < 0); };
        if (ts.dir < 0) ts.dir = fallDirection({sign(now.x - from.x), sign(now.y - from.y)});
        ts.state = crush;
        ts.points = std::max(ts.points, d.cls(DestructionClass::Tree).states[std::size_t(crush)].points);
        changed = true;
        events_.push_back({.type = CombatEventType::TreeDamaged, .tree = t, .treeState = crush});
        layTrunk(t, crush);
    }
}

// A trunk has closed cells to wheels. Every squad, in index order, that moves with a wheeled leader and
// either waits for its path (the search may have read the open cells) or has a route (the leader's cell, then
// the waypoints from the next one on, `walkClear`: each hop's cells after the first, corners included) that
// crosses a cell wheels cannot enter, plans again to the same destination, as a fresh Move order does: it
// holds while the search runs, and if there is no way it halts with MoveFailed. A leader standing on a closed
// cell is not blocked by it (`walkClear` does not test its first cell; the path finder accepts an impassable
// start), so he can leave.
void World::repathBlocked(bool tracked) {
    if (!paths_) return;
    const GameplayGrid& grid = *config_.grid;
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        if (!s.moving || s.leader == kNoSoldier || hp_[s.leader] <= 0 || !drives_[s.leader]) continue;
        const Mobility m = mobilityOf(s.leader);
        if (m != Mobility::Wheeled && !(tracked && m == Mobility::Tracked)) continue;
        bool blocked = s.pathTicket != 0;
        if (!blocked && !s.path.empty()) {
            CellXY a = cellOf(soldierPosition(s.leader));
            for (std::size_t k = s.pathNext; k < s.path.size() && !blocked; ++k) {
                const CellXY b = cellOf(s.path[k]);
                blocked = !walkClear(grid, a, b, m);
                a = b;
            }
        }
        if (blocked) orderMove(si, s.destination, s.formation);
    }
}

} // namespace simcore
