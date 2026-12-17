// Building fire (#1036, docs/design/building-fire.md): the fire class of every building (4), the fire points
// HE adds (5), ignition, the four stages and the fire step (5, 6, 11), the garrison driven out (7), the fall
// (8), the fire cloud's numbers (9) and spread (10). The hooks into the Garrison order, the door step, the
// first-entry check and a stored Garrison are in garrison.cpp; the roof rule in sections.cpp; the cloud and
// the cap in smoke.cpp; the state hash in world.cpp; the snapshot in snapshot.cpp.
//
// Everything here is integer ticks and points, building and squad index order, and no RNG draw (11). The
// only non-integer maths is the static neighbour test at load (10).

#include <algorithm>
#include <cstdint>

#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/world.h"

namespace simcore {

namespace {

// "N s" is round(N x 20) ticks; the fire's seconds are whole numbers (schema), so exactly N x 20.
std::int64_t ticksOfS(std::int32_t seconds) {
    return std::int64_t(seconds) * kTicksPerSecond;
}

// floor(a / b) for b > 0, whatever the sign of a.
std::int64_t floorDiv(std::int64_t a, std::int64_t b) {
    return a >= 0 ? a / b : -((-a + b - 1) / b);
}

std::int64_t ceilDiv(std::int64_t a, std::int64_t b) {
    return -floorDiv(-a, b);
}

// 10: is the squared distance from p to the segment [a, z] at most `limitSq`? Integer maths up to the last
// step: with L = |z - a|^2 and t = (p - a).(z - a), the distance squared is |p - a|^2 (t <= 0), |p - z|^2
// (t >= L), else (|p - a|^2 L - t^2) / L, compared as |p - a|^2 L - t^2 <= limitSq x L. Map coordinates are
// whole metres well under 2^20, so every product fits 64 bits; only limitSq (spread_m squared) is not an
// integer, and the one comparison is a double one (IEEE, the same on every platform).
bool segmentWithin(MapPoint p, MapPoint a, MapPoint z, double limitSq) {
    const std::int64_t dx = z.x - a.x, dy = z.y - a.y;
    const std::int64_t px = p.x - a.x, py = p.y - a.y;
    const std::int64_t len = dx * dx + dy * dy;
    const std::int64_t t = px * dx + py * dy;
    if (len == 0 || t <= 0) return double(px * px + py * py) <= limitSq;
    if (t >= len) {
        const std::int64_t qx = p.x - z.x, qy = p.y - z.y;
        return double(qx * qx + qy * qy) <= limitSq;
    }
    const std::int64_t num = (px * px + py * py) * len - t * t; // >= 0 (Cauchy-Schwarz)
    return double(num) <= limitSq * double(len);
}

// gap(b, o)^2 <= limit^2: some vertex of one polygon within `limit` of some edge of the other, both ways.
bool gapWithin(const std::vector<MapPoint>& b, const std::vector<MapPoint>& o, Scalar limit) {
    const double limitSq = double(limit) * double(limit);
    const auto oneWay = [&](const std::vector<MapPoint>& from, const std::vector<MapPoint>& to) {
        for (const MapPoint p : from)
            for (std::size_t k = 0; k < to.size(); ++k)
                if (segmentWithin(p, to[k], to[(k + 1) % to.size()], limitSq)) return true;
        return false;
    };
    return oneWay(b, o) || oneWay(o, b);
}

} // namespace

// 4, 9, 10, 11: fire is on with the building_fire block, constructions.json and damageable buildings (the
// fall raises D(b)); then every building's class (a building that does not resolve has none:
// worldConfigError() refuses that config anyway), its cloud and its neighbours are derived once, and the
// state starts empty.
void World::initFire() {
    fireOn_ = false;
    fireF_.clear();
    fireT_.clear();
    fireCause_.clear();
    fireClass_.clear();
    fireCentre_.clear();
    fireRc_.clear();
    fireNbrs_.clear();
    if (!damageOn() || !rules_->buildingFire.enabled || !config_.data->constructions || !config_.buildings)
        return;
    fireOn_ = true;
    const ConstructionRules& k = *config_.data->constructions;
    const BuildingFireRules& f = rules_->buildingFire;
    const std::uint32_t n = buildings_.count();
    fireF_.assign(n, 0);
    fireT_.assign(n, -1);
    fireCause_.assign(n, -1);
    fireClass_.assign(n, FireClass::None);
    fireCentre_.assign(n, CellXY{});
    fireRc_.assign(n, 0);
    fireNbrs_.assign(n, {});
    const std::vector<MapBuilding>& map = *config_.buildings;
    for (std::uint32_t b = 0; b < n && b < map.size(); ++b) {
        const MapBuilding& mb = map[b];
        ConstructionSpec spec;
        std::string why;
        if (resolveConstruction(k, mb.kind, mb.construction ? &*mb.construction : nullptr, spec, why))
            fireClass_[b] = k.fireClass(spec);
        if (mb.polygon.empty()) continue;
        // 9: the cell of bbox(b)'s centre, (floor((xmin + xmax) / 4), floor((ymin + ymax) / 4)), and rc =
        // ceil(max(w, h) / 4) + margin_m / 2 cells.
        std::int64_t x0 = mb.polygon[0].x, x1 = x0, y0 = mb.polygon[0].y, y1 = y0;
        for (const MapPoint p : mb.polygon) {
            x0 = std::min(x0, p.x);
            x1 = std::max(x1, p.x);
            y0 = std::min(y0, p.y);
            y1 = std::max(y1, p.y);
        }
        fireCentre_[b] = {static_cast<std::int32_t>(floorDiv(x0 + x1, 4)),
                          static_cast<std::int32_t>(floorDiv(y0 + y1, 4))};
        fireRc_[b] = static_cast<std::uint32_t>(ceilDiv(std::max(x1 - x0, y1 - y0), 4) + f.smokeMarginM / 2);
    }
    // 10: o is a neighbour of b when its class burns and gap(b, o) <= spread_m of o's class (one-way).
    for (std::uint32_t b = 0; b < n && b < map.size(); ++b)
        for (std::uint32_t o = 0; o < n && o < map.size(); ++o)
            if (o != b && fireClass_[o] != FireClass::None && !map[b].polygon.empty() &&
                !map[o].polygon.empty() &&
                gapWithin(map[b].polygon, map[o].polygon, f.cls(fireClass_[o]).spreadM))
                fireNbrs_[b].push_back(o);
}

// 6: 0 before ignition; then by the age tick_ - t_i: 1 burning, 2 from untenable_s, 3 from fall_s, 4 from
// burn_s. Derived for the whole of tick_, so every rule of the tick (rule 2b, the door step, the read API)
// reads the same stage.
std::int32_t World::fireStage(std::uint32_t b) const {
    if (!fireOn_ || fireT_[b] < 0) return 0;
    const FireClassRule& r = rules_->buildingFire.cls(fireClass_[b]);
    const std::int64_t age = std::int64_t(tick_) - fireT_[b];
    if (age >= ticksOfS(r.burnS)) return 4;
    if (age >= ticksOfS(r.fallS)) return 3;
    if (age >= ticksOfS(r.untenableS)) return 2;
    return 1;
}

std::int32_t World::buildingFireIgnitePoints(std::uint32_t b) const {
    if (!fireOn_ || fireClass_[b] == FireClass::None) return 0;
    return rules_->buildingFire.cls(fireClass_[b]).ignitePoints;
}

// 5: F(b) += M[W].building (before points_pct), capped at destruction.max_points; nothing on a ruin. The
// caller decides that the impact counts (a blast impact whose cell(I) is a cell of b; not the breach charge,
// not a hand grenade).
void World::addFirePoints(std::uint32_t b, std::int32_t points) {
    if (!fireOn_ || points <= 0 || bldState_[b] == static_cast<std::int32_t>(BuildingDamageState::Ruined))
        return;
    fireF_[b] = static_cast<std::int32_t>(
        std::min<std::int64_t>(rules_->destruction.maxPoints, std::int64_t(fireF_[b]) + points));
}

void World::emitFire(std::uint32_t b, std::int32_t stage, std::int32_t cause) {
    CombatEvent e;
    e.type = CombatEventType::BuildingFire;
    e.shooter = kNoSoldier;
    e.target = kNoSoldier;
    e.weapon = kNoWeapon;
    e.building = b;
    e.fireStage = stage;
    e.fireCause = stage == 1 ? cause : -1;
    events_.push_back(e);
}

// 5: t_i = tick_, the cause, then the same tick: the stage 1 event, the fire cloud (9), every squad
// Approaching b dropped and halted (as buildings.md 19.6 for a ruin), every squad Entering b with its men
// outside holding where they stand (the door step admits nobody now; updateFormations no longer walks them to
// D).
void World::igniteBuilding(std::uint32_t b, std::int32_t cause) {
    fireT_[b] = static_cast<std::int32_t>(tick_);
    fireCause_[b] = cause;
    emitFire(b, 1, cause);
    addFireCloud(b);
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        if (s.garrisonBuilding != b) continue;
        if (s.garrisonState == GarrisonState::Approaching) {
            events_.push_back({.type = CombatEventType::OrderDropped,
                               .shooter = kNoSoldier,
                               .target = kNoSoldier,
                               .weapon = kNoWeapon,
                               .squad = si,
                               .order = CommandType::Garrison});
            stopSquad(si); // cancelApproach clears the state; the halt takes cover
        } else if (s.garrisonState == GarrisonState::Entering) {
            for (const auto m : s.members)
                if (hp_[m] > 0 && !inside(m)) {
                    goalX_[m] = posX_[m];
                    goalY_[m] = posY_[m];
                }
        }
    }
}

// 7: the door cell of b farthest from qc (largest squared cell distance). Doors are sorted (y, then x), so a
// strict > keeps the lower y, then the lower x, on a tie.
CellXY World::farthestDoor(std::uint32_t b, CellXY qc) const {
    const std::vector<CellXY>& doors = buildings_[b].doors;
    CellXY best = doors.front();
    std::int64_t bestSq = -1;
    for (const CellXY d : doors) {
        const std::int64_t dx = std::int64_t(d.x) - qc.x, dy = std::int64_t(d.y) - qc.y;
        if (dx * dx + dy * dy > bestSq) {
            best = d;
            bestSq = dx * dx + dy * dy;
        }
    }
    return best;
}

// 7 "Driven out": every squad of b Entering or Garrisoned, in squad index order, starts an exit (buildings.md
// 10.1) with the stored order Stop through the door farthest from its Q. Not a command: no broken filter, no
// OrderDropped. Exiting squads keep their own exit and door.
void World::driveOut(std::uint32_t b) {
    if (buildings_[b].doors.empty()) return; // a building with no door holds nobody (Garrison rule 2)
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        if (s.garrisonBuilding != b ||
            (s.garrisonState != GarrisonState::Entering && s.garrisonState != GarrisonState::Garrisoned))
            continue;
        s.door = farthestDoor(b, cellOf(s.coverThreat));                       // Qc: the slot order's (6.2)
        startExit(si, ExitOrder::Stop, {}, MovePace::Normal, Formation::Auto); // Stop keeps this X
    }
}

// 8: D(b) = max(D(b), need(b, burnt_state)), need = ceil(min_pct x SP / 100): no face, section, roof or
// storey points and no lastDamager (the damage step after it moves the state as built). On a ruin D >= SP >=
// need, so the max leaves it as it is. Then 10: every neighbour o of b (index order) not yet ignited and not
// ruined ignites now, cause b.
void World::fallBuilding(std::uint32_t b) {
    emitFire(b, 3, -1);
    const FireClassRule& r = rules_->buildingFire.cls(fireClass_[b]);
    const std::int64_t minPct = rules_->buildingDamage.state(std::size_t(r.burntState)).minPct;
    const auto need = static_cast<std::int32_t>(ceilDiv(minPct * bldSP_[b], 100));
    bldDamage_[b] = std::max(bldDamage_[b], std::min(need, bldSP_[b]));
    for (const std::uint32_t o : fireNbrs_[b])
        if (fireT_[o] < 0 && bldState_[o] != static_cast<std::int32_t>(BuildingDamageState::Ruined))
            igniteBuilding(o, static_cast<std::int32_t>(b));
}

// 11 step 6, after the apply step and before the building damage step: buildings in index order. a. Ignition
// (class not none, not ignited, F >= ignite_points; "not ruined" needs no test: F never grows on a ruin, and
// this step runs before the damage step that ruins). b. For a lit fire, the stage whose age is reached
// exactly now: 2 (event, drive-out), 3 (the fall: event, raise, spread), 4 (event). A building lit this tick
// (here, or by a spread from a lower index) has age 0, below every stage (untenable_s >= 1): no second event.
void World::updateBuildingFire() {
    if (!fireOn_) return;
    const BuildingFireRules& f = rules_->buildingFire;
    for (std::uint32_t b = 0; b < buildings_.count(); ++b) {
        if (fireClass_[b] == FireClass::None) continue;
        const FireClassRule& r = f.cls(fireClass_[b]);
        if (fireT_[b] < 0) {
            if (fireF_[b] >= r.ignitePoints) igniteBuilding(b, -1);
            continue;
        }
        const std::int64_t age = std::int64_t(tick_) - fireT_[b];
        if (age == ticksOfS(r.untenableS)) {
            emitFire(b, 2, -1);
            driveOut(b);
        } else if (age == ticksOfS(r.fallS)) {
            fallBuilding(b);
        } else if (age == ticksOfS(r.burnS)) {
            emitFire(b, 4, -1);
        }
    }
}

} // namespace simcore
