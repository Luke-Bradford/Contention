// Weather S-WX1 (#938; docs/design/weather.md 2.1, 2.3, 3, 4): the presets and the scenario block, the
// schedule, the LOS term k(t) x L in World::sightOpacity, smoke life x ms(t), the read API. T-WX-1 to 7 are
// the design's acceptance tests (12); the cases marked "(not in the design's list)" pin rules the list does
// not reach. Open 256 x 128 grid unless stated; the rules are the repository's combat_rules.json; positions
// are cell centres (cell (x, y) has centre (2x + 1, 2y + 1) m). "Soldier" = infantry with 1,000 hp.

#include <doctest/doctest.h>

#include <cmath>
#include <cstdint>
#include <fstream>
#include <limits>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <string_view>
#include <tuple>
#include <utility>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/weather.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "rifle_556,Test Rifle,small_arms,400,60,0.35,0.08,0,0,0,1\n"                 // 0: suppression 0
    "atgm_command,LT-3 wire-guided light ATGM,atgm,2000,2,0.80,0.65,8,0,24,8\n"; // 1: a missiles row

const char* kUnits = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                     "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
                     "watcher,a,Watcher,infantry,rifle,1,1000,6,5,0,0,0,0,,1,x,foot\n"          // 0: unarmed
                     "rifle1,a,Rifleman,infantry,rifle,1,1000,6,5,0,0,0,0,rifle_556,1,x,foot\n" // 1
                     "cmd,a,Lt3,infantry,at,1,1000000,6,5,0,0,0,0,atgm_command,1,x,foot\n"      // 2
                     "mbt,a,Tank,mbt,mbt,1,1000000,60,40,24,8,4,2,,1,x,tracked\n";              // 3: unarmed

enum : std::uint32_t { Watcher, Rifle1, Cmd, Mbt };

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

DataLoadResult load(const std::string& rules) {
    DataLoadResult out;
    parseTestFormations(out);
    parseWeaponsCsv(kWeapons, "w", out);
    parseUnitsCsv(kUnits, "u", out);
    parseTestMobility(out);
    parseCombatRulesJson(rules, "combat_rules.json", out);
    return out;
}

const DataTables& tables() {
    static const DataLoadResult r = load(repoCombatRules());
    REQUIRE(r.ok());
    return r.tables;
}

// The repository's combat_rules.json with `from` replaced by `to` (exactly once).
std::string rulesWith(const std::string& from, const std::string& to) {
    std::string s = repoCombatRules();
    const auto at = s.find(from);
    REQUIRE(at != std::string::npos);
    REQUIRE(s.find(from, at + 1) == std::string::npos);
    return s.replace(at, from.size(), to);
}

bool rulesFail(const std::string& rules, const std::string& message) {
    const DataLoadResult r = load(rules);
    if (r.ok()) return false;
    for (const std::string& e : r.errors)
        if (e.find(message) != std::string::npos) return true;
    for (const std::string& e : r.errors)
        MESSAGE(e);
    return false;
}

WeatherConfig preset(std::string_view name) {
    const auto c = weatherFromPreset(tables().combat->weather, name);
    REQUIRE(c);
    return *c;
}

// A minimal scenario (one side, one watcher) with `weather` as its weather block ("" = none).
ScenarioLoadResult scenarioWith(const std::string& weather) {
    std::string text = R"({"version": 1, "id": "wx", "map": "m", "sides": [{"player": 0, "faction": "a",
        "start_zone": [[0, 0], [10, 0], [10, 10]]}], "forces": [{"player": 0, "unit": "watcher", "at": [5, 5]}])";
    if (!weather.empty()) text += R"(, "weather": )" + weather;
    text += "}";
    return parseScenarioJson(text, "scenario_wx.json", tables());
}

bool scenarioFails(const std::string& weather, const std::string& message) {
    const ScenarioLoadResult r = scenarioWith(weather);
    if (r.ok()) return false;
    for (const std::string& e : r.errors)
        if (e.find(message) != std::string::npos) return true;
    for (const std::string& e : r.errors)
        MESSAGE(e);
    return false;
}

// T-WX-4's schedule, through the scenario loader.
const WeatherConfig& schedule4() {
    static const ScenarioLoadResult r = scenarioWith(
        R"({"start": "mist", "changes": [{"at_s": 10, "to": "fog", "over_s": 10}, {"at_s": 30, "to": "clear", "over_s": 0}]})");
    REQUIRE(r.ok());
    REQUIRE(r.scenario->weather);
    return *r.scenario->weather;
}

// Open ground; `forest`: T-LOS-1's band of forest on cells x 60..79 (set before a World is built on it: the
// World takes the destruction cell states from the grid it is given).
GameplayGrid openGrid(bool forest = false) {
    auto g = GameplayGrid::create(256, 128);
    REQUIRE(g);
    if (forest)
        for (std::uint32_t x = 60; x <= 79; ++x)
            for (std::uint32_t y = 0; y < 128; ++y)
                g->setTerrain(x, y, TerrainClass::Forest);
    g->rebuildCosts(openRules());
    return *g;
}

Vec2 cell(std::uint32_t x, std::uint32_t y) {
    return GameplayGrid::cellCentre(x, y);
}

// A World on its own grid with an optional schedule (the World keeps pointers to both). Squads are one man
// each: soldier index = squad index = spawn order.
struct Field {
    std::optional<GameplayGrid> grid;
    std::optional<WeatherConfig> weather;
    World w;
    explicit Field(std::optional<WeatherConfig> wx = std::nullopt, bool withGrid = true,
                   std::uint64_t seed = 1, bool forest = false)
        : grid(withGrid ? std::optional<GameplayGrid>(openGrid(forest)) : std::nullopt),
          weather(std::move(wx)), w(WorldConfig{.seed = seed,
                                                .data = &tables(),
                                                .grid = grid ? &*grid : nullptr,
                                                .weather = weather ? &*weather : nullptr}) {}

    // A one-man squad of `unitType` for player p exactly at `at`, on hold fire, after one step.
    std::uint32_t spawn(PlayerId p, Vec2 at, std::uint32_t unitType) {
        const auto i = static_cast<std::uint32_t>(w.soldierCount());
        w.submit({.tick = w.tick(),
                  .player = p,
                  .type = CommandType::SpawnSquad,
                  .target = at,
                  .unitType = unitType});
        w.submit({.tick = w.tick(),
                  .player = p,
                  .type = CommandType::SetFireMode,
                  .squad = i,
                  .fireMode = FireMode::HoldFire});
        w.step();
        REQUIRE(w.soldierCount() == i + 1);
        WorldTestAccess::place(w, i, at);
        if (unitType == Mbt) WorldTestAccess::setSmokeCharges(w, i, 0); // no reflex screens a warned tank
        return i;
    }
    void runTo(Tick t) {
        while (w.tick() < t)
            w.step();
    }
    Scalar sight(CellXY a, CellXY b) const { return WorldTestAccess::sight(w, a, b); }
};

bool shotBy(const World& w, std::uint32_t shooter) {
    for (const auto& e : w.events())
        if (e.type == CombatEventType::Shot && e.shooter == shooter) return true;
    return false;
}

} // namespace

// ---- Data (2.1) ----------------------------------------------------------------------------------------

TEST_CASE("weather: the repository presets load with the designed numbers and join the content hash") {
    const WeatherRules& wr = tables().combat->weather;
    REQUIRE(wr.presets.size() == 7);
    const struct {
        const char* name;
        Scalar sight, ms, md;
    } expected[] = {{"clear", 0, 1, 1},
                    {"haze", 2000, 1, 1},
                    {"mist", 1000, 1.25f, 1},
                    {"fog", 300, 1.5f, 1},
                    {"dense_fog", 120, 1.5f, 1},
                    {"rain", 2000, 0.8f, 0.5f},
                    {"heavy_rain", 600, 0.6f, 0.25f}};
    for (std::size_t k = 0; k < 7; ++k) {
        CAPTURE(k);
        const WeatherPreset& p = wr.presets[k];
        CHECK(p.name == expected[k].name);
        CHECK(p.sightM == expected[k].sight);
        CHECK(p.smokeLifeMult == expected[k].ms);
        CHECK(p.dustLifeMult == expected[k].md);
    }
    CHECK(wr.preset("fog") == &wr.presets[3]);
    CHECK(wr.preset("fogg") == nullptr);
    // 3.2: k = 1 / sight_m, 0 without sight_m.
    CHECK(weatherPresetValues(wr.presets[0]) == WeatherValues{0, 1, 1});
    CHECK(weatherPresetValues(wr.presets[3]).k == Scalar(1) / Scalar(300));

    // In the content hash only when present: the file without the block loads with no presets and another
    // hash; any preset number moves it.
    const std::string rules = repoCombatRules();
    const auto from = rules.find("\"weather\": {");
    const auto to = rules.find("\"blast_dust\": {");
    REQUIRE(from != std::string::npos);
    REQUIRE(to > from);
    const DataLoadResult without = load(rules.substr(0, from) + rules.substr(to));
    REQUIRE(without.ok());
    CHECK(without.tables.combat->weather.presets.empty());
    CHECK(without.tables.contentHash() != tables().contentHash());
    for (const auto& [a, b] : {std::pair{"\"sight_m\": 300", "\"sight_m\": 301"},
                               std::pair{"\"fog\": {\"sight_m\": 300, \"smoke_life_mult\": 1.5",
                                         "\"fog\": {\"sight_m\": 300, \"smoke_life_mult\": 1.6"},
                               std::pair{"\"heavy_rain\": {\"sight_m\": 600, \"smoke_life_mult\": 0.6, "
                                         "\"dust_life_mult\": 0.25",
                                         "\"heavy_rain\": {\"sight_m\": 600, \"smoke_life_mult\": 0.6, "
                                         "\"dust_life_mult\": 0.3"},
                               std::pair{"\"haze\":", "\"hazy\":"}}) {
        CAPTURE(b);
        const DataLoadResult r = load(rulesWith(a, b));
        REQUIRE(r.ok());
        CHECK(r.tables.contentHash() != tables().contentHash());
    }
}

TEST_CASE("T-WX-6: preset load errors (and the range ends that load)") {
    const std::string fog = R"("fog": {"sight_m": 300, "smoke_life_mult": 1.5, "dust_life_mult": 1.0})";
    const auto fogWith = [&](const std::string& row) { return rulesWith(fog, R"("fog": )" + row); };
    CHECK(rulesFail(fogWith(R"({"sight_m": 49, "smoke_life_mult": 1.5, "dust_life_mult": 1.0})"),
                    "weather.presets.fog.sight_m: must be between 50 and 20000"));
    CHECK(rulesFail(fogWith(R"({"sight_m": 20001, "smoke_life_mult": 1.5, "dust_life_mult": 1.0})"),
                    "weather.presets.fog.sight_m"));
    CHECK(rulesFail(fogWith(R"({"sight_m": 300, "smoke_life_mult": 0.2, "dust_life_mult": 1.0})"),
                    "weather.presets.fog.smoke_life_mult: must be between 0.25 and 4"));
    CHECK(rulesFail(fogWith(R"({"sight_m": 300, "smoke_life_mult": 1.5, "dust_life_mult": 4.01})"),
                    "weather.presets.fog.dust_life_mult: must be between 0.25 and 4"));
    CHECK(rulesFail(fogWith(R"({"sight_m": 300, "smoke_life_mult": 1.5, "dust_life_mult": 1.0, "wind": 1})"),
                    "weather.presets.fog: unknown key 'wind'"));
    CHECK(rulesFail(fogWith(R"({"sight_m": 300, "dust_life_mult": 1.0})"),
                    "weather.presets.fog: missing 'smoke_life_mult'"));
    CHECK(rulesFail(fogWith(R"(3)"), "weather.presets.fog: must be an object"));
    CHECK(rulesFail(rulesWith(R"("dense_fog":)", R"("Dense_fog":)"),
                    "weather.presets.Dense_fog: name must match"));
    CHECK(
        rulesFail(rulesWith(R"("presets": {)", R"("rain": 1, "presets": {)"), "weather: unknown key 'rain'"));
    // The ends of each range load.
    for (const std::string row : {R"({"sight_m": 50, "smoke_life_mult": 0.25, "dust_life_mult": 4})",
                                  R"({"sight_m": 20000, "smoke_life_mult": 4, "dust_life_mult": 0.25})",
                                  R"({"smoke_life_mult": 1, "dust_life_mult": 1})"}) {
        CAPTURE(row);
        CHECK(load(fogWith(row)).ok());
    }
}

// ---- The scenario block (2.3) --------------------------------------------------------------------------

TEST_CASE("T-WX-6: scenario weather load errors") {
    CHECK(scenarioWith("").ok());
    CHECK_FALSE(scenarioWith("").scenario->weather);
    CHECK(scenarioFails(R"({"start": "fogg"})",
                        "weather.start: 'fogg' is not a combat_rules.json weather.presets key"));
    CHECK(scenarioFails(R"({"start": "fog", "changes": [{"at_s": 10, "to": "drizzle", "over_s": 0}]})",
                        "weather.changes[0].to: 'drizzle' is not"));
    CHECK(scenarioFails(
        R"({"start": "fog", "changes": [{"at_s": 10, "to": "mist", "over_s": 30}, {"at_s": 30, "to": "clear", "over_s": 0}]})",
        "weather.changes[1].at_s: starts before the change before it has finished"));
    CHECK(scenarioFails(R"({"start": "fog", "changes": [{"at_s": 10, "to": "mist", "over_s": -1}]})",
                        "weather.changes[0].over_s: must be a number from 0"));
    CHECK(scenarioFails(R"({"start": "fog", "changes": [{"at_s": -0.5, "to": "mist", "over_s": 1}]})",
                        "weather.changes[0].at_s: must be a number from 0"));
    CHECK(scenarioFails(R"({"start": "fog", "changes": [{"at_s": "10", "to": "mist", "over_s": 1}]})",
                        "weather.changes[0].at_s: must be a number"));
    CHECK(scenarioFails(R"({"start": "fog", "changes": [{"at_s": 10000001, "to": "mist", "over_s": 1}]})",
                        "weather.changes[0].at_s: must be a number from 0 to 10000000"));
    std::string seventeen = R"({"start": "fog", "changes": [)";
    for (int k = 0; k < 17; ++k)
        seventeen += (k ? "," : "") + std::string(R"({"at_s": )") + std::to_string(k * 10) +
                     R"(, "to": "mist", "over_s": 0})";
    CHECK(scenarioFails(seventeen + "]}", "weather.changes: has more than 16 changes"));
    CHECK(scenarioFails(R"({"start": "fog", "wind": 3})", "weather: unknown key 'wind'"));
    CHECK(scenarioFails(R"({"start": "fog", "changes": [{"at_s": 1, "to": "mist", "over_s": 0, "x": 1}]})",
                        "weather.changes[0]: unknown key 'x'"));
    CHECK(scenarioFails(R"({"changes": []})", "weather: missing 'start'"));
    CHECK(scenarioFails(R"("fog")", "weather: must be an object"));
    CHECK(scenarioFails(R"({"start": "fog", "changes": {}})", "weather.changes: must be an array"));
    CHECK(scenarioFails(R"({"start": "fog", "changes": [3]})", "weather.changes[0]: must be an object"));
    // The order rule compares each change with the one just before it (not in the design's list): judged when
    // that change's times parsed (its `to` may be bad), skipped when they did not.
    const auto orderErrors = [](const std::string& weather) {
        const ScenarioLoadResult r = scenarioWith(weather);
        int n = 0;
        for (const std::string& e : r.errors)
            n += e.find("starts before the change before it has finished") != std::string::npos ? 1 : 0;
        return n;
    };
    CHECK(orderErrors(R"({"start": "fog", "changes": [{"at_s": 0, "to": "fog", "over_s": 100},
        {"at_s": 100, "to": "zzz", "over_s": 0}, {"at_s": 50, "to": "mist", "over_s": 0}]})") == 1);
    CHECK(orderErrors(R"({"start": "fog", "changes": [{"at_s": 0, "to": "fog", "over_s": 100},
        {"at_s": "x", "to": "mist", "over_s": 0}, {"at_s": 50, "to": "mist", "over_s": 0}]})") == 0);
    CHECK(orderErrors(R"({"start": "fog", "changes": [{"at_s": 0, "to": "fog", "over_s": 100}, 3,
        {"at_s": 50, "to": "mist", "over_s": 0}]})") == 0);
    CHECK(orderErrors(R"({"start": "fog", "changes": [{"at_s": 0, "to": "fog", "over_s": 100},
        {"at_s": 50, "to": "mist", "over_s": 0}]})") == 1);
    // The same rule in ticks (PR #1086): the seconds hold (0.025 + 0.025 = 0.05) but the rounded ticks
    // overlap (1 + 1 > 1). Reported once, and not as well when the seconds rule already fired.
    CHECK(scenarioFails(
        R"({"start": "fog", "changes": [{"at_s": 0.025, "to": "fog", "over_s": 0.025},
        {"at_s": 0.05, "to": "mist", "over_s": 0}]})",
        "weather.changes[1].at_s: starts at tick 1, before the change before it has finished at tick 2"));
    const auto tickErrors = [](const std::string& weather) {
        const ScenarioLoadResult r = scenarioWith(weather);
        int n = 0;
        for (const std::string& e : r.errors)
            n += e.find("before the change before it has finished at tick") != std::string::npos ? 1 : 0;
        return n;
    };
    CHECK(tickErrors(R"({"start": "fog", "changes": [{"at_s": 0.025, "to": "fog", "over_s": 0.025},
        {"at_s": 0.05, "to": "mist", "over_s": 0}]})") == 1);
    CHECK(tickErrors(R"({"start": "fog", "changes": [{"at_s": 0, "to": "fog", "over_s": 100},
        {"at_s": 50, "to": "mist", "over_s": 0}]})") == 0);
    CHECK(tickErrors(R"({"start": "fog", "changes": [{"at_s": 0.025, "to": "fog", "over_s": 0.025}, 3,
        {"at_s": 0.05, "to": "mist", "over_s": 0}]})") == 0);

    // Loads (not in the design's list): 16 changes; a change that starts as the one before ends (equal is
    // allowed); no changes; fractions of a second round to whole ticks, halves away from zero.
    std::string sixteen = R"({"start": "fog", "changes": [)";
    for (int k = 0; k < 16; ++k)
        sixteen += (k ? "," : "") + std::string(R"({"at_s": )") + std::to_string(k * 10) +
                   R"(, "to": "mist", "over_s": 10})";
    const ScenarioLoadResult s16 = scenarioWith(sixteen + "]}");
    REQUIRE(s16.ok());
    CHECK(s16.scenario->weather->changes.size() == 16);
    const ScenarioLoadResult s0 = scenarioWith(R"({"start": "clear", "changes": []})");
    REQUIRE(s0.ok());
    CHECK(s0.scenario->weather->start == "clear");
    CHECK(s0.scenario->weather->changes.empty());
    const ScenarioLoadResult sf = scenarioWith(R"({"start": "clear", "changes": [{"at_s": 0.125, "to": "fog",
        "over_s": 2.5}, {"at_s": 2.625, "to": "mist", "over_s": 0}]})");
    REQUIRE(sf.ok());
    REQUIRE(sf.scenario->weather->changes.size() == 2);
    CHECK(sf.scenario->weather->changes[0].at == 3); // round(2.5)
    CHECK(sf.scenario->weather->changes[0].over == 50);
    CHECK(sf.scenario->weather->changes[1].at == 53); // round(52.5)

    // A data set without presets: no scenario can name one.
    const std::string rules = repoCombatRules();
    const DataLoadResult bare =
        load(rules.substr(0, rules.find("\"weather\": {")) + rules.substr(rules.find("\"blast_dust\": {")));
    REQUIRE(bare.ok());
    const ScenarioLoadResult none = parseScenarioJson(
        R"({"version": 1, "id": "wx", "map": "m", "sides": [{"player": 0, "faction": "a", "start_zone": [[0, 0], [10, 0],
        [10, 10]]}], "forces": [{"player": 0, "unit": "watcher", "at": [5, 5]}], "weather": {"start": "clear"}})",
        "scenario_wx.json", bare.tables);
    CHECK_FALSE(none.ok());
}

// ---- The schedule (3) ----------------------------------------------------------------------------------

TEST_CASE("T-WX-4: the schedule's values, preset name and next change") {
    const WeatherConfig& c = schedule4();
    REQUIRE(c.changes.size() == 2);
    CHECK(c.changes[0].at == 200);
    CHECK(c.changes[0].over == 200);
    CHECK(c.changes[1].at == 600);
    CHECK(c.changes[1].over == 0);
    const auto k = [&](Tick t) { return weatherAt(c, t).k; };
    for (const Tick t : {0u, 199u, 200u})
        CHECK(k(t) == doctest::Approx(0.001).epsilon(1e-6));
    CHECK(std::abs(k(300) - 0.0021667) < 1e-6);
    CHECK(std::abs(k(399) - 0.0033217) < 1e-6); // 0.001 + 0.0023333 x 199 / 200
    CHECK(std::abs(k(400) - 1.0 / 300) < 1e-6);
    CHECK(std::abs(k(599) - 1.0 / 300) < 1e-6);
    CHECK(k(600) == 0);
    CHECK(k(100000) == 0);
    CHECK(std::abs(weatherAt(c, 300).ms - 1.375) < 1e-6);
    CHECK(weatherAt(c, 600).ms == 1);
    CHECK(weatherAt(c, 300).md == 1); // mist and fog both 1
    // The start's numbers exactly, until the first change starts.
    CHECK(weatherAt(c, 199) == c.startValues);

    CHECK(weatherPresetAt(c, 199) == "mist");
    CHECK(weatherPresetAt(c, 200) == "fog");
    CHECK(weatherPresetAt(c, 599) == "fog");
    CHECK(weatherPresetAt(c, 600) == "clear");
    const WeatherChange* n0 = nextWeatherChange(c, 0);
    REQUIRE(n0);
    CHECK(n0->to == "fog");
    CHECK(n0->at == 200);
    CHECK(n0->over == 200);
    const WeatherChange* n400 = nextWeatherChange(c, 400);
    REQUIRE(n400);
    CHECK(n400->to == "clear");
    CHECK(n400->at == 600);
    CHECK(n400->over == 0);
    CHECK(nextWeatherChange(c, 200) == n400); // a change that has started is not "next"
    CHECK(nextWeatherChange(c, 600) == nullptr);

    // The read API at the World's tick.
    Field f(c, false);
    WeatherNow now = f.w.weather();
    CHECK(now.present);
    CHECK(now.k == weatherAt(c, 0).k);
    REQUIRE(now.sightM);
    CHECK(*now.sightM == doctest::Approx(1000).epsilon(1e-6));
    CHECK(now.preset == "mist");
    REQUIRE(now.next);
    CHECK(now.next->to == "fog");
    CHECK(now.next->at == 200);
    CHECK(now.next->over == 200);
    f.runTo(300);
    now = f.w.weather();
    CHECK(now.k == weatherAt(c, 300).k);
    CHECK(now.ms == weatherAt(c, 300).ms);
    CHECK(now.md == 1);
    CHECK(*now.sightM == doctest::Approx(1 / weatherAt(c, 300).k).epsilon(1e-6)); // about 462 m
    CHECK(now.preset == "fog");
    CHECK(now.next->to == "clear");
    f.runTo(600);
    now = f.w.weather();
    CHECK(now.k == 0);
    CHECK_FALSE(now.sightM);
    CHECK(now.preset == "clear");
    CHECK_FALSE(now.next);

    // Without a schedule.
    Field none(std::nullopt, false);
    now = none.w.weather();
    CHECK_FALSE(now.present);
    CHECK(now.k == 0);
    CHECK(now.ms == 1);
    CHECK(now.md == 1);
    CHECK_FALSE(now.sightM);
    CHECK(now.preset.empty());
    CHECK_FALSE(now.next);
}

TEST_CASE("weather: each number is lerped from the value before the change (not in the design's list)") {
    // rain (k 1/2000, ms 0.8, md 0.5) -> heavy_rain (1/600, 0.6, 0.25) over 100 ticks from tick 50, then
    // heavy_rain -> clear over 100 ticks from 150: md is lerped too, and the second change starts from the
    // first one's value.
    const ScenarioLoadResult r = scenarioWith(
        R"({"start": "rain", "changes": [{"at_s": 2.5, "to": "heavy_rain", "over_s": 5}, {"at_s": 7.5, "to": "clear", "over_s": 5}]})");
    REQUIRE(r.ok());
    const WeatherConfig& c = *r.scenario->weather;
    const WeatherValues mid = weatherAt(c, 75);
    CHECK(std::abs(mid.k - (Scalar(1) / 2000 + (Scalar(1) / 600 - Scalar(1) / 2000) * 25 / 100)) < 1e-7);
    CHECK(std::abs(mid.ms - 0.75) < 1e-6);
    CHECK(std::abs(mid.md - 0.4375) < 1e-6);
    const WeatherValues second = weatherAt(c, 200); // half way from heavy_rain to clear
    CHECK(std::abs(second.k - Scalar(1) / 1200) < 1e-7);
    CHECK(std::abs(second.ms - 0.8) < 1e-6);
    CHECK(std::abs(second.md - 0.625) < 1e-6);
    CHECK(weatherAt(c, 250) == WeatherValues{0, 1, 1});
    // A change of length 0 is done at T (no division).
    const WeatherConfig& c4 = schedule4();
    CHECK(weatherAt(c4, 600).k == 0);
}

// ---- The LOS term (4.1) --------------------------------------------------------------------------------

TEST_CASE("T-WX-1: the weather term in the line of sight") {
    const CellXY a{10, 50}, b{110, 50}; // L = 200 m
    Field none;
    CHECK(none.sight(a, b) == 0);
    Field fog(preset("fog"));
    CHECK(fog.sight(a, b) == doctest::Approx(200.0 / 300).epsilon(1e-4));
    CHECK(fog.sight(a, b) < 1);
    CHECK(fog.sight(a, b) == fog.sight(b, a)); // the same bits both ways
    CHECK(fog.sight(a, a) == 0);
    const CellXY diag{70, 102}; // off the row: L = 2 sqrt(60^2 + 52^2)
    CHECK(fog.sight(a, diag) == fog.sight(diag, a));
    CHECK(fog.sight(a, diag) == doctest::Approx(2 * std::sqrt(60.0 * 60 + 52 * 52) / 300).epsilon(1e-5));
    Field dense(preset("dense_fog"));
    CHECK(dense.sight(a, b) == doctest::Approx(200.0 / 120).epsilon(1e-4));
    CHECK(dense.sight(a, b) >= 1);
    CHECK(dense.w.sightBlocked(a, b));
    CHECK_FALSE(fog.w.sightBlocked(a, b));
    Field clear(preset("clear"));
    CHECK(clear.sight(a, b) == 0);

    // On top of the built terms: T-LOS-1's forest band (0.8) under haze (2,000 m): 0.9; and the built bits
    // exactly under clear.
    Field forest(std::nullopt, true, 1, true), forestClear(preset("clear"), true, 1, true),
        haze(preset("haze"), true, 1, true);
    CHECK(forest.sight(a, b) == doctest::Approx(0.8).epsilon(1e-4));
    CHECK(forestClear.sight(a, b) == forest.sight(a, b));
    CHECK(haze.sight(a, b) == doctest::Approx(0.9).epsilon(1e-4));
    CHECK(haze.sight(a, b) == haze.sight(b, a));

    // Without a grid: the term alone.
    Field gridless(preset("fog"), false);
    CHECK(gridless.sight(a, b) == doctest::Approx(200.0 / 300).epsilon(1e-4));
    CHECK(gridless.sight(a, b) == fog.sight(a, b));
    Field gridlessNone(std::nullopt, false);
    CHECK(gridlessNone.sight(a, b) == 0);
}

TEST_CASE("weather: the term follows the schedule's tick; taking cover does not read it (not in the design's "
          "list)") {
    Field f(schedule4());
    const CellXY a{10, 50}, b{110, 50};
    CHECK(f.sight(a, b) == doctest::Approx(0.2).epsilon(1e-4)); // mist: 200 / 1,000
    f.runTo(400);
    CHECK(f.sight(a, b) == doctest::Approx(200.0 / 300).epsilon(1e-4));
    f.runTo(600);
    CHECK(f.sight(a, b) == 0);

    // formations.md 11: cover rank reads the grid-only walk. Open ground 150 m from Q in dense fog is still
    // open (rank 0), though nobody sees along that line.
    Field dense(preset("dense_fog"));
    const CellXY c{50, 50}, q{125, 50};
    CHECK(dense.sight(c, q) >= 1);
    CHECK(WorldTestAccess::coverRank(dense.w, c, q) == 0);
}

// ---- What reads it (4.2) -------------------------------------------------------------------------------

TEST_CASE("T-WX-2: spotting in fog") {
    // O at cell (0, 50), a stationary enemy T; both unarmed (they hold fire). Returns the first tick O's side
    // spots T within 200 ticks, or kNeverTick.
    const auto firstSpot = [](std::optional<WeatherConfig> wx, std::uint32_t tx, bool moveAt100) {
        Field f(std::move(wx));
        f.spawn(0, cell(0, 50), Watcher);  // soldier 0: O
        f.spawn(1, cell(tx, 50), Watcher); // soldier 1: T
        if (moveAt100)
            f.w.submit(
                {.tick = 100, .player = 1, .type = CommandType::Move, .squad = 1, .target = cell(10, 50)});
        while (f.w.tick() <= 200) {
            const Tick now = f.w.tick();
            f.w.step();
            if (f.w.spottedBy(0, 1)) return now;
        }
        return kNeverTick;
    };
    CHECK(firstSpot(std::nullopt, 80, false) <= 5);           // clear: R 240 >= 160
    CHECK(firstSpot(preset("clear"), 80, false) <= 5);        // the preset without sight_m: the same
    CHECK(firstSpot(preset("fog"), 80, false) == kNeverTick); // 240 x (1 - 160/300) = 112 < 160
    CHECK(firstSpot(preset("fog"), 50, false) <= 5);          // 240 x (1 - 100/300) = 160 >= 100
    // Isolation (posture): moving, R = 400 x (1 - L/300) >= 186.7 >= L: spotted at the first spotting tick
    // that sees it moving (105, as T-SPOT-1's 15), not before.
    const Tick moving = firstSpot(preset("fog"), 80, true);
    CHECK(moving == 105);
}

TEST_CASE("T-WX-3: the hit chance in fog, and no shot beyond sight_m") {
    // The built hit chance p of a shot at 150 m (a command missile keeps p from its launch:
    // vehicles.md 10.5), clear against fog: (1 - 150/300) = 0.5 of it.
    const auto launchP = [](std::optional<WeatherConfig> wx) -> std::optional<Scalar> {
        Field f(std::move(wx));
        f.spawn(0, cell(125, 50), Mbt); // 150 m east of the shooter
        const auto man = f.spawn(1, cell(50, 50), Cmd);
        f.w.submit({.tick = f.w.tick(),
                    .player = 1,
                    .type = CommandType::SetFireMode,
                    .squad = man,
                    .fireMode = FireMode::FireAtWill});
        for (int k = 0; k < 700; ++k) {
            f.w.step();
            if (shotBy(f.w, man)) {
                REQUIRE(f.w.missiles().size() == 1);
                return f.w.missiles()[0].hitChance;
            }
        }
        return std::nullopt;
    };
    const auto clear = launchP(std::nullopt);
    const auto fog = launchP(preset("fog"));
    REQUIRE(clear);
    REQUIRE(fog);
    CHECK(*clear > 0);
    CHECK(std::abs(*fog / *clear - 0.5) < 1e-6);
    CHECK(launchP(preset("clear")) == clear); // a preset without sight_m: the same bits
    // dense fog: 150 / 120 = 1.25: not engaged (combat.md 2.3), so no shot.
    CHECK_FALSE(launchP(preset("dense_fog")));
}

TEST_CASE("weather: an observed point needs opacity < 1, so fog hides what lies beyond sight_m (not in the "
          "design's list)") {
    // indirect-fire.md 1 / combat.md 2.6: within the observer's eye (400 m) and opacity < 1.
    const auto observedAt = [](std::optional<WeatherConfig> wx, std::uint32_t x) {
        Field f(std::move(wx));
        f.spawn(0, cell(0, 50), Watcher);
        return WorldTestAccess::observed(f.w, 0, cell(x, 50));
    };
    CHECK(observedAt(std::nullopt, 175)); // 350 m: within the eye
    CHECK_FALSE(observedAt(preset("fog"), 175));
    CHECK(observedAt(preset("fog"), 125));       // 250 m: opacity 0.833
    CHECK_FALSE(observedAt(preset("fog"), 151)); // 302 m: opacity 1.007
}

// ---- Smoke life (4.3) ----------------------------------------------------------------------------------

TEST_CASE("T-WX-5: smoke life under the weather") {
    struct Ticks {
        Tick life, fade, build;
    };
    // A Smoke order (T-SMK-5's set-up) at tick `at`; the grenade cloud's ticks.
    const auto grenade = [](std::optional<WeatherConfig> wx, Tick at = 1) {
        Field f(std::move(wx));
        const auto sq = f.spawn(0, {100, 100}, Rifle1);
        f.runTo(at);
        f.w.submit(
            {.tick = f.w.tick(), .player = 0, .type = CommandType::Smoke, .squad = sq, .target = {129, 100}});
        f.w.step();
        REQUIRE(WorldTestAccess::clouds(f.w).size() == 1);
        const SmokeCloud c = WorldTestAccess::clouds(f.w)[0];
        return Ticks{c.lifeTicks, c.fadeTicks, c.buildTicks};
    };
    const auto check = [](Ticks t, Tick life, Tick fade, Tick build) {
        CHECK(t.life == life);
        CHECK(t.fade == fade);
        CHECK(t.build == build);
    };
    check(grenade(std::nullopt), 1200, 300, 80);
    check(grenade(preset("clear")), 1200, 300, 80);
    check(grenade(preset("fog")), 1800, 450, 80);
    check(grenade(preset("heavy_rain")), 720, 180, 80);
    check(grenade(preset("mist")), 1500, 375, 80); // not in the design's list: 1.25
    // At tick 300 of T-WX-4's schedule (ms 1.375): round(15 x 1.375 x 20) = round(412.5) = 413.
    check(grenade(schedule4(), 300), 1650, 413, 80);

    // A cloud made in fog keeps its ticks after the schedule turns clear, and lives them.
    Field f(schedule4());
    const auto sq = f.spawn(0, {100, 100}, Rifle1);
    f.runTo(400); // fog, done
    f.w.submit({.tick = 400, .player = 0, .type = CommandType::Smoke, .squad = sq, .target = {129, 100}});
    f.w.step();
    REQUIRE(WorldTestAccess::clouds(f.w).size() == 1);
    CHECK(WorldTestAccess::clouds(f.w)[0].lifeTicks == 1800);
    const Tick start = WorldTestAccess::clouds(f.w)[0].startTick;
    f.runTo(700); // clear from 600
    CHECK(f.w.weather().ms == 1);
    CHECK(WorldTestAccess::clouds(f.w)[0].lifeTicks == 1800);
    CHECK(WorldTestAccess::clouds(f.w)[0].fadeTicks == 450);
    f.runTo(start + 1800 - 1);
    CHECK(f.w.smokeClouds().size() == 1);
    f.runTo(start + 1800 + 1);
    CHECK(f.w.smokeClouds().empty());

    // A smoke shell's cloud (addShellCloud) takes ms the same way (not in the design's list).
    const SmokeShellRule& shell = tables().combat->smoke.shells.at(0);
    for (const auto& [wx, mult] :
         {std::pair{std::optional<WeatherConfig>{}, Scalar(1)},
          std::pair{std::optional<WeatherConfig>{preset("fog")}, Scalar(1.5)},
          std::pair{std::optional<WeatherConfig>{preset("heavy_rain")}, Scalar(0.6)}}) {
        Field g(wx);
        g.w.step();
        WorldTestAccess::addShellCloud(g.w, 0, shell, {50, 50}, g.w.tick() + 1);
        REQUIRE(WorldTestAccess::clouds(g.w).size() == 1);
        const SmokeCloud c = WorldTestAccess::clouds(g.w)[0];
        CAPTURE(mult);
        CHECK(c.lifeTicks == Tick(std::lround(shell.lifeS * mult * 20)));
        CHECK(c.fadeTicks == Tick(std::lround(shell.fadeS * mult * 20)));
        CHECK(c.buildTicks == Tick(std::lround(shell.buildS * 20)));
    }
}

// ---- Hashes (8.2) --------------------------------------------------------------------------------------

namespace {

// A short fight: two riflemen 150 m apart on fire at will, one throws smoke at tick 40. Returns the events of
// every tick (type, shooter, target) and the final hash.
struct FightLog {
    std::vector<std::vector<std::tuple<CombatEventType, std::uint32_t, std::uint32_t>>> events;
    std::uint64_t hash = 0;
};
FightLog fight(std::optional<WeatherConfig> wx, std::uint64_t seed = 7) {
    Field f(std::move(wx), true, seed);
    const auto a = f.spawn(0, cell(50, 50), Rifle1);
    const auto b = f.spawn(1, cell(125, 50), Rifle1);
    for (const auto [p, s] : {std::pair{PlayerId(0), a}, std::pair{PlayerId(1), b}})
        f.w.submit({.tick = f.w.tick(),
                    .player = p,
                    .type = CommandType::SetFireMode,
                    .squad = s,
                    .fireMode = FireMode::FireAtWill});
    f.w.submit({.tick = 40, .player = 0, .type = CommandType::Smoke, .squad = a, .target = cell(60, 50)});
    FightLog out;
    for (int k = 0; k < 400; ++k) {
        f.w.step();
        auto& row = out.events.emplace_back();
        for (const auto& e : f.w.events())
            row.emplace_back(e.type, e.shooter, e.target);
    }
    out.hash = f.w.stateHash();
    return out;
}

} // namespace

TEST_CASE("T-WX-7: the schedule is hashed only when present, and a clear schedule changes no behaviour") {
    const FightLog none = fight(std::nullopt);
    const FightLog clear = fight(preset("clear"));
    const FightLog fog = fight(preset("fog"));
    std::size_t shots = 0;
    for (const auto& row : none.events)
        for (const auto& e : row)
            shots += std::get<0>(e) == CombatEventType::Shot;
    REQUIRE(shots > 0);
    CHECK(clear.events == none.events); // no behaviour
    CHECK(clear.hash != none.hash);     // but the config is present
    // The config's content is hashed, not only its presence: a change far after the run changes no behaviour
    // but the hash.
    const ScenarioLoadResult later =
        scenarioWith(R"({"start": "clear", "changes": [{"at_s": 1000, "to": "fog", "over_s": 0}]})");
    REQUIRE(later.ok());
    const FightLog clearThenFog = fight(*later.scenario->weather);
    CHECK(clearThenFog.events == none.events);
    CHECK(clearThenFog.hash != clear.hash);
    CHECK(fog.events != none.events);             // fog changes the fight (hit chance at 150 m halves)
    CHECK(fight(preset("fog")).hash == fog.hash); // the same replay, the same hash
    CHECK(fight(schedule4()).hash == fight(schedule4()).hash);
    CHECK(fight(schedule4()).hash != fog.hash);

    // Every number of the config is in its hash; the preset names are not.
    WeatherConfig base = schedule4();
    const std::uint64_t h = base.contentHash();
    const auto moved = [&](auto edit) {
        WeatherConfig c = base;
        edit(c);
        return c.contentHash() != h;
    };
    CHECK(moved([](WeatherConfig& c) { c.startValues.k += Scalar(1e-6); }));
    CHECK(moved([](WeatherConfig& c) { c.startValues.ms = 2; }));
    CHECK(moved([](WeatherConfig& c) { c.startValues.md = 2; }));
    CHECK(moved([](WeatherConfig& c) { c.changes[1].at += 1; }));
    CHECK(moved([](WeatherConfig& c) { c.changes[0].over += 1; }));
    CHECK(moved([](WeatherConfig& c) { c.changes[0].values.k = 0; }));
    CHECK(moved([](WeatherConfig& c) { c.changes[0].values.ms = 1; }));
    CHECK(moved([](WeatherConfig& c) { c.changes[1].values.md = 2; }));
    CHECK(moved([](WeatherConfig& c) { c.changes.pop_back(); }));
    CHECK_FALSE(moved([](WeatherConfig& c) {
        c.start = "other";
        c.changes[0].to = "other";
    }));
}

TEST_CASE("weather: a save loads only under the same schedule (not in the design's list)") {
    Field f(schedule4());
    f.spawn(0, cell(50, 50), Watcher);
    f.runTo(300);
    const std::vector<std::uint8_t> blob = f.w.saveSnapshot();
    const WeatherConfig same = schedule4();
    const auto loaded = World::loadSnapshot(
        blob, WorldConfig{.seed = 1, .data = &tables(), .grid = &*f.grid, .weather = &same});
    REQUIRE(loaded.has_value());
    CHECK(loaded->stateHash() == f.w.stateHash());
    CHECK(loaded->weather().k == f.w.weather().k);
    const WeatherConfig other = preset("fog");
    CHECK_FALSE(World::loadSnapshot(
                    blob, WorldConfig{.seed = 1, .data = &tables(), .grid = &*f.grid, .weather = &other})
                    .has_value());
    CHECK_FALSE(
        World::loadSnapshot(blob, WorldConfig{.seed = 1, .data = &tables(), .grid = &*f.grid}).has_value());
    // And a save made without weather does not load under one.
    Field g;
    g.spawn(0, cell(50, 50), Watcher);
    const std::vector<std::uint8_t> plain = g.w.saveSnapshot();
    CHECK(
        World::loadSnapshot(plain, WorldConfig{.seed = 1, .data = &tables(), .grid = &*g.grid}).has_value());
    CHECK_FALSE(World::loadSnapshot(
                    plain, WorldConfig{.seed = 1, .data = &tables(), .grid = &*g.grid, .weather = &same})
                    .has_value());
}

TEST_CASE("weather: worldConfigError refuses a schedule a loader could not make (not in the design's list)") {
    const auto error = [](const WeatherConfig& c) {
        return worldConfigError(WorldConfig{.seed = 1, .data = &tables(), .weather = &c});
    };
    CHECK(error(preset("fog")).empty());
    WeatherConfig c = preset("fog");
    c.startValues.k = -1;
    CHECK_FALSE(error(c).empty());
    c = preset("fog");
    c.startValues.ms = 0;
    CHECK_FALSE(error(c).empty());
    c = preset("fog");
    c.startValues.md = std::numeric_limits<Scalar>::infinity();
    CHECK_FALSE(error(c).empty());
    c = preset("fog");
    c.startValues.ms = std::numeric_limits<Scalar>::quiet_NaN();
    CHECK_FALSE(error(c).empty());
    c = preset("fog");
    c.changes.push_back(
        {.at = 10, .over = 0, .to = "x", .values = {.k = std::numeric_limits<Scalar>::infinity()}});
    CHECK_FALSE(error(c).empty());
    c = preset("fog");
    for (std::size_t k = 0; k < kMaxWeatherChanges; ++k)
        c.changes.push_back({.at = Tick(k), .over = 0, .to = "fog", .values = c.startValues});
    CHECK(error(c).empty());
    c.changes.push_back(c.changes.back());
    CHECK_FALSE(error(c).empty());
    // Changes in time order, each starting once the one before has finished (PR #1086); equal is allowed.
    c = preset("fog");
    c.changes = {{.at = 0, .over = 100, .to = "mist", .values = c.startValues},
                 {.at = 100, .over = 0, .to = "fog", .values = c.startValues}};
    CHECK(error(c).empty());
    c.changes[1].at = 99;
    CHECK(error(c) == "WorldConfig::weather: change 1 starts at tick 99, before change 0 has finished");
    c.changes[0].over = 0;
    CHECK(error(c).empty());
    c.changes[0].at = 200; // unsorted
    CHECK_FALSE(error(c).empty());
}
