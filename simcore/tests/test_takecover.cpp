// Taking cover when a squad halts (#173; docs/design/formations.md section 11). T-COV-4 .. T-COV-13 are the
// design's acceptance tests (section 11.10), each with its isolation case. Unless stated: a 128 x 128 open
// grid (256 m) with wall cells (x, 60) for x = 40..60, generic soldiers (infantry, unarmed), one-man squads
// of player 0 at (101, 101) m, and the repository's data (take_cover as shipped: radius 8, guess 100 m).
#include <doctest/doctest.h>

#include <filesystem>
#include <fstream>
#include <functional>
#include <optional>
#include <sstream>
#include <string>

#include "simcore/data.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const DataTables& realData() {
    static const DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    return r.tables;
}

DataTables withRadius(std::int32_t radius) {
    DataTables d = realData();
    d.combat->takeCoverRadiusCells = radius;
    return d;
}

// The design's test grid: `fill` terrain everywhere, `wall` features at (x, 60) for x = wallLo..wallHi, then
// `extra` (for water and the like), costs from the repository's terrain rules.
GameplayGrid testGrid(Feature wall = Feature::Wall, TerrainClass fill = TerrainClass::Open,
                      std::uint32_t wallLo = 40, std::uint32_t wallHi = 60,
                      const std::function<void(GameplayGrid&)>& extra = {}) {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    for (std::uint32_t y = 0; y < 128; ++y)
        for (std::uint32_t x = 0; x < 128; ++x)
            g->setTerrain(x, y, fill);
    for (std::uint32_t x = wallLo; x <= wallHi; ++x)
        g->setFeature(x, 60, wall);
    if (extra) extra(*g);
    g->rebuildCosts(realData().terrain);
    return *g;
}

const Vec2 kHome{101, 101};

Command spawnGeneric(Vec2 at, std::uint32_t count = 1, PlayerId p = 0) {
    Command c;
    c.player = p;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.count = count;
    return c;
}

Command spawnTyped(Vec2 at, std::uint32_t unitType, PlayerId p = 0) {
    Command c = spawnGeneric(at, 0, p);
    c.unitType = unitType;
    return c;
}

Command move(std::uint32_t squad, Vec2 to, Tick tick) {
    Command c;
    c.tick = tick;
    c.type = CommandType::Move;
    c.squad = squad;
    c.target = to;
    return c;
}

Command stop(std::uint32_t squad, Tick tick) {
    Command c;
    c.tick = tick;
    c.type = CommandType::Stop;
    c.squad = squad;
    return c;
}

// Spawns jitter by up to 1 m: after the spawn tick, put soldier i exactly on `at`, so the numbers of 11.10
// hold to the cell. Orders then go in from the next tick.
void pin(World& w, std::uint32_t i, Vec2 at) {
    WorldTestAccess::place(w, i, at);
}

// "Ends at P": within 0.25 m of P at tick 400 and still there at tick 600 (formations.md 11.10).
bool endsAt(World& w, std::uint32_t i, Vec2 p) {
    while (w.tick() < 400)
        w.step();
    const Scalar at400 = length(w.soldierPosition(i) - p);
    while (w.tick() < 600)
        w.step();
    const Scalar at600 = length(w.soldierPosition(i) - p);
    INFO("soldier ", i, " at (", w.soldierPosition(i).x, ", ", w.soldierPosition(i).y, ")");
    return at400 <= Scalar(0.25) && at600 <= Scalar(0.25);
}

bool coverCellIs(const World& w, std::uint32_t i, CellXY c) {
    const auto cell = w.soldierCoverCell(i);
    return cell && *cell == c;
}

// Steps until squad s halts (moving true -> false), at most 600 more ticks. Returns the tick it halted on.
Tick runToHalt(World& w, std::uint32_t s) {
    bool wasMoving = false;
    const Tick end = w.tick() + 600;
    while (w.tick() < end) {
        w.step();
        if (wasMoving && !w.squads()[s].moving) return w.tick();
        wasMoving = w.squads()[s].moving;
    }
    FAIL("squad ", s, " never halted");
    return kNeverTick;
}

// One soldier of squad 0 at home, ordered on tick 1 to `to`.
World oneMan(const GameplayGrid& g, const DataTables& d, Vec2 to) {
    World w({.seed = 173, .data = &d, .grid = &g});
    w.submit(spawnGeneric(kHome));
    w.step();
    pin(w, 0, kHome);
    w.submit(move(0, to, 1));
    return w;
}

} // namespace

TEST_CASE("take cover: take_cover loads from combat_rules.json, is range-checked and in the content hash") {
    CHECK(realData().combat->takeCoverRadiusCells == 8);
    CHECK(realData().combat->takeCoverGuessAheadM == Scalar(100));
    CHECK(withRadius(0).contentHash() != realData().contentHash());
    DataTables guess = realData();
    guess.combat->takeCoverGuessAheadM = Scalar(50);
    CHECK(guess.contentHash() != realData().contentHash());

    const std::string text = [] {
        std::ifstream in(std::filesystem::path(CONTENTION_DATA_DIR) / "combat_rules.json", std::ios::binary);
        std::ostringstream ss;
        ss << in.rdbuf();
        return ss.str();
    }();
    const auto parses = [&](const std::string& from, const std::string& to) {
        std::string changed = text;
        const auto at = changed.find(from);
        REQUIRE(at != std::string::npos);
        changed.replace(at, from.size(), to);
        DataLoadResult r;
        parseCombatRulesJson(changed, "combat_rules.json", r);
        return r.ok();
    };
    CHECK(parses("\"radius_cells\": 8", "\"radius_cells\": 0"));
    CHECK(parses("\"radius_cells\": 8", "\"radius_cells\": 16"));
    CHECK_FALSE(parses("\"radius_cells\": 8", "\"radius_cells\": 17"));
    CHECK_FALSE(parses("\"radius_cells\": 8", "\"radius_cells\": -1"));
    CHECK_FALSE(parses("\"guess_ahead_m\": 100.0", "\"guess_ahead_m\": 0"));
    CHECK_FALSE(parses("\"guess_ahead_m\": 100.0", "\"guess_ahead_m\": 1001"));
    CHECK(parses("\"guess_ahead_m\": 100.0", "\"guess_ahead_m\": 1000"));
    CHECK_FALSE(parses("\"take_cover\"", "\"take_cover_x\""));
}

TEST_CASE("take cover: T-COV-4 a soldier halting beside a wall steps behind it") {
    const GameplayGrid g = testGrid();
    World w = oneMan(g, realData(), {101, 111});
    const Tick halted = runToHalt(w, 0);
    CHECK(halted < 200);
    CHECK(coverCellIs(w, 0, {50, 58})); // set on the halt tick
    // Q is guessed 100 m ahead of the halt along the heading (north): cell (50, 105).
    REQUIRE(w.squadCoverThreat(0));
    CHECK(cellOf(*w.squadCoverThreat(0)) == CellXY{50, 105});
    bool movedAgain = false;
    for (Tick t = w.tick(); t < 400; ++t) {
        w.step();
        movedAgain |= w.squads()[0].moving;
    }
    CHECK_FALSE(movedAgain); // the squad stays halted while he walks to cover
    CHECK(endsAt(w, 0, {101, 117}));
    CHECK(coverCellIs(w, 0, {50, 58}));
    CHECK(w.soldierCoverRank(0) == 2);

    SUBCASE("isolation: radius 0 (off) or 2 (y = 58 is 3 cells away) keeps him where he halted") {
        for (const std::int32_t radius : {0, 2}) {
            CAPTURE(radius);
            const DataTables d = withRadius(radius);
            World off = oneMan(g, d, {101, 111});
            CHECK(endsAt(off, 0, {101, 111}));
            CHECK(coverCellIs(off, 0, {50, 55}));
            CHECK(off.soldierCoverRank(0) == 0);
        }
    }
}

TEST_CASE("take cover: T-COV-5 a known threat is the spotted enemy; a man already in cover stays") {
    const GameplayGrid g = testGrid();
    const Vec2 enemyAt{101, 201};
    for (const Vec2 to : {Vec2{101, 111}, Vec2{101, 117}}) {
        CAPTURE(to.y);
        World w({.seed = 173, .data = &realData(), .grid = &g});
        w.submit(spawnGeneric(kHome));
        w.submit(spawnGeneric(enemyAt, 1, 1)); // soldier 1, stationary, spotted from tick 0
        w.step();
        pin(w, 0, kHome);
        pin(w, 1, enemyAt);
        w.submit(move(0, to, 1));
        runToHalt(w, 0);
        REQUIRE(w.squadCoverThreat(0));
        CHECK(*w.squadCoverThreat(0) == enemyAt); // rule 2, not the guess
        const Vec2 haltedAt = w.soldierPosition(0);
        CHECK(coverCellIs(w, 0, {50, 58}));
        CHECK(endsAt(w, 0, {101, 117}));
        if (to.y == 117) CHECK(w.soldierPosition(0) == haltedAt); // in cover at the halt: does not move
    }
}

TEST_CASE("take cover: T-COV-6 two men halting together do not pick the same cell") {
    const GameplayGrid g = testGrid();
    World w({.seed = 173, .data = &realData(), .grid = &g});
    w.submit(spawnGeneric(kHome)); // A: squad 0, soldier 0
    w.submit(spawnGeneric(kHome)); // B: squad 1, soldier 1
    w.step();
    pin(w, 0, kHome);
    pin(w, 1, kHome);
    w.submit(move(0, {101, 111}, 1));
    w.submit(move(1, {101, 111}, 1));
    Tick haltA = kNeverTick, haltB = kNeverTick;
    while (w.tick() < 600 && (haltA == kNeverTick || haltB == kNeverTick)) {
        const bool a = w.squads()[0].moving, b = w.squads()[1].moving;
        w.step();
        if (a && !w.squads()[0].moving) haltA = w.tick();
        if (b && !w.squads()[1].moving) haltB = w.tick();
    }
    CHECK(haltA == haltB);
    CHECK(endsAt(w, 0, {101, 117}));
    CHECK(coverCellIs(w, 0, {50, 58}));
    // (49, 58) and (51, 58) tie at distance^2 10: the lower x wins.
    CHECK(endsAt(w, 1, {99, 117}));
    CHECK(coverCellIs(w, 1, {49, 58}));
}

TEST_CASE("take cover: T-COV-7 a spot the threat cannot see counts as cover") {
    const GameplayGrid g = testGrid(Feature::Hedge);
    World w = oneMan(g, realData(), {101, 111});
    CHECK(endsAt(w, 0, {101, 111}));
    CHECK(coverCellIs(w, 0, {50, 55}));
    CHECK(w.soldierCoverRank(0) == 2);
    // Isolation: by cover class alone he would move. His cell has no cover against Qc, the hedge-side cell
    // (50, 58) has light cover: only "hidden" (the hedge blocks sight beyond peek range) keeps him.
    const CombatRules& rules = *realData().combat;
    const CellXY q{50, 105};
    CHECK(coverAgainst(&g, rules, {50, 55}, q, true).cover == CoverClass::None);
    CHECK(coverAgainst(&g, rules, {50, 58}, q, true).cover == CoverClass::Light);
    CHECK(losOpacity(&g, rules, {50, 55}, q) >= Scalar(1));
}

TEST_CASE("take cover: T-COV-8 a guessed threat never pulls a man out of light cover; a known one does") {
    const GameplayGrid g = testGrid(Feature::Wall, TerrainClass::Urban);
    World guessed = oneMan(g, realData(), {101, 111});
    CHECK(endsAt(guessed, 0, {101, 111}));
    CHECK(coverCellIs(guessed, 0, {50, 55}));
    CHECK(guessed.soldierCoverRank(0) == 1);

    World known({.seed = 173, .data = &realData(), .grid = &g});
    known.submit(spawnGeneric(kHome));
    known.submit(spawnGeneric({101, 201}, 1, 1));
    known.step();
    pin(known, 0, kHome);
    pin(known, 1, {101, 201});
    known.submit(move(0, {101, 111}, 1));
    CHECK(endsAt(known, 0, {101, 117})); // heavy beats light against a known threat
    CHECK(coverCellIs(known, 0, {50, 58}));
    CHECK(known.soldierCoverRank(0) == 2);
}

TEST_CASE("take cover: T-COV-9 the straight walk to the cover cell must be clear") {
    const auto water = [](GameplayGrid& g) {
        for (std::uint32_t y = 53; y <= 59; ++y)
            g.setTerrain(52, y, TerrainClass::Water);
    };
    const GameplayGrid g = testGrid(Feature::Wall, TerrainClass::Open, 54, 60, water);
    World w = oneMan(g, realData(), {101, 111});
    CHECK(endsAt(w, 0, {101, 111}));
    CHECK(coverCellIs(w, 0, {50, 55}));

    // Isolation: without the water he goes to the nearest wall cell's shelter, east.
    const GameplayGrid dry = testGrid(Feature::Wall, TerrainClass::Open, 54, 60);
    World d = oneMan(dry, realData(), {101, 111});
    CHECK(endsAt(d, 0, {109, 117}));
    CHECK(coverCellIs(d, 0, {54, 58}));
}

TEST_CASE("take cover: T-COV-10 who takes cover, and giving it up") {
    const GameplayGrid g = testGrid();

    SUBCASE("a Move gives cover up at once and he walks back") {
        World w = oneMan(g, realData(), {101, 111});
        w.stepN(300);
        REQUIRE(coverCellIs(w, 0, {50, 58}));
        REQUIRE(length(w.soldierPosition(0) - Vec2{101, 117}) <= Scalar(0.25));
        w.submit(move(0, kHome, w.tick()));
        w.step();
        CHECK_FALSE(w.soldierCoverCell(0));
        CHECK(w.squads()[0].moving);
        runToHalt(w, 0);
        // Home has no rank-2 cell within 8 cells (the wall's shelter is 9 rows north): he stays there.
        CHECK(length(w.soldierPosition(0) - kHome) <= Scalar(0.25));
        CHECK(coverCellIs(w, 0, {50, 50}));
    }

    SUBCASE("vehicles never take cover") {
        const auto mbt = realData().unitIndex("adc_mbt");
        REQUIRE(mbt);
        World w({.seed = 173, .data = &realData(), .grid = &g});
        w.submit(spawnTyped(kHome, *mbt));
        w.step();
        pin(w, 0, kHome);
        w.submit(move(0, {101, 111}, 1));
        runToHalt(w, 0);
        w.stepN(50);
        CHECK_FALSE(w.soldierCoverCell(0));
        CHECK(w.soldierCoverRank(0) == 0);
        CHECK(w.squadCoverThreat(0)); // Q is still stored (11.11)
    }

    SUBCASE("a dead man reserves nothing") {
        World w({.seed = 173, .data = &realData(), .grid = &g});
        w.submit(spawnGeneric(kHome));
        w.submit(spawnGeneric(kHome));
        w.step();
        pin(w, 0, kHome);
        pin(w, 1, kHome);
        w.submit(move(0, {101, 111}, 1));
        w.submit(move(1, {101, 111}, 1));
        CHECK(endsAt(w, 0, {101, 117}));
        WorldTestAccess::kill(w, 0);
        w.submit(spawnGeneric(kHome)); // C: squad 2, soldier 2
        w.step();
        pin(w, 2, kHome);
        w.submit(move(2, {101, 111}, w.tick()));
        runToHalt(w, 2);
        CHECK(coverCellIs(w, 2, {50, 58}));
        CHECK(coverCellIs(w, 1, {49, 58}));
    }
}

TEST_CASE("take cover: a soldier killed in combat gives his cover cell up") {
    const GameplayGrid g = testGrid();
    const auto rifles = realData().unitIndex("edp_rifle_squad");
    REQUIRE(rifles);
    World w = oneMan(g, realData(), {101, 111});
    for (Tick t = w.tick(); t < 300; ++t)
        w.step();
    REQUIRE(coverCellIs(w, 0, {50, 58}));
    w.submit(spawnTyped({101, 97}, *rifles, 1)); // 20 m south: no wall in the way
    bool died = false;
    while (!died && w.tick() < 2000) {
        const bool hadCover = w.soldierCoverCell(0).has_value();
        const bool wasMoving = w.squads()[0].moving;
        w.step();
        for (const auto& e : w.events())
            if (e.type == CombatEventType::Kill && e.target == 0) {
                died = true;
                // Killed while halted in cover (not after a broken run, which releases it by itself).
                if (hadCover && !wasMoving) CHECK_FALSE(w.soldierCoverCell(0));
            }
    }
    REQUIRE(died);
    CHECK_FALSE(w.soldierCoverCell(0));
}

TEST_CASE("take cover: T-COV-11 Stop on a wall cell, and a rallying squad") {
    const GameplayGrid g = testGrid();

    SUBCASE("a man on a wall cell keeps it when told Stop") {
        World w({.seed = 173, .data = &realData(), .grid = &g});
        w.submit(spawnGeneric({101, 121}));
        w.step();
        pin(w, 0, {101, 121});
        w.submit(stop(0, 1));
        w.step();
        CHECK(coverCellIs(w, 0, {50, 60}));
        CHECK(endsAt(w, 0, {101, 121}));
        CHECK(w.soldierCoverRank(0) == 2);
    }

    SUBCASE("a squad that rallies takes cover against its threat") {
        World w({.seed = 173, .data = &realData(), .grid = &g});
        w.submit(spawnGeneric({101, 111}, 4));
        w.step();
        const Vec2 threat{101, 211};
        for (std::uint32_t i = 0; i < 4; ++i)
            WorldTestAccess::setSuppression(w, i, 85, SuppressionState::Pinned, w.tick(), threat);
        w.step();
        REQUIRE(w.squads()[0].broken);
        bool rallied = false;
        while (!rallied && w.tick() < 1000) {
            w.step();
            for (const auto& e : w.events())
                rallied |= e.type == CombatEventType::SquadRallied && e.squad == 0;
        }
        REQUIRE(rallied);
        for (std::uint32_t i = 0; i < 4; ++i)
            if (w.soldierAlive(i)) CHECK(w.soldierCoverCell(i));
        REQUIRE(w.squadCoverThreat(0));
        CHECK(*w.squadCoverThreat(0) == threat); // 11.3 rule 1
    }
}

namespace {

struct HoldWall {
    MapLoadResult map;
    ScenarioLoadResult scenario;
};

const HoldWall& holdWall() {
    static const HoldWall h = [] {
        const auto dir = std::filesystem::path(CONTENTION_DATA_DIR) / "maps/greybox_01";
        HoldWall out;
        out.map = loadMapFile(dir / "map.json", realData().terrain);
        out.scenario = loadScenarioFile(dir / "scenario_hold_wall.json", realData());
        return out;
    }();
    REQUIRE(h.map.ok());
    REQUIRE(h.scenario.ok());
    return h;
}

WorldConfig holdWallConfig(const DataTables& d) {
    const HoldWall& h = holdWall();
    return {.seed = 1, .data = &d, .grid = &h.map.map->grid, .victory = &*h.scenario.scenario->victory};
}

// T-COV-12's run: simcli --seed 1 --ticks 9600 ... --scenario hold_wall --advance-to 620,428.
World runHoldWall(const DataTables& d, std::size_t& coverHits) {
    World w(holdWallConfig(d));
    submitScenario(w, *holdWall().scenario.scenario);
    submitScenarioAdvance(w, *holdWall().scenario.scenario, {620, 428});
    coverHits = 0;
    for (int t = 0; t < 9600; ++t) {
        w.step();
        for (const auto& e : w.events())
            coverHits += e.type == CombatEventType::CoverHit;
    }
    return w;
}

} // namespace

TEST_CASE("take cover: T-COV-12 defenders halting by the map 01 wall take hits in it") {
    std::size_t on = 0, off = 0;
    runHoldWall(realData(), on);
    const DataTables d0 = withRadius(0);
    runHoldWall(d0, off);
    CHECK(on > 0);
    CHECK(off == 0);
}

TEST_CASE("take cover: T-COV-13 taking cover is deterministic and replays") {
    SUBCASE("T-COV-6 twice, and from its replay") {
        const GameplayGrid g = testGrid();
        const auto run = [&] {
            World w({.seed = 173, .data = &realData(), .grid = &g});
            w.submit(spawnGeneric(kHome));
            w.submit(spawnGeneric(kHome));
            w.submit(move(0, {101, 111}, 0));
            w.submit(move(1, {101, 111}, 0));
            w.stepN(600);
            return w;
        };
        const World a = run(), b = run();
        CHECK(a.stateHash() == b.stateHash());
        const World r = World::fromReplay(a.replay(), 600, {.data = &realData(), .grid = &g});
        CHECK(r.stateHash() == a.stateHash());
        CHECK(a.soldierCoverCell(0));
        CHECK(a.soldierCoverCell(1));
    }

    SUBCASE("T-COV-12 twice, and from its replay") {
        std::size_t h1 = 0, h2 = 0;
        const World a = runHoldWall(realData(), h1);
        const World b = runHoldWall(realData(), h2);
        CHECK(h1 == h2);
        CHECK(a.stateHash() == b.stateHash());
        const World r = World::fromReplay(a.replay(), 9600, holdWallConfig(realData()));
        CHECK(r.stateHash() == a.stateHash());
    }
}
