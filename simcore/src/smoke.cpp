// Smoke (#195, docs/design/combat.md 6.1-6.4, 6.6-6.7): clouds, the per-cell smoke layer the line of sight
// reads, the Smoke order (hand grenades and vehicle dischargers) and the read API. World members; the tick
// order and the hooks into spawning and the state hash are in world.cpp; World::sightOpacity, which adds the
// layer (and the weather, #938) to the line of sight, is in weather.cpp. Mortar smoke (#196, 6.5) lands in
// indirect.cpp and makes its cloud here. Blast dust (#939, weather.md 5): the dust cloud of an indirect HE
// burst (made by indirect.cpp's landRound), its own cap, the dust(c) layer and the seen(c) layer.

#include <algorithm>
#include <cmath>

#include "simcore/los.h"
#include "simcore/world.h"

namespace simcore {

namespace {

// "N s" in data means round(N x 20) ticks (combat.md, Terms); build, life, fade and delay are at least 1.
Tick secondsToTicks(Scalar seconds) {
    return static_cast<Tick>(std::lround(seconds * Scalar(kTicksPerSecond)));
}
Tick atLeastOneTick(Scalar seconds) {
    return std::max<Tick>(1, secondsToTicks(seconds));
}

// 6.2: active at t when startTick <= t, until removed at age lifeTicks.
bool activeAt(const SmokeCloud& c, Tick t) {
    return c.startTick <= t && t - c.startTick < c.lifeTicks;
}

// r(a) = floor(rc x min(a + 1, build) / build): whole cells, integer maths.
std::uint32_t radiusAt(const SmokeCloud& c, Tick age) {
    const Tick grown = std::min<Tick>(age + 1, c.buildTicks);
    return static_cast<std::uint32_t>(std::uint64_t(c.rc) * grown / c.buildTicks);
}

// d(a) = min(fade, life - a) / fade, for a < life: 1, then down linearly to 1 / fade.
Scalar densityAt(const SmokeCloud& c, Tick age) {
    return static_cast<Scalar>(std::min<Tick>(c.fadeTicks, c.lifeTicks - age)) /
           static_cast<Scalar>(c.fadeTicks);
}

} // namespace

// weather.md 5.2: a dust cloud's d(a) = blast_dust.density x min(fade, life - a) / fade; every other cloud's
// is the built one (peak 1), bit for bit.
Scalar World::cloudDensity(const SmokeCloud& c, Tick age) const {
    const Scalar d = densityAt(c, age);
    return c.source == SmokeSource::Dust ? rules_->blastDust.density * d : d;
}

const BlastDustWeapon* World::dustRule(std::uint32_t weapon) const {
    if (weapon >= dustOf_.size() || dustOf_[weapon] == kNoWeapon) return nullptr;
    return &rules_->blastDust.weapons[dustOf_[weapon]];
}

const SmokeShellRule* World::smokeShellRule(std::uint32_t weapon) const {
    if (weapon >= smokeShellOf_.size() || smokeShellOf_[weapon] == kNoWeapon) return nullptr;
    return &rules_->smoke.shells[smokeShellOf_[weapon]];
}

// weather.md 4.3 (#938): life_s and fade_s (not build_s) are multiplied by ms(t) of the tick the cloud is
// made; the cloud keeps its ticks after the weather changes. With ms = 1 (no weather) life_s x 1 is exact, so
// the ticks are the built ones.
void World::addCloud(SmokeSource source, CellXY centre, Tick startTick) {
    const SmokeSourceRule& r = rules_->smoke.source(source);
    const Scalar ms = weatherSmokeMult();
    pushCloud({.source = source,
               .centre = centre,
               .startTick = startTick,
               .rc = static_cast<std::uint32_t>(r.radiusM) / 2, // radius_m is a whole, even number
               .buildTicks = atLeastOneTick(r.buildS),
               .lifeTicks = atLeastOneTick(r.lifeS * ms),
               .fadeTicks = atLeastOneTick(r.fadeS * ms)});
}

void World::addShellCloud(std::uint32_t weapon, const SmokeShellRule& r, CellXY centre, Tick startTick) {
    const Scalar ms = weatherSmokeMult(); // weather.md 4.3, as addCloud
    pushCloud({.source = SmokeSource::Shell,
               .weapon = weapon,
               .centre = centre,
               .startTick = startTick,
               .rc = static_cast<std::uint32_t>(r.radiusM) / 2,
               .buildTicks = atLeastOneTick(r.buildS),
               .lifeTicks = atLeastOneTick(r.lifeS * ms),
               .fadeTicks = atLeastOneTick(r.fadeS * ms)});
}

// weather.md 5.1 (#939): rc = radius_m / 2, build not scaled, life and fade x md(t) of the tick the burst
// lands (the cloud keeps its ticks after the weather changes, as smoke, 4.3); active from the next tick. No
// RNG draw.
void World::addDustCloud(std::uint32_t weapon, const BlastDustWeapon& r, CellXY centre) {
    const Scalar md = weatherDustMult();
    pushCloud({.source = SmokeSource::Dust,
               .weapon = weapon,
               .centre = centre,
               .startTick = tick_ + 1,
               .rc = static_cast<std::uint32_t>(r.radiusM) / 2, // radius_m is a whole, even number
               .buildTicks = atLeastOneTick(r.buildS),
               .lifeTicks = atLeastOneTick(r.lifeS * md),
               .fadeTicks = atLeastOneTick(r.fadeS * md)});
}

// building-fire.md 9 (#1036): a fire cloud of building b, centre and rc derived at load, active from
// t_i + 1 (fire clouds are made on t_i, in the fire step), growing over smoke.build_s, living the class's
// burn_s and fading over its last smoke.fade_s.
void World::addFireCloud(std::uint32_t b) {
    const BuildingFireRules& f = rules_->buildingFire;
    pushCloud({.source = SmokeSource::Fire,
               .centre = fireCentre_[b],
               .startTick = tick_ + 1,
               .rc = fireRc_[b],
               .buildTicks = atLeastOneTick(Scalar(f.smokeBuildS)),
               .lifeTicks = atLeastOneTick(Scalar(f.cls(fireClass_[b]).burnS)),
               .fadeTicks = atLeastOneTick(Scalar(f.smokeFadeS))});
}

// 6.2: a new cloud that would make the list longer than max_clouds first removes the lowest id. The list is
// in id order (ids only grow), so that is the front. The cloud gets the next id.
// building-fire.md 9 (#1036): the cap counts and removes only Grenade, Discharger and Shell clouds; a Fire
// cloud neither counts nor is ever removed, and a new one skips the cap. Without fire clouds this is the
// rule above exactly.
// weather.md 5.1 (#939): a Dust cloud counts against blast_dust.max_clouds, among Dust clouds only, and
// removes the lowest-id Dust cloud; smoke clouds never count it or remove it. Waiting clouds count in both
// pools. Without dust clouds this is the rule above exactly.
void World::pushCloud(SmokeCloud c) {
    // The pool of a source: 0 = Fire (no cap), 1 = smoke (Grenade, Discharger, Shell), 2 = Dust.
    const auto pool = [](SmokeSource s) {
        return s == SmokeSource::Fire ? 0 : s == SmokeSource::Dust ? 2 : 1;
    };
    const int mine = pool(c.source);
    if (mine != 0) {
        const auto cap =
            static_cast<std::size_t>(mine == 2 ? rules_->blastDust.maxClouds : rules_->smoke.maxClouds);
        const auto same = [&](const SmokeCloud& k) { return pool(k.source) == mine; };
        for (;;) {
            const auto count = static_cast<std::size_t>(std::count_if(clouds_.begin(), clouds_.end(), same));
            if (count == 0 || count < cap) break;
            clouds_.erase(std::find_if(clouds_.begin(), clouds_.end(), same));
        }
    }
    c.id = nextCloudId_++;
    clouds_.push_back(c);
}

// Step 1b (6.7): remove the clouds aged lifeTicks or more (id order, smoke and dust), then rebuild smoke(c)
// from the active smoke clouds and dust(c) from the active dust clouds (weather.md 8.1), and seen(c) = their
// max (5.2). Only the cells set last time are cleared; the result is the same as clearing the whole layers.
// Without the blast_dust block there are no dust or seen layers (and no dust clouds): smoke(c) exactly as
// built.
void World::updateSmoke() {
    if (!rules_) return;
    std::erase_if(clouds_, [&](const SmokeCloud& c) { return c.startTick <= tick_ && !activeAt(c, tick_); });
    if (smokeLayer_.empty()) return; // no grid: clouds cover no cell
    const bool dust = !dustLayer_.empty();
    for (const std::uint32_t i : smokeSet_) {
        smokeLayer_[i] = 0;
        if (dust) dustLayer_[i] = seenLayer_[i] = 0;
    }
    smokeSet_.clear();
    const GameplayGrid& grid = *config_.grid;
    for (const SmokeCloud& c : clouds_) {
        if (!activeAt(c, tick_)) continue; // waiting to start
        // A Dust cloud exists only with the blast_dust block (landRound needs a dustRule; a save is refused
        // otherwise), and then dustLayer_ is allocated whenever smokeLayer_ is (World constructor).
        std::vector<Scalar>& layer = c.source == SmokeSource::Dust ? dustLayer_ : smokeLayer_;
        const Tick age = tick_ - c.startTick;
        const auto r = static_cast<std::int64_t>(radiusAt(c, age));
        const Scalar d = cloudDensity(c, age);
        for (std::int64_t dy = -r; dy <= r; ++dy) {
            const std::int64_t y = std::int64_t(c.centre.y) + dy;
            if (y < 0 || y >= std::int64_t(grid.height())) continue;
            for (std::int64_t dx = -r; dx <= r; ++dx) {
                const std::int64_t x = std::int64_t(c.centre.x) + dx;
                if (dx * dx + dy * dy > r * r || x < 0 || x >= std::int64_t(grid.width())) continue;
                const auto i = static_cast<std::uint32_t>(y * std::int64_t(grid.width()) + x);
                if (smokeLayer_[i] == 0 && (!dust || dustLayer_[i] == 0)) smokeSet_.push_back(i);
                layer[i] = std::max(layer[i], d); // overlapping clouds do not add up
            }
        }
    }
    if (dust)
        for (const std::uint32_t i : smokeSet_)
            seenLayer_[i] = std::max(smokeLayer_[i], dustLayer_[i]);
}

// 6.3-6.4, after the ownership check. First failing rule wins, each an OrderDropped: (1) broken; (2) no
// source or no charges left (every squad in a World without combat rules); (3) cooling down; (4) P not finite
// or off the map (any finite P without a grid); (5) grenade: no living member within throw_range_m of P
// (inclusive); discharger: no living vehicle, or P within 1 m of it (no direction). Accepted: one charge
// used, the cooldown starts, the clouds are added and SmokeLaunched goes out. Nothing else about the squad
// changes.
void World::orderSmoke(const Command& cmd) {
    if (!launchSmoke(cmd.squad, cmd.target)) dropOrder(cmd);
}

bool World::launchSmoke(std::uint32_t squad, Vec2 p, bool drill) {
    Squad& s = squads_[squad];
    if (s.broken) return false; // orders.md 6.2 rule B: smoke is not running away
    if (s.smokeSource == SmokeSource::None || s.smokeCharges == 0) return false;
    if (tick_ < s.smokeReadyTick) return false;
    if (!onMap(p)) return false;
    const SmokeSourceRule& src = rules_->smoke.source(s.smokeSource);
    std::uint32_t launcher = kNoSoldier;
    Vec2 u{}; // discharger: the unit direction from the vehicle to P
    if (s.smokeSource == SmokeSource::Grenade) {
        // The thrower is the living member nearest P (members ascending: ties keep the lower index).
        Scalar bestSq = 0;
        for (const std::uint32_t m : s.members) {
            if (hp_[m] <= 0) continue;
            const Scalar dSq = lengthSq(soldierPosition(m) - p);
            if (launcher == kNoSoldier || dSq < bestSq) {
                launcher = m;
                bestSq = dSq;
            }
        }
        if (launcher == kNoSoldier || bestSq > src.throwRangeM * src.throwRangeM) return false;
    } else {
        refreshLeader(s);
        if (s.leader == kNoSoldier) return false;
        const Vec2 d = p - soldierPosition(s.leader);
        const Scalar len = length(d);
        if (!(len >= Scalar(1))) return false;
        launcher = s.leader;
        u = d * (Scalar(1) / len);
    }
    --s.smokeCharges;
    s.smokeReadyTick = tick_ + secondsToTicks(src.cooldownS);
    const Tick start = tick_ + atLeastOneTick(src.delayS); // >= tick + 1: nothing made now is active now
    if (s.smokeSource == SmokeSource::Grenade) {
        addCloud(SmokeSource::Grenade, cellOf(p), start); // fun first: lands exactly at P, no RNG draw
    } else {
        // One cloud per [forward, side] offset, in list order, on the cell of leader + f u + s v (clamped).
        const Vec2 v{-u.y, u.x};
        const Vec2 from = soldierPosition(launcher);
        for (const Vec2& o : src.offsetsM)
            addCloud(SmokeSource::Discharger, cellOf(clampToMap(from + u * o.x + v * o.y)), start);
    }
    events_.push_back({.type = CombatEventType::SmokeLaunched,
                       .shooter = launcher,
                       .target = kNoSoldier,
                       .weapon = kNoWeapon,
                       .squad = squad,
                       .at = p,
                       .smokeSource = s.smokeSource,
                       .drill = drill});
    return true;
}

std::vector<SmokeCloudView> World::smokeClouds() const {
    std::vector<SmokeCloudView> out;
    for (const SmokeCloud& c : clouds_) {
        if (c.startTick <= tick_ && !activeAt(c, tick_)) continue; // expired: removed by the next step 1b
        SmokeCloudView view{.id = c.id,
                            .source = c.source,
                            .weapon = c.weapon,
                            .centre = c.centre,
                            .startTick = c.startTick,
                            .lifeTicks = c.lifeTicks};
        if (activeAt(c, tick_)) {
            view.radius = radiusAt(c, tick_ - c.startTick);
            view.density = cloudDensity(c, tick_ - c.startTick);
        }
        out.push_back(view);
    }
    return out;
}

// smoke(c) and dust(c) as step 1b builds them (weather.md 5.2): the largest d of the active clouds of one
// kind covering the cell.
Scalar World::layerDensity(CellXY cell, bool dust) const {
    if (!rules_ || !config_.grid || !config_.grid->inBounds(cell.x, cell.y)) return 0;
    Scalar best = 0;
    for (const SmokeCloud& c : clouds_) {
        if (!activeAt(c, tick_) || (c.source == SmokeSource::Dust) != dust) continue;
        const auto r = static_cast<std::int64_t>(radiusAt(c, tick_ - c.startTick));
        const std::int64_t dx = std::int64_t(cell.x) - c.centre.x, dy = std::int64_t(cell.y) - c.centre.y;
        if (dx * dx + dy * dy <= r * r) best = std::max(best, cloudDensity(c, tick_ - c.startTick));
    }
    return best;
}

Scalar World::smokeDensity(CellXY cell) const {
    return layerDensity(cell, false);
}

Scalar World::dustDensity(CellXY cell) const {
    return layerDensity(cell, true);
}

} // namespace simcore
