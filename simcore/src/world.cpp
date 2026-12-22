#include "simcore/world.h"

#include <algorithm>
#include <cmath>
#include <limits>
#include <span>

#include "simcore/hash.h"
#include "simcore/los.h"
#include "simcore/map.h"

namespace simcore {

namespace {

// formations.md 10.2 P2 (#174): how many waypoints before the leader's current one a blocked follower may
// take as a breadcrumb. An engine setting like the path budgets (10.1 rule 3), not balance data.
constexpr std::size_t kBreadcrumbReach = 4;

// Weapons that fire straight at a visible target. Indirect fire (mortars, howitzers, rockets: kind `he`)
// and surface-to-air missiles get their own systems later.
bool isDirectFire(WeaponKind k) {
    return k == WeaponKind::SmallArms || k == WeaponKind::MachineGun || k == WeaponKind::Cannon ||
           k == WeaponKind::Atgm;
}

// Air units are not valid targets for ground direct fire (they need SAMs or air defence guns, later).
bool isAir(UnitClass c) {
    return c == UnitClass::Drone || c == UnitClass::Helicopter;
}

// Ticks between shots for a rate of fire in rounds per minute, times the shooter's suppression
// cooldown_mult (combat.md 4.3: a pinned soldier fires half as often); at least one tick.
std::uint32_t shotTicks(Scalar roundsPerMinute, Scalar cooldownMult) {
    const Scalar ticks = Scalar(60 * kTicksPerSecond) / roundsPerMinute * cooldownMult;
    return ticks < Scalar(1) ? 1u : static_cast<std::uint32_t>(ticks + Scalar(0.5));
}

// A formation-frame offset (x right, y forward) turned into world metres for a unit heading. Right of
// heading h is (h.y, -h.x): heading north {0, 1} has east {1, 0} on its right. No trigonometry.
Vec2 toWorld(Vec2 local, Vec2 heading) {
    return Vec2{heading.y, -heading.x} * local.x + heading * local.y;
}

// A Move's formation: Auto is the wedge (orderMove() and the order preview).
Formation resolveFormation(Formation f) {
    return f == Formation::Auto ? Formation::Wedge : f;
}

// vehicles.md 10.7 (#386): a SpawnSquad's heading, normalised. Commands are a boundary (they may come from a
// player or a replay file), so a zero-length or non-finite heading falls back to the built (0, 1). Scaled by
// its largest component first, so huge or tiny finite headings neither overflow nor underflow the square.
Vec2 spawnHeading(Vec2 h) {
    // Each component is checked: std::max(1, NaN) returns 1, so checking only the max would let {1, NaN} in.
    if (!std::isfinite(h.x) || !std::isfinite(h.y)) return {0, 1};
    const Scalar m = std::max(std::abs(h.x), std::abs(h.y));
    if (!(m >= std::numeric_limits<Scalar>::min())) return {0, 1}; // zero or denormal
    const Vec2 s{h.x / m, h.y / m}; // divide, not multiply by 1 / m: no reciprocal to overflow
    return s * (Scalar(1) / std::sqrt(lengthSq(s)));
}

// orders.md 5.1 (#910): a Move's final heading as a unit vector, or nullopt for "none" (zero, shorter than
// 1e-6, or not finite). Scaled by its largest component first, like spawnHeading().
std::optional<Vec2> unitHeading(Vec2 h) {
    if (!std::isfinite(h.x) || !std::isfinite(h.y)) return std::nullopt;
    const Scalar m = std::max(std::abs(h.x), std::abs(h.y));
    if (!(m >= Scalar(1e-6))) return std::nullopt;
    const Vec2 s{h.x / m, h.y / m};
    return s * (Scalar(1) / std::sqrt(lengthSq(s)));
}

// orders.md 5.1: how far ahead of a tracked hull the point it pivots to lies (only the direction matters).
constexpr Scalar kFinalHeadingAimM = 100;

Scalar dot(Vec2 a, Vec2 b) {
    return a.x * b.x + a.y * b.y;
}

// The point `ahead` metres along a route (#411): from `from` to `aim` (= path[next], or the destination
// without a path), then on along path[next + 1 ..]. Stops at the route's last point.
Vec2 alongRoute(const std::vector<Vec2>& path, std::uint32_t next, Vec2 from, Vec2 aim, Scalar ahead) {
    Vec2 to = aim;
    for (std::size_t k = next;;) {
        const Scalar len = length(to - from);
        if (len >= ahead) return len > 0 ? from + (to - from) * (ahead / len) : to;
        ahead -= len;
        from = to;
        if (++k >= path.size()) return to;
        to = path[k];
    }
}

// #420: minimum-cost assignment of n rows to n columns (Kuhn-Munkres with potentials, O(n^3)); `cost` is
// row-major n x n and finite. Returns the column of each row. Loops run in fixed index order, so the
// same costs give the same answer on every platform. Ties are made canonical by the caller.
std::vector<std::uint32_t> minCostAssignment(const std::vector<Scalar>& cost, std::uint32_t n) {
    const Scalar inf = std::numeric_limits<Scalar>::infinity();
    std::vector<Scalar> u(n + 1, 0), v(n + 1, 0), minv(n + 1, inf);
    std::vector<std::uint32_t> p(n + 1, 0), way(n + 1, 0); // p[column] = row (1-based), 0 = none
    std::vector<std::uint8_t> used(n + 1, 0);
    for (std::uint32_t i = 1; i <= n; ++i) {
        p[0] = i;
        std::uint32_t j0 = 0;
        std::fill(minv.begin(), minv.end(), inf);
        std::fill(used.begin(), used.end(), std::uint8_t(0));
        do {
            used[j0] = 1;
            const std::uint32_t i0 = p[j0];
            Scalar delta = inf;
            std::uint32_t j1 = 0;
            for (std::uint32_t j = 1; j <= n; ++j) {
                if (used[j]) continue;
                const Scalar cur = cost[std::size_t(i0 - 1) * n + (j - 1)] - u[i0] - v[j];
                if (cur < minv[j]) {
                    minv[j] = cur;
                    way[j] = j0;
                }
                if (minv[j] < delta) {
                    delta = minv[j];
                    j1 = j;
                }
            }
            if (j1 == 0) return {}; // cannot happen with finite costs; the caller keeps the old order
            for (std::uint32_t j = 0; j <= n; ++j) {
                if (used[j]) {
                    u[p[j]] += delta;
                    v[j] -= delta;
                } else {
                    minv[j] -= delta;
                }
            }
            j0 = j1;
        } while (p[j0] != 0);
        do {
            const std::uint32_t j1 = way[j0];
            p[j0] = p[j1];
            j0 = j1;
        } while (j0 != 0);
    }
    std::vector<std::uint32_t> column(n);
    for (std::uint32_t j = 1; j <= n; ++j)
        column[p[j] - 1] = j - 1;
    // Ties (lead ruling, #420): wherever two rows could swap columns at exactly the same total cost, the
    // lower row takes the lower column. Each swap removes an inversion, so this ends. The float `==` is
    // bit-exact across platforms because simcore builds without FP contraction. simcore/CMakeLists.txt,
    // lines 36-42 as of this change, verbatim:
    //     if(MSVC)
    //         target_compile_options(simcore PRIVATE /W4 /permissive- /fp:precise)
    //     else()
    //         # -ffp-contract=off stops the compiler fusing multiply-adds differently on
    //         # different machines, one of the cheap determinism rules (ADR-0003).
    //         target_compile_options(simcore PRIVATE -Wall -Wextra -Wpedantic -ffp-contract=off)
    //     endif()
    // and MSVC's /fp:precise generates no contractions since VS2022 unless /fp:contract is given (Microsoft
    // Learn, "/fp (Specify floating-point behavior)"). So each cost and each two-term sum rounds the same
    // everywhere, as every other float comparison in the step already relies on; cross-platform-determinism
    // compares the results. A near-tie that differs in the last bit is not a tie on any platform.
    for (bool swapped = true; swapped;) {
        swapped = false;
        for (std::uint32_t a = 0; a < n; ++a)
            for (std::uint32_t b = a + 1; b < n; ++b) {
                const std::uint32_t ca = column[a], cb = column[b];
                if (ca < cb) continue;
                const Scalar kept = cost[std::size_t(a) * n + ca] + cost[std::size_t(b) * n + cb];
                const Scalar swap = cost[std::size_t(a) * n + cb] + cost[std::size_t(b) * n + ca];
                if (swap == kept) {
                    column[a] = cb;
                    column[b] = ca;
                    swapped = true;
                }
            }
    }
    return column;
}

// "N s" in data means round(N x 20) ticks (combat.md, Terms).
Tick secondsToTicks(Scalar seconds) {
    return static_cast<Tick>(std::lround(seconds * Scalar(kTicksPerSecond)));
}

} // namespace

Vec2 formationOffset(Formation formation, std::uint32_t slot, const FormationRow& row) {
    if (slot == 0) return {};
    const auto rank = static_cast<Scalar>((slot + 1) / 2);
    const Scalar side = slot % 2 == 1 ? rank : -rank; // right, left, further right, ...
    switch (formation) {
    case Formation::Line:
        return {side * row.sideSpacingM, 0};
    case Formation::Column:
        return {0, -static_cast<Scalar>(slot) * row.backSpacingM};
    case Formation::Auto:
    case Formation::Wedge:
        break;
    }
    // Line and Column returned above (they ignore wide_ranks); only the wedge (and Auto) reaches here.
    // formations.md 13.2: the first wide_ranks ranks widen the arrowhead, later ranks trail straight behind
    // the outermost man of their side. (Drill RNG and snapshot changes in the merge are main's #872.)
    const Scalar wide = std::min(rank, static_cast<Scalar>(row.wideRanks));
    return {(slot % 2 == 1 ? wide : -wide) * row.sideSpacingM, -rank * row.backSpacingM};
}

Vec2 formationJitter(std::uint32_t soldier, const FormationRow& row) {
    std::uint32_t h = (soldier + 1u) * 0x9E3779B1u;
    h ^= h >> 16;
    h *= 0x85EBCA6Bu;
    h ^= h >> 13;
    const std::uint32_t kx = h & 1023u, ky = (h >> 10) & 1023u;
    return {row.jitterM * (static_cast<Scalar>(kx) / Scalar(511.5) - Scalar(1)),
            row.jitterM * (static_cast<Scalar>(ky) / Scalar(511.5) - Scalar(1))};
}

// The caps leave "none" (UINT32_MAX) and every uint32 counter far out of reach.
static_assert(kMaxSoldiers < kNoTarget && kMaxSquads < kNoSquad && kMaxSoldiers < kNoSoldier);
static_assert(std::uint32_t(kMaxSquadSize) <= kMaxSoldiers);

std::string worldConfigError(const WorldConfig& c) {
    if (!(std::isfinite(c.vehicleArriveRadius) && c.vehicleArriveRadius > 0))
        return "WorldConfig::vehicleArriveRadius must be finite and greater than 0";
    if (!(std::isfinite(c.backoffM) && c.backoffM > 0))
        return "WorldConfig::backoffM must be finite and greater than 0";
    if (!(std::isfinite(c.cornerWindowM) && c.cornerWindowM > 0))
        return "WorldConfig::cornerWindowM must be finite and greater than 0";
    if (!(std::isfinite(c.standingSpeed) && c.standingSpeed >= 0))
        return "WorldConfig::standingSpeed must be finite and not negative";
    if (!c.formations && !(c.data && c.data->formations))
        return "WorldConfig has no formation table: set WorldConfig::formations or load formations.csv";
    // #938 (weather.md 2.1, 2.3): the loaders keep these in range; a config built in code is checked here.
    if (c.weather) {
        const auto good = [](const WeatherValues& v) {
            return std::isfinite(v.k) && v.k >= 0 && std::isfinite(v.ms) && v.ms > 0 && std::isfinite(v.md) &&
                   v.md > 0;
        };
        if (c.weather->changes.size() > kMaxWeatherChanges)
            return "WorldConfig::weather has more than " + std::to_string(kMaxWeatherChanges) + " changes";
        if (!good(c.weather->startValues) ||
            !std::all_of(c.weather->changes.begin(), c.weather->changes.end(),
                         [&](const WeatherChange& ch) { return good(ch.values); }))
            return "WorldConfig::weather: every k must be finite and not negative, every multiplier finite "
                   "and greater than 0";
        // weatherAt, weatherPresetAt and nextWeatherChange read the changes in time order, each starting
        // after the one before has finished (weather.md 2.3, 3.2; PR #1086).
        const auto& ch = c.weather->changes;
        for (std::size_t i = 1; i < ch.size(); ++i)
            if (std::uint64_t(ch[i - 1].at) + ch[i - 1].over > ch[i].at)
                return "WorldConfig::weather: change " + std::to_string(i) + " starts at tick " +
                       std::to_string(ch[i].at) + ", before change " + std::to_string(i - 1) +
                       " has finished";
    }
    // #1255 (crossing.md 4.1): a scenario has crossing or victory, never both. The loader keeps the rest
    // (map.h); a config built in code is checked here, and so is the exit zone against the grid, which the
    // scenario loader does not have (crossing.md 10 check 5: every point inside the map).
    if (c.crossing) {
        const CrossingConfig& x = *c.crossing;
        if (c.victory) return "WorldConfig has both victory and crossing: a scenario has one or the other";
        if (x.side == x.other) return "WorldConfig::crossing: side and other must be different players";
        if (x.exitZone.size() < 3) return "WorldConfig::crossing: the exit zone needs at least 3 points";
        if (x.deadlineTicks.size() != x.wounded.size())
            return "WorldConfig::crossing: deadlineTicks needs one entry per listed wounded man";
        if (x.woundedNeeded > x.wounded.size())
            return "WorldConfig::crossing: woundedNeeded is more than the listed wounded";
        // Each listed man and vehicle once: a man listed twice would be treated or lost twice.
        for (std::size_t i = 0; i < x.wounded.size(); ++i)
            for (std::size_t j = 0; j < i; ++j)
                if (x.wounded[i].squad == x.wounded[j].squad && x.wounded[i].member == x.wounded[j].member)
                    return "WorldConfig::crossing: a listed wounded man is listed twice";
        for (std::size_t i = 0; i < x.vehicles.size(); ++i)
            if (std::find(x.vehicles.begin(), x.vehicles.begin() + std::ptrdiff_t(i), x.vehicles[i]) !=
                x.vehicles.begin() + std::ptrdiff_t(i))
                return "WorldConfig::crossing: a listed vehicle is listed twice";
        if (c.grid)
            for (const MapPoint& p : x.exitZone)
                if (p.x < 0 || p.y < 0 || p.x >= std::int64_t(c.grid->width()) * 2 ||
                    p.y >= std::int64_t(c.grid->height()) * 2)
                    return "WorldConfig::crossing: exit zone point (" + std::to_string(p.x) + ", " +
                           std::to_string(p.y) + ") is outside the map";
    }
    // #712 (construction.md 5.5): with constructions.json every map building must resolve (the map loader
    // checks this too, when it is given the table; a World built from a map loaded without it is checked
    // here).
    if (c.data && c.data->constructions && c.grid && c.buildings)
        for (const MapBuilding& b : *c.buildings) {
            ConstructionSpec spec;
            std::string why;
            if (!resolveConstruction(*c.data->constructions, b.kind,
                                     b.construction ? &*b.construction : nullptr, spec, why))
                return "building '" + b.id + "': " + why;
        }
    if (c.data)
        for (const UnitDef& u : c.data->units) {
            if (u.size < 0 || u.size > kMaxSquadSize)
                return "unit '" + u.id + "': size must be between 0 and " + std::to_string(kMaxSquadSize);
            if (!u.drives()) continue;
            if (!(std::isfinite(u.speedOffroadKmh) && u.speedOffroadKmh >= 0))
                return "unit '" + u.id + "': speed_offroad_kmh must be finite and not negative";
            // #97: its row of mobility.csv (DataTables::chassis; maxSpeed there is 0, the unit sets it).
            if (!chassisValid(c.data->chassis[static_cast<std::size_t>(*u.mobility)]))
                return "unit '" + u.id +
                       "': its mobility has no usable chassis (mobility.csv: every number " +
                       "finite, accel and decel greater than 0, a turn rate or a turn radius greater "
                       "than 0, and a lateral limit that is not negative)";
        }
    // height-sight.md 2.1 (#1323): sightHeight() treats a negative height as "none", so a hand-built table
    // with height in sight on must give every stance and ground vehicle class a height above 0 (the loader
    // refuses anything else, parseHeightSight()), and an aim point that is not negative. Hull-down (6,
    // #1324): every hull_m above 0 and at most its sight_m, and hit_mult in [0, 1] (it scales a probability).
    if (c.data && c.data->combat && c.data->combat->heightSight.enabled) {
        const HeightSightRules& hs = c.data->combat->heightSight;
        const auto positive = [](Scalar v) { return std::isfinite(v) && v > 0; };
        bool ok = positive(hs.standingM) && positive(hs.crouchedM) && positive(hs.proneM) &&
                  std::isfinite(hs.aimPointM) && hs.aimPointM >= 0 && hs.hullDownHitMult >= 0 &&
                  hs.hullDownHitMult <= 1;
        for (const UnitClass k : {UnitClass::Mbt, UnitClass::Ifv, UnitClass::Apc, UnitClass::Truck,
                                  UnitClass::Artillery, UnitClass::AirDefence}) {
            const VehicleSightHeight& v = hs.classM[static_cast<std::size_t>(k)];
            ok = ok && positive(v.sightM) && positive(v.hullM) && v.hullM <= v.sightM;
        }
        if (!ok)
            return "combat rules height_sight: every stance, ground vehicle sight_m and hull_m must be "
                   "finite and greater than 0, every hull_m at most its sight_m, aim_point_m finite and "
                   "not negative, and hull_down.hit_mult between 0 and 1";
    }
    return {};
}

std::optional<World> World::create(const WorldConfig& config, std::string* error) {
    std::string why = worldConfigError(config);
    if (!why.empty()) {
        if (error) *error = std::move(why);
        return std::nullopt;
    }
    return std::optional<World>(std::in_place, config);
}

World::World(const WorldConfig& config)
    : config_(config), configError_(worldConfigError(config)),
      rules_(config.data && config.data->combat ? &*config.data->combat : nullptr),
      gridHash_(config.grid ? config.grid->contentHash() : 0), rng_(config.seed) {
    replay_.seed = config.seed;
    replay_.dataHash = config.data ? config.data->contentHash() : 0;
    // engineers.md 1, 2.1 (#448): breaching is on when the breach block is loaded and its weapon is a weapons
    // row (an unknown id is the validator's error). Engineer units are those whose weapons list holds it.
    if (rules_ && rules_->breach.enabled)
        if (const auto w = config.data->weaponIndex(rules_->breach.weapon)) {
            const BreachRules& b = rules_->breach;
            breachWeapon_ = *w;
            engineerUnit_.assign(config.data->units.size(), 0);
            for (std::size_t u = 0; u < config.data->units.size(); ++u) {
                const auto& carried = config.data->units[u].weapons;
                engineerUnit_[u] = std::find(carried.begin(), carried.end(), *w) != carried.end();
            }
            breachBlast_.weapon = b.weapon;
            breachBlast_.innerM = b.innerM;
            breachBlast_.outerM = b.outerM;
            breachBlast_.suppRadiusM = b.suppRadiusM;
            breachBlast_.vehicleHitM = b.vehicleHitM;
            placeTicks_ = std::max<Tick>(1, secondsToTicks(b.placeS));
            fuseTicks_ = secondsToTicks(b.fuseS);
            giveUpTicks_ = secondsToTicks(b.giveUpS);
        }
    // buildings.md 19.6 (#295): buildings that can be ruined change grid cells, so the World reads its own
    // copy of the grid. engineers.md 7 (#448): so does a gap, so with breaching on the World always owns its
    // grid and never writes to one another World shares. Built before anything keeps a reference to the grid
    // (the path queue).
    // destruction.md 4 (#612), 5-7 (#613): so does every World with the destruction rules (a prop, a line, a
    // wood or the ground may change on any map), for the same reason.
    // wrecks.md 7 (#1335): so does every World with the hulks block enabled (a hulk lays its cells on it).
    if (config.grid &&
        ((config.buildings && !config.buildings->empty() && rules_ && rules_->buildingDamage.enabled()) ||
         breachOn() || (rules_ && rules_->destruction.enabled) || (rules_ && rules_->hulks.enabled))) {
        ownGrid_ = std::make_unique<GameplayGrid>(*config.grid);
        config_.grid = ownGrid_.get();
    }
    initDestruction(); // the props' starting states change the grid's cells: before the path queue reads them
    initPropOwners();  // indirect-fire.md 1.1 (#1212): after initProps (propAt_ or this table, never both)
    initHulks();       // wrecks.md 8 (#1335): after the grid ownership; no hulk exists yet
    if (config_.grid) paths_.emplace(*config_.grid, rules_);
    // indirect-fire.md 2: he.weapons rows by weapon index (ids resolved once; a row for an id the weapons
    // table does not have is the validator's error and is ignored here).
    if (rules_ && config.data) {
        heRuleOf_.assign(config.data->weapons.size(), kNoWeapon);
        for (std::uint32_t k = 0; k < rules_->he.weapons.size(); ++k)
            if (const auto w = config.data->weaponIndex(rules_->he.weapons[k].weapon);
                w && heRuleOf_[*w] == kNoWeapon)
                heRuleOf_[*w] = k;
        // combat.md 6.5: smoke.shells rows by weapon index, resolved the same way (#196).
        smokeShellOf_.assign(config.data->weapons.size(), kNoWeapon);
        for (std::uint32_t k = 0; k < rules_->smoke.shells.size(); ++k)
            if (const auto w = config.data->weaponIndex(rules_->smoke.shells[k].weapon);
                w && smokeShellOf_[*w] == kNoWeapon)
                smokeShellOf_[*w] = k;
        // weather.md 5.1: blast_dust.weapons rows by weapon index, resolved the same way (#939); none without
        // the block.
        dustOf_.assign(config.data->weapons.size(), kNoWeapon);
        for (std::uint32_t k = 0; k < rules_->blastDust.weapons.size(); ++k)
            if (const auto w = config.data->weaponIndex(rules_->blastDust.weapons[k].weapon);
                w && dustOf_[*w] == kNoWeapon)
                dustOf_[*w] = k;
        // vehicles.md 8.2: top-attack weapons by weapon index (an unknown id is the validator's error).
        topAttack_.assign(config.data->weapons.size(), 0);
        for (const auto& id : rules_->vehicleDamage.topAttackWeapons)
            if (const auto w = config.data->weaponIndex(id)) topAttack_[*w] = 1;
        // vehicles.md 8.6: the crew unit of each unit's faction (the first entry for a faction wins). What
        // the row must be is validator check 4b; here only what the spawn relies on: a crew is men on foot,
        // never a vehicle, and never itself an armoured target (infantry as a vehicle_damage.crew key would
        // make every dead crewman bail out in turn).
        crewUnitOf_.assign(config.data->units.size(), kNoUnitType);
        for (std::uint32_t u = 0; u < config.data->units.size(); ++u)
            for (const auto& [faction, id] : rules_->vehicleDamage.crewUnits) {
                if (faction != config.data->units[u].faction) continue;
                if (const auto c = config.data->unitIndex(id);
                    c && config.data->units[*c].unitClass == UnitClass::Infantry &&
                    !rules_->vehicleDamage.armoured(UnitClass::Infantry))
                    crewUnitOf_[u] = *c;
                break;
            }
        // vehicles.md 10.5: missiles.weapons rows by weapon index (an unknown id is the validator's error;
        // the first row for an id wins).
        if (rules_->missiles.enabled) {
            missileRuleOf_.assign(config.data->weapons.size(), kNoWeapon);
            for (std::uint32_t k = 0; k < rules_->missiles.weapons.size(); ++k)
                if (const auto w = config.data->weaponIndex(rules_->missiles.weapons[k].weapon);
                    w && missileRuleOf_[*w] == kNoWeapon)
                    missileRuleOf_[*w] = k;
            reactTicks_ = secondsToTicks(rules_->missiles.warningReactS); // 10.6 rule 2
        }
    }
    // combat.md 6.1: smoke.unit_overrides by unit index (an id the units table does not have is the
    // validator's error and is ignored here; the first entry for an id wins). 6.7: one layer cell per grid
    // cell.
    if (rules_ && config.data) {
        smokeOverride_.assign(config.data->units.size(), std::nullopt);
        for (const auto& [id, carrier] : rules_->smoke.unitOverrides)
            if (const auto u = config.data->unitIndex(id); u && !smokeOverride_[*u])
                smokeOverride_[*u] = carrier;
    }
    // arcs.md 2.1 (#928): arcs.turrets rows by unit index (an id the units table does not have, or one that
    // does not drive, is the validator's error and is ignored here; the first row for an id wins).
    if (rules_ && rules_->arcs.enabled && config.data) {
        turretOf_.assign(config.data->units.size(), kNoTurret);
        for (std::uint32_t k = 0; k < rules_->arcs.turrets.size(); ++k)
            if (const auto u = config.data->unitIndex(rules_->arcs.turrets[k].unit);
                u && config.data->units[*u].drives() && turretOf_[*u] == kNoTurret)
                turretOf_[*u] = k;
        // arcs.md 2.2, 2.3 (#929): teams by unit index with their directed weapons resolved to weapon
        // indexes, mortars by weapon index. An id the data does not have is the validator's error and is
        // ignored (the first row for an id wins).
        teamOf_.assign(config.data->units.size(), kNoTurret);
        teamWeapons_.assign(rules_->arcs.teams.size(), {});
        for (std::uint32_t k = 0; k < rules_->arcs.teams.size(); ++k) {
            const TeamArc& t = rules_->arcs.teams[k];
            if (const auto u = config.data->unitIndex(t.unit); u && teamOf_[*u] == kNoTurret) teamOf_[*u] = k;
            for (const std::string& id : t.weapons)
                if (const auto w = config.data->weaponIndex(id)) teamWeapons_[k].push_back(*w);
        }
        mortarOf_.assign(config.data->weapons.size(), kNoTurret);
        for (std::uint32_t k = 0; k < rules_->arcs.mortars.size(); ++k)
            if (const auto w = config.data->weaponIndex(rules_->arcs.mortars[k].weapon);
                w && mortarOf_[*w] == kNoTurret)
                mortarOf_[*w] = k;
    }
    // transport.md 3 (#400): seats by unit index (an id the units table does not have is the validator's
    // error and is ignored here; the first entry for an id wins).
    if (rules_ && config.data) {
        seatsOf_.assign(config.data->units.size(), 0);
        for (const auto& [id, n] : rules_->transport.seats)
            if (const auto u = config.data->unitIndex(id); u && seatsOf_[*u] == 0)
                seatsOf_[*u] = static_cast<std::uint32_t>(n);
    }
    // Formations (#104): WorldConfig::formations when set, else the data's table (worldConfigError() refused
    // a config with neither). The per-tick turn is capped at 0.5 rad as before; degrees become radians and a
    // cosine (the + and * only series of vehicles.md 4.6) here, once.
    if (config.formations)
        formations_ = *config.formations;
    else if (config.data && config.data->formations)
        formations_ = *config.data->formations;
    for (std::size_t f = 0; f < kFormationCount; ++f) {
        const FormationRow& r = formations_.rows[f];
        formationTurnStep_[f] = std::min(r.turnRateDegS * kRadiansPerDegree * kTickSeconds, Scalar(0.5));
        formationReslotCos_[f] = cosDegreesSeries(r.reslotDeg);
    }
    // combat.md 2.6 (#423): optics by unit index; 0 = not listed, the class value applies (an id the units
    // table does not have is checkOpticsUnits()'s error and is ignored here; the first entry for an id wins).
    if (rules_ && config.data && !rules_->optics.units.empty()) {
        opticsEye_.assign(config.data->units.size(), Scalar(0));
        opticsStill_.assign(config.data->units.size(), Scalar(0));
        for (const OpticsUnit& o : rules_->optics.units)
            if (const auto u = config.data->unitIndex(o.id); u && opticsEye_[*u] == 0) {
                opticsEye_[*u] = o.spotRangeM;
                if (o.stationaryPosture) opticsStill_[*u] = *o.stationaryPosture;
            }
    }
    if (rules_ && config.grid) {
        smokeLayer_.assign(std::size_t(config.grid->width()) * config.grid->height(), Scalar(0));
        if (rules_->blastDust.present) { // weather.md 5.2 (#939): dust(c) and seen(c)
            dustLayer_.assign(smokeLayer_.size(), Scalar(0));
            seenLayer_.assign(smokeLayer_.size(), Scalar(0));
        }
    }
    // formations.md 11.4: candidates are visited in tie order (nearest first, then lowest y, then lowest x),
    // which for a fixed `at` is the order of (dx^2 + dy^2, dy, dx).
    // formations.md 13.4 (#823): the under-fire search has its own list (radius 3 is not a prefix of radius
    // 8: (4, 1), distance^2 17, comes before (3, 3), 18).
    const auto buildOffsets = [](std::int32_t r, std::vector<CellXY>& out) {
        for (std::int32_t dy = -r; dy <= r; ++dy)
            for (std::int32_t dx = -r; dx <= r; ++dx)
                if (dx != 0 || dy != 0) out.push_back({dx, dy});
        std::sort(out.begin(), out.end(), [](CellXY a, CellXY b) {
            const std::int32_t da = a.x * a.x + a.y * a.y, db = b.x * b.x + b.y * b.y;
            if (da != db) return da < db;
            if (a.y != b.y) return a.y < b.y;
            return a.x < b.x;
        });
    };
    if (rules_ && rules_->takeCoverRadiusCells > 0) buildOffsets(rules_->takeCoverRadiusCells, coverOffsets_);
    if (rules_ && rules_->takeCoverUnderFireRadiusCells > 0)
        buildOffsets(rules_->takeCoverUnderFireRadiusCells, underFireOffsets_);
    if (rules_ && rules_->drills.enabled) { // #839: the casualty searches (drills.md 6), their own lists
        if (rules_->drills.casCrawlRadiusCells > 0)
            buildOffsets(rules_->drills.casCrawlRadiusCells, crawlOffsets_);
        if (rules_->drills.casDragRadiusCells > 0)
            buildOffsets(rules_->drills.casDragRadiusCells, dragOffsets_);
    }
    // formations.md 11.8 (#233): start zones. Hashed by their input (player, then points in file order), so
    // the hash does not depend on the grid; cells are derived from it with the grid's edge.
    if (config.sides && !config.sides->empty()) {
        hasZones_ = true;
        StateHasher zh;
        zh.add(static_cast<std::uint64_t>(config.sides->size()));
        for (const ScenarioSide& side : *config.sides) {
            zh.add(side.player);
            zh.add(static_cast<std::uint64_t>(side.startZone.size()));
            for (const MapPoint& p : side.startZone) {
                zh.add(p.x);
                zh.add(p.y);
            }
            if (!config.grid) continue;
            // polygonCells clips to a square edge; a non-square test grid keeps only its own cells.
            const GameplayGrid& g = *config.grid;
            ZoneSide z{side.player, polygonCells(side.startZone, std::max(g.width(), g.height()))};
            std::erase_if(z.cells, [&](CellXY c) { return !g.inBounds(c.x, c.y); });
            zones_.push_back(std::move(z));
        }
        zonesHash_ = zh.value();
        std::stable_sort(zones_.begin(), zones_.end(),
                         [](const ZoneSide& a, const ZoneSide& b) { return a.player < b.player; });
    }
    // buildings.md 3 (#225): static map data, built once; no rule reads it until the garrison order (S2).
    if (config.grid && config.buildings)
        buildings_ =
            BuildingTable::build(*config.buildings, *config.grid, rules_ ? &rules_->garrison : nullptr);
    initConstructions();  // #712 (construction.md 5.1), after the table
    initBuildingDamage(); // #295 (buildings.md 19.3, 19.10), after the table
    initFire();           // #1036 (building-fire.md 4, 9, 10), after the constructions and damage
    if (config.weather) weatherHash_ = config.weather->contentHash(); // #938
    if (config.crossing) {                                            // #1255 (crossing.md 4.2)
        crossingHash_ = config.crossing->contentHash();
        crossingWounded_.assign(config.crossing->wounded.size(), CrossingWoundedStatus{});
    }
    if (config.victory) {
        // scenarios.md 2: the starting owner sets the meter to +C (A), -C (B) or 0 (none).
        const VictoryConfig& v = *config.victory;
        victoryHash_ = v.contentHash();
        tickets_[0] = tickets_[1] = v.tickets;
        const auto c = static_cast<std::int32_t>(v.captureTicks);
        for (const VictoryPointConfig& p : v.points) {
            PointStatus st;
            if (p.owner && *p.owner == v.sideA) {
                st.owner = PointOwner::A;
                st.meter = c;
            } else if (p.owner && *p.owner == v.sideB) {
                st.owner = PointOwner::B;
                st.meter = -c;
            }
            points_.push_back(st);
        }
    }
}

void World::submit(const Command& cmd) {
    if (!configError_.empty()) return; // #96: an inert World takes no commands
    Command c = cmd;
    if (c.tick < tick_) c.tick = tick_;
    replay_.commands.push_back(c);
    // Keep pending commands in a fixed order: by tick, then submission order.
    // stable ordering is a determinism rule: no hash-map iteration, no pointers.
    auto it = std::upper_bound(pending_.begin(), pending_.end(), c,
                               [](const Command& a, const Command& b) { return a.tick < b.tick; });
    pending_.insert(it, c);
}

void World::step() {
    events_.clear();
    if (!configError_.empty()) return; // #96: an inert World never changes, its tick included
    // Order of a tick: combat.md section 5. Movement comes last, so shots resolve against the positions
    // at the start of the tick and "moved during the previous tick" is what spotting sees.
    fireSmokeReflexes(); // vehicles.md 10.6 rule 3: a warned crew's dischargers, before orders
    applyCommands();
    updateSmoke(); // step 1b (combat.md 6.7): before anything reads line of sight
    updateSpotting();
    updateCombat(); // steps 3-6: cooldowns, targets, shots, damage and suppression gains
    updateSuppression();
    updateDrills();  // step 7b (drills.md 7): after the suppression states and breaks, before movement
    updateCarries(); // crossing.md 5.3-5.4 (#1256): after the drag assignment, before movement
    noteCrushers();  // destruction.md 12 step 8: the crushers' cells before they move
    updateMovement();
    crushStep();           // then the props they entered
    ramStep();             // destruction-v2.md 8: a tank within reach of its approach cell queues its ram
    updateGarrisons();     // step 8a-c (buildings.md 11): exits, entries, reslots
    updateTransport();     // transport.md 10 step 8b-c: passengers ride, then the ramp step
    updateBreaches();      // engineers.md 10 step 8d: placing, before the take-cover step
    takeCoverAfterHalts(); // formations.md 11.2: after the door step, so a first entry is no halt
    const Tick eventTick = tick_;
    if (groundDirty_) { // destruction-v2.md 9, 12: one increment per tick with any ground offset change
        ++groundRev_;
        groundDirty_ = false;
    }
    ++tick_;
    updateVictory();  // steps 9-11 (scenarios.md 6) read the new tick()
    updateCrossing(); // crossing.md 4.2, in its place: a World has one or the other (worldConfigError())
    // destruction-v2.md 11.2: every event carries (tick, seq), its index in this step's list.
    for (std::size_t i = 0; i < events_.size(); ++i) {
        events_[i].tick = eventTick;
        events_[i].seq = static_cast<std::uint32_t>(i);
    }
}

void World::stepN(std::uint32_t ticks) {
    for (std::uint32_t i = 0; i < ticks; ++i)
        step();
}

void World::applyCommands() {
    std::size_t n = 0;
    while (n < pending_.size() && pending_[n].tick <= tick_) {
        apply(pending_[n]);
        ++n;
    }
    pending_.erase(pending_.begin(), pending_.begin() + static_cast<std::ptrdiff_t>(n));
}

void World::apply(const Command& cmd) {
    // #95: commands are a boundary (a player, an AI, a replay file, the network), so a Move's point is
    // checked here, before any rule below acts on the order: a refused one gets OrderDropped and changes
    // nothing (no breach cancelled, no dismount or exit started, pace and formation kept). An out-of-range
    // pace is still ignored silently first (orders.md 7), and a squad with no living member has no one to
    // show the event at (orders.md 5, "as Move"): silent too.
    if (cmd.type == CommandType::Move && cmd.squad < squads_.size() &&
        squads_[cmd.squad].owner == cmd.player && static_cast<std::size_t>(cmd.pace) < kMovePaceCount &&
        !moveTargetUsable(squads_[cmd.squad], cmd.target)) {
        if (hasLivingMember(squads_[cmd.squad])) dropOrder(cmd);
        return;
    }
    // orders.md 6.2 (#121): the broken filter runs after the ownership check and before every other rule.
    switch (brokenFilter(cmd)) {
    case BrokenOrder::Pass:
        break;
    case BrokenOrder::Drop:
        return dropOrder(cmd);
    case BrokenOrder::Run: { // a Move that keeps the squad running: always fast (6.2), and a run
        Command run = cmd;
        run.pace = MovePace::Fast;
        return applyFiltered(run);
    }
    }
    applyFiltered(cmd);
}

void World::applyFiltered(const Command& cmd) {
    // transport.md 4.3 (#400): orders to a squad that is mounting, aboard or dismounting.
    if (transportOrder(cmd)) return;
    // engineers.md 4.1 (#448): these orders cancel a running breach (no event, no charge spent) and then run
    // as built, refused or not; a command ignored for an out-of-range pace changes nothing. SetFireMode,
    // Engage, Smoke and the rest leave the breach running. A charge already placed is nobody's to recall.
    if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player &&
        (squads_[cmd.squad].breachState != BreachState::None ||
         squads_[cmd.squad].ramState == RamState::Approaching))
        switch (cmd.type) {
        case CommandType::Move:
        case CommandType::Garrison:
        case CommandType::Mount:
        case CommandType::Breach:
        case CommandType::Ram:
            if (static_cast<std::size_t>(cmd.pace) >= kMovePaceCount) break;
            [[fallthrough]];
        case CommandType::FallBack:
        case CommandType::Stop:
        case CommandType::Face:
            cancelBreach(squads_[cmd.squad]);
            cancelRam(squads_[cmd.squad]); // destruction-v2.md 8: a ram being driven; a Landing one stays
            break;
        default:
            break;
        }
    switch (cmd.type) {
    case CommandType::SpawnSquad: {
        // A unit type the data does not have is ignored, like an order for another player's squad. So is a
        // centre that is not finite (#95): it would give every man a non-finite position.
        if (!std::isfinite(cmd.target.x) || !std::isfinite(cmd.target.y)) break;
        // #96: so is a count above kMaxSquadSize (a unit row's size is within it: worldConfigError()), and a
        // spawn that would pass kMaxSoldiers or kMaxSquads. Ignored whole, never clamped.
        const std::size_t before = squads_.size();
        if (cmd.unitType == kNoUnitType) {
            if (cmd.count <= std::uint32_t(kMaxSquadSize) && spawnFits(cmd.count))
                spawnSquad(cmd.player, cmd.target, cmd.count, kNoUnitType, spawnHeading(cmd.heading));
        } else if (config_.data && cmd.unitType < config_.data->units.size()) {
            const auto size = std::uint32_t(config_.data->units[cmd.unitType].size);
            if (spawnFits(size))
                spawnSquad(cmd.player, cmd.target, size, cmd.unitType, spawnHeading(cmd.heading));
        }
        // crossing.md 5.1 (#1256): the new squad's last `wounded` members spawn wounded, carry on.
        if (cmd.wounded > 0 && squads_.size() > before) spawnWounded(std::uint32_t(before), cmd.wounded);
        break;
    }
    case CommandType::Move:
        // orders.md 7: an out-of-range pace is ignored silently, like an unknown unit type. The pace is the
        // player's choice and sticks even if orderMove() then halts the squad (no path: MoveFailed); it only
        // matters once the squad moves, and the next Move sets it again.
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player &&
            static_cast<std::size_t>(cmd.pace) < kMovePaceCount) {
            Squad& s = squads_[cmd.squad];
            if (hasImmobilised(s)) return dropOrder(cmd); // vehicles.md 8.5
            s.hasFinalHeading = false; // orders.md 5.1: set again below, only if this Move carries one
            if (hasInside(s)) {        // buildings.md 6.4: out first, then the Move
                endMission(s, true);
                startExit(cmd.squad, ExitOrder::Move, cmd.target, cmd.pace, cmd.formation);
                break;
            }
            cancelApproach(s);
            squads_[cmd.squad].pace = cmd.pace;
            // orders.md 6: a Move ends a fall-back; 6.2: but a broken squad's Move is a run (the filter made
            // it fast).
            squads_[cmd.squad].fallingBack = s.broken;
            endMission(squads_[cmd.squad], true); // indirect-fire.md 3.1: the tube moved
            orderMove(cmd.squad, cmd.target, cmd.formation);
            // arcs.md 4.2: an accepted Move puts the guard back to hull, and a final heading then sets it to
            // that. An unusable point (apply()) and an immobilised vehicle (above) returned before reaching
            // here, guard untouched; a move that orderMove() halted at once (no way: MoveFailed, the squad
            // left where it stands) leaves it too, like the final heading. A path that fails later, in the
            // path queue, fails an accepted move: the guard was already reset.
            // orders.md 5.1 (#910): kept only while the move is under way (no path = MoveFailed halted it).
            if (s.moving) {
                resetGuard(s);
                if (const auto fh = unitHeading(cmd.finalHeading)) {
                    s.hasFinalHeading = true;
                    s.finalHeading = *fh;
                    for (const auto m : s.members)
                        if (hp_[m] > 0 && isTurret(m))
                            setGuard(m, soldierPosition(m), soldierPosition(m) + *fh);
                }
            }
        }
        break;
    case CommandType::Stop:
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player) {
            // buildings.md 6.4: a garrison is already "in cover" (no effect, no event); an exiting squad
            // stores the Stop (it halts by the door once out).
            const GarrisonState g = squads_[cmd.squad].garrisonState;
            if (g == GarrisonState::Entering || g == GarrisonState::Garrisoned) break;
            if (g == GarrisonState::Exiting) {
                startExit(cmd.squad, ExitOrder::Stop, {}, MovePace::Normal, Formation::Auto);
                break;
            }
            // orders.md 4.3: the player's Stop clears the focus. A contact halt (3 rule 4, "as if it got
            // Stop") calls stopSquad() only and keeps it: a careful squad halts to fight what it was told to
            // engage (lead ruling, #119).
            squads_[cmd.squad].focusSquad = kNoSquad;
            endMission(squads_[cmd.squad], false); // indirect-fire.md 3.1: ranging kept
            stopSquad(cmd.squad);
        }
        break;
    case CommandType::SetFireMode: // orders.md 4: the focus is kept (hold fire pauses it)
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player &&
            static_cast<std::size_t>(cmd.fireMode) < kFireModeCount)
            squads_[cmd.squad].fireMode = cmd.fireMode;
        break;
    case CommandType::SetScreen: // drills.md 5: stored even while broken or without smoke
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player)
            squads_[cmd.squad].screenMoves = cmd.on;
        break;
    case CommandType::SetCarry: // crossing.md 5.2: as SetScreen; off drops the carries in updateCarries()
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player)
            squads_[cmd.squad].carry = cmd.on;
        break;
    case CommandType::Engage:
        // orders.md 4.3: the target must be another player's squad with a living member, else OrderDropped.
        // It need not be spotted: the focus applies once it is.
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player) {
            const std::uint32_t t = cmd.targetSquad;
            if (t >= squads_.size() || squads_[t].owner == cmd.player || !hasLivingMember(squads_[t])) {
                dropOrder(cmd);
                break;
            }
            squads_[cmd.squad].focusSquad = t;
            squads_[cmd.squad].fireMode = FireMode::FireAtWill;
        }
        break;
    case CommandType::Face:
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player) {
            if (hasImmobilised(squads_[cmd.squad])) return dropOrder(cmd); // vehicles.md 8.5
            orderFace(cmd);
        }
        break;
    case CommandType::FallBack:
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player) {
            if (hasImmobilised(squads_[cmd.squad])) return dropOrder(cmd); // vehicles.md 8.5
            endMission(squads_[cmd.squad], true);                          // indirect-fire.md 3.1
            resetGuard(squads_[cmd.squad]);                                // arcs.md 4.2
            orderFallBack(cmd);
        }
        break;
    // buildings.md 6.4: no mortars under a roof, no grenades from windows (while any member is inside).
    case CommandType::FireMission:
        // combat.md 6.5: an out-of-range shell is ignored silently, like an out-of-range pace.
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player &&
            static_cast<std::size_t>(cmd.shell) < kShellCount) {
            if (hasInside(squads_[cmd.squad])) return dropOrder(cmd);
            orderFireMission(cmd);
        }
        break;
    case CommandType::Smoke:
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player) {
            if (hasInside(squads_[cmd.squad])) return dropOrder(cmd);
            orderSmoke(cmd);
        }
        break;
    case CommandType::Garrison:
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player) orderGarrison(cmd);
        break;
    case CommandType::Mount: // transport.md 4.1
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player) orderMount(cmd);
        break;
    case CommandType::Dismount: // transport.md 4.2
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player) orderDismount(cmd);
        break;
    case CommandType::Breach: // engineers.md 4
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player) orderBreach(cmd);
        break;
    case CommandType::Ram: // destruction-v2.md 8
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player) orderRam(cmd);
        break;
    }
}

// orders.md 6.2 (#121): the one place that decides what a broken squad's player orders do. Rule B (the
// recommended default, pending the PO's taste call): FallBack, SetFireMode and a Move that does not go toward
// the threat pass (the Move as a run); Stop, Engage and Face are dropped, and so is a Move toward the threat.
// Rule A (drop every order) or rule C (obey every order) is a change of this function alone: A returns Drop
// for every type in the switch that is not already refused elsewhere, C returns Pass everywhere. Orders that
// refuse a broken squad themselves (Garrison, Mount, Breach, Smoke, FireMission) are not listed, and
// Dismount and SpawnSquad do not concern it. Silent cases stay silent: another player's squad, a squad with
// no living member, an out-of-range pace (orders.md 7) and a Move with an unusable point (apply() refused
// that one first).
World::BrokenOrder World::brokenFilter(const Command& cmd) const {
    if (cmd.squad >= squads_.size()) return BrokenOrder::Pass;
    const Squad& s = squads_[cmd.squad];
    if (!s.broken || s.owner != cmd.player || !rules_) return BrokenOrder::Pass;
    const std::optional<Vec2> centroid = centroidOf(s);
    if (!centroid) return BrokenOrder::Pass;
    switch (cmd.type) {
    case CommandType::Move: {
        if (static_cast<std::size_t>(cmd.pace) >= kMovePaceCount) return BrokenOrder::Pass;
        // Toward the threat: strictly closer to it than the centroid is.
        const bool toward =
            s.hasRunFrom && lengthSq(cmd.target - s.runFrom) < lengthSq(*centroid - s.runFrom);
        return toward ? BrokenOrder::Drop : BrokenOrder::Run;
    }
    case CommandType::Stop:
    case CommandType::Engage:
    case CommandType::Face:
        return BrokenOrder::Drop;
    default: // FallBack, SetFireMode, and the orders that decide for themselves
        return BrokenOrder::Pass;
    }
}

// orders.md 5. Validity first (OrderDropped): a finite point inside the map (any finite point without a
// grid) more than arriveRadius from the leader, and not for a wheeled vehicle that arcs.turrets does not list
// (a listed one takes the order and only its gun turns, arcs.md 4.2: the guard is set and nothing else
// changes). Then the squad halts where it
// stands (Stop's halt: a fall-back ends, a vehicle starts braking) and turns:
// - a tracked vehicle (a chassis with no minimum turn radius pivots in place; mobility.csv gives the
//   tracked row radius 0 and the wheeled row a radius above 0, #97) yaws toward P in moveOne() until it
//   faces it;
// - anything else re-slots on foot: the leader's position becomes the destination and the heading points at
//   P. updateFormations() only turns the heading while the leader is more than arriveRadius from the
//   destination, so it stays as set while the followers walk to their new slots; the walk ends as a halt,
//   so the men take cover against the new facing (formations.md 11.2 rule 1, 11.5). No path: the leader
//   does not move, and blockedStep() keeps followers out of walls as on any move.
void World::orderFace(const Command& cmd) {
    Squad& s = squads_[cmd.squad];
    refreshLeader(s);
    if (s.leader == kNoSoldier) return; // nobody left to turn: ignored, like a Move
    const Vec2 p = cmd.target;
    const Vec2 lead = soldierPosition(s.leader);
    // A non-finite point, or one so far off that the squared distance overflows, gives a non-finite dSq.
    const Scalar dSq = lengthSq(p - lead);
    bool valid = std::isfinite(dSq) && dSq > config_.arriveRadius * config_.arriveRadius && onMap(p);
    const std::optional<ChassisParams> chassis = chassisFor(s.leader);
    // arcs.md 4.2: a wheeled vehicle cannot pivot, but a listed one takes the order: only its gun turns.
    const bool gunOnly = chassis && chassis->minTurnRadius > 0 && isTurret(s.leader);
    if (valid && chassis && chassis->minTurnRadius > 0 && !gunOnly) valid = false; // wheeled: cannot pivot
    // buildings.md 6.4: an exiting squad cannot turn; a garrison (Entering, Garrisoned) turns its windows:
    // Q = the point, reslot now (6.3).
    if (valid && s.garrisonState == GarrisonState::Exiting) valid = false;
    if (!valid) return dropOrder(cmd);
    // arcs.md 4.2: the guard is the bearing from each listed vehicle to P (a world bearing, not "left of the
    // hull"). A wheeled one is done: no halt, no pivot, `moving` unchanged. A squad is one unit type
    // (spawnSquad() takes a single unitType and gives every member its weapons), so every member is listed
    // when the leader is: no squad mixes listed and unlisted vehicles. A vehicle squad is never garrisoned
    // or exiting (those states are infantry's), so this loop does not meet them.
    for (const auto m : s.members)
        if (hp_[m] > 0 && isTurret(m)) setGuard(m, soldierPosition(m), p);
    if (gunOnly) return;
    if (hasInside(s)) {
        s.coverThreat = p;
        s.hasCoverThreat = true;
        return reslot(cmd.squad);
    }
    stopSquad(cmd.squad);
    s.heading = (p - lead) * (Scalar(1) / std::sqrt(dSq));
    if (chassis) {
        facing_[s.leader] = 1;
        faceX_[s.leader] = p.x;
        faceY_[s.leader] = p.y;
        return;
    }
    releaseCover(s); // formations.md 11.5
    s.destination = lead;
    s.moving = true;
    s.pace = MovePace::Normal;
}

// orders.md 6: run fallback_m (the broken fall-back's distance) from the centroid directly away from the
// threat, as a Move in the current formation at pace fast, with the focus cleared. Threat rule 2 (the
// nearest spotted enemy ground soldier); with none, or one exactly on the centroid, away from the heading.
// Rule 1 (fallBackThreat()) is the most suppressed member's lastThreat. orderMove() clamps the destination
// into the map and paths it; if that fails (MoveFailed), stopSquad() clears fallingBack again.
void World::orderFallBack(const Command& cmd) {
    Squad& s = squads_[cmd.squad];
    const std::optional<Vec2> centroid = centroidOf(s);
    if (!centroid) return; // nobody left to run
    if (!rules_) return dropOrder(cmd);
    const Vec2 point = fallBackPoint(s, *centroid, fallBackThreat(s));
    if (hasInside(s)) // buildings.md 6.4: out first; the run's point is fixed now
        return startExit(cmd.squad, ExitOrder::FallBack, clampToMap(point), MovePace::Fast, s.formation);
    cancelApproach(s);
    s.pace = MovePace::Fast;
    s.focusSquad = kNoSquad;
    s.fallingBack = true;
    s.hasFinalHeading = false; // orders.md 5.1
    orderMove(cmd.squad, point, s.formation);
}

// orders.md 6 threat rule 1: the lastThreat of the living member with the highest suppression value that has
// one (ties: the lower index); while broken, the runFrom the squad broke from (6.2) comes first. nullopt if
// none: the caller falls to rule 2.
std::optional<Vec2> World::fallBackThreat(const Squad& s) const {
    if (s.broken && s.hasRunFrom) return s.runFrom;
    std::uint32_t top = kNoSoldier;
    for (const auto m : s.members)
        if (hp_[m] > 0 && hasThreat_[m] && (top == kNoSoldier || supp_[m] > supp_[top])) top = m;
    if (top == kNoSoldier) return std::nullopt;
    return Vec2{threatX_[top], threatY_[top]};
}

Vec2 World::fallBackPoint(const Squad& s, Vec2 centroid, std::optional<Vec2> threat) const {
    Vec2 away = s.heading * Scalar(-1);
    if (!threat)
        if (const std::uint32_t t = nearestSpottedEnemy(s.owner, centroid); t != kNoSoldier)
            threat = soldierPosition(t);
    if (threat) {
        const Vec2 d = centroid - *threat;
        if (const Scalar len = length(d); len > 0) away = d * (Scalar(1) / len);
    }
    return centroid + away * rules_->suppression.fallbackM;
}

std::optional<Vec2> World::centroidOf(const Squad& s) const {
    Vec2 sum{};
    std::uint32_t count = 0;
    for (const auto m : s.members)
        if (hp_[m] > 0) {
            sum = sum + soldierPosition(m);
            ++count;
        }
    if (count == 0) return std::nullopt;
    return sum * (Scalar(1) / static_cast<Scalar>(count));
}

std::uint32_t World::nearestSpottedEnemy(PlayerId side, Vec2 from) const {
    std::uint32_t near = kNoSoldier;
    Scalar nearSq = 0;
    for (std::uint32_t j = 0; j < posX_.size(); ++j) {
        if (owner_[j] == side || hp_[j] <= 0 || rules_->classSight(classOf(j)).air || !spottedBy(side, j))
            continue;
        const Scalar dSq = lengthSq(soldierPosition(j) - from);
        if (near == kNoSoldier || dSq < nearSq) {
            near = j;
            nearSq = dSq;
        }
    }
    return near;
}

bool World::hasLivingMember(const Squad& s) const {
    return std::any_of(s.members.begin(), s.members.end(), [&](std::uint32_t m) { return hp_[m] > 0; });
}

bool World::onMap(Vec2 p) const {
    if (!std::isfinite(p.x) || !std::isfinite(p.y)) return false;
    if (!config_.grid) return true;
    return p.x >= 0 && p.y >= 0 && p.x < static_cast<Scalar>(config_.grid->width()) * kCellSizeM &&
           p.y < static_cast<Scalar>(config_.grid->height()) * kCellSizeM;
}

bool World::moveTargetUsable(const Squad& s, Vec2 target) const {
    if (!std::isfinite(target.x) || !std::isfinite(target.y)) return false;
    // assignSlots() turns the formation toward the target before orderMove() clamps it: a finite point so far
    // off that the squared distance overflows would give a zero-length direction as the squad's heading.
    // The leader orderMove() will use (refreshLeader()'s rule, read-only): the current one while he lives,
    // else the first living member in member order.
    std::uint32_t lead = s.leader != kNoSoldier && hp_[s.leader] > 0 ? s.leader : kNoSoldier;
    for (std::size_t k = 0; lead == kNoSoldier && k < s.members.size(); ++k)
        if (hp_[s.members[k]] > 0) lead = s.members[k];
    return lead == kNoSoldier || std::isfinite(lengthSq(target - soldierPosition(lead)));
}

void World::dropOrder(const Command& cmd) {
    events_.push_back({.type = CombatEventType::OrderDropped,
                       .shooter = kNoSoldier,
                       .target = kNoSoldier,
                       .weapon = kNoWeapon,
                       .squad = cmd.squad,
                       .order = cmd.type});
}

const PaceRule* World::paceRule(const Squad& s) const {
    if (!rules_) return nullptr;
    // orders.md 6.2: a broken squad moves by the Fast rule, read here, not stored: the break's own run leaves
    // Squad::pace as ordered (only a player's Move while broken sets it, to Fast).
    return &movePace(s, s.pace);
}

const PaceRule& World::movePace(const Squad& s, MovePace pace) const {
    return rules_->pace(s.broken ? MovePace::Fast : pace);
}

void World::stopSquad(std::uint32_t squadIndex) {
    Squad& s = squads_[squadIndex];
    cancelApproach(s); // buildings.md 4, 16: any halt (Stop, Face, FireMission, MoveFailed, contact) ends it
    cancelMount(s);    // transport.md 4.1: the same for a mount's approach (#400)
    // engineers.md 4 (#448): a breach still Approaching whose move fails or is halted by anything but
    // arriving (MoveFailed, a contact halt) is dropped. Orders that halt the squad cancelled it before they
    // got here (4.1, no event), and a Placing squad's halt is the rest of the squad waiting.
    if (s.breachState == BreachState::Approaching) {
        cancelBreach(s);
        dropSquadOrder(squadIndex, CommandType::Breach);
    }
    // destruction-v2.md 8: a ram still Approaching whose move fails or is halted by anything but reaching A
    // (MoveFailed, a contact halt) is dropped; the orders that halt the squad cancelled it before, with no
    // event.
    if (s.ramState == RamState::Approaching) {
        cancelRam(s);
        dropSquadOrder(squadIndex, CommandType::Ram);
    }
    if (s.moving) markHalt(s); // indirect-fire.md 3.2: a real halt (lead ruling #186); arcs.md 5.2, 6
    s.packUntil = 0; // arcs.md 5.4: a Stop (or any halt) during the wait ends it where the squad stands
    s.moving = false;
    s.hasFinalHeading = false; // orders.md 5.1: a halt that is not an arrival drops the final heading
    s.reactUntil = 0;          // drills.md 3: the move is over, so is the reaction
    s.boundPhase = 0;          // drills.md 4: and the bounding (a halted squad takes cover, 11.2)
    s.fallingBack = false;     // orders.md 6: the run ends with the move
    halted_[squadIndex] = 1; // formations.md 11.2: every halt (Stop, rally, MoveFailed, contact) takes cover
    for (const auto m : s.members)
        facing_[m] = 0; // a Stop also ends a vehicle's Face pivot (orders.md 5)
    if (s.pathTicket != 0) paths_->cancel(s.pathTicket);
    s.pathTicket = 0;
    s.path.clear();
    s.pathNext = 0;
    clearManoeuvre(s);
    holdGoals(squadIndex);
}

// vehicles.md 9.7, 9.11: a new order or a halt drops a manoeuvre under way and the count of blocks. Every
// new path comes from an order (orderMove() is the one place a path is asked for), so the count also starts
// again with each new path. The vehicle keeps its speed (negative if it was reversing); moveOne() brakes
// that off.
void World::clearManoeuvre(Squad& s) {
    s.manoeuvre = VehicleManoeuvre::None;
    s.manoeuvreDir = -1;
    s.manoeuvreSide = 1;
    s.manoeuvreLeft = 0;
    s.manoeuvreLegs = 0;
    s.backoffs = 0;
}

void World::holdGoals(std::uint32_t squadIndex) {
    for (auto m : squads_[squadIndex].members) {
        const Vec2 rest = restPoint(m);
        goalX_[m] = rest.x;
        goalY_[m] = rest.y;
    }
}

// A vehicle cannot stop dead: its rest point is where it comes to rest under full braking. stepVehicle()
// halts half an arrive radius short of a goal, so the point is that far on.
Vec2 World::restPoint(std::uint32_t i) const {
    Vec2 rest = soldierPosition(i);
    if (const auto chassis = chassisFor(i); chassis && speed_[i] > 0)
        rest = rest + soldierHeading(i) *
                          (stoppingDistance(speed_[i], *chassis) + config_.vehicleArriveRadius * Scalar(0.5));
    return rest;
}

// #96: one more squad of `count` soldiers stays within kMaxSquads and kMaxSoldiers (world.h's invariant).
// Written so that nothing can wrap, whatever the counts.
bool World::spawnFits(std::uint32_t count) const {
    const std::size_t soldiers = posX_.size();
    return squads_.size() < kMaxSquads && soldiers <= kMaxSoldiers && count <= kMaxSoldiers - soldiers;
}

// Typed squads take hp and weapons from the unit row. Everyone carries the first weapon; each further
// weapon goes to one of the last members (a 9-man squad with rifle;lmg is 8 rifles and 1 LMG). A
// one-crew vehicle uses only its first (main) weapon for now.
void World::spawnSquad(PlayerId player, Vec2 centre, std::uint32_t count, std::uint32_t unitType,
                       Vec2 heading, bool stacked) {
    const UnitDef* def = unitType == kNoUnitType ? nullptr : &config_.data->units[unitType];
    const std::size_t nWeapons = def ? def->weapons.size() : 0;
    const std::uint32_t extras =
        nWeapons > 1 && count > 1 ? std::min<std::uint32_t>(std::uint32_t(nWeapons - 1), count - 1) : 0;
    Squad squad;
    squad.owner = player;
    squad.heading = heading; // vehicles.md 10.7: formation slots and vehicle hulls face it from tick 0
    squad.destination = centre;
    squad.setUpTick = tick_; // indirect-fire.md 3.2: spawn counts as a halt
    // arcs.md 6: a listed mortar squad is laid along its spawn heading (the tube is its leader, who is placed
    // below; only the bearing matters here).
    if (def && !def->weapons.empty() && def->weapons.front() < mortarOf_.size() &&
        mortarOf_[def->weapons.front()] != kNoTurret) {
        const HeWeaponRule* he = heRule(def->weapons.front());
        if (he && he->delivery == HeDelivery::Indirect) {
            squad.hasLay = true;
            squad.lay = heading;
        }
    }
    // combat.md 6.1: smoke from the unit type, its override first, then its class; generic spawns carry none.
    if (def && rules_) {
        const SmokeCarrier carrier = smokeOverride_[unitType]
                                         ? *smokeOverride_[unitType]
                                         : rules_->smoke.carriers[static_cast<std::size_t>(def->unitClass)];
        squad.smokeSource = carrier.source;
        squad.smokeCharges = static_cast<std::uint32_t>(carrier.charges); // 0..20 (the loader checks)
    }
    // engineers.md 1: an engineer squad (its unit carries breach.weapon) starts with breach.charges.
    const bool engineers = def && breachOn() && engineerUnit_[unitType];
    if (engineers) squad.breachCharges = static_cast<std::uint32_t>(rules_->breach.charges);
    // destruction-v2.md 7.2 (#850): a typed infantry or engineer squad carries
    // destruction_v2.grenade.per_squad.
    if (def && grenadeOn()) {
        const auto& carriers = rules_->destructionV2.grenade.carriers;
        if (std::find(carriers.begin(), carriers.end(), def->unitClass) != carriers.end())
            squad.grenades = static_cast<std::uint32_t>(rules_->destructionV2.grenade.perSquad);
    }
    squad.leader = count > 0 ? static_cast<std::uint32_t>(posX_.size()) : kNoSoldier;
    const auto squadIndex = static_cast<std::uint32_t>(squads_.size());
    for (std::uint32_t i = 0; i < count; ++i) {
        // Small seeded jitter so squads don't spawn on a perfect grid. A stacked spawn draws nothing.
        const Scalar jx = stacked ? Scalar(0) : (rng_.unit() - Scalar(0.5)) * Scalar(2.0);
        const Scalar jy = stacked ? Scalar(0) : (rng_.unit() - Scalar(0.5)) * Scalar(2.0);
        const auto idx = static_cast<std::uint32_t>(posX_.size());
        squad.members.push_back(idx);
        // Spawn in the squad's default formation, leader on `centre`; a stacked one all on `centre`.
        const Vec2 slot = stacked ? centre
                                  : centre + toWorld(formationOffset(squad.formation, i, formationRow(squad)),
                                                     squad.heading);
        posX_.push_back(slot.x + jx);
        posY_.push_back(slot.y + jy);
        goalX_.push_back(slot.x + jx);
        goalY_.push_back(slot.y + jy);
        headX_.push_back(squad.heading.x);
        headY_.push_back(squad.heading.y);
        speed_.push_back(0);
        faceX_.push_back(0);
        faceY_.push_back(0);
        facing_.push_back(0);
        drives_.push_back(def && def->drives() ? 1 : 0);
        gunX_.push_back(squad.heading.x); // arcs.md 4.1: the gun starts on the spawn heading, guard hull
        gunY_.push_back(squad.heading.y);
        guardX_.push_back(0);
        guardY_.push_back(0);
        guardMode_.push_back(0);
        side_.push_back(i % 2 == 0 && i != 0 ? 1 : 0); // formations.md 3.3: odd k right (0), even k left (1)
        wounded_.push_back(0);
        dragging_.push_back(kNoSoldier);
        draggedBy_.push_back(kNoSoldier);
        bearing_.push_back(kNoSoldier); // #1256
        carriedBy_.push_back(kNoSoldier);
        carryPhase_.push_back(0);
        carryTick_.push_back(0);
        owner_.push_back(player);
        squadOf_.push_back(squadIndex);
        unitType_.push_back(unitType);
        hp_.push_back(def ? def->hp : Scalar(1));
        std::uint32_t weapon = kNoWeapon;
        if (nWeapons > 0)
            weapon = i + extras >= count ? def->weapons[1 + (i + extras - count)] : def->weapons[0];
        // engineers.md 8 (#448): the member the list gives the charge carries the unit's first weapon and
        // fires it (every sapper is a rifleman); the charges are the squad's, not his.
        if (engineers && weapon == breachWeapon_) weapon = def->weapons[0];
        weapon_.push_back(weapon);
        cooldown_.push_back(0);
        target_.push_back(kNoTarget);
        lastShotTick_.push_back(kNeverTick);
        lastShotSquad_.push_back(kNoSquad);
        grenadeReady_.push_back(0); // #850: hashed and saved only with the destruction_v2 sections
        climbs_.emplace_back();
        moved_.push_back(0);
        blocked_.push_back(0);
        supp_.push_back(0);
        suppState_.push_back(static_cast<std::uint8_t>(SuppressionState::None));
        lastSuppressedTick_.push_back(kNeverTick);
        threatX_.push_back(0);
        threatY_.push_back(0);
        hasThreat_.push_back(0);
        coverX_.push_back(0);
        coverY_.push_back(0);
        hasCover_.push_back(0);
        slotBuilding_.push_back(kNoBuilding);
        slotX_.push_back(0);
        slotY_.push_back(0);
        slotFloor_.push_back(0);
        aboard_.push_back(kNoSquad);
        pendingDamage_.push_back(0);
        lastHitBy_.push_back(kNoTarget);
        lastHitWeapon_.push_back(kNoWeapon);
        vdMarks_.push_back(0);
        vdMarkContact_.push_back({});
        vdPenContact_.push_back({});
        immobilised_.push_back(0);
        disarmed_.push_back(0);
        shakenUntil_.push_back(0);
        pendingSupp_.push_back(0);
        pendingHasThreat_.push_back(0);
        pendingThreatX_.push_back(0);
        pendingThreatY_.push_back(0);
        speedFactor_.push_back(Scalar(1));
        spotSignature_.push_back(0);
    }
    squads_.push_back(std::move(squad));
    halted_.push_back(0);
    if (spottedUntil_.size() <= player) spottedUntil_.resize(std::size_t(player) + 1);
    for (auto& row : spottedUntil_)
        row.resize(posX_.size(), kNeverTick);
}

namespace {
// Map polygons are rasterised by cell centre. An odd-metre facade can extend a metre into a
// passable neighbour. Keep a body's centre clear of the actual face there without changing
// the cost grid, the door cells, or the ownership of damaged buildings.
constexpr Scalar kFootRoom = Scalar(0.32);

struct Clearance {
    bool nearHouse = false;
    Scalar room = kFootRoom;
    Vec2 out{};
};

Clearance footRoom(const World& world, const BuildingTable& buildings, Vec2 p) {
    Clearance result;
    if (world.buildingCount() == 0) return result;
    const CellXY c = cellOf(p);
    if (!buildings.nearFacade(c)) return result;
    std::uint32_t last = kNoBuilding;
    for (int y = c.y - 1; y <= c.y + 1; ++y)
        for (int x = c.x - 1; x <= c.x + 1; ++x) {
            const auto b = world.buildingAt({x, y});
            // Only extend an existing foot blocker. Ruins and grids configured with
            // traversable buildings keep their own passability.
            if (!b || *b == last || world.grid()->passable(x, y, Mobility::Foot) || !world.buildingFloors(*b))
                continue;
            last = *b;
            const auto& info = world.buildingInfo(*b);
            const auto f = nearestFace(info, p);
            if (f == kNoFace) continue;
            const auto& face = info.faces[f];
            const Vec2 edge = face.b - face.a;
            const Scalar sq = lengthSq(edge);
            if (!(sq > 0)) continue;
            const Scalar t = std::clamp(dot(p - face.a, edge) / sq, Scalar(0), Scalar(1));
            const Vec2 delta = p - (face.a + edge * t);
            // At an exterior corner a point beyond an endpoint can be behind the extended
            // line of one face. Use the distance to the endpoint in that case.
            const Scalar distance = length(delta);
            const bool interior = t > 0 && t < 1 && dot(delta, info.faceNormal[f]) < 0;
            const Scalar room = interior ? -distance : distance;
            if (room < kCellSizeM) result.nearHouse = true;
            if (room < result.room) {
                result.room = room;
                result.out = interior || distance == 0 ? info.faceNormal[f] : delta * (Scalar(1) / distance);
            }
        }
    return result;
}

// Use the same adjustment for the order preview, final destination and intermediate grid centres.
Vec2 outsideFacade(const World& world, const BuildingTable& buildings, Vec2 goal) {
    const auto clearance = footRoom(world, buildings, goal);
    if (clearance.room >= kFootRoom) return goal;
    const Vec2 p = goal + clearance.out * (kFootRoom - clearance.room);
    return cellOf(p) == cellOf(goal) ? p : goal;
}

// A follower aims several metres ahead. Narrow the formation while its route crosses a
// straight engineered cut, then release each man independently once his body clears the far
// lip. No reservation or new save state. A differently oriented gap or a blocked approach
// leaves the normal path and breadcrumb rules in charge.
struct RouteCut {
    Vec2 forward, centre;
    Scalar lo, hi;
};

constexpr Scalar kCutLip = kCellSizeM / 2 + kFootRoom;
constexpr Scalar kCutApproach = 12 * kCellSizeM;

// A gate has wall ends on both sides of one to three walkable cells.
// The centre and width use the same frame as an engineered cut.
std::optional<RouteCut> wallGateAt(const GameplayGrid& grid, CellXY c, Vec2 forward) {
    const Vec2 across{forward.y, -forward.x};
    const auto edge = [&](int side) {
        for (int i = 1; i <= 3; ++i) {
            const int x = c.x + int(across.x) * side * i;
            const int y = c.y + int(across.y) * side * i;
            if (!grid.inBounds(x, y)) break;
            const auto feature = grid.featureAt(x, y);
            if (feature == Feature::Wall) return i;
            if (feature != Feature::None || !grid.passable(x, y, Mobility::Foot)) break;
        }
        return 0;
    };
    const int left = edge(-1);
    if (!left) return std::nullopt;
    const int right = edge(1);
    if (!right || left + right > 4) return std::nullopt;
    const auto centre = GameplayGrid::cellCentre(c.x, c.y) + across * ((right - left) * (kCellSizeM / 2));
    const Scalar r = (left + right - 2) * (kCellSizeM / 2);
    return RouteCut{forward, centre, -r, r};
}

// A path can go through a gap in an existing wall without a breach record.
// Sample only the nearby part of the leader's route, once per moving squad.
// Require two wall ends and one to three clear cells between them. An open
// flank or a path over an intact panel must not pull men into a different gap.
void wallGates(const World& world, const Squad& squad, Vec2 predicted, std::size_t first, std::size_t last,
               std::vector<RouteCut>& cuts) {
    if (squad.members.size() < 2 || !world.grid()) return;
    const auto& grid = *world.grid();
    for (std::size_t k = first; k < last; ++k) {
        const auto a = squad.path[k], b = squad.path[k + 1];
        const auto delta = b - a;
        for (bool y : {true, false}) {
            const Scalar axis = y ? delta.y : delta.x;
            if (axis == 0 || std::abs(axis) < std::abs(y ? delta.x : delta.y)) continue;
            const int sign = axis > 0 ? 1 : -1;
            const Vec2 forward = y ? Vec2{0, Scalar(sign)} : Vec2{Scalar(sign), 0};
            const Vec2 across{forward.y, -forward.x};
            const Scalar origin = dot(a, forward);
            const Scalar reach = dot(predicted, forward);
            const Scalar end =
                std::min({dot(b, forward), reach + kCutApproach, dot(squad.destination, forward) - kCutLip});
            const Scalar start = std::max(origin, reach - kCutApproach);
            if (start > end) continue;
            const Scalar half = kCellSizeM / 2;
            for (Scalar d = std::ceil((start - half) / kCellSizeM) * kCellSizeM + half; d <= end;
                 d += kCellSizeM) {
                const Vec2 p = a + delta * ((d - origin) / std::abs(axis));
                const auto c = cellOf(p);
                if (!grid.inBounds(c.x, c.y) || grid.featureAt(c.x, c.y) != Feature::None) continue;
                const auto centre = GameplayGrid::cellCentre(c.x, c.y);
                if (std::abs(dot(centre - predicted, across)) > kCutApproach ||
                    !grid.passable(c.x, c.y, Mobility::Foot))
                    continue;
                const auto gate = wallGateAt(grid, c, forward);
                // An engineered elbow can resemble a straight opening in
                // this row. Leave all blast shapes to the full record below.
                if (gate && !world.isBreachedCell(c) &&
                    std::none_of(cuts.begin(), cuts.end(), [&](const RouteCut& cut) {
                        return cut.forward == forward && cut.centre == gate->centre;
                    }))
                    cuts.push_back(*gate);
            }
        }
    }
}

// One bounded waypoint window per squad, shared by all followers. The scratch list
// lives only for the formation step. Gates use path order, then cuts use blast order.
void routeCuts(const World& world, const Squad& squad, Vec2 predicted, std::vector<RouteCut>& cuts) {
    cuts.clear();
    if (!world.grid() || squad.path.empty()) return;
    const auto& grid = *world.grid();
    const bool north = std::abs(squad.heading.y) >= std::abs(squad.heading.x);
    const Vec2 forward =
        north ? Vec2{0, squad.heading.y > 0 ? 1.f : -1.f} : Vec2{squad.heading.x > 0 ? 1.f : -1.f, 0};
    const Vec2 across{forward.y, -forward.x};
    const std::size_t next = std::min<std::size_t>(squad.pathNext, squad.path.size() - 1);
    const std::size_t first = next > kBreadcrumbReach ? next - kBreadcrumbReach : 0;
    const std::size_t last = std::min(next + kBreadcrumbReach, squad.path.size() - 1);
    wallGates(world, squad, predicted, first, last, cuts);
    for (const auto& gap : world.breaches()) {
        if (gap.cells.empty()) continue;
        const auto centre = GameplayGrid::cellCentre(gap.aim.x, gap.aim.y);
        if (std::abs(dot(predicted - centre, across)) > kCutApproach ||
            std::abs(dot(predicted - centre, forward)) > kCutApproach ||
            dot(squad.destination - centre, forward) <= kCutLip)
            continue;
        Scalar lo = 0, hi = 0;
        bool straight = true;
        for (const auto c : gap.cells) {
            const auto d = GameplayGrid::cellCentre(c.x, c.y) - centre;
            if (dot(d, forward) != 0 || featureOfCell(&grid, c) != Feature::None) {
                straight = false;
                break;
            }
            lo = std::min(lo, dot(d, across));
            hi = std::max(hi, dot(d, across));
        }
        if (!straight || hi - lo != Scalar(gap.cells.size() - 1) * kCellSizeM) continue;
        // Only use a cut on the leader's route. The first leg may begin in the cut.
        bool usesCut = false;
        Vec2 a = squad.path[first];
        for (std::size_t k = first; k <= last; ++k) {
            const Vec2 b = squad.path[k];
            const auto da = dot(a - centre, forward), db = dot(b - centre, forward);
            if (da <= 0 && db >= 0) {
                const auto p = da == db ? b : a + (b - a) * (-da / (db - da));
                const Scalar cross = dot(p - centre, across);
                if (cross >= lo - kCellSizeM / 2 && cross <= hi + kCellSizeM / 2) {
                    usesCut = true;
                    break;
                }
            }
            a = b;
        }
        if (usesCut) cuts.push_back({forward, centre, lo, hi});
    }
}

Vec2 throughCut(const GameplayGrid& grid, std::span<const RouteCut> cuts, Vec2 from, Vec2 slot, Vec2 offset,
                bool finalRank) {
    Scalar nearest = std::numeric_limits<Scalar>::max();
    Vec2 result = slot;
    for (const auto& [forward, centre, lo, hi] : cuts) {
        const Vec2 across{forward.y, -forward.x};
        const Scalar distance = dot(centre - from, forward);
        const Scalar beyond = dot(slot - centre, forward);
        if (distance < -kCutLip || distance >= nearest || distance > kCutApproach ||
            (beyond <= kCutLip && finalRank))
            continue;
        const Scalar half = (hi - lo + kCellSizeM) / 2 - 2 * kFootRoom;
        const Scalar lane = (lo + hi) / 2 + std::clamp(dot(offset, across) / 2, -half, half);
        const Vec2 mouth = centre + across * lane;
        // Men who got ahead during the withdrawal wait for their rank instead of
        // doubling back into the house. Feed each rank into the lane before it crosses.
        const Scalar side = std::abs(dot(from - mouth, across));
        const bool lineUp = distance > kCutLip + Scalar(0.5) || (distance >= kCutLip && side > kFootRoom);
        const Scalar travel = lineUp ? std::min(-kCutLip, beyond)
                                     : std::max(kCutLip + Scalar(0.5), std::min(beyond, kCellSizeM));
        const Vec2 aim =
            travel < -distance ? from : (travel < -3 * kCellSizeM ? slot : mouth + forward * travel);
        if (!walkClear(grid, cellOf(from), cellOf(aim), Mobility::Foot)) continue;
        result = aim;
        nearest = distance;
    }
    return result;
}

} // namespace

// A deep wedge can straddle a wall even after the leader is well past it.
// Fold the trailing files into a rear rank on the landing side, half a file
// in from each flank. Use only clear frontage on the same straight wall.
Vec2 wallRank(const GameplayGrid& grid, Vec2 slot, Vec2 dest, Formation formation, const FormationRow& form,
              std::uint32_t index) {
    if (formation != Formation::Wedge) return slot;
    const auto rank = (index + 1) / 2;
    if (rank <= form.wideRanks || rank - form.wideRanks > form.wideRanks) return slot;
    const auto cell = cellOf(slot);
    if (!grid.inBounds(cell.x, cell.y)) return slot;
    for (const CellXY d : {CellXY{0, 1}, CellXY{0, -1}, CellXY{1, 0}, CellXY{-1, 0}}) {
        const Vec2 normal{Scalar(d.x), Scalar(d.y)};
        if (dot(dest - slot, normal) < 2 * kCellSizeM) continue;
        const auto wall = [&](CellXY c) { return featureOfCell(&grid, c) == Feature::Wall; };
        CellXY panel = cell;
        if (!wall(panel)) panel = {cell.x + d.x, cell.y + d.y};
        if (!wall(panel)) continue;
        if (!wall({panel.x + d.y, panel.y + d.x}) && !wall({panel.x - d.y, panel.y - d.x})) continue;
        const Scalar side = ((rank - form.wideRanks) - Scalar(0.5)) * form.sideSpacingM;
        const Vec2 edge = GameplayGrid::cellCentre(panel.x, panel.y) + normal * kCellSizeM;
        Vec2 fit = slot;
        if (d.y) {
            fit.y = edge.y;
            fit.x += slot.x < dest.x ? side : -side;
        } else {
            fit.x = edge.x;
            fit.y += slot.y < dest.y ? side : -side;
        }
        const auto c = cellOf(fit);
        if (grid.inBounds(c.x, c.y) && grid.passable(c.x, c.y, Mobility::Foot) &&
            featureOfCell(&grid, c) == Feature::None && wall({c.x - d.x, c.y - d.y}))
            return fit;
    }
    return slot;
}

namespace {
// A settled follower slot on a line feature belongs beside it, preferably on the leader's
// side. Keep the coordinate along the line so neighbouring slots do not share a centre.
Vec2 besideLine(const GameplayGrid& grid, Vec2 slot, Vec2 destination) {
    const auto c = cellOf(slot);
    const Feature f = featureOfCell(&grid, c);
    const auto line = [](Feature v) {
        return v == Feature::Wall || v == Feature::Fence || v == Feature::Hedge;
    };
    if (!line(f)) {
        if (f != Feature::None || !grid.inBounds(c.x, c.y)) return slot;
        // Arrival has a tolerance. A goal just outside a panel can otherwise leave
        // the follower's actual position on its inside edge.
        const Vec2 centre = GameplayGrid::cellCentre(c.x, c.y);
        constexpr Scalar inset = kCellSizeM / 2 - kFootRoom;
        if (slot.x < centre.x - inset && line(featureOfCell(&grid, {c.x - 1, c.y})))
            slot.x = centre.x - inset;
        if (slot.x > centre.x + inset && line(featureOfCell(&grid, {c.x + 1, c.y})))
            slot.x = centre.x + inset;
        if (slot.y < centre.y - inset && line(featureOfCell(&grid, {c.x, c.y - 1})))
            slot.y = centre.y - inset;
        if (slot.y > centre.y + inset && line(featureOfCell(&grid, {c.x, c.y + 1})))
            slot.y = centre.y + inset;
        return slot;
    }
    Vec2 best = slot;
    Scalar score = std::numeric_limits<Scalar>::max();
    for (const CellXY d : {CellXY{0, -1}, CellXY{-1, 0}, CellXY{1, 0}, CellXY{0, 1}}) {
        const CellXY n{c.x + d.x, c.y + d.y};
        if (!grid.inBounds(n.x, n.y) || featureOfCell(&grid, n) != Feature::None ||
            !grid.passable(n.x, n.y, Mobility::Foot))
            continue;
        const Vec2 centre = GameplayGrid::cellCentre(n.x, n.y);
        const Vec2 p{d.x ? centre.x : slot.x, d.y ? centre.y : slot.y};
        const Scalar sq = lengthSq(p - destination);
        if (sq < score) {
            score = sq;
            best = p;
        }
    }
    return best;
}
} // namespace

// Auto still resolves to a wedge. Only the local approach to an opening narrows it.
// Without a grid the leader walks straight at the destination. With one (#143) the move asks the A* queue
// for a path on the leader's mobility layer (rules agreed with the lead, to be folded into docs/design):
// - The destination is clamped into the map (edge cell centres). If its cell is impassable for the
//   squad, it moves to the centre of the nearest enterable cell within goalSnapCells (Chebyshev rings;
//   within the first ring that has one, the cell nearest the leader's, ties lowest y then x: #174). None, a
//   leader outside the map, NoPath or ExpansionLimit: the squad halts where it stands and a MoveFailed event
//   goes out.
// - Until the path arrives the squad holds (every goal = where it comes to rest, as on Stop) and its
//   move cannot end. Requests are answered in submission order, pathExpansionsPerTick per tick.
void World::orderMove(std::uint32_t squadIndex, Vec2 target, Formation formation) {
    Squad& s = squads_[squadIndex];
    s.formation = resolveFormation(formation);
    // arcs.md 5.4 (#929): a halted directed team packs up before it walks. Not a fall-back or a break's run
    // (fallingBack is set before this call), not a team already moving (a second order does not restart the
    // wait), and not one leaving a building or a carrier.
    const bool packs =
        !s.moving && !s.broken && !s.fallingBack &&
        (s.garrisonState == GarrisonState::None || s.garrisonState == GarrisonState::Approaching) &&
        (s.mountState == MountState::None || s.mountState == MountState::Approaching);
    s.moving = true;
    if (packs)
        startPacking(s);
    else if (s.fallingBack || s.broken)
        s.packUntil = 0; // a run (a fall-back, a break) never waits, even if the team was packing up
    s.reactUntil = 0;    // drills.md 3: any new order ends a reaction
    releaseCover(s);     // formations.md 11.5
    for (const auto m : s.members)
        facing_[m] = 0; // a move ends a vehicle's Face pivot (orders.md 5)
    assignSlots(s, target);
    if (!paths_) {
        s.destination = target;
        // Goals and heading are set by updateFormations() later this same tick (not while packing up: the
        // men stand where they are, arcs.md 5.4).
        if (tick_ < s.packUntil) holdGoals(squadIndex);
        return;
    }
    if (s.pathTicket != 0) paths_->cancel(s.pathTicket);
    s.pathTicket = 0;
    s.path.clear();
    s.pathNext = 0;
    clearManoeuvre(s);
    refreshLeader(s);
    const MoveRequest req = moveRequest(s.leader, target);
    s.destination = req.destination;
    switch (req.status) {
    case MoveRequest::Status::NoLeader:
        return; // nobody left to move; updateFormations() skips the squad
    case MoveRequest::Status::NoGoal:
    case MoveRequest::Status::OffMap:
        return failMove(squadIndex);
    case MoveRequest::Status::Ok:
        break;
    }
    holdGoals(squadIndex);
    PathRequest path = req.path;
    path.covered = coveredRoute(path.mobility, s.pace, s.broken || s.fallingBack);
    s.pathTicket = paths_->submit(path);
}

// formations.md 14.2 (#1364): a move on foot at the normal or careful pace, by a squad neither broken nor
// falling back (`running`), keeps to covered ground. Without the cover_use block nobody's does.
bool World::coveredRoute(Mobility mobility, MovePace pace, bool running) const {
    return rules_ && rules_->coverUse.present && mobility == Mobility::Foot && pace != MovePace::Fast &&
           !running;
}

World::MoveRequest World::moveRequest(std::uint32_t leader, Vec2 target) const {
    const GameplayGrid& grid = *config_.grid;
    const Scalar half = kCellSizeM * Scalar(0.5);
    MoveRequest r;
    r.destination = {std::clamp(target.x, half, static_cast<Scalar>(grid.width()) * kCellSizeM - half),
                     std::clamp(target.y, half, static_cast<Scalar>(grid.height()) * kCellSizeM - half)};
    if (leader == kNoSoldier) return r; // NoLeader
    const Mobility mobility = mobilityOf(leader);
    const CellXY start = cellOf(soldierPosition(leader));
    CellXY goal = cellOf(r.destination);
    if (!enterable(goal, mobility)) {
        const auto snapped = snapGoal(goal, mobility, start);
        if (!snapped) {
            r.status = MoveRequest::Status::NoGoal;
            return r;
        }
        goal = *snapped;
        r.destination = GameplayGrid::cellCentre(std::uint32_t(goal.x), std::uint32_t(goal.y));
    }
    if (mobility == Mobility::Foot) r.destination = outsideFacade(*this, buildings_, r.destination);
    if (!grid.inBounds(start.x, start.y)) {
        r.status = MoveRequest::Status::OffMap;
        return r;
    }
    r.status = MoveRequest::Status::Ok;
    r.path = {.start = {std::uint32_t(start.x), std::uint32_t(start.y)},
              .goal = {std::uint32_t(goal.x), std::uint32_t(goal.y)},
              .mobility = mobility,
              .maxExpansions = config_.pathMaxExpansions};
    return r;
}

std::vector<Vec2> World::routeWaypoints(const std::vector<GridCell>& cells, Vec2 destination,
                                        std::uint32_t leader) const {
    std::vector<Vec2> path = pathWaypoints(cells, destination);
    if (leader != kNoSoldier && mobilityOf(leader) == Mobility::Foot)
        for (auto& p : path)
            p = outsideFacade(*this, buildings_, p);
    return path;
}

std::vector<Vec2> World::previewRoute(std::uint32_t squad, Vec2 target, std::optional<MovePace> pace) const {
    if (!paths_ || squad >= squads_.size()) return {};
    const Squad& s = squads_[squad];
    const MovePace asked = pace.value_or(s.pace);
    if (static_cast<std::size_t>(asked) >= kMovePaceCount) return {}; // orders.md 7: the Move is ignored
    // apply()'s drops (#95, orders.md 6.2) and applyFiltered()'s other roads: an immobilised vehicle's Move
    // is dropped (vehicles.md 8.5); a squad inside, boarding, aboard or dismounting leaves first
    // (buildings.md 6.4, transport.md 4.3) and paths from the door or the ramp later. One still walking to a
    // building or a carrier drops that and takes the Move as built.
    const bool leavesFirst =
        hasInside(s) || (s.mountState != MountState::None && s.mountState != MountState::Approaching);
    if (!moveTargetUsable(s, target) || hasImmobilised(s) || leavesFirst) return {};
    const Command move{
        .player = s.owner, .type = CommandType::Move, .squad = squad, .target = target, .pace = asked};
    if (brokenFilter(move) == BrokenOrder::Drop) return {};
    const std::uint32_t leader = leaderFor(s);
    const MoveRequest req = moveRequest(leader, target);
    if (req.status != MoveRequest::Status::Ok) return {};
    Pathfinder finder = paths_->finder(); // the queue's heuristic floor; begin() starts a fresh search
    PathRequest path = req.path;
    // The squad as the Move will leave it (formations.md 14.2): a fall-back in progress ends; a broken squad
    // runs on.
    path.covered = coveredRoute(path.mobility, asked, s.broken);
    const PathResult found = finder.find(path);
    if (found.status != PathStatus::Found) return {};
    return routeWaypoints(found.cells, req.destination, leader);
}

// #420: real squads take the nearest position in the new formation. When a move order turns the formation
// by more than formationReslotCos (direction = leader to target), followers are re-assigned to slots
// 1..k laid out around the leader along the new direction, minimising the summed squared distance from
// where each man stands (squared: the answer does not depend on where the slots are anchored, so it holds
// while the formation moves). Rows are followers in ascending index, so the result depends only on
// positions and indices, never on the previous order. A squad with a man inside a building keeps its
// order and heading (buildings.md 10.2 exits). Path corners never come here: they keep the #411 capped turn.
void World::assignSlots(Squad& s, Vec2 target) {
    // orderMove() calls this before its own refreshLeader(), and updateFormations() refreshes again this tick
    // with the same rule (lowest living member); refreshLeader() is idempotent, so the leader they end up
    // with is the same as without this call.
    refreshLeader(s);
    if (s.leader == kNoSoldier) return;
    auto a = computeSlotAssignment(s, s.formation, s.leader, target);
    if (!a) return;
    for (const auto& [m, side] : a->sides)
        side_[m] = side;
    s.slotOrder = std::move(a->order);
    // The formation faces the new way at once, so each man walks straight to his new slot. With the #411
    // capped turn instead, the slots would sweep round the leader while the men head for where they end.
    s.heading = a->heading;
}

// assignSlots()'s decision without its effects (#909: the order preview runs the same code). `leader` is the
// squad's leader as refreshLeader() would have it.
std::optional<World::SlotAssignment> World::computeSlotAssignment(const Squad& s, Formation formation,
                                                                  std::uint32_t leader, Vec2 target) const {
    const Vec2 lead = soldierPosition(leader);
    const Vec2 to = target - lead;
    const Scalar len = length(to);
    if (!(len > config_.arriveRadius)) return std::nullopt; // no direction to turn to
    const Vec2 dir{to.x / len, to.y / len};
    if (dot(s.heading, dir) >= formationReslotCos_[formationIndex(formation)])
        return std::nullopt; // small turn: keep the slots
    std::vector<std::uint32_t> men;
    for (const auto m : s.members) {
        if (m == leader || hp_[m] <= 0) continue;
        if (inside(m) || aboard(m)) return std::nullopt;
        men.push_back(m);
    }
    const auto n = static_cast<std::uint32_t>(men.size());
    if (n < 2) return std::nullopt;
    std::vector<Scalar> cost(std::size_t(n) * n);
    for (std::uint32_t i = 0; i < n; ++i) {
        const Vec2 at = soldierPosition(men[i]);
        for (std::uint32_t j = 0; j < n; ++j) {
            const Vec2 slot =
                lead + toWorld(formationOffset(formation, j + 1, formations_.row(formation)), dir);
            cost[std::size_t(i) * n + j] = lengthSq(at - slot);
        }
    }
    const std::vector<std::uint32_t> column = minCostAssignment(cost, n);
    if (column.size() != n) return std::nullopt;
    SlotAssignment out;
    out.order.resize(n);
    for (std::uint32_t i = 0; i < n; ++i)
        out.order[column[i]] = men[i];
    for (std::uint32_t j = 0; j < n; ++j) // slot j + 1 is on the right when odd (formations.md 3.3, #106)
        out.sides.emplace_back(out.order[j], static_cast<std::uint8_t>(j % 2 == 0 ? 0 : 1));
    for (const auto m : s.members) // the leader and the dead, ascending (skipped when slots are handed out)
        if (m == leader || hp_[m] <= 0) out.order.push_back(m);
    out.heading = dir;
    return out;
}

void World::failMove(std::uint32_t squadIndex) {
    // transport.md 4.1: a mount whose approach finds no way is cancelled (stopSquad clears the state).
    if (squads_[squadIndex].mountState == MountState::Approaching)
        dropSquadOrder(squadIndex, CommandType::Mount);
    stopSquad(squadIndex);
    events_.push_back({.type = CombatEventType::MoveFailed,
                       .shooter = kNoSoldier,
                       .target = kNoSoldier,
                       .weapon = kNoWeapon,
                       .squad = squadIndex});
}

// The squad's leader: the current one while alive, else the lowest-index living member (kNoSoldier once all
// are dead).
std::uint32_t World::leaderFor(const Squad& s) const {
    if (s.leader != kNoSoldier && hp_[s.leader] > 0) return s.leader;
    for (const auto m : s.members)
        if (hp_[m] > 0) return m;
    return kNoSoldier;
}

void World::refreshLeader(Squad& s) {
    s.leader = leaderFor(s);
}

Mobility World::mobilityOf(std::uint32_t i) const {
    if (!drives_[i]) return Mobility::Foot;
    return *config_.data->units[unitType_[i]].mobility; // drives_: wheeled or tracked (vehicles.md 6)
}

bool World::enterable(CellXY c, Mobility m) const {
    const GameplayGrid& grid = *config_.grid;
    return grid.inBounds(c.x, c.y) && grid.passable(std::uint32_t(c.x), std::uint32_t(c.y), m);
}

// The ring's cells are visited lowest y first, then lowest x, and only a strictly nearer cell replaces the
// best so far: that is the tie-break. Distances are whole cells squared, in 64 bits (`from` may be far).
std::optional<CellXY> World::snapGoal(CellXY goal, Mobility m, CellXY from) const {
    const auto reach = static_cast<std::int32_t>(config_.goalSnapCells);
    for (std::int32_t r = 1; r <= reach; ++r) {
        std::optional<CellXY> best;
        std::int64_t bestSq = 0;
        for (std::int32_t y = goal.y - r; y <= goal.y + r; ++y) {
            // The top and bottom rows whole; of the rows between, the two end cells.
            const bool edgeRow = y == goal.y - r || y == goal.y + r;
            for (std::int32_t x = goal.x - r; x <= goal.x + r; x += edgeRow ? 1 : 2 * r) {
                const CellXY c{x, y};
                if (!enterable(c, m)) continue;
                const std::int64_t dx = std::int64_t(c.x) - from.x, dy = std::int64_t(c.y) - from.y;
                const std::int64_t sq = dx * dx + dy * dy;
                if (!best || sq < bestSq) {
                    best = c;
                    bestSq = sq;
                }
            }
        }
        if (best) return best;
    }
    return std::nullopt;
}

// Spend this tick's expansion budget, then give each finished path to the squad still waiting for it
// (a result whose squad has had a newer order or a Stop since is dropped).
void World::takePaths() {
    paths_->tick(config_.pathExpansionsPerTick);
    for (auto& done : paths_->takeCompleted()) {
        for (std::uint32_t si = 0; si < squads_.size(); ++si) {
            Squad& s = squads_[si];
            if (s.pathTicket != done.ticket) continue;
            s.pathTicket = 0;
            if (done.result.status == PathStatus::Found) {
                s.path = routeWaypoints(done.result.cells, s.destination, s.leader);
                s.pathNext = 0;
            } else {
                failMove(si);
            }
            break;
        }
    }
}

std::span<const Vec2> World::squadPath(std::uint32_t si) const {
    const Squad& s = squads_[si];
    if (!s.moving || s.pathNext >= s.path.size()) return {};
    return std::span<const Vec2>(s.path).subspan(s.pathNext);
}

// Breadcrumbs (lead, #143 rule a): followers keep their formation slots, but when the straight walk from a
// follower to its slot crosses a cell it cannot enter, it heads for the latest of the leader's waypoints up
// to the one the leader walks to now that it can see along an enterable line (a breadcrumb back through the
// gap the leader used). No such waypoint: the slot goal stays (blockedStep() then keeps it out of the wall).
// #174 (formations.md 10.2 P2): (a) a slot goal on a cell the follower cannot enter (inside a building, off
// the map) first moves to the centre of the nearest enterable cell, by rule 1's ring search from the
// follower's own cell; (b) the breadcrumbs reach back kBreadcrumbReach waypoints from the leader's current
// one and no further, so a follower is never sent to the start of a long path.
Vec2 World::followerGoal(const Squad& s, std::uint32_t m, Vec2 slotGoal) const {
    if (s.path.empty()) return slotGoal;
    const GameplayGrid& grid = *config_.grid;
    const Mobility mobility = mobilityOf(m);
    const CellXY at = cellOf(soldierPosition(m));
    if (const CellXY slotCell = cellOf(slotGoal); !enterable(slotCell, mobility))
        if (const auto snapped = snapGoal(slotCell, mobility, at))
            slotGoal = GameplayGrid::cellCentre(std::uint32_t(snapped->x), std::uint32_t(snapped->y));
    if (mobility == Mobility::Foot) slotGoal = outsideFacade(*this, buildings_, slotGoal);
    if (walkClear(grid, at, cellOf(slotGoal), mobility)) return slotGoal;
    const std::size_t last = std::min<std::size_t>(s.pathNext, s.path.size() - 1);
    const std::size_t first = last >= kBreadcrumbReach ? last - kBreadcrumbReach : 0;
    for (std::size_t k = last + 1; k-- > first;)
        if (walkClear(grid, at, cellOf(s.path[k]), mobility)) return s.path[k];
    return slotGoal;
}

// Blocked steps (lead, #143): on a grid a soldier on foot never steps into another cell it cannot enter (or
// off the map). The step is tried whole, then along x only, then along y only; otherwise it stays put. A
// diagonal cell change also needs both side cells enterable (no squeezing between two blocked cells).
Vec2 World::blockedStep(std::uint32_t i, Vec2 from, Vec2 to) const {
    const Mobility m = mobilityOf(i);
    const CellXY a = cellOf(from);
    const auto ok = [&](Vec2 p) {
        const CellXY b = cellOf(p);
        if (m == Mobility::Foot && buildings_.count() > 0) {
            const auto clearance = footRoom(*this, buildings_, p);
            const Scalar room = clearance.room;
            // A spawn or an exit already inside the margin must still be able to walk out.
            if (room < kFootRoom && room < footRoom(*this, buildings_, from).room) return false;
            // Adjacent slots can snap onto the same patch beside a facade. A follower
            // yields there in the normal, deterministic movement order. Never bar an exit.
            const auto& squad = squads_[squadOf_[i]];
            if (clearance.nearHouse && i != squad.leader && i != squad.breachPlacer &&
                squad.garrisonState == GarrisonState::None && squad.mountState == MountState::None)
                for (const auto other : squad.members) {
                    if (other == i || hp_[other] <= 0 || inside(other) || aboard(other) ||
                        dragging_[i] == other)
                        continue;
                    const auto at = soldierPosition(other);
                    const Scalar sq = lengthSq(at - p);
                    if (sq >= 4 * kFootRoom * kFootRoom || sq >= lengthSq(at - from)) continue;
                    // For two converging followers the lower index has priority. A man
                    // already standing on his goal always keeps his space.
                    if (i < other && other != squad.leader && !atGoal(other) &&
                        dot(soldierGoal(other) - at, from - at) > 0)
                        continue;
                    return false;
                }
        }
        if (b == a) return true;
        if (!enterable(b, m)) return false;
        if (b.x != a.x && b.y != a.y) return enterable(CellXY{b.x, a.y}, m) && enterable(CellXY{a.x, b.y}, m);
        return true;
    };
    if (ok(to)) return to;
    if (const Vec2 xOnly{to.x, from.y}; ok(xOnly)) return xOnly;
    if (const Vec2 yOnly{from.x, to.y}; ok(yOnly)) return yOnly;
    return from;
}

namespace {
// A cell as a sortable key (cells off the grid are allowed: a soldier's own cell may be one).
std::uint64_t cellKey(CellXY c) {
    return (std::uint64_t(std::uint32_t(c.y)) << 32) | std::uint32_t(c.x);
}
} // namespace

void World::releaseCover(const Squad& s) {
    for (const auto m : s.members)
        hasCover_[m] = 0;
}

// formations.md 11.1: 2 if heavy cover against Q or Q cannot see c ("hidden"), 1 if light cover, else 0.
// Cover is read as for a class that uses cover; the opacity walk runs only when the cover is not heavy. Smoke
// is not cover (combat.md 6.6): the walk reads the grid only, never the smoke layer.
// height-sight.md 2.4 (#1323): "hidden" reads relief, c at `hc` and Q crouched (none when height in sight is
// off: the 2D walk).
// wrecks.md 5.4 (#1335): a heat cell of a burning hulk ranks 0, whatever its cover or hiddenness.
std::uint32_t World::coverRank(CellXY c, CellXY q, Scalar hc) const {
    if (hulksOn_ && heatCell(c)) return 0;
    const CoverClass cover = coverAgainst(config_.grid, *rules_, c, q, true).cover;
    if (cover == CoverClass::Heavy) return 2;
    if (losOpacity(config_.grid, *rules_, c, q, {}, false, {}, {hc, stanceHeight(Stance::Crouched)}) >=
        Scalar(1))
        return 2;
    return cover == CoverClass::Light ? 1 : 0;
}

// formations.md 11.3 rule 3 (#219): over every enemy side (lower player first) and its zone cells in rule P
// order, the cell centre nearest the centroid (squared distance, strict <: ties keep the first). Nothing when
// no enemy side has a zone cell or the centroid's cell is a zone cell of any enemy side (zone cells are in
// row order, so membership is a binary search).
std::optional<Vec2> World::zoneThreat(PlayerId owner, Vec2 centroid) const {
    const CellXY here = cellOf(centroid);
    const auto rowOrder = [](CellXY a, CellXY b) { return a.y != b.y ? a.y < b.y : a.x < b.x; };
    bool found = false;
    Scalar bestD2 = 0;
    Vec2 best{};
    for (const ZoneSide& z : zones_) {
        if (z.player == owner) continue;
        if (std::binary_search(z.cells.begin(), z.cells.end(), here, rowOrder)) return std::nullopt;
        for (const CellXY c : z.cells) {
            const Vec2 zc = GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y));
            const Scalar d2 = lengthSq(zc - centroid);
            if (!found || d2 < bestD2) {
                found = true;
                bestD2 = d2;
                best = zc;
            }
        }
    }
    if (!found) return std::nullopt;
    // |zc - centroid| >= 1 m: the centroid's cell is not z, so z's centre is at least half a cell away.
    return centroid + (best - centroid) * (rules_->takeCoverGuessAheadM / std::sqrt(bestD2));
}

// formations.md 11.4 step 3: walkClear on foot, and (#219) no visited cell holds a feature (`at` is not
// visited; the end cell and both side cells at an exact corner are), so men never cross a wall to cover.
bool World::coverWalkClear(CellXY at, CellXY c, bool holdSide) const {
    const GameplayGrid& grid = *config_.grid;
    bool clear = true;
    walkRay(at, c, [&](CellXY v) {
        clear = grid.inBounds(v.x, v.y) &&
                grid.passable(std::uint32_t(v.x), std::uint32_t(v.y), Mobility::Foot) &&
                featureOfCell(config_.grid, v) == Feature::None;
        // A guessed threat must not pull the section back through a gate
        // after a halt. A known threat keeps the normal choice of cover.
        if (clear && holdSide) {
            const auto between = [](int a, int b, int p) { return std::min(a, b) < p && p < std::max(a, b); };
            if ((between(at.x, c.x, v.x) && wallGateAt(grid, v, {1, 0})) ||
                (between(at.y, c.y, v.y) && wallGateAt(grid, v, {0, 1})))
                clear = false;
        }
        return clear;
    });
    return clear;
}

std::uint32_t World::soldierCoverRank(std::uint32_t i) const {
    const Squad& s = squads_[squadOf_[i]];
    if (!rules_ || !s.hasCoverThreat || !rules_->classSight(classOf(i)).usesCover) return 0;
    return coverRank(cellOf(soldierPosition(i)), cellOf(s.coverThreat));
}

bool World::soldierUsesCover(std::uint32_t i) const {
    return rules_ && rules_->classSight(classOf(i)).usesCover;
}

std::uint32_t World::soldierCoverRankAgainst(std::uint32_t i, Vec2 threat) const {
    if (!config_.grid || !soldierUsesCover(i)) return 0;
    return coverRank(cellOf(soldierPosition(i)), cellOf(threat));
}

std::uint32_t World::soldierBestCoverNear(std::uint32_t i, Vec2 threat, std::uint32_t radiusCells) const {
    if (!config_.grid || !soldierUsesCover(i)) return 0;
    const GameplayGrid& grid = *config_.grid;
    const CellXY at = cellOf(soldierPosition(i)), q = cellOf(threat);
    const auto r = static_cast<std::int32_t>(radiusCells);
    std::uint32_t best = 0;
    for (std::int32_t dy = -r; dy <= r; ++dy)
        for (std::int32_t dx = -r; dx <= r; ++dx) {
            const CellXY c{at.x + dx, at.y + dy};
            if ((dx == 0 && dy == 0) || !grid.inBounds(c.x, c.y) ||
                !grid.passable(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Foot) ||
                featureOfCell(config_.grid, c) != Feature::None)
                continue;
            const std::uint32_t rank = coverRank(c, q);
            if (rank > best && coverWalkClear(at, c)) best = rank;
        }
    return best;
}

bool World::soldierWalkingToCover(std::uint32_t i) const {
    if (hp_[i] <= 0 || !hasCover_[i]) return false; // dead, or no cover cell (none yet, or a move gave it up)
    const Vec2 centre = GameplayGrid::cellCentre(std::uint32_t(coverX_[i]), std::uint32_t(coverY_[i]));
    return lengthSq(soldierGoal(i) - centre) <= kCoverGoalToleranceM * kCoverGoalToleranceM &&
           lengthSq(soldierPosition(i) - centre) > config_.arriveRadius * config_.arriveRadius;
}

bool World::squadTakingCover(std::uint32_t s) const {
    const Squad& squad = squads_[s];
    return !squad.moving && std::any_of(squad.members.begin(), squad.members.end(),
                                        [&](std::uint32_t m) { return soldierWalkingToCover(m); });
}

// formations.md 11.2: squads that halted this step take cover in squad index order, once movement is done (so
// a squad that halted and was ordered on again in the same step, such as a Stop and then a break, is
// skipped).
// A squad with men inside a building that is Entering or Garrisoned never takes cover
// (buildings.md 5.2, 7.3): its stragglers walk to the door, and a halt there (a rally) must not re-guess its
// Q.
void World::takeCoverAfterHalts() {
    if (rules_ && config_.grid)
        for (std::uint32_t si = 0; si < squads_.size(); ++si)
            if (halted_[si] && !squads_[si].moving && squads_[si].garrisonState != GarrisonState::Entering &&
                squads_[si].garrisonState != GarrisonState::Garrisoned &&
                (squads_[si].mountState == MountState::None ||
                 squads_[si].mountState ==
                     MountState::Dismounting)) // transport.md 5.2: at the ramp, no cover
                takeCover(si, coverOffsets_);
    // formations.md 13.4 (#823): a halted squad that was shot at this step re-takes cover over a short
    // radius, at most once per under_fire_gap_s. Not one of this step's halts (those just took cover), never
    // moving, broken, garrisoned or mounted.
    if (rules_ && config_.grid && rules_->takeCoverUnderFireRadiusCells > 0) {
        const Tick gap = secondsToTicks(rules_->takeCoverUnderFireGapS);
        for (std::uint32_t si = 0; si < squads_.size(); ++si) {
            Squad& s = squads_[si];
            if (halted_[si] || s.moving || s.broken || s.garrisonState != GarrisonState::None ||
                s.mountState != MountState::None || tick_ < s.coverRetryTick)
                continue;
            const bool shotAt = std::any_of(s.members.begin(), s.members.end(), [&](std::uint32_t m) {
                return hp_[m] > 0 && lastSuppressedTick_[m] == tick_;
            });
            if (!shotAt) continue;
            s.coverRetryTick = tick_ + gap;
            takeCoverUnderFire(si);
        }
    }
    std::fill(halted_.begin(), halted_.end(), std::uint8_t(0));
}

// formations.md 11.3 rule 1: the most suppressed living member (value > 0) with a lastThreat, ties the lower
// index; rule 2: the living enemy ground soldier spotted by the side nearest the centroid, ties lower index.
std::optional<Vec2> World::seenThreat(const Squad& s, Vec2 centroid) const {
    std::uint32_t top = kNoSoldier;
    for (const auto m : s.members)
        if (hp_[m] > 0 && supp_[m] > 0 && hasThreat_[m] && (top == kNoSoldier || supp_[m] > supp_[top]))
            top = m;
    if (top != kNoSoldier) return Vec2{threatX_[top], threatY_[top]};
    if (const std::uint32_t near = nearestSpottedEnemy(s.owner, centroid); near != kNoSoldier)
        return soldierPosition(near);
    return std::nullopt;
}

Vec2 World::threatPoint(const Squad& s, Vec2 centroid, Vec2 heading, std::optional<Vec2> finalHeading,
                        bool& guessed) const {
    guessed = false;
    if (const auto seen = seenThreat(s, centroid)) return *seen;
    guessed = true;
    // formations.md 11.3 rule 2a (#910): the facing the player asked for beats the map guesses below.
    if (finalHeading) return centroid + *finalHeading * rules_->takeCoverGuessAheadM;
    if (const auto zone = zoneThreat(s.owner, centroid))
        return *zone;                                         // rule 3: toward the enemy's start zone
    return centroid + heading * rules_->takeCoverGuessAheadM; // rule 4: the way the squad was going
}

// formations.md 11.4 steps 2-5 for one man in cell `at` against Q's cell `q` (`guessed`: Q is a guess).
CellXY World::chooseCoverCell(CellXY at, CellXY q, bool guessed, const std::vector<CellXY>& offsets,
                              const std::vector<std::uint64_t>& reserved) const {
    const GameplayGrid& grid = *config_.grid;
    const std::uint32_t here = coverRank(at, q);
    CellXY chosen = at;
    // 11.4 step 2: stay in heavy cover or hidden; with a guessed Q, in light cover too.
    if (here == 2 || (guessed && here >= 1)) return chosen;
    // Steps 3-5, in tie order: the first candidate of a strictly higher rank than the best so far wins its
    // rank, and the first of rank 2 cannot be beaten (the shortcut of 11.4 "Cost"). The straight-walk check
    // runs last, only for a candidate that would win.
    std::uint32_t bestRank = here;
    for (const CellXY off : offsets) { // every offset within the search radius (constructor)
        const CellXY c{at.x + off.x, at.y + off.y};
        if (!grid.inBounds(c.x, c.y) ||
            !grid.passable(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Foot) ||
            featureOfCell(config_.grid, c) != Feature::None ||
            std::binary_search(reserved.begin(), reserved.end(), cellKey(c)))
            continue;
        const std::uint32_t rank = coverRank(c, q);
        if (rank <= bestRank || !coverWalkClear(at, c, guessed)) continue;
        chosen = c;
        bestRank = rank;
        if (rank == 2) break;
    }
    return chosen;
}

void World::takeCover(std::uint32_t si, const std::vector<CellXY>& offsets) {
    Squad& s = squads_[si];
    const CombatRules& rules = *rules_;
    Vec2 sum{};
    std::uint32_t count = 0;
    for (const auto m : s.members) {
        if (hp_[m] <= 0) continue;
        sum = sum + soldierPosition(m);
        ++count;
    }
    if (count == 0) return;
    const Vec2 centroid = sum * (Scalar(1) / static_cast<Scalar>(count));
    bool guessed = false;
    s.coverThreat = threatPoint(s, centroid, s.heading, guessed);
    s.hasCoverThreat = true;
    const CellXY q = cellOf(s.coverThreat);

    // Reserved cells: every living soldier's cover cell, kept sorted; each seeker takes its own out first
    // (11.5: a man counts his own reserved cell as free) and puts its new one in.
    reserved_.clear();
    for (std::uint32_t j = 0; j < posX_.size(); ++j)
        if (hasCover_[j] && hp_[j] > 0) reserved_.push_back(cellKey({coverX_[j], coverY_[j]}));
    std::sort(reserved_.begin(), reserved_.end());

    for (const auto m : s.members) {
        // buildings.md 7.3: a man inside (an Exiting squad's) is never a cover seeker.
        // engineers.md 5 step 2: nor is the placer (his cover cell was cleared when he became it).
        if (hp_[m] <= 0 || inside(m) || aboard(m) || m == s.breachPlacer || dragging_[m] != kNoSoldier ||
            bearing_[m] != kNoSoldier || !rules.classSight(classOf(m)).usesCover)
            continue; // drills.md 6: a dragger's goal and cover cell are the drag's; crossing.md 5.3: a
                      // bearer's
        // m is alive, so its own cover cell was collected above. Two men may share a cell (one who stays on a
        // cell someone else reserved); each holder put in one copy and takes out one, so m's is still there.
        // Checked anyway: erasing end() or a different key would be undefined or wrong.
        if (hasCover_[m]) {
            const std::uint64_t own = cellKey({coverX_[m], coverY_[m]});
            const auto it = std::lower_bound(reserved_.begin(), reserved_.end(), own);
            if (it != reserved_.end() && *it == own) reserved_.erase(it);
        }
        const CellXY at = cellOf(soldierPosition(m));
        const CellXY chosen = chooseCoverCell(at, q, guessed, offsets, reserved_);
        if (!(chosen == at)) {
            const Vec2 centre = GameplayGrid::cellCentre(std::uint32_t(chosen.x), std::uint32_t(chosen.y));
            goalX_[m] = centre.x;
            goalY_[m] = centre.y;
        }
        hasCover_[m] = 1;
        coverX_[m] = chosen.x;
        coverY_[m] = chosen.y;
        const std::uint64_t key = cellKey(chosen);
        reserved_.insert(std::upper_bound(reserved_.begin(), reserved_.end(), key), key);
    }
}

void World::takeCoverUnderFire(std::uint32_t si) {
    if (!groupDash(si)) takeCover(si, underFireOffsets_);
}

// formations.md 14.3 (#1365): a squad caught in the open runs, together, to one block of cover close enough
// to be worth it. Vehicles need no test of their own: their classes do not use cover, so they give no men.
bool World::groupDash(std::uint32_t si) {
    Squad& s = squads_[si];
    const CoverUseRules& u = rules_->coverUse;
    if (!u.present || u.dashRadiusCells == 0 || s.breachPlacer != kNoSoldier) return false;

    // The men, their mean position C and its cell.
    std::vector<std::uint32_t> men;
    Vec2 sum{};
    for (const auto m : s.members) {
        if (hp_[m] <= 0 || inside(m) || aboard(m) || dragging_[m] != kNoSoldier ||
            bearing_[m] != kNoSoldier || !rules_->classSight(classOf(m)).usesCover)
            continue;
        men.push_back(m);
        sum = sum + soldierPosition(m);
    }
    if (men.size() < 2) return false;
    const auto count = static_cast<std::int32_t>(men.size());
    const Vec2 centroid = sum * (Scalar(1) / static_cast<Scalar>(count));
    const CellXY at = cellOf(centroid);
    const std::optional<Vec2> threat = seenThreat(s, centroid); // 11.3 rules 1-2: never from a guess
    if (!threat) return false;
    const CellXY q = cellOf(*threat);

    // Is it needed?
    Scalar here = 0;
    for (const auto m : men) {
        const std::uint32_t rank = coverRank(cellOf(soldierPosition(m)), q);
        here += rank == 2 ? Scalar(1) : rank == 1 ? u.dashLightValue : Scalar(0);
    }
    const auto gain = static_cast<Scalar>(u.dashGainMen);
    if (static_cast<Scalar>(count) - here < gain) return false;

    // Cells other squads' living men have reserved; each man's new cell joins them below.
    reserved_.clear();
    for (std::uint32_t j = 0; j < posX_.size(); ++j)
        if (hasCover_[j] && hp_[j] > 0 && squadOf_[j] != si)
            reserved_.push_back(cellKey({coverX_[j], coverY_[j]}));
    std::sort(reserved_.begin(), reserved_.end());

    // The rank of every cell an anchor's block can hold, worked out on first use; 0 = not usable.
    const GameplayGrid& grid = *config_.grid;
    const std::int32_t radius = u.dashRadiusCells, block = u.dashBlockCells;
    const std::int32_t reach = radius + block, side = 2 * reach + 1;
    constexpr std::uint8_t kUnknown = 255;
    std::vector<std::uint8_t> ranks(static_cast<std::size_t>(side) * static_cast<std::size_t>(side),
                                    kUnknown);
    const auto usableRank = [&](CellXY c) -> std::uint32_t {
        std::uint8_t& r = ranks[static_cast<std::size_t>(c.y - at.y + reach) * std::size_t(side) +
                                static_cast<std::size_t>(c.x - at.x + reach)];
        if (r == kUnknown) {
            const bool usable = grid.inBounds(c.x, c.y) &&
                                grid.passable(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Foot) &&
                                featureOfCell(config_.grid, c) == Feature::None &&
                                !std::binary_search(reserved_.begin(), reserved_.end(), cellKey(c));
            r = usable ? static_cast<std::uint8_t>(coverRank(c, q)) : std::uint8_t(0);
        }
        return r;
    };

    // Which block? Anchors in y, x order; the highest score wins, the first of equals.
    const Vec2 toThreat = *threat - centroid;
    const Scalar threatM = length(toThreat);
    Vec2 onward{}; // on the move: toward the current waypoint
    if (s.moving)
        onward =
            (s.path.empty() ? s.destination : s.path[std::min<std::size_t>(s.pathNext, s.path.size() - 1)]) -
            centroid;
    const Scalar onwardM = length(onward);
    std::optional<CellXY> anchor;
    Scalar best = 0;
    for (std::int32_t dy = -radius; dy <= radius; ++dy)
        for (std::int32_t dx = -radius; dx <= radius; ++dx) {
            const CellXY a{at.x + dx, at.y + dy};
            if (dx * dx + dy * dy > radius * radius || usableRank(a) == 0) continue;
            const Vec2 off = Vec2{static_cast<Scalar>(dx), static_cast<Scalar>(dy)} * kCellSizeM;
            const Scalar near = threatM > 0 ? dot(off, toThreat) / threatM : Scalar(0);
            if (s.moving) {
                if (threatM - near < u.dashStandoffM) continue;
                if (onwardM > 0 && dot(off, onward) / onwardM < -u.dashBackM) continue;
            } else if (near > u.dashForwardM) {
                continue;
            }
            std::int32_t heavy = 0, light = 0;
            for (std::int32_t j = -block; j <= block; ++j)
                for (std::int32_t i = -block; i <= block; ++i) {
                    const std::uint32_t rank = usableRank({a.x + i, a.y + j});
                    heavy += rank == 2;
                    light += rank == 1;
                }
            const std::int32_t x = std::min(heavy, count), y = std::min(light, count - x);
            const Scalar score = static_cast<Scalar>(x) + u.dashLightValue * static_cast<Scalar>(y) -
                                 length(off) / u.dashMetresPerMan;
            if (score < here + gain - Scalar(1e-4) || (anchor && score <= best)) continue;
            if (!coverWalkClear(at, a)) continue; // last: only for an anchor that would win
            anchor = a;
            best = score;
        }
    if (!anchor) return false;

    // Who goes where, in member order.
    Scalar farthest = 0;
    for (const auto m : men) {
        const Vec2 pos = soldierPosition(m);
        const CellXY own = cellOf(pos);
        std::optional<CellXY> pick;
        std::uint32_t pickRank = 0;
        Scalar pickD2 = 0;
        for (std::int32_t j = -block; j <= block; ++j)
            for (std::int32_t i = -block; i <= block; ++i) {
                const CellXY c{anchor->x + i, anchor->y + j};
                const std::uint32_t rank = usableRank(c);
                if (rank == 0 || rank < pickRank ||
                    std::binary_search(reserved_.begin(), reserved_.end(), cellKey(c)))
                    continue;
                const Scalar d2 =
                    lengthSq(GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y)) - pos);
                if (rank == pickRank && d2 >= pickD2) continue;
                if (!(c == own) && !coverWalkClear(own, c)) continue;
                pick = c;
                pickRank = rank;
                pickD2 = d2;
            }
        // No cell of the block for him: 11.4's own search, round the cells already taken.
        const CellXY cell = pick ? *pick : chooseCoverCell(own, q, false, underFireOffsets_, reserved_);
        const Vec2 goal =
            cell == own ? pos : GameplayGrid::cellCentre(std::uint32_t(cell.x), std::uint32_t(cell.y));
        goalX_[m] = goal.x;
        goalY_[m] = goal.y;
        hasCover_[m] = 1;
        coverX_[m] = cell.x;
        coverY_[m] = cell.y;
        const std::uint64_t key = cellKey(cell);
        reserved_.insert(std::upper_bound(reserved_.begin(), reserved_.end(), key), key);
        farthest = std::max(farthest, length(goal - pos));
    }
    s.coverThreat = *threat;
    s.hasCoverThreat = true;
    // On the move: down until the last man is there and has settled (drills.md 3's pause at the least).
    if (s.moving)
        s.reactUntil = tick_ + std::min(kMaxReactTicks,
                                        secondsToTicks(std::max(rules_->drills.reactPauseS,
                                                                farthest / coverRunSpeed() + u.dashSettleS)));
    return true;
}

// Read-only order preview (#909, formations.md 11). For each request, in list order: what orderMove()
// would do to the squad (clamp and snap the destination, the #420 re-slot), where updateFormations() would
// put each man once the leader is at the destination (slot order, 3.3 sides, jitter, followerGoal's snap),
// and what takeCover() would do with the men standing there (Q from 11.3, then 11.4 per seeker in member
// order). The men's real halt is within arriveRadius of the slot, so a slot on a cell edge may land in the
// next cell.
std::vector<HaltPlan> World::planHalts(std::span<const HaltPlanRequest> requests) const {
    std::vector<HaltPlan> out;
    out.reserve(requests.size());
    // Cover cells held by men of the squads being planned are released by the move order (11.5).
    std::vector<std::uint8_t> planned(squads_.size(), 0);
    for (const HaltPlanRequest& r : requests)
        if (r.squad < squads_.size()) planned[r.squad] = 1;
    const bool coverOn = rules_ && config_.grid;
    std::vector<std::uint64_t> reserved;
    if (coverOn)
        for (std::uint32_t j = 0; j < posX_.size(); ++j)
            if (hasCover_[j] && hp_[j] > 0 && !planned[squadOf_[j]])
                reserved.push_back(cellKey({coverX_[j], coverY_[j]}));
    std::sort(reserved.begin(), reserved.end());

    for (const HaltPlanRequest& r : requests) {
        HaltPlan& plan = out.emplace_back();
        plan.squad = r.squad;
        // (std::isfinite: <cmath> is included at the top of this file, an unchanged line.)
        if (r.squad >= squads_.size() || !std::isfinite(r.destination.x) || !std::isfinite(r.destination.y))
            continue;
        const Squad& s = squads_[r.squad];
        const std::uint32_t leader = leaderFor(s);
        if (leader == kNoSoldier) continue;
        const Formation formation = resolveFormation(r.formation);
        // The Move's final heading as the command would keep it (unitHeading, as the Move case does): it is
        // the halt's heading and Q's rule 2a (#999). Without one, Q ignores any final heading the squad holds
        // now, as the new Move clears it.
        const std::optional<Vec2> finalHeading = r.hasFinalHeading ? unitHeading(r.heading) : std::nullopt;
        const Vec2 heading = finalHeading ? *finalHeading : spawnHeading(r.heading);

        // orderMove(): the destination is clamped onto the map and, with a path finder, snapped to enterable
        // ground (no such ground near: the move fails and nobody halts anywhere new).
        Vec2 dest = r.destination;
        if (paths_) {
            const MoveRequest req = moveRequest(leader, dest);
            if (req.status != MoveRequest::Status::Ok) continue;
            dest = req.destination;
        }
        plan.destination = dest;

        // updateFormations(): slot order and sides (the re-slot, if this order would make one), then the
        // slots the followers walk to; the leader's is the destination.
        const FormationRow& form = formations_.row(formation);
        const auto assignment = computeSlotAssignment(s, formation, leader, dest);
        const std::vector<std::uint32_t>& order =
            assignment ? assignment->order : (s.slotOrder.empty() ? s.members : s.slotOrder);
        const auto sideOf = [&](std::uint32_t m) {
            if (assignment)
                for (const auto& [who, side] : assignment->sides)
                    if (who == m) return side;
            return side_[m];
        };
        std::vector<std::pair<std::uint32_t, Vec2>> slots;
        const bool oneFile = formation == Formation::Column;
        std::uint32_t slotRight = 1, slotLeft = 2, slotNext = 1;
        for (const auto m : order) {
            if (hp_[m] <= 0 || inside(m) || aboard(m) || m == s.breachPlacer) continue;
            if (m == leader) {
                slots.emplace_back(m, dest);
                continue;
            }
            std::uint32_t& next = oneFile ? slotNext : (sideOf(m) == 0 ? slotRight : slotLeft);
            const Vec2 offset =
                toWorld(formationOffset(formation, next, form) + formationJitter(m, form), heading);
            next += oneFile ? 1 : 2;
            Vec2 goal = dest + offset;
            if (config_.grid) { // followerGoal(): a slot on a cell he cannot enter moves to the nearest that
                                // he can
                const Mobility mobility = mobilityOf(m);
                if (mobility == Mobility::Foot) {
                    goal = wallRank(*config_.grid, goal, dest, formation, form, next - (oneFile ? 1 : 2));
                    goal = besideLine(*config_.grid, goal, dest);
                }
                if (const CellXY cell = cellOf(goal); !enterable(cell, mobility))
                    if (const auto snapped = snapGoal(cell, mobility, cellOf(soldierPosition(m))))
                        goal = GameplayGrid::cellCentre(std::uint32_t(snapped->x), std::uint32_t(snapped->y));
                if (mobility == Mobility::Foot) goal = outsideFacade(*this, buildings_, goal);
            }
            slots.emplace_back(m, goal);
        }
        if (slots.empty()) continue;
        Vec2 sum{};
        for (const auto& [m, at] : slots)
            sum = sum + at;
        const Vec2 centroid = sum * (Scalar(1) / static_cast<Scalar>(slots.size()));

        bool guessed = false;
        std::optional<CellXY> q;
        plan.threat = centroid;
        if (coverOn) {
            plan.threat = threatPoint(s, centroid, heading, finalHeading, guessed);
            plan.threatGuessed = guessed;
            q = cellOf(plan.threat);
        }
        // takeCover(): the men in member order, each against what the men before him reserved.
        for (const auto m : s.members) {
            const auto it =
                std::find_if(slots.begin(), slots.end(), [&](const auto& p) { return p.first == m; });
            if (it == slots.end()) continue;
            HaltPlanMember& pm = plan.members.emplace_back();
            pm.soldier = m;
            pm.slot = pm.stand = it->second;
            pm.slotCell = pm.coverCell = cellOf(pm.slot);
            if (!q) continue;
            const bool usesCover = rules_->classSight(classOf(m)).usesCover;
            pm.seeker = usesCover && dragging_[m] == kNoSoldier && bearing_[m] == kNoSoldier; // #1256
            if (pm.seeker) {
                pm.coverCell = chooseCoverCell(pm.slotCell, *q, guessed, coverOffsets_, reserved);
                const std::uint64_t key = cellKey(pm.coverCell);
                reserved.insert(std::upper_bound(reserved.begin(), reserved.end(), key), key);
                if (!(pm.coverCell == pm.slotCell))
                    pm.stand = GameplayGrid::cellCentre(std::uint32_t(pm.coverCell.x),
                                                        std::uint32_t(pm.coverCell.y));
            }
            if (usesCover) {
                pm.rank = coverRank(pm.coverCell, *q);
                pm.hidden =
                    pm.rank == 2 &&
                    coverAgainst(config_.grid, *rules_, pm.coverCell, *q, true).cover != CoverClass::Heavy;
            }
        }
    }
    return out;
}

HaltPlan World::planHalt(std::uint32_t squad, Vec2 destination, Vec2 heading, Formation formation,
                         bool hasFinalHeading) const {
    const HaltPlanRequest request{.squad = squad,
                                  .destination = destination,
                                  .heading = heading,
                                  .formation = formation,
                                  .hasFinalHeading = hasFinalHeading};
    return planHalts(std::span<const HaltPlanRequest>(&request, 1)).front();
}

// Formation movement (#9, after Jurney's Company of Heroes squad formations, research 03 §3.2). Per
// moving squad, in squad order:
// - The leader (lowest living index) walks to the destination, straight without a grid or along its A*
//   waypoints with one (#143).
// - Each follower's goal is its slot around where the leader will be the row's lead_s from now, along
//   his route (never past the destination), so the squad flows ahead instead of chasing the leader's back.
//   The squad faces that point, turning at most the row's turn_rate_deg_s (#411).
// - Speed: a follower's factor follows how far behind its slot around the leader's *current* position it is,
//   continuously from ease_factor (a pace band ahead) through 1 (at the slot) to hurry_factor (a band behind)
//   (formations.md 4.3, #105). Measured along the heading only, so sideways shuffling never changes pace.
// Dead members drop out of the slot order, so the formation closes up. Once the leader is at the
// destination, the slots are the halt positions.
void World::updateFormations() {
    std::vector<RouteCut> cuts;
    std::fill(speedFactor_.begin(), speedFactor_.end(), Scalar(1));
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        const std::uint32_t was = s.leader;
        refreshLeader(s);
        // buildings.md 5.2: an Entering squad's men outside walk to door D; one whose straight walk there is
        // not clear follows the approach path's breadcrumbs instead (#143 rule a), so a building or wall
        // between him and D cannot hold him outside for ever.
        if (s.garrisonState == GarrisonState::Entering) {
            if (tick_ < s.packUntil) continue; // arcs.md 5.4: nobody walks until the team has packed up
            // building-fire.md 5, 7 (#1036): once b is on fire its men outside hold where they are.
            if (fireOn_ && onFire(s.garrisonBuilding)) continue;
            const Vec2 d = GameplayGrid::cellCentre(std::uint32_t(s.door.x), std::uint32_t(s.door.y));
            for (const auto m : s.members)
                if (hp_[m] > 0 && !inside(m)) {
                    const Vec2 goal = followerGoal(s, m, d);
                    goalX_[m] = goal.x;
                    goalY_[m] = goal.y;
                }
            continue;
        }
        // transport.md 5.2 (#400): a Boarding squad's men outside walk to the ramp R(c) of this tick, with
        // the approach path's breadcrumbs as at a door; nobody of an Aboard squad walks.
        if (s.mountState == MountState::Boarding) {
            if (tick_ < s.packUntil) continue;
            const Vec2 r = rampPoint(s.mountCarrier);
            for (const auto m : s.members)
                if (hp_[m] > 0 && !aboard(m)) {
                    const Vec2 goal = followerGoal(s, m, r);
                    goalX_[m] = goal.x;
                    goalY_[m] = goal.y;
                }
            continue;
        }
        if (s.mountState == MountState::Aboard) continue;
        // buildings.md 10.2: an exiting squad whose leader is still inside holds (exitStep paths from him
        // once he is out); transport.md 7.2 the same for a leader still aboard.
        if (s.leader != kNoSoldier && (inside(s.leader) || aboard(s.leader))) continue;
        // A new leader on a path move (#143) may stand where the old path is no straight walk away (behind
        // a wall the old leader had already passed): the move is re-ordered from the new leader, so it
        // waits for a fresh path. Gridless moves need nothing (the leader walks straight anyway).
        if (paths_ && s.moving && s.leader != was && s.leader != kNoSoldier &&
            (!s.path.empty() || s.pathTicket != 0))
            orderMove(si, s.destination, s.formation);
        if (!s.moving || s.leader == kNoSoldier || s.pathTicket != 0) continue; // waiting: hold
        if (tick_ < s.reactUntil) continue; // drills.md 3: on the ground after a contact, no new goals
        if (tick_ < s.packUntil) continue;  // arcs.md 5.4: packing up, no new goals
        const Vec2 lead = soldierPosition(s.leader);
        // drills.md 4 "the formation step during a bound": phase A, team B gets no new goal (it holds or
        // walks to its cover cells); phase B, only team B gets goals, around where the leader IS (the leader
        // is down: no look-ahead, no new heading, no goal for him or team A).
        const bool phaseB = s.boundPhase == 2;
        // With a path (#143) the leader walks to path[pathNext]; on foot it moves on to the next waypoint
        // once within arriveRadius (a vehicle's pursuePath() does that itself, in moveOne()). `remaining`
        // runs along the rest of the path, so follower goals still stop at the destination.
        Vec2 aim = s.destination;
        if (!s.path.empty()) {
            const auto size = static_cast<std::uint32_t>(s.path.size());
            if (!drives_[s.leader])
                while (s.pathNext + 1 < size &&
                       lengthSq(s.path[s.pathNext] - lead) <= config_.arriveRadius * config_.arriveRadius)
                    ++s.pathNext;
            aim = s.path[std::min(s.pathNext, size - 1)];
        }
        Scalar remaining = length(aim - lead);
        for (std::size_t k = std::size_t(s.pathNext) + 1; k < s.path.size(); ++k)
            remaining += length(s.path[k] - s.path[k - 1]);
        if (!phaseB) {
            goalX_[s.leader] = aim.x;
            goalY_[s.leader] = aim.y;
        }
        // orders.md 3 rule 1: the look-ahead uses the paced speed.
        const PaceRule* pace = paceRule(s);
        const Scalar paced = walkSpeed() * (pace ? pace->speedMult : Scalar(1));
        const FormationRow& form = formationRow(s);
        const Scalar ahead = std::min(paced * form.leadS, remaining);
        // #411: `predicted` is `ahead` metres along the leader's route (round the waypoints' corners, not
        // straight on along the current leg), and the formation turns toward it at no more than
        // turn_rate_deg_s. So a path's corners turn the wedge gradually and early, instead of swinging
        // every follower's slot at once (which walked the men on the arms backwards).
        const Vec2 predicted = phaseB ? lead : alongRoute(s.path, s.pathNext, lead, aim, ahead);
        const Vec2 look = predicted - lead; // zero in phase B: the heading does not turn
        if (const Scalar lookLen = length(look); lookLen > config_.arriveRadius)
            s.heading = turnToward(s.heading, look * (Scalar(1) / lookLen),
                                   formationTurnStep_[formationIndex(s.formation)]);
        else if (s.hasFinalHeading && !phaseB && remaining <= config_.arriveRadius)
            // orders.md 5.1 (#910): the leader is at the end of the route: swing the formation to the heading
            // the player asked for, at the formation's turn rate; the followers walk round to their new
            // slots, and the move ends once they are there.
            s.heading =
                turnToward(s.heading, s.finalHeading, formationTurnStep_[formationIndex(s.formation)]);
        routeCuts(*this, s, predicted, cuts);
        const bool finalRank = lengthSq(s.destination - predicted) < kCellSizeM * kCellSizeM;
        // formations.md 3.3 (#106): a line or wedge follower keeps his side: the living right-side followers
        // take slots 1, 3, 5, ..., the left-side ones 2, 4, 6, ..., each in slot order. A column is one
        // file: every follower takes the next slot.
        const bool oneFile = s.formation == Formation::Column;
        std::uint32_t slotRight = 1, slotLeft = 2, slotNext = 1;
        for (auto m : s.slotOrder.empty() ? s.members : s.slotOrder) { // #420
            // Men inside or aboard: skipped (buildings.md 10.2, transport.md 7.2); so is the placer, who
            // walks to P (engineers.md 5 step 2).
            if (m == s.leader || hp_[m] <= 0 || inside(m) || aboard(m) || m == s.breachPlacer) continue;
            std::uint32_t& next = oneFile ? slotNext : (side_[m] == 0 ? slotRight : slotLeft);
            const Vec2 offset =
                toWorld(formationOffset(s.formation, next, form) + formationJitter(m, form), s.heading);
            next += oneFile ? 1 : 2;
            // The resting team keeps its goals; the slot counters above still count it, so the rushing team's
            // slots are the ones the whole squad would have.
            if (s.boundPhase != 0 && boundTeam(s.leader, m) == (phaseB ? 0 : 1)) continue;
            Vec2 slot = predicted + offset;
            if (config_.grid && !s.path.empty() && mobilityOf(m) == Mobility::Foot) {
                if (finalRank) {
                    const auto nominal = s.destination + offset;
                    const auto fit = wallRank(*config_.grid, nominal, s.destination, s.formation, form,
                                              next - (oneFile ? 1 : 2));
                    if (fit != nominal) slot = fit;
                }
                if (remaining <= config_.arriveRadius) slot = besideLine(*config_.grid, slot, s.destination);
                if (!cuts.empty())
                    slot = throughCut(*config_.grid, cuts, soldierPosition(m), slot, offset, finalRank);
            }
            const Vec2 goal = followerGoal(s, m, slot);
            goalX_[m] = goal.x;
            goalY_[m] = goal.y;
            const Scalar behind = dot(lead + offset - soldierPosition(m), s.heading);
            speedFactor_[m] = formationPaceFactor(form, behind);
        }
    }
}

void World::updateMovement() {
    if (paths_) takePaths();
    updateFormations();
    holdBearers(); // crossing.md 5.3: nothing else moves a fetching or lifting bearer
    const Scalar baseStep = walkSpeed() * kTickSeconds;
    const Scalar arriveSq = config_.arriveRadius * config_.arriveRadius;
    const std::size_t n = posX_.size();
    // moved_ (spotting's "moving" posture) is whether the position changed in this pass.
    for (std::uint32_t i = 0; i < n; ++i)
        moved_[i] = 0;
    std::fill(blocked_.begin(), blocked_.end(), std::uint8_t(0));
    for (std::uint32_t i = 0; i < n; ++i) {
        // The dead stay where they fell; buildings.md 6.1; vehicles.md 8.5: an immobilised vehicle never
        // moves or turns again.
        if (hp_[i] <= 0 || inside(i) || aboard(i) || immobilised_[i]) {
            climbs_[i] = {};
            continue;
        }
        const Scalar wasX = posX_[i], wasY = posY_[i];
        const bool carrying = dragging_[i] != kNoSoldier && dragCarrying(i); // before he moves
        moveOne(i, baseStep, arriveSq);
        moved_[i] = posX_[i] != wasX || posY_[i] != wasY;
        if (carrying) { // drills.md 6, 7: the wounded man's position follows the dragger's after he moves
            posX_[dragging_[i]] = posX_[i];
            posY_[dragging_[i]] = posY_[i];
        }
        // crossing.md 5.4: a carried man's position follows his bearer's after every step, moved or not.
        if (static_cast<CarryPhase>(carryPhase_[i]) == CarryPhase::Carrying) carryAfterMove(i);
    }
    advanceCarries(); // crossing.md 5.3: fetching ends within arriveRadius, then the lift, then the carry
    crawlWounded();   // drills.md 6: the wounded who crawl, after the walkers
    // A move ends when every living member is at its goal. With a grid (#143) it also needs the path
    // found and its last waypoint reached, and a follower that blockedStep() kept from moving at all this
    // tick (stuck against a wall short of its goal) counts as there once the leader is.
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        if (!s.moving) continue;
        if (s.pathTicket != 0 || s.pathNext + 1 < s.path.size()) continue;
        // drills.md 3: a squad on the ground holds its dive positions as goals, so every man is "at goal" and
        // the move would end short of its destination. It ends after the pause, as built.
        if (tick_ < s.reactUntil || tick_ < s.packUntil) continue; // arcs.md 5.4: nor while packing up
        // drills.md 4 "arrival": a move cannot end in the middle of a bound; the bound ends within length_m
        // of the destination, so the last stretch is walked together.
        if (s.boundPhase != 0) continue;
        bool arrived = true;
        for (auto m : s.members) {
            // buildings.md 10.2: an exiting squad's move cannot end while a man is still inside.
            // engineers.md 5 step 1: the rest of the squad arrives and halts as built while the placer (not
            // the leader) walks to P and works, so he does not hold the move open.
            if (m == s.breachPlacer && m != s.leader) continue;
            if (hp_[m] > 0 && (inside(m) || aboard(m) || (!atGoal(m) && !(m != s.leader && blocked_[m])))) {
                arrived = false;
                break;
            }
        }
        if (arrived && config_.grid && s.leader != kNoSoldier && !atGoal(s.leader)) arrived = false;
        // orders.md 5.1 (#910): an infantry move with a final heading ends once the formation has swung round
        // to it (updateFormations() turns it at the leader's end of the route; turnToward() lands on it
        // exactly: vehicle.cpp's turnToward() returns `dir` itself once within one step, so the equality
        // below is reached, not approached). A hull pivots after the move ends instead, below.
        if (arrived && s.hasFinalHeading && s.leader != kNoSoldier && !chassisFor(s.leader) &&
            s.heading != s.finalHeading)
            arrived = false;
        if (arrived) {
            s.moving = false;
            if (s.hasFinalHeading && s.leader != kNoSoldier)
                if (const auto chassis = chassisFor(s.leader); chassis && chassis->minTurnRadius <= 0) {
                    // orders.md 5.1: a tracked hull pivots in place to the heading, as Face does (a point
                    // ahead of it along the heading); a wheeled one cannot, and keeps the heading it has.
                    const Vec2 at = soldierPosition(s.leader);
                    facing_[s.leader] = 1;
                    faceX_[s.leader] = at.x + s.finalHeading.x * kFinalHeadingAimM;
                    faceY_[s.leader] = at.y + s.finalHeading.y * kFinalHeadingAimM;
                    s.heading = s.finalHeading;
                }
            s.fallingBack = false; // orders.md 6: the run ends on arrival
            halted_[si] = 1;       // formations.md 11.2 rule 1
            markHalt(s);           // indirect-fire.md 3.2; arcs.md 5.2, 6
        }
    }
}

// A wall is a line through the middle of its cell. Stop short of the face,
// plant, transfer weight across the cap, land and recover before stepping off.
// Hold the point along the wall while climbing, even if the slot moves sideways.
bool World::wallStep(std::uint32_t i, Vec2& to, Scalar baseStep) {
    WallClimb& climb = climbs_[i];
    const auto& squad = squads_[squadOf_[i]];
    auto cancel = [&]() {
        climb = {};
        return false;
    };
    if (!config_.data || !config_.grid || !squad.moving || squad.path.empty() ||
        mobilityOf(i) != Mobility::Foot || squadReacting(squadOf_[i]) ||
        soldierSuppressionState(i) == SuppressionState::Pinned || dragging_[i] != kNoSoldier ||
        squad.breachPlacer == i || !(baseStep > 0))
        return cancel();
    const auto& grid = *config_.grid;
    const Vec2 p = soldierPosition(i);
    const auto cell = cellOf(p);
    if (featureOfCell(&grid, cell) != Feature::Wall) return cancel();
    const auto centre = GameplayGrid::cellCentre(cell.x, cell.y);
    const auto height = config_.data->featureHeightM[static_cast<std::size_t>(Feature::Wall)];
    if (!(height > 0)) return cancel();

    constexpr Scalar plant = kCellSizeM / 2 - Scalar(0.22);
    if (!climb.active()) {
        const auto wall = [&](int x, int y) { return featureOfCell(&grid, {x, y}) == Feature::Wall; };
        const bool row = wall(cell.x - 1, cell.y) || wall(cell.x + 1, cell.y);
        const bool col = wall(cell.x, cell.y - 1) || wall(cell.x, cell.y + 1);
        const Vec2 delta = to - p;
        const bool acrossY = row == col ? std::abs(delta.y) >= std::abs(delta.x) : row;
        const Scalar advance = acrossY ? delta.y : delta.x;
        if (advance == 0) return false;
        const Vec2 n = acrossY ? Vec2{0, advance > 0 ? Scalar(1) : Scalar(-1)}
                               : Vec2{advance > 0 ? Scalar(1) : Scalar(-1), 0};
        const Scalar side = dot(p - centre, n);
        if (side >= 0) return false;
        const Scalar beyond = dot(soldierGoal(i) - centre, n);
        // An explicit stop on the line is cover. A waypoint on the centreline
        // counts only when the next leg continues across it. Never oscillate
        // over a final target at exactly the middle of a wall.
        if (beyond < 0 || (beyond == 0 && (i != squad.leader || squad.pathNext + 1 >= squad.path.size() ||
                                           dot(squad.path[squad.pathNext + 1] - centre, n) <= 0)))
            return false;
        // Brake before contact. End the last approach step exactly at the plant.
        if (side < -plant - Scalar(0.001)) {
            const Scalar step = std::min(length(delta), baseStep);
            const Scalar fraction = std::min(step / length(delta), (-plant - side) / std::abs(advance));
            to = p + delta * fraction;
            return false;
        }
        // A diagonal arrival can enter through a panel end. Never snap it back
        // to the usual plant, or move the centre through a blocked landing.
        const Vec2 land = p + n * (plant - side);
        if (blockedStep(i, p, land) != land) {
            to = p;
            return false;
        }
        climb.direction = acrossY ? (advance > 0 ? 3 : 4) : (advance > 0 ? 1 : 2);
        climb.start = side;
        // Horizontal traverse plus the ascent and descent at the loaded walking pace.
        climb.duration = static_cast<std::uint32_t>(
            std::clamp(std::ceil((kCellSizeM + 2 * height) / baseStep), Scalar(1), Scalar(65535)));
        climb.elapsed = 0;
    }
    const Vec2 n = climb.normal();
    const Scalar side = dot(p - centre, n);
    if (climb.elapsed == climb.duration) return cancel();
    ++climb.elapsed;
    const Scalar t = std::clamp((climb.phase() - Scalar(0.22)) / Scalar(0.60), Scalar(0), Scalar(1));
    const Scalar eased = t * t * (3 - 2 * t);
    const Scalar offset = climb.start + (plant - climb.start) * eased;
    const Vec2 next = t == 0 || (t == 1 && side >= plant - Scalar(0.0001)) ? p : p + n * (offset - side);
    to = blockedStep(i, p, next);
    if (to != next) {
        to = p;
        return cancel();
    }
    return true;
}

// One living soldier's movement for this tick: the vehicle mover, or a walk towards its goal.
void World::moveOne(std::uint32_t i, Scalar baseStep, Scalar arriveSq) {
    // Vehicles ignore speedFactor_: it only paces formation followers, and a vehicle squad has a single
    // member, its leader.
    Squad& s = squads_[squadOf_[i]];
    const PaceRule* pace = paceRule(s);
    if (auto chassis = chassisFor(i)) {
        // orders.md 3 rule 1: a vehicle already drives at its chassis maximum, so fast is normal and careful
        // halves it. Applied while stopping too: it only lowers the target speed, and the mover brakes down
        // to it.
        if (pace) chassis->maxSpeed *= std::min(pace->speedMult, Scalar(1));
        VehicleState v{soldierPosition(i), soldierHeading(i), speed_[i]};
        const VehicleState was = v;
        const bool pivoting = facing_[i] != 0;
        const bool onPath = s.moving && i == s.leader && !s.path.empty() && s.pathTicket == 0;
        const auto lookahead = [&](Scalar speed) {
            return std::max(config_.vehicleLookaheadMinM, speed * config_.vehicleLookaheadS);
        };
        // One tick of a manoeuvre leg (vehicles.md 9.6 steps 1-3 and 5; the guard below is step 4). A K-turn
        // still follows its carrot: the leg ends once the carrot is reachable (the K-turn is done), or when
        // its budget is used up. While ending the vehicle brakes, and at standstill it either starts the
        // next leg the other way (a K-turn that is not done and has legs left) or goes back to normal
        // driving. A back-off is one reverse leg with no "done" test.
        VehicleManoeuvre leg = VehicleManoeuvre::None; // the kind of leg this tick ran, for the guard
        const auto runLeg = [&] {
            leg = s.manoeuvre;
            bool done = false;
            if (leg == VehicleManoeuvre::KTurn) {
                std::size_t next = s.pathNext;
                const Vec2 carrot = pursuitCarrot(v.pos, s.path, next, lookahead(v.speed));
                s.pathNext = static_cast<std::uint32_t>(next);
                done = carrotReachable(v, carrot, chassis->minTurnRadius);
            }
            const bool ending = done || !(s.manoeuvreLeft > 0);
            s.manoeuvreLeft -= stepManoeuvre(v, *chassis, s.manoeuvreDir, s.manoeuvreSide, ending);
            if (!ending || v.speed != 0) return;
            if (leg == VehicleManoeuvre::KTurn && !done && s.manoeuvreLegs < config_.kturnMaxLegs) {
                s.manoeuvreDir = static_cast<std::int8_t>(-s.manoeuvreDir);
                ++s.manoeuvreLegs;
                s.manoeuvreLeft = chassis->minTurnRadius;
            } else {
                // Done, or a back-off; or leg kturnMaxLegs is over and the wheeled turn plan takes over.
                s.manoeuvre = VehicleManoeuvre::None;
            }
        };
        bool drovePath = false; // normal driving along the path this tick
        if (onPath && s.manoeuvre != VehicleManoeuvre::None) {
            runLeg();
        } else if (v.speed < 0) {
            // A reverse leg dropped under way (Stop, a new order): only brake this tick. The plans below
            // never see a negative speed.
            stepManoeuvre(v, *chassis, -1, s.manoeuvreSide, true);
        } else if (pivoting) { // orders.md 5: a Face pivot (the squad is halted: every move clears facing_)
            if (pivotVehicle(v, *chassis, {faceX_[i], faceY_[i]})) facing_[i] = 0;
        } else if (onPath) {
            // vehicles.md 9.6 (rule V4): a wheeled vehicle that stands with its carrot well off the nose and
            // inside its turning circle turns round with short legs at full lock, reversing first, instead
            // of swinging a loop.
            std::size_t next = s.pathNext;
            const Vec2 carrot = pursuitCarrot(v.pos, s.path, next, lookahead(v.speed));
            if (kturnStarts(v, *chassis, carrot, next + 1 == s.path.size(), config_.standingSpeed,
                            config_.vehicleArriveRadius)) {
                v.speed = 0;
                s.manoeuvre = VehicleManoeuvre::KTurn;
                s.manoeuvreDir = -1;
                s.manoeuvreSide = manoeuvreSide(v, carrot);
                s.manoeuvreLeft = chassis->minTurnRadius;
                s.manoeuvreLegs = 1;
                runLeg();
            } else {
                drovePath = true;
                const CornerPlan corners{.windowM = config_.cornerWindowM,
                                         .lookaheadMinM = config_.vehicleLookaheadMinM,
                                         .lookaheadS = config_.vehicleLookaheadS};
                // A vehicle under way whose carrot calls for a K-turn brakes to a stand first (the K-turn
                // starts there) instead of swinging its loop through whatever is beside the path.
                if (kturnWanted(v, *chassis, carrot, next + 1 == s.path.size(), config_.vehicleArriveRadius))
                    chassis->maxSpeed = 0;
                s.pathNext =
                    static_cast<std::uint32_t>(pursuePath(v, *chassis, s.path, s.pathNext, lookahead(v.speed),
                                                          config_.vehicleArriveRadius, &corners));
            }
        } else {
            stepVehicle(v, *chassis, {goalX_[i], goalY_[i]}, true, config_.vehicleArriveRadius);
        }
        // vehicles.md 9.7, the guard (#547): on a grid no step takes a vehicle from a cell it can enter into
        // one it cannot (or off the map). The step is undone, position and heading, and the vehicle stands.
        // A vehicle that already stands in such a cell (spawned there, or the cell changed under it) moves
        // freely, so it can drive out.
        bool blocked = false; // a block that counts toward maxBackoffs
        if (config_.grid) {
            const Mobility m = mobilityOf(i);
            if (!enterable(cellOf(v.pos), m) && enterable(cellOf(was.pos), m)) {
                v = {was.pos, was.heading, 0};
                if (leg != VehicleManoeuvre::None) {
                    // The leg is over. A K-turn leg's block counts (9.6 step 4), so a boxed-in vehicle fails
                    // its move instead of shunting for ever; a back-off's block was counted when it started.
                    s.manoeuvreLeft = 0;
                    blocked = leg == VehicleManoeuvre::KTurn;
                } else if (drovePath) {
                    blocked = true;
                } else {
                    // Not following a path (holding its rest point, a Face pivot, braking): it stands here
                    // now, so it does not push at the same cell every tick.
                    goalX_[i] = was.pos.x;
                    goalY_[i] = was.pos.y;
                }
            }
        }
        posX_[i] = v.pos.x;
        posY_[i] = v.pos.y;
        headX_[i] = v.heading.x;
        headY_[i] = v.heading.y;
        speed_[i] = v.speed;
        if (pivoting) {
            // Hold where the hull comes to rest along its new heading, so once the pivot is done the halted
            // vehicle does not steer back toward the rest point it had before it turned.
            const Vec2 rest = restPoint(i);
            goalX_[i] = rest.x;
            goalY_[i] = rest.y;
        }
        if (blocked) {
            // 9.7: every block on this path counts. Past maxBackoffs the move fails (the squad halts where
            // it stands, MoveFailed). Else, from normal driving, the vehicle backs off: one reverse leg, a
            // wheeled one swinging its nose toward the side its carrot is on. (A blocked K-turn leg just
            // ends; the K-turn goes on with its next leg.)
            ++s.backoffs; // at most maxBackoffs + 1: the move fails there
            if (s.backoffs > config_.maxBackoffs || !(chassis->manoeuvreSpeed > 0))
                return failMove(squadOf_[i]);
            if (drovePath) {
                std::size_t next = s.pathNext;
                const Vec2 carrot = pursuitCarrot(was.pos, s.path, next, lookahead(was.speed));
                s.manoeuvre = VehicleManoeuvre::BackOff;
                s.manoeuvreDir = -1;
                s.manoeuvreSide = manoeuvreSide(was, carrot);
                s.manoeuvreLeft = config_.backoffM;
                s.manoeuvreLegs = 1;
            }
        }
        return;
    }
    // orders.md 3 rule 1: soldierSpeed x pace x follower factor x suppression state. The pace applies only
    // while the squad moves: a halted squad's men walking to cover go at soldierSpeed x suppression
    // (formations.md 11.4).
    // engineers.md 5 step 2: the placer walks to P as a cover seeker does, whatever his squad is doing.
    // drills.md 4 "rushers" (#837): a man of the team that is bounding moves at walk x the fast pace's
    // speed_mult (and the follower factor as built), whatever the squad's pace.
    const bool rushing = soldierRushing(i);
    Scalar step = baseStep * speedFactor_[i];
    if (pace && s.moving && i != s.breachPlacer)
        step *= rushing ? rules_->pace(MovePace::Fast).speedMult : pace->speedMult;
    const bool toCover = !s.broken && !s.fallingBack && !rushing && soldierWalkingToCover(i);
    // combat.md 4.3-4.4: suppression slows a soldier down, unless its squad is broken and running or falling
    // back (orders.md 6).
    // formations.md 13.4 (#823), drills.md 3 (#836): a man walking to a cover cell gets up and runs (no
    // speed_mult), whether his squad is halted or on the move (a reaction's dive).
    if (const SuppressionStateRule* st = stateRule(i);
        st && !s.broken && !s.fallingBack && !toCover && !rushing) // a rush ignores it (4)
        step *= st->speedMult;
    // formations.md 14.4 (#1365): with run_to_cover he runs, without follower factor, pace or suppression.
    if (toCover && runsToCover()) step = coverRunSpeed() * kTickSeconds;
    // drills.md 6: a dragger with his man in tow goes at drag_mps, whatever his suppression or pace.
    if (dragging_[i] != kNoSoldier && dragCarrying(i)) step = rules_->drills.casDragMps * kTickSeconds;
    // crossing.md 5.3: a fetching bearer walks at the walk speed x his suppression speed_mult (no pace, no
    // follower factor); 5.4: a carrying bearer, and the leader of a squad with a bearer at work, at most
    // carry_mps.
    if (static_cast<CarryPhase>(carryPhase_[i]) == CarryPhase::Fetching) {
        const SuppressionStateRule* st = stateRule(i);
        step = baseStep * (st ? st->speedMult : Scalar(1));
    }
    if (const Scalar cap = carryStepCap(i); cap > 0) step = std::min(step, cap);
    const Scalar dx = goalX_[i] - posX_[i];
    const Scalar dy = goalY_[i] - posY_[i];
    const Scalar distSq = dx * dx + dy * dy;
    if (distSq <= arriveSq && !climbs_[i].active()) return;
    const Scalar dist = std::sqrt(distSq);
    Vec2 to{goalX_[i], goalY_[i]};
    if (dist > step) {
        const Scalar k = step / dist;
        to = {posX_[i] + dx * k, posY_[i] + dy * k};
    }
    if (config_.grid) {
        const Vec2 from = soldierPosition(i);
        if (wallStep(i, to, baseStep)) {
            posX_[i] = to.x;
            posY_[i] = to.y;
            return;
        }
        if (distSq <= arriveSq) return;
        to = blockedStep(i, from, to);
        // Wanted to move (we are past the arriveRadius early return above) but could not. Vehicles never
        // set it: a vehicle squad is one vehicle, its leader, and the arrival rule reads it for followers.
        blocked_[i] = to == from;
    }
    posX_[i] = to.x;
    posY_[i] = to.y;
}

std::optional<ChassisParams> World::chassisFor(std::uint32_t i) const {
    if (!drives_[i]) return std::nullopt;
    const UnitDef& def = config_.data->units[unitType_[i]];
    ChassisParams c = config_.data->chassis[static_cast<std::size_t>(*def.mobility)]; // drives_: set
    c.maxSpeed = def.speedOffroadKmh / Scalar(3.6);
    return c;
}

// Infantry are there within arriveRadius; a vehicle must also have stopped, within vehicleArriveRadius.
bool World::atGoal(std::uint32_t i) const {
    if (climbs_[i].active()) return false;
    const Scalar distSq = lengthSq(Vec2{goalX_[i], goalY_[i]} - soldierPosition(i));
    if (drives_[i]) {
        if (immobilised_[i]) return true; // vehicles.md 8.5: it never moves again, so it is where it stays
        // No case for a chassis the mover cannot use: worldConfigError() refuses that config, and an inert
        // World never steps (#96). It used to count as arrived here, which looked like a finished move.
        return speed_[i] == 0 && distSq <= config_.vehicleArriveRadius * config_.vehicleArriveRadius;
    }
    return distSq <= config_.arriveRadius * config_.arriveRadius;
}

UnitClass World::classOf(std::uint32_t i) const {
    return unitType_[i] == kNoUnitType ? UnitClass::Infantry : config_.data->units[unitType_[i]].unitClass;
}

// combat.md 2.6 eye(O): the unit's listed spot range, else its class's; buildings.md 7.2: an elevated
// observer sees elevated_spot_mult further.
Scalar World::soldierEye(std::uint32_t i) const {
    if (!rules_) return 0;
    const ClassSight& cs = rules_->classSight(classOf(i));
    if (cs.air) return 0;
    const std::uint32_t type = unitType_[i];
    const Scalar listed = type != kNoUnitType && !opticsEye_.empty() ? opticsEye_[type] : Scalar(0);
    const Scalar eye = listed > 0 ? listed : cs.spotRangeM;
    return elevated(i) ? eye * rules_->garrison.elevatedSpotMult : eye;
}

// combat.md 2.1 posture(T), first that applies: firing, pinned (suppression, #85), moving, stationary. 2.6:
// a unit's listed stationary_posture replaces posture.stationary, and only that.
Scalar World::spotPosture(std::uint32_t i) const {
    const CombatRules& rules = *rules_;
    if (lastShotTick_[i] != kNeverTick && tick_ - lastShotTick_[i] <= secondsToTicks(rules.fireRevealS))
        return rules.postureFiring;
    if (suppState_[i] == static_cast<std::uint8_t>(SuppressionState::Pinned)) return rules.posturePinned;
    // orders.md 3 rule 2: the squad's pace scales the moving posture.
    if (moved_[i]) return movingPosture(*paceRule(squads_[squadOf_[i]]));
    const std::uint32_t type = unitType_[i];
    const Scalar listed = type != kNoUnitType && !opticsStill_.empty() ? opticsStill_[type] : Scalar(0);
    return listed > 0 ? listed : rules.postureStationary;
}

Scalar World::stanceHeight(Stance s) const {
    if (!reliefOn()) return Scalar(-1);
    const HeightSightRules& hs = rules_->heightSight;
    switch (s) {
    case Stance::Prone:
        return hs.proneM;
    case Stance::Crouched:
        return hs.crouchedM;
    case Stance::Standing:
        return hs.standingM;
    }
    return Scalar(-1);
}

Scalar World::sightHeight(std::uint32_t i) const {
    return sightHeightAs(i, std::nullopt);
}

// height-sight.md 2.1, the first that applies. Wounded men (hp 0) are never observers or targets; the
// casualty rules pass prone themselves (2.4).
Scalar World::sightHeightAs(std::uint32_t i, std::optional<MovePace> projected) const {
    if (!reliefOn() || i >= posX_.size()) return Scalar(-1);
    const UnitClass c = classOf(i);
    switch (c) {
    case UnitClass::Infantry:
    case UnitClass::Engineer:
        break;
    case UnitClass::Mbt:
    case UnitClass::Ifv:
    case UnitClass::Apc:
    case UnitClass::Truck:
    case UnitClass::Artillery:
    case UnitClass::AirDefence:
        return rules_->heightSight.classM[static_cast<std::size_t>(c)].sightM; // 1: whatever it is doing
    case UnitClass::Helicopter:
    case UnitClass::Drone:
        return Scalar(-1); // 4: outside ground sight
    }
    // Every soldier has a squad, whoever calls this public function: spawnSquad() is the one place a soldier
    // is made (`posX_.push_back(slot.x + jx);`, beside `squadOf_.push_back(squadIndex);`), and readSnapshot()
    // refuses `squadOf_[i] >= nSquads` (`in.require(squadOf_[i] < nSquads);`); `i` was bounds-checked above.
    // orders.md 6.2: a broken squad moves by the Fast rule.
    const Squad& s = squads_[squadOf_[i]];
    const auto standingPace = [&](MovePace pace) {
        return (s.broken ? MovePace::Fast : pace) != MovePace::Careful;
    };
    // 2.4, the cue's projected form: moving at that pace; pinned is not projected (#1306), and a man walking
    // a route is not upstairs.
    if (projected) return stanceHeight(standingPace(*projected) ? Stance::Standing : Stance::Crouched);
    Scalar h = 0;
    if (suppState_[i] == static_cast<std::uint8_t>(SuppressionState::Pinned))
        h = stanceHeight(Stance::Prone); // 2.1 item 2.1: lying flat, as spotting's posture
    else if (moved_[i] && standingPace(s.pace))
        h = stanceHeight(Stance::Standing); // 2.1 item 2.2
    else
        h = stanceHeight(Stance::Crouched); // 2.1 item 2.3: careful, or not moving
    // 2.1 item 3: inside a building, the slot's floor (his ground is H of his slot cell).
    if (inside(i)) h += static_cast<Scalar>(slotFloor_[i]) * rules_->garrison.floorHeightM;
    return h;
}

// height-sight.md 6 (#1324): a ground vehicle's hull top; the classes of sightHeightAs()'s item 1.
Scalar World::hullHeight(std::uint32_t i) const {
    if (!reliefOn() || i >= posX_.size()) return Scalar(-1);
    switch (const UnitClass c = classOf(i)) {
    case UnitClass::Mbt:
    case UnitClass::Ifv:
    case UnitClass::Apc:
    case UnitClass::Truck:
    case UnitClass::Artillery:
    case UnitClass::AirDefence:
        return rules_->heightSight.classM[static_cast<std::size_t>(c)].hullM;
    case UnitClass::Infantry:
    case UnitClass::Engineer:
    case UnitClass::Helicopter:
    case UnitClass::Drone:
        break;
    }
    return Scalar(-1);
}

bool World::hullHidden(CellXY from, CellXY at, Scalar eye, std::uint32_t target) const {
    // A negative eye or hull height (air, not a vehicle, the rule off) is "none": no relief test, false.
    return reliefBlocked(config_.grid, from, at, {eye, hullHeight(target)});
}

bool World::hullDown(std::uint32_t shooter, std::uint32_t target) const {
    // Off, sightHeight() and hullHeight() are negative (none): no relief test runs and this is false.
    if (shooter >= posX_.size() || target >= posX_.size()) return false;
    const CellXY from = cellOf(soldierPosition(shooter)), at = cellOf(soldierPosition(target));
    const Scalar eye = sightHeight(shooter);
    return !reliefBlocked(config_.grid, from, at, {eye, sightHeight(target)}) &&
           hullHidden(from, at, eye, target);
}

// Spotting (#83, combat.md 2.1-2.2). Every spotEveryTicks ticks, every living ground soldier O looks at
// every living enemy ground soldier T; if O spots T, T stays spotted by O's whole side for memory_s. Only
// state from before this tick's shots and movement is read, so the result does not depend on index order.
//
// Spot range R = spot_range(O) x signature(T) x posture(T) x (1 - concealment(T vs O)) x (1 - opacity).
// The checks run cheapest first (distance against the range before concealment, then before LOS), and a
// pair another member of O's side has already spotted this tick is skipped: neither changes the result.
void World::updateSpotting() {
    if (!rules_ || tick_ % rules_->spotEveryTicks != 0) return;
    const CombatRules& rules = *rules_;
    const Tick until = tick_ + secondsToTicks(rules.memoryS);
    const std::size_t n = posX_.size();
    // signature x posture per soldier; 0 for the dead and air units, which are outside ground spotting.
    // height-sight.md 2.1 (#1323): h(s) per soldier, from the same pre-step state (scratch, not state).
    spotHeight_.resize(n);
    for (std::uint32_t i = 0; i < n; ++i) {
        spotSignature_[i] = spotSignatureOf(i);
        spotHeight_[i] = sightHeight(i);
    }
    for (std::uint32_t o = 0; o < n; ++o) {
        if (!spotsAsObserver(o)) continue;
        std::vector<Tick>& row = spottedUntil_[owner_[o]];
        const Vec2 from = soldierPosition(o);
        const CellXY fromCell = cellOf(from);
        const Scalar spotRange = soldierEye(o); // 2.6: the unit's optics, further when elevated
        for (std::uint32_t t = 0; t < n; ++t) {
            if (spotSignature_[t] <= 0 || owner_[t] == owner_[o] || row[t] == until) continue;
            if (spots(o, spotRange, from, fromCell, t, spotSignature_[t], soldierPosition(t),
                      {spotHeight_[o], spotHeight_[t]}))
                row[t] = until;
        }
    }
}

Scalar World::spotSignatureOf(std::uint32_t i, std::optional<MovePace> projected) const {
    const ClassSight& cs = rules_->classSight(classOf(i));
    // transport.md 6: a passenger is never spotted.
    if (hp_[i] <= 0 || cs.air || aboard(i)) return Scalar(0);
    // #1306: the projected posture is moving at the Move's pace, whatever he is doing now. Every soldier has
    // a squad: spawnSquad() is the one place a soldier is made (`posX_.push_back(slot.x + jx);`, beside
    // `squadOf_.push_back(squadIndex);`), and readSnapshot() refuses `squadOf_[i] >= nSquads`
    // (`in.require(squadOf_[i] < nSquads);`).
    return cs.signature *
           (projected ? movingPosture(movePace(squads_[squadOf_[i]], *projected)) : spotPosture(i));
}

bool World::spotsAsObserver(std::uint32_t o) const {
    // transport.md 6: a passenger never spots; air units are outside ground spotting.
    return hp_[o] > 0 && !aboard(o) && !rules_->classSight(classOf(o)).air;
}

// The checks run cheapest first (distance against the range before concealment, then before LOS); neither
// changes the result.
bool World::spots(std::uint32_t o, Scalar eye, Vec2 from, CellXY fromCell, std::uint32_t t, Scalar signature,
                  Vec2 at, LosHeights heights) const {
    const Scalar dSq = lengthSq(at - from);
    Scalar range = eye * signature;
    if (dSq > range * range) return false;
    const CellXY atCell = cellOf(at);
    // Concealment is as built for an elevated pair too (buildings.md 7.3): a man behind a hedge is still hard
    // to make out from upstairs; only the ray's opacity ignores the hedge (7.2).
    // wrecks.md 4.5 (#1335): a vehicle target is not concealed by its own hulk's cells (a live immobilised
    // one; every other feature, another hulk included, still counts).
    const std::uint32_t own = hulks_.empty() || !armoured(t) ? kNoHulk : hulkIndexOf(t);
    range *= Scalar(1) - (own == kNoHulk ? coverAgainst(config_.grid, *rules_, atCell, fromCell, false)
                                         : coverAgainst(config_.grid, *rules_, atCell, fromCell, false,
                                                        hulks_[own].cells))
                             .concealment;
    if (dSq > range * range) return false;
    const Scalar opacity = sightOpacity(fromCell, atCell, elevatedPair(o, t), heights);
    if (opacity >= Scalar(1)) return false;
    range *= Scalar(1) - opacity;
    return dSq <= range * range;
}

bool World::knownEnemySees(PlayerId side, std::uint32_t soldier, Vec2 at) const {
    return knownEnemySeesAs(side, soldier, at, std::nullopt);
}

// #1306 (lead ruling): the cue's form, at the posture of the previewed Move.
bool World::knownEnemySees(PlayerId side, std::uint32_t soldier, Vec2 at, MovePace pace) const {
    return knownEnemySeesAs(side, soldier, at, pace);
}

bool World::knownEnemySeesAs(PlayerId side, std::uint32_t soldier, Vec2 at,
                             std::optional<MovePace> projected) const {
    // orders.md 7: a Move with an out-of-range pace is ignored. Checked here, before spotSignatureOf()'s
    // movePace() indexes the pace table, so no caller of this function can skip it.
    if (projected && static_cast<std::size_t>(*projected) >= kMovePaceCount) return false;
    if (!rules_ || soldier >= posX_.size() || owner_[soldier] != side) return false;
    if (!onMap(at)) return false; // finite and, with a grid, on the map
    const Scalar signature = spotSignatureOf(soldier, projected);
    if (signature <= 0) return false;
    const Scalar height =
        sightHeightAs(soldier, projected); // height-sight.md 2.4: h(T), projected as the posture
    for (std::uint32_t o = 0; o < posX_.size(); ++o) {
        if (owner_[o] == side || !spottedBy(side, o) || !spotsAsObserver(o)) continue;
        const Vec2 from = soldierPosition(o);
        if (spots(o, soldierEye(o), from, cellOf(from), soldier, signature, at, {sightHeight(o), height}))
            return true;
    }
    return false;
}

bool World::canEngage(std::uint32_t shooter, std::uint32_t target) const {
    if (!rules_) return true;
    if (!spottedBy(owner_[shooter], target)) return false;
    return sightOpacity(cellOf(soldierPosition(shooter)), cellOf(soldierPosition(target)),
                        elevatedPair(shooter, target),
                        {sightHeight(shooter), sightHeight(target)}) < Scalar(1);
}

bool World::firesDirect(std::uint32_t weapon) const {
    if (isDirectFire(config_.data->weapons[weapon].kind)) return true;
    const HeWeaponRule* w = heRule(weapon);
    return w && w->delivery == HeDelivery::Direct;
}

// Basic direct fire (#12) with spotting (#83). Two phases so the result does not depend on soldier index
// order: every armed soldier fires at the state as it was at the start of the phase, then all damage lands
// at once. Hit rolls use the world Rng in index order, which keeps it deterministic.
void World::updateCombat() {
    if (!config_.data) return;
    const auto& weapons = config_.data->weapons;
    const std::size_t n = posX_.size();
    shooters_.clear();
    // vehicles.md 10.5 rule 3: the missiles due this tick strike first, in launch order. Their damage and
    // marks only queue (they land in this tick's apply phase with every other shot's), so the shooters below
    // still read the state from the start of the tick.
    resolveMissiles();
    for (std::uint32_t i = 0; i < n; ++i) {
        // vehicles.md 8.5: a disarmed vehicle is skipped as if it had no weapon.
        // transport.md 6: a passenger never fires (no cooldown, no target).
        if (hp_[i] <= 0 || weapon_[i] == kNoWeapon || disarmed_[i] || aboard(i)) continue;
        const std::uint32_t si = squadOf_[i];
        const Squad& s = squads_[si];
        // orders.md 4.1 rules 2-3: a squad moving at a pace that does not fire on the move (3 rule 3),
        // falling back (6), or on hold fire, picks no target and drops the one it had; cooldowns still count
        // down. (Rule 1, broken, is below; it has the same effect.)
        const PaceRule* pace = paceRule(s);
        // arcs.md 5.2 (#929): a directed weapon fires only while its team is halted (at any pace) and set up.
        const TeamArc* team = directedTeam(i);
        const bool directedHold = team && (s.moving || !teamSetUp(s, *team));
        // drills.md 4 (#837): a rusher picks no target either (his team is the one on the move).
        // Hands on a wall cannot aim or fire until the man has landed.
        if (climbs_[i].active() || directedHold || (s.moving && pace && !pace->fireOnMove) ||
            (rules_ && s.fireMode == FireMode::HoldFire) || s.fallingBack || dragging_[i] != kNoSoldier ||
            bearing_[i] != kNoSoldier || // crossing.md 5.4: nor a bearer
            soldierRushing(i)) {         // drills.md 6: a dragger picks no target
            target_[i] = kNoTarget;
            if (cooldown_[i] > 0) --cooldown_[i];
            if (isTurret(i))
                gunStep(i, kNoTarget); // arcs.md 4.1: nothing to shoot, the gun goes to its guard
            continue;
        }
        if (cooldown_[i] > 0) {
            --cooldown_[i];
            // arcs.md 4.1 step 3: the gun keeps swinging while the weapon reloads, so one that arrives with
            // its cooldown at 0 fires on the tick it snaps.
            if (isTurret(i)) gunStep(i, target_[i]);
            continue;
        }
        const WeaponDef& w = weapons[weapon_[i]];
        if (!firesDirect(weapon_[i])) {
            if (isTurret(i)) gunStep(i, kNoTarget);
            continue;
        }
        // combat.md 4.4: a broken squad keeps no target and does not fire (its cooldowns still count down).
        if (squads_[squadOf_[i]].broken) {
            target_[i] = kNoTarget;
            if (isTurret(i)) gunStep(i, kNoTarget);
            continue;
        }
        const Scalar range = Scalar(w.rangeM);
        const Scalar rangeSq = range * range;
        // vehicles.md 10.5 rule 1: a missile may only be aimed at a target at or beyond its arming distance.
        const MissileWeaponRule* missile = weaponMissile(weapon_[i]);
        const Scalar minRangeSq = missile ? missile->minRangeM * missile->minRangeM : Scalar(0);
        // Keep the target while it lives and is in range; spotted, LOS and return fire (orders.md 4.1 rule
        // 4) are re-checked now, as the shooter is ready to fire (combat.md 2.3). With a focus (orders.md
        // 4.3) a target outside the focus squad is picked again too, so the shooter switches as soon as a
        // focus member is allowed. A missile's target that came inside its arming distance fails too. Any
        // failure: pick again this tick.
        const std::uint32_t focus = rules_ ? s.focusSquad : kNoSquad;
        // arcs.md 5.1: a directed weapon keeps or picks only a target inside its team's arc (no test for a
        // 360-degree team or a garrisoned one: a house's arcs come from its windows).
        const TeamArc* arc =
            team && team->arcDeg < Scalar(360) && s.garrisonState != GarrisonState::Garrisoned ? team
                                                                                               : nullptr;
        std::uint32_t t = target_[i];
        if (t != kNoTarget) {
            const Scalar dSq = lengthSq(soldierPosition(t) - soldierPosition(i));
            if (hp_[t] <= 0 || aboard(t) || dSq > rangeSq || dSq < minRangeSq || !canEngage(i, t) ||
                !returnFireAllows(s, si, t) || (focus != kNoSquad && squadOf_[t] != focus) ||
                (arc && !inArc(soldierPosition(i), soldierPosition(t), s.heading, arc->cosHalfArc)))
                t = kNoTarget;
        }
        if (t == kNoTarget) t = findTarget(i, rangeSq, minRangeSq, focus, arc);
        target_[i] = t;
        // arcs.md 4.1: the gun turns one step toward the target (else its guard) and the weapon fires only on
        // a tick the gun is on that bearing; a gun still swinging keeps its target and its cooldown at 0.
        if (isTurret(i) && !gunStep(i, t)) continue;
        if (t == kNoTarget) continue;
        // indirect-fire.md 4: the target is picked exactly as built, whatever the delivery; only then does
        // the target's class choose the round (direct_soft: HE at a soft target, the built AP shot at
        // armour).
        const Scalar dist = length(soldierPosition(t) - soldierPosition(i));
        // destruction-v2.md 7.2 (#850): a carrier throws a grenade at a man in a window instead of firing.
        if (!throwGrenade(i, t)) {
            if (const HeWeaponRule* he = directHeRule(i, t))
                fireHe(i, t, dist, *he);
            else
                fire(i, t, dist);
        }
        const SuppressionStateRule* st = stateRule(i);
        Scalar mult = st ? st->cooldownMult : Scalar(1);
        // vehicles.md 8.5: a shaken crew reloads slower (vehicles are never suppressed, so st is null there).
        if (shaken(i)) mult *= rules_->vehicleDamage.shakenCooldownMult;
        cooldown_[i] = shotTicks(w.roundsPerMinute, mult) - 1; // this tick counts
    }
    clearDeadFocus(); // end of step 4 (orders.md 7)
    haltOnContact();  // shots so far only queued damage, so "living" is as of targeting
    // Step 5's record (orders.md 4.1 rule 4): written only now, so every shooter above read the values from
    // the start of the tick, whatever its index.
    for (const auto i : shooters_) {
        lastShotTick_[i] = tick_;
        lastShotSquad_[i] = squadOf_[target_[i]];
    }
    landGrenades();   // destruction-v2.md 12 step 5: the grenades landing this tick first
    resolveImpacts(); // step 5b (indirect-fire.md 8): impacts before launches
    blastCharges();   // engineers.md 10 step 5: charge blasts with the tick's impacts
    landRams();       // destruction-v2.md 12 step 5: then the rams queued last tick
    launchRounds();   // step 5c
    applyDamage();
    updateHulks();          // wrecks.md 8.1 (#1335): the hulk step, after the apply step's bail-outs
    updateBuildingFire();   // building-fire.md 11: the fire step, before the building damage step
    updateBuildingDamage(); // buildings.md 19.5: end of step 6, after the hits and casualty points
    updateDestruction();    // destruction.md 12: then the props (thresholds, flip, timers)
    openGaps();             // engineers.md 7: then the gaps of this tick's blasts
}

bool World::returnFireAllows(const Squad& s, std::uint32_t squadIndex, std::uint32_t target) const {
    if (!rules_ || s.fireMode != FireMode::ReturnFire) return true;
    return lastShotSquad_[target] == squadIndex && lastShotTick_[target] != kNeverTick &&
           tick_ - lastShotTick_[target] <= secondsToTicks(rules_->returnFireS);
}

// orders.md 4.3: a focus whose squad has no living member left is cleared (damage from this tick's shots is
// not applied yet, so a squad killed this tick is cleared next tick).
void World::clearDeadFocus() {
    for (Squad& s : squads_)
        if (s.focusSquad != kNoSquad && !hasLivingMember(squads_[s.focusSquad])) s.focusSquad = kNoSquad;
}

// orders.md 1 "contact": a living member with a direct-fire weapon has a living enemy ground soldier spotted
// by its side, within its weapon range and with opacity < 1, whatever the fire mode. Unarmed members have
// none. Reads only start-of-tick positions and this tick's spotting, so index order does not matter.
bool World::inContact(const Squad& s) const {
    const auto& units = config_.data->units;
    for (const auto m : s.members) {
        if (hp_[m] <= 0 || weapon_[m] == kNoWeapon || disarmed_[m] || aboard(m))
            continue; // disarmed: as unarmed (#149); a passenger fights nobody (transport.md 6)
        const WeaponDef& w = config_.data->weapons[weapon_[m]];
        if (!firesDirect(weapon_[m])) continue;
        const Scalar rangeSq = Scalar(w.rangeM) * Scalar(w.rangeM);
        const Vec2 from = soldierPosition(m);
        for (std::uint32_t j = 0; j < posX_.size(); ++j) {
            if (owner_[j] == owner_[m] || hp_[j] <= 0 || aboard(j)) continue;
            if (unitType_[j] != kNoUnitType && isAir(units[unitType_[j]].unitClass)) continue;
            if (lengthSq(soldierPosition(j) - from) > rangeSq) continue;
            if (canEngage(m, j)) return true; // spotted by the side, opacity < 1
        }
    }
    return false;
}

// orders.md 3 rule 4, in squad order: a moving squad whose pace halts on contact stops as if it got Stop.
// A broken squad runs at Fast (paceRule), so it never halts here.
void World::haltOnContact() {
    if (!rules_) return;
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        const Squad& s = squads_[si];
        if (!s.moving || !paceRule(s)->haltOnContact || !inContact(s)) continue;
        stopSquad(si);
        events_.push_back({.type = CombatEventType::ContactHalt,
                           .shooter = kNoSoldier,
                           .target = kNoSoldier,
                           .weapon = kNoWeapon,
                           .squad = si});
    }
}

// Tick step 6 (combat.md 5): damage, then the suppression this tick's shots gave (4.1 items 1-2, pending
// since the shots), then casualty points for this tick's deaths (4.1 item 3). Everything is applied after
// every shot is resolved, so index order does not matter; gains go only to soldiers still alive.
void World::applyDamage() {
    const std::size_t n = posX_.size();
    deaths_.clear();
    for (std::uint32_t j = 0; j < n; ++j) {
        if (pendingDamage_[j] <= 0 && vdMarks_[j] == 0) continue;
        const bool wasAlive = hp_[j] > 0;
        hp_[j] -= pendingDamage_[j];
        pendingDamage_[j] = 0;
        // vehicles.md 8.5 (#149): only armoured targets carry marks. One dies by hp or by a knocked_out /
        // brewed_up mark (fate brewed_up if marked so, else knocked_out: hp running out is a knock-out), and
        // its other marks are ignored; one that lives on takes its marks in order. Each vehicle touches only
        // its own state, so doing it here, in index order with the hp step, is the spec's second loop.
        const std::uint8_t marks = vdMarks_[j];
        vdMarks_[j] = 0;
        // #1107: the contacts behind this tick's marks, reset with them (output only: read for the events).
        const std::array<HullContact, kVehicleOutcomeCount> contacts = vdMarkContact_[j];
        const HullContact penContact = vdPenContact_[j];
        vdMarkContact_[j] = {};
        vdPenContact_[j] = {};
        const auto marked = [&](VehicleOutcome o) { return (marks >> static_cast<unsigned>(o)) & 1u; };
        bool dies = wasAlive && hp_[j] <= 0;
        VehicleOutcome fate = VehicleOutcome::KnockedOut;
        if (wasAlive && armoured(j)) {
            if (marked(VehicleOutcome::BrewedUp)) fate = VehicleOutcome::BrewedUp;
            dies = dies || marked(VehicleOutcome::KnockedOut) || marked(VehicleOutcome::BrewedUp);
            if (!dies) {
                applyVehicleMarks(j, marks, contacts);
                // wrecks.md 2 item 2 (#1335): immobilised and alive: a candidate for the hulk step, which
                // leaves one that has its hulk already as it is.
                if (hulksOn_ && immobilised_[j])
                    hulkNew_.push_back({.vehicle = j, .died = false, .fate = fate});
            }
        }
        // #1107: the death's contact is its fate mark's hit, or (hp ran out, no fate mark) the last
        // Penetration.
        const HullContact fateContact = marked(fate) ? contacts[static_cast<std::size_t>(fate)] : penContact;
        if (dies) {
            hp_[j] = 0;
            target_[j] = kNoTarget;
            hasCover_[j] = 0; // formations.md 11.5: the dead reserve nothing
            // drills.md 6: a man who falls on open ground draws for wounded; one inside a building or aboard
            // does not. Judged here, before leaveSlot() makes him an outsider.
            if (rules_ && rules_->drills.enabled && suppressible(j) && !inside(j) && !aboard(j))
                woundCandidates_.push_back(j);
            leaveSlot(j); // buildings.md 1: occupants are living soldiers
            // The weapon of the killing hit, not the firer's carried one (engineers.md 6: a charge's blast).
            events_.push_back({CombatEventType::Kill, lastHitBy_[j], j, lastHitWeapon_[j]});
            if (armoured(j)) {
                events_.push_back({.type = CombatEventType::VehicleDamaged,
                                   .shooter = kNoSoldier,
                                   .target = j,
                                   .weapon = kNoWeapon,
                                   .outcome = fate,
                                   .contact = fateContact});
                // 8.5 step 1: the bail-out is queued with the killer's position now (positions do not
                // change in the apply step, so a killer that dies in it is still where he fired from).
                bailOuts_.push_back({j, fate,
                                     lastHitBy_[j] != kNoTarget
                                         ? std::optional<Vec2>(soldierPosition(lastHitBy_[j]))
                                         : std::nullopt});
                // wrecks.md 2 item 1 (#1335): its hulk is laid (or lit) in the hulk step.
                if (hulksOn_) hulkNew_.push_back({.vehicle = j, .died = true, .fate = fate});
            }
            deaths_.push_back(j);
            // transport.md 8 (#400): its passengers, before casualty points (they follow below). A carrier
            // with nobody aboard and no squad mounting it draws nothing.
            if (carrierSeats(squadOf_[j]) > 0) carrierKilled(j, fate, lastHitBy_[j], lastHitWeapon_[j]);
        }
        lastHitBy_[j] = kNoTarget;
        lastHitWeapon_[j] = kNoWeapon;
    }
    if (!rules_) return;
    woundCasualties(); // drills.md 6: after the hp step, before casualty points
    const SuppressionRules& sr = rules_->suppression;
    const Scalar casualtyRadiusSq = sr.casualtyRadiusM * sr.casualtyRadiusM;
    for (const std::uint32_t d : deaths_) {
        const Vec2 at = soldierPosition(d);
        for (std::uint32_t j = 0; j < n; ++j)
            if (owner_[j] == owner_[d] && hp_[j] > 0 && suppressible(j) && !aboard(j) &&
                lengthSq(soldierPosition(j) - at) <= casualtyRadiusSq)
                pendingSupp_[j] += sr.casualtyPoints;
    }
    for (std::uint32_t j = 0; j < n; ++j) {
        if (pendingSupp_[j] > 0 && hp_[j] > 0) {
            supp_[j] = std::min(supp_[j] + pendingSupp_[j], sr.cap);
            lastSuppressedTick_[j] = tick_;
            if (pendingHasThreat_[j]) {
                threatX_[j] = pendingThreatX_[j];
                threatY_[j] = pendingThreatY_[j];
                hasThreat_[j] = 1;
            }
        }
        pendingSupp_[j] = 0;
        pendingHasThreat_[j] = 0;
    }
    // After everything above (transport.md 10 step 6: deaths, passengers, casualty points, then crews). The
    // loops above stop at `n`, so the new men take no casualty points for their own vehicle.
    crewBailOuts();
}

// vehicles.md 8.6, for each vehicle that died in this apply step, in index order. n = crew[class] draws of
// bail_survive[fate], always, so the stream depends only on the class. k survivors spawn as one squad of the
// faction's crew unit (k members, not the row's size), all on the vehicle's position, facing as the hull
// did; it gets orders.md 6's FallBack away from the killer (no killer: 6's own threat rules) and moves in
// this tick's movement step. A faction with no crew unit (tables built by hand) still draws, and has no
// survivors.
void World::crewBailOuts() {
    const VehicleDamageRules& vd = rules_->vehicleDamage;
    for (std::size_t b = 0; b < bailOuts_.size(); ++b) {
        const BailOut bail = bailOuts_[b];
        const std::uint32_t v = bail.vehicle;
        const std::int32_t crew = vd.crew[static_cast<std::size_t>(classOf(v))];
        const Scalar p =
            bail.fate == VehicleOutcome::BrewedUp ? vd.bailSurviveBrewedUp : vd.bailSurviveKnockedOut;
        std::uint32_t k = 0;
        for (std::int32_t i = 0; i < crew; ++i)
            k += rng_.chance(p) ? 1u : 0u;
        const std::uint32_t unit = crewUnitOf_[unitType_[v]];
        if (unit == kNoUnitType) k = 0;
        if (!spawnFits(k)) k = 0; // #96: the world is full, so nobody gets out (the draws above still ran)
        std::uint32_t squad = kNoSquad;
        if (k > 0) {
            squad = static_cast<std::uint32_t>(squads_.size());
            spawnSquad(owner_[v], soldierPosition(v), k, unit, soldierHeading(v), true);
            fallBackFrom(squad, bail.killerAt);
        }
        events_.push_back({.type = CombatEventType::CrewBailed,
                           .shooter = kNoSoldier,
                           .target = v,
                           .weapon = kNoWeapon,
                           .squad = squad,
                           .survived = k});
    }
    bailOuts_.clear();
}

bool World::suppressible(std::uint32_t i) const {
    return rules_ && rules_->classSight(classOf(i)).suppressible;
}

const SuppressionStateRule* World::stateRule(std::uint32_t i) const {
    switch (static_cast<SuppressionState>(suppState_[i])) {
    case SuppressionState::Suppressed:
        return &rules_->suppression.suppressed;
    case SuppressionState::Pinned:
        return &rules_->suppression.pinned;
    case SuppressionState::None:
        break;
    }
    return nullptr;
}

// Points for soldier i from a shot (pending until applyDamage). `threat` is the shooter's position; the
// last shot in shooter-index order that gives points sets lastThreat (combat.md 4.1).
void World::gainSuppression(std::uint32_t i, Scalar points, const Vec2* threat) {
    if (points <= 0) return;
    pendingSupp_[i] += points;
    if (threat) {
        pendingHasThreat_[i] = 1;
        pendingThreatX_[i] = threat->x;
        pendingThreatY_[i] = threat->y;
    }
}

// combat.md 4.1 items 1-2. Every shot (hit, miss or CoverHit) gives its target weapon.suppression x
// cover(T vs S).supp_mult, and each other living suppressible soldier N on T's side within
// near_miss_radius_m of T weapon.suppression x near_miss_frac x (1 - d(N, T) / radius) x cover(N vs S).
// No RNG, so the order of these sums does not touch the random stream. O(soldiers) per shot.
void World::addShotSuppression(std::uint32_t shooter, std::uint32_t target, Scalar targetSuppMult) {
    // drills.md 1 "shot at": the shot targeted a suppressible member, whatever its result or points. (rules_
    // is set: fire() calls this only inside `if (rules_)`, and the suppression rules below need it too.)
    if (rules_->drills.enabled && suppressible(target)) markShotAt(target, shooter);
    const Scalar points = config_.data->weapons[weapon_[shooter]].suppression;
    if (points <= 0) return;
    const SuppressionRules& sr = rules_->suppression;
    const Vec2 from = soldierPosition(shooter);
    if (suppressible(target)) gainSuppression(target, points * targetSuppMult, &from);
    if (sr.nearMissRadiusM <= 0) return;
    const Vec2 at = soldierPosition(target);
    const Scalar radiusSq = sr.nearMissRadiusM * sr.nearMissRadiusM;
    const CellXY fromCell = cellOf(from);
    for (std::uint32_t j = 0; j < posX_.size(); ++j) {
        if (j == target || owner_[j] != owner_[target] || hp_[j] <= 0 || !suppressible(j) || aboard(j))
            continue;
        const Scalar dSq = lengthSq(soldierPosition(j) - at);
        if (dSq >= radiusSq) continue;
        const bool usesCover = rules_->classSight(classOf(j)).usesCover;
        const Scalar suppMult = coverRow(j, fromCell, usesCover).suppMult; // buildings.md 7.3 inside
        const Scalar falloff = Scalar(1) - std::sqrt(dSq) / sr.nearMissRadiusM;
        const Scalar gain = points * sr.nearMissFrac * falloff * suppMult;
        gainSuppression(j, gain, &from);
        if (gain > 0 && rules_->drills.enabled)
            markShotAt(j, shooter); // drills.md 1: a near miss with points
    }
}

// drills.md 1 "shot at": the squad of `soldier` is shot at this tick; the first shooter in shot order
// (shooter index order, as fire() runs) is the contact shooter.
void World::markShotAt(std::uint32_t soldier, std::uint32_t shooter) {
    const std::uint32_t sq = squadOf_[soldier];
    if (shotAtBy_.size() < squads_.size()) shotAtBy_.resize(squads_.size(), kNoSoldier);
    if (shotAtBy_[sq] == kNoSoldier) shotAtBy_[sq] = shooter;
}

// drills.md 1 "eligible": a squad whose drills may run: on the move, in order, not broken or falling back,
// not garrisoned or mounted, led by a man on foot, no breach placer, and its path found.
// `pathFound` false leaves the pending-path test out: a bound outlives a re-plan (drills.md 4.1, leader
// dies).
bool World::drillEligible(const Squad& s, bool pathFound) const {
    return s.moving && !s.broken && !s.fallingBack && s.garrisonState == GarrisonState::None &&
           s.mountState == MountState::None && s.leader != kNoSoldier && !drives_[s.leader] &&
           suppressible(s.leader) && s.breachPlacer == kNoSoldier && (!pathFound || s.pathTicket == 0);
}

// drills.md 4: the bounding halves. A = the leader and the living side-0 followers, B = the side-1 followers
// (0 = A, 1 = B). `lead` is the leader to use: Squad::leader may be a man who fell this tick (refreshLeader
// runs in the movement step), so the drills step passes the first living member instead.
std::uint8_t World::boundTeam(std::uint32_t lead, std::uint32_t m) const {
    return m == lead || side_[m] == 0 ? 0 : 1;
}

std::uint8_t World::soldierBoundTeam(std::uint32_t i) const {
    return boundTeam(squads_[squadOf_[i]].leader, i);
}

bool World::soldierRushing(std::uint32_t i) const {
    const Squad& s = squads_[squadOf_[i]];
    if (s.boundPhase == 0 || hp_[i] <= 0 || i == s.breachPlacer) return false;
    return boundTeam(s.leader, i) == (s.boundPhase == 1 ? 0 : 1);
}

// The squad's leader for the bound: Squad::leader if alive, else the first living member (refreshLeader's
// choice), else kNoSoldier.
std::uint32_t World::boundLeader(const Squad& s) const {
    if (s.leader != kNoSoldier && hp_[s.leader] > 0) return s.leader;
    for (const auto m : s.members)
        if (hp_[m] > 0) return m;
    return kNoSoldier;
}

// drills.md 4 "under threat": eligible, pace normal, at least min_men living seekers and a living man in each
// team, not reacting, shot at within threat_s.
bool World::boundThreat(const Squad& s, bool pathFound) const {
    const DrillRules& d = rules_->drills;
    if (!drillEligible(s, pathFound) || s.pace != MovePace::Normal || tick_ < s.reactUntil ||
        tick_ < s.packUntil || s.lastShotAt == kNeverTick ||
        tick_ - s.lastShotAt > secondsToTicks(d.boundThreatS))
        return false;
    const std::uint32_t lead = boundLeader(s);
    if (lead == kNoSoldier) return false;
    std::int32_t seekers = 0, inA = 0, inB = 0;
    for (const auto m : s.members) {
        if (hp_[m] <= 0) continue;
        seekers += rules_->classSight(classOf(m)).usesCover;
        (boundTeam(lead, m) == 0 ? inA : inB) += 1;
    }
    return seekers >= d.boundMinMen && inA > 0 && inB > 0;
}

// drills.md 4 "dive": every living member not already walking to a cover cell holds where he is, then the
// squad takes cover as a reaction does (formations.md 13.4's search, Q from 11.3, the scramble).
void World::dive(std::uint32_t si) {
    Squad& s = squads_[si];
    for (const auto m : s.members)
        if (hp_[m] > 0 && !soldierWalkingToCover(m)) {
            goalX_[m] = posX_[m];
            goalY_[m] = posY_[m];
        }
    takeCover(si, underFireOffsets_);
}

// drills.md 4, the four steps of one tick for squad `si` (the drills step, after the reaction).
void World::updateBound(std::uint32_t si) {
    Squad& s = squads_[si];
    const DrillRules& d = rules_->drills;
    if (!config_.grid || !(d.boundLengthM > 0)) return;
    const Scalar length_m = d.boundLengthM;
    const auto releaseTeam = [&](std::uint8_t team, std::uint32_t lead) {
        for (const auto m : s.members)
            if (boundTeam(lead, m) == team) hasCover_[m] = 0;
    };
    // 1. The threat is over, or phase A has come within length_m of the destination: the squad walks on
    // together (the formation step gives everyone goals again).
    if (s.boundPhase != 0) {
        const std::uint32_t lead = boundLeader(s);
        const bool closeIn = s.boundPhase == 1 && lead != kNoSoldier &&
                             length(s.destination - soldierPosition(lead)) <= length_m;
        if (!boundThreat(s, false) || closeIn) {
            s.boundPhase = 0;
            releaseCover(s);
        }
    }
    const std::uint32_t lead = boundLeader(s);
    if (s.boundPhase == 0) {
        // 2. Start: team A rushes, team B holds where it is.
        if (lead == kNoSoldier || !boundThreat(s, true) ||
            !(length(s.destination - soldierPosition(lead)) > length_m))
            return;
        s.boundPhase = 1;
        s.boundTick = tick_;
        s.boundFrom = soldierPosition(lead);
        releaseTeam(0, lead);
        for (const auto m : s.members)
            if (hp_[m] > 0 && boundTeam(lead, m) == 1 && !soldierWalkingToCover(m)) {
                goalX_[m] = posX_[m];
                goalY_[m] = posY_[m];
            }
    } else if (s.boundPhase == 1) {
        // 3. Phase A ends after the leader has gone length_m (straight line): A dives, B goes. The dive is
        // the whole squad's search (soldierWalkingToCover and takeCover do not read the phase), so team B
        // gets cover cells too; releaseTeam below takes them away again, as drills.md 4 says (B is the team
        // that moves now: World::step runs updateDrills() and then updateMovement(), whose first call is
        // updateFormations(), so B gets its slot goals in this same tick, after the dive). Test: "the team
        // that rushes has no cover cell" checks the rushing team after every flip.
        if (length(soldierPosition(lead) - s.boundFrom) < length_m) return;
        dive(si);
        s.boundPhase = 2;
        s.boundTick = tick_;
        s.boundFrom = soldierPosition(lead);
        releaseTeam(1, lead);
    } else {
        // 4. Phase B ends when every living team B man is at his goal (or was blocked on the way there), or
        // after max_s: B dives, A goes again.
        bool there = true;
        for (const auto m : s.members)
            if (hp_[m] > 0 && boundTeam(lead, m) == 1 && !atGoal(m) && !blocked_[m]) there = false;
        if (!there && tick_ - s.boundTick < secondsToTicks(d.boundMaxS)) return;
        dive(si); // as in 3: every man searches; team A's cells are released below, it is the team that moves
        s.boundPhase = 1;
        s.boundTick = tick_;
        s.boundFrom = soldierPosition(lead);
        releaseTeam(0, lead);
    }
}

// drills.md 5 (#838), after the squad's reaction: a squad with `screenMoves` on that is about to cross open
// ground under a known threat throws one grenade between the two, exactly as an accepted Smoke order. Every
// condition below is a rule of 5; a failed one spends nothing. `shotNow`: a member was shot at this tick
// (lastShotAt is only written at the end of 7b).
void World::drillScreen(std::uint32_t si, bool shotNow) {
    Squad& s = squads_[si];
    const DrillRules& d = rules_->drills;
    if (!config_.grid || !drillEligible(s) || s.smokeSource != SmokeSource::Grenade || s.smokeCharges == 0 ||
        tick_ < s.smokeReadyTick)
        return;
    const std::optional<Vec2> centroid = centroidOf(s);
    if (!centroid) return;
    const std::optional<Vec2> seen = seenThreat(s, *centroid); // rules 1 and 2 only: no grenade on a guess
    if (!seen) return;
    const Vec2 q = *seen;
    // The leader's route, as updateFormations walks it: to path[pathNext] (the destination without a path),
    // then on. Both points must lie on it, so the rest of it must be at least far_m long.
    const Vec2 lead = soldierPosition(s.leader);
    Vec2 aim = s.destination;
    if (!s.path.empty()) aim = s.path[std::min<std::size_t>(s.pathNext, s.path.size() - 1)];
    Scalar remaining = length(aim - lead);
    for (std::size_t k = std::size_t(s.pathNext) + 1; k < s.path.size(); ++k)
        remaining += length(s.path[k] - s.path[k - 1]);
    if (remaining < d.screenFarM) return;
    const Vec2 a = alongRoute(s.path, s.pathNext, lead, aim, d.screenAheadM);
    const Vec2 b = alongRoute(s.path, s.pathNext, lead, aim, d.screenFarM);
    const CellXY qc = cellOf(q);
    for (const Vec2 x : {a, b}) {
        const CellXY xc = cellOf(x);
        // height-sight.md 2.4: the crossing point x is judged standing in both calls, the threat crouched.
        const Scalar hx = stanceHeight(Stance::Standing);
        if (coverRank(xc, qc, hx) != 0 ||
            sightOpacity(qc, xc, false, {stanceHeight(Stance::Crouched), hx}) >= Scalar(1))
            return; // not open, or screened
    }
    // The crossing is starting (the leader is still in cover or hidden) or under fire now.
    const bool shotRecently =
        shotNow || (s.lastShotAt != kNeverTick && tick_ - s.lastShotAt <= secondsToTicks(d.boundThreatS));
    if (coverRank(cellOf(lead), qc) < 1 && !shotRecently) return;
    const Vec2 dir = q - a;
    const Scalar len = length(dir);
    if (!(len >= Scalar(0.5))) return; // the enemy stands on the route: no direction, no division by zero
    launchSmoke(si, clampToMap(a + dir * (d.screenOffsetM / len)), true);
}

// drills.md 6, the wounded draw, in the apply step after the hp step and before casualty points: one
// rng_.unit() for each suppressible casualty of this tick who fell outside buildings and carriers (ascending
// soldier index, the stable order of ADR-0003), even when wounded_share is 0, so the stream depends only on
// which such men fell. Wounded: dead for every other rule (hp 0, the Kill already queued), plus `wounded_`,
// the event after his Kill, and his crawl.
void World::woundCasualties() {
    if (woundCandidates_.empty()) return;
    const Scalar share = rules_->drills.casWoundedShare;
    for (const std::uint32_t j : woundCandidates_) {
        if (!(rng_.unit() < share)) continue;
        wounded_[j] = 1;
        events_.push_back(
            {.type = CombatEventType::Wounded, .shooter = kNoSoldier, .target = j, .weapon = kNoWeapon});
        startCrawl(j);
    }
    woundCandidates_.clear();
}

// drills.md 6, "the crawl": the nearest cell of rank 2 within crawl_radius_cells against Qw, by the
// formations.md 11.4 steps 3-4 without reservations. He stays if his own cell already ranks 2 or none is
// found. Either way his goal is set: a casualty keeps no goal from the walk he fell in.
void World::startCrawl(std::uint32_t w) {
    goalX_[w] = posX_[w];
    goalY_[w] = posY_[w];
    if (!config_.grid || crawlOffsets_.empty()) return;
    const Squad& s = squads_[squadOf_[w]];
    const CellXY q = cellOf(casualtyThreat(s, w));
    const CellXY at = cellOf(soldierPosition(w));
    if (coverRank(at, q, stanceHeight(Stance::Prone)) == 2) return; // height-sight.md 2.4: he lies flat
    if (const auto c = nearestSafeCell(at, q, crawlOffsets_)) {
        const Vec2 centre = GameplayGrid::cellCentre(std::uint32_t(c->x), std::uint32_t(c->y));
        goalX_[w] = centre.x;
        goalY_[w] = centre.y;
    }
}

// Qw: the wounded man's own lastThreat, else his squad's Q (formations.md 11.3, any rule).
Vec2 World::casualtyThreat(const Squad& s, std::uint32_t w) const {
    if (hasThreat_[w]) return {threatX_[w], threatY_[w]};
    Vec2 sum{};
    std::uint32_t count = 0;
    for (const auto m : s.members)
        if (hp_[m] > 0) {
            sum = sum + soldierPosition(m);
            ++count;
        }
    const Vec2 centroid = count > 0 ? sum * (Scalar(1) / static_cast<Scalar>(count)) : soldierPosition(w);
    bool guessed = false;
    return threatPoint(s, centroid, guessed);
}

// formations.md 11.4 steps 3-4 for one man, without reservations: the first cell of rank 2 against q in the
// offsets' tie order (nearest first) that is in the grid, passable on foot, free of features and a clear
// straight walk from `from`. Only the casualty rules call it (the crawl and the drag), so the rank reads a
// man lying flat (height-sight.md 2.4).
std::optional<CellXY> World::nearestSafeCell(CellXY from, CellXY q,
                                             const std::vector<CellXY>& offsets) const {
    const GameplayGrid& grid = *config_.grid;
    for (const CellXY off : offsets) {
        const CellXY c{from.x + off.x, from.y + off.y};
        if (!grid.inBounds(c.x, c.y) ||
            !grid.passable(std::uint32_t(c.x), std::uint32_t(c.y), Mobility::Foot) ||
            featureOfCell(config_.grid, c) != Feature::None)
            continue;
        if (coverRank(c, q, stanceHeight(Stance::Prone)) == 2 && coverWalkClear(from, c)) return c;
    }
    return std::nullopt;
}

// drills.md 6, step 8: a wounded man who is not being dragged crawls toward his goal at crawl_mps (no pace,
// no formation factor, no suppression). A blocked step ends the crawl where he lies (formations.md 10.1 rule
// 7).
void World::crawlWounded() {
    if (!rules_ || !rules_->drills.enabled || !config_.grid) return;
    const Scalar step = rules_->drills.casCrawlMps * kTickSeconds;
    const Scalar arriveSq = config_.arriveRadius * config_.arriveRadius;
    for (std::uint32_t i = 0; i < posX_.size(); ++i) {
        // crossing.md 5.3: a man with a bearer stops crawling. (One aboard has his goal at his position: the
        // ride sets both, updateTransport().)
        if (!wounded_[i] || draggedBy_[i] != kNoSoldier || carriedBy_[i] != kNoSoldier) continue;
        const Scalar dx = goalX_[i] - posX_[i], dy = goalY_[i] - posY_[i];
        const Scalar distSq = dx * dx + dy * dy;
        if (distSq <= arriveSq) continue;
        const Scalar dist = std::sqrt(distSq);
        Vec2 to{goalX_[i], goalY_[i]};
        if (dist > step) to = {posX_[i] + dx * (step / dist), posY_[i] + dy * (step / dist)};
        const Vec2 from = soldierPosition(i);
        to = blockedStep(i, from, to);
        if (to == from) {
            goalX_[i] = from.x;
            goalY_[i] = from.y;
        }
        posX_[i] = to.x;
        posY_[i] = to.y;
    }
}

// The dragger has reached his man (within arriveRadius), so both go to the safe cell: the dragger's speed is
// drag_mps and the casualty's position follows his.
bool World::dragCarrying(std::uint32_t d) const {
    const std::uint32_t w = dragging_[d];
    return w != kNoSoldier &&
           lengthSq(soldierPosition(d) - soldierPosition(w)) <= config_.arriveRadius * config_.arriveRadius;
}

// A drag ends without finishing: the link is cleared, DragEnded goes out, and the casualty stays where he is.
void World::dropDrag(std::uint32_t d) {
    const std::uint32_t w = dragging_[d];
    dragging_[d] = kNoSoldier;
    draggedBy_[w] = kNoSoldier;
    goalX_[w] = posX_[w];
    goalY_[w] = posY_[w];
    events_.push_back({.type = CombatEventType::DragEnded, .shooter = d, .target = w, .weapon = kNoWeapon});
}

// drills.md 6, every tick, draggers in index order: drop the drag (the dragger died or is pinned, his squad
// moves, broke, garrisoned or mounted, or his step is blocked); else walk to the casualty; once there, carry
// him to the safe cell (his goal, set at assignment) and finish on arrival, ending in cover beside him.
void World::updateDrags() {
    if (!config_.grid) return;
    for (std::uint32_t d = 0; d < posX_.size(); ++d) {
        const std::uint32_t w = dragging_[d];
        if (w == kNoSoldier) continue;
        const Squad& s = squads_[squadOf_[d]];
        if (hp_[d] <= 0 || static_cast<SuppressionState>(suppState_[d]) == SuppressionState::Pinned ||
            s.moving || s.broken || s.garrisonState != GarrisonState::None ||
            s.mountState != MountState::None || blocked_[d]) {
            dropDrag(d);
            continue;
        }
        target_[d] = kNoTarget;
        if (!dragCarrying(d)) {
            goalX_[d] = posX_[w];
            goalY_[d] = posY_[w];
            continue;
        }
        goalX_[d] = goalX_[w]; // the safe cell's centre
        goalY_[d] = goalY_[w];
        if (!atGoal(d)) continue;
        const CellXY cell = cellOf({goalX_[w], goalY_[w]});
        dragging_[d] = kNoSoldier;
        draggedBy_[w] = kNoSoldier;
        goalX_[w] = posX_[w];
        goalY_[w] = posY_[w];
        hasCover_[d] = 1; // his cover cell is D
        coverX_[d] = cell.x;
        coverY_[d] = cell.y;
        events_.push_back({.type = CombatEventType::DragEnded,
                           .shooter = d,
                           .target = w,
                           .weapon = kNoWeapon,
                           .survived = 1}); // finished at the safe cell
    }
}

// drills.md 6, "the drag", once a second for squad `si` (step 7b): a halted, unbroken squad that has not been
// shot at for drag_quiet_s sends its nearest non-leader, non-pinned seeker to each exposed wounded man (in
// member order) who has a safe cell within drag_radius_cells, keeping min_fighters others at their posts.
void World::drillDrag(std::uint32_t si, bool shotNow) {
    const DrillRules& d = rules_->drills;
    Squad& s = squads_[si];
    // crossing.md 5.2: a squad with carry on never drags; its bearers do that job.
    if (!config_.grid || dragOffsets_.empty() || s.carry || s.moving || s.broken ||
        s.garrisonState != GarrisonState::None || s.mountState != MountState::None || shotNow ||
        (s.lastShotAt != kNeverTick && tick_ - s.lastShotAt < secondsToTicks(d.casDragQuietS)))
        return;
    const Scalar reachSq = d.casDragReachM * d.casDragReachM;
    const Scalar arriveSq = config_.arriveRadius * config_.arriveRadius;
    for (const auto w : s.members) {
        // crossing.md 5: a man aboard rides; one still carried this tick (carry just turned off: the drop is
        // in updateCarries(), after this) waits for the next second.
        if (!wounded_[w] || draggedBy_[w] != kNoSoldier || carriedBy_[w] != kNoSoldier || aboard(w)) continue;
        // Exposed: not crawling (more than arriveRadius from a goal) and his cell ranks below 2 against Q.
        if (lengthSq(Vec2{goalX_[w], goalY_[w]} - soldierPosition(w)) > arriveSq) continue;
        Vec2 q = s.coverThreat;
        if (!s.hasCoverThreat) q = casualtyThreat(s, w);
        const CellXY qc = cellOf(q);
        const CellXY at = cellOf(soldierPosition(w));
        if (coverRank(at, qc, stanceHeight(Stance::Prone)) == 2) continue; // height-sight.md 2.4: lying flat
        const std::optional<CellXY> safe = nearestSafeCell(at, qc, dragOffsets_);
        if (!safe) continue;
        // The dragger: the nearest living seeker (squared distance, ties the lower index, members ascend).
        std::uint32_t best = kNoSoldier;
        Scalar bestD2 = 0;
        for (const auto m : s.members) {
            if (hp_[m] <= 0 || m == s.leader || inside(m) || aboard(m) || m == s.breachPlacer ||
                dragging_[m] != kNoSoldier || bearing_[m] != kNoSoldier ||
                !rules_->classSight(classOf(m)).usesCover ||
                static_cast<SuppressionState>(suppState_[m]) == SuppressionState::Pinned ||
                soldierWalkingToCover(m))
                continue;
            const Scalar d2 = lengthSq(soldierPosition(m) - soldierPosition(w));
            if (d2 > reachSq || (best != kNoSoldier && d2 >= bestD2)) continue;
            best = m;
            bestD2 = d2;
        }
        if (best == kNoSoldier) continue;
        std::int32_t others = 0; // the other living seekers who are not dragging
        for (const auto m : s.members)
            if (m != best && hp_[m] > 0 && !inside(m) && !aboard(m) && dragging_[m] == kNoSoldier &&
                rules_->classSight(classOf(m)).usesCover)
                ++others;
        if (others < d.casMinFighters) continue;
        dragging_[best] = w;
        draggedBy_[w] = best;
        hasCover_[best] = 0;
        target_[best] = kNoTarget;
        goalX_[best] = posX_[w];
        goalY_[best] = posY_[w];
        const Vec2 centre = GameplayGrid::cellCentre(std::uint32_t(safe->x), std::uint32_t(safe->y));
        goalX_[w] = centre.x; // the casualty's goal is the safe cell for as long as he is dragged
        goalY_[w] = centre.y;
        events_.push_back(
            {.type = CombatEventType::DragStarted, .shooter = best, .target = w, .weapon = kNoWeapon});
    }
}

// Tick step 7b (drills.md 7, #836), squads in index order: end or cancel a reaction, start one (3), then
// lastShotAt for the squads shot at this tick, so the freshness test reads the value from before this tick.
void World::updateDrills() {
    if (!rules_ || !rules_->drills.enabled) return;
    const DrillRules& d = rules_->drills;
    const bool reactOn = config_.grid && d.reactPauseS > 0 && rules_->takeCoverUnderFireRadiusCells > 0;
    const Tick fresh = secondsToTicks(d.reactFreshS);
    const Tick pause = secondsToTicks(d.reactPauseS);
    if (shotAtBy_.size() < squads_.size()) shotAtBy_.resize(squads_.size(), kNoSoldier);
    updateReaim(); // arcs.md 5.3 (#929): first, before the drills of 3-5
    updateDrags(); // drills.md 6: carry, finish or drop the drags under way, before new ones start
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        if (tick_ < s.reactUntil) {
            // Orders end a reaction themselves (orderMove, stopSquad). A squad that stopped being eligible
            // while still moving gives its dive cells up: it broke, it entered a building, or its leader fell
            // and the new one's re-plan (updateFormations, orderMove) has the path pending.
            if (!drillEligible(s)) {
                if (s.moving) releaseCover(s);
                s.reactUntil = 0;
            }
        } else if (s.reactUntil != 0 && tick_ == s.reactUntil) {
            releaseCover(s); // after the pause the move goes on: the formation step gives goals again
        }
        const std::uint32_t shooter = shotAtBy_[si];
        if (shooter != kNoSoldier && reactOn) {
            const bool contact = s.lastShotAt == kNeverTick || tick_ - s.lastShotAt > fresh;
            // drills.md 3 rule 4: a squad already bounding does not react.
            if (contact && tick_ >= s.reactUntil && s.boundPhase == 0 && drillEligible(s) &&
                s.pace != MovePace::Fast) {
                s.reactUntil = tick_ + pause;
                for (const auto m : s.members)
                    if (hp_[m] > 0) {
                        goalX_[m] = posX_[m];
                        goalY_[m] = posY_[m];
                    }
                takeCoverUnderFire(
                    si); // as #823 gives a halted squad, never a second; a dash sets reactUntil
                s.contactPoint = soldierPosition(shooter);
                s.contactTick = tick_;
                s.hasContact = true;
                events_.push_back({.type = CombatEventType::ContactReact, .squad = si, .at = s.contactPoint});
            }
        }
        updateBound(si);                                           // drills.md 4, after the reaction
        if (s.screenMoves) drillScreen(si, shooter != kNoSoldier); // after 3 (and 4), drills.md 5
        if (tick_ % kTicksPerSecond == 0) drillDrag(si, shooter != kNoSoldier); // drills.md 6, once a second
    }
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        if (shotAtBy_[si] != kNoSoldier) squads_[si].lastShotAt = tick_;
        shotAtBy_[si] = kNoSoldier;
    }
}

// Tick step 7 (combat.md 4.2-4.4), for living suppressible soldiers, then squads in index order.
void World::updateSuppression() {
    if (!rules_) return;
    const SuppressionRules& sr = rules_->suppression;
    const Tick quiet = secondsToTicks(sr.quietS);
    const Tick rally = secondsToTicks(sr.rallyS);
    const std::size_t n = posX_.size();
    for (std::uint32_t i = 0; i < n; ++i) {
        if (hp_[i] <= 0 || !suppressible(i)) continue;
        // 4.2 decay: nothing for quiet_s after the last points, then decay_per_s x recovery_mult (cover
        // against lastThreat; without one, the own cell's terrain; inside a building, the garrison row
        // whatever the threat, buildings.md 7.3), doubled after rally_s.
        const Tick sinceLast =
            lastSuppressedTick_[i] == kNeverTick ? kNeverTick : tick_ - lastSuppressedTick_[i];
        if (supp_[i] > 0 && sinceLast >= quiet) {
            Scalar recoveryMult = 1;
            if (inside(i)) {
                recoveryMult = garrisonCover(slotBuilding_[i], {slotX_[i], slotY_[i]}, slotFloor_[i])
                                   .recoveryMult; // 19.4: by state, 8.2
            } else {
                const bool usesCover = rules_->classSight(classOf(i)).usesCover;
                const CellXY at = cellOf(soldierPosition(i));
                CoverClass c = CoverClass::None;
                if (hasThreat_[i])
                    c = coverAgainst(config_.grid, *rules_, at, cellOf({threatX_[i], threatY_[i]}), usesCover)
                            .cover;
                else if (usesCover)
                    c = cellTerrainSight(config_.grid, *rules_, at).cover;
                recoveryMult = rules_->cover[static_cast<std::size_t>(c)].recoveryMult;
            }
            Scalar loss = sr.decayPerS * recoveryMult;
            if (sinceLast >= rally) loss *= sr.rallyMult;
            loss /= Scalar(kTicksPerSecond);
            supp_[i] = std::max(supp_[i] - loss, Scalar(0));
        }
        // 4.3 states with hysteresis.
        const auto was = static_cast<SuppressionState>(suppState_[i]);
        const Scalar v = supp_[i];
        SuppressionState now = SuppressionState::None;
        if (v >= sr.pinned.enter)
            now = SuppressionState::Pinned;
        else if (was == SuppressionState::Pinned && v >= sr.pinned.exit)
            now = SuppressionState::Pinned;
        else if (v >= sr.suppressed.enter)
            now = SuppressionState::Suppressed;
        else if (was != SuppressionState::None && v >= sr.suppressed.exit)
            now = SuppressionState::Suppressed;
        if (now != was) {
            suppState_[i] = static_cast<std::uint8_t>(now);
            events_.push_back({.type = CombatEventType::StateChanged,
                               .shooter = kNoSoldier,
                               .target = i,
                               .weapon = kNoWeapon,
                               .state = now});
        }
    }
    // 4.4 broken squads: the mean over living suppressible members.
    for (std::uint32_t si = 0; si < squads_.size(); ++si) {
        Squad& s = squads_[si];
        Scalar sum = 0;
        std::uint32_t count = 0, top = kNoSoldier;
        for (const auto m : s.members) {
            if (hp_[m] <= 0 || !suppressible(m)) continue;
            sum += supp_[m];
            ++count;
            if (top == kNoSoldier || supp_[m] > supp_[top]) top = m; // ties: the lower index (members ascend)
        }
        if (count == 0) continue;
        const Scalar mean = sum / static_cast<Scalar>(count);
        if (!s.broken && mean >= sr.brokenEnterMean) {
            s.broken = true;
            s.hasRunFrom = hasThreat_[top] != 0;
            s.runFrom = s.hasRunFrom ? Vec2{threatX_[top], threatY_[top]} : Vec2{};
            s.focusSquad = kNoSquad; // orders.md 4.3
            endMission(s, true);     // indirect-fire.md 3.1: breaking ends the mission and resets ranging
            for (const auto m : s.members)
                target_[m] = kNoTarget;
            events_.push_back({.type = CombatEventType::SquadBroken,
                               .shooter = kNoSoldier,
                               .target = kNoSoldier,
                               .weapon = kNoWeapon,
                               .squad = si});
            cancelApproach(s); // buildings.md 16: the built fall-back runs
            cancelMount(s);    // transport.md 9: likewise for a mount's approach
            cancelBreach(s);   // engineers.md 4.1: breaking ends the breach, so a rally never restarts it
            // transport.md 9: a squad breaking while Boarding keeps boarding (runFrom is stored, no run).
            if (s.hasRunFrom && s.mountState != MountState::Boarding && s.mountState != MountState::Aboard)
                fallBack(si);
        } else if (s.broken && mean < sr.brokenExitMean) {
            s.broken = false;
            s.hasRunFrom = false;
            s.runFrom = {};
            // buildings.md 9: a squad that rallies while still running out of a building finishes the exit
            // and then halts by the door (its run ends now, as for any rally).
            if (s.garrisonState == GarrisonState::Exiting) s.exitOrder = ExitOrder::Stop;
            // transport.md 9: likewise while dismounting; while Boarding or Aboard only the broken state ends
            // (no rally halt: stragglers keep walking to the ramp, passengers stay aboard).
            if (s.mountState == MountState::Dismounting) s.mountOrder = ExitOrder::Stop;
            if (s.mountState == MountState::Boarding || s.mountState == MountState::Aboard)
                s.fallingBack = false;
            else
                stopSquad(si);
            events_.push_back({.type = CombatEventType::SquadRallied,
                               .shooter = kNoSoldier,
                               .target = kNoSoldier,
                               .weapon = kNoWeapon,
                               .squad = si});
        }
    }
}

// combat.md 4.4: on breaking, move fallback_m from the living members' centroid directly away from runFrom,
// clamped into the map. No move if the centroid is on the threat. It is the same move as a player Move
// order, so with a grid it follows an A* path (#143).
void World::fallBack(std::uint32_t si) {
    const Squad& s = squads_[si];
    const std::optional<Vec2> c = centroidOf(s);
    if (!c) return;
    const Vec2 centroid = *c;
    const Vec2 away = centroid - s.runFrom;
    const Scalar len = length(away);
    if (len <= 0) return;
    const Vec2 point = centroid + away * (rules_->suppression.fallbackM / len);
    // buildings.md 9: a squad that breaks with men inside runs out first: the fall-back is its stored order
    // (computed now, from the centroid of every living member, the men inside at their slots).
    if (hasInside(s)) return startExit(si, ExitOrder::Run, clampToMap(point), s.pace, s.formation);
    // transport.md 9: likewise while dismounting (passengers counted at their carrier); the men aboard keep
    // coming out.
    if (s.mountState == MountState::Dismounting)
        return startDismount(si, ExitOrder::Run, clampToMap(point), s.pace, s.formation, kNoSquad);
    // orderMove() clamps the destination into the map's edge cell centres and paths it (#143). orders.md 6.2:
    // the break's run is the fall-back (fast through paceRule(), no fire, speed exemption); a failed path
    // ends it (stopSquad() clears fallingBack).
    squads_[si].fallingBack = true;
    orderMove(si, point, s.formation);
}

// Nearest living enemy ground unit within range that the shooter may engage (spotted by its side, in its
// LOS); ties go to the lower index. O(soldiers) per call, so a full re-acquire is O(n^2): fine for M1 box
// battles, replaced by a spatial grid when numbers demand it. LOS is the costly check, so candidates are
// sorted by distance first and walked only until one is clear.
std::uint32_t World::findTarget(std::uint32_t shooter, Scalar rangeSq, Scalar minRangeSq, std::uint32_t focus,
                                const TeamArc* arc) {
    const auto& units = config_.data->units;
    const Vec2 from = soldierPosition(shooter);
    const PlayerId side = owner_[shooter];
    const std::uint32_t si = squadOf_[shooter];
    const Squad& s = squads_[si];
    candidates_.clear();
    for (std::uint32_t j = 0; j < posX_.size(); ++j) {
        if (owner_[j] == side || hp_[j] <= 0 || aboard(j)) continue; // transport.md 6: never a target
        if (unitType_[j] != kNoUnitType && isAir(units[unitType_[j]].unitClass)) continue;
        if (rules_ && !spottedBy(side, j)) continue;
        if (!returnFireAllows(s, si, j)) continue; // orders.md 4.1 rule 4
        if (arc && !inArc(from, soldierPosition(j), s.heading, arc->cosHalfArc)) continue; // arcs.md 5.1
        const Scalar dSq = lengthSq(soldierPosition(j) - from);
        if (dSq <= rangeSq && dSq >= minRangeSq) candidates_.emplace_back(dSq, j);
    }
    if (candidates_.empty()) return kNoTarget;
    // Pairs compare by distance, then index: the nearest, ties to the lower index. With a focus (orders.md
    // 4.3) the nearest allowed member of the focus squad wins; if there is none, the nearest allowed target.
    const auto inFocus = [&](const std::pair<Scalar, std::uint32_t>& c) {
        return squadOf_[c.second] == focus;
    };
    if (!rules_ || !config_.grid) {
        if (focus != kNoSquad) {
            const std::pair<Scalar, std::uint32_t>* best = nullptr;
            for (const auto& c : candidates_)
                if (inFocus(c) && (!best || c < *best)) best = &c;
            if (best) return best->second;
        }
        return std::min_element(candidates_.begin(), candidates_.end())->second;
    }
    std::sort(candidates_.begin(), candidates_.end());
    const CellXY fromCell = cellOf(from);
    const Scalar hShooter = sightHeight(shooter); // height-sight.md 2.4: h(S), h(T)
    const auto clear = [&](std::uint32_t j) {
        return sightOpacity(fromCell, cellOf(soldierPosition(j)), elevatedPair(shooter, j),
                            {hShooter, sightHeight(j)}) < Scalar(1);
    };
    if (focus != kNoSquad)
        for (const auto& c : candidates_)
            if (inFocus(c) && clear(c.second)) return c.second;
    for (const auto& [dSq, j] : candidates_)
        if (clear(j)) return j;
    return kNoTarget;
}

// One shot (combat.md 3.3): hit chance falls linearly from acc_short at point blank to acc_long at maximum
// range, then is scaled by how clear the ray is and by the target's cover against the shooter (with
// combat rules loaded). RNG order is part of determinism: u1 always (the hit roll); u2 only on a hit when
// the cover has a block chance (the cover is struck if u2 < block_chance, and stops the round unless the
// weapon's best penetration beats block_pen). A hit damages the target only if that penetration reaches
// its armour. Facing is not modelled yet (no heading in the sim), so front armour is used. The shooter's
// suppression state scales p by its acc_mult, and every shot gives suppression points (#85, combat.md 4.1).
void World::fire(std::uint32_t shooter, std::uint32_t target, Scalar distance) {
    const WeaponDef& w = config_.data->weapons[weapon_[shooter]];
    const std::uint32_t weapon = weapon_[shooter];
    events_.push_back({CombatEventType::Shot, shooter, target, weapon});
    shooters_.push_back(shooter); // lastShotTick_ / lastShotSquad_ are written after targeting
    Scalar frac = distance / Scalar(w.rangeM);
    if (frac > Scalar(1)) frac = Scalar(1);
    Scalar p = w.accuracyShort + (w.accuracyLong - w.accuracyShort) * frac;
    CoverEffect cover{}; // without combat rules: no cover (hit_mult 1, never blocks)
    if (rules_) {
        const CellXY from = cellOf(soldierPosition(shooter)), at = cellOf(soldierPosition(target));
        const Scalar eye = sightHeight(shooter);
        const Scalar opacity =
            sightOpacity(from, at, elevatedPair(shooter, target), {eye, sightHeight(target)});
        const bool usesCover = rules_->classSight(classOf(target)).usesCover;
        // combat.md 3.6.2: a shot at a man (his class uses cover, the weapon's kind has a half_m) loses range
        // and posture right after the lerp, in this order; no draw, no pow.
        if (const ManTargetRules& mt = rules_->manTarget; mt.enabled && usesCover) {
            if (const Scalar half = mt.halfM[static_cast<std::size_t>(w.kind)]; half > Scalar(0)) {
                const Scalar r = distance / half;
                p = p / (Scalar(1) + r * r);
                if (suppState_[target] == static_cast<std::uint8_t>(SuppressionState::Pinned))
                    p = p * mt.pinned;
                else
                    p = p * (moved_[target] ? mt.moving : mt.stationary);
            }
        }
        cover = coverRow(target, from, usesCover); // buildings.md 7.3: the garrison row for a man inside
        p *= (Scalar(1) - std::min(opacity, Scalar(1))) * cover.hitMult;
        // height-sight.md 6 (#1324): hull-down, one more factor before the shooter's acc_mult; no draw. The
        // test needs the target's sights seen, and opacity < 1 says so: a relief-blocked ray reads at least
        // 1 (losOpacity() returns exactly 1, and sightOpacityOver() in weather.cpp only adds
        // `return built + k * distance;` with k = 1 / sight_m > 0). At opacity >= 1 p is already 0, so
        // skipping the hull ray there changes nothing. hullDown() is the same test whole. Not in fireHe()
        // (7: a burst is not a hit on the turret).
        if (opacity < Scalar(1) && hullHidden(from, at, eye, target))
            p *= rules_->heightSight.hullDownHitMult;
        if (const SuppressionStateRule* st = stateRule(shooter)) p *= st->accMult;
        if (shaken(shooter)) p *= rules_->vehicleDamage.shakenAccMult; // vehicles.md 8.5
        addShotSuppression(shooter, target, cover.suppMult);
    }
    // vehicles.md 10.5 rule 2: a missile only leaves the tube now. It keeps p and draws nothing until its
    // impact tick (missile.cpp), where the rest of this shot runs from its launch point.
    if (weaponMissile(weapon)) {
        launchMissile(shooter, target, weapon, distance, p);
        return;
    }
    resolveShot(shooter, target, weapon, p, cover, soldierPosition(shooter));
}

void World::resolveShot(std::uint32_t shooter, std::uint32_t target, std::uint32_t weapon, Scalar p,
                        const CoverEffect& cover, Vec2 from) {
    const WeaponDef& w = config_.data->weapons[weapon];
    if (!rng_.chance(p)) return;
    // u2 is drawn whenever the cover can be struck, before the pen test: a round the cover cannot stop
    // still uses it (combat.md 3.3), so the RNG stream does not depend on the weapon's penetration.
    const std::int32_t pen = std::max(w.kineticPen, w.hePen);
    // destruction.md 3.3: a round that passed the block roll struck its cover whether or not the cover stops
    // it (the draw is the one the built shot makes). The struck cell is where the points go; no new draw.
    const bool struck = cover.blockChance > 0 && rng_.chance(cover.blockChance);
    std::optional<CellXY> strikeCell;
    if (struck && rules_ && config_.grid) {
        strikeCell = struckCell(target, cellOf(from));
        if (strikeCell) addStruckPoints(weapon, *strikeCell);
        // destruction.md 3.3, 8.4: a garrisoned man's cover is his building's row: the round struck the
        // building, and the face of his slot cell takes the same points as D(b). No draw.
        if (const std::uint32_t b = slotBuilding_[target]; b != kNoBuilding && damageOn()) {
            if (sectionsOn_) { // destruction-v2.md 4: and the section of his slot, and his storey
                landStruckRound(target, shooter, weapon);
            } else {
                addBuildingDamage(
                    b, buildingPointsOf(weapon, slotWallOf(b, slotFloor_[target]), struckGroup(weapon)),
                    shooter, weapon, faceOfFacadeCell(buildings_[b], {slotX_[target], slotY_[target]}));
            }
        }
    }
    // wrecks.md 4.2 (#1335): a round struck on a hulk cell is stopped up to the hulk's armour (no new draw).
    std::int32_t blockPen = cover.blockPen;
    if (strikeCell && hulksOn_)
        if (const std::uint32_t k = hulkCellAt(*strikeCell); k != kNoHulk) blockPen = hulkStopPen(hulks_[k]);
    if (struck && pen <= blockPen) {
        events_.push_back({.type = CombatEventType::CoverHit,
                           .shooter = shooter,
                           .target = target,
                           .weapon = weapon,
                           .cell = strikeCell.value_or(CellXY{}),
                           .struck = strikeCell.has_value()});
        return;
    }
    events_.push_back({.type = CombatEventType::Hit,
                       .shooter = shooter,
                       .target = target,
                       .weapon = weapon,
                       .cell = strikeCell.value_or(CellXY{}),
                       .struck = strikeCell.has_value()});
    if (armoured(target)) { // vehicles.md 8.2-8.4 (#149)
        const HullContact contact = hullContactOf(soldierHeading(target), soldierPosition(target), from,
                                                  topAttack_[weapon] != 0, rules_->vehicleDamage);
        armourHit(shooter, target, weapon, contact, pen);
        return;
    }
    const std::int32_t armour =
        unitType_[target] == kNoUnitType ? 0 : config_.data->units[unitType_[target]].armour[ArmourFront];
    if (pen < armour) return;
    queueHit(target, w.damage, shooter, weapon);
}

// vehicles.md 8.5 step 2: mobility, firepower, shaken, in that order (no_effect does nothing). The caller has
// already cleared the marks (step 3). An immobilised vehicle stops at once (no braking) and its squad's move
// or Face pivot ends, so the squad does not stay "moving" toward a goal it can never reach (a vehicle squad
// is one vehicle).
void World::applyVehicleMarks(std::uint32_t j, std::uint8_t marks,
                              const std::array<HullContact, kVehicleOutcomeCount>& contacts) {
    const auto marked = [&](VehicleOutcome o) { return (marks >> static_cast<unsigned>(o)) & 1u; };
    const auto emit = [&](VehicleOutcome o) {
        events_.push_back({.type = CombatEventType::VehicleDamaged,
                           .shooter = kNoSoldier,
                           .target = j,
                           .weapon = kNoWeapon,
                           .outcome = o,
                           .contact = contacts[static_cast<std::size_t>(o)]});
    };
    if (marked(VehicleOutcome::Mobility) && !immobilised_[j]) {
        immobilised_[j] = 1;
        speed_[j] = 0;
        facing_[j] = 0;
        const std::uint32_t si = squadOf_[j];
        if (squads_[si].moving) stopSquad(si);
        goalX_[j] = posX_[j]; // stands where it was hit
        goalY_[j] = posY_[j];
        emit(VehicleOutcome::Mobility);
    }
    if (marked(VehicleOutcome::Firepower) && !disarmed_[j]) {
        disarmed_[j] = 1;
        target_[j] = kNoTarget;
        emit(VehicleOutcome::Firepower);
    }
    if (marked(VehicleOutcome::Shaken)) {
        shakenUntil_[j] = tick_ + secondsToTicks(rules_->vehicleDamage.shakenDurationS);
        emit(VehicleOutcome::Shaken);
    }
}

bool World::armoured(std::uint32_t soldier) const {
    return rules_ && unitType_[soldier] != kNoUnitType && rules_->vehicleDamage.armoured(classOf(soldier));
}

bool World::hasImmobilised(const Squad& s) const {
    return std::any_of(s.members.begin(), s.members.end(),
                       [&](std::uint32_t m) { return hp_[m] > 0 && immobilised_[m]; });
}

// vehicles.md 8.4 steps 3-6 (the Hit is already out). u3 is drawn on every hit, even when P is 0 or 1, so the
// stream does not depend on armour or penetration values; u4 only on a penetration.
// The events and marks carry `contact` whole (#1107), the same value whose facing the roll read.
void World::armourHit(std::uint32_t firer, std::uint32_t target, std::uint32_t weapon, HullContact contact,
                      std::int32_t pen) {
    const VehicleDamageRules& vd = rules_->vehicleDamage;
    const WeaponDef& w = config_.data->weapons[weapon];
    const ArmourFacing facing = contact.facing;
    const std::int32_t armour = config_.data->units[unitType_[target]].armour[facing];
    const Scalar p = penetrationChance(pen - armour, vd.penBand);
    if (!rng_.chance(p)) {
        events_.push_back({.type = CombatEventType::Bounce,
                           .shooter = firer,
                           .target = target,
                           .weapon = weapon,
                           .contact = contact});
        if (w.damage >= Scalar(vd.shakeMinDamage)) markVehicle(target, VehicleOutcome::Shaken, contact);
        return;
    }
    events_.push_back({.type = CombatEventType::Penetration,
                       .shooter = firer,
                       .target = target,
                       .weapon = weapon,
                       .contact = contact});
    queueHit(target, w.damage, firer, weapon);
    vdPenContact_[target] = contact;
    markVehicle(target, pickOutcome(vd.outcomes[facing], rng_.below(100)), contact);
}

std::uint64_t World::stateHash() const {
    StateHasher h;
    h.add(tick_);
    h.add(replay_.dataHash);
    for (auto w : std::span<const std::uint64_t, 4>(rng_.state(), 4))
        h.add(w);
    h.add(static_cast<std::uint64_t>(posX_.size()));
    for (std::size_t i = 0; i < posX_.size(); ++i) {
        h.add(posX_[i]);
        h.add(posY_[i]);
        h.add(goalX_[i]);
        h.add(goalY_[i]);
        if (const auto& climb = climbs_[i]; climb.active()) {
            h.add(climb.direction);
            h.add(climb.elapsed);
            h.add(climb.duration);
            h.add(climb.start);
        }
        // Only vehicles ever change heading and speed (whether a soldier is one is fixed by its unit type,
        // hashed below), so infantry leave them out and the movement-only reference hash is unchanged.
        if (drives_[i]) {
            h.add(headX_[i]);
            h.add(headY_[i]);
            h.add(speed_[i]);
            h.add(facing_[i]); // Face pivot (#120): vehicles only, like the heading
            h.add(faceX_[i]);
            h.add(faceY_[i]);
            h.add(immobilised_[i]); // vehicle damage (#149, vehicles.md 8.7)
            h.add(disarmed_[i]);
            h.add(shakenUntil_[i]);
            if (isTurret(i)) { // arcs.md 9 (#928): the gun yaw and the guard of a listed vehicle only
                h.add(gunX_[i]);
                h.add(gunY_[i]);
                h.add(guardMode_[i]);
                h.add(guardX_[i]);
                h.add(guardY_[i]);
            }
        }
        h.add(owner_[i]);
        h.add(squadOf_[i]);
        h.add(unitType_[i]);
        h.add(side_[i]); // formation side (#106)
        h.add(hp_[i]);
        h.add(weapon_[i]);
        h.add(cooldown_[i]);
        h.add(target_[i]);
    }
    // Spotting state (#83) only exists to be read with combat rules, so worlds without them (the unarmed
    // movement benchmark) keep their hash. The same goes for the map.
    if (rules_) {
        for (std::size_t i = 0; i < posX_.size(); ++i) {
            h.add(lastShotTick_[i]);
            h.add(moved_[i]);
        }
        h.add(static_cast<std::uint64_t>(spottedUntil_.size()));
        for (const auto& row : spottedUntil_)
            for (Tick until : row)
                h.add(until);
        // Suppression (#85) likewise only moves with combat rules.
        for (std::size_t i = 0; i < posX_.size(); ++i) {
            h.add(supp_[i]);
            h.add(suppState_[i]);
            h.add(lastSuppressedTick_[i]);
            h.add(hasThreat_[i]);
            h.add(threatX_[i]);
            h.add(threatY_[i]);
        }
        for (const auto& s : squads_) {
            h.add(static_cast<std::uint8_t>(s.broken));
            h.add(static_cast<std::uint8_t>(s.hasRunFrom));
            h.add(s.runFrom.x);
            h.add(s.runFrom.y);
            // Pace (#118) has rules only with combat rules, so the movement-only benchmark keeps its hash.
            h.add(static_cast<std::uint8_t>(s.pace));
            // Fire control (#119) likewise.
            h.add(static_cast<std::uint8_t>(s.fireMode));
            h.add(s.focusSquad);
            // Fall back (#120) needs combat rules (its distance is theirs).
            h.add(static_cast<std::uint8_t>(s.fallingBack));
        }
        for (std::size_t i = 0; i < posX_.size(); ++i)
            h.add(lastShotSquad_[i]); // #119
        // Indirect fire (#186) needs the he rules, so worlds without combat rules keep their hashes.
        for (const auto& s : squads_) {
            h.add(static_cast<std::uint8_t>(s.missionActive));
            h.add(s.missionPoint.x);
            h.add(s.missionPoint.y);
            h.add(s.roundsLeft);
            h.add(static_cast<std::uint8_t>(s.hasRanging));
            h.add(s.rangingPoint.x);
            h.add(s.rangingPoint.y);
            h.add(s.rangedCount);
            h.add(s.setUpTick);
            h.add(static_cast<std::uint8_t>(s.missionShell)); // #196
            if (s.hasLay || teamOfSquad(s)) { // arcs.md 9 (#929): a listed team or mortar squad only
                h.add(s.packUntil);
                h.add(static_cast<std::uint8_t>(s.hasLay));
                h.add(s.lay.x);
                h.add(s.lay.y);
            }
        }
        h.add(nextRoundId_);
        h.add(static_cast<std::uint64_t>(rounds_.size()));
        for (const RoundInFlight& r : rounds_) {
            h.add(r.id);
            h.add(r.owner);
            h.add(r.squad);
            h.add(r.firer);
            h.add(r.weapon);
            h.add(r.impact.x);
            h.add(r.impact.y);
            h.add(r.landTick);
            h.add(r.rangingPoint.x);
            h.add(r.rangingPoint.y);
            h.add(static_cast<std::uint8_t>(r.shell)); // #196
        }
        // Smoke (#195) needs the smoke rules. The layer is rebuilt from these every tick, so it is not
        // hashed.
        for (const auto& s : squads_) {
            h.add(static_cast<std::uint8_t>(s.smokeSource));
            h.add(s.smokeCharges);
            h.add(s.smokeReadyTick);
        }
        h.add(nextCloudId_);
        h.add(static_cast<std::uint64_t>(clouds_.size()));
        for (const SmokeCloud& c : clouds_) {
            h.add(c.id);
            h.add(static_cast<std::uint8_t>(c.source));
            h.add(c.weapon); // #196
            h.add(c.centre.x);
            h.add(c.centre.y);
            h.add(c.startTick);
            h.add(c.rc);
            h.add(c.buildTicks);
            h.add(c.lifeTicks);
            h.add(c.fadeTicks);
        }
    }
    if (config_.grid) {
        h.add(gridHash_);
        // Paths (#143) exist only with a grid, so gridless worlds keep their hashes.
        for (const auto& s : squads_) {
            h.add(s.pathTicket);
            h.add(s.pathNext);
            h.add(static_cast<std::uint64_t>(s.path.size()));
            for (const Vec2& p : s.path) {
                h.add(p.x);
                h.add(p.y);
            }
        }
        paths_->hashInto(h);
        // Vehicle manoeuvres (#547, #162, vehicles.md 9.8) happen only on a path, so only with a grid.
        for (const auto& s : squads_) {
            h.add(static_cast<std::uint8_t>(s.manoeuvre));
            h.add(static_cast<std::uint8_t>(s.manoeuvreDir));
            h.add(static_cast<std::uint8_t>(s.manoeuvreSide));
            h.add(s.manoeuvreLeft);
            h.add(s.manoeuvreLegs);
            h.add(s.backoffs);
        }
        // Taking cover (#173) happens only on a grid, so gridless worlds keep their hashes.
        for (std::size_t i = 0; i < posX_.size(); ++i) {
            h.add(hasCover_[i]);
            h.add(coverX_[i]);
            h.add(coverY_[i]);
        }
        for (const auto& s : squads_) {
            h.add(static_cast<std::uint8_t>(s.hasCoverThreat));
            h.add(s.coverThreat.x);
            h.add(s.coverThreat.y);
            h.add(s.coverRetryTick); // #823
            // #910: hashed only when set, so every scenario without a final heading keeps its hash.
            if (s.hasFinalHeading) {
                h.add(s.finalHeading.x);
                h.add(s.finalHeading.y);
            }
        }
    }

    // Drills (#836, drills.md 8): hashed only with a drills block, so a World without one keeps its hash.
    if (rules_ && rules_->drills.enabled)
        for (const auto& s : squads_) {
            h.add(s.lastShotAt);
            h.add(s.reactUntil);
            h.add(static_cast<std::uint8_t>(s.hasContact));
            h.add(s.contactPoint.x);
            h.add(s.contactPoint.y);
            h.add(s.contactTick);
            h.add(static_cast<std::uint8_t>(s.screenMoves));
            h.add(s.boundPhase); // #837
            h.add(s.boundTick);
            h.add(s.boundFrom.x);
            h.add(s.boundFrom.y);
        }
    // Casualties (#839, drills.md 8): hashed with the same block. draggedBy_ is rebuilt from dragging_.
    if (rules_ && rules_->drills.enabled)
        for (std::size_t i = 0; i < posX_.size(); ++i) {
            h.add(wounded_[i]);
            h.add(dragging_[i]);
        }
    // Casualty carry (#1256, crossing.md 5): hashed only where set, so every world without a carry keeps its
    // hash. The casevac numbers are not in the data hash (data.h CasevacRules), so they are hashed here while
    // any squad has carry on: that is when they can change a result.
    {
        bool anyCarry = false;
        for (std::uint32_t si = 0; si < squads_.size(); ++si)
            if (squads_[si].carry) {
                anyCarry = true;
                h.add(si);
            }
        if (anyCarry && rules_ && rules_->casevac.enabled) {
            h.add(rules_->casevac.carryMps);
            h.add(rules_->casevac.pickupS);
            h.add(rules_->casevac.reachM);
        }
        for (std::uint32_t i = 0; i < bearing_.size(); ++i)
            if (bearing_[i] != kNoSoldier) {
                h.add(i);
                h.add(bearing_[i]);
                h.add(carryPhase_[i]);
                h.add(carryTick_[i]);
            }
    }
    // Start zones (#233) are fixed input that changes taking cover: hashed only when present, so worlds
    // without a scenario keep their hashes.
    if (hasZones_) h.add(zonesHash_);
    // Weather (#938, weather.md 8.2) is fixed input; its values are derived from it and the tick. Hashed only
    // with a schedule, so worlds without one keep their hashes.
    if (config_.weather) h.add(weatherHash_);
    if (config_.victory) {
        // Victory (#128) exists only with a victory config, so worlds without one keep their hashes.
        h.add(victoryHash_);
        for (const PointStatus& p : points_) {
            h.add(p.meter);
            h.add(static_cast<std::uint8_t>(p.owner));
            h.add(p.presentA);
            h.add(p.presentB);
        }
        h.add(tickets_[0]);
        h.add(tickets_[1]);
        h.add(static_cast<std::uint8_t>(outcome_.state));
        h.add(outcome_.winner);
        h.add(static_cast<std::uint8_t>(outcome_.reason));
        h.add(outcome_.endTick);
    }
    if (config_.crossing) {
        // Crossing (#1255, crossing.md 4.2) exists only with a crossing config, so worlds without one keep
        // their hashes. Never with victory (worldConfigError()), so the outcome is hashed once.
        h.add(crossingHash_);
        for (const CrossingWoundedStatus& w : crossingWounded_) {
            h.add(static_cast<std::uint8_t>(w.state));
            h.add(w.tick);
        }
        h.add(static_cast<std::uint8_t>(outcome_.state));
        h.add(outcome_.winner);
        h.add(static_cast<std::uint8_t>(outcome_.reason));
        h.add(outcome_.endTick);
    }
    h.add(static_cast<std::uint64_t>(squads_.size()));
    for (const auto& s : squads_) {
        h.add(s.owner);
        h.add(s.destination.x);
        h.add(s.destination.y);
        h.add(static_cast<std::uint8_t>(s.moving));
        h.add(s.leader);
        h.add(s.heading.x);
        h.add(s.heading.y);
        h.add(static_cast<std::uint8_t>(s.formation));
        h.add(static_cast<std::uint64_t>(s.slotOrder.size())); // #420
        for (const auto m : s.slotOrder)
            h.add(m);
    }
    // Garrisons (#226, buildings.md 12): hashed unconditionally, so every reference hash moves once with S2.
    for (std::size_t i = 0; i < posX_.size(); ++i) {
        h.add(slotBuilding_[i]);
        h.add(slotX_[i]);
        h.add(slotY_[i]);
        h.add(slotFloor_[i]);
    }
    for (const auto& s : squads_) {
        h.add(static_cast<std::uint8_t>(s.garrisonState));
        h.add(s.garrisonBuilding);
        h.add(s.door.x);
        h.add(s.door.y);
        h.add(s.nextDoorTick);
        h.add(s.garrisonStartTick);
        h.add(static_cast<std::uint8_t>(s.exitOrder));
        h.add(s.exitTarget.x);
        h.add(s.exitTarget.y);
        h.add(static_cast<std::uint8_t>(s.exitPace));
        h.add(static_cast<std::uint8_t>(s.exitFormation));
        h.add(static_cast<std::uint8_t>(s.exitStarted));
    }
    // Transport (#400, transport.md 11): hashed unconditionally, so every reference hash moves once.
    for (std::size_t i = 0; i < posX_.size(); ++i)
        h.add(aboard_[i]);
    for (const auto& s : squads_) {
        h.add(s.exitCarrier);
        h.add(static_cast<std::uint8_t>(s.mountState));
        h.add(s.mountCarrier);
        h.add(static_cast<std::uint8_t>(s.mountOrder));
        h.add(s.mountTarget.x);
        h.add(s.mountTarget.y);
        h.add(static_cast<std::uint8_t>(s.mountPace));
        h.add(static_cast<std::uint8_t>(s.mountFormation));
        h.add(s.mountNextCarrier);
        h.add(static_cast<std::uint8_t>(s.mountStarted));
        h.add(s.nextRampTick);
    }
    // Building damage (#295, buildings.md 19.9): hashed unconditionally, so every reference hash moves once.
    // The ruin cells of the World's grid follow from the states, so the grid is not hashed again.
    h.add(static_cast<std::uint64_t>(bldDamage_.size()));
    for (std::size_t b = 0; b < bldDamage_.size(); ++b) {
        h.add(bldDamage_[b]);
        h.add(bldState_[b]);
    }
    // Faces (#614, destruction.md 13): F(b, f) per face in index order and fallenHalf(b), hashed with the
    // destruction rules and damageable buildings. The holed flags follow from F, so they are not hashed.
    if (facesOn_)
        for (std::size_t b = 0; b < bldFace_.size(); ++b) {
            h.add(static_cast<std::uint64_t>(bldFace_[b].size()));
            for (const std::int32_t p : bldFace_[b])
                h.add(p);
            h.add(bldFallen_[b]);
        }
    // Destruction v2 (#848, destruction-v2.md 12): wall sections, roof cells, storey points, the storeys
    // standing and the revision of each building, in index order; hashed only with the destruction_v2 block,
    // so tables without it keep their hash. Crater depth, spill and sectionFallen are derived. The per-tick
    // marks of a hit (hitU, hitGroup) never outlive the destruction step, so they are not state.
    if (sectionsOn_)
        for (std::size_t b = 0; b < sections_.size(); ++b) {
            h.add(static_cast<std::uint64_t>(sections_[b].size()));
            for (const SectionState& s : sections_[b]) {
                h.add(s.points);
                h.add(s.state);
                h.add(s.u);
            }
            h.add(static_cast<std::uint64_t>(roofs_[b].size()));
            for (const RoofCell& r : roofs_[b]) {
                h.add(r.points);
                h.add(r.state);
            }
            for (const std::int32_t p : floorPts_[b])
                h.add(p);
            h.add(standing_[b]);
            h.add(bldRevision_[b]);
        }
    if (sectionsOn_) h.add(groundRev_); // #851 (destruction-v2.md 12)
    // Ram (#849, destruction-v2.md 12): the ram state of every squad, hashed with the sections.
    if (sectionsOn_)
        for (const Squad& s : squads_) {
            h.add(static_cast<std::uint8_t>(s.ramState));
            h.add(s.ramBuilding);
            h.add(s.ramBay.x);
            h.add(s.ramBay.y);
            h.add(s.ramApproach.x);
            h.add(s.ramApproach.y);
        }
    // Hand grenades (#850, destruction-v2.md 12): each squad's grenades left, each soldier's ready tick and
    // the grenades in the air, hashed with the sections.
    if (sectionsOn_) {
        for (const Squad& s : squads_)
            h.add(s.grenades);
        for (const Tick t : grenadeReady_)
            h.add(t);
        h.add(static_cast<std::uint64_t>(grenadesAir_.size()));
        for (const GrenadeInFlight& g : grenadesAir_) {
            h.add(g.thrower);
            h.add(g.building);
            h.add(g.at.x);
            h.add(g.at.y);
            h.add(g.storey);
            h.add(static_cast<std::uint8_t>(g.in));
            h.add(g.landTick);
        }
    }
    // Constructions (#712, construction.md 5.6): the walls each building resolved to (its slot wall per floor
    // and its structure wall; upper_from_m acts only through these), hashed only with constructions.json so
    // worlds without it keep their hash. Static, but a map and a table that disagree must not look equal.
    if (!bldSlotWall_.empty()) {
        h.add(static_cast<std::uint64_t>(bldSlotWall_.size()));
        for (std::size_t b = 0; b < bldSlotWall_.size(); ++b) {
            h.add(static_cast<std::uint64_t>(bldSlotWall_[b].size()));
            for (const std::uint32_t wall : bldSlotWall_[b])
                h.add(wall);
            h.add(bldStructWall_[b]);
        }
    }
    // Building fire (#1036, building-fire.md 11): per building F(b), t_i and the cause (state), then its
    // class, cloud centre and rc and its neighbour list (static, derived at load: a map and tables that burn
    // differently must not look equal), only when fire is on, so worlds without it keep their hash.
    if (fireOn_) {
        h.add(static_cast<std::uint64_t>(fireF_.size()));
        for (std::size_t b = 0; b < fireF_.size(); ++b) {
            h.add(fireF_[b]);
            h.add(fireT_[b]);
            h.add(fireCause_[b]);
            h.add(static_cast<std::uint8_t>(fireClass_[b]));
            h.add(fireCentre_[b].x);
            h.add(fireCentre_[b].y);
            h.add(fireRc_[b]);
            h.add(static_cast<std::uint64_t>(fireNbrs_[b].size()));
            for (const std::uint32_t o : fireNbrs_[b])
                h.add(o);
        }
    }
    // Breaching (#448, engineers.md 12): hashed with the breach rules, so every --data hash moves once and
    // worlds without them keep theirs. The gap cells of the World's grid follow from the breach list, so the
    // grid is not hashed again.
    if (breachOn()) {
        for (const auto& s : squads_) {
            h.add(s.breachCharges);
            h.add(static_cast<std::uint8_t>(s.breachState));
            h.add(s.breachA.x);
            h.add(s.breachA.y);
            h.add(s.breachP.x);
            h.add(s.breachP.y);
            h.add(s.breachS.x);
            h.add(s.breachS.y);
            h.add(s.placeStart);
            h.add(s.breachProgress);
            h.add(s.breachPlacer);
        }
        h.add(static_cast<std::uint64_t>(charges_.size()));
        for (const PlacedCharge& c : charges_) {
            h.add(c.aim.x);
            h.add(c.aim.y);
            h.add(c.building);
            h.add(c.owner);
            h.add(c.firer);
            h.add(c.squad);
            h.add(c.blastTick);
        }
        h.add(static_cast<std::uint64_t>(breaches_.size()));
        for (const BreachGap& g : breaches_) {
            h.add(g.aim.x);
            h.add(g.aim.y);
            h.add(static_cast<std::uint64_t>(g.cells.size()));
            for (const CellXY c : g.cells) {
                h.add(c.x);
                h.add(c.y);
            }
        }
    }
    // Props (#612, destruction.md 13): hashed with the destruction rules and props, so worlds without them
    // keep their hash. The cells of the World's grid follow from the states, so the grid is not hashed again;
    // the flip marks are transient (empty between steps).
    if (propsOn()) {
        h.add(static_cast<std::uint64_t>(props_.size()));
        for (const PropState& p : props_) {
            h.add(p.points);
            h.add(p.state);
            h.add(p.stateTick);
        }
    }
    // Destruction cells (#613, destruction.md 13): the cell damage table in its sorted order, only when it
    // has an entry, so a run that damages no cell keeps its hash. The grid's cell layers and costs follow
    // from the table; the dirty list is transient (empty between steps).
    if (!cellDamage_.empty()) {
        h.add(static_cast<std::uint64_t>(cellDamage_.size()));
        for (const CellDamage& e : cellDamage_) {
            h.add(e.cell);
            h.add(static_cast<std::uint8_t>(e.cls));
            h.add(e.state);
            h.add(e.points);
        }
    }
    // Lone trees (#617, destruction.md 13): hashed with the destruction rules and trees, so worlds without
    // them keep their hash. The trunk cells are part of the state (the walk depends on the grid of the
    // moment); the grid's cells and costs follow from them. The tick's heaviest impacts are transient.
    if (treesOn()) {
        h.add(static_cast<std::uint64_t>(trees_.size()));
        for (const TreeState& t : trees_) {
            h.add(t.points);
            h.add(t.state);
            h.add(t.dir);
            h.add(static_cast<std::uint8_t>(t.cleared));
            h.add(static_cast<std::uint64_t>(t.trunk.size()));
            for (const CellXY c : t.trunk) {
                h.add(c.x);
                h.add(c.y);
            }
        }
    }
    // Vehicle wrecks (#1335, wrecks.md 8.2): the hulk list in creation order, only when it has a hulk, so a
    // run in which no vehicle dies or is immobilised keeps its hash. The owner table and the cells' grid
    // features and costs follow from it.
    if (!hulks_.empty()) {
        h.add(static_cast<std::uint64_t>(hulks_.size()));
        for (const Hulk& k : hulks_) {
            h.add(k.vehicle);
            h.add(static_cast<std::uint8_t>(k.stage));
            h.add(k.stageTick);
            h.add(static_cast<std::uint64_t>(k.cells.size()));
            for (const CellXY c : k.cells) {
                h.add(c.x);
                h.add(c.y);
            }
        }
    }
    // Missiles in flight (#384, vehicles.md 10.5 rule 4): hashed only when there is one, so a run in which
    // no missile is ever launched keeps its hash.
    if (!missiles_.empty()) {
        h.add(static_cast<std::uint64_t>(missiles_.size()));
        for (const MissileInFlight& m : missiles_) {
            h.add(m.shooter);
            h.add(m.target);
            h.add(m.weapon);
            h.add(m.launch.x);
            h.add(m.launch.y);
            h.add(static_cast<std::uint8_t>(m.elevated));
            h.add(m.hitChance);
            h.add(m.impactTick);
        }
    }
    // Smoke reflexes (#385, vehicles.md 10.6 rule 4): likewise only when one is pending.
    if (!reflexes_.empty()) {
        h.add(static_cast<std::uint64_t>(reflexes_.size()));
        for (const SmokeReflex& r : reflexes_) {
            h.add(r.squad);
            h.add(r.toward.x);
            h.add(r.toward.y);
            h.add(r.tick);
        }
    }
    return h.value();
}

World World::fromReplay(const Replay& replay, Tick untilTick, const WorldConfig& base) {
    WorldConfig cfg = base;
    cfg.seed = replay.seed;
    World w(cfg);
    if (!w.configError().empty()) return w; // #96: inert, its tick never moves
    for (const auto& c : replay.commands)
        w.submit(c);
    while (w.tick() < untilTick)
        w.step();
    return w;
}

} // namespace simcore
