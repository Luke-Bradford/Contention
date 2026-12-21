// simcli --orders FILE (#1318): a timed order script played as real Commands. The file is checked whole
// before anything runs (each bad input named by its entry); a run with it equals the same Commands submitted
// directly; a route's later legs go out once the squad has stopped moving; and the two example plans of
// simcore/tests/plans/ reach the outcome each one documents ("expect").
//
// Worlds here are map 01 with scenario_crossing.json (5 forces: 0-3 player 0, 4 player 1), built as simcli
// builds them; the map's edge is read from the loaded map.

#include <doctest/doctest.h>

#include <cstdint>
#include <filesystem>
#include <fstream>
#include <optional>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

#include "orders_file.h"
#include "simcore/data.h"
#include "simcore/json.h"
#include "simcore/map.h"
#include "simcore/world.h"

using namespace simcore;
using simcli::OrderEntry;
using simcli::OrderName;
using simcli::OrderPlayer;
using simcli::OrdersScope;
using simcli::parseOrders;

namespace {

const DataTables& tables() {
    static const DataTables t = [] {
        DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
        REQUIRE(r.ok());
        return r.tables;
    }();
    return t;
}

const std::filesystem::path kMapDir = std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01";
const std::filesystem::path kPlans = CONTENTION_PLANS_DIR;

const MapLoadResult& map01() {
    static const MapLoadResult m = [] {
        MapLoadResult r = loadMapFile(kMapDir / "map.json", tables().terrain,
                                      tables().combat ? &tables().combat->destruction : nullptr);
        REQUIRE(r.ok());
        return r;
    }();
    return m;
}

const LoadedScenario& crossingScenario() {
    static const LoadedScenario s = [] {
        ScenarioLoadResult r = loadScenarioFile(kMapDir / "scenario_crossing.json", tables());
        REQUIRE(r.ok());
        return *r.scenario;
    }();
    return s;
}

std::vector<PlayerId> forcePlayers() {
    std::vector<PlayerId> out;
    for (const ScenarioForce& f : crossingScenario().forces)
        out.push_back(f.player);
    return out;
}

OrdersScope scope(Tick ticks = 18000) {
    return {.forcePlayers = forcePlayers(), .mapSizeM = map01().map->sizeM, .ticks = ticks};
}

// The World simcli builds for `--map-file map 01 --scenario crossing` (same config, scenario submitted).
World crossingWorld(std::uint64_t seed = 1) {
    const LoadedScenario& sc = crossingScenario();
    const MapLoadResult& m = map01();
    World w(WorldConfig{.seed = seed,
                        .data = &tables(),
                        .grid = &m.map->grid,
                        .crossing = &*sc.crossing,
                        .sides = &sc.sides,
                        .buildings = &m.map->buildings,
                        .props = &m.map->props,
                        .trees = &m.map->trees});
    submitScenario(w, sc);
    return w;
}

std::vector<OrderEntry> parsed(std::string_view text, Tick ticks = 18000) {
    std::string why;
    auto e = parseOrders(text, scope(ticks), why);
    INFO(why);
    REQUIRE(e.has_value());
    return *e;
}

// The file is refused and the message names `where` and `what`.
void refused(std::string_view text, std::string_view where, std::string_view what, Tick ticks = 18000) {
    std::string why;
    const auto e = parseOrders(text, scope(ticks), why);
    CAPTURE(text);
    CAPTURE(why);
    CHECK_FALSE(e.has_value());
    CHECK(why.find(where) != std::string::npos);
    CHECK(why.find(what) != std::string::npos);
}

std::string readText(const std::filesystem::path& p) {
    std::ifstream f(p, std::ios::binary);
    REQUIRE(f);
    std::stringstream ss;
    ss << f.rdbuf();
    return ss.str();
}

} // namespace

TEST_CASE("orders file: every order parses to its entry, sorted by tick in file order") {
    const auto e = parsed(R"([
        {"tick": 5, "squad": 0, "order": "stop"},
        {"tick": 2, "squad": 1, "order": "move", "to": [500, 700], "pace": "careful"},
        {"tick": 2, "squad": 1, "order": "move", "route": [[1, 2], [3, 4], [5, 6]]},
        {"tick": 0, "squad": 2, "order": "face", "at": [10, 20]},
        {"tick": 3, "squad": 0, "order": "fall_back"},
        {"tick": 3, "squad": 0, "order": "fire_at_will"},
        {"tick": 3, "squad": 0, "order": "return_fire"},
        {"tick": 3, "squad": 0, "order": "hold_fire"},
        {"tick": 4, "squad": 1, "order": "smoke", "at": [518, 730]},
        {"tick": 4, "squad": 1, "order": "screen", "on": true},
        {"tick": 4, "squad": 0, "order": "carry", "on": false},
        {"tick": 6, "squad": 0, "order": "mount", "carrier": 3, "pace": "fast"},
        {"tick": 6, "squad": 0, "order": "dismount"},
        {"tick": 6, "squad": 3, "order": "engage", "target": 4},
        {"tick": 7, "squad": 1, "order": "garrison", "at": [490, 560], "pace": "careful"},
        {"tick": 7, "squad": 2, "order": "breach", "at": [500, 590]},
        {"tick": 7, "squad": 4, "order": "fire_mission", "at": [500, 700], "shell": "smoke"},
        {"tick": 7, "squad": 4, "order": "fire_mission", "at": [500, 701]}
    ])");
    REQUIRE(e.size() == 18);
    const OrderName want[] = {OrderName::Face,     OrderName::Move,        OrderName::Move,
                              OrderName::FallBack, OrderName::FireAtWill,  OrderName::ReturnFire,
                              OrderName::HoldFire, OrderName::Smoke,       OrderName::Screen,
                              OrderName::Carry,    OrderName::Stop,        OrderName::Mount,
                              OrderName::Dismount, OrderName::Engage,      OrderName::Garrison,
                              OrderName::Breach,   OrderName::FireMission, OrderName::FireMission};
    for (std::size_t k = 0; k < e.size(); ++k) {
        CAPTURE(k);
        CHECK(e[k].order == want[k]);
        if (k) CHECK(e[k - 1].tick <= e[k].tick);
    }
    CHECK(e[0].tick == 0);
    CHECK(e[0].points == std::vector<Vec2>{{10, 20}});
    CHECK(e[1].squad == 1);
    CHECK(e[1].pace == MovePace::Careful);
    CHECK(e[1].points == std::vector<Vec2>{{500, 700}});
    CHECK(e[2].pace == MovePace::Normal); // the default
    CHECK(e[2].points == std::vector<Vec2>{{1, 2}, {3, 4}, {5, 6}});
    CHECK(e[8].on);
    CHECK_FALSE(e[9].on);
    CHECK(e[11].other == 3);
    CHECK(e[11].pace == MovePace::Fast);
    CHECK(e[13].other == 4);
    CHECK(e[14].pace == MovePace::Careful);
    CHECK(e[16].shell == Shell::Smoke);
    CHECK(e[17].shell == Shell::HE); // the default

    // The object form: doc and expect are notes; orders holds the list.
    const auto o =
        parsed(R"({"doc": "d", "expect": "x", "orders": [{"tick": 0, "squad": 0, "order": "stop"}]})");
    CHECK(o.size() == 1);
    CHECK(parsed("[]").empty());
}

TEST_CASE("orders file: bad input is refused whole, naming the entry") {
    // An unknown order.
    refused(R"([{"tick": 0, "squad": 0, "order": "stop"}, {"tick": 1, "squad": 0, "order": "smok"}])",
            "orders[1].order", "unknown order 'smok'");
    refused(R"([{"tick": 1, "squad": 0, "order": 3}])", "orders[0].order", "unknown order");
    // A bad squad: not a force of the scenario (5 forces), negative, not a whole number.
    refused(R"([{"tick": 1, "squad": 5, "order": "stop"}])", "orders[0].squad", "no force 5");
    refused(R"([{"tick": 1, "squad": -1, "order": "stop"}])", "orders[0].squad", "no force -1");
    refused(R"([{"tick": 1, "squad": 1.0, "order": "stop"}])", "orders[0].squad", "whole number");
    refused(R"([{"tick": 1, "squad": 0, "order": "mount", "carrier": 7}])", "orders[0].carrier",
            "no force 7");
    refused(R"([{"tick": 1, "squad": 0, "order": "mount", "carrier": 4}])", "orders[0].carrier",
            "not another squad of player 0");
    refused(R"([{"tick": 1, "squad": 3, "order": "mount", "carrier": 3}])", "orders[0].carrier",
            "not another squad of player 0");
    refused(R"([{"tick": 1, "squad": 0, "order": "engage", "target": 1}])", "orders[0].target",
            "not an enemy of player 0");
    // A tick out of range: the run steps ticks 0 .. ticks - 1.
    refused(R"([{"tick": 100, "squad": 0, "order": "stop"}])", "orders[0].tick", "outside the run (0 to 99",
            100);
    refused(R"([{"tick": -1, "squad": 0, "order": "stop"}])", "orders[0].tick", "outside the run");
    CHECK(parsed(R"([{"tick": 99, "squad": 0, "order": "stop"}])", 100).size() == 1);
    // A point off the map (0 .. edge - 1, the edge from the loaded map), or not whole metres.
    const std::string edge = std::to_string(map01().map->sizeM),
                      last = std::to_string(map01().map->sizeM - 1);
    refused(R"([{"tick": 0, "squad": 0, "order": "move", "to": [)" + edge + R"(, 5]}])", "orders[0].to",
            "[" + edge + ", 5] is off the map (0 to " + last + " m)");
    CHECK(
        parsed(R"([{"tick": 0, "squad": 0, "order": "move", "to": [)" + last + ", " + last + "]}]").size() ==
        1);
    refused(R"([{"tick": 0, "squad": 0, "order": "move", "route": [[5, 5], [5, -1]]}])", "orders[0].route[1]",
            "off the map");
    refused(R"([{"tick": 0, "squad": 0, "order": "smoke", "at": [5.5, 5]}])", "orders[0].at", "whole metres");
    refused(R"([{"tick": 0, "squad": 0, "order": "face", "at": [5, 5, 5]}])", "orders[0].at", "whole metres");
    // Arguments: unknown or missing keys, bad values.
    refused(R"([{"tick": 0, "squad": 0, "order": "stop", "to": [5, 5]}])", "orders[0]",
            "unknown key 'to' for stop");
    refused(R"([{"tick": 0, "squad": 0, "order": "move", "to": [5, 5], "pase": "fast"}])", "orders[0]",
            "unknown key 'pase'");
    refused(R"([{"squad": 0, "order": "stop"}])", "orders[0]", "needs \"tick\"");
    refused(R"([{"tick": 0, "squad": 0, "order": "move"}])", "orders[0]", "one of \"to\" or \"route\"");
    refused(R"([{"tick": 0, "squad": 0, "order": "move", "to": [5, 5], "route": [[5, 5]]}])", "orders[0]",
            "one of \"to\" or \"route\"");
    refused(R"([{"tick": 0, "squad": 0, "order": "move", "route": []}])", "orders[0].route", "one or more");
    refused(R"([{"tick": 0, "squad": 0, "order": "move", "to": [5, 5], "pace": "slow"}])", "orders[0].pace",
            "normal");
    refused(R"([{"tick": 0, "squad": 0, "order": "smoke"}])", "orders[0]", "needs \"at\"");
    refused(R"([{"tick": 0, "squad": 0, "order": "carry", "on": 1}])", "orders[0].on", "true or false");
    refused(R"([{"tick": 0, "squad": 4, "order": "fire_mission", "at": [5, 5], "shell": "wp"}])",
            "orders[0].shell", "\"he\" or \"smoke\"");
    refused(R"([{"tick": 0, "squad": 0, "order": "mount"}])", "orders[0]", "needs \"carrier\"");
    refused(R"([{"tick": 0, "squad": 3, "order": "engage"}])", "orders[0]", "needs \"target\"");
    refused(R"([7])", "orders[0]", "must be an object");
    // The file's shape.
    refused(R"({"orders": [], "seed": 1})", "unknown key 'seed'", "");
    refused(R"({"doc": 1, "orders": []})", "doc", "must be a string");
    refused(R"({"doc": "x"})", "needs \"orders\"", "");
    refused(R"({"orders": {}})", "orders", "must be a list");
    refused(R"([{"tick": 0,)", "line 1", "");
}

TEST_CASE("orders file: each order is the Command the HUD sends, on its tick, through World::submit") {
    World w = crossingWorld();
    OrderPlayer player(parsed(R"([
        {"tick": 0, "squad": 3, "order": "hold_fire"},
        {"tick": 1, "squad": 1, "order": "move", "to": [520, 800], "pace": "fast"},
        {"tick": 2, "squad": 1, "order": "stop"},
        {"tick": 2, "squad": 2, "order": "face", "at": [470, 700]},
        {"tick": 3, "squad": 2, "order": "fall_back"},
        {"tick": 3, "squad": 1, "order": "fire_at_will"},
        {"tick": 3, "squad": 1, "order": "return_fire"},
        {"tick": 4, "squad": 1, "order": "smoke", "at": [540, 900]},
        {"tick": 4, "squad": 1, "order": "screen", "on": true},
        {"tick": 4, "squad": 0, "order": "carry", "on": false},
        {"tick": 5, "squad": 2, "order": "mount", "carrier": 3, "pace": "careful"},
        {"tick": 5, "squad": 2, "order": "dismount"},
        {"tick": 6, "squad": 4, "order": "engage", "target": 3},
        {"tick": 6, "squad": 1, "order": "garrison", "at": [490, 560]},
        {"tick": 6, "squad": 2, "order": "breach", "at": [500, 590], "pace": "fast"},
        {"tick": 6, "squad": 4, "order": "fire_mission", "at": [500, 700], "shell": "smoke"}
    ])"),
                       forcePlayers());
    for (int k = 0; k < 8; ++k) {
        player.beforeStep(w);
        w.step();
    }
    using T = CommandType;
    const std::vector<Command> want = {
        {.tick = 0, .player = 0, .type = T::SetFireMode, .squad = 3, .fireMode = FireMode::HoldFire},
        {.tick = 1, .player = 0, .type = T::Move, .squad = 1, .target = {520, 800}, .pace = MovePace::Fast},
        {.tick = 2, .player = 0, .type = T::Stop, .squad = 1},
        {.tick = 2, .player = 0, .type = T::Face, .squad = 2, .target = {470, 700}},
        {.tick = 3, .player = 0, .type = T::FallBack, .squad = 2},
        {.tick = 3, .player = 0, .type = T::SetFireMode, .squad = 1, .fireMode = FireMode::FireAtWill},
        {.tick = 3, .player = 0, .type = T::SetFireMode, .squad = 1, .fireMode = FireMode::ReturnFire},
        {.tick = 4, .player = 0, .type = T::Smoke, .squad = 1, .target = {540, 900}},
        {.tick = 4, .player = 0, .type = T::SetScreen, .squad = 1, .on = true},
        {.tick = 4, .player = 0, .type = T::SetCarry, .squad = 0, .on = false},
        {.tick = 5, .player = 0, .type = T::Mount, .squad = 2, .pace = MovePace::Careful, .targetSquad = 3},
        {.tick = 5, .player = 0, .type = T::Dismount, .squad = 2},
        {.tick = 6, .player = 1, .type = T::Engage, .squad = 4, .targetSquad = 3},
        {.tick = 6, .player = 0, .type = T::Garrison, .squad = 1, .target = {490, 560}},
        {.tick = 6, .player = 0, .type = T::Breach, .squad = 2, .target = {500, 590}, .pace = MovePace::Fast},
        {.tick = 6,
         .player = 1,
         .type = T::FireMission,
         .squad = 4,
         .target = {500, 700},
         .shell = Shell::Smoke},
    };
    REQUIRE(player.issued().size() == want.size());
    for (std::size_t k = 0; k < want.size(); ++k) {
        CAPTURE(k);
        CHECK(player.issued()[k] == want[k]);
    }
    // They went through World::submit: the World's replay log holds them after the scenario's spawns.
    const std::vector<Command>& log = w.replay().commands;
    REQUIRE(log.size() == crossingScenario().forces.size() + want.size());
    for (std::size_t k = 0; k < want.size(); ++k)
        CHECK(log[crossingScenario().forces.size() + k] == want[k]);
}

TEST_CASE("orders file: a route's next leg goes out on the first tick the squad is not moving") {
    World w = crossingWorld();
    OrderPlayer player(parsed(R"([
        {"tick": 0, "squad": 1, "order": "move", "pace": "fast", "route": [[560, 900], [540, 880], [520, 860]]},
        {"tick": 5, "squad": 1, "order": "hold_fire"}
    ])"),
                       forcePlayers());
    std::vector<Command> legs;
    bool wasMoving = false; // squad 1 moving at the end of the previous step
    for (Tick t = 0; t < 3000; ++t) {
        const std::size_t before = player.issued().size();
        player.beforeStep(w);
        bool legNow = false;
        for (std::size_t k = before; k < player.issued().size(); ++k)
            if (player.issued()[k].type == CommandType::Move) {
                legs.push_back(player.issued()[k]);
                legNow = true;
            }
        // After the first leg: a leg goes out exactly on the ticks the squad has stopped (and only once).
        if (t > 0 && legs.size() < 3) CHECK(legNow == !wasMoving);
        if (t > 0 && legs.size() == 3 && legNow) CHECK_FALSE(wasMoving);
        w.step();
        wasMoving = w.squads()[1].moving;
    }
    // All three legs, in order, at the route's pace; the hold_fire on tick 5 left the route running.
    REQUIRE(legs.size() == 3);
    CHECK(legs[0].tick == 0);
    const Vec2 points[] = {{560, 900}, {540, 880}, {520, 860}};
    for (std::size_t k = 0; k < 3; ++k) {
        CAPTURE(k);
        CHECK(legs[k].squad == 1);
        CHECK(legs[k].target == points[k]);
        CHECK(legs[k].pace == MovePace::Fast);
        if (k) CHECK(legs[k].tick > legs[k - 1].tick + 20); // each leg walked for a while first
    }
    CHECK_FALSE(w.squads()[1].moving); // the last leg was walked to its end
}

TEST_CASE("orders file: a later move, stop, face, fall_back or dismount ends a route; other orders do not") {
    for (const char* ender :
         {R"("order": "stop")", R"("order": "move", "to": [470, 925])",
          R"("order": "face", "at": [470, 800])", R"("order": "fall_back")", R"("order": "dismount")"}) {
        CAPTURE(ender);
        World w = crossingWorld();
        OrderPlayer player(parsed(std::string(R"([
            {"tick": 0, "squad": 2, "order": "move", "route": [[470, 930], [400, 930], [330, 930]]},
            {"tick": 3, "squad": 2, )") +
                                  ender + "}]"),
                           forcePlayers());
        for (int t = 0; t < 3000; ++t) {
            player.beforeStep(w);
            w.step();
        }
        std::size_t moves = 0;
        for (const Command& c : player.issued())
            moves += c.type == CommandType::Move;
        // The first leg, plus the ender if it is a move: no later leg.
        CHECK(moves == (std::string_view(ender).find("move") != std::string_view::npos ? 2u : 1u));
    }
    // hold_fire, smoke, screen, carry and engage leave it running: all three legs go out.
    World w = crossingWorld();
    OrderPlayer player(parsed(R"([
        {"tick": 0, "squad": 2, "order": "move", "route": [[470, 930], [450, 930], [430, 930]]},
        {"tick": 3, "squad": 2, "order": "hold_fire"},
        {"tick": 3, "squad": 2, "order": "screen", "on": true},
        {"tick": 3, "squad": 2, "order": "carry", "on": true},
        {"tick": 3, "squad": 2, "order": "engage", "target": 4},
        {"tick": 3, "squad": 2, "order": "smoke", "at": [470, 935]}
    ])"),
                       forcePlayers());
    for (int t = 0; t < 3000; ++t) {
        player.beforeStep(w);
        w.step();
    }
    std::size_t moves = 0;
    for (const Command& c : player.issued())
        moves += c.type == CommandType::Move;
    CHECK(moves == 3);
}

TEST_CASE("orders file: a run with the orders equals the same Commands issued directly") {
    // The_way_round.json has a route, so its later legs depend on the run: replay exactly what went out.
    const std::string text = readText(kPlans / "the_way_round.json");
    World a = crossingWorld(7);
    OrderPlayer player(parsed(text), forcePlayers());
    std::vector<std::uint64_t> hashes;
    for (Tick t = 0; t < 4500; ++t) {
        player.beforeStep(a);
        a.step();
        hashes.push_back(a.stateHash());
    }
    REQUIRE(player.issued().size() >= 8); // hold_fire, mount, and the six route legs
    World b = crossingWorld(7);
    for (const Command& c : player.issued())
        b.submit(c);
    for (Tick t = 0; t < 4500; ++t) {
        b.step();
        REQUIRE(b.stateHash() == hashes[t]);
    }
    CHECK(a.replay().commands == b.replay().commands);
}

TEST_CASE("orders file: the example plans reach the outcome each documents (seed 1, 18,000 ticks)") {
    for (const char* name : {"the_way_round.json", "smoke_the_lane.json"}) {
        CAPTURE(name);
        const std::string text = readText(kPlans / name);
        std::string jsonError;
        const auto doc = parseJson(text, jsonError);
        REQUIRE(doc);
        const JsonValue* expect = doc->find("expect");
        REQUIRE(expect);
        World w = crossingWorld(1);
        OrderPlayer player(parsed(text), forcePlayers());
        for (Tick t = 0; t < 18000; ++t) {
            player.beforeStep(w);
            w.step();
        }
        CHECK(simcli::crossingLine(w, *crossingScenario().crossing) == expect->text);
    }
}

TEST_CASE("orders file: the trace reads the squads, carried and aboard wounded included") {
    World w = crossingWorld(1);
    OrderPlayer player(parsed(readText(kPlans / "the_way_round.json")), forcePlayers());
    std::string at100, at200, at1100;
    for (Tick t = 0; t < 1100; ++t) {
        player.beforeStep(w);
        w.step();
        if (w.tick() == 100) at100 = simcli::traceLines(w);
        if (w.tick() == 200) at200 = simcli::traceLines(w);
    }
    at1100 = simcli::traceLines(w);
    CAPTURE(at100);
    CAPTURE(at200);
    // Tick 100 (seed 1): two men are on their bearers' backs; the other two bearers are still fetching or
    // lifting, which is not "carried".
    CHECK(at100.find(" alive 5/9 supp 0 wounded 4 carried 2 aboard 0\n") != std::string::npos);
    CAPTURE(at1100);
    // Tick 200 (the mount entry is for this tick, so it has not run yet): the four wounded are on their
    // bearers' backs; nobody is aboard yet.
    CHECK(at200.find("trace 200 p0 s0 at ") == 0);
    CHECK(at200.find(" alive 5/9 supp 0 wounded 4 carried 4 aboard 0\n") != std::string::npos);
    CHECK(at200.find(
              "trace 200 p0 s3 at 521.0,925.3 alive 1/1 supp 0 wounded 0 carried 0 aboard 0 passengers 0 "
              "(wounded 0)\n") != std::string::npos);
    CHECK(at200.find("trace 200 p1 s4 at ") != std::string::npos);
    // Tick 1100: all nine aboard, the four wounded among them.
    CHECK(at1100.find(" alive 5/9 supp 0 wounded 4 carried 0 aboard 4\n") != std::string::npos);
    CHECK(at1100.find("passengers 9 (wounded 4)\n") != std::string::npos);
    // One line per squad; player 1 after player 0.
    std::size_t lines = 0;
    for (const char c : at1100)
        lines += c == '\n';
    CHECK(lines == 5);
    CHECK(at1100.find(" p1 s4 ") > at1100.find(" p0 s3 "));
}
