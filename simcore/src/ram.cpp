// Ram (#849, docs/design/destruction-v2.md 8): a tank noses into a house wall. The Ram order (its refusals
// and the move to the approach cell A), the arrival in the crush step that queues the hit, and the hit itself
// in step 5 of the next tick: the wall's blast points to the building, its face, the ground storey and the
// storey-0 sections of the rammed bay and its neighbours, a share to the sections above. The tank is not
// damaged and stays outside: building cells stay impassable.
//
// No random numbers here. The men on the sections that become breached roll in the destruction step
// (sections.cpp, 5.1), as for every other hit.
// Inert unless combat_rules.json has `destruction_v2` and the buildings can be damaged (sectionsOn_).

#include <algorithm>
#include <array>
#include <cstdint>
#include <optional>

#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/world.h"

namespace simcore {

namespace {

Vec2 centreOf(CellXY c) {
    return GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y));
}

// Squared distance from a cell's centre to p, in double: exact (each float is exact in a double), so a tie is
// a true tie.
double distSqToCell(CellXY c, Vec2 p) {
    const Vec2 centre = centreOf(c);
    const double dx = double(centre.x) - double(p.x), dy = double(centre.y) - double(p.y);
    return dx * dx + dy * dy;
}

} // namespace

// 8: an Approaching ram ends with no event. A Landing one is never recalled: the tank has already hit.
void World::cancelRam(Squad& s) {
    if (s.ramState != RamState::Approaching) return;
    s.ramState = RamState::None;
    s.ramBuilding = kNoBuilding;
    s.ramBay = s.ramApproach = {};
}

// 8, after the ownership check. An out-of-range pace is ignored silently (orders.md 7), as is a squad with no
// living member. Refusals (OrderDropped), in the order of 8: the target is not a cell of a building; the
// building is a ruin; the squad is not a single living vehicle of a class in ram.classes; the structure wall
// is thicker than max_wall_cm; the rammed bay has no approach cell. Then the move to A's centre.
void World::orderRam(const Command& cmd) {
    if (static_cast<std::size_t>(cmd.pace) >= kMovePaceCount) return;
    Squad& s = squads_[cmd.squad];
    if (!hasLivingMember(s)) return;
    if (!sectionsOn_ || rules_->destructionV2.ram.classes.empty()) return dropOrder(cmd);
    const DestructionV2Rules::Ram& ram = rules_->destructionV2.ram;
    const Vec2 t = cmd.target;
    if (!config_.grid || !onMap(t)) return dropOrder(cmd);
    const std::optional<std::uint32_t> bo = buildings_.at(cellOf(t));
    if (!bo) return dropOrder(cmd); // 1
    const std::uint32_t b = *bo;
    if (bldState_[b] >= static_cast<std::int32_t>(BuildingDamageState::Ruined)) return dropOrder(cmd); // 2
    if (s.members.size() != 1) return dropOrder(cmd);                                                  // 3
    const std::uint32_t m = s.members[0];
    if (hp_[m] <= 0 || !drives_[m] || aboard(m) ||
        std::find(ram.classes.begin(), ram.classes.end(), classOf(m)) == ram.classes.end())
        return dropOrder(cmd);
    if (const std::uint32_t w = slotWallOf(b, 0); // 4: without constructions.json every wall is accepted
        w != kNoWall && config_.data->constructions->walls[w].thicknessCm > ram.maxWallCm)
        return dropOrder(cmd);
    // 5: c_t = cell(target) if it is a facade cell of b, else the facade cell nearest target (ties y, then x:
    // the facade is sorted so, and a strict < keeps the first).
    const BuildingInfo& info = buildings_[b];
    if (info.facade.empty()) return dropOrder(cmd);
    CellXY bay = cellOf(t);
    if (facadeRank(info, bay) == kNoFace) {
        double best = 0;
        bool first = true;
        for (const CellXY c : info.facade) {
            const double d = distSqToCell(c, t);
            if (first || d < best) {
                best = d;
                bay = c;
                first = false;
            }
        }
    }
    // A: the neighbour of c_t in the axis direction nearest the outward normal of its face (ties: lower y,
    // then lower x, the order below), which must be a door cell of b.
    const std::uint32_t face = faceOfFacadeCell(info, bay);
    if (face == kNoFace || face >= info.faceNormal.size()) return dropOrder(cmd);
    const Vec2 n = info.faceNormal[face];
    const std::array<CellXY, 4> axes{CellXY{0, -1}, CellXY{-1, 0}, CellXY{1, 0}, CellXY{0, 1}};
    // The axis with the largest dot product with n; axes whose dot is within kAxisTieEps of it tie (a 45
    // degree normal's two components differ by float rounding), and the first of them in the order above
    // wins.
    constexpr Scalar kAxisTieEps = Scalar(1e-4);
    const auto dotOf = [&](CellXY a) { return Scalar(a.x) * n.x + Scalar(a.y) * n.y; };
    Scalar bestDot = dotOf(axes[0]);
    for (const CellXY a : axes)
        bestDot = std::max(bestDot, dotOf(a));
    CellXY out = axes[0];
    for (const CellXY a : axes)
        if (dotOf(a) >= bestDot - kAxisTieEps) {
            out = a;
            break;
        }
    const CellXY approach{bay.x + out.x, bay.y + out.y};
    if (std::find(info.doors.begin(), info.doors.end(), approach) == info.doors.end()) return dropOrder(cmd);
    // Accepted. The state is set before the move is ordered, because a MoveFailed can fire inside orderMove
    // (stopSquad then drops the ram).
    cancelApproach(s);
    cancelMount(s);
    endMission(s, true); // indirect-fire.md 3.1: as a Move
    s.ramState = RamState::Approaching;
    s.ramBuilding = b;
    s.ramBay = bay;
    s.ramApproach = approach;
    s.pace = cmd.pace;
    s.fallingBack = false;
    orderMove(cmd.squad, centreOf(approach), s.formation);
}

// 12 step 8, after the crush step, squads in index order: a living tank within ram.reach_m of A's centre
// queues its ram for step 5 of the next tick and halts. A tank that is dead, or whose move ended without
// reaching A (it stopped short: blocked, or it arrived within its own tolerance), loses the order.
void World::ramStep() {
    if (!sectionsOn_) return;
    const Scalar reachSq = rules_->destructionV2.ram.reachM * rules_->destructionV2.ram.reachM;
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        if (s.ramState != RamState::Approaching) continue;
        if (!hasLivingMember(s)) { // the tank is dead before it got there: nothing hit
            cancelRam(s);
            continue;
        }
        const std::uint32_t m = s.members[0];
        if (lengthSq(soldierPosition(m) - centreOf(s.ramApproach)) <= reachSq) {
            s.ramState = RamState::Landing; // before the halt: stopSquad drops only an Approaching ram
            stopSquad(si);
        } else if (!s.moving && s.pathTicket == 0) {
            cancelRam(s);
            dropSquadOrder(si, CommandType::Ram);
        }
    }
}

// 12 step 5, after the charges: every ram queued last tick, in squad index order. P = floor(points x pct /
// 100), pct the structure wall's `blast` column (100 without constructions.json), goes to D(b), the face of
// c_t and FP(b, 0), once; to the storey-0 sections of bays bay(c_t) +- half_bays on that face; and
// floor(P x upper_pct / 100) to the storey-1 sections above them if b has two storeys. Sections of the
// fallen half keep their points (4); the storey takes the hit all the same. The tank's death after it queued
// changes nothing: the hit lands. A building that is a ruin by now takes nothing and sees no event.
void World::landRams() {
    if (!sectionsOn_) return;
    const DestructionV2Rules::Ram& ram = rules_->destructionV2.ram;
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        if (s.ramState != RamState::Landing) continue;
        const std::uint32_t b = s.ramBuilding, vehicle = s.members[0];
        const CellXY bay = s.ramBay;
        s.ramState = RamState::None;
        s.ramBuilding = kNoBuilding;
        s.ramBay = s.ramApproach = {};
        if (bldState_[b] == static_cast<std::int32_t>(BuildingDamageState::Ruined)) continue;
        const BuildingInfo& info = buildings_[b];
        const std::uint32_t wall = slotWallOf(b, 0);
        const std::int32_t pct =
            wall == kNoWall
                ? 100
                : config_.data->constructions->walls[wall].pointsPct[std::size_t(WallGroup::Blast)];
        const std::int32_t P = static_cast<std::int32_t>(std::int64_t(ram.points) * pct / 100);
        const std::uint32_t rank = facadeRank(info, bay);
        const std::uint32_t face = faceOfFacadeCell(info, bay);
        CombatEvent rammed;
        rammed.type = CombatEventType::BuildingRammed;
        rammed.shooter = vehicle;
        rammed.target = kNoSoldier;
        rammed.weapon = kNoWeapon;
        rammed.building = b;
        rammed.cell = bay;
        events_.push_back(rammed);
        // The face index is used below: orderRam and the snapshot guarantee a facade cell, this guards the
        // rest.
        if (P <= 0 || rank == kNoFace || face == kNoFace || face >= info.faceBays.size() ||
            face >= info.faceNormal.size())
            continue;
        addBuildingDamage(b, P, vehicle, kNoWeapon, face);
        const std::int32_t maxP = rules_->destruction.maxPoints;
        const auto add = [&](std::int32_t& v, std::int32_t p) {
            v = static_cast<std::int32_t>(std::min<std::int64_t>(maxP, std::int64_t(v) + p));
        };
        add(floorPts_[b][0], P);
        bldTouched_[b] = 1;
        const std::uint32_t floors = std::uint32_t(info.floors);
        const std::int32_t upper = static_cast<std::int32_t>(std::int64_t(P) * ram.upperPct / 100);
        const std::vector<std::uint32_t>& bays = info.faceBays[face];
        const std::int32_t j = std::int32_t(info.facadeBay[rank]);
        for (std::int32_t d = -ram.halfBays; d <= ram.halfBays; ++d) {
            const std::int32_t jj = j + d;
            if (jj < 0 || jj >= std::int32_t(bays.size())) continue;
            const std::uint32_t r = bays[std::size_t(jj)];
            const bool fallen =
                bldFallen_[b] != 0 && r < info.facadeHalf.size() && info.facadeHalf[r] == bldFallen_[b];
            for (std::uint32_t k = 0; k < std::min<std::uint32_t>(floors, 2); ++k) {
                const std::int32_t p = k == 0 ? P : upper;
                if (p <= 0) continue;
                if (!fallen) {
                    SectionState& sec = sections_[b][r * floors + k];
                    add(sec.points, p);
                    sec.hitU = 10; // a ram: the bay centre
                    sec.hitGroup = WallGroup::Blast;
                }
                CombatEvent ev;
                ev.type = CombatEventType::BuildingHit;
                ev.shooter = kNoSoldier;
                ev.target = kNoSoldier;
                ev.weapon = kNoWeapon;
                ev.building = b;
                ev.sectionKind = HitKind::Wall;
                ev.cell = info.facade[r];
                ev.storey = std::int32_t(k);
                ev.face = face;
                ev.bay = std::uint32_t(jj);
                ev.hitGroup = WallGroup::Blast;
                ev.points = p;
                ev.at = centreOf(info.facade[r]) + info.faceNormal[face] * Scalar(1);
                events_.push_back(ev);
            }
        }
    }
}

} // namespace simcore
