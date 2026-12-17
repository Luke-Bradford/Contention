// The opponent commander AI (#207): docs/design/opponent-ai.md sections 2-6 and 8, plus S2 (#208): smoke
// grenades for pinned squads (6.2), vehicle dischargers, mortar HE and mortar smoke (7). Section numbers
// below refer to that document.

#include "simcore/commander.h"

#include <algorithm>
#include <cmath>
#include <optional>

#include "simcore/grid.h"
#include "simcore/hash.h"
#include "simcore/world.h"

namespace simcore {

namespace {

constexpr Tick kNever = UINT32_MAX;

// arcs.md 8 rule 5 (#1015): the pace of every Move to a Support team; normal only under a test's pin
// (T-AI-12).
MovePace supportPace(const AiLevel& level) {
    return level.supportCareful ? MovePace::Careful : MovePace::Normal;
}

Tick ticksOf(Scalar seconds) {
    return static_cast<Tick>(std::lround(seconds * Scalar(kTicksPerSecond)));
}

Scalar lerp(const std::array<Scalar, 2>& curve, Scalar a) {
    return curve[0] + (curve[1] - curve[0]) * a;
}

Scalar dot(Vec2 a, Vec2 b) {
    return a.x * b.x + a.y * b.y;
}

// Unit vector along v, or `fallback` for a zero vector.
Vec2 normalise(Vec2 v, Vec2 fallback) {
    const Scalar len = length(v);
    return len > 0 ? v * (Scalar(1) / len) : fallback;
}

bool isLineRole(UnitRole r) {
    return r == UnitRole::Rifle || r == UnitRole::Recon || r == UnitRole::Engineer;
}

// Section 7: a mortar squad's tube, read the way the World's FireMission validity rule reads it
// (indirect-fire.md 3.1): the leader's first weapon, its he.weapons row (Indirect delivery) and its range
// band.
struct Tube {
    std::uint32_t weapon = 0;
    const HeWeaponRule* he = nullptr;
    Vec2 pos{};
    Scalar minR = 0, maxR = 0;

    bool reaches(Vec2 p) const {
        const Scalar d = lengthSq(p - pos);
        return d >= minR * minR && d <= maxR * maxR;
    }
};

std::optional<Tube> tubeOf(const World& w, const Squad& sq) {
    const DataTables* data = w.data();
    if (sq.leader == kNoSoldier || !data) return std::nullopt;
    const std::uint32_t type = w.soldierUnitType(sq.leader);
    if (type >= data->units.size() || data->units[type].weapons.empty()) return std::nullopt;
    const std::uint32_t weapon = data->units[type].weapons.front();
    const HeWeaponRule* he = w.heRule(weapon);
    if (!he || he->delivery != HeDelivery::Indirect) return std::nullopt;
    return Tube{.weapon = weapon,
                .he = he,
                .pos = w.soldierPosition(sq.leader),
                .minR = he->minRangeM,
                .maxR = Scalar(data->weapons[weapon].rangeM)};
}

// delegation.md 4.2: a squad with a member inside a building (Entering, Garrisoned, Exiting; the World's own
// hasInside rule, which is private there).
bool hasInside(const Squad& s) {
    return s.garrisonState == GarrisonState::Entering || s.garrisonState == GarrisonState::Garrisoned ||
           s.garrisonState == GarrisonState::Exiting;
}

} // namespace

Commander::Commander(PlayerId player, const AiLevel& level, std::uint64_t seed)
    : player_(player), level_(level), rng_(seed ^ (0x9E3779B97F4A7C15ull * (std::uint64_t(player) + 1))) {
    thinkTicks_ = std::max<Tick>(1, ticksOf(level_.thinkS));
    thinkOffset_ = (player_ % 2) * (thinkTicks_ / 2);
    reactionTicks_ = std::max<Tick>(1, ticksOf(level_.reactionS));
    memoryTicks_ = ticksOf(level_.contactMemoryS);
    freshTicks_ = ticksOf(level_.freshS);
    regroupTicks_ = ticksOf(level_.regroupS);
    maxWaitTicks_ = ticksOf(level_.maxWaitS);
    restTicks_ = ticksOf(level_.restS);
    assaultRatio_ = lerp(level_.assaultRatioCurve, level_.aggression);
    threatCostM_ = lerp(level_.threatCostCurve, level_.aggression);
}

Commander::Commander(PlayerId player, const AiLevel& level, std::uint64_t seed, AiGroupSpec group)
    : Commander(
          player, level,
          seed ^ (0xD1B54A32D192ED03ull * (std::uint64_t(group.made) * 16 + std::uint64_t(group.number)))) {
    number_ = group.number;
    made_ = group.made;
    scope_ = std::move(group.squads);
    std::sort(scope_.begin(), scope_.end());
    scope_.erase(std::unique(scope_.begin(), scope_.end()), scope_.end());
    task_ = group.task;
    taskPoint_ = group.point;
    g0_ = group.g0;
}

bool Commander::inScope(std::uint32_t squad) const {
    return std::binary_search(scope_.begin(), scope_.end(), squad);
}

void Commander::release(std::uint32_t squad) {
    const auto it = std::lower_bound(scope_.begin(), scope_.end(), squad);
    if (it == scope_.end() || *it != squad) return;
    scope_.erase(it);
    if (squad < memo_.size()) memo_[squad] = Memo{};
    std::erase_if(outbox_, [&](const Command& c) { return c.squad == squad; });
    std::erase_if(intent_.squads, [&](const AiSquadIntent& i) { return i.squad == squad; });
}

void Commander::update(World& world) {
    outcome_ = {};
    if (done_ || dissolved_) return;
    if (world.matchOutcome().state != MatchState::Running) {
        done_ = true; // 4.1: once the match is over it never orders again
        return;
    }
    if (number_ != 0 && !outbox_.empty()) {
        // delegation.md 3.3: held commands go to the World on the tick they run, in decision order.
        std::vector<Command> later;
        for (const Command& c : outbox_) {
            if (c.tick <= world.tick())
                world.submit(c);
            else
                later.push_back(c);
        }
        outbox_ = std::move(later);
    }
    if (world.tick() % thinkTicks_ != thinkOffset_) return;
    think(world);
}

void Commander::think(World& world) {
    const World& w = world;
    now_ = w.tick();
    if (const GameplayGrid* g = w.grid()) {
        mapM_ = Scalar(g->width()) * kCellSizeM;
        mapH_ = Scalar(g->height()) * kCellSizeM;
    }
    readSquads(w);
    updateContacts(w);
    standing_ = AiStanding::Even; // a group commander's task is the player's order (5.6: not for delegation)
    if (number_ == 0) {
        standing_ = computeStanding(w);
        updatePoints(w);
        assignJobs(w);
        choosePlan(w);
    } else {
        // delegation.md 4: the task replaces section 5's jobs and target choice.
        if (!updateTask(w)) {
            outbox_.clear();
            intent_ = AiIntent{};
            return;
        }
        assignTaskJobs(w);
        if (task_ == AiTask::Take && !plan_.active) {
            // 4.1: Q is fixed; one plan, one draw (G as 5.3: the Attack squads' mean centroid).
            const std::vector<std::uint32_t> g = group();
            if (!g.empty()) {
                Vec2 sum{};
                for (const auto s : g)
                    sum = sum + view_[s].centroid;
                newPlan(w, taskPoint_, sum * (Scalar(1) / Scalar(g.size())));
            }
        }
    }
    // 5.5: a Vehicle waits for its infantry while the plan is in Stage and no group squad had arrived when
    // this think started. Read before updatePhase, which may set firstArrival (and go to Assault) later this
    // think: the vehicle's first Move goes out one think after the arrival.
    const bool vehiclesWait = plan_.active && plan_.phase == AiPhase::Stage && plan_.firstArrival == kNever;
    computeGoals(w, vehiclesWait);
    const bool assaultStarted = updatePhase(w, vehiclesWait);
    if (number_ == 0) rideStep(world); // transport.md 12 adds to section 5 (not to delegation's tasks)
    tactics(world, assaultStarted);

    // Read API (section 9).
    intent_.squads.clear();
    for (std::uint32_t s = 0; s < view_.size(); ++s) {
        if (!memo_[s].owned || !view_[s].alive) continue;
        const Memo& m = memo_[s];
        intent_.squads.push_back({.squad = s,
                                  .job = m.job,
                                  .point = m.point,
                                  .phase = m.job == AiJob::Attack ? plan_.phase : AiPhase::None,
                                  .hasGoal = view_[s].hasGoal,
                                  .goal = view_[s].goal,
                                  .resting = now_ < m.restUntil,
                                  .building = m.garrisonBuilding});
    }
    intent_.plan = {.active = plan_.active,
                    .target = plan_.target,
                    .phase = plan_.phase,
                    .stage = plan_.stage,
                    .dir = plan_.u,
                    .firstArrival = plan_.firstArrival};
    intent_.contacts = contacts_;
    intent_.standing = standing_;
}

// Section 1: classify a squad (line, team, mortar, fighting vehicle, idle), living count, spent, centroid.
AiSquadClass aiClassify(const World& w, std::uint32_t squad, Scalar spentFrac) {
    AiSquadClass v;
    const Squad& sq = w.squads()[squad];
    if (sq.members.empty()) return v;
    const DataTables* data = w.data();
    Vec2 sum{};
    for (const auto m : sq.members)
        if (w.soldierAlive(m)) {
            sum = sum + w.soldierPosition(m);
            ++v.living;
        }
    v.alive = v.living > 0;
    if (v.alive) v.centroid = sum * (Scalar(1) / Scalar(v.living));
    const std::uint32_t type = w.soldierUnitType(sq.members.front());
    const UnitDef* def = data && type < data->units.size() ? &data->units[type] : nullptr;
    std::uint32_t size = static_cast<std::uint32_t>(sq.members.size()); // generic: its spawn count
    if (!def) {
        v.kind = AiSquadKind::Line;
    } else {
        size = std::uint32_t(std::max(def->size, 1));
        for (const auto wi : def->weapons)
            v.rangeM = std::max(v.rangeM, Scalar(data->weapons[wi].rangeM));
        const bool indirect = !def->weapons.empty() && w.heRule(def->weapons.front()) &&
                              w.heRule(def->weapons.front())->delivery == HeDelivery::Indirect;
        const UnitClass c = def->unitClass;
        if (isLineRole(def->role))
            v.kind = AiSquadKind::Line;
        else if (def->role == UnitRole::MachineGun || def->role == UnitRole::AntiTank)
            v.kind = AiSquadKind::Team;
        else if (indirect)
            v.kind = AiSquadKind::Mortar;
        else if (c == UnitClass::Mbt || c == UnitClass::Ifv || c == UnitClass::Apc ||
                 (c == UnitClass::Truck && !def->weapons.empty()))
            v.kind = AiSquadKind::Vehicle;
        v.antiTank = def->role == UnitRole::AntiTank;
    }
    v.spent = (v.kind == AiSquadKind::Line || v.kind == AiSquadKind::Team) &&
              Scalar(v.living) <= spentFrac * Scalar(size);
    return v;
}

// Section 1 for each of P's squads (a group commander: only its scope).
void Commander::readSquads(const World& w) {
    const auto& squads = w.squads();
    if (memo_.size() < squads.size()) memo_.resize(squads.size());
    view_.assign(squads.size(), View{});
    for (std::uint32_t s = 0; s < squads.size(); ++s) {
        const Squad& sq = squads[s];
        if (sq.owner != player_ || sq.members.empty()) continue;
        if (number_ != 0 && !inScope(s)) continue;
        memo_[s].owned = true;
        const AiSquadClass c = aiClassify(w, s, level_.spentFrac);
        View& v = view_[s];
        v.kind = c.kind;
        v.alive = c.alive;
        v.spent = c.spent;
        v.antiTank = c.antiTank;
        v.living = c.living;
        v.centroid = c.centroid;
        v.rangeM = c.rangeM;
    }
}

// 3.2: one contact per enemy squad with a living member spotted by P, at the mean of those members.
void Commander::updateContacts(const World& w) {
    const auto& squads = w.squads();
    struct Seen {
        Vec2 sum{};
        std::uint32_t men = 0;
        bool vehicle = false;
    };
    std::vector<Seen> seen(squads.size());
    for (std::uint32_t j = 0; j < w.soldierCount(); ++j) {
        if (w.soldierOwner(j) == player_ || !w.soldierAlive(j) || !w.spottedBy(player_, j)) continue;
        Seen& e = seen[w.soldierSquad(j)];
        e.sum = e.sum + w.soldierPosition(j);
        ++e.men;
        e.vehicle = e.vehicle || w.soldierIsVehicle(j);
    }
    for (std::uint32_t s = 0; s < seen.size(); ++s) {
        if (seen[s].men == 0) continue;
        const AiContact c{.squad = s,
                          .pos = seen[s].sum * (Scalar(1) / Scalar(seen[s].men)),
                          .men = seen[s].men,
                          .vehicle = seen[s].vehicle,
                          .seen = now_};
        const auto it = std::lower_bound(contacts_.begin(), contacts_.end(), s,
                                         [](const AiContact& a, std::uint32_t q) { return a.squad < q; });
        if (it != contacts_.end() && it->squad == s)
            *it = c;
        else
            contacts_.insert(it, c);
    }
    std::erase_if(contacts_, [&](const AiContact& c) { return now_ - c.seen > memoryTicks_; });
}

Scalar Commander::known(Vec2 q, Scalar r, bool freshOnly) const {
    std::uint32_t men = 0;
    for (const auto& c : contacts_) {
        if (freshOnly && now_ - c.seen > freshTicks_) continue;
        if (lengthSq(c.pos - q) <= r * r) men += c.men;
    }
    return Scalar(men);
}

bool Commander::ownedByMe(const World& w, std::uint32_t p) const {
    const auto owner = w.pointOwnerPlayer(p);
    return owner && *owner == player_;
}

// 5.6: mine = points P owns, theirs = points another player owns; behind: mine < theirs; ahead: mine > theirs
// and theirs >= 1; stalemate (#361): neither, a point still neutral and now >= round(stalemate_after_s x 20)
// with stalemate_after_s > 0; anything else (no victory, level with none neutral, before the clock) even.
// Owners and match time are public (3.1); no commander state.
AiStanding Commander::computeStanding(const World& w) const {
    const VictoryConfig* vc = w.victory();
    if (!vc) return AiStanding::Even;
    std::uint32_t mine = 0, theirs = 0;
    bool neutral = false;
    for (std::uint32_t p = 0; p < vc->points.size(); ++p) {
        const auto owner = w.pointOwnerPlayer(p);
        if (!owner) {
            neutral = true;
            continue;
        }
        ++(*owner == player_ ? mine : theirs);
    }
    if (mine < theirs) return AiStanding::Behind;
    if (mine > theirs && theirs >= 1) return AiStanding::Ahead;
    if (neutral && level_.stalemateAfterS > 0 && now_ >= ticksOf(level_.stalemateAfterS))
        return AiStanding::Stalemate;
    return AiStanding::Even;
}

// 5.4: which home points are threatened this think.
void Commander::updatePoints(const World& w) {
    const VictoryConfig* vc = w.victory();
    if (!vc) return;
    const auto status = w.pointStatus();
    if (points_.size() < status.size()) points_.resize(status.size());
    const bool sideA = player_ != vc->sideB;
    for (std::uint32_t p = 0; p < status.size(); ++p) {
        PointMemo& pm = points_[p];
        const PointStatus& st = status[p];
        const bool home = vc->points[p].owner && *vc->points[p].owner == player_;
        bool threatened = false;
        if (home) {
            const bool contested = st.presentA > 0 && st.presentB > 0; // the one boolean the HUD shows
            const bool mine = ownedByMe(w, p);
            const bool slipping =
                mine && pm.seen && (sideA ? st.meter < pm.lastMeter : st.meter > pm.lastMeter);
            threatened =
                contested || !mine || slipping || known(vc->points[p].centre, level_.threatRadiusM, true) > 0;
        }
        pm.threatened = threatened;
        if (threatened)
            pm.clearSince = kNever;
        else if (pm.clearSince == kNever)
            pm.clearSince = now_;
        pm.seen = true;
        pm.lastMeter = st.meter;
    }
}

std::vector<std::uint32_t> Commander::group() const {
    std::vector<std::uint32_t> g;
    for (std::uint32_t s = 0; s < view_.size(); ++s)
        if (view_[s].alive && memo_[s].job == AiJob::Attack) g.push_back(s);
    return g;
}

// 5.1: jobs are sticky; new jobs only fill gaps.
void Commander::assignJobs(const World& w) {
    const VictoryConfig* vc = w.victory();
    const std::uint32_t nPoints = vc ? std::uint32_t(vc->points.size()) : 0;
    const auto homeOf = [&](std::uint32_t p) {
        return vc->points[p].owner && *vc->points[p].owner == player_;
    };
    // 5.6: behind, ahead or at stalemate, a point with no fresh contact near it needs no holder; ahead or at
    // stalemate, rested spent line squads of press_spent_min_men or more press.
    const bool secondWave = standing_ != AiStanding::Even;
    const auto quiet = [&](std::uint32_t p) {
        return known(vc->points[p].centre, level_.threatRadiusM, true) == 0;
    };
    // Rule 1: the dead, the spent and jobs whose point no longer qualifies (first that applies).
    for (std::uint32_t s = 0; s < view_.size(); ++s) {
        if (!memo_[s].owned) continue;
        Memo& m = memo_[s];
        const View& v = view_[s];
        if (!v.alive) {
            m.job = AiJob::None;
            m.point = kNoPoint;
        } else if (v.spent) {
            const bool pressing = standing_ == AiStanding::Ahead || standing_ == AiStanding::Stalemate;
            const bool press = pressing && v.kind == Kind::Line && level_.pressSpentMinMen > 0 &&
                               v.living >= std::uint32_t(level_.pressSpentMinMen) && now_ >= m.restUntil;
            m.job = press ? AiJob::Attack : AiJob::Spent;
            if (press) m.point = kNoPoint;
        } else if (m.job == AiJob::Hold && !ownedByMe(w, m.point)) {
            m.job = AiJob::Attack; // the point was lost: back to the group
            m.point = kNoPoint;
        } else if (m.job == AiJob::Hold && secondWave && quiet(m.point)) {
            m.job = AiJob::Attack; // 5.6 rule 1: an unthreatened holder joins the group
            m.point = kNoPoint;
        }
    }
    const auto takeNearest = [&](Vec2 c, auto&& eligible) {
        std::uint32_t best = UINT32_MAX;
        Scalar bestSq = 0;
        for (std::uint32_t s = 0; s < view_.size(); ++s) {
            if (!memo_[s].owned || !view_[s].alive || !eligible(s)) continue;
            const Scalar d = lengthSq(view_[s].centroid - c);
            if (best == UINT32_MAX || d < bestSq) {
                best = s;
                bestSq = d;
            }
        }
        return best;
    };
    const auto count = [&](AiJob job, std::uint32_t p) {
        std::int32_t n = 0;
        for (std::uint32_t s = 0; s < view_.size(); ++s)
            n += memo_[s].owned && view_[s].alive && memo_[s].job == job && memo_[s].point == p;
        return n;
    };
    // Rule 2: guards for each home point.
    for (std::uint32_t p = 0; p < nPoints; ++p) {
        if (!homeOf(p)) continue;
        while (count(AiJob::Guard, p) < level_.homeGuardSquads) {
            const std::uint32_t s = takeNearest(vc->points[p].centre, [&](std::uint32_t q) {
                return view_[q].kind == Kind::Line && !view_[q].spent &&
                       (memo_[q].job == AiJob::Attack || memo_[q].job == AiJob::None);
            });
            if (s == UINT32_MAX) break;
            memo_[s].job = AiJob::Guard;
            memo_[s].point = p;
        }
    }
    // Rule 3: holders for each owned non-home point: Attack squads inside its circle first, then any.
    for (std::uint32_t p = 0; p < nPoints; ++p) {
        if (homeOf(p) || !ownedByMe(w, p)) continue;
        if (secondWave && quiet(p)) continue; // 5.6 rule 3: no holder for a quiet point
        const VictoryPointConfig& pc = vc->points[p];
        while (count(AiJob::Hold, p) < level_.holdersPerPoint) {
            std::uint32_t s = takeNearest(pc.centre, [&](std::uint32_t q) {
                return memo_[q].job == AiJob::Attack &&
                       lengthSq(view_[q].centroid - pc.centre) <= pc.radius * pc.radius;
            });
            if (s == UINT32_MAX)
                s = takeNearest(pc.centre, [&](std::uint32_t q) { return memo_[q].job == AiJob::Attack; });
            if (s == UINT32_MAX) break;
            memo_[s].job = AiJob::Hold;
            memo_[s].point = p;
        }
    }
    // Rule 4 (5.4): reinforce threatened home points; release reinforcements regroup_s after the threat.
    for (std::uint32_t p = 0; p < nPoints; ++p) {
        if (!homeOf(p)) continue;
        const PointMemo& pm = points_[p];
        if (pm.threatened) {
            while (count(AiJob::Reinforce, p) < level_.reinforceSquads) {
                const std::uint32_t s = takeNearest(
                    vc->points[p].centre, [&](std::uint32_t q) { return memo_[q].job == AiJob::Attack; });
                if (s == UINT32_MAX) break;
                memo_[s].job = AiJob::Reinforce;
                memo_[s].point = p;
            }
        } else if (pm.clearSince != kNever && now_ - pm.clearSince >= regroupTicks_) {
            for (std::uint32_t s = 0; s < view_.size(); ++s)
                if (memo_[s].owned && memo_[s].job == AiJob::Reinforce && memo_[s].point == p) {
                    memo_[s].job = AiJob::Attack;
                    memo_[s].point = kNoPoint;
                }
        }
    }
    // Rule 5: everyone else.
    for (std::uint32_t s = 0; s < view_.size(); ++s) {
        if (!memo_[s].owned || !view_[s].alive || memo_[s].job != AiJob::None) continue;
        switch (view_[s].kind) {
        case Kind::Line:
            memo_[s].job = AiJob::Attack;
            break;
        case Kind::Team:
            memo_[s].job = AiJob::Support;
            break;
        case Kind::Vehicle:
            memo_[s].job = AiJob::Vehicle;
            break;
        case Kind::Mortar:
            memo_[s].job = AiJob::Mortar;
            break;
        case Kind::Idle:
            memo_[s].job = AiJob::Idle;
            break;
        }
    }
    // Spent squads: the point owned by P nearest the centroid (ties file order), or none (5.1).
    for (std::uint32_t s = 0; s < view_.size(); ++s)
        if (memo_[s].owned && memo_[s].job == AiJob::Spent)
            memo_[s].point = nearestOwned(w, view_[s].centroid);
}

std::uint32_t Commander::nearestOwned(const World& w, Vec2 from) const {
    const VictoryConfig* vc = w.victory();
    std::uint32_t best = kNoPoint;
    Scalar bestSq = 0;
    for (std::uint32_t p = 0; vc && p < vc->points.size(); ++p) {
        if (!ownedByMe(w, p)) continue;
        const Scalar d = lengthSq(vc->points[p].centre - from);
        if (best == kNoPoint || d < bestSq) {
            best = p;
            bestSq = d;
        }
    }
    return best;
}

// delegation.md 4.1: at the start of a group commander's think, a Take whose point P now owns is done (it
// becomes Hold(Q) with u_h = the plan's u'); one with no living line squad that is not spent has failed (it
// becomes Hold(R), R the point owned by P nearest the group's mean centroid, or the group dissolves).
bool Commander::updateTask(const World& w) {
    if (task_ == AiTask::Take) {
        if (ownedByMe(w, taskPoint_)) {
            outcome_ = {.kind = AiTaskOutcome::Kind::Done, .point = taskPoint_};
            holdDir_ = plan_.active ? plan_.u : holdDirection(w, taskPoint_);
            hasHoldDir_ = true;
            task_ = AiTask::Hold;
            plan_ = Plan{};
        } else {
            bool line = false;
            Vec2 sum{};
            std::uint32_t n = 0;
            for (std::uint32_t s = 0; s < view_.size(); ++s) {
                if (!memo_[s].owned || !view_[s].alive) continue;
                line = line || (view_[s].kind == Kind::Line && !view_[s].spent);
                sum = sum + view_[s].centroid;
                ++n;
            }
            if (!line) {
                const std::uint32_t r = n ? nearestOwned(w, sum * (Scalar(1) / Scalar(n))) : kNoPoint;
                outcome_ = {.kind = AiTaskOutcome::Kind::Failed, .point = taskPoint_, .fallback = r};
                plan_ = Plan{};
                if (r == kNoPoint) {
                    dissolved_ = true;
                    return false;
                }
                task_ = AiTask::Hold;
                taskPoint_ = r;
                holdDir_ = holdDirection(w, r);
                hasHoldDir_ = true;
            }
        }
    }
    if (task_ == AiTask::Hold && !hasHoldDir_) {
        // A Hold from the hand-over: u_h is fixed at the group's first think, once it has read the side's
        // contacts (rule 2 needs them).
        holdDir_ = holdDirection(w, taskPoint_);
        hasHoldDir_ = true;
    }
    return true;
}

// delegation.md 4.2: u_h toward the nearest point (to C) whose owner is not P, else the remembered contact
// nearest C, else the way the group came (C - G0), else (0, 1).
Vec2 Commander::holdDirection(const World& w, std::uint32_t point) const {
    const VictoryConfig* vc = w.victory();
    const Vec2 C = vc->points[point].centre;
    std::uint32_t best = kNoPoint;
    Scalar bestSq = 0;
    for (std::uint32_t p = 0; p < vc->points.size(); ++p) {
        if (p == point || ownedByMe(w, p)) continue;
        const Scalar d = lengthSq(vc->points[p].centre - C);
        if (best == kNoPoint || d < bestSq) {
            best = p;
            bestSq = d;
        }
    }
    if (best != kNoPoint) return normalise(vc->points[best].centre - C, Vec2{0, 1});
    const AiContact* nearest = nullptr;
    for (const auto& c : contacts_) { // squad order: a later contact wins only when strictly nearer
        const Scalar d = lengthSq(c.pos - C);
        if (!nearest || d < bestSq) {
            nearest = &c;
            bestSq = d;
        }
    }
    if (nearest) return normalise(nearest->pos - C, Vec2{0, 1});
    return normalise(C - g0_, Vec2{0, 1});
}

// delegation.md 4.1 and 4.2: jobs from the task, recomputed each think from the squad's class.
void Commander::assignTaskJobs(const World& w) {
    for (std::uint32_t s = 0; s < view_.size(); ++s) {
        if (!memo_[s].owned) continue;
        Memo& m = memo_[s];
        const View& v = view_[s];
        m.point = kNoPoint;
        if (!v.alive) {
            m.job = AiJob::None;
            continue;
        }
        if (v.spent) {
            m.job = AiJob::Spent;
            m.point = nearestOwned(w, v.centroid);
            continue;
        }
        switch (v.kind) {
        case Kind::Line:
            m.job = task_ == AiTask::Take ? AiJob::Attack : AiJob::Hold;
            if (task_ == AiTask::Hold) m.point = taskPoint_;
            break;
        case Kind::Team:
            m.job = AiJob::Support;
            break;
        case Kind::Vehicle:
            m.job = AiJob::Vehicle;
            break;
        case Kind::Mortar:
            m.job = AiJob::Mortar;
            break;
        case Kind::Idle:
            m.job = AiJob::Idle;
            break;
        }
    }
}

// delegation.md 4.2's table: holders to slots sorted along v_h, spent squads to the nearest owned point,
// teams to C, vehicles vehicle_standoff_m behind C; a squad with a member inside a building stays there.
void Commander::holdGoals(const World& w) {
    const Vec2 C = w.victory()->points[taskPoint_].centre;
    const Vec2 vh{-holdDir_.y, holdDir_.x};
    const auto inside = [&](std::uint32_t s) { return hasInside(w.squads()[s]); };
    std::vector<std::uint32_t> holders; // index order, then sorted by dot(centroid - C, v_h)
    for (std::uint32_t s = 0; s < view_.size(); ++s)
        if (memo_[s].owned && view_[s].alive && memo_[s].job == AiJob::Hold && !inside(s))
            holders.push_back(s);
    std::stable_sort(holders.begin(), holders.end(), [&](std::uint32_t a, std::uint32_t b) {
        return dot(view_[a].centroid - C, vh) < dot(view_[b].centroid - C, vh);
    });
    const Scalar mid = (Scalar(holders.size()) - Scalar(1)) * Scalar(0.5);
    for (std::uint32_t s = 0; s < view_.size(); ++s) {
        View& v = view_[s];
        const Memo& m = memo_[s];
        if (!m.owned || !v.alive) continue;
        v.hasGoal = false;
        v.pace = MovePace::Normal;
        if (inside(s)) continue;
        switch (m.job) {
        case AiJob::Hold: {
            const auto k = Scalar(std::find(holders.begin(), holders.end(), s) - holders.begin());
            v.hasGoal = true;
            v.goal = clampToMap(C + vh * ((k - mid) * level_.slotSpacingM));
            break;
        }
        case AiJob::Spent:
            if (m.point != kNoPoint) {
                v.hasGoal = true;
                v.goal = w.victory()->points[m.point].centre;
            }
            break;
        case AiJob::Support:
            v.hasGoal = true;
            v.goal = C;
            v.pace = supportPace(level_); // arcs.md 8.5, as in computeGoals
            break;
        case AiJob::Vehicle:
            v.hasGoal = true;
            v.goal = clampToMap(C - holdDir_ * level_.vehicleStandoffM);
            break;
        default:
            break;
        }
    }
}

// 5.2 target choice with hysteresis; 5.3 a new target draws the flank and places the stage point.
void Commander::choosePlan(const World& w) {
    const VictoryConfig* vc = w.victory();
    const std::vector<std::uint32_t> g = group();
    if (g.empty() || !vc) {
        plan_ = Plan{};
        return;
    }
    Vec2 sum{};
    for (const auto s : g)
        sum = sum + view_[s].centroid;
    const Vec2 G = sum * (Scalar(1) / Scalar(g.size()));
    // 5.6 rule 2: behind, ahead or at stalemate, a smaller group may go for an enemy-owned point.
    const std::int32_t minEnemy =
        standing_ != AiStanding::Even ? level_.secondWaveMinSquads : level_.minSquadsEnemyPoint;
    const auto candidate = [&](std::uint32_t p) {
        const auto owner = w.pointOwnerPlayer(p);
        if (owner && *owner == player_) return false;
        if (owner && std::int32_t(g.size()) < minEnemy) return false; // enemy-owned
        return true;
    };
    const auto cost = [&](std::uint32_t p) {
        const VictoryPointConfig& pc = vc->points[p];
        Scalar c = length(G - pc.centre) + threatCostM_ * known(pc.centre, level_.threatRadiusM, false);
        if (pc.owner && *pc.owner == player_) c -= level_.retakeBonusM;
        return c;
    };
    std::uint32_t best = kNoPoint;
    Scalar bestCost = 0;
    for (std::uint32_t p = 0; p < vc->points.size(); ++p) {
        if (!candidate(p)) continue;
        const Scalar c = cost(p);
        if (best == kNoPoint || c < bestCost) {
            best = p;
            bestCost = c;
        }
    }
    if (best == kNoPoint) {
        plan_ = Plan{};
        return;
    }
    if (plan_.active && candidate(plan_.target) && !(bestCost < cost(plan_.target) - level_.switchMarginM))
        return; // hysteresis: keep the current target
    if (plan_.active && plan_.target == best) return;
    newPlan(w, best, G);
}

void Commander::newPlan(const World& w, std::uint32_t best, Vec2 G) {
    const Vec2 Q = w.victory()->points[best].centre;
    const Vec2 u = normalise(Q - G, Vec2{0, 1});
    const Vec2 v{-u.y, u.x};
    const Scalar x = rng_.unit(); // the only draw (2): flank left, straight or right
    const Scalar f = x < Scalar(1) / Scalar(3)   ? -level_.flank
                     : x < Scalar(2) / Scalar(3) ? Scalar(0)
                                                 : level_.flank;
    const Vec2 u2 = normalise(u + v * f, u);
    plan_ = Plan{.active = true,
                 .target = best,
                 .phase = AiPhase::Stage,
                 .stage = clampToMap(Q - u2 * level_.stageM),
                 .u = u2,
                 .v = Vec2{-u2.y, u2.x},
                 .firstArrival = kNever};
}

Vec2 Commander::clampToMap(Vec2 p) const {
    if (mapM_ <= 0) return p;
    const Scalar half = kCellSizeM * Scalar(0.5);
    return {std::clamp(p.x, half, mapM_ - half), std::clamp(p.y, half, mapH_ - half)};
}

// Goals and paces per squad (5.1, 5.3-5.5).
void Commander::computeGoals(const World& w, bool vehiclesWait) {
    if (task_ == AiTask::Hold) {
        holdGoals(w);
        return;
    }
    const VictoryConfig* vc = w.victory();
    const std::vector<std::uint32_t> g = group();
    Vec2 G{};
    for (const auto s : g)
        G = G + view_[s].centroid;
    if (!g.empty()) G = G * (Scalar(1) / Scalar(g.size()));
    const Scalar mid = (Scalar(g.size()) - Scalar(1)) * Scalar(0.5);
    for (std::uint32_t s = 0; s < view_.size(); ++s) {
        View& v = view_[s];
        const Memo& m = memo_[s];
        if (!m.owned || !v.alive) continue;
        v.hasGoal = false;
        v.pace = MovePace::Normal;
        switch (m.job) {
        case AiJob::Guard:
        case AiJob::Hold:
        case AiJob::Spent:
            if (m.point != kNoPoint) {
                v.hasGoal = true;
                v.goal = vc->points[m.point].centre;
            }
            break;
        case AiJob::Reinforce: {
            const Vec2 h = vc->points[m.point].centre;
            v.hasGoal = true;
            v.goal = h;
            if (lengthSq(v.centroid - h) > level_.threatRadiusM * level_.threatRadiusM)
                v.pace = MovePace::Fast;
            break;
        }
        case AiJob::Attack: {
            if (!plan_.active) break;
            const auto k = Scalar(std::find(g.begin(), g.end(), s) - g.begin());
            v.hasGoal = true;
            if (plan_.phase == AiPhase::Stage) {
                v.goal = clampToMap(plan_.stage + plan_.v * ((k - mid) * level_.frontageM));
                if (known(v.goal, level_.carefulWithinM, true) > 0) v.pace = MovePace::Careful;
            } else {
                v.goal =
                    clampToMap(vc->points[plan_.target].centre + plan_.v * ((k - mid) * level_.slotSpacingM));
            }
            break;
        }
        case AiJob::Support:
        case AiJob::Vehicle: {
            if (m.job == AiJob::Vehicle && vehiclesWait) break; // 5.5: no goal, R5 sends nothing
            if (plan_.active) {
                v.hasGoal = true;
                v.goal = plan_.stage;
            } else if (const std::uint32_t p = nearestOwned(w, g.empty() ? v.centroid : G); p != kNoPoint) {
                v.hasGoal = true;
                v.goal = vc->points[p].centre;
            }
            // arcs.md 8.5: a Support team moves careful, so it halts on contact by sight, counts as arrived,
            // faces, sets up and fires (its directed weapon does not fire on the move, arcs.md 5.2).
            if (m.job == AiJob::Support) v.pace = supportPace(level_);
            if (m.job != AiJob::Vehicle || !v.hasGoal) break;
            v.goal = standOff(w, v.goal);
            break;
        }
        default:
            break;
        }
    }
}

// Stand-off (5.5): keep vehicle_standoff_m from the first point not owned by P that the goal is near.
Vec2 Commander::standOff(const World& w, Vec2 goal) const {
    const VictoryConfig* vc = w.victory();
    for (std::uint32_t p = 0; vc && p < vc->points.size(); ++p) {
        if (ownedByMe(w, p)) continue;
        const Vec2 c = vc->points[p].centre;
        const Scalar r = level_.vehicleStandoffM;
        if (!(lengthSq(goal - c) < r * r)) continue;
        const Vec2 back = plan_.active ? plan_.u * Scalar(-1) : Vec2{0, -1};
        return clampToMap(c + normalise(goal - c, back) * r);
    }
    return goal;
}

// Arrived (section 1): halted, no path pending, and our last command to it has run. A squad with a mount
// state (transport.md 12) is never arrived.
bool Commander::arrived(const World& w, std::uint32_t s) const {
    const Squad& sq = w.squads()[s];
    return sq.mountState == MountState::None && !sq.moving && !w.squadPathPending(s) &&
           memo_[s].lastCmdTick != kNever && memo_[s].lastCmdTick < now_;
}

std::uint32_t Commander::carrierOf(std::uint32_t s) const {
    for (std::uint32_t c = 0; c < memo_.size(); ++c)
        if (memo_[c].owned && memo_[c].rider == s) return c;
    return kNoSquad;
}

// R2's measure (6.1): mean suppression over the living suppressible members.
Scalar Commander::meanSuppression(const World& w, std::uint32_t s) const {
    const DataTables* data = w.data();
    if (!data || !data->combat) return 0;
    Scalar sum = 0;
    std::uint32_t n = 0;
    for (const auto i : w.squads()[s].members) {
        if (!w.soldierAlive(i)) continue;
        const std::uint32_t type = w.soldierUnitType(i);
        const UnitClass c = type < data->units.size() ? data->units[type].unitClass : UnitClass::Infantry;
        if (!data->combat->classSight(c).suppressible) continue;
        sum += w.soldierSuppression(i);
        ++n;
    }
    return n ? sum / Scalar(n) : Scalar(0);
}

// transport.md 12, the ride step: carriers in squad index order; for each, 1. release, 2. pair, 3. ride.
void Commander::rideStep(World& world) {
    const World& w = world;
    const Tick waitTicks = ticksOf(level_.rideWaitS);
    const CombatRules* rules = w.data() && w.data()->combat ? &*w.data()->combat : nullptr;
    if (!rules) return; // no combat rules: no carrier has seats (World::carrierSeats), nothing to do
    const Scalar pinned = rules->suppression.pinned.enter;
    for (std::uint32_t c = 0; c < view_.size(); ++c) {
        Memo& cm = memo_[c];
        if (!cm.owned) continue;
        View& cv = view_[c];
        // 1. Release.
        if (cm.rider != kNoSquad &&
            cm.rider >= view_.size()) { // a loaded rider index past this World's squads
            cm.rider = kNoSquad;
            cm.rideDone = true;
        }
        if (cm.rider != kNoSquad) {
            const std::uint32_t r = cm.rider;
            const MountState ms = w.squadMount(r).state;
            const bool over = !cv.alive || !view_[r].alive || view_[r].spent ||
                              memo_[r].job != AiJob::Attack ||
                              (ms == MountState::None && now_ > cm.pairedAt + reactionTicks_) ||
                              (ms == MountState::Approaching && now_ - cm.pairedAt >= waitTicks);
            if (over) {
                cm.rider = kNoSquad;
                cm.rideDone = true;
                if (view_[r].alive && (ms == MountState::Boarding || ms == MountState::Aboard)) {
                    submit(world, {.type = CommandType::Dismount}, r); // stored Stop
                    memo_[r].hasLastMove = false; // 4.3: R5's Move goes out once it is out
                } else if (view_[r].alive && ms == MountState::Approaching) {
                    // #455: an Approaching rider is stopped (its Mount cancelled) and forgets its last goal.
                    submit(world, {.type = CommandType::Stop}, r);
                    memo_[r].hasLastMove = false;
                }
            }
        }
        // 2. Pair.
        if (cm.rider == kNoSquad && !cm.rideDone && cm.job == AiJob::Vehicle && cv.alive &&
            level_.rideMaxM > 0 && plan_.active && plan_.phase == AiPhase::Stage) {
            const Squad& csq = w.squads()[c];
            const std::uint32_t seats = w.carrierSeats(c);
            if (seats > 0 && csq.leader != kNoSoldier && !w.soldierImmobilised(csq.leader) &&
                w.carrierPassengers(c) == 0) {
                std::uint32_t best = kNoSquad;
                Scalar bestSq = 0;
                for (std::uint32_t s = 0; s < view_.size(); ++s) {
                    const View& v = view_[s];
                    const Squad& sq = w.squads()[s];
                    if (!memo_[s].owned || !v.alive || v.kind != Kind::Line ||
                        memo_[s].job != AiJob::Attack || v.spent || sq.broken ||
                        sq.mountState != MountState::None || !v.hasGoal || v.living > seats ||
                        !w.squadIsRider(s) || carrierOf(s) != kNoSquad)
                        continue;
                    const Scalar d = lengthSq(v.centroid - cv.centroid);
                    if (d > level_.rideMaxM * level_.rideMaxM ||
                        lengthSq(v.goal - v.centroid) < level_.rideMinM * level_.rideMinM ||
                        !(meanSuppression(w, s) < pinned))
                        continue;
                    if (best == kNoSquad || d < bestSq) {
                        best = s;
                        bestSq = d;
                    }
                }
                if (best != kNoSquad) {
                    cm.rider = best;
                    cm.pairedAt = now_;
                    submit(world, {.type = CommandType::Mount, .pace = MovePace::Fast, .targetSquad = c},
                           best);
                    memo_[best].hasLastMove = false; // 4.3: the Mount, not our Move, now places it
                    // #455: a carrier driving faster than the ramp allows is stopped to wait for its rider.
                    if (w.soldierSpeed(csq.leader) > rules->transport.rampMaxSpeedMps) {
                        submit(world, {.type = CommandType::Stop}, c);
                        cm.hasLastMove = false; // 4.3: our Move no longer places it
                    }
                }
            }
        }
        // 3. Ride. The carrier's goal comes from here only (5.5's goal and wait do not apply).
        if (cm.rider == kNoSquad) continue;
        const std::uint32_t r = cm.rider;
        cv.hasGoal = false; // waiting for the rider to board, or letting it out
        cv.pace = MovePace::Normal;
        if (w.squadMount(r).state != MountState::Aboard) continue;
        const Squad& csq = w.squads()[c];
        const bool staging = plan_.active && plan_.phase == AiPhase::Stage && view_[r].hasGoal;
        const Vec2 goal = staging ? standOff(w, view_[r].goal) : Vec2{};
        const bool there = staging && arrived(w, c) && cm.hasLastMove &&
                           lengthSq(cm.lastGoal - goal) <= level_.reissueM * level_.reissueM;
        const bool stuck = csq.leader != kNoSoldier && w.soldierImmobilised(csq.leader);
        if (!staging || there || stuck || known(cv.centroid, level_.carefulWithinM, true) > 0) {
            submit(world, {.type = CommandType::Dismount}, c);
            continue;
        }
        cv.hasGoal = true;
        cv.goal = goal;
    }
}

// 5.3: Stage -> Assault. True when the plan went to Assault this think.
bool Commander::updatePhase(const World& w, bool vehiclesWait) {
    if (!plan_.active || plan_.phase != AiPhase::Stage) return false;
    const std::vector<std::uint32_t> g = group();
    bool all = true;
    std::uint32_t men = 0;
    for (const auto s : g) {
        men += view_[s].living;
        // At its stage goal: arrived after our Move to (within reissue_m of) that goal. A careful halt and a
        // MoveFailed on the way count (section 1).
        const Memo& m = memo_[s];
        const bool at = arrived(w, s) && m.hasLastMove &&
                        lengthSq(m.lastGoal - view_[s].goal) <= level_.reissueM * level_.reissueM;
        if (at && plan_.firstArrival == kNever) plan_.firstArrival = now_;
        all = all && at;
    }
    if (plan_.firstArrival == kNever) return false;
    const Tick since = now_ - plan_.firstArrival;
    const VictoryConfig* vc = w.victory();
    const bool gathered = all || since >= regroupTicks_;
    const bool odds =
        Scalar(men) >= assaultRatio_ * known(vc->points[plan_.target].centre, level_.threatRadiusM, false) ||
        since >= maxWaitTicks_;
    if (!(gathered && odds)) return false;
    plan_.phase = AiPhase::Assault;
    computeGoals(w, vehiclesWait); // slots replace stage goals this think; a waiting vehicle still waits
    return true;
}

void Commander::submit(World& world, Command c, std::uint32_t squad) {
    c.tick = now_ + reactionTicks_;
    c.player = player_;
    c.squad = squad;
    if (number_ != 0)
        outbox_.push_back(c); // delegation.md 3.3: held until its tick (update)
    else
        world.submit(c);
    memo_[squad].lastCmdTick = c.tick;
    ++commandsIssued_;
}

// Section 6: per squad, in index order.
void Commander::tactics(World& world, bool assaultStarted) {
    const World& w = world;
    const VictoryConfig* vc = w.victory();
    const CombatRules* rules = w.data() && w.data()->combat ? &*w.data()->combat : nullptr;
    // 5.7 R4c step 0: a squad with no living member loses its garrison record before the loop, so rule 4 does
    // not keep its building from another squad.
    for (std::uint32_t s = 0; s < view_.size(); ++s)
        if (memo_[s].owned && !view_[s].alive) memo_[s].clearGarrison();
    for (std::uint32_t s = 0; s < view_.size(); ++s) {
        Memo& m = memo_[s];
        const View& v = view_[s];
        if (!m.owned || !v.alive) continue;
        const Squad& sq = w.squads()[s];
        // transport.md 12: a squad with men aboard gets nothing (a rider rides; a released one gets R5's Move
        // once it is out). A rider still walking to its carrier gets R1 and R2 only. Opponent commander only:
        // a group commander (delegation.md) does not ride, and its R5 Move still gets a handed-over passenger
        // out.
        if (number_ == 0 && (sq.mountState == MountState::Boarding || sq.mountState == MountState::Aboard ||
                             sq.mountState == MountState::Dismounting))
            continue;
        const bool riding = carrierOf(s) != kNoSquad;
        // R1: the sim runs a broken squad or a fall-back. Rest once it is over.
        if (sq.broken || sq.fallingBack) {
            m.running = true;
            m.hasLastMove = false; // 4.3: the squad left its Move behind
            m.smoked = false;
            continue;
        }
        if (m.running) {
            m.running = false;
            m.restUntil = now_ + restTicks_;
        }
        // R2: pinned (mean suppression over living suppressible members).
        if (rules) {
            if (meanSuppression(w, s) >= rules->suppression.pinned.enter) {
                // A squad with a member inside a building also stays: a group's (delegation.md 4.2: never
                // moved out) and the opponent's garrison (5.7, #1061: it keeps its windows).
                const bool inside = hasInside(sq);
                const bool holdsPoint = ((m.job == AiJob::Guard || m.job == AiJob::Hold ||
                                          m.job == AiJob::Reinforce || m.job == AiJob::Spent) &&
                                         m.point != kNoPoint &&
                                         lengthSq(v.centroid - vc->points[m.point].centre) <=
                                             vc->points[m.point].radius * vc->points[m.point].radius) ||
                                        inside;
                // 6.2 smoke: toward T, with charges and the cooldown over (checked at the think tick).
                Vec2 T{};
                const bool canSmoke = threatPoint(w, s, T) && sq.smokeSource != SmokeSource::None &&
                                      sq.smokeCharges > 0 && now_ >= sq.smokeReadyTick;
                const auto smokeAt = [&] { // only called when canSmoke (T is set)
                    return v.centroid + normalise(T - v.centroid, Vec2{}) * level_.smokeThrowM;
                };
                if (holdsPoint) {
                    // It stays (pinned men still hold the point), screened if it can be. 5.7: the opponent
                    // sends a squad with a member inside no Smoke (the World refuses it there,
                    // buildings.md 6.4); a group commander's is sent as before #1061.
                    if (canSmoke && !(number_ == 0 && inside))
                        submit(world, {.type = CommandType::Smoke, .target = smokeAt()}, s);
                } else if (canSmoke && !m.smoked) {
                    // Smoke first; the next think falls back if the squad is still pinned.
                    submit(world, {.type = CommandType::Smoke, .target = smokeAt()}, s);
                    m.smoked = true;
                } else {
                    // Fall back (at once without smoke); R1's rest follows the run.
                    submit(world, {.type = CommandType::FallBack}, s);
                    m.running = true;
                    m.hasLastMove = false;
                    m.smoked = false;
                }
                continue;
            }
        }
        m.smoked = false;     // not pinned: a later pin smokes first again
        if (riding) continue; // transport.md 12: no R4 / R5 (its goal is the carrier, then the ride)
        // Section 7: a Mortar only fires (no goal, no R3-R5): smoke at the Stage -> Assault think, and that
        // think no HE; else HE. A Vehicle may fire its dischargers and back off, which is its one pair of
        // commands this think (Smoke, Move).
        if (m.job == AiJob::Mortar) {
            if (!(assaultStarted && mortarSmoke(world, s))) mortarFire(world, s);
            continue;
        }
        if (m.job == AiJob::Vehicle && dischargers(world, s)) continue;
        // R3: anti-tank fire control and vehicles engaging vehicles (6.3).
        const bool r3 = (m.job == AiJob::Support && v.antiTank) || m.job == AiJob::Vehicle;
        if (r3 && sq.leader != kNoSoldier) {
            const Vec2 lead = w.soldierPosition(sq.leader);
            std::vector<Scalar> nearSq(w.squads().size(), Scalar(-1));
            for (std::uint32_t j = 0; j < w.soldierCount(); ++j) {
                if (w.soldierOwner(j) == player_ || !w.soldierAlive(j) || !w.soldierIsVehicle(j) ||
                    !w.spottedBy(player_, j))
                    continue;
                const Scalar d = lengthSq(w.soldierPosition(j) - lead);
                Scalar& e = nearSq[w.soldierSquad(j)];
                if (e < 0 || d < e) e = d;
            }
            std::uint32_t target = kNoSquad;
            for (std::uint32_t e = 0; e < nearSq.size(); ++e) {
                if (nearSq[e] < 0 || nearSq[e] > v.rangeM * v.rangeM) continue;
                if (target == kNoSquad || nearSq[e] < nearSq[target]) target = e;
            }
            if (target != kNoSquad) {
                // Also re-sent when the squad sits on HoldFire with the same focus (SetFireMode keeps it).
                if (sq.focusSquad != target || sq.fireMode == FireMode::HoldFire)
                    submit(world, {.type = CommandType::Engage, .targetSquad = target}, s);
            } else if (m.job == AiJob::Support && sq.fireMode != FireMode::HoldFire) {
                submit(world, {.type = CommandType::SetFireMode, .fireMode = FireMode::HoldFire}, s);
            }
        }
        // R4: resting after a run. AT teams skip it (their fire control already ran, R5 follows); a Vehicle's
        // rest comes only from its dischargers (vehicles are not suppressible, so never broken or pinned),
        // and section 7 keeps R5 from sending it forward again until the rest is over.
        if ((!r3 || m.job == AiJob::Vehicle) && now_ < m.restUntil) continue;
        // R4c (5.7, #1061): a holder garrisons the building on its point, stays in it, or leaves it (R5's
        // Move). Opponent commander only: a group commander never sends Garrison (delegation.md 4.2 keeps a
        // squad the player put inside where it is).
        if (number_ == 0 && garrisonTactic(world, s)) continue;
        // R4b (engineers.md 11): an engineer squad of the attack breaches a held building on the target.
        // Opponent commander only, as the ride step: a group commander (delegation.md) runs a Take with the
        // same plan and phases, but the charges it would spend are the player's, who has not asked.
        if (number_ == 0 && m.job == AiJob::Attack && breachTactic(world, s)) continue;
        // R5: Move per 4.3, else once per arrival Face (6.4).
        if (!v.hasGoal) continue;
        const bool reissue = !m.hasLastMove || m.lastPace != v.pace ||
                             lengthSq(v.goal - m.lastGoal) > level_.reissueM * level_.reissueM;
        if (reissue) {
            submit(world, {.type = CommandType::Move, .target = v.goal, .pace = v.pace}, s);
            m.hasLastMove = true;
            m.lastGoal = v.goal;
            m.lastPace = v.pace;
            m.faced = false;
            continue;
        }
        if (!arrived(w, s)) continue;
        if (m.faced) { // arcs.md 8.2: after the arrival's look, a directed team may turn to a new contact
            refaceTeam(world, s);
            continue;
        }
        // arcs.md 8.1: a vehicle listed in arcs.turrets (it has a gun yaw) faces on arrival too, whatever its
        // job; any other vehicle keeps its hull pointed by the drive, as before.
        const bool listedVehicle = sq.leader != kNoSoldier && w.soldierIsVehicle(sq.leader) &&
                                   w.soldierGunYaw(sq.leader).has_value();
        const bool faces = m.job == AiJob::Guard || m.job == AiJob::Hold || m.job == AiJob::Reinforce ||
                           m.job == AiJob::Spent || m.job == AiJob::Support ||
                           (m.job == AiJob::Attack && plan_.phase == AiPhase::Stage) || listedVehicle;
        if (!faces || sq.leader == kNoSoldier || (w.soldierIsVehicle(sq.leader) && !listedVehicle)) continue;
        m.faced = true; // once per arrival, whether or not a Face goes out
        // F: the nearest fresh contact, else the nearest enemy home point, else none.
        bool hasF = false;
        Vec2 F{};
        Scalar bestSq = 0;
        for (const auto& c : contacts_) {
            if (now_ - c.seen > freshTicks_) continue;
            const Scalar d = lengthSq(c.pos - v.centroid);
            if (!hasF || d < bestSq) {
                hasF = true;
                F = c.pos;
                bestSq = d;
            }
        }
        if (!hasF && vc) {
            for (std::uint32_t p = 0; p < vc->points.size(); ++p) {
                const auto& owner = vc->points[p].owner;
                if (!owner || *owner == player_) continue; // enemy home: owner at tick 0 is another player
                const Scalar d = lengthSq(vc->points[p].centre - v.centroid);
                if (!hasF || d < bestSq) {
                    hasF = true;
                    F = vc->points[p].centre;
                    bestSq = d;
                }
            }
        }
        if (!hasF) continue;
        const Vec2 lead = w.soldierPosition(sq.leader);
        const Vec2 to = F - lead;
        const Scalar len = length(to);
        if (!(len > Scalar(1))) continue; // too close to turn toward (Face would be dropped)
        // The 45-degree test is against where the weapon rests: the guard bearing of a listed vehicle (else
        // its hull heading, the gun's resting bearing with guard `hull`), the squad's heading for infantry.
        Vec2 facing = sq.heading;
        if (listedVehicle) facing = w.soldierGuard(sq.leader).value_or(w.soldierHeading(sq.leader));
        if (dot(facing, to * (Scalar(1) / len)) < level_.faceMinCos) {
            submit(world, {.type = CommandType::Face, .target = F}, s);
            m.lastReface = now_; // arcs.md 8.2: the arrival Face counts as one re-face
        }
    }
}

// arcs.md 8.2. For squad `s`, halted and arrived (R5, after its arrival look): a listed team with an arc
// under 360 degrees that has no fresh contact inside its arc within its directed weapon's range, and has one
// outside it within that range, faces the nearest such contact (tested from the centroid, as the sim tests an
// arc). At most once per arcs.ai_reface_s per squad. True when a Face went out.
bool Commander::refaceTeam(World& world, std::uint32_t s) {
    const World& w = world;
    const DataTables* data = w.data();
    if (!data || !data->combat || !data->combat->arcs.enabled) return false;
    const Squad& sq = w.squads()[s];
    if (sq.members.empty() || sq.moving || sq.leader == kNoSoldier || sq.garrisonState != GarrisonState::None)
        return false;
    const std::uint32_t type = w.soldierUnitType(sq.members.front());
    if (type >= data->units.size()) return false;
    const TeamArc* team = data->combat->arcs.team(data->units[type].id);
    if (!team || !(team->arcDeg < Scalar(360)) || team->weapons.empty()) return false;
    const auto weapon = data->weaponIndex(team->weapons.front());
    if (!weapon) return false;
    Memo& m = memo_[s];
    if (m.lastReface != kNever && now_ - m.lastReface < ticksOf(data->combat->arcs.aiRefaceS)) return false;
    const Scalar range = Scalar(data->weapons[*weapon].rangeM);
    const Vec2 from = view_[s].centroid;
    bool hasOut = false;
    Vec2 F{};
    Scalar bestSq = 0;
    for (const auto& c : contacts_) {
        if (now_ - c.seen > freshTicks_) continue;
        const Scalar dSq = lengthSq(c.pos - from);
        if (dSq > range * range) continue;
        if (World::inArc(from, c.pos, sq.heading, team->cosHalfArc))
            return false; // one inside: it has a target
        if (!hasOut || dSq < bestSq) {
            hasOut = true;
            F = c.pos;
            bestSq = dSq;
        }
    }
    if (!hasOut) return false;
    const Vec2 to = F - w.soldierPosition(sq.leader);
    if (!(length(to) > Scalar(1))) return false; // too close to turn toward (Face would be dropped)
    submit(world, {.type = CommandType::Face, .target = F}, s);
    m.lastReface = now_;
    return true;
}

// 5.7: Guard or Hold on a point, and the squad's unit role is in garrison_roles. A generic squad (no unit
// type) never is. Teams, vehicles and mortars never have Guard or Hold (5.1).
bool Commander::isHolder(const World& w, std::uint32_t s) const {
    const Memo& m = memo_[s];
    if ((m.job != AiJob::Guard && m.job != AiJob::Hold) || m.point == kNoPoint) return false;
    const VictoryConfig* vc = w.victory();
    const DataTables* data = w.data();
    const Squad& sq = w.squads()[s];
    if (!vc || m.point >= vc->points.size() || !data || sq.members.empty()) return false;
    const std::uint32_t type = w.soldierUnitType(sq.members.front());
    if (type >= data->units.size()) return false;
    const std::vector<UnitRole>& roles = level_.garrisonRoles;
    return std::find(roles.begin(), roles.end(), data->units[type].role) != roles.end();
}

// 5.7's threat point T for point p (centre C), the first that exists: the pos of the fresh contact nearest C;
// the pos of the remembered contact nearest C; the centre of the point owned by another player nearest C; the
// centre of the neutral point other than p nearest C. Squared distance; ties to the lower squad index
// (contacts are in squad order, a later one wins only when strictly nearer), then file order. Reads of 3.1
// only.
bool Commander::garrisonThreat(const World& w, std::uint32_t p, Vec2& out) const {
    const VictoryConfig* vc = w.victory();
    const Vec2 C = vc->points[p].centre;
    for (const bool freshOnly : {true, false}) {
        bool found = false;
        Scalar bestSq = 0;
        for (const AiContact& c : contacts_) {
            if (freshOnly && now_ - c.seen > freshTicks_) continue;
            const Scalar d = lengthSq(c.pos - C);
            if (!found || d < bestSq) {
                found = true;
                bestSq = d;
                out = c.pos;
            }
        }
        if (found) return true;
    }
    for (const bool another : {true, false}) {
        bool found = false;
        Scalar bestSq = 0;
        for (std::uint32_t q = 0; q < vc->points.size(); ++q) {
            const auto owner = w.pointOwnerPlayer(q);
            const bool fits = another ? (owner && *owner != player_) : (!owner && q != p);
            if (!fits) continue;
            const Scalar d = lengthSq(vc->points[q].centre - C);
            if (!found || d < bestSq) {
                found = true;
                bestSq = d;
                out = vc->points[q].centre;
            }
        }
        if (found) return true;
    }
    return false;
}

// 5.7 rules 1-6 for holder `s` at point p against threat T, buildings in index order, and the choice among
// those that qualify: the most facade cells whose centre is within the point's radius of its centre (ties:
// the lower index). Reads only the static building table, buildingCapacity, buildingFloors, buildingState,
// buildingFireStage, buildingFallenHalf, P's own squads and enemy soldiers spotted by P now (3.1).
std::uint32_t Commander::chooseGarrison(const World& w, std::uint32_t s, std::uint32_t p, Vec2 T) const {
    const VictoryPointConfig& pc = w.victory()->points[p];
    const Scalar r2 = pc.radius * pc.radius;
    const auto inCircle = [&](CellXY c) {
        return lengthSq(GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y)) - pc.centre) <= r2;
    };
    const std::uint32_t n = view_[s].living;
    // Rule 6's need: max(1, ceil(n x pct / 100)), in integers.
    const std::int64_t need =
        std::max<std::int64_t>(1, (std::int64_t(n) * level_.garrisonInCirclePct + 99) / 100);
    const std::uint32_t nb = w.buildingCount();
    // Rule 4: one squad of P per building, by our record (set when the Garrison is sent, so two squads in one
    // think never pick the same one) or by the World's garrison state (a squad on its way, inside or
    // leaving). A squad with no living member takes nothing: step 0 cleared its record, and the World keeps
    // the last garrison state of a squad that died inside (its dead hold no slot, so the World lets another
    // squad in).
    std::vector<std::uint8_t> taken(nb, 0);
    for (std::uint32_t j = 0; j < memo_.size(); ++j)
        if (j != s && memo_[j].owned && memo_[j].garrisonBuilding < nb) taken[memo_[j].garrisonBuilding] = 1;
    for (std::uint32_t j = 0; j < w.squads().size(); ++j) {
        const Squad& o = w.squads()[j];
        if (j != s && o.owner == player_ && view_[j].alive && o.garrisonState != GarrisonState::None &&
            o.garrisonBuilding < nb)
            taken[o.garrisonBuilding] = 1;
    }
    // Rule 5: a living enemy soldier spotted by P now on a cell of b (a man on a building cell is inside it).
    for (std::uint32_t j = 0; j < w.soldierCount(); ++j) {
        if (w.soldierOwner(j) == player_ || !w.soldierAlive(j) || !w.spottedBy(player_, j)) continue;
        if (const auto b = w.buildingAt(cellOf(w.soldierPosition(j)))) taken[*b] = 1;
    }
    const CellXY tc = cellOf(T);
    const auto distSq = [&](CellXY c) {
        const std::int64_t dx = std::int64_t(c.x) - tc.x, dy = std::int64_t(c.y) - tc.y;
        return dx * dx + dy * dy;
    };
    struct Slot {
        CellXY cell;
        std::int32_t floor = 0;
    };
    std::vector<Slot> slots;
    std::uint32_t best = kNoBuilding;
    std::int64_t bestFacade = 0;
    for (std::uint32_t b = 0; b < nb; ++b) {
        const BuildingInfo& info = w.buildingInfo(b);
        if (info.doors.empty() || w.buildingCapacity(b) < std::int32_t(n)) continue;            // 1
        if (w.buildingState(b) >= level_.garrisonLeaveState) continue;                          // 2
        if (const std::int32_t fire = w.buildingFireStage(b); fire != 0 && fire != 4) continue; // 3
        if (taken[b]) continue;                                                                 // 4, 5
        // The choice's measure. With no facade cell in the circle no slot is in it either (k = 0 < need).
        const auto facadeIn = std::int64_t(std::count_if(info.facade.begin(), info.facade.end(), inCircle));
        if (facadeIn == 0) continue;
        // 6: b's slots as World::buildSlotOrder builds them (current floors; not on a facade cell in the half
        // that fell, unless that leaves none), sorted as buildings.md 6.2 against T's cell; the first n.
        const std::int32_t floors = w.buildingFloors(b);
        const std::uint8_t fallen = w.buildingFallenHalf(b);
        slots.clear();
        for (std::size_t k = 0; k < info.facade.size(); ++k) {
            if (fallen != 0 && k < info.facadeHalf.size() && info.facadeHalf[k] == fallen) continue;
            for (std::int32_t f = 0; f < floors; ++f)
                slots.push_back({info.facade[k], f});
        }
        if (slots.empty() && fallen != 0)
            for (const CellXY c : info.facade)
                for (std::int32_t f = 0; f < floors; ++f)
                    slots.push_back({c, f});
        std::sort(slots.begin(), slots.end(), [&](const Slot& a, const Slot& z) {
            const std::int64_t da = distSq(a.cell), dz = distSq(z.cell);
            if (da != dz) return da < dz;
            if (a.floor != z.floor) return a.floor > z.floor;
            if (a.cell.y != z.cell.y) return a.cell.y < z.cell.y;
            return a.cell.x < z.cell.x;
        });
        const std::size_t first = std::min<std::size_t>(n, slots.size());
        const auto k = std::int64_t(std::count_if(slots.begin(), slots.begin() + std::ptrdiff_t(first),
                                                  [&](const Slot& x) { return inCircle(x.cell); }));
        if (k < need) continue;
        if (best == kNoBuilding || facadeIn > bestFacade) {
            best = b;
            bestFacade = facadeIn;
        }
    }
    return best;
}

// 5.7, R4c, for squad `s` of the opponent commander (it ran R1-R4: alive, not broken, falling back, pinned or
// resting). The record is our Garrison's building (garrisonBuilding). In order:
// 1. Bookkeeping, with a record: our last command has not run yet -> nothing more (R5 silent). Else the
//    World's state for that building: Entering, Garrisoned or Exiting -> garrisonEntered; none (or another
//    building) -> if it never entered and is still a holder of garrisonPoint, the Garrison was refused or
//    the World dropped the approach: no new one for regroup_s; then the record is cleared.
// 2. With a record still: Exiting -> nothing (the World's exit runs). No longer a holder of the recorded
//    point, or b at garrison_leave_state or worse -> leave: R5 sends its Move to the job's goal (the World
//    turns it into the exit). Else stay (R5 silent), with the entry's one Face at garrisonT at the first
//    think it is Entering or Garrisoned.
// 3. No record and not in a building: a holder past noGarrisonUntil with a qualifying building -> Garrison at
//    the centre of the building's first cell, pace normal; the record set, hasLastMove cleared.
bool Commander::garrisonTactic(World& world, std::uint32_t s) {
    const World& w = world;
    Memo& m = memo_[s];
    const Squad& sq = w.squads()[s];
    const VictoryConfig* vc = w.victory();
    // A record that does not fit this World (a save loaded against other buildings or points) is no record.
    if (m.garrisonBuilding != kNoBuilding &&
        (m.garrisonBuilding >= w.buildingCount() || !vc || m.garrisonPoint >= vc->points.size()))
        m.clearGarrison();
    const bool holder = isHolder(w, s);
    if (m.garrisonBuilding != kNoBuilding) { // 1
        if (m.lastCmdTick != kNever && m.lastCmdTick >= now_) return true;
        const bool ours =
            sq.garrisonState != GarrisonState::None && sq.garrisonBuilding == m.garrisonBuilding;
        if (ours && sq.garrisonState != GarrisonState::Approaching) m.garrisonEntered = true;
        if (!ours) {
            if (!m.garrisonEntered && holder && m.point == m.garrisonPoint)
                m.noGarrisonUntil = now_ + regroupTicks_;
            m.clearGarrison();
        }
    }
    if (m.garrisonBuilding != kNoBuilding) { // 2
        if (sq.garrisonState == GarrisonState::Exiting) return true;
        const bool leave = !holder || m.point != m.garrisonPoint ||
                           w.buildingState(m.garrisonBuilding) >= level_.garrisonLeaveState;
        // Leave: R5's Move goes out this think. hasLastMove is still false from the send (4.3): R5, the only
        // other place that sets it for a squad that can garrison, does not run while the record stands.
        if (leave) return false;
        if (!m.garrisonFaced &&
            (sq.garrisonState == GarrisonState::Entering || sq.garrisonState == GarrisonState::Garrisoned)) {
            submit(world, {.type = CommandType::Face, .target = m.garrisonT}, s);
            m.garrisonFaced = true;
        }
        return true;
    }
    // 3
    if (!holder || now_ < m.noGarrisonUntil || sq.garrisonState != GarrisonState::None) return false;
    Vec2 T{};
    if (!garrisonThreat(w, m.point, T)) return false;
    const std::uint32_t b = chooseGarrison(w, s, m.point, T);
    if (b == kNoBuilding) return false;
    const CellXY c = w.buildingInfo(b).cells.front();
    submit(world,
           {.type = CommandType::Garrison,
            .target = GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y)),
            .pace = MovePace::Normal},
           s);
    m.garrisonBuilding = b;
    m.garrisonPoint = m.point;
    m.garrisonT = T;
    m.garrisonEntered = false;
    m.garrisonFaced = false;
    m.hasLastMove = false; // 4.3: the Garrison, not our Move, now places the squad
    return true;
}

// engineers.md 11, R4b, for squad `s` with job Attack. Not an engineer squad (its unit's weapons list does
// not hold breach.weapon), or no breach rules: false at once. Then, reading the squad only once our last
// command to it has run (as `arrived` does):
// 1. Busy: its breach state is not None, or a charge it placed waits for its fuse: R5 sends nothing (a Move
//    would cancel the breach, or walk the squad into its own blast).
// 2. Bookkeeping for a Breach of ours that is over: a charge was spent (placed and gone off) -> nothing more;
//    none was spent (refused, no path, gave up, cancelled by a fall-back) -> no new try for regroup_s.
// 3. Try, with breach_max_m > 0, charges left, the plan in Assault and the back-off over: the buildings not
//    ruined that hold an enemy soldier spotted now and have a cell centre inside the target point's circle;
//    less those whose nearest such soldier (to the centroid; ties the lower index) has a living soldier of P
//    from another squad within breach.outer_m; the one with the most spotted soldiers (ties: its nearest
//    soldier nearer the centroid, then the lower index). If that soldier is within breach_max_m: Breach at
//    the centre of his cell, pace normal.
// The Breach replaces our Move as the order that placed the squad (4.3), so hasLastMove is cleared when it is
// sent: once the breach is over, by the blast or by failing, R5's Move goes out at the next think.
bool Commander::breachTactic(World& world, std::uint32_t s) {
    const World& w = world;
    const DataTables* data = w.data();
    if (!data || !data->combat || !data->combat->breach.enabled) return false;
    const BreachRules& br = data->combat->breach;
    const Squad& sq = w.squads()[s];
    const auto weapon = data->weaponIndex(br.weapon);
    const std::uint32_t type = sq.members.empty() ? kNoUnitType : w.soldierUnitType(sq.members.front());
    if (!weapon || type >= data->units.size()) return false;
    const auto& carried = data->units[type].weapons;
    if (std::find(carried.begin(), carried.end(), *weapon) == carried.end()) return false;
    Memo& m = memo_[s];
    // Our last command has not run yet: with a Breach on its way R5 stays silent, else nothing to read.
    if (m.lastCmdTick != kNever && m.lastCmdTick >= now_) return m.breachSent;
    const std::uint32_t charges = w.squadCharges(s);
    const bool pending = std::any_of(w.charges().begin(), w.charges().end(),
                                     [&](const PlacedCharge& c) { return c.squad == s; });
    if (sq.breachState != BreachState::None || pending) return true; // 1
    if (m.breachSent) {                                              // 2
        m.breachSent = false;
        if (charges >= m.sentCharges) m.noBreachUntil = now_ + regroupTicks_;
    }
    const VictoryConfig* vc = w.victory(); // 3
    if (!(level_.breachMaxM > 0) || charges == 0 || !vc || !plan_.active || plan_.phase != AiPhase::Assault ||
        plan_.target >= vc->points.size() || now_ < m.noBreachUntil)
        return false;
    const VictoryPointConfig& point = vc->points[plan_.target];
    const Vec2 centroid = view_[s].centroid;
    // Per building: the spotted enemy soldiers standing on its cells and the nearest of them.
    const std::uint32_t nb = w.buildingCount();
    std::vector<std::uint32_t> men(nb, 0), nearest(nb, kNoSoldier);
    std::vector<Scalar> nearestSq(nb, 0);
    for (std::uint32_t j = 0; j < w.soldierCount(); ++j) {
        if (w.soldierOwner(j) == player_ || !w.soldierAlive(j) || !w.spottedBy(player_, j)) continue;
        const std::optional<std::uint32_t> b = w.buildingAt(cellOf(w.soldierPosition(j)));
        if (!b || w.buildingState(*b) >= static_cast<std::int32_t>(BuildingDamageState::Ruined)) continue;
        const Scalar d = lengthSq(w.soldierPosition(j) - centroid);
        if (men[*b]++ == 0 || d < nearestSq[*b]) {
            nearest[*b] = j;
            nearestSq[*b] = d;
        }
    }
    std::uint32_t best = kNoBuilding;
    for (std::uint32_t b = 0; b < nb; ++b) {
        if (men[b] == 0) continue;
        const auto& cells = w.buildingInfo(b).cells;
        const bool onPoint = std::any_of(cells.begin(), cells.end(), [&](CellXY c) {
            const Vec2 at = GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y));
            return lengthSq(at - point.centre) <= point.radius * point.radius;
        });
        if (!onPoint) continue;
        // No friendly fire: nobody of ours (another squad) inside the blast of a charge on that soldier.
        const Vec2 target = w.soldierPosition(nearest[b]);
        bool friends = false;
        for (std::uint32_t j = 0; j < w.soldierCount() && !friends; ++j)
            friends = w.soldierOwner(j) == player_ && w.soldierAlive(j) && w.soldierSquad(j) != s &&
                      lengthSq(w.soldierPosition(j) - target) <= br.outerM * br.outerM;
        if (friends) continue;
        if (best == kNoBuilding || men[b] > men[best] ||
            (men[b] == men[best] && nearestSq[b] < nearestSq[best]))
            best = b;
    }
    if (best == kNoBuilding || nearestSq[best] > level_.breachMaxM * level_.breachMaxM) return false;
    const CellXY cell = cellOf(w.soldierPosition(nearest[best]));
    submit(world,
           {.type = CommandType::Breach,
            .target = GameplayGrid::cellCentre(std::uint32_t(cell.x), std::uint32_t(cell.y)),
            .pace = MovePace::Normal},
           s);
    m.sentCharges = charges;
    m.breachSent = true;
    m.hasLastMove = false;
    m.faced = false;
    return true;
}

// 6.2: the lastThreat of the living member with the highest suppression that has one (ties: the lower index),
// else the pos of the fresh contact nearest the centroid (ties: the lower squad index), else none.
bool Commander::threatPoint(const World& w, std::uint32_t s, Vec2& out) const {
    bool found = false;
    Scalar top = 0;
    for (const auto i : w.squads()[s].members) {
        if (!w.soldierAlive(i)) continue;
        const auto t = w.soldierLastThreat(i);
        if (!t || (found && !(w.soldierSuppression(i) > top))) continue;
        found = true;
        top = w.soldierSuppression(i);
        out = *t;
    }
    if (found) return true;
    Scalar bestSq = 0;
    for (const auto& c : contacts_) {
        if (now_ - c.seen > freshTicks_) continue;
        const Scalar d = lengthSq(c.pos - view_[s].centroid);
        if (!found || d < bestSq) {
            found = true;
            bestSq = d;
            out = c.pos;
        }
    }
    return found;
}

// Section 7, vehicle dischargers, trigger (b) only (lead ruling on #208, PR body): with charges and the
// cooldown over, smoke when a spotted enemy soldier whose unit role is at is within discharger_at_m of the
// leader; T = the nearest such soldier (ties: the lower index). Then a Move discharger_back_m back from
// T (pace normal) and rest_s of rest. Returns true when it fired. Trigger (a), "hp fell since the last
// think", is not built: on map 01 it fired in the opening 950 m tank duel, where the screen blinded the tank
// that had already won it (T-AI-12 failed its kill-share bound); opponent-ai.md 7 is to be updated by the
// design lane.
bool Commander::dischargers(World& world, std::uint32_t s) {
    const World& w = world;
    Memo& m = memo_[s];
    const Squad& sq = w.squads()[s];
    if (sq.leader == kNoSoldier || sq.smokeSource != SmokeSource::Discharger || sq.smokeCharges == 0 ||
        now_ < sq.smokeReadyTick)
        return false;
    const DataTables* data = w.data();
    const Vec2 lead = w.soldierPosition(sq.leader);
    bool found = false;
    Vec2 T{};
    Scalar bestSq = 0;
    for (std::uint32_t j = 0; j < w.soldierCount(); ++j) {
        if (w.soldierOwner(j) == player_ || !w.soldierAlive(j) || !w.spottedBy(player_, j)) continue;
        const std::uint32_t type = w.soldierUnitType(j);
        if (!data || type >= data->units.size() || data->units[type].role != UnitRole::AntiTank) continue;
        const Scalar d = lengthSq(w.soldierPosition(j) - lead);
        if (d > level_.dischargerAtM * level_.dischargerAtM || (found && !(d < bestSq))) continue;
        found = true;
        bestSq = d;
        T = w.soldierPosition(j);
    }
    if (!found) return false;
    const Vec2 back = clampToMap(lead - normalise(T - lead, sq.heading) * level_.dischargerBackM);
    submit(world, {.type = CommandType::Smoke, .target = T}, s);
    submit(world, {.type = CommandType::Move, .target = back, .pace = MovePace::Normal}, s);
    m.hasLastMove = true;
    m.lastGoal = back;
    m.lastPace = MovePace::Normal;
    m.faced = false;
    m.restUntil = now_ + restTicks_;
    return true;
}

// Section 7, mortar HE: with no mission running, the fresh contact with the most men whose pos is within the
// tube weapon's [min_range_m, range_m] of the leader (ties: nearest the tube, then the lower squad index),
// skipping any with a living soldier of P within spread_first_m + outer_m of it (danger close). Contacts
// only: never a lastThreat. Broken squads never get here (R1).
void Commander::mortarFire(World& world, std::uint32_t s) {
    const World& w = world;
    const Squad& sq = w.squads()[s];
    if (sq.missionActive) return;
    const std::optional<Tube> tube = tubeOf(w, sq);
    if (!tube) return;
    const Scalar danger = tube->he->spreadFirstM + tube->he->outerM;
    const AiContact* best = nullptr;
    Scalar bestSq = 0;
    for (const auto& c : contacts_) {
        if (now_ - c.seen > freshTicks_) continue;
        if (!tube->reaches(c.pos)) continue;
        const Scalar d = lengthSq(c.pos - tube->pos);
        if (best && (c.men < best->men || (c.men == best->men && !(d < bestSq)))) continue;
        bool close = false;
        for (std::uint32_t j = 0; j < w.soldierCount() && !close; ++j)
            close = w.soldierOwner(j) == player_ && w.soldierAlive(j) &&
                    lengthSq(w.soldierPosition(j) - c.pos) <= danger * danger;
        if (close) continue;
        best = &c;
        bestSq = d;
    }
    if (best) submit(world, {.type = CommandType::FireMission, .target = best->pos}, s);
}

// Section 7, mortar smoke, called only at the think the plan goes Stage -> Assault: a tube with a smoke round
// (smoke.shells) fires FireMission(pos, Smoke) at the remembered contact with the most men within
// threat_radius_m of the target point, the same contacts 5.3's odds counted at this think (fresh or not).
// Ties: nearest the target point (the screen goes where the assault goes), then the lower squad index.
// Only contacts the tube reaches ([min_range_m, range_m], as for HE), so the World never drops the order.
// No danger-close rule: smoke hurts no one. A running mission (HE) is replaced (indirect-fire.md 3.1).
// Returns true when it sent the mission; then this think sends no HE.
bool Commander::mortarSmoke(World& world, std::uint32_t s) {
    const World& w = world;
    const VictoryConfig* vc = w.victory();
    // choosePlan (earlier this think) only sets active with target in [0, points.size()); the size check
    // keeps that invariant explicit here.
    if (!plan_.active || !vc || plan_.target >= vc->points.size()) return false;
    const std::optional<Tube> tube = tubeOf(w, w.squads()[s]);
    if (!tube || !w.smokeShellRule(tube->weapon)) return false;
    const Vec2 target = vc->points[plan_.target].centre;
    const Scalar r = level_.threatRadiusM;
    const AiContact* best = nullptr;
    Scalar bestSq = 0;
    for (const auto& c : contacts_) { // squad order: a later contact wins only when strictly better
        const Scalar d = lengthSq(c.pos - target);
        if (d > r * r || !tube->reaches(c.pos)) continue;
        if (best && (c.men < best->men || (c.men == best->men && !(d < bestSq)))) continue;
        best = &c;
        bestSq = d;
    }
    if (!best) return false;
    submit(world, {.type = CommandType::FireMission, .target = best->pos, .shell = Shell::Smoke}, s);
    return true;
}

std::uint64_t Commander::stateHash() const {
    StateHasher h;
    h.add(player_);
    for (const Scalar x : {level_.thinkS,
                           level_.reactionS,
                           level_.aggression,
                           level_.contactMemoryS,
                           level_.freshS,
                           level_.threatRadiusM,
                           level_.retakeBonusM,
                           level_.switchMarginM,
                           level_.stageM,
                           level_.flank,
                           level_.frontageM,
                           level_.slotSpacingM,
                           level_.regroupS,
                           level_.maxWaitS,
                           level_.carefulWithinM,
                           level_.vehicleStandoffM,
                           level_.spentFrac,
                           level_.restS,
                           level_.smokeThrowM,
                           level_.faceMinCos,
                           level_.reissueM,
                           level_.dischargerAtM,
                           level_.dischargerBackM,
                           level_.assaultRatioCurve[0],
                           level_.assaultRatioCurve[1],
                           level_.threatCostCurve[0],
                           level_.threatCostCurve[1],
                           level_.stalemateAfterS,
                           level_.rideMaxM,
                           level_.rideMinM,
                           level_.rideWaitS,
                           level_.breachMaxM})
        h.add(x);
    for (const std::int32_t x :
         {level_.homeGuardSquads, level_.holdersPerPoint, level_.reinforceSquads, level_.minSquadsEnemyPoint,
          level_.secondWaveMinSquads, level_.pressSpentMinMen, level_.garrisonInCirclePct,
          level_.garrisonLeaveState})
        h.add(x);
    h.add(static_cast<std::uint64_t>(level_.garrisonRoles.size())); // 5.7 (#1061)
    for (const UnitRole r : level_.garrisonRoles)
        h.add(static_cast<std::uint8_t>(r));
    if (!level_.supportCareful) h.add(std::uint8_t(0xC5)); // #1015: only a test pin turns the rule off
    for (int k = 0; k < 4; ++k)
        h.add(rng_.state()[k]);
    // Only P's own squads: another player's squads (present or not) leave no trace (3.3, T-AI-5).
    for (std::uint32_t s = 0; s < memo_.size(); ++s) {
        const Memo& m = memo_[s];
        if (!m.owned) continue;
        h.add(s);
        h.add(static_cast<std::uint8_t>(m.job));
        h.add(m.point);
        h.add(static_cast<std::uint8_t>(m.hasLastMove));
        h.add(m.lastGoal.x);
        h.add(m.lastGoal.y);
        h.add(static_cast<std::uint8_t>(m.lastPace));
        h.add(m.lastCmdTick);
        h.add(static_cast<std::uint8_t>(m.faced));
        h.add(m.lastReface); // arcs.md 8 (#929)
        h.add(static_cast<std::uint8_t>(m.running));
        h.add(m.restUntil);
        h.add(static_cast<std::uint8_t>(m.smoked));
        h.add(m.rider);
        h.add(m.pairedAt);
        h.add(static_cast<std::uint8_t>(m.rideDone));
        h.add(static_cast<std::uint8_t>(m.breachSent)); // engineers.md 11 (#449)
        h.add(m.sentCharges);
        h.add(m.noBreachUntil);
        h.add(m.garrisonBuilding); // 5.7 (#1061)
        h.add(m.garrisonPoint);
        h.add(m.garrisonT.x);
        h.add(m.garrisonT.y);
        h.add(static_cast<std::uint8_t>(m.garrisonEntered));
        h.add(static_cast<std::uint8_t>(m.garrisonFaced));
        h.add(m.noGarrisonUntil);
    }
    h.add(static_cast<std::uint64_t>(points_.size()));
    for (const auto& p : points_) {
        h.add(static_cast<std::uint8_t>(p.seen));
        h.add(p.lastMeter);
        h.add(static_cast<std::uint8_t>(p.threatened));
        h.add(p.clearSince);
    }
    h.add(static_cast<std::uint8_t>(plan_.active));
    h.add(plan_.target);
    h.add(static_cast<std::uint8_t>(plan_.phase));
    for (const Scalar x : {plan_.stage.x, plan_.stage.y, plan_.u.x, plan_.u.y, plan_.v.x, plan_.v.y})
        h.add(x);
    h.add(plan_.firstArrival);
    h.add(static_cast<std::uint64_t>(contacts_.size()));
    for (const auto& c : contacts_) {
        h.add(c.squad);
        h.add(c.pos.x);
        h.add(c.pos.y);
        h.add(c.men);
        h.add(static_cast<std::uint8_t>(c.vehicle));
        h.add(c.seen);
    }
    h.add(commandsIssued_);
    h.add(static_cast<std::uint8_t>(done_));
    if (number_ != 0) { // delegation.md 3.4 (an opponent commander's hash is unchanged)
        h.add(number_);
        h.add(made_);
        h.add(static_cast<std::uint64_t>(scope_.size()));
        for (const auto s : scope_)
            h.add(s);
        h.add(static_cast<std::uint8_t>(task_));
        h.add(taskPoint_);
        for (const Scalar x : {g0_.x, g0_.y, holdDir_.x, holdDir_.y})
            h.add(x);
        h.add(static_cast<std::uint8_t>(hasHoldDir_));
        h.add(static_cast<std::uint8_t>(dissolved_));
        h.add(static_cast<std::uint64_t>(outbox_.size()));
        for (const Command& c : outbox_) {
            h.add(c.tick);
            h.add(c.player);
            h.add(static_cast<std::uint8_t>(c.type));
            h.add(c.squad);
            h.add(c.target.x);
            h.add(c.target.y);
            h.add(static_cast<std::uint8_t>(c.formation));
            h.add(static_cast<std::uint8_t>(c.pace));
            h.add(static_cast<std::uint8_t>(c.fireMode));
            h.add(c.targetSquad);
            h.add(static_cast<std::uint8_t>(c.shell));
            h.add(static_cast<std::uint8_t>(c.on));
            if (c.finalHeading != Vec2{}) { // #910: hashed only when set; the Commander never sets it today
                h.add(c.finalHeading.x);
                h.add(c.finalHeading.y);
            }
        }
    }
    return h.value();
}

} // namespace simcore
