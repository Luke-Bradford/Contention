// Crossing objective (#1255; docs/design/crossing.md 4, tests 12 T-CROSS-1 .. 8): side S must get its listed
// vehicles and listed wounded into the exit zone; a listed wounded man is treated the step he is in it and
// lost on his deadline; the end check gives crossed, vehicle_lost, wounded_lost or time; after the end
// nothing of section 4 changes.
//
// Open 256 x 256 grid (512 m), the shipped data, unless stated. The rig's exit zone is the square x, y
// 400-500. Squad 0 is an adc_rifle_squad (9 men) of player 0 whose last k members are the listed wounded W1
// .. Wk in member order, spawned with carry off (so nothing moves them) unless stated; squad 1 is an adc_apc
// of player 0, the listed vehicle. Nothing hostile is on the map: no rule here needs a shot, and with no
// player-1 soldier at all the crossing still runs (kills and annihilation count for nothing, 4.2).

#include <doctest/doctest.h>

#include <algorithm>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <optional>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/snapshot.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const DataTables& tables() {
    static const DataTables t = [] {
        DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
        REQUIRE(r.ok());
        return r.tables;
    }();
    return t;
}

const GameplayGrid& openGrid() {
    static const GameplayGrid g = [] {
        auto grid = GameplayGrid::create(256, 256);
        REQUIRE(grid);
        for (std::uint32_t y = 0; y < 256; ++y)
            for (std::uint32_t x = 0; x < 256; ++x)
                grid->setTerrain(x, y, TerrainClass::Open);
        grid->rebuildCosts(openRules());
        return *grid;
    }();
    return g;
}

std::uint32_t unit(const char* id) {
    const auto u = tables().unitIndex(id);
    REQUIRE(u);
    return *u;
}

const std::vector<MapPoint> kZone{{400, 400}, {500, 400}, {500, 500}, {400, 500}};
constexpr Vec2 kInZone{451, 451};
constexpr Vec2 kOutside{101, 101};
constexpr Vec2 kApcOutside{201, 201};

int count(const World& w, CombatEventType t) {
    return int(std::count_if(w.events().begin(), w.events().end(),
                             [&](const CombatEvent& e) { return e.type == t; }));
}

bool hasCrossingEvent(const World& w) {
    return count(w, CombatEventType::WoundedTreated) + count(w, CombatEventType::WoundedLost) +
               count(w, CombatEventType::MatchEnded) >
           0;
}

struct RigSpec {
    std::vector<Tick> deadlinesS; // one per listed wounded man; 0 = never
    std::uint32_t needed = 1;
    Tick limitS = 3600;
    Vec2 casAt = kOutside;
    Vec2 apcAt = kApcOutside;
    bool carry = false;
    std::uint64_t seed = 1255;
};

// The rig of the file comment, after its first step (tick() = 1: the spawns applied, the wounded wounded).
// Not copyable: the World keeps a pointer to cfg.
struct Rig {
    CrossingConfig cfg;
    std::optional<World> w;

    explicit Rig(const RigSpec& spec) {
        cfg.side = 0;
        cfg.other = 1;
        cfg.exitZone = kZone;
        cfg.vehicles = {1};
        const auto k = std::uint32_t(spec.deadlinesS.size());
        for (std::uint32_t m = 9 - k; m < 9; ++m)
            cfg.wounded.push_back({.squad = 0, .member = m});
        for (const Tick d : spec.deadlinesS)
            cfg.deadlineTicks.push_back(d * kTicksPerSecond);
        cfg.woundedNeeded = spec.needed;
        cfg.timeLimitTicks = spec.limitS * kTicksPerSecond;
        const WorldConfig c{.seed = spec.seed, .data = &tables(), .grid = &openGrid(), .crossing = &cfg};
        REQUIRE(worldConfigError(c).empty());
        w.emplace(c);
        w->submit({.tick = 0,
                   .player = 0,
                   .type = CommandType::SpawnSquad,
                   .target = spec.casAt,
                   .unitType = unit("adc_rifle_squad"),
                   .heading = {0, 1},
                   .wounded = k});
        if (!spec.carry)
            w->submit({.tick = 0, .player = 0, .type = CommandType::SetCarry, .squad = 0, .on = false});
        w->submit({.tick = 0,
                   .player = 0,
                   .type = CommandType::SpawnSquad,
                   .target = spec.apcAt,
                   .unitType = unit("adc_apc"),
                   .heading = {0, 1}});
        w->step();
        REQUIRE(w->squads().size() == 2);
        for (std::uint32_t i = 0; i < k; ++i)
            REQUIRE(w->soldierWounded(W(i)));
    }
    Rig(const Rig&) = delete;
    Rig& operator=(const Rig&) = delete;

    std::uint32_t W(std::uint32_t i) const { return w->crossingSoldier(i); }
    std::uint32_t vehicle() const { return w->squads()[1].members[0]; }
    CrossingWoundedState state(std::uint32_t i) const { return w->crossingWounded()[i].state; }
    Tick tickOf(std::uint32_t i) const { return w->crossingWounded()[i].tick; }
    const MatchOutcome& outcome() const { return w->matchOutcome(); }
    // Steps until tick() = t.
    void stepTo(Tick t) {
        REQUIRE(w->tick() <= t);
        w->stepN(t - w->tick());
    }
    void put(std::uint32_t i, Vec2 at) { WorldTestAccess::place(*w, W(i), at); }
};

void checkEnd(const Rig& r, PlayerId winner, MatchEndReason reason, Tick at) {
    CHECK(r.outcome().state == MatchState::Won);
    CHECK(r.outcome().winner == winner);
    CHECK(r.outcome().reason == reason);
    CHECK(r.outcome().endTick == at);
    CHECK(r.w->tick() == at);
}

std::string readText(const std::filesystem::path& p) {
    std::ifstream f(p, std::ios::binary);
    REQUIRE(f);
    std::stringstream ss;
    ss << f.rdbuf();
    return ss.str();
}

const std::filesystem::path kMapDir = std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01";

// The crossing scenario's text with `from` replaced by `to` (exactly once).
std::string crossingWith(std::string_view from, std::string_view to) {
    std::string s = readText(kMapDir / "scenario_crossing.json");
    const auto at = s.find(from);
    REQUIRE(at != std::string::npos);
    REQUIRE(s.find(from, at + 1) == std::string::npos);
    return s.replace(at, from.size(), to);
}

// The load fails, nothing is kept, and one error names `why`.
void checkRefused(const std::string& text, std::string_view why) {
    const ScenarioLoadResult r = parseScenarioJson(text, "bad.json", tables());
    CHECK_FALSE(r.ok());
    CHECK_FALSE(r.scenario.has_value());
    const bool named = std::any_of(r.errors.begin(), r.errors.end(),
                                   [&](const std::string& e) { return e.find(why) != std::string::npos; });
    if (!named)
        for (const std::string& e : r.errors)
            MESSAGE(e);
    CHECK_MESSAGE(named, why);
}

} // namespace

TEST_CASE("T-CROSS-1: scenario_crossing loads its crossing block and spawns its wounded on the first step") {
    const ScenarioLoadResult r = loadScenarioFile(kMapDir / "scenario_crossing.json", tables());
    for (const std::string& e : r.errors)
        MESSAGE(e);
    REQUIRE(r.ok());
    const LoadedScenario& sc = *r.scenario;
    REQUIRE(sc.crossing.has_value());
    CHECK_FALSE(sc.victory.has_value());
    const CrossingConfig& c = *sc.crossing;
    CHECK(c.side == 0);
    CHECK(c.other == 1);
    CHECK(c.exitZone == std::vector<MapPoint>{{440, 440}, {580, 440}, {580, 570}, {440, 570}});
    CHECK(c.vehicles == std::vector<std::uint32_t>{3});
    REQUIRE(c.wounded.size() == 4); // squad 0's members 5, 6, 7, 8 in that order
    for (std::uint32_t i = 0; i < 4; ++i) {
        CHECK(c.wounded[i].squad == 0);
        CHECK(c.wounded[i].member == 5 + i);
    }
    CHECK(c.deadlineTicks == std::vector<Tick>{2400, 7200, 7200, 18000});
    CHECK(c.woundedNeeded == 3);
    CHECK(c.timeLimitTicks == 18000);
    REQUIRE(sc.forces.size() == 5);
    CHECK(sc.forces[0].wounded == 4);
    for (std::size_t k = 1; k < sc.forces.size(); ++k)
        CHECK(sc.forces[k].wounded == 0);

    // On map 01, through submitScenario (as simcli and Unreal spawn a scenario).
    const MapLoadResult m = loadMapFile(kMapDir / "map.json", tables().terrain);
    REQUIRE(m.ok());
    const WorldConfig cfg{.seed = 1,
                          .data = &tables(),
                          .grid = &m.map->grid,
                          .crossing = &c,
                          .sides = &sc.sides,
                          .buildings = &m.map->buildings,
                          .props = &m.map->props,
                          .trees = &m.map->trees};
    REQUIRE(worldConfigError(cfg).empty());
    World w(cfg);
    submitScenario(w, sc);
    w.step();
    REQUIRE(w.squads().size() == 5);
    const auto& members = w.squads()[0].members;
    REQUIRE(members.size() == 9);
    for (std::uint32_t k = 0; k < 9; ++k) {
        CAPTURE(k);
        const bool wounded = k >= 5;
        CHECK(w.soldierAlive(members[k]) == !wounded);
        CHECK(w.soldierWounded(members[k]) == wounded);
        if (wounded) CHECK(w.soldierHp(members[k]) == 0);
    }
    for (std::uint32_t i = 0; i < 4; ++i)
        CHECK(w.crossingSoldier(i) == members[5 + i]);
    CHECK(w.squadCarry(0)); // S-CARRY's spawn: carry on
    CHECK(count(w, CombatEventType::Kill) == 0);
    CHECK(count(w, CombatEventType::Wounded) == 0);
    CHECK(w.matchOutcome().state == MatchState::Running);
    CHECK(w.ticksRemaining() == 18000 - 1);

    // The same file with a victory block, a rifle squad listed as the vehicle, or three deadlines.
    checkRefused(
        crossingWith("\"crossing\": {",
                     "\"victory\": {\"mode\": \"control\", \"tickets\": 300, \"bleed_interval_s\": 2, "
                     "\"capture_s\": 30, \"time_limit_s\": 1800, \"points\": [{\"id\": \"v\", \"name\": "
                     "\"V\", \"at\": [512, 520], \"radius_m\": 30, \"owner\": null}]},\n  \"crossing\": {"),
        "never both");
    checkRefused(crossingWith("\"vehicles\": [3]", "\"vehicles\": [0]"),
                 "is not a wheeled or tracked vehicle");
    checkRefused(crossingWith("[120, 360, 360, 900]", "[120, 360, 360]"),
                 "lists 3 deadlines but the side's forces have 4 wounded");
}

TEST_CASE("T-CROSS-1: the loader repeats crossing.md 10's checks and the schema's ranges") {
    // Without a crossing block a force may not have wounded.
    {
        std::string s = readText(kMapDir / "scenario_crossing.json");
        const auto from = s.find("\"crossing\": {");
        const auto to = s.find("},", from);
        REQUIRE(to != std::string::npos);
        s.erase(from, to + 2 - from);
        checkRefused(s, "has wounded but the scenario has no crossing block");
    }
    // Two sides exactly (the other one wins when the crossing fails).
    checkRefused(
        crossingWith("\"sides\": [",
                     "\"sides\": [{\"player\": 2, \"faction\": \"edp\", \"start_zone\": [[0, 0], [10, 0], "
                     "[10, 10]]},"),
        "needs exactly two sides");
    checkRefused(crossingWith("\"side\": 0", "\"side\": 3"), "player 3 is not a side");                 // 1
    checkRefused(crossingWith("\"vehicles\": [3]", "\"vehicles\": [4]"), "not the crossing side's");    // 2
    checkRefused(crossingWith("\"vehicles\": [3]", "\"vehicles\": [5]"), "force 5 does not exist");     // 2
    checkRefused(crossingWith("\"vehicles\": [3]", "\"vehicles\": [3, 3]"), "force 3 is listed twice"); // 2
    checkRefused(crossingWith("\"vehicles\": [3]", "\"vehicles\": []"), "needs 1 to 8 entries");
    checkRefused(
        crossingWith("\"unit\": \"edp_mbt\", \"at\": [900, 680], \"face\": [514, 680]",
                     "\"unit\": \"edp_mbt\", \"at\": [900, 680], \"face\": [514, 680], \"wounded\": 0"),
        "must be between 1 and 11");
    checkRefused(crossingWith("\"wounded_needed\": 3", "\"wounded_needed\": 5"), "5 is more than the 4"); // 4
    checkRefused(crossingWith("\"at\": [521, 925]", "\"at\": [521, 500]"),
                 "force 3 starts in the exit zone"); // 5
    // 3: wounded on the other side (and the side's count then falls short).
    checkRefused(crossingWith("\"at\": [470, 940], \"face\": [470, 700]}",
                              "\"at\": [470, 940], \"face\": [470, 700], \"wounded\": 4}"),
                 "lists 4 deadlines but the side's forces have 8 wounded");
    checkRefused(
        crossingWith("\"unit\": \"edp_mbt\", \"at\": [900, 680], \"face\": [514, 680]",
                     "\"unit\": \"edp_mbt\", \"at\": [900, 680], \"face\": [514, 680], \"wounded\": 1"),
        "only the crossing side's forces may have wounded");
    // 6: a vehicle, and a count not below the unit's size (the AT team has 3 men).
    checkRefused(crossingWith("\"at\": [521, 925], \"face\": [519, 800]}",
                              "\"at\": [521, 925], \"face\": [519, 800], \"wounded\": 1}"),
                 "is not infantry or engineers");
    checkRefused(crossingWith("\"at\": [470, 940], \"face\": [470, 700]}",
                              "\"at\": [470, 940], \"face\": [470, 700], \"wounded\": 3}"),
                 "3 is not below unit 'adc_at_team''s size 3");
    // Shapes and ranges.
    checkRefused(crossingWith("\"time_limit_s\": 900", "\"time_limit_s\": 59"),
                 "must be between 60 and 14400");
    checkRefused(crossingWith("[120, 360, 360, 900]", "[120, 360, 360, 14401]"),
                 "must be between 0 and 14400");
    checkRefused(crossingWith("\"time_limit_s\": 900", "\"time_limit_s\": 900, \"tickets\": 3"),
                 "unknown key 'tickets'");
    checkRefused(crossingWith("[[440, 440], [580, 440], [580, 570], [440, 570]]", "[[440, 440], [580, 440]]"),
                 "needs at least 3 points");
}

TEST_CASE("T-CROSS-1: the World refuses a crossing it cannot run") {
    CrossingConfig c;
    c.exitZone = kZone;
    c.wounded = {{.squad = 0, .member = 8}};
    c.deadlineTicks = {2400};
    c.woundedNeeded = 1;
    c.timeLimitTicks = 18000;
    WorldConfig cfg{.seed = 1, .data = &tables(), .grid = &openGrid(), .crossing = &c};
    CHECK(worldConfigError(cfg).empty());
    const VictoryConfig v;
    cfg.victory = &v;
    CHECK(worldConfigError(cfg).find("both victory and crossing") != std::string::npos);
    cfg.victory = nullptr;
    c.exitZone = {{400, 400}, {512, 400}, {500, 500}}; // x 512 is off the 512 m grid
    CHECK(worldConfigError(cfg).find("exit zone point (512, 400) is outside the map") != std::string::npos);
    c.exitZone = {{400, 400}, {500, 400}};
    CHECK(worldConfigError(cfg).find("at least 3 points") != std::string::npos);
    c.exitZone = kZone;
    c.deadlineTicks = {};
    CHECK(worldConfigError(cfg).find("one entry per listed wounded") != std::string::npos);
    c.deadlineTicks = {2400};
    c.woundedNeeded = 2;
    CHECK(worldConfigError(cfg).find("more than the listed wounded") != std::string::npos);
    c.woundedNeeded = 1;
    c.wounded = {{.squad = 0, .member = 8}, {.squad = 0, .member = 8}};
    c.deadlineTicks = {2400, 2400};
    CHECK(worldConfigError(cfg).find("wounded man is listed twice") != std::string::npos);
    c.wounded = {{.squad = 0, .member = 7}, {.squad = 0, .member = 8}};
    CHECK(worldConfigError(cfg).empty());
    c.vehicles = {1, 2, 1};
    CHECK(worldConfigError(cfg).find("vehicle is listed twice") != std::string::npos);
    c.vehicles = {1, 2};
    CHECK(worldConfigError(cfg).empty());
    c.other = c.side;
    CHECK(worldConfigError(cfg).find("side and other must be different") != std::string::npos);
}

TEST_CASE("crossing: the exit zone is rule P on the position's 2 m cell") {
    Rig r({.deadlinesS = {0}});
    const World& w = *r.w;
    CHECK(w.inExitZone({450, 450}));
    // Cell (200, 200) has its centre at (401, 401): inside, though the corner of the cell is on the edge.
    CHECK(w.inExitZone({400.0f, 400.0f}));
    CHECK(w.inExitZone({401.9f, 401.9f}));
    // Cell (199, 200) has its centre at (399, 401): outside, though (399.99, 401) is a hair from the edge.
    CHECK_FALSE(w.inExitZone({399.99f, 401.0f}));
    // Half-open: cell (249, 249) (centre 499, 499) is in, cell (250, 249) (centre 501, 499) is not.
    CHECK(w.inExitZone({499.9f, 499.9f}));
    CHECK_FALSE(w.inExitZone({500.0f, 499.0f}));
    CHECK_FALSE(w.inExitZone({-5.0f, 450.0f}));
    CHECK_FALSE(w.inExitZone({1e30f, 450.0f}));

    // An edge on an odd metre, x = 401, through the centres of the cells x = 200: (400.5, 450) is in, because
    // its cell's centre (401, 451) is on the (closed) west edge, though the point itself is west of it.
    CrossingConfig odd;
    odd.exitZone = {{401, 400}, {500, 400}, {500, 500}, {401, 500}};
    const World o(WorldConfig{.seed = 1, .data = &tables(), .grid = &openGrid(), .crossing = &odd});
    CHECK(o.inExitZone({400.5f, 450.0f}));
    CHECK(o.inExitZone({401.9f, 450.0f}));
    CHECK_FALSE(o.inExitZone({399.9f, 450.0f}));
    // Without a crossing nothing is in a zone.
    const World none(WorldConfig{.seed = 1, .data = &tables(), .grid = &openGrid()});
    CHECK_FALSE(none.inExitZone({450.0f, 450.0f}));
}

TEST_CASE("T-CROSS-2: a listed wounded man is lost on his deadline tick, not before; deadline 0 never") {
    Rig r({.deadlinesS = {120}});
    r.stepTo(2399);
    CHECK(r.state(0) == CrossingWoundedState::Pending);
    CHECK(r.w->soldierWounded(r.W(0)));
    CHECK(r.outcome().state == MatchState::Running); // no player-1 soldier: no annihilation in a crossing
    const Vec2 at = r.w->soldierPosition(r.W(0));
    r.w->step(); // tick 2,400
    CHECK(r.state(0) == CrossingWoundedState::Lost);
    CHECK(r.tickOf(0) == 2400);
    REQUIRE(count(*r.w, CombatEventType::WoundedLost) == 1);
    const auto lost = std::find_if(r.w->events().begin(), r.w->events().end(), [](const CombatEvent& e) {
        return e.type == CombatEventType::WoundedLost;
    });
    CHECK(lost->target == r.W(0));
    CHECK(lost->carrier == kNoSquad);
    CHECK(lost->tick == 2399); // events carry the tick the step began on
    // A plain casualty where he lay: not wounded, not alive, no crawl.
    CHECK_FALSE(r.w->soldierWounded(r.W(0)));
    CHECK_FALSE(r.w->soldierAlive(r.W(0)));
    CHECK(r.w->soldierPosition(r.W(0)) == at);
    // n 1, needed 1: n - lost < needed, so the other side wins on the same step.
    checkEnd(r, 1, MatchEndReason::WoundedLost, 2400);
    CHECK(count(*r.w, CombatEventType::MatchEnded) == 1);

    Rig never({.deadlinesS = {0}});
    never.stepTo(6000);
    CHECK(never.state(0) == CrossingWoundedState::Pending);
    CHECK(never.w->soldierWounded(never.W(0)));
    CHECK(never.outcome().state == MatchState::Running);
}

TEST_CASE("T-CROSS-2: dying of wounds drops his carry or drag first and takes him out of his seat") {
    SUBCASE("carried") {
        // Carry on: a bearer fetches, lifts and carries him well before 2:00; the squad never moves.
        Rig r({.deadlinesS = {120}, .carry = true});
        r.stepTo(2399);
        const std::uint32_t bearer = r.w->soldierCarriedBy(r.W(0));
        REQUIRE(bearer != kNoSoldier);
        REQUIRE(r.w->soldierCarryPhase(bearer) == CarryPhase::Carrying);
        r.w->step();
        CHECK(r.state(0) == CrossingWoundedState::Lost);
        const auto& ev = r.w->events();
        const auto ended = std::find_if(
            ev.begin(), ev.end(), [](const CombatEvent& e) { return e.type == CombatEventType::CarryEnded; });
        const auto lost = std::find_if(ev.begin(), ev.end(), [](const CombatEvent& e) {
            return e.type == CombatEventType::WoundedLost;
        });
        REQUIRE(ended != ev.end());
        REQUIRE(lost != ev.end());
        CHECK(ended < lost); // the carry is dropped first
        CHECK(ended->shooter == bearer);
        CHECK(ended->target == r.W(0));
        CHECK(ended->survived == 0);
        CHECK(r.w->soldierBearing(bearer) == kNoSoldier);
        CHECK(r.w->soldierCarryPhase(bearer) == CarryPhase::None);
        CHECK(r.w->soldierCarriedBy(r.W(0)) == kNoSoldier);
        CHECK_FALSE(r.w->soldierWounded(r.W(0)));
        // Nobody picks a dead man up at the next assignment second.
        r.w->stepN(40);
        CHECK(r.w->soldierCarriedBy(r.W(0)) == kNoSoldier);
    }
    SUBCASE("dragged") {
        Rig r({.deadlinesS = {120}});
        r.stepTo(2399);
        const std::uint32_t dragger = r.w->squads()[0].members[1];
        WorldTestAccess::drag(*r.w, dragger, r.W(0));
        r.w->step();
        CHECK(r.state(0) == CrossingWoundedState::Lost);
        const auto& ev = r.w->events();
        const auto ended = std::find_if(
            ev.begin(), ev.end(), [](const CombatEvent& e) { return e.type == CombatEventType::DragEnded; });
        const auto lost = std::find_if(ev.begin(), ev.end(), [](const CombatEvent& e) {
            return e.type == CombatEventType::WoundedLost;
        });
        REQUIRE(ended != ev.end());
        REQUIRE(lost != ev.end());
        CHECK(ended < lost);
        CHECK(ended->shooter == dragger);
        CHECK(r.w->soldierDragging(dragger) == kNoSoldier);
        CHECK(r.w->soldierDraggedBy(r.W(0)) == kNoSoldier);
    }
    SUBCASE("aboard") {
        Rig r({.deadlinesS = {120}});
        const Vec2 apc = r.w->soldierPosition(r.vehicle());
        r.put(0, apc);
        WorldTestAccess::setAboard(*r.w, r.W(0), 1);
        r.stepTo(2399);
        REQUIRE(r.w->soldierAboard(r.W(0)) == 1u);
        CHECK(r.w->carrierPassengers(1) == 1);
        r.w->step();
        CHECK(r.state(0) == CrossingWoundedState::Lost);
        CHECK_FALSE(r.w->soldierAboard(r.W(0)).has_value());
        CHECK(r.w->carrierPassengers(1) == 0);
        CHECK(r.w->soldierPosition(r.W(0)) == r.w->soldierPosition(r.vehicle())); // he stays where it is
        const auto lost = std::find_if(r.w->events().begin(), r.w->events().end(), [](const CombatEvent& e) {
            return e.type == CombatEventType::WoundedLost;
        });
        REQUIRE(lost != r.w->events().end());
        CHECK(lost->carrier == kNoSquad); // died of wounds, not with a carrier
    }
}

TEST_CASE("T-CROSS-3: a man in the zone is treated, and treated before his deadline is read") {
    Rig r({.deadlinesS = {120}, .casAt = kInZone});
    // Treated in the first step (the step his squad spawned in the zone).
    CHECK(r.state(0) == CrossingWoundedState::Treated);
    CHECK(r.tickOf(0) == 1);
    REQUIRE(count(*r.w, CombatEventType::WoundedTreated) == 1);
    CHECK(r.w->events()[std::size_t(std::find_if(r.w->events().begin(), r.w->events().end(),
                                                 [](const CombatEvent& e) {
                                                     return e.type == CombatEventType::WoundedTreated;
                                                 }) -
                                    r.w->events().begin())]
              .target == r.W(0));
    r.stepTo(2400);
    CHECK(r.state(0) == CrossingWoundedState::Treated);
    CHECK(r.tickOf(0) == 1);
    CHECK(r.w->soldierWounded(r.W(0))); // treated is a crossing state; he is still a wounded man
    // The vehicle is not across, so the match goes on.
    CHECK(r.outcome().state == MatchState::Running);

    // Entering the zone on his deadline step: step 1 runs before step 2.
    Rig late({.deadlinesS = {120}});
    late.stepTo(2399);
    late.put(0, kInZone);
    late.w->step();
    CHECK(late.state(0) == CrossingWoundedState::Treated);
    CHECK(late.tickOf(0) == 2400);
    CHECK(count(*late.w, CombatEventType::WoundedTreated) == 1);
    CHECK(count(*late.w, CombatEventType::WoundedLost) == 0);
    CHECK(late.w->soldierWounded(late.W(0)));
}

TEST_CASE("T-CROSS-3: a man aboard is treated where his carrier is") {
    Rig r({.deadlinesS = {900}});
    r.put(0, r.w->soldierPosition(r.vehicle()));
    WorldTestAccess::setAboard(*r.w, r.W(0), 1);
    WorldTestAccess::place(*r.w, r.vehicle(), kInZone);
    r.w->step();
    // The ride put him at the carrier's position; the vehicle is across and W1 treated: crossed.
    CHECK(r.state(0) == CrossingWoundedState::Treated);
    checkEnd(r, 0, MatchEndReason::Crossed, 2);
}

TEST_CASE("T-CROSS-3: a man who died aboard a destroyed carrier is lost, not treated") {
    Rig r({.deadlinesS = {900, 900}, .needed = 0});
    for (std::uint32_t i = 0; i < 2; ++i) {
        r.put(i, r.w->soldierPosition(r.vehicle()));
        WorldTestAccess::setAboard(*r.w, r.W(i), 1);
    }
    r.w->step();
    WorldTestAccess::place(*r.w, r.vehicle(), kInZone);
    // transport.md 8 with crossing.md 5.5: the carrier dies in the zone, its wounded first (WoundedLost).
    WorldTestAccess::carrierKilled(*r.w, r.vehicle(), VehicleOutcome::BrewedUp);
    CHECK(count(*r.w, CombatEventType::WoundedLost) == 2);
    WorldTestAccess::kill(*r.w, r.vehicle());
    const Tick t = r.w->tick() + 1;
    r.w->step();
    for (std::uint32_t i = 0; i < 2; ++i) {
        CHECK(r.state(i) == CrossingWoundedState::Lost);
        CHECK(r.tickOf(i) == t);
    }
    CHECK(count(*r.w, CombatEventType::WoundedTreated) == 0);
    CHECK(count(*r.w, CombatEventType::WoundedLost) == 0); // sent once, by the carrier's death
    checkEnd(r, 1, MatchEndReason::VehicleLost, t);
}

TEST_CASE("crossing: a listed man who is not wounded (his wounded spawn refused) is lost if killed or at his "
          "deadline") {
    // A hand-built config can list a man the spawn never wounded (the loader's checks 3 and 6 rule it out for
    // scenario files): here member 8 of a squad spawned with no wounded. He is fit, so he is pending; killed,
    // he is lost on that step (the same pre-pass as a death aboard a carrier); at his deadline he is lost
    // with no change to his body and no WoundedLost (dying of wounds does not kill a fit man).
    for (const bool killed : {true, false}) {
        CAPTURE(killed);
        CrossingConfig cfg;
        cfg.exitZone = kZone;
        cfg.vehicles = {1};
        cfg.wounded = {{.squad = 0, .member = 8}};
        cfg.deadlineTicks = {100 * kTicksPerSecond};
        cfg.woundedNeeded = 0;
        cfg.timeLimitTicks = 3600 * kTicksPerSecond;
        World w(WorldConfig{.seed = 1255, .data = &tables(), .grid = &openGrid(), .crossing = &cfg});
        w.submit({.tick = 0,
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = kOutside,
                  .unitType = unit("adc_rifle_squad"),
                  .heading = {0, 1}});
        w.submit({.tick = 0,
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = kApcOutside,
                  .unitType = unit("adc_apc"),
                  .heading = {0, 1}});
        w.step();
        const std::uint32_t man = w.crossingSoldier(0);
        REQUIRE(man != kNoSoldier);
        CHECK(w.soldierAlive(man));
        CHECK_FALSE(w.soldierWounded(man));
        CHECK(w.crossingWounded()[0].state == CrossingWoundedState::Pending);
        if (killed) {
            w.stepN(49);
            WorldTestAccess::kill(w, man);
            w.step(); // tick 51
            CHECK(w.crossingWounded()[0].state == CrossingWoundedState::Lost);
            CHECK(w.crossingWounded()[0].tick == 51);
        } else {
            w.stepN(1998);
            CHECK(w.crossingWounded()[0].state == CrossingWoundedState::Pending);
            w.step(); // tick 2,000
            CHECK(w.crossingWounded()[0].state == CrossingWoundedState::Lost);
            CHECK(w.crossingWounded()[0].tick == 2000);
            CHECK(w.soldierAlive(man));
            CHECK(count(w, CombatEventType::WoundedLost) == 0);
        }
    }
}

TEST_CASE("T-CROSS-4: a listed vehicle killed, or immobilised outside the zone, loses the crossing") {
    SUBCASE("killed outside") {
        Rig r({.deadlinesS = {900}});
        r.stepTo(50);
        CHECK(r.outcome().state == MatchState::Running);
        WorldTestAccess::kill(*r.w, r.vehicle());
        r.w->step();
        checkEnd(r, 1, MatchEndReason::VehicleLost, 51);
        CHECK(count(*r.w, CombatEventType::MatchEnded) == 1);
        CHECK(r.w->crossingVehicleState(0) == World::CrossingVehicle::Lost);
    }
    SUBCASE("killed in the zone") {
        Rig r({.deadlinesS = {900}, .apcAt = kInZone});
        WorldTestAccess::kill(*r.w, r.vehicle());
        r.w->step();
        checkEnd(r, 1, MatchEndReason::VehicleLost, 2);
    }
    SUBCASE("immobilised outside") {
        Rig r({.deadlinesS = {900}});
        r.stepTo(50);
        WorldTestAccess::setVehicleDamage(*r.w, r.vehicle(), true, false, 0);
        r.w->step();
        checkEnd(r, 1, MatchEndReason::VehicleLost, 51);
    }
    SUBCASE("immobilised in the zone: the match goes on") {
        Rig r({.deadlinesS = {900}, .apcAt = kInZone});
        WorldTestAccess::setVehicleDamage(*r.w, r.vehicle(), true, false, 0);
        r.stepTo(400);
        CHECK(r.outcome().state == MatchState::Running);
        CHECK(r.w->crossingVehicleState(0) == World::CrossingVehicle::Across);
    }
    SUBCASE("disarmed outside: the match goes on") {
        Rig r({.deadlinesS = {900}});
        WorldTestAccess::setVehicleDamage(*r.w, r.vehicle(), false, true, 0);
        r.stepTo(400);
        CHECK(r.outcome().state == MatchState::Running);
        CHECK(r.w->crossingVehicleState(0) == World::CrossingVehicle::EnRoute);
    }
    SUBCASE("vehicle_lost comes before wounded_lost on the same step") {
        Rig r({.deadlinesS = {100}});
        r.stepTo(1999);
        WorldTestAccess::kill(*r.w, r.vehicle());
        r.w->step();
        checkEnd(r, 1, MatchEndReason::VehicleLost, 2000);
        CHECK(r.state(0) == CrossingWoundedState::Lost); // steps 1 and 2 ran first
    }
}

TEST_CASE("T-CROSS-5: the vehicle across and every listed man treated wins on that step, not before") {
    Rig r({.deadlinesS = {900, 900, 900, 900}, .needed = 3, .apcAt = kInZone});
    r.stepTo(10);
    CHECK(r.outcome().state == MatchState::Running);
    for (std::uint32_t i = 0; i < 3; ++i)
        r.put(i, kInZone);
    r.w->step(); // 3 treated, W4 pending: not resolved yet
    CHECK(r.outcome().state == MatchState::Running);
    CHECK(count(*r.w, CombatEventType::WoundedTreated) == 3);
    CHECK(count(*r.w, CombatEventType::MatchEnded) == 0);
    r.put(3, kInZone);
    r.w->step();
    checkEnd(r, 0, MatchEndReason::Crossed, 12);
    REQUIRE(count(*r.w, CombatEventType::MatchEnded) == 1);
    const auto ended = std::find_if(r.w->events().begin(), r.w->events().end(), [](const CombatEvent& e) {
        return e.type == CombatEventType::MatchEnded;
    });
    CHECK(ended->player == 0);
    CHECK(r.w->ticksRemaining() == 0);

    // Every listed man resolved, some lost: still crossed once the lost leave enough.
    Rig some({.deadlinesS = {100, 900, 900, 900}, .needed = 3, .apcAt = kInZone});
    some.stepTo(2000); // W1 lost
    CHECK(some.outcome().state == MatchState::Running);
    for (std::uint32_t i = 1; i < 4; ++i)
        some.put(i, kInZone);
    some.w->step();
    checkEnd(some, 0, MatchEndReason::Crossed, 2001);
}

TEST_CASE("T-CROSS-5: worked example, lane all aboard: carried into the Bulwark, driven into the zone") {
    // crossing.md 4.3 on the open grid: the casualty squad with carry on mounts the APC beside it, then the
    // APC drives into the zone; on that step W1-W4 are treated and the vehicle is across: crossed, 4 of 4.
    Rig r({.deadlinesS = {120, 360, 360, 900}, .needed = 3, .apcAt = {122, 126}, .carry = true});
    r.w->submit({.tick = r.w->tick(), .player = 0, .type = CommandType::Mount, .squad = 0, .targetSquad = 1});
    for (int guard = 0; guard < 3000 && r.w->squads()[0].mountState != MountState::Aboard; ++guard)
        r.w->step();
    REQUIRE(r.w->squads()[0].mountState == MountState::Aboard);
    CHECK(r.w->carrierPassengers(1) == 9);
    MESSAGE("loaded at tick ", r.w->tick());
    r.w->submit({.tick = r.w->tick(), .player = 0, .type = CommandType::Move, .squad = 1, .target = kInZone});
    for (int guard = 0; guard < 6000 && r.outcome().state == MatchState::Running; ++guard)
        r.w->step();
    MESSAGE("in the zone at tick ", r.outcome().endTick);
    REQUIRE(r.outcome().endTick < 2400); // inside W1's two minutes
    checkEnd(r, 0, MatchEndReason::Crossed, r.outcome().endTick);
    for (std::uint32_t i = 0; i < 4; ++i) {
        CHECK(r.state(i) == CrossingWoundedState::Treated);
        CHECK(r.tickOf(i) == r.outcome().endTick);
    }
    CHECK(r.w->crossingVehicleState(0) == World::CrossingVehicle::Across);
}

TEST_CASE("T-CROSS-6: too many lost for the needed count ends on the step it happens") {
    Rig r({.deadlinesS = {100, 100, 900, 900}, .needed = 3});
    r.stepTo(1999);
    CHECK(r.outcome().state == MatchState::Running);
    r.w->step();
    CHECK(count(*r.w, CombatEventType::WoundedLost) == 2);
    checkEnd(r, 1, MatchEndReason::WoundedLost, 2000);

    // One lost of four with three needed: the match goes on.
    Rig one({.deadlinesS = {100, 900, 900, 900}, .needed = 3});
    one.stepTo(2100);
    CHECK(one.state(0) == CrossingWoundedState::Lost);
    CHECK(one.outcome().state == MatchState::Running);
}

TEST_CASE("T-CROSS-7: the time limit judges the crossing on its tick and not before") {
    SUBCASE("vehicle across, 3 of 4 treated, the fourth outside: crossed") {
        Rig r({.deadlinesS = {0, 0, 0, 0}, .needed = 3, .limitS = 60, .apcAt = kInZone});
        for (std::uint32_t i = 0; i < 3; ++i)
            r.put(i, kInZone);
        r.stepTo(1199);
        CHECK(r.outcome().state == MatchState::Running);
        CHECK(r.w->ticksRemaining() == 1);
        r.w->step();
        checkEnd(r, 0, MatchEndReason::Crossed, 1200);
        CHECK(r.state(3) == CrossingWoundedState::Pending);
    }
    SUBCASE("only 2 treated: time") {
        Rig r({.deadlinesS = {0, 0, 0, 0}, .needed = 3, .limitS = 60, .apcAt = kInZone});
        for (std::uint32_t i = 0; i < 2; ++i)
            r.put(i, kInZone);
        r.stepTo(1199);
        CHECK(r.outcome().state == MatchState::Running);
        r.w->step();
        checkEnd(r, 1, MatchEndReason::Time, 1200);
    }
    SUBCASE("all treated but the vehicle short of the zone: time") {
        Rig r({.deadlinesS = {0, 0, 0, 0}, .needed = 3, .limitS = 60});
        for (std::uint32_t i = 0; i < 4; ++i)
            r.put(i, kInZone);
        r.stepTo(1199);
        CHECK(r.outcome().state == MatchState::Running);
        r.w->step();
        checkEnd(r, 1, MatchEndReason::Time, 1200);
    }
}

TEST_CASE("T-CROSS-8: after the end nothing of the crossing changes") {
    // Ends wounded_lost at 2,000; W3's deadline (2,100) and W4 walking into the zone come after it.
    Rig r({.deadlinesS = {100, 100, 105, 900}, .needed = 3});
    r.stepTo(2000);
    checkEnd(r, 1, MatchEndReason::WoundedLost, 2000);
    const std::vector<CrossingWoundedStatus> before(r.w->crossingWounded().begin(),
                                                    r.w->crossingWounded().end());
    const MatchOutcome outcome = r.outcome();
    r.put(3, kInZone);
    for (int k = 0; k < 200; ++k) {
        r.w->step();
        CHECK_FALSE(hasCrossingEvent(*r.w));
    }
    for (std::uint32_t i = 0; i < 4; ++i) {
        CHECK(r.w->crossingWounded()[i].state == before[i].state);
        CHECK(r.w->crossingWounded()[i].tick == before[i].tick);
    }
    CHECK(r.state(2) == CrossingWoundedState::Pending);
    CHECK(r.w->soldierWounded(r.W(2))); // he did not die of wounds at 2,100
    CHECK(r.outcome().state == outcome.state);
    CHECK(r.outcome().winner == outcome.winner);
    CHECK(r.outcome().reason == outcome.reason);
    CHECK(r.outcome().endTick == outcome.endTick);
}

TEST_CASE("T-CROSS-8: the crossing state is in the hash, the config hashed once, and a replay repeats it") {
    const auto run = [](Rig& r) {
        r.stepTo(30);
        r.put(1, kInZone);
        r.stepTo(2500);
    };
    Rig a({.deadlinesS = {120, 360, 360, 900}, .needed = 3});
    Rig b({.deadlinesS = {120, 360, 360, 900}, .needed = 3});
    run(a);
    run(b);
    CHECK(a.state(0) == CrossingWoundedState::Lost);
    CHECK(a.state(1) == CrossingWoundedState::Treated);
    CHECK(a.w->stateHash() == b.w->stateHash());
    // Only one man's treated flag differs.
    WorldTestAccess::setCrossingWounded(*b.w, 2, CrossingWoundedState::Treated, b.tickOf(2));
    CHECK(a.w->stateHash() != b.w->stateHash());
    WorldTestAccess::setCrossingWounded(*b.w, 2, CrossingWoundedState::Pending, 0);
    CHECK(a.w->stateHash() == b.w->stateHash());
    // Only the tick it was set differs.
    WorldTestAccess::setCrossingWounded(*b.w, 1, CrossingWoundedState::Treated, b.tickOf(1) + 1);
    CHECK(a.w->stateHash() != b.w->stateHash());

    // The config is hashed: another deadline, everything else the same, hashes differently from tick 1.
    Rig c({.deadlinesS = {120, 360, 360, 901}, .needed = 3});
    Rig d({.deadlinesS = {120, 360, 360, 900}, .needed = 3});
    CHECK(c.w->stateHash() != d.w->stateHash());
    CHECK(CrossingConfig{}.contentHash() != d.cfg.contentHash());
}

TEST_CASE("T-CROSS-8: a save game keeps the crossing state, and loads only under the same crossing") {
    Rig r({.deadlinesS = {120, 360, 360, 900}, .needed = 3});
    r.stepTo(30);
    r.put(1, kInZone);
    r.stepTo(2500); // W1 lost, W2 treated
    const std::vector<std::uint8_t> blob = r.w->saveSnapshot();
    const WorldConfig cfg{.seed = 1255, .data = &tables(), .grid = &openGrid(), .crossing = &r.cfg};
    std::optional<World> loaded = World::loadSnapshot(blob, cfg);
    REQUIRE(loaded.has_value());
    CHECK(loaded->stateHash() == r.w->stateHash());
    REQUIRE(loaded->crossingWounded().size() == 4);
    for (std::uint32_t i = 0; i < 4; ++i) {
        CHECK(loaded->crossingWounded()[i].state == r.state(i));
        CHECK(loaded->crossingWounded()[i].tick == r.tickOf(i));
    }
    // Both run on to the end (W2, W3 lost at 7,200: one left of three needed) on the same hash.
    r.stepTo(7300);
    loaded->stepN(7300 - loaded->tick());
    CHECK(loaded->stateHash() == r.w->stateHash());
    CHECK(loaded->matchOutcome().reason == MatchEndReason::WoundedLost);
    CHECK(loaded->matchOutcome().endTick == 7200);

    // Another crossing (one deadline differs), or none, is refused.
    CrossingConfig other = r.cfg;
    other.deadlineTicks[3] += kTicksPerSecond;
    WorldConfig otherCfg = cfg;
    otherCfg.crossing = &other;
    CHECK_FALSE(World::loadSnapshot(blob, otherCfg).has_value());
    WorldConfig none = cfg;
    none.crossing = nullptr;
    CHECK_FALSE(World::loadSnapshot(blob, none).has_value());
}

TEST_CASE("T-CROSS-8: a save whose crossing state cannot be is refused") {
    Rig r({.deadlinesS = {120, 900}, .needed = 1});
    r.stepTo(30);
    const WorldConfig cfg{.seed = 1255, .data = &tables(), .grid = &openGrid(), .crossing = &r.cfg};
    REQUIRE(World::loadSnapshot(r.w->saveSnapshot(), cfg).has_value());
    const auto refused = [&](CrossingWoundedState st, Tick t) {
        WorldTestAccess::setCrossingWounded(*r.w, 1, st, t);
        const bool loads = World::loadSnapshot(r.w->saveSnapshot(), cfg).has_value();
        WorldTestAccess::setCrossingWounded(*r.w, 1, CrossingWoundedState::Pending, 0);
        return !loads;
    };
    CHECK_FALSE(refused(CrossingWoundedState::Treated, 30)); // set on the saved tick: fine
    CHECK(refused(CrossingWoundedState::Treated, 31));       // later than the saved tick
    CHECK(refused(CrossingWoundedState::Lost, 0));           // resolved, but never set
    CHECK(refused(CrossingWoundedState::Pending, 5));        // pending with a tick
    CHECK(refused(static_cast<CrossingWoundedState>(3), 5)); // no such state

    // A reason only the other mode can set (PR #1274 review): a crossing never ends by tickets or
    // annihilation, and a victory match never ends crossed, vehicle_lost or wounded_lost.
    const auto reasonLoads = [](World& w, const WorldConfig& c, MatchEndReason why) {
        WorldTestAccess::setOutcomeReason(w, why);
        const bool loads = World::loadSnapshot(w.saveSnapshot(), c).has_value();
        WorldTestAccess::setOutcomeReason(w, MatchEndReason::None);
        return loads;
    };
    CHECK(reasonLoads(*r.w, cfg, MatchEndReason::Time));
    CHECK(reasonLoads(*r.w, cfg, MatchEndReason::WoundedLost));
    CHECK_FALSE(reasonLoads(*r.w, cfg, MatchEndReason::Tickets));
    CHECK_FALSE(reasonLoads(*r.w, cfg, MatchEndReason::Annihilation));
    VictoryConfig v;
    v.points.push_back({.id = "p", .name = "P", .centre = {450, 450}, .radius = 20});
    const WorldConfig vcfg{.seed = 1, .data = &tables(), .grid = &openGrid(), .victory = &v};
    World vw(vcfg);
    vw.step();
    CHECK(reasonLoads(vw, vcfg, MatchEndReason::Time));
    CHECK(reasonLoads(vw, vcfg, MatchEndReason::Tickets));
    CHECK_FALSE(reasonLoads(vw, vcfg, MatchEndReason::Crossed));
    CHECK_FALSE(reasonLoads(vw, vcfg, MatchEndReason::VehicleLost));
    CHECK_FALSE(reasonLoads(vw, vcfg, MatchEndReason::WoundedLost));
}
