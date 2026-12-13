// Save games (#265, reconciliation hedge H1; snapshot.h): World, Commander and Delegation snapshots. The
// issue's test: run N ticks, save, load into a fresh World, stateHash equal; then continue M ticks from both
// and the hashes stay equal. Here the save points are picked by what is in flight (rounds, smoke, garrisons,
// broken squads, building damage, a path search spanning ticks, held delegation commands), and both sides
// are compared on every tick. A load must also refuse another config, level, version or a damaged blob.

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <functional>
#include <optional>
#include <string>
#include <vector>

#include "simcore/commander.h"
#include "simcore/data.h"
#include "simcore/delegation.h"
#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/path.h"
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

const AiLevel& level() {
    const AiLevel* lv = tables().combat->ai.level();
    REQUIRE(lv);
    return *lv;
}

// Map 01 with its slice scenario (28 forces, a village with buildings, mortars, MBTs), loaded once.
struct Slice {
    MapLoadResult map;
    LoadedScenario scenario;
};
const Slice& slice() {
    static const Slice s = [] {
        Slice out;
        const std::string dir = std::string(CONTENTION_DATA_DIR) + "/maps/greybox_01/";
        out.map = loadMapFile(dir + "map.json", tables().terrain);
        REQUIRE(out.map.ok());
        auto sc = loadScenarioFile(dir + "scenario_slice.json", tables());
        REQUIRE(sc.ok());
        out.scenario = *sc.scenario;
        return out;
    }();
    return s;
}

// simcli's WorldConfig for the slice (test_slice.cpp's).
WorldConfig sliceConfig() {
    const Slice& s = slice();
    return {.seed = 1,
            .data = &tables(),
            .grid = &s.map.map->grid,
            .victory = &*s.scenario.victory,
            .sides = &s.scenario.sides,
            .buildings = &s.map.map->buildings};
}

// The centre of map 01's village_house_3 (simcli --village's first garrison).
Vec2 house() {
    for (const MapBuilding& b : slice().map.map->buildings)
        if (b.id == "village_house_3") {
            Vec2 sum{};
            for (const MapPoint& p : b.polygon)
                sum = sum + Vec2{Scalar(p.x), Scalar(p.y)};
            return sum * (Scalar(1) / Scalar(b.polygon.size()));
        }
    FAIL("no village_house_3");
    return {};
}

std::uint32_t pointIndex(const char* id) {
    const auto& ps = slice().scenario.victory->points;
    for (std::uint32_t p = 0; p < ps.size(); ++p)
        if (ps[p].id == id) return p;
    FAIL("no point " << id);
    return 0;
}

// A World and what runs beside it, stepped in the host order (opponent-ai.md 2, delegation.md 3.1):
// opponent commanders in ascending player id, then the Delegation, then World::step().
struct Host {
    World world;
    std::vector<Commander> ai;
    std::optional<Delegation> del;

    void step() {
        for (Commander& c : ai)
            c.update(world);
        if (del) del->update(world);
        world.step();
    }
    std::uint64_t hash() const {
        StateHasher h;
        h.add(world.stateHash());
        for (const Commander& c : ai)
            h.add(c.stateHash());
        if (del) h.add(del->stateHash());
        return h.value();
    }
};

// Save everything, load it into a fresh Host under `cfg`, and check the load is exact: the same hashes, the
// same squads and a byte-identical second save.
Host saveAndLoad(const Host& h, const WorldConfig& cfg) {
    const auto worldBytes = h.world.saveSnapshot();
    auto w = World::loadSnapshot(worldBytes, cfg);
    REQUIRE(w);
    CHECK(w->stateHash() == h.world.stateHash());
    CHECK(w->tick() == h.world.tick());
    CHECK(w->squads() == h.world.squads());
    CHECK(w->replay().commands == h.world.replay().commands);
    CHECK(w->replay().seed == h.world.replay().seed);
    CHECK(w->saveSnapshot() == worldBytes);
    Host out{std::move(*w), {}, std::nullopt};
    for (const Commander& c : h.ai) {
        const auto bytes = c.saveSnapshot();
        auto loaded = Commander::loadSnapshot(bytes, level());
        REQUIRE(loaded);
        CHECK(loaded->stateHash() == c.stateHash());
        CHECK(loaded->saveSnapshot() == bytes);
        CHECK(loaded->intent().standing == c.intent().standing); // read API (#347)
        out.ai.push_back(std::move(*loaded));
    }
    if (h.del) {
        const auto bytes = h.del->saveSnapshot();
        auto loaded = Delegation::loadSnapshot(bytes, level());
        REQUIRE(loaded);
        CHECK(loaded->stateHash() == h.del->stateHash());
        CHECK(loaded->saveSnapshot() == bytes);
        out.del = std::move(*loaded);
    }
    CHECK(out.hash() == h.hash());
    return out;
}

// A reference run's Host::hash() after every step (index = the tick reached).
using Hashes = std::vector<std::uint64_t>;

// Steps `h` to `until`, checking Host::hash() against the reference on every tick.
void continueAndCompare(Host& h, const Hashes& ref, Tick until) {
    while (h.world.tick() < until) {
        h.step();
        REQUIRE_MESSAGE(h.hash() == ref[h.world.tick()], "diverged at tick " << h.world.tick());
    }
}

// What a save point should have in flight. The first tick (at the top of the host loop, i.e. between steps)
// where each holds is a save point.
struct Probe {
    const char* name;
    std::function<bool(const Host&)> holds;
};

bool anySquad(const World& w, const std::function<bool(std::uint32_t)>& f) {
    for (std::uint32_t s = 0; s < w.squads().size(); ++s)
        if (f(s)) return true;
    return false;
}

const std::vector<Probe>& probes() {
    static const std::vector<Probe> p = {
        {"round in flight", [](const Host& h) { return !h.world.roundsInFlight().empty(); }},
        {"smoke cloud", [](const Host& h) { return !h.world.smokeClouds().empty(); }},
        {"garrison",
         [](const Host& h) {
             return anySquad(h.world, [&](std::uint32_t s) {
                 return h.world.squadGarrison(s).state != GarrisonState::None;
             });
         }},
        {"broken squad",
         [](const Host& h) {
             return anySquad(h.world, [&](std::uint32_t s) { return h.world.squads()[s].broken; });
         }},
        {"building damaged",
         [](const Host& h) {
             for (std::uint32_t b = 0; b < h.world.buildingCount(); ++b)
                 if (h.world.buildingDamage(b) > 0) return true;
             return false;
         }},
        {"fire mission",
         [](const Host& h) {
             return anySquad(h.world, [&](std::uint32_t s) { return h.world.squads()[s].missionActive; });
         }},
        {"suppressed soldier",
         [](const Host& h) {
             for (std::uint32_t i = 0; i < h.world.soldierCount(); ++i)
                 if (h.world.soldierSuppression(i) > 0) return true;
             return false;
         }},
        {"match over", [](const Host& h) { return h.world.matchOutcome().state != MatchState::Running; }},
        {"commander behind or ahead", // opponent-ai.md 5.6 (#347)
         [](const Host& h) {
             return std::any_of(h.ai.begin(), h.ai.end(), [](const Commander& c) {
                 return c.intent().standing == AiStanding::Behind || c.intent().standing == AiStanding::Ahead;
             });
         }},
        {"commander at stalemate", // opponent-ai.md 5.6 (#361)
         [](const Host& h) {
             return std::any_of(h.ai.begin(), h.ai.end(), [](const Commander& c) {
                 return c.intent().standing == AiStanding::Stalemate;
             });
         }},
    };
    return p;
}

// A save point: the tick (between steps) and how many ticks the loaded copy then runs.
struct SavePoint {
    Tick at = 0;
    Tick follow = 0;
};

// Runs `make()` to `end` for the reference hashes and the probes' first ticks. Then runs it again and at
// every save point (each probe's first tick with `follow` ticks, plus `fixed`) saves, loads a copy and steps
// the copy on against the reference. Returns the probes that were hit.
std::vector<std::string> roundTripRun(const std::function<Host()>& make, const WorldConfig& cfg, Tick end,
                                      std::vector<SavePoint> saves, Tick follow) {
    Hashes ref(end + 1, 0);
    std::vector<std::string> hit;
    {
        Host h = make();
        ref[h.world.tick()] = h.hash();
        std::vector<bool> seen(probes().size(), false);
        while (h.world.tick() < end) {
            for (std::size_t k = 0; k < probes().size(); ++k)
                if (!seen[k] && probes()[k].holds(h)) {
                    seen[k] = true;
                    hit.push_back(probes()[k].name);
                    saves.push_back({h.world.tick(), follow});
                }
            h.step();
            ref[h.world.tick()] = h.hash();
        }
    }
    std::sort(saves.begin(), saves.end(), [](SavePoint a, SavePoint b) { return a.at < b.at; });
    Host h = make();
    REQUIRE(h.hash() == ref[h.world.tick()]);
    for (const SavePoint& sp : saves) {
        CAPTURE(sp.at);
        while (h.world.tick() < sp.at)
            h.step();
        Host loaded = saveAndLoad(h, cfg);
        continueAndCompare(loaded, ref, std::min<Tick>(end, sp.at + sp.follow));
    }
    return hit;
}

} // namespace

TEST_CASE("snapshot: the slice, AI vs AI, saved with everything in flight, steps on identically") {
    const WorldConfig cfg = sliceConfig();
    const auto make = [&] {
        Host h{World(cfg), {}, std::nullopt};
        submitScenario(h.world, slice().scenario);
        h.ai.emplace_back(PlayerId(0), level(), cfg.seed);
        h.ai.emplace_back(PlayerId(1), level(), cfg.seed);
        return h;
    };
    // Tick 0 (nothing spawned), 1 (just spawned), a think tick and the one after it (commands queued for the
    // reaction tick), and one save followed to the end of the battle.
    const auto hit =
        roundTripRun(make, cfg, 36000, {{0, 400}, {1, 400}, {40, 400}, {41, 400}, {20000, 16000}}, 1200);
    for (const auto& name : hit)
        MESSAGE("save point: " << name);
    // The slice must reach these, or the test proves less than it says. A stalemate (#361) depends on the
    // balance of the whole battle (seed 1 stopped reaching one after #389, #404): it has its own test below,
    // from T-AI-16's set-up, which stalls by construction; it is still a save point here if the slice gets
    // one. The same goes for a broken squad (seed 1 stopped having one with #448, when every engineer
    // section got its eighth rifle): its own test below breaks a squad by construction.
    for (const char* need : {"round in flight", "smoke cloud", "fire mission", "suppressed soldier",
                             "commander behind or ahead"})
        CHECK_MESSAGE(std::find(hit.begin(), hit.end(), need) != hit.end(),
                      "never saw: " << std::string(need));
}

TEST_CASE(
    "snapshot: a commander at stalemate (T-AI-16's holder) saves and steps on identically (#361, #404)") {
    // opponent-ai.md 5.6 via T-AI-16 (a, b): an open 512 m grid; N (100, 400) and M (400, 350) neutral, E
    // (450, 50) player 0's; player 0 one unarmed man far off, player 1 one AI rifle squad. The AI takes N and
    // holds it, level at 1-1 with M neutral, so from tick 12,000 (stalemate_after_s 600) it reads stalemate.
    auto grid = GameplayGrid::create(256, 256);
    REQUIRE(grid);
    grid->rebuildCosts(tables().terrain);
    VictoryConfig vc;
    vc.sideA = 0;
    vc.sideB = 1;
    vc.tickets = 100000; // no ticket end inside the run (T-AI-16's manyTickets)
    vc.captureTicks = 600;
    vc.bleedTicks = 40;
    vc.timeLimitTicks = 36000;
    const auto point = [](const char* id, Vec2 at, std::optional<PlayerId> owner) {
        return VictoryPointConfig{.id = id, .name = id, .centre = at, .radius = 20, .owner = owner};
    };
    vc.points = {point("N", {100, 400}, std::nullopt), point("M", {400, 350}, std::nullopt),
                 point("E", {450, 50}, PlayerId(0))};
    REQUIRE(level().stalemateAfterS == Scalar(600));
    const WorldConfig cfg{.seed = 1, .data = &tables(), .grid = &*grid, .victory = &vc};
    const auto rifle = tables().unitIndex("edp_rifle_squad");
    REQUIRE(rifle);
    const auto make = [&] {
        Host h{World(cfg), {}, std::nullopt};
        h.world.submit({.player = 0, .type = CommandType::SpawnSquad, .target = {480, 20}, .count = 1});
        h.world.submit(
            {.player = 1, .type = CommandType::SpawnSquad, .target = {100, 100}, .unitType = *rifle});
        h.ai.emplace_back(PlayerId(1), level(), cfg.seed);
        return h;
    };
    // Around the stalemate's first think (12,020) and the commands it queues; the probe adds its first tick.
    const auto hit = roundTripRun(make, cfg, 14000, {{11990, 400}, {12020, 400}, {12021, 400}}, 1200);
    CHECK_MESSAGE(std::find(hit.begin(), hit.end(), std::string("commander at stalemate")) != hit.end(),
                  "never saw: commander at stalemate");
}

TEST_CASE("snapshot: a broken squad on its fall-back run saves and steps on identically (#448)") {
    // combat.md 4.4 by construction: a rifle squad on an open grid whose every man is at the suppression cap
    // with a threat to the north (test hook) breaks in the next step and runs fallback_m south along an A*
    // path, then rallies. Saved while broken (the probe's tick), on its first tick, mid-run and after.
    auto grid = GameplayGrid::create(128, 128);
    REQUIRE(grid);
    grid->rebuildCosts(tables().terrain);
    const WorldConfig cfg{.seed = 1, .data = &tables(), .grid = &*grid};
    const auto rifle = tables().unitIndex("adc_rifle_squad");
    REQUIRE(rifle);
    const Tick hooked = 2;
    const auto make = [&] {
        Host h{World(cfg), {}, std::nullopt};
        h.world.submit(
            {.player = 0, .type = CommandType::SpawnSquad, .target = {128, 128}, .unitType = *rifle});
        while (h.world.tick() < hooked)
            h.step();
        for (const auto m : h.world.squads()[0].members)
            WorldTestAccess::setSuppression(h.world, m, 100, SuppressionState::Pinned, h.world.tick(),
                                            Vec2{128, 168});
        return h;
    };
    {
        Host h = make();
        const Vec2 before = h.world.soldierPosition(h.world.squads()[0].members[0]);
        h.step();
        REQUIRE(h.world.squads()[0].broken); // by construction, not by balance
        REQUIRE(h.world.squads()[0].hasRunFrom);
        bool rallied = false;
        while (h.world.tick() < 1200) {
            h.step();
            rallied = rallied || !h.world.squads()[0].broken;
        }
        CHECK(rallied);
        // It ran south until it rallied (the rally halts the run, so less than fallback_m).
        CHECK(h.world.soldierPosition(h.world.squads()[0].members[0]).y < before.y - 10);
    }
    const auto hit =
        roundTripRun(make, cfg, 1200, {{hooked, 400}, {hooked + 1, 400}, {100, 400}, {900, 300}}, 600);
    CHECK_MESSAGE(std::find(hit.begin(), hit.end(), std::string("broken squad")) != hit.end(),
                  "never saw: broken squad");
}

TEST_CASE("snapshot: a Delegation's groups, commanders and held commands resume (delegation.md 3.4)") {
    const WorldConfig cfg = sliceConfig();
    const std::uint32_t village = pointIndex("village");
    const auto make = [&] {
        Host h{World(cfg), {}, Delegation(0, level(), cfg.seed)};
        submitScenario(h.world, slice().scenario);
        h.ai.emplace_back(PlayerId(1), level(), cfg.seed);
        h.step(); // tick 0: the spawns (a hand-over needs the squads)
        // Two groups: Take(village) with ADC's first three squads, Hold(village) with the next two.
        const std::vector<std::uint32_t> a{0, 1, 2}, b{3, 4};
        REQUIRE(h.del->handOver(h.world, a, village) == 1);
        REQUIRE(h.del->handOver(h.world, b, village) == 2);
        REQUIRE(h.del->groups().size() == 2);
        // A squad player 0 keeps (squad 5) garrisons village_house_3 by hand (buildings.md 4).
        h.world.submit(
            {.tick = 2, .player = 0, .type = CommandType::Garrison, .squad = 5, .target = house()});
        return h;
    };
    // Player 0 thinks on ticks 40k; its group commanders hold each decision 20 ticks (3.3), so 50 and 90 have
    // commands in the outbox. 2400 is mid-advance.
    const auto hit = roundTripRun(
        make, cfg, 9000, {{1, 400}, {40, 400}, {50, 400}, {90, 400}, {2400, 1200}, {6000, 3000}}, 1200);
    CHECK_MESSAGE(std::find(hit.begin(), hit.end(), std::string("garrison")) != hit.end(),
                  "never saw: garrison");
}

TEST_CASE("snapshot: a path search that spans ticks resumes exactly") {
    auto grid = GameplayGrid::create(256, 256);
    REQUIRE(grid);
    grid->rebuildCosts(openRules());
    // A small expansion budget: a 400 m walk takes many ticks of search.
    const WorldConfig cfg{.seed = 3, .data = &tables(), .grid = &*grid, .pathExpansionsPerTick = 25};
    const auto rifle = tables().unitIndex("adc_rifle_squad");
    REQUIRE(rifle);
    const auto make = [&] {
        Host h{World(cfg), {}, std::nullopt};
        for (int k = 0; k < 3; ++k)
            h.world.submit({.player = 0,
                            .type = CommandType::SpawnSquad,
                            .target = {Scalar(41 + 20 * k), 41},
                            .unitType = *rifle});
        for (std::uint32_t k = 0; k < 3; ++k)
            h.world.submit({.tick = 1,
                            .player = 0,
                            .type = CommandType::Move,
                            .squad = k,
                            .target = {451, Scalar(451 - 20 * k)}});
        return h;
    };
    Host probe = make();
    Tick pendingAt = 0;
    while (probe.world.tick() < 200 && pendingAt == 0) {
        probe.step();
        if (probe.world.squadPathPending(2)) pendingAt = probe.world.tick();
    }
    REQUIRE(pendingAt > 0); // squad 2 waits behind squads 0 and 1 in the queue
    roundTripRun(make, cfg, 2000, {{pendingAt, 2000}, {pendingAt + 1, 2000}, {pendingAt + 5, 2000}}, 400);
}

TEST_CASE("snapshot: a Pathfinder saved mid-search continues as the live one even after a cost change") {
    // buildings.md 19.6: a ruin changes grid costs while a search may be running; the live finder goes on
    // with its scratch. A snapshot carries that scratch, so the loaded finder ends where the live one does.
    auto grid = GameplayGrid::create(64, 64);
    REQUIRE(grid);
    // A wall across the middle with one gap at the far end: the search floods the near side first.
    for (std::uint32_t y = 0; y < 62; ++y)
        grid->setFeature(32, y, Feature::Wall);
    TerrainRules rules = openRules();
    rules.featureMultiplier[static_cast<std::size_t>(Feature::Wall)].fill(Scalar(0));
    grid->rebuildCosts(rules);
    Pathfinder live(*grid);
    live.begin({.start = {2, 2}, .goal = {60, 2}});
    live.step(300);
    REQUIRE(!live.done());
    // Open a second gap near the start, as a ruin would change cells, and let the live finder see it.
    for (std::uint32_t y = 4; y < 8; ++y)
        grid->setFeature(32, y, Feature::None);
    grid->rebuildCosts(rules);
    live.refreshCosts();
    SnapshotWriter out;
    live.save(out);
    Pathfinder loaded(*grid);
    SnapshotReader in(out.bytes());
    REQUIRE(loaded.load(in));
    REQUIRE(in.atEnd());
    CHECK(loaded.expansions() == live.expansions());
    while (!live.done())
        live.step(1000);
    while (!loaded.done())
        loaded.step(1000);
    const PathResult a = live.take(), b = loaded.take();
    CHECK(a.status == b.status);
    CHECK(a.cost == b.cost);
    CHECK(a.expansions == b.expansions);
    CHECK(a.cells == b.cells);
}

TEST_CASE("snapshot: a ruined building's state, floors and ruin cells come back") {
    const WorldConfig cfg = sliceConfig();
    World w(cfg);
    submitScenario(w, slice().scenario);
    w.step();
    REQUIRE(w.buildingCount() > 0);
    const std::uint32_t firer = 0;
    const std::uint32_t weapon = w.soldierWeapon(firer);
    // Ruin building 0, damage building 1 part-way (the damage step runs in the next step).
    WorldTestAccess::addBuildingDamage(w, 0, 1000000, firer, weapon);
    WorldTestAccess::addBuildingDamage(w, 1, w.buildingStructure(1) / 3, firer, weapon);
    w.step();
    REQUIRE(w.buildingState(0) == static_cast<std::int32_t>(BuildingDamageState::Ruined));
    REQUIRE(w.buildingState(1) > 0);
    auto loaded = World::loadSnapshot(w.saveSnapshot(), cfg);
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == w.stateHash());
    for (std::uint32_t b = 0; b < w.buildingCount(); ++b) {
        CAPTURE(b);
        CHECK(loaded->buildingState(b) == w.buildingState(b));
        CHECK(loaded->buildingDamage(b) == w.buildingDamage(b));
        CHECK(loaded->buildingFloors(b) == w.buildingFloors(b));
        CHECK(loaded->buildingCapacity(b) == w.buildingCapacity(b));
    }
    // The World's own grid (ruin cells) matches cell by cell.
    const GameplayGrid& ga = *w.grid();
    const GameplayGrid& gb = *loaded->grid();
    REQUIRE(&ga != &gb);
    CHECK(gb.contentHash() == ga.contentHash());
    CHECK(loaded->isRuinCell(w.buildingInfo(0).cells.front()));
    for (int k = 0; k < 400; ++k) {
        w.step();
        loaded->step();
    }
    CHECK(loaded->stateHash() == w.stateHash());
}

TEST_CASE("snapshot: gridless worlds (the movement and armed reference set-ups) round-trip") {
    for (const bool armed : {false, true}) {
        CAPTURE(armed);
        const WorldConfig cfg{
            .seed = 1, .data = armed ? &tables() : nullptr, .formations = &testFormations()};
        const auto make = [&] {
            Host h{World(cfg), {}, std::nullopt};
            const auto rifle = tables().unitIndex("adc_rifle_squad");
            const auto enemy = tables().unitIndex("edp_rifle_squad");
            for (std::uint32_t k = 0; k < 8; ++k) {
                const auto p = PlayerId(k % 2);
                h.world.submit({.player = p,
                                .type = CommandType::SpawnSquad,
                                .target = {Scalar(40 * k), Scalar(p == 0 ? 0 : 300)},
                                .count = 8,
                                .unitType = armed ? (p == 0 ? *rifle : *enemy) : kNoUnitType});
                h.world.submit({.tick = 5,
                                .player = p,
                                .type = CommandType::Move,
                                .squad = k,
                                .target = {Scalar(40 * k), Scalar(p == 0 ? 280 : 20)}});
            }
            return h;
        };
        roundTripRun(make, cfg, 1200, {{0, 1200}, {1, 1200}, {5, 1200}, {6, 1200}, {300, 900}}, 900);
    }
}

TEST_CASE("snapshot: a queued SpawnSquad keeps its heading through a save (version 4, #386)") {
    const WorldConfig cfg{.seed = 2, .formations = &testFormations()};
    World w(cfg);
    w.submit(
        {.tick = 5, .type = CommandType::SpawnSquad, .target = {50, 50}, .count = 3, .heading = {-2, 0}});
    w.stepN(2); // the spawn is still pending
    const auto bytes = w.saveSnapshot();
    auto loaded = World::loadSnapshot(bytes, cfg);
    REQUIRE(loaded);
    REQUIRE(loaded->replay().commands.size() == 1);
    CHECK(loaded->replay().commands[0].heading == Vec2{-2, 0});
    w.stepN(5);
    loaded->stepN(5);
    REQUIRE(loaded->squads().size() == 1);
    CHECK(loaded->squads()[0].heading == Vec2{-1, 0}); // the loaded copy spawns facing it
    CHECK(loaded->stateHash() == w.stateHash());
}

TEST_CASE("snapshot: a squad's slot order round-trips; one that is not a permutation is refused (v5, #420)") {
    const WorldConfig cfg{.seed = 2, .formations = &testFormations()};
    const auto make = [&](std::vector<std::uint32_t> order) {
        World w(cfg);
        w.submit({.type = CommandType::SpawnSquad, .target = {50, 50}, .count = 3});
        w.step();
        WorldTestAccess::setSlotOrder(w, 0, std::move(order));
        return w;
    };
    World ok = make({2, 0, 1});
    auto loaded = World::loadSnapshot(ok.saveSnapshot(), cfg);
    REQUIRE(loaded);
    CHECK(loaded->squads()[0].slotOrder == std::vector<std::uint32_t>{2, 0, 1});
    CHECK(loaded->stateHash() == ok.stateHash());
    ok.stepN(20);
    loaded->stepN(20);
    CHECK(loaded->stateHash() == ok.stateHash());
    // Wrong size, a repeat, a soldier from outside the squad, an index past the soldiers.
    for (const auto& bad : {std::vector<std::uint32_t>{2, 0}, std::vector<std::uint32_t>{2, 2, 0},
                            std::vector<std::uint32_t>{2, 0, 1, 1}, std::vector<std::uint32_t>{0, 1, 7}}) {
        CAPTURE(bad.size());
        CHECK_FALSE(World::loadSnapshot(make(bad).saveSnapshot(), cfg));
    }
}

// #96: a save file is a boundary, so world.h's invariant (soldierCount() <= kMaxSoldiers, squads <=
// kMaxSquads) is checked on load. Commands cannot build a World past a cap, so the "one more" Worlds come
// from WorldTestAccess::spawnUnchecked (World::spawnSquad itself, a consistent World in every other way).
TEST_CASE("snapshot #96: a save with exactly kMaxSoldiers loads; one soldier more is refused") {
    const WorldConfig cfg{.seed = 3, .formations = &testFormations()};
    World w(cfg);
    fillToSoldiers(w, kMaxSoldiers);
    REQUIRE(w.soldierCount() == kMaxSoldiers);
    auto loaded = World::loadSnapshot(w.saveSnapshot(), cfg);
    REQUIRE(loaded);
    CHECK(loaded->soldierCount() == kMaxSoldiers);
    CHECK(loaded->stateHash() == w.stateHash());
    WorldTestAccess::spawnUnchecked(w, 0, {0, 0}, 1);
    REQUIRE(w.soldierCount() == kMaxSoldiers + 1);
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), cfg));
}

TEST_CASE("snapshot #96: a save with exactly kMaxSquads loads; one squad more is refused") {
    const WorldConfig cfg{.seed = 3, .formations = &testFormations()};
    World w(cfg);
    for (std::uint32_t k = 0; k < kMaxSquads; ++k)
        w.submit({.type = CommandType::SpawnSquad, .target = {0, 0}, .count = k == 0 ? 2u : 0u});
    w.step();
    REQUIRE(w.squads().size() == kMaxSquads);
    auto loaded = World::loadSnapshot(w.saveSnapshot(), cfg);
    REQUIRE(loaded);
    CHECK(loaded->squads().size() == kMaxSquads);
    CHECK(loaded->stateHash() == w.stateHash());
    WorldTestAccess::spawnUnchecked(w, 0, {0, 0}, 0);
    REQUIRE(w.squads().size() == kMaxSquads + 1);
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), cfg));
}

// #96: an inert World still writes a (tick 0, empty) save whose fingerprints match its own refused config;
// loading it under that config must not hand back a World.
TEST_CASE("snapshot #96: no snapshot loads under a config the World refuses") {
    WorldConfig bad{.seed = 3, .formations = &testFormations()};
    bad.vehicleArriveRadius = 0;
    const World inert(bad);
    REQUIRE_FALSE(inert.configError().empty());
    CHECK_FALSE(World::loadSnapshot(inert.saveSnapshot(), bad));
    // The same bytes' shape under a good config loads (so the refusal above is the config's).
    const WorldConfig good{.seed = 3, .formations = &testFormations()};
    CHECK(World::loadSnapshot(World(good).saveSnapshot(), good));
}

TEST_CASE("snapshot: the config's seed is ignored; the snapshot's is used") {
    WorldConfig cfg = sliceConfig();
    World w(cfg);
    submitScenario(w, slice().scenario);
    w.stepN(30);
    cfg.seed = 999;
    auto loaded = World::loadSnapshot(w.saveSnapshot(), cfg);
    REQUIRE(loaded);
    CHECK(loaded->replay().seed == 1);
    CHECK(loaded->stateHash() == w.stateHash());
}

TEST_CASE("snapshot: a load refuses other static input, another version and damaged bytes") {
    // A small armed gridless world keeps the every-prefix loop quick.
    const WorldConfig cfg{.seed = 7, .data = &tables()};
    World w(cfg);
    w.submit({.player = 0,
              .type = CommandType::SpawnSquad,
              .target = {0, 0},
              .unitType = *tables().unitIndex("adc_rifle_squad")});
    w.submit({.player = 1,
              .type = CommandType::SpawnSquad,
              .target = {0, 200},
              .unitType = *tables().unitIndex("edp_rifle_squad")});
    w.submit({.tick = 3, .player = 0, .type = CommandType::Move, .squad = 0, .target = {0, 100}});
    w.stepN(60);
    const auto bytes = w.saveSnapshot();
    REQUIRE(World::loadSnapshot(bytes, cfg));

    SUBCASE("other data, grid, victory, sides or tunables") {
        DataTables other = tables();
        other.units.push_back(other.units.front());
        other.units.back().id = "test_extra";
        CHECK_FALSE(World::loadSnapshot(bytes, WorldConfig{.seed = 7, .data = &other}));
        CHECK_FALSE(World::loadSnapshot(bytes, WorldConfig{.seed = 7, .formations = &testFormations()}));
        // #469: a replacement formation table is part of the config fingerprint (the data's own table is in
        // the data hash): any replacement, or a different one, refuses the load.
        FormationTable wider = testFormations();
        wider.row(Formation::Wedge).sideSpacingM = 7;
        CHECK_FALSE(
            World::loadSnapshot(bytes, WorldConfig{.seed = 7, .data = &tables(), .formations = &wider}));
        CHECK_FALSE(World::loadSnapshot(
            bytes, WorldConfig{.seed = 7, .data = &tables(), .formations = &testFormations()}));
        auto grid = GameplayGrid::create(64, 64);
        REQUIRE(grid);
        grid->rebuildCosts(openRules());
        CHECK_FALSE(World::loadSnapshot(bytes, WorldConfig{.seed = 7, .data = &tables(), .grid = &*grid}));
        VictoryConfig v;
        v.points.push_back({.id = "p", .name = "p", .centre = {0, 100}, .radius = 20});
        CHECK_FALSE(World::loadSnapshot(bytes, WorldConfig{.seed = 7, .data = &tables(), .victory = &v}));
        std::vector<ScenarioSide> sides(1);
        sides[0].player = 0;
        sides[0].startZone = {{0, 0}, {10, 0}, {10, 10}};
        CHECK_FALSE(World::loadSnapshot(bytes, WorldConfig{.seed = 7, .data = &tables(), .sides = &sides}));
        WorldConfig slower = cfg;
        slower.soldierSpeed = Scalar(1.5);
        CHECK_FALSE(World::loadSnapshot(bytes, slower));
        WorldConfig budget = cfg;
        budget.pathExpansionsPerTick = 100;
        CHECK_FALSE(World::loadSnapshot(bytes, budget));
    }
    SUBCASE("every truncation, a trailing byte, another version or kind") {
        for (std::size_t n = 0; n < bytes.size(); ++n)
            REQUIRE_FALSE(World::loadSnapshot(std::span(bytes.data(), n), cfg));
        auto longer = bytes;
        longer.push_back(0);
        CHECK_FALSE(World::loadSnapshot(longer, cfg));
        auto version = bytes;
        version[4] = static_cast<std::uint8_t>(kSnapshotVersion + 1);
        CHECK_FALSE(World::loadSnapshot(version, cfg));
        auto kind = bytes;
        kind[0] ^= 1;
        CHECK_FALSE(World::loadSnapshot(kind, cfg));
        Commander c(0, level(), 7);
        CHECK_FALSE(World::loadSnapshot(c.saveSnapshot(), cfg));
    }
    SUBCASE("a bad index or enum is refused, not followed") {
        // Flip one byte in every 7th position: each load either fails cleanly or gives a World that re-saves
        // to exactly the bytes it read (it took every value as written, nothing half-applied or clamped).
        std::size_t refused = 0;
        for (std::size_t k = 8; k < bytes.size(); k += 7) {
            auto bad = bytes;
            bad[k] ^= 0xFF;
            auto loaded = World::loadSnapshot(bad, cfg);
            if (!loaded) {
                ++refused;
                continue;
            }
            CHECK(loaded->saveSnapshot() == bad);
        }
        CHECK(refused > 0);
    }
}

TEST_CASE("snapshot: commanders and delegations refuse another level and damaged bytes") {
    const WorldConfig cfg = sliceConfig();
    Host h{World(cfg), {}, Delegation(0, level(), cfg.seed)};
    submitScenario(h.world, slice().scenario);
    h.ai.emplace_back(PlayerId(1), level(), cfg.seed);
    h.step();
    const std::vector<std::uint32_t> a{0, 1, 2};
    REQUIRE(h.del->handOver(h.world, a, pointIndex("village")) == 1);
    while (h.world.tick() < 300)
        h.step();
    const auto cBytes = h.ai[0].saveSnapshot();
    const auto dBytes = h.del->saveSnapshot();
    REQUIRE(Commander::loadSnapshot(cBytes, level()));
    REQUIRE(Delegation::loadSnapshot(dBytes, level()));

    AiLevel other = level();
    other.aggression += Scalar(0.1);
    CHECK_FALSE(Commander::loadSnapshot(cBytes, other));
    CHECK_FALSE(Delegation::loadSnapshot(dBytes, other));
    // Each blob kind only loads as itself.
    CHECK_FALSE(Commander::loadSnapshot(dBytes, level()));
    CHECK_FALSE(Delegation::loadSnapshot(cBytes, level()));
    for (std::size_t n = 0; n < cBytes.size(); ++n)
        REQUIRE_FALSE(Commander::loadSnapshot(std::span(cBytes.data(), n), level()));
    for (std::size_t n = 0; n < dBytes.size(); ++n)
        REQUIRE_FALSE(Delegation::loadSnapshot(std::span(dBytes.data(), n), level()));
    auto longer = dBytes;
    longer.push_back(0);
    CHECK_FALSE(Delegation::loadSnapshot(longer, level()));
}

TEST_CASE("snapshot: the encoding is little-endian with exact float bits") {
    SnapshotWriter out;
    out.u32(0x01020304);
    out.f32(-0.0f);
    out.u64(0x1122334455667788ull);
    const std::vector<std::uint8_t> expect{0x04, 0x03, 0x02, 0x01, 0x00, 0x00, 0x00, 0x80,
                                           0x88, 0x77, 0x66, 0x55, 0x44, 0x33, 0x22, 0x11};
    CHECK(out.bytes() == expect);
    SnapshotReader in(out.bytes());
    CHECK(in.u32() == 0x01020304u);
    const float z = in.f32();
    CHECK(std::signbit(z));
    CHECK(in.u64() == 0x1122334455667788ull);
    CHECK(in.atEnd());
    CHECK(in.ok());
    CHECK(in.u8() == 0); // past the end: fails, reads 0
    CHECK_FALSE(in.ok());
}

TEST_CASE("snapshot: a soldier's formation side round-trips (v17, #106)") {
    const WorldConfig cfg{.seed = 2, .formations = &testFormations()};
    World w(cfg);
    w.submit({.type = CommandType::SpawnSquad, .target = {50, 50}, .count = 3});
    w.step();
    WorldTestAccess::setSide(w, 2, 0); // m2 moved to the right
    auto loaded = World::loadSnapshot(w.saveSnapshot(), cfg);
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == w.stateHash());
    World other(cfg);
    other.submit({.type = CommandType::SpawnSquad, .target = {50, 50}, .count = 3});
    other.step();
    CHECK(loaded->stateHash() != other.stateHash()); // the side survived the save
}
