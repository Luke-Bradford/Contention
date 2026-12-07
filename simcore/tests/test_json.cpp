// The small JSON reader (json.h) and loading data/combat_rules.json into DataTables::combat (#83).

#include <doctest/doctest.h>

#include <fstream>
#include <sstream>
#include <string>

#include "simcore/data.h"
#include "simcore/json.h"

using namespace simcore;

namespace {

std::optional<JsonValue> parse(std::string_view text) {
    std::string error;
    return parseJson(text, error);
}

std::string parseError(std::string_view text) {
    std::string error;
    CHECK_FALSE(parseJson(text, error));
    return error;
}

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    REQUIRE(in);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

DataLoadResult loadRules(const std::string& text) {
    DataLoadResult r;
    parseCombatRulesJson(text, "combat_rules.json", r);
    return r;
}

// Replace the first occurrence of `from` in the repository file (which must contain it).
std::string edited(std::string_view from, std::string_view to) {
    std::string text = repoCombatRules();
    const auto at = text.find(from);
    REQUIRE(at != std::string::npos);
    text.replace(at, from.size(), to);
    return text;
}

bool hasError(const DataLoadResult& r, std::string_view needle) {
    for (const auto& e : r.errors)
        if (e.find(needle) != std::string::npos) return true;
    return false;
}

} // namespace

TEST_CASE("json: values, nesting and key order") {
    const auto v = parse("\xEF\xBB\xBF { \"b\": [1, -2.5e3, true, false, null], \"a\": {\"x\": \"y\"} }");
    REQUIRE(v);
    REQUIRE(v->kind == JsonValue::Kind::Object);
    REQUIRE(v->members.size() == 2);
    CHECK(v->members[0].first == "b"); // file order, not sorted
    const JsonValue* b = v->find("b");
    REQUIRE(b);
    REQUIRE(b->items.size() == 5);
    CHECK(b->items[0].text == "1");
    CHECK(b->items[1].kind == JsonValue::Kind::Number);
    CHECK(b->items[1].text == "-2.5e3"); // numbers keep their source text
    CHECK(b->items[2].boolean);
    CHECK(b->items[3].kind == JsonValue::Kind::Bool);
    CHECK_FALSE(b->items[3].boolean);
    CHECK(b->items[4].kind == JsonValue::Kind::Null);
    CHECK(v->find("a")->find("x")->text == "y");
    CHECK(v->find("missing") == nullptr);
    CHECK(b->find("x") == nullptr); // not an object
}

TEST_CASE("json: string escapes decode to UTF-8") {
    const auto v = parse(R"(["a\"b\\c\/d\n\t", "\u00e9\u20ac", "\ud83d\ude00"])");
    REQUIRE(v);
    CHECK(v->items[0].text == "a\"b\\c/d\n\t");
    CHECK(v->items[1].text == "\xC3\xA9\xE2\x82\xAC");
    CHECK(v->items[2].text == "\xF0\x9F\x98\x80");
}

TEST_CASE("json: syntax errors name the line") {
    CHECK(parseError("{\n  \"a\": 1,\n}") == "line 3: expected a key in quotes");
    CHECK(parseError("{\"a\": 1, \"a\": 2}") == "line 1: duplicate key 'a'");
    CHECK(parseError("[1 2]") == "line 1: expected ',' or ']' in array");
    CHECK(parseError("[01]").find("expected ',' or ']'") != std::string::npos); // no leading zeros
    CHECK(parseError("[1.]") == "line 1: expected digits after '.'");
    CHECK(parseError("[.5]") == "line 1: expected a value");
    CHECK(parseError("\"abc") == "line 1: unterminated string");
    CHECK(parseError("\"a\nb\"") == "line 1: control character in string");
    CHECK(parseError("[\"\\x\"]") == "line 1: bad escape in string");
    CHECK(parseError("[\"\\ud800\"]") == "line 1: unpaired surrogate");
    CHECK(parseError("tru") == "line 1: invalid literal");
    CHECK(parseError("{} {}") == "line 1: unexpected text after the document");
    CHECK(parseError("") == "line 1: expected a value");
    CHECK(parseError(std::string(65, '[') + std::string(65, ']')) == "line 1: nested too deeply");
    CHECK(parse(std::string(64, '[') + std::string(64, ']')));
}

TEST_CASE("data: the repository's combat_rules.json loads with the designed numbers") {
    const auto r = loadRules(repoCombatRules());
    REQUIRE(r.ok());
    REQUIRE(r.tables.combat);
    const CombatRules& c = *r.tables.combat;
    CHECK(c.peekCells == 2);
    CHECK(c.coverReachCells == 2);
    CHECK(c.spotEveryTicks == 5);
    CHECK(c.memoryS == doctest::Approx(3.0));
    CHECK(c.postureFiring == doctest::Approx(2.0));
    CHECK(c.postureStationary == doctest::Approx(0.6));
    CHECK(c.terrainSight(TerrainClass::Forest).opacityPerM == doctest::Approx(0.02));
    CHECK(c.terrainSight(TerrainClass::Forest).cover == CoverClass::Light);
    CHECK(c.featureSight(Feature::Hedge).peek);
    CHECK(c.featureSight(Feature::Building).opacity == doctest::Approx(1.0));
    CHECK_FALSE(c.featureSight(Feature::Building).peek);
    CHECK(c.featureSight(Feature::Wall).cover == CoverClass::Heavy);
    CHECK(c.featureSight(Feature::None).opacity == 0);
    CHECK(c.classSight(UnitClass::Mbt).signature == doctest::Approx(2.5));
    CHECK(c.classSight(UnitClass::Helicopter).air);
    CHECK(c.classSight(UnitClass::Engineer).usesCover);
    CHECK(c.cover[static_cast<std::size_t>(CoverClass::Heavy)].blockPen == 2);
}

TEST_CASE("data: loadDataDirectory reads combat_rules.json") {
    const auto r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    CHECK(r.tables.combat);
}

TEST_CASE("data: combat rules need every terrain class, feature and unit class") {
    auto r = loadRules(edited("\"marsh\":", "\"swamp\":"));
    CHECK(hasError(r, "combat_rules.json: terrain: missing 'marsh'"));
    CHECK(hasError(r, "combat_rules.json: terrain: unknown entry 'swamp'"));
    CHECK_FALSE(r.tables.combat); // nothing is set on error

    r = loadRules(edited("\"hulk\":", "\"wreck\":"));
    CHECK(hasError(r, "features: missing 'hulk'"));
    r = loadRules(edited("\"drone\":", "\"uav\":"));
    CHECK(hasError(r, "unit_classes: missing 'drone'"));
}

TEST_CASE("data: combat rules report wrong types and values by path") {
    auto r = loadRules(edited("\"peek_cells\": 2", "\"peek_cells\": 2.5"));
    CHECK(hasError(r, "combat_rules.json: los.peek_cells: must be an integer"));
    r = loadRules(edited("\"peek_cells\": 2", "\"peek_cells\": 2.0")); // JSON Schema integers allow this
    REQUIRE(r.ok());
    CHECK(r.tables.combat->peekCells == 2);
    r = loadRules(edited("\"update_every_ticks\": 5", "\"update_every_ticks\": 5e0"));
    REQUIRE(r.ok());
    CHECK(r.tables.combat->spotEveryTicks == 5);
    r = loadRules(edited("\"peek_cells\": 2", "\"peek_cells\": 3e9"));
    CHECK(hasError(r, "los.peek_cells: must be an integer"));
    r = loadRules(edited("\"cover_reach_cells\": 2", "\"cover_reach_cells\": -1"));
    CHECK(hasError(r, "los.cover_reach_cells: must not be negative"));
    r = loadRules(edited("\"memory_s\": 3.0", "\"memory_s\": -1"));
    CHECK(hasError(r, "spotting.memory_s: must be between 0 and 3600 seconds"));
    r = loadRules(edited("\"fire_reveal_s\": 3.0", "\"fire_reveal_s\": 1e9"));
    CHECK(hasError(r, "spotting.fire_reveal_s: must be between 0 and 3600 seconds"));
    r = loadRules(edited("\"peek\": true", "\"peek\": 1"));
    CHECK(hasError(r, "features.hedge.peek: must be true or false"));
    r = loadRules(edited("\"cover\": \"light\"", "\"cover\": \"medium\""));
    CHECK(hasError(r, ".cover: must be one of: none, light, heavy"));
    r = loadRules(edited("\"memory_s\": 3.0", "\"memory_s\": \"3\""));
    CHECK(hasError(r, "spotting.memory_s: must be a finite number"));
    r = loadRules(edited("\"update_every_ticks\": 5", "\"update_every_ticks\": 0"));
    CHECK(hasError(r, "spotting.update_every_ticks: must be at least 1"));
    r = loadRules(edited("\"version\": 1", "\"version\": 2"));
    CHECK(hasError(r, "version: must be 1"));
    r = loadRules(edited("\"los\": {", "\"lineofsight\": {"));
    CHECK(hasError(r, "combat_rules.json: (top level): missing 'los'"));
    r = loadRules("[1]");
    CHECK(hasError(r, "combat_rules.json: top level must be an object"));
    r = loadRules("{\n\"a\": }");
    CHECK(hasError(r, "combat_rules.json: invalid JSON at line 2: expected a value"));
}

TEST_CASE("data: content hash tracks combat rules") {
    const auto base = loadRules(repoCombatRules());
    const auto changed = loadRules(edited("\"opacity_per_m\": 0.02", "\"opacity_per_m\": 0.03"));
    REQUIRE(base.ok());
    REQUIRE(changed.ok());
    CHECK(base.tables.contentHash() != changed.tables.contentHash());
    CHECK(base.tables.contentHash() != DataTables{}.contentHash());
    // The doc string is not read by the sim, so it does not change the hash.
    const auto redoc = loadRules(edited("\"doc\": \"", "\"doc\": \"Edited. "));
    REQUIRE(redoc.ok());
    CHECK(base.tables.contentHash() == redoc.tables.contentHash());
}

TEST_CASE("data: the suppression section loads with the designed numbers (#85)") {
    const auto r = loadRules(repoCombatRules());
    REQUIRE(r.ok());
    const SuppressionRules& s = r.tables.combat->suppression;
    CHECK(s.cap == doctest::Approx(100));
    CHECK(s.nearMissRadiusM == doctest::Approx(6.0));
    CHECK(s.nearMissFrac == doctest::Approx(0.5));
    CHECK(s.casualtyPoints == doctest::Approx(10));
    CHECK(s.casualtyRadiusM == doctest::Approx(15.0));
    CHECK(s.quietS == doctest::Approx(2.0));
    CHECK(s.decayPerS == doctest::Approx(4.0));
    CHECK(s.rallyS == doctest::Approx(8.0));
    CHECK(s.rallyMult == doctest::Approx(2.0));
    CHECK(s.suppressed.enter == doctest::Approx(25));
    CHECK(s.suppressed.exit == doctest::Approx(15));
    CHECK(s.suppressed.speedMult == doctest::Approx(0.75));
    CHECK(s.pinned.enter == doctest::Approx(60));
    CHECK(s.pinned.exit == doctest::Approx(45));
    CHECK(s.pinned.accMult == doctest::Approx(0.3));
    CHECK(s.pinned.cooldownMult == doctest::Approx(2.0));
    CHECK(s.brokenEnterMean == doctest::Approx(80));
    CHECK(s.brokenExitMean == doctest::Approx(40));
    CHECK(s.fallbackM == doctest::Approx(50.0));
}

TEST_CASE("data: suppression errors are reported by path and change the content hash") {
    auto r = loadRules(edited("\"quiet_s\": 2.0", "\"quiet_s\": -1"));
    CHECK(hasError(r, "suppression.quiet_s: must be between 0 and 3600 seconds"));
    r = loadRules(edited("\"enter_mean\": 80", "\"enter_mean\": \"80\""));
    CHECK(hasError(r, "suppression.broken.enter_mean: must be a finite number"));
    r = loadRules(edited("\"pinned\":     {", "\"pin\":     {"));
    CHECK(hasError(r, "suppression.states: missing 'pinned'"));
    CHECK_FALSE(r.tables.combat);
    const auto base = loadRules(repoCombatRules());
    const auto changed = loadRules(edited("\"decay_per_s\": 4.0", "\"decay_per_s\": 5.0"));
    REQUIRE(changed.ok());
    CHECK(base.tables.contentHash() != changed.tables.contentHash());
}
