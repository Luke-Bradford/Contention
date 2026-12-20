// Indirect fire, direct HE and HE blast (#186, #187; docs/design/indirect-fire.md). T-HE-1..11 are the
// design's acceptance tests (10; T-HE-7's direct-HE half is in T-HE-9). Ticks allow +-1 for float
// accumulation. Weapon rows copy data/weapons.csv (mortar_81 exactly, so the repository's
// he.weapons.mortar_81 row applies); the rules are the repository's combat_rules.json. Rounds that must land
// at an exact point use WorldTestAccess::queueRound, which lands them through the same step-5b code as a
// launched round.

#include <doctest/doctest.h>

#include <array>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <functional>
#include <optional>
#include <sstream>
#include <string>
#include <string_view>
#include <tuple>
#include <utility>
#include <vector>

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
    "mortar_81,81mm mortar,he,5000,15,0.00,0.00,20,0,3,6\n"                  // 0: as data/weapons.csv
    "rifle_556,Test Rifle,small_arms,400,60,0.35,0.08,1,0,0,1\n"             // 1
    "cannon_120,120mm smoothbore,cannon,3000,8,0.80,0.55,10,26,12,9\n"       // 2: as data/weapons.csv
    "agl_40,G-40 grenade launcher,he,1800,60,0.30,0.10,10,0,2,2\n"           // 3: as data/weapons.csv
    "mortar_120_guided,GM-120 guided mortar,he,8000,4,0.80,0.70,25,0,6,9\n"; // 4: as data/weapons.csv

const char* kUnits = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                     "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
                     "mortar,a,Mortar,infantry,mortar,4,1000,6,5,0,0,0,0,mortar_81,1,x,foot\n" // 0
                     "man,a,Man,infantry,rifle,1,1000000,6,5,0,0,0,0,,1,x,foot\n"              // 1
                     "nine,a,Nine,infantry,rifle,9,1000,6,5,0,0,0,0,,1,x,foot\n"               // 2
                     "rifles,a,Rifles,infantry,rifle,4,1000,6,5,0,0,0,0,rifle_556,1,x,foot\n"  // 3
                     "mbt,a,Tank,mbt,mbt,1,1000,60,40,10,6,4,2,,1,x,tracked\n"                 // 4: top 2
                     "heavy,a,Heavy,mbt,mbt,1,1000,60,40,10,6,4,4,,1,x,tracked\n"              // 5: top 4
                     "frail,a,Frail,infantry,rifle,4,1,6,5,0,0,0,0,mortar_81,1,x,foot\n"       // 6
                     "tank,a,Tank,mbt,mbt,1,1000,60,40,10,6,4,2,cannon_120,1,x,tracked\n"      // 7
                     "gl,a,Grenadiers,infantry,rifle,4,1000,6,5,0,0,0,0,agl_40,1,x,foot\n"     // 8
                     "guided,a,Guided,infantry,mortar,4,1000,6,5,0,0,0,0,mortar_120_guided,1,x,foot\n" // 9
                     "tough,a,Tough,mbt,mbt,1,1000000,60,40,10,6,4,2,,1,x,tracked\n"; // 10: top 2

enum : std::uint32_t {
    Mortar,
    Man,
    Nine,
    Rifles,
    Mbt,
    Heavy,
    FrailMortar,
    Tank120,
    Grenadiers,
    Guided,
    Tough
};
constexpr std::uint32_t kMortar81 = 0;

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

const DataTables& tables() {
    static const DataLoadResult r = [] {
        DataLoadResult out;
        parseTestFormations(out);
        parseWeaponsCsv(kWeapons, "w", out);
        parseUnitsCsv(kUnits, "u", out);
        parseTestMobility(out);
        parseCombatRulesJson(repoCombatRules(), "combat_rules.json", out);
        // These tests pin the blast and cover numbers on a fresh patch of ground; a shelled field gets
        // craters (destruction.md 6), which are cover. Destruction has its own tests (test_destruction.cpp).
        if (out.tables.combat) out.tables.combat->destruction = {};
        // The numbers here are indirect-fire.md's set-up and ranging counted from the first halt. The mortar
        // lay of arcs.md 6 (a mission outside +-15 degrees of the laid bearing restarts set-up, #929) has its
        // own tests (test_arcs_teams.cpp T-ARC-10), so these tests pin the data without the arcs block.
        if (out.tables.combat) out.tables.combat->arcs = {};
        return out;
    }();
    REQUIRE(r.ok());
    return r.tables;
}

// The same tables with every vehicle_damage outcome row set to no_effect 100 ("outcomes off",
// vehicles.md 8.9), so a roof-hit count is not cut short by a knock-out.
const DataTables& outcomesOff() {
    static const DataTables t = [] {
        DataTables out = tables();
        for (auto& row : out.combat->vehicleDamage.outcomes) {
            row.fill(0);
            row[static_cast<std::size_t>(VehicleOutcome::NoEffect)] = 100;
        }
        return out;
    }();
    return t;
}

GameplayGrid openGrid(std::vector<CellXY> walls = {}) {
    auto g = GameplayGrid::create(512, 512); // 1,024 m (indirect-fire.md 10)
    REQUIRE(g);
    for (const CellXY c : walls)
        g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Wall);
    g->rebuildCosts(openRules());
    return *g;
}

// A World on its own grid (the World keeps a pointer to the grid, so they live together).
struct Field {
    GameplayGrid grid;
    World w;
    explicit Field(std::uint64_t seed = 1, std::vector<CellXY> walls = {}, const DataTables* data = nullptr)
        : grid(openGrid(std::move(walls))),
          w(WorldConfig{.seed = seed, .data = data ? data : &tables(), .grid = &grid}) {}

    // Spawns a squad now and steps once; returns its first soldier. Squads are numbered in spawn order.
    std::uint32_t spawn(PlayerId p, Vec2 at, std::uint32_t unitType) {
        const auto first = static_cast<std::uint32_t>(w.soldierCount());
        w.submit({.tick = w.tick(),
                  .player = p,
                  .type = CommandType::SpawnSquad,
                  .target = at,
                  .unitType = unitType});
        w.step();
        return first;
    }
    void order(PlayerId p, CommandType type, std::uint32_t squad, Vec2 target = {}) {
        w.submit({.tick = w.tick(), .player = p, .type = type, .squad = squad, .target = target});
    }
};

bool has(const World& w, CombatEventType t) {
    for (const auto& e : w.events())
        if (e.type == t) return true;
    return false;
}

bool near(long actual, long expected) {
    return std::labs(actual - expected) <= 1;
}

// indirect-fire.md 6.3: a mortar squad (squad 0, tube soldier 0) at (100, 500) halts at tick 0; with
// `observer`, a friendly man 50 m from P = (800, 500), out of the blast (|b| <= 25 m across the line of
// fire).
struct Mission {
    Field f;
    explicit Mission(bool observer, std::uint64_t seed = 1, Shell shell = Shell::HE) : f(seed) {
        f.w.submit({.tick = 0,
                    .player = 0,
                    .type = CommandType::SpawnSquad,
                    .target = {100, 500},
                    .unitType = Mortar});
        if (observer)
            f.w.submit({.tick = 0,
                        .player = 0,
                        .type = CommandType::SpawnSquad,
                        .target = {800, 550},
                        .unitType = Man});
        f.w.step();
        WorldTestAccess::place(f.w, 0, {100, 500});
        if (observer) WorldTestAccess::place(f.w, 4, {800, 550});
        f.w.submit({.tick = f.w.tick(),
                    .player = 0,
                    .type = CommandType::FireMission,
                    .squad = 0,
                    .target = {800, 500},
                    .shell = shell});
    }
};

struct Launch {
    Tick tick;
    Scalar spread; // missionSpread after the launch step: the spread that launch used (k changes in 5b only)
};

} // namespace

TEST_CASE("indirect: the he block loads with the designed numbers and is in the content hash") {
    const HeRules& he = tables().combat->he;
    CHECK(he.deflectionRatio == doctest::Approx(0.5));
    CHECK(he.reuseRadiusM == doctest::Approx(50));
    CHECK(he.shortCrewMinCrew == 2);
    CHECK(he.exposurePinned == doctest::Approx(0.35));
    CHECK(he.coverExposure[static_cast<std::size_t>(CoverClass::Heavy)] == doctest::Approx(0.4));
    // breach_charge left it with #448: its rules are the breach block now. frag_grenade (#850) is in it: its
    // numbers are destruction_v2.grenade, not an he.weapons row.
    CHECK(he.notYet == std::vector<std::string>{"frag_grenade"});
    const HeWeaponRule* m81 = nullptr;
    for (const auto& w : he.weapons)
        if (w.weapon == "mortar_81") m81 = &w;
    REQUIRE(m81);
    CHECK(m81->delivery == HeDelivery::Indirect);
    CHECK(m81->missionRounds == 10);
    CHECK(m81->adjustRounds == 2);
    CHECK(m81->outerM == doctest::Approx(18));
    CHECK(he.weapons.back().delivery == HeDelivery::DirectSoft); // cannon_125, file order

    std::string text = repoCombatRules();
    const auto at = text.find("\"reuse_radius_m\": 50");
    REQUIRE(at != std::string::npos);
    DataLoadResult a, b;
    parseCombatRulesJson(text, "combat_rules.json", a);
    text.replace(at, 20, "\"reuse_radius_m\": 51");
    parseCombatRulesJson(text, "combat_rules.json", b);
    REQUIRE(a.ok());
    REQUIRE(b.ok());
    CHECK(a.tables.contentHash() != b.tables.contentHash());

    std::string bad = repoCombatRules();
    const auto outer = bad.find("\"outer_m\": 18");
    REQUIRE(outer != std::string::npos);
    bad.replace(outer, 13, "\"outer_m\": 3 ");
    DataLoadResult c;
    parseTestFormations(c);
    parseCombatRulesJson(bad, "combat_rules.json", c);
    CHECK_FALSE(c.ok());
    CHECK_FALSE(c.tables.combat);
}

TEST_CASE("T-HE-1: blast falloff, posture and directional cover are exact") {
    Field f;
    const std::uint32_t s = f.spawn(0, {201, 201}, Man); // centre of cell (100, 100)
    WorldTestAccess::place(f.w, s, {201, 201});
    WorldTestAccess::setMoved(f.w, s, true);
    const auto p = [&](Vec2 at) { return WorldTestAccess::blastChance(f.w, s, kMortar81, at); };
    CHECK(p({201, 201}) == doctest::Approx(1).epsilon(1e-5));
    CHECK(p({204, 201}) == doctest::Approx(1).epsilon(1e-5));
    CHECK(p({207, 201}) == doctest::Approx(0.8).epsilon(1e-5));
    WorldTestAccess::setMoved(f.w, s, false);
    CHECK(p({207, 201}) == doctest::Approx(0.48).epsilon(1e-5));
    CHECK(p({219, 201}) == 0);
    CHECK(p({221, 201}) == 0);
    WorldTestAccess::setSuppression(f.w, s, 70, SuppressionState::Pinned, 0, std::nullopt);
    CHECK(p({207, 201}) == doctest::Approx(0.28).epsilon(1e-5));

    Field front(1, {{101, 100}});
    const std::uint32_t a = front.spawn(0, {201, 201}, Man);
    WorldTestAccess::place(front.w, a, {201, 201});
    WorldTestAccess::setMoved(front.w, a, false);
    CHECK(WorldTestAccess::blastChance(front.w, a, kMortar81, {207, 201}) ==
          doctest::Approx(0.192).epsilon(1e-5));

    Field behind(1, {{99, 100}});
    const std::uint32_t b = behind.spawn(0, {201, 201}, Man);
    WorldTestAccess::place(behind.w, b, {201, 201});
    WorldTestAccess::setMoved(behind.w, b, false);
    CHECK(WorldTestAccess::blastChance(behind.w, b, kMortar81, {207, 201}) ==
          doctest::Approx(0.48).epsilon(1e-5));
}

namespace {
// Soldier 0 halted in the open at (201, 201), soldier 1 at `second`, a far-off mortar (firer) as squad 2.
// `rounds` impacts at d = 6 in one step; returns, per impact, whether soldier 0 was hit.
std::vector<bool> blastSequence(Vec2 second, std::uint32_t rounds) {
    Field f(7);
    f.spawn(0, {201, 201}, Man);
    f.spawn(0, second, Man);
    const std::uint32_t firer = f.spawn(1, {900, 900}, Mortar);
    WorldTestAccess::place(f.w, 0, {201, 201});
    WorldTestAccess::place(f.w, 1, second);
    WorldTestAccess::setMoved(f.w, 0, false);
    WorldTestAccess::setMoved(f.w, 1, false);
    for (std::uint32_t k = 0; k < rounds; ++k)
        WorldTestAccess::queueRound(f.w, firer, kMortar81, {207, 201});
    f.w.step();
    std::vector<bool> hits;
    bool hit = false;
    for (const auto& e : f.w.events()) {
        if (e.type == CombatEventType::Hit && e.target == 0) hit = true;
        if (e.type == CombatEventType::Impact) {
            hits.push_back(hit);
            hit = false;
        }
    }
    REQUIRE(hits.size() == rounds);
    return hits;
}
} // namespace

TEST_CASE("T-HE-2: blast hit rate, and exactly one draw per soldier inside outer_m") {
    const auto hits = blastSequence({800, 800}, 20000);
    long n = 0;
    for (bool h : hits)
        n += h ? 1 : 0;
    CHECK(double(n) / 20000.0 == doctest::Approx(0.48).epsilon(0.01 / 0.48));
    // A second soldier at d = 30 (outside 18) draws nothing: the first soldier's sequence is unchanged.
    CHECK(blastSequence({231, 201}, 2000) == blastSequence({800, 800}, 2000));
    // Inside outer_m it does draw (the check above can fail).
    CHECK(blastSequence({211, 201}, 2000) != blastSequence({800, 800}, 2000));
}

TEST_CASE("T-HE-3: launch scatter is triangular, half as wide across, and draws four values") {
    Field f;
    const Vec2 from{100, 500}, p{600, 500}; // tube due west of P
    double sumA = 0, sumAbsA = 0, sumAbsB = 0;
    bool inside = true;
    for (int k = 0; k < 20000; ++k) {
        const Vec2 i = WorldTestAccess::scatter(f.w, from, p, 50);
        const double a = i.x - p.x, b = i.y - p.y;
        inside = inside && std::abs(a) <= 50 && std::abs(b) <= 25;
        sumA += a;
        sumAbsA += std::abs(a);
        sumAbsB += std::abs(b);
    }
    CHECK(inside);
    CHECK(std::abs(sumA / 20000) <= 1.0);
    CHECK(std::abs(sumAbsA / 20000 - 16.667) <= 0.5);
    CHECK(std::abs(sumAbsB / 20000 - 8.333) <= 0.3);
    Rng expect = WorldTestAccess::rng(f.w);
    for (int k = 0; k < 4; ++k)
        expect.unit();
    WorldTestAccess::scatter(f.w, from, p, 50);
    const Rng got = WorldTestAccess::rng(f.w);
    for (int k = 0; k < 4; ++k)
        CHECK(got.state()[k] == expect.state()[k]);
}

namespace {
// Steps until the mission's last round has landed (or `until`); returns the launches and the impact ticks.
void runMission(World& w, std::vector<Launch>& launches, std::vector<Tick>& impacts, Tick& complete,
                Tick until) {
    while (w.tick() < until) {
        const Tick t = w.tick();
        w.step();
        for (const auto& e : w.events()) {
            if (e.type == CombatEventType::RoundLaunched && e.squad == 0)
                launches.push_back({t, w.missionSpread(0)});
            if (e.type == CombatEventType::Impact && e.squad == 0) impacts.push_back(t);
            if (e.type == CombatEventType::FireMissionComplete && e.squad == 0) complete = t;
        }
    }
}
} // namespace

TEST_CASE("T-HE-4: an observed 81 mm mission ranges in as in 6.3") {
    Mission m(true);
    std::vector<Launch> launches;
    std::vector<Tick> impacts;
    Tick complete = kNeverTick;
    runMission(m.f.w, launches, impacts, complete, 1220);
    const long want[] = {160, 322, 484, 564, 644, 724, 804, 884, 964, 1044};
    const Scalar spread[] = {50, 31, 12, 12, 12, 12, 12, 12, 12};
    REQUIRE(launches.size() == 10);
    REQUIRE(impacts.size() == 10);
    // Exact, not +-1: the tube stands exactly 700 m from P, so no float is near a rounding edge, and an exact
    // 322 / 484 is what shows impacts (5b) resolving before launches (5c) in the same tick.
    for (std::size_t k = 0; k < 10; ++k) {
        CHECK(long(launches[k].tick) == want[k]);
        CHECK(long(impacts[k]) == long(launches[k].tick) + 162);
        if (k < 9) CHECK(launches[k].spread == doctest::Approx(spread[k]));
    }
    CHECK(near(long(complete), 1044));
    CHECK_FALSE(m.f.w.squads()[0].missionActive);
    CHECK(m.f.w.squads()[0].rangedCount >= 2);
    CHECK(m.f.w.roundsInFlight().empty());
}

TEST_CASE("T-HE-4: unobserved, the mission never waits and never improves") {
    Mission m(false);
    std::vector<Launch> launches;
    std::vector<Tick> impacts;
    Tick complete = kNeverTick;
    runMission(m.f.w, launches, impacts, complete, 1100);
    REQUIRE(launches.size() == 10);
    for (std::size_t k = 0; k < 10; ++k)
        CHECK(near(long(launches[k].tick), 160 + 80 * long(k)));
    for (std::size_t k = 0; k < 9; ++k)
        CHECK(launches[k].spread == doctest::Approx(50));
    CHECK(near(long(complete), 880));
    CHECK(m.f.w.squads()[0].rangedCount == 0);
}

namespace {

// T-HE-13 (indirect-fire.md 1.1, #1212): T-HE-4's tables without building damage (no cell turns `ruin`) and
// without building fire (a burning house's cloud is smoke, which blinds by its own rule). These tables do not
// load data/props.json, so the shed's sight row is set as props.md 2.1 gives it: opaque, no peek.
const DataTables& houseTables() {
    static const DataTables t = [] {
        DataTables out = tables();
        out.combat->buildingDamage = {};
        out.combat->buildingFire = {};
        out.combat->features[static_cast<std::size_t>(Feature::Shed)].opacity = 1;
        out.combat->features[static_cast<std::size_t>(Feature::Shed)].peek = false;
        return out;
    }();
    return t;
}

enum class Eye { None, At750, InSlot };

// T-HE-4's mission (the 81 mm squad at (100, 500), squad 0, tube soldier 0) on a 1,024 m grid with map
// buildings (house, 7 m: 2 floors). The observer, soldier 4 (unit Man), stands at (750, 500), cell (375,
// 250), or is seated by test access in H1's slot on cell (398, 250), ground floor.
struct HouseMission {
    std::vector<MapBuilding> houses;
    std::vector<MapProp> props; // map prop entries, their cells Feature::Shed on the grid
    GameplayGrid grid;
    World w;
    static GameplayGrid gridOf(const std::vector<MapBuilding>& houses,
                               const std::vector<MapProp>& props = {}) {
        auto g = GameplayGrid::create(512, 512);
        REQUIRE(g);
        for (const MapBuilding& b : houses)
            for (const CellXY c : polygonCells(b.polygon, 512))
                g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
        for (const MapProp& mp : props)
            for (const CellXY c : mp.cells)
                g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Shed);
        g->rebuildCosts(openRules());
        return *g;
    }
    HouseMission(std::vector<std::vector<MapPoint>> polygons, Vec2 p, Eye eye,
                 std::vector<MapProp> sheds = {})
        : houses([&] {
              std::vector<MapBuilding> out;
              for (std::size_t k = 0; k < polygons.size(); ++k)
                  out.push_back(
                      {.id = "h" + std::to_string(k), .kind = "house", .heightM = 7, .polygon = polygons[k]});
              return out;
          }()),
          props(std::move(sheds)), grid(gridOf(houses, props)),
          w(WorldConfig{
              .seed = 1, .data = &houseTables(), .grid = &grid, .buildings = &houses, .props = &props}) {
        REQUIRE(w.buildingCount() == polygons.size());
        w.submit({.tick = 0,
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = {100, 500},
                  .unitType = Mortar});
        if (eye != Eye::None)
            w.submit({.tick = 0,
                      .player = 0,
                      .type = CommandType::SpawnSquad,
                      .target = {750, 500},
                      .unitType = Man});
        w.step();
        WorldTestAccess::place(w, 0, {100, 500});
        if (eye == Eye::At750) WorldTestAccess::place(w, 4, {750, 500});
        if (eye == Eye::InSlot) WorldTestAccess::takeSlot(w, 4, 0, {398, 250}, 0);
        w.submit({.tick = w.tick(), .player = 0, .type = CommandType::FireMission, .squad = 0, .target = p});
    }
};

const std::vector<MapPoint> kH1 = {{796, 496}, {806, 496}, {806, 506}, {796, 506}};
const std::vector<MapPoint> kH2 = {{796, 496}, {800, 496}, {800, 506}, {796, 506}};
const std::vector<MapPoint> kH3 = {{800, 496}, {806, 496}, {806, 506}, {800, 506}};

// T-HE-4's observed timeline: launch ticks and the spread before each launch.
void checkObservedTimeline(World& w) {
    std::vector<Launch> launches;
    std::vector<Tick> impacts;
    Tick complete = kNeverTick;
    runMission(w, launches, impacts, complete, 1220);
    const long want[] = {160, 322, 484, 564, 644, 724, 804, 884, 964, 1044};
    const Scalar spread[] = {50, 31, 12, 12, 12, 12, 12, 12, 12};
    REQUIRE(launches.size() == 10);
    for (std::size_t k = 0; k < 10; ++k) {
        CHECK(long(launches[k].tick) == want[k]);
        if (k < 9) CHECK(launches[k].spread == doctest::Approx(spread[k]));
    }
    CHECK(w.squads()[0].rangedCount >= 2);
}

// T-HE-4's no-observer timeline.
void checkBlindTimeline(World& w) {
    std::vector<Launch> launches;
    std::vector<Tick> impacts;
    Tick complete = kNeverTick;
    runMission(w, launches, impacts, complete, 1100);
    REQUIRE(launches.size() == 10);
    for (std::size_t k = 0; k < 10; ++k)
        CHECK(near(long(launches[k].tick), 160 + 80 * long(k)));
    for (std::size_t k = 0; k < 9; ++k)
        CHECK(launches[k].spread == doctest::Approx(50));
    CHECK(near(long(complete), 880));
    CHECK(w.squads()[0].rangedCount == 0);
}

} // namespace

TEST_CASE("T-HE-13: a mission aimed into a watched house ranges in; its neighbour's cells still block") {
    REQUIRE(polygonCells(kH1, 512).size() == 25); // cells x 398-402, y 248-252
    const CellXY eye{375, 250}, pc{400, 250};
    REQUIRE(cellOf({750, 500}) == eye);
    REQUIRE(cellOf({800, 500}) == pc);

    // (a) H1 around P: the ray crosses H1's (398, 250) and (399, 250), which are F(P)'s: observed timeline,
    // k counts impacts inside H1. Line of sight is unchanged: the two cells still add 2.
    {
        HouseMission m({kH1}, {800, 500}, Eye::At750);
        CHECK(m.w.buildingAt(pc) == 0u);
        CHECK(WorldTestAccess::sight(m.w, eye, pc) == doctest::Approx(2));
        checkObservedTimeline(m.w);
        CHECK(m.w.soldierPosition(4) == Vec2{750, 500});
    }
    // Isolation: the same grid's Building cells with no map entry own nothing: the no-observer timeline.
    {
        const std::vector<MapBuilding> none;
        GameplayGrid g = HouseMission::gridOf({{.id = "h", .kind = "house", .heightM = 7, .polygon = kH1}});
        World w({.seed = 1, .data = &houseTables(), .grid = &g, .buildings = &none});
        w.submit({.tick = 0,
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = {100, 500},
                  .unitType = Mortar});
        w.submit(
            {.tick = 0, .player = 0, .type = CommandType::SpawnSquad, .target = {750, 500}, .unitType = Man});
        w.step();
        WorldTestAccess::place(w, 0, {100, 500});
        WorldTestAccess::place(w, 4, {750, 500});
        w.submit({.tick = w.tick(),
                  .player = 0,
                  .type = CommandType::FireMission,
                  .squad = 0,
                  .target = {800, 500}});
        CHECK_FALSE(w.buildingAt(pc));
        checkBlindTimeline(w);
    }

    // (b) Two adjoining houses, H2 (cells x 398-399) and H3 (x 400-402); P in H3. H2's two cells add 1.0
    // each: the no-observer timeline.
    {
        HouseMission m({kH2, kH3}, {800, 500}, Eye::At750);
        CHECK(m.w.buildingAt(pc) == 1u);
        CHECK(m.w.buildingAt({399, 250}) == 0u);
        checkBlindTimeline(m.w);
    }
    // Isolation: P at (798, 500), cell (399, 250) in H2: the intermediate H2 cell (398, 250) is exempt.
    {
        HouseMission m({kH2, kH3}, {798, 500}, Eye::At750);
        CHECK(m.w.buildingAt(cellOf({798, 500})) == 0u);
        checkObservedTimeline(m.w);
    }

    // Building 0 and prop 0 are different owners: a shed entry (prop 0, no destruction rules here) on the
    // ray at cells (390-391, 250) adds 1.0 each when P is in building 0: the no-observer timeline.
    {
        HouseMission m({kH1}, {800, 500}, Eye::At750,
                       {{.id = "s", .type = Feature::Shed, .cells = {{390, 250}, {391, 250}}}});
        CHECK(WorldTestAccess::sight(m.w, eye, pc) == doctest::Approx(4));
        checkBlindTimeline(m.w);
    }

    // (c) The only observer seated in H1's slot on (398, 250): the ray to P crosses H1's (399, 250).
    {
        HouseMission m({kH1}, {800, 500}, Eye::InSlot);
        CHECK(m.w.buildingAt(cellOf(m.w.soldierPosition(4))) == 0u);
        CHECK(WorldTestAccess::sight(m.w, {398, 250}, pc) == doctest::Approx(1));
        checkObservedTimeline(m.w);
        CHECK(m.w.buildingAt(cellOf(m.w.soldierPosition(4))) == 0u); // still inside at the end
    }
}

TEST_CASE("T-HE-5: FireMission validity, and an accepted mission halts the squad") {
    Field f;
    f.spawn(0, {100, 500}, Mortar); // squad 0, soldiers 0-3
    f.spawn(0, {100, 300}, Rifles); // squad 1
    WorldTestAccess::place(f.w, 0, {100, 500});
    const auto dropped = [&](std::uint32_t squad, Vec2 p) {
        f.order(0, CommandType::FireMission, squad, p);
        f.w.step();
        for (const auto& e : f.w.events())
            if (e.type == CombatEventType::OrderDropped && e.squad == squad &&
                e.order == CommandType::FireMission)
                return true;
        return false;
    };
    CHECK(dropped(0, {179, 500})); // 79 m
    CHECK_FALSE(f.w.squads()[0].missionActive);
    CHECK_FALSE(dropped(0, {180, 500})); // 80 m: inclusive
    CHECK(f.w.squads()[0].missionActive);
    CHECK(f.w.squads()[0].roundsLeft == 10);
    CHECK(dropped(0, {-10, 500}));        // off the map
    CHECK(f.w.squads()[0].missionActive); // a refused order leaves the running mission alone
    CHECK(dropped(1, {500, 300}));        // a rifle squad
    WorldTestAccess::setBroken(f.w, 0, true);
    CHECK(dropped(0, {500, 500})); // broken
    WorldTestAccess::setBroken(f.w, 0, false);

    // A moving squad halts the same tick; that halt restarts set-up.
    f.order(0, CommandType::Move, 0, {300, 500});
    f.w.stepN(20);
    REQUIRE(f.w.squads()[0].moving);
    CHECK_FALSE(f.w.squads()[0].missionActive); // the Move ended it
    const Tick t = f.w.tick();
    f.order(0, CommandType::FireMission, 0, {800, 500});
    f.w.step();
    CHECK_FALSE(f.w.squads()[0].moving);
    CHECK(f.w.squads()[0].missionActive);
    CHECK(f.w.squads()[0].setUpTick == t);
}

TEST_CASE("T-HE-6: shift fire keeps the ranging; a Move resets it; Stop ends the mission") {
    SUBCASE("30 m shift: spread 12, no adjust wait") {
        Mission m(true);
        std::vector<Launch> launches;
        std::vector<Tick> impacts;
        Tick complete = kNeverTick;
        runMission(m.f.w, launches, impacts, complete, 1220);
        REQUIRE(m.f.w.squads()[0].rangedCount >= 2);
        const Tick setUp = m.f.w.squads()[0].setUpTick;
        m.f.order(0, CommandType::FireMission, 0, {830, 500});
        launches.clear();
        runMission(m.f.w, launches, impacts, complete, 1400);
        CHECK(m.f.w.squads()[0].setUpTick == setUp); // already halted: no new set-up (lead ruling #186)
        REQUIRE(launches.size() >= 2);
        CHECK(launches[0].tick == 1220);
        CHECK(launches[0].spread == doctest::Approx(12));
        CHECK(near(long(launches[1].tick), 1300)); // cooldown only
    }
    SUBCASE("60 m shift: spread 50 and it waits") {
        Mission m(true);
        std::vector<Launch> launches;
        std::vector<Tick> impacts;
        Tick complete = kNeverTick;
        runMission(m.f.w, launches, impacts, complete, 1220);
        m.f.order(0, CommandType::FireMission, 0, {860, 500});
        launches.clear();
        runMission(m.f.w, launches, impacts, complete, 1600);
        REQUIRE(launches.size() >= 2);
        CHECK(launches[0].tick == 1220);
        CHECK(launches[0].spread == doctest::Approx(50));
        CHECK(launches[1].tick >= launches[0].tick + 162); // adjust wait: round 1 must land first
    }
    SUBCASE("after a Move, a mission at the old P starts at 50") {
        Mission m(true);
        std::vector<Launch> launches;
        std::vector<Tick> impacts;
        Tick complete = kNeverTick;
        runMission(m.f.w, launches, impacts, complete, 1220);
        m.f.order(0, CommandType::Move, 0, {110, 500});
        m.f.w.stepN(800); // the followers' re-slot walk eases off near the slots: allow plenty
        REQUIRE_FALSE(m.f.w.squads()[0].moving);
        CHECK_FALSE(m.f.w.squads()[0].hasRanging);
        m.f.order(0, CommandType::FireMission, 0, {800, 500});
        m.f.w.step();
        CHECK(m.f.w.missionSpread(0) == doctest::Approx(50));
    }
    SUBCASE("Stop: no more launches, rounds in flight still land") {
        Mission m(true);
        std::vector<Launch> launches;
        std::vector<Tick> impacts;
        Tick complete = kNeverTick;
        runMission(m.f.w, launches, impacts, complete, 170);
        REQUIRE(launches.size() == 1);
        m.f.order(0, CommandType::Stop, 0);
        runMission(m.f.w, launches, impacts, complete, 900);
        CHECK(launches.size() == 1);
        CHECK(impacts.size() == 1);
        CHECK(m.f.w.squads()[0].hasRanging); // Stop keeps the ranging
        CHECK(complete == kNeverTick);
    }
}

TEST_CASE(
    "indirect: breaking ends the mission and resets ranging; Face keeps it but holds fire while moving") {
    SUBCASE("break") {
        Mission m(false);
        m.f.w.step();
        REQUIRE(m.f.w.squads()[0].missionActive);
        for (std::uint32_t i = 0; i < 4; ++i)
            WorldTestAccess::setSuppression(m.f.w, i, 95, SuppressionState::Pinned, m.f.w.tick(),
                                            Vec2{800, 500});
        m.f.w.step();
        REQUIRE(m.f.w.squads()[0].broken);
        CHECK_FALSE(m.f.w.squads()[0].missionActive);
        CHECK_FALSE(m.f.w.squads()[0].hasRanging);
    }
    SUBCASE("face") {
        Mission m(false);
        m.f.w.stepN(150);
        m.f.order(0, CommandType::Face, 0, {500, 100}); // south-east: the men re-slot
        std::vector<Launch> launches;
        std::vector<Tick> impacts;
        Tick complete = kNeverTick;
        bool launchedWhileMoving = false;
        while (m.f.w.tick() < 1000) { // the on-foot re-slot takes ~300 ticks at 2.2 m/s (ends on tick ~453)
            const bool moving = m.f.w.squads()[0].moving;
            const std::size_t before = launches.size();
            runMission(m.f.w, launches, impacts, complete, m.f.w.tick() + 1);
            launchedWhileMoving = launchedWhileMoving || (moving && launches.size() > before);
        }
        CHECK(m.f.w.squads()[0].missionActive);
        CHECK_FALSE(launchedWhileMoving);
        REQUIRE_FALSE(launches.empty());
        CHECK(launches[0].tick >=
              m.f.w.squads()[0].setUpTick + 160); // the re-slot's arrival restarted set-up
    }
}

TEST_CASE("T-HE-7: blast suppression falls off with distance and sets lastThreat to I") {
    Field f;
    const std::uint32_t first = f.spawn(0, {100, 500}, Nine); // soldiers 0-8
    const std::uint32_t firer = f.spawn(1, {900, 900}, Mortar);
    for (std::uint32_t k = 0; k < 9; ++k) {
        WorldTestAccess::place(f.w, first + k, {Scalar(100 + 5 * k), 500});
        WorldTestAccess::setMoved(f.w, first + k, false);
    }
    const Vec2 i{120, 501};
    WorldTestAccess::queueRound(f.w, firer, kMortar81, i);
    f.w.step();
    REQUIRE(has(f.w, CombatEventType::Impact));
    const double want[] = {8.56, 11.41, 14.26, 17.09, 19.43, 17.09, 14.26, 11.41, 8.56};
    for (std::uint32_t k = 0; k < 9; ++k) {
        CHECK(f.w.soldierSuppression(first + k) == doctest::Approx(want[k]).epsilon(0.01 / want[k]));
        REQUIRE(f.w.soldierLastThreat(first + k));
        CHECK(*f.w.soldierLastThreat(first + k) == i);
    }
}

TEST_CASE("T-HE-8: a roof hit within vehicle_hit_m takes the penetration roll; within inner_m it shakes") {
    // 5.4 with vehicle damage (#149): facing top, pen = he_pen (3) against armour_top, u3 on every hit.
    Field f(1, {}, &outcomesOff());
    const std::uint32_t tank = f.spawn(0, {300, 300}, Tough);  // top 2: m = 1, P = 0.5
    const std::uint32_t heavy = f.spawn(0, {300, 600}, Heavy); // top 4: m = -1, P = 0
    const std::uint32_t firer = f.spawn(1, {900, 900}, Mortar);
    WorldTestAccess::place(f.w, tank, {300, 300});
    WorldTestAccess::place(f.w, heavy, {300, 600});
    struct Tally {
        int hits = 0, pens = 0, bounces = 0, shaken = 0;
    };
    const auto fire = [&](std::uint32_t target, Vec2 at, int rounds) {
        Tally t;
        for (int k = 0; k < rounds; ++k)
            WorldTestAccess::queueRound(f.w, firer, kMortar81, at);
        f.w.step();
        for (const auto& e : f.w.events()) {
            if (e.target != target) continue;
            t.hits += e.type == CombatEventType::Hit ? 1 : 0;
            t.pens += e.type == CombatEventType::Penetration ? 1 : 0;
            t.bounces += e.type == CombatEventType::Bounce ? 1 : 0;
            t.shaken +=
                e.type == CombatEventType::VehicleDamaged && e.outcome == VehicleOutcome::Shaken ? 1 : 0;
        }
        return t;
    };
    int hits = 0, pens = 0, bounces = 0;
    for (int k = 0; k < 200; ++k) { // 20,000 impacts on the roof
        const Tally t = fire(tank, {300, 300}, 100);
        hits += t.hits;
        pens += t.pens;
        bounces += t.bounces;
    }
    CHECK(hits == 20000);
    CHECK(pens + bounces == hits);
    CHECK(double(pens) / hits == doctest::Approx(0.5).epsilon(0.01 / 0.5));
    CHECK(f.w.soldierHp(tank) == doctest::Approx(1000000 - 6 * pens));
    // 2.5 m: inside inner_m (3), outside vehicle_hit_m (2): no Hit, shaken every impact (refreshed).
    for (int k = 0; k < 10; ++k) {
        const Tally t = fire(tank, {302.5f, 300}, 1);
        CHECK(t.hits == 0);
        CHECK(t.shaken == 1);
        CHECK(f.w.soldierShakenUntil(tank) == f.w.tick() - 1 + 200);
    }
    const Tally far = fire(tank, {304, 300}, 10); // 4 m: nothing
    CHECK(far.hits == 0);
    CHECK(far.shaken == 0);
    const Tally h = fire(heavy, {300, 600}, 10); // top 4 > he_pen 3: every roof hit bounces, and shakes
    CHECK(h.hits == 10);
    CHECK(h.bounces == 10);
    CHECK(h.pens == 0);
    CHECK(h.shaken == 1); // one mark a tick
    CHECK(f.w.soldierHp(heavy) == doctest::Approx(1000));
    CHECK(f.w.soldierSuppression(tank) == 0); // vehicles are not suppressed
}

// #1107: a roof hit's Bounce / Penetration and the shake it gives carry ArmourTop (side 0); a shake from a
// near miss (inner_m, no Hit) carries no contact, and a near miss in the same tick as a roof hit, in either
// order, does not replace the hit's contact.
TEST_CASE("#1107: HE roof hits carry ArmourTop; a near-miss shake carries no contact") {
    Field f(1, {}, &outcomesOff());
    const std::uint32_t heavy = f.spawn(0, {300, 600}, Heavy); // top 4 > he_pen 3: every roof hit bounces
    const std::uint32_t firer = f.spawn(1, {900, 900}, Mortar);
    WorldTestAccess::place(f.w, heavy, {300, 600});
    const Vec2 roof{300, 600}, near{302.5f, 600}; // 0 m and 2.5 m (vehicle_hit_m 2 < 2.5 <= inner_m 3)
    const auto land = [&](std::initializer_list<Vec2> at) {
        for (const Vec2 i : at)
            WorldTestAccess::queueRound(f.w, firer, kMortar81, i);
        f.w.step();
        int bounces = 0, shaken = 0;
        HullContact shake{};
        for (const auto& e : f.w.events()) {
            if (e.target != heavy) continue;
            if (e.type == CombatEventType::Bounce || e.type == CombatEventType::Penetration) {
                ++bounces;
                CHECK(e.contact.hit);
                CHECK(e.contact.facing == ArmourTop);
                CHECK(e.contact.side == 0);
            }
            if (e.type == CombatEventType::VehicleDamaged && e.outcome == VehicleOutcome::Shaken) {
                ++shaken;
                shake = e.contact;
            }
        }
        CHECK(shaken == 1);
        return std::pair{bounces, shake};
    };
    {
        const auto [bounces, shake] = land({near});
        CHECK(bounces == 0);
        CHECK_FALSE(shake.hit);
    }
    for (const bool nearFirst : {true, false}) {
        CAPTURE(nearFirst);
        const auto [bounces, shake] = nearFirst ? land({near, roof}) : land({roof, near});
        CHECK(bounces == 1);
        CHECK(shake.hit);
        CHECK(shake.facing == ArmourTop);
        CHECK(shake.side == 0);
    }
}

TEST_CASE("T-HE-10: friendly fire hurts, and firing reveals the tube") {
    SUBCASE("a round among the firer's own squad hurts it") {
        Field f;
        const std::uint32_t tube = f.spawn(0, {300, 300}, FrailMortar); // hp 1
        for (int k = 0; k < 5; ++k)
            WorldTestAccess::queueRound(f.w, tube, kMortar81, f.w.soldierPosition(tube + 1));
        f.w.step();
        int own = 0, kills = 0;
        for (const auto& e : f.w.events()) {
            own += e.type == CombatEventType::Hit && e.target >= tube && e.target < tube + 4 ? 1 : 0;
            kills += e.type == CombatEventType::Kill && e.shooter == tube ? 1 : 0;
        }
        CHECK(own > 0);
        CHECK(kills > 0);
    }
    SUBCASE("an enemy 500 m away spots the tube only after its first launch") {
        Field f;
        f.w.submit({.tick = 0,
                    .player = 0,
                    .type = CommandType::SpawnSquad,
                    .target = {100, 500},
                    .unitType = Mortar});
        f.w.submit(
            {.tick = 0, .player = 1, .type = CommandType::SpawnSquad, .target = {600, 500}, .unitType = Man});
        f.w.step();
        WorldTestAccess::place(f.w, 0, {100, 500});
        WorldTestAccess::place(f.w, 4, {600, 500});
        f.order(0, CommandType::FireMission, 0, {100, 800});
        Tick launched = kNeverTick, spotted = kNeverTick;
        while (f.w.tick() < 300 && spotted == kNeverTick) {
            const Tick t = f.w.tick();
            f.w.step();
            if (has(f.w, CombatEventType::RoundLaunched) && launched == kNeverTick) launched = t;
            if (f.w.spottedBy(1, 0)) spotted = t;
        }
        REQUIRE(launched != kNeverTick);
        REQUIRE(spotted != kNeverTick);
        CHECK(spotted > launched);
        const Tick every = tables().combat->spotEveryTicks;
        CHECK(spotted == (launched / every + 1) * every); // the first spotting tick after the launch
    }
}

namespace {
std::uint64_t duel(std::uint64_t seed, int* impacts = nullptr) {
    const Tick ticks = 1500;
    Field f(seed);
    // Side 0: mortar (squad 0) and rifles (1); side 1: mortar (2) and rifles (3). Rifle squads are 894 m
    // apart, out of rifle range, so only the mortars fight.
    for (const auto& [p, at, type] :
         {std::tuple{PlayerId(0), Vec2{100, 100}, Mortar}, std::tuple{PlayerId(0), Vec2{100, 700}, Rifles},
          std::tuple{PlayerId(1), Vec2{900, 900}, Mortar}, std::tuple{PlayerId(1), Vec2{900, 300}, Rifles}})
        f.w.submit({.tick = 0, .player = p, .type = CommandType::SpawnSquad, .target = at, .unitType = type});
    f.w.submit({.tick = 1, .player = 0, .type = CommandType::FireMission, .squad = 0, .target = {900, 300}});
    f.w.submit({.tick = 1, .player = 1, .type = CommandType::FireMission, .squad = 2, .target = {100, 700}});
    int n = 0;
    while (f.w.tick() < ticks) {
        f.w.step();
        for (const auto& e : f.w.events())
            n += e.type == CombatEventType::Impact ? 1 : 0;
    }
    if (impacts) *impacts = n;
    const World replay =
        World::fromReplay(f.w.replay(), ticks, WorldConfig{.data = &tables(), .grid = &f.grid});
    CHECK(replay.stateHash() == f.w.stateHash());
    return f.w.stateHash();
}
} // namespace

TEST_CASE("T-HE-11: a mortar duel is deterministic and replays") {
    int impacts = 0;
    const std::uint64_t a = duel(42, &impacts);
    CHECK(impacts == 20);
    CHECK(duel(42) == a);
    CHECK(duel(43) != a); // the scatter and the blast rolls follow the seed
}

// ---- Direct HE (#187, indirect-fire.md 4) ----

namespace {
constexpr std::uint32_t kCannon120 = 2;
constexpr std::uint32_t kAgl40 = 3;

// Impact point I relative to the target T, split into a (along the line of fire S -> T) and b (across it).
std::pair<Scalar, Scalar> alongAcross(Vec2 s, Vec2 t, Vec2 i) {
    const Vec2 d = t - s;
    const Vec2 u = d * (Scalar(1) / length(d));
    const Vec2 v{-u.y, u.x};
    const Vec2 r = i - t;
    return {r.x * u.x + r.y * u.y, r.x * v.x + r.y * v.y};
}
} // namespace

TEST_CASE("T-HE-9: an MBT fires HE at infantry: scatter, Shot + Impact, blast suppression only") {
    Field f;
    const std::uint32_t tank = f.spawn(0, {101, 501}, Tank120);
    const std::uint32_t man = f.spawn(1, {701, 501}, Man); // 600 m east, unarmed
    const std::uint32_t eye = f.spawn(0, {701, 601}, Man); // spots the man for side 0 (the tank's R is 360 m)
    const Vec2 s{101, 501}, t{701, 501};
    WorldTestAccess::place(f.w, tank, s);
    WorldTestAccess::place(f.w, man, t);
    WorldTestAccess::place(f.w, eye, {701, 601});
    int shots = 0, impacts = 0, coverHits = 0;
    while (f.w.tick() < 3000) {
        WorldTestAccess::setSuppression(f.w, man, 0, SuppressionState::None, 0, std::nullopt);
        f.w.step();
        for (const auto& e : f.w.events()) {
            shots += e.type == CombatEventType::Shot && e.shooter == tank ? 1 : 0;
            coverHits += e.type == CombatEventType::CoverHit ? 1 : 0;
            if (e.type != CombatEventType::Impact) continue;
            ++impacts;
            CHECK_FALSE(e.indirect);
            CHECK(e.shooter == tank);
            CHECK(e.weapon == kCannon120);
            // 6.4: s = 1 + 5 x 600 / 3000 = 2 m along, 2 x deflection_ratio 0.5 = 1 m across.
            CHECK(std::abs(e.at.x - t.x) <= 2.0f);
            CHECK(std::abs(e.at.y - t.y) <= 1.0f);
            // 5.3 only: 10 x (1 - d / 30) x supp_mult(none) 1, no "fired at" points (combat.md 4.1 rule 1),
            // lastThreat = the shooter.
            const Scalar d = length(e.at - t);
            CHECK(f.w.soldierSuppression(man) == doctest::Approx(10 * (1 - d / 30)).epsilon(1e-4));
            REQUIRE(f.w.soldierLastThreat(man));
            CHECK(*f.w.soldierLastThreat(man) == s);
        }
    }
    // 8 rounds a minute = one per 150 ticks: 20 in 3,000 ticks, 19 if the first shot slips past tick 150.
    CHECK(shots >= 19);
    CHECK(shots <= 20);
    CHECK(impacts == shots);
    CHECK(coverHits == 0);
}

TEST_CASE("T-HE-9: an MBT against an MBT keeps the built armour-piercing shot") {
    // Outcomes off (#149): the AP shot now rolls vehicles.md 8.4's outcomes, and a knock-out would end it.
    Field f(1, {}, &outcomesOff());
    const std::uint32_t tank = f.spawn(0, {101, 501}, Tank120);
    const std::uint32_t enemy = f.spawn(1, {701, 501}, Mbt); // side 6 < ke_pen 26: P = 1
    WorldTestAccess::place(f.w, tank, {101, 501});
    WorldTestAccess::place(f.w, enemy, {701, 501});
    int shots = 0, hits = 0, pens = 0, bounces = 0, impacts = 0;
    while (f.w.tick() < 1500) {
        f.w.step();
        for (const auto& e : f.w.events()) {
            shots += e.type == CombatEventType::Shot && e.shooter == tank ? 1 : 0;
            hits += e.type == CombatEventType::Hit && e.target == enemy ? 1 : 0;
            pens += e.type == CombatEventType::Penetration && e.target == enemy ? 1 : 0;
            bounces += e.type == CombatEventType::Bounce && e.target == enemy ? 1 : 0;
            impacts += e.type == CombatEventType::Impact ? 1 : 0;
        }
    }
    CHECK(shots > 0);
    CHECK(hits > 0);
    CHECK(impacts == 0);
    CHECK(pens == hits);
    CHECK(bounces == 0);
    CHECK(f.w.soldierHp(enemy) == doctest::Approx(1000 - 9 * pens));
}

TEST_CASE("Direct HE: agl_40 (delivery direct) fires, and the spread grows by 1 / acc_mult") {
    // Grenadiers (side 0, soldiers 0-3) 200 m west of an unarmed man: calm s = 2 + 13 x 200 / 1800.
    const auto run = [](bool pinned, Scalar& maxAlong) {
        Field f;
        const std::uint32_t gl = f.spawn(0, {101, 501}, Grenadiers);
        const std::uint32_t man = f.spawn(1, {301, 501}, Man);
        Vec2 at[4];
        for (std::uint32_t k = 0; k < 4; ++k) {
            at[k] = {101, Scalar(495 + 4 * k)};
            WorldTestAccess::place(f.w, gl + k, at[k]);
        }
        const Vec2 t{301, 501};
        WorldTestAccess::place(f.w, man, t);
        const Scalar calm = 2 + 13 * Scalar(200) / 1800; // d differs by < 0.1 m between the four men
        const Scalar s = pinned ? calm / Scalar(0.3) : calm;
        int impacts = 0;
        maxAlong = 0;
        while (f.w.tick() < 2000) {
            // Held in place (a squad taking cover would walk off), so S and T are known at every shot.
            for (std::uint32_t k = 0; k < 4; ++k) {
                WorldTestAccess::place(f.w, gl + k, at[k]);
                if (pinned)
                    WorldTestAccess::setSuppression(f.w, gl + k, 70, SuppressionState::Pinned, f.w.tick(),
                                                    std::nullopt);
            }
            WorldTestAccess::place(f.w, man, t);
            f.w.step();
            for (const auto& e : f.w.events()) {
                CHECK(e.type != CombatEventType::CoverHit);
                if (e.type != CombatEventType::Impact) continue;
                REQUIRE(e.shooter >= gl);
                REQUIRE(e.shooter < gl + 4);
                ++impacts;
                CHECK_FALSE(e.indirect);
                CHECK(e.weapon == kAgl40);
                const auto [a, b] = alongAcross(at[e.shooter - gl], t, e.at);
                CHECK(std::abs(a) <= s * 1.001f);
                CHECK(std::abs(b) <= s * 0.5f * 1.001f);
                maxAlong = std::max(maxAlong, std::abs(a));
            }
        }
        CHECK(impacts > 50);
        return calm;
    };
    Scalar calmMax = 0, pinnedMax = 0;
    const Scalar calm = run(false, calmMax);
    run(true, pinnedMax);
    CHECK(pinnedMax > calm); // P(|a| <= calm) per shot is 1 - 0.7^2 = 0.51 when pinned
}

TEST_CASE("Direct HE: agl_40 at an armoured target bursts as HE (no armour-piercing shot)") {
    Field f;
    const std::uint32_t gl = f.spawn(0, {101, 501}, Grenadiers);
    const std::uint32_t enemy = f.spawn(1, {301, 501}, Mbt);
    for (std::uint32_t k = 0; k < 4; ++k)
        WorldTestAccess::place(f.w, gl + k, {101, Scalar(495 + 4 * k)});
    WorldTestAccess::place(f.w, enemy, {301, 501});
    int impacts = 0, hits = 0, roof = 0;
    while (f.w.tick() < 1000) {
        f.w.step();
        for (const auto& e : f.w.events()) {
            if (e.type == CombatEventType::Impact) {
                ++impacts;
                roof += length(e.at - Vec2{301, 501}) <= 0.5f ? 1 : 0; // vehicle_hit_m
            }
            hits += e.type == CombatEventType::Hit && e.target == enemy ? 1 : 0;
        }
    }
    CHECK(impacts > 20);
    CHECK(hits == roof); // a roof hit only within vehicle_hit_m (5.4)
    CHECK(f.w.soldierSuppression(enemy) == 0);
}

TEST_CASE("Combat rules: a suppression state's acc_mult must be greater than 0") {
    std::string text = repoCombatRules();
    constexpr std::string_view pinned = "\"acc_mult\": 0.3,";
    const auto at = text.find(pinned);
    REQUIRE(at != std::string::npos);
    text.replace(at, pinned.size(), "\"acc_mult\": 0.0,");
    DataLoadResult r;
    parseTestFormations(r);
    parseCombatRulesJson(text, "combat_rules.json", r);
    CHECK_FALSE(r.ok());
}

// ---- Mortar smoke (#196, combat.md 6.5; tests 6.10 T-SMK-7, T-SMK-8) ----

namespace {
struct Landed {
    Tick tick;
    Vec2 at;
    Shell shell;
};

// Steps to `until`; per step, squad 0's launches (tick, spread, shell) and impacts (tick, I, shell), and
// whether anyone took a Hit.
struct SmokeRun {
    std::vector<Launch> launches;
    std::vector<Shell> launchShells;
    std::vector<Landed> impacts;
    Tick complete = kNeverTick;
    bool anyHit = false;

    void run(World& w, Tick until, const std::function<void(Tick)>& afterStep = {}) {
        while (w.tick() < until) {
            const Tick t = w.tick();
            w.step();
            for (const auto& e : w.events()) {
                if (e.type == CombatEventType::RoundLaunched && e.squad == 0) {
                    launches.push_back({t, w.missionSpread(0)});
                    launchShells.push_back(e.shell);
                }
                if (e.type == CombatEventType::Impact && e.squad == 0) impacts.push_back({t, e.at, e.shell});
                if (e.type == CombatEventType::FireMissionComplete && e.squad == 0) complete = t;
                if (e.type == CombatEventType::Hit) anyHit = true;
            }
            if (afterStep) afterStep(t);
        }
    }
};
} // namespace

TEST_CASE("smoke shells: the smoke.shells block loads with the designed numbers and is in the content hash") {
    const auto& shells = tables().combat->smoke.shells;
    REQUIRE(shells.size() == 2);
    CHECK(shells[0].weapon == "mortar_81"); // file order
    CHECK(shells[0].missionRounds == 3);
    CHECK(shells[0].radiusM == doctest::Approx(16));
    CHECK(shells[0].buildS == doctest::Approx(6));
    CHECK(shells[0].lifeS == doctest::Approx(120));
    CHECK(shells[0].fadeS == doctest::Approx(20));
    CHECK(shells[1].weapon == "mortar_120");
    CHECK(shells[1].radiusM == doctest::Approx(20));
    CHECK(shells[1].lifeS == doctest::Approx(150));

    std::string text = repoCombatRules();
    constexpr std::string_view life = "\"life_s\": 120";
    const auto at = text.find(life);
    REQUIRE(at != std::string::npos);
    std::string other = text;
    other.replace(at, life.size(), "\"life_s\": 121");
    DataLoadResult a, b;
    parseCombatRulesJson(text, "combat_rules.json", a);
    parseCombatRulesJson(other, "combat_rules.json", b);
    REQUIRE(a.ok());
    REQUIRE(b.ok());
    CHECK(a.tables.contentHash() != b.tables.contentHash());

    // What would divide by zero or make the layer rebuild unbounded is refused here too.
    constexpr std::string_view rounds = "\"mission_rounds\": 3";
    for (const auto& [from, to] :
         {std::pair{rounds, std::string_view("\"mission_rounds\": 0")},
          std::pair{std::string_view("\"radius_m\": 16"), std::string_view("\"radius_m\": 0 ")}}) {
        std::string bad = text;
        const auto k = bad.find(from);
        REQUIRE(k != std::string::npos);
        bad.replace(k, from.size(), to);
        DataLoadResult c;
        parseTestFormations(c);
        parseCombatRulesJson(bad, "combat_rules.json", c);
        CHECK_FALSE(c.ok());
    }
}

TEST_CASE("T-SMK-7: a mortar smoke mission: three rounds, a cloud per impact, no blast") {
    Mission m(false, 1, Shell::Smoke);
    // An unarmed, suppressible enemy man at P = (800, 500) (soldier 4).
    m.f.w.submit({.tick = m.f.w.tick(),
                  .player = 1,
                  .type = CommandType::SpawnSquad,
                  .target = {800, 500},
                  .unitType = Man});
    m.f.w.step();
    const std::uint32_t enemy = 4;
    WorldTestAccess::place(m.f.w, enemy, {800, 500});
    CHECK(m.f.w.squads()[0].missionShell == Shell::Smoke);
    CHECK(m.f.w.squads()[0].roundsLeft == 3); // smoke.shells.mortar_81.mission_rounds, not he's 10

    SmokeRun r;
    std::vector<SmokeCloudView> made; // the cloud each impact made, read right after its step
    std::size_t seenImpacts = 0;
    r.run(m.f.w, 700, [&](Tick) {
        if (r.impacts.size() == seenImpacts) return;
        seenImpacts = r.impacts.size();
        const auto clouds = m.f.w.smokeClouds();
        REQUIRE_FALSE(clouds.empty());
        made.push_back(clouds.back());
    });
    REQUIRE(r.launches.size() == 3);
    REQUIRE(r.impacts.size() == 3);
    REQUIRE(made.size() == 3);
    const long want[] = {160, 240, 320};
    for (std::size_t k = 0; k < 3; ++k) {
        CHECK(near(long(r.launches[k].tick), want[k]));
        CHECK(r.launchShells[k] == Shell::Smoke);
        CHECK(long(r.impacts[k].tick) == long(r.launches[k].tick) + 162);
        CHECK(r.impacts[k].shell == Shell::Smoke);
        CHECK(made[k].source == SmokeSource::Shell);
        CHECK(made[k].weapon == kMortar81);
        CHECK(made[k].centre == cellOf(r.impacts[k].at));
        CHECK(made[k].startTick == r.impacts[k].tick + 1);
        CHECK(made[k].lifeTicks == 2400); // life_s 120
        CHECK(made[k].radius == 0);       // waiting: not active on its impact tick
    }
    for (std::size_t k = 0; k < 2; ++k) // unobserved: spread 50 throughout (the last is read after the end)
        CHECK(r.launches[k].spread == doctest::Approx(50));
    CHECK(near(long(r.complete), 320));
    CHECK_FALSE(m.f.w.squads()[0].missionActive);
    // No blast: no Hit on anyone, and the man at P is never suppressed.
    CHECK_FALSE(r.anyHit);
    CHECK(m.f.w.soldierSuppression(enemy) == 0);
    CHECK(m.f.w.soldierSuppressionState(enemy) == SuppressionState::None);
    // rc = 16 / 2 = 8: at full size the first cloud covers its centre's full disc (build 6 s = 120 ticks).
    const auto clouds = m.f.w.smokeClouds();
    REQUIRE(clouds.size() == 3);
    CHECK(clouds[0].radius == 8);
    CHECK(m.f.w.smokeDensity(made[0].centre) == doctest::Approx(1));
}

TEST_CASE(
    "T-SMK-7: a smoke round landing on a man: no Hit, no suppression, no draw; HE on him does all three") {
    struct Landing {
        bool hit = false;
        Scalar supp = 0;
        std::array<std::uint64_t, 4> rng{};
        std::size_t clouds = 0;
        SmokeSource source = SmokeSource::None; // the first cloud's
        Tick startAfter = kNeverTick;           // the cloud's startTick minus the impact tick
    };
    // One step with a round of `shell` landing exactly on the man, or (nullopt) with no round at all.
    const auto land = [](std::optional<Shell> shell) {
        Field f;
        f.spawn(1, {801, 501}, Man); // soldier 0, the man at I
        const std::uint32_t firer = f.spawn(0, {101, 501}, Mortar);
        WorldTestAccess::place(f.w, 0, {801, 501});
        if (shell) WorldTestAccess::queueRound(f.w, firer, kMortar81, {801, 501}, *shell);
        const Tick t = f.w.tick();
        f.w.step();
        Landing out;
        bool impact = false;
        for (const auto& e : f.w.events()) {
            out.hit = out.hit || e.type == CombatEventType::Hit;
            if (e.type == CombatEventType::Impact) {
                impact = true;
                CHECK(e.shell == *shell);
            }
        }
        CHECK(impact == shell.has_value());
        out.supp = f.w.soldierSuppression(0);
        const Rng after = WorldTestAccess::rng(f.w);
        for (std::size_t k = 0; k < 4; ++k)
            out.rng[k] = after.state()[k];
        const auto clouds = f.w.smokeClouds();
        out.clouds = clouds.size();
        if (!clouds.empty()) {
            out.startAfter = clouds[0].startTick - t;
            out.source = clouds[0].source;
        }
        return out;
    };
    const Landing none = land(std::nullopt), smoke = land(Shell::Smoke), he = land(Shell::HE);
    CHECK_FALSE(smoke.hit);
    CHECK(smoke.supp == 0);
    CHECK(smoke.rng == none.rng); // no blast roll: the same draws as a step with no round
    CHECK(smoke.clouds == 1);
    CHECK(smoke.source == SmokeSource::Shell);
    CHECK(smoke.startAfter == 1); // startTick = impact tick + 1
    // The control: the same HE round rolls for the man (inside outer_m) and suppresses him.
    CHECK(he.supp > 0);
    CHECK(he.rng != none.rng);
    // No smoke cloud: the HE burst's one cloud is its blast dust (weather.md 5.1, #939), drawing nothing
    // either (T-DUST-2 and test_dust.cpp's Rng check).
    CHECK(he.clouds == 1);
    CHECK(he.source == SmokeSource::Dust);
}

TEST_CASE("T-SMK-7: smoke launches draw the same four values as HE (same I)") {
    // No soldier near P, so an HE impact draws nothing for its blast and both runs stay in step.
    Mission he(false, 3, Shell::HE), smoke(false, 3, Shell::Smoke);
    SmokeRun a, b;
    a.run(he.f.w, 700);
    b.run(smoke.f.w, 700);
    REQUIRE(a.impacts.size() >= 3);
    REQUIRE(b.impacts.size() == 3);
    for (std::size_t k = 0; k < 3; ++k) {
        CHECK(a.impacts[k].tick == b.impacts[k].tick);
        CHECK(a.impacts[k].at.x == b.impacts[k].at.x);
        CHECK(a.impacts[k].at.y == b.impacts[k].at.y);
        CHECK(a.impacts[k].shell == Shell::HE);
    }
    // No smoke cloud from the HE mission: only its rounds' blast dust (#939).
    for (const SmokeCloudView& c : he.f.w.smokeClouds())
        CHECK(c.source == SmokeSource::Dust);
}

TEST_CASE("T-SMK-7: rule 2b, an out-of-range shell, and a new mission replaces a smoke one") {
    Field f;
    f.spawn(0, {100, 500}, Mortar); // squad 0, soldiers 0-3
    f.spawn(0, {100, 300}, Guided); // squad 1, soldiers 4-7
    WorldTestAccess::place(f.w, 0, {100, 500});
    WorldTestAccess::place(f.w, 4, {100, 300});
    const auto send = [&](std::uint32_t squad, Shell shell) {
        f.w.submit({.tick = f.w.tick(),
                    .player = 0,
                    .type = CommandType::FireMission,
                    .squad = squad,
                    .target = {800, 500},
                    .shell = shell});
        f.w.step();
        for (const auto& e : f.w.events())
            if (e.type == CombatEventType::OrderDropped && e.squad == squad &&
                e.order == CommandType::FireMission)
                return true;
        return false;
    };
    // mortar_120_guided has no smoke.shells row: dropped (an HE mission from it is fine).
    CHECK(send(1, Shell::Smoke));
    CHECK_FALSE(f.w.squads()[1].missionActive);
    CHECK_FALSE(send(1, Shell::HE));
    CHECK(f.w.squads()[1].missionActive);
    // shell = 7: ignored silently, no event, the squad untouched.
    f.w.submit({.tick = f.w.tick(),
                .player = 0,
                .type = CommandType::FireMission,
                .squad = 0,
                .target = {800, 500},
                .shell = static_cast<Shell>(7)});
    f.w.step();
    CHECK(f.w.events().empty());
    CHECK_FALSE(f.w.squads()[0].missionActive);
    CHECK(f.w.squads()[0].roundsLeft == 0);
    // Smoke, then HE replaces it with HE's rounds; then smoke again with smoke's.
    CHECK_FALSE(send(0, Shell::Smoke));
    CHECK(f.w.squads()[0].roundsLeft == 3);
    CHECK_FALSE(send(0, Shell::HE));
    CHECK(f.w.squads()[0].missionShell == Shell::HE);
    CHECK(f.w.squads()[0].roundsLeft == 10);
    CHECK_FALSE(send(0, Shell::Smoke));
    CHECK(f.w.squads()[0].missionShell == Shell::Smoke);
    CHECK(f.w.squads()[0].roundsLeft == 3);
    CHECK(f.w.squads()[0].hasRanging); // ranging belongs to the squad (shift fire kept it at P)
}

TEST_CASE("T-SMK-8: smoke on the aim point blinds the observer: HE ranging stays unobserved") {
    const auto timeline = [](bool cloud) {
        Mission m(true);                              // observer = soldier 4
        WorldTestAccess::place(m.f.w, 4, {750, 500}); // cell (375, 250), 50 m short of P
        if (cloud) WorldTestAccess::addCloud(m.f.w, SmokeSource::Grenade, cellOf({800, 500}), 0);
        SmokeRun r;
        r.run(m.f.w, 1220);
        return r;
    };
    const SmokeRun blind = timeline(true);
    REQUIRE(blind.launches.size() == 10);
    for (std::size_t k = 0; k < 10; ++k)
        CHECK(near(long(blind.launches[k].tick), 160 + 80 * long(k)));
    for (std::size_t k = 0; k < 9; ++k)
        CHECK(blind.launches[k].spread == doctest::Approx(50));

    // Without the cloud: T-HE-4's observed timeline (adjust waits, spread 50, 31, then 12).
    const SmokeRun seen = timeline(false);
    const long want[] = {160, 322, 484, 564, 644, 724, 804, 884, 964, 1044};
    REQUIRE(seen.launches.size() == 10);
    for (std::size_t k = 0; k < 10; ++k)
        CHECK(near(long(seen.launches[k].tick), want[k]));
    CHECK(seen.launches[1].spread == doctest::Approx(31));
    CHECK(seen.launches[2].spread == doctest::Approx(12));
}

TEST_CASE("T-SMK-8: the observer's ray through the cloud has opacity 2.25") {
    Mission m(true);
    WorldTestAccess::place(m.f.w, 4, {750, 500});
    WorldTestAccess::addCloud(m.f.w, SmokeSource::Grenade, {400, 250}, 0);
    m.f.w.stepN(200); // full size (age >= 79), d = 1
    CHECK(WorldTestAccess::sight(m.f.w, {375, 250}, {400, 250}) == doctest::Approx(2.25).epsilon(1e-4));
    CHECK_FALSE(WorldTestAccess::observed(m.f.w, 0, {800, 500}));
}

// ---- Blast dust (#939, weather.md 5.3; test 12 T-DUST-5) ----

namespace {
// mortar_81's dust cloud (rc 3, d 0.4), held for the whole mission (life 600 s): the cloud of 5.4 at full
// size.
const BlastDustWeapon kHeldDust{.weapon = "mortar_81", .radiusM = 6, .buildS = 1, .lifeS = 600, .fadeS = 8};
} // namespace

TEST_CASE("T-DUST-5: dust on the aim point does not hide it from the observer: T-HE-4's timeline") {
    for (const Vec2 eye :
         {Vec2{800, 550}, Vec2{750, 500}}) { // T-HE-4's observer, and T-SMK-8's 50 m short of P
        CAPTURE(eye.x);
        Mission m(true);
        WorldTestAccess::place(m.f.w, 4, eye);
        WorldTestAccess::addDust(m.f.w, kMortar81, cellOf({800, 500}), &kHeldDust); // active from tick 2
        SmokeRun r;
        bool dusty = true;
        r.run(m.f.w, 1220, [&](Tick t) {
            if (t >= 30) dusty = dusty && m.f.w.dustDensity(cellOf({800, 500})) > 0;
        });
        CHECK(dusty);
        const long want[] = {160, 322, 484, 564, 644, 724, 804, 884, 964, 1044};
        const Scalar spread[] = {50, 31, 12, 12, 12, 12, 12, 12, 12};
        REQUIRE(r.launches.size() == 10);
        for (std::size_t k = 0; k < 10; ++k) {
            CHECK(long(r.launches[k].tick) == want[k]);
            if (k < 9) CHECK(r.launches[k].spread == doctest::Approx(spread[k]));
        }
        CHECK(m.f.w.squads()[0].rangedCount >= 2);
    }
}

TEST_CASE("T-DUST-5: the observed ray reads smoke only; a spotting ray through the same dust is blocked") {
    // The observer 50 m short of P (cell (375, 250)); a full dust cloud astride the ray at cell (387, 250): 7
    // intermediate cells of d 0.4 = 1.4 on the ray gameplay reads, 0 on the observed check's.
    Mission m(true);
    WorldTestAccess::place(m.f.w, 4, {750, 500});
    WorldTestAccess::addDust(m.f.w, kMortar81, {387, 250}, &kHeldDust);
    m.f.w.stepN(100);
    CHECK(WorldTestAccess::sight(m.f.w, {375, 250}, {400, 250}) == doctest::Approx(1.4).epsilon(1e-4));
    CHECK(WorldTestAccess::smokeSight(m.f.w, {375, 250}, {400, 250}) == 0);
    CHECK(WorldTestAccess::observed(m.f.w, 0, {800, 500}));
    // Isolation: a grenade smoke cloud in the same place blinds the observer (T-SMK-8).
    Mission s(true);
    WorldTestAccess::place(s.f.w, 4, {750, 500});
    WorldTestAccess::addCloud(s.f.w, SmokeSource::Grenade, {387, 250}, 0);
    s.f.w.stepN(100);
    CHECK_FALSE(WorldTestAccess::observed(s.f.w, 0, {800, 500}));
}

TEST_CASE("T-SMK-10: a mortar smoke mission is deterministic, replays and is in the state hash") {
    const auto run = [](Shell shell) {
        Field f(5); // commands only, so the replay reproduces the run
        f.w.submit({.tick = 0,
                    .player = 0,
                    .type = CommandType::SpawnSquad,
                    .target = {100, 100},
                    .unitType = Mortar});
        f.w.submit({.tick = 0,
                    .player = 1,
                    .type = CommandType::SpawnSquad,
                    .target = {700, 700},
                    .unitType = Mortar});
        f.w.submit({.tick = 1,
                    .player = 0,
                    .type = CommandType::FireMission,
                    .squad = 0,
                    .target = {500, 500},
                    .shell = shell});
        f.w.submit({.tick = 1,
                    .player = 1,
                    .type = CommandType::FireMission,
                    .squad = 1,
                    .target = {300, 300},
                    .shell = Shell::Smoke});
        f.w.stepN(600);
        const World replay =
            World::fromReplay(f.w.replay(), 600, WorldConfig{.data = &tables(), .grid = &f.grid});
        CHECK(replay.stateHash() == f.w.stateHash());
        return std::pair{f.w.stateHash(), f.w.smokeClouds().size()};
    };
    const auto [a, clouds] = run(Shell::Smoke);
    CHECK(clouds == 6);
    CHECK(run(Shell::Smoke).first == a);
    CHECK(run(Shell::HE).first != a);

    // The mission's shell and a round's shell are each hashed: an HE mission with a round in flight, then
    // only the squad's shell, or only the round's, set to Smoke.
    Mission x(false);
    x.f.w.stepN(170); // launched at 160, lands at 322
    REQUIRE(x.f.w.roundsInFlight().size() == 1);
    const std::uint64_t base = x.f.w.stateHash();
    WorldTestAccess::setMissionShell(x.f.w, 0, Shell::Smoke);
    const std::uint64_t squadOnly = x.f.w.stateHash();
    CHECK(squadOnly != base);
    WorldTestAccess::setMissionShell(x.f.w, 0, Shell::HE);
    CHECK(x.f.w.stateHash() == base);
    WorldTestAccess::setRoundShell(x.f.w, 0, Shell::Smoke);
    CHECK(x.f.w.stateHash() != base);
    CHECK(x.f.w.stateHash() != squadOnly);

    // A shell cloud's weapon is hashed: the same cloud from two weapons gives two hashes.
    const SmokeShellRule& rule = tables().combat->smoke.shells[0];
    Field g, h;
    WorldTestAccess::addShellCloud(g.w, kMortar81, rule, {10, 10}, 5);
    WorldTestAccess::addShellCloud(h.w, 4, rule, {10, 10}, 5);
    CHECK(g.w.stateHash() != h.w.stateHash());
}
