// Squad formations (#9): leader + slots, line / wedge / column, catch-up speeds, leader succession.

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <functional>
#include <string>
#include <string_view>
#include <utility>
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
    World w({.seed = 3, .formations = &testFormations()});
    w.submit(spawn(0, {0, 0}, 4, 0, {1, 0}));
    w.submit(move(1, 0, {100, 0}, f));
    w.stepN(3000);
    REQUIRE_FALSE(w.squads()[0].moving);
    return w;
}

} // namespace

TEST_CASE("formation: slot offsets for each shape (x = right, y = forward)") {
    const FormationTable& t = testFormations();
    const auto c = [&](Formation f) -> const FormationRow& { return t.row(f); };
    checkAt(formationOffset(Formation::Wedge, 0, c(Formation::Wedge)), {0, 0}); // the leader
    checkAt(formationOffset(Formation::Line, 1, c(Formation::Line)), {5, 0});
    checkAt(formationOffset(Formation::Line, 2, c(Formation::Line)), {-5, 0});
    checkAt(formationOffset(Formation::Line, 3, c(Formation::Line)), {10, 0});
    checkAt(formationOffset(Formation::Wedge, 1, c(Formation::Wedge)), {5, -5});
    checkAt(formationOffset(Formation::Wedge, 2, c(Formation::Wedge)), {-5, -5});
    checkAt(formationOffset(Formation::Wedge, 3, c(Formation::Wedge)), {10, -10});
    checkAt(formationOffset(Formation::Column, 1, c(Formation::Column)), {0, -4});
    checkAt(formationOffset(Formation::Column, 3, c(Formation::Column)), {0, -12});
    checkAt(formationOffset(Formation::Auto, 3, c(Formation::Auto)),
            formationOffset(Formation::Wedge, 3, c(Formation::Wedge)));
}

TEST_CASE("formation: spawn makes the first member leader, in a wedge facing north") {
    World w({.seed = 1, .formations = &testFormations()});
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
    World w({.seed = 3, .formations = &testFormations()});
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
    const FormationRow& wedge = testFormations().row(Formation::Wedge);
    World w({.seed = 3, .formations = &testFormations()});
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
    // the row's lead_s ahead of the leader.
    const Vec2 h = s.heading;
    const auto toWorld = [&](Vec2 local) { return Vec2{h.y, -h.x} * local.x + h * local.y; };
    const Vec2 ahead = w.soldierGoal(1) - toWorld(formationOffset(Formation::Wedge, 1, wedge));
    for (std::uint32_t k = 2; k < 4; ++k)
        checkAt(w.soldierGoal(k) - toWorld(formationOffset(Formation::Wedge, k, wedge)), ahead);
    // The point was taken before this tick's step, so allow the leader one step of travel.
    const Vec2 gap = ahead - w.soldierPosition(s.leader);
    const Scalar lead = gap.x * h.x + gap.y * h.y; // along the heading
    CHECK(lead == doctest::Approx(WorldConfig{}.soldierSpeed * wedge.leadS).epsilon(0.05));

    // Arrived: the goals are the halt slots (spawn jitter tilts the heading a hair).
    const World done = marchEast(Formation::Wedge);
    checkAt(done.soldierGoal(0), {100, 0}, kHalted);
    checkAt(done.soldierGoal(1), {95, -5}, kHalted);
    checkAt(done.soldierGoal(2), {95, 5}, kHalted);
    checkAt(done.soldierGoal(3), {90, -10}, kHalted);
}

TEST_CASE("formation: followers behind their slot catch up, the leader keeps the base speed") {
    const FormationRow& row = testFormations().row(Formation::Line);
    World w({.seed = 3, .formations = &testFormations()});
    w.submit(spawn(0, {0, 0}, 4));
    // March north in column (followers 4, 8 and 12 m back), then shake out into line on the move: the
    // followers are now behind their slots abreast of the leader and must run to catch up.
    w.submit(move(1, 0, {0, 1000}, Formation::Column));
    w.submit(move(600, 0, {0, 1000}, Formation::Line));
    w.stepN(601);
    const Scalar base = WorldConfig{}.soldierSpeed * kTickSeconds;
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
            CHECK(d <= base * row.hurryFactor * 1.0001f);
            fastest = d > fastest ? d : fastest;
        }
    }
    CHECK(fastest > base * 1.2f); // somebody actually ran to catch up
    // ...and the line has formed: everyone within pace_band_m of abreast.
    for (std::uint32_t i = 1; i < 4; ++i)
        CHECK(std::abs(w.soldierPosition(i).y - w.soldierPosition(0).y) <= row.paceBandM + 0.01f);
}

TEST_CASE("formation: the pace factor is continuous: hurry a band behind, 1 at the slot, ease a band ahead "
          "(#105)") {
    FormationRow row;
    row.paceBandM = 2;
    row.hurryFactor = 1.25f;
    row.easeFactor = 0.75f;
    CHECK(formationPaceFactor(row, 4.0f) == 1.25f);
    CHECK(formationPaceFactor(row, 2.0f) == 1.25f);
    CHECK(formationPaceFactor(row, 1.0f) == 1.125f);
    CHECK(formationPaceFactor(row, 0.0f) == 1.0f);
    CHECK(formationPaceFactor(row, -0.5f) == 0.9375f);
    CHECK(formationPaceFactor(row, -2.0f) == 0.75f);
    CHECK(formationPaceFactor(row, -5.0f) == 0.75f);
    row.paceBandM = 0; // not loadable, but the function must not divide by it
    CHECK(formationPaceFactor(row, 3.0f) == 1.0f);
}

TEST_CASE(
    "formation: a straggler closes the last metres to its slot instead of stopping at the band edge (#105)") {
    // A wedge follower sits 5 m behind the leader; a line order puts its slot abreast of him, so he starts
    // about 5 m behind the slot and the squad marches straight north.
    World w({.seed = 3, .formations = &testFormations()});
    w.submit(spawn(0, {0, 0}, 2));
    w.submit(move(1, 0, {0, 1000}, Formation::Line));
    Scalar lowest = 100; // the smallest `behind` seen: a follower that overshot would go well below 0
    for (std::uint64_t t = 0; t < std::uint64_t(20 / kTickSeconds); ++t) {
        w.step();
        lowest = std::min(lowest, w.soldierPosition(0).y - w.soldierPosition(1).y);
    }
    const Scalar behind = w.soldierPosition(0).y - w.soldierPosition(1).y;
    CHECK(std::abs(behind) < 0.25f);
    CHECK(lowest > -0.25f);
}

TEST_CASE("formation: when the leader dies, the lowest living member leads and the squad goes on") {
    // An always-hit rifle 30 m in front of a north-facing wedge: the leader at the point is the nearest
    // target, so it dies first.
    DataLoadResult r;
    parseTestFormations(r);
    parseWeaponsCsv("id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
                    "sure,Sure Rifle,small_arms,400,60,1.0,1.0,1,0,0,1\n",
                    "w", r);
    parseUnitsCsv("id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                  "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
                  "sure1,a,Sure,infantry,rifle,1,1,6,5,0,0,0,0,sure,1,x,foot\n"
                  "four,a,Four,infantry,rifle,4,1,6,5,0,0,0,0,,1,x,foot\n",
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
    World a({.seed = 3, .formations = &testFormations()}), b({.seed = 3, .formations = &testFormations()});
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
    World w({.seed = 7, .formations = &testFormations()});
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

    // The threshold is 60 degrees (reslot_deg 60): 50 degrees keeps the order and turns at the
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

// ---- formations.csv (#104, formations.md 2-5) -----------------------------------------------------------

namespace {

const char* kFormationHeader = "id,side_spacing_m,back_spacing_m,lead_s,pace_band_m,hurry_factor,ease_factor,"
                               "turn_rate_deg_s,reslot_deg,wide_ranks,jitter_m\n";
const char* kLine = "line,3,0,2,2,1.25,0.75,90,60,0,0.75\n";
const char* kWedge = "wedge,3,2.5,2,2,1.25,0.75,90,60,2,0.75\n";
const char* kColumn = "column,0,3,2,2,1.25,0.75,90,60,0,0.75\n";

DataLoadResult loadFormations(const std::string& text) {
    DataLoadResult r;
    parseFormationsCsv(text, "formations.csv", r);
    return r;
}

bool hasError(const DataLoadResult& r, std::string_view needle) {
    for (const auto& e : r.errors)
        if (e.find(needle) != std::string::npos) return true;
    return false;
}

// Tables with nothing but a formations table: the shipped rows with `edit` applied.
DataTables formationData(const std::function<void(FormationTable&)>& edit = {}) {
    DataLoadResult r = loadFormations(std::string(kFormationHeader) + kLine + kWedge + kColumn);
    REQUIRE(r.ok());
    REQUIRE(r.tables.formations);
    if (edit) edit(*r.tables.formations);
    return r.tables;
}

// The largest turn of squad 0's heading in one tick, radians, over a move 50 degrees off its heading (the
// squad spawns facing north); `snapped` is whether the order turned the heading at once (a re-slot, #420).
struct Turn {
    Scalar maxStep = 0;
    bool snapped = false;
};
Turn turnFifty(const WorldConfig& cfg) {
    World w(cfg);
    w.submit(spawn(0, {100, 100}, 4));
    w.step();
    const Vec2 lead = w.soldierPosition(0);
    const Vec2 dir{Scalar(0.76604444), Scalar(0.64278761)}; // 50 degrees east of north
    w.submit(move(w.tick(), 0, lead + dir * Scalar(200)));
    Turn out;
    Vec2 was = w.squads()[0].heading;
    for (int k = 0; k < 60; ++k) {
        w.step();
        const Vec2 now = w.squads()[0].heading;
        const Scalar step = std::acos(std::min(Scalar(1), was.x * now.x + was.y * now.y));
        if (k == 0 && step > Scalar(0.6)) out.snapped = true;
        out.maxStep = std::max(out.maxStep, step);
        was = now;
    }
    return out;
}

} // namespace

TEST_CASE("formations.csv: the repository's rows load with the values #77 built in") {
    const DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    for (const auto& e : r.errors)
        MESSAGE(e);
    REQUIRE(r.ok());
    REQUIRE(r.tables.formations);
    const FormationTable& t = *r.tables.formations;
    // formations.md 13.2 (#821): the tight shapes.
    CHECK(t.row(Formation::Line).sideSpacingM == Scalar(3));
    CHECK(t.row(Formation::Line).backSpacingM == Scalar(0));
    CHECK(t.row(Formation::Wedge).sideSpacingM == Scalar(3));
    CHECK(t.row(Formation::Wedge).backSpacingM == Scalar(2.5));
    CHECK(t.row(Formation::Column).sideSpacingM == Scalar(0));
    CHECK(t.row(Formation::Column).backSpacingM == Scalar(3));
    CHECK(t.row(Formation::Line).wideRanks == 0);
    CHECK(t.row(Formation::Wedge).wideRanks == 2);
    CHECK(t.row(Formation::Column).wideRanks == 0);
    CHECK(&t.row(Formation::Auto) == &t.row(Formation::Wedge));
    for (const Formation f : {Formation::Line, Formation::Wedge, Formation::Column}) {
        CAPTURE(int(f));
        const FormationRow& row = t.row(f);
        CHECK(row.leadS == Scalar(2));
        CHECK(row.paceBandM == Scalar(2));
        CHECK(row.hurryFactor == Scalar(1.25));
        CHECK(row.easeFactor == Scalar(0.75));
        CHECK(row.turnRateDegS == Scalar(90));
        CHECK(row.reslotDeg == Scalar(60));
        CHECK(row.jitterM == Scalar(0.75));
    }
}

TEST_CASE("formations.csv: the shared test table matches the shipped data (#469)") {
    // testFormations() (test_helpers.h) stands in for the file in every data-less World of these tests. Its
    // pacing and turning are the file's, field by field. Its shape is deliberately the pre-#821 ruled one
    // (5 m ranks, wide_ranks 8, no jitter), so the tests that pin exact positions keep their numbers; the
    // shipped shape is pinned in "the repository's rows load" above and in T-FORM-1..3.
    const DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    REQUIRE(r.tables.formations);
    for (const Formation f : {Formation::Auto, Formation::Line, Formation::Wedge, Formation::Column}) {
        CAPTURE(int(f));
        const FormationRow& a = r.tables.formations->row(f);
        const FormationRow& b = testFormations().row(f);
        CHECK(b.jitterM == Scalar(0));
        CHECK(b.wideRanks == 8);
        CHECK(a.leadS == b.leadS);
        CHECK(a.paceBandM == b.paceBandM);
        CHECK(a.hurryFactor == b.hurryFactor);
        CHECK(a.easeFactor == b.easeFactor);
        CHECK(a.turnRateDegS == b.turnRateDegS);
        CHECK(a.reslotDeg == b.reslotDeg);
    }
}

TEST_CASE("formations.csv: load errors") {
    const std::string h = kFormationHeader;
    CHECK(loadFormations(h + kLine + kWedge + kColumn).ok());
    CHECK(loadFormations(h + kColumn + kLine + kWedge).ok()); // any row order

    const auto bad = [&](const std::string& text, std::string_view error) {
        const DataLoadResult r = loadFormations(text);
        CAPTURE(text);
        CHECK(hasError(r, error));
        CHECK_FALSE(r.tables.formations); // nothing is set on error
    };
    bad(h + kLine + kWedge, "formations.csv: no row for id 'column'");
    bad(h + "line,5,2,2,2,1.25,0.75,90,60,0,0.75\n" + kWedge + kColumn,
        "formations.csv:2: line needs back_spacing_m 0");
    bad(h + kLine + "wedge,5,5,2,2,0.9,0.75,90,60,2,0.75\n" + kColumn,
        "formations.csv:3: hurry_factor must be between 1 and 2");
    bad(h + kLine + kWedge + kWedge + kColumn, "formations.csv:4: duplicate id 'wedge'");
    bad("id,side_spacing_m,back_spacing_m,lead_s,pace_band_m,hurry_factor,ease_factor,turn_rate_deg_s,"
        "reslot_deg,colour\nline,5,0,2,2,1.25,0.75,90,60,red\n",
        "colour");
    bad("id,side_spacing_m,back_spacing_m,lead_s,pace_band_m,hurry_factor,ease_factor,turn_rate_deg_s\n"
        "line,5,0,2,2,1.25,0.75,90\n",
        "reslot_deg");
    bad(h + kLine + kWedge + kColumn + "auto,5,5,2,2,1.25,0.75,90,60,2,0.75\n",
        "formations.csv:5:"); // Auto has no row
    bad(h + "line,-5,0,2,2,1.25,0.75,90,60,0,0.75\n" + kWedge + kColumn,
        "side_spacing_m must be between 0 and 20");
    bad(h + "line,0,0,2,2,1.25,0.75,90,60,0,0.75\n" + kWedge + kColumn, "line needs side_spacing_m above 0");
    bad(h + kLine + kWedge + "column,1,4,2,2,1.25,0.75,90,60,0,0.75\n", "column needs side_spacing_m 0");
    bad(h + kLine + kWedge + "column,0,0,2,2,1.25,0.75,90,60,0,0.75\n",
        "column needs back_spacing_m above 0");
    bad(h + kLine + "wedge,0,5,2,2,1.25,0.75,90,60,2,0.75\n" + kColumn, "wedge needs side_spacing_m above 0");
    bad(h + kLine + "wedge,5,0,2,2,1.25,0.75,90,60,2,0.75\n" + kColumn, "wedge needs back_spacing_m above 0");
    bad(h + kLine + "wedge,5,5,-1,2,1.25,0.75,90,60,2,0.75\n" + kColumn, "lead_s must be between 0 and 5");
    bad(h + kLine + "wedge,5,5,2,0,1.25,0.75,90,60,2,0.75\n" + kColumn,
        "pace_band_m must be above 0 and at most 10");
    bad(h + kLine + "wedge,5,5,2,2,1.25,0,90,60,2,0.75\n" + kColumn,
        "ease_factor must be above 0 and at most 1");
    bad(h + kLine + "wedge,5,5,2,2,1.25,1.1,90,60,2,0.75\n" + kColumn,
        "ease_factor must be above 0 and at most 1");
    bad(h + kLine + "wedge,5,5,2,2,1.25,0.75,0,60,2,0.75\n" + kColumn,
        "turn_rate_deg_s must be above 0 and at most 572");
    bad(h + kLine + "wedge,5,5,2,2,1.25,0.75,573,60,2,0.75\n" + kColumn,
        "turn_rate_deg_s must be above 0 and at most 572");
    bad(h + kLine + "wedge,5,5,2,2,1.25,0.75,90,91,2,0.75\n" + kColumn,
        "reslot_deg must be between 0 and 90");
    bad(h + kLine + "wedge,5,5,2,2,1.25,0.75,90,-1,2,0.75\n" + kColumn,
        "reslot_deg must be between 0 and 90");
    bad(h + kLine + "wedge,5,5,2,2,fast,0.75,90,60,2,0.75\n" + kColumn, "formations.csv:3:");
    // #821: wide_ranks is a whole number 0-8, at least 1 in the wedge and 0 in line and column.
    bad(h + kLine + "wedge,3,2.5,2,2,1.25,0.75,90,60,0,0.75\n" + kColumn,
        "wedge needs wide_ranks of at least 1");
    bad(h + kLine + "wedge,3,2.5,2,2,1.25,0.75,90,60,9,0.75\n" + kColumn,
        "wide_ranks must be a whole number between 0 and 8");
    bad(h + kLine + "wedge,3,2.5,2,2,1.25,0.75,90,60,1.5,0.75\n" + kColumn,
        "wide_ranks must be a whole number between 0 and 8");
    bad(h + "line,3,0,2,2,1.25,0.75,90,60,1,0.75\n" + kWedge + kColumn, "line and column need wide_ranks 0");
    bad(h + kLine + kWedge + "column,0,3,2,2,1.25,0.75,90,60,2,0.75\n", "line and column need wide_ranks 0");
    bad(h + kLine + "wedge,3,2.5,2,2,1.25,0.75,90,60,2,1.6\n" + kColumn,
        "jitter_m must be between 0 and 1.5");
    bad(h + kLine + "wedge,3,2.5,2,2,1.25,0.75,90,60,2,-0.1\n" + kColumn,
        "jitter_m must be between 0 and 1.5");
    bad("id,side_spacing_m,back_spacing_m,lead_s,pace_band_m,hurry_factor,ease_factor,turn_rate_deg_s,reslot_"
        "deg\n"
        "line,3,0,2,2,1.25,0.75,90,60\n",
        "wide_ranks");
    // The bounds themselves load.
    CHECK(loadFormations(h + kLine + "wedge,3,2.5,2,2,1.25,0.75,90,60,8,1.5\n" + kColumn).ok());
    CHECK(loadFormations(h + kLine + "wedge,3,2.5,2,2,1.25,0.75,90,60,1,0\n" + kColumn).ok());
    CHECK(loadFormations(h + "line,20,0,0,10,2,1,572,90,0,0.75\n" + "wedge,20,20,5,10,1,1,572,0,2,0.75\n" +
                         kColumn)
              .ok());
}

TEST_CASE("formations.csv: the table is in the content hash, value by value") {
    const std::uint64_t base = formationData().contentHash();
    CHECK(base != DataTables{}.contentHash());
    const auto edits = std::vector<std::function<void(FormationRow&)>>{
        [](FormationRow& r) { r.sideSpacingM = 6; },   [](FormationRow& r) { r.backSpacingM = 6; },
        [](FormationRow& r) { r.leadS = 1; },          [](FormationRow& r) { r.paceBandM = 3; },
        [](FormationRow& r) { r.hurryFactor = 1.5f; }, [](FormationRow& r) { r.easeFactor = 0.5f; },
        [](FormationRow& r) { r.turnRateDegS = 45; },  [](FormationRow& r) { r.reslotDeg = 45; },
        [](FormationRow& r) { r.wideRanks = 3; },      [](FormationRow& r) { r.jitterM = Scalar(0.5); }};
    for (const Formation f : {Formation::Line, Formation::Wedge, Formation::Column})
        for (std::size_t k = 0; k < edits.size(); ++k) {
            CAPTURE(int(f));
            CAPTURE(k);
            CHECK(formationData([&](FormationTable& t) { edits[k](t.row(f)); }).contentHash() != base);
        }
}

TEST_CASE("formations.csv: a wedge side of 7 moves slot 3 to {14, -10}, and the World spawns by it") {
    // Shipped back spacing 2.5 puts rank 2 at -5: widen both to the old 5 m ranks and unlimited arms.
    const DataTables wide = formationData([](FormationTable& t) {
        t.row(Formation::Wedge).sideSpacingM = 7;
        t.row(Formation::Wedge).backSpacingM = 5;
        t.row(Formation::Wedge).wideRanks = 8;
        t.row(Formation::Wedge).jitterM = 0;
    });
    checkAt(formationOffset(Formation::Wedge, 3, wide.formations->row(Formation::Wedge)), {14, -10});
    checkAt(formationOffset(Formation::Auto, 3, wide.formations->row(Formation::Auto)), {14, -10});
    // A formation byte outside the enum has always been laid out as a wedge; it reads the wedge row.
    CHECK(formationIndex(static_cast<Formation>(9)) == formationIndex(Formation::Wedge));
    CHECK(formationIndex(Formation::Auto) == formationIndex(Formation::Wedge));
    CHECK(formationIndex(Formation::Column) == 3);

    // The World reads the data's table: slot 3 spawns 14 m right, 10 m back (spawn jitter is under 1 m).
    World w({.seed = 1, .data = &wide});
    w.submit(spawn(0, {50, 50}, 4));
    w.step();
    checkAt(w.soldierPosition(3), {64, 40}, Scalar(1.01));
    // WorldConfig::formations replaces the data's table (#469): the same data with the test table is 10 m.
    World v({.seed = 1, .data = &wide, .formations = &testFormations()});
    v.submit(spawn(0, {50, 50}, 4));
    v.step();
    checkAt(v.soldierPosition(3), {60, 40}, Scalar(1.01));
}

TEST_CASE("formations.csv: each squad marches by its own formation's row") {
    // Column files 8 m apart; the wedge row is untouched.
    const DataTables d = formationData([](FormationTable& t) {
        t.row(Formation::Column).backSpacingM = 8;
        t.row(Formation::Column).jitterM = 0; // exact files
    });
    World w({.seed = 3, .data = &d});
    w.submit(spawn(0, {0, 0}, 4, 0, {1, 0}));
    w.submit(move(1, 0, {100, 0}, Formation::Column));
    w.stepN(3000);
    REQUIRE_FALSE(w.squads()[0].moving);
    for (std::uint32_t i = 1; i < 4; ++i)
        checkAt(w.soldierPosition(i), {Scalar(100) - Scalar(8) * Scalar(i), 0}, Scalar(0.6));
}

TEST_CASE("formations.csv: turn_rate_deg_s and reslot_deg drive the capped turn and the re-slot") {
    constexpr Scalar kDeg = Scalar(3.14159265358979) / Scalar(180);
    // Shipped rows: 50 degrees is under reslot_deg 60, so the heading turns at 90 deg/s = 4.5 degrees a tick.
    const DataTables shipped = formationData();
    Turn t = turnFifty({.seed = 5, .data = &shipped});
    CHECK_FALSE(t.snapped);
    CHECK(double(t.maxStep) == doctest::Approx(double(Scalar(4.5) * kDeg)).epsilon(0.01));
    // 45 deg/s: 2.25 degrees a tick.
    const DataTables slow =
        formationData([](FormationTable& f) { f.row(Formation::Wedge).turnRateDegS = 45; });
    t = turnFifty({.seed = 5, .data = &slow});
    CHECK_FALSE(t.snapped);
    CHECK(double(t.maxStep) == doctest::Approx(double(Scalar(2.25) * kDeg)).epsilon(0.01));
    // The per-tick cap of 0.5 rad still holds. The loader refuses more than 572 deg/s (just under the cap),
    // so the table is edited by hand: 2,000 deg/s would be 1.75 rad a tick, the whole 50 degrees (0.87 rad)
    // in one step.
    const DataTables fast =
        formationData([](FormationTable& f) { f.row(Formation::Wedge).turnRateDegS = 2000; });
    t = turnFifty({.seed = 5, .data = &fast});
    CHECK(double(t.maxStep) == doctest::Approx(0.5).epsilon(0.001));
    // reslot_deg 40: the same 50 degree order now re-slots and snaps the heading at once.
    const DataTables eager = formationData([](FormationTable& f) { f.row(Formation::Wedge).reslotDeg = 40; });
    t = turnFifty({.seed = 5, .data = &eager});
    CHECK(t.snapped);
    // Only the wedge row counts for a wedge: the same edits on the line row change nothing.
    const DataTables other = formationData([](FormationTable& f) {
        f.row(Formation::Line).reslotDeg = 40;
        f.row(Formation::Line).turnRateDegS = 45;
    });
    t = turnFifty({.seed = 5, .data = &other});
    CHECK_FALSE(t.snapped);
    CHECK(double(t.maxStep) == doctest::Approx(double(Scalar(4.5) * kDeg)).epsilon(0.01));

    // WorldConfig::formations replaces the data's table (#469): a 26 degree threshold re-slots a 50 degree
    // turn that the shipped 60 does not.
    FormationTable tight = testFormations();
    for (FormationRow& row : tight.rows)
        row.reslotDeg = 26;
    WorldConfig cfg{.seed = 5, .data = &shipped, .formations = &tight};
    CHECK(turnFifty(cfg).snapped);
    cfg.formations = nullptr;
    CHECK_FALSE(turnFifty(cfg).snapped);
}

// --- #106: followers keep their side when a squad-mate dies (formations.md 3.3) ----------------------------

namespace {

// An n-man wedge facing north, leader at (100, 100), every man on his slot exactly; `dead` is killed.
// Ordered to walk north so the squad is moving and every follower has a slot goal.
World keepSide(std::uint32_t n, std::uint32_t dead = kNoSoldier) {
    World w({.seed = 7, .formations = &testFormations()});
    w.submit(spawn(0, {100, 100}, n));
    w.step();
    const FormationRow& row = testFormations().row(Formation::Wedge);
    for (std::uint32_t i = 0; i < n; ++i)
        WorldTestAccess::place(w, i, Vec2{100, 100} + formationOffset(Formation::Wedge, i, row));
    if (dead != kNoSoldier) WorldTestAccess::kill(w, dead);
    // Straight north from whoever leads: no turn, so the slots are the squad's own offsets.
    const Scalar leaderX = dead == 0 ? 105 : 100;
    w.submit(move(w.tick() + 1, 0, {leaderX, 400}, Formation::Wedge));
    w.stepN(2);
    return w;
}

Vec2 moved(const World& after, const World& before, std::uint32_t m) {
    return after.soldierGoal(m) - before.soldierGoal(m);
}

} // namespace

TEST_CASE("formation: a dead right-front man closes up his own arm only (#106 example 2)") {
    const World before = keepSide(9);
    const World after = keepSide(9, 1);
    // Right arm: m3, m5, m7 each move up the arm by one rank (5 m left, 5 m forward on the ground).
    for (const std::uint32_t m : {3u, 5u, 7u}) {
        checkAt(moved(after, before, m), {-5, 5});
        CHECK(length(moved(after, before, m)) == doctest::Approx(7.07).epsilon(0.01));
    }
    for (const std::uint32_t m : {2u, 4u, 6u, 8u}) // the left arm does not move
        checkAt(moved(after, before, m), {0, 0});
}

TEST_CASE("formation: when the leader dies, the right arm stays and the left shifts (#106 example 3)") {
    const World w = keepSide(9, 0);
    REQUIRE(w.squads()[0].leader == 1);
    // The new leader m1 stands at x = 105 and walks north, so the formation frame keeps x = east. Slots
    // around him: right m3, m5, m7 = 1, 3, 5 (x 110, 115, 120); left m2, m4, m6, m8 = 2, 4, 6, 8
    // (x 100, 95, 90, 85). The right arm stood on exactly those x already (it does not move sideways).
    const std::vector<std::pair<std::uint32_t, Scalar>> expectX{{3, 110}, {5, 115}, {7, 120}, {2, 100},
                                                                {4, 95},  {6, 90},  {8, 85}};
    for (const auto& [m, x] : expectX)
        CHECK(w.soldierGoal(m).x == doctest::Approx(x).epsilon(0.001));
    // Left men were at x 95, 90, 85, 80: each shifts 5 m east and 5 m back (7.07 m), the right arm 0.
    const World before = keepSide(9);
    CHECK(length(moved(w, before, 2) - moved(w, before, 4)) == doctest::Approx(0).epsilon(0.1));
}

TEST_CASE("formation: in a squad of 3 each man keeps his side (#106)") {
    const World before = keepSide(3);
    const World noTwo = keepSide(3, 2);
    checkAt(moved(noTwo, before, 1), {0, 0});
    const World noOne = keepSide(3, 1);
    checkAt(moved(noOne, before, 2), {0, 0}); // m2 stays on the left; it does not take the right slot
}

TEST_CASE("formation: a column closes up in one file (#106)") {
    const auto column = [](std::uint32_t dead) {
        World w({.seed = 7, .formations = &testFormations()});
        w.submit(spawn(0, {100, 100}, 6));
        w.step();
        if (dead != kNoSoldier) WorldTestAccess::kill(w, dead);
        w.submit(move(w.tick() + 1, 0, {100, 400}, Formation::Column));
        w.stepN(2);
        return w;
    };
    const World before = column(kNoSoldier), after = column(3);
    const Scalar back = testFormations().row(Formation::Column).backSpacingM;
    checkAt(moved(after, before, 4), {0, back}, Scalar(0.02)); // m3 gone: m4 takes slot 3, one rank on
    checkAt(moved(after, before, 5), {0, back}, Scalar(0.02));
    checkAt(moved(after, before, 2), {0, 0}, Scalar(0.02));
}

TEST_CASE("formation: the side is spawned by member index and is part of the state hash (#106)") {
    World a({.seed = 3, .formations = &testFormations()}), b({.seed = 3, .formations = &testFormations()});
    for (World* w : {&a, &b}) {
        w->submit(spawn(0, {0, 0}, 4));
        w->step();
    }
    CHECK(a.stateHash() == b.stateHash());
    WorldTestAccess::setSide(b, 2, 0); // m2 spawned on the left
    CHECK(a.stateHash() != b.stateHash());
}

// --- #821: tight squads, an arrowhead wedge, a fixed per-man jitter (formations.md 13.2, T-FORM-1..3) ------

TEST_CASE("T-FORM-1: the arrowhead wedge, slot by slot, from the shipped row") {
    const DataTables d = formationData(); // the shipped rows: side 3, back 2.5, wide_ranks 2
    const FormationRow& row = d.formations->row(Formation::Wedge);
    REQUIRE(row.wideRanks == 2);
    const Vec2 expect[] = {{3, -2.5f}, {-3, -2.5f}, {6, -5},  {-6, -5},
                           {6, -7.5f}, {-6, -7.5f}, {6, -10}, {-6, -10}};
    for (std::uint32_t slot = 1; slot <= 8; ++slot) {
        CAPTURE(slot);
        checkAt(formationOffset(Formation::Wedge, slot, row), expect[slot - 1]);
        checkAt(formationOffset(Formation::Auto, slot, d.formations->row(Formation::Auto)), expect[slot - 1]);
    }
    // 12 m wide, 10 m deep (the 9-man squad of 13.2).
    // wide_ranks 8 is the old unbounded wedge: slot 7 (rank 4) is (12, -10) (3.1).
    FormationRow open = row;
    open.wideRanks = 8;
    checkAt(formationOffset(Formation::Wedge, 7, open), {12, -10});
    // wide_ranks 1: only rank 1 is wide; later ranks stay at its x.
    open.wideRanks = 1;
    checkAt(formationOffset(Formation::Wedge, 5, open), {3, -7.5f});
    checkAt(formationOffset(Formation::Wedge, 6, open), {-3, -7.5f});
    // Line and column ignore wide_ranks (a hand-set value changes nothing).
    for (const Formation f : {Formation::Line, Formation::Column}) {
        FormationRow r = d.formations->row(f);
        const Vec2 before = formationOffset(f, 5, r);
        r.wideRanks = 1;
        checkAt(formationOffset(f, 5, r), before);
    }
    checkAt(formationOffset(Formation::Line, 3, d.formations->row(Formation::Line)), {6, 0});
    checkAt(formationOffset(Formation::Column, 3, d.formations->row(Formation::Column)), {0, -9});
}

TEST_CASE("T-FORM-2: per-man jitter from the World index, followers only") {
    FormationRow row;
    row.jitterM = Scalar(0.75);
    const Vec2 expect[] = {
        {-0.190f, 0.435f}, {0.617f, -0.382f}, {-0.394f, 0.609f}, {-0.402f, -0.021f}, {0.548f, 0.281f}};
    for (std::uint32_t i = 0; i < 5; ++i) {
        CAPTURE(i);
        checkAt(formationJitter(i, row), expect[i], Scalar(1e-3));
    }
    row.jitterM = 0;
    checkAt(formationJitter(0, row), {0, 0});
    // Every man's offset stays inside +/- jitter_m on both axes.
    row.jitterM = Scalar(1.5);
    for (std::uint32_t i = 0; i < 500; ++i) {
        const Vec2 j = formationJitter(i, row);
        CHECK(std::abs(j.x) <= Scalar(1.5));
        CHECK(std::abs(j.y) <= Scalar(1.5));
    }

    // In the World: a follower's goal is the jitter-free goal plus his own jitter (squad heading north, so
    // the formation frame is the world frame); the leader's goal is unchanged.
    const auto goals = [](Scalar jitter) {
        DataTables d = formationData([&](FormationTable& t) {
            for (FormationRow& r : t.rows)
                r.jitterM = jitter;
        });
        World w({.seed = 7, .data = &d});
        w.submit(spawn(0, {100, 100}, 5));
        w.step();
        w.submit(move(w.tick() + 1, 0, {100, 400}, Formation::Wedge));
        w.stepN(2);
        std::vector<Vec2> g;
        for (std::uint32_t m = 0; m < 5; ++m)
            g.push_back(w.soldierGoal(m));
        return g;
    };
    const auto plain = goals(0), jittered = goals(Scalar(0.75));
    checkAt(jittered[0], plain[0]); // the leader walks the path
    for (std::uint32_t m = 1; m < 5; ++m) {
        CAPTURE(m);
        checkAt(jittered[m] - plain[m], expect[m], Scalar(2e-3));
    }
}

TEST_CASE("T-FORM-3: a 9-man wedge on the move stays within 8 m sideways and 12 m behind the leader") {
    const DataTables d = formationData();
    World w({.seed = 11, .data = &d});
    w.submit(spawn(0, {100, 100}, 9));
    w.step();
    const FormationRow& row = d.formations->row(Formation::Wedge);
    for (std::uint32_t i = 0; i < 9; ++i)
        WorldTestAccess::place(w, i, Vec2{100, 100} + formationOffset(Formation::Wedge, i, row));
    w.submit(move(w.tick() + 1, 0, {100, 300}, Formation::Wedge));
    int guard = 0;
    while (++guard < 6000 && (w.tick() < 2 || w.squads()[0].moving)) {
        w.step();
        if (w.tick() < 200) continue;
        const Vec2 lead = w.soldierPosition(w.squads()[0].leader);
        for (std::uint32_t m = 0; m < 9; ++m) {
            CAPTURE(w.tick());
            CAPTURE(m);
            const Vec2 at = w.soldierPosition(m);
            CHECK(std::abs(at.x - lead.x) <= Scalar(8));
            CHECK(lead.y - at.y <= Scalar(12));
        }
    }
    REQUIRE(guard < 6000);
    CHECK_FALSE(w.squads()[0].moving);
}
