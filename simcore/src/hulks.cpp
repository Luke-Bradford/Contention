// Vehicle wrecks (#1335, docs/design/wrecks.md): a vehicle that dies, or is immobilised, lays its hull's
// footprint on the World's own grid as hulk cells in the tick it happens (the hulk step, 8.1, right after the
// apply step); a brewed-up one burns for burning.burn_s with a fire cloud and a heat zone, then turns cold.
// World members; the hooks that read hulks elsewhere are: applyDamage (the candidates), coverRank
// (heat, 5.4), spots (own-hulk concealment, 4.5), resolveShot (stop armour, 4.2), settleCell (hulk
// first, 8.3), addStruckPoints / addCellPoints (no destruction points on a hulk cell, 13), the state hash and
// the snapshot.

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <functional>
#include <optional>
#include <utility>
#include <vector>

#include "simcore/los.h"
#include "simcore/world.h"

namespace simcore {

namespace {

// "N s" in data means round(N x 20) ticks; build and fade are at least 1 (as smoke.cpp's).
Tick atLeastOneTick(std::int32_t seconds) {
    return std::max<Tick>(1, static_cast<Tick>(seconds) * kTicksPerSecond);
}

} // namespace

std::vector<CellXY> hulkFootprint(Vec2 p, Vec2 h, Scalar lengthM, Scalar widthM,
                                  const std::function<bool(CellXY)>& canTake) {
    const Scalar halfLength = lengthM * Scalar(0.5), halfWidth = widthM * Scalar(0.5);
    const CellXY cp = cellOf(p);
    std::vector<CellXY> out;
    for (std::int32_t dy = -2; dy <= 2; ++dy)
        for (std::int32_t dx = -2; dx <= 2; ++dx) {
            const CellXY c{cp.x + dx, cp.y + dy};
            bool inside = c == cp;
            if (!inside) {
                // d = C - P with C = (2 c.x + 1, 2 c.y + 1), the cell's centre in metres; each operation in
                // Scalar, in this order (3.1).
                const Scalar dX = Scalar(2 * c.x + 1) - p.x;
                const Scalar dY = Scalar(2 * c.y + 1) - p.y;
                const Scalar along = h.x * dX + h.y * dY;
                const Scalar across = h.x * dY - h.y * dX;
                inside = std::fabs(along) <= halfLength && std::fabs(across) <= halfWidth;
            }
            if (inside && canTake(c)) out.push_back(c);
        }
    return out;
}

void World::initHulks() {
    // 2: no hulk without the block enabled or without vehicle_damage (no vehicle is armoured); 7: the World
    // owns its grid whenever the block is enabled (the constructor's ownership test), so the cells are its
    // own.
    hulksOn_ = ownGrid_ && rules_ && rules_->hulks.enabled && rules_->vehicleDamage.enabled;
    if (!hulksOn_) return;
    hulkOwner_.assign(std::size_t(ownGrid_->width()) * ownGrid_->height(), kNoHulk);
    hulkBurnTicks_ = static_cast<Tick>(rules_->hulks.burnS) * kTicksPerSecond; // 5.2: round(burn_s x 20)
}

std::uint32_t World::hulkCellAt(CellXY c) const {
    if (hulkOwner_.empty() || !ownGrid_->inBounds(c.x, c.y)) return kNoHulk;
    return hulkOwner_[std::size_t(c.y) * ownGrid_->width() + std::size_t(c.x)];
}

std::uint32_t World::hulkAt(CellXY c) const {
    const std::uint32_t k = hulkCellAt(c);
    return k == kNoHulk ? kNoSoldier : hulks_[k].vehicle;
}

std::uint32_t World::hulkIndexOf(std::uint32_t vehicle) const {
    for (std::uint32_t k = 0; k < hulks_.size(); ++k)
        if (hulks_[k].vehicle == vehicle) return k;
    return kNoHulk;
}

// 3.2: in the grid, no feature (a gone line cell has none and takes the hulk; another hulk's cell has one),
// not a cell of a building (a breach gap's None cell inside a facade too) and not water.
bool World::canTakeHulk(CellXY c) const {
    const GameplayGrid& g = *ownGrid_;
    if (!g.inBounds(c.x, c.y)) return false;
    const auto x = std::uint32_t(c.x), y = std::uint32_t(c.y);
    return g.featureAt(x, y) == Feature::None && !buildings_.at(c) &&
           g.terrainAt(x, y) != TerrainClass::Water;
}

// 8.1 "writing a cell": the owner is set already. With the cell rules on, settleCell reads the hulk's stage
// first (8.3), hides a crater under it and rebuilds the costs with destrTerrain_; otherwise the feature and
// the costs from the data's terrain rules (as clearGapCell). Both rule sets carry the Hulk and BurningHulk
// rows (5.1: the loader writes the burning row into DataTables::terrain). Without the cell rules the other
// copies add nothing a hulk cell reads: `ruinTerrain_ = config_.data->terrain;` (garrison.cpp) adds only the
// Ruin row there, and the forest, crater and spill layers that destrTerrain_'s extra rows price are written
// only by destruction_cells.cpp (setForestState, setCraterState, setSpill), that is, with the cell rules.
void World::writeHulkCell(CellXY c) {
    if (cellsOn_) {
        settleCell(c);
        return;
    }
    const Hulk& k = hulks_[hulkCellAt(c)];
    const auto x = std::uint32_t(c.x), y = std::uint32_t(c.y);
    ownGrid_->setFeature(x, y, k.stage == HulkStage::Burning ? Feature::BurningHulk : Feature::Hulk);
    ownGrid_->rebuildCostsAt(x, y, config_.data->terrain);
}

// 5.4: within burning.heat_cells (Chebyshev) of any cell of a burning hulk.
bool World::heatCell(CellXY c) const {
    const std::int32_t r = rules_->hulks.heatCells;
    for (const Hulk& k : hulks_)
        if (k.stage == HulkStage::Burning)
            for (const CellXY h : k.cells)
                if (chebyshev(c, h) <= r) return true;
    return false;
}

// 4.2: max(cover.heavy.block_pen, the hulk's unit's armour at stop_armour); `none` = the heavy row's alone.
std::int32_t World::hulkStopPen(const Hulk& k) const {
    std::int32_t pen = rules_->cover[static_cast<std::size_t>(CoverClass::Heavy)].blockPen;
    if (const std::optional<ArmourFacing> f = rules_->hulks.stopArmour;
        f && unitType_[k.vehicle] != kNoUnitType)
        pen = std::max(pen, config_.data->units[unitType_[k.vehicle]].armour[*f]);
    return pen;
}

// 5.3: a Fire cloud (no cap, no weather multiplier), centre cell(P), active from the next tick, living
// burn_s.
void World::addHulkCloud(CellXY centre) {
    const HulkRules& h = rules_->hulks;
    pushCloud({.source = SmokeSource::Fire,
               .centre = centre,
               .startTick = tick_ + 1,
               .rc = static_cast<std::uint32_t>(h.smokeRadiusM) / 2, // radius_m is a whole, even number
               .buildTicks = atLeastOneTick(h.smokeBuildS),
               .lifeTicks = std::max<Tick>(1, hulkBurnTicks_),
               .fadeTicks = atLeastOneTick(h.smokeFadeS)});
}

// 8.1 a-d, the hulk step: cooling, then new hulks and brew-ups in soldier index order, then one path refresh
// and the route check (wheeled and tracked leaders), then the eviction from the heat of hulks lit this step.
void World::updateHulks() {
    if (!hulksOn_) {
        hulkNew_.clear();
        return;
    }
    const HulkRules& hr = rules_->hulks;
    bool changed = false;
    const auto event = [&](CombatEventType type, std::uint32_t v, HulkStage stage, std::uint32_t cells) {
        events_.push_back({.type = type,
                           .shooter = kNoSoldier,
                           .target = v,
                           .weapon = kNoWeapon,
                           .cells = cells,
                           .hulkStage = stage});
    };
    const auto setStage = [&](std::uint32_t k, HulkStage stage) {
        Hulk& hk = hulks_[k];
        hk.stage = stage;
        hk.stageTick = tick_;
        for (const CellXY c : hk.cells)
            writeHulkCell(c);
        changed = changed || !hk.cells.empty();
        event(CombatEventType::HulkStage, hk.vehicle, stage, 0);
    };
    // a. Cooling (5.2), in creation order: tick - tb >= round(burn_s x 20).
    for (std::uint32_t k = 0; k < hulks_.size(); ++k)
        if (hulks_[k].stage == HulkStage::Burning && tick_ - hulks_[k].stageTick >= hulkBurnTicks_)
            setStage(k, HulkStage::Cold);
    // b. New hulks and brew-ups (2, 3), in soldier index order (applyDamage filled hulkNew_ ascending).
    std::vector<std::uint32_t> lit; // the hulks that began burning in this step
    for (const HulkCandidate& n : hulkNew_) {
        const std::uint32_t v = n.vehicle;
        const bool burns = n.fate == VehicleOutcome::BrewedUp; // never the fate of one that lives on
        std::uint32_t k = hulkIndexOf(v);
        if (k != kNoHulk) {
            // 2 item 2: an immobilised vehicle that dies keeps its hulk and cells; brewed_up turns it
            // burning, knocked_out changes nothing.
            if (!burns) continue;
            setStage(k, HulkStage::Burning);
        } else {
            if (!n.died && !hr.immobilised) continue; // 2 item 2 needs `immobilised`
            const HulkFootprint& f = hr.footprintOf(classOf(v));
            k = static_cast<std::uint32_t>(hulks_.size());
            Hulk hk{.vehicle = v, .stage = burns ? HulkStage::Burning : HulkStage::Cold, .stageTick = tick_};
            hk.cells = hulkFootprint(soldierPosition(v), soldierHeading(v), f.lengthM, f.widthM,
                                     [&](CellXY c) { return canTakeHulk(c); });
            hulks_.push_back(std::move(hk));
            // Each cell is written at once, so a later vehicle of this step finds it taken (13: the lower
            // index keeps a shared cell).
            for (const CellXY c : hulks_[k].cells) {
                hulkOwner_[std::size_t(c.y) * ownGrid_->width() + std::size_t(c.x)] = k;
                writeHulkCell(c);
            }
            changed = changed || !hulks_[k].cells.empty();
            event(CombatEventType::HulkPlaced, v, hulks_[k].stage,
                  static_cast<std::uint32_t>(hulks_[k].cells.size()));
        }
        if (burns) {
            lit.push_back(k);
            addHulkCloud(cellOf(soldierPosition(v))); // 5.3: also for a hulk with no cell of its own
        }
    }
    hulkNew_.clear();
    // c. One rescan, then routes through new hulk cells planned again (6), tracked leaders included.
    if (changed) {
        paths_->finder().refreshCosts();
        repathBlocked(true);
    }
    // d. Eviction (5.4 item 2): each halted squad (not moving, not broken, not garrisoned or entering, not
    // mounting, aboard or dismounting) with a living member that uses cover standing in a heat cell of a hulk
    // lit this step takes cover as at a halt (formations.md 11.2 reason 6). The bailed-out crew is moving.
    if (lit.empty()) return;
    const std::int32_t r = hr.heatCells;
    const auto litHeat = [&](CellXY c) {
        for (const std::uint32_t k : lit)
            for (const CellXY h : hulks_[k].cells)
                if (chebyshev(c, h) <= r) return true;
        return false;
    };
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        const Squad& s = squads_[si];
        if (s.moving || s.broken || s.garrisonState != GarrisonState::None ||
            s.mountState != MountState::None)
            continue;
        const bool hot = std::any_of(s.members.begin(), s.members.end(), [&](std::uint32_t m) {
            return hp_[m] > 0 && rules_->classSight(classOf(m)).usesCover &&
                   litHeat(cellOf(soldierPosition(m)));
        });
        if (hot) takeCover(si, coverOffsets_);
    }
}

} // namespace simcore
