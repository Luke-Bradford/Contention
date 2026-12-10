// Engineers' breaching charges (#448, docs/design/engineers.md 3-8, 10, 12): the Breach order, where the
// charge goes (A, P, S), the placing step, the charge list and its blast, and the gap a blast opens in a wall
// or hedge. World members; the hooks into the other orders, halts, breaking, movement and the tick order are
// in world.cpp, and the blast itself is the HE blast of indirect.cpp with the breach block's numbers.
//
// Everything here is integer cell maths and squad / member index order. Placing draws no random number: the
// only draws are the blast's (indirect-fire.md 5.2, 5.4) and the collapse rolls it may cause (buildings.md
// 19.5).

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <optional>

#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/world.h"

namespace simcore {

namespace {

std::int64_t cellDistSq(CellXY a, CellXY b) {
    const std::int64_t dx = std::int64_t(a.x) - b.x, dy = std::int64_t(a.y) - b.y;
    return dx * dx + dy * dy;
}

Vec2 centreOf(CellXY c) {
    return GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y));
}

// A cell's 4-neighbours in tie order: lower y first, then lower x.
std::array<CellXY, 4> neighbours(CellXY c) {
    return {CellXY{c.x, c.y - 1}, CellXY{c.x - 1, c.y}, CellXY{c.x + 1, c.y}, CellXY{c.x, c.y + 1}};
}

} // namespace

bool World::isBreachedCell(CellXY c) const {
    for (const BreachGap& g : breaches_)
        if (std::find(g.cells.begin(), g.cells.end(), c) != g.cells.end()) return true;
    return false;
}

bool World::isBreachableCell(CellXY c) const {
    return config_.grid && breachableFeature(featureOfCell(config_.grid, c));
}

bool World::freeCell(CellXY c) const {
    const GameplayGrid& grid = *config_.grid;
    return grid.inBounds(c.x, c.y) && grid.passable(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Foot) &&
           featureOfCell(config_.grid, c) == Feature::None && !buildings_.at(c);
}

void World::cancelBreach(Squad& s) {
    if (s.breachState == BreachState::None) return;
    // The placer stops walking to P unless his squad is on the move (the formation update then gives him his
    // slot again); a halt that follows (Stop, Face) holds him anyway.
    if (const std::uint32_t m = s.breachPlacer; m != kNoSoldier && hp_[m] > 0 && !s.moving) {
        goalX_[m] = posX_[m];
        goalY_[m] = posY_[m];
    }
    s.breachState = BreachState::None;
    s.breachA = s.breachP = {};
    s.breachS = {};
    s.placeStart = 0;
    s.breachProgress = 0;
    s.breachPlacer = kNoSoldier;
}

// 4, after the ownership check. An out-of-range pace is ignored silently (orders.md 7), as is a squad with no
// living member (like Garrison). Refusals in the order of 4; then A, P and S by 3, the state, and the move to
// P's centre. A breach the squad already had was cancelled before this ran (apply, 4.1).
void World::orderBreach(const Command& cmd) {
    if (static_cast<std::size_t>(cmd.pace) >= kMovePaceCount) return;
    Squad& s = squads_[cmd.squad];
    if (!hasLivingMember(s)) return;
    if (!breachOn() || s.breachCharges == 0) return dropOrder(cmd); // 1: not engineers, or none left
    if (s.broken) return dropOrder(cmd);                            // 2
    // 3: a grid, and the target's cell a wall, a hedge or a cell of a building that is not ruined (a
    // non-finite point or one off the grid is none).
    const Vec2 t = cmd.target;
    if (!config_.grid || !onMap(t)) return dropOrder(cmd);
    const CellXY c = cellOf(t);
    const Feature f = featureOfCell(config_.grid, c);
    std::optional<std::uint32_t> b = buildings_.at(c);
    if (b && bldState_[*b] >= static_cast<std::int32_t>(BuildingDamageState::Ruined)) b.reset();
    if (!b && !breachableFeature(f)) return dropOrder(cmd);
    if (hasInside(s) || hasAboard(s)) return dropOrder(cmd); // 4: get out first
    // 5, with 3.1: a wall or hedge cell is A; for a building, the facade cell with a free 4-neighbour
    // nearest c (the facade is sorted y then x, so a strict < keeps the lower y, then the lower x).
    const auto hasFree = [&](CellXY a) {
        const auto n = neighbours(a);
        return std::any_of(n.begin(), n.end(), [&](CellXY k) { return freeCell(k); });
    };
    std::optional<CellXY> aim;
    if (b) {
        std::int64_t bestSq = 0;
        for (const CellXY a : buildings_[*b].facade) {
            if (!hasFree(a)) continue;
            if (const std::int64_t dSq = cellDistSq(a, c); !aim || dSq < bestSq) {
                aim = a;
                bestSq = dSq;
            }
        }
    } else if (hasFree(c)) {
        aim = c;
    }
    if (!aim) return dropOrder(cmd);
    // 3.2: P = the free 4-neighbour of A nearest the centroid's cell (ties: lower y, then lower x).
    const CellXY from = cellOf(*centroidOf(s));
    std::optional<CellXY> placing;
    std::int64_t bestSq = 0;
    for (const CellXY k : neighbours(*aim)) {
        if (!freeCell(k)) continue;
        if (const std::int64_t dSq = cellDistSq(k, from); !placing || dSq < bestSq) {
            placing = k;
            bestSq = dSq;
        }
    }
    // 3.3: S = the first of P's centre + k x u, k = floor(standoff_m) .. 0 whole metres, that is in the grid
    // on a cell passable on foot that is no building cell (a feature is allowed). k = 0 is P's centre, a free
    // cell, so the walk always ends.
    const Vec2 pc = centreOf(*placing);
    const Vec2 u{static_cast<Scalar>(placing->x - aim->x), static_cast<Scalar>(placing->y - aim->y)};
    Vec2 stand = pc;
    for (auto k = static_cast<std::int32_t>(std::floor(rules_->breach.standoffM)); k > 0; --k) {
        const Vec2 sk = pc + u * static_cast<Scalar>(k);
        const CellXY cell = cellOf(sk);
        if (enterable(cell, Mobility::Foot) && !buildings_.at(cell)) {
            stand = sk;
            break;
        }
    }
    // Accepted. A garrison or mount still Approaching ends as a Move ends it; the state is set before the
    // move is ordered, because a MoveFailed can fire inside orderMove (stopSquad then drops the breach).
    cancelApproach(s);
    cancelMount(s);
    endMission(s, true); // indirect-fire.md 3.1: as a Move
    s.breachState = BreachState::Approaching;
    s.breachA = *aim;
    s.breachP = *placing;
    s.breachS = stand;
    s.placeStart = 0;
    s.breachProgress = 0;
    s.breachPlacer = kNoSoldier;
    s.pace = cmd.pace;
    s.fallingBack = false;
    orderMove(cmd.squad, pc, s.formation);
}

std::uint32_t World::pickPlacer(const Squad& s) const {
    const Vec2 pc = centreOf(s.breachP);
    const Scalar reachSq = rules_->breach.reachM * rules_->breach.reachM;
    std::uint32_t near = kNoSoldier;
    Scalar nearSq = 0;
    for (const auto m : s.members) {
        if (hp_[m] <= 0) continue;
        const Scalar dSq = lengthSq(soldierPosition(m) - pc);
        if (dSq <= reachSq) return m;
        if (near == kNoSoldier || dSq < nearSq) {
            near = m;
            nearSq = dSq;
        }
    }
    return near;
}

// 5, one Approaching or Placing squad, after this tick's movement.
void World::breachStep(std::uint32_t si) {
    Squad& s = squads_[si];
    if (!hasLivingMember(s)) return; // the squad is dead: nothing more
    const Vec2 pc = centreOf(s.breachP);
    const Scalar reachSq = rules_->breach.reachM * rules_->breach.reachM;
    const auto atP = [&](std::uint32_t m) { return lengthSq(soldierPosition(m) - pc) <= reachSq; };
    // 1. Start: a living member within reach of P, or the move to P is over (it ended by arriving: a failed
    // or halted move dropped the breach in stopSquad).
    if (s.breachState == BreachState::Approaching) {
        bool start = !s.moving && s.pathTicket == 0;
        for (const auto m : s.members)
            start = start || (hp_[m] > 0 && atP(m));
        if (!start) return;
        s.breachState = BreachState::Placing;
        s.placeStart = tick_;
        s.breachProgress = 0;
        s.breachPlacer = pickPlacer(s);
    }
    // 3. Placer lost: the charge he was setting goes with him; the nearest living member takes over.
    if (hp_[s.breachPlacer] <= 0) {
        s.breachProgress = 0;
        s.breachPlacer = pickPlacer(s);
    }
    // 2. The placer gives up his cover cell and walks to P's centre (the formation update and the take-cover
    // step skip him).
    const std::uint32_t placer = s.breachPlacer;
    hasCover_[placer] = 0;
    goalX_[placer] = pc.x;
    goalY_[placer] = pc.y;
    // 4. Work: at P and not pinned.
    if (atP(placer) && suppState_[placer] != static_cast<std::uint8_t>(SuppressionState::Pinned))
        ++s.breachProgress;
    if (s.breachProgress >= placeTicks_) {
        // 5. Placed: the charge joins the list (two on one tick: squad index order, which is this loop's),
        // and the squad runs back to S as a Move at pace fast.
        const CellXY aim = s.breachA;
        const Vec2 stand = s.breachS;
        const std::optional<std::uint32_t> b = buildings_.at(aim);
        --s.breachCharges;
        charges_.push_back({.aim = aim,
                            .building = b ? *b : kNoBuilding,
                            .owner = s.owner,
                            .firer = placer,
                            .squad = si,
                            .blastTick = tick_ + fuseTicks_});
        events_.push_back({.type = CombatEventType::ChargePlaced,
                           .shooter = placer,
                           .target = kNoSoldier,
                           .weapon = breachWeapon_,
                           .squad = si,
                           .cell = aim,
                           .blastTick = tick_ + fuseTicks_});
        s.breachState = BreachState::None;
        s.breachA = s.breachP = {};
        s.breachS = {};
        s.placeStart = 0;
        s.breachProgress = 0;
        s.breachPlacer = kNoSoldier;
        s.pace = MovePace::Fast;
        s.fallingBack = false;
        orderMove(si, stand, s.formation);
    } else if (tick_ - s.placeStart >= giveUpTicks_) {
        // 6. Give up: no charge spent; the squad halts as a Stop and takes cover where it is.
        cancelBreach(s);
        dropSquadOrder(si, CommandType::Breach);
        haltAsStop(si);
    }
}

// 10 step 8d: squads in index order.
void World::updateBreaches() {
    if (!breachOn()) return;
    for (std::uint32_t si = 0; si < squads_.size(); ++si)
        if (squads_[si].breachState != BreachState::None) breachStep(si);
}

// 6, step 5: every charge due this tick, in list order, blasts at A's centre as an HE impact with the breach
// numbers (the features are those of the start of the tick: the wall the charge is on still stands), then
// leaves the list. A charge on a building that is not ruined also adds breach.building_points to D(b) by the
// path an HE impact's points take (the blast's own structure_per_hit lookup adds 0: the validator keeps
// breach.weapon out of that table).
void World::blastCharges() {
    blown_.clear();
    if (charges_.empty()) return;
    for (const PlacedCharge& c : charges_) {
        if (c.blastTick > tick_) continue;
        const Vec2 at = centreOf(c.aim);
        events_.push_back({.type = CombatEventType::Impact,
                           .shooter = c.firer,
                           .target = kNoSoldier,
                           .weapon = breachWeapon_,
                           .squad = c.squad,
                           .at = at,
                           .indirect = false});
        blast(c.firer, breachWeapon_, breachBlast_, at, at); // lastThreat = I: nobody saw a shooter
        if (c.building != kNoBuilding && damageOn())
            addBuildingDamage(c.building, rules_->breach.buildingPoints, c.firer, breachWeapon_);
        blown_.push_back(c);
    }
    if (!blown_.empty()) std::erase_if(charges_, [&](const PlacedCharge& c) { return c.blastTick <= tick_; });
}

void World::clearGapCell(CellXY c) {
    // With the destruction rules the gap is the cell's gone state in the cell damage table (so that a later
    // hit cannot give it a wall again), and its costs come from the rules that know the destruction rows.
    if (cellsOn_ && setLineGone(c, true, false)) return;
    ownGrid_->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::None);
    ownGrid_->rebuildCostsAt(std::uint32_t(c.x), std::uint32_t(c.y),
                             cellsOn_ ? destrTerrain_ : config_.data->terrain);
}

// 7, step 6, after the apply and the building damage step: for each charge that went off this tick and was
// not on a building, in list order, every cell within gap_half_cells (Chebyshev) of A that is a wall or a
// hedge now becomes open ground of its terrain class. Then, once, the path finder rescans its costs (as for
// a ruin, buildings.md 19.6). No gap cell left: no entry and no event.
void World::openGaps() {
    if (blown_.empty()) return;
    bool any = false;
    if (ownGrid_) {
        const std::int32_t r = rules_->breach.gapHalfCells;
        for (const PlacedCharge& c : blown_) {
            if (c.building != kNoBuilding) continue;
            BreachGap gap{.aim = c.aim, .cells = {}};
            for (std::int32_t y = c.aim.y - r; y <= c.aim.y + r; ++y)
                for (std::int32_t x = c.aim.x - r; x <= c.aim.x + r; ++x) {
                    const Feature f = featureOfCell(config_.grid, {x, y}); // None outside the grid
                    if (breachableFeature(f)) gap.cells.push_back({x, y});
                }
            if (gap.cells.empty()) continue;
            for (const CellXY cell : gap.cells)
                clearGapCell(cell);
            any = true;
            events_.push_back({.type = CombatEventType::Breached,
                               .shooter = c.firer,
                               .target = kNoSoldier,
                               .weapon = breachWeapon_,
                               .squad = c.squad,
                               .cell = c.aim,
                               .cells = static_cast<std::uint32_t>(gap.cells.size())});
            breaches_.push_back(std::move(gap));
        }
    }
    if (any) paths_->finder().refreshCosts();
    blown_.clear();
}

} // namespace simcore
