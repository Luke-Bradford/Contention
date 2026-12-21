// Destruction of the ground itself (#613, docs/design/destruction.md 3.3, 5-7, 12, 13): walls, hedges and
// fences per cell, woods per cell and craters per cell. Each cell keeps its points and state per class in
// the sorted cell damage table; the rows a state reads are layers on the World's own grid (a line cell's
// feature, a forest cell's forest state, a crater state: grid.h), set by settleCell(). No rule here draws a
// random number.
#include <algorithm>
#include <cstddef>
#include <utility>

#include "simcore/building.h"
#include "simcore/los.h"
#include "simcore/world.h"

namespace simcore {

namespace {

constexpr bool isLineClass(DestructionClass c) {
    return c == DestructionClass::Fence || c == DestructionClass::Hedge || c == DestructionClass::Wall;
}

// The grid feature a map puts on the cells of a line of this class (state 0 reads it).
constexpr Feature lineBase(DestructionClass c) {
    switch (c) {
    case DestructionClass::Hedge:
        return Feature::Hedge;
    case DestructionClass::Wall:
        return Feature::Wall;
    default:
        return Feature::Fence;
    }
}

} // namespace

// Construction (after the matrix and the terrain rows): which cells are line cells, from the map's features
// as they are before any prop sets a state. Needs the destruction states of the five cell classes.
void World::initCells() {
    const DestructionRules& d = rules_->destruction;
    for (DestructionClass c : {DestructionClass::Fence, DestructionClass::Hedge, DestructionClass::Wall,
                               DestructionClass::Forest, DestructionClass::Ground})
        if (d.cls(c).states.empty()) return;
    const GameplayGrid& grid = *ownGrid_;
    cellLine_.assign(std::size_t(grid.width()) * grid.height(), kNoLine);
    for (std::uint32_t y = 0; y < grid.height(); ++y)
        for (std::uint32_t x = 0; x < grid.width(); ++x) {
            const Feature f = grid.featureAt(x, y);
            const std::size_t at = std::size_t(y) * grid.width() + x;
            if (f == Feature::Fence) cellLine_[at] = static_cast<std::uint8_t>(DestructionClass::Fence);
            if (f == Feature::Hedge) cellLine_[at] = static_cast<std::uint8_t>(DestructionClass::Hedge);
            if (f == Feature::Wall) cellLine_[at] = static_cast<std::uint8_t>(DestructionClass::Wall);
        }
    cellsOn_ = true;
}

Feature World::lineFeature(DestructionClass cls, std::int32_t state) const {
    const auto& states = rules_->destruction.cls(cls).states;
    if (state <= 0) return lineBase(cls);
    if (state >= std::int32_t(states.size())) return Feature::None; // the virtual gone state
    const DestructionState& st = states[std::size_t(state)];
    if (st.gone) return Feature::None;
    return st.slot >= 0 ? destructionFeature(std::size_t(st.slot)) : lineBase(cls);
}

std::int32_t World::goneState(DestructionClass cls) const {
    const auto& states = rules_->destruction.cls(cls).states;
    for (std::size_t k = 1; k < states.size(); ++k)
        if (states[k].gone) return std::int32_t(k);
    return std::int32_t(states.size());
}

bool World::breachableFeature(Feature f) const {
    if (f == Feature::Wall || f == Feature::Hedge) return true;
    const auto v = static_cast<std::size_t>(f);
    if (v < kFeatureCount || v >= kGridFeatureCount || v - kFeatureCount >= destrSlotClass_.size())
        return false;
    const DestructionClass c = destrSlotClass_[v - kFeatureCount];
    return c == DestructionClass::Wall || c == DestructionClass::Hedge;
}

std::size_t World::cellLowerBound(std::uint32_t cell, DestructionClass cls) const {
    return std::size_t(
        std::lower_bound(cellDamage_.begin(), cellDamage_.end(), std::make_pair(cell, cls),
                         [](const CellDamage& e, const std::pair<std::uint32_t, DestructionClass>& k) {
                             return e.cell != k.first ? e.cell < k.first : e.cls < k.second;
                         }) -
        cellDamage_.begin());
}

CellDamage* World::findCell(std::uint32_t cell, DestructionClass cls) {
    const std::size_t i = cellLowerBound(cell, cls);
    return i < cellDamage_.size() && cellDamage_[i].cell == cell && cellDamage_[i].cls == cls
               ? &cellDamage_[i]
               : nullptr;
}

const CellDamage* World::findCell(std::uint32_t cell, DestructionClass cls) const {
    const std::size_t i = cellLowerBound(cell, cls);
    return i < cellDamage_.size() && cellDamage_[i].cell == cell && cellDamage_[i].cls == cls
               ? &cellDamage_[i]
               : nullptr;
}

// destruction.md 13: the table holds at most max_cells_damaged entries; past it no new entry is made (the
// read API says so: cellDamages().size()). A charge's gap (engineers.md 7) is the one forced entry: the
// grid cell it opens must stay open, which only an entry in its gone state guarantees.
CellDamage* World::touchCell(std::uint32_t cell, DestructionClass cls, bool force) {
    const std::size_t i = cellLowerBound(cell, cls);
    if (i < cellDamage_.size() && cellDamage_[i].cell == cell && cellDamage_[i].cls == cls)
        return &cellDamage_[i];
    if (!force && std::int32_t(cellDamage_.size()) >= rules_->destruction.maxCellsDamaged) return nullptr;
    return &*cellDamage_.insert(cellDamage_.begin() + std::ptrdiff_t(i), CellDamage{cell, cls, 0, 0});
}

std::int32_t World::cellState(CellXY c, DestructionClass cls) const {
    if (!cellsOn_ || !config_.grid->inBounds(c.x, c.y)) return 0;
    const CellDamage* e = findCell(std::uint32_t(c.y) * config_.grid->width() + std::uint32_t(c.x), cls);
    return e ? e->state : 0;
}

std::int32_t World::cellPoints(CellXY c, DestructionClass cls) const {
    if (!cellsOn_ || !config_.grid->inBounds(c.x, c.y)) return 0;
    const CellDamage* e = findCell(std::uint32_t(c.y) * config_.grid->width() + std::uint32_t(c.x), cls);
    return e ? e->points : 0;
}

// Brings the cell's grid layers to what the table says, then its costs: a line cell's feature from the state
// of its line entry; a forest cell's forest state; the crater state of its ground entry, shown only on a cell
// that is not water, has no feature (a prop or line cell keeps its feature's row, the crater waits under it)
// and is no building cell (destruction.md 6).
void World::settleCell(CellXY c) {
    const auto x = std::uint32_t(c.x), y = std::uint32_t(c.y);
    GameplayGrid& grid = *ownGrid_;
    const std::int32_t offsetBefore = groundOffsetCm(c);
    const std::uint32_t at = y * grid.width() + x;
    // wrecks.md 8.3 (#1335): a hulk cell reads its hulk's stage, before the line state and the trunk (a
    // crater waits under it: it shows only on a featureless cell, below).
    if (!hulkOwner_.empty() && hulkOwner_[at] != kNoHulk) {
        grid.setFeature(
            x, y, hulks_[hulkOwner_[at]].stage == HulkStage::Burning ? Feature::BurningHulk : Feature::Hulk);
    } else if (cellsOn_ && cellLine_[at] != kNoLine) {
        const auto cls = static_cast<DestructionClass>(cellLine_[at]);
        const CellDamage* e = findCell(at, cls);
        // A gone line cell may have a felled tree's trunk on it (#617: the walk stops at a feature, and a
        // gone cell has none): the trunk's row stays until it is cleared, then the cell reads its terrain
        // again.
        const bool trunk = !trunkOwner_.empty() && trunkOwner_[at] != kNoTree;
        grid.setFeature(x, y, trunk ? trunkFeature(trunkOwner_[at]) : lineFeature(cls, e ? e->state : 0));
    }
    if (cellsOn_ && !cellDamage_.empty()) {
        if (grid.terrainAt(x, y) == TerrainClass::Forest) {
            const CellDamage* e = findCell(at, DestructionClass::Forest);
            grid.setForestState(x, y, std::uint8_t(e ? e->state : 0));
        }
        const CellDamage* g = findCell(at, DestructionClass::Ground);
        const bool shows = g && g->state > 0 && grid.terrainAt(x, y) != TerrainClass::Water &&
                           grid.featureAt(x, y) == Feature::None && !buildings_.at(c);
        grid.setCraterState(x, y, std::uint8_t(shows ? g->state : 0));
    }
    grid.rebuildCostsAt(x, y, destrTerrain_);
    if (groundOffsetCm(c) != offsetBefore) groundDirty_ = true;
}

// Ground (#851, destruction-v2.md 9): all derived from the grid's crater and spill layers.
std::int32_t World::groundOffsetCm(CellXY c) const {
    if (!sectionsOn_ || !rules_->destructionV2.enabled || !ownGrid_ || !ownGrid_->inBounds(c.x, c.y))
        return 0;
    const auto x = std::uint32_t(c.x), y = std::uint32_t(c.y);
    std::int32_t cm = 0;
    if (const std::uint8_t k = ownGrid_->craterStateAt(x, y); k > 0 && k < craterCm_.size())
        cm = craterCm_[k];
    if (ownGrid_->spillAt(x, y)) cm += rules_->destructionV2.spill.cm;
    return cm;
}

Scalar World::groundHeightM(std::int32_t x, std::int32_t y) const {
    if (!ownGrid_ || !ownGrid_->inBounds(x, y)) return 0;
    return ownGrid_->heightAt(std::uint32_t(x), std::uint32_t(y)) +
           Scalar(groundOffsetCm({x, y})) / Scalar(100);
}

bool World::spillAt(CellXY c) const {
    return sectionsOn_ && ownGrid_ && ownGrid_->inBounds(c.x, c.y) &&
           ownGrid_->spillAt(std::uint32_t(c.x), std::uint32_t(c.y));
}

// 9.2: at state 4 every door cell of b; at state 3 the door cells 4-adjacent to a facade cell of the fallen
// half (none when no half is recorded). Doors are visited in their (y, x) order; a cell takes the spill once.
void World::applySpill(std::uint32_t b) {
    if (!sectionsOn_ || !ownGrid_ ||
        bldState_[b] < static_cast<std::int32_t>(BuildingDamageState::PartialCollapse))
        return;
    const BuildingInfo& info = buildings_[b];
    const bool ruin = bldState_[b] == static_cast<std::int32_t>(BuildingDamageState::Ruined);
    const std::uint8_t half = bldFallen_[b];
    bool changed = false;
    for (const CellXY d : info.doors) {
        if (ownGrid_->spillAt(std::uint32_t(d.x), std::uint32_t(d.y))) continue;
        bool on = ruin;
        if (!on && half != 0)
            for (const CellXY dir : {CellXY{1, 0}, CellXY{-1, 0}, CellXY{0, 1}, CellXY{0, -1}}) {
                const CellXY n{d.x + dir.x, d.y + dir.y};
                // facade is sorted by (y, x): the cell's rank is a binary search.
                const auto it =
                    std::lower_bound(info.facade.begin(), info.facade.end(), n,
                                     [](CellXY a, CellXY k) { return a.y != k.y ? a.y < k.y : a.x < k.x; });
                if (it == info.facade.end() || !(*it == n)) continue;
                const auto rank = std::size_t(it - info.facade.begin());
                if (rank < info.facadeHalf.size() && info.facadeHalf[rank] == half) {
                    on = true;
                    break;
                }
            }
        if (!on) continue;
        ownGrid_->setSpill(std::uint32_t(d.x), std::uint32_t(d.y), true);
        settleCell(d); // its offset check starts after the layer is set, so the change is counted here
        if (rules_->destructionV2.spill.cm != 0) groundDirty_ = true;
        changed = true;
    }
    if (changed && paths_) paths_->finder().refreshCosts();
}

void World::addCellPoints(std::uint32_t cell, DestructionClass cls, std::int32_t points) {
    if (points <= 0) return;
    // wrecks.md 13 (#1335): a hulk cell takes no destruction points (hulks are not destructible, 16).
    if (!hulkOwner_.empty() && hulkOwner_[cell] != kNoHulk) return;
    CellDamage* e = touchCell(cell, cls);
    if (!e) return;
    // destruction.md 12.1: a line cell already gone takes no more points.
    if (isLineClass(cls) && e->state >= goneState(cls)) return;
    e->points = std::min(e->points + points, rules_->destruction.maxPoints);
    cellDirty_.emplace_back(cell, cls);
}

// 3.3 impacts. cell(I) gets the weapon's matrix points for each class it has: the line feature the map put
// there, forest (terrain forest) and ground; each other cell within k = splash_cells cells (Chebyshev,
// clipped to the grid) gets half, rounded down. No points anywhere for an impact outside the grid.
void World::addCellImpact(std::uint32_t weapon, Vec2 at) {
    if (!cellsOn_ || weapon >= destrMatrix_.size()) return;
    const CellXY ic = cellOf(at);
    const GameplayGrid& grid = *config_.grid;
    if (!grid.inBounds(ic.x, ic.y)) return;
    const auto& row = destrMatrix_[weapon];
    const std::int32_t k = destrSplash_[weapon];
    const auto w = std::int64_t(grid.width()), h = std::int64_t(grid.height());
    for (std::int64_t y = std::max<std::int64_t>(0, ic.y - k); y <= std::min<std::int64_t>(h - 1, ic.y + k);
         ++y)
        for (std::int64_t x = std::max<std::int64_t>(0, ic.x - k);
             x <= std::min<std::int64_t>(w - 1, ic.x + k); ++x) {
            const bool centre = x == ic.x && y == ic.y;
            const auto pts = [&](DestructionClass c) {
                const std::int32_t v = row[static_cast<std::size_t>(c)];
                return centre ? v : v / 2;
            };
            const auto cell = std::uint32_t(y * w + x);
            if (cellLine_[cell] != kNoLine) {
                const auto line = static_cast<DestructionClass>(cellLine_[cell]);
                addCellPoints(cell, line, pts(line));
            }
            if (grid.terrainAt(std::uint32_t(x), std::uint32_t(y)) == TerrainClass::Forest)
                addCellPoints(cell, DestructionClass::Forest, pts(DestructionClass::Forest));
            addCellPoints(cell, DestructionClass::Ground, pts(DestructionClass::Ground));
        }
}

// 12 step 6, after the props: the entries that took points this tick, in cell index order (then class),
// rise to the highest state their points have reached, if higher. One CellDamaged per entry whose state rose.
void World::updateCells(bool& changed) {
    if (cellDirty_.empty()) return;
    std::sort(cellDirty_.begin(), cellDirty_.end());
    cellDirty_.erase(std::unique(cellDirty_.begin(), cellDirty_.end()), cellDirty_.end());
    const std::uint32_t width = config_.grid->width();
    for (const auto& [cell, cls] : cellDirty_) {
        CellDamage* e = findCell(cell, cls);
        const std::int32_t best = highestState(rules_->destruction.cls(cls), e->points);
        if (best <= e->state) continue;
        e->state = best;
        const CellXY c{std::int32_t(cell % width), std::int32_t(cell / width)};
        settleCell(c);
        changed = true;
        // A crater that does not show (water, a building cell, a cell that still has its feature) is state
        // and points only, with no event: when its feature goes, that cell's own event does (T-DESTR-8, 11).
        if (cls == DestructionClass::Ground &&
            ownGrid_->craterStateAt(std::uint32_t(c.x), std::uint32_t(c.y)) == 0)
            continue;
        events_.push_back(
            {.type = CombatEventType::CellDamaged, .cell = c, .cellClass = cls, .cellState = best});
    }
    cellDirty_.clear();
}

// Sets a line cell's entry to the gone state of its class (the cell reads its terrain alone, a crater under
// it shows). false when it already is, or when the table is full and the entry is not forced.
bool World::setLineGone(CellXY c, bool force, bool emit) {
    const std::uint32_t width = config_.grid->width();
    const auto at = std::uint32_t(c.y) * width + std::uint32_t(c.x);
    if (cellLine_[at] == kNoLine) return false;
    const auto cls = static_cast<DestructionClass>(cellLine_[at]);
    const std::int32_t gone = goneState(cls);
    CellDamage* e = touchCell(at, cls, force);
    if (!e || e->state >= gone) return false;
    e->state = gone;
    if (emit)
        events_.push_back(
            {.type = CombatEventType::CellDamaged, .cell = c, .cellClass = cls, .cellState = gone});
    settleCell(c);
    return true;
}

// 12 step 8, the crush step for one crusher that entered cell `now` (in the grid): a line cell in any state
// but gone makes every line cell within crush_half_cells of it gone (cell index order); a forest cell in
// state 0 becomes the class's crush state (destruction.md 5, 7).
void World::crushCells(CellXY now, bool& changed) {
    const GameplayGrid& grid = *config_.grid;
    const std::uint32_t width = grid.width();
    const auto at = std::uint32_t(now.y) * width + std::uint32_t(now.x);
    if (cellLine_[at] != kNoLine) {
        const auto cls = static_cast<DestructionClass>(cellLine_[at]);
        const CellDamage* e = findCell(at, cls);
        if ((e ? e->state : 0) < goneState(cls)) {
            const std::int32_t r = rules_->destruction.cls(cls).crushHalfCells;
            for (std::int32_t y = now.y - r; y <= now.y + r; ++y)
                for (std::int32_t x = now.x - r; x <= now.x + r; ++x)
                    if (grid.inBounds(x, y) && setLineGone({x, y}, false, true)) changed = true;
        }
    }
    if (grid.terrainAt(std::uint32_t(now.x), std::uint32_t(now.y)) == TerrainClass::Forest) {
        const std::int32_t crush = rules_->destruction.cls(DestructionClass::Forest).crush;
        const CellDamage* e = findCell(at, DestructionClass::Forest);
        if (crush > 0 && (e ? e->state : 0) == 0)
            if (CellDamage* f = touchCell(at, DestructionClass::Forest)) {
                f->state = crush;
                events_.push_back({.type = CombatEventType::CellDamaged,
                                   .cell = now,
                                   .cellClass = DestructionClass::Forest,
                                   .cellState = crush});
                settleCell(now);
                changed = true;
            }
    }
}

} // namespace simcore
