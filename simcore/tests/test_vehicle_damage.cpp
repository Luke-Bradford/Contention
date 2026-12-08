// Vehicle damage by facing and subsystem (#149; docs/design/vehicles.md 8). T-VDM-1..7 (without the
// bail-out parts of 7, which are sim issue B's), 9, 10 and 11 are the design's acceptance tests (8.9). The
// rules are the repository's combat_rules.json; "outcomes off" (8.9) and "one outcome at 100" are the same
// rules with the outcome rows replaced. Weapon rows copy data/weapons.csv except where a comment says the
// rate of fire is raised to a shot every tick (rof 1200) so a test reaches its shot count quickly; a rate
// changes no hit, facing or penetration number. Targets that must survive have hp 1,000,000.

#include <doctest/doctest.h>

#include <array>
#include <cstdint>
#include <fstream>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <type_traits>
#include <vector>

#include "simcore/data.h"
#include "simcore/rng.h"
#include "simcore/scenario.h"
#include "simcore/snapshot.h"
#include "simcore/vehicle.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "at_rocket,RK-9 rocket,atgm,300,1200,0.55,0.20,6,0,18,7\n"            // 0: rof 1200 (test)
    "cannon_125,125mm smoothbore,cannon,3000,1200,0.75,0.50,10,24,12,9\n" // 1: rof 1200 (test)
    "cannon_120,120mm smoothbore,cannon,3000,8,0.80,0.55,10,26,12,9\n"    // 2: as data/weapons.csv
    "hmg_127,H-12 HMG,mg,1500,150,0.22,0.06,8,3,0,2\n"                    // 3: as data/weapons.csv
    "atgm_light,LT-2 light ATGM,atgm,2500,1200,0.85,0.75,8,0,28,8\n";     // 4: rof 1200 (test)

enum : std::uint32_t { kAtRocket, kCannon125, kCannon120, kHmg, kAtgmLight };

// adc_mbt's armour (24/8/4/2) on every MBT row but TopMbt (front 99, top 0: T-VDM-10).
const char* kUnits = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                     "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class\n"
                     "adc_mbt,adc,Ardent,mbt,mbt,1,1000000,68,48,24,8,4,2,,760,x\n"         // 0: unarmed
                     "rocket,adc,Rocket,infantry,at,1,1000000,6,5,0,0,0,0,at_rocket,1,x\n"  // 1
                     "gun125,adc,Gun125,infantry,at,1,1000000,6,5,0,0,0,0,cannon_125,1,x\n" // 2
                     "gun120,adc,Gun120,infantry,at,1,1000000,6,5,0,0,0,0,cannon_120,1,x\n" // 3
                     "hmg,adc,Hmg,infantry,mg,1,1000000,6,5,0,0,0,0,hmg_127,1,x\n"          // 4
                     "atgm,adc,Atgm,infantry,at,1,1000000,6,5,0,0,0,0,atgm_light,1,x\n"     // 5
                     "tank120,adc,Ardent,mbt,mbt,1,1000000,68,48,24,8,4,2,cannon_120,1,x\n" // 6
                     "tankhmg,adc,Ardent,mbt,mbt,1,1000000,68,48,24,8,4,2,hmg_127,1,x\n"    // 7
                     "topmbt,adc,Top,mbt,mbt,1,1000000,68,48,99,8,4,0,,1,x\n"               // 8
                     "dummy,adc,Dummy,infantry,rifle,1,1000000,6,5,0,0,0,0,,1,x\n";         // 9

enum : std::uint32_t { AdcMbt, Rocket, Gun125, Gun120, Hmg, Atgm, Tank120, TankHmg, TopMbt, Dummy };

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

const DataTables& repoTables() {
    static const DataLoadResult r = [] {
        DataLoadResult out;
        parseWeaponsCsv(kWeapons, "w", out);
        parseUnitsCsv(kUnits, "u", out);
        parseCombatRulesJson(repoCombatRules(), "combat_rules.json", out);
        return out;
    }();
    REQUIRE(r.ok());
    return r.tables;
}

// DataTables holds its combat rules by value (std::optional<CombatRules>), so copying the tables deep-copies
// the rules: the variants below (and outcomesOff() in test_commander.cpp / test_indirect.cpp) never change
// the shared tables they were copied from. Checked here, and at run time by the test below.
static_assert(std::is_same_v<decltype(DataTables::combat), std::optional<CombatRules>>,
              "a rules variant must be a deep copy");

// The repository tables with every outcome row set to `outcome` 100 (NoEffect: "outcomes off").
std::unique_ptr<DataTables> tablesWith(std::optional<VehicleOutcome> outcome, bool topAttack = true) {
    auto t = std::make_unique<DataTables>(repoTables());
    VehicleDamageRules& vd = t->combat->vehicleDamage;
    if (outcome)
        for (auto& row : vd.outcomes) {
            row.fill(0);
            row[static_cast<std::size_t>(*outcome)] = 100;
        }
    if (!topAttack) vd.topAttackWeapons.clear();
    return t;
}

// An open plain with no grid (8.9).
struct Plain {
    std::unique_ptr<DataTables> tables;
    World w;
    explicit Plain(std::optional<VehicleOutcome> outcome = VehicleOutcome::NoEffect, bool topAttack = true,
                   std::uint64_t seed = 1)
        : tables(tablesWith(outcome, topAttack)), w(WorldConfig{.seed = seed, .data = tables.get()}) {}

    // Spawns a one-man squad at `at` (exactly) facing `heading`, then steps once; returns the soldier.
    std::uint32_t spawn(PlayerId p, Vec2 at, std::uint32_t unitType, Vec2 heading = {0, 1}) {
        const auto first = static_cast<std::uint32_t>(w.soldierCount());
        w.submit({.tick = w.tick(),
                  .player = p,
                  .type = CommandType::SpawnSquad,
                  .target = at,
                  .unitType = unitType});
        w.step();
        WorldTestAccess::place(w, first, at);
        WorldTestAccess::setHeading(w, first, heading);
        return first;
    }
    void order(PlayerId p, CommandType type, std::uint32_t squad, Vec2 target = {}) {
        w.submit({.tick = w.tick(), .player = p, .type = type, .squad = squad, .target = target});
    }
};

struct Counts {
    int shots = 0, hits = 0, bounces = 0, pens = 0, shaken = 0, mobility = 0, firepower = 0;
    int knockedOut = 0, brewedUp = 0, kills = 0;
    bool pairedOk = true; // every Hit on the target is followed by exactly one Bounce or Penetration
};

void count(const World& w, std::uint32_t target, Counts& c) {
    const auto& ev = w.events();
    for (std::size_t k = 0; k < ev.size(); ++k) {
        const CombatEvent& e = ev[k];
        if (e.target != target) continue;
        switch (e.type) {
        case CombatEventType::Shot:
            ++c.shots;
            break;
        case CombatEventType::Hit: {
            ++c.hits;
            const bool next =
                k + 1 < ev.size() && ev[k + 1].target == target &&
                (ev[k + 1].type == CombatEventType::Bounce || ev[k + 1].type == CombatEventType::Penetration);
            const bool after =
                k + 2 >= ev.size() || ev[k + 2].type == CombatEventType::Hit ||
                ev[k + 2].type == CombatEventType::Shot || ev[k + 2].target != target ||
                (ev[k + 2].type != CombatEventType::Bounce && ev[k + 2].type != CombatEventType::Penetration);
            c.pairedOk = c.pairedOk && next && after;
            break;
        }
        case CombatEventType::Bounce:
            ++c.bounces;
            break;
        case CombatEventType::Penetration:
            ++c.pens;
            break;
        case CombatEventType::Kill:
            ++c.kills;
            break;
        case CombatEventType::VehicleDamaged:
            switch (e.outcome) {
            case VehicleOutcome::Shaken:
                ++c.shaken;
                break;
            case VehicleOutcome::Mobility:
                ++c.mobility;
                break;
            case VehicleOutcome::Firepower:
                ++c.firepower;
                break;
            case VehicleOutcome::KnockedOut:
                ++c.knockedOut;
                break;
            case VehicleOutcome::BrewedUp:
                ++c.brewedUp;
                break;
            case VehicleOutcome::NoEffect:
                break;
            }
            break;
        default:
            break;
        }
    }
}

int countShotsBy(const World& w, std::uint32_t shooter) {
    int n = 0;
    for (const auto& e : w.events())
        n += e.type == CombatEventType::Shot && e.shooter == shooter ? 1 : 0;
    return n;
}

bool penetratedThisTick(const World& w, std::uint32_t target) {
    for (const auto& e : w.events())
        if (e.type == CombatEventType::Penetration && e.target == target) return true;
    return false;
}

constexpr Vec2 kAt{1000, 1000}; // the target's position (well inside any map; there is no grid)
constexpr Vec2 kEast{1, 0}, kNorth{0, 1};

} // namespace

TEST_CASE("T-VDM-1: facingOf gives 8.8 example 1 exactly") {
    const VehicleDamageRules& vd = repoTables().combat->vehicleDamage;
    CHECK(vd.cosF == doctest::Approx(0.76604).epsilon(1e-5));
    CHECK(vd.cosR == doctest::Approx(0.86603).epsilon(1e-5));
    CHECK(cosDegreesSeries(45) == doctest::Approx(0.70711).epsilon(1e-5)); // vehicles.md 4.6's check
    const Vec2 h{1, 0}, t{0, 0};
    CHECK(facingOf(h, t, {100, 50}, false, vd) == ArmourFront);
    CHECK(facingOf(h, t, {100, 83}, false, vd) == ArmourFront);
    CHECK(facingOf(h, t, {100, 84}, false, vd) == ArmourSide);
    CHECK(facingOf(h, t, {0, 100}, false, vd) == ArmourSide);
    CHECK(facingOf(h, t, {-100, 57}, false, vd) == ArmourRear);
    CHECK(facingOf(h, t, {-100, 58}, false, vd) == ArmourSide);
    CHECK(facingOf(h, t, {-100, 0}, false, vd) == ArmourRear);
    CHECK(facingOf(h, t, {0, 0}, false, vd) == ArmourFront);
    CHECK(facingOf(h, t, {100, 0}, true, vd) == ArmourTop); // a top-attack weapon from anywhere
    CHECK(facingOf(h, t, {-100, 0}, true, vd) == ArmourTop);
}

TEST_CASE("T-VDM-2: penetration chance by margin and pen_band") {
    CHECK(penetrationChance(-1, 3) == 0);
    CHECK(penetrationChance(0, 3) == Scalar(0.25));
    CHECK(penetrationChance(1, 3) == Scalar(0.5));
    CHECK(penetrationChance(2, 3) == Scalar(0.75));
    CHECK(penetrationChance(3, 3) == 1);
    CHECK(penetrationChance(10, 3) == 1);
    CHECK(penetrationChance(0, 1) == Scalar(0.5));
    CHECK(penetrationChance(1, 1) == 1);
}

TEST_CASE("T-VDM-3: the outcome walk picks the first running sum greater than u4") {
    const auto& o = repoTables().combat->vehicleDamage.outcomes;
    const auto& front = o[ArmourFront];
    const std::pair<std::uint32_t, VehicleOutcome> frontCases[] = {
        {0, VehicleOutcome::NoEffect},    {14, VehicleOutcome::NoEffect},  {15, VehicleOutcome::Shaken},
        {39, VehicleOutcome::Shaken},     {40, VehicleOutcome::Mobility},  {49, VehicleOutcome::Mobility},
        {50, VehicleOutcome::Firepower},  {74, VehicleOutcome::Firepower}, {75, VehicleOutcome::KnockedOut},
        {89, VehicleOutcome::KnockedOut}, {90, VehicleOutcome::BrewedUp},  {99, VehicleOutcome::BrewedUp}};
    for (const auto& [u4, want] : frontCases) {
        CAPTURE(u4);
        CHECK(pickOutcome(front, u4) == want);
    }
    CHECK(pickOutcome(o[ArmourRear], 4) == VehicleOutcome::NoEffect);
    CHECK(pickOutcome(o[ArmourRear], 5) == VehicleOutcome::Shaken);
    CHECK(pickOutcome(o[ArmourRear], 15) == VehicleOutcome::Mobility);
}

TEST_CASE("T-VDM-6: the outcome draw uses rng.below(100): side-row shares") {
    const auto& side = repoTables().combat->vehicleDamage.outcomes[ArmourSide];
    Rng rng(42);
    std::array<int, kVehicleOutcomeCount> n{};
    const int picks = 100000;
    for (int k = 0; k < picks; ++k)
        ++n[static_cast<std::size_t>(pickOutcome(side, rng.below(100)))];
    const double want[] = {0.10, 0.15, 0.25, 0.10, 0.25, 0.15};
    for (std::size_t k = 0; k < kVehicleOutcomeCount; ++k) {
        CAPTURE(k);
        CHECK(double(n[k]) / picks == doctest::Approx(want[k]).epsilon(0.01 / want[k]));
    }
}

TEST_CASE("T-VDM-4: the facing decides (at_rocket at an Ardent from east, west and north)") {
    struct Case {
        Vec2 from;
        bool penetrates;
    };
    for (const Case c : {Case{{100, 0}, false}, Case{{-100, 0}, true}, Case{{0, 100}, true}}) {
        CAPTURE(c.from.x);
        CAPTURE(c.from.y);
        Plain p; // outcomes off
        const std::uint32_t tank = p.spawn(0, kAt, AdcMbt, kEast);
        const std::uint32_t shooter = p.spawn(1, kAt + c.from, Rocket);
        Counts n;
        for (int guard = 0; n.shots < 400 && guard < 2000; ++guard) {
            p.w.step();
            count(p.w, tank, n);
        }
        REQUIRE(n.shots == 400);
        CHECK(n.hits > 100); // p = 0.433
        CHECK(n.hits < 250);
        CHECK(n.pairedOk);
        if (c.penetrates) {
            CHECK(n.pens == n.hits);
        } else {
            CHECK(n.pens == 0);
            CHECK(n.bounces == n.hits);
        }
        CHECK(p.w.soldierHeading(tank) == kEast); // stationary: the facing never moved
        (void)shooter;
    }
}

TEST_CASE("T-VDM-5: penetration rate at m = 0 is 0.25, and 1 from the side") {
    for (const bool sideOn : {false, true}) {
        CAPTURE(sideOn);
        Plain p; // outcomes off
        const std::uint32_t tank = p.spawn(0, kAt, AdcMbt, sideOn ? kNorth : kEast);
        p.spawn(1, kAt + Vec2{10, 0}, Gun125);
        Counts n;
        for (int guard = 0; n.hits < 4000 && guard < 20000; ++guard) {
            p.w.step();
            count(p.w, tank, n);
        }
        REQUIRE(n.hits >= 4000);
        CHECK(n.pairedOk);
        CHECK(n.bounces + n.pens == n.hits);
        if (sideOn)
            CHECK(n.pens == n.hits);
        else
            CHECK(double(n.pens) / n.hits == doctest::Approx(0.25).epsilon(0.02 / 0.25));
    }
}

TEST_CASE("T-VDM-7: outcome effects (mobility, firepower, shaken, knocked_out, brewed_up)") {
    SUBCASE("mobility: stops at once, never moves or turns again, and Move is dropped") {
        Plain p(VehicleOutcome::Mobility);
        const std::uint32_t tank = p.spawn(0, kAt, AdcMbt, kNorth);
        p.order(0, CommandType::Move, 0, kAt + Vec2{0, 20000});
        for (int k = 0; k < 300; ++k)
            p.w.step();
        REQUIRE(p.w.soldierSpeed(tank) > 13); // full speed (48 km/h = 13.3 m/s)
        const Vec2 at = p.w.soldierPosition(tank);
        const std::uint32_t shooter = p.spawn(1, at + Vec2{100, 0}, Gun120);
        Counts n;
        int firstPen = -1;
        for (int guard = 0; n.pens < 2 && guard < 3000; ++guard) {
            p.w.step();
            const int before = n.pens;
            count(p.w, tank, n);
            if (before == 0 && n.pens == 1) {
                firstPen = static_cast<int>(p.w.tick()) - 1;
                CHECK(p.w.soldierSpeed(tank) == 0); // on the tick of the first Penetration
                CHECK(p.w.soldierImmobilised(tank));
                CHECK_FALSE(p.w.squads()[0].moving); // its move ends with it
            }
        }
        REQUIRE(firstPen >= 0);
        REQUIRE(n.pens == 2);
        CHECK(n.mobility == 1); // a second mobility does nothing more
        WorldTestAccess::setWeapon(p.w, shooter, kNoWeapon);
        const Vec2 pos = p.w.soldierPosition(tank), head = p.w.soldierHeading(tank);
        p.order(0, CommandType::Move, 0, kAt + Vec2{0, -5000});
        p.w.step();
        bool dropped = false;
        for (const auto& e : p.w.events())
            dropped = dropped || (e.type == CombatEventType::OrderDropped && e.squad == 0 &&
                                  e.order == CommandType::Move);
        CHECK(dropped);
        for (const CommandType t : {CommandType::FallBack, CommandType::Face}) {
            p.order(0, t, 0, kAt + Vec2{500, 0});
            p.w.step();
            bool d = false;
            for (const auto& e : p.w.events())
                d = d || (e.type == CombatEventType::OrderDropped && e.order == t);
            CHECK(d);
        }
        for (int k = 0; k < 400; ++k)
            p.w.step();
        CHECK(p.w.soldierPosition(tank) == pos);
        CHECK(p.w.soldierHeading(tank) == head);
        CHECK(p.w.soldierSpeed(tank) == 0);
    }
    SUBCASE("firepower: no Shot from it after the penetration tick") {
        Plain p(VehicleOutcome::Firepower);
        const std::uint32_t tank = p.spawn(0, kAt, Tank120, kNorth);
        p.spawn(1, kAt + Vec2{-50, 0}, Dummy); // its target, nearer than the shooter
        int before = 0;
        for (int guard = 0; before == 0 && guard < 400; ++guard) {
            p.w.step();
            before += countShotsBy(p.w, tank);
        }
        REQUIRE(before > 0); // it was firing
        const std::uint32_t shooter = p.spawn(1, kAt + Vec2{100, 0}, Gun120);
        int guard = 0;
        while (!penetratedThisTick(p.w, tank) && guard++ < 3000)
            p.w.step();
        REQUIRE(penetratedThisTick(p.w, tank));
        CHECK(p.w.soldierDisarmed(tank));
        CHECK(p.w.soldierTarget(tank) == kNoTarget);
        WorldTestAccess::setWeapon(p.w, shooter, kNoWeapon);
        int after = 0;
        for (int k = 0; k < 400; ++k) {
            p.w.step();
            after += countShotsBy(p.w, tank);
        }
        CHECK(after == 0);
        CHECK(p.w.soldierAlive(tank)); // it can still be shot, spot and move
    }
    SUBCASE("shaken: shots 16 ticks apart until shakenUntil, then 8 again") {
        Plain p(VehicleOutcome::Shaken);
        const std::uint32_t tank = p.spawn(0, kAt, TankHmg, kNorth);
        p.spawn(1, kAt + Vec2{-50, 0}, Dummy);
        const std::uint32_t shooter = p.spawn(1, kAt + Vec2{100, 0}, Gun120);
        int guard = 0;
        while (!penetratedThisTick(p.w, tank) && guard++ < 3000)
            p.w.step();
        REQUIRE(penetratedThisTick(p.w, tank));
        const Tick pen = p.w.tick() - 1;
        CHECK(p.w.soldierShakenUntil(tank) == pen + 200);
        WorldTestAccess::setWeapon(p.w, shooter, kNoWeapon);
        std::vector<Tick> shots;
        for (int k = 0; k < 400; ++k) {
            const Tick t = p.w.tick();
            p.w.step();
            if (countShotsBy(p.w, tank) > 0) shots.push_back(t);
        }
        REQUIRE(shots.size() > 20);
        int slow = 0, fast = 0;
        for (std::size_t k = 1; k < shots.size(); ++k) {
            const Tick gap = shots[k] - shots[k - 1];
            CAPTURE(shots[k - 1]);
            if (shots[k - 1] < pen + 200) {
                CHECK(gap == 16);
                ++slow;
            } else {
                CHECK(gap == 8);
                ++fast;
            }
        }
        CHECK(slow > 5);
        CHECK(fast > 5);
    }
    for (const VehicleOutcome fate : {VehicleOutcome::KnockedOut, VehicleOutcome::BrewedUp}) {
        CAPTURE(static_cast<int>(fate));
        Plain p(fate);
        const std::uint32_t tank = p.spawn(0, kAt, AdcMbt, kNorth);
        p.spawn(1, kAt + Vec2{100, 0}, Gun120);
        Counts n;
        for (int guard = 0; n.pens == 0 && guard < 3000; ++guard) {
            p.w.step();
            count(p.w, tank, n);
        }
        REQUIRE(n.pens == 1);
        CHECK(n.kills == 1);
        CHECK(n.knockedOut == (fate == VehicleOutcome::KnockedOut ? 1 : 0));
        CHECK(n.brewedUp == (fate == VehicleOutcome::BrewedUp ? 1 : 0));
        CHECK_FALSE(p.w.soldierAlive(tank)); // hp 1,000,000: the outcome, not hp, killed it
    }
}

TEST_CASE("hp running out on an armoured target is a knock-out (8.5 step 1)") {
    Plain p; // outcomes off
    const std::uint32_t tank = p.spawn(0, kAt, AdcMbt, kNorth);
    WorldTestAccess::setHp(p.w, tank, 9); // one cannon_120 penetration (damage 9)
    p.spawn(1, kAt + Vec2{100, 0}, Gun120);
    Counts n;
    for (int guard = 0; n.pens == 0 && guard < 3000; ++guard) {
        p.w.step();
        count(p.w, tank, n);
    }
    REQUIRE(n.pens == 1);
    CHECK(n.kills == 1);
    CHECK(n.knockedOut == 1);
    CHECK_FALSE(p.w.soldierAlive(tank));
}

TEST_CASE("T-VDM-9: a heavy bounce shakes; a light one does not") {
    for (const bool heavy : {true, false}) {
        CAPTURE(heavy);
        Plain p(std::nullopt); // the repository's outcomes (nothing penetrates the front here)
        const std::uint32_t tank = p.spawn(0, kAt, AdcMbt, kEast);
        p.spawn(1, kAt + Vec2{heavy ? 100.0f : 50.0f, 0}, heavy ? Rocket : Hmg);
        Counts n;
        for (int guard = 0; n.hits < 5 && guard < 5000; ++guard) {
            p.w.step();
            count(p.w, tank, n);
        }
        REQUIRE(n.hits >= 5);
        CHECK(n.bounces == n.hits);
        CHECK(n.pens == 0);
        if (heavy) {
            CHECK(n.shaken > 0);
            CHECK(p.w.soldierShakenUntil(tank) > 0);
        } else {
            CHECK(n.shaken == 0);
            CHECK(p.w.soldierShakenUntil(tank) == 0);
        }
    }
}

TEST_CASE("T-VDM-10: top attack strikes the roof whatever the facing") {
    for (const bool topAttack : {true, false}) {
        CAPTURE(topAttack);
        Plain p(VehicleOutcome::NoEffect, topAttack);
        const std::uint32_t tank = p.spawn(0, kAt, TopMbt, kEast); // front 99, top 0
        p.spawn(1, kAt + Vec2{200, 0}, Atgm);                      // from the front
        Counts n;
        for (int guard = 0; n.hits < 50 && guard < 2000; ++guard) {
            p.w.step();
            count(p.w, tank, n);
        }
        REQUIRE(n.hits >= 50);
        CHECK(n.pens == (topAttack ? n.hits : 0)); // pen 28 vs top 0 (m = 28) or front 99
    }
}

// T-VDM-11, as ruled by the lead (#149): vehicle_damage joins DataTables::contentHash like every rules block,
// so the --data reference hashes all move through the replay's dataHash; "infantry untouched" is shown here
// as identical behaviour. An infantry-only armed fight (the reference scenario's rifle-role units, no
// vehicles) steps identically -- same events, Rng state, positions and hp every tick -- with vehicle damage
// loaded, with other vehicle_damage numbers, and with the block switched off (the built armour step). The
// reference hash itself is checked by the PR's ablation (the block dropped from contentHash gives the old
// armed hash).
TEST_CASE("T-VDM-11: an infantry-only fight is untouched by vehicle damage") {
    static const DataLoadResult repo = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(repo.ok());
    auto other = std::make_unique<DataTables>(repo.tables);
    VehicleDamageRules& o = other->combat->vehicleDamage;
    o.penBand = 1;
    o.shakeMinDamage = 0;
    o.shakenAccMult = Scalar(0.1);
    o.shakenCooldownMult = 5;
    for (auto& row : o.outcomes) {
        row.fill(0);
        row[static_cast<std::size_t>(VehicleOutcome::BrewedUp)] = 100;
    }
    auto off = std::make_unique<DataTables>(repo.tables);
    off->combat->vehicleDamage.enabled = false;
    const ReferenceScenario sc{.seed = 1, .squads = 60, .ticks = 600, .mapSizeM = 600, .data = &repo.tables};
    const auto run = [&](const DataTables& t) {
        World w(WorldConfig{.seed = sc.seed, .data = &t});
        ReferenceScenario s = sc;
        s.data = &t;
        submitReferenceScenario(w, s);
        return w;
    };
    World a = run(repo.tables), b = run(*other), c = run(*off);
    int shots = 0, kills = 0;
    for (Tick k = 0; k < sc.ticks; ++k) {
        a.step();
        b.step();
        c.step();
        for (const World* x : {&b, &c}) {
            REQUIRE(x->events().size() == a.events().size());
            for (std::size_t e = 0; e < a.events().size(); ++e) {
                REQUIRE(x->events()[e].type == a.events()[e].type);
                REQUIRE(x->events()[e].shooter == a.events()[e].shooter);
                REQUIRE(x->events()[e].target == a.events()[e].target);
            }
            const Rng ra = WorldTestAccess::rng(a), rx = WorldTestAccess::rng(*x);
            for (int q = 0; q < 4; ++q)
                REQUIRE(ra.state()[q] == rx.state()[q]);
        }
        for (const auto& e : a.events()) {
            shots += e.type == CombatEventType::Shot ? 1 : 0;
            kills += e.type == CombatEventType::Kill ? 1 : 0;
        }
    }
    for (std::uint32_t i = 0; i < a.soldierCount(); ++i) {
        REQUIRE_FALSE(a.soldierIsVehicle(i)); // infantry only
        CHECK(b.soldierPosition(i) == a.soldierPosition(i));
        CHECK(c.soldierPosition(i) == a.soldierPosition(i));
        CHECK(b.soldierHp(i) == a.soldierHp(i));
        CHECK(c.soldierHp(i) == a.soldierHp(i));
    }
    CHECK(shots > 100); // it is a fight
    CHECK(kills > 0);
}

TEST_CASE("vehicle damage state is hashed (in the drives_ block) and survives a snapshot") {
    Plain p;
    const std::uint32_t tank = p.spawn(0, kAt, AdcMbt, kNorth);
    const std::uint32_t man = p.spawn(1, kAt + Vec2{3000, 0}, Dummy);
    (void)man;
    const std::uint64_t clean = p.w.stateHash();
    WorldTestAccess::setVehicleDamage(p.w, tank, true, false, 0);
    const std::uint64_t imm = p.w.stateHash();
    WorldTestAccess::setVehicleDamage(p.w, tank, false, true, 0);
    const std::uint64_t dis = p.w.stateHash();
    WorldTestAccess::setVehicleDamage(p.w, tank, false, false, p.w.tick() + 50);
    const std::uint64_t sh = p.w.stateHash();
    CHECK(clean != imm);
    CHECK(clean != dis);
    CHECK(clean != sh);
    CHECK(imm != dis);
    WorldTestAccess::setVehicleDamage(p.w, tank, true, true, p.w.tick() + 50);
    const std::vector<std::uint8_t> blob = p.w.saveSnapshot();
    std::optional<World> loaded = World::loadSnapshot(blob, WorldConfig{.seed = 1, .data = p.tables.get()});
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == p.w.stateHash());
    CHECK(loaded->soldierImmobilised(tank));
    CHECK(loaded->soldierDisarmed(tank));
    CHECK(loaded->soldierShakenUntil(tank) == p.w.tick() + 50);
    for (int k = 0; k < 100; ++k) {
        p.w.step();
        loaded->step();
        REQUIRE(loaded->stateHash() == p.w.stateHash());
    }
}

TEST_CASE("a rules variant is a deep copy: the shared tables keep the repository's numbers") {
    const VehicleDamageRules before = repoTables().combat->vehicleDamage;
    {
        const auto variant = tablesWith(VehicleOutcome::BrewedUp, false);
        CHECK(variant->combat->vehicleDamage.outcomes[ArmourFront][5] == 100);
        CHECK(variant->combat->vehicleDamage.topAttackWeapons.empty());
    }
    const VehicleDamageRules& after = repoTables().combat->vehicleDamage;
    CHECK(after.outcomes == before.outcomes);
    CHECK(after.outcomes[ArmourFront][0] == 15); // combat_rules.json front no_effect
    CHECK(after.topAttackWeapons == before.topAttackWeapons);
    CHECK_FALSE(after.topAttackWeapons.empty());
}

// The loader's own checks on vehicle_damage (data.cpp; the schema and validate.py check the same ranges
// before data reaches the sim). Each case edits one value of the repository file and expects its error.
TEST_CASE("vehicle_damage loader: the repository block loads, and bad values are rejected") {
    const std::string repo = repoCombatRules();
    {
        DataLoadResult ok;
        parseCombatRulesJson(repo, "combat_rules.json", ok);
        REQUIRE(ok.ok());
        const VehicleDamageRules& vd = ok.tables.combat->vehicleDamage;
        CHECK(vd.enabled);
        CHECK(vd.penBand == 3);
        CHECK(vd.shakeMinDamage == 6);
        CHECK(vd.crew[static_cast<std::size_t>(UnitClass::Mbt)] == 4);
        CHECK(vd.crew[static_cast<std::size_t>(UnitClass::Infantry)] == 0); // not armoured
        CHECK(vd.armoured(UnitClass::Truck));
        CHECK_FALSE(vd.armoured(UnitClass::Helicopter));
    }
    // Edits address keys, not text, so reformatting or retuning combat_rules.json does not break them: the
    // file is minified (whitespace outside strings dropped), `path` is a chain of keys searched in order from
    // the start of the vehicle_damage block, and the edit replaces the value after the last key (or, for
    // Rename, the key itself; for Insert, it adds a member at the start of that object).
    std::string mini;
    bool inString = false;
    for (std::size_t k = 0; k < repo.size(); ++k) {
        const char ch = repo[k];
        if (inString) {
            mini += ch;
            if (ch == '\\' && k + 1 < repo.size())
                mini += repo[++k];
            else if (ch == '"')
                inString = false;
        } else if (ch == '"') {
            inString = true;
            mini += ch;
        } else if (ch != ' ' && ch != '\n' && ch != '\r' && ch != '\t') {
            mini += ch;
        }
    }
    enum class Edit { Value, Rename, Insert };
    struct Case {
        std::vector<std::string> path;
        Edit edit;
        const char* to;
        const char* error; // substring of the expected error
    };
    const Case cases[] = {
        {{"front_half_arc_deg"}, Edit::Value, "95", "front_half_arc_deg: must be between 10 and 90"},
        {{"rear_half_arc_deg"}, Edit::Value, "5", "rear_half_arc_deg: must be between 10 and 90"},
        {{"pen_band"}, Edit::Value, "0", "pen_band: must be between 1 and 10"},
        {{"shaken", "duration_s"}, Edit::Value, "0", "shaken.duration_s: must be greater than 0"},
        {{"shaken", "cooldown_mult"}, Edit::Value, "0.5", "shaken.cooldown_mult: must be between 1 and 10"},
        {{"outcomes", "front", "no_effect"},
         Edit::Value,
         "-1",
         "outcomes.front.no_effect: must be between 0"},
        {{"outcomes", "side", "brewed_up"}, Edit::Value, "0", "outcomes.side: weights must sum to 100"},
        {{"outcomes", "top"}, Edit::Insert, "\"stunned\":0,", "outcomes.top: unknown entry 'stunned'"},
        {{"crew", "mbt"}, Edit::Value, "0", "crew.mbt: must be between 1 and 20"},
        {{"crew", "mbt"}, Edit::Rename, "\"tank\":", "vehicle_damage.crew: unknown class 'tank'"},
        {{"top_attack_weapons"}, Edit::Value, "[7]", "top_attack_weapons: must be an array of weapon ids"},
    };
    for (const Case& c : cases) {
        CAPTURE(c.to);
        CAPTURE(c.path.back());
        std::string text = mini;
        std::size_t at = text.find("\"vehicle_damage\":");
        REQUIRE(at != std::string::npos);
        // End of the vehicle_damage object (brace-matched, strings skipped), so a key missing from the
        // block can't match a same-named key in a later block.
        const std::size_t open = at + 17;
        REQUIRE(text[open] == '{');
        std::size_t blockEnd = std::string::npos;
        int depth = 0;
        bool inString = false;
        for (std::size_t k = open; k < text.size() && blockEnd == std::string::npos; ++k) {
            const char ch = text[k];
            if (inString) {
                if (ch == '\\')
                    ++k;
                else if (ch == '"')
                    inString = false;
            } else if (ch == '"') {
                inString = true;
            } else if (ch == '{') {
                ++depth;
            } else if (ch == '}' && --depth == 0) {
                blockEnd = k;
            }
        }
        REQUIRE(blockEnd != std::string::npos);
        std::size_t keyAt = at;
        for (const std::string& key : c.path) {
            keyAt = text.find("\"" + key + "\":", at);
            REQUIRE(keyAt < blockEnd);
            at = keyAt + key.size() + 3; // the first character of the value
        }
        if (c.edit == Edit::Rename) {
            text.replace(keyAt, at - keyAt, c.to);
        } else if (c.edit == Edit::Insert) {
            REQUIRE(text[at] == '{');
            text.insert(at + 1, c.to);
        } else {
            const std::size_t close = text[at] == '[' ? text.find(']', at) : text.find_first_of(",}", at);
            REQUIRE(close <= blockEnd);
            const std::size_t end = text[at] == '[' ? close + 1 : close;
            text.replace(at, end - at, c.to);
        }
        DataLoadResult r;
        parseCombatRulesJson(text, "combat_rules.json", r);
        bool found = false;
        for (const auto& e : r.errors)
            found = found || e.find(c.error) != std::string::npos;
        CHECK_MESSAGE(found, "expected an error containing: " << c.error);
    }
}
