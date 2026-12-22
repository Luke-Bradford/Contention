// Taking cover when a squad halts (#173; docs/design/formations.md section 11). T-COV-4 .. T-COV-13 are the
// design's acceptance tests (section 11.10), each with its isolation case. Unless stated: a 128 x 128 open
// grid (256 m) with wall cells (x, 60) for x = 40..60, generic soldiers (infantry, unarmed), one-man squads
// of player 0 at (101, 101) m, and the repository's data (take_cover as shipped: radius 8, guess 100 m).
#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <deque>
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
    // #823 (formations.md 13.8): the two under-fire keys are required and range-checked, each limit alone.
    CHECK(realData().combat->takeCoverUnderFireRadiusCells == 3);
    CHECK(realData().combat->takeCoverUnderFireGapS == Scalar(5));
    CHECK(parses("\"under_fire_radius_cells\": 3", "\"under_fire_radius_cells\": 0"));
    CHECK(parses("\"under_fire_radius_cells\": 3", "\"under_fire_radius_cells\": 8"));
    CHECK_FALSE(parses("\"under_fire_radius_cells\": 3", "\"under_fire_radius_cells\": 9"));
    CHECK_FALSE(parses("\"under_fire_radius_cells\": 3", "\"under_fire_radius_cells\": -1"));
    CHECK_FALSE(parses("\"under_fire_gap_s\": 5.0", "\"under_fire_gap_s\": 0"));
    CHECK_FALSE(parses("\"under_fire_gap_s\": 5.0", "\"under_fire_gap_s\": 60.5"));
    CHECK(parses("\"under_fire_gap_s\": 5.0", "\"under_fire_gap_s\": 60"));
    CHECK_FALSE(parses("\"under_fire_gap_s\": 5.0", "\"under_fire_gap_x\": 5.0"));
    CHECK_FALSE(parses("\"under_fire_radius_cells\": 3", "\"under_fire_radius_x\": 3"));
    DataTables ufRadius = realData(), ufGap = realData();
    ufRadius.combat->takeCoverUnderFireRadiusCells = 0;
    ufGap.combat->takeCoverUnderFireGapS = Scalar(6);
    CHECK(ufRadius.contentHash() != realData().contentHash());
    CHECK(ufGap.contentHash() != realData().contentHash());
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

// #420 (lead ruling): taking cover after a move that re-slots the squad, by construction (T-COV-12 runs with
// re-slotting off). A 3-man wedge spawned facing south is ordered 10 m north: an about-turn, so the men take
// the nearest slots and the formation faces north at once; it halts 9 m short of the wall, threat guessed
// ahead (rule 3), and every man steps into a cell behind the wall.
TEST_CASE("take cover: after a re-slotting about-turn every man still takes cover (#420)") {
    const GameplayGrid g = testGrid();
    const auto run = [&](const DataTables& d) {
        World w({.seed = 173, .data = &d, .grid = &g});
        Command c = spawnGeneric(kHome, 3);
        c.heading = {0, -1};
        w.submit(c);
        w.step();
        pin(w, 0, kHome);
        pin(w, 1, {96, 106}); // slot 1 facing south (west, behind = north)
        pin(w, 2, {106, 106});
        w.submit(move(0, {101, 111}, 1));
        w.step();
        CHECK(w.squads()[0].slotOrder == std::vector<std::uint32_t>{2, 1, 0}); // re-slotted
        CHECK(w.squads()[0].heading == Vec2{0, 1});
        runToHalt(w, 0);
        w.stepN(200); // time to walk into cover
        int covered = 0;
        for (std::uint32_t i = 0; i < 3; ++i) {
            CAPTURE(i);
            const auto cell = w.soldierCoverCell(i);
            if (cell && cell->y == 58 && w.soldierCoverRank(i) > 0) ++covered;
        }
        return covered;
    };
    CHECK(run(realData()) == 3);
    CHECK(run(withRadius(0)) == 0); // isolation: without taking cover nobody is behind the wall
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

// ---- #212: "walking to cover" (formations.md 11.7), the read behind the HUD's `Taking cover` label ----

TEST_CASE("take cover: a man sent to a new cell is walking to cover until he is within arriveRadius of it") {
    const GameplayGrid g = testGrid();
    World w = oneMan(g, realData(), {101, 111}); // T-COV-4: halts at (101, 111), sent to cell (50, 58)
    const Vec2 centre = GameplayGrid::cellCentre(50, 58);
    REQUIRE(centre == Vec2{101, 117});
    int walkingTicks = 0;
    bool arrived = false;
    while (w.tick() < 400) {
        w.step();
        // Before the halt he has no cover cell; from the halt on, the design's rule from its own inputs.
        const bool want =
            w.soldierCoverCell(0).has_value() && length(w.soldierPosition(0) - centre) > Scalar(0.25);
        CAPTURE(w.tick());
        CHECK(w.soldierWalkingToCover(0) == want);
        CHECK(w.squadTakingCover(0) == want);
        if (w.squads()[0].moving) CHECK_FALSE(w.squadTakingCover(0));
        walkingTicks += want;
        if (walkingTicks > 0 && !want) arrived = true;
        if (arrived) CHECK_FALSE(want); // once there he stays there
    }
    CHECK(walkingTicks >= 45); // about 6 m at 2.2 m/s and 20 ticks a second: some 55 ticks
    REQUIRE(arrived);

    SUBCASE("arrived, then a second Stop keeps him there: not walking") {
        w.submit(stop(0, w.tick()));
        w.stepN(3);
        CHECK(coverCellIs(w, 0, {50, 58}));
        CHECK_FALSE(w.soldierWalkingToCover(0));
        CHECK_FALSE(w.squadTakingCover(0));
    }
    SUBCASE("a Move gives the cover cell up: not walking to cover") {
        w.submit(move(0, kHome, w.tick()));
        w.step();
        CHECK_FALSE(w.soldierWalkingToCover(0));
        CHECK_FALSE(w.squadTakingCover(0));
        // Even with his goal back on the old cell's centre, 6 m off and the squad halted: he has no cover
        // cell any more, and the cell he had does not count.
        REQUIRE_FALSE(w.soldierCoverCell(0).has_value());
        WorldTestAccess::setGoal(w, 0, centre);
        WorldTestAccess::setPosition(w, 0, centre + Vec2{0, -6});
        WorldTestAccess::setMoving(w, 0, false);
        CHECK_FALSE(w.soldierWalkingToCover(0));
        CHECK_FALSE(w.squadTakingCover(0));
    }
    SUBCASE("the three inputs, each alone") {
        // Further than arriveRadius (0.25 m) from the centre, strictly.
        WorldTestAccess::setPosition(w, 0, centre + Vec2{Scalar(0.25), 0});
        CHECK_FALSE(w.soldierWalkingToCover(0));
        WorldTestAccess::setPosition(w, 0, centre + Vec2{Scalar(0.26), 0});
        CHECK(w.soldierWalkingToCover(0));
        WorldTestAccess::setPosition(w, 0, centre + Vec2{0, -6});
        CHECK(w.soldierWalkingToCover(0));
        // The goal is the cell's centre within 0.01 m: float noise counts, another goal does not.
        WorldTestAccess::setGoal(w, 0, centre + Vec2{Scalar(0.005), 0});
        CHECK(w.soldierWalkingToCover(0));
        WorldTestAccess::setGoal(w, 0, centre + Vec2{Scalar(0.02), 0});
        CHECK_FALSE(w.soldierWalkingToCover(0));
        WorldTestAccess::setGoal(w, 0, w.soldierPosition(0)); // "stayed": the goal is where he stands
        CHECK_FALSE(w.soldierWalkingToCover(0));
        WorldTestAccess::setGoal(w, 0, centre);
        REQUIRE(w.squadTakingCover(0));
        // The squad's label needs a halted squad; the man's own answer does not change.
        WorldTestAccess::setMoving(w, 0, true);
        CHECK_FALSE(w.squadTakingCover(0));
        CHECK(w.soldierWalkingToCover(0));
        WorldTestAccess::setMoving(w, 0, false);
        CHECK(w.squadTakingCover(0));
        // Pure reads: asking changed nothing.
        const std::uint64_t hash = w.stateHash();
        (void)w.soldierWalkingToCover(0);
        (void)w.squadTakingCover(0);
        CHECK(w.stateHash() == hash);
        // A dead man walks nowhere (the test kill leaves his cover cell set, so this is the hp test).
        WorldTestAccess::kill(w, 0);
        REQUIRE(w.soldierCoverCell(0).has_value());
        CHECK_FALSE(w.soldierWalkingToCover(0));
        CHECK_FALSE(w.squadTakingCover(0));
    }
}

TEST_CASE("take cover: a man who stays where he halted is never walking to cover") {
    // formations.md 11.7's example: stayed at (100.4, 116.5) in the cell centred (101, 117). Reading only
    // the distance from the centre would call him "taking cover" for good.
    const GameplayGrid g = testGrid();
    const Vec2 enemyAt{101, 201};
    World w({.seed = 173, .data = &realData(), .grid = &g});
    w.submit(spawnGeneric(kHome));
    w.submit(spawnGeneric(enemyAt, 1, 1));
    w.step();
    pin(w, 0, kHome);
    pin(w, 1, enemyAt);
    w.submit(move(0, {Scalar(100.4), Scalar(116.5)}, 1));
    bool everWalking = false;
    while (w.tick() < 600) {
        w.step();
        everWalking |= w.soldierWalkingToCover(0) || w.squadTakingCover(0);
    }
    CHECK_FALSE(everWalking);
    REQUIRE_FALSE(w.squads()[0].moving);
    REQUIRE(coverCellIs(w, 0, {50, 58})); // he does have a cover cell: the one he stands in
    CHECK(length(w.soldierPosition(0) - Vec2{101, 117}) > Scalar(0.25)); // and is off its centre
    CHECK(w.soldierCoverRank(0) == 2);
}

TEST_CASE("take cover: a squad is taking cover while any one member is still walking to cover") {
    const GameplayGrid g = testGrid();
    World w({.seed = 173, .data = &realData(), .grid = &g});
    w.submit(spawnGeneric(kHome, 3));
    w.step();
    w.submit(move(0, {101, 111}, 1));
    runToHalt(w, 0);
    for (std::uint32_t m = 0; m < 3; ++m)
        REQUIRE(w.soldierWalkingToCover(m)); // all three were sent behind the wall
    CHECK(w.squadTakingCover(0));
    // Two of them "arrive" (the goal is where they stand): one man still walking keeps the label.
    for (const std::uint32_t m : {0u, 2u}) {
        WorldTestAccess::setGoal(w, m, w.soldierPosition(m));
        CHECK_FALSE(w.soldierWalkingToCover(m));
        CHECK(w.squadTakingCover(0));
    }
    WorldTestAccess::setGoal(w, 1, w.soldierPosition(1));
    CHECK_FALSE(w.squadTakingCover(0));
}

TEST_CASE("take cover: without a grid nobody has a cover cell, so nobody is walking to cover") {
    World w({.seed = 1, .formations = &testFormations()});
    w.submit(spawnGeneric({10, 10}, 3));
    w.submit(move(0, {10, 20}, 1));
    w.submit(stop(0, 50));
    w.stepN(60);
    for (std::uint32_t i = 0; i < 3; ++i)
        CHECK_FALSE(w.soldierWalkingToCover(i));
    CHECK_FALSE(w.squadTakingCover(0));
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
    return {.seed = 1,
            .data = &d,
            .grid = &h.map.map->grid,
            .victory = &*h.scenario.scenario->victory,
            .sides = &h.scenario.scenario->sides}; // as simcli --scenario (#233)
}

// T-COV-12's config: hold_wall with the re-slot threshold at 90 degrees (the run the check
// was tuned on; lead ruling on #420). The advance turns the defenders ~80 degrees, so with re-slotting on
// other men end by the wall, and at these counts the geometry is chaotic. Cover hits, taking cover on /
// radius 0, by re-slot threshold (PR #420): off 12/3, 90 deg 2/4, 60 deg (default) 8/4, 45 deg 8/4,
// always 7/2. Taking cover after a re-slot is checked by construction in "after a re-slotting about-turn"
// above.
//
// The pinned config is a copy of the data's formations table with every reslot_deg at 90, the largest the
// loader allows (#469: simcore has no fallback numbers, and the table cannot switch re-slotting off as the
// old cosine of -2 did). A World points at the table, so the copies live as long as the test program.
const FormationTable& pinnedFormations(const DataTables& d) {
    static std::deque<FormationTable> keep; // a deque never moves its elements
    REQUIRE(d.formations);
    keep.push_back(*d.formations);
    for (FormationRow& r : keep.back().rows)
        r.reslotDeg = 90;
    return keep.back();
}

WorldConfig tcov12Config(const DataTables& d, std::uint64_t seed = 1) {
    WorldConfig c = holdWallConfig(d);
    c.seed = seed;
    c.formations = &pinnedFormations(d);
    return c;
}

// Rounds that reached the defenders (ADC, player 0): every Hit or CoverHit on one of them, and the CoverHits.
struct DefenderRounds {
    std::size_t reached = 0, stopped = 0;
};

// T-COV-12's run: simcli --seed 1 --ticks 9600 ... --scenario hold_wall --advance-to 620,428.
World runHoldWall(const DataTables& d, std::size_t& coverHits, std::uint64_t seed = 1,
                  DefenderRounds* defenders = nullptr) {
    World w(tcov12Config(d, seed));
    submitScenario(w, *holdWall().scenario.scenario);
    submitScenarioAdvance(w, *holdWall().scenario.scenario, {620, 428});
    coverHits = 0;
    for (int t = 0; t < 9600; ++t) {
        w.step();
        for (const auto& e : w.events()) {
            const bool cover = e.type == CombatEventType::CoverHit;
            coverHits += cover;
            if (defenders && (cover || e.type == CombatEventType::Hit) && w.soldierOwner(e.target) == 0) {
                ++defenders->reached;
                defenders->stopped += cover;
            }
        }
    }
    return w;
}

// Player 0's (ADC) dead at the end of a run.
std::size_t deadOf(const World& w, PlayerId player) {
    std::size_t dead = 0;
    for (std::uint32_t i = 0; i < w.soldierCount(); ++i)
        dead += w.soldierOwner(i) == player && !w.soldierAlive(i);
    return dead;
}

// #233 (formations.md 11.3 rule 3, 11.8): scenario sides with a rectangular start zone, metres.
ScenarioSide zoneSide(PlayerId player, std::int64_t x0, std::int64_t y0, std::int64_t x1, std::int64_t y1) {
    return {.player = player, .faction = "test", .startZone = {{x0, y0}, {x1, y0}, {x1, y1}, {x0, y1}}};
}
// T-COV-15's zones: player 0 the south band, player 1 the north band.
std::vector<ScenarioSide> tcov15Sides() {
    return {zoneSide(0, 0, 0, 256, 40), zoneSide(1, 0, 200, 256, 256)};
}

// T-COV-14's set-up: one soldier of `player` spawned and pinned at (101, 117) m (cell (50, 58)), ordered on
// tick 1 to (101, 111) (cell (50, 55)), so his last leg heads south; `sides` null = no zones.
World tcov14(const GameplayGrid& g, const std::vector<ScenarioSide>* sides, PlayerId player = 0) {
    World w({.seed = 173, .data = &realData(), .grid = &g, .sides = sides});
    w.submit(spawnGeneric({101, 117}, 1, player));
    w.step();
    pin(w, 0, {101, 117});
    Command c = move(0, {101, 111}, 1);
    c.player = player;
    w.submit(c);
    return w;
}

// T-COV-14's outcome: he stays where he halted, in the open, with the threat guessed south (rule 4).
void endsAsTcov14(World& w) {
    CHECK(endsAt(w, 0, {101, 111}));
    CHECK(coverCellIs(w, 0, {50, 55}));
    CHECK(w.soldierCoverRank(0) == 0);
    REQUIRE(w.squadCoverThreat(0));
    CHECK(length(*w.squadCoverThreat(0) - Vec2{101, 11}) <= Scalar(0.5));
}

} // namespace

TEST_CASE("take cover: T-COV-12 defenders halting by the map 01 wall take hits in it") {
    std::size_t on = 0, off = 0;
    runHoldWall(realData(), on);
    const DataTables d0 = withRadius(0);
    runHoldWall(d0, off);
    CHECK(on > 0);
    // Seed 1 alone is no longer a ratio: the map 01 props (#274) moved it to "several times more with than
    // without" (lead ruling on #274), and the plots (#682: E1 moves the one-seed count) to on 8, off 6
    // (main 7, 1), in a geometry the set-up calls chaotic. The check is the 10-seed table of formations.md
    // T-COV-12 (lead ruling on #685): over seeds 1-10 the defenders (ADC, player 0) lose fewer men with
    // taking cover than without, and the wall takes more hits with it. Measured on this branch (re-slotting
    // off, radius 8 vs 0): dead 61 vs 152, cover hits 49 vs 20 (main: 52 vs 141, 48 vs 19).
    //
    // Since #816 (fire at men, combat.md 3.6) the wall's share of the rounds is checked, not its count: a
    // round only reaches the wall after passing the hit roll, and the range fall-off, the posture factor and
    // the new heavy hit_mult (0.4) cut those rolls, which combat.md 3.6.7 names ("fewer hits on men behind
    // walls also means fewer struck rounds on those walls"). Taking cover still sends the defenders' rounds
    // into the wall: measured (#816 merged with main 7929538) ADC dead 26 / 96, rounds reaching ADC
    // stopped by cover 28 of 54 (52 %) / 29 of 125 (23 %); all cover hits 29 / 35. Main before #816: dead
    // 100 / 196, stopped 81 of 181 (45 %) / 24 of 221 (11 %); all cover hits 84 / 24.
    std::size_t deadOn = 0, deadOff = 0, hitsOn = 0, hitsOff = 0;
    DefenderRounds on10, off10;
    for (std::uint64_t seed = 1; seed <= 10; ++seed) {
        std::size_t h = 0;
        deadOn += deadOf(runHoldWall(realData(), h, seed, &on10), 0);
        hitsOn += h;
        deadOff += deadOf(runHoldWall(d0, h, seed, &off10), 0);
        hitsOff += h;
    }
    MESSAGE("seeds 1-10, taking cover on / off: ADC dead ", deadOn, " / ", deadOff, ", cover hits ", hitsOn,
            " / ", hitsOff, ", rounds reaching ADC stopped by cover ", on10.stopped, " of ", on10.reached,
            " / ", off10.stopped, " of ", off10.reached);
    CHECK(deadOn < deadOff);
    // stopped / reached with cover > without, in integers (both runs reach ADC with some rounds).
    REQUIRE(on10.reached > 0);
    REQUIRE(off10.reached > 0);
    CHECK(on10.stopped * off10.reached > off10.stopped * on10.reached);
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

    SUBCASE("T-COV-15 twice, and from its replay") {
        const GameplayGrid g = testGrid();
        const std::vector<ScenarioSide> sides = tcov15Sides();
        // Not pinned (a test-only placement is not in the replay): the spawn jitter stays in the run.
        const auto run = [&] {
            World w({.seed = 173, .data = &realData(), .grid = &g, .sides = &sides});
            w.submit(spawnGeneric({101, 117}));
            w.submit(move(0, {101, 111}, 1));
            w.stepN(600);
            return w;
        };
        const World a = run(), b = run();
        CHECK(a.stateHash() == b.stateHash());
        const World r =
            World::fromReplay(a.replay(), 600, {.data = &realData(), .grid = &g, .sides = &sides});
        CHECK(r.stateHash() == a.stateHash());
        CHECK(a.soldierCoverRank(0) == 2); // behind the wall against the zone guess, as T-COV-15
        const World noZones = World::fromReplay(a.replay(), 600, {.data = &realData(), .grid = &g});
        CHECK(noZones.stateHash() != a.stateHash());
    }

    SUBCASE("T-COV-12 twice, and from its replay") {
        std::size_t h1 = 0, h2 = 0;
        const World a = runHoldWall(realData(), h1);
        const World b = runHoldWall(realData(), h2);
        CHECK(h1 == h2);
        CHECK(a.stateHash() == b.stateHash());
        const World r = World::fromReplay(a.replay(), 9600, tcov12Config(realData()));
        CHECK(r.stateHash() == a.stateHash());
    }
}

// #233 (#219): formations.md 11.3 rule 3 and 11.4 step 3's feature check, T-COV-14 .. T-COV-17.

TEST_CASE("take cover: T-COV-14 a man never walks over the wall to take cover behind it") {
    const GameplayGrid g = testGrid();
    World w = tcov14(g, nullptr);
    endsAsTcov14(w);

    SUBCASE(
        "isolation: the rank-2 cell (50, 61) is free and walkClear on foot; only its wall cell stops him") {
        // Without the feature check he would end at (101, 123), cover cell (50, 61): the straight walk from
        // (50, 55) is passable on foot (walls are), but it visits the wall cell (50, 60).
        CHECK(walkClear(g, {50, 55}, {50, 61}, Mobility::Foot));
        CHECK(featureOfCell(&g, {50, 60}) == Feature::Wall);
        // (50, 61) ranks 2 against the southern guess: a man standing there is behind the wall.
        World there({.seed = 173, .data = &realData(), .grid = &g});
        there.submit(spawnGeneric({101, 129}));
        there.step();
        pin(there, 0, {101, 129});
        there.submit(move(0, {101, 123}, 1)); // a leg south, so the guess points south as in T-COV-14
        runToHalt(there, 0);
        REQUIRE(there.squadCoverThreat(0));
        CHECK(cellOf(*there.squadCoverThreat(0)).y < 60);
        CHECK(coverCellIs(there, 0, {50, 61})); // he stays: his own cell already ranks 2
        CHECK(there.soldierCoverRank(0) == 2);
    }
}

TEST_CASE("take cover: T-COV-15 the threat is guessed toward the nearest enemy start zone") {
    const GameplayGrid g = testGrid();
    const std::vector<ScenarioSide> sides = tcov15Sides();
    World w = tcov14(g, &sides);
    const Tick halted = runToHalt(w, 0);
    CHECK(halted < 200);
    // Player 1's nearest zone cell is (50, 100), centre (101, 201): Q is 100 m from the centroid toward it.
    REQUIRE(w.squadCoverThreat(0));
    CHECK(length(*w.squadCoverThreat(0) - Vec2{101, 211}) <= Scalar(0.5));
    CHECK(endsAt(w, 0, {101, 117})); // from there on it is T-COV-4
    CHECK(coverCellIs(w, 0, {50, 58}));
    CHECK(w.soldierCoverRank(0) == 2);

    SUBCASE("isolation: the same zones seen by player 1 guess south (only the other side's zone counts)") {
        // Player 1's enemy is player 0, whose nearest zone cell is (50, 19), centre (101, 39): south, so he
        // stays as T-COV-14. A rule that used any side's zone would pick that cell for player 0 too.
        World p1 = tcov14(g, &sides, 1);
        endsAsTcov14(p1);
    }
}

TEST_CASE("take cover: T-COV-16 zones that give nothing fall back to the heading guess") {
    const GameplayGrid g = testGrid();
    SUBCASE("(a) the centroid stands in the enemy zone") {
        const std::vector<ScenarioSide> sides = {zoneSide(0, 0, 0, 256, 40), zoneSide(1, 0, 0, 256, 256)};
        World w = tcov14(g, &sides);
        endsAsTcov14(w);
    }
    SUBCASE("(a) with the nearest zone cell's centre off the heading: still the heading guess") {
        // Pinned at (101.5, 111.5) and told Stop: the nearest cell of the whole-map zone is his own, centre
        // (101, 111), to his south-west. Rule 3 gives nothing, so Q is the default heading (north) guess.
        const std::vector<ScenarioSide> sides = {zoneSide(1, 0, 0, 256, 256)};
        World w({.seed = 173, .data = &realData(), .grid = &g, .sides = &sides});
        w.submit(spawnGeneric({101.5f, 111.5f}));
        w.step();
        pin(w, 0, {101.5f, 111.5f});
        w.submit(stop(0, 1));
        w.step();
        REQUIRE(w.squadCoverThreat(0));
        CHECK(length(*w.squadCoverThreat(0) - Vec2{101.5f, 211.5f}) <= Scalar(0.01));
    }
    SUBCASE("(b) only the squad's own side has a zone") {
        const std::vector<ScenarioSide> sides = {zoneSide(0, 0, 200, 256, 256)};
        World w = tcov14(g, &sides);
        endsAsTcov14(w);
    }
    SUBCASE("an enemy zone too thin to hold a cell centre gives nothing") {
        // y 200..200.9 m holds no centre (centres are odd metres): rule P gives no cell.
        const std::vector<ScenarioSide> sides = {
            {.player = 1, .faction = "test", .startZone = {{0, 200}, {256, 200}, {256, 201}, {0, 201}}}};
        World w = tcov14(g, &sides);
        endsAsTcov14(w);
    }
}

TEST_CASE("take cover: rule 3 ties between enemy sides go to the lower player") {
    // Players 1 and 2 are both enemies of player 0, with zone cells exactly 90 m from his centroid: player 2
    // north (nearest centre (101, 201)), player 1 south (nearest centre (101, 21)). He is pinned on (101,
    // 111) and told Stop, so the centroid is exact. The lower player (1) wins the tie, whichever is listed
    // first.
    const GameplayGrid g = testGrid();
    const auto threatY = [&](std::vector<ScenarioSide> sides) {
        World w({.seed = 173, .data = &realData(), .grid = &g, .sides = &sides});
        w.submit(spawnGeneric({101, 111}));
        w.step();
        pin(w, 0, {101, 111});
        w.submit(stop(0, 1));
        w.step();
        REQUIRE(w.squadCoverThreat(0));
        return w.squadCoverThreat(0)->y;
    };
    const ScenarioSide north2 = zoneSide(2, 0, 200, 256, 256), south1 = zoneSide(1, 0, 0, 256, 22);
    CHECK(threatY({north2, south1}) == doctest::Approx(11));
    CHECK(threatY({south1, north2}) == doctest::Approx(11));
    // Isolation: the same zones with the players swapped go north.
    CHECK(threatY({zoneSide(1, 0, 200, 256, 256), zoneSide(2, 0, 0, 256, 22)}) == doctest::Approx(211));
}

TEST_CASE("take cover: start zones are hashed only when present") {
    const GameplayGrid g = testGrid();
    const std::vector<ScenarioSide> none, a = tcov15Sides();
    std::vector<ScenarioSide> moved = a;
    moved[1].startZone[0].x = 1;
    std::vector<ScenarioSide> swapped = a;
    swapped[0].player = 2;
    const auto hashOf = [&](const std::vector<ScenarioSide>* sides) {
        return World({.seed = 1, .data = &realData(), .grid = &g, .sides = sides}).stateHash();
    };
    CHECK(hashOf(&none) == hashOf(nullptr)); // empty = absent
    CHECK(hashOf(&a) != hashOf(nullptr));
    CHECK(hashOf(&moved) != hashOf(&a));
    CHECK(hashOf(&swapped) != hashOf(&a));
    CHECK(hashOf(&a) == hashOf(&a));
    // Gridless worlds hash the zones the same way (no cells are derived, but the input is still input).
    CHECK(World({.seed = 1, .sides = &a, .formations = &testFormations()}).stateHash() !=
          World({.seed = 1, .formations = &testFormations()}).stateHash());
}

TEST_CASE("take cover: T-COV-17 the #219 repro: the ADC Weapons Team stays south of the hold_wall wall") {
    // Seed 1, hold_wall, advance to 620,428 (T-COV-12), and on tick 600 squad 2 (ADC Weapons Team) is
    // ordered to (610, 434). At tick 1200 no player-0 soldier has a cover cell on row >= 221 (north of the
    // wall on row 220).
    const auto run = [](const WorldConfig& cfg) {
        World w(cfg);
        submitScenario(w, *holdWall().scenario.scenario);
        submitScenarioAdvance(w, *holdWall().scenario.scenario, {620, 428});
        w.submit(move(2, {610, 434}, 600));
        w.stepN(1200);
        return w;
    };
    const auto northOfWall = [](const World& w) {
        std::uint32_t n = 0;
        for (const Squad& s : w.squads())
            if (s.owner == 0)
                for (const auto m : s.members)
                    if (const auto c = w.soldierCoverCell(m); c && c->y >= 221) ++n;
        return n;
    };
    const World w = run(holdWallConfig(realData()));
    CHECK(northOfWall(w) == 0);
    REQUIRE(w.squadCoverThreat(2));
    CHECK(w.squadCoverThreat(2)->y > Scalar(500)); // rule 3: toward EDP's zone, due north (~536)

    SUBCASE(
        "isolation: without zones the guess is the heading (south-west), and the feature check alone keeps "
        "the men south of the wall") {
        WorldConfig cfg = holdWallConfig(realData());
        cfg.sides = nullptr;
        const World h = run(cfg);
        REQUIRE(h.squadCoverThreat(2));
        CHECK(h.squadCoverThreat(2)->y < Scalar(436)); // behind the squad (before #219 two men crossed here)
        CHECK(northOfWall(h) == 0);
    }
}

// ---- #823 (formations.md 13.4, 13.7): a halted squad that is shot at re-takes cover over a short radius.
// ----

namespace {

// Weapon and unit rows as test_suppression.cpp's: a small-arms rifle, so the man is shot at but never broken.
const char* kUfWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "rifle_supp,Test Rifle,small_arms,400,60,0.35,0.08,1,0,0,1\n"; // as rifle_556: too weak to break a man
const char* kUfUnits =
    "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
    "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
    "gunner,a,Gunner,infantry,rifle,1,1000,6,5,0,0,0,0,rifle_supp,1,x,foot\n"
    "dummy,a,Dummy,infantry,rifle,1,1000000,6,5,0,0,0,0,,1,x,foot\n"
    "nine,a,Nine,infantry,rifle,9,1000000,6,5,0,0,0,0,,1,x,foot\n";
enum : std::uint32_t { UfGunner, UfDummy, UfNine };

// The repository's combat rules with the two take_cover knobs set (T-COV-18..22 set-up: radius_cells 0 to
// isolate the rule, under_fire_radius_cells 3, gap 5 s).
DataTables ufTables(std::int32_t radius, std::int32_t underFire = 3, Scalar gapS = Scalar(5)) {
    DataLoadResult out;
    parseTestFormations(out);
    parseWeaponsCsv(kUfWeapons, "w", out);
    parseUnitsCsv(kUfUnits, "u", out);
    parseTestMobility(out);
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    parseCombatRulesJson(ss.str(), "combat_rules.json", out);
    REQUIRE(out.ok());
    out.tables.combat->takeCoverRadiusCells = radius;
    out.tables.combat->takeCoverUnderFireRadiusCells = underFire;
    out.tables.combat->takeCoverUnderFireGapS = gapS;
    return out.tables;
}

Command spawnAt(PlayerId p, Vec2 at, std::uint32_t unit, Tick tick = 0) {
    Command c = spawnGeneric(at, 0, p);
    c.tick = tick;
    c.unitType = unit;
    return c;
}

const Vec2 kUfMan{101, 113};     // cell (50, 56)
const Vec2 kUfShooter{101, 213}; // 100 m north

struct UfRun {
    World w;
    Tick trigger = kNeverTick; // first tick the man's goal moved
};

// Man (player 0, squad 0) never ordered; the shooter (player 1, squad 1) fires at will. Both pinned on
// tick 2.
World ufWorld(const GameplayGrid& g, const DataTables& d) {
    World w({.seed = 823, .data = &d, .grid = &g});
    w.submit(spawnAt(0, kUfMan, UfDummy));
    w.submit(spawnAt(1, kUfShooter, UfGunner, 1));
    w.stepN(2);
    pin(w, 0, kUfMan);
    pin(w, 1, kUfShooter);
    return w;
}

// Steps until the man's goal leaves the spot (or `ticks` pass); returns the tick it did, else kNeverTick.
Tick runUntilMoved(World& w, Tick ticks) {
    const Tick end = w.tick() + ticks;
    while (w.tick() < end) {
        w.step();
        if (length(w.soldierGoal(0) - kUfMan) > Scalar(0.01)) return w.tick();
    }
    return kNeverTick;
}

} // namespace

TEST_CASE("take cover: T-COV-18 a halted man shot at goes to rank-2 cover within 6 m") {
    const GameplayGrid g = testGrid();
    {
        const DataTables d = ufTables(0);
        World w = ufWorld(g, d);
        CHECK(runUntilMoved(w, 400) != kNeverTick);
        w.stepN(200);
        CHECK(coverCellIs(w, 0, {50, 58}));
        CHECK(length(w.soldierPosition(0) - Vec2{101, 117}) < Scalar(0.25));
        REQUIRE(w.squadCoverThreat(0));
        CHECK(length(*w.squadCoverThreat(0) - kUfShooter) < Scalar(0.01));
    }
    SUBCASE("isolation: under_fire_radius_cells 0 and 1 leave him where he is") {
        for (const std::int32_t r : {0, 1}) {
            const DataTables d = ufTables(0, r);
            World w = ufWorld(g, d);
            w.stepN(600);
            INFO("under_fire_radius_cells ", r);
            CHECK(length(w.soldierPosition(0) - kUfMan) < Scalar(0.01));
        }
    }
}

TEST_CASE("take cover: T-COV-19 once per gap") {
    const GameplayGrid g = testGrid();
    const DataTables d = ufTables(0);
    World w = ufWorld(g, d);
    const Tick first = runUntilMoved(w, 400);
    REQUIRE(first != kNeverTick);
    CHECK(w.squads()[0].coverRetryTick == first - 1 + 100); // set on the step that ran, tick() has moved on
    const Tick retry = w.squads()[0].coverRetryTick;
    // Before the gap ends nothing re-runs, however much he is shot at: the retry tick never moves.
    while (w.tick() < retry) {
        w.step();
        CHECK(w.squads()[0].coverRetryTick == retry);
    }
    SUBCASE("a smaller gap retries sooner") {
        const DataTables d2 = ufTables(0, 3, Scalar(1));
        World w2 = ufWorld(g, d2);
        const Tick f2 = runUntilMoved(w2, 400);
        REQUIRE(f2 != kNeverTick);
        CHECK(w2.squads()[0].coverRetryTick == f2 - 1 + 20);
    }
}

TEST_CASE("take cover: T-COV-20 a moving, broken or already covered squad does not re-take cover") {
    const GameplayGrid g = testGrid();
    const DataTables d = ufTables(0);
    SUBCASE("(a) moving north") {
        World w = ufWorld(g, d);
        w.submit(move(0, {101, 140}, w.tick()));
        w.stepN(40);
        CHECK(w.squads()[0].coverRetryTick == 0);
    }
    SUBCASE("(b) broken") {
        World w = ufWorld(g, d);
        // Broken is recomputed from the squad's mean suppression each step, so hold him above the enter mean.
        for (int k = 0; k < 30; ++k) {
            WorldTestAccess::setSuppression(w, 0, Scalar(200), SuppressionState::Pinned, kNeverTick,
                                            kUfShooter);
            WorldTestAccess::setBroken(w, 0, true);
            w.step();
            CHECK(w.squads()[0].coverRetryTick == 0);
        }
    }
    SUBCASE("(c) already at rank 2: stays") {
        World w({.seed = 823, .data = &d, .grid = &g});
        const Vec2 safe{101, 117}; // cell (50, 58)
        w.submit(spawnAt(0, safe, UfDummy));
        w.submit(spawnAt(1, kUfShooter, UfGunner, 1));
        w.stepN(2);
        pin(w, 0, safe);
        pin(w, 1, kUfShooter);
        w.stepN(300);
        CHECK(w.squads()[0].coverRetryTick > 0);                   // it ran (he was shot at) ...
        CHECK(length(w.soldierPosition(0) - safe) < Scalar(0.01)); // ... and he did not move
    }
}

TEST_CASE("take cover: T-COV-21 a man walking to cover in a halted squad ignores his speed_mult") {
    const GameplayGrid g = testGrid();
    const DataTables d = ufTables(0);
    // A pinned man (speed_mult 0.2): his step is walk_mps x 0.05 = 0.11 m with the scramble, 0.022 m without.
    const auto stepLength = [&](bool moving) {
        World w({.seed = 823, .data = &d, .grid = &g});
        w.submit(spawnGeneric(kHome));
        w.stepN(2);
        pin(w, 0, kHome);
        // Cover cell and goal two cells north, as a halt's walk leaves them.
        WorldTestAccess::setCover(w, 0, {50, 52});
        WorldTestAccess::setSuppression(w, 0, Scalar(70), SuppressionState::Pinned, kNeverTick, std::nullopt);
        if (moving) w.submit(move(0, {101, 105}, w.tick()));
        const Vec2 before = w.soldierPosition(0);
        w.step();
        return length(w.soldierPosition(0) - before);
    };
    CHECK(stepLength(false) == doctest::Approx(0.11).epsilon(0.02));
    CHECK(stepLength(true) < Scalar(0.05));
}

TEST_CASE("take cover: T-COV-22 the under-fire search is deterministic, replays and snapshots") {
    const GameplayGrid g = testGrid();
    const DataTables d = ufTables(0);
    const auto run = [&](Tick ticks) {
        World w({.seed = 823, .data = &d, .grid = &g});
        w.submit(spawnAt(0, kUfMan, UfDummy));
        w.submit(spawnAt(1, kUfShooter, UfGunner, 1));
        w.stepN(ticks);
        return w;
    };
    const World a = run(300), b = run(300);
    CHECK(a.stateHash() == b.stateHash());
    CHECK(a.squads()[0].coverRetryTick > 0);
    const World r = World::fromReplay(a.replay(), 300, {.data = &d, .grid = &g});
    CHECK(r.stateHash() == a.stateHash());
    // A snapshot between the trigger and the arrival loads back to the same hash, and keeps running alike.
    World mid = run(2);
    Tick at = 0;
    while (mid.squads()[0].coverRetryTick == 0 && at++ < 400)
        mid.step();
    REQUIRE(mid.squads()[0].coverRetryTick > 0);
    const auto blob = mid.saveSnapshot();
    auto loaded = World::loadSnapshot(blob, {.data = &d, .grid = &g});
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == mid.stateHash());
    CHECK(loaded->squads()[0].coverRetryTick == mid.squads()[0].coverRetryTick);
    mid.stepN(150);
    loaded->stepN(150);
    CHECK(loaded->stateHash() == mid.stateHash());
}

// ---- #836 (drills.md 3, 11): react to contact. A man on the move who is shot at after 10 s of quiet goes to
// ground for 3 s. T-DRL-1..3, T-DRL-13 (react part). The set-up is the design's: a one-man player-0 squad
// (hp 1,000,000, so a hit never kills) walking east along row 56, a one-man player-1 shooter 100 m north.
// ----

namespace {

const Vec2 kDrMan{61, 113};      // cell (30, 56)
const Vec2 kDrShooter{101, 213}; // as T-COV-18's

Command setFire(std::uint32_t squad, FireMode m, Tick tick) {
    Command c;
    c.tick = tick;
    c.player = 1; // the shooter's
    c.type = CommandType::SetFireMode;
    c.squad = squad;
    c.fireMode = m;
    return c;
}

// The man is squad 0, the shooter squad 1 (on hold fire until `fireAt`). Both are placed exactly on tick 2
// and the man's Move goes in on tick 2 as well (the design says tick 0: two ticks of walking are not a
// difference the cells below see).
World drWorld(const GameplayGrid& g, const DataTables& d, Tick fireAt, MovePace pace = MovePace::Normal,
              bool pinned = true) {
    World w({.seed = 836, .data = &d, .grid = &g});
    w.submit(spawnAt(0, kDrMan, UfDummy));
    w.submit(spawnAt(1, kDrShooter, UfGunner));
    w.submit(setFire(1, FireMode::HoldFire, 0));
    w.stepN(2);
    if (pinned) { // a pin is not a command: a replay does not know it
        pin(w, 0, kDrMan);
        pin(w, 1, kDrShooter);
    }
    Command mv = move(0, {181, 113}, 2);
    mv.pace = pace;
    w.submit(mv);
    w.submit(setFire(1, FireMode::FireAtWill, fireAt));
    return w;
}

DataTables drTables(Scalar pauseS = Scalar(3), std::int32_t underFire = 3) {
    DataTables d = ufTables(8, underFire);
    d.combat->drills.reactPauseS = pauseS;
    // drills.md 9 places these men on their straight row (y = 113); a covered route (#1364, formations.md
    // 14.2) would bring them to the wall first. test_cover_use.cpp tests the routes.
    d.combat->coverUse.openPenaltyPct = 0;
    return d;
}

// Steps one tick and counts the ContactReact events of it.
int reacts(World& w) {
    w.step();
    int n = 0;
    for (const CombatEvent& e : w.events())
        n += e.type == CombatEventType::ContactReact;
    return n;
}

} // namespace

TEST_CASE("drills: the shipped drills block loads, validates and moves the data hash (#836)") {
    const DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    const DrillRules& d = r.tables.combat->drills;
    CHECK(d.enabled);
    CHECK(d.reactFreshS == Scalar(10));
    CHECK(d.reactPauseS == Scalar(3));
    CHECK(d.boundLengthM == Scalar(15));
    CHECK(d.boundMinMen == 4);
    CHECK(d.screenFarM > d.screenAheadM);
    CHECK(d.casDragRadiusCells == 8);
    CHECK(d.casMinFighters == 2);
    // Every sub-block is in the hash, not only react's.
    const auto hashWith = [&](auto change) {
        DataTables t = r.tables;
        change(t.combat->drills);
        return t.contentHash();
    };
    const std::uint64_t base = r.tables.contentHash();
    CHECK(hashWith([](DrillRules& x) { x.reactPauseS = 4; }) != base);
    CHECK(hashWith([](DrillRules& x) { x.boundLengthM = 16; }) != base);
    CHECK(hashWith([](DrillRules& x) { x.screenOffsetM = 11; }) != base);
    CHECK(hashWith([](DrillRules& x) { x.casDragMps = 1.5f; }) != base);
    CHECK(hashWith([](DrillRules& x) { x.enabled = false; }) != base);
}

TEST_CASE("drills: the loader refuses a bad drills block, and a missing block is every drill off (#836)") {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    const std::string good = ss.str();
    const auto load = [&](const std::string& text) {
        DataLoadResult out;
        parseTestFormations(out);
        parseCombatRulesJson(text, "combat_rules.json", out);
        return out;
    };
    const auto swapped = [&](const std::string& from, const std::string& to) {
        const std::size_t at = good.find(from);
        REQUIRE(at != std::string::npos);
        std::string t = good;
        t.replace(at, from.size(), to);
        return t;
    };
    CHECK(load(good).ok());
    // far_m <= ahead_m is the loader's own check (the schema cannot compare two keys).
    CHECK_FALSE(load(swapped("\"far_m\": 24.0", "\"far_m\": 12.0")).ok());
    CHECK_FALSE(load(swapped("\"far_m\": 24.0", "\"far_m\": 6.0")).ok());
    // Ranges of the schema, one per sub-block; a missing key; an unknown type.
    CHECK_FALSE(load(swapped("\"pause_s\": 3.0", "\"pause_s\": 11.0")).ok());
    CHECK_FALSE(load(swapped("\"fresh_s\": 10.0, \"pause_s\"", "\"fresh_s\": 0.0, \"pause_s\"")).ok());
    CHECK_FALSE(load(swapped("\"min_men\": 4", "\"min_men\": 1")).ok());
    CHECK_FALSE(load(swapped("\"wounded_share\": 0.75", "\"wounded_share\": 1.5")).ok());
    CHECK_FALSE(load(swapped("\"drag_radius_cells\": 8", "\"drag_radius_cells\": 9")).ok());
    CHECK_FALSE(load(swapped("\"min_fighters\": 2", "\"min_fighters\": 0")).ok());
    CHECK_FALSE(load(swapped("\"react\": {\"fresh_s\": 10.0, \"pause_s\": 3.0},", "")).ok());
    CHECK_FALSE(load(swapped("\"pause_s\": 3.0", "\"pause_s\": \"3\"")).ok());
    // No block at all: loads, and every drill is off.
    const std::size_t at = good.find("  \"drills\": {");
    const std::size_t end = good.find("  \"destruction\": {");
    REQUIRE(at != std::string::npos);
    REQUIRE(end > at);
    const DataLoadResult none = load(good.substr(0, at) + good.substr(end));
    INFO((none.errors.empty() ? std::string() : none.errors[0]));
    REQUIRE(none.ok());
    CHECK_FALSE(none.tables.combat->drills.enabled);
}

TEST_CASE("drills: T-DRL-1 a man on the move shot at after quiet goes to ground for 3 s") {
    const GameplayGrid g = testGrid();
    const DataTables d = drTables();
    World w = drWorld(g, d, 200);
    w.stepN(198); // tick() is 200 now: the next step is tick 200
    REQUIRE(w.tick() == 200);
    CHECK(w.squads()[0].lastShotAt == kNeverTick);
    CHECK(length(w.soldierPosition(0) - Vec2{83, 113}) < Scalar(1.5));
    CHECK(reacts(w) == 1);
    const CombatEvent* ev = nullptr;
    for (const CombatEvent& e : w.events())
        if (e.type == CombatEventType::ContactReact) ev = &e;
    REQUIRE(ev);
    CHECK(ev->squad == 0);
    CHECK(length(ev->at - kDrShooter) < Scalar(0.01));
    CHECK(w.squads()[0].reactUntil == 260);
    CHECK(w.squadReacting(0));
    CHECK(w.squads()[0].lastShotAt == 200);
    REQUIRE(w.squadContact(0));
    CHECK(w.squadContact(0)->tick == 200);
    CHECK(length(w.squadContact(0)->point - kDrShooter) < Scalar(0.01));
    // He dives to the rank-2 cell (41, 58) and stays a moving squad.
    CHECK(coverCellIs(w, 0, {41, 58}));
    CHECK(w.squads()[0].moving);
    CHECK_FALSE(w.squadTakingCover(0));
    // The pause: he walks only to the cover cell (no more than 10 m from where he stood), then stands.
    const Vec2 from = w.soldierPosition(0);
    while (w.tick() < 259) {
        CHECK(reacts(w) == 0);
        CHECK(w.squadReacting(0));
        CHECK(w.squads()[0].moving);
    }
    CHECK(length(w.soldierPosition(0) - from) <= Scalar(10));
    CHECK(length(w.soldierPosition(0) - Vec2{83, 117}) < Scalar(0.25));
    w.step(); // tick 259 -> 260 runs the step of tick 259; the release is on tick 260
    CHECK(w.squadReacting(0) == (w.tick() < 260));
    w.step(); // tick 260: cover cells released, goals given again
    CHECK_FALSE(w.squadReacting(0));
    CHECK_FALSE(w.soldierCoverCell(0).has_value());
    const Vec2 at260 = w.soldierPosition(0);
    w.stepN(60);
    CHECK(w.soldierPosition(0).x > at260.x + Scalar(5)); // walking on east
    CHECK(w.squads()[0].moving);
    CHECK(w.squads()[0].destination == Vec2{181, 113});
    SUBCASE("isolation: pause_s 0 leaves him on his row, no event") {
        const DataTables off = drTables(Scalar(0));
        World o = drWorld(g, off, 200);
        o.stepN(198);
        int n = 0;
        for (int t = 0; t < 120; ++t) {
            n += reacts(o);
            CHECK(std::abs(o.soldierPosition(0).y - Scalar(113)) < Scalar(0.25));
        }
        CHECK(n == 0);
        CHECK(o.squads()[0].reactUntil == 0);
        CHECK_FALSE(o.squadContact(0).has_value());
    }
}

TEST_CASE("drills: T-DRL-2 a second shot is a new contact only after fresh_s of quiet") {
    const GameplayGrid g = testGrid();
    const DataTables d = drTables();
    const auto count = [&](Tick resumeAt) {
        World w = drWorld(g, d, 200);
        w.submit(setFire(1, FireMode::HoldFire, 300));
        w.submit(setFire(1, FireMode::FireAtWill, resumeAt));
        int n = 0;
        while (w.tick() < 700)
            n += reacts(w);
        return n;
    };
    CHECK(count(450) == 1); // <= 151 ticks after his last shot at him: not a contact
    CHECK(count(520) == 2); // >= 221 ticks: a new one
}

TEST_CASE("drills: T-DRL-3 who does not react") {
    const GameplayGrid g = testGrid();
    const auto total = [&](World& w) {
        int n = 0;
        while (w.tick() < 330)
            n += reacts(w);
        return n;
    };
    const DataTables d = drTables();
    SUBCASE("sanity: the plain set-up reacts") {
        World w = drWorld(g, d, 200);
        CHECK(total(w) == 1);
    }
    SUBCASE("(a) a fast pace is a rush the player chose") {
        World w = drWorld(g, d, 200, MovePace::Fast);
        CHECK(total(w) == 0);
        CHECK(w.squads()[0].reactUntil == 0);
        CHECK(w.squads()[0].lastShotAt != kNeverTick); // he was shot at all the same
    }
    SUBCASE("(b) a broken squad falling back") {
        World w = drWorld(g, d, 200);
        w.stepN(150);
        int n = 0;
        while (w.tick() < 330) {
            WorldTestAccess::setSuppression(w, 0, Scalar(200), SuppressionState::Pinned, w.tick(),
                                            kDrShooter);
            n += reacts(w);
        }
        CHECK(w.squads()[0].broken);
        CHECK(n == 0);
    }
    SUBCASE("(c) a halted squad takes cover by the halted rule, no event") {
        World w = drWorld(g, d, 200);
        w.submit(stop(0, 150));
        CHECK(total(w) == 0);
        CHECK_FALSE(w.squads()[0].moving);
        CHECK(w.squads()[0].reactUntil == 0);
    }
    SUBCASE("(d) under_fire_radius_cells 0 turns it off") {
        const DataTables off = drTables(Scalar(3), 0);
        World w = drWorld(g, off, 200);
        CHECK(total(w) == 0);
    }
    SUBCASE("(e) a tank squad is never shot at in the drill's sense") {
        const DataTables& real = realData();
        const std::optional<std::uint32_t> mbt = real.unitIndex("adc_mbt");
        const std::optional<std::uint32_t> rifle = real.unitIndex("edp_rifle_squad");
        REQUIRE(mbt);
        REQUIRE(rifle);
        GameplayGrid open = testGrid();
        World w({.seed = 836, .data = &real, .grid = &open});
        w.submit(spawnAt(0, kDrMan, *mbt));
        w.submit(spawnAt(1, kDrShooter, *rifle));
        w.stepN(2);
        w.submit(move(0, {181, 113}, 2));
        int n = 0;
        while (w.tick() < 400)
            n += reacts(w);
        CHECK(n == 0);
        CHECK(w.squads()[0].lastShotAt == kNeverTick);
    }
}

TEST_CASE("drills: a new order, a stop or arrival ends a reaction (#836)") {
    const GameplayGrid g = testGrid();
    const DataTables d = drTables();
    SUBCASE("a new Move on the ground: the pause ends, he walks to the new place") {
        World w = drWorld(g, d, 200);
        w.stepN(199);
        REQUIRE(w.squadReacting(0));
        w.submit(move(0, {21, 113}, w.tick()));
        w.step();
        CHECK_FALSE(w.squadReacting(0));
        CHECK(w.squads()[0].destination == Vec2{21, 113});
        const Scalar x0 = w.soldierPosition(0).x;
        w.stepN(40);
        CHECK(w.soldierPosition(0).x < x0 - Scalar(3)); // heading west at once, not held to tick 260
    }
    SUBCASE("a Stop on the ground: the pause is over, the squad is halted (the halted rule runs)") {
        World w = drWorld(g, d, 200);
        w.stepN(199);
        REQUIRE(w.squadReacting(0));
        w.submit(stop(0, w.tick()));
        w.step();
        CHECK_FALSE(w.squadReacting(0));
        CHECK_FALSE(w.squads()[0].moving);
    }
    SUBCASE("the contact mark stays after the pause and a later contact overwrites it") {
        World w = drWorld(g, d, 200);
        w.submit(setFire(1, FireMode::HoldFire, 300));
        w.submit(setFire(1, FireMode::FireAtWill, 520));
        while (w.tick() < 400)
            w.step();
        REQUIRE(w.squadContact(0));
        CHECK(w.squadContact(0)->tick == 200);
        CHECK_FALSE(w.squadReacting(0));
        while (w.tick() < 560)
            w.step();
        CHECK(w.squadContact(0)->tick == 520);
    }
}

TEST_CASE("drills: a man diving to cover in a moving squad ignores his speed_mult (scramble, #836)") {
    const GameplayGrid g = testGrid();
    const DataTables d = drTables();
    World w = drWorld(g, d, 200);
    w.stepN(198);
    REQUIRE(reacts(w) == 1);
    REQUIRE(w.soldierCoverCell(0).has_value());
    // Pinned (speed_mult 0.2): his step to the cover cell is still walk_mps x 0.05 = 0.11 m. Without the
    // scramble it would be 0.022 m, as for any man of a moving squad.
    WorldTestAccess::setSuppression(w, 0, Scalar(70), SuppressionState::Pinned, w.tick(), kDrShooter);
    const Vec2 before = w.soldierPosition(0);
    w.step();
    CHECK(length(w.soldierPosition(0) - before) == doctest::Approx(0.11).epsilon(0.02));
}

TEST_CASE("drills: a near miss with points marks a squad shot at, a squad out of range is not (#836)") {
    const GameplayGrid g = testGrid();
    const DataTables d = drTables();
    World w({.seed = 836, .data = &d, .grid = &g});
    // Squad 1 is the nearest man to the shooter, so the shot targets him; squad 0 stands 3 m from him
    // (inside near_miss_radius_m 6), squad 2 is 33 m from him (outside it) and farther from the shooter.
    const Vec2 target = kDrMan + Vec2{3, 0}, beside = kDrMan, far = kDrMan - Vec2{30, 0};
    w.submit(spawnAt(0, beside, UfDummy));
    w.submit(spawnAt(0, target, UfDummy));
    w.submit(spawnAt(0, far, UfDummy));
    w.submit(spawnAt(1, kDrShooter, UfGunner));
    w.submit(setFire(3, FireMode::HoldFire, 0));
    w.stepN(2);
    pin(w, 0, beside);
    pin(w, 1, target);
    pin(w, 2, far);
    pin(w, 3, kDrShooter);
    w.submit(setFire(3, FireMode::FireAtWill, 50));
    w.stepN(100);
    REQUIRE(w.squads()[1].lastShotAt != kNeverTick); // targeted
    CHECK(w.squads()[0].lastShotAt != kNeverTick);   // a near miss with points
    CHECK(w.squads()[2].lastShotAt == kNeverTick);
}

TEST_CASE("drills: a squad on its last leg does not arrive during the pause (#836)") {
    const GameplayGrid g = testGrid();
    const DataTables d = drTables();
    // One waypoint, 24 m ahead: contact on tick 100 finds him on his last leg with every goal held at his
    // feet, which would count as "everyone at goal" and end the move short of its destination.
    World w({.seed = 836, .data = &d, .grid = &g});
    w.submit(spawnAt(0, kDrMan, UfDummy));
    w.submit(spawnAt(1, kDrShooter, UfGunner));
    w.submit(setFire(1, FireMode::HoldFire, 0));
    w.stepN(2);
    pin(w, 0, kDrMan);
    pin(w, 1, kDrShooter);
    w.submit(move(0, {85, 113}, 2));
    w.submit(setFire(1, FireMode::FireAtWill, 100));
    while (w.tick() < 101)
        w.step();
    REQUIRE(w.squadReacting(0));
    while (w.tick() < 159) {
        w.step();
        CHECK(w.squads()[0].moving);
    }
    // He arrives after the pause, at the destination (he then takes cover where he halts, as any halted man).
    Tick guard = 0;
    while (w.squads()[0].moving && guard++ < 600)
        w.step();
    REQUIRE_FALSE(w.squads()[0].moving);
    CHECK(length(w.soldierPosition(0) - Vec2{85, 113}) < Scalar(1.5));
}

TEST_CASE("drills: the leader falling during the pause ends it, and the squad goes on (#836)") {
    const GameplayGrid g = testGrid();
    const DataTables d = drTables();
    World w({.seed = 836, .data = &d, .grid = &g});
    w.submit(spawnGeneric(kDrMan, 2, 0)); // a two-man squad: soldier 0 leads, soldier 1 follows
    w.submit(spawnAt(1, kDrShooter, UfGunner));
    w.submit(setFire(1, FireMode::HoldFire, 0));
    w.stepN(2);
    pin(w, 0, kDrMan);
    pin(w, 1, kDrMan - Vec2{0, 2});
    pin(w, 2, kDrShooter);
    w.submit(move(0, {181, 113}, 2));
    w.submit(setFire(1, FireMode::FireAtWill, 200));
    while (w.tick() < 201)
        w.step();
    REQUIRE(w.squadReacting(0));
    // The new leader's path is re-planned by the formation step (orderMove), which ends the pause.
    WorldTestAccess::kill(w, 0);
    w.stepN(3);
    CHECK_FALSE(w.squadReacting(0));
    CHECK(w.squads()[0].moving);
    CHECK(w.squads()[0].leader == 1);
    // He is the leader now and has a goal east of him again (the pause would have held it at his feet until
    // tick 260).
    w.stepN(30);
    CHECK(w.tick() < 260);
    CHECK(w.soldierGoal(1).x > w.soldierPosition(1).x);
    CHECK(w.squadPath(0).size() > 0); // walking his re-planned path
}

TEST_CASE("drills: T-DRL-13 (react) the reaction is deterministic, replays and snapshots") {
    const GameplayGrid g = testGrid();
    const DataTables d = drTables();
    const auto run = [&](Tick ticks) {
        World w = drWorld(g, d, 200, MovePace::Normal, false);
        while (w.tick() < ticks) // drWorld has stepped two already
            w.step();
        return w;
    };
    const World a = run(400), b = run(400);
    CHECK(a.stateHash() == b.stateHash());
    CHECK(a.squadContact(0).has_value());
    const World r = World::fromReplay(a.replay(), 400, {.data = &d, .grid = &g});
    CHECK(r.stateHash() == a.stateHash());
    // A snapshot taken mid-reaction loads back to the same hash and goes on alike.
    World mid = run(230);
    REQUIRE(mid.squadReacting(0));
    const auto blob = mid.saveSnapshot();
    auto loaded = World::loadSnapshot(blob, {.data = &d, .grid = &g});
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == mid.stateHash());
    CHECK(loaded->squads()[0].reactUntil == mid.squads()[0].reactUntil);
    CHECK(loaded->squads()[0].lastShotAt == mid.squads()[0].lastShotAt);
    CHECK(loaded->squadContact(0)->tick == mid.squadContact(0)->tick);
    mid.stepN(200);
    loaded->stepN(200);
    CHECK(loaded->stateHash() == mid.stateHash());
    // The drill state is in the hash: another reaction length gives another hash.
    const DataTables longer = drTables(Scalar(4));
    World c = drWorld(g, longer, 200);
    c.stepN(400);
    CHECK(c.stateHash() != a.stateHash());
}

// ---- #838 (drills.md 5, 11): smoke on the move. T-DRL-8, T-DRL-9. A nine-man player-0 squad (hp 1,000,000,
// two grenades from its class) walks east along row 56 on an open grid, `SetScreen` on, hold fire; a gunner
// 100 m north fires at will from `fireAt`.
// ----

namespace {

GameplayGrid openScreenGrid(const std::function<void(GameplayGrid&)>& extra = {}) {
    return testGrid(Feature::Wall, TerrainClass::Open, 1, 0, extra); // wallLo > wallHi: no wall at all
}

Command setScreen(std::uint32_t squad, bool on, Tick tick, PlayerId p = 0) {
    Command c;
    c.tick = tick;
    c.player = p;
    c.type = CommandType::SetScreen;
    c.squad = squad;
    c.on = on;
    return c;
}

// The squad is squad 0 (leader soldier 0), the gunner squad 1 (soldier 9). Leader and gunner are placed on
// tick 2, as drWorld does; the Move and SetScreen go in on tick 2.
World scWorld(const GameplayGrid& g, const DataTables& d, Tick fireAt, bool screen = true,
              Vec2 dest = Vec2{181, 113}, bool pinned = true) {
    World w({.seed = 838, .data = &d, .grid = &g});
    w.submit(spawnAt(0, kDrMan, UfNine));
    w.submit(spawnAt(1, kDrShooter, UfGunner));
    w.submit(setFire(1, FireMode::HoldFire, 0));
    w.stepN(2);
    if (pinned) { // a pin is not a command: a replay does not know it
        pin(w, 0, kDrMan);
        pin(w, 9, kDrShooter);
    }
    w.submit(move(0, dest, 2));
    if (screen) w.submit(setScreen(0, true, 2));
    w.submit(setFire(1, FireMode::FireAtWill, fireAt));
    return w;
}

// Steps to `end` and collects every SmokeLaunched with `drill` set, with the tick it came on and the
// leader's position just before that tick's step (the drill runs before movement).
struct Throw {
    Tick tick;
    CombatEvent ev;
    Vec2 leader;
};
std::vector<Throw> screenThrows(World& w, Tick end) {
    std::vector<Throw> out;
    while (w.tick() < end) {
        const Tick t = w.tick();
        const Vec2 lead = w.soldierPosition(0);
        w.step();
        for (const CombatEvent& e : w.events())
            if (e.type == CombatEventType::SmokeLaunched && e.drill) out.push_back({t, e, lead});
    }
    return out;
}

} // namespace

TEST_CASE("drills: T-DRL-8 a squad with the option on screens the open ground ahead of it") {
    const GameplayGrid g = openScreenGrid();
    const DataTables d = drTables();
    World w = scWorld(g, d, 200);
    const auto throws = screenThrows(w, 202);
    REQUIRE(throws.size() == 1);
    const Throw& th = throws[0];
    CHECK(th.tick == 200);
    CHECK(th.ev.squad == 0);
    CHECK(th.ev.drill);
    CHECK(th.ev.smokeSource == SmokeSource::Grenade);
    // P = A + normalise(Q - A) * 10, with A twelve metres ahead of the leader along the (east-running) path.
    const Vec2 a = th.leader + Vec2{12, 0};
    const Vec2 dir = kDrShooter - a;
    const Vec2 expect = a + dir * (Scalar(10) / length(dir));
    CHECK(length(th.ev.at - expect) < Scalar(0.01));
    CHECK(w.squads()[0].smokeCharges == 1);
    CHECK(w.squads()[0].smokeReadyTick == 400);
    CHECK(w.squads()[0].screenMoves);
    // The same tick is also a new contact (3): the squad goes to ground and the smoke is on its way.
    CHECK(w.squadReacting(0));
    SUBCASE("isolation: option off, no throw") {
        World o = scWorld(g, d, 200, false);
        CHECK(screenThrows(o, 600).empty());
        CHECK(o.squads()[0].smokeCharges == 2);
    }
    SUBCASE(
        "isolation: not shot at and the leader stands in the open, no throw although the gunner is seen") {
        World o = scWorld(g, d, 100000);
        CHECK(screenThrows(o, 600).empty());
        CHECK(o.squads()[0].lastShotAt == kNeverTick);
        CHECK(o.squads()[0].smokeCharges == 2);
    }
    SUBCASE("isolation: less than far_m of route left, no point B") {
        World o =
            scWorld(g, d, 200, true, Vec2{100, 113}); // the leader, at x ~ 83 on tick 200, has 17 m left
        CHECK(screenThrows(o, 600).empty());
        CHECK(o.squads()[0].smokeCharges == 2);
    }
    SUBCASE("isolation: cover at A, no throw (the stretch is not open)") {
        // A = (95, 113) on tick 200, cell (47, 56): a wall just north of it gives the cell cover against Q.
        const GameplayGrid walled = openScreenGrid([](GameplayGrid& grid) {
            for (std::uint32_t x = 45; x <= 49; ++x)
                grid.setFeature(x, 57, Feature::Wall);
        });
        World o = scWorld(walled, d, 200);
        CHECK(screenThrows(o, 202).empty());
        CHECK(o.squads()[0].smokeCharges == 2);
    }
    SUBCASE("isolation: cover at B, no throw (both points must be open)") {
        // B = (107, 113) on tick 200, cell (53, 56); A's cell (47, 56) is five cells from the wall.
        const GameplayGrid walled = openScreenGrid([](GameplayGrid& grid) {
            for (std::uint32_t x = 52; x <= 56; ++x)
                grid.setFeature(x, 57, Feature::Wall);
        });
        World o = scWorld(walled, d, 200);
        CHECK(screenThrows(o, 202).empty());
        CHECK(o.squads()[0].smokeCharges == 2);
    }
    SUBCASE("isolation: a squad that has stopped is not on the move, no throw") {
        World o = scWorld(g, d, 200);
        o.stepN(98);
        o.submit(stop(0, o.tick())); // tick 100: halted, still with its destination and a long way to go
        o.step();
        REQUIRE_FALSE(o.squads()[0].moving);
        CHECK(screenThrows(o, 600).empty());
        CHECK(o.squads()[0].smokeCharges == 2);
    }
    SUBCASE("isolation: the enemy stands on the route ahead, no direction to screen and no throw") {
        World o = scWorld(g, d, 200);
        o.stepN(197);
        REQUIRE(o.tick() == 199);
        pin(o, 0, Vec2{83, 113});
        pin(o, 9, Vec2{95, 113}); // 12 m ahead of the leader: Q is within 0.5 m of A on tick 200
        CHECK(screenThrows(o, 202).empty());
        CHECK(o.squads()[0].lastShotAt ==
              200); // shot at, and the point B is open: only the direction is missing
        CHECK(o.squads()[0].smokeCharges == 2);
    }
    SUBCASE("isolation: a hand-made order of the same squad is not a drill throw") {
        World o = scWorld(g, d, 100000, false);
        o.stepN(10);
        Command s;
        s.tick = o.tick();
        s.type = CommandType::Smoke;
        s.squad = 0;
        s.target = Vec2{75, 123};
        o.submit(s);
        o.step();
        bool seen = false;
        for (const CombatEvent& e : o.events())
            if (e.type == CombatEventType::SmokeLaunched) {
                seen = true;
                CHECK_FALSE(e.drill);
            }
        CHECK(seen);
    }
}

TEST_CASE("drills: T-DRL-8 a squad still hidden behind a wall screens its crossing without being shot at") {
    // A wall just north of the leader, between him and the gunner: his cell ranks >= 1 against Q (rule 5,
    // first alternative), the stretch of the route ahead of him is open. The gunner never fires.
    const GameplayGrid g = openScreenGrid([](GameplayGrid& grid) {
        for (std::uint32_t x = 28; x <= 32; ++x)
            grid.setFeature(x, 57, Feature::Wall);
    });
    const DataTables d = drTables();
    World w = scWorld(g, d, 100000);
    const auto throws = screenThrows(w, 400);
    REQUIRE_FALSE(throws.empty());
    CHECK(w.squads()[0].lastShotAt == kNeverTick);
    CHECK(throws[0].ev.drill);
    CHECK(w.squads()[0].smokeCharges == 1);
}

TEST_CASE("drills: the open-crossing test judges the crossing point standing (height-sight.md 2.4, #1323)") {
    // A 1.3 m bank across row 66, between the route (row 56) and the gunner at Q (cell (50, 106)), four
    // fifths of the way from Q: the ray from Q (crouched, 1.1) to A or B there is 1.1 + (1.6 - 1.1) x 0.8
    // = 1.5 m high for a man standing at the crossing point, 1.1 m for a crouched one. Standing, the stretch
    // is open and the squad screens it; crouched it would count as hidden and get no smoke. The leader's own
    // test is crouched: behind the bank he is hidden (rank 2), so the crossing counts as starting before any
    // shot (rule 5, first alternative) and the grenade goes as soon as the gunner is seen, long before tick
    // 200.
    const GameplayGrid g = openScreenGrid([](GameplayGrid& grid) {
        for (std::uint32_t x = 0; x < grid.width(); ++x)
            grid.setHeight(x, 66, Scalar(1.3));
    });
    const DataTables d = drTables();
    World w = scWorld(g, d, 200);
    const CellXY a{47, 56}, q = cellOf(kDrShooter);                      // A on tick 200 (T-DRL-8)
    REQUIRE(WorldTestAccess::coverRankAs(w, a, q, 2) == 0);              // standing: open
    REQUIRE(WorldTestAccess::coverRankAs(w, a, q, 1) == 2);              // crouched: hidden
    REQUIRE(WorldTestAccess::coverRankAs(w, cellOf(kDrMan), q, 1) == 2); // the leader, crouched: hidden
    const auto throws = screenThrows(w, 202);
    REQUIRE_FALSE(throws.empty());
    CHECK(throws[0].tick < 200);
    CHECK(throws[0].ev.drill);
}

TEST_CASE("drills: T-DRL-9 no second screen while smoke stands on the stretch, one when it is open again") {
    const GameplayGrid g = openScreenGrid();
    const DataTables d = drTables();
    // Control: the squad on its own. Its second grenade goes the tick its first one is off cooldown.
    World c = scWorld(g, d, 200);
    const auto control = screenThrows(c, 1200);
    REQUIRE(control.size() == 2);
    CHECK(control[0].tick == 200);
    CHECK(control[1].tick == 400);
    CHECK(c.squads()[0].smokeCharges == 0);
    // The stretch is open on a tick when sight from the gunner's cell to the cells 12 m and 24 m ahead of the
    // leader (the path runs straight east; `lead` is where he stood before the tick's step) is clear of smoke
    // and walls (the grid has none). Read after the tick's step: the layer then is that tick's.
    const auto cellOfPoint = [](Vec2 p) { return CellXY{std::int32_t(p.x / 2), std::int32_t(p.y / 2)}; };
    const auto stretchOpen = [&](const World& w, Vec2 lead) {
        return WorldTestAccess::sight(w, cellOfPoint(kDrShooter), cellOfPoint(lead + Vec2{12, 0})) <
                   Scalar(1) &&
               WorldTestAccess::sight(w, cellOfPoint(kDrShooter), cellOfPoint(lead + Vec2{24, 0})) <
                   Scalar(1);
    };
    // A second squad's grenade, ordered on tick 360 (it starts 20 ticks later and is 1 cell in radius on tick
    // 400), lands 10 m from the A of the control's second throw toward the gunner, where the squad's own
    // would: on the line from the gunner to A, so it blocks it.
    World w = scWorld(g, d, 200);
    w.submit(spawnAt(0, Vec2{100, 110}, UfDummy, 3)); // squad 2: one man, two grenades, in range of P
    REQUIRE(screenThrows(w, 360).size() == 1);
    const Vec2 a400 = control[1].leader + Vec2{12, 0};
    Command s;
    s.tick = 360;
    s.type = CommandType::Smoke;
    s.squad = 2;
    s.target = a400 + (kDrShooter - a400) * (Scalar(10) / length(kDrShooter - a400));
    w.submit(s);
    const auto blocked = screenThrows(w, 400);
    CHECK(blocked.empty());
    REQUIRE(w.tick() == 400);
    const Vec2 lead400 = w.soldierPosition(0);
    const auto on400 = screenThrows(w, 401);
    CHECK(w.squads()[2].smokeCharges == 1); // the other squad's grenade is the cloud on the stretch
    CHECK(on400.empty());                   // the first tick off cooldown: smoke stands on A
    CHECK_FALSE(stretchOpen(w, lead400));
    // From tick 400 on, no tick with smoke on the stretch throws, and the first tick without any does.
    Tick openAt = kNeverTick, threwAt = kNeverTick;
    while (w.tick() < 1500 && threwAt == kNeverTick) {
        const Tick now = w.tick();
        const Vec2 lead = w.soldierPosition(0);
        const auto t = screenThrows(w, now + 1);
        if (openAt == kNeverTick && stretchOpen(w, lead)) openAt = now;
        if (!t.empty()) threwAt = t[0].tick;
    }
    REQUIRE(openAt != kNeverTick);
    CHECK(openAt > 400);
    CHECK(threwAt == openAt);
    CHECK(w.squads()[0].smokeCharges == 0);
}

TEST_CASE("drills: SetScreen is stored for any own squad, hashed, saved and replayed (#838)") {
    const GameplayGrid g = openScreenGrid();
    const DataTables d = drTables();
    World w = scWorld(g, d, 100000, false, Vec2{181, 113}, false);
    CHECK_FALSE(w.squadScreenMoves(0));
    const std::uint64_t before = w.stateHash();
    w.submit(setScreen(0, true, w.tick(), 1)); // another player's squad: ignored
    w.step();
    CHECK_FALSE(w.squadScreenMoves(0));
    w.submit(setScreen(0, true, w.tick()));
    w.submit(setScreen(7, true, w.tick())); // no such squad: ignored
    w.step();
    CHECK(w.squadScreenMoves(0));
    CHECK(w.stateHash() != before);
    World same = scWorld(g, d, 100000, false);
    same.step(); // same tick count, option off
    same.step();
    CHECK(w.stateHash() != same.stateHash());
    // Stored while broken (orders.md 6.2 rule B): a broken squad's option still changes.
    World b = scWorld(g, d, 100000, false);
    b.stepN(5);
    for (const auto m : b.squads()[0].members)
        WorldTestAccess::setSuppression(b, m, 85, SuppressionState::Pinned, b.tick(), kDrShooter);
    b.step();
    REQUIRE(b.squads()[0].broken);
    b.submit(setScreen(0, true, b.tick()));
    b.step();
    CHECK(b.squadScreenMoves(0));
    // Snapshot and replay.
    const auto blob = w.saveSnapshot();
    auto loaded = World::loadSnapshot(blob, {.data = &d, .grid = &g});
    REQUIRE(loaded);
    CHECK(loaded->squadScreenMoves(0));
    CHECK(loaded->stateHash() == w.stateHash());
    const World r = World::fromReplay(w.replay(), w.tick(), {.data = &d, .grid = &g});
    CHECK(r.stateHash() == w.stateHash());
    CHECK(r.squadScreenMoves(0));
    // A blob whose drill ticks cannot be true is refused (a reaction cannot run past 10 s from now).
    const auto loads = [&](const std::function<void(Squad&)>& edit) {
        World bad = scWorld(g, d, 100000, false, Vec2{181, 113}, false);
        bad.stepN(5);
        edit(WorldTestAccess::squad(bad, 0));
        return World::loadSnapshot(bad.saveSnapshot(), {.data = &d, .grid = &g}).has_value();
    };
    CHECK(loads([](Squad&) {}));
    CHECK_FALSE(loads([](Squad& s) { s.reactUntil = 100000; }));
    CHECK_FALSE(loads([](Squad& s) { s.contactTick = 100000; }));
    CHECK_FALSE(loads([](Squad& s) { s.lastShotAt = 100000; }));
}

// ---- #839 (drills.md 6, 11): casualties. A suppressible man who dies on open ground is wounded with
// wounded_share (one draw each), crawls to cover, and a comrade drags him to cover when the squad has had
// 5 s of quiet. T-DRL-10..12 and T-DRL-13 (drag part). Generic soldiers (hp 1, unarmed) unless stated.
// ----

namespace {

// Units for the casualty tests: a rifleman with the test rifle (hp 1: one hit kills), a four-man squad of
// riflemen with hp 1,000,000 (the armed drag variant), and the dummy a shooter shoots at for ever.
const char* kCasUnits =
    "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
    "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
    "gunner,a,Gunner,infantry,rifle,1,1,6,5,0,0,0,0,rifle_supp,1,x,foot\n"
    "four,a,Four,infantry,rifle,4,1000000,6,5,0,0,0,0,rifle_supp,1,x,foot\n"
    "dummy,a,Dummy,infantry,rifle,1,1000000,6,5,0,0,0,0,,1,x,foot\n";
enum : std::uint32_t { CasGunner, CasFour, CasDummy };

DataTables casTables(const std::function<void(DrillRules&)>& tweak = {}) {
    DataLoadResult out;
    parseTestFormations(out);
    parseWeaponsCsv(kUfWeapons, "w", out);
    parseUnitsCsv(kCasUnits, "u", out);
    parseTestMobility(out);
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    parseCombatRulesJson(ss.str(), "combat_rules.json", out);
    REQUIRE(out.ok());
    if (tweak) tweak(out.tables.combat->drills);
    return out.tables;
}

// T-DRL-12's set-up: a halted 4-man generic squad (index order: leader, A, B, W), an enemy soldier at
// (101, 11) spotted from the start so Q is due south of everything, W wounded by "a shot from there".
struct DragRun {
    World w;
    explicit DragRun(const GameplayGrid& g, const DataTables& d) : w({.seed = 839, .data = &d, .grid = &g}) {
        w.submit(spawnGeneric({101, 141}, 4));
        w.submit(spawnGeneric({101, 11}, 1, 1));
        w.step();
        const Vec2 at[4] = {{101, 141}, {105, 141}, {97, 141}, {101, 133}};
        for (std::uint32_t i = 0; i < 4; ++i)
            pin(w, i, at[i]);
        pin(w, 4, {101, 11});
        WorldTestAccess::setSuppression(w, 3, 0, SuppressionState::None, kNeverTick, Vec2{101, 11});
        WorldTestAccess::wound(w, 3);
        WorldTestAccess::setLastShotAt(w, 0, 0); // shot at on tick 0, as the design has it
    }
};

int countEvents(const World& w, CombatEventType t) {
    int n = 0;
    for (const CombatEvent& e : w.events())
        n += e.type == t;
    return n;
}

} // namespace

TEST_CASE("casualty: T-DRL-12 a quiet halted squad drags its wounded man to the nearest rank-2 cell") {
    const GameplayGrid g = testGrid();
    const DataTables d = casTables();
    DragRun r(g, d);
    World& w = r.w;
    REQUIRE(w.soldierWounded(3));
    CHECK_FALSE(w.soldierAlive(3));
    CHECK(length(w.soldierPosition(3) - Vec2{101, 133}) < Scalar(0.01)); // rank 0 everywhere near: no crawl
    Tick started = kNeverTick, ended = kNeverTick;
    while (w.tick() < 600 && ended == kNeverTick) {
        w.step();
        for (const CombatEvent& e : w.events()) {
            if (e.type == CombatEventType::DragStarted) {
                started = w.tick() - 1;
                CHECK(e.shooter == 1); // (105, 141): ties with (97, 141) on distance, the lower index
                CHECK(e.target == 3);
                CHECK(w.soldierDragging(1) == 3);
                CHECK(w.soldierDraggedBy(3) == 1);
            }
            if (e.type == CombatEventType::DragEnded) ended = w.tick() - 1;
        }
    }
    CHECK(started == 100); // drag_quiet_s 5 s after the last shot at tick 1
    REQUIRE(ended != kNeverTick);
    CHECK(ended > started + 200);
    CHECK(ended < started + 280); // 8.9 m at 0.11, then 7.75 m at 0.05
    CHECK(w.soldierDragging(1) == kNoSoldier);
    CHECK(w.soldierDraggedBy(3) == kNoSoldier);
    CHECK(length(w.soldierPosition(3) - Vec2{101, 125}) < Scalar(0.25));
    CHECK(coverCellIs(w, 1, {50, 62}));
    CHECK(w.soldierAlive(1));
    SUBCASE("isolation: min_fighters 3 leaves nobody to send") {
        const DataTables d3 = casTables([](DrillRules& x) { x.casMinFighters = 3; });
        DragRun r3(g, d3);
        r3.w.stepN(400);
        CHECK(r3.w.soldierDragging(1) == kNoSoldier);
        CHECK(length(r3.w.soldierPosition(3) - Vec2{101, 133}) < Scalar(0.01));
    }
    SUBCASE("isolation: shot at inside the quiet time, no drag until 5 s after the last") {
        DragRun r2(g, d);
        r2.w.stepN(90);
        WorldTestAccess::setLastShotAt(r2.w, 0, r2.w.tick()); // tick 91: quiet again from tick 191
        r2.w.stepN(80);                                       // tick 171
        CHECK(r2.w.soldierDragging(1) == kNoSoldier);
        r2.w.stepN(40);
        CHECK(r2.w.soldierDragging(1) == 3);
    }
}

// #1256 (crossing.md 5.2, T-CARRY-6's drag half): the same quiet halted squad with carry on never drags: a
// bearer carries W instead. Carry off drops the carry, and the drag of drills.md 6 runs again.
TEST_CASE("casualty: T-CARRY-6 a squad with carry on never drags; with carry off it drags again") {
    const GameplayGrid g = testGrid();
    const DataTables d = casTables();
    REQUIRE(d.combat->casevac.enabled);
    DragRun r(g, d);
    World& w = r.w;
    w.submit({.tick = w.tick(), .player = 0, .type = CommandType::SetCarry, .squad = 0, .on = true});
    bool dragged = false, carried = false;
    while (w.tick() < 400) {
        w.step();
        dragged = dragged || countEvents(w, CombatEventType::DragStarted) > 0;
        carried = carried || countEvents(w, CombatEventType::CarryStarted) > 0;
    }
    CHECK_FALSE(dragged); // the drag alone would have started on tick 100
    CHECK(carried);
    CHECK(w.soldierCarriedBy(3) == 1); // nearest non-leader (ties the lower index)
    w.submit({.tick = w.tick(), .player = 0, .type = CommandType::SetCarry, .squad = 0, .on = false});
    w.step();
    CHECK(countEvents(w, CombatEventType::CarryEnded) == 1);
    const Tick dropped = w.tick() - 1;
    Tick started = kNeverTick;
    while (w.tick() < 600 && started == kNeverTick) {
        w.step();
        if (countEvents(w, CombatEventType::DragStarted) > 0) started = w.tick() - 1;
    }
    REQUIRE(started != kNeverTick);
    CHECK(started <= dropped + 20); // the next drag second
    CHECK(w.soldierDraggedBy(3) == 1);
}

namespace {

void setCarry(World& w, bool on) {
    w.submit({.tick = w.tick(), .player = 0, .type = CommandType::SetCarry, .squad = 0, .on = on});
}

} // namespace

TEST_CASE("casualty: with carry on the squad never drags, even with no casevac block (#1256)") {
    const GameplayGrid g = testGrid();
    DataTables d = casTables();
    d.combat->casevac = {};
    DragRun r(g, d);
    World& w = r.w;
    setCarry(w, true);
    bool dragged = false;
    while (w.tick() < 400) {
        w.step();
        dragged = dragged || countEvents(w, CombatEventType::DragStarted) > 0;
    }
    CHECK_FALSE(dragged); // the drag alone would have started on tick 100
    CHECK(w.soldierCarriedBy(3) == kNoSoldier);
}

TEST_CASE("casualty: a drag begun before carry on runs on; neither its man nor its dragger is sent (#1256)") {
    const GameplayGrid g = testGrid();
    const DataTables d = casTables();
    SUBCASE("the dragged man waits though B is free") {
        DragRun r(g, d);
        World& w = r.w;
        w.stepN(150);
        REQUIRE(w.soldierDragging(1) == 3);
        setCarry(w, true);
        w.stepN(30); // through the assignment second at tick 160
        CHECK(w.soldierDragging(1) == 3);
        CHECK(w.soldierCarriedBy(3) == kNoSoldier);
        CHECK(w.soldierBearing(2) == kNoSoldier);
    }
    SUBCASE("a second wounded man (B) waits: the only other fit man is the dragger") {
        DragRun r(g, d);
        World& w = r.w;
        w.stepN(150);
        REQUIRE(w.soldierDragging(1) == 3);
        WorldTestAccess::wound(w, 2);
        setCarry(w, true);
        w.stepN(30);
        CHECK(w.soldierDragging(1) == 3);
        CHECK(w.soldierCarriedBy(2) == kNoSoldier);
        CHECK(w.soldierBearing(1) == kNoSoldier);
        bool sent = false; // the drag ends, and on a later second he is sent
        for (int k = 0; k < 400 && !sent; ++k) {
            w.step();
            sent = w.soldierBearing(1) != kNoSoldier;
        }
        CHECK(sent);
    }
}

TEST_CASE("casualty: a wounded man aboard is never dragged (#1256)") {
    const GameplayGrid g = testGrid();
    const DataTables d = casTables();
    DragRun r(g, d);
    World& w = r.w;
    // A stand-in carrier beside W (a one-man squad, soldier 5): W rides it, his position its.
    w.submit(spawnGeneric({101, 133}));
    w.step();
    pin(w, 5, {101, 133});
    WorldTestAccess::setAboard(w, 3, 2);
    bool dragged = false;
    while (w.tick() < 400) {
        w.step();
        dragged = dragged || countEvents(w, CombatEventType::DragStarted) > 0;
    }
    CHECK_FALSE(dragged); // on foot he is dragged on tick 100 (T-DRL-12)
}

TEST_CASE("casualty: on the step carry goes off, a bearer is no dragger yet (#1256)") {
    const GameplayGrid g = testGrid();
    const DataTables d = casTables([](DrillRules& x) { x.casMinFighters = 1; });
    DragRun r(g, d);
    World& w = r.w;
    WorldTestAccess::wound(w, 2); // B: A is sent to him (member order), W (soldier 3) has nobody
    setCarry(w, true);
    while (w.tick() < 200)
        w.step();
    REQUIRE(w.soldierBearing(1) == 2);
    REQUIRE(w.soldierCarriedBy(3) == kNoSoldier);
    setCarry(w, false);
    w.step(); // tick 200, a drag second: A still bears B when the drag looks (the drop comes after)
    CHECK(countEvents(w, CombatEventType::DragStarted) == 0);
    CHECK(countEvents(w, CombatEventType::CarryEnded) == 1);
    Tick started = kNeverTick;
    while (w.tick() < 400 && started == kNeverTick) {
        w.step();
        if (countEvents(w, CombatEventType::DragStarted) > 0) started = w.tick() - 1;
    }
    CHECK(started == 220); // the next second, A is free
}

TEST_CASE("casualty: a carrying bearer takes no cover cell when his squad halts, as planHalt says (#1256)") {
    const GameplayGrid g = testGrid();
    World w({.seed = 173, .data = &realData(), .grid = &g});
    w.submit(spawnGeneric(kHome, 4));
    w.step();
    WorldTestAccess::wound(w, 3);
    setCarry(w, true);
    std::uint32_t bearer = kNoSoldier;
    for (int k = 0; k < 400; ++k) {
        w.step();
        bearer = w.soldierCarriedBy(3);
        if (bearer != kNoSoldier && w.soldierCarryPhase(bearer) == CarryPhase::Carrying) break;
    }
    REQUIRE(bearer != kNoSoldier);
    REQUIRE(w.soldierCarryPhase(bearer) == CarryPhase::Carrying);
    const HaltPlan plan = w.planHalt(0, {101, 111}, {0, 1});
    bool someSeeker = false;
    for (const HaltPlanMember& pm : plan.members) {
        if (pm.soldier == bearer) CHECK_FALSE(pm.seeker);
        someSeeker = someSeeker || pm.seeker;
    }
    CHECK(someSeeker);
    w.submit(move(0, {101, 111}, w.tick()));
    runToHalt(w, 0);
    CHECK(w.soldierCarryPhase(bearer) == CarryPhase::Carrying);
    CHECK_FALSE(w.soldierCoverCell(bearer));
    CHECK(w.soldierCoverCell(0)); // the leader takes cover as built
}

TEST_CASE("casualty: a man sent to carry gives his cover cell up (#1256, crossing.md 5.3)") {
    const GameplayGrid g = testGrid();
    World w({.seed = 173, .data = &realData(), .grid = &g});
    w.submit(spawnGeneric(kHome, 4));
    w.step();
    w.submit(move(0, {101, 111}, w.tick()));
    runToHalt(w, 0);
    for (std::uint32_t i = 0; i < 4; ++i)
        REQUIRE(w.soldierCoverCell(i)); // the halted squad holds its cover cells
    WorldTestAccess::wound(w, 3);
    setCarry(w, true);
    for (int k = 0; k < 21 && w.soldierCarriedBy(3) == kNoSoldier; ++k)
        w.step();
    const std::uint32_t d = w.soldierCarriedBy(3);
    REQUIRE(d != kNoSoldier);
    CHECK_FALSE(w.soldierCoverCell(d));
    for (std::uint32_t i = 0; i < 3; ++i)
        if (i != d) CHECK(w.soldierCoverCell(i)); // the others keep theirs
}

TEST_CASE("casualty: T-DRL-12 a drag goes on when the squad is shot at, and a Move order drops it") {
    const GameplayGrid g = testGrid();
    const DataTables d = casTables();
    {
        DragRun r(g, d);
        r.w.stepN(150);
        REQUIRE(r.w.soldierDragging(1) == 3);
        WorldTestAccess::setLastShotAt(r.w, 0, r.w.tick()); // fire during the drag: not a reason to drop it
        r.w.stepN(40);
        CHECK(r.w.soldierDragging(1) == 3);
    }
    DragRun r(g, d);
    r.w.stepN(200); // the dragger has the man and is part-way to the cell
    REQUIRE(r.w.soldierDragging(1) == 3);
    const Vec2 carried = r.w.soldierPosition(3);
    CHECK(length(carried - r.w.soldierPosition(1)) < Scalar(0.01)); // his position follows the dragger's
    r.w.submit(move(0, {101, 160}, r.w.tick()));
    r.w.step();
    int ended = 0;
    for (const CombatEvent& e : r.w.events())
        if (e.type == CombatEventType::DragEnded) {
            ++ended;
            CHECK(e.survived == 0); // dropped, not finished
            CHECK(e.shooter == 1);
            CHECK(e.target == 3);
        }
    CHECK(ended == 1);
    CHECK(r.w.soldierDragging(1) == kNoSoldier);
    CHECK(r.w.soldierDraggedBy(3) == kNoSoldier);
    CHECK_FALSE(r.w.soldierCoverCell(1).has_value());    // no cover cell: he did not get there
    CHECK(r.w.soldierGoal(3) == r.w.soldierPosition(3)); // and he does not crawl on to the safe cell
    const Vec2 dropped = r.w.soldierPosition(3);
    r.w.stepN(100);
    CHECK(length(r.w.soldierPosition(3) - dropped) < Scalar(0.01)); // he stays where he was dropped
}

TEST_CASE("casualty: T-DRL-12 an armed dragger fires nothing while he drags") {
    const GameplayGrid g = testGrid();
    const DataTables d = casTables();
    World w({.seed = 839, .data = &d, .grid = &g});
    w.submit(spawnAt(0, {101, 141}, CasFour));
    w.submit(spawnAt(1, {101, 11}, CasDummy, 1));
    w.step();
    const Vec2 at[4] = {{101, 141}, {105, 141}, {97, 141}, {101, 133}};
    for (std::uint32_t i = 0; i < 4; ++i)
        pin(w, i, at[i]);
    pin(w, 4, {101, 11});
    WorldTestAccess::setSuppression(w, 3, 0, SuppressionState::None, kNeverTick, Vec2{101, 11});
    WorldTestAccess::wound(w, 3);
    WorldTestAccess::setLastShotAt(w, 0, 0);
    bool dragging = false;
    int firedOther = 0, firedDragger = 0;
    for (Tick t = 0; t < 500; ++t) {
        w.step();
        for (const CombatEvent& e : w.events())
            if (e.type == CombatEventType::Shot) (e.shooter == 1 && dragging ? firedDragger : firedOther)++;
        dragging = w.soldierDragging(1) == 3;
    }
    CHECK(firedOther > 0); // the rest of the squad shoots the whole time
    CHECK(firedDragger == 0);
}

TEST_CASE("casualty: nobody drags a wounded man who is already in cover or still crawling to it") {
    const GameplayGrid g = testGrid();
    const DataTables d = casTables();
    SUBCASE("he fell on a rank-2 cell: not exposed") {
        DragRun r(g, d);
        r.w.step();
        // Put him on the safe cell and re-wound there: nothing to do for him.
        WorldTestAccess::place(r.w, 3, {101, 125});
        r.w.stepN(300);
        CHECK(r.w.soldierDragging(1) == kNoSoldier);
        CHECK(countEvents(r.w, CombatEventType::DragStarted) == 0);
    }
    SUBCASE("he is crawling (a rank-2 cell within 3 cells): the squad waits for the crawl") {
        const DataTables d1 = casTables();
        World w({.seed = 839, .data = &d1, .grid = &g});
        w.submit(spawnGeneric({101, 135}, 4));
        w.submit(spawnGeneric({101, 11}, 1, 1));
        w.step();
        const Vec2 at[4] = {{101, 135}, {105, 135}, {97, 135}, {101, 129}};
        for (std::uint32_t i = 0; i < 4; ++i)
            pin(w, i, at[i]);
        pin(w, 4, {101, 11});
        WorldTestAccess::setSuppression(w, 3, 0, SuppressionState::None, kNeverTick, Vec2{101, 11});
        WorldTestAccess::wound(w, 3);
        WorldTestAccess::setLastShotAt(w, 0, 0);
        REQUIRE(length(w.soldierGoal(3) - w.soldierPosition(3)) > Scalar(1)); // a cell to crawl to
        w.stepN(110); // past tick 100, when a drag could start: he is still crawling (0.3 m/s)
        CHECK(w.soldierDragging(1) == kNoSoldier);
        CHECK(w.soldierDragging(2) == kNoSoldier);
    }
}

TEST_CASE("casualty: who is sent, and when a drag is dropped") {
    const GameplayGrid g = testGrid();
    const DataTables d = casTables();
    const auto pinMan = [](World& w, std::uint32_t i) {
        WorldTestAccess::setSuppression(w, i, Scalar(90), SuppressionState::Pinned, w.tick(), Vec2{101, 11});
    };
    const auto starter = [](World& w) {
        for (const CombatEvent& e : w.events())
            if (e.type == CombatEventType::DragStarted) return e.shooter;
        return kNoSoldier;
    };
    SUBCASE("a pinned man is not sent: the next nearest goes") {
        DragRun r(g, d);
        r.w.stepN(99);
        pinMan(r.w, 1);
        r.w.step(); // the step of tick 100: the man is pinned when the drag is considered
        CHECK(starter(r.w) == 2);
    }
    SUBCASE("a man walking to a cover cell is not sent") {
        DragRun r(g, d);
        r.w.stepN(99);
        WorldTestAccess::setCover(r.w, 1, {50, 80}); // a cover cell far from where he stands
        r.w.step();
        CHECK(starter(r.w) == 2);
    }
    SUBCASE("drag_reach_m: nobody within reach, nobody sent") {
        const DataTables dr = casTables([](DrillRules& x) { x.casDragReachM = Scalar(5); });
        DragRun r(g, dr);
        r.w.stepN(300);
        CHECK(countEvents(r.w, CombatEventType::DragStarted) == 0);
        CHECK(r.w.soldierDragging(1) == kNoSoldier);
    }
    SUBCASE("a squad shot at on the tick itself starts nobody") {
        DragRun r(g, d);
        r.w.stepN(99);
        WorldTestAccess::setShotAtBy(r.w, 0, 4);
        r.w.step();
        CHECK(r.w.soldierDragging(1) == kNoSoldier);
        CHECK(r.w.squads()[0].lastShotAt == r.w.tick() - 1);
    }
    SUBCASE("the dragger is pinned mid-drag: dropped, the man stays") {
        DragRun r(g, d);
        r.w.stepN(200);
        REQUIRE(r.w.soldierDragging(1) == 3);
        pinMan(r.w, 1);
        r.w.step();
        CHECK(r.w.soldierDragging(1) == kNoSoldier);
        CHECK(countEvents(r.w, CombatEventType::DragEnded) == 1);
        CHECK(r.w.soldierGoal(3) == r.w.soldierPosition(3)); // he does not crawl on to the safe cell
        const Vec2 at = r.w.soldierPosition(3);
        r.w.stepN(60);
        CHECK(r.w.soldierPosition(3) == at);
    }
    SUBCASE("the dragger is blocked: dropped") {
        DragRun r(g, d);
        r.w.stepN(200);
        REQUIRE(r.w.soldierDragging(1) == 3);
        WorldTestAccess::setBlocked(r.w, 1);
        r.w.step();
        CHECK(r.w.soldierDragging(1) == kNoSoldier);
    }
    SUBCASE("the dragger dies mid-drag: dropped") {
        DragRun r(g, d);
        r.w.stepN(200);
        REQUIRE(r.w.soldierDragging(1) == 3);
        WorldTestAccess::kill(r.w, 1);
        r.w.step();
        CHECK(r.w.soldierDragging(1) == kNoSoldier);
        CHECK(countEvents(r.w, CombatEventType::DragEnded) == 1);
    }
    SUBCASE("the squad is shot at and retakes cover: the dragger's goal is the drag's, not a cover cell") {
        DragRun base(g, d);
        Tick baseEnd = kNeverTick;
        while (base.w.tick() < 600 && baseEnd == kNeverTick) {
            base.w.step();
            if (countEvents(base.w, CombatEventType::DragEnded) > 0) baseEnd = base.w.tick();
        }
        REQUIRE(baseEnd != kNeverTick);
        DragRun r(g, d);
        r.w.stepN(200);
        REQUIRE(r.w.soldierDragging(1) == 3);
        WorldTestAccess::setSuppression(r.w, 0, Scalar(5), SuppressionState::None, r.w.tick(), Vec2{101, 11});
        Tick end = kNeverTick;
        while (r.w.tick() < 600 && end == kNeverTick) {
            r.w.step();
            if (r.w.soldierDragging(1) == 3) CHECK_FALSE(r.w.soldierCoverCell(1).has_value()); // not a seeker
            if (countEvents(r.w, CombatEventType::DragEnded) > 0) end = r.w.tick();
        }
        CHECK(end == baseEnd);
    }
}

TEST_CASE("casualty: where a wounded man's crawl goes") {
    const GameplayGrid g = testGrid();
    const DataTables d = casTables();
    const auto lone = [&](Vec2 at, std::optional<Vec2> threat) {
        World w({.seed = 839, .data = &d, .grid = &g});
        w.submit(spawnGeneric(at));
        w.step();
        pin(w, 0, at);
        WorldTestAccess::setSuppression(w, 0, 0, SuppressionState::None, kNeverTick, threat);
        return w;
    };
    SUBCASE("his own lastThreat, not the squad's guess: from the north no cover is near, so he stays") {
        World w = lone({101, 113}, Vec2{101, 13});
        WorldTestAccess::wound(w, 0);
        CHECK(w.soldierGoal(0) == w.soldierPosition(0));
    }
    SUBCASE("already at rank 2: he stays") {
        World w = lone({101, 125}, Vec2{101, 11});
        WorldTestAccess::wound(w, 0);
        CHECK(w.soldierGoal(0) == w.soldierPosition(0));
    }
    SUBCASE("a goal left from the walk he fell in is dropped") {
        World w = lone({101, 113}, Vec2{101, 13});
        WorldTestAccess::setGoal(w, 0, {101, 60});
        WorldTestAccess::wound(w, 0);
        CHECK(w.soldierGoal(0) == w.soldierPosition(0));
    }
    SUBCASE("a crawl that cannot go on ends where he lies (blocked step)") {
        const GameplayGrid lake = testGrid(Feature::Wall, TerrainClass::Open, 40, 60, [](GameplayGrid& gg) {
            for (std::uint32_t x = 40; x <= 60; ++x)
                gg.setTerrain(x, 70, TerrainClass::Water); // row 70: y 140-142 m
        });
        World w({.seed = 839, .data = &d, .grid = &lake});
        w.submit(spawnGeneric({101, 139}));
        w.step();
        pin(w, 0, {101, 139});
        WorldTestAccess::wound(w, 0);
        WorldTestAccess::setGoal(w, 0, {101, 160}); // across the water
        w.stepN(600);
        CHECK(w.soldierPosition(0).y < Scalar(140));
        CHECK(w.soldierGoal(0) == w.soldierPosition(0));
    }
}

TEST_CASE(
    "casualty: a wounded man lies flat: a hump hides him where it would not hide a crouched man (#1323)") {
    // height-sight.md 2.4: the crawl and nearestSafeCell read cover rank with c prone (0.4 m). Q (his own
    // lastThreat) is at cell (50, 6), far south; a 0.8 m hump at cells (50..51, 56). Right behind it (row 57)
    // the ray from Q is ~0.41 m high at the hump: hidden lying flat, not crouched (1.1 m).
    const GameplayGrid g = testGrid(Feature::Wall, TerrainClass::Open, 1, 0, [](GameplayGrid& gg) {
        gg.setHeight(50, 56, Scalar(0.8));
        gg.setHeight(51, 56, Scalar(0.8));
    });
    const DataTables d = casTables();
    const Vec2 threat = GameplayGrid::cellCentre(50, 6);
    const auto lone = [&](Vec2 at) {
        World w({.seed = 839, .data = &d, .grid = &g});
        w.submit(spawnGeneric(at));
        w.step();
        pin(w, 0, at);
        WorldTestAccess::setSuppression(w, 0, 0, SuppressionState::None, kNeverTick, threat);
        return w;
    };
    SUBCASE("in the hump's lee he is already at rank 2 lying flat: he stays") {
        World w = lone(GameplayGrid::cellCentre(50, 57));
        REQUIRE(WorldTestAccess::coverRankAs(w, {50, 57}, cellOf(threat), 1) == 0); // crouched: exposed
        WorldTestAccess::wound(w, 0);
        CHECK(w.soldierGoal(0) == w.soldierPosition(0));
    }
    SUBCASE("three cells east, in the open, he crawls into the lee") {
        World w = lone(GameplayGrid::cellCentre(54, 57));
        REQUIRE(WorldTestAccess::coverRankAs(w, {54, 57}, cellOf(threat), 0) == 0);
        WorldTestAccess::wound(w, 0);
        REQUIRE_FALSE(w.soldierGoal(0) == w.soldierPosition(0));
        const CellXY goal = cellOf(w.soldierGoal(0));
        CHECK(WorldTestAccess::coverRankAs(w, goal, cellOf(threat), 0) == 2);
        CHECK(WorldTestAccess::coverRankAs(w, goal, cellOf(threat), 1) == 0);
        CHECK(chebyshev(goal, {54, 57}) <= 3);
    }
}

TEST_CASE("casualty: a wounded man lying flat behind a hump is not dragged; in front of it he is (#1323)") {
    // height-sight.md 2.4: the drag's own test reads cover rank with c prone. T-DRL-12's squad and threat (Q
    // at cell (50, 5)) on a grid without the wall and a 0.8 m hump across row 63 (cells x 46..54). Behind it
    // (row 67) the ray from Q is ~0.43 m high at the hump: hidden lying flat, not crouched. In front of it
    // (row 58) he is in the open and the nearest prone rank-2 cell is 6 cells north, past the crawl radius.
    const GameplayGrid g = testGrid(Feature::Wall, TerrainClass::Open, 1, 0, [](GameplayGrid& gg) {
        for (std::uint32_t x = 46; x <= 54; ++x)
            gg.setHeight(x, 63, Scalar(0.8));
    });
    const DataTables d = casTables();
    for (const Scalar wy : {Scalar(135), Scalar(117)}) {
        CAPTURE(wy);
        World w({.seed = 839, .data = &d, .grid = &g});
        w.submit(spawnGeneric({101, 141}, 4));
        w.submit(spawnGeneric({101, 11}, 1, 1));
        w.step();
        const Vec2 at[4] = {{101, 141}, {105, 141}, {97, 141}, {101, wy}};
        for (std::uint32_t i = 0; i < 4; ++i)
            pin(w, i, at[i]);
        pin(w, 4, {101, 11});
        const bool behind = wy == Scalar(135);
        REQUIRE(WorldTestAccess::coverRankAs(w, cellOf(at[3]), {50, 5}, 0) == (behind ? 2u : 0u));
        REQUIRE(WorldTestAccess::coverRankAs(w, cellOf(at[3]), {50, 5}, 1) == 0); // crouched: exposed
        WorldTestAccess::setSuppression(w, 3, 0, SuppressionState::None, kNeverTick, Vec2{101, 11});
        WorldTestAccess::wound(w, 3);
        WorldTestAccess::setLastShotAt(w, 0, 0);
        REQUIRE(w.soldierGoal(3) == w.soldierPosition(3)); // no crawl either way
        int started = 0;
        for (int k = 0; k < 300; ++k) {
            w.step();
            started += countEvents(w, CombatEventType::DragStarted);
        }
        CHECK(started == (behind ? 0 : 1));
    }
}

TEST_CASE("casualty: T-DRL-11 a wounded man crawls to the nearest rank-2 cell at crawl_mps") {
    const GameplayGrid g = testGrid();
    const DataTables d = casTables();
    World w({.seed = 839, .data = &d, .grid = &g});
    w.submit(spawnGeneric({101, 113}));
    w.step();
    pin(w, 0, {101, 113});
    WorldTestAccess::setSuppression(w, 0, 0, SuppressionState::None, kNeverTick, Vec2{101, 213});
    WorldTestAccess::wound(w, 0);
    CHECK(length(w.soldierGoal(0) - Vec2{101, 117}) < Scalar(0.01));
    w.stepN(240);
    CHECK(length(w.soldierPosition(0) - Vec2{101, 117}) > Scalar(0.25));
    w.stepN(20);
    CHECK(length(w.soldierPosition(0) - Vec2{101, 117}) < Scalar(0.25)); // 3.75 m at 0.015 m a tick
    const Vec2 there = w.soldierPosition(0);
    w.stepN(100);
    CHECK(w.soldierPosition(0) == there);
    SUBCASE("isolation: crawl_radius_cells 1 and he stays") {
        const DataTables d1 = casTables([](DrillRules& x) { x.casCrawlRadiusCells = 1; });
        World s({.seed = 839, .data = &d1, .grid = &g});
        s.submit(spawnGeneric({101, 113}));
        s.step();
        pin(s, 0, {101, 113});
        WorldTestAccess::setSuppression(s, 0, 0, SuppressionState::None, kNeverTick, Vec2{101, 213});
        WorldTestAccess::wound(s, 0);
        s.stepN(100);
        CHECK(length(s.soldierPosition(0) - Vec2{101, 113}) < Scalar(0.01));
    }
}

TEST_CASE(
    "casualty: T-DRL-10 every suppressible casualty draws once; wounded_share picks wounded or killed") {
    const GameplayGrid g = testGrid();
    struct Out {
        std::vector<CombatEventType> seq; // Shot, Hit, Kill in order (Wounded and drags left out)
        int kills = 0, wounded = 0, drawsAfter = 0;
        std::uint64_t rng = 0;
        bool woundedAfterKill = true;
    };
    const auto run = [&](Scalar share) {
        const DataTables d = casTables([&](DrillRules& x) {
            x.casWoundedShare = share;
            x.casMinFighters = 8; // nobody drags: the fight cannot differ
        });
        World w({.seed = 839, .data = &d, .grid = &g});
        w.submit(spawnAt(0, {101, 101}, CasGunner));
        w.submit(spawnAt(0, {103, 101}, CasGunner));
        w.submit(spawnAt(0, {99, 101}, CasGunner));
        w.submit(spawnAt(1, {101, 201}, CasGunner, 1));
        w.step();
        Out o;
        for (Tick t = 0; t < 1500; ++t) {
            w.step();
            std::vector<std::uint32_t> killed; // this step's Kills so far: a Wounded follows its man's Kill
            for (const CombatEvent& e : w.events()) {
                if (e.type == CombatEventType::Wounded) {
                    ++o.wounded;
                    o.woundedAfterKill = o.woundedAfterKill &&
                                         std::find(killed.begin(), killed.end(), e.target) != killed.end();
                    CHECK_FALSE(w.soldierAlive(e.target));
                    CHECK(w.soldierWounded(e.target));
                } else if (e.type == CombatEventType::Kill) {
                    ++o.kills;
                    killed.push_back(e.target);
                    o.seq.push_back(e.type);
                } else if (e.type == CombatEventType::Shot || e.type == CombatEventType::Hit) {
                    o.seq.push_back(e.type);
                }
            }
        }
        return o;
    };
    const Out all = run(Scalar(1)), none = run(Scalar(0));
    CHECK(all.kills >= 2);
    CHECK(all.wounded == all.kills);
    CHECK(all.woundedAfterKill);
    CHECK(none.wounded == 0);
    CHECK(all.seq == none.seq); // a wounded man changes nothing in the fight unless he is dragged
}

TEST_CASE("casualty: T-DRL-10 a man who falls inside a building or aboard is killed and draws nothing") {
    const GameplayGrid g = testGrid();
    const DataTables d = casTables([](DrillRules& x) { x.casWoundedShare = Scalar(1); });
    const auto rngAfter = [&](std::initializer_list<std::uint32_t> hit, bool stubs, int* wounded) {
        World w({.seed = 839, .data = &d, .grid = &g});
        w.submit(spawnGeneric({101, 101}, 3));
        w.step();
        if (stubs) {
            WorldTestAccess::markInside(w, 0);
            WorldTestAccess::markAboard(w, 1);
        }
        WorldTestAccess::strike(w, hit);
        if (wounded) *wounded = countEvents(w, CombatEventType::Wounded);
        const Rng r = WorldTestAccess::rng(w);
        return std::vector<std::uint64_t>(r.state(), r.state() + 4);
    };
    int wounded = 0;
    const auto three = rngAfter({0, 1, 2}, true, &wounded);
    CHECK(wounded == 1); // only the man outside is wounded (share 1)
    const auto one = rngAfter({2}, true, nullptr);
    const auto none = rngAfter({}, true, nullptr);
    CHECK(three == one); // the men inside and aboard drew nothing
    CHECK(one != none);  // the man outside drew once
    const auto outside = rngAfter({0, 1, 2}, false, nullptr);
    CHECK(outside != one); // all three outside: three draws
}

TEST_CASE("casualty: a snapshot whose drag links cannot be is refused") {
    const GameplayGrid g = testGrid();
    const DataTables d = casTables();
    const WorldConfig cfg{.data = &d, .grid = &g};
    const auto loads = [&](const std::function<void(World&)>& tamper, const DataTables* tables = nullptr) {
        DragRun r(g, d);
        r.w.stepN(150);
        REQUIRE(r.w.soldierDragging(1) == 3);
        tamper(r.w);
        WorldConfig c = cfg;
        if (tables) c.data = tables;
        return World::loadSnapshot(r.w.saveSnapshot(), c).has_value();
    };
    CHECK(loads([](World&) {}));
    CHECK_FALSE(loads([](World& w) { WorldTestAccess::setDragging(w, 1, 99); }));   // not a soldier
    CHECK_FALSE(loads([](World& w) { WorldTestAccess::setDragging(w, 1, 2); }));    // a living man
    CHECK_FALSE(loads([](World& w) { WorldTestAccess::setDragging(w, 1, 4); }));    // another squad's man
    CHECK_FALSE(loads([](World& w) { WorldTestAccess::setDragging(w, 2, 3); }));    // two draggers, one man
    CHECK_FALSE(loads([](World& w) { WorldTestAccess::kill(w, 1); }));              // a dead dragger
    CHECK_FALSE(loads([](World& w) { WorldTestAccess::setWounded(w, 2, true); }));  // wounded but alive
    CHECK_FALSE(loads([](World& w) { WorldTestAccess::setWounded(w, 3, false); })); // not wounded
    // The same save into data with no drills block: no drag can exist.
    const DataTables off = casTables([](DrillRules& x) { x.enabled = false; });
    CHECK_FALSE(loads([](World&) {}, &off));
}

TEST_CASE("casualty: T-DRL-13 the drag is deterministic, replays, and a snapshot mid-drag loads back") {
    const GameplayGrid g = testGrid();
    const DataTables d = casTables();
    const auto run = [&](Tick ticks) {
        DragRun r(g, d);
        r.w.stepN(ticks);
        return std::move(r.w);
    };
    const World a = run(200), b = run(200);
    CHECK(a.stateHash() == b.stateHash());
    REQUIRE(a.soldierDragging(1) == 3);
    // The same hash with the casualty state differing is a different hash.
    {
        World c = run(200);
        WorldTestAccess::wound(c, 2); // another man wounded: state differs
        CHECK(c.stateHash() != a.stateHash());
    }
    const auto blob = a.saveSnapshot();
    auto loaded = World::loadSnapshot(blob, {.data = &d, .grid = &g});
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == a.stateHash());
    CHECK(loaded->soldierDragging(1) == 3);
    CHECK(loaded->soldierDraggedBy(3) == 1);
    World cont = run(200);
    cont.stepN(200);
    loaded->stepN(200);
    CHECK(loaded->stateHash() == cont.stateHash());
    CHECK(loaded->soldierDragging(1) == kNoSoldier); // finished by then, alike in both
    CHECK(coverCellIs(*loaded, 1, {50, 62}));
}

// ---- #837 (drills.md 4, 11): bounding. A squad of at least four on the move at normal pace that was shot at
// within 10 s moves in bounds: team A (the leader and the side-0 followers) rushes 15 m while team B holds;
// then B rushes up to its slots around the leader's place while A holds. T-DRL-4..7, T-DRL-13 (bound part).
// The set-up is the design's (the leader at (21, 180) going east to (241, 180), a shooter at (131, 280), fire
// at will from tick 100); the grid is 256 x 256 cells (512 m) because the design's shooter is outside the
// 128-cell test grid.
// ----

namespace {

const char* kBdUnits =
    "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
    "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
    "gunner,a,Gunner,infantry,rifle,1,1000,6,5,0,0,0,0,rifle_supp,1,x,foot\n"
    "quad,a,Quad,infantry,rifle,4,1000000,6,5,0,0,0,0,,1,x,foot\n"
    "quadarmed,a,Quad armed,infantry,rifle,4,1000000,6,5,0,0,0,0,rifle_supp,1,x,foot\n"
    "trio,a,Trio,infantry,rifle,3,1000000,6,5,0,0,0,0,,1,x,foot\n"
    "quint,a,Quint,infantry,rifle,5,1000000,6,5,0,0,0,0,,1,x,foot\n";
enum : std::uint32_t { BdGunner, BdQuad, BdQuadArmed, BdTrio, BdQuint };

DataTables bdTables(Scalar lengthM = Scalar(15)) {
    DataLoadResult out;
    parseTestFormations(out);
    parseWeaponsCsv(kUfWeapons, "w", out);
    parseUnitsCsv(kBdUnits, "u", out);
    parseTestMobility(out);
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    parseCombatRulesJson(ss.str(), "combat_rules.json", out);
    REQUIRE(out.ok());
    out.tables.combat->takeCoverRadiusCells = 0;
    out.tables.combat->takeCoverUnderFireRadiusCells = 3;
    out.tables.combat->takeCoverUnderFireGapS = Scalar(5);
    out.tables.combat->drills.boundLengthM = lengthM;
    return out.tables;
}

GameplayGrid bdGrid() {
    auto g = GameplayGrid::create(256, 256);
    REQUIRE(g);
    for (std::uint32_t y = 0; y < 256; ++y)
        for (std::uint32_t x = 0; x < 256; ++x)
            g->setTerrain(x, y, TerrainClass::Open);
    g->rebuildCosts(realData().terrain);
    return *g;
}

const Vec2 kBdLeader{21, 180};
const Vec2 kBdShooter{131, 280};

// Squad 0 (`unit`, its leader pinned at kBdLeader) ordered east to `to` on tick 2; squad 1 the shooter.
World bdWorld(const GameplayGrid& g, const DataTables& d, std::uint32_t unit = BdQuad, Vec2 to = {241, 180},
              Tick fireAt = 100, MovePace pace = MovePace::Normal, bool pinned = true, Tick moveAt = 2) {
    World w({.seed = 837, .data = &d, .grid = &g});
    w.submit(spawnAt(0, kBdLeader, unit));
    w.submit(spawnAt(1, kBdShooter, BdGunner));
    w.submit(setFire(1, FireMode::HoldFire, 0));
    w.stepN(2);
    const std::uint32_t men = static_cast<std::uint32_t>(w.squads()[0].members.size());
    if (pinned) { // a pin is not a command: a replay does not know it
        pin(w, 0, kBdLeader);
        pin(w, men, kBdShooter);
    }
    Command mv = move(0, to, moveAt);
    mv.pace = pace;
    mv.formation = Formation::Wedge;
    w.submit(mv);
    w.submit(setFire(1, FireMode::FireAtWill, fireAt));
    return w;
}

std::vector<Vec2> positions(const World& w, std::uint32_t squad) {
    std::vector<Vec2> p;
    for (const auto m : w.squads()[squad].members)
        p.push_back(w.soldierPosition(m));
    return p;
}

// One recorded stretch of a bound phase.
struct BoundPhase {
    std::uint8_t phase;
    Tick from, to; // the first step that ran in the phase and the last
};

// Steps to `until` and checks, step by step, what the design says of the men's movement in each phase. The
// phase of a step is the one its drills step (7b) left, which the movement of the same step then used.
// Returns the phases seen, each with the first and the last step that ran in it.
std::vector<BoundPhase> runBound(World& w, Tick until) {
    std::vector<BoundPhase> phases;
    const Scalar rushStep = Scalar(2.2 * 0.05 * 1.5); // walk x fast speed_mult, per tick
    while (w.tick() < until) {
        const auto before = positions(w, 0);
        const Tick t = w.tick();
        w.step();
        const std::uint8_t phase = w.squadBoundPhase(0);
        if (phase == 0) continue;
        if (phases.empty() || phases.back().phase != phase || phases.back().to + 1 != t)
            phases.push_back({phase, t, t});
        else
            phases.back().to = t;
        const auto after = positions(w, 0);
        const std::uint32_t leader = w.squads()[0].leader;
        for (std::size_t k = 0; k < before.size(); ++k) {
            const std::uint32_t m = w.squads()[0].members[k];
            const Scalar step = length(after[k] - before[k]);
            INFO("step ", t, " phase ", int(phase), " man ", m, " team ", int(w.soldierBoundTeam(m)),
                 " step ", step);
            if (!w.soldierRushing(m)) {
                // In the open: no cover cell to walk to, so he holds. Exact: a man at his goal returns before
                // any arithmetic (moveOne), so his position is the same bits.
                CHECK(step == Scalar(0));
                continue;
            }
            // A rusher moves at the fast pace; the leader exactly so, a follower up to the hurry factor
            // (formations.md 4.3, 1.25 in the shipped data) behind his slot.
            if (m == leader)
                CHECK(step == doctest::Approx(rushStep).epsilon(0.01));
            else
                CHECK(step <= rushStep * Scalar(1.26));
        }
    }
    return phases;
}

} // namespace

TEST_CASE("drills: T-DRL-4 a squad under fire moves in bounds, A then B") {
    const GameplayGrid g = bdGrid();
    const DataTables d = bdTables();
    World w = bdWorld(g, d);
    REQUIRE(w.squads()[0].members.size() == 4);
    // Ticks 100-159: the reaction; the first bound begins when it ends.
    int nReacts = 0;
    while (w.tick() < 160) {
        nReacts += reacts(w);
        CHECK(w.squadBoundPhase(0) == 0);
    }
    CHECK(nReacts == 1);
    CHECK(w.squads()[0].reactUntil == 160);
    // The teams: the leader and the side-0 followers are A, the side-1 follower B.
    const auto& members = w.squads()[0].members;
    std::vector<std::uint32_t> a, b;
    for (const auto m : members)
        (w.soldierBoundTeam(m) == 0 ? a : b).push_back(m);
    CHECK(a.size() == 3);
    CHECK(b.size() == 1);
    CHECK(w.soldierBoundTeam(w.squads()[0].leader) == 0);
    // The rest of the stretch, 1,400 ticks, checked step by step.
    const std::vector<BoundPhase> phases = runBound(w, 1560);
    REQUIRE(phases.size() >= 6);
    CHECK(phases[0].phase == 1);
    CHECK(phases[0].from ==
          160); // reactUntil: the drills step of tick 160 starts it, and that step's movement rushes
    for (std::size_t k = 1; k < phases.size(); ++k)
        CHECK(phases[k].phase == (phases[k - 1].phase == 1 ? 2 : 1)); // A, B, A, B ...
    // A ends once the leader has gone 15 m in a straight line: 15 / 0.165 = 91 ticks.
    for (const BoundPhase& p : phases)
        if (p.phase == 1 && &p != &phases.back()) {
            const Tick len = p.to - p.from + 1;
            CHECK(len >= 90);
            CHECK(len <= 93);
        }
    // B ends when it is at its slots, or after max_s (160 ticks).
    for (const BoundPhase& p : phases)
        if (p.phase == 2 && &p != &phases.back()) CHECK(p.to - p.from + 1 <= 161);
}

TEST_CASE("drills: T-DRL-4 phase B walks team B to its slots around the leader, where he is") {
    const GameplayGrid g = bdGrid();
    const DataTables d = bdTables();
    World w = bdWorld(g, d);
    while (w.squadBoundPhase(0) != 2) {
        REQUIRE(w.tick() < 600);
        w.step();
    }
    const std::uint32_t leader = w.squads()[0].leader;
    const Vec2 lead = w.soldierPosition(leader);
    const Vec2 heading = w.squads()[0].heading;
    const Vec2 goalBefore = w.soldierGoal(leader);
    w.step();
    std::uint32_t bMen = 0;
    for (const auto m : w.squads()[0].members) {
        if (m == leader) continue;
        if (w.soldierBoundTeam(m) == 1) {
            ++bMen;
            // His goal is a slot beside and behind the leader's present place: within 6 m of it, behind
            // (the wedge puts its followers back from the leader).
            CHECK(length(w.soldierGoal(m) - lead) < Scalar(10));
            const Vec2 rel = w.soldierGoal(m) - lead;
            CHECK(rel.x * heading.x + rel.y * heading.y <
                  Scalar(-4)); // 5 m behind him (the wedge's slot), not 5 m less than a look-ahead
        } else {
            CHECK(length(w.soldierGoal(m) - w.soldierPosition(m)) <
                  Scalar(1)); // team A holds (cover or here)
        }
    }
    CHECK(bMen == 1);
    CHECK(w.squads()[0].heading == heading);    // the heading does not turn
    CHECK(w.soldierGoal(leader) == goalBefore); // and the leader gets no new goal
    CHECK(w.soldierPosition(leader) == lead);   // he is down
}

TEST_CASE("drills: T-DRL-4 a rusher ignores his suppression speed_mult, a pinned man too") {
    const GameplayGrid g = bdGrid();
    const DataTables d = bdTables();
    World w = bdWorld(g, d);
    while (w.squadBoundPhase(0) != 1) {
        REQUIRE(w.tick() < 400);
        w.step();
    }
    const std::uint32_t leader = w.squads()[0].leader;
    for (int k = 0; k < 10; ++k) {
        WorldTestAccess::setSuppression(w, leader, Scalar(70), SuppressionState::Pinned, w.tick(),
                                        kBdShooter);
        const Vec2 at = w.soldierPosition(leader);
        w.step();
        CHECK(length(w.soldierPosition(leader) - at) == doctest::Approx(0.165).epsilon(0.01));
    }
}

TEST_CASE("drills: T-DRL-5 rushers pick no target; the team on the ground fires") {
    const GameplayGrid g = bdGrid();
    const DataTables d = bdTables();
    World w = bdWorld(g, d, BdQuadArmed);
    std::size_t byRushers = 0, byResting = 0, byAnyUnbounded = 0;
    while (w.tick() < 1500) {
        std::vector<std::uint8_t> rushing;
        const std::uint8_t phase = w.squadBoundPhase(0);
        for (const auto m : w.squads()[0].members)
            rushing.push_back(w.soldierRushing(m));
        w.step();
        for (const CombatEvent& e : w.events()) {
            if (e.type != CombatEventType::Shot || e.shooter >= 4) continue;
            if (rushing[e.shooter])
                ++byRushers;
            else if (phase != 0)
                ++byResting;
            else
                ++byAnyUnbounded;
        }
    }
    CHECK(byRushers == 0);
    CHECK(byResting > 0);
    CHECK(byAnyUnbounded > 0); // before the first bound they fire as usual
}

TEST_CASE(
    "drills: T-DRL-6 bounding ends 201 ticks after the last shot, a trio never bounds, length_m 0 never") {
    const GameplayGrid g = bdGrid();
    const DataTables d = bdTables();
    SUBCASE("the threat ends") {
        World w = bdWorld(g, d);
        w.submit(setFire(1, FireMode::HoldFire, 600));
        while (w.tick() < 600)
            w.step();
        REQUIRE(w.squadBoundPhase(0) != 0);
        const Tick last = w.squads()[0].lastShotAt;
        REQUIRE(last < 600);
        while (w.tick() < last + 201) // the step of tick last + 200 is the last in which it is under threat
            w.step();
        CHECK(w.squadBoundPhase(0) != 0);
        w.step(); // tick last + 201: not shot at within 10 s any more
        CHECK(w.squadBoundPhase(0) == 0);
        for (const auto m : w.squads()[0].members)
            CHECK_FALSE(w.soldierCoverCell(m).has_value()); // released
        // Everyone walks on at the walk, 0.11 m a tick (a follower behind his slot hurries).
        const std::uint32_t leader = w.squads()[0].leader;
        const Vec2 at = w.soldierPosition(leader);
        w.step();
        CHECK(length(w.soldierPosition(leader) - at) == doctest::Approx(0.11).epsilon(0.01));
        CHECK(w.squads()[0].moving);
    }
    SUBCASE("three men never bound (min_men 4)") {
        World w = bdWorld(g, d, BdTrio);
        while (w.tick() < 700) {
            w.step();
            CHECK(w.squadBoundPhase(0) == 0);
        }
        CHECK(w.squads()[0].lastShotAt != kNeverTick); // under fire all the time
    }
    SUBCASE("length_m 0 turns it off") {
        const DataTables off = bdTables(Scalar(0));
        World w = bdWorld(g, off);
        while (w.tick() < 700) {
            w.step();
            CHECK(w.squadBoundPhase(0) == 0);
        }
    }
    SUBCASE("a fast move is a rush the player chose: no bounding") {
        World w = bdWorld(g, d, BdQuad, {241, 180}, 100, MovePace::Fast);
        while (w.tick() < 500) {
            w.step();
            CHECK(w.squadBoundPhase(0) == 0);
        }
        CHECK(w.squads()[0].lastShotAt != kNeverTick);
    }
}

TEST_CASE("drills: T-DRL-7 a bounding squad arrives: the bound ends within 15 m of the destination") {
    const GameplayGrid g = bdGrid();
    const DataTables d = bdTables();
    World w = bdWorld(g, d, BdQuad, {101, 180});
    const Vec2 dest{101, 180};
    w.stepN(3); // the Move is taken on the first step
    Tick endedAt = kNeverTick;
    Scalar leaderGap = 0;
    bool wasBounding = false;
    while (w.tick() < 3000 && w.squads()[0].moving) {
        w.step();
        const bool now = w.squadBoundPhase(0) != 0;
        if (wasBounding && !now && endedAt == kNeverTick) {
            endedAt = w.tick();
            leaderGap = length(w.soldierPosition(w.squads()[0].leader) - dest);
        }
        wasBounding = now;
    }
    CHECK_FALSE(w.squads()[0].moving); // under fire to the last, and it still got there
    REQUIRE(endedAt != kNeverTick);
    CHECK(leaderGap <= Scalar(15.2)); // the leader was within 15 m (one tick of rushing past)
    CHECK(w.squadBoundPhase(0) == 0);
    // Arrived: every man at his goal, none left holding a place short of his slot.
    for (const auto m : w.squads()[0].members)
        CHECK(length(w.soldierGoal(m) - w.soldierPosition(m)) <= Scalar(0.26));
    // The wedge they stand in is the one a squad that never bounded ends in (the same set-up with length_m
    // 0): no man is left behind at a place he held.
    const auto spread = [](const World& x) {
        Scalar widest = 0;
        for (const auto m : x.squads()[0].members)
            widest = std::max(widest, length(x.soldierPosition(m) - x.soldierPosition(x.squads()[0].leader)));
        return widest;
    };
    const DataTables off = bdTables(Scalar(0));
    World c = bdWorld(g, off, BdQuad, {101, 180});
    c.stepN(3);
    while (c.tick() < 3000 && c.squads()[0].moving)
        c.step();
    REQUIRE_FALSE(c.squads()[0].moving);
    CHECK(spread(w) <= spread(c) + Scalar(2));
}

TEST_CASE("drills: bounding survives a leader's death and a new Move, and ends with a Stop (#837)") {
    const GameplayGrid g = bdGrid();
    const DataTables d = bdTables();
    SUBCASE("the leader falls in phase A: the next man leads and the phase goes on") {
        World w = bdWorld(g, d, BdQuint);
        while (w.squadBoundPhase(0) != 1) {
            REQUIRE(w.tick() < 400);
            w.step();
        }
        w.stepN(10);
        WorldTestAccess::kill(w, w.squads()[0].leader);
        for (int k = 0; k < 6; ++k) {
            w.step();
            CHECK(w.squadBoundPhase(0) != 0);
        }
        CHECK(w.squads()[0].leader != 0);
    }
    SUBCASE("the leader falls this very tick: the phase is judged from the man who leads next") {
        World w = bdWorld(g, d, BdQuint);
        while (w.squadBoundPhase(0) != 1) {
            REQUIRE(w.tick() < 400);
            w.step();
        }
        w.stepN(10);
        const std::uint32_t fallen = w.squads()[0].leader;
        WorldTestAccess::kill(w, fallen);
        std::uint32_t next = kNoSoldier;
        for (const auto m : w.squads()[0].members)
            if (next == kNoSoldier && w.soldierAlive(m)) next = m;
        REQUIRE(next != kNoSoldier);
        // The start of this A phase is set so that the fallen man (where he lies) has gone 14.5 m from it and
        // his successor, further back, 15 m or more: the bound ends this tick only when it is judged from the
        // successor.
        const Vec2 from = w.soldierPosition(fallen) + Vec2{Scalar(14.5), 0};
        REQUIRE(length(w.soldierPosition(next) - from) >= Scalar(15.2));
        WorldTestAccess::setBound(w, 0, 1, w.squads()[0].boundTick, from);
        w.step();
        CHECK(w.squads()[0].leader == next);
        CHECK(w.squadBoundPhase(0) == 2);
    }
    SUBCASE("a new Move keeps the phase") {
        World w = bdWorld(g, d);
        while (w.squadBoundPhase(0) != 1) {
            REQUIRE(w.tick() < 400);
            w.step();
        }
        w.submit(move(0, {241, 150}, w.tick()));
        w.stepN(3);
        CHECK(w.squadBoundPhase(0) != 0);
        CHECK(w.squads()[0].destination == Vec2{241, 150});
    }
    SUBCASE("Stop ends it, and a halted squad takes cover as built") {
        World w = bdWorld(g, d);
        while (w.squadBoundPhase(0) != 2) {
            REQUIRE(w.tick() < 600);
            w.step();
        }
        w.submit(stop(0, w.tick()));
        w.step();
        CHECK(w.squadBoundPhase(0) == 0);
        CHECK_FALSE(w.squads()[0].moving);
    }
}

TEST_CASE("drills: T-DRL-13 (bound) the bound is deterministic, replays and snapshots") {
    const GameplayGrid g = bdGrid();
    const DataTables d = bdTables();
    const auto run = [&](Tick ticks) {
        World w = bdWorld(g, d, BdQuad, {241, 180}, 100, MovePace::Normal, false);
        while (w.tick() < ticks)
            w.step();
        return w;
    };
    const World a = run(900), b = run(900);
    CHECK(a.stateHash() == b.stateHash());
    const World r = World::fromReplay(a.replay(), 900, {.data = &d, .grid = &g});
    CHECK(r.stateHash() == a.stateHash());
    // Snapshots in phase A and in phase B load back to the same hash and go on alike.
    for (const std::uint8_t phase : {std::uint8_t(1), std::uint8_t(2)}) {
        World mid = bdWorld(g, d);
        while (mid.squadBoundPhase(0) != phase) {
            REQUIRE(mid.tick() < 700);
            mid.step();
        }
        mid.stepN(20);
        REQUIRE(mid.squadBoundPhase(0) == phase);
        const auto blob = mid.saveSnapshot();
        auto loaded = World::loadSnapshot(blob, {.data = &d, .grid = &g});
        REQUIRE(loaded);
        CHECK(loaded->stateHash() == mid.stateHash());
        CHECK(loaded->squadBoundPhase(0) == phase);
        CHECK(loaded->squads()[0].boundTick == mid.squads()[0].boundTick);
        CHECK(loaded->squads()[0].boundFrom == mid.squads()[0].boundFrom);
        mid.stepN(400);
        loaded->stepN(400);
        CHECK(loaded->stateHash() == mid.stateHash());
    }
    // The state is in the hash: a squad with a different bound length hashes differently.
    const DataTables longer = bdTables(Scalar(20));
    World c = bdWorld(g, longer);
    c.stepN(900);
    CHECK(c.stateHash() != a.stateHash());
}

TEST_CASE("drills: bounding trades speed for safety: the leader gets to a point later than with length_m 0") {
    const GameplayGrid g = bdGrid();
    const auto arrivalTick = [&](Scalar lengthM) {
        const DataTables d = bdTables(lengthM);
        World w = bdWorld(g, d, BdQuad, {241, 180}, 100, MovePace::Normal, false);
        while (w.tick() < 4000) {
            w.step();
            if (w.soldierPosition(w.squads()[0].leader).x >= 61) return w.tick();
        }
        return kNeverTick;
    };
    const Tick plain = arrivalTick(Scalar(0)), bounded = arrivalTick(Scalar(15));
    REQUIRE(plain != kNeverTick);
    REQUIRE(bounded != kNeverTick);
    // The first 40 m only (two bounds and a part): the halts cost time, but the rush is 1.5 times the walk,
    // so the cost is small (491 against 439 ticks). Further on the comparison turns round: one rifle's fire
    // suppresses a man who walks (speed_mult 0.75, then 0.2) and a rusher ignores it (drills.md 4), which the
    // design's arithmetic (1.7 against 2.2 m/s) leaves out.
    CHECK(bounded > plain + 30); // measured: 491 against 439
}

TEST_CASE("drills: the bound state is in the hash, field by field (#837)") {
    const GameplayGrid g = bdGrid();
    const DataTables d = bdTables();
    World w = bdWorld(g, d, BdQuad, {241, 180}, 100, MovePace::Normal, false);
    w.stepN(40);
    const auto hashWith = [&](std::uint8_t phase, Tick tick, Vec2 from) {
        World c = bdWorld(g, d, BdQuad, {241, 180}, 100, MovePace::Normal, false);
        c.stepN(40);
        WorldTestAccess::setBound(c, 0, phase, tick, from);
        return c.stateHash();
    };
    const std::uint64_t plain = w.stateHash();
    CHECK(hashWith(0, 0, {}) == plain);
    const std::uint64_t base = hashWith(1, 7, {3, 4});
    CHECK(base != plain);
    CHECK(hashWith(2, 7, {3, 4}) != base); // the phase
    CHECK(hashWith(1, 8, {3, 4}) != base); // the tick
    CHECK(hashWith(1, 7, {5, 4}) != base); // from.x
    CHECK(hashWith(1, 7, {3, 6}) != base); // from.y
}

TEST_CASE("drills: max_s ends a B phase that never gets to its slots, and a squad bounding does not react") {
    const GameplayGrid g = bdGrid();
    SUBCASE("bound.max_s 1: every B phase is over within 21 ticks") {
        DataTables d = bdTables();
        d.combat->drills.boundMaxS = Scalar(1);
        World w = bdWorld(g, d, BdQuad, {241, 180}, 100, MovePace::Normal, false);
        const std::vector<BoundPhase> phases = runBound(w, 900);
        REQUIRE(phases.size() >= 4);
        std::size_t bs = 0;
        for (const BoundPhase& p : phases)
            if (p.phase == 2 && &p != &phases.back()) {
                ++bs;
                CHECK(p.to - p.from + 1 <= 21);
            }
        CHECK(bs >= 2);
    }
    SUBCASE("react.fresh_s 2 would make a new contact in mid-bound: the bounding squad does not react") {
        DataTables d = bdTables();
        d.combat->drills.reactFreshS = Scalar(2);
        World w = bdWorld(g, d, BdQuad, {241, 180}, 100, MovePace::Normal, false);
        // A gap in the fire from tick 300 to 400 (5 s): longer than fresh_s, shorter than threat_s.
        w.submit(setFire(1, FireMode::HoldFire, 300));
        w.submit(setFire(1, FireMode::FireAtWill, 400));
        int n = 0;
        bool boundedAcrossGap = true;
        while (w.tick() < 700) {
            n += reacts(w);
            if (w.tick() > 305 && w.tick() < 420 && w.squadBoundPhase(0) == 0) boundedAcrossGap = false;
        }
        CHECK(boundedAcrossGap);
        CHECK(n == 1); // the first contact only
    }
}

TEST_CASE("drills: the team that rushes has no cover cell, the team that went to ground has (#837)") {
    // A wall of cells (15..100, 96) (x 30-201 m, y 192-194 m) just north of the men's route (y 171-186 m): it
    // stands between them and the shooter (131, 280), so men within 3 cells of it find rank-2 cover south of
    // it.
    auto grid = GameplayGrid::create(256, 256);
    REQUIRE(grid);
    for (std::uint32_t y = 0; y < 256; ++y)
        for (std::uint32_t x = 0; x < 256; ++x)
            grid->setTerrain(x, y, TerrainClass::Open);
    for (std::uint32_t x = 15; x <= 100; ++x)
        grid->setFeature(x, 96, Feature::Wall);
    grid->rebuildCosts(realData().terrain);
    const DataTables d = bdTables();
    World w = bdWorld(*grid, d, BdQuad, {241, 180}, 100, MovePace::Normal, false);
    std::size_t restingInCover = 0, phasesSeen = 0;
    std::uint8_t last = 0;
    while (w.tick() < 900) {
        w.step();
        const std::uint8_t phase = w.squadBoundPhase(0);
        phasesSeen += phase != last && phase != 0;
        last = phase;
        if (phase == 0) continue;
        for (const auto m : w.squads()[0].members) {
            INFO("tick ", w.tick(), " phase ", int(phase), " man ", m, " team ", int(w.soldierBoundTeam(m)));
            if (w.soldierRushing(m))
                CHECK_FALSE(w.soldierCoverCell(m).has_value()); // up and running: no cell held
            else
                restingInCover += w.soldierCoverCell(m).has_value();
        }
    }
    CHECK(phasesSeen >= 4);
    CHECK(restingInCover > 0); // the dive found cover for the men on the ground
}

TEST_CASE("drills: a bound cannot end by arrival, and a halt after the drills step ends it (#837)") {
    const GameplayGrid g = bdGrid();
    const DataTables d = bdTables();
    SUBCASE("phase B with the last waypoint reached: team B at its slots does not end the move") {
        World w = bdWorld(g, d, BdQuad, {241, 180}, 100, MovePace::Normal, false);
        while (w.squadBoundPhase(0) != 2) {
            REQUIRE(w.tick() < 600);
            w.step();
        }
        // The route's last leg is the long one (a path with its corner already passed).
        WorldTestAccess::setPath(w, 0, {w.soldierPosition(w.squads()[0].leader), {241, 180}}, 1);
        while (w.squadBoundPhase(0) == 2) {
            REQUIRE(w.tick() < 900);
            w.step();
            CHECK(w.squads()[0].moving);
        }
        CHECK(w.squadBoundPhase(0) == 1);
    }
    SUBCASE("a team B man blocked on his way to his slot counts as there: phase B ends") {
        World w = bdWorld(g, d, BdQuad, {241, 180}, 100, MovePace::Normal, false);
        while (w.squadBoundPhase(0) != 2) {
            REQUIRE(w.tick() < 600);
            w.step();
        }
        w.stepN(2); // team B is far from its slots
        REQUIRE(w.squadBoundPhase(0) == 2);
        for (const auto m : w.squads()[0].members)
            if (w.soldierBoundTeam(m) == 1) WorldTestAccess::setBlocked(w, m, true);
        w.step(); // the drills step reads the mark before movement clears it
        CHECK(w.squadBoundPhase(0) == 1);
    }
    SUBCASE("a halt (a failed path, say) after the drills step ends the bound at once") {
        World w = bdWorld(g, d, BdQuad, {241, 180}, 100, MovePace::Normal, false);
        while (w.squadBoundPhase(0) != 1) {
            REQUIRE(w.tick() < 400);
            w.step();
        }
        WorldTestAccess::haltSquad(w, 0);
        CHECK(w.squadBoundPhase(0) == 0);
        for (const auto m : w.squads()[0].members)
            CHECK_FALSE(w.soldierRushing(m));
    }
}

TEST_CASE("drills: with react off a squad still bounds at its first shot, and team B holds (#837)") {
    const GameplayGrid g = bdGrid();
    DataTables d = bdTables();
    d.combat->drills.reactPauseS = Scalar(0);
    World w = bdWorld(g, d, BdQuad, {241, 180}, 100, MovePace::Normal, false);
    const std::vector<BoundPhase> phases = runBound(w, 600);
    REQUIRE(phases.size() >= 2);
    CHECK(phases[0].phase == 1);
    CHECK(phases[0].from <= 103); // the first shot is on tick 100; lastShotAt is read from the tick after
}

TEST_CASE("drills: a squad whose path is still being found does not start a bound (#837)") {
    const GameplayGrid g = bdGrid();
    DataTables d = bdTables();
    // Shot at from tick 100 while halted; the Move comes on tick 300. On that tick the move has no path yet
    // (the drills step runs before the paths are taken): not eligible. A tick later it is.
    World w = bdWorld(g, d, BdQuad, {241, 180}, 100, MovePace::Normal, false, 300);
    while (w.tick() < 301)
        w.step(); // the last step run is tick 300's
    REQUIRE(w.squads()[0].moving);
    CHECK(w.squadBoundPhase(0) == 0);
    w.step();
    CHECK(w.squadBoundPhase(0) == 1);
}
