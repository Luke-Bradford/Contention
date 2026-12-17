// Firing arcs, crew-weapon half (#929, S-ARC-2; docs/design/arcs.md 5, 6, 8, 9 and 13): T-ARC-5..10 and 13,
// the squad reads, the state hash and the snapshot, and the opponent commander's two rules (arcs.md 8). Real
// data (data/), the real arcs block, real unit rows. The combat tests force "spotted", as arcs.md 13 says;
// the commander tests use the natural spotting. Enemies the combat tests need only as targets are "inert":
// their weapons are taken away and their hp is huge.

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

#include "simcore/building.h"
#include "simcore/commander.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/map.h"
#include "simcore/snapshot.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const DataTables& real() {
    static const DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    return r.tables;
}

std::uint32_t unitOf(const char* id) {
    const auto u = real().unitIndex(id);
    REQUIRE(u);
    return *u;
}

std::uint32_t weaponOf(const char* id) {
    const auto w = real().weaponIndex(id);
    REQUIRE(w);
    return *w;
}

// 512 x 512 cells of 2 m: a 1,024 m open map.
const GameplayGrid& openGrid() {
    static const GameplayGrid g = [] {
        auto grid = GameplayGrid::create(512, 512);
        REQUIRE(grid);
        grid->rebuildCosts(openRules());
        return *grid;
    }();
    return g;
}

Command order(CommandType type, std::uint32_t squad, Tick tick, Vec2 at = {}, PlayerId player = 0) {
    Command c;
    c.tick = tick;
    c.player = player;
    c.type = type;
    c.squad = squad;
    c.target = at;
    return c;
}

Command moveTo(std::uint32_t squad, Tick tick, Vec2 at, PlayerId player = 0) {
    Command c = order(CommandType::Move, squad, tick, at, player);
    c.pace = MovePace::Normal;
    return c;
}

// The unit vector `deg` degrees clockwise of north.
Vec2 bearing(double deg) {
    const double r = deg * 3.14159265358979323846 / 180.0;
    return {Scalar(std::sin(r)), Scalar(std::cos(r))};
}

Vec2 at(Vec2 from, double deg, double metres) {
    return from + bearing(deg) * Scalar(metres);
}

Vec2 unit(Vec2 v) {
    return v * (Scalar(1) / length(v));
}

bool near(Vec2 a, Vec2 b, Scalar tol = Scalar(1e-4)) {
    return length(a - b) <= tol;
}

struct Spec {
    const char* unit;
    PlayerId player;
    Vec2 at;
    int armed = -1; // men who keep their weapon: -1 all, 0 none (an inert target), n the first n
};

// Squads (index = the order given) spawned at tick 0, stepped once, then each man put at his exact spot:
// the first (the leader) at `at`, the others 2 m apart to the east. Every man is made unkillable and loses
// his weapon until go() restores it, so a test sets its state up without a shot. The world is at tick 1.
struct TRig {
    World w;
    std::vector<std::uint32_t> armed; // soldier -> the weapon go() restores (kNoWeapon: none)

    explicit TRig(const std::vector<Spec>& specs, const DataTables& data = real(), std::uint32_t seed = 1)
        : w({.seed = seed, .data = &data, .grid = &openGrid()}) {
        for (const Spec& s : specs) {
            Command c;
            c.player = s.player;
            c.type = CommandType::SpawnSquad;
            c.target = s.at;
            c.unitType = *data.unitIndex(s.unit);
            w.submit(c);
        }
        w.step();
        armed.assign(w.soldierCount(), kNoWeapon);
        for (std::uint32_t si = 0; si < specs.size(); ++si) {
            const auto& members = w.squads()[si].members;
            for (std::uint32_t j = 0; j < members.size(); ++j) {
                const std::uint32_t m = members[j];
                WorldTestAccess::place(w, m, specs[si].at + Vec2{Scalar(2 * j), 0});
                WorldTestAccess::setHp(w, m, Scalar(1e6));
                const bool keep = specs[si].armed < 0 || std::int32_t(j) < specs[si].armed;
                armed[m] = keep ? w.soldierWeapon(m) : kNoWeapon;
                WorldTestAccess::setWeapon(w, m, kNoWeapon);
                WorldTestAccess::setCooldown(w, m, 0);
            }
        }
    }
    void go() {
        for (std::uint32_t i = 0; i < armed.size(); ++i)
            WorldTestAccess::setWeapon(w, i, armed[i]);
    }
    // One step with both sides spotting everything.
    void step() {
        for (PlayerId side : {PlayerId(0), PlayerId(1)})
            for (std::uint32_t i = 0; i < w.soldierCount(); ++i)
                WorldTestAccess::forceSpotted(w, side, i);
        w.step();
    }
    void advance(int n) {
        for (int k = 0; k < n; ++k)
            step();
    }
    // Shots of squad `si` with `weapon` in the last step.
    int shots(std::uint32_t si, std::uint32_t weapon) const {
        int n = 0;
        for (const auto& e : w.events())
            if (e.type == CombatEventType::Shot && e.weapon == weapon && w.soldierSquad(e.shooter) == si) ++n;
        return n;
    }
    int events(CombatEventType type) const {
        int n = 0;
        for (const auto& e : w.events())
            n += e.type == type;
        return n;
    }
    std::vector<Vec2> positions(std::uint32_t si) const {
        std::vector<Vec2> out;
        for (const auto m : w.squads()[si].members)
            out.push_back(w.soldierPosition(m));
        return out;
    }
};

// Runs `limit` steps and returns the tick of the first Shot of squad `si` with `weapon`, or 0.
Tick firstShotTick(TRig& r, std::uint32_t si, std::uint32_t weapon, int limit) {
    for (int n = 0; n < limit; ++n) {
        r.step();
        for (const auto& e : r.w.events())
            if (e.type == CombatEventType::Shot && e.weapon == weapon && r.w.soldierSquad(e.shooter) == si)
                return e.tick;
    }
    return 0;
}

const Vec2 kTeam{100, 100};

} // namespace

TEST_CASE("arcs: the team and mortar tables resolve to unit and weapon indexes") {
    // directed weapons are the listed ones only: the AT team's rifle men and the EDP team's RK-9 are not.
    const DataTables& d = real();
    CHECK(d.combat->arcs.team("adc_mg_team")->weapons == std::vector<std::string>{"gpmg_762"});
    TRig r({{"adc_at_team", 0, kTeam}, {"edp_at_team", 1, {300, 300}}, {"adc_guided_mortar", 0, {300, 20}}});
    // The LT-2 launcher is the last man of the ADC team; his two riflemen are not directed.
    const auto& adc = r.w.squads()[0].members;
    REQUIRE(adc.size() == 3);
    CHECK(r.armed[adc[0]] == weaponOf("rifle_556"));
    CHECK(r.armed[adc[2]] == weaponOf("atgm_light"));
    // Squad reads: a listed team has an arc, a mortar squad a lay, neither the other's.
    CHECK(r.w.squadArc(0));
    CHECK_FALSE(r.w.squadLay(0));
    CHECK_FALSE(r.w.squadArc(2));
    CHECK(r.w.squadLay(2));
    CHECK_FALSE(r.w.squadArc(99));
    CHECK(r.w.squadSetUp(99).state == SetUpState::None);
}

TEST_CASE("arcs: T-ARC-5 a machine gun fires only at a target inside its team's arc") {
    const std::uint32_t gpmg = weaponOf("gpmg_762");
    for (const auto& [deg, fires] : {std::pair{40.0, true}, std::pair{50.0, false}}) {
        CAPTURE(deg);
        TRig r({{"adc_mg_team", 0, kTeam}, {"edp_rifle_squad", 1, at(kTeam, deg, 300), 0}});
        r.advance(200); // set up long since (spawned 200 ticks before)
        r.go();
        int shots = 0;
        for (int n = 0; n < 100; ++n) {
            r.step();
            shots += r.shots(0, gpmg);
        }
        if (fires)
            CHECK(shots > 0);
        else
            CHECK(shots == 0);
        const auto& men = r.w.squads()[0].members;
        CHECK((r.w.soldierTarget(men[0]) != kNoTarget) == fires);
    }
    // An unlisted rifle squad in the same place does shoot at 50 degrees.
    TRig r({{"adc_rifle_squad", 0, kTeam}, {"edp_rifle_squad", 1, at(kTeam, 50, 300), 0}});
    r.advance(200);
    r.go();
    int shots = 0;
    for (int n = 0; n < 100; ++n) {
        r.step();
        shots += r.shots(0, weaponOf("rifle_556"));
    }
    CHECK(shots > 0);
}

TEST_CASE("arcs: the arc is tested again every pick: a kept target that leaves it is dropped") {
    const std::uint32_t gpmg = weaponOf("gpmg_762");
    TRig r({{"adc_mg_team", 0, kTeam}, {"edp_rifle_squad", 1, at(kTeam, 40, 300), 0}});
    r.advance(200);
    r.go();
    r.advance(20);
    const auto lead = r.w.squads()[0].members[0];
    REQUIRE(r.w.soldierTarget(lead) != kNoTarget);
    // The foe walks to 60 degrees (the test moves him): the next time the gun is ready it drops him.
    for (const auto m : r.w.squads()[1].members)
        WorldTestAccess::place(r.w, m, at(kTeam, 60, 300));
    int shotsAfterDrop = 0;
    r.advance(60); // past any cooldown (200 rpm: 18 ticks)
    for (int n = 0; n < 60; ++n) {
        r.step();
        shotsAfterDrop += r.shots(0, gpmg);
    }
    CHECK(shotsAfterDrop == 0);
    CHECK(r.w.soldierTarget(lead) == kNoTarget);
}

TEST_CASE("arcs: the arc edge counts as inside; a 360 degree team has no test") {
    // dot(heading, d) >= cos(45) x |d|: exactly on the edge is inside (arcs.md 5.1).
    const Scalar c = real().combat->arcs.team("adc_mg_team")->cosHalfArc;
    const Vec2 north{0, 1};
    CHECK(World::inArc({0, 0}, {Scalar(100) * c, Scalar(100)}, north, c) == (Scalar(100) >= c * Scalar(100)));
    CHECK(World::inArc({0, 0}, bearing(44.9) * Scalar(100), north, c));
    CHECK_FALSE(World::inArc({0, 0}, bearing(45.1) * Scalar(100), north, c));
    CHECK(World::inArc({0, 0}, bearing(180) * Scalar(100), north, Scalar(-1))); // arc 360
    CHECK(World::inArc({5, 5}, {5, 5}, north, c));                              // same spot: inside
}

TEST_CASE("arcs: T-ARC-6 no fire on the move and none until set up") {
    const std::uint32_t gpmg = weaponOf("gpmg_762");
    const Vec2 halt{100, 120};
    TRig r({{"adc_mg_team", 0, kTeam}, {"edp_rifle_squad", 1, at(halt, 40, 300), 0}});
    r.advance(100);
    r.go();
    // A final heading (orders.md 5.1, #910) keeps the formation facing north at the halt: a plain Move turns
    // it toward the route's end (the formation's own turn), and the arc is tested against the heading.
    Command mv = moveTo(0, r.w.tick(), halt);
    mv.finalHeading = {0, 1};
    r.w.submit(mv);
    int walking = 0; // MG shots while the squad is under way (pace normal fires on the move for others)
    Tick halted = 0;
    for (int n = 0; n < 600 && !halted; ++n) {
        r.step();
        if (r.w.squads()[0].moving)
            walking += r.shots(0, gpmg);
        else
            halted = r.w.squads()[0].setUpTick;
    }
    REQUIRE(halted != 0);
    CHECK(walking == 0);
    // No man took a target while moving, and the first burst comes exactly setup_s x 20 = 60 ticks after.
    CHECK(r.shots(0, gpmg) == 0);
    const Tick first = firstShotTick(r, 0, gpmg, 200);
    CAPTURE(halted);
    CHECK(first == halted + 60);
}

TEST_CASE("arcs: T-ARC-6 a squad with a pending Stop-less halt keeps no stale target") {
    // A team moving drops the target it had (arcs.md 5.2) and takes none while it walks.
    const Vec2 halt{100, 140};
    TRig r({{"adc_mg_team", 0, kTeam}, {"edp_rifle_squad", 1, at(kTeam, 20, 250), 0}});
    r.advance(100);
    r.go();
    r.advance(30);
    const auto lead = r.w.squads()[0].members[0];
    REQUIRE(r.w.soldierTarget(lead) != kNoTarget); // set up, enemy inside the arc
    r.w.submit(moveTo(0, r.w.tick(), halt));
    r.step();
    CHECK(r.w.soldierTarget(lead) == kNoTarget);
}

TEST_CASE("arcs: T-ARC-7 packing up: the men stand for teardown_s, then walk") {
    const std::uint32_t gpmg = weaponOf("gpmg_762");
    SUBCASE("a Move to a set-up team") {
        TRig r({{"adc_mg_team", 0, kTeam}});
        r.advance(100);
        r.go();
        const Tick t = r.w.tick();
        const std::vector<Vec2> p0 = r.positions(0);
        r.w.submit(moveTo(0, t, {100, 150}));
        std::vector<std::vector<Vec2>> after; // after[n - 1]: the positions after n steps
        for (int n = 1; n <= 46; ++n) {
            r.step();
            after.push_back(r.positions(0));
            if (n <= 40) CHECK(r.w.squads()[0].moving); // the move cannot end while the team packs up
            if (n == 1) {
                CHECK(r.w.squads()[0].moving);
                CHECK(r.w.squads()[0].packUntil == t + 40); // round(2 s x 20)
                CHECK(r.w.squadSetUp(0).state == SetUpState::Packing);
                CHECK(r.w.squadSetUp(0).endsAt == t + 40);
            }
        }
        // Positions after 40 steps are exactly the positions before the order: nobody has moved.
        for (int n = 1; n <= 40; ++n)
            CHECK(after[std::size_t(n - 1)] == p0);
        // The leader has moved within a few ticks of the wait's end (a pending path may take a tick).
        CHECK(after[44][0] != p0[0]);
        CHECK(r.w.squadSetUp(0).state == SetUpState::Moving);
        CHECK(r.shots(0, gpmg) == 0);
    }
    SUBCASE("without a grid the men stand and the move does not end during the wait") {
        // No path finder: goals come from the formation step alone, and the arrival check sees every man at
        // his goal (he has not left it), so only the packing guard keeps the move open.
        World w({.seed = 1, .data = &real()});
        Command c;
        c.type = CommandType::SpawnSquad;
        c.target = kTeam;
        c.unitType = unitOf("adc_mg_team");
        w.submit(c);
        w.stepN(100);
        const Tick t = w.tick();
        std::vector<Vec2> p0;
        for (const auto m : w.squads()[0].members)
            p0.push_back(w.soldierPosition(m));
        w.submit(moveTo(0, t, {100, 150}));
        for (int n = 1; n <= 40; ++n) {
            w.step();
            CHECK(w.squads()[0].moving);
            for (std::uint32_t k = 0; k < p0.size(); ++k)
                CHECK(w.soldierPosition(w.squads()[0].members[k]) == p0[k]);
        }
        w.stepN(6);
        CHECK(w.soldierPosition(w.squads()[0].members[0]) != p0[0]);
    }
    SUBCASE("a second moving order does not restart the wait") {
        TRig r({{"adc_mg_team", 0, kTeam}});
        r.advance(100);
        r.go();
        const Tick t = r.w.tick();
        r.w.submit(moveTo(0, t, {100, 150}));
        r.w.submit(moveTo(0, t + 5, {120, 150}));
        r.advance(10);
        CHECK(r.w.squads()[0].packUntil == t + 40);
    }
    SUBCASE("FallBack and Face do not pack") {
        TRig r({{"adc_mg_team", 0, kTeam}});
        r.advance(100);
        r.go();
        const std::vector<Vec2> p0 = r.positions(0);
        r.w.submit(order(CommandType::FallBack, 0, r.w.tick()));
        r.advance(4);
        CHECK(r.w.squads()[0].packUntil == 0);
        CHECK(r.positions(0)[0] != p0[0]); // he has moved within 4 ticks
        TRig f({{"adc_mg_team", 0, kTeam}});
        f.advance(100);
        f.w.submit(order(CommandType::Face, 0, f.w.tick(), {300, 100}));
        f.advance(2);
        CHECK(f.w.squads()[0].packUntil == 0);
        CHECK(f.w.squads()[0].moving); // the re-slot
    }
    SUBCASE("a fall-back ordered during the wait runs at once") {
        TRig r({{"adc_mg_team", 0, kTeam}});
        r.advance(100);
        r.go();
        const Tick t = r.w.tick();
        const std::vector<Vec2> p0 = r.positions(0);
        r.w.submit(moveTo(0, t, {100, 150}));
        r.w.submit(order(CommandType::FallBack, 0, t + 5));
        r.advance(9); // the fall-back is applied at t + 5: the leader has moved by t + 9, 31 ticks early
        CHECK(r.w.squads()[0].packUntil == 0);
        CHECK(r.positions(0)[0] != p0[0]);
    }
    SUBCASE("Stop during the wait halts where they stand and sets up again") {
        TRig r({{"adc_mg_team", 0, kTeam}});
        r.advance(100);
        r.go();
        const Tick t = r.w.tick();
        const std::vector<Vec2> p0 = r.positions(0);
        r.w.submit(moveTo(0, t, {100, 150}));
        r.w.submit(order(CommandType::Stop, 0, t + 10));
        r.advance(80);
        CHECK(r.positions(0) == p0);
        CHECK(r.w.squads()[0].setUpTick == t + 10);
        CHECK(r.w.squads()[0].packUntil == 0);
        CHECK_FALSE(r.w.squads()[0].moving);
    }
    SUBCASE("a moving team given another Move does not pack") {
        TRig r({{"adc_mg_team", 0, kTeam}});
        r.advance(100);
        r.w.submit(moveTo(0, r.w.tick(), {100, 300}));
        r.advance(60); // packing is over, they are walking
        REQUIRE(r.w.squads()[0].moving);
        const Tick packed = r.w.squads()[0].packUntil;
        r.w.submit(moveTo(0, r.w.tick(), {200, 300}));
        r.step();
        CHECK(r.w.squads()[0].packUntil == packed); // set once: a team already moving is already packed
        CHECK(r.w.squads()[0].packUntil < r.w.tick());
    }
    SUBCASE("an unlisted squad and a team with teardown_s 0 do not wait") {
        TRig r({{"adc_rifle_squad", 0, kTeam}, {"adc_at_team", 0, {300, 300}}}); // LT-2: teardown 0
        r.advance(100);
        r.w.submit(moveTo(0, r.w.tick(), {100, 150}));
        r.w.submit(moveTo(1, r.w.tick(), {300, 350}));
        r.step();
        CHECK(r.w.squads()[0].packUntil == 0);
        CHECK(r.w.squads()[1].packUntil == 0);
    }
}

TEST_CASE("arcs: T-ARC-8 a flanked set-up team turns to the shooter by itself") {
    const std::uint32_t gpmg = weaponOf("gpmg_762");
    const Vec2 foe = at(kTeam, 90, 250);
    TRig r({{"adc_mg_team", 0, kTeam}, {"edp_rifle_squad", 1, foe, 1}});
    r.advance(200);
    r.go();
    Tick reaim = 0;
    for (int n = 0; n < 300 && !reaim; ++n) {
        r.step();
        for (const auto& e : r.w.events())
            if (e.type == CombatEventType::ArcReaim) {
                reaim = e.tick;
                CHECK(e.squad == 0);
                CHECK(e.at == foe); // the contact shooter's position
            }
        CHECK(r.shots(0, gpmg) == 0); // nothing of the team is in the arc: no burst before it has turned
    }
    REQUIRE(reaim != 0);
    // The turn is a Face: heading east at once, then a re-slot; the end of it is a halt that sets up again.
    CHECK(near(r.w.squads()[0].heading, {1, 0}, Scalar(1e-3)));
    CHECK(r.w.squads()[0].moving);
    Tick halted = 0;
    int early = 0;
    for (int n = 0; n < 400; ++n) {
        r.step();
        if (!halted && !r.w.squads()[0].moving) halted = r.w.squads()[0].setUpTick;
        if (r.w.tick() < halted + 60 || !halted) early += r.shots(0, gpmg);
    }
    REQUIRE(halted != 0);
    CHECK(early == 0);
    int later = 0;
    for (int n = 0; n < 100; ++n) {
        r.step();
        later += r.shots(0, gpmg);
    }
    CHECK(later > 0); // set up again and facing the shooter
}

TEST_CASE("arcs: T-ARC-9 a re-aim is not taken on hold fire, with a target, or before set-up") {
    const Vec2 foe = at(kTeam, 90, 250);
    SUBCASE("hold fire") {
        TRig r({{"adc_mg_team", 0, kTeam}, {"edp_rifle_squad", 1, foe, 1}});
        r.advance(200);
        r.go();
        Command hold = order(CommandType::SetFireMode, 0, r.w.tick());
        hold.fireMode = FireMode::HoldFire;
        r.w.submit(hold);
        int reaims = 0;
        for (int n = 0; n < 300; ++n) {
            r.step();
            reaims += r.events(CombatEventType::ArcReaim);
        }
        CHECK(reaims == 0);
        CHECK(r.w.squads()[0].heading == Vec2{0, 1});
        CHECK(r.w.squads()[0].lastShotAt != kNeverTick); // it was shot at
    }
    SUBCASE("a target inside the arc") {
        TRig r({{"adc_mg_team", 0, kTeam},
                {"edp_rifle_squad", 1, foe, 1},
                {"edp_rifle_squad", 1, at(kTeam, 10, 200), 0}});
        r.advance(200);
        r.go();
        int reaims = 0;
        for (int n = 0; n < 200; ++n) {
            r.step();
            reaims += r.events(CombatEventType::ArcReaim);
        }
        CHECK(reaims == 0);
        CHECK(r.w.squads()[0].lastShotAt != kNeverTick);
        CHECK(r.w.squads()[0].heading == Vec2{0, 1});
    }
    SUBCASE("not yet set up when first shot at") {
        TRig r({{"adc_mg_team", 0, kTeam}, {"edp_rifle_squad", 1, foe, 1}});
        r.go(); // the team halted at tick 0: set up at tick 60; the foe fires from the start
        Tick shotAt = 0, reaim = 0;
        for (int n = 0; n < 300 && !reaim; ++n) {
            r.step();
            if (!shotAt && r.w.squads()[0].lastShotAt != kNeverTick) shotAt = r.w.squads()[0].lastShotAt;
            for (const auto& e : r.w.events())
                if (e.type == CombatEventType::ArcReaim) reaim = e.tick;
        }
        REQUIRE(shotAt != 0);
        CHECK(shotAt < 60);
        REQUIRE(reaim != 0);
        CHECK(reaim >= 60); // the first tick it is set up and shot at again
    }
    SUBCASE("a shooter already inside the arc is not turned to") {
        // On return fire the team has no target until it has been shot at: on the tick of the foe's first
        // shot nobody has one and the team is shot at. He stands inside the arc (north), so there is nothing
        // to turn to; the team answers him from its heading, which no re-aim moved.
        TRig r({{"adc_mg_team", 0, kTeam}, {"edp_rifle_squad", 1, at(kTeam, 0, 250), 1}});
        r.advance(200);
        r.go();
        Command rf = order(CommandType::SetFireMode, 0, r.w.tick());
        rf.fireMode = FireMode::ReturnFire;
        r.w.submit(rf);
        int reaims = 0, answers = 0;
        for (int n = 0; n < 200; ++n) {
            r.step();
            reaims += r.events(CombatEventType::ArcReaim);
            answers += r.shots(0, weaponOf("gpmg_762"));
        }
        CHECK(r.w.squads()[0].lastShotAt != kNeverTick); // it was shot at
        CHECK(answers > 0);                              // and answered
        CHECK(reaims == 0);
        CHECK(r.w.squads()[0].heading == Vec2{0, 1});
    }
    SUBCASE("a team on the move is not re-aimed") {
        TRig r({{"adc_mg_team", 0, kTeam}, {"edp_rifle_squad", 1, foe, 1}});
        r.advance(200);
        r.go();
        r.w.submit(moveTo(0, r.w.tick(), {100, 400}));
        int reaims = 0;
        for (int n = 0; n < 100; ++n) {
            r.step();
            if (r.w.squads()[0].moving) reaims += r.events(CombatEventType::ArcReaim);
        }
        CHECK(reaims == 0);
    }
    SUBCASE("a 360 degree team has nothing outside its arc") {
        TRig r({{"adc_at_team", 0, kTeam}, {"edp_rifle_squad", 1, foe, 1}});
        r.advance(200);
        r.go();
        int reaims = 0;
        for (int n = 0; n < 200; ++n) {
            r.step();
            reaims += r.events(CombatEventType::ArcReaim);
        }
        CHECK(reaims == 0);
    }
}

TEST_CASE("arcs: T-ARC-10 the mortar is laid at every halt and re-laid outside its sector") {
    TRig r({{"adc_guided_mortar", 0, {300, 20}}});
    r.advance(400);
    r.go();
    REQUIRE(r.w.squadLay(0));
    CHECK(near(r.w.squadLay(0)->bearing, {0, 1})); // spawned heading north
    CHECK(r.w.squadLay(0)->layHalfDeg == Scalar(15));
    const Tick t = r.w.tick();
    Command m = order(CommandType::FireMission, 0, t, {500, 500});
    r.w.submit(m);
    r.step();
    CHECK(r.w.squads()[0].setUpTick == t); // 22.6 degrees east of north: outside +-15: re-laid
    const Vec2 b1 = unit(Vec2{500, 500} - Vec2{300, 20});
    CHECK(near(r.w.squadLay(0)->bearing, b1, Scalar(1e-5)));
    CHECK(r.w.squadLay(0)->relayEndsAt == t + 300);
    Tick launch = 0;
    for (int n = 0; n < 400 && !launch; ++n) {
        r.step();
        for (const auto& e : r.w.events())
            if (e.type == CombatEventType::RoundLaunched) launch = e.tick;
    }
    REQUIRE(launch != 0);
    CHECK(launch >= t + 300); // no earlier than the weapon's setup_s
    // A mission 5.9 degrees from L: no new set-up.
    const Tick t2 = r.w.tick();
    r.w.submit(order(CommandType::FireMission, 0, t2, {450, 520}));
    r.step();
    CHECK(r.w.squads()[0].setUpTick == t);
    CHECK(near(r.w.squadLay(0)->bearing, b1, Scalar(1e-5)));
    // 41.6 degrees from L: re-laid, set-up restarts.
    const Tick t3 = r.w.tick();
    r.w.submit(order(CommandType::FireMission, 0, t3, {100, 600}));
    r.step();
    CHECK(r.w.squads()[0].setUpTick == t3);
    CHECK(near(r.w.squadLay(0)->bearing, unit(Vec2{100, 600} - Vec2{300, 20}), Scalar(1e-5)));
}

TEST_CASE("arcs: a mortar squad that halts is laid along its mission, else its heading") {
    TRig r({{"adc_guided_mortar", 0, {300, 20}}});
    r.advance(10);
    r.go();
    // A Face re-slot keeps the mission; its end is a halt: L = the bearing to the mission's point.
    r.w.submit(order(CommandType::FireMission, 0, r.w.tick(), {500, 500}));
    r.step();
    r.w.submit(order(CommandType::Face, 0, r.w.tick(), {600, 20}));
    r.advance(400);
    REQUIRE_FALSE(r.w.squads()[0].moving);
    REQUIRE(r.w.squads()[0].missionActive);
    CHECK(near(r.w.squadLay(0)->bearing, unit(Vec2{500, 500} - r.w.soldierPosition(r.w.squads()[0].leader)),
               Scalar(1e-5)));
    // A Move ends the mission: the next halt lays it along the squad's heading.
    r.w.submit(moveTo(0, r.w.tick(), {360, 20}));
    r.advance(600);
    REQUIRE_FALSE(r.w.squads()[0].moving);
    CHECK_FALSE(r.w.squads()[0].missionActive);
    CHECK(r.w.squadLay(0)->bearing == r.w.squads()[0].heading);
    // Squads that are not listed mortars have no lay.
    TRig u({{"adc_rifle_squad", 0, {300, 20}}});
    CHECK_FALSE(u.w.squadLay(0));
}

TEST_CASE("arcs: T-ARC-13 an LT-2 team has no arc: it launches at set-up from any bearing") {
    const std::uint32_t lt2 = weaponOf("atgm_light");
    TRig r({{"adc_at_team", 0, {100, 900}}, {"edp_mbt", 1, {100, 100}, 0}});
    r.go();
    const Tick first = firstShotTick(r, 0, lt2, 400);
    CAPTURE(first);
    CHECK(first >= 159);
    CHECK(first <= 161); // spawn at tick 0 + round(8 s x 20)
    // The same team with the target 40 degrees off: no earlier either.
    TRig q({{"adc_at_team", 0, {100, 500}}, {"edp_mbt", 1, at({100, 500}, 40, 800), 0}});
    q.go();
    const Tick second = firstShotTick(q, 0, lt2, 400);
    CHECK(second >= 159);
    CHECK(second <= 161);
}

TEST_CASE("arcs: the LT-3 team has an arc and a 15 second set-up") {
    const std::uint32_t lt3 = weaponOf("atgm_command");
    // An MBT at 90 degrees: outside the 90 degree arc, and the team is set up: no launch (and re-aim, since
    // it is not shot at: the tank has no weapon).
    TRig r({{"edp_at_team", 1, {100, 500}}, {"adc_mbt", 0, at({100, 500}, 90, 700), 0}});
    r.advance(400);
    r.go();
    int n = 0;
    for (int k = 0; k < 100; ++k) {
        r.step();
        n += r.shots(0, lt3);
    }
    CHECK(n == 0);
    // Inside the arc it launches 15 s (300 ticks) after the halt at tick 0.
    TRig s({{"edp_at_team", 1, {100, 500}}, {"adc_mbt", 0, at({100, 500}, 10, 700), 0}});
    s.go();
    const Tick first = firstShotTick(s, 0, lt3, 600);
    CHECK(first >= 299);
    CHECK(first <= 301);
}

TEST_CASE("arcs: becoming Garrisoned sets setUpTick") {
    // A team walks into a house and sets up at its windows (arcs.md 5.2): the tick the state becomes
    // Garrisoned is the tick set-up counts from.
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    std::vector<MapBuilding> buildings{{.id = "b0",
                                        .kind = "house",
                                        .heightM = 7,
                                        .polygon = {{100, 100}, {120, 100}, {120, 112}, {100, 112}}}};
    for (const CellXY c : polygonCells(buildings[0].polygon, 128))
        g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    g->rebuildCosts(openRules());
    World w({.seed = 7, .data = &real(), .grid = &*g, .buildings = &buildings});
    w.submit({.tick = 0,
              .player = 0,
              .type = CommandType::SpawnSquad,
              .target = {111, 79},
              .unitType = unitOf("adc_mg_team")});
    w.step();
    w.submit(
        {.tick = w.tick(), .player = 0, .type = CommandType::Garrison, .squad = 0, .target = {110, 106}});
    Tick in = 0;
    for (int k = 0; k < 1500 && !in; ++k) {
        const Tick before = w.tick();
        w.step();
        if (w.squads()[0].garrisonState == GarrisonState::Garrisoned) in = before;
    }
    REQUIRE(in != 0);
    CHECK(w.squads()[0].setUpTick == in);
    CHECK(w.squadSetUp(0).state == SetUpState::SettingUp);
    CHECK(w.squads()[0].packUntil > 0); // it packed up for the walk in

    // A garrisoned directed team skips the arc test (arcs.md 5.1): its windows decide, not its heading. An
    // enemy 90 degrees off the heading (north) is shot at once the team is set up; set-up still applies.
    const auto shotsAtFoe = [&](int ticks, std::uint32_t foe) {
        int n = 0;
        for (int k = 0; k < ticks; ++k) {
            for (const auto m : w.squads()[foe].members)
                WorldTestAccess::forceSpotted(w, 0, m);
            w.step();
            for (const auto& e : w.events())
                n += e.type == CombatEventType::Shot && w.soldierSquad(e.shooter) == 0 &&
                     w.soldierSquad(e.target) == foe;
        }
        return n;
    };
    w.submit({.tick = w.tick(),
              .player = 1,
              .type = CommandType::SpawnSquad,
              .target = {50, 106},
              .unitType = unitOf("edp_rifle_squad")});
    w.step();
    for (const auto m : w.squads()[1].members) {
        WorldTestAccess::place(w, m, {50, 106});
        WorldTestAccess::setHp(w, m, Scalar(1e6));
        WorldTestAccess::setWeapon(w, m, kNoWeapon);
    }
    REQUIRE(w.squads()[0].heading.y > 0.9f); // north: the foe is 90 degrees off
    CHECK(shotsAtFoe(120, 1) > 0);
}

TEST_CASE("arcs: the squad reads follow the set-up cycle") {
    TRig r({{"adc_mg_team", 0, kTeam}});
    REQUIRE(r.w.squadArc(0));
    CHECK(r.w.squadArc(0)->arcDeg == Scalar(90));
    CHECK(r.w.squadArc(0)->centre == r.w.squads()[0].heading);
    CHECK(r.w.squadSetUp(0).state == SetUpState::SettingUp); // spawned at tick 0, set up at 60
    CHECK(r.w.squadSetUp(0).endsAt == 60);
    r.advance(70);
    CHECK(r.w.squadSetUp(0).state == SetUpState::Ready);
    r.w.submit(moveTo(0, r.w.tick(), {100, 200}));
    r.step();
    CHECK(r.w.squadSetUp(0).state == SetUpState::Packing);
    r.advance(45);
    CHECK(r.w.squadSetUp(0).state == SetUpState::Moving);
    TRig u({{"adc_rifle_squad", 0, kTeam}});
    CHECK(u.w.squadSetUp(0).state == SetUpState::None);
    CHECK_FALSE(u.w.squadArc(0));
}

TEST_CASE("arcs: no arcs block, no directed team: an MG team fires all round at once") {
    // `DataTables::combat` is a `std::optional<CombatRules>` (data.h): the copy owns its rules, so clearing
    // them leaves the shared real() tables as they were.
    DataTables data = real();
    data.combat->arcs = ArcRules{};
    TRig r({{"adc_mg_team", 0, kTeam}, {"edp_rifle_squad", 1, at(kTeam, 90, 250), 0}}, data);
    r.go();
    const std::uint32_t gpmg = weaponOf("gpmg_762");
    const Tick first = firstShotTick(r, 0, gpmg, 100);
    CHECK(first != 0);
    CHECK(first < 10); // no set-up, no arc
    CHECK_FALSE(r.w.squadArc(0));
    CHECK(r.w.squadSetUp(0).state == SetUpState::None);
    r.w.submit(moveTo(0, r.w.tick(), {100, 150}));
    r.step();
    CHECK(r.w.squads()[0].packUntil == 0);
    CHECK(real().combat->arcs.enabled); // the copy was the one cleared
}

TEST_CASE("arcs: determinism and the snapshot carry packUntil, the lay and the set-up of directed squads") {
    const auto build = [&](World& w) {
        for (const auto& [unit, player, where] :
             std::vector<std::tuple<const char*, PlayerId, Vec2>>{{"adc_mg_team", 0, {100, 100}},
                                                                  {"adc_guided_mortar", 0, {300, 20}},
                                                                  {"edp_rifle_squad", 1, {350, 100}},
                                                                  {"edp_at_team", 1, {200, 300}}}) {
            Command c;
            c.player = player;
            c.type = CommandType::SpawnSquad;
            c.target = where;
            c.unitType = unitOf(unit);
            w.submit(c);
        }
        w.submit(moveTo(0, 5, {100, 160}));
        w.submit(order(CommandType::FireMission, 1, 4, {500, 500}));
        w.submit(moveTo(3, 30, {200, 360}, 1));
    };
    const WorldConfig cfg{.seed = 7, .data = &real(), .grid = &openGrid()};
    World a(cfg), b(cfg);
    build(a);
    build(b);
    a.stepN(25); // the MG team is packing up, the mortar is laid east
    b.stepN(25);
    CHECK(a.stateHash() == b.stateHash());
    REQUIRE(a.squads()[0].packUntil > a.tick());
    const auto bytes = a.saveSnapshot();
    const auto loaded = World::loadSnapshot(bytes, cfg);
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == a.stateHash());
    CHECK(loaded->squads()[0].packUntil == a.squads()[0].packUntil);
    CHECK(loaded->squads()[1].lay == a.squads()[1].lay);
    CHECK(loaded->squads()[1].hasLay);
    a.stepN(600);
    auto c = World::loadSnapshot(bytes, cfg);
    REQUIRE(c);
    c->stepN(600);
    CHECK(c->stateHash() == a.stateHash());
    b.stepN(600);
    CHECK(b.stateHash() == a.stateHash());
}

TEST_CASE("arcs: packUntil and the lay are in the state hash for listed squads, and only for them") {
    const WorldConfig cfg{.seed = 1, .data = &real(), .grid = &openGrid()};
    World a(cfg), b(cfg);
    for (World* w : {&a, &b}) {
        for (const char* unit : {"adc_mg_team", "adc_rifle_squad", "adc_guided_mortar"}) {
            Command c;
            c.type = CommandType::SpawnSquad;
            c.target = {Scalar(100 + 20 * w->squads().size()), 100};
            c.unitType = unitOf(unit);
            w->submit(c);
            w->step();
        }
    }
    CHECK(a.stateHash() == b.stateHash());
    WorldTestAccess::setPackUntil(b, 1, 500); // the rifle squad: not listed, not hashed
    CHECK(a.stateHash() == b.stateHash());
    WorldTestAccess::setPackUntil(b, 0, 500); // the MG team
    CHECK(a.stateHash() != b.stateHash());
    WorldTestAccess::setPackUntil(b, 0, 0);
    CHECK(a.stateHash() == b.stateHash());
    WorldTestAccess::setLay(b, 2, bearing(10)); // the mortar squad
    CHECK(a.stateHash() != b.stateHash());
}

TEST_CASE("arcs: a save with a lay on a squad that has no mortar, or a bad lay, is refused") {
    const WorldConfig cfg{.seed = 1, .data = &real(), .grid = &openGrid()};
    World w(cfg);
    for (const char* unit : {"adc_rifle_squad", "adc_guided_mortar"}) {
        Command c;
        c.type = CommandType::SpawnSquad;
        c.target = {100, 100};
        c.unitType = unitOf(unit);
        w.submit(c);
    }
    w.step();
    REQUIRE(World::loadSnapshot(w.saveSnapshot(), cfg));
    WorldTestAccess::setLayState(w, 0, true, {0, 1}); // a rifle squad with a lay
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), cfg));
    WorldTestAccess::setLayState(w, 0, false, {});
    WorldTestAccess::setLay(w, 1, {2, 2}); // not a unit vector
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), cfg));
    WorldTestAccess::setLay(w, 1, {0, 1});
    WorldTestAccess::setPackUntil(w, 1, w.tick() + 5000); // longer than the schema allows
    CHECK_FALSE(World::loadSnapshot(w.saveSnapshot(), cfg));
}

// ---- The opponent commander (arcs.md 8) ----

namespace {

// The repository's data plus one test-only row: "test_dummy", an unarmed one-man infantry unit with 1,000 hp
// (the foe that cannot shoot, so nothing re-aims the team it is placed beside).
const DataTables& aiData() {
    static const DataTables t = [] {
        DataTables out = real();
        UnitDef dummy;
        dummy.id = "test_dummy";
        dummy.faction = "adc";
        dummy.unitClass = UnitClass::Infantry;
        dummy.role = UnitRole::Rifle;
        dummy.size = 1;
        dummy.hp = 1000;
        dummy.speedRoadKmh = dummy.speedOffroadKmh = 5;
        out.units.push_back(dummy);
        return out;
    }();
    return t;
}

const AiLevel& normalLevel() {
    const AiLevel* lv = real().combat->ai.level();
    REQUIRE(lv);
    return *lv;
}

VictoryConfig points(std::vector<VictoryPointConfig> ps) {
    VictoryConfig v;
    v.sideA = 0;
    v.sideB = 1;
    v.tickets = 300;
    v.captureTicks = 600;
    v.bleedTicks = 40;
    v.timeLimitTicks = 36000;
    v.points = std::move(ps);
    return v;
}

VictoryPointConfig point(const char* id, Vec2 at, std::optional<PlayerId> owner) {
    return {.id = id, .name = id, .centre = at, .radius = 20, .owner = owner};
}

// A world with one commander (player 1) stepped as the match loop does: update, then step.
struct AiRun {
    VictoryConfig vc;
    World world;
    Commander commander;
    AiRun(VictoryConfig v, const DataTables& data = aiData(), const AiLevel& level = normalLevel())
        : vc(std::move(v)), world({.seed = 1, .data = &data, .grid = &openGrid(), .victory = &vc}),
          commander(1, level, 1) {}
    void spawn(PlayerId p, Vec2 at, const char* unit, Tick tick = 0, Vec2 heading = {0, 1}) {
        Command c;
        c.heading = heading;
        c.tick = tick;
        c.player = p;
        c.type = CommandType::SpawnSquad;
        c.target = at;
        c.unitType = *world.data()->unitIndex(unit);
        world.submit(c);
    }
    void holdFire(std::uint32_t squad, PlayerId p) {
        Command c = order(CommandType::SetFireMode, squad, 0, {}, p);
        c.fireMode = FireMode::HoldFire;
        world.submit(c);
    }
    void run(Tick until) {
        while (world.tick() < until) {
            commander.update(world);
            world.step();
        }
    }
    // The Faces the commander sent squad `s`, in order (tick, point).
    std::vector<std::pair<Tick, Vec2>> faces(std::uint32_t s) const {
        std::vector<std::pair<Tick, Vec2>> out;
        for (const Command& c : world.replay().commands)
            if (c.type == CommandType::Face && c.squad == s && c.player == 1)
                out.emplace_back(c.tick, c.target);
        return out;
    }
};

} // namespace

TEST_CASE("arcs: AI 8.1 a listed vehicle faces on arrival; an unlisted one does not") {
    const VictoryConfig vc =
        points({point("H", {100, 100}, PlayerId(1)), point("E", {400, 100}, PlayerId(0))});
    // edp_mbt (tracked) and edp_ltv (wheeled) are listed: each is sent a Face toward the enemy home point.
    for (const char* unit : {"edp_mbt", "edp_ltv"}) {
        CAPTURE(unit);
        AiRun a(vc);
        a.spawn(0, {480, 480}, "adc_rifle_squad");
        a.spawn(1, {100, 140}, unit);
        a.run(1500);
        const auto faces = a.faces(0);
        // squad 0 is player 0's rifle squad; the vehicle is squad 1.
        const auto f = a.faces(1);
        REQUIRE_FALSE(f.empty());
        CHECK(f[0].second == Vec2{400, 100});
        CHECK(faces.empty());
        if (a.world.soldierGunYaw(a.world.squads()[1].members[0]))
            CHECK(a.world.soldierGuard(a.world.squads()[1].members[0]));
    }
    // The same tank with its arcs row gone: as today, vehicles keep their hull pointed by the drive.
    DataTables data =
        aiData(); // a deep copy (`combat` is a `std::optional<CombatRules>`): aiData() is untouched
    auto& turrets = data.combat->arcs.turrets;
    turrets.erase(std::remove_if(turrets.begin(), turrets.end(),
                                 [](const TurretArc& t) { return t.unit == "edp_mbt"; }),
                  turrets.end());
    AiRun u(vc, data);
    u.spawn(0, {480, 480}, "adc_rifle_squad");
    u.spawn(1, {100, 140}, "edp_mbt");
    u.run(1500);
    CHECK(u.faces(1).empty());
    CHECK(aiData().combat->arcs.turret("edp_mbt")); // the copy lost the row, the shared tables did not
}

TEST_CASE("arcs: AI 8.1 the 45 degree test for a vehicle is against where its gun rests") {
    // An LTV drives north onto H and arrives with its hull (guard hull) pointing north. With the enemy home
    // point E due north it is within 45 degrees of it and gets no Face; with E east it gets one, and its
    // guard then points east (the gun's resting bearing, not the hull, is what the next check would read).
    for (const bool north : {true, false}) {
        CAPTURE(north);
        const Vec2 e = north ? Vec2{100, 480} : Vec2{400, 300};
        AiRun a(points({point("H", {100, 300}, PlayerId(1)), point("E", e, PlayerId(0))}));
        a.spawn(0, {1000, 1000}, "adc_rifle_squad"); // out of sight: F is E, not a contact
        a.spawn(1, {100, 260}, "edp_ltv");
        a.run(1500);
        const std::uint32_t hull = a.world.squads()[1].members[0];
        REQUIRE(a.world.soldierGunYaw(hull));
        if (north) {
            CHECK(a.faces(1).empty());
            CHECK_FALSE(a.world.soldierGuard(hull));
        } else {
            REQUIRE(a.faces(1).size() == 1);
            CHECK(a.faces(1)[0].second == e);
            REQUIRE(a.world.soldierGuard(hull));
            CHECK(near(*a.world.soldierGuard(hull), {1, 0}, Scalar(5e-3))); // from where it stands
        }
    }
}

TEST_CASE("arcs: AI 8.1 a guard already on the enemy home point counts as facing it") {
    // The 45 degree test reads the guard, not the hull: the LTV's hull stays north while its guard (set by
    // the test as a player's Face would) is east, so the arrival check finds F within 45 degrees and sends
    // nothing.
    AiRun a(points({point("H", {100, 300}, PlayerId(1)), point("E", {400, 300}, PlayerId(0))}));
    a.spawn(0, {1000, 1000}, "adc_rifle_squad");
    a.spawn(1, {100, 260}, "edp_ltv");
    a.run(100); // still driving to H
    const std::uint32_t hull = a.world.squads()[1].members[0];
    WorldTestAccess::setGuard(a.world, hull, {1, 0});
    a.run(1500);
    CHECK(a.faces(1).empty());
    REQUIRE(a.world.soldierGuard(hull));
    CHECK(near(*a.world.soldierGuard(hull), {1, 0}));
}

namespace {

// A player-0 unarmed dummy `where`, spawned now (it cannot shoot, so nothing re-aims the team beside it).
// The commander and the world step once. Returns its squad index.
std::uint32_t foeNow(AiRun& a, Vec2 where) {
    const auto squad = std::uint32_t(a.world.squads().size());
    a.spawn(0, where, "test_dummy", a.world.tick());
    a.run(a.world.tick() + 1);
    return squad;
}

// An MG team (squad 1, player 1) walking onto its point H (100, 100) from 40 m south, with the enemy home
// point E due east and player 0's squad 0 far away: the arrival look sends one Face east. Returns its tick.
Tick arrivalFace(AiRun& a) {
    a.spawn(0, {1000, 1000}, "adc_rifle_squad");
    a.spawn(1, {100, 140}, "edp_mg_team");
    while (a.world.tick() < 1000 && a.faces(1).empty())
        a.run(a.world.tick() + 1);
    REQUIRE_FALSE(a.faces(1).empty());
    CHECK(a.faces(1)[0].second == Vec2{400, 100});
    return a.faces(1)[0].first;
}

VictoryConfig eastHome() {
    return points({point("H", {100, 100}, PlayerId(1)), point("E", {400, 100}, PlayerId(0))});
}

} // namespace

TEST_CASE("arcs: AI 8.2 a halted directed team faces a contact outside its arc") {
    const VictoryConfig vc =
        points({point("H", {100, 100}, PlayerId(1)), point("E", {400, 400}, PlayerId(0))});
    AiRun a(vc);
    a.spawn(0, {1000, 1000}, "adc_rifle_squad"); // squad 0: out of the team's sight and range
    a.spawn(1, {100, 140}, "edp_mg_team");       // squad 1: the team, walks onto its point
    a.run(1500);
    // The arrival look sent one Face (north-east, toward E): the team's arc is now north-east of H.
    REQUIRE(a.faces(1).size() == 1);
    CHECK(a.faces(1)[0].second == Vec2{400, 400});
    foeNow(a, {40, 100}); // squad 2: appears 60 m west at tick 1500, outside the arc
    a.run(2400);
    const auto f = a.faces(1);
    REQUIRE(f.size() == 2);
    // The Face is toward where the contact stood (the nearest fresh one outside the arc).
    CHECK(f[1].first >= 1500);
    CHECK(f[1].second.x < 60);
    CHECK(std::abs(f[1].second.y - 100) < 15);
}

TEST_CASE("arcs: AI 8.2 not while a fresh contact is inside the arc") {
    AiRun a(eastHome());
    const Tick t = arrivalFace(a); // the arrival Face turned the team east: its arc is now east of H
    a.run(t + 60);
    foeNow(a, {160, 100}); // 60 m east: inside the arc
    foeNow(a, {100, 160}); // 60 m north: outside it
    a.run(t + 60 + 600);
    CHECK(a.faces(1).size() == 1); // one inside: the team has a target and keeps its arc
}

TEST_CASE("arcs: AI 8.2 at most once per ai_reface_s, and the arrival Face counts as one") {
    AiRun a(eastHome());
    const Tick t = arrivalFace(a);
    a.run(t + 60);
    foeNow(a, {100, 160}); // north: outside the arc the arrival Face gave
    a.run(t + 170);
    CHECK(a.faces(1).size() == 1); // under 10 s since the arrival Face's think (ai_reface_s): not yet
    a.run(t + 400);
    const auto f = a.faces(1);
    REQUIRE(f.size() == 2);
    CHECK(f[1].first >= t + 200);
    CHECK(std::abs(f[1].second.x - 100) < 15);
    CHECK(f[1].second.y > 140);
}

TEST_CASE("arcs: AI the commander's last re-face is in its hash and its snapshot") {
    AiRun a(eastHome());
    arrivalFace(a);
    const Tick last = CommanderTestAccess::lastReface(a.commander, 1);
    REQUIRE(last != UINT32_MAX);
    const auto loaded = Commander::loadSnapshot(a.commander.saveSnapshot(), normalLevel());
    REQUIRE(loaded);
    CHECK(CommanderTestAccess::lastReface(*loaded, 1) == last);
    CHECK(loaded->stateHash() == a.commander.stateHash());
    const std::uint64_t before = a.commander.stateHash();
    CommanderTestAccess::setLastReface(a.commander, 1, last + 7);
    CHECK(a.commander.stateHash() != before);
}

namespace {

// T-ARC-14's rig (arcs.md 8 rule 5, 13; #1015). Player 1's commander has one edp_mg_team (squad 0) at
// (500, 100). Its side owns H (500, 500), 400 m north of the team; the enemy home point E is at (500, 1000).
// With no line squad there is no group and no plan, so the Support goal is the owned point nearest the squad
// (opponent-ai.md 5.5): the same branch of Commander::computeGoals as the plan's stage point. Squad 1 is
// player 0's anchor in the far corner (1020, 1020): out of the team's sight and range all match, it keeps
// the match running. At `foeTick` an adc_rifle_squad (squad 2, player 0) appears `foeM` metres from the
// team's leader, `foeDeg` degrees clockwise of north, on hold fire (it never shoots the team) and walking
// east at the normal pace (a mover is seen at 400 m in the open, orders.md 3.1).
struct CarefulRun {
    AiRun a;
    Tick halt = 0;  // the tick of squad 0's ContactHalt event (0: none by the end)
    Tick shot = 0;  // the tick of its first gpmg_762 Shot (0: none by the end)
    Scalar gap = 0; // leader to the foe's leader on the halt tick
    Vec2 foe{};     // where the foe appeared
    CarefulRun(double foeDeg, double foeM, const AiLevel& level = normalLevel(), Tick foeTick = 600,
               Tick until = 3600)
        : a(points({point("H", {500, 500}, PlayerId(1)), point("E", {500, 1000}, PlayerId(0))}), aiData(),
            level) {
        REQUIRE(foeTick >
                0); // 0 is the "none" sentinel of halt and shot: nothing can halt or fire before the foe
        a.spawn(1, {500, 100}, "edp_mg_team");
        a.spawn(0, {1020, 1020}, "adc_rifle_squad");
        a.run(foeTick);
        const World& w = a.world;
        foe = at(w.soldierPosition(w.squads()[0].leader), foeDeg, foeM);
        a.spawn(0, foe, "adc_rifle_squad", foeTick);
        Command hold = order(CommandType::SetFireMode, 2, foeTick, {}, 0);
        hold.fireMode = FireMode::HoldFire;
        a.world.submit(hold);
        a.world.submit(moveTo(2, foeTick, foe + Vec2{300, 0}, 0));
        const std::uint32_t gpmg = weaponOf("gpmg_762");
        while (a.world.tick() < until) {
            a.run(a.world.tick() + 1);
            for (const auto& e : w.events()) {
                if (e.type == CombatEventType::ContactHalt && e.squad == 0 && halt == 0) {
                    halt = e.tick;
                    CHECK_FALSE(w.squads()[0].moving); // halted on the tick the rule fired
                    gap = length(w.soldierPosition(w.squads()[2].leader) -
                                 w.soldierPosition(w.squads()[0].leader));
                }
                if (e.type == CombatEventType::Shot && e.weapon == gpmg && w.soldierSquad(e.shooter) == 0 &&
                    shot == 0)
                    shot = e.tick;
            }
        }
    }
};

// The commander's (player 1's) Moves to squad `s`.
std::vector<Command> movesOf(const World& w, std::uint32_t s) {
    std::vector<Command> out;
    for (const Command& c : w.replay().commands)
        if (c.type == CommandType::Move && c.squad == s && c.player == 1) out.push_back(c);
    return out;
}

} // namespace

TEST_CASE("arcs: T-ARC-14 an AI Support team moves careful, halts on contact, sets up and fires") {
    // The foe straight ahead (inside the 90 degree arc, within 45 degrees of the heading): no Face. Then
    // 60 degrees right (outside the arc, more than 45 degrees off): the arrival Face turns the team to it.
    for (const double deg : {0.0, 60.0}) {
        CAPTURE(deg);
        CarefulRun r(deg, 300);
        const World& w = r.a.world;
        MESSAGE("T-ARC-14 foe at " << deg << " deg: halt tick " << r.halt << " at " << r.gap
                                   << " m, first MG shot " << r.shot);
        const auto team = movesOf(w, 0);
        REQUIRE_FALSE(team.empty());
        for (const Command& c : team)
            CHECK(c.pace == MovePace::Careful);
        REQUIRE(r.halt > 600);
        CHECK(r.halt < 600 + 100); // seen at once: about 300 m, not after the gap closed
        CHECK(r.gap > 250);
        CHECK(r.gap < 350);
        // Halted short of H with the same goal: arrived, so R5 sends no Move (re-issue needs reissue_m) in
        // the 150 s the run goes on after the halt.
        CHECK(team.back().tick < r.halt);
        CHECK(length(w.soldierPosition(w.squads()[0].leader) - Vec2{500, 500}) > 100);
        std::vector<std::pair<Tick, Vec2>> after;
        for (const auto& f : r.a.faces(0))
            if (f.first > r.halt) after.push_back(f);
        if (deg == 0.0) {
            CHECK(after.empty());
        } else {
            REQUIRE(after.size() == 1);
            CHECK(after[0].first < r.halt + 100);        // the next think's arrival look
            CHECK(length(after[0].second - r.foe) < 30); // toward where the contact stood
        }
        // Its MG fires only once it is set up: no earlier than the halt plus setup_s 3 x 20 ticks.
        REQUIRE(r.shot != 0);
        CHECK(r.shot >= r.halt + 60);
    }
}

TEST_CASE("arcs: T-ARC-14 a Vehicle job keeps the normal pace; only AiJob::Support moves careful") {
    AiRun a(points({point("H", {500, 500}, PlayerId(1)), point("E", {500, 1000}, PlayerId(0))}));
    a.spawn(1, {500, 100}, "edp_mg_team"); // squad 0: Support
    a.spawn(1, {700, 100}, "edp_ltv");     // squad 1: Vehicle (the same switch case in computeGoals)
    a.spawn(0, {1020, 1020}, "adc_rifle_squad");
    a.run(400);
    const auto team = movesOf(a.world, 0);
    const auto ltv = movesOf(a.world, 1);
    REQUIRE_FALSE(team.empty());
    REQUIRE_FALSE(ltv.empty());
    for (const Command& c : team)
        CHECK(c.pace == MovePace::Careful);
    for (const Command& c : ltv)
        CHECK(c.pace == MovePace::Normal);
}

TEST_CASE(
    "arcs: with supportCareful off (T-AI-12's pin) the team walks at the normal pace, as before #1015") {
    AiLevel level = normalLevel();
    level.supportCareful = false;
    CarefulRun r(0.0, 300, level);
    const auto team = movesOf(r.a.world, 0);
    REQUIRE_FALSE(team.empty());
    for (const Command& c : team)
        CHECK(c.pace == MovePace::Normal);
    CHECK(r.halt == 0); // a normal mover does not halt on contact
    // The switch is in the commander's hash (only when off) and in the level fingerprint its snapshot checks.
    AiRun on(eastHome());
    AiRun off(eastHome(), aiData(), level);
    CHECK(on.commander.stateHash() != off.commander.stateHash());
    CHECK_FALSE(Commander::loadSnapshot(off.commander.saveSnapshot(), normalLevel()));
}
