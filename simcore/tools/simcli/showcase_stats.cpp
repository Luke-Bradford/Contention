#include "showcase_stats.h"

#include <algorithm>

#include "simcore/data.h"

namespace simcli {

using namespace simcore;

namespace {

// The definitions' numbers (docs/design/showcase.md 4): what the tool measures, not balance.
constexpr Tick kSampleTicks = 20;
constexpr Tick kWindowTicks = 200;
constexpr Scalar kWreckRadiusM = 20;
constexpr Scalar kAdvanceM = 100;

bool isAdvanceRole(UnitRole r) {
    return r == UnitRole::Rifle || r == UnitRole::Engineer || r == UnitRole::Recon;
}

void first(Tick& at, Tick now) {
    if (at == kNeverTick) at = now;
}

std::string text(Tick t) {
    return t == kNeverTick ? "-1" : std::to_string(t);
}

} // namespace

void ShowcaseStats::afterStep(const World& w, const DataTables& data) {
    if (!over_) add(read(w, data));
}

ShowcaseFrame ShowcaseStats::read(const World& w, const DataTables& data) const {
    ShowcaseFrame f{.tick = w.tick(), .events = w.events()};
    const auto n = static_cast<std::uint32_t>(w.soldierCount());
    f.soldiers.reserve(n);
    for (std::uint32_t i = 0; i < n; ++i)
        f.soldiers.push_back({.at = w.soldierPosition(i),
                              .attacker = w.soldierOwner(i) == attacker_,
                              .alive = w.soldierAlive(i),
                              .vehicle = w.soldierIsVehicle(i)});
    if (f.tick % kSampleTicks == 0)
        for (const Squad& sq : w.squads()) {
            ShowcaseSquad s{.moving = sq.moving, .leader = sq.leader};
            const std::uint32_t type = sq.members.empty() ? kNoUnitType : w.soldierUnitType(sq.members[0]);
            s.counted =
                sq.owner == attacker_ && type < data.units.size() && isAdvanceRole(data.units[type].role);
            if (s.counted)
                for (const std::uint32_t m : sq.members)
                    if (w.soldierAlive(m)) {
                        ++s.living;
                        s.inCover += w.soldierCoverRank(m) >= 1;
                    }
            f.squads.push_back(s);
        }
    return f;
}

void ShowcaseStats::add(const ShowcaseFrame& f) {
    if (over_) return;
    for (const CombatEvent& e : f.events) {
        switch (e.type) {
        case CombatEventType::SectionDamaged:
            if (e.sectionState >= 1) first(hole_, f.tick);
            break;
        case CombatEventType::FloorLost:
            first(storey_, f.tick);
            break;
        case CombatEventType::BuildingDamaged:
            if (e.buildingState >= 2) first(storey_, f.tick);
            break;
        case CombatEventType::VehicleDamaged:
            if (e.outcome != VehicleOutcome::KnockedOut && e.outcome != VehicleOutcome::BrewedUp) break;
            first(ko_, f.tick);
            if (e.target < f.soldiers.size()) wrecks_.push_back(f.soldiers[e.target].at);
            break;
        case CombatEventType::Shot: {
            if (e.shooter >= f.soldiers.size()) break;
            const std::size_t k = f.tick / kWindowTicks;
            if (windows_.size() <= k) windows_.resize(k + 1);
            windows_[k][f.soldiers[e.shooter].attacker] = true;
            break;
        }
        case CombatEventType::SmokeLaunched:
            first(smoke_, f.tick);
            break;
        case CombatEventType::Impact:
            if (e.shell == Shell::Smoke) first(smoke_, f.tick);
            break;
        case CombatEventType::MatchEnded:
            over_ = true; // this step's other events and its sample still count
            break;
        default:
            break;
        }
    }
    if (f.tick > 0 && f.tick % kSampleTicks == 0) sample(f);
}

void ShowcaseStats::sample(const ShowcaseFrame& f) {
    if (const std::size_t k = (f.tick - 1) / kWindowTicks;
        k < windows_.size() && windows_[k][0] && windows_[k][1])
        first(fire_, f.tick);

    nearWreck_.resize(f.soldiers.size(), false);
    for (std::size_t i = 0; i < f.soldiers.size(); ++i) {
        const ShowcaseSoldier& s = f.soldiers[i];
        if (s.alive && !s.vehicle)
            for (const Vec2 wreck : wrecks_)
                if (lengthSq(s.at - wreck) <= kWreckRadiusM * kWreckRadiusM) nearWreck_[i] = true;
    }

    walks_.resize(f.squads.size());
    for (std::size_t k = 0; k < f.squads.size(); ++k) {
        const ShowcaseSquad& s = f.squads[k];
        SquadWalk& walk = walks_[k];
        if (!s.counted || walk.arrived != kNeverTick || s.leader >= f.soldiers.size()) continue;
        const Vec2 at = f.soldiers[s.leader].at;
        if (walk.started) walk.moved += length(at - walk.last);
        walk.started = true;
        walk.last = at;
        if (walk.moved >= kAdvanceM && !s.moving && s.living > 0 && 2 * s.inCover >= s.living)
            walk.arrived = f.tick;
    }
}

std::string ShowcaseStats::line() const {
    std::vector<Tick> arrivals;
    for (const SquadWalk& walk : walks_)
        if (walk.arrived != kNeverTick) arrivals.push_back(walk.arrived);
    std::sort(arrivals.begin(), arrivals.end());
    const auto arrival = [&](std::size_t k) { return text(k < arrivals.size() ? arrivals[k] : kNeverTick); };
    const auto both = std::count_if(windows_.begin(), windows_.end(),
                                    [](const std::array<bool, 2>& side) { return side[0] && side[1]; });
    const auto men = std::count(nearWreck_.begin(), nearWreck_.end(), true);
    return "showcase hole " + text(hole_) + " storey " + text(storey_) + " ko " + text(ko_) + " fire " +
           text(fire_) + " both_windows " + std::to_string(both) + " cover " + arrival(0) + " cover2 " +
           arrival(1) + " cover_squads " + std::to_string(arrivals.size()) + " smoke " + text(smoke_) +
           " wreck_men " + std::to_string(men) + " attacker " + std::to_string(unsigned(attacker_));
}

} // namespace simcli
