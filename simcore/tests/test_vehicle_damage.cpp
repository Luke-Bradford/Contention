// Vehicle damage by facing and subsystem (#149; docs/design/vehicles.md 8) and crew bail-out (#150, 8.6).
// T-VDM-1..11 are the design's acceptance tests (8.9). The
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
#include <tuple>
#include <type_traits>
#include <utility>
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
    "atgm_light,LT-2 light ATGM,atgm,2500,1200,0.85,0.75,8,0,28,8\n"      // 4: rof 1200 (test)
    "rifle_556,AR-5 assault rifle,small_arms,400,60,0.35,0.08,1,0,0,1\n"; // 5: as data/weapons.csv

enum : std::uint32_t { kAtRocket, kCannon125, kCannon120, kHmg, kAtgmLight, kRifle };

// adc_mbt's armour (24/8/4/2) on every MBT row but TopMbt (front 99, top 0: T-VDM-10).
const char* kUnits = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                     "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
                     "adc_mbt,adc,Ardent,mbt,mbt,1,1000000,68,48,24,8,4,2,,760,x,tracked\n"      // 0: unarmed
                     "rocket,adc,Rocket,infantry,at,1,1000000,6,5,0,0,0,0,at_rocket,1,x,foot\n"  // 1
                     "gun125,adc,Gun125,infantry,at,1,1000000,6,5,0,0,0,0,cannon_125,1,x,foot\n" // 2
                     "gun120,adc,Gun120,infantry,at,1,1000000,6,5,0,0,0,0,cannon_120,1,x,foot\n" // 3
                     "hmg,adc,Hmg,infantry,mg,1,1000000,6,5,0,0,0,0,hmg_127,1,x,foot\n"          // 4
                     "atgm,adc,Atgm,infantry,at,1,1000000,6,5,0,0,0,0,atgm_light,1,x,foot\n"     // 5
                     "tank120,adc,Ardent,mbt,mbt,1,1000000,68,48,24,8,4,2,cannon_120,1,x,tracked\n" // 6
                     "tankhmg,adc,Ardent,mbt,mbt,1,1000000,68,48,24,8,4,2,hmg_127,1,x,tracked\n"    // 7
                     "topmbt,adc,Top,mbt,mbt,1,1000000,68,48,99,8,4,0,,1,x,tracked\n"               // 8
                     "dummy,adc,Dummy,infantry,rifle,1,1000000,6,5,0,0,0,0,,1,x,foot\n"             // 9
                     // 10: the crew row as data/units.csv (8.6); 11: adc_ifv's hp and armour, unarmed;
                     // 12: a vehicle of a faction with no crew row in these tables.
                     "adc_vehicle_crew,adc,Vehicle Crew,infantry,crew,4,1,6,5,0,0,0,0,rifle_556,0,x,foot\n"
                     "adc_ifv,adc,Warden,ifv,ifv,1,8,65,45,8,4,3,2,,440,x,tracked\n"
                     "edp_mbt,edp,Kordan,mbt,mbt,1,1000000,60,42,20,7,3,2,,1,x,tracked\n";

enum : std::uint32_t {
    AdcMbt,
    Rocket,
    Gun125,
    Gun120,
    Hmg,
    Atgm,
    Tank120,
    TankHmg,
    TopMbt,
    Dummy,
    AdcCrew,
    AdcIfv,
    EdpMbt
};

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

const DataTables& repoTables() {
    static const DataLoadResult r = [] {
        DataLoadResult out;
        parseTestFormations(out);
        parseWeaponsCsv(kWeapons, "w", out);
        parseUnitsCsv(kUnits, "u", out);
        parseTestMobility(out);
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

// tablesWith(outcome) and the two bail_survive chances (8.6).
std::unique_ptr<DataTables> bailTables(VehicleOutcome outcome, Scalar knockedOut, Scalar brewedUp) {
    auto t = tablesWith(outcome);
    t->combat->vehicleDamage.bailSurviveKnockedOut = knockedOut;
    t->combat->vehicleDamage.bailSurviveBrewedUp = brewedUp;
    return t;
}

// An open plain with no grid (8.9).
struct Plain {
    std::unique_ptr<DataTables> tables;
    World w;
    explicit Plain(std::optional<VehicleOutcome> outcome = VehicleOutcome::NoEffect, bool topAttack = true,
                   std::uint64_t seed = 1)
        : tables(tablesWith(outcome, topAttack)), w(WorldConfig{.seed = seed, .data = tables.get()}) {}
    explicit Plain(std::unique_ptr<DataTables> t)
        : tables(std::move(t)), w(WorldConfig{.seed = 1, .data = tables.get()}) {}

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

// This step's events of `type` about vehicle `target`, as indices into events().
std::vector<std::size_t> eventsAbout(const World& w, CombatEventType type, std::uint32_t target) {
    std::vector<std::size_t> at;
    for (std::size_t k = 0; k < w.events().size(); ++k)
        if (w.events()[k].type == type && w.events()[k].target == target) at.push_back(k);
    return at;
}

// Steps until `target` is penetrated (at most 3,000 ticks); false if it never was.
bool stepToPenetration(World& w, std::uint32_t target) {
    for (int guard = 0; guard < 3000; ++guard) {
        w.step();
        if (penetratedThisTick(w, target)) return true;
    }
    return false;
}

bool sameRng(const World& a, const World& b) {
    const Rng ra = WorldTestAccess::rng(a), rb = WorldTestAccess::rng(b);
    for (int k = 0; k < 4; ++k)
        if (ra.state()[k] != rb.state()[k]) return false;
    return true;
}

// The squad's members are exactly soldiers first .. first + n - 1, alive, each a crew-row soldier of
// `owner` (the row's hp and its one weapon).
void checkCrewSquad(const World& w, std::uint32_t squad, std::uint32_t first, std::uint32_t n,
                    PlayerId owner) {
    REQUIRE(squad < w.squads().size());
    const Squad& s = w.squads()[squad];
    CHECK(s.owner == owner);
    REQUIRE(s.members.size() == n);
    for (std::uint32_t k = 0; k < n; ++k) {
        const std::uint32_t m = s.members[k];
        CHECK(m == first + k);
        CHECK(w.soldierAlive(m));
        CHECK(w.soldierOwner(m) == owner);
        CHECK(w.soldierSquad(m) == squad);
        CHECK(w.soldierUnitType(m) == AdcCrew);
        CHECK(w.soldierHp(m) == 1);
        CHECK(w.soldierWeapon(m) == kRifle);
    }
}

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

// 8.6 with the killer known. The other fate's chance is the opposite one, so reading the wrong key fails;
// a spotted enemy stands nearer than the killer, to the north, so orders.md 6's own threat rule (nearest
// spotted enemy) would send the crew south: the killer's position must decide.
TEST_CASE("T-VDM-7: a knocked-out or brewed-up Ardent's crew of 4 bails out as a squad and falls back "
          "from the killer; with bail_survive 0 the crew is lost") {
    for (const VehicleOutcome fate : {VehicleOutcome::KnockedOut, VehicleOutcome::BrewedUp})
        for (const Scalar survive : {Scalar(1), Scalar(0)}) {
            CAPTURE(static_cast<int>(fate));
            CAPTURE(survive);
            const bool ko = fate == VehicleOutcome::KnockedOut;
            Plain p(bailTables(fate, ko ? survive : 1 - survive, ko ? 1 - survive : survive));
            const std::uint32_t tank = p.spawn(0, kAt, AdcMbt, kNorth);
            const std::uint32_t shooter = p.spawn(1, kAt + Vec2{100, 0}, Gun120);
            const std::uint32_t near = p.spawn(1, kAt + Vec2{0, 30}, Dummy);
            const auto squadsBefore = static_cast<std::uint32_t>(p.w.squads().size());
            const auto soldiersBefore = static_cast<std::uint32_t>(p.w.soldierCount());
            REQUIRE(stepToPenetration(p.w, tank));
            CHECK(p.w.spottedBy(0, near));
            const auto kill = eventsAbout(p.w, CombatEventType::Kill, tank);
            const auto damaged = eventsAbout(p.w, CombatEventType::VehicleDamaged, tank);
            const auto bailed = eventsAbout(p.w, CombatEventType::CrewBailed, tank);
            REQUIRE(kill.size() == 1);
            REQUIRE(damaged.size() == 1);
            REQUIRE(bailed.size() == 1);
            CHECK(kill[0] < damaged[0]);
            CHECK(damaged[0] < bailed[0]);
            CHECK(p.w.events()[damaged[0]].outcome == fate);
            const CombatEvent bail = p.w.events()[bailed[0]];
            if (survive == 0) {
                CHECK(bail.survived == 0);
                CHECK(bail.squad == kNoSquad);
                CHECK(p.w.squads().size() == squadsBefore);
                CHECK(p.w.soldierCount() == soldiersBefore);
                continue;
            }
            CHECK(bail.survived == 4); // crew.mbt
            CHECK(bail.squad == squadsBefore);
            REQUIRE(p.w.squads().size() == squadsBefore + 1);
            REQUIRE(p.w.soldierCount() == soldiersBefore + 4);
            checkCrewSquad(p.w, bail.squad, soldiersBefore, 4, 0);
            // All spawned on the vehicle's position; the squad moved in this tick's movement step (8.6 item
            // 2), so each man is within one tick's run of it, not metres away in a formation.
            for (std::uint32_t m = soldiersBefore; m < soldiersBefore + 4; ++m)
                CHECK(length(p.w.soldierPosition(m) - kAt) < Scalar(0.5));
            const Scalar fallbackM = p.tables->combat->suppression.fallbackM;
            const Vec2 west = kAt + Vec2{-fallbackM, 0}; // directly away from the shooter
            {
                const Squad& s = p.w.squads()[bail.squad];
                CHECK(s.fallingBack);
                CHECK(s.moving);
                CHECK(s.pace == MovePace::Fast);
                CHECK(length(s.destination - west) < Scalar(0.001));
            }
            WorldTestAccess::setWeapon(p.w, shooter, kNoWeapon); // quiet while they run
            for (int guard = 0; p.w.squads()[bail.squad].moving && guard < 3000; ++guard)
                p.w.step();
            REQUIRE_FALSE(p.w.squads()[bail.squad].moving);
            CHECK_FALSE(p.w.squads()[bail.squad].fallingBack);
            CHECK(length(p.w.soldierPosition(p.w.squads()[bail.squad].leader) - west) < Scalar(1));
        }
}

TEST_CASE("T-VDM-8: hp running out is a knock-out: cannon_120 at an adc_ifv (hp 8) gives a crew squad of 3") {
    // Outcomes off; the brewed_up chance is 0, so a death read as brewed_up would lose the crew.
    Plain p(bailTables(VehicleOutcome::NoEffect, 1, 0));
    // The vehicle is player 1's here (player 0's in the other cases): the crew is its owner's.
    const std::uint32_t ifv = p.spawn(1, kAt, AdcIfv, kNorth);
    p.spawn(0, kAt + Vec2{100, 0}, Gun120);
    const auto squadsBefore = static_cast<std::uint32_t>(p.w.squads().size());
    const auto soldiersBefore = static_cast<std::uint32_t>(p.w.soldierCount());
    REQUIRE(stepToPenetration(p.w, ifv));
    CHECK(eventsAbout(p.w, CombatEventType::Kill, ifv).size() == 1);
    const auto damaged = eventsAbout(p.w, CombatEventType::VehicleDamaged, ifv);
    REQUIRE(damaged.size() == 1);
    CHECK(p.w.events()[damaged[0]].outcome == VehicleOutcome::KnockedOut);
    const auto bailed = eventsAbout(p.w, CombatEventType::CrewBailed, ifv);
    REQUIRE(bailed.size() == 1);
    CHECK(p.w.events()[bailed[0]].survived == 3); // crew.ifv
    CHECK(p.w.events()[bailed[0]].squad == squadsBefore);
    REQUIRE(p.w.soldierCount() == soldiersBefore + 3);
    checkCrewSquad(p.w, squadsBefore, soldiersBefore, 3, 1);
}

// 8.6 item 1: n = crew[class] draws whatever the chance, and the spawn itself draws nothing (no jitter), so
// two worlds that differ only in bail_survive leave the tick with the same RNG state. One draw fewer (crew
// 3) leaves another state, so the equality is not vacuous.
TEST_CASE("crew bail-out draws crew[class] times whatever the chance, and the spawn draws nothing") {
    const auto run = [](Scalar survive, std::int32_t crew) {
        auto t = bailTables(VehicleOutcome::KnockedOut, survive, survive);
        t->combat->vehicleDamage.crew[static_cast<std::size_t>(UnitClass::Mbt)] = crew;
        auto p = std::make_unique<Plain>(std::move(t));
        const std::uint32_t tank = p->spawn(0, kAt, AdcMbt, kNorth);
        p->spawn(1, kAt + Vec2{100, 0}, Gun120);
        REQUIRE(stepToPenetration(p->w, tank));
        return p;
    };
    const auto all = run(1, 4), none = run(0, 4), three = run(1, 3);
    CHECK(all->w.tick() == none->w.tick());
    CHECK(all->w.soldierCount() == none->w.soldierCount() + 4);
    CHECK(sameRng(all->w, none->w));
    CHECK(three->w.tick() == all->w.tick());
    CHECK(three->w.soldierCount() == none->w.soldierCount() + 3);
    CHECK_FALSE(sameRng(three->w, all->w));
}

// #96: a bail-out is the one spawn no command asks for, so it keeps world.h's cap itself: with room for
// three, a crew of four has no survivors (not three), the event says so, and the draws still happen.
TEST_CASE("crew bail-out #96: a crew that would pass kMaxSoldiers has no survivors; one that fits gets out") {
    // A tank of player 0 with `room` free soldier places left in the World (filler squads of its own side,
    // 500 m away), knocked out with no killer; every crewman survives with chance `survive`.
    const auto run = [](std::uint32_t room, Scalar survive) {
        auto p = std::make_unique<Plain>(bailTables(VehicleOutcome::NoEffect, survive, survive));
        const std::uint32_t tank = p->spawn(0, kAt, AdcMbt, kNorth);
        fillToSoldiers(p->w, kMaxSoldiers - room, 0, kAt + Vec2{0, 500});
        REQUIRE(p->w.soldierCount() == kMaxSoldiers - room);
        WorldTestAccess::markVehicle(p->w, tank, VehicleOutcome::KnockedOut);
        p->w.step();
        const auto bailed = eventsAbout(p->w, CombatEventType::CrewBailed, tank);
        REQUIRE(bailed.size() == 1);
        const CombatEvent event = p->w.events()[bailed[0]];
        return std::pair{std::move(p), event};
    };
    const auto [full, fullEvent] = run(3, 1);
    CHECK(full->w.soldierCount() == kMaxSoldiers - 3);
    CHECK(fullEvent.survived == 0);
    CHECK(fullEvent.squad == kNoSquad);
    const auto [fits, fitsEvent] = run(4, 1);
    CHECK(fits->w.soldierCount() == kMaxSoldiers);
    CHECK(fitsEvent.survived == 4);
    CHECK(fitsEvent.squad == fits->w.squads().size() - 1);
    // The four draws happened in the full World too: it ends with the RNG of the same run where nobody
    // survives by chance (the state hashes differ only through the tables' content hash).
    const auto [none, noneEvent] = run(3, 0);
    CHECK(noneEvent.survived == 0);
    CHECK(none->w.soldierCount() == full->w.soldierCount());
    CHECK(sameRng(full->w, none->w));
}

// The same at the other cap (PR #522 review): the crew would be one squad too many, whatever room there is
// for soldiers; with one squad index left it gets out.
TEST_CASE("crew bail-out #96: a crew squad that would pass kMaxSquads has no survivors") {
    const auto run = [](std::uint32_t squadsLeft) {
        auto p = std::make_unique<Plain>(bailTables(VehicleOutcome::NoEffect, 1, 1));
        const std::uint32_t tank = p->spawn(0, kAt, AdcMbt, kNorth);
        while (p->w.squads().size() + squadsLeft < kMaxSquads) {
            for (std::size_t k = p->w.squads().size() + squadsLeft; k < kMaxSquads; ++k)
                p->w.submit(
                    {.tick = p->w.tick(), .type = CommandType::SpawnSquad, .target = kAt, .count = 0});
            p->w.step();
        }
        REQUIRE(p->w.squads().size() == kMaxSquads - squadsLeft);
        const std::size_t soldiers = p->w.soldierCount();
        WorldTestAccess::markVehicle(p->w, tank, VehicleOutcome::KnockedOut);
        p->w.step();
        const auto bailed = eventsAbout(p->w, CombatEventType::CrewBailed, tank);
        REQUIRE(bailed.size() == 1);
        const CombatEvent event = p->w.events()[bailed[0]];
        return std::tuple{std::move(p), event, soldiers};
    };
    const auto [full, fullEvent, fullBefore] = run(0);
    CHECK(fullEvent.survived == 0);
    CHECK(fullEvent.squad == kNoSquad);
    CHECK(full->w.squads().size() == kMaxSquads);
    CHECK(full->w.soldierCount() == fullBefore);
    const auto [fits, fitsEvent, fitsBefore] = run(1);
    CHECK(fitsEvent.survived == 4);
    CHECK(fitsEvent.squad == kMaxSquads - 1);
    CHECK(fits->w.squads().size() == kMaxSquads);
    CHECK(fits->w.soldierCount() == fitsBefore + 4);
}

// 8.6: bail-outs run in vehicle index order after the apply loop, whatever order the marks came in; with no
// killer, orders.md 6's own threat rules pick the run (the nearest spotted enemy). A faction with no crew
// row has no crew squad. The new squads are ordinary state: hashed, and they survive a snapshot.
TEST_CASE("crew bail-outs come in vehicle index order; with no killer the crew runs from the nearest "
          "spotted enemy; a faction without a crew unit loses its crew") {
    Plain p(bailTables(VehicleOutcome::NoEffect, 1, 1));
    const std::uint32_t a = p.spawn(0, kAt, AdcMbt, kNorth);
    const std::uint32_t b = p.spawn(0, kAt + Vec2{0, 200}, AdcIfv, kNorth);
    const std::uint32_t c = p.spawn(0, kAt + Vec2{0, 400}, EdpMbt, kNorth);
    const std::uint32_t enemy = p.spawn(1, kAt + Vec2{-30, 0}, Dummy); // west of a
    p.w.stepN(40);
    REQUIRE(p.w.spottedBy(0, enemy));
    const auto squadsBefore = static_cast<std::uint32_t>(p.w.squads().size());
    const auto soldiersBefore = static_cast<std::uint32_t>(p.w.soldierCount());
    const std::uint64_t hashBefore = p.w.stateHash();
    WorldTestAccess::markVehicle(p.w, c, VehicleOutcome::KnockedOut);
    WorldTestAccess::markVehicle(p.w, b, VehicleOutcome::BrewedUp);
    WorldTestAccess::markVehicle(p.w, a, VehicleOutcome::KnockedOut);
    p.w.step();
    std::vector<CombatEvent> bails;
    for (const auto& e : p.w.events())
        if (e.type == CombatEventType::CrewBailed) bails.push_back(e);
    REQUIRE(bails.size() == 3);
    CHECK(bails[0].target == a);
    CHECK(bails[0].survived == 4);
    CHECK(bails[0].squad == squadsBefore);
    CHECK(bails[1].target == b);
    CHECK(bails[1].survived == 3);
    CHECK(bails[1].squad == squadsBefore + 1);
    CHECK(bails[2].target == c); // edp: no crew row in these tables
    CHECK(bails[2].survived == 0);
    CHECK(bails[2].squad == kNoSquad);
    REQUIRE(p.w.squads().size() == squadsBefore + 2);
    REQUIRE(p.w.soldierCount() == soldiersBefore + 7);
    checkCrewSquad(p.w, squadsBefore, soldiersBefore, 4, 0);
    checkCrewSquad(p.w, squadsBefore + 1, soldiersBefore + 4, 3, 0);
    // No killer: a's crew runs directly away from the enemy 30 m to its west.
    const Scalar fallbackM = p.tables->combat->suppression.fallbackM;
    CHECK(length(p.w.squads()[squadsBefore].destination - (kAt + Vec2{fallbackM, 0})) < Scalar(0.001));
    CHECK(p.w.squads()[squadsBefore].fallingBack);
    CHECK(p.w.stateHash() != hashBefore);
    const std::vector<std::uint8_t> blob = p.w.saveSnapshot();
    std::optional<World> loaded = World::loadSnapshot(blob, WorldConfig{.seed = 1, .data = p.tables.get()});
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == p.w.stateHash());
    for (int k = 0; k < 200; ++k) {
        p.w.step();
        loaded->step();
        REQUIRE(loaded->stateHash() == p.w.stateHash());
    }
}

// orders.md 6 with no threat at all: away from the squad's heading, which the crew takes from the hull.
TEST_CASE("a crew with no killer and no spotted enemy falls back away from the hull's heading") {
    Plain p(bailTables(VehicleOutcome::NoEffect, 1, 1));
    const std::uint32_t tank = p.spawn(0, kAt, AdcMbt, kEast);
    const auto squad = static_cast<std::uint32_t>(p.w.squads().size());
    WorldTestAccess::markVehicle(p.w, tank, VehicleOutcome::KnockedOut);
    p.w.step();
    REQUIRE(p.w.squads().size() == squad + 1);
    const Scalar fallbackM = p.tables->combat->suppression.fallbackM;
    CHECK(length(p.w.squads()[squad].destination - (kAt + Vec2{-fallbackM, 0})) < Scalar(0.001));
}

// crew_units is resolved by the World: the first entry for the vehicle's faction decides, and an id that is
// unknown or not an infantry row gives no crew squad (what a row must be is validator check 4b).
TEST_CASE("crew_units: an unknown id or a non-infantry row gives no crew squad; the first entry for a "
          "faction wins") {
    using Entries = std::vector<std::pair<std::string, std::string>>;
    struct Case {
        Entries entries;
        std::uint32_t survived;
        bool armouredInfantry = false; // infantry as a vehicle_damage.crew key: a crewman would be a vehicle
    };
    const Case cases[] = {
        {{{"adc", "adc_vehicle_crew"}}, 4},
        {{{"edp", "adc_vehicle_crew"}}, 0}, // no entry for adc
        {{{"adc", "no_such_unit"}}, 0},
        {{{"adc", "adc_ifv"}}, 0}, // a vehicle is no crew
        {{{"adc", "no_such_unit"}, {"adc", "adc_vehicle_crew"}}, 0},
        {{{"edp", "no_such_unit"}, {"adc", "adc_vehicle_crew"}}, 4},
        {{{"adc", "adc_vehicle_crew"}}, 0, true},
    };
    for (const Case& cs : cases) {
        CAPTURE(cs.entries.size());
        CAPTURE(cs.entries[0].second);
        auto t = bailTables(VehicleOutcome::NoEffect, 1, 1);
        t->combat->vehicleDamage.crewUnits = cs.entries;
        if (cs.armouredInfantry)
            t->combat->vehicleDamage.crew[static_cast<std::size_t>(UnitClass::Infantry)] = 1;
        Plain p(std::move(t));
        const std::uint32_t tank = p.spawn(0, kAt, AdcMbt, kNorth);
        const std::size_t soldiersBefore = p.w.soldierCount();
        WorldTestAccess::markVehicle(p.w, tank, VehicleOutcome::KnockedOut);
        p.w.step();
        const auto bailed = eventsAbout(p.w, CombatEventType::CrewBailed, tank);
        REQUIRE(bailed.size() == 1);
        CHECK(p.w.events()[bailed[0]].survived == cs.survived);
        CHECK((p.w.events()[bailed[0]].squad == kNoSquad) == (cs.survived == 0));
        CHECK(p.w.soldierCount() == soldiersBefore + cs.survived);
    }
}

// Only armoured targets have a crew: an infantryman's death draws nothing and sends no CrewBailed.
TEST_CASE("an infantry death is no bail-out") {
    Plain p(bailTables(VehicleOutcome::NoEffect, 1, 1));
    const std::uint32_t man = p.spawn(0, kAt, Dummy);
    WorldTestAccess::setHp(p.w, man, 1);
    p.spawn(1, kAt + Vec2{100, 0}, Gun120);
    const std::size_t soldiersBefore = p.w.soldierCount();
    bool killed = false;
    for (int guard = 0; !killed && guard < 6000; ++guard) {
        p.w.step();
        killed = !eventsAbout(p.w, CombatEventType::Kill, man).empty();
        for (const auto& e : p.w.events())
            REQUIRE(e.type != CombatEventType::CrewBailed);
    }
    REQUIRE(killed);
    CHECK(p.w.soldierCount() == soldiersBefore);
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
        parseTestFormations(ok);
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
        REQUIRE(vd.crewUnits.size() == 6); // crew_units, in file order (#150)
        CHECK(vd.crewUnits[0] == std::pair<std::string, std::string>{"adc", "adc_vehicle_crew"});
        CHECK(vd.crewUnits[5] == std::pair<std::string, std::string>{"iof", "iof_vehicle_crew"});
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
        {{"crew_units", "adc"}, Edit::Value, "7", "crew_units.adc: must be a unit id"},
        {{"crew_units", "iof"}, Edit::Value, "\"\"", "crew_units.iof: must be a unit id"},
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
        parseTestFormations(r);
        parseCombatRulesJson(text, "combat_rules.json", r);
        bool found = false;
        for (const auto& e : r.errors)
            found = found || e.find(c.error) != std::string::npos;
        CHECK_MESSAGE(found, "expected an error containing: " << c.error);
    }
}

// --- #1107: where on the hull a hit struck (HullContact on Bounce, Penetration, VehicleDamaged) ---

namespace {

void checkContact(const HullContact& c, bool hit, ArmourFacing facing, int side) {
    CHECK(c.hit == hit);
    CHECK(static_cast<int>(c.facing) == static_cast<int>(facing));
    CHECK(static_cast<int>(c.side) == side);
}

constexpr HullContact kNone{};
constexpr HullContact kLeft{.hit = true, .facing = ArmourSide, .side = 1};
constexpr HullContact kRight{.hit = true, .facing = ArmourSide, .side = -1};
constexpr HullContact kRear{.hit = true, .facing = ArmourRear};

// The repository tables with every outcome row no_effect, then `facing`'s row set to `outcome` 100.
void setRow(DataTables& t, ArmourFacing facing, VehicleOutcome outcome) {
    auto& row = t.combat->vehicleDamage.outcomes[facing];
    row.fill(0);
    row[static_cast<std::size_t>(outcome)] = 100;
}

// This step's VehicleDamaged events about `target`, as (outcome, contact) in event order.
std::vector<std::pair<VehicleOutcome, HullContact>> damagedAbout(const World& w, std::uint32_t target) {
    std::vector<std::pair<VehicleOutcome, HullContact>> out;
    for (const auto& e : w.events())
        if (e.type == CombatEventType::VehicleDamaged && e.target == target)
            out.emplace_back(e.outcome, e.contact);
    return out;
}

} // namespace

TEST_CASE("#1107: hullContactOf gives facingOf's facing, and for a side hit the side of the hull") {
    const VehicleDamageRules& vd = repoTables().combat->vehicleDamage;
    // Heading east: north of the hull is its left (counter-clockwise from the nose), south its right.
    const Vec2 t{0, 0};
    checkContact(hullContactOf(kEast, t, {0, 100}, false, vd), true, ArmourSide, 1);
    checkContact(hullContactOf(kEast, t, {0, -100}, false, vd), true, ArmourSide, -1);
    checkContact(hullContactOf(kEast, t, {100, 84}, false, vd), true, ArmourSide,
                 1); // just off the front arc
    checkContact(hullContactOf(kEast, t, {-100, -58}, false, vd), true, ArmourSide, -1); // just off the rear
    checkContact(hullContactOf(kEast, t, {100, 83}, false, vd), true, ArmourFront, 0);
    checkContact(hullContactOf(kEast, t, {100, -83}, false, vd), true, ArmourFront, 0);
    checkContact(hullContactOf(kEast, t, {-100, 57}, false, vd), true, ArmourRear, 0);
    checkContact(hullContactOf(kEast, t, {0, 0}, false, vd), true, ArmourFront, 0);
    checkContact(hullContactOf(kEast, t, {0, 100}, true, vd), true, ArmourTop, 0); // top: no side
    // Heading north: west is the left. Off the origin too (the vector is shooter - target).
    const Vec2 at{500, 700};
    checkContact(hullContactOf(kNorth, at, at + Vec2{-50, 5}, false, vd), true, ArmourSide, 1);
    checkContact(hullContactOf(kNorth, at, at + Vec2{50, 5}, false, vd), true, ArmourSide, -1);
    // facingOf is hullContactOf's facing on a 21 x 21 lattice of shooters (10 m apart, 100 m each way; no
    // libm call, so the same points on every platform) round two headings; a side hit's side is the sign of
    // cross(h, shooter - target).
    for (const Vec2 h : {kEast, Vec2{0.6f, -0.8f}})
        for (int dx = -100; dx <= 100; dx += 10)
            for (int dy = -100; dy <= 100; dy += 10) {
                const Vec2 d{Scalar(dx), Scalar(dy)};
                const HullContact c = hullContactOf(h, at, at + d, false, vd);
                CAPTURE(dx);
                CAPTURE(dy);
                CHECK(c.facing == facingOf(h, at, at + d, false, vd));
                CHECK(c.hit);
                CHECK((c.facing == ArmourSide) == (c.side != 0));
                if (c.facing == ArmourSide) CHECK(c.side == (h.x * d.y - h.y * d.x > 0 ? 1 : -1));
            }
}

// Item 4 of #1107: real shots from the left, right, front and rear, and a top attack. Every outcome row is
// shaken 100, so every Penetration (and, from the front, every heavy Bounce) gives a VehicleDamaged in its
// tick; each of the three carries the contact, and Shot and Hit (so every missed shot) carry none.
TEST_CASE(
    "#1107: Bounce, Penetration and VehicleDamaged carry the hit's facing and side; a miss carries none") {
    struct Case {
        std::string name;
        Vec2 from;
        std::uint32_t unit;
        HullContact want;
    };
    const Case cases[] = {
        {"left", {0, 100}, Gun125, kLeft},
        {"right", {0, -100}, Gun125, kRight},
        {"front", {100, 0}, Gun125, {.hit = true, .facing = ArmourFront}},
        {"rear", {-100, 0}, Gun125, kRear},
        {"top attack from the left",
         {0, 200},
         Atgm,
         {.hit = true, .facing = ArmourTop}}, // past its min_range_m 150
    };
    for (const Case& c : cases) {
        CAPTURE(c.name);
        Plain p(VehicleOutcome::Shaken);
        const std::uint32_t tank = p.spawn(0, kAt, AdcMbt, kEast);
        p.spawn(1, kAt + c.from, c.unit);
        int shots = 0, hits = 0, bounces = 0, pens = 0, damaged = 0;
        for (int guard = 0; bounces + pens < 40 && guard < 3000; ++guard) {
            p.w.step();
            for (const auto& e : p.w.events()) {
                if (e.target != tank) continue;
                switch (e.type) {
                case CombatEventType::Shot:
                case CombatEventType::Hit:
                    shots += e.type == CombatEventType::Shot ? 1 : 0;
                    hits += e.type == CombatEventType::Hit ? 1 : 0;
                    checkContact(e.contact, false, ArmourFront, 0);
                    break;
                case CombatEventType::Bounce:
                case CombatEventType::Penetration:
                case CombatEventType::VehicleDamaged:
                    bounces += e.type == CombatEventType::Bounce ? 1 : 0;
                    pens += e.type == CombatEventType::Penetration ? 1 : 0;
                    damaged += e.type == CombatEventType::VehicleDamaged ? 1 : 0;
                    checkContact(e.contact, c.want.hit, c.want.facing, c.want.side);
                    break;
                default:
                    break;
                }
            }
        }
        REQUIRE(bounces + pens >= 40);
        CHECK(shots > hits); // some shots missed (their Shot carried no contact)
        CHECK(damaged > 0);
        if (c.want.facing == ArmourFront) {
            CHECK(bounces > 0); // m = 0: P = 0.25
            CHECK(pens > 0);
        } else {
            CHECK(bounces == 0);
        }
        CHECK(p.w.soldierHeading(tank) == kEast);
    }
}

// Several hits in one tick: each VehicleDamaged carries the contact of the hit that set its own mark (the
// last such hit), a death its fate mark's hit or (hp ran out) the last Penetration, and the contacts are
// reset with the marks. The hits go through World::armourHit itself with pen 100 (P = 1).
TEST_CASE("#1107: each VehicleDamaged carries the contact of the hit that set its mark") {
    const auto rig = [](std::unique_ptr<DataTables> t) {
        auto p = std::make_unique<Plain>(std::move(t));
        p->spawn(0, kAt, AdcMbt, kEast);         // soldier 0: the tank
        p->spawn(1, kAt + Vec2{3000, 0}, Dummy); // soldier 1: the firer (unarmed, far)
        return p;
    };
    constexpr std::uint32_t tank = 0, firer = 1;
    SUBCASE("two outcomes in one tick: each keeps its own hit") {
        auto t = tablesWith(VehicleOutcome::NoEffect);
        setRow(*t, ArmourSide, VehicleOutcome::Firepower);
        setRow(*t, ArmourRear, VehicleOutcome::Shaken);
        auto p = rig(std::move(t));
        WorldTestAccess::armourHit(p->w, firer, tank, kCannon125, kLeft, 100);
        WorldTestAccess::armourHit(p->w, firer, tank, kCannon125, kRear, 100);
        p->w.step();
        const auto d = damagedAbout(p->w, tank);
        REQUIRE(d.size() == 2); // firepower then shaken (8.5 step 2 order)
        CHECK(d[0].first == VehicleOutcome::Firepower);
        checkContact(d[0].second, true, ArmourSide, 1);
        CHECK(d[1].first == VehicleOutcome::Shaken);
        checkContact(d[1].second, true, ArmourRear, 0);
        // The next tick a mark with no hit behind it (a near-miss shake) carries none: the contacts were
        // reset with the marks.
        WorldTestAccess::markVehicle(p->w, tank, VehicleOutcome::Shaken);
        p->w.step();
        const auto d2 = damagedAbout(p->w, tank);
        REQUIRE(d2.size() == 1);
        checkContact(d2[0].second, false, ArmourFront, 0);
    }
    SUBCASE("one outcome hit twice in a tick: the last hit's contact") {
        for (const bool leftFirst : {true, false}) {
            CAPTURE(leftFirst);
            auto t = tablesWith(VehicleOutcome::NoEffect);
            setRow(*t, ArmourSide, VehicleOutcome::Shaken);
            auto p = rig(std::move(t));
            WorldTestAccess::armourHit(p->w, firer, tank, kCannon125, leftFirst ? kLeft : kRight, 100);
            WorldTestAccess::armourHit(p->w, firer, tank, kCannon125, leftFirst ? kRight : kLeft, 100);
            p->w.step();
            const auto d = damagedAbout(p->w, tank);
            REQUIRE(d.size() == 1);
            checkContact(d[0].second, true, ArmourSide, leftFirst ? -1 : 1);
        }
    }
    SUBCASE("a hit with no contact never replaces one: the mark keeps its hit") {
        auto t = tablesWith(VehicleOutcome::NoEffect);
        setRow(*t, ArmourSide, VehicleOutcome::Shaken);
        auto p = rig(std::move(t));
        WorldTestAccess::armourHit(p->w, firer, tank, kCannon125, kRight, 100);
        WorldTestAccess::markVehicle(p->w, tank, VehicleOutcome::Shaken); // a near miss after it
        p->w.step();
        const auto d = damagedAbout(p->w, tank);
        REQUIRE(d.size() == 1);
        checkContact(d[0].second, true, ArmourSide, -1);
    }
    SUBCASE("a fate mark's death carries the fate's hit, not a later one") {
        auto t = tablesWith(VehicleOutcome::NoEffect);
        setRow(*t, ArmourSide, VehicleOutcome::KnockedOut);
        setRow(*t, ArmourRear, VehicleOutcome::Shaken);
        auto p = rig(std::move(t));
        WorldTestAccess::armourHit(p->w, firer, tank, kCannon125, kRight, 100);
        WorldTestAccess::armourHit(p->w, firer, tank, kCannon125, kRear, 100);
        p->w.step();
        const auto d = damagedAbout(p->w, tank);
        REQUIRE(d.size() == 1); // the shaken mark of a vehicle that dies is ignored (8.5)
        CHECK(d[0].first == VehicleOutcome::KnockedOut);
        checkContact(d[0].second, true, ArmourSide, -1);
        CHECK_FALSE(p->w.soldierAlive(tank));
    }
    SUBCASE("hp running out with no fate mark: the last Penetration's contact") {
        auto p = rig(tablesWith(VehicleOutcome::NoEffect));
        WorldTestAccess::setHp(p->w, tank, 18); // two cannon_125 penetrations (damage 9)
        WorldTestAccess::armourHit(p->w, firer, tank, kCannon125, kLeft, 100);
        WorldTestAccess::armourHit(p->w, firer, tank, kCannon125, kRear, 100);
        p->w.step();
        const auto d = damagedAbout(p->w, tank);
        REQUIRE(d.size() == 1);
        CHECK(d[0].first == VehicleOutcome::KnockedOut);
        checkContact(d[0].second, true, ArmourRear, 0);
    }
    SUBCASE("a death with no hit this tick carries none, even after a Penetration the tick before") {
        auto p = rig(tablesWith(VehicleOutcome::NoEffect));
        WorldTestAccess::armourHit(p->w, firer, tank, kCannon125, kLeft, 100); // lives on (hp 1,000,000)
        p->w.step();
        REQUIRE(p->w.soldierAlive(tank));
        WorldTestAccess::setHp(p->w, tank, 9);
        WorldTestAccess::queueHit(p->w, tank, 9, firer, kCannon125);
        p->w.step();
        const auto d = damagedAbout(p->w, tank);
        REQUIRE(d.size() == 1);
        CHECK(d[0].first == VehicleOutcome::KnockedOut);
        checkContact(d[0].second, false, ArmourFront, 0);
    }
    SUBCASE("a World loaded from a snapshot has the scratch sized: its hits report as before") {
        auto t = tablesWith(VehicleOutcome::NoEffect);
        setRow(*t, ArmourSide, VehicleOutcome::Shaken);
        auto p = rig(std::move(t));
        std::optional<World> loaded =
            World::loadSnapshot(p->w.saveSnapshot(), WorldConfig{.seed = 1, .data = p->tables.get()});
        REQUIRE(loaded);
        WorldTestAccess::armourHit(*loaded, firer, tank, kCannon125, kLeft, 100);
        loaded->step();
        const auto d = damagedAbout(*loaded, tank);
        REQUIRE(d.size() == 1);
        checkContact(d[0].second, true, ArmourSide, 1);
    }
}
