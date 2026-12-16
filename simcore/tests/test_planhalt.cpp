// Read-only order preview (#909, docs/design/formations.md section 11): World::planHalt() against the real
// halt. The grid is the take-cover tests' 128 x 128 open field (256 m) with a wall; squads are generic
// soldiers of player 0.
#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <functional>
#include <limits>
#include <span>
#include <string>
#include <vector>

#include "simcore/data.h"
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

// Open ground and, per test, wall cells set by the caller. Costs from the repository's terrain rules.
GameplayGrid openGrid(const std::function<void(GameplayGrid&)>& walls = {}) {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    for (std::uint32_t y = 0; y < 128; ++y)
        for (std::uint32_t x = 0; x < 128; ++x)
            g->setTerrain(x, y, TerrainClass::Open);
    if (walls) walls(*g);
    g->rebuildCosts(realData().terrain);
    return *g;
}

Command spawnGeneric(Vec2 at, std::uint32_t count, PlayerId p = 0) {
    Command c;
    c.player = p;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.count = count;
    return c;
}

Command moveTo(std::uint32_t squad, Vec2 to, Tick tick, Formation f = Formation::Auto) {
    Command c;
    c.tick = tick;
    c.type = CommandType::Move;
    c.squad = squad;
    c.target = to;
    c.formation = f;
    return c;
}

Vec2 centroidOf(const World& w, std::uint32_t squad) {
    Vec2 sum{};
    std::uint32_t n = 0;
    for (const auto m : w.squads()[squad].members)
        if (w.soldierHp(m) > 0) {
            sum = sum + w.soldierPosition(m);
            ++n;
        }
    return sum * (Scalar(1) / static_cast<Scalar>(n));
}

Vec2 unit(Vec2 v) {
    return v * (Scalar(1) / length(v));
}

// A small deterministic stream for the test's own scatter (not the sim's Rng: the sim must not draw here).
struct Lcg {
    std::uint32_t s;
    Scalar next() { // [0, 1)
        s = s * 1664525u + 1013904223u;
        return static_cast<Scalar>(s >> 8) / Scalar(16777216);
    }
};

// Steps until squad `si` has halted, then 300 ticks more so every man has walked to his cover cell.
void runToRest(World& w, std::uint32_t si) {
    bool moving = false;
    for (Tick t = 0; t < 900; ++t) {
        w.step();
        moving = w.squads()[si].moving;
        if (!moving && t > 2) break;
    }
    REQUIRE_FALSE(moving);
    for (Tick t = 0; t < 300; ++t)
        w.step();
}

} // namespace

TEST_CASE("plan halt: 20 seeds, the men stand where planHalt said, in the cover cell it said") {
    constexpr Vec2 kHome{101, 101};
    constexpr Scalar kEdge = Scalar(0.26); // arriveRadius (0.25 m) and a hair
    std::uint32_t men = 0, exact = 0, edge = 0, edgeSame = 0, ranked = 0, moved = 0;
    for (std::uint32_t seed = 1; seed <= 20; ++seed) {
        CAPTURE(seed);
        Lcg rng{seed * 7919u};
        // The squad goes 24 to 48 m along one of the four axes, a few metres off it, and a wall of 11 cells
        // crosses its way 4 to 8 m past the halt: a straight, clear walk, with cover ahead of the men.
        const std::uint32_t axis = seed % 4;
        const Vec2 forward = axis == 0   ? Vec2{1, 0}
                             : axis == 1 ? Vec2{0, 1}
                             : axis == 2 ? Vec2{-1, 0}
                                         : Vec2{0, -1};
        const Vec2 side{forward.y, -forward.x};
        const Vec2 dest = kHome + forward * (Scalar(24) + rng.next() * 24) + side * (rng.next() * 8 - 4);
        const Vec2 wallAt = dest + forward * (Scalar(4) + rng.next() * 4);
        const GameplayGrid g = openGrid([&](GameplayGrid& grid) {
            for (std::int32_t k = -5; k <= 5; ++k) {
                const Vec2 p = wallAt + side * (static_cast<Scalar>(k) * kCellSizeM);
                grid.setFeature(std::uint32_t(p.x / kCellSizeM), std::uint32_t(p.y / kCellSizeM),
                                Feature::Wall);
            }
        });
        const Formation f = seed % 3 == 0   ? Formation::Line
                            : seed % 3 == 1 ? Formation::Wedge
                                            : Formation::Column;
        const auto fresh = [&] {
            World w({.seed = seed, .data = &realData(), .grid = &g});
            w.submit(spawnGeneric(kHome, 5));
            w.step();
            return w;
        };
        // The real run first: its final heading is the one input the preview cannot know (the walk's last
        // leg follows the A* path, not the straight line), so the plan below is given it.
        World w = fresh();
        w.submit(moveTo(0, dest, w.tick(), f));
        runToRest(w, 0);
        const Vec2 heading = w.squads()[0].heading;

        World preview = fresh(); // the same world before the order
        const std::uint64_t before = preview.stateHash();
        const HaltPlan plan = preview.planHalt(0, dest, heading, f);
        CHECK(preview.stateHash() == before); // a query: no state changed
        REQUIRE(plan.members.size() == 5);
        preview.submit(moveTo(0, dest, preview.tick(), f));
        runToRest(preview, 0);
        CHECK(preview.stateHash() == w.stateHash()); // and the run after it is the run without it

        for (const HaltPlanMember& m : plan.members) {
            CAPTURE(m.soldier);
            ++men;
            ranked += m.rank > 0;
            moved += m.coverCell != m.slotCell;
            const auto cover = w.soldierCoverCell(m.soldier);
            REQUIRE(cover);
            const bool coverOk = *cover == m.coverCell;
            const bool standOk = cellOf(w.soldierPosition(m.soldier)) == cellOf(m.stand);
            // The real man stops within arriveRadius of his slot, so one whose slot lies within that of a
            // cell edge may end in the next cell, and then his cover search starts from there: not compared.
            const Scalar fx = m.slot.x / kCellSizeM - std::floor(m.slot.x / kCellSizeM);
            const Scalar fy = m.slot.y / kCellSizeM - std::floor(m.slot.y / kCellSizeM);
            const Scalar edgeM = std::min({fx, 1 - fx, fy, 1 - fy}) * kCellSizeM;
            if (edgeM < kEdge) {
                ++edge;
                edgeSame += coverOk && standOk;
                continue;
            }
            exact += coverOk && standOk;
            if (!coverOk || !standOk)
                MESSAGE("seed ", seed, " soldier ", m.soldier, ": planned slot (", m.slot.x, ", ", m.slot.y,
                        ") cover (", m.coverCell.x, ", ", m.coverCell.y, "), real cover (", cover->x, ", ",
                        cover->y, ") at (", w.soldierPosition(m.soldier).x, ", ",
                        w.soldierPosition(m.soldier).y, ")");
        }
    }
    MESSAGE(men, " men: ", exact, " exact, ", edge, " not compared (slot within ", kEdge,
            " m of a cell edge; ", edgeSame, " match anyway), ", ranked, " with cover, ", moved,
            " stepped to another cell");
    CHECK(exact == men - edge);
    CHECK(moved >= 20); // the scenes do exercise the cover search
}

namespace {
// A wall of cells (x, y) for x = lo..hi, along y = row.
GameplayGrid wallRow(std::uint32_t row, std::uint32_t lo, std::uint32_t hi) {
    return openGrid([&](GameplayGrid& g) {
        for (std::uint32_t x = lo; x <= hi; ++x)
            g.setFeature(x, row, Feature::Wall);
    });
}

bool distinctCells(const std::vector<CellXY>& cells) {
    for (std::size_t a = 0; a < cells.size(); ++a)
        for (std::size_t b = a + 1; b < cells.size(); ++b)
            if (cells[a] == cells[b]) return false;
    return true;
}
} // namespace

TEST_CASE("plan halt: a cell another squad holds is not planned; later plans see the earlier ones' picks") {
    const GameplayGrid g = wallRow(60, 30, 70); // metres y 120..122, x 60..142
    World w({.seed = 909, .data = &realData(), .grid = &g});
    w.submit(spawnGeneric({101, 101}, 1));
    w.submit(spawnGeneric({121, 101}, 4));
    w.step();
    WorldTestAccess::place(w, 0, {101, 101});
    w.submit(moveTo(0, {101, 111}, w.tick()));
    runToRest(w, 0);
    // The one man of squad 0 ends in the cover cell (50, 58) behind the wall (T-COV-4).
    REQUIRE(w.soldierCoverCell(0));
    const CellXY held = *w.soldierCoverCell(0);
    CHECK(held == CellXY{50, 58});

    // Squad 1 planned to the same spot: his plan does not take `held`.
    const HaltPlan alone = w.planHalt(1, {101, 111}, {0, 1});
    REQUIRE(alone.members.size() == 4);
    std::vector<CellXY> taken;
    for (const HaltPlanMember& m : alone.members)
        taken.push_back(m.coverCell);
    CHECK(std::find(taken.begin(), taken.end(), held) == taken.end());
    CHECK(distinctCells(taken));

    // Squad 0 re-ordered in the same list frees `held` (a move order releases his cover): planning both,
    // squad 0 first, he takes it again and squad 1 does not.
    const HaltPlanRequest both[] = {{.squad = 0, .destination = {101, 111}, .heading = {0, 1}},
                                    {.squad = 1, .destination = {101, 111}, .heading = {0, 1}}};
    const std::vector<HaltPlan> plans = w.planHalts(both);
    REQUIRE(plans.size() == 2);
    REQUIRE(plans[0].members.size() == 1);
    REQUIRE(plans[1].members.size() == 4);
    CHECK(plans[0].members[0].coverCell == held);
    std::vector<CellXY> all{plans[0].members[0].coverCell};
    for (const HaltPlanMember& m : plans[1].members)
        all.push_back(m.coverCell);
    CHECK(distinctCells(all));
    for (const HaltPlanMember& m : plans[1].members)
        CHECK(m.rank == 2); // heavy: the wall is between each man and the guessed Q, not "hidden"
    CHECK_FALSE(plans[1].members[0].hidden);
    CHECK(plans[1].threatGuessed);
}

TEST_CASE("plan halt: dead men drop out, bad requests give empty plans, nothing changes") {
    const GameplayGrid g = wallRow(60, 30, 70);
    World w({.seed = 910, .data = &realData(), .grid = &g});
    w.submit(spawnGeneric({101, 101}, 5));
    w.step();
    CHECK(w.planHalt(0, {101, 111}, {0, 1}).members.size() == 5);
    WorldTestAccess::kill(w, 1);
    WorldTestAccess::kill(w, 3);
    const std::uint64_t afterKills = w.stateHash();
    const HaltPlan plan = w.planHalt(0, {101, 111}, {0, 1});
    REQUIRE(plan.members.size() == 3);
    CHECK(plan.members[0].soldier == 0);
    CHECK(plan.members[1].soldier == 2);
    CHECK(plan.members[2].soldier == 4);
    CHECK(w.stateHash() == afterKills);

    const Scalar nan = std::numeric_limits<Scalar>::quiet_NaN();
    CHECK(w.planHalt(7, {101, 111}, {0, 1}).members.empty());     // no such squad
    CHECK(w.planHalt(0, {nan, 111}, {0, 1}).members.empty());     // destination not finite
    CHECK(w.planHalt(0, {101, 111}, {0, 0}).members.size() == 3); // a zero heading falls back to (0, 1)
    CHECK(w.planHalts({}).empty());
    CHECK(w.stateHash() == afterKills);
}

TEST_CASE("plan halt: without a grid the slots are planned and nobody takes cover") {
    World w({.seed = 911, .data = &realData()});
    w.submit(spawnGeneric({101, 101}, 3));
    w.step();
    const HaltPlan plan = w.planHalt(0, {101, 151}, {0, 1}, Formation::Line);
    REQUIRE(plan.members.size() == 3);
    for (const HaltPlanMember& m : plan.members) {
        CHECK(m.rank == 0);
        CHECK_FALSE(m.seeker);
        CHECK(m.stand.x == m.slot.x);
    }
    CHECK(plan.members[0].slot.x == Scalar(101)); // the leader on the destination
    CHECK(plan.members[0].slot.y == Scalar(151));
}

TEST_CASE("plan halt: a dead leader hands the destination to the next man, as the real move does") {
    const GameplayGrid g = openGrid();
    World w({.seed = 912, .data = &realData(), .grid = &g});
    w.submit(spawnGeneric({101, 101}, 4));
    w.step();
    WorldTestAccess::kill(w, 0);
    const Vec2 dest{101, 141};
    const HaltPlan plan = w.planHalt(0, dest, {0, 1});
    REQUIRE(plan.members.size() == 3);
    CHECK(plan.members[0].soldier == 1);
    CHECK(plan.members[0].slot == dest); // soldier 1 is the new leader (lowest living)
    w.submit(moveTo(0, dest, w.tick()));
    runToRest(w, 0);
    CHECK(length(w.soldierPosition(1) - dest) <= Scalar(0.26));
}

namespace {
// #999: a plan's Q and cover cells against the real halt of the Move it previews. `fresh` builds the world
// before the order twice (World is not copyable; the build is deterministic): one is planned, one is sent
// `order` and run to rest.
void checkPlanMatchesHalt(const std::function<World()>& fresh, const HaltPlanRequest& request,
                          const std::function<Command(Tick)>& order) {
    const World before = fresh();
    const HaltPlan plan = before.planHalts(std::span<const HaltPlanRequest>(&request, 1)).front();
    REQUIRE_FALSE(plan.members.empty());
    World w = fresh();
    w.submit(order(w.tick()));
    runToRest(w, request.squad);
    REQUIRE(w.squadCoverThreat(request.squad));
    CHECK(length(plan.threat - *w.squadCoverThreat(request.squad)) <= Scalar(0.5));
    for (const HaltPlanMember& m : plan.members) {
        CAPTURE(m.soldier);
        REQUIRE(w.soldierCoverCell(m.soldier));
        CHECK(*w.soldierCoverCell(m.soldier) == m.coverCell);
    }
}

Command withFinalHeading(Command c, Vec2 heading) {
    c.finalHeading = heading;
    return c;
}
} // namespace

TEST_CASE(
    "plan halt (#999): a dragged facing is Q's rule 2a in the plan, as in the halt, over the zone guess") {
    // Player 1's start zone is the north band, so without a final heading Q is guessed north (rule 3). The
    // player drags the facing west: the halt takes Q 100 m west (rule 2a), and so must the plan.
    const GameplayGrid g = wallRow(60, 30, 70);
    const std::vector<ScenarioSide> sides{
        {.player = 0, .faction = "test", .startZone = {{0, 0}, {256, 0}, {256, 40}, {0, 40}}},
        {.player = 1, .faction = "test", .startZone = {{0, 200}, {256, 200}, {256, 256}, {0, 256}}}};
    const auto fresh = [&] {
        World w({.seed = 999, .data = &realData(), .grid = &g, .sides = &sides});
        w.submit(spawnGeneric({101, 101}, 5));
        w.step();
        return w;
    };
    constexpr Vec2 kDest{101, 113};
    constexpr Vec2 kWest{-1, 0};
    const HaltPlanRequest drag{.squad = 0, .destination = kDest, .heading = kWest, .hasFinalHeading = true};
    checkPlanMatchesHalt(fresh, drag, [&](Tick t) { return withFinalHeading(moveTo(0, kDest, t), kWest); });

    const World w = fresh();
    const HaltPlan plan = w.planHalt(0, kDest, kWest, Formation::Auto, true);
    CHECK(plan.threatGuessed);
    CHECK(plan.threat.x < kDest.x - 90); // west, not toward the north zone

    SUBCASE("isolation: the same heading without the flag is only a guess, and the zone wins (rule 3)") {
        const HaltPlan guess = w.planHalt(0, kDest, kWest);
        CHECK(guess.threat.y > kDest.y + 90);
    }
    SUBCASE("a zero heading with the flag is no final heading, as for the command") {
        const HaltPlan none = w.planHalt(0, kDest, {0, 0}, Formation::Auto, true);
        CHECK(none.threat.y > kDest.y + 90);
    }
}

TEST_CASE("plan halt (#999): a final heading the squad holds from its last order does not steer the plan") {
    // The squad arrives facing south (a Move with a final heading, kept after the arrival). A plain move
    // east clears it, so the halt guesses Q along the way it walked (rule 4, no zones): the plan must not
    // use the old south facing.
    const GameplayGrid g = openGrid();
    const auto fresh = [&] {
        World w({.seed = 998, .data = &realData(), .grid = &g});
        w.submit(spawnGeneric({101, 101}, 5));
        w.step();
        w.submit(withFinalHeading(moveTo(0, {101, 111}, w.tick()), {0, -1}));
        runToRest(w, 0);
        return w;
    };
    REQUIRE(fresh().squads()[0].hasFinalHeading);

    constexpr Vec2 kDest{141, 111};
    const HaltPlanRequest click{.squad = 0, .destination = kDest, .heading = {1, 0}};
    checkPlanMatchesHalt(fresh, click, [&](Tick t) { return moveTo(0, kDest, t); });
    const HaltPlan plan = fresh().planHalt(0, kDest, {1, 0});
    CHECK(plan.threat.x > kDest.x + 90); // east, the way it walks; not south
}
