// Casualty carry (#1256, docs/design/crossing.md 5.1-5.5): a squad with carry on sends one fit man (a bearer,
// never the leader) to each of its wounded; he fetches him, lifts him for pickup_s and carries him at
// carry_mps, the wounded man's position following his. A carrying bearer boards a carrier with his man
// (transport.cpp).
//
// Phases of a bearer: Fetching (walking to W) -> Lifting (within arriveRadius, standing still) -> Carrying.
// Nothing else moves a fetching or lifting bearer: holdBearers() puts his goal back after the formation step,
// so the formation, a move order's goals, the mount approach and the first-boarding goals all skip him. No
// RNG draws anywhere here.

#include <algorithm>
#include <cmath>
#include <cstdint>

#include "simcore/world.h"

namespace simcore {

namespace {

// "N s" in data means round(N x 20) ticks (crossing.md 1).
Tick ticksOf(Scalar seconds) {
    return static_cast<Tick>(std::lround(seconds * Scalar(kTicksPerSecond)));
}

} // namespace

void World::spawnWounded(std::uint32_t si, std::uint32_t count) {
    if (!rules_ || si >= squads_.size()) return;
    Squad& s = squads_[si];
    const std::size_t size = s.members.size();
    if (count == 0 || count >= size) return; // the leader (lowest index) is always fit
    for (const auto m : s.members) // spawned this step: alive, on foot, outside; a crew cannot be carried
        if (!rules_->classSight(classOf(m)).usesCover) return;
    // Members are in ascending soldier index (spawned together), so the last `count` are the highest indices.
    for (std::size_t k = size - count; k < size; ++k) {
        const std::uint32_t m = s.members[k];
        hp_[m] = 0; // just spawned: no target, no cover cell, goal = position (no crawl)
        wounded_[m] = 1;
    }
    s.carry = true;
}

bool World::squadHasBearer(const Squad& s) const {
    for (const auto m : s.members)
        if (bearing_[m] != kNoSoldier) return true;
    return false;
}

std::uint32_t World::carriedWounded(const Squad& s) const {
    std::uint32_t n = 0;
    for (const auto m : s.members)
        n += carriedBy_[m] != kNoSoldier; // a carried man is wounded and on foot (boarding ends the link)
    return n;
}

// 5.4: a carrying bearer, and the leader of a squad with any bearer at work, move at most carry_mps.
Scalar World::carryStepCap(std::uint32_t i) const {
    if (!rules_ || !rules_->casevac.enabled) return 0;
    const Scalar cap = rules_->casevac.carryMps * kTickSeconds;
    if (static_cast<CarryPhase>(carryPhase_[i]) == CarryPhase::Carrying) return cap;
    const Squad& s = squads_[squadOf_[i]];
    return i == s.leader && squadHasBearer(s) ? cap : Scalar(0);
}

// 5.4 "Dropped": W stays where he is (goal = position, so he does not crawl off a stale goal), the bearer is
// free, CarryEnded with survived 0.
void World::dropCarry(std::uint32_t d) {
    const std::uint32_t w = bearing_[d];
    bearing_[d] = kNoSoldier;
    carriedBy_[w] = kNoSoldier;
    carryPhase_[d] = static_cast<std::uint8_t>(CarryPhase::None);
    carryTick_[d] = 0;
    goalX_[w] = posX_[w];
    goalY_[w] = posY_[w];
    events_.push_back({.type = CombatEventType::CarryEnded, .shooter = d, .target = w, .weapon = kNoWeapon});
}

// Step 7b, after the drills (crossing.md 5.3, which puts the assignment after the drag's on the same once-a-
// second test; the drag never runs for a squad with carry on, so the two touch different squads): first the
// drops of 5.4, bearers in index order, then the bearers of 5.3, squads in index order.
void World::updateCarries() {
    if (!rules_ || !rules_->casevac.enabled) return;
    // The bearer died or is pinned; carry was turned off; S broke or was ordered to garrison. (W cannot board
    // or heal while linked: boarding ends the carry in transport.cpp.)
    for (std::uint32_t d = 0; d < bearing_.size(); ++d) {
        if (bearing_[d] == kNoSoldier) continue;
        const Squad& s = squads_[squadOf_[d]];
        if (hp_[d] <= 0 || static_cast<SuppressionState>(suppState_[d]) == SuppressionState::Pinned ||
            !s.carry || s.broken || s.garrisonState != GarrisonState::None)
            dropCarry(d);
    }
    if (tick_ % kTicksPerSecond != 0) return;
    for (std::uint32_t si = 0; si < squads_.size(); ++si)
        assignBearers(si);
}

// 5.3 for squad `si`: each wounded member W on foot with no bearer (member order) gets the living seeker of S
// nearest him (squared distance; ties the lower index, members ascend) that is not the leader, not pinned,
// not already a bearer, not dragging, and within reach_m. No min_fighters rule. Not while S is broken,
// garrisoning or mounting, so every living man is outside and on foot. W stops crawling at assignment:
// crawlWounded() skips a carried man.
void World::assignBearers(std::uint32_t si) {
    const Squad& s = squads_[si];
    if (!s.carry || s.broken || s.garrisonState != GarrisonState::None || s.mountState != MountState::None)
        return;
    const Scalar reachSq = rules_->casevac.reachM * rules_->casevac.reachM;
    for (const auto w : s.members) {
        // A man being dragged (a drag that began before carry was turned on runs to its end) waits.
        if (!wounded_[w] || aboard(w) || carriedBy_[w] != kNoSoldier || draggedBy_[w] != kNoSoldier) continue;
        std::uint32_t best = kNoSoldier;
        Scalar bestD2 = 0;
        for (const auto m : s.members) {
            // Also never the breach placer: his walk to P is engineers.md 5's, and nothing may move a bearer.
            if (hp_[m] <= 0 || m == s.leader || m == s.breachPlacer || bearing_[m] != kNoSoldier ||
                dragging_[m] != kNoSoldier || !rules_->classSight(classOf(m)).usesCover ||
                static_cast<SuppressionState>(suppState_[m]) == SuppressionState::Pinned)
                continue;
            const Scalar d2 = lengthSq(soldierPosition(m) - soldierPosition(w));
            if (d2 > reachSq || (best != kNoSoldier && d2 >= bestD2)) continue;
            best = m;
            bestD2 = d2;
        }
        if (best == kNoSoldier) continue; // W waits for a later second
        bearing_[best] = w;
        carriedBy_[w] = best;
        carryPhase_[best] = static_cast<std::uint8_t>(CarryPhase::Fetching);
        carryTick_[best] = 0;
        hasCover_[best] = 0;       // his cover cell is released
        target_[best] = kNoTarget; // and he keeps no target (updateCombat() gives a bearer none)
        goalX_[best] = posX_[w];
        goalY_[best] = posY_[w];
    }
}

// Step 8, after the formation step and before anyone walks: a fetching bearer's goal is W's position, a
// lifting one's his own (5.3). A carrying bearer keeps the goals as built.
void World::holdBearers() {
    for (std::uint32_t d = 0; d < bearing_.size(); ++d) {
        const std::uint32_t w = bearing_[d];
        if (w == kNoSoldier) continue;
        switch (static_cast<CarryPhase>(carryPhase_[d])) {
        case CarryPhase::Fetching:
            goalX_[d] = posX_[w];
            goalY_[d] = posY_[w];
            break;
        case CarryPhase::Lifting:
            goalX_[d] = posX_[d];
            goalY_[d] = posY_[d];
            break;
        case CarryPhase::None:
        case CarryPhase::Carrying:
            break;
        }
    }
}

// 5.4: after a carrying bearer's walk, his man's position (and goal) is his.
void World::carryAfterMove(std::uint32_t d) {
    const std::uint32_t w = bearing_[d];
    posX_[w] = goalX_[w] = posX_[d];
    posY_[w] = goalY_[w] = posY_[d];
}

// Step 8, after every walk (5.3): a fetching bearer who ends this step within arriveRadius of W starts
// lifting on this tick t; in step t + pickup_s x 20 he carries (CarryStarted, W at his position), and he
// first moves as a carrier in the step after.
void World::advanceCarries() {
    if (!rules_ || !rules_->casevac.enabled) return;
    const Tick pickup = ticksOf(rules_->casevac.pickupS);
    const Scalar arriveSq = config_.arriveRadius * config_.arriveRadius;
    for (std::uint32_t d = 0; d < bearing_.size(); ++d) {
        const std::uint32_t w = bearing_[d];
        if (w == kNoSoldier) continue;
        if (static_cast<CarryPhase>(carryPhase_[d]) == CarryPhase::Fetching &&
            lengthSq(soldierPosition(d) - soldierPosition(w)) <= arriveSq) {
            carryPhase_[d] = static_cast<std::uint8_t>(CarryPhase::Lifting);
            carryTick_[d] = tick_;
        }
        if (static_cast<CarryPhase>(carryPhase_[d]) == CarryPhase::Lifting &&
            tick_ - carryTick_[d] >= pickup) {
            carryPhase_[d] = static_cast<std::uint8_t>(CarryPhase::Carrying);
            carryAfterMove(d);
            events_.push_back(
                {.type = CombatEventType::CarryStarted, .shooter = d, .target = w, .weapon = kNoWeapon});
        }
    }
}

} // namespace simcore
