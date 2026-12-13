// Cover in the hit roll (#84; docs/design/combat.md 3.3). T-COV-2 and T-COV-3 are the design's acceptance
// tests (T-COV-1, which cover class a target gets, is in test_los.cpp). Weapon rows copy the accuracy, range
// and penetration of data/weapons.csv's rifle_556 and hmg_127, with a fast rate of fire so the test needs
// fewer ticks; the cover rules are the repository's combat_rules.json. Their suppression is 0 so the target
// is never suppressed: a broken target would run from the shooter (#85) and change the geometry under test.

#include <doctest/doctest.h>

#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "rifle_556,Test Rifle,small_arms,400,1200,0.35,0.08,0,0,0,1\n" // 0: pen 0
    "hmg_127,Test HMG,mg,1500,1200,0.22,0.06,0,3,0,1\n";           // 1: pen 3

const char* kUnits = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                     "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
                     "rifleman,a,Rifleman,infantry,rifle,1,1,6,5,0,0,0,0,rifle_556,1,x,foot\n" // 0
                     "gunner,a,Gunner,infantry,rifle,1,1,6,5,0,0,0,0,hmg_127,1,x,foot\n"       // 1
                     "dummy,a,Dummy,infantry,rifle,1,1000000,6,5,0,0,0,0,,1,x,foot\n" // 2: tough target
                     // 3: no cover use. Armour 99 so no round penetrates: since vehicle damage (#149) a
                     // penetration rolls an outcome that can kill it, which would end the shooting.
                     "softtank,a,Soft Tank,mbt,mbt,1,1000000,60,40,99,99,99,99,,1,x,tracked\n";

enum : std::uint32_t { Rifleman, Gunner, Dummy, SoftTank };

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

// Built once without asserting inside the static initialiser; every caller checks the result.
const DataTables& tables() {
    static const DataLoadResult r = [] {
        DataLoadResult out;
        parseTestFormations(out);
        parseWeaponsCsv(kWeapons, "w", out);
        parseUnitsCsv(kUnits, "u", out);
        parseTestMobility(out);
        parseCombatRulesJson(repoCombatRules(), "combat_rules.json", out);
        // Map props (#274): their sight rows extend combat_rules.json -> features.
        std::ifstream props(std::string(CONTENTION_DATA_DIR) + "/props.json", std::ios::binary);
        std::ostringstream ss;
        ss << props.rdbuf();
        parsePropsJson(ss.str(), "props.json", out);
        // These tests pin the cover rates of a wall that stays whole through 20,000 rounds; with the
        // destruction rules the wall wears (destruction.md 5), which test_destruction.cpp tests.
        if (out.tables.combat) out.tables.combat->destruction = {};
        return out;
    }();
    REQUIRE(r.ok());
    return r.tables;
}

Command spawn(PlayerId p, Vec2 at, std::uint32_t unitType) {
    Command c;
    c.player = p;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.unitType = unitType;
    return c;
}

struct Tally {
    int shots = 0, hits = 0, coverHits = 0;
    double damage = 0; // hp the target lost
    double hitRate() const { return double(hits + coverHits) / shots; }
    double throughRate() const { return double(hits) / shots; }
};

// Target (soldier 0) at cell (50, 50), shooter (soldier 1) at cell (shooterX, 50), `shots` shots.
Tally shootAt(const GameplayGrid& g, std::uint32_t shooterType, std::uint32_t targetType,
              std::uint32_t shooterX, int shots, std::uint64_t seed = 84) {
    World w({.seed = seed, .data = &tables(), .grid = &g});
    w.submit(spawn(0, GameplayGrid::cellCentre(50, 50), targetType));
    w.submit(spawn(1, GameplayGrid::cellCentre(shooterX, 50), shooterType));
    w.step();
    const Scalar hp0 = w.soldierHp(0);
    Tally t;
    for (int guard = 0; t.shots < shots; ++guard) {
        REQUIRE(guard < shots * 100); // a dead target ends the shooting: fail, don't hang
        w.step();
        for (const auto& e : w.events()) {
            t.shots += e.type == CombatEventType::Shot;
            t.hits += e.type == CombatEventType::Hit;
            t.coverHits += e.type == CombatEventType::CoverHit;
        }
    }
    t.damage = double(hp0 - w.soldierHp(0));
    return t;
}

// |actual - expected| <= tol: the design states its tolerances as absolute rates.
bool within(double actual, double expected, double tol) {
    return actual >= expected - tol && actual <= expected + tol;
}

// combat.md 3.6.2: the hit chance at a still man `distM` metres away from a weapon of the kind with `halfM`,
// before cover and opacity: base / (1 + (d / half)^2) x posture.stationary. The factors are read from the
// loaded man_target block, so a data change moves these expectations with the rules.
double atStillMan(double base, double distM, WeaponKind kind) {
    const ManTargetRules& m = tables().combat->manTarget;
    const double half = m.halfM[static_cast<std::size_t>(kind)];
    const double r = distM / half;
    return base / (1.0 + r * r) * m.stationary;
}
double heavyHit() {
    return tables().combat->cover[std::size_t(CoverClass::Heavy)].hitMult;
}
double lightHit() {
    return tables().combat->cover[std::size_t(CoverClass::Light)].hitMult;
}

GameplayGrid gridWith(std::uint32_t featureX, Feature f) {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    if (f != Feature::None) g->setFeature(featureX, 50, f);
    return *g;
}

} // namespace

TEST_CASE("cover: T-COV-2 a wall halves the hits that land and stops every rifle round it takes") {
    const auto g = gridWith(51, Feature::Wall);
    const Tally t = shootAt(g, Rifleman, Dummy, 52, 20000);
    const double base = 0.35 + (0.08 - 0.35) * 4.0 / 400.0; // 0.3473
    // T-MAN-4 (combat.md 3.6.6): 0.3473 x 0.99929 (range, half_m 150) x 0.6 (still) x 0.4 (heavy) = 0.0833.
    CHECK(within(t.hitRate(), atStillMan(base, 4, WeaponKind::SmallArms) * heavyHit(), 0.01));
    CHECK(within(t.hitRate(), 0.0833, 0.01)); // the same number, from the design's literals
    CHECK(within(double(t.coverHits) / (t.hits + t.coverHits), 0.5, 0.02));
    CHECK(t.damage == doctest::Approx(t.hits)); // 1 damage per Hit; no CoverHit does damage
}

// T-PROP-4 (props.md 7): a car is heavy cover like the wall (same rates as T-COV-2); bales are light cover
// that stops nothing. Both are within peek reach of both ends here, so their opacity does not count.
TEST_CASE("cover: T-PROP-4 a parked car stops rounds like a wall, bales only hide") {
    const double base = 0.35 + (0.08 - 0.35) * 4.0 / 400.0; // 0.3473
    const Tally car = shootAt(gridWith(51, Feature::Vehicle), Rifleman, Dummy, 52, 20000);
    CHECK(within(car.hitRate(), atStillMan(base, 4, WeaponKind::SmallArms) * heavyHit(), 0.01)); // 0.0833
    CHECK(within(double(car.coverHits) / (car.hits + car.coverHits), 0.5, 0.02));
    CHECK(car.damage == doctest::Approx(car.hits));

    const Tally bales = shootAt(gridWith(51, Feature::Bales), Rifleman, Dummy, 52, 20000);
    CHECK(bales.coverHits == 0);
    CHECK(
        within(bales.throughRate(), atStillMan(base, 4, WeaponKind::SmallArms) * lightHit(), 0.01)); // 0.0833
}

TEST_CASE("cover: T-COV-3 a round with pen above block_pen goes through the wall") {
    const auto g = gridWith(51, Feature::Wall);
    const Tally t = shootAt(g, Gunner, Dummy, 52, 20000);
    const double base = 0.22 + (0.06 - 0.22) * 4.0 / 1500.0; // 0.2196
    CHECK(t.coverHits == 0);
    // T-MAN-4: 0.2196 x 0.9996 (range, mg half_m 200) x 0.6 x 0.4 = 0.0527.
    CHECK(within(t.throughRate(), atStillMan(base, 4, WeaponKind::MachineGun) * heavyHit(), 0.01));
    CHECK(within(t.throughRate(), 0.0527, 0.01));
    CHECK(t.damage == doctest::Approx(t.hits));
}

TEST_CASE("cover: soft cover lowers the hit chance but stops nothing") {
    const auto g = gridWith(51, Feature::Hedge); // within peek reach of both ends: LOS clear
    const Tally t = shootAt(g, Rifleman, Dummy, 52, 20000);
    const double base = 0.35 + (0.08 - 0.35) * 4.0 / 400.0;
    CHECK(t.coverHits == 0);
    CHECK(within(t.throughRate(), atStillMan(base, 4, WeaponKind::SmallArms) * lightHit(), 0.01));
}

TEST_CASE("cover: the wall counts only on the shooter's side, and only for classes that use cover") {
    const double base = 0.35 + (0.08 - 0.35) * 4.0 / 400.0;
    // Wall behind the target (west), shooter east: no cover.
    const auto behind = gridWith(49, Feature::Wall);
    const Tally t = shootAt(behind, Rifleman, Dummy, 52, 10000);
    CHECK(t.coverHits == 0);
    CHECK(within(t.throughRate(), atStillMan(base, 4, WeaponKind::SmallArms), 0.015)); // a man: 0.2081
    // A tank behind the same wall as T-COV-2 gets no cover from it.
    const auto front = gridWith(51, Feature::Wall);
    const Tally tank = shootAt(front, Rifleman, SoftTank, 52, 10000);
    CHECK(tank.coverHits == 0);
    CHECK(within(tank.throughRate(), base, 0.015)); // not a man: no range or posture factor (T-MAN-3)
}

TEST_CASE("cover: opacity along the ray scales the hit chance") {
    // 10 forest cells (20 m) between: opacity 0.4, hits x 0.6. Shooter 30 cells (60 m) east of the target.
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    for (std::uint32_t x = 60; x < 70; ++x)
        g->setTerrain(x, 50, TerrainClass::Forest);
    const Tally t = shootAt(*g, Rifleman, Dummy, 80, 20000);
    const double base = 0.35 + (0.08 - 0.35) * 60.0 / 400.0;
    CHECK(t.coverHits == 0);
    CHECK(within(t.throughRate(), atStillMan(base, 60, WeaponKind::SmallArms) * 0.6, 0.01));
}

TEST_CASE("cover: map 01's walls give heavy cover from the loaded feature layer") {
    // Cover comes from the grid the map loader built (combat_rules.json features), not from anything drawn.
    const DataLoadResult real = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(real.ok());
    const auto map = loadMapFile(std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01/map.json",
                                 real.tables.terrain);
    REQUIRE(map.ok());
    const GameplayGrid& g = map.map->grid;
    // The first wall cell (row-major) with clear cells on both sides along its row: a north-south wall run.
    const auto clear = [&](std::int32_t x, std::int32_t y) {
        return featureOfCell(&g, {x, y}) == Feature::None;
    };
    CellXY wall{-1, -1};
    for (std::uint32_t y = 0; y < g.height() && wall.x < 0; ++y)
        for (std::uint32_t x = 3; x + 3 < g.width() && wall.x < 0; ++x) {
            const auto xi = std::int32_t(x), yi = std::int32_t(y);
            if (g.featureAt(x, y) == Feature::Wall && clear(xi - 3, yi) && clear(xi - 2, yi) &&
                clear(xi - 1, yi) && clear(xi + 1, yi) && clear(xi + 2, yi))
                wall = {xi, yi};
        }
    REQUIRE(wall.x >= 0);
    const CellXY target{wall.x - 1, wall.y}, east{wall.x + 1, wall.y}, west{wall.x - 3, wall.y};
    REQUIRE(real.tables.combat);
    const CombatRules& rules = *real.tables.combat; // the same data the grid was loaded with
    CHECK(coverAgainst(&g, rules, target, east, true).cover == CoverClass::Heavy);
    CHECK(coverAgainst(&g, rules, target, west, true).cover != CoverClass::Heavy);

    // And a rifleman firing across it from the east has rounds stopped by it.
    World w({.seed = 84, .data = &tables(), .grid = &g});
    w.submit(spawn(0, GameplayGrid::cellCentre(std::uint32_t(target.x), std::uint32_t(target.y)), Dummy));
    w.submit(spawn(1, GameplayGrid::cellCentre(std::uint32_t(east.x), std::uint32_t(east.y)), Rifleman));
    w.step();
    const Scalar hp0 = w.soldierHp(0);
    int hits = 0, coverHits = 0;
    for (int i = 0; i < 2000; ++i) {
        w.step();
        for (const auto& e : w.events()) {
            hits += e.type == CombatEventType::Hit;
            coverHits += e.type == CombatEventType::CoverHit;
        }
    }
    CHECK(coverHits > 0);
    CHECK(double(hp0 - w.soldierHp(0)) == doctest::Approx(hits));
}

TEST_CASE("cover: shots behind cover replay exactly") {
    const auto g = gridWith(51, Feature::Wall);
    const Tally a = shootAt(g, Rifleman, Dummy, 52, 2000, 7);
    const Tally b = shootAt(g, Rifleman, Dummy, 52, 2000, 7);
    CHECK(a.hits == b.hits);
    CHECK(a.coverHits == b.coverHits);
}
