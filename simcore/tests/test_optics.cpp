// Recon optics (#423; docs/design/combat.md 2.6-2.8): per-unit spot range (the observer's eye) and
// stationary posture. T-OPT-1 to T-OPT-5 are the design's acceptance tests, on the shipped data.
//
// Unless stated (combat.md 2.8): an open 512 x 128 grid of 2 m cells, positions in cells, and every typed
// squad gets SetFireMode HoldFire at tick 0 (every listed unit is armed, and a soldier that fires takes the
// firing posture). Distances are to the nearest member: a typed squad spawns in formation around its spawn
// point, so each case keeps at least 15 m of margin.

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <fstream>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const DataTables& tables() {
    static const DataTables t = [] {
        DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
        for (const auto& e : r.errors)
            MESSAGE(e);
        REQUIRE(r.ok());
        return r.tables;
    }();
    return t;
}

std::uint32_t unit(const DataTables& d, const char* id) {
    const auto u = d.unitIndex(id);
    REQUIRE(u);
    return *u;
}

GameplayGrid openGrid(std::uint32_t w = 512, std::uint32_t h = 128) {
    auto g = GameplayGrid::create(w, h);
    REQUIRE(g);
    g->rebuildCosts(openRules()); // walkable everywhere: moves follow A* paths on a grid (#143)
    return *g;
}

Vec2 cell(std::uint32_t x, std::uint32_t y) {
    return GameplayGrid::cellCentre(x, y);
}

// A typed squad of `unitType` facing east, holding fire from tick 0.
void spawnHolding(World& w, PlayerId p, Vec2 at, std::uint32_t unitType) {
    const auto squad = static_cast<std::uint32_t>(w.squads().size());
    w.submit({.player = p,
              .type = CommandType::SpawnSquad,
              .target = at,
              .unitType = unitType,
              .heading = {1, 0}});
    w.step(); // the squad exists from here on; nobody else is on the map yet, so nobody fired
    REQUIRE(w.squads().size() == squad + 1);
    w.submit({.tick = w.tick(),
              .player = p,
              .type = CommandType::SetFireMode,
              .squad = squad,
              .fireMode = FireMode::HoldFire});
}

// One generic (unarmed) soldier of `p`, standing still.
std::uint32_t spawnGenericMan(World& w, PlayerId p, Vec2 at) {
    w.submit({.tick = w.tick(), .player = p, .type = CommandType::SpawnSquad, .target = at, .count = 1});
    w.step();
    return static_cast<std::uint32_t>(w.soldierCount() - 1);
}

bool anySpotted(const World& w, PlayerId by, std::uint32_t squad) {
    for (const std::uint32_t m : w.squads()[squad].members)
        if (w.spottedBy(by, m)) return true;
    return false;
}

int countShots(const World& w) {
    int n = 0;
    for (const auto& e : w.events())
        n += e.type == CombatEventType::Shot;
    return n;
}

// T-OPT-1: ADC `observer` at cell (10, 64); one generic EDP soldier, still, at cell (targetX, 64). True if
// ADC spots him within `ticks` ticks of his spawn.
bool eyeSpots(const DataTables& data, const char* observer, std::uint32_t targetX, int ticks) {
    const auto g = openGrid();
    World w({.seed = 1, .data = &data, .grid = &g});
    spawnHolding(w, 0, cell(10, 64), unit(data, observer));
    const std::uint32_t t = spawnGenericMan(w, 1, cell(targetX, 64));
    bool spotted = w.spottedBy(0, t);
    for (int i = 0; i < ticks; ++i) {
        w.step();
        CHECK(countShots(w) == 0);
        spotted = spotted || w.spottedBy(0, t);
    }
    return spotted;
}

} // namespace

TEST_CASE("optics: T-OPT-1 a listed unit's eye replaces its class's spot range") {
    // Recon team: R = 600 x 1.0 x 0.6 = 360 m.
    CHECK_FALSE(eyeSpots(tables(), "adc_recon_team", 260, 20)); // 500 m
    CHECK(eyeSpots(tables(), "adc_recon_team", 175, 6));        // 330 m, by the first spotting tick
    // Isolation: a rifle squad has the class's eye, R = 400 x 0.6 = 240 m.
    CHECK_FALSE(eyeSpots(tables(), "adc_rifle_squad", 260, 20));
    CHECK_FALSE(eyeSpots(tables(), "adc_rifle_squad", 175, 20));
    CHECK(eyeSpots(tables(), "adc_rifle_squad", 110, 6)); // 200 m
}

namespace {

// T-OPT-2: EDP `target` at cell (10, 64) facing east (toward the observer, so its formation trails away
// from him); one generic ADC soldier at cell (90, 64), 160 m from the spawn point. Runs 200 ticks; with
// `moveAt`, the target is ordered east at normal pace on that tick. Returns the first tick on which ADC had
// spotted a member (kNeverTick: never).
Tick firstSpotted(const char* target, Tick moveAt = kNeverTick) {
    const auto g = openGrid();
    const DataTables& data = tables();
    World w({.seed = 1, .data = &data, .grid = &g});
    spawnHolding(w, 1, cell(10, 64), unit(data, target));
    const std::uint32_t o = spawnGenericMan(w, 0, cell(90, 64));
    for (const std::uint32_t m : w.squads()[0].members)
        REQUIRE(length(w.soldierPosition(m) - w.soldierPosition(o)) >= Scalar(155));
    Tick first = kNeverTick;
    while (w.tick() < 200) {
        const Tick now = w.tick();
        if (now == moveAt)
            w.submit({.tick = now,
                      .player = 1,
                      .type = CommandType::Move,
                      .squad = 0,
                      .target = cell(80, 64),
                      .pace = MovePace::Normal});
        w.step();
        CHECK(countShots(w) == 0);
        if (first == kNeverTick && anySpotted(w, 0, 0)) first = now;
    }
    return first;
}

} // namespace

TEST_CASE("optics: T-OPT-2 a listed unit's stationary posture hides it while it is still") {
    // Scout team, still: R = 400 x 1.0 x 0.35 = 140 m < 160 m.
    CHECK(firstSpotted("edp_recon_team") == kNeverTick);
    // Isolation 1: a motor rifle squad, still: R = 400 x 0.6 = 240 m, seen at the first spotting tick.
    CHECK(firstSpotted("edp_rifle_squad") <= 5);
    // Isolation 2: the scout team walks from tick 100: R = 400 x 1.0 (moving, normal pace). The spotting
    // pass of tick 100 still reads tick 99 (still); tick 105's reads movement.
    CHECK(firstSpotted("edp_recon_team", 100) == 105);
}

TEST_CASE("optics: T-OPT-3 only the stationary posture is overridden; firing, pinned and moving are not") {
    const DataTables& data = tables();
    const CombatRules& rules = *data.combat;
    REQUIRE(double(rules.postureStationary) == doctest::Approx(0.6));
    const auto g = openGrid();
    World w({.seed = 1, .data = &data, .grid = &g});
    spawnHolding(w, 0, cell(10, 20), unit(data, "adc_recon_team"));   // squad 0, listed: 0.35
    spawnHolding(w, 0, cell(10, 60), unit(data, "edp_sniper"));       // squad 1, listed: 0.30
    spawnHolding(w, 0, cell(10, 100), unit(data, "adc_rifle_squad")); // squad 2, not listed
    w.submit(
        {.tick = w.tick(), .player = 0, .type = CommandType::SpawnSquad, .target = cell(60, 60), .count = 1});
    w.stepN(100); // squad 3: generic; and far enough from tick 0 to place a shot fire_reveal_s back
    REQUIRE(w.squads().size() == 4);

    const double still[] = {0.35, 0.30, 0.6, 0.6};
    for (std::uint32_t s = 0; s < 4; ++s) {
        CAPTURE(s);
        const std::uint32_t i = w.squads()[s].members.front();
        WorldTestAccess::setMoved(w, i, false);
        CHECK(double(WorldTestAccess::posture(w, i)) == doctest::Approx(still[s]));

        // Moving: 1.0 x the pace's posture_mult, for every pace.
        WorldTestAccess::setMoved(w, i, true);
        for (const MovePace p : {MovePace::Normal, MovePace::Fast, MovePace::Careful}) {
            WorldTestAccess::setPace(w, s, p);
            CHECK(WorldTestAccess::posture(w, i) == rules.postureMoving * rules.pace(p).postureMult);
        }
        WorldTestAccess::setPace(w, s, MovePace::Normal);
        // Pinned comes before moving.
        WorldTestAccess::setSuppression(w, i, 70, SuppressionState::Pinned, w.tick(), std::nullopt);
        CHECK(WorldTestAccess::posture(w, i) == rules.posturePinned);
        // Firing comes before both, for fire_reveal_s after the shot and no longer.
        WorldTestAccess::setLastShot(w, i, w.tick());
        CHECK(WorldTestAccess::posture(w, i) == rules.postureFiring);
        WorldTestAccess::setMoved(w, i, false);
        WorldTestAccess::setSuppression(w, i, 0, SuppressionState::None, kNeverTick, std::nullopt);
        CHECK(WorldTestAccess::posture(w, i) == rules.postureFiring); // a still man who fires: 2.0
        const Tick reveal = static_cast<Tick>(double(rules.fireRevealS) * kTicksPerSecond + 0.5);
        REQUIRE(w.tick() > reveal + 1);
        WorldTestAccess::setLastShot(w, i, w.tick() - reveal);
        CHECK(WorldTestAccess::posture(w, i) == rules.postureFiring);
        WorldTestAccess::setLastShot(w, i, w.tick() - reveal - 1);
        CHECK(double(WorldTestAccess::posture(w, i)) == doctest::Approx(still[s]));
        WorldTestAccess::setLastShot(w, i, kNeverTick);
    }

    // Absent stationary_posture = posture.stationary, following it when it changes (the Raid Group's row).
    DataTables other = data;
    other.combat->postureStationary = Scalar(0.5);
    World v({.seed = 1, .data = &other, .grid = &g});
    spawnHolding(v, 0, cell(10, 20), unit(other, "scu_raid_group"));
    spawnHolding(v, 0, cell(10, 60), unit(other, "adc_recon_team"));
    v.stepN(3);
    CHECK(WorldTestAccess::posture(v, v.squads()[0].members.front()) == Scalar(0.5));
    CHECK(double(WorldTestAccess::posture(v, v.squads()[1].members.front())) == doctest::Approx(0.35));
}

namespace {

struct Observed {
    bool observed = false; // indirect-fire.md 1 "observed" at the mission's point, on the launch tick
    Scalar spread = 0;     // the spread the first launch used
};

// T-OPT-4: ADC guided mortar at cell (10, 20), ADC `watcher` at cell (10, 64), a fire mission at cell
// (260, 64): 500 m from the watcher and about 508 m from the mortar.
Observed missionWith(const DataTables& data, const char* watcher) {
    const auto g = openGrid();
    World w({.seed = 1, .data = &data, .grid = &g});
    w.submit({.player = 0,
              .type = CommandType::SpawnSquad,
              .target = cell(10, 20),
              .unitType = unit(data, "adc_guided_mortar"),
              .heading = {1, 0}});
    w.step();
    spawnHolding(w, 0, cell(10, 64), unit(data, watcher));
    const Vec2 p = cell(260, 64);
    for (std::uint32_t i = 0; i < w.soldierCount(); ++i) {
        const Scalar d = length(w.soldierPosition(i) - p);
        // Nobody is near the class eye (400 m) or the recon eye (600 m): the answer is not a rounding matter.
        REQUIRE((d > Scalar(485) && d < Scalar(530)));
    }
    w.submit({.tick = w.tick(), .player = 0, .type = CommandType::FireMission, .squad = 0, .target = p});
    for (int k = 0; k < 1200 && w.roundsInFlight().empty(); ++k)
        w.step();
    REQUIRE(w.roundsInFlight().size() == 1); // the launch step just ran
    return {WorldTestAccess::observed(w, 0, p), w.missionSpread(0)};
}

} // namespace

TEST_CASE("optics: T-OPT-4 a recon team's eye observes for the side's mortar") {
    const DataTables& data = tables();
    const HeWeaponRule* rule = nullptr;
    for (const HeWeaponRule& r : data.combat->he.weapons)
        if (r.weapon == "mortar_120_guided") rule = &r;
    REQUIRE(rule);
    REQUIRE(rule->adjustRounds == 0); // guided: final when observed at the launch, else first
    REQUIRE(rule->spreadFinalM < rule->spreadFirstM);

    const Observed recon = missionWith(data, "adc_recon_team"); // 500 m <= 600 m
    CHECK(recon.observed);
    CHECK(recon.spread == rule->spreadFinalM);
    // Isolation: a rifle squad in its place sees 400 m, and the crew is 508 m away.
    const Observed rifles = missionWith(data, "adc_rifle_squad");
    CHECK_FALSE(rifles.observed);
    CHECK(rifles.spread == rule->spreadFirstM);
}

TEST_CASE("optics: the eye accessor gives the listed range, the class range, and x 1.2 upstairs") {
    // A one-man listed unit and a one-man unlisted one (the shipped recon teams are four men).
    DataTables data = tables();
    UnitDef man = data.units[unit(data, "adc_recon_team")];
    man.id = "test_scout";
    man.size = 1;
    data.units.push_back(man);
    man.id = "test_private";
    data.units.push_back(man);
    data.combat->optics.units.push_back({.id = "test_scout", .spotRangeM = 600, .stationaryPosture = {}});
    const Scalar mult = data.combat->garrison.elevatedSpotMult;
    REQUIRE(double(mult) == doctest::Approx(1.2));
    REQUIRE(double(data.combat->classSight(UnitClass::Infantry).spotRangeM) == doctest::Approx(400));

    // buildings.md 15's B0: two storeys (7 m) or one (3.5 m); a lone man takes the best slot, upstairs if
    // there is one.
    const auto eyeInside = [&](const char* id, Scalar heightM) {
        std::vector<MapBuilding> buildings = {{.id = "b",
                                               .kind = "house",
                                               .heightM = heightM,
                                               .polygon = {{100, 100}, {120, 100}, {120, 112}, {100, 112}}}};
        auto g = GameplayGrid::create(128, 128);
        REQUIRE(g);
        for (const CellXY c : polygonCells(buildings[0].polygon, 128))
            g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
        g->rebuildCosts(openRules());
        World w({.seed = 7, .data = &data, .grid = &*g, .buildings = &buildings});
        w.submit(
            {.player = 0, .type = CommandType::SpawnSquad, .target = {111, 79}, .unitType = unit(data, id)});
        w.step();
        CHECK(w.soldierEye(0) == (std::string(id) == "test_scout" ? Scalar(600) : Scalar(400))); // outside
        w.submit(
            {.tick = w.tick(), .player = 0, .type = CommandType::Garrison, .squad = 0, .target = {110, 106}});
        bool entered = false;
        for (int k = 0; k < 1000 && !entered; ++k) {
            w.step();
            for (const auto& e : w.events())
                entered = entered || e.type == CombatEventType::GarrisonEntered;
        }
        REQUIRE(entered);
        return w.soldierEye(0);
    };
    CHECK(eyeInside("test_scout", 7) == Scalar(600) * mult); // 720 m
    CHECK(eyeInside("test_scout", 3.5) == Scalar(600));      // ground floor: no multiplier
    CHECK(eyeInside("test_private", 7) == Scalar(400) * mult);

    // Generic soldiers see as infantry; air units have no ground eye; without combat rules there is none.
    const auto g = openGrid(64, 64);
    World w({.seed = 1, .data = &data, .grid = &g});
    w.submit({.player = 0, .type = CommandType::SpawnSquad, .target = cell(10, 10), .count = 1});
    w.submit({.player = 0,
              .type = CommandType::SpawnSquad,
              .target = cell(20, 10),
              .unitType = unit(data, "adc_uav")});
    w.step();
    CHECK(w.soldierEye(0) == Scalar(400));
    CHECK(w.soldierEye(1) == Scalar(0));
    DataTables v0 = data;
    v0.combat.reset();
    World bare({.seed = 1, .data = &v0});
    bare.submit({.player = 0, .type = CommandType::SpawnSquad, .target = {0, 0}, .count = 1});
    bare.step();
    CHECK(bare.soldierEye(0) == Scalar(0));
}

namespace {

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    REQUIRE(in);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

// The repository's combat_rules.json with the body of optics.units replaced (`units` = the text between
// its braces).
std::string withOpticsUnits(const std::string& units) {
    std::string text = repoCombatRules();
    const auto block = text.find("\"optics\": {");
    REQUIRE(block != std::string::npos);
    const auto open = text.find("\"units\": {", block);
    REQUIRE(open != std::string::npos);
    const auto bodyStart = open + std::string("\"units\": {").size();
    const auto close = text.find("\n    }", bodyStart); // the units object's own closing brace
    REQUIRE(close != std::string::npos);
    text.replace(bodyStart, close - bodyStart, units);
    return text;
}

// The same file with no optics block at all: the block (a top-level key, so it closes at "\n  }") and the
// comma that follows it are cut out; the blocks after it (breach, #448) stay.
std::string withoutOptics() {
    std::string text = repoCombatRules();
    const auto block = text.find("\"optics\": {");
    REQUIRE(block != std::string::npos);
    const auto close = text.find("\n  }", block);
    REQUIRE(close != std::string::npos);
    const std::size_t end = close + std::string("\n  }").size();
    REQUIRE(end < text.size());
    REQUIRE(text[end] == ','); // another block follows
    text.erase(block, end + 1 - block);
    return text;
}

// units.csv from the repository and `rules` as combat_rules.json, with the cross-file check, as
// loadDataDirectory runs them.
DataLoadResult loadWith(const std::string& rules) {
    DataLoadResult r;
    parseTestFormations(r);
    const std::string dir = std::string(CONTENTION_DATA_DIR) + "/";
    for (const auto& [name, parse] :
         {std::pair{"weapons.csv", &parseWeaponsCsv}, std::pair{"units.csv", &parseUnitsCsv},
          std::pair{"mobility.csv", &parseMobilityCsv}}) { // #97: vehicles need their chassis rows
        std::ifstream in(dir + name, std::ios::binary);
        REQUIRE(in);
        std::ostringstream ss;
        ss << in.rdbuf();
        parse(ss.str(), name, r);
    }
    parseCombatRulesJson(rules, "combat_rules.json", r);
    checkOpticsUnits("combat_rules.json", r);
    return r;
}

bool hasError(const DataLoadResult& r, std::string_view needle) {
    for (const auto& e : r.errors)
        if (e.find(needle) != std::string::npos) return true;
    return false;
}

} // namespace

TEST_CASE("optics: T-OPT-5 the shipped optics block loads with the designed values") {
    const CombatRules& c = *tables().combat;
    REQUIRE(c.optics.units.size() == 7);
    const auto find = [&](std::string_view id) -> const OpticsUnit& {
        for (const OpticsUnit& u : c.optics.units)
            if (u.id == id) return u;
        FAIL("unit not listed: " << id);
        return c.optics.units.front();
    };
    for (const char* id :
         {"adc_recon_team", "edp_recon_team", "dsa_recon_team", "iof_recon_team", "psa_drone_team"}) {
        CAPTURE(id);
        CHECK(find(id).spotRangeM == Scalar(600));
        REQUIRE(find(id).stationaryPosture);
        CHECK(double(*find(id).stationaryPosture) == doctest::Approx(0.35));
    }
    CHECK(find("edp_sniper").spotRangeM == Scalar(600));
    CHECK(double(find("edp_sniper").stationaryPosture.value_or(0)) == doctest::Approx(0.30));
    CHECK(find("scu_raid_group").spotRangeM == Scalar(600));
    CHECK_FALSE(find("scu_raid_group").stationaryPosture); // absent: posture.stationary
}

TEST_CASE("optics: T-OPT-5 load errors, by path") {
    const auto bad = [](const std::string& units, std::string_view error) {
        const auto r = loadWith(withOpticsUnits(units));
        CAPTURE(units);
        CHECK(hasError(r, error));
        CHECK_FALSE(r.tables.combat); // nothing is set on a parse error
    };
    bad(R"("adc_recon_team": {"spot_range_m": 600, "zoom": 8})",
        "combat_rules.json: optics.units.adc_recon_team: unknown key 'zoom'");
    bad(R"("adc_recon_team": {"stationary_posture": 0.35})",
        "optics.units.adc_recon_team: missing 'spot_range_m'");
    bad(R"("adc_recon_team": {"spot_range_m": 0})",
        "adc_recon_team.spot_range_m: must be above 0 and at most 2000");
    bad(R"("adc_recon_team": {"spot_range_m": 2001})",
        "adc_recon_team.spot_range_m: must be above 0 and at most 2000");
    bad(R"("adc_recon_team": {"spot_range_m": -5})",
        "adc_recon_team.spot_range_m: must be above 0 and at most 2000");
    bad(R"("adc_recon_team": {"spot_range_m": "far"})",
        "adc_recon_team.spot_range_m: must be a finite number");
    bad(R"("adc_recon_team": {"spot_range_m": 600, "stationary_posture": 0})",
        "adc_recon_team.stationary_posture: must be above 0 and at most 1");
    bad(R"("adc_recon_team": {"spot_range_m": 600, "stationary_posture": 1.01})",
        "adc_recon_team.stationary_posture: must be above 0 and at most 1");
    bad(R"("adc_recon_team": 600)", "optics.units.adc_recon_team: must be an object");

    // The bounds themselves are allowed: 2,000 m, and a posture of exactly 1.
    auto r =
        loadWith(withOpticsUnits(R"("adc_recon_team": {"spot_range_m": 2000, "stationary_posture": 1})"));
    for (const auto& e : r.errors)
        MESSAGE(e);
    REQUIRE(r.ok());
    CHECK(r.tables.combat->optics.units.front().spotRangeM == Scalar(2000));
    // An override below its class's value is legitimate (combat.md 2.6, point 1).
    CHECK(loadWith(withOpticsUnits(R"("adc_recon_team": {"spot_range_m": 250})")).ok());

    // A block without `units`, or one that is not an object.
    std::string text = repoCombatRules();
    const auto block = text.find("\"optics\": {");
    REQUIRE(block != std::string::npos);
    const auto key = text.find("\"units\"", block);
    text.replace(key, 7, "\"squads\"");
    CHECK(hasError(loadWith(text), "combat_rules.json: optics: missing 'units'"));
    CHECK(hasError(loadWith(withoutOptics().substr(0, withoutOptics().rfind('}')) + ", \"optics\": 3}"),
                   "combat_rules.json: optics: must be an object"));

    // Cross-file (after units.csv and combat_rules.json are both loaded): the key must be a units.csv id,
    // and not an air unit.
    r = loadWith(withOpticsUnits(R"("nobody": {"spot_range_m": 600})"));
    CHECK(hasError(r, "combat_rules.json: optics.units.nobody: is not a units.csv id"));
    r = loadWith(withOpticsUnits(R"("adc_uav": {"spot_range_m": 600})"));
    CHECK(hasError(r, "combat_rules.json: optics.units.adc_uav: is an air unit"));
    // The parse alone cannot know (units.csv may not be loaded yet), and without combat rules there is
    // nothing to check.
    DataLoadResult alone;
    parseTestFormations(alone);
    parseCombatRulesJson(withOpticsUnits(R"("nobody": {"spot_range_m": 600})"), "combat_rules.json", alone);
    CHECK(alone.ok());
    DataLoadResult none;
    parseTestFormations(none);
    checkOpticsUnits("combat_rules.json", none);
    CHECK(none.ok());
}

TEST_CASE("optics: T-OPT-5 the block is optional, and tables without entries hash and play as before") {
    const auto absent = loadWith(withoutOptics());
    const auto empty = loadWith(withOpticsUnits(""));
    const auto shipped = loadWith(repoCombatRules());
    for (const auto* r : {&absent, &empty, &shipped}) {
        for (const auto& e : r->errors)
            MESSAGE(e);
        REQUIRE(r->ok());
    }
    CHECK(absent.tables.combat->optics.units.empty());
    CHECK(empty.tables.combat->optics.units.empty());
    // Nothing is hashed for an absent or empty block; the entries are hashed once a unit is listed.
    CHECK(absent.tables.contentHash() == empty.tables.contentHash());
    CHECK(shipped.tables.contentHash() != empty.tables.contentHash());
    // Every value of an entry is in the hash, and so is the presence of the optional one.
    const std::uint64_t one =
        loadWith(withOpticsUnits(R"("adc_recon_team": {"spot_range_m": 600})")).tables.contentHash();
    CHECK(one != empty.tables.contentHash());
    CHECK(one !=
          loadWith(withOpticsUnits(R"("edp_recon_team": {"spot_range_m": 600})")).tables.contentHash());
    CHECK(one !=
          loadWith(withOpticsUnits(R"("adc_recon_team": {"spot_range_m": 601})")).tables.contentHash());
    const std::uint64_t still =
        loadWith(withOpticsUnits(R"("adc_recon_team": {"spot_range_m": 600, "stationary_posture": 0.35})"))
            .tables.contentHash();
    CHECK(one != still);
    CHECK(still !=
          loadWith(withOpticsUnits(R"("adc_recon_team": {"spot_range_m": 600, "stationary_posture": 0.36})"))
              .tables.contentHash());

    // Without entries a recon team sees and hides like any infantry (T-OPT-1 and T-OPT-2's isolations).
    CHECK_FALSE(eyeSpots(empty.tables, "adc_recon_team", 175, 20)); // 330 m > 240 m
    CHECK(eyeSpots(empty.tables, "adc_recon_team", 110, 6));
    const auto g = openGrid();
    World w({.seed = 1, .data = &empty.tables, .grid = &g});
    spawnHolding(w, 0, cell(10, 64), unit(empty.tables, "adc_recon_team"));
    w.stepN(3);
    CHECK(WorldTestAccess::posture(w, 0) == empty.tables.combat->postureStationary);
    CHECK(w.soldierEye(0) == Scalar(400));
}

namespace {

// #1206: the #713 capture's guided mission at greybox_01's garage_e1, on an open 640 m grid with only that
// shed on it (the map's polygon, rasterised by the map loader's polygonCells), the tube where the capture
// spawned it, (480, 200), and the capture's watching rifle squad. Every launch's impact, in order.
struct GuidedRun {
    bool observed = false; // indirect-fire.md 1 at P on the first launch tick
    Scalar spread = 0;     // missionSpread on that tick: the spread the first launch used
    Vec2 tube{};           // where the tube stood (scatter's `from`)
    Vec2 point{};          // the squad's mission point after the order
    std::vector<Vec2> impacts;
    // On the first launch tick, from the first watcher's cell to cell(P): sightOpacity (spotting's ray),
    // and the smoke term alone (the observed check's smoke ray minus the bare grid's sum).
    Scalar sight = 0, smokeTerm = 0;
    Vec2 watcher{};          // where the first watcher's first living man stood on that tick
    std::uint32_t props = 0; // propCount(): the props the destruction rules made
};

const std::vector<MapPoint> kGarageE1 = {{530, 456}, {536, 456}, {536, 460}, {530, 460}};

// T-HE-12 (indirect-fire.md 1.1, #1208, #1212): how the map gives the sheds, and who watches.
struct GarageSetup {
    // garage_e1 is also a WorldConfig::props entry (a map entry owns its cells). Without it the garage is
    // bare Feature::Shed cells, which own nothing: #1206's grid.
    bool asProp = false;
    // Further prop entries after garage_e1 (their cells read `type` on the grid unless they are garage_e1's;
    // an entry may name garage_e1's cells to claim them too).
    std::vector<MapProp> more;
    bool oneMan = false;           // each watcher squad keeps one man, placed exactly at its point
    std::optional<CellXY> smokeOn; // a grenade cloud centred here, added with the mission order
};

GuidedRun guidedAtGarage(const DataTables& data, Vec2 p, const std::vector<Vec2>& watchers,
                         const GarageSetup& setup = {}) {
    GameplayGrid g = openGrid(320, 320);
    std::vector<MapProp> props;
    const std::vector<CellXY> garage = polygonCells(kGarageE1, 320);
    for (const CellXY c : garage)
        g.setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Shed);
    if (setup.asProp) props.push_back({.id = "garage_e1", .type = Feature::Shed, .cells = garage});
    for (const MapProp& mp : setup.more) {
        for (const CellXY c : mp.cells)
            if (std::find(garage.begin(), garage.end(), c) == garage.end() && mp.type != Feature::Fence)
                g.setFeature(std::uint32_t(c.x), std::uint32_t(c.y), mp.type);
        props.push_back(mp);
    }
    g.rebuildCosts(openRules());
    World w({.seed = 1, .data = &data, .grid = &g, .props = &props});
    spawnHolding(w, 0, {480, 200}, unit(data, "adc_guided_mortar"));
    for (const Vec2 at : watchers) {
        const auto squad = static_cast<std::uint32_t>(w.squads().size());
        spawnHolding(w, 0, at, unit(data, "adc_rifle_squad"));
        if (!setup.oneMan) continue;
        // A squad's wedge spreads its men +-6 m; one man on the column sees what the point sees.
        const std::vector<std::uint32_t>& men = w.squads()[squad].members;
        for (std::size_t k = 1; k < men.size(); ++k)
            WorldTestAccess::kill(w, men[k]);
        WorldTestAccess::place(w, men.front(), at);
    }
    if (setup.smokeOn) WorldTestAccess::addCloud(w, SmokeSource::Grenade, *setup.smokeOn, w.tick());
    w.submit({.tick = w.tick(), .player = 0, .type = CommandType::FireMission, .squad = 0, .target = p});
    w.step();
    GuidedRun run;
    run.point = w.squads()[0].missionPoint;
    run.tube = w.soldierPosition(w.squads()[0].leader);
    run.props = w.propCount();
    bool launched = false, done = false;
    for (int k = 0; k < 6000 && !done; ++k) {
        w.step();
        for (const CombatEvent& e : w.events()) {
            if (e.type == CombatEventType::RoundLaunched && !launched) {
                launched = true; // nobody moves: the state after the launch step is the state it read
                run.observed = WorldTestAccess::observed(w, 0, p);
                run.spread = w.missionSpread(0);
                if (!watchers.empty()) {
                    for (const std::uint32_t m : w.squads()[1].members)
                        if (w.soldierHp(m) > 0) {
                            run.watcher = w.soldierPosition(m);
                            break;
                        }
                    const CellXY a = cellOf(run.watcher), b = cellOf(p);
                    run.sight = WorldTestAccess::sight(w, a, b);
                    run.smokeTerm = WorldTestAccess::smokeSight(w, a, b) - losOpacity(&g, *data.combat, a, b);
                }
            }
            if (e.type == CombatEventType::Impact && e.indirect) run.impacts.push_back(e.at);
            done = done || e.type == CombatEventType::FireMissionComplete;
        }
    }
    // Rounds still in flight after the last launch.
    for (int k = 0; k < 400 && !w.roundsInFlight().empty(); ++k) {
        w.step();
        for (const CombatEvent& e : w.events())
            if (e.type == CombatEventType::Impact && e.indirect) run.impacts.push_back(e.at);
    }
    REQUIRE(done);
    return run;
}

// indirect-fire.md 4: I = P + u x tri(s) + v x tri(s x deflection_ratio), u along the line of fire. A tri(s)
// draw is strictly inside -s..s, but projecting I back onto u and v rounds: 1 mm of slack, far below the 4 m
// and 60 m spreads the checks tell apart.
constexpr Scalar kScatterSlackM = Scalar(0.001);

bool withinScatter(const GuidedRun& run, Vec2 i, Scalar s, Scalar deflectionRatio) {
    const Vec2 d = run.point - run.tube;
    const Vec2 u = d * (Scalar(1) / length(d));
    const Vec2 v{-u.y, u.x};
    const Vec2 off = i - run.point;
    const Scalar along = off.x * u.x + off.y * u.y, across = off.x * v.x + off.y * v.y;
    return std::abs(along) <= s + kScatterSlackM && std::abs(across) <= s * deflectionRatio + kScatterSlackM;
}

} // namespace

TEST_CASE("optics: #1206 a guided mission aimed into bare shed cells' far row is blind, not homing on the "
          "watchers") {
    const DataTables& data = tables();
    const HeWeaponRule* rule = nullptr;
    for (const HeWeaponRule& r : data.combat->he.weapons)
        if (r.weapon == "mortar_120_guided") rule = &r;
    REQUIRE(rule);
    REQUIRE(rule->adjustRounds == 0);
    const Scalar ratio = data.combat->he.deflectionRatio;
    REQUIRE(!data.combat->featureSight(Feature::Shed).peek); // props.md 2.1: a shed is opaque, no peek
    REQUIRE(data.combat->featureSight(Feature::Shed).opacity >= Scalar(1));

    // garage_e1 is cells x 265-267, y 228-229. Its centre (533, 458), the capture's aim point, lies on the
    // line between the two rows and floors into the north (far) row: cell (266, 229).
    const Vec2 centre{533, 458};
    REQUIRE(cellOf(centre) == CellXY{266, 229});
    const auto garage = polygonCells(kGarageE1, 320);
    REQUIRE(garage.size() == 6);

    // The capture's runs on #1206's grid: the garage is bare Feature::Shed cells with no map entry, which own
    // nothing (indirect-fire.md 1.1), so the shed's near row still hides its far row. With the garage as a
    // map entry (the real map) the far row is observed: T-HE-12 below.
    // The capture: the watching squad 23 m (run 1) or 17 m (run 2) south of P, on the tube's side.
    const GuidedRun far23 = guidedAtGarage(data, centre, {{533, 435}});
    const GuidedRun far17 = guidedAtGarage(data, centre, {{533, 441}});
    for (const GuidedRun* run : {&far23, &far17}) {
        CHECK(run->point == centre); // the order keeps the ground point: nothing resolves it to a unit
        // From the south the ray to (266, 229) crosses the garage's south row (266, 228): opacity 1, so
        // nobody observes P and the guided round has spread_first_m (60), not spread_final_m (4).
        CHECK_FALSE(run->observed);
        CHECK(run->spread == rule->spreadFirstM);
        REQUIRE(run->impacts.size() == std::size_t(rule->missionRounds));
        for (const Vec2 i : run->impacts)
            CHECK(withinScatter(*run, i, rule->spreadFirstM, ratio));
    }
    // Not homing: the first round, drawn before any blast draws, lands on the same point wherever the
    // squad stands (the capture logged (504.8, 442.2) in both runs, on the same tick), also 150 m away from
    // the garage. (A run with no squad at all lands elsewhere: the spawn jitter draws two RNG units a man.)
    CHECK(far23.impacts.front() == far17.impacts.front());
    const GuidedRun away = guidedAtGarage(data, centre, {{383, 458}});
    CHECK(away.impacts.front() == far23.impacts.front());
    // ...and the blind spread is the whole story: at least one round of the capture's mission falls outside
    // the 4 m a lased round keeps to.
    bool wide = false;
    for (const Vec2 i : far23.impacts)
        wide = wide || !withinScatter(far23, i, rule->spreadFinalM, ratio);
    CHECK(wide);

    // Control 1: aim at the garage's south (near) row, (533, 457) in cell (266, 228): the watcher sees it,
    // and every round falls within the 4 m guided spread.
    const Vec2 near{533, 457};
    REQUIRE(cellOf(near) == CellXY{266, 228});
    const GuidedRun lased = guidedAtGarage(data, near, {{533, 438}});
    CHECK(lased.observed);
    CHECK(lased.spread == rule->spreadFinalM);
    REQUIRE(lased.impacts.size() == std::size_t(rule->missionRounds));
    for (const Vec2 i : lased.impacts)
        CHECK(withinScatter(lased, i, rule->spreadFinalM, ratio));

    // Control 2: the far row itself is observed by a second squad 20 m north of it: sight, not the shed, is
    // what makes a guided round blind.
    const GuidedRun twoSides = guidedAtGarage(data, centre, {{533, 438}, {533, 478}});
    CHECK(twoSides.observed);
    CHECK(twoSides.spread == rule->spreadFinalM);
    REQUIRE(twoSides.impacts.size() == std::size_t(rule->missionRounds));
    for (const Vec2 i : twoSides.impacts)
        CHECK(withinScatter(twoSides, i, rule->spreadFinalM, ratio));
}

namespace {

const HeWeaponRule& guidedRule(const DataTables& data) {
    const HeWeaponRule* rule = nullptr;
    for (const HeWeaponRule& r : data.combat->he.weapons)
        if (r.weapon == "mortar_120_guided") rule = &r;
    REQUIRE(rule);
    REQUIRE(rule->adjustRounds == 0);
    return *rule;
}

// The repository data without the destruction rules: no propAt_, so the observed check's owners come from
// propOwnerAt_ (indirect-fire.md 1.1 "Owners come from the map's entries alone").
const DataTables& noDestruction() {
    static const DataTables t = [] {
        DataTables out = tables();
        out.combat->destruction = {};
        return out;
    }();
    return t;
}

} // namespace

TEST_CASE("T-HE-12: a guided mission aimed into a shed prop's far row is observed by its watcher") {
    const DataTables& data = tables();
    const HeWeaponRule& rule = guidedRule(data);
    const Scalar ratio = data.combat->he.deflectionRatio;
    REQUIRE(data.combat->destruction.enabled); // the shed is one of the World's props (propAt_)
    const Vec2 centre{533, 458};
    REQUIRE(cellOf(centre) == CellXY{266, 229});
    const CellXY watcherCell{266, 217};
    REQUIRE(cellOf({533, 435}) == watcherCell);

    // (a) garage_e1 as its map entry: the near row (266, 228) is garage_e1's, so it adds nothing; every
    // guided round at spread_final_m, within the 4 m / 2 m box.
    const GarageSetup entry{.asProp = true};
    const GuidedRun far23 = guidedAtGarage(data, centre, {{533, 435}}, entry);
    const GuidedRun far17 = guidedAtGarage(data, centre, {{533, 441}}, entry);
    for (const GuidedRun* run : {&far23, &far17}) {
        CHECK(run->props == 1);
        CHECK(run->point == centre);
        CHECK(run->observed);
        CHECK(run->spread == rule.spreadFinalM);
        REQUIRE(run->impacts.size() == std::size_t(rule.missionRounds));
        for (const Vec2 i : run->impacts)
            CHECK(withinScatter(*run, i, rule.spreadFinalM, ratio));
    }
    // (d) Spotting's ray is unchanged: from the watcher's cell the garage's near row still hides cell(P).
    CHECK(cellOf(far23.watcher) == watcherCell);
    CHECK(far23.sight >= Scalar(1));

    // (b) and (c): one man at (533, 435), checked on the first launch tick. Isolation: alone, observed.
    const GarageSetup alone{.asProp = true, .oneMan = true};
    const GuidedRun one = guidedAtGarage(data, centre, {{533, 435}}, alone);
    CHECK(one.watcher == Vec2{533, 435});
    CHECK(one.observed);
    CHECK(one.spread == rule.spreadFinalM);
    CHECK(one.smokeTerm == Scalar(0));

    // (b) A second shed entry between them, cells x 265-267, y 224: its cell (266, 224) is not garage_e1's
    // and adds 1.0: blind.
    const std::vector<MapPoint> second = {{530, 448}, {536, 448}, {536, 450}, {530, 450}};
    REQUIRE(polygonCells(second, 320) == std::vector<CellXY>{{265, 224}, {266, 224}, {267, 224}});
    GarageSetup two = alone;
    two.more.push_back({.id = "shed_b", .type = Feature::Shed, .cells = polygonCells(second, 320)});
    const GuidedRun blocked = guidedAtGarage(data, centre, {{533, 435}}, two);
    CHECK(blocked.props == 2);
    CHECK(blocked.watcher == Vec2{533, 435});
    CHECK_FALSE(blocked.observed);
    CHECK(blocked.spread == rule.spreadFirstM);

    // (c) Smoke on garage_e1's near row, (266, 228): its term on the ray is at least 1, and it still blinds.
    GarageSetup smoked = alone;
    smoked.smokeOn = CellXY{266, 228};
    const GuidedRun hidden = guidedAtGarage(data, centre, {{533, 435}}, smoked);
    CHECK(hidden.watcher == Vec2{533, 435});
    CHECK(hidden.smokeTerm >= Scalar(1));
    CHECK_FALSE(hidden.observed);
    CHECK(hidden.spread == rule.spreadFirstM);
}

TEST_CASE("T-HE-12: owners come from the map's polygon entries without the destruction rules") {
    const DataTables& data = noDestruction();
    const HeWeaponRule& rule = guidedRule(data);
    const Vec2 centre{533, 458};
    const std::vector<CellXY> garage = polygonCells(kGarageE1, 320);

    // garage_e1 as a map entry, no destruction rules: no World props, yet the entry owns its cells.
    const GuidedRun owned = guidedAtGarage(data, centre, {{533, 435}}, {.asProp = true});
    CHECK(owned.props == 0);
    CHECK(owned.observed);
    CHECK(owned.spread == rule.spreadFinalM);
    // Isolation: the same cells with no entry own nothing.
    const GuidedRun bare = guidedAtGarage(data, centre, {{533, 435}});
    CHECK_FALSE(bare.observed);
    CHECK(bare.spread == rule.spreadFirstM);

    // Fences are lines and own nothing: a fence entry over the bare shed cells leaves the far row blind.
    GarageSetup fenced;
    fenced.more.push_back({.id = "fence", .type = Feature::Fence, .cells = garage});
    CHECK_FALSE(guidedAtGarage(data, centre, {{533, 435}}, fenced).observed);

    // A cell two entries claim is the lower entry's: garage_e1 first, then an entry claiming only cell(P).
    // F(P) is garage_e1, which also owns the near row: observed. Were it the later entry, the near row would
    // be another owner's and add 1.0.
    GarageSetup claimed{.asProp = true};
    claimed.more.push_back({.id = "later", .type = Feature::Shed, .cells = {{266, 229}}});
    CHECK(guidedAtGarage(data, centre, {{533, 435}}, claimed).observed);
    GarageSetup laterFirst;
    laterFirst.more.push_back({.id = "later", .type = Feature::Shed, .cells = {{266, 229}}});
    laterFirst.more.push_back({.id = "garage_e1", .type = Feature::Shed, .cells = garage});
    CHECK_FALSE(guidedAtGarage(data, centre, {{533, 435}}, laterFirst).observed);
}
