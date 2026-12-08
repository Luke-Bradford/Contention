// Squad formations (#9): leader + slots, line / wedge / column, catch-up speeds, leader succession.

#include <doctest/doctest.h>

#include <cmath>
#include <vector>

#include "simcore/data.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

Command spawn(PlayerId p, Vec2 at, std::uint32_t count, Tick t = 0, Vec2 heading = {0, 1}) {
    Command c;
    c.tick = t;
    c.player = p;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.count = count;
    c.heading = heading;
    return c;
}

Command move(Tick t, std::uint32_t squad, Vec2 to, Formation f = Formation::Auto) {
    Command c;
    c.tick = t;
    c.player = 0;
    c.type = CommandType::Move;
    c.squad = squad;
    c.target = to;
    c.formation = f;
    return c;
}

// Soldiers halt once within arriveRadius (0.25 m) of their goal, so positions match to that.
void checkAt(Vec2 actual, Vec2 expected, Scalar tolerance = Scalar(0.001)) {
    CHECK(std::abs(actual.x - expected.x) <= tolerance);
    CHECK(std::abs(actual.y - expected.y) <= tolerance);
}

constexpr Scalar kHalted = Scalar(0.26);

// Runs a 4-man squad from the origin to (100, 0), heading east, and returns the world once it has arrived.
// It spawns facing east, so the move is no turn and the slots stay in member order (#420).
World marchEast(Formation f) {
    World w({.seed = 3});
    w.submit(spawn(0, {0, 0}, 4, 0, {1, 0}));
    w.submit(move(1, 0, {100, 0}, f));
    w.stepN(3000);
    REQUIRE_FALSE(w.squads()[0].moving);
    return w;
}

} // namespace

TEST_CASE("formation: slot offsets for each shape (x = right, y = forward)") {
    const WorldConfig c{};
    checkAt(formationOffset(Formation::Wedge, 0, c), {0, 0}); // the leader
    checkAt(formationOffset(Formation::Line, 1, c), {5, 0});
    checkAt(formationOffset(Formation::Line, 2, c), {-5, 0});
    checkAt(formationOffset(Formation::Line, 3, c), {10, 0});
    checkAt(formationOffset(Formation::Wedge, 1, c), {5, -5});
    checkAt(formationOffset(Formation::Wedge, 2, c), {-5, -5});
    checkAt(formationOffset(Formation::Wedge, 3, c), {10, -10});
    checkAt(formationOffset(Formation::Column, 1, c), {0, -4});
    checkAt(formationOffset(Formation::Column, 3, c), {0, -12});
    checkAt(formationOffset(Formation::Auto, 3, c), formationOffset(Formation::Wedge, 3, c));
}

TEST_CASE("formation: spawn makes the first member leader, in a wedge facing north") {
    World w({.seed = 1});
    w.submit(spawn(0, {50, 50}, 5));
    w.step();
    const Squad& s = w.squads()[0];
    CHECK(s.leader == s.members[0]);
    CHECK(s.formation == Formation::Wedge);
    checkAt(s.heading, {0, 1});
    // Slot 1 is 5 m right and 5 m back of the leader, give or take the 1 m spawn jitter.
    const Vec2 d = w.soldierPosition(s.members[1]) - w.soldierPosition(s.leader);
    CHECK(d.x == doctest::Approx(5).epsilon(0.5));
    CHECK(d.y == doctest::Approx(-5).epsilon(0.5));
}

TEST_CASE("formation: a wedge ends behind the destination, facing the way it marched") {
    const World w = marchEast(Formation::Auto); // Auto is a wedge for now
    const Squad& s = w.squads()[0];
    CHECK(s.formation == Formation::Wedge);
    checkAt(s.heading, {1, 0}, Scalar(0.01)); // spawn jitter tilts the march a hair
    // Heading east, "right" is -y.
    checkAt(w.soldierPosition(s.members[0]), {100, 0}, kHalted);
    checkAt(w.soldierPosition(s.members[1]), {95, -5}, kHalted);
    checkAt(w.soldierPosition(s.members[2]), {95, 5}, kHalted);
    // 10 m out to the right: the 0.01 heading tilt allowed above moves the slot up to 0.1 m.
    checkAt(w.soldierPosition(s.members[3]), {90, -10}, kHalted + Scalar(0.1));
}

TEST_CASE("formation: line and column arrive in their own shapes") {
    const World line = marchEast(Formation::Line);
    checkAt(line.soldierPosition(1), {100, -5}, kHalted);
    checkAt(line.soldierPosition(2), {100, 5}, kHalted);
    checkAt(line.soldierPosition(3), {100, -10}, kHalted);

    const World column = marchEast(Formation::Column);
    checkAt(column.soldierPosition(1), {96, 0}, kHalted);
    checkAt(column.soldierPosition(2), {92, 0}, kHalted);
    checkAt(column.soldierPosition(3), {88, 0}, kHalted);
}

TEST_CASE("formation: a column on the march strings out behind the leader") {
    World w({.seed = 3});
    w.submit(spawn(0, {0, 0}, 4));
    w.submit(move(1, 0, {400, 0}, Formation::Column));
    w.stepN(1200); // 60 s: well under way, far from the end
    REQUIRE(w.squads()[0].moving);
    const Vec2 lead = w.soldierPosition(0);
    for (std::uint32_t k = 1; k < 4; ++k) {
        const Vec2 p = w.soldierPosition(k);
        CHECK(p.x < lead.x);         // behind the leader
        CHECK(std::abs(p.y) < 1.0f); // on the leader's track, within 1 m
    }
}

TEST_CASE("formation: soldierGoal shows each member's slot (#111)") {
    const WorldConfig cfg{};
    World w({.seed = 3});
    w.submit(spawn(0, {0, 0}, 4, 0, {1, 0})); // facing the march: slots in member order (#420)
    // Before any move the goal is where the soldier stands.
    w.step();
    for (std::uint32_t i = 0; i < 4; ++i)
        checkAt(w.soldierGoal(i), w.soldierPosition(i));

    w.submit(move(2, 0, {400, 0}, Formation::Wedge));
    w.stepN(600); // 30 s: under way, far from the end
    const Squad& s = w.squads()[0];
    REQUIRE(s.moving);
    // No grid: the leader aims straight at the destination.
    checkAt(w.soldierGoal(s.leader), {400, 0});
    // Followers: slot offsets (x right, y forward) turned onto the squad heading, around one shared point
    // formationLeadSeconds ahead of the leader.
    const Vec2 h = s.heading;
    const auto toWorld = [&](Vec2 local) { return Vec2{h.y, -h.x} * local.x + h * local.y; };
    const Vec2 ahead = w.soldierGoal(1) - toWorld(formationOffset(Formation::Wedge, 1, cfg));
    for (std::uint32_t k = 2; k < 4; ++k)
        checkAt(w.soldierGoal(k) - toWorld(formationOffset(Formation::Wedge, k, cfg)), ahead);
    // The point was taken before this tick's step, so allow the leader one step of travel.
    const Vec2 gap = ahead - w.soldierPosition(s.leader);
    const Scalar lead = gap.x * h.x + gap.y * h.y; // along the heading
    CHECK(lead == doctest::Approx(cfg.soldierSpeed * cfg.formationLeadSeconds).epsilon(0.05));

    // Arrived: the goals are the halt slots (spawn jitter tilts the heading a hair).
    const World done = marchEast(Formation::Wedge);
    checkAt(done.soldierGoal(0), {100, 0}, kHalted);
    checkAt(done.soldierGoal(1), {95, -5}, kHalted);
    checkAt(done.soldierGoal(2), {95, 5}, kHalted);
    checkAt(done.soldierGoal(3), {90, -10}, kHalted);
}

TEST_CASE("formation: followers behind their slot catch up, the leader keeps the base speed") {
    const WorldConfig cfg{};
    World w({.seed = 3});
    w.submit(spawn(0, {0, 0}, 4));
    // March north in column (followers 4, 8 and 12 m back), then shake out into line on the move: the
    // followers are now behind their slots abreast of the leader and must run to catch up.
    w.submit(move(1, 0, {0, 1000}, Formation::Column));
    w.submit(move(600, 0, {0, 1000}, Formation::Line));
    w.stepN(601);
    const Scalar base = cfg.soldierSpeed * kTickSeconds;
    Scalar fastest = 0;
    // Gaining 0.4 m/s while also stepping sideways, the last man needs about 30 s.
    for (int t = 0; t < 1200; ++t) {
        Vec2 before[4];
        for (std::uint32_t i = 0; i < 4; ++i)
            before[i] = w.soldierPosition(i);
        w.step();
        CHECK(length(w.soldierPosition(0) - before[0]) <= base * 1.0001f);
        for (std::uint32_t i = 1; i < 4; ++i) {
            const Scalar d = length(w.soldierPosition(i) - before[i]);
            CHECK(d <= base * cfg.catchUpSpeedFactor * 1.0001f);
            fastest = d > fastest ? d : fastest;
        }
    }
    CHECK(fastest > base * 1.2f); // somebody actually ran to catch up
    // ...and the line has formed: everyone within catchUpDistance of abreast.
    for (std::uint32_t i = 1; i < 4; ++i)
        CHECK(std::abs(w.soldierPosition(i).y - w.soldierPosition(0).y) <= cfg.catchUpDistance + 0.01f);
}

TEST_CASE("formation: when the leader dies, the lowest living member leads and the squad goes on") {
    // An always-hit rifle 30 m in front of a north-facing wedge: the leader at the point is the nearest
    // target, so it dies first.
    DataLoadResult r;
    parseWeaponsCsv("id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
                    "sure,Sure Rifle,small_arms,400,60,1.0,1.0,1,0,0,1\n",
                    "w", r);
    parseUnitsCsv("id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                  "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class\n"
                  "sure1,a,Sure,infantry,rifle,1,1,6,5,0,0,0,0,sure,1,x\n"
                  "four,a,Four,infantry,rifle,4,1,6,5,0,0,0,0,,1,x\n",
                  "u", r);
    REQUIRE(r.ok());
    World w({.seed = 5, .data = &r.tables});
    Command squad = spawn(0, {0, 0}, 0);
    squad.unitType = 1;
    Command rifle = spawn(1, {0, 30}, 0);
    rifle.unitType = 0;
    w.submit(squad);
    w.submit(rifle);
    w.submit(move(1, 0, {300, 0}));
    w.step();
    for (int t = 0; t < 30 && w.soldierAlive(0); ++t)
        w.step();
    REQUIRE_FALSE(w.soldierAlive(0));
    w.step();
    const Squad& s = w.squads()[0];
    std::uint32_t lowest = kNoSoldier;
    for (auto m : s.members)
        if (w.soldierAlive(m)) {
            lowest = m;
            break;
        }
    REQUIRE(lowest != kNoSoldier);
    CHECK(s.leader == lowest);
    CHECK(s.moving);
}

TEST_CASE("formation: the formation is part of the state hash") {
    World a({.seed = 3}), b({.seed = 3});
    for (World* w : {&a, &b})
        w->submit(spawn(0, {0, 0}, 4));
    a.submit(move(1, 0, {100, 0}, Formation::Line));
    b.submit(move(1, 0, {100, 0}, Formation::Column));
    a.stepN(2);
    b.stepN(2);
    CHECK(a.stateHash() != b.stateHash());
}

// --- #420: on a move that turns the formation, followers take the nearest slots --------------------------

namespace {

// A 3-man wedge facing north with the leader exactly at (100, 100) and the men at exact points (spawn
// jitter removed), ready for an order on tick 1.
World wedgeAt(Vec2 man1, Vec2 man2) {
    World w({.seed = 7});
    w.submit(spawn(0, {100, 100}, 3));
    w.step();
    WorldTestAccess::place(w, 0, {100, 100});
    WorldTestAccess::place(w, 1, man1);
    WorldTestAccess::place(w, 2, man2);
    return w;
}

} // namespace

TEST_CASE("formation: an about-turn gives each follower the nearest slot, and nobody crosses over (#420)") {
    // Man 1 stands at slot 1 of the north wedge (5 m right = east), man 2 at slot 2 (west). Facing south,
    // slot 1 is the west one: by index man 1 would cross behind the leader to the west; nearest, he stays.
    World w = wedgeAt({105, 95}, {95, 95});
    w.submit(move(1, 0, {100, -200}));
    w.step();
    const Squad& s = w.squads()[0];
    REQUIRE(s.slotOrder.size() == 3);
    CHECK(s.slotOrder[0] == 2);      // slot 1 (west, facing south)
    CHECK(s.slotOrder[1] == 1);      // slot 2 (east)
    CHECK(s.slotOrder[2] == 0);      // the leader, skipped
    CHECK(s.heading == Vec2{0, -1}); // and it faces the new way at once (no capped sweep)
    for (int t = 0; t < 600 && w.squads()[0].moving; ++t) {
        w.step();
        CHECK(w.soldierPosition(1).x > w.soldierPosition(0).x); // man 1 stays east of the leader
        CHECK(w.soldierPosition(2).x < w.soldierPosition(0).x);
    }
}

TEST_CASE("formation: a small turn keeps the slot order; the order holds until the next big turn (#420)") {
    World w = wedgeAt({105, 95}, {95, 95});
    w.submit(move(1, 0, {120, 300})); // ~6 degrees off north
    w.step();
    CHECK(w.squads()[0].slotOrder.empty());

    // The threshold is 60 degrees (formationReslotCos 0.5): 50 degrees keeps the order and turns at the
    // capped rate; 70 degrees re-slots and faces the new way at once.
    const auto turnBy = [](double degrees) {
        World t = wedgeAt({105, 95}, {95, 95});
        const double r = degrees * 3.14159265358979 / 180.0;
        t.submit(move(1, 0, {Scalar(100 + 200 * std::sin(r)), Scalar(100 + 200 * std::cos(r))}));
        t.step();
        return t;
    };
    const World fifty = turnBy(50);
    CHECK(fifty.squads()[0].slotOrder.empty());
    CHECK(fifty.squads()[0].heading.y > Scalar(0.99)); // one tick of a 90 deg/s turn
    const World seventy = turnBy(70);
    CHECK_FALSE(seventy.squads()[0].slotOrder.empty());
    CHECK(seventy.squads()[0].heading.y ==
          doctest::Approx(std::cos(70 * 3.14159265358979 / 180.0)).epsilon(1e-4));

    World v = wedgeAt({105, 95}, {95, 95});
    v.submit(move(1, 0, {100, -200})); // about-turn: re-slots
    v.step();
    const std::vector<std::uint32_t> turned = v.squads()[0].slotOrder;
    REQUIRE_FALSE(turned.empty());
    v.stepN(40); // marching south
    REQUIRE(v.squads()[0].heading.y < Scalar(-0.99));
    const Vec2 lead = v.soldierPosition(0);
    v.submit(move(v.tick(), 0, {lead.x + 20, lead.y - 300})); // small turn from south: the order holds
    v.step();
    CHECK(v.squads()[0].slotOrder == turned);
}

TEST_CASE("formation: re-slotting ties go to the lower member index, whatever the previous order (#420)") {
    // Both men exactly on the leader's line, so every assignment costs the same (exact on every platform:
    // whole metres, unit directions). The lower index takes the lower slot.
    const auto tieOrder = [](World& w) {
        WorldTestAccess::place(w, 0, {100, 100});
        WorldTestAccess::place(w, 1, {90, 100});
        WorldTestAccess::place(w, 2, {90, 100});
        w.submit(move(w.tick(), 0, {300, 100})); // due east: a big turn from north
        w.step();
        return w.squads()[0].slotOrder;
    };
    World fresh = wedgeAt({105, 95}, {95, 95});
    const std::vector<std::uint32_t> a = tieOrder(fresh);
    CHECK(a == std::vector<std::uint32_t>{1, 2, 0});

    // Facing east the two slots are (95, 95) and (95, 105), and swapping two men changes the total by
    // 2 (m1 - m2) . (0, 10): any two men level with each other tie exactly, whichever slot each is nearer.
    for (const Vec2 m1 : {Vec2{90, 103}, Vec2{80, 97}, Vec2{96, 110}, Vec2{120, 90}}) {
        for (const Scalar dx : {Scalar(-7), Scalar(4)}) {
            CAPTURE(m1.x);
            CAPTURE(m1.y);
            CAPTURE(dx);
            World w = wedgeAt({105, 95}, {95, 95});
            WorldTestAccess::place(w, 1, m1);
            WorldTestAccess::place(w, 2, {m1.x + dx, m1.y});
            w.submit(move(1, 0, {300, 100}));
            w.step();
            CHECK(w.squads()[0].slotOrder == std::vector<std::uint32_t>{1, 2, 0});
        }
    }

    // Same placement, but the squad already holds the reversed order from an about-turn a tick earlier.
    World turned = wedgeAt({105, 95}, {95, 95});
    turned.submit(move(1, 0, {100, -200}));
    turned.step();
    REQUIRE(turned.squads()[0].slotOrder == std::vector<std::uint32_t>{2, 1, 0});
    CHECK(tieOrder(turned) == a);
}

TEST_CASE("formation: the slot order is in the state hash (#420)") {
    World a = wedgeAt({105, 95}, {95, 95});
    World b = wedgeAt({105, 95}, {95, 95});
    a.submit(move(1, 0, {100, -200}));
    b.submit(move(1, 0, {100, -200}));
    a.step();
    b.step();
    REQUIRE(a.stateHash() == b.stateHash());
    REQUIRE(a.squads()[0].slotOrder == std::vector<std::uint32_t>{2, 1, 0});
    WorldTestAccess::setSlotOrder(b, 0, {1, 2, 0});
    CHECK(a.stateHash() != b.stateHash());
}
