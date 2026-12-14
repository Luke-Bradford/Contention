// Taking cover when a squad halts (#173; docs/design/formations.md section 11). T-COV-4 .. T-COV-13 are the
// design's acceptance tests (section 11.10), each with its isolation case. Unless stated: a 128 x 128 open
// grid (256 m) with wall cells (x, 60) for x = 40..60, generic soldiers (infantry, unarmed), one-man squads
// of player 0 at (101, 101) m, and the repository's data (take_cover as shipped: radius 8, guess 100 m).
#include <doctest/doctest.h>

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

// T-COV-12's run: simcli --seed 1 --ticks 9600 ... --scenario hold_wall --advance-to 620,428.
World runHoldWall(const DataTables& d, std::size_t& coverHits, std::uint64_t seed = 1) {
    World w(tcov12Config(d, seed));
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
    std::size_t deadOn = 0, deadOff = 0, hitsOn = 0, hitsOff = 0;
    for (std::uint64_t seed = 1; seed <= 10; ++seed) {
        std::size_t h = 0;
        deadOn += deadOf(runHoldWall(realData(), h, seed), 0);
        hitsOn += h;
        deadOff += deadOf(runHoldWall(d0, h, seed), 0);
        hitsOff += h;
    }
    MESSAGE("seeds 1-10, taking cover on / off: ADC dead ", deadOn, " / ", deadOff, ", cover hits ", hitsOn,
            " / ", hitsOff);
    CHECK(deadOn < deadOff);
    CHECK(hitsOn > hitsOff);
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
    "dummy,a,Dummy,infantry,rifle,1,1000000,6,5,0,0,0,0,,1,x,foot\n";
enum : std::uint32_t { UfGunner, UfDummy };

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
