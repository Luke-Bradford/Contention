// Fire at men (#816; docs/design/combat.md 3.6): the range fall-off and the posture of the target, T-MAN-1
// to T-MAN-3 and T-MAN-5; T-MAN-4 (the cover rows) lives with T-COV-2 and T-COV-3 in test_cover.cpp and
// test_suppression.cpp. Weapon rows copy the accuracy and range of data/weapons.csv's rifle_556 with a shot a
// tick and no suppression, so the target is never pinned or broken by what is under test; the rules are the
// repository's combat_rules.json (man_target and cover included). Spotting is widened to 2,000 m in a copy
// of the tables: at 300 m a still man is otherwise never seen (spot range 400 m x posture 0.6), which is a
// property of spotting and not of what is measured here.

#include <doctest/doctest.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/scenario.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "rifle_fast,Test Rifle,small_arms,400,1200,0.35,0.08,0,0,0,1\n" // 0
    "cannon_fast,Test Cannon,cannon,400,1200,0.35,0.08,0,0,0,1\n";  // 1: same numbers, not a man's weapon

const char* kUnits =
    "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
    "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
    "rifleman,a,Rifleman,infantry,rifle,1,1000,6,5,0,0,0,0,rifle_fast,1,x,foot\n" // 0
    "gunner,a,Gunner,infantry,rifle,1,1000,6,5,0,0,0,0,cannon_fast,1,x,foot\n"    // 1
    "dummy,a,Dummy,infantry,rifle,1,1000000,6,5,0,0,0,0,,1,x,foot\n"              // 2
    // Armour 99: no round penetrates, so the vehicle-damage outcomes (#149) never end the shooting.
    "softtank,a,Soft Tank,mbt,mbt,1,1000000,60,40,99,99,99,99,,1,x,tracked\n"; // 3

enum : std::uint32_t { Rifleman, Cannoneer, Dummy, SoftTank };

std::string repoFile(const char* name) {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/" + name, std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

DataLoadResult build(bool withManTarget) {
    DataLoadResult out;
    parseTestFormations(out);
    parseWeaponsCsv(kWeapons, "w", out);
    parseUnitsCsv(kUnits, "u", out);
    parseTestMobility(out);
    parseCombatRulesJson(repoFile("combat_rules.json"), "combat_rules.json", out);
    if (out.tables.combat) {
        out.tables.combat->destruction = {}; // nothing wears under 20,000 rounds
        out.tables.combat->classes[static_cast<std::size_t>(UnitClass::Infantry)].spotRangeM = 2000;
        if (!withManTarget) out.tables.combat->manTarget = {};
    }
    return out;
}

const DataTables& tables() {
    static const DataLoadResult r = build(true);
    REQUIRE(r.ok());
    return r.tables;
}

// The same rules as a hand-built set without a man_target block (factors 1).
const DataTables& tablesWithoutBlock() {
    static const DataLoadResult r = build(false);
    REQUIRE(r.ok());
    return r.tables;
}

struct Tally {
    long shots = 0, hits = 0;
    double rate() const { return double(hits) / double(shots); }
};

enum class Posture { Still, Pinned, Walking, PinnedWalking };

// One shooter (player 1, `shooterType`) at x = 100 + distM, the target (player 0, `targetType`) at x = 100,
// y = 500 on an open 512-cell grid: 20,000 shots. A walking target alternates Move orders between y = 470 and
// y = 530 every 600 ticks (a 60 m leg takes 864 ticks at 5 km/h), so it never arrives and moves every tick;
// the distance stays within 1.6 m of distM. A pinned target is held at suppression 70 (a one-man squad breaks
// at 80) every tick.
Tally shoot(const DataTables& t, std::uint32_t shooterType, std::uint32_t targetType, double distM,
            Posture posture, std::uint64_t seed = 809) {
    const bool walking = posture == Posture::Walking || posture == Posture::PinnedWalking;
    auto grid = GameplayGrid::create(512, 512);
    REQUIRE(grid);
    grid->rebuildCosts(openRules());
    World w({.seed = seed, .data = &t, .grid = &*grid});
    const Vec2 at{100, walking ? Scalar(470) : Scalar(500)};
    Command spawn;
    spawn.type = CommandType::SpawnSquad;
    spawn.player = 0;
    spawn.target = at;
    spawn.unitType = targetType;
    w.submit(spawn);
    spawn.player = 1;
    spawn.target = {Scalar(100 + distM), 500};
    spawn.unitType = shooterType;
    w.submit(spawn);
    w.stepN(2); // the spawns (jitter is undone next)
    WorldTestAccess::place(w, 0, at);
    WorldTestAccess::place(w, 1, {Scalar(100 + distM), 500});
    Tally out;
    long leg = 0;
    for (long guard = 0; out.shots < 20000; ++guard) {
        REQUIRE(guard < 200000); // a dead target ends the shooting: fail, don't hang
        if (posture == Posture::Pinned || posture == Posture::PinnedWalking)
            WorldTestAccess::setSuppression(w, 0, 70, SuppressionState::Pinned, w.tick(), std::nullopt);
        if (walking && guard % 600 == 0) {
            Command move;
            move.tick = w.tick();
            move.player = 0;
            move.type = CommandType::Move;
            move.squad = 0;
            move.target = {100, leg++ % 2 == 0 ? Scalar(530) : Scalar(470)};
            w.submit(move);
        }
        w.step();
        for (const auto& e : w.events()) {
            out.shots += e.type == CombatEventType::Shot;
            out.hits += e.type == CombatEventType::Hit;
        }
    }
    return out;
}

// |actual - expected| <= 4 standard errors of a rate p over 20,000 shots (combat.md 3.6.6).
bool within4se(double actual, double p) {
    return std::fabs(actual - p) <= 4.0 * std::sqrt(p * (1.0 - p) / 20000.0);
}

// The base hit chance of the test rifle at `d` metres: lerp(0.35, 0.08, d / 400).
double lerp(double d) {
    return 0.35 + (0.08 - 0.35) * d / 400.0;
}

} // namespace

TEST_CASE("man target: the block loads from data/ with the designed numbers") {
    const ManTargetRules& m = tables().combat->manTarget;
    CHECK(m.enabled);
    CHECK(m.halfM[std::size_t(WeaponKind::SmallArms)] == doctest::Approx(150));
    CHECK(m.halfM[std::size_t(WeaponKind::MachineGun)] == doctest::Approx(200));
    CHECK(m.halfM[std::size_t(WeaponKind::Cannon)] == 0); // not listed: not a shot at a man
    CHECK(m.halfM[std::size_t(WeaponKind::Atgm)] == 0);
    CHECK(m.moving == doctest::Approx(1.0));
    CHECK(m.stationary == doctest::Approx(0.6));
    CHECK(m.pinned == doctest::Approx(0.3));
    // The #809 cover numbers (combat.md 3.6.1).
    const auto& cover = tables().combat->cover;
    CHECK(cover[std::size_t(CoverClass::Light)].hitMult == doctest::Approx(0.4));
    CHECK(cover[std::size_t(CoverClass::Light)].suppMult == doctest::Approx(0.5));
    CHECK(cover[std::size_t(CoverClass::Heavy)].hitMult == doctest::Approx(0.4));
    CHECK(cover[std::size_t(CoverClass::Heavy)].suppMult == doctest::Approx(0.4));
}

TEST_CASE("man target: the loader refuses a bad block, takes a missing one, and hashes it") {
    const std::string text = repoFile("combat_rules.json");
    const auto load = [&](const std::string& from, const std::string& to) {
        std::string s = text;
        const auto at = s.find(from);
        REQUIRE(at != std::string::npos);
        s.replace(at, from.size(), to);
        DataLoadResult out;
        parseCombatRulesJson(s, "combat_rules.json", out);
        return out;
    };
    const DataLoadResult base =
        load("\"stationary\": 0.6, \"pinned\": 0.3", "\"stationary\": 0.6, \"pinned\": 0.3");
    REQUIRE(base.ok());
    // Every number is in the content hash.
    for (const auto& [from, to] : std::vector<std::pair<std::string, std::string>>{
             {"\"small_arms\": 150", "\"small_arms\": 151"},
             {"\"mg\": 200", "\"mg\": 201"},
             {"\"moving\": 1.0, \"stationary\": 0.6, \"pinned\": 0.3",
              "\"moving\": 0.9, \"stationary\": 0.6, \"pinned\": 0.3"},
             {"\"stationary\": 0.6, \"pinned\": 0.3", "\"stationary\": 0.5,\n    \"pinned\": 0.3"},
             {"\"stationary\": 0.6, \"pinned\": 0.3", "\"stationary\": 0.6,\n    \"pinned\": 0.2"}}) {
        CAPTURE(from);
        CAPTURE(to);
        const DataLoadResult other = load(from, to);
        REQUIRE(other.ok());
        CHECK(other.tables.contentHash() != base.tables.contentHash());
    }
    // Out of range or malformed: refused, nothing loaded.
    for (const auto& [from, to, path] : std::vector<std::array<std::string, 3>>{
             {"\"small_arms\": 150", "\"small_arms\": 0", "man_target.half_m.small_arms"},
             {"\"mg\": 200", "\"mg\": -1", "man_target.half_m.mg"},
             {"\"small_arms\": 150, \"mg\": 200", "\"small_arms\": 150, \"flak\": 200",
              "unknown weapon kind"},
             {"\"small_arms\": 150, \"mg\": 200", "\"small_arms\": \"far\", \"mg\": 200",
              "man_target.half_m"},
             {"\"stationary\": 0.6, \"pinned\": 0.3", "\"stationary\": 0.0,\n    \"pinned\": 0.3",
              "man_target.posture.stationary"},
             {"\"stationary\": 0.6, \"pinned\": 0.3", "\"stationary\": 0.6,\n    \"pinned\": 1.5",
              "man_target.posture.pinned"},
             {"\"stationary\": 0.6, \"pinned\": 0.3", "\"stationary\": 0.6,\n    \"prone\": 0.3",
              "man_target.posture"}}) {
        CAPTURE(to);
        const DataLoadResult bad = load(from, to);
        CHECK_FALSE(bad.ok());
        CHECK_FALSE(bad.tables.combat);
        bool found = false;
        for (const auto& e : bad.errors)
            found = found || e.find(path) != std::string::npos;
        CHECK(found);
    }
    // A block missing half_m or posture is refused, not loaded with factors of 1.
    for (const auto& [from, to, path] : std::vector<std::array<std::string, 3>>{
             {"\"half_m\": {\"small_arms\": 150, \"mg\": 200},", "", "man_target: missing 'half_m'"},
             {"\"posture\": {\"moving\": 1.0, \"stationary\": 0.6, \"pinned\": 0.3}", "\"unused\": {}",
              "man_target: missing 'posture'"},
             {"\"moving\": 1.0, \"stationary\": 0.6, \"pinned\": 0.3", "\"moving\": 1.0, \"stationary\": 0.6",
              "man_target.posture: missing 'pinned'"}}) {
        CAPTURE(path);
        const DataLoadResult bad = load(from, to);
        CHECK_FALSE(bad.ok());
        CHECK_FALSE(bad.tables.combat);
        bool found = false;
        for (const auto& e : bad.errors)
            found = found || e.find(path) != std::string::npos;
        CHECK(found);
    }
    // No block (a hand-built or older file): loads, the rule is off, and the hash is the block's absence.
    const std::string without = [&] {
        std::string s = text;
        const auto at = s.find("  \"man_target\": {");
        const auto end = s.find("  \"terrain\":");
        REQUIRE(at != std::string::npos);
        REQUIRE(end != std::string::npos);
        s.erase(at, end - at);
        return s;
    }();
    DataLoadResult none;
    parseCombatRulesJson(without, "combat_rules.json", none);
    REQUIRE(none.ok());
    CHECK_FALSE(none.tables.combat->manTarget.enabled);
    CHECK(none.tables.contentHash() != base.tables.contentHash());
}

TEST_CASE("man target: T-MAN-1 the range factor, a still man") {
    // 300 m: 0.1475 x 1 / (1 + (300 / 150)^2) = 0.2 x 0.6 (still) = 0.0177; 100 m: 0.2825 x 0.6923 x 0.6.
    const Tally far = shoot(tables(), Rifleman, Dummy, 300, Posture::Still);
    CHECK(within4se(far.rate(), 0.1475 * 0.2 * 0.6));
    CHECK(within4se(far.rate(), 0.0177));
    const Tally near = shoot(tables(), Rifleman, Dummy, 100, Posture::Still);
    CHECK(within4se(near.rate(), 0.2825 * (1.0 / (1.0 + (100.0 / 150.0) * (100.0 / 150.0))) * 0.6));
    CHECK(within4se(near.rate(), 0.1174));
    // Without the block (hand-built rules): the lerp alone, 0.1475 at 300 m.
    const Tally plain = shoot(tablesWithoutBlock(), Rifleman, Dummy, 300, Posture::Still);
    CHECK(within4se(plain.rate(), lerp(300)));
}

TEST_CASE("man target: T-MAN-2 posture, pinned and moving") {
    const Tally pinned = shoot(tables(), Rifleman, Dummy, 300, Posture::Pinned);
    CHECK(within4se(pinned.rate(), 0.1475 * 0.2 * 0.3)); // 0.00885
    const Tally walking = shoot(tables(), Rifleman, Dummy, 300, Posture::Walking);
    // The distance is 300 to 301.5 m: the lerp moves less than 0.001, inside the tolerance.
    CHECK(within4se(walking.rate(), 0.1475 * 0.2 * 1.0)); // 0.0295
    // Pinned wins over moving (combat.md 3.6.2, the first that applies): a man whose suppression state is
    // pinned while his position changes every tick is still 0.3.
    const Tally both = shoot(tables(), Rifleman, Dummy, 300, Posture::PinnedWalking);
    CHECK(within4se(both.rate(), 0.1475 * 0.2 * 0.3));
}

TEST_CASE("man target: T-MAN-3 vehicles and other kinds are not men") {
    // An MBT-class target (armour 99, so Hit events are the rolls that landed) takes the lerp alone.
    const Tally tank = shoot(tables(), Rifleman, SoftTank, 300, Posture::Still);
    CHECK(within4se(tank.rate(), lerp(300)));
    // A cannon-kind weapon is not a key of half_m: the lerp alone, at an infantry man too.
    const Tally cannon = shoot(tables(), Cannoneer, Dummy, 300, Posture::Still);
    CHECK(within4se(cannon.rate(), lerp(300)));
}

TEST_CASE("man target: T-MAN-5 the #809 targets on the firefight fixture, seeds 1-40, real data/") {
    const DataLoadResult real = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(real.ok());
    const auto run = [&](std::uint32_t range, FirefightCover a, FirefightCover b, std::uint32_t& aFirst) {
        std::vector<double> d;
        aFirst = 0;
        for (std::uint64_t seed = 1; seed <= 40; ++seed) {
            FirefightResult r;
            REQUIRE(runFirefight(real.tables, range, a, b, seed, r));
            d.push_back(r.durationS); // 400 s when nothing ended
            aFirst += r.end != FirefightEnd::None && r.endSquad == 0;
        }
        std::sort(d.begin(), d.end());
        return (d[19] + d[20]) / 2;
    };
    std::uint32_t a1 = 0, a2 = 0, a3 = 0;
    const double slow = run(300, FirefightCover::Light, FirefightCover::Light, a1);
    const double fast = run(100, FirefightCover::Light, FirefightCover::Light, a2);
    const double open = run(300, FirefightCover::Open, FirefightCover::Light, a3);
    INFO("300 light/light " << slow << " s, 100 light/light " << fast << " s, 300 open/light " << open
                            << " s, A first " << a3 << " of 40");
    CHECK(slow >= 120.0);
    CHECK(fast <= 40.0);
    CHECK(open <= 0.6 * slow);
    CHECK(a3 >= 28);
}

TEST_CASE("man target: the firefight fixture is deterministic and refuses data without its units") {
    const DataLoadResult real = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(real.ok());
    FirefightResult a, b;
    REQUIRE(runFirefight(real.tables, 200, FirefightCover::Light, FirefightCover::Open, 7, a));
    REQUIRE(runFirefight(real.tables, 200, FirefightCover::Light, FirefightCover::Open, 7, b));
    CHECK(a.firstShotTick == b.firstShotTick);
    CHECK(a.endTick == b.endTick);
    CHECK(a.end == b.end);
    CHECK(a.endSquad == b.endSquad);
    CHECK(a.alive[0] == b.alive[0]);
    CHECK(a.alive[1] == b.alive[1]);
    CHECK(a.firstShotTick > 0);
    FirefightResult untouched;
    CHECK_FALSE(runFirefight(tables(), 200, FirefightCover::Open, FirefightCover::Open, 1, untouched));
    for (const std::uint32_t range : {0u, kFirefightMaxRangeM + 1u, 100000u})
        CHECK_FALSE(
            runFirefight(real.tables, range, FirefightCover::Open, FirefightCover::Open, 1, untouched));
    CHECK(runFirefight(real.tables, kFirefightMaxRangeM, FirefightCover::Light, FirefightCover::Light, 1,
                       untouched));
    CHECK(untouched.firstShotTick == -1);
}
