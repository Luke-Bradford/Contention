// The M5 slice battle (#322, docs/design/slice.md section 10): T-SLICE-1 to T-SLICE-3 pin
// data/maps/greybox_01/scenario_slice.json so later data and rule changes cannot break it silently. The
// runs mirror `simcli --seed 1 --data data --map-file data/maps/greybox_01/map.json --scenario slice
// --ticks 36000 --ai 0,1` (same WorldConfig, same commander order), so the final hash printed here is that
// run's hash. Balance moves (#327), so these tests never assert who wins.

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

#include "simcore/commander.h"
#include "simcore/data.h"
#include "simcore/json.h"
#include "simcore/map.h"
#include "simcore/victory.h"
#include "simcore/world.h"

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

// Map 01 and its slice scenario, loaded once.
struct Slice {
    MapLoadResult map;
    LoadedScenario scenario;
};
const Slice& slice() {
    static const Slice s = [] {
        Slice out;
        const std::string dir = std::string(CONTENTION_DATA_DIR) + "/maps/greybox_01/";
        out.map = loadMapFile(dir + "map.json", tables().terrain);
        for (const auto& e : out.map.errors)
            MESSAGE(e);
        REQUIRE(out.map.ok());
        auto sc = loadScenarioFile(dir + "scenario_slice.json", tables());
        for (const auto& e : sc.errors)
            MESSAGE(e);
        REQUIRE(sc.ok());
        REQUIRE(sc.scenario->victory);
        out.scenario = *sc.scenario;
        return out;
    }();
    return s;
}

// simcli's WorldConfig for a map file with a scenario.
WorldConfig sliceConfig(std::uint64_t seed) {
    const Slice& s = slice();
    return {.seed = seed,
            .data = &tables(),
            .grid = &s.map.map->grid,
            .victory = &*s.scenario.victory,
            .sides = &s.scenario.sides,
            .buildings = &s.map.map->buildings};
}

std::uint32_t pointIndex(const char* id) {
    const auto& ps = slice().scenario.victory->points;
    for (std::uint32_t p = 0; p < ps.size(); ++p)
        if (ps[p].id == id) return p;
    FAIL("no point " << id);
    return 0;
}

constexpr Tick kTicks = 36000; // the slice's time limit (1,800 s)

// T-SLICE-1's sane range for the soldiers a side starts with (a vehicle counts as its units.csv size):
// the one literal bound on the roster, as #519 asks.
constexpr std::uint32_t kMinSoldiersPerSide = 40;
constexpr std::uint32_t kMaxSoldiersPerSide = 80;

// scenario_slice.json as plain JSON, read without the scenario loader.
JsonValue rawSliceScenario() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/maps/greybox_01/scenario_slice.json",
                     std::ios::binary);
    REQUIRE(in.good());
    std::stringstream buf;
    buf << in.rdbuf();
    std::string error;
    std::optional<JsonValue> doc = parseJson(buf.str(), error);
    CAPTURE(error);
    REQUIRE(doc);
    return *doc;
}

struct SliceRun {
    MatchOutcome outcome;
    std::uint32_t villageCaptures = 0;
    std::uint64_t hash = 0;
    Replay replay;
};

// Seed 1, AI on both sides (simcli --ai 0,1: commanders update in ascending player id before each step),
// `ticks` steps.
SliceRun runSlice(std::uint64_t seed, Tick ticks) {
    World w(sliceConfig(seed));
    submitScenario(w, slice().scenario);
    const AiLevel* level = tables().combat->ai.level();
    REQUIRE(level);
    std::vector<Commander> commanders;
    commanders.emplace_back(PlayerId(0), *level, seed);
    commanders.emplace_back(PlayerId(1), *level, seed);
    const std::uint32_t village = pointIndex("village");
    SliceRun out;
    while (w.tick() < ticks) {
        for (Commander& c : commanders)
            c.update(w);
        w.step();
        for (const auto& e : w.events())
            out.villageCaptures += e.type == CombatEventType::PointCaptured && e.point == village;
    }
    out.outcome = w.matchOutcome();
    out.hash = w.stateHash();
    out.replay = w.replay();
    return out;
}

// The seed 1 run, shared by T-SLICE-2 and T-SLICE-3 (36,000 ticks of AI vs AI take a while).
const SliceRun& seed1() {
    static const SliceRun r = runSlice(1, kTicks);
    return r;
}

} // namespace

TEST_CASE("T-SPAWN-1: slice forces spawn facing their enemy's start-zone centre (vehicles.md 10.7)") {
    const LoadedScenario& sc = slice().scenario;
    REQUIRE(sc.sides.size() == 2);
    World w(sliceConfig(1));
    submitScenario(w, sc);
    w.step();
    REQUIRE(w.squads().size() == sc.forces.size());
    for (std::size_t k = 0; k < sc.forces.size(); ++k) {
        CAPTURE(k);
        const ScenarioForce& f = sc.forces[k];
        // Computed here independently: the other side's zone vertex mean, in double.
        const ScenarioSide& enemy = sc.sides[0].player == f.player ? sc.sides[1] : sc.sides[0];
        double cx = 0, cy = 0;
        for (const MapPoint& p : enemy.startZone) {
            cx += double(p.x);
            cy += double(p.y);
        }
        cx /= double(enemy.startZone.size());
        cy /= double(enemy.startZone.size());
        const double dx = cx - double(f.at.x), dy = cy - double(f.at.y);
        const double len = std::sqrt(dx * dx + dy * dy);
        REQUIRE(len > 1);
        const Squad& s = w.squads()[k];
        CHECK(double(s.heading.x) == doctest::Approx(dx / len).epsilon(1e-5));
        CHECK(double(s.heading.y) == doctest::Approx(dy / len).epsilon(1e-5));
        for (std::uint32_t m : s.members)
            if (w.soldierAlive(m)) CHECK(w.soldierHeading(m) == s.heading); // vehicle hulls face it too
    }
    // (sides.size() == 2 is REQUIREd at the top of this case, so sides[1] exists.)
    // Map 01's second side starts in the north and its enemy in the south, so each of its vehicles shows its
    // front, not its rear, to the south. Found by owner and chassis, not by squad index: the roster may
    // change.
    std::uint32_t northVehicles = 0;
    for (std::size_t k = 0; k < sc.forces.size(); ++k) {
        if (sc.forces[k].player != sc.sides[1].player || !tables().units[sc.forces[k].unitType].drives())
            continue;
        ++northVehicles;
        CHECK_MESSAGE(w.squads()[k].heading.y < 0, "squad " << k);
    }
    CHECK(northVehicles >= 1);
}

TEST_CASE("T-SLICE-1: scenario_slice.json loads the slice battle") {
    const LoadedScenario& sc = slice().scenario;
    CHECK(sc.id == "slice");
    CHECK(sc.map == "greybox_01");

    // The roster is the design lane's (slice.md 4) and changes with balance passes, so nothing here names a
    // force count, a unit id or a soldier count (#519). The expected forces are read from the file itself
    // with the plain JSON reader, independently of loadScenarioFile: same count, and per force the same
    // owner and the units.csv row with the file's unit id.
    const JsonValue raw = rawSliceScenario();
    const JsonValue* rawForces = raw.find("forces");
    REQUIRE(rawForces);
    REQUIRE(rawForces->kind == JsonValue::Kind::Array);
    REQUIRE(sc.forces.size() == rawForces->items.size());
    std::uint32_t expectedSoldiers[2] = {0, 0}; // per player: the sum of units.csv `size` over its forces
    for (std::size_t k = 0; k < sc.forces.size(); ++k) {
        CAPTURE(k);
        const JsonValue* player = rawForces->items[k].find("player");
        const JsonValue* unitId = rawForces->items[k].find("unit");
        REQUIRE(player);
        REQUIRE(unitId);
        // json.h: a Number's `text` is "the literal as written", a String's is its decoded value. The slice
        // file writes `player` as a bare 0 or 1; any other spelling (1.0, "1") stops here with the force
        // index, by design: this test knows two players.
        REQUIRE(player->kind == JsonValue::Kind::Number);
        REQUIRE(unitId->kind == JsonValue::Kind::String);
        REQUIRE((player->text == "0" || player->text == "1"));
        const PlayerId owner = player->text == "0" ? 0 : 1;
        CHECK(sc.forces[k].player == owner);
        REQUIRE(sc.forces[k].unitType < tables().units.size());
        const UnitDef& def = tables().units[sc.forces[k].unitType];
        CHECK(def.id == unitId->text);
        REQUIRE(def.size > 0);
        expectedSoldiers[owner] += static_cast<std::uint32_t>(def.size);
    }
    // The one literal: a loader or data fault that spawns nothing (or a platoon's worth too many) still
    // fails, while a roster swap inside the slice's scale does not.
    for (const std::uint32_t n : expectedSoldiers) {
        CHECK(n >= kMinSoldiersPerSide);
        CHECK(n <= kMaxSoldiersPerSide);
    }

    // Victory: control of three neutral points, tickets 300 / 300, C = 600 ticks, limit 36,000.
    const VictoryConfig& v = *sc.victory;
    CHECK(v.sideA == 0);
    CHECK(v.sideB == 1);
    CHECK(v.tickets == 300);
    CHECK(v.captureTicks == 600);
    CHECK(v.timeLimitTicks == kTicks);
    REQUIRE(v.points.size() == 3);
    CHECK(v.points[0].id == "farm");
    CHECK(v.points[1].id == "village");
    CHECK(v.points[2].id == "ridge");
    for (const auto& p : v.points)
        CHECK_MESSAGE(!p.owner.has_value(), p.id);

    // In a World: squads in file order with the file's unit types and owners; living soldiers per side at
    // tick 1 are the sums of the units.csv sizes worked out above.
    World w(sliceConfig(1));
    CHECK(w.sideTickets(0) == 300);
    CHECK(w.sideTickets(1) == 300);
    CHECK(w.ticksRemaining() == kTicks);
    REQUIRE(w.pointStatus().size() == 3);
    for (std::uint32_t p = 0; p < 3; ++p) {
        CHECK_FALSE(w.pointOwnerPlayer(p).has_value());
        CHECK(w.pointStatus()[p].meter == 0);
    }
    submitScenario(w, sc);
    w.step();
    REQUIRE(w.tick() == 1);
    REQUIRE(w.squads().size() == sc.forces.size());
    for (std::uint32_t k = 0; k < sc.forces.size(); ++k) {
        const Squad& sq = w.squads()[k];
        CHECK_MESSAGE(sq.owner == sc.forces[k].player, "squad " << k);
        REQUIRE_FALSE(sq.members.empty());
        CHECK_MESSAGE(w.soldierUnitType(sq.members.front()) == sc.forces[k].unitType, "squad " << k);
        CHECK_MESSAGE(sq.members.size() == tables().units[sc.forces[k].unitType].size, "squad " << k);
    }
    std::uint32_t alive[2] = {0, 0};
    for (std::uint32_t i = 0; i < w.soldierCount(); ++i) {
        REQUIRE(w.soldierOwner(i) < 2);
        if (w.soldierAlive(i)) ++alive[w.soldierOwner(i)];
    }
    CHECK(alive[0] == expectedSoldiers[0]);
    CHECK(alive[1] == expectedSoldiers[1]);
    CHECK(w.matchOutcome().state == MatchState::Running);
}

TEST_CASE("T-SLICE-2: AI vs AI on seed 1 reaches an outcome and captures the village") {
    const SliceRun& r = seed1();
    MESSAGE("slice seed 1: state " << int(r.outcome.state) << " winner " << int(r.outcome.winner)
                                   << " reason " << int(r.outcome.reason) << " end tick " << r.outcome.endTick
                                   << " village captures " << r.villageCaptures);
    REQUIRE(r.outcome.state != MatchState::Running);
    CHECK(r.outcome.endTick < kTicks); // decided by the battle, not the clock
    CHECK(r.outcome.reason != MatchEndReason::Time);
    CHECK(r.villageCaptures >= 1);
}

// #1256 (crossing.md 5.2, 12 T-CARRY-7): the AI never sets carry, and no slice force spawns wounded, so the
// carry rules never run in an AI battle (the reference hashes hold; see the PR's simcli table).
TEST_CASE("T-CARRY-7: no commander sends SetCarry and nobody spawns wounded in the slice") {
    const SliceRun& r = seed1();
    const auto carry =
        std::count_if(r.replay.commands.begin(), r.replay.commands.end(),
                      [](const Command& c) { return c.type == CommandType::SetCarry || c.wounded != 0; });
    CHECK(carry == 0);
    CHECK(r.replay.commands.size() > 100); // the commanders did send orders
}

TEST_CASE("T-SLICE-3: the seed 1 AI vs AI run is deterministic") {
    const SliceRun& a = seed1();
    const SliceRun b = runSlice(1, kTicks);
    char hex[17];
    std::snprintf(hex, sizeof hex, "%016llx", static_cast<unsigned long long>(a.hash));
    MESSAGE("slice seed 1 final hash " << hex);
    CHECK(b.hash == a.hash);
    CHECK(b.outcome.endTick == a.outcome.endTick);
    CHECK(b.villageCaptures == a.villageCaptures);
    // The commanders' orders are commands in the replay: replaying it without any AI rebuilds the same World.
    const World replayed = World::fromReplay(a.replay, kTicks, sliceConfig(1));
    CHECK(replayed.stateHash() == a.hash);
}
