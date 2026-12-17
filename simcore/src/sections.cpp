// Destruction v2, part A (#848, docs/design/destruction-v2.md 4-7.1, 11-12): where a hit lands on a building
// (a wall section per 2 m bay and storey, a roof cell per building cell, points per storey), what the states
// of sections and roof cells do (cover rows, the breach roll, breach doors), the storeys that come down one
// at a time, and the storey factor of a blast inside a building. The building's own points, faces and
// states are garrison.cpp's (#295, #614); this file adds beside them. The only RNG draws are one per man on a
// section that becomes breached and one per man on a storey that falls (12, "RNG"): sections in section index
// order, the men on one section in soldier index order.
// Everything is inert unless combat_rules.json has `destruction_v2` and the buildings can be damaged
// (sectionsOn_): without it the World plays as before.
#include <algorithm>
#include <cmath>
#include <cstdint>

#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/world.h"

namespace simcore {

namespace {

// "N s" in data means round(N x 20) ticks (combat.md, Terms); at least one tick.
Tick ticksOf(Scalar seconds) {
    const auto t = static_cast<Tick>(std::lround(seconds * Scalar(kTicksPerSecond)));
    return t < 1 ? 1 : t;
}

Vec2 centreOf(CellXY c) {
    return GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y));
}

// Squared distance from a cell's centre to p, in double: each float is exact in a double, so the differences,
// their squares (at most 48 bits) and the sum (at most 49) are exact: no rounding, so a tie is a true tie.
double distSqToCell(CellXY c, Vec2 p) {
    const double dx = double(centreOf(c).x) - double(p.x), dy = double(centreOf(c).y) - double(p.y);
    return dx * dx + dy * dy;
}

} // namespace

// Construction (after the faces exist): one wall section per facade cell and storey, one roof cell per cell
// of b, one storey point per storey, `standing` = the static floor count. All zero, state 0.
void World::initSections() {
    sectionsOn_ = false;
    grenadeWeapon_ = kNoWeapon;
    grenadesAir_.clear();
    sections_.clear();
    roofs_.clear();
    floorPts_.clear();
    standing_.clear();
    bldRevision_.clear();
    bldTouched_.clear();
    craterCm_.clear();
    groundRev_ = 0;
    groundDirty_ = false;
    if (!damageOn() || !facesOn_ || !rules_->destructionV2.enabled) return;
    sectionsOn_ = true;
    // 9.1: the offset of each ground state that has a ground.crater_cm entry, by state index (0 for the
    // rest). The loader checks every id is a ground state when the destruction rules are loaded; without
    // them there are no craters and the table stays empty.
    if (rules_->destruction.enabled) {
        const auto& ground = rules_->destruction.cls(DestructionClass::Ground).states;
        craterCm_.assign(ground.size(), 0);
        for (std::size_t k = 1; k < ground.size(); ++k)
            for (const auto& [id, cm] : rules_->destructionV2.craterCm)
                if (id == ground[k].id) craterCm_[k] = cm;
    }
    // destruction-v2.md 7.2 (#850): the grenade's weapons row and its blast numbers as an HE rule (a direct
    // blast with no vehicle hit: the grenade is no anti-armour round). An id the weapons table does not have
    // is the validator's error; grenades are then off.
    grenadeBlast_ = {};
    if (const auto w = config_.data->weaponIndex(rules_->destructionV2.grenade.weapon)) {
        const DestructionV2Rules::Grenade& g = rules_->destructionV2.grenade;
        grenadeWeapon_ = *w;
        grenadeBlast_.weapon = g.weapon;
        grenadeBlast_.delivery = HeDelivery::Direct;
        grenadeBlast_.innerM = g.innerM;
        grenadeBlast_.outerM = g.outerM;
        grenadeBlast_.suppRadiusM = g.suppRadiusM;
        grenadeBlast_.vehicleHitM = 0;
    }
    const std::uint32_t n = buildings_.count();
    sections_.assign(n, {});
    roofs_.assign(n, {});
    floorPts_.assign(n, {});
    standing_.assign(n, 1);
    bldRevision_.assign(n, 0);
    bldTouched_.assign(n, 0);
    for (std::uint32_t b = 0; b < n; ++b) {
        const BuildingInfo& info = buildings_[b];
        sections_[b].assign(info.facade.size() * std::size_t(info.floors), {});
        roofs_[b].assign(info.cells.size(), {});
        floorPts_[b].assign(std::size_t(info.floors), 0);
        standing_[b] = info.floors;
    }
}

std::uint32_t World::sectionIndexOf(std::uint32_t b, CellXY c, std::int32_t k) const {
    const BuildingInfo& info = buildings_[b];
    const std::uint32_t rank = facadeRank(info, c);
    if (rank == kNoFace || k < 0 || k >= info.floors) return UINT32_MAX;
    return rank * std::uint32_t(info.floors) + std::uint32_t(k);
}

// 5.1: the section of slot (c, k) of b is at least `atLeast` (1 holed, 2 breached).
bool World::sectionHoledAt(std::uint32_t b, CellXY c, std::int32_t k, std::uint8_t atLeast) const {
    if (!sectionsOn_) return false;
    const std::uint32_t i = sectionIndexOf(b, c, k);
    return i != UINT32_MAX && sections_[b][i].state >= atLeast;
}

// 5.2: a door cell of b with a facade neighbour whose storey-0 section is breached.
bool World::isBreachDoor(std::uint32_t b, CellXY door) const {
    if (!sectionsOn_) return false;
    for (const CellXY d : {CellXY{1, 0}, CellXY{-1, 0}, CellXY{0, 1}, CellXY{0, -1}})
        if (sectionHoledAt(b, {door.x + d.x, door.y + d.y}, 0, 2)) return true;
    return false;
}

std::vector<CellXY> World::breachDoors(std::uint32_t b) const {
    std::vector<CellXY> out;
    if (!sectionsOn_ || b >= buildings_.count()) return out;
    for (const CellXY d : buildings_[b].doors) // sorted (y, then x)
        if (isBreachDoor(b, d)) out.push_back(d);
    return out;
}

std::uint32_t World::sectionCount(std::uint32_t b) const {
    return sectionsOn_ ? static_cast<std::uint32_t>(sections_[b].size()) : 0;
}

World::SectionView World::sectionAt(std::uint32_t b, std::uint32_t i) const {
    const BuildingInfo& info = buildings_[b];
    const std::uint32_t floors = std::uint32_t(info.floors);
    const std::uint32_t rank = i / floors;
    SectionView v;
    v.cell = info.facade[rank];
    v.face = rank < info.facadeFace.size() ? info.facadeFace[rank] : kNoFace;
    v.bay = rank < info.facadeBay.size() ? info.facadeBay[rank] : 0;
    v.storey = std::int32_t(i % floors);
    v.points = sections_[b][i].points;
    v.state = sections_[b][i].state;
    v.u = sections_[b][i].u;
    return v;
}

std::int32_t World::roofState(std::uint32_t b, CellXY c) const {
    const std::uint32_t r = sectionsOn_ ? cellRank(buildings_[b], c) : kNoFace;
    return r == kNoFace ? 0 : roofs_[b][r].state;
}

std::int32_t World::roofPoints(std::uint32_t b, CellXY c) const {
    const std::uint32_t r = sectionsOn_ ? cellRank(buildings_[b], c) : kNoFace;
    return r == kNoFace ? 0 : roofs_[b][r].points;
}

std::int32_t World::floorPoints(std::uint32_t b, std::int32_t k) const {
    return sectionsOn_ && k >= 0 && std::size_t(k) < floorPts_[b].size() ? floorPts_[b][std::size_t(k)] : 0;
}

std::int32_t World::floorsStanding(std::uint32_t b) const {
    return sectionsOn_ ? standing_[b] : buildings_[b].floors;
}

std::uint32_t World::buildingRevision(std::uint32_t b) const {
    return sectionsOn_ ? bldRevision_[b] : 0;
}

// 11.3: its cell is in the fallen half, or its storey is not standing, or b is a ruin.
bool World::sectionFallen(std::uint32_t b, std::uint32_t i) const {
    if (!sectionsOn_) return false;
    const BuildingInfo& info = buildings_[b];
    if (bldState_[b] == static_cast<std::int32_t>(BuildingDamageState::Ruined)) return true;
    const std::uint32_t rank = i / std::uint32_t(info.floors);
    if (std::int32_t(i % std::uint32_t(info.floors)) >= standing_[b]) return true;
    return bldFallen_[b] != 0 && rank < info.facadeHalf.size() && info.facadeHalf[rank] == bldFallen_[b];
}

// 19.4 for a state below the ruin: floors_s = min(floors_cap_s, max(1, floors - floors_lost_s)), further
// capped by the storeys still standing (destruction-v2.md 6: a storey is never lost twice); capacity from
// floors_s.
void World::applyFloors(std::uint32_t b) {
    const BuildingInfo& info = buildings_[b];
    const BuildingStateRule& r = rules_->buildingDamage.state(std::size_t(bldState_[b]));
    std::int32_t floors = std::max(1, info.floors - r.floorsLost);
    if (r.floorsCap > 0) floors = std::min(floors, r.floorsCap);
    if (sectionsOn_) floors = std::min(floors, std::max(1, standing_[b]));
    bldFloors_[b] = floors;
    const GarrisonRules& g = rules_->garrison;
    const std::int64_t room = std::int64_t(info.cells.size()) * 4 * floors * r.capacityPct /
                              (std::int64_t(100) * std::max(1, g.m2PerSoldier));
    bldCapacity_[b] = static_cast<std::int32_t>(std::min<std::int64_t>(g.maxCapacity, room));
}

// buildings.md 19.5 step 4: men above the top floor drop to it (same cell), then every Entering or Garrisoned
// squad of b reslots now with its Q, in squad index order.
void World::dropAndReslot(std::uint32_t b) {
    const auto hold = static_cast<std::uint32_t>(ticksOf(rules_->garrison.reslotHoldS)); // as reslot
    for (std::uint32_t j = 0; j < slotBuilding_.size(); ++j)
        if (slotBuilding_[j] == b && slotFloor_[j] >= bldFloors_[b]) {
            slotFloor_[j] = bldFloors_[b] - 1;
            cooldown_[j] = std::max(cooldown_[j], hold);
        }
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        const Squad& q = squads_[si];
        if (q.garrisonBuilding == b &&
            (q.garrisonState == GarrisonState::Entering || q.garrisonState == GarrisonState::Garrisoned))
            reslot(si);
    }
}

// 4: one hit. P goes to D(b) (capped at SP) and the face, as v1, and to one storey; to one wall section or
// roof cell; and, with k(W) >= 1, half of it (rounded down) along the wall or the roof. A ruin takes nothing.
// Sections of the fallen half keep their points and take no more (4, "Fallen half").
void World::landBuildingHit(const BuildingHitSpec& h) {
    if (h.points <= 0 || bldState_[h.b] == static_cast<std::int32_t>(BuildingDamageState::Ruined)) return;
    addBuildingDamage(h.b, h.points, h.firer, h.weapon, h.face);
    if (!sectionsOn_) return;
    const BuildingInfo& info = buildings_[h.b];
    const std::int32_t maxP = rules_->destruction.maxPoints;
    const auto add = [&](std::int32_t& v, std::int32_t p) {
        v = static_cast<std::int32_t>(std::min<std::int64_t>(maxP, std::int64_t(v) + p));
    };
    const std::int32_t storey = std::clamp(h.storey, 0, info.floors - 1);
    // Destruction-v2.md 4: "the same P goes to D(b) ..., to a face, to that section or roof cell and to one
    // storey", and of the fallen half only "sections ... keep their points and take no more": the storey
    // still takes the hit's points when its section is in the fallen half (the section below is spared, the
    // storey is not; T-DV2-12 "sectionFallen" pins it). A ruin took nothing above.
    add(floorPts_[h.b][std::size_t(storey)], h.points);
    bldTouched_[h.b] = 1;
    const std::int32_t splashK =
        h.weapon < destrSplash_.size() ? std::min<std::int32_t>(destrSplash_[h.weapon], 3) : 0;
    const std::int32_t half = h.points / 2;
    CombatEvent ev;
    ev.type = CombatEventType::BuildingHit;
    ev.shooter = kNoSoldier;
    ev.target = kNoSoldier;
    ev.weapon = h.weapon;
    ev.building = h.b;
    ev.sectionKind = h.kind;
    ev.cell = h.cell;
    ev.storey = storey;
    ev.hitGroup = h.group;
    ev.points = h.points;
    if (h.kind == HitKind::Roof) {
        const std::uint32_t rank = cellRank(info, h.cell);
        if (rank == kNoFace) return;
        add(roofs_[h.b][rank].points, h.points);
        ev.at = h.atKnown ? h.at : centreOf(h.cell);
        events_.push_back(ev);
        if (splashK >= 1 && half > 0)
            for (std::int32_t dy = -splashK; dy <= splashK; ++dy)
                for (std::int32_t dx = -splashK; dx <= splashK; ++dx) {
                    if (dx == 0 && dy == 0) continue;
                    const std::uint32_t r = cellRank(info, {h.cell.x + dx, h.cell.y + dy});
                    if (r != kNoFace) add(roofs_[h.b][r].points, half);
                }
        return;
    }
    const std::uint32_t rank = facadeRank(info, h.cell);
    if (rank == kNoFace) return;
    const std::uint32_t face = rank < info.facadeFace.size() ? info.facadeFace[rank] : kNoFace;
    const std::uint32_t floors = std::uint32_t(info.floors);
    ev.face = face == kNoFace ? 0 : face;
    ev.bay = rank < info.facadeBay.size() ? info.facadeBay[rank] : 0;
    // The hit point on the bay, in decimetres from its start (4): the bay centre is 10. The distance along
    // the face's direction from the bay centre is (t(I) - t(c*)) / L_f.
    std::uint8_t u = 10;
    Vec2 n{0, 0};
    if (face != kNoFace && face < info.faceNormal.size()) {
        const BuildingFace& f = info.faces[face];
        const Vec2 d = f.b - f.a;
        const Scalar len = length(d);
        n = info.faceNormal[face];
        if (h.atKnown && len > 0) {
            const Vec2 off = h.at - centreOf(h.cell);
            const Scalar along = (off.x * d.x + off.y * d.y) / len;
            u = static_cast<std::uint8_t>(
                std::clamp<long>(std::lround(Scalar(10) * along + Scalar(10)), 0, 20));
        }
    }
    ev.at = h.atKnown ? h.at : centreOf(h.cell) + n * Scalar(1);
    events_.push_back(ev);
    const auto fallen = [&](std::uint32_t r) {
        return bldFallen_[h.b] != 0 && r < info.facadeHalf.size() && info.facadeHalf[r] == bldFallen_[h.b];
    };
    if (!fallen(rank)) {
        SectionState& s = sections_[h.b][rank * floors + std::uint32_t(storey)];
        add(s.points, h.points);
        s.hitU = u;
        s.hitGroup = h.group;
    }
    if (splashK >= 1 && half > 0 && face != kNoFace) {
        const std::vector<std::uint32_t>& bays = info.faceBays[face];
        const std::int32_t j = std::int32_t(info.facadeBay[rank]);
        for (std::int32_t d = -splashK; d <= splashK; ++d) {
            const std::int32_t jj = j + d;
            if (d == 0 || jj < 0 || jj >= std::int32_t(bays.size())) continue;
            const std::uint32_t r = bays[std::size_t(jj)];
            if (fallen(r)) continue;
            SectionState& s = sections_[h.b][r * floors + std::uint32_t(storey)];
            add(s.points, half);
            s.hitU = 10; // splash: the bay centre
            s.hitGroup = h.group;
        }
    }
}

// 4, "c* of a direct impact": cell(I) if it is a facade cell of b; else the target's slot cell if the target
// is garrisoned in b; else the facade cell of b nearest I (squared distance from its centre; ties y, then x).
// k*: the target's slot floor if he is garrisoned in b, else 0; capped at the top storey.
static bool directHitCell(const BuildingInfo& info, CellXY atCell, Vec2 at, bool targetIn, CellXY slotCell,
                          std::int32_t slotFloor, std::int32_t top, CellXY& cOut, std::int32_t& kOut) {
    if (info.facade.empty()) return false;
    if (facadeRank(info, atCell) != kNoFace) {
        cOut = atCell;
    } else if (targetIn) {
        cOut = slotCell;
    } else {
        double best = 0;
        bool first = true;
        for (const CellXY c : info.facade) { // sorted (y, x): the first of equals stays
            const double d = distSqToCell(c, at);
            if (first || d < best) {
                best = d;
                cOut = c;
                first = false;
            }
        }
    }
    kOut = std::clamp(targetIn ? slotFloor : 0, 0, std::max(top, 0));
    return true;
}

// 7.1 for the burst of `weapon` at `at` (an impact or a charge, in blast()): the building it is in, the
// storey k_hit of the burst and `base` (intact_burst_mult on an intact roof cell over every storey), as the
// states are at the start of the tick.
World::BlastBuilding World::blastBuilding(std::uint32_t weapon, const HeWeaponRule& w, Vec2 at,
                                          std::uint32_t target) const {
    BlastBuilding r;
    if (!sectionsOn_) return r;
    const std::optional<std::uint32_t> b = buildings_.at(cellOf(at));
    if (!b || bldState_[*b] == static_cast<std::int32_t>(BuildingDamageState::Ruined) || bldFloors_[*b] < 1)
        return r;
    const BuildingInfo& info = buildings_[*b];
    const std::int32_t top = bldFloors_[*b] - 1;
    r.on = true;
    r.b = *b;
    if (weapon == breachWeapon_) { // a charge: a wall hit on storey 0
        r.hitStorey = 0;
    } else if (w.delivery == HeDelivery::Indirect) { // a roof hit: bursts above the top storey
        r.hitStorey = top;
        const std::uint32_t rank = cellRank(info, cellOf(at));
        // building-fire.md 8 (#1036): every roof cell of a building whose fire reached stage 3 reads as not
        // intact (derived; the roof cells keep their states).
        if (rank != kNoFace && roofs_[*b][rank].state == 0 && bldFloors_[*b] == info.floors &&
            !(fireOn_ && fireStage(*b) >= 3))
            r.base = rules_->destructionV2.roofIntactBurstMult;
    } else { // a direct hit: the storey of the section it lands on
        CellXY c{};
        std::int32_t k = 0;
        const bool in = target != kNoSoldier && slotBuilding_[target] == *b;
        if (directHitCell(info, cellOf(at), at, in, in ? CellXY{slotX_[target], slotY_[target]} : CellXY{},
                          in ? slotFloor_[target] : 0, top, c, k))
            r.hitStorey = k;
    }
    return r;
}

// 7.1: s(k) = base x between_mult ^ |k - k_hit| for a man inside the building the current blast hit.
Scalar World::storeyFactor(std::uint32_t j) const {
    if (!blast_.on || slotBuilding_[j] != blast_.b) return 1;
    Scalar s = blast_.base;
    const std::int32_t gap = std::abs(slotFloor_[j] - blast_.hitStorey);
    for (std::int32_t k = 0; k < gap; ++k)
        s *= rules_->destructionV2.betweenMult;
    return s;
}

// 4, the three deliveries that reach a building through blast(): a charge (a wall hit on storey 0 at its aim
// cell A), an indirect impact (a roof hit on cell(I) at the top storey) and a direct impact (a wall hit on
// c*, k*). v1's face stays the nearest face for a roof hit and becomes face(c*) for the wall hits.
void World::landImpactOnBuilding(std::uint32_t firer, std::uint32_t weapon, const HeWeaponRule& w, Vec2 at,
                                 std::uint32_t target) {
    const CellXY atCell = cellOf(at);
    const std::optional<std::uint32_t> bo = buildingAt(atCell);
    if (!bo) return;
    const std::uint32_t b = *bo;
    const BuildingInfo& info = buildings_[b];
    BuildingHitSpec h;
    h.b = b;
    h.weapon = weapon;
    h.firer = firer;
    h.group = impactGroup(weapon);
    h.points = buildingPointsOf(weapon, slotWallOf(b, 0), h.group); // 5.3: the structure wall
    // building-fire.md 5 (#1036): an impact of group blast (not the breach charge, not a hand grenade) adds
    // M[W].building to F(b), before the wall's points_pct; nothing on a ruin (addFirePoints).
    if (fireOn_ && h.group == WallGroup::Blast && weapon != grenadeWeapon_)
        addFirePoints(b, buildingPointsOf(weapon));
    h.at = at;
    h.atKnown = true;
    if (!sectionsOn_ || bldFloors_[b] < 1) { // v1: D(b) and the face nearest I
        addBuildingDamage(b, h.points, firer, weapon, nearestFace(info, at));
        return;
    }
    const std::int32_t top = bldFloors_[b] - 1;
    if (weapon == breachWeapon_) {
        CellXY a = atCell;
        std::int32_t k = 0;
        if (facadeRank(info, a) == kNoFace && !directHitCell(info, atCell, at, false, {}, 0, top, a, k)) {
            addBuildingDamage(b, h.points, firer, weapon, nearestFace(info, at));
            return;
        }
        h.kind = HitKind::Wall;
        h.cell = a;
        h.storey = 0;
        h.face = faceOfFacadeCell(info, a);
        h.at = centreOf(a);
    } else if (w.delivery == HeDelivery::Indirect) {
        h.kind = HitKind::Roof;
        h.cell = atCell;
        h.storey = top;
        h.face = nearestFace(info, at);
    } else {
        CellXY c{};
        std::int32_t k = 0;
        const bool in = target != kNoSoldier && slotBuilding_[target] == b;
        if (!directHitCell(info, atCell, at, in, in ? CellXY{slotX_[target], slotY_[target]} : CellXY{},
                           in ? slotFloor_[target] : 0, top, c, k)) {
            addBuildingDamage(b, h.points, firer, weapon, nearestFace(info, at));
            return;
        }
        h.kind = HitKind::Wall;
        h.cell = c;
        h.storey = k;
        h.face = faceOfFacadeCell(info, c);
    }
    landBuildingHit(h);
}

// 4, a struck round on a garrisoned man: the section of his slot (c, floor); his face as built.
void World::landStruckRound(std::uint32_t target, std::uint32_t firer, std::uint32_t weapon) {
    landStruckAt(slotBuilding_[target], {slotX_[target], slotY_[target]}, slotFloor_[target], firer, weapon);
}

void World::landStruckAt(std::uint32_t b, CellXY slotCell, std::int32_t floor, std::uint32_t firer,
                         std::uint32_t weapon) {
    BuildingHitSpec h;
    h.b = b;
    h.weapon = weapon;
    h.firer = firer;
    h.group = struckGroup(weapon);
    h.points = buildingPointsOf(weapon, slotWallOf(b, floor), h.group);
    h.kind = HitKind::Wall;
    h.cell = slotCell;
    h.storey = floor;
    h.face = faceOfFacadeCell(buildings_[b], slotCell);
    landBuildingHit(h);
}

// Destruction step (12 step 6) for one building, after the building damage step of buildings.md 19.5: the
// section states (bays in section index order: breach rolls, events), the roof states, the storey rule (6).
// `stateRose`: the building's own state rose this tick (it counts for the revision). `reslotNeeded` is set
// when a storey fell: the caller runs the one drop-and-reslot.
void World::updateSections(std::uint32_t b, bool stateRose, bool& reslotNeeded) {
    const DestructionV2Rules& v = rules_->destructionV2;
    const BuildingInfo& info = buildings_[b];
    const bool ruined = bldState_[b] == static_cast<std::int32_t>(BuildingDamageState::Ruined);
    bool changed = stateRose;
    const std::uint32_t floors = std::uint32_t(info.floors);
    if (!ruined) {
        // 5: wall sections, in section index order.
        for (std::uint32_t i = 0; i < sections_[b].size(); ++i) {
            SectionState& s = sections_[b][i];
            const std::uint8_t now =
                s.points >= v.sectionBreachedPoints ? 2 : (s.points >= v.sectionHoledPoints ? 1 : 0);
            if (now > s.state) {
                s.state = now;
                s.u = s.hitU == 255 ? std::uint8_t(10) : s.hitU;
                changed = true;
                const std::uint32_t rank = i / floors;
                const std::int32_t k = std::int32_t(i % floors);
                const CellXY cell = info.facade[rank];
                CombatEvent ev;
                ev.type = CombatEventType::SectionDamaged;
                ev.shooter = kNoSoldier;
                ev.target = kNoSoldier;
                ev.weapon = kNoWeapon;
                ev.building = b;
                ev.cell = cell;
                ev.storey = k;
                ev.face = rank < info.facadeFace.size() && info.facadeFace[rank] != kNoFace
                              ? info.facadeFace[rank]
                              : 0;
                ev.bay = rank < info.facadeBay.size() ? info.facadeBay[rank] : 0;
                ev.sectionState = now;
                ev.u = s.u;
                ev.hitGroup = s.hitGroup;
                events_.push_back(ev);
                // 5.1: the wall he was behind has just blown in. The men of one section roll in soldier index
                // order; leaveSlot clears only that man's slot fields (as the collapse roll of buildings.md
                // 19.5 step 2 does in the same way), and every reslot comes after, in dropAndReslot, which
                // counts only the living.
                if (now == 2)
                    for (std::uint32_t j = 0; j < slotBuilding_.size(); ++j) {
                        if (slotBuilding_[j] != b || slotX_[j] != cell.x || slotY_[j] != cell.y ||
                            slotFloor_[j] != k)
                            continue;
                        if (rng_.unit() < v.breachKill) {
                            hp_[j] = 0;
                            target_[j] = kNoTarget;
                            hasCover_[j] = 0;
                            leaveSlot(j);
                            events_.push_back({CombatEventType::Kill, lastFirer_[b], j, lastWeapon_[b]});
                        } else if (v.breachSupp > 0 && suppressible(j)) {
                            supp_[j] = std::min(supp_[j] + Scalar(v.breachSupp), rules_->suppression.cap);
                            lastSuppressedTick_[j] = tick_;
                        }
                    }
            }
            s.hitU = 255;
        }
        // 5: roof cells, in cell order.
        for (std::uint32_t r = 0; r < roofs_[b].size(); ++r) {
            RoofCell& rc = roofs_[b][r];
            const std::uint8_t now =
                rc.points >= v.roofOpenPoints ? 2 : (rc.points >= v.roofHoledPoints ? 1 : 0);
            if (now > rc.state) {
                rc.state = now;
                changed = true;
                CombatEvent ev;
                ev.type = CombatEventType::RoofDamaged;
                ev.shooter = kNoSoldier;
                ev.target = kNoSoldier;
                ev.weapon = kNoWeapon;
                ev.building = b;
                ev.cell = info.cells[r];
                ev.sectionState = now;
                events_.push_back(ev);
            }
        }
        // 6: the top standing storey falls on its own points, one per building per tick.
        if (standing_[b] >= 2) {
            const std::int32_t k = standing_[b] - 1;
            const std::int64_t share =
                std::int64_t(info.cells.size()) * rules_->buildingDamage.pointsPerCellFloor;
            if (std::int64_t(floorPts_[b][std::size_t(k)]) * 100 >= std::int64_t(v.collapsePct) * share) {
                --standing_[b];
                changed = true;
                reslotNeeded = true;
                CombatEvent ev;
                ev.type = CombatEventType::FloorLost;
                ev.shooter = kNoSoldier;
                ev.target = kNoSoldier;
                ev.weapon = kNoWeapon;
                ev.building = b;
                ev.storey = k;
                events_.push_back(ev);
                for (std::uint32_t j = 0; j < slotBuilding_.size(); ++j) {
                    if (slotBuilding_[j] != b || slotFloor_[j] != k) continue;
                    if (rng_.unit() < v.collapseKill) {
                        hp_[j] = 0;
                        target_[j] = kNoTarget;
                        hasCover_[j] = 0;
                        leaveSlot(j);
                        events_.push_back({CombatEventType::Kill, lastFirer_[b], j, lastWeapon_[b]});
                    } else if (v.collapseSupp > 0 && suppressible(j)) {
                        supp_[j] = std::min(supp_[j] + Scalar(v.collapseSupp), rules_->suppression.cap);
                        lastSuppressedTick_[j] = tick_;
                    }
                }
                applyFloors(b);
            }
        }
    } else {
        for (SectionState& s : sections_[b])
            s.hitU = 255;
    }
    if (changed) ++bldRevision_[b];
    bldTouched_[b] = 0;
}

} // namespace simcore
