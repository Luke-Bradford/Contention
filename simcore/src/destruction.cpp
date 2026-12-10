// Destruction of map props (#612, docs/design/destruction.md 3.3, 4, 12): points from struck rounds and
// impacts, the destruction step (thresholds, flip, timers) and the crush step. A prop's damaged state is a
// row on every one of its cells of the World's own grid (a grid feature value per row,
// DestructionState::slot, or none for `gone`). No rule here draws a random number.
#include <algorithm>
#include <cmath>
#include <utility>

#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/world.h"

namespace simcore {

namespace {

// "N s" in data means round(N x 20) ticks (combat.md, Terms).
Tick ticksOf(Scalar seconds) {
    return static_cast<Tick>(std::lround(seconds * Scalar(kTicksPerSecond)));
}

// destruction.md 3.3: an impact reaches the props with a cell within this many cells (Chebyshev) of cell(I).
constexpr std::int32_t kPropImpactReachCells = 5;

bool isPolygonPropType(Feature f) {
    return f == Feature::Vehicle || f == Feature::Shed || f == Feature::Pile || f == Feature::Bales;
}

} // namespace

bool hasPolygonProps(const std::vector<MapProp>* props) {
    return props && std::any_of(props->begin(), props->end(),
                                [](const MapProp& p) { return isPolygonPropType(p.type); });
}

// Construction, before the path queue exists. Builds the matrix by weapon index, the static prop table, the
// cell -> prop lookup, the movement rules of the destruction rows, and puts each prop's starting state
// (destruction.md 4.1: a map entry's "state") on the World's own grid.
void World::initProps() {
    if (!rules_ || !rules_->destruction.enabled || !ownGrid_ || !config_.props || !config_.data) return;
    const DestructionRules& d = rules_->destruction;
    // The loader gives every class at least one state; tables built by hand without them have no props.
    for (DestructionClass c :
         {DestructionClass::Vehicle, DestructionClass::Shed, DestructionClass::Pile, DestructionClass::Bales})
        if (d.cls(c).states.empty()) return;
    destrMatrix_.assign(config_.data->weapons.size(), {});
    std::vector<std::uint8_t> seen(config_.data->weapons.size(), 0);
    for (const auto& [id, points] : d.matrix)
        if (const auto w = config_.data->weaponIndex(id); w && !seen[*w]) { // the first row for an id wins
            seen[*w] = 1;
            destrMatrix_[*w] = points;
        }
    destrTerrain_ = config_.data->terrain;
    for (const DestructionClassRules& cr : d.classes)
        for (const DestructionState& st : cr.states)
            if (st.slot >= 0 && st.row)
                destrTerrain_.featureMultiplier[kFeatureCount + std::size_t(st.slot)] = st.row->mult;

    const GameplayGrid& grid = *ownGrid_;
    for (const MapProp& mp : *config_.props) {
        if (!isPolygonPropType(mp.type)) continue; // fences are lines (#613)
        PropInfo info;
        info.cls = destructionClassOf(mp.type);
        info.base = mp.type;
        for (const CellXY c : mp.cells)
            if (grid.inBounds(c.x, c.y)) info.cells.push_back(c);
        if (!info.cells.empty()) {
            info.lo = info.hi = info.cells.front();
            for (const CellXY c : info.cells) {
                info.lo = {std::min(info.lo.x, c.x), std::min(info.lo.y, c.y)};
                info.hi = {std::max(info.hi.x, c.x), std::max(info.hi.y, c.y)};
            }
        }
        // The starting state: a state of the class without lasts_s; anything else is state 0 (the map
        // loader refuses it when it has the rules).
        PropState ps;
        const auto& states = d.cls(info.cls).states;
        if (!mp.state.empty())
            for (std::size_t k = 1; k < states.size(); ++k)
                if (states[k].id == mp.state && !states[k].timed) ps.state = std::int32_t(k);
        propInfo_.push_back(std::move(info));
        props_.push_back(ps);
    }
    propFlip_.assign(propInfo_.size(), 0);
    if (propInfo_.empty()) return;
    propAt_.assign(std::size_t(grid.width()) * grid.height(), kNoProp);
    for (std::uint32_t p = 0; p < propInfo_.size(); ++p)
        for (const CellXY c : propInfo_[p].cells) {
            std::uint32_t& at = propAt_[std::size_t(c.y) * grid.width() + std::size_t(c.x)];
            if (at == kNoProp) at = p;
        }
    for (std::uint32_t p = 0; p < propInfo_.size(); ++p)
        if (props_[p].state != 0) setPropState(p, props_[p].state);
}

// The grid feature of prop p in state s: `gone` reads the terrain alone, a state with its own row has its
// slot's feature, and a state with no row of its own is as the map made the prop.
void World::setPropState(std::uint32_t p, std::int32_t s) {
    props_[p].state = s;
    props_[p].stateTick = tick_;
    const PropInfo& info = propInfo_[p];
    const DestructionState& st = rules_->destruction.cls(info.cls).states[std::size_t(s)];
    const Feature f =
        st.gone ? Feature::None : (st.slot >= 0 ? destructionFeature(std::size_t(st.slot)) : info.base);
    for (const CellXY c : info.cells) {
        ownGrid_->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), f);
        ownGrid_->rebuildCostsAt(std::uint32_t(c.x), std::uint32_t(c.y), destrTerrain_);
    }
}

// 3.3 impacts. For each prop with a cell within 5 cells (Chebyshev) of cell(I): d(I, p) is the distance from
// I to the nearest point of any of p's cell squares (compared squared); within vehicle_hit_m the prop takes
// the matrix points (a `vehicle` also gets the flip mark when they reach flip_points), else within inner_m
// half of them (rounded down). Props in index order; the points only add, so the order cannot matter.
void World::addPropImpact(std::uint32_t weapon, const HeWeaponRule& w, Vec2 at) {
    if (!propsOn() || weapon >= destrMatrix_.size()) return;
    const CellXY ic = cellOf(at);
    if (!config_.grid->inBounds(ic.x, ic.y)) return; // no points anywhere
    const DestructionRules& d = rules_->destruction;
    // The boundary tests (T-DESTR-4) use radii and distances whose squares are exact in float (0.5, 1, 2, 3,
    // 4). simcore/CMakeLists.txt (unchanged lines) builds with `-Wall -Wextra -Wpedantic -ffp-contract=off`
    // (GCC, Clang) and `/W4 /permissive- /fp:precise` (MSVC), so no fused multiply-add moves a comparison.
    const Scalar hitSq = w.vehicleHitM * w.vehicleHitM, innerSq = w.innerM * w.innerM;
    for (std::uint32_t p = 0; p < propInfo_.size(); ++p) {
        const PropInfo& info = propInfo_[p];
        const std::int32_t pts = destrMatrix_[weapon][static_cast<std::size_t>(info.cls)];
        if (info.cells.empty() || ic.x < info.lo.x - kPropImpactReachCells ||
            ic.x > info.hi.x + kPropImpactReachCells || ic.y < info.lo.y - kPropImpactReachCells ||
            ic.y > info.hi.y + kPropImpactReachCells)
            continue;
        bool near5 = false;
        bool first = true;
        Scalar best = 0;
        for (const CellXY c : info.cells) {
            if (chebyshev(c, ic) <= kPropImpactReachCells) near5 = true;
            const Scalar x0 = Scalar(2 * c.x), y0 = Scalar(2 * c.y);
            const Scalar dx = std::max({x0 - at.x, Scalar(0), at.x - x0 - Scalar(2)});
            const Scalar dy = std::max({y0 - at.y, Scalar(0), at.y - y0 - Scalar(2)});
            const Scalar dSq = dx * dx + dy * dy;
            if (first || dSq < best) best = dSq;
            first = false;
        }
        if (!near5) continue;
        PropState& ps = props_[p];
        if (best <= hitSq) {
            ps.points = std::min(ps.points + pts, d.maxPoints);
            if (info.cls == DestructionClass::Vehicle && pts >= d.flipPoints) propFlip_[p] = 1;
        } else if (best <= innerSq) {
            ps.points = std::min(ps.points + pts / 2, d.maxPoints);
        }
    }
}

// 3.3 struck rounds: the first of the target's cover cells (combat.md 3.1: its own cell, then the cells of
// the ray walk toward the threat within los.cover_reach_cells, in walk order) whose current row is heavy. A
// man inside a building has no cover cells (his building row is the cover: #614).
std::optional<CellXY> World::struckCell(std::uint32_t target, CellXY threat) const {
    if (!rules_ || !config_.grid || slotBuilding_[target] != kNoBuilding) return std::nullopt;
    const CellXY at = cellOf(soldierPosition(target));
    const auto heavy = [&](CellXY c) {
        const Feature f = featureOfCell(config_.grid, c);
        return f != Feature::None && rules_->featureSight(f).cover == CoverClass::Heavy;
    };
    if (heavy(at)) return at;
    std::optional<CellXY> found;
    walkRay(at, threat, [&](CellXY c) {
        if (chebyshev(c, at) > rules_->coverReachCells) return false;
        if (heavy(c)) {
            found = c;
            return false;
        }
        return true;
    });
    return found;
}

void World::addStruckPoints(std::uint32_t weapon, CellXY cell) {
    if (!propsOn() || weapon >= destrMatrix_.size() || !config_.grid->inBounds(cell.x, cell.y)) return;
    const std::uint32_t p = propAt_[std::size_t(cell.y) * config_.grid->width() + std::size_t(cell.x)];
    if (p == kNoProp) return;
    PropState& ps = props_[p];
    ps.points = std::min(ps.points + destrMatrix_[weapon][static_cast<std::size_t>(propInfo_[p].cls)],
                         rules_->destruction.maxPoints);
}

// The highest state whose threshold P has reached (states without a threshold are reached by rule only).
std::int32_t World::highestState(const DestructionClassRules& cr, std::int32_t points) const {
    for (std::int32_t k = std::int32_t(cr.states.size()) - 1; k > 0; --k)
        if (cr.states[std::size_t(k)].points > 0 && cr.states[std::size_t(k)].points <= points) return k;
    return 0;
}

// 12 step 6, after the building damage step: props in index order. The new state is the highest of the
// threshold state of P, the flip state if marked, and `then` if the timer of the current state is up, if it
// is higher than the current one: one PropDamaged even when states were skipped. The costs of every changed
// cell are rebuilt as the state is set; the path finder rescans once after the last prop.
void World::updateDestruction() {
    if (!propsOn()) return;
    const DestructionRules& d = rules_->destruction;
    bool changed = false;
    for (std::uint32_t p = 0; p < propInfo_.size(); ++p) {
        const DestructionClassRules& cr = d.cls(propInfo_[p].cls);
        PropState& ps = props_[p];
        std::int32_t best = std::max(ps.state, highestState(cr, ps.points));
        if (propFlip_[p]) {
            propFlip_[p] = 0;
            best = std::max(best, cr.flip);
        }
        const DestructionState& cur = cr.states[std::size_t(ps.state)];
        if (cur.timed && cur.then >= 0 && tick_ - ps.stateTick >= ticksOf(cur.lastsS))
            best = std::max(best, cur.then);
        if (best <= ps.state) continue;
        setPropState(p, best);
        changed = true;
        events_.push_back({.type = CombatEventType::PropDamaged, .prop = p, .propState = best});
    }
    if (changed) paths_->finder().refreshCosts();
}

// 12 step 8, before movement: the cell of every living crusher (a vehicle whose mobility is in
// destruction.crush_mobility), in soldier index order.
void World::noteCrushers() {
    crushStart_.clear();
    if (!propsOn()) return;
    const DestructionRules& d = rules_->destruction;
    for (std::uint32_t i = 0; i < posX_.size(); ++i)
        if (hp_[i] > 0 && drives_[i] && !aboard(i) &&
            d.crushMobility[static_cast<std::size_t>(mobilityOf(i))])
            crushStart_.emplace_back(i, cellOf(soldierPosition(i)));
}

// 12 step 8, after movement (destruction.md 4.1): each crusher, in soldier index order, whose cell changed
// this tick and is a cell of prop p sends p to its class's crush state, at once, if that is higher. Only the
// cell the position is in counts. The path finder rescans once if anything changed.
void World::crushStep() {
    if (crushStart_.empty()) return;
    const DestructionRules& d = rules_->destruction;
    bool changed = false;
    for (const auto& [i, from] : crushStart_) {
        if (hp_[i] <= 0) continue;
        const CellXY now = cellOf(soldierPosition(i));
        if (now == from || !config_.grid->inBounds(now.x, now.y)) continue;
        const std::uint32_t p = propAt_[std::size_t(now.y) * config_.grid->width() + std::size_t(now.x)];
        if (p == kNoProp) continue;
        const std::int32_t crush = d.cls(propInfo_[p].cls).crush;
        if (crush <= props_[p].state) continue;
        setPropState(p, crush);
        changed = true;
        events_.push_back({.type = CombatEventType::PropDamaged, .prop = p, .propState = crush});
    }
    crushStart_.clear();
    if (changed) paths_->finder().refreshCosts();
}

} // namespace simcore
