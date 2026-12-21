// Anti-tank missiles in flight (#384; docs/design/vehicles.md 10.5). T-ATGM-1..5 and 7 are the design's
// acceptance tests (10.8); T-ATGM-6 (launch warning, smoke reflex) is #385's. The rules are the repository's
// combat_rules.json with every vehicle outcome row set to no_effect ("outcomes off") and the infantry spot
// range raised to 6 km, so a lone missile man sees a stationary tank at the design's 1,000 m and 3,000 m (in
// the repository's numbers he sees it to 600 m; a spotter would do the same job). The weapon rows copy
// data/weapons.csv. Targets that must survive have hp 1,000,000. Every unit is one soldier, so soldier index
// = squad index = spawn order, and a soldier stands exactly where the test puts him.

#include <doctest/doctest.h>

#include <cmath>
#include <cstdint>
#include <fstream>
#include <limits>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/rng.h"
#include "simcore/snapshot.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "atgm_command,LT-3 wire-guided light ATGM,atgm,2000,2,0.80,0.65,8,0,24,8\n" // 0
    "atgm_light,LT-2 light ATGM,atgm,2500,2,0.85,0.75,8,0,28,8\n"               // 1
    "atgm_heavy,HT-5 heavy ATGM,atgm,5000,2,0.85,0.75,8,0,32,9\n"               // 2
    "at_rocket,RK-9 unguided anti-tank rocket,atgm,300,4,0.55,0.20,6,0,18,7\n"; // 3: no missiles row

enum : std::uint32_t { kLt3, kLt2, kHt5, kRocket };

const char* kUnits =
    "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
    "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
    "adc_mbt,adc,Ardent,mbt,mbt,1,1000000,68,48,24,8,4,2,,760,x,tracked\n"     // 0: unarmed
    "cmd,edp,Lt3,infantry,at,1,1000000,6,5,0,0,0,0,atgm_command,1,x,foot\n"    // 1
    "ff,adc,Lt2,infantry,at,1,1000000,6,5,0,0,0,0,atgm_light,1,x,foot\n"       // 2
    "heavy,dsa,Ht5,infantry,at,1,1000000,6,5,0,0,0,0,atgm_heavy,1,x,foot\n"    // 3
    "rocket,edp,Rocket,infantry,at,1,1000000,6,5,0,0,0,0,at_rocket,1,x,foot\n" // 4
    "dummy,adc,Dummy,infantry,rifle,1,1000000,6,5,0,0,0,0,,1,x,foot\n"         // 5: unarmed
    "wallmbt,adc,Wall,mbt,mbt,1,1000000,68,48,99,8,4,2,,1,x,tracked\n"         // 6: front 99
    "soft,adc,Soft,infantry,rifle,1,100,6,5,0,0,0,0,,1,x,foot\n"               // 7: hp 100
    "apc,adc,Apc,apc,apc,1,1000000,68,48,6,4,3,2,,1,x,wheeled\n"; // 8: dischargers, not a warned class

enum : std::uint32_t { AdcMbt, Cmd, Ff, Heavy, Rocket, Dummy, WallMbt, Soft, Apc };

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

DataLoadResult load(const std::string& rules) {
    DataLoadResult out;
    parseTestFormations(out);
    parseWeaponsCsv(kWeapons, "w", out);
    parseUnitsCsv(kUnits, "u", out);
    parseTestMobility(out);
    parseCombatRulesJson(rules, "combat_rules.json", out);
    return out;
}

const DataTables& repoTables() {
    static const DataLoadResult r = load(repoCombatRules());
    REQUIRE(r.ok());
    return r.tables;
}

constexpr Scalar kTestSpotRangeM = 6000;

// The test rules (see the top of the file): a deep copy, the shared tables stay as loaded.
std::unique_ptr<DataTables> testTables() {
    auto t = std::make_unique<DataTables>(repoTables());
    for (auto& row : t->combat->vehicleDamage.outcomes) {
        row.fill(0);
        row[static_cast<std::size_t>(VehicleOutcome::NoEffect)] = 100;
    }
    t->combat->classes[static_cast<std::size_t>(UnitClass::Infantry)].spotRangeM = kTestSpotRangeM;
    return t;
}

bool sameRng(const Rng& a, const Rng& b) {
    for (int k = 0; k < 4; ++k)
        if (a.state()[k] != b.state()[k]) return false;
    return true;
}

// The grid of the smoke tests: 2,048 m x 128 m of open ground. Cell centres are the odd metres.
constexpr std::uint32_t kGridW = 1024, kGridH = 64;
constexpr Scalar kRowY = 65; // a cell-centre row in the middle of the grid

struct Rig {
    std::unique_ptr<DataTables> tables;
    std::optional<GameplayGrid> grid;
    World w;

    explicit Rig(bool withGrid = false, std::uint64_t seed = 1,
                 std::unique_ptr<DataTables> data = testTables(),
                 std::optional<GameplayGrid> g = std::nullopt)
        : tables(std::move(data)), grid(withGrid ? (g ? std::move(g) : openGrid()) : std::nullopt),
          w(WorldConfig{.seed = seed, .data = tables.get(), .grid = grid ? &*grid : nullptr}) {}

    static std::optional<GameplayGrid> openGrid() {
        auto g = GameplayGrid::create(kGridW, kGridH);
        REQUIRE(g);
        g->rebuildCosts(openRules());
        return g;
    }

    // Spawns a one-man squad of `unitType` for player p exactly at `at`, facing `heading`, on hold fire (so
    // nothing is launched while the spawn jitter still decides the distance); returns the soldier (= squad).
    // It gets `smokeCharges` discharger salvos, 0 unless the test is about smoke: a warned tank with charges
    // screens itself (10.6), which is T-ATGM-6's subject and would decide every other command-missile test.
    std::uint32_t spawn(PlayerId p, Vec2 at, std::uint32_t unitType, Vec2 heading = {0, 1},
                        std::uint32_t smokeCharges = 0) {
        const auto i = static_cast<std::uint32_t>(w.soldierCount());
        w.submit({.tick = w.tick(),
                  .player = p,
                  .type = CommandType::SpawnSquad,
                  .target = at,
                  .unitType = unitType});
        w.submit({.tick = w.tick(),
                  .player = p,
                  .type = CommandType::SetFireMode,
                  .squad = i,
                  .fireMode = FireMode::HoldFire});
        w.step();
        REQUIRE(w.soldierCount() == i + 1);
        REQUIRE(w.squads().size() == i + 1);
        WorldTestAccess::place(w, i, at);
        WorldTestAccess::setHeading(w, i, heading);
        WorldTestAccess::setSmokeCharges(w, i, smokeCharges);
        return i;
    }
    void fireAtWill(std::uint32_t squad) {
        w.submit({.tick = w.tick(),
                  .player = w.squads()[squad].owner,
                  .type = CommandType::SetFireMode,
                  .squad = squad,
                  .fireMode = FireMode::FireAtWill});
    }
    // Steps until `shooter` fires; returns the tick of that step (the launch tick t), or nullopt after
    // `limit` steps. `before` (if given) is the Rng as it was when that step began.
    std::optional<Tick> runToShot(std::uint32_t shooter, int limit = 700, Rng* before = nullptr) {
        for (int k = 0; k < limit; ++k) {
            const Tick now = w.tick();
            if (before) *before = WorldTestAccess::rng(w);
            w.step();
            if (event(CombatEventType::Shot, shooter)) return now;
        }
        return std::nullopt;
    }
    // Steps until step `t` has run: events() are then those of tick t.
    void runThrough(Tick t) {
        while (w.tick() <= t)
            w.step();
    }
    // Steps until tick() == t: the next step is tick t's.
    void runTo(Tick t) {
        while (w.tick() < t)
            w.step();
    }
    const CombatEvent* event(CombatEventType type, std::uint32_t shooter) const {
        for (const auto& e : w.events())
            if (e.type == type && e.shooter == shooter) return &e;
        return nullptr;
    }
    int count(CombatEventType type) const {
        int n = 0;
        for (const auto& e : w.events())
            n += e.type == type ? 1 : 0;
        return n;
    }
    int countLost(MissileLostReason why) const {
        int n = 0;
        for (const auto& e : w.events())
            n += e.type == CombatEventType::MissileLost && e.missileLost == why ? 1 : 0;
        return n;
    }
    Rng rng() const { return WorldTestAccess::rng(w); }
};

// True when the step that just ran gave any event a missile's flight or impact gives.
bool impactEvents(const Rig& r) {
    return r.count(CombatEventType::Hit) + r.count(CombatEventType::Bounce) +
               r.count(CombatEventType::Penetration) + r.count(CombatEventType::CoverHit) +
               r.count(CombatEventType::MissileLost) >
           0;
}

constexpr int kLaunches = 1000;       // T-ATGM-4
constexpr std::uint32_t kCharges = 2; // smoke.carriers mbt: discharger salvos (T-ATGM-6)
constexpr Tick kReactTicks = 20;      // missiles.warning_react_s 1.0 (10.6 rule 2)

// 10.8 T-ATGM-4's tolerance: a share of 0.5 +- 0.05 of kLaunches (also the heavy cover block chance, 0.5).
bool aboutHalf(int n) {
    return n >= kLaunches * 45 / 100 && n <= kLaunches * 55 / 100;
}

} // namespace

TEST_CASE("missiles: the repository block loads, joins the content hash, and bad values are rejected") {
    const std::string repo = repoCombatRules();
    const DataLoadResult ok = load(repo);
    REQUIRE(ok.ok());
    const MissileRules& m = ok.tables.combat->missiles;
    REQUIRE(m.enabled);
    REQUIRE(m.weapons.size() == 3);
    CHECK(m.weapons[0].weapon == "atgm_light");
    CHECK(m.weapons[0].guidance == MissileGuidance::FireAndForget);
    CHECK(m.weapons[0].speedMps == 140);
    CHECK(m.weapons[0].minRangeM == 150);
    CHECK(m.weapons[1].weapon == "atgm_command");
    CHECK(m.weapons[1].guidance == MissileGuidance::Command);
    CHECK(m.weapons[1].speedMps == 200);
    CHECK(m.weapons[1].minRangeM == 80);
    CHECK(m.weapons[2].weapon == "atgm_heavy");
    CHECK(m.weapons[2].guidance == MissileGuidance::Command);
    CHECK(m.weapons[2].speedMps == 300);
    CHECK(m.weapons[2].minRangeM == 100);
    CHECK(m.smokeLostFf == Scalar(0.5));
    CHECK(m.warningReactS == Scalar(1));
    for (std::size_t c = 0; c < kUnitClassCount; ++c)
        CHECK(m.warningClasses[c] == (c == static_cast<std::size_t>(UnitClass::Mbt) ||
                                      c == static_cast<std::size_t>(UnitClass::Ifv)));

    // Each edit replaces one piece of the repository's block (the text is the file's own).
    const auto edited = [&](const std::string& from, const std::string& to) {
        std::string text = repo;
        const std::size_t block = text.find("\"missiles\": {");
        REQUIRE(block != std::string::npos);
        const std::size_t at = text.find(from, block);
        REQUIRE(at != std::string::npos);
        text.replace(at, from.size(), to);
        return text;
    };
    // Every value is in the content hash.
    const std::uint64_t base = ok.tables.contentHash();
    const std::pair<const char*, const char*> changes[] = {
        {"\"speed_mps\": 140", "\"speed_mps\": 141"},
        {"\"min_range_m\": 150", "\"min_range_m\": 151"},
        {"\"guidance\": \"fire_and_forget\"", "\"guidance\": \"command\""},
        {"\"atgm_heavy\":", "\"at_rocket\":"},
        {"\"smoke_lost_ff\": 0.5", "\"smoke_lost_ff\": 0.4"},
        {"[\"mbt\", \"ifv\"]", "[\"mbt\", \"apc\"]"},
        {"\"warning_react_s\": 1.0", "\"warning_react_s\": 2.0"},
    };
    for (const auto& [from, to] : changes) {
        CAPTURE(to);
        const DataLoadResult r = load(edited(from, to));
        REQUIRE(r.ok());
        CHECK(r.tables.contentHash() != base);
    }
    // Without the block: no missiles, and the tables still load.
    {
        std::string text = repo;
        const std::size_t block = text.find("\"missiles\": {");
        const std::size_t next = text.find("\"optics\":", block);
        REQUIRE(next != std::string::npos);
        text.erase(block, next - block);
        const DataLoadResult r = load(text);
        REQUIRE(r.ok());
        CHECK_FALSE(r.tables.combat->missiles.enabled);
        CHECK(r.tables.combat->missiles.weapons.empty());
        CHECK(r.tables.contentHash() != base);
    }
    struct Bad {
        const char* from;
        const char* to;
        const char* error; // substring of the expected error
    };
    const Bad bad[] = {
        {"\"speed_mps\": 140", "\"speed_mps\": 0", "missiles.weapons.atgm_light.speed_mps: must be above 0"},
        {"\"speed_mps\": 140", "\"speed_mps\": -5", "missiles.weapons.atgm_light.speed_mps: must be above 0"},
        {"\"speed_mps\": 140", "\"speed_mps\": \"fast\"", "atgm_light.speed_mps: must be a finite number"},
        {"\"speed_mps\": 140, ", "", "missiles.weapons.atgm_light: missing 'speed_mps'"},
        {"\"min_range_m\": 150", "\"min_range_m\": -1", "atgm_light.min_range_m: must be 0 or more"},
        {"\"guidance\": \"fire_and_forget\"", "\"guidance\": \"laser\"",
         "atgm_light.guidance: must be one of"},
        {"\"min_range_m\": 150", "\"min_range_m\": 150, \"seeker\": 1", "atgm_light: unknown key 'seeker'"},
        {"\"smoke_lost_ff\": 0.5", "\"smoke_lost_ff\": 1.5",
         "missiles.smoke_lost_ff: must be between 0 and 1"},
        {"\"smoke_lost_ff\": 0.5", "\"smoke_lost_ff\": -0.1",
         "missiles.smoke_lost_ff: must be between 0 and 1"},
        {"\"smoke_lost_ff\": 0.5", "\"smoke_lost\": 0.5", "missiles: unknown key 'smoke_lost'"},
        {"[\"mbt\", \"ifv\"]", "[\"mbt\", \"tank\"]", "missiles.warning_classes: unknown class 'tank'"},
        {"[\"mbt\", \"ifv\"]", "[\"mbt\", \"mbt\"]", "missiles.warning_classes: lists 'mbt' twice"},
        {"[\"mbt\", \"ifv\"]", "[\"mbt\", 7]", "missiles.warning_classes: must be an array of unit classes"},
        {"[\"mbt\", \"ifv\"]", "\"mbt\"", "missiles.warning_classes: must be an array of unit classes"},
        {"\"warning_react_s\": 1.0", "\"warning_react_s\": -1",
         "missiles.warning_react_s: must be between 0"},
        {"\"warning_react_s\": 1.0", "\"warning_react_s\": 99999", "warning_react_s: must be between 0"},
    };
    for (const Bad& b : bad) {
        CAPTURE(b.to);
        const DataLoadResult r = load(edited(b.from, b.to));
        bool found = false;
        for (const auto& e : r.errors)
            found = found || e.find(b.error) != std::string::npos;
        CHECK_MESSAGE(found, "expected an error containing: " << b.error);
        CHECK_FALSE(r.tables.combat.has_value());
    }
}

TEST_CASE("missiles: only weapons with a missiles.weapons row are missiles") {
    Rig r;
    CHECK(r.w.weaponMissile(kLt3) == &r.tables->combat->missiles.weapons[1]);
    CHECK(r.w.weaponMissile(kLt2) == &r.tables->combat->missiles.weapons[0]);
    CHECK(r.w.weaponMissile(kHt5) == &r.tables->combat->missiles.weapons[2]);
    CHECK(r.w.weaponMissile(kRocket) == nullptr);
    CHECK(r.w.weaponMissile(kNoWeapon) == nullptr);
    // Tables without the block: every weapon resolves at once.
    auto none = testTables();
    none->combat->missiles = {};
    const World w(WorldConfig{.seed = 1, .data = none.get()});
    CHECK(w.weaponMissile(kLt3) == nullptr);
    CHECK(none->contentHash() != r.tables->contentHash());
}

TEST_CASE("T-ATGM-1: flight time is ceil(distance x 20 / speed) ticks; nothing is drawn until impact") {
    struct Case {
        std::uint32_t unit;
        Scalar distance;
        Tick flight;
        Scalar p; // the built hit chance at that range
    };
    // LT-3 at 1,000 m: 100 ticks; LT-2 at 1,000 m: ceil(142.86) = 143; HT-5 at 3,000 m: 200 (10.5).
    const Case cases[] = {{Cmd, 1000, 100, Scalar(0.80) + (Scalar(0.65) - Scalar(0.80)) * Scalar(0.5)},
                          {Ff, 1000, 143, Scalar(0.85) + (Scalar(0.75) - Scalar(0.85)) * Scalar(0.4)},
                          {Heavy, 3000, 200, Scalar(0.85) + (Scalar(0.75) - Scalar(0.85)) * Scalar(0.6)}};
    for (const Case& c : cases) {
        CAPTURE(c.unit);
        int hits = 0;
        for (std::uint64_t seed = 1; seed <= 10; ++seed) {
            CAPTURE(seed);
            Rig r(false, seed);
            const std::uint32_t tank = r.spawn(0, {c.distance, 0}, AdcMbt);
            const std::uint32_t man = r.spawn(1, {0, 0}, c.unit);
            r.fireAtWill(man);
            Rng before(0);
            const std::optional<Tick> t = r.runToShot(man, 700, &before);
            REQUIRE(t);
            // Rule 2: the launch is a Shot and a pending missile; it draws nothing and strikes nothing.
            CHECK(sameRng(before, r.rng()));
            CHECK_FALSE(impactEvents(r));
            REQUIRE(r.w.missiles().size() == 1);
            const MissileInFlight m = r.w.missiles()[0];
            CHECK(m.shooter == man);
            CHECK(m.target == tank);
            CHECK(m.weapon == r.w.soldierWeapon(man));
            CHECK(m.launch == Vec2{0, 0});
            CHECK_FALSE(m.elevated);
            CHECK(m.hitChance == doctest::Approx(c.p).epsilon(1e-5));
            CHECK(m.impactTick == *t + c.flight);
            // In flight: no event, no draw, still one missile (the next shot is 600 ticks away).
            for (Tick k = *t + 1; k < *t + c.flight; ++k) {
                r.w.step();
                REQUIRE_FALSE(impactEvents(r));
                REQUIRE(r.w.missiles().size() == 1);
            }
            CHECK(sameRng(before, r.rng()));
            // Impact: the hit roll is drawn now; a Hit is the shooter's on the tank, and no MissileLost.
            r.w.step();
            REQUIRE(r.w.tick() == *t + c.flight + 1);
            CHECK(r.w.missiles().empty());
            CHECK_FALSE(sameRng(before, r.rng()));
            CHECK(r.count(CombatEventType::MissileLost) == 0);
            if (const CombatEvent* hit = r.event(CombatEventType::Hit, man)) {
                ++hits;
                CHECK(hit->target == tank);
                CHECK(hit->weapon == m.weapon);
            }
        }
        CHECK(hits >= 3); // p is 0.69 to 0.81
    }
}

TEST_CASE("missiles: a weapon without a missiles row still resolves on the tick it fires") {
    Rig r;
    r.spawn(0, {100, 0}, AdcMbt);
    const std::uint32_t man = r.spawn(1, {0, 0}, Rocket);
    r.fireAtWill(man);
    Rng before(0);
    REQUIRE(r.runToShot(man, 700, &before));
    CHECK(r.w.missiles().empty());
    CHECK_FALSE(sameRng(before, r.rng())); // the hit roll, at once
}

TEST_CASE("missiles: a flight is at least one tick, and a huge quotient is capped") {
    auto slow = testTables();
    slow->combat->missiles.weapons[1].speedMps = Scalar(1e-30); // atgm_command: 500 m x 20 / 1e-30
    slow->combat->missiles.weapons[1].minRangeM = 0;
    Rig r(false, 1, std::move(slow));
    const std::uint32_t tank = r.spawn(0, {500, 0}, AdcMbt);
    const std::uint32_t man = r.spawn(1, {0, 0}, Cmd);
    WorldTestAccess::launchMissile(r.w, man, tank, 1);
    CHECK(r.w.missiles()[0].impactTick == r.w.tick() + 3600 * kTicksPerSecond);

    auto fast = testTables();
    fast->combat->missiles.weapons[1].speedMps = Scalar(1e9);
    Rig q(false, 1, std::move(fast));
    const std::uint32_t tank2 = q.spawn(0, {500, 0}, AdcMbt);
    const std::uint32_t man2 = q.spawn(1, {0, 0}, Cmd);
    const std::uint32_t onTop = q.spawn(0, {0, 0}, AdcMbt);
    const Tick now = q.w.tick();
    WorldTestAccess::launchMissile(q.w, man2, tank2, 1);
    CHECK(q.w.missiles()[0].impactTick == now + 1); // max(1, ceil(1e-5))
    // Distance 0 (a target on the launch point): ceil(0) = 0, still one tick.
    WorldTestAccess::launchMissile(q.w, man2, onTop, 1);
    CHECK(q.w.missiles()[1].impactTick == now + 1);
    q.w.step();
    CHECK(q.w.missiles().size() == 2); // not on their launch tick
    CHECK(q.count(CombatEventType::Hit) == 0);
    q.w.step();
    CHECK(q.w.missiles().empty());
    CHECK(q.count(CombatEventType::Hit) == 2);
}

TEST_CASE("T-ATGM-2: no shot inside the arming distance; a target exactly at it is shot") {
    struct Case {
        std::uint32_t unit;
        Scalar minRange;
    };
    for (const Case c : {Case{Cmd, 80}, Case{Ff, 150}, Case{Heavy, 100}}) {
        CAPTURE(c.unit);
        {
            Rig r;
            r.spawn(0, {c.minRange - 1, 0}, AdcMbt);
            const std::uint32_t man = r.spawn(1, {0, 0}, c.unit);
            r.fireAtWill(man);
            CHECK_FALSE(r.runToShot(man, 600));
            CHECK(r.w.soldierTarget(man) == kNoTarget);
            CHECK(r.w.missiles().empty());
        }
        {
            Rig r;
            const std::uint32_t tank = r.spawn(0, {c.minRange, 0}, AdcMbt);
            const std::uint32_t man = r.spawn(1, {0, 0}, c.unit);
            r.fireAtWill(man);
            REQUIRE(r.runToShot(man, 600));
            CHECK(r.event(CombatEventType::Shot, man)->target == tank);
        }
    }
}

TEST_CASE("missiles: a nearer target inside the arming distance is passed over for one beyond it") {
    Rig r;
    r.spawn(0, {50, 0}, AdcMbt);
    const std::uint32_t far = r.spawn(0, {300, 0}, AdcMbt);
    const std::uint32_t man = r.spawn(1, {0, 0}, Cmd);
    r.fireAtWill(man);
    REQUIRE(r.runToShot(man));
    CHECK(r.event(CombatEventType::Shot, man)->target == far);
    // An instant weapon in the same place takes the nearest, as built.
    Rig q;
    const std::uint32_t near = q.spawn(0, {50, 0}, AdcMbt);
    q.spawn(0, {300, 0}, AdcMbt);
    const std::uint32_t rocket = q.spawn(1, {0, 0}, Rocket);
    q.fireAtWill(rocket);
    REQUIRE(q.runToShot(rocket));
    CHECK(q.event(CombatEventType::Shot, rocket)->target == near);
}

TEST_CASE("missiles: a kept target that comes inside the arming distance is dropped") {
    for (const bool closes : {false, true}) {
        CAPTURE(closes);
        Rig r;
        const std::uint32_t tank = r.spawn(0, {500, 0}, AdcMbt);
        const std::uint32_t man = r.spawn(1, {0, 0}, Cmd);
        r.fireAtWill(man);
        const std::optional<Tick> t = r.runToShot(man);
        REQUIRE(t);
        CHECK(r.w.soldierTarget(man) == tank);
        if (closes) WorldTestAccess::place(r.w, tank, {40, 0});
        // rof 2 per minute: the next shot is due 600 ticks after the first.
        const std::optional<Tick> next = r.runToShot(man, 700);
        if (closes) {
            CHECK_FALSE(next);
            CHECK(r.w.soldierTarget(man) == kNoTarget);
        } else {
            REQUIRE(next);
            CHECK(*next == *t + 600);
        }
    }
}

TEST_CASE("T-ATGM-3: a command missile is lost when smoke blocks the shooter's line; no draw") {
    enum class Variant { Smoke, DeadShooter, Clear };
    Rng after[3] = {Rng(0), Rng(0), Rng(0)};
    for (const Variant v : {Variant::Smoke, Variant::DeadShooter, Variant::Clear}) {
        CAPTURE(static_cast<int>(v));
        Rig r(true);
        const Vec2 from{101, kRowY}, at{1101, kRowY}; // cell centres 1,000.0 m apart
        const std::uint32_t tank = r.spawn(0, at, AdcMbt);
        const std::uint32_t man = r.spawn(1, from, Cmd);
        // The third squad: the shooter's own tank, midway, with dischargers (clouds 30 m ahead of it).
        const std::uint32_t smoker = r.spawn(1, {571, kRowY}, AdcMbt, {0, 1}, kCharges);
        r.fireAtWill(man);
        Rng launch(0);
        const std::optional<Tick> t = r.runToShot(man, 700, &launch);
        REQUIRE(t);
        REQUIRE(r.w.missiles().size() == 1);
        REQUIRE(r.w.missiles()[0].impactTick == *t + 100);
        if (v == Variant::Smoke)
            r.w.submit(
                {.tick = r.w.tick(), .player = 1, .type = CommandType::Smoke, .squad = smoker, .target = at});
        r.runTo(*t + 50);
        if (v == Variant::DeadShooter) WorldTestAccess::kill(r.w, man);
        r.runTo(*t + 100);
        const bool blocked = WorldTestAccess::sight(r.w, cellOf(from), cellOf(at)) >= Scalar(1);
        CHECK(blocked == (v == Variant::Smoke)); // the layer of tick t + 99; the cloud is full by then
        CHECK(sameRng(launch, r.rng()));         // nothing drawn in flight in any variant
        r.w.step();                              // tick t + 100
        CHECK(r.w.missiles().empty());
        if (v == Variant::Clear) {
            CHECK(r.count(CombatEventType::MissileLost) == 0);
            CHECK_FALSE(sameRng(launch, r.rng())); // isolation: without the smoke the hit roll happens
        } else {
            const CombatEvent* lost = r.event(CombatEventType::MissileLost, man);
            REQUIRE(lost);
            CHECK(lost->missileLost == MissileLostReason::Guidance);
            CHECK(lost->target == tank);
            CHECK(lost->weapon == kLt3);
            CHECK(r.count(CombatEventType::MissileLost) == 1);
            CHECK(r.count(CombatEventType::Hit) == 0);
            CHECK(sameRng(launch, r.rng())); // no draw
        }
        after[static_cast<int>(v)] = r.rng();
    }
    // The design's check: lost in smoke leaves the Rng exactly as lost to a dead shooter does.
    CHECK(sameRng(after[0], after[1]));
    CHECK_FALSE(sameRng(after[0], after[2]));
}

TEST_CASE("T-ATGM-4: into a blocked line half the fire-and-forget missiles are lost, every command one") {
    struct Case {
        std::uint32_t unit;
        bool blocked;
    };
    for (const Case c : {Case{Ff, true}, Case{Cmd, true}, Case{Ff, false}, Case{Cmd, false}}) {
        CAPTURE(c.unit);
        CAPTURE(c.blocked);
        Rig r(true);
        const Vec2 from{101, kRowY}, at{301, kRowY}; // 200 m: beyond both arming distances
        const std::uint32_t tank = r.spawn(0, at, AdcMbt);
        const std::uint32_t man = r.spawn(1, from, c.unit); // stays on hold fire: the hook launches
        if (c.blocked)
            WorldTestAccess::addCloud(r.w, SmokeSource::Discharger, cellOf({201, kRowY}), r.w.tick());
        r.runTo(r.w.tick() + 60); // the cloud is full after 2 s
        REQUIRE((WorldTestAccess::sight(r.w, cellOf(from), cellOf(at)) >= Scalar(1)) == c.blocked);
        const Tick t = r.w.tick();
        for (int k = 0; k < kLaunches; ++k)
            WorldTestAccess::launchMissile(r.w, man, tank, 1);
        REQUIRE(r.w.missiles().size() == kLaunches);
        const Tick impact = r.w.missiles()[0].impactTick;
        CHECK(impact == t + (c.unit == Ff ? 29u : 20u)); // ceil(4000 / 140) = 29; 4000 / 200 = 20
        r.runTo(impact);
        const Rng before = r.rng();
        r.w.step();
        CHECK(r.w.missiles().empty());
        const int hits = r.count(CombatEventType::Hit);
        const int lost = r.count(CombatEventType::MissileLost);
        CHECK(hits + lost == kLaunches);
        if (!c.blocked) {
            CHECK(lost == 0);
        } else if (c.unit == Ff) {
            CHECK(r.countLost(MissileLostReason::Smoke) == lost);
            CHECK(aboutHalf(lost));
        } else {
            CHECK(r.countLost(MissileLostReason::Guidance) == kLaunches);
            CHECK(sameRng(before, r.rng())); // no draw at all
        }
    }
}

TEST_CASE("T-HLOS-6: a command missile whose target drives behind a crest is lost; fire-and-forget is not") {
    // height-sight.md 7 (#1323): a 3 m bank across cells x = 100, y = 0..25. The man (crouched, 1.1 m) at
    // cell (50, 32), the tank (sights 2.4 m) at cell (150, 32): the line along row 32 is clear. During the
    // flight the tank moves to cell (150, 10): the line crosses the bank at y ~ 21, ray height (1.1 + 2.4) /
    // 2 = 1.75 < 3.
    struct Case {
        std::uint32_t unit;
        bool hides;    // the tank moves behind the bank during the flight
        bool reliefOn; // height_sight enabled
        bool lost;
    };
    for (const Case c : {Case{Cmd, true, true, true}, Case{Ff, true, true, false},
                         Case{Cmd, false, true, false}, Case{Cmd, true, false, false}}) {
        CAPTURE(c.unit);
        CAPTURE(c.hides);
        CAPTURE(c.reliefOn);
        auto g = Rig::openGrid();
        for (std::uint32_t y = 0; y <= 25; ++y)
            g->setHeight(100, y, Scalar(3));
        auto data = testTables();
        data->combat->heightSight.enabled = c.reliefOn;
        Rig r(true, 1, std::move(data), std::move(g));
        const Vec2 from{101, kRowY}, at{301, kRowY}, behind{301, 21};
        const std::uint32_t tank = r.spawn(0, at, AdcMbt);
        const std::uint32_t man = r.spawn(1, from, c.unit);
        r.runTo(r.w.tick() + 5); // both still: the man is crouched
        REQUIRE(r.w.sightHeight(man) == (c.reliefOn ? Scalar(1.1) : Scalar(-1)));
        WorldTestAccess::launchMissile(r.w, man, tank, 1);
        REQUIRE(r.w.missiles().size() == 1);
        const Tick impact = r.w.missiles()[0].impactTick;
        r.runTo(impact - 5);
        if (c.hides) WorldTestAccess::place(r.w, tank, behind);
        r.runTo(impact);
        r.w.step();
        CHECK(r.w.missiles().empty());
        if (c.lost) {
            CHECK(r.countLost(MissileLostReason::Guidance) == 1);
            CHECK(r.count(CombatEventType::Hit) == 0);
        } else {
            CHECK(r.count(CombatEventType::MissileLost) == 0);
            CHECK(impactEvents(r));
        }
    }
}

TEST_CASE("missiles: smoke_lost_ff is the chance drawn (0 never loses, 1 always, one draw each)") {
    for (const Scalar chance : {Scalar(0), Scalar(1)}) {
        CAPTURE(chance);
        auto data = testTables();
        data->combat->missiles.smokeLostFf = chance;
        Rig r(true, 1, std::move(data));
        const Vec2 from{101, kRowY}, at{301, kRowY};
        const std::uint32_t tank = r.spawn(0, at, AdcMbt);
        const std::uint32_t man = r.spawn(1, from, Ff);
        WorldTestAccess::addCloud(r.w, SmokeSource::Discharger, cellOf({201, kRowY}), r.w.tick());
        r.runTo(r.w.tick() + 60);
        for (int k = 0; k < 50; ++k)
            WorldTestAccess::launchMissile(r.w, man, tank, 1);
        r.runTo(r.w.missiles()[0].impactTick);
        Rng expect = r.rng();
        r.w.step();
        CHECK(r.countLost(MissileLostReason::Smoke) == (chance > 0 ? 50 : 0));
        if (chance > 0) {
            // Lost: u0 only, one unit() draw per missile.
            for (int k = 0; k < 50; ++k)
                expect.unit();
            CHECK(sameRng(expect, r.rng()));
        }
    }
}

TEST_CASE("missiles: a fire-and-forget missile's line runs from its launch point and its launch floor") {
    enum class Variant { BlockedAtL, ShooterWalksClear, ClearAtLShooterWalksBehind, LaunchedUpstairs };
    for (const Variant v : {Variant::BlockedAtL, Variant::ShooterWalksClear,
                            Variant::ClearAtLShooterWalksBehind, Variant::LaunchedUpstairs}) {
        CAPTURE(static_cast<int>(v));
        // A hedge across row 32 at x cells 100 to 105 (opaque; far from both ends: no peeking over it).
        auto g = Rig::openGrid();
        for (std::uint32_t x = 100; x <= 105; ++x)
            g->setFeature(x, 32, Feature::Hedge);
        Rig r(true, 1, testTables(), std::move(g));
        const Vec2 behind = GameplayGrid::cellCentre(50, 32), open = GameplayGrid::cellCentre(50, 10);
        const Vec2 at = GameplayGrid::cellCentre(150, 32);
        REQUIRE(WorldTestAccess::sight(r.w, cellOf(behind), cellOf(at)) >= Scalar(1));
        REQUIRE(WorldTestAccess::sight(r.w, cellOf(open), cellOf(at)) == Scalar(0));
        const bool launchOpen = v == Variant::ClearAtLShooterWalksBehind;
        const std::uint32_t tank = r.spawn(0, at, AdcMbt);
        const std::uint32_t man = r.spawn(1, launchOpen ? open : behind, Ff);
        for (int k = 0; k < kLaunches; ++k) {
            WorldTestAccess::launchMissile(r.w, man, tank, 1);
            // A hedge is a low feature: a line from an upper floor passes over it (buildings.md 7.2).
            if (v == Variant::LaunchedUpstairs) WorldTestAccess::missile(r.w, std::size_t(k)).elevated = true;
        }
        r.runTo(r.w.missiles()[0].impactTick);
        if (v == Variant::ShooterWalksClear) WorldTestAccess::place(r.w, man, open);
        if (v == Variant::ClearAtLShooterWalksBehind) WorldTestAccess::place(r.w, man, behind);
        r.w.step();
        const int lost = r.countLost(MissileLostReason::Smoke);
        CHECK(lost + r.count(CombatEventType::Hit) == kLaunches);
        if (v == Variant::BlockedAtL || v == Variant::ShooterWalksClear) {
            CHECK(aboutHalf(lost));
        } else {
            CHECK(lost == 0);
        }
    }
}

TEST_CASE("T-ATGM-5: the shooter dies in flight: a command missile is lost, fire-and-forget resolves") {
    for (const std::uint32_t unit : {Cmd, Ff}) {
        CAPTURE(unit);
        Rig r;
        const std::uint32_t tank = r.spawn(0, {1000, 0}, AdcMbt);
        const std::uint32_t man = r.spawn(1, {0, 0}, unit);
        r.fireAtWill(man);
        Rng launch(0);
        const std::optional<Tick> t = r.runToShot(man, 700, &launch);
        REQUIRE(t);
        const Tick impact = r.w.missiles()[0].impactTick;
        r.runTo(*t + 50);
        WorldTestAccess::kill(r.w, man);
        r.runTo(impact);
        r.w.step();
        CHECK(r.w.missiles().empty());
        if (unit == Cmd) {
            const CombatEvent* lost = r.event(CombatEventType::MissileLost, man);
            REQUIRE(lost);
            CHECK(lost->missileLost == MissileLostReason::Guidance);
            CHECK(lost->target == tank);
            CHECK(sameRng(launch, r.rng()));
        } else {
            CHECK(r.count(CombatEventType::MissileLost) == 0);
            CHECK_FALSE(sameRng(launch, r.rng())); // the hit roll
        }
    }
    // With a certain hit: the dead man's fire-and-forget missile strikes, and the hit is his.
    Rig r;
    const std::uint32_t tank = r.spawn(0, {1000, 0}, AdcMbt);
    const std::uint32_t man = r.spawn(1, {0, 0}, Ff);
    WorldTestAccess::launchMissile(r.w, man, tank, 1);
    const Tick impact = r.w.missiles()[0].impactTick;
    WorldTestAccess::kill(r.w, man);
    const Scalar hp = r.w.soldierHp(tank);
    r.runThrough(impact);
    const CombatEvent* hit = r.event(CombatEventType::Hit, man);
    REQUIRE(hit);
    CHECK(hit->target == tank);
    CHECK(r.event(CombatEventType::Penetration, man) != nullptr); // top attack, roof 2
    CHECK(r.w.soldierHp(tank) == hp - 8);                         // lands in the same tick's apply phase
}

TEST_CASE("missiles: a target that died in flight means MissileLost(target) and no draw, either guidance") {
    for (const std::uint32_t unit : {Cmd, Ff}) {
        CAPTURE(unit);
        Rig r;
        const std::uint32_t tank = r.spawn(0, {500, 0}, AdcMbt);
        const std::uint32_t man = r.spawn(1, {0, 0}, unit);
        WorldTestAccess::launchMissile(r.w, man, tank, 1);
        const Tick impact = r.w.missiles()[0].impactTick;
        WorldTestAccess::kill(r.w, tank);
        r.runTo(impact);
        const Rng before = r.rng();
        r.w.step();
        const CombatEvent* lost = r.event(CombatEventType::MissileLost, man);
        REQUIRE(lost);
        CHECK(lost->missileLost == MissileLostReason::Target);
        CHECK(lost->target == tank);
        CHECK(r.count(CombatEventType::Hit) == 0);
        CHECK(sameRng(before, r.rng()));
        CHECK(r.w.missiles().empty());
    }
}

// Lead rulings on #384 (transport.md 6: a passenger is never a target and never fires).
TEST_CASE(
    "missiles: a target aboard a carrier is lost as a dead one; a command shooter aboard cannot guide") {
    struct Case {
        std::uint32_t unit;
        bool targetAboard; // else the shooter
        std::optional<MissileLostReason> lost;
    };
    for (const Case c :
         {Case{Cmd, true, MissileLostReason::Target}, Case{Ff, true, MissileLostReason::Target},
          Case{Cmd, false, MissileLostReason::Guidance}, Case{Ff, false, std::nullopt}}) {
        CAPTURE(c.unit);
        CAPTURE(c.targetAboard);
        Rig r;
        const std::uint32_t soft = r.spawn(0, {500, 0}, Dummy);
        const std::uint32_t carrier0 = r.spawn(0, {500, 10}, AdcMbt);
        const std::uint32_t man = r.spawn(1, {0, 0}, c.unit);
        const std::uint32_t carrier1 = r.spawn(1, {0, 10}, AdcMbt);
        WorldTestAccess::launchMissile(r.w, man, soft, 1);
        r.runTo(r.w.missiles()[0].impactTick);
        if (c.targetAboard)
            WorldTestAccess::board(r.w, soft, carrier0);
        else
            WorldTestAccess::board(r.w, man, carrier1);
        const Rng before = r.rng();
        r.w.step();
        CHECK(r.w.missiles().empty());
        if (c.lost) {
            REQUIRE(r.count(CombatEventType::MissileLost) == 1);
            CHECK(r.countLost(*c.lost) == 1);
            CHECK(r.count(CombatEventType::Hit) == 0);
            CHECK(sameRng(before, r.rng()));
        } else {
            CHECK(r.count(CombatEventType::MissileLost) == 0);
            CHECK(r.event(CombatEventType::Hit, man) != nullptr);
        }
    }
}

TEST_CASE("missiles: due missiles resolve in launch order, and the ones still flying keep theirs") {
    Rig r;
    const std::uint32_t tank = r.spawn(0, {600, 0}, AdcMbt);
    const std::uint32_t a = r.spawn(1, {0, 0}, Cmd);      // 600 m at 200 m/s: 60 ticks
    const std::uint32_t b = r.spawn(1, {0, 0}, Ff);       // 600 m at 140 m/s: 86 ticks
    const std::uint32_t c = r.spawn(1, {300, 0}, Cmd);    // 300 m: 30 ticks
    const std::uint32_t d = r.spawn(1, {-300, 0}, Heavy); // 900 m at 300 m/s: 60 ticks
    const Tick t = r.w.tick();
    for (const std::uint32_t s : {d, b, a, c})
        WorldTestAccess::launchMissile(r.w, s, tank, 1);
    WorldTestAccess::kill(r.w, tank); // every impact is a MissileLost(target): one event each, in order
    const auto shooters = [&] {
        std::vector<std::uint32_t> out;
        for (const MissileInFlight& m : r.w.missiles())
            out.push_back(m.shooter);
        return out;
    };
    const auto lostBy = [&] {
        std::vector<std::uint32_t> out;
        for (const auto& e : r.w.events())
            if (e.type == CombatEventType::MissileLost) out.push_back(e.shooter);
        return out;
    };
    CHECK(shooters() == std::vector<std::uint32_t>{d, b, a, c});
    r.runThrough(t + 30);
    CHECK(lostBy() == std::vector<std::uint32_t>{c});
    CHECK(shooters() == std::vector<std::uint32_t>{d, b, a});
    r.runThrough(t + 59);
    CHECK(lostBy().empty());
    r.w.step(); // tick t + 60: d was launched before a
    CHECK(lostBy() == std::vector<std::uint32_t>{d, a});
    CHECK(shooters() == std::vector<std::uint32_t>{b});
    r.runThrough(t + 86);
    CHECK(lostBy() == std::vector<std::uint32_t>{b});
    CHECK(r.w.missiles().empty());
}

TEST_CASE("missiles: the facing is seen from the launch point with the target's heading at impact") {
    enum class Variant { Still, TargetTurns, ShooterMoves };
    for (const Variant v : {Variant::Still, Variant::TargetTurns, Variant::ShooterMoves}) {
        CAPTURE(static_cast<int>(v));
        Rig r;
        // Front armour 99 (never penetrated), side 8 (LT-3, pen 24: always). Nose east, toward the shooter.
        const std::uint32_t tank = r.spawn(0, {0, 0}, WallMbt, {1, 0});
        const std::uint32_t man = r.spawn(1, {500, 0}, Cmd);
        WorldTestAccess::launchMissile(r.w, man, tank, 1);
        const Tick impact = r.w.missiles()[0].impactTick;
        r.runTo(impact);
        if (v == Variant::TargetTurns) WorldTestAccess::setHeading(r.w, tank, {0, 1});
        if (v == Variant::ShooterMoves) WorldTestAccess::place(r.w, man, {0, 500}); // now off its side
        r.w.step();
        REQUIRE(r.event(CombatEventType::Hit, man));
        // Turned: L is off its side now. The shooter's walk changes nothing: the missile came from L.
        CHECK((r.event(CombatEventType::Penetration, man) != nullptr) == (v == Variant::TargetTurns));
        CHECK((r.event(CombatEventType::Bounce, man) != nullptr) == (v != Variant::TargetTurns));
    }
}

TEST_CASE("missiles: a soft target takes the built hit: damage on the impact tick, front armour rule") {
    Rig r;
    const std::uint32_t soft = r.spawn(0, {300, 0}, Soft);
    const std::uint32_t man = r.spawn(1, {0, 0}, Cmd);
    WorldTestAccess::launchMissile(r.w, man, soft, 1);
    const Tick impact = r.w.missiles()[0].impactTick;
    r.runTo(impact);
    CHECK(r.w.soldierHp(soft) == 100);
    r.w.step();
    CHECK(r.event(CombatEventType::Hit, man) != nullptr);
    CHECK(r.count(CombatEventType::Bounce) + r.count(CombatEventType::Penetration) == 0); // not armoured
    CHECK(r.w.soldierHp(soft) == 92);                                                     // LT-3 damage 8
}

// Lead ruling on #384: the cover draw u2 uses the target's cover row at impact against the launch cell.
TEST_CASE("missiles: a soft target's cover at impact is taken against the launch point") {
    enum class Variant { WallSide, OpenSide, ShooterMovesToOpenSide };
    for (const Variant v : {Variant::WallSide, Variant::OpenSide, Variant::ShooterMovesToOpenSide}) {
        CAPTURE(static_cast<int>(v));
        // Heavy cover that stops any round (block_pen 100), so each struck wall is a CoverHit.
        auto data = testTables();
        data->combat->cover[static_cast<std::size_t>(CoverClass::Heavy)].blockPen = 100;
        auto g = Rig::openGrid();
        g->setFeature(150, 32, Feature::Wall); // the cell west of the target
        Rig r(true, 1, std::move(data), std::move(g));
        const Vec2 at = GameplayGrid::cellCentre(151, 32);
        const Vec2 west = GameplayGrid::cellCentre(51, 32), east = GameplayGrid::cellCentre(251, 32);
        const std::uint32_t soft = r.spawn(0, at, Dummy);
        const std::uint32_t man = r.spawn(1, v == Variant::OpenSide ? east : west, Ff);
        for (int k = 0; k < kLaunches; ++k)
            WorldTestAccess::launchMissile(r.w, man, soft, 1);
        r.runTo(r.w.missiles()[0].impactTick);
        if (v == Variant::ShooterMovesToOpenSide) WorldTestAccess::place(r.w, man, east);
        r.w.step();
        const int coverHits = r.count(CombatEventType::CoverHit), hits = r.count(CombatEventType::Hit);
        CHECK(coverHits + hits == kLaunches);
        if (v == Variant::OpenSide) {
            CHECK(coverHits == 0);
        } else {
            CHECK(aboutHalf(coverHits));
        }
    }
}

TEST_CASE("missiles: the stored hit chance is the launch's (a shot through thin smoke keeps its lower p)") {
    // Launch through a thin cloud (opacity < 1 scales p, combat.md 3.3); the cloud is gone before impact.
    Rig r(true);
    const Vec2 from{101, kRowY}, at{1101, kRowY};
    r.spawn(0, at, AdcMbt);
    const std::uint32_t man = r.spawn(1, from, Cmd);
    WorldTestAccess::addCloud(r.w, SmokeSource::Discharger, cellOf({601, kRowY}), r.w.tick());
    r.w.step();
    r.w.step(); // the cloud is building: thin
    const Scalar opacity = WorldTestAccess::sight(r.w, cellOf(from), cellOf(at));
    REQUIRE(opacity > Scalar(0));
    REQUIRE(opacity < Scalar(0.9));
    r.fireAtWill(man);
    // The shot needs the line the step itself sees; take the launch that happens and read its p.
    const std::optional<Tick> t = r.runToShot(man, 8);
    REQUIRE(t);
    const Scalar p = r.w.missiles()[0].hitChance;
    CHECK(p > 0);
    CHECK(p < Scalar(0.725) * Scalar(0.999)); // below the clear-line 0.725
}

TEST_CASE("T-ATGM-7: missiles in flight are hashed, saved and replayed") {
    SUBCASE("every field of a missile is in the hash, and none is hashed without one") {
        Rig r;
        const std::uint32_t tank = r.spawn(0, {1000, 0}, AdcMbt);
        const std::uint32_t man = r.spawn(1, {0, 0}, Cmd);
        const std::uint32_t other = r.spawn(1, {0, 50}, Ff);
        const std::uint64_t none = r.w.stateHash();
        WorldTestAccess::launchMissile(r.w, man, tank, Scalar(0.5));
        const std::uint64_t one = r.w.stateHash();
        CHECK(one != none);
        const MissileInFlight base = r.w.missiles()[0];
        const auto changed = [&](auto&& edit) {
            MissileInFlight& m = WorldTestAccess::missile(r.w, 0);
            m = base;
            edit(m);
            const std::uint64_t h = r.w.stateHash();
            m = base;
            return h != one;
        };
        CHECK(changed([&](MissileInFlight& m) { m.shooter = other; }));
        CHECK(changed([&](MissileInFlight& m) { m.target = other; }));
        CHECK(changed([&](MissileInFlight& m) { m.weapon = kHt5; }));
        CHECK(changed([&](MissileInFlight& m) { m.launch.x += 1; }));
        CHECK(changed([&](MissileInFlight& m) { m.launch.y += 1; }));
        CHECK(changed([&](MissileInFlight& m) { m.elevated = true; }));
        CHECK(changed([&](MissileInFlight& m) { m.hitChance = Scalar(0.25); }));
        CHECK(changed([&](MissileInFlight& m) { m.impactTick += 1; }));
        CHECK(r.w.stateHash() == one);
        WorldTestAccess::launchMissile(r.w, other, tank, Scalar(0.5));
        CHECK(r.w.stateHash() != one); // the count and the second missile
    }
    SUBCASE("a snapshot taken mid-flight steps on to the same hashes") {
        for (const std::uint32_t unit : {Cmd, Ff}) {
            CAPTURE(unit);
            Rig r(true);
            r.spawn(0, {1101, kRowY}, AdcMbt);
            const std::uint32_t man = r.spawn(1, {101, kRowY}, unit);
            r.fireAtWill(man);
            const std::optional<Tick> t = r.runToShot(man);
            REQUIRE(t);
            r.runTo(*t + 40);
            REQUIRE(r.w.missiles().size() == 1);
            // Every saved field away from its default (open ground: the floor changes no line here).
            WorldTestAccess::missile(r.w, 0).elevated = true;
            const std::vector<std::uint8_t> blob = r.w.saveSnapshot();
            std::optional<World> loaded =
                World::loadSnapshot(blob, WorldConfig{.seed = 1, .data = r.tables.get(), .grid = &*r.grid});
            REQUIRE(loaded);
            CHECK(loaded->stateHash() == r.w.stateHash());
            CHECK(loaded->missiles() == r.w.missiles());
            CHECK(loaded->missiles()[0].elevated);
            CHECK(loaded->missiles()[0].hitChance > 0);
            CHECK(loaded->missiles()[0].impactTick > r.w.tick());
            for (int k = 0; k < 200; ++k) { // past the impact
                r.w.step();
                loaded->step();
                REQUIRE(loaded->stateHash() == r.w.stateHash());
                REQUIRE(loaded->events().size() == r.w.events().size());
            }
            CHECK(r.w.missiles().empty());
        }
    }
    SUBCASE("a snapshot whose missile names no soldier, no missile weapon or no number is refused") {
        Rig r;
        const std::uint32_t tank = r.spawn(0, {1000, 0}, AdcMbt);
        const std::uint32_t man = r.spawn(1, {0, 0}, Cmd);
        r.spawn(1, {0, 50}, Rocket);
        WorldTestAccess::launchMissile(r.w, man, tank, Scalar(0.5));
        const WorldConfig cfg{.seed = 1, .data = r.tables.get()};
        REQUIRE(World::loadSnapshot(r.w.saveSnapshot(), cfg));
        const MissileInFlight base = r.w.missiles()[0];
        const auto refused = [&](auto&& edit) {
            MissileInFlight& m = WorldTestAccess::missile(r.w, 0);
            m = base;
            edit(m);
            const bool bad = !World::loadSnapshot(r.w.saveSnapshot(), cfg);
            m = base;
            return bad;
        };
        const auto soldiers = static_cast<std::uint32_t>(r.w.soldierCount());
        const Scalar nan = std::numeric_limits<Scalar>::quiet_NaN();
        CHECK(refused([&](MissileInFlight& m) { m.shooter = soldiers; }));
        CHECK(refused([&](MissileInFlight& m) { m.target = soldiers; }));
        CHECK(refused([&](MissileInFlight& m) { m.weapon = kRocket; })); // a weapon, but no missile
        CHECK(refused([&](MissileInFlight& m) { m.weapon = 99; }));
        CHECK(refused([&](MissileInFlight& m) { m.launch.x = nan; }));
        CHECK(refused([&](MissileInFlight& m) { m.launch.y = std::numeric_limits<Scalar>::infinity(); }));
        CHECK(refused([&](MissileInFlight& m) { m.hitChance = nan; }));
        // Truncated inside the missile list: refused, not read past the end.
        std::vector<std::uint8_t> blob = r.w.saveSnapshot();
        blob.resize(blob.size() - 10);
        CHECK_FALSE(World::loadSnapshot(blob, cfg));
    }
    SUBCASE("replay: the same commands give the same hash, in flight and after") {
        const auto data = testTables();
        World live(WorldConfig{.seed = 7, .data = data.get()});
        live.submit({.tick = 0,
                     .player = 0,
                     .type = CommandType::SpawnSquad,
                     .target = {1000, 0},
                     .unitType = AdcMbt});
        live.submit(
            {.tick = 0, .player = 1, .type = CommandType::SpawnSquad, .target = {0, 0}, .unitType = Cmd});
        live.submit(
            {.tick = 0, .player = 1, .type = CommandType::SpawnSquad, .target = {0, 20}, .unitType = Ff});
        bool inFlight = false;
        for (int k = 0; k < 400; ++k) {
            live.step();
            if (!inFlight && live.missiles().size() == 2) {
                inFlight = true;
                CHECK(World::fromReplay(live.replay(), live.tick(), WorldConfig{.data = data.get()})
                          .stateHash() == live.stateHash());
            }
        }
        CHECK(inFlight);
        CHECK(live.missiles().empty());
        CHECK(World::fromReplay(live.replay(), live.tick(), WorldConfig{.data = data.get()}).stateHash() ==
              live.stateHash());
    }
}

TEST_CASE("missiles: a fight with no missile weapon runs the same with and without the block") {
    // Same tables but for the missiles block. The state hashes differ by construction (the data hash is in
    // them), so the runs are compared by what happens: events, the Rng stream and the target's hp.
    auto with = testTables();
    auto without = testTables();
    without->combat->missiles = {};
    World a(WorldConfig{.seed = 3, .data = with.get()});
    World b(WorldConfig{.seed = 3, .data = without.get()});
    for (World* w : {&a, &b}) {
        w->submit({.tick = 0,
                   .player = 0,
                   .type = CommandType::SpawnSquad,
                   .target = {100, 0},
                   .unitType = AdcMbt});
        w->submit(
            {.tick = 0, .player = 1, .type = CommandType::SpawnSquad, .target = {0, 0}, .unitType = Rocket});
    }
    int shots = 0;
    for (int k = 0; k < 1200; ++k) {
        a.step();
        b.step();
        REQUIRE(a.events().size() == b.events().size());
        for (std::size_t e = 0; e < a.events().size(); ++e)
            REQUIRE(a.events()[e].type == b.events()[e].type);
        REQUIRE(sameRng(WorldTestAccess::rng(a), WorldTestAccess::rng(b)));
        REQUIRE(a.soldierHp(0) == b.soldierHp(0));
        shots += static_cast<int>(a.events().size());
    }
    CHECK(shots > 0);
    CHECK(a.missiles().empty());
}

// ---- Launch warning and the smoke reflex (#385; vehicles.md 10.6) ----

namespace {

const CombatEvent* anyEvent(const Rig& r, CombatEventType type) {
    for (const auto& e : r.w.events())
        if (e.type == type) return &e;
    return nullptr;
}

bool smokeDropped(const Rig& r) {
    for (const auto& e : r.w.events())
        if (e.type == CombatEventType::OrderDropped && e.order == CommandType::Smoke) return true;
    return false;
}

// The grid row of the smoke tests: a shooter and, `distance` metres east of him, a tank with dischargers.
constexpr Vec2 kFrom{101, kRowY};
Vec2 tankAt(Scalar distance) {
    return {kFrom.x + distance, kRowY};
}

} // namespace

TEST_CASE(
    "T-ATGM-6: a command launch warns the tank, its dischargers fire a second later, the missile is lost") {
    Rig r(true);
    const std::uint32_t tank = r.spawn(0, tankAt(1000), AdcMbt, {0, 1}, kCharges);
    const std::uint32_t man = r.spawn(1, kFrom, Cmd);
    const std::size_t commands = r.w.replay().commands.size();
    r.fireAtWill(man);
    const std::optional<Tick> t = r.runToShot(man);
    REQUIRE(t);
    // Rule 1: the warning, on the launch tick.
    const CombatEvent* warning = anyEvent(r, CombatEventType::MissileWarning);
    REQUIRE(warning);
    CHECK(warning->target == tank);
    CHECK(warning->shooter == man);
    CHECK(warning->weapon == kLt3);
    CHECK(r.count(CombatEventType::MissileWarning) == 1);
    // Rule 2: one reflex, toward the launch point, a second later.
    REQUIRE(r.w.smokeReflexes().size() == 1);
    CHECK(r.w.smokeReflexes()[0] == SmokeReflex{.squad = tank, .toward = kFrom, .tick = *t + kReactTicks});
    CHECK(r.count(CombatEventType::SmokeLaunched) == 0);
    for (Tick k = *t + 1; k < *t + kReactTicks; ++k) {
        r.w.step();
        REQUIRE(r.count(CombatEventType::SmokeLaunched) == 0);
        REQUIRE(r.w.smokeReflexes().size() == 1);
    }
    CHECK(r.w.squads()[tank].smokeCharges == kCharges);
    // Rule 3: the salvo, exactly as a Smoke order toward L.
    r.w.step(); // tick t + 20
    const CombatEvent* smoke = anyEvent(r, CombatEventType::SmokeLaunched);
    REQUIRE(smoke);
    CHECK(smoke->smokeSource == SmokeSource::Discharger);
    CHECK(smoke->squad == tank);
    CHECK(smoke->shooter == tank);
    CHECK(smoke->at == kFrom);
    CHECK(r.count(CombatEventType::SmokeLaunched) == 1);
    CHECK_FALSE(smokeDropped(r));
    CHECK(r.w.squads()[tank].smokeCharges == kCharges - 1);
    CHECK(r.w.squads()[tank].smokeReadyTick == *t + kReactTicks + 100); // cooldown 5 s, as an order
    CHECK(r.w.smokeReflexes().empty());
    // Three clouds 26-30 m from the tank toward L (west), active from the next tick (combat.md 6.4).
    const auto clouds = r.w.smokeClouds();
    REQUIRE(clouds.size() == 3);
    CHECK(clouds[0].centre == cellOf(tankAt(1000) + Vec2{-30, 0}));
    CHECK(clouds[1].centre == cellOf(tankAt(1000) + Vec2{-26, -15}));
    CHECK(clouds[2].centre == cellOf(tankAt(1000) + Vec2{-26, 15}));
    for (const auto& c : clouds)
        CHECK(c.startTick == *t + kReactTicks + 1);
    // A reflex is not a command: the replay gained only the test's own SetFireMode.
    CHECK(r.w.replay().commands.size() == commands + 1);
    // The screen is up long before impact: the missile is lost.
    r.runThrough(*t + 100);
    const CombatEvent* lost = r.event(CombatEventType::MissileLost, man);
    REQUIRE(lost);
    CHECK(lost->missileLost == MissileLostReason::Guidance);
    CHECK(r.count(CombatEventType::Hit) == 0);
}

TEST_CASE("T-ATGM-6: a fire-and-forget launch gives no warning and no smoke") {
    Rig r(true);
    const std::uint32_t tank = r.spawn(0, tankAt(1000), AdcMbt, {0, 1}, kCharges);
    const std::uint32_t man = r.spawn(1, kFrom, Ff);
    r.fireAtWill(man);
    const std::optional<Tick> t = r.runToShot(man);
    REQUIRE(t);
    CHECK(r.count(CombatEventType::MissileWarning) == 0);
    CHECK(r.w.smokeReflexes().empty());
    const Tick impact = r.w.missiles()[0].impactTick;
    int smokes = 0, lost = 0;
    while (r.w.tick() <= impact) {
        r.w.step();
        smokes += r.count(CombatEventType::SmokeLaunched);
        lost += r.count(CombatEventType::MissileLost);
        REQUIRE(r.count(CombatEventType::MissileWarning) == 0);
    }
    CHECK(smokes == 0);
    CHECK(lost == 0); // it resolves
    CHECK(r.w.squads()[tank].smokeCharges == kCharges);
}

TEST_CASE("T-ATGM-6: from 300 m the smoke still fires, and the missile resolves if its line is still clear") {
    Rig r(true);
    const std::uint32_t tank = r.spawn(0, tankAt(300), AdcMbt, {0, 1}, kCharges);
    const std::uint32_t man = r.spawn(1, kFrom, Cmd);
    r.fireAtWill(man);
    Rng launch(0);
    const std::optional<Tick> t = r.runToShot(man, 700, &launch);
    REQUIRE(t);
    REQUIRE(r.w.missiles()[0].impactTick == *t + 30); // 6,000 / 200
    r.runThrough(*t + kReactTicks);
    CHECK(r.count(CombatEventType::SmokeLaunched) == 1);
    CHECK(r.w.squads()[tank].smokeCharges == kCharges - 1);
    r.runThrough(*t + 30);
    // The layer the impact step itself read (step 1b of tick t + 30): the built opacity decides.
    const Scalar opacity = WorldTestAccess::sight(r.w, cellOf(kFrom), cellOf(tankAt(300)));
    const bool lost = r.event(CombatEventType::MissileLost, man) != nullptr;
    CHECK(lost == (opacity >= Scalar(1)));
    CHECK(sameRng(launch, r.rng()) == lost); // lost: no draw; resolved: the hit roll
    // Measured: the screen closes a line through its middle 10 ticks after the salvo (combat.md 6.4), and
    // the salvo was at t + 20, so at t + 30 the line is just closed and the 300 m missile is lost. (10.6's
    // "about 3 s" is a looser estimate; the rule is the opacity.)
    CHECK(lost);
}

TEST_CASE(
    "T-ATGM-6: from 200 m the missile strikes before the screen is up (the salvo is on its impact tick)") {
    Rig r(true);
    const std::uint32_t tank = r.spawn(0, tankAt(200), AdcMbt, {0, 1}, kCharges);
    const std::uint32_t man = r.spawn(1, kFrom, Cmd);
    r.fireAtWill(man);
    Rng launch(0);
    const std::optional<Tick> t = r.runToShot(man, 700, &launch);
    REQUIRE(t);
    REQUIRE(r.w.missiles()[0].impactTick == *t + kReactTicks); // 4,000 / 200
    r.runThrough(*t + kReactTicks);
    CHECK(r.count(CombatEventType::SmokeLaunched) == 1); // fired at the start of this tick
    CHECK(r.w.squads()[tank].smokeCharges == kCharges - 1);
    CHECK(WorldTestAccess::sight(r.w, cellOf(kFrom), cellOf(tankAt(200))) ==
          Scalar(0)); // clouds start next tick
    CHECK(r.count(CombatEventType::MissileLost) == 0);
    CHECK_FALSE(sameRng(launch, r.rng())); // the hit roll
}

TEST_CASE("smoke reflex: only a warned class is warned; no charge or a running cooldown schedules none") {
    enum class Variant { Apc, NoCharges, Cooldown, GrenadeSource, Ready };
    for (const Variant v :
         {Variant::Apc, Variant::NoCharges, Variant::Cooldown, Variant::GrenadeSource, Variant::Ready}) {
        CAPTURE(static_cast<int>(v));
        // GrenadeSource: a warned class whose smoke is hand grenades (data could say so): warned, but the
        // reflex is the dischargers' alone.
        auto data = testTables();
        if (v == Variant::GrenadeSource)
            data->combat->smoke.carriers[static_cast<std::size_t>(UnitClass::Mbt)].source =
                SmokeSource::Grenade;
        Rig r(true, 1, std::move(data));
        // An APC carries dischargers (smoke.carriers) but is not in missiles.warning_classes.
        const std::uint32_t tank = r.spawn(0, tankAt(500), v == Variant::Apc ? Apc : AdcMbt, {0, 1},
                                           v == Variant::NoCharges ? 0 : kCharges);
        const std::uint32_t man = r.spawn(1, kFrom, Cmd);
        if (v == Variant::Cooldown) {
            // The player's own salvo: one charge left, and 100 ticks before the next.
            r.w.submit({.tick = r.w.tick(),
                        .player = 0,
                        .type = CommandType::Smoke,
                        .squad = tank,
                        .target = tankAt(700)});
            r.w.step();
            REQUIRE(r.count(CombatEventType::SmokeLaunched) == 1);
            REQUIRE(r.w.squads()[tank].smokeCharges == kCharges - 1);
        }
        WorldTestAccess::launchMissile(r.w, man, tank, 1);
        // The hook runs between steps, so its events are appended to the last step's.
        CHECK(r.count(CombatEventType::MissileWarning) == (v == Variant::Apc ? 0 : 1));
        CHECK(r.w.smokeReflexes().size() == (v == Variant::Ready ? 1u : 0u));
        int smokes = 0;
        for (Tick k = 0; k < kReactTicks + 5; ++k) {
            r.w.step();
            smokes += r.count(CombatEventType::SmokeLaunched);
            REQUIRE_FALSE(smokeDropped(r));
        }
        CHECK(smokes == (v == Variant::Ready ? 1 : 0));
    }
}

TEST_CASE("smoke reflex: one pending reflex per squad, whatever the number of missiles") {
    Rig r(true);
    const std::uint32_t tank = r.spawn(0, tankAt(1000), AdcMbt, {0, 1}, kCharges);
    const std::uint32_t tank2 = r.spawn(0, tankAt(1000) + Vec2{0, 40}, AdcMbt, {0, 1}, kCharges);
    const std::uint32_t a = r.spawn(1, kFrom, Cmd);
    const std::uint32_t b = r.spawn(1, kFrom + Vec2{0, 20}, Heavy);
    const Tick t = r.w.tick();
    WorldTestAccess::launchMissile(r.w, a, tank, 1);
    r.w.step();
    r.w.step();
    WorldTestAccess::launchMissile(r.w, b, tank, 1);  // the same squad again: no second reflex
    WorldTestAccess::launchMissile(r.w, b, tank2, 1); // another squad: its own
    CHECK(r.count(CombatEventType::MissileWarning) == 2);
    REQUIRE(r.w.smokeReflexes().size() == 2);
    CHECK(r.w.smokeReflexes()[0] == SmokeReflex{.squad = tank, .toward = kFrom, .tick = t + kReactTicks});
    CHECK(r.w.smokeReflexes()[1] ==
          SmokeReflex{.squad = tank2, .toward = kFrom + Vec2{0, 20}, .tick = t + 2 + kReactTicks});
    r.runThrough(t + kReactTicks);
    CHECK(r.count(CombatEventType::SmokeLaunched) == 1);
    CHECK(anyEvent(r, CombatEventType::SmokeLaunched)->squad == tank);
    CHECK(r.w.smokeReflexes().size() == 1); // tank2's is still waiting, in its place
    r.w.step();
    CHECK(r.count(CombatEventType::SmokeLaunched) == 0);
    r.w.step(); // tick t + 22
    CHECK(r.count(CombatEventType::SmokeLaunched) == 1);
    CHECK(anyEvent(r, CombatEventType::SmokeLaunched)->squad == tank2);
    CHECK(r.w.smokeReflexes().empty());
    CHECK(r.w.squads()[tank].smokeCharges == kCharges - 1);
    CHECK(r.w.squads()[tank2].smokeCharges == kCharges - 1);
    // Once it has fired, a new launch may schedule the next (here the cooldown still runs: none).
    WorldTestAccess::launchMissile(r.w, a, tank, 1);
    CHECK(r.w.smokeReflexes().empty());
    r.runTo(r.w.squads()[tank].smokeReadyTick);
    WorldTestAccess::launchMissile(r.w, a, tank, 1);
    CHECK(r.w.smokeReflexes().size() == 1);
}

TEST_CASE("smoke reflex: a check that fails on the reflex tick means nothing happens, and no OrderDropped") {
    enum class Variant { Works, ChargesGone, CooldownRunning, Dead, OnTopOfL };
    for (const Variant v :
         {Variant::Works, Variant::ChargesGone, Variant::CooldownRunning, Variant::Dead, Variant::OnTopOfL}) {
        CAPTURE(static_cast<int>(v));
        Rig r(true);
        const std::uint32_t tank = r.spawn(0, tankAt(500), AdcMbt, {0, 1}, kCharges);
        const std::uint32_t man = r.spawn(1, kFrom, Cmd);
        const Tick t = r.w.tick();
        WorldTestAccess::launchMissile(r.w, man, tank, 1);
        REQUIRE(r.w.smokeReflexes().size() == 1);
        r.runTo(t + kReactTicks - 5);
        if (v == Variant::ChargesGone) WorldTestAccess::setSmokeCharges(r.w, tank, 0);
        if (v == Variant::CooldownRunning) // the player fires a salvo himself, 5 ticks before the reflex
            r.w.submit({.tick = r.w.tick(),
                        .player = 0,
                        .type = CommandType::Smoke,
                        .squad = tank,
                        .target = tankAt(700)});
        if (v == Variant::Dead) WorldTestAccess::kill(r.w, tank);
        if (v == Variant::OnTopOfL) WorldTestAccess::place(r.w, tank, kFrom + Vec2{0.5f, 0}); // no direction
        r.runTo(t + kReactTicks);
        const std::uint32_t before = r.w.squads()[tank].smokeCharges;
        r.w.step(); // the reflex tick
        CHECK(r.w.smokeReflexes().empty());
        CHECK_FALSE(smokeDropped(r));
        CHECK(r.count(CombatEventType::SmokeLaunched) == (v == Variant::Works ? 1 : 0));
        CHECK(r.w.squads()[tank].smokeCharges == (v == Variant::Works ? before - 1 : before));
    }
}

TEST_CASE("smoke reflex: it fires before the tick's orders") {
    Rig r(true);
    const std::uint32_t tank = r.spawn(0, tankAt(500), AdcMbt, {0, 1}, kCharges);
    const std::uint32_t man = r.spawn(1, kFrom, Cmd);
    const Tick t = r.w.tick();
    WorldTestAccess::launchMissile(r.w, man, tank, 1);
    // The player's Smoke for the reflex tick itself: the reflex has already fired, so the order meets the
    // cooldown and is dropped; the one salvo of the tick goes toward L, not toward the order's point.
    r.w.submit({.tick = t + kReactTicks,
                .player = 0,
                .type = CommandType::Smoke,
                .squad = tank,
                .target = tankAt(700)});
    r.runThrough(t + kReactTicks);
    REQUIRE(r.count(CombatEventType::SmokeLaunched) == 1);
    CHECK(anyEvent(r, CombatEventType::SmokeLaunched)->at == kFrom);
    CHECK(smokeDropped(r));
    CHECK(r.w.squads()[tank].smokeCharges == kCharges - 1);
}

TEST_CASE("smoke reflex: the delay is missiles.warning_react_s (2 s: 40 ticks; 0: the next tick)") {
    for (const Scalar seconds : {Scalar(2), Scalar(0)}) {
        CAPTURE(seconds);
        auto data = testTables();
        data->combat->missiles.warningReactS = seconds;
        Rig r(true, 1, std::move(data));
        r.spawn(0, tankAt(500), AdcMbt, {0, 1}, kCharges);
        const std::uint32_t man = r.spawn(1, kFrom, Cmd);
        r.fireAtWill(man);
        const std::optional<Tick> t = r.runToShot(man);
        REQUIRE(t);
        const Tick due = seconds > 0 ? *t + 40 : *t + 1; // launched in step t's shooting: not before t + 1
        REQUIRE(r.w.smokeReflexes().size() == 1);
        CHECK(r.w.smokeReflexes()[0].tick == (seconds > 0 ? *t + 40 : *t));
        while (r.w.tick() < due) {
            r.w.step();
            REQUIRE(r.count(CombatEventType::SmokeLaunched) == 0);
        }
        r.w.step();
        CHECK(r.count(CombatEventType::SmokeLaunched) == 1);
    }
}

TEST_CASE("smoke reflex: pending reflexes are hashed, saved and replayed") {
    SUBCASE("every field is in the hash, and nothing is hashed without one") {
        Rig r(true);
        const std::uint32_t tank = r.spawn(0, tankAt(500), AdcMbt, {0, 1}, kCharges);
        const std::uint32_t man = r.spawn(1, kFrom, Cmd);
        WorldTestAccess::launchMissile(r.w, man, tank, 1);
        REQUIRE(r.w.smokeReflexes().size() == 1);
        const std::uint64_t one = r.w.stateHash();
        const SmokeReflex base = r.w.smokeReflexes()[0];
        const auto changed = [&](auto&& edit) {
            SmokeReflex& x = WorldTestAccess::reflex(r.w, 0);
            x = base;
            edit(x);
            const std::uint64_t h = r.w.stateHash();
            x = base;
            return h != one;
        };
        CHECK(changed([&](SmokeReflex& x) { x.squad = man; }));
        CHECK(changed([&](SmokeReflex& x) { x.toward.x += 1; }));
        CHECK(changed([&](SmokeReflex& x) { x.toward.y += 1; }));
        CHECK(changed([&](SmokeReflex& x) { x.tick += 1; }));
        // The same world with the missile but no reflex (no charges at launch) hashes differently only by
        // the reflex and the charges: take the charges out of the comparison.
        Rig q(true);
        const std::uint32_t tank2 = q.spawn(0, tankAt(500), AdcMbt, {0, 1}, 0);
        const std::uint32_t man2 = q.spawn(1, kFrom, Cmd);
        WorldTestAccess::launchMissile(q.w, man2, tank2, 1);
        REQUIRE(q.w.smokeReflexes().empty());
        WorldTestAccess::setSmokeCharges(q.w, tank2, kCharges);
        CHECK(q.w.stateHash() != one);
        WorldTestAccess::launchMissile(q.w, man2, tank2, 1); // now it schedules
        WorldTestAccess::launchMissile(r.w, man, tank, 1);   // the same second missile, no second reflex
        CHECK(q.w.stateHash() == r.w.stateHash());
    }
    SUBCASE("a snapshot with a reflex pending steps on to the same hashes") {
        Rig r(true);
        r.spawn(0, tankAt(1000), AdcMbt, {0, 1}, kCharges);
        const std::uint32_t man = r.spawn(1, kFrom, Cmd);
        r.fireAtWill(man);
        const std::optional<Tick> t = r.runToShot(man);
        REQUIRE(t);
        r.runTo(*t + 10);
        REQUIRE(r.w.smokeReflexes().size() == 1);
        std::optional<World> loaded = World::loadSnapshot(
            r.w.saveSnapshot(), WorldConfig{.seed = 1, .data = r.tables.get(), .grid = &*r.grid});
        REQUIRE(loaded);
        CHECK(loaded->stateHash() == r.w.stateHash());
        CHECK(loaded->smokeReflexes() == r.w.smokeReflexes());
        int smokes = 0, lost = 0;
        for (int k = 0; k < 150; ++k) { // through the salvo and the impact
            r.w.step();
            loaded->step();
            REQUIRE(loaded->stateHash() == r.w.stateHash());
            for (const auto& e : loaded->events()) {
                smokes += e.type == CombatEventType::SmokeLaunched;
                lost += e.type == CombatEventType::MissileLost;
            }
        }
        CHECK(smokes == 1);
        CHECK(lost == 1);
    }
    SUBCASE("a snapshot whose reflex names no squad, no number or a squad twice is refused") {
        Rig r(true);
        const std::uint32_t tank = r.spawn(0, tankAt(500), AdcMbt, {0, 1}, kCharges);
        const std::uint32_t tank2 = r.spawn(0, tankAt(500) + Vec2{0, 40}, AdcMbt, {0, 1}, kCharges);
        const std::uint32_t man = r.spawn(1, kFrom, Cmd);
        WorldTestAccess::launchMissile(r.w, man, tank, 1);
        WorldTestAccess::launchMissile(r.w, man, tank2, 1);
        REQUIRE(r.w.smokeReflexes().size() == 2);
        const WorldConfig cfg{.seed = 1, .data = r.tables.get(), .grid = &*r.grid};
        REQUIRE(World::loadSnapshot(r.w.saveSnapshot(), cfg));
        const SmokeReflex base = r.w.smokeReflexes()[1];
        const auto refused = [&](auto&& edit) {
            SmokeReflex& x = WorldTestAccess::reflex(r.w, 1);
            x = base;
            edit(x);
            const bool bad = !World::loadSnapshot(r.w.saveSnapshot(), cfg);
            x = base;
            return bad;
        };
        const Scalar nan = std::numeric_limits<Scalar>::quiet_NaN();
        CHECK(refused([&](SmokeReflex& x) { x.squad = static_cast<std::uint32_t>(r.w.squads().size()); }));
        CHECK(refused([&](SmokeReflex& x) { x.squad = tank; })); // twice
        CHECK(refused([&](SmokeReflex& x) { x.toward.x = nan; }));
        CHECK(refused([&](SmokeReflex& x) { x.toward.y = std::numeric_limits<Scalar>::infinity(); }));
        // Tables without the missiles block are other data (another data hash): refused like any other.
        auto none = testTables();
        none->combat->missiles = {};
        CHECK_FALSE(World::loadSnapshot(r.w.saveSnapshot(),
                                        WorldConfig{.seed = 1, .data = none.get(), .grid = &*r.grid}));
    }
    SUBCASE("replay: the reflex follows from state, so the same commands give the same hash") {
        const auto data = testTables();
        auto g = Rig::openGrid();
        const WorldConfig cfg{.seed = 7, .data = data.get(), .grid = &*g};
        World live(cfg);
        live.submit({.tick = 0,
                     .player = 0,
                     .type = CommandType::SpawnSquad,
                     .target = tankAt(1000),
                     .unitType = AdcMbt});
        live.submit(
            {.tick = 0, .player = 1, .type = CommandType::SpawnSquad, .target = kFrom, .unitType = Cmd});
        int smokes = 0, warnings = 0;
        bool pending = false;
        for (int k = 0; k < 400; ++k) {
            live.step();
            for (const auto& e : live.events()) {
                smokes += e.type == CombatEventType::SmokeLaunched;
                warnings += e.type == CombatEventType::MissileWarning;
            }
            if (!pending && !live.smokeReflexes().empty()) {
                pending = true;
                CHECK(World::fromReplay(live.replay(), live.tick(), cfg).stateHash() == live.stateHash());
            }
        }
        CHECK(pending);
        CHECK(warnings >= 1);
        CHECK(smokes >= 1);
        CHECK(live.replay().commands.size() == 2);
        CHECK(World::fromReplay(live.replay(), live.tick(), cfg).stateHash() == live.stateHash());
    }
}
