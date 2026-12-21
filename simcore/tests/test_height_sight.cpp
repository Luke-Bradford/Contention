// Height in line of sight (#1323; docs/design/height-sight.md). T-HLOS-1 to T-HLOS-9 are the design's
// acceptance tests (13), and T-HLOS-10 hull-down's (#1324, S-HLOS-2); T-HLOS-6 (missiles) is in
// test_missile.cpp, beside its rig. Expected values are docs/research/52-height-sight-examples.py's. The
// rules are the repository's combat_rules.json; unit and weapon rows are written here.

#include <doctest/doctest.h>

#include <cstdint>
#include <fstream>
#include <functional>
#include <limits>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/map.h"
#include "simcore/rng.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "rifle,Test Rifle,small_arms,400,60,0.5,0.5,1,0,0,1\n"
    "atgm_light,LT-2 light ATGM,atgm,2500,2,0.85,0.75,8,0,28,8\n"; // #1324: fire() hands its p to the missile

const char* kUnits = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                     "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
                     "section,a,Section,infantry,rifle,4,1000,6,5,0,0,0,0,rifle,1,x,foot\n" // 0: armed, tough
                     "sapper,a,Sapper,engineer,engineer,1,1000,6,5,0,0,0,0,,1,x,foot\n"     // 1
                     "mbt,a,Mbt,mbt,mbt,1,1000,60,40,10,6,4,2,,1,x,tracked\n"               // 2
                     "ifv,a,Ifv,ifv,ifv,1,1000,60,40,10,6,4,2,,1,x,tracked\n"               // 3
                     "apc,a,Apc,apc,apc,1,1000,60,40,10,6,4,2,,1,x,wheeled\n"               // 4
                     "truck,a,Truck,truck,logistics,1,1000,60,40,1,1,1,1,,1,x,wheeled\n"    // 5
                     "gun,a,Gun,artillery,artillery,1,1000,60,40,1,1,1,1,,1,x,tracked\n"    // 6
                     "aa,a,Aa,aa,air_defence,1,1000,60,40,1,1,1,1,,1,x,tracked\n"           // 7
                     "heli,a,Heli,helicopter,uav,1,1000,200,200,1,1,1,1,,1,x,air\n"         // 8
                     "uav,a,Uav,drone,uav,1,1,120,120,0,0,0,0,,1,x,air\n"                   // 9
                     "rifleman,a,Rifleman,infantry,rifle,1,1000000,6,5,0,0,0,0,rifle,1,x,foot\n"    // 10
                     "mbtgun,a,MbtGun,mbt,mbt,1,1000000,60,40,10,6,4,2,rifle,1,x,tracked\n"         // 11
                     "mbtatgm,a,MbtAtgm,mbt,mbt,1,1000000,60,40,10,6,4,2,atgm_light,1,x,tracked\n"; // 12

enum : std::uint32_t { Section, Sapper, Mbt, Ifv, Apc, Truck, Gun, Aa, Heli, Uav, Rifleman, MbtGun, MbtAtgm };

constexpr int kProne = 0, kCrouched = 1, kStanding = 2; // World::Stance

std::string repoCombatRules() {
    std::ifstream in(std::string(CONTENTION_DATA_DIR) + "/combat_rules.json", std::ios::binary);
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

DataLoadResult load(const std::string& rules) {
    DataLoadResult r;
    parseTestFormations(r);
    parseWeaponsCsv(kWeapons, "w", r);
    parseUnitsCsv(kUnits, "u", r);
    parseTestMobility(r);
    parseCombatRulesJson(rules, "combat_rules.json", r);
    return r;
}

const DataTables& tables() {
    static const DataLoadResult r = load(repoCombatRules());
    REQUIRE(r.ok());
    return r.tables;
}

// The tables with height in sight switched off, as `enabled: false` loads it (T-HLOS-8), and as an absent
// block loads it (all defaults): the World reads only HeightSightRules::enabled and the numbers behind it.
enum class Hs { On, Off, Absent };
std::unique_ptr<DataTables> tablesFor(Hs mode) {
    auto t = std::make_unique<DataTables>(tables());
    if (mode == Hs::Off) t->combat->heightSight.enabled = false;
    if (mode == Hs::Absent) t->combat->heightSight = HeightSightRules{};
    return t;
}

// The value of `key` in the top-level object of `text`: [start, end) of its value, brace-matched (the
// height_sight block has no braces inside strings).
std::pair<std::size_t, std::size_t> blockSpan(const std::string& text, const std::string& key) {
    const std::size_t k = text.find("\"" + key + "\"");
    REQUIRE(k != std::string::npos);
    const std::size_t open = text.find('{', k);
    int depth = 0;
    for (std::size_t i = open; i < text.size(); ++i) {
        if (text[i] == '{') ++depth;
        if (text[i] == '}' && --depth == 0) return {open, i + 1};
    }
    FAIL("unbalanced block");
    return {0, 0};
}

std::string blockText(const std::string& text) {
    const auto [a, b] = blockSpan(text, "height_sight");
    return text.substr(a, b - a);
}

std::string withBlock(const std::string& text, const std::string& block) {
    const auto [a, b] = blockSpan(text, "height_sight");
    return text.substr(0, a) + block + text.substr(b);
}

// The repository's rules without the height_sight block (the member and the comma before it).
std::string withoutBlock(const std::string& text) {
    const std::size_t k = text.find("\"height_sight\"");
    REQUIRE(k != std::string::npos);
    const std::size_t comma = text.rfind(',', k);
    const auto [a, b] = blockSpan(text, "height_sight");
    return text.substr(0, comma) + text.substr(b);
}

const char* kBlock = R"({"doc": "x", "enabled": true,
    "stance_m": {"standing": 1.6, "crouched": 1.1, "prone": 0.4},
    "class_m": {"mbt": {"sight_m": 2.4, "hull_m": 1.6}, "ifv": {"sight_m": 2.6, "hull_m": 1.9},
                "apc": {"sight_m": 2.3, "hull_m": 1.9}, "truck": {"sight_m": 2.5, "hull_m": 2.0},
                "artillery": {"sight_m": 2.3, "hull_m": 1.8}, "aa": {"sight_m": 2.6, "hull_m": 1.9}},
    "aim_point_m": 2.0, "hull_down": {"hit_mult": 0.5}})";

std::string replaced(std::string s, const std::string& from, const std::string& to) {
    const std::size_t at = s.find(from);
    REQUIRE(at != std::string::npos);
    return s.replace(at, from.size(), to);
}

GameplayGrid flatGrid(std::uint32_t w, std::uint32_t h) {
    auto g = GameplayGrid::create(w, h);
    REQUIRE(g);
    g->rebuildCosts(openRules());
    return *g;
}

// Every cell of column x at `metres` (a bank across the line, height-sight.md 8.1).
void bankColumn(GameplayGrid& g, std::uint32_t x, Scalar metres) {
    for (std::uint32_t y = 0; y < g.height(); ++y)
        g.setHeight(x, y, metres);
}

void bankRow(GameplayGrid& g, std::uint32_t y, Scalar metres) {
    for (std::uint32_t x = 0; x < g.width(); ++x)
        g.setHeight(x, y, metres);
}

Scalar los(const GameplayGrid& g, CellXY a, CellXY b, Scalar ha, Scalar hb, bool shortcut = true) {
    return losOpacity(&g, *tables().combat, a, b, {}, false, {}, {ha, hb, shortcut});
}

// maps.md 2's ridge as height-sight.md 8.2 lays it along a column: H(x) = 8 x (1 - d^2 / 160^2) for
// d = |(2x + 1) - 601| m < 160 m, else 0; integers, then one double multiply and divide, then Scalar.
Scalar ridge(std::uint32_t x) {
    const std::int64_t d = std::int64_t(2 * x + 1) - 601;
    const std::int64_t w2 = 160 * 160;
    if (d * d >= w2) return 0;
    return static_cast<Scalar>(8.0 * double(w2 - d * d) / double(w2));
}

Command spawnCmd(PlayerId p, Vec2 at, std::uint32_t unitType, Tick t = 0) {
    return {.tick = t, .player = p, .type = CommandType::SpawnSquad, .target = at, .unitType = unitType};
}

int countEvents(const World& w, CombatEventType type, std::uint32_t shooter = kNoSoldier) {
    int n = 0;
    for (const auto& e : w.events())
        n += e.type == type && (shooter == kNoSoldier || e.shooter == shooter);
    return n;
}

} // namespace

TEST_CASE("height sight: the repository block loads, hashes only when on, and bad values are refused") {
    const CombatRules& c = *tables().combat;
    const HeightSightRules& hs = c.heightSight;
    CHECK(hs.enabled);
    CHECK(hs.standingM == Scalar(1.6));
    CHECK(hs.crouchedM == Scalar(1.1));
    CHECK(hs.proneM == Scalar(0.4));
    const auto sight = [&](UnitClass k) { return hs.classM[static_cast<std::size_t>(k)]; };
    CHECK(sight(UnitClass::Mbt).sightM == Scalar(2.4));
    CHECK(sight(UnitClass::Mbt).hullM == Scalar(1.6));
    CHECK(sight(UnitClass::Ifv).sightM == Scalar(2.6));
    CHECK(sight(UnitClass::Apc).sightM == Scalar(2.3));
    CHECK(sight(UnitClass::Truck).sightM == Scalar(2.5));
    CHECK(sight(UnitClass::Artillery).sightM == Scalar(2.3));
    CHECK(sight(UnitClass::AirDefence).sightM == Scalar(2.6));
    CHECK(sight(UnitClass::AirDefence).hullM == Scalar(1.9));
    CHECK(sight(UnitClass::Infantry).sightM == 0); // only the ground vehicle classes have a row
    CHECK(hs.aimPointM == Scalar(2.0));
    CHECK(hs.hullDownHitMult == Scalar(0.5));

    // Absent or switched off: no rule, and the content hash of the tables without the block (4).
    const std::string repo = repoCombatRules();
    const DataLoadResult absent = load(withoutBlock(repo));
    REQUIRE(absent.ok());
    CHECK_FALSE(absent.tables.combat->heightSight.enabled);
    const DataLoadResult off =
        load(withBlock(repo, replaced(blockText(repo), "\"enabled\": true", "\"enabled\": false")));
    REQUIRE(off.ok());
    CHECK_FALSE(off.tables.combat->heightSight.enabled);
    CHECK(off.tables.combat->heightSight.standingM == Scalar(1.6)); // parsed, not read
    CHECK(off.tables.contentHash() == absent.tables.contentHash());
    CHECK(tables().contentHash() != absent.tables.contentHash());
    // On, every number is hashed: one changed number moves the hash; off, it does not.
    const DataLoadResult block = load(withBlock(repo, kBlock));
    REQUIRE(block.ok());
    CHECK(block.tables.contentHash() == tables().contentHash());
    for (const auto& [from, to] :
         {std::pair<std::string, std::string>{"\"standing\": 1.6", "\"standing\": 1.7"},
          {"\"crouched\": 1.1", "\"crouched\": 1.2"},
          {"\"prone\": 0.4", "\"prone\": 0.5"},
          {"\"sight_m\": 2.5", "\"sight_m\": 2.7"},
          {"\"hull_m\": 2.0", "\"hull_m\": 2.1"},
          {"\"aim_point_m\": 2.0", "\"aim_point_m\": 2.5"},
          {"\"hit_mult\": 0.5", "\"hit_mult\": 0.6"}}) {
        CAPTURE(to);
        const DataLoadResult moved = load(withBlock(repo, replaced(kBlock, from, to)));
        REQUIRE(moved.ok());
        CHECK(moved.tables.contentHash() != tables().contentHash());
        const DataLoadResult movedOff = load(
            withBlock(repo, replaced(replaced(kBlock, from, to), "\"enabled\": true", "\"enabled\": false")));
        REQUIRE(movedOff.ok());
        CHECK(movedOff.tables.contentHash() == absent.tables.contentHash());
    }

    // Refused: each with its path.
    for (const auto& [from, to, path] :
         {std::tuple<std::string, std::string, std::string>{"\"prone\": 0.4", "\"prone\": 1.1",
                                                            "height_sight.stance_m"},
          {"\"standing\": 1.6", "\"standing\": 1.0", "height_sight.stance_m"},
          {"\"hull_m\": 2.0", "\"hull_m\": 2.6", "height_sight.class_m.truck.hull_m"},
          {"\"sight_m\": 2.4", "\"sight_m\": 0", "height_sight.class_m.mbt.sight_m"},
          {"\"standing\": 1.6", "\"standing\": 6.5", "height_sight.stance_m.standing"},
          {"\"aim_point_m\": 2.0", "\"aim_point_m\": -1", "height_sight.aim_point_m"},
          {"\"aim_point_m\": 2.0", "\"aim_point_m\": 2.0, \"extra\": 1", "height_sight"},
          {"\"hit_mult\": 0.5", "\"hit_mult\": 1.5", "height_sight.hull_down.hit_mult"},
          {"\"enabled\": true", "\"enabled\": 1", "height_sight.enabled"},
          {"\"aa\": {\"sight_m\": 2.6, \"hull_m\": 1.9}",
           "\"helicopter\": {\"sight_m\": 2.6, \"hull_m\": 1.9}", "height_sight.class_m"}}) {
        CAPTURE(to);
        const DataLoadResult bad = load(withBlock(repo, replaced(kBlock, from, to)));
        CHECK_FALSE(bad.ok());
        bool named = false;
        for (const std::string& e : bad.errors)
            named = named || e.find(path) != std::string::npos;
        CHECK(named);
    }
    CHECK_FALSE(load(withBlock(repo, "[]")).ok());
}

TEST_CASE("height sight: T-HLOS-1 a bank across the line (8.1), both ways, with and without heights") {
    auto g = flatGrid(256, 64);
    bankColumn(g, 100, Scalar(1.3));
    const CellXY o{50, 32}, t{150, 32};
    struct Row {
        Scalar ho, ht;
        bool seen;
    };
    for (const Row r : {Row{1.1f, 1.6f, true}, Row{1.1f, 1.1f, false}, Row{1.1f, 0.4f, false},
                        Row{1.6f, 1.6f, true}, Row{2.4f, 0.4f, true}}) {
        CAPTURE(r.ho);
        CAPTURE(r.ht);
        const Scalar expect = r.seen ? Scalar(0) : Scalar(1); // open ground: the built opacity is 0
        for (const bool shortcut : {true, false}) {
            CHECK(los(g, o, t, r.ho, r.ht, shortcut) == expect);
            CHECK(los(g, t, o, r.ht, r.ho, shortcut) == expect); // ends swapped, the heights with them
        }
        CHECK(los(g, o, t, -1, -1) == 0);   // no heights: the 2D bits
        CHECK(los(g, o, t, r.ho, -1) == 0); // one negative height means none
        CHECK(los(g, o, t, -1, r.ht) == 0);
    }
    // Each height belongs to its end: (0.4, 2.4) is the MBT row seen from the other side, (1.6, 0.4) is not
    // (2.4, 0.4).
    CHECK(los(g, o, t, 0.4f, 2.4f) == 0);
    CHECK(los(g, o, t, 1.6f, 0.4f) == 1);
    // "Greater than": ground exactly at the ray's height does not block (1.5 = 1.0 + (2.0 - 1.0) x 0.5, exact
    // in float); a hair higher does.
    auto e = flatGrid(256, 64);
    bankColumn(e, 100, Scalar(1.5));
    CHECK(los(e, o, t, 1.0f, 2.0f) == 0);
    CHECK(los(e, o, t, 1.0f, 1.99f) == 1);
    // The same edge on a 4,000-cell (8 km) ray, both ways: L2 = 16,000,000 and t = 8,000,000 at the middle
    // cell are exact in float (under 2^24), so f is exactly 0.5 and the ground at exactly 1.5 does not block.
    auto far = flatGrid(4096, 64);
    far.setHeight(2000, 32, Scalar(1.5));
    CHECK(los(far, {0, 32}, {4000, 32}, 1.0f, 2.0f) == 0);
    CHECK(los(far, {4000, 32}, {0, 32}, 2.0f, 1.0f) == 0);
    far.setHeight(2000, 32, Scalar(1.5) + std::numeric_limits<Scalar>::epsilon()); // the next float up
    CHECK(los(far, {0, 32}, {4000, 32}, 1.0f, 2.0f) == 1);
    CHECK(los(far, {4000, 32}, {0, 32}, 2.0f, 1.0f) == 1);
    // A = B is never blocked, and the end cells never block: a bank under either end.
    CHECK(los(g, {100, 32}, {100, 32}, 0.4f, 0.4f) == 0);
    CHECK(los(g, {100, 32}, {120, 32}, 0.4f, 0.4f) == 0);
    CHECK(los(g, {80, 32}, {100, 32}, 0.4f, 0.4f) == 0);
}

TEST_CASE("height sight: a relief-blocked ray is exactly 1 whatever the built sum; clear, the built bits") {
    auto g = flatGrid(256, 64);
    for (std::uint32_t x = 60; x <= 70; ++x)
        for (std::uint32_t y = 0; y < 64; ++y)
            g.setTerrain(x, y, TerrainClass::Forest);
    const CellXY o{50, 32}, t{150, 32};
    const Scalar built = los(g, o, t, -1, -1);
    REQUIRE(built > 0);
    CHECK(los(g, o, t, 1.1f, 1.1f) == built); // no relief: the same bits, shortcut or walked
    CHECK(los(g, o, t, 1.1f, 1.1f, false) == built);
    bankColumn(g, 100, Scalar(1.3));
    CHECK(los(g, o, t, 1.1f, 1.1f) == 1); // the wood before the bank does not add to it
    for (std::uint32_t y = 0; y < 64; ++y)
        g.setFeature(110, y, Feature::Building); // a building after it: still exactly 1
    CHECK(los(g, o, t, 1.1f, 1.1f) == 1);
    CHECK(los(g, o, t, -1, -1) > 1);
}

TEST_CASE("height sight: T-HLOS-2 the crest, the military crest and the dead ground (8.2)") {
    auto g = flatGrid(512, 64);
    for (std::uint32_t x = 0; x < 512; ++x)
        for (std::uint32_t y = 0; y < 64; ++y)
            g.setHeight(x, y, ridge(x));
    REQUIRE(ridge(300) == Scalar(8));
    REQUIRE(ridge(340) == Scalar(6));
    REQUIRE(ridge(380) == 0);
    const Scalar c = 1.1f;
    struct Row {
        std::int32_t o, t;
        bool seen;
    };
    for (const Row r :
         {Row{300, 340, true}, Row{300, 350, true}, Row{300, 370, false}, Row{300, 380, false},
          Row{300, 400, false}, Row{330, 370, true}, Row{330, 380, true}, Row{330, 400, true}}) {
        CAPTURE(r.o);
        CAPTURE(r.t);
        for (const bool shortcut : {true, false}) {
            CHECK((los(g, {r.o, 32}, {r.t, 32}, c, c, shortcut) == 0) == r.seen);
            CHECK((los(g, {r.t, 32}, {r.o, 32}, c, c, shortcut) == 0) == r.seen);
        }
    }
    // Reverse slope: a tank's sights (2.4) at x = 400 see a standing man (1.6) 20 m behind the top, not 30 m
    // or 40 m behind it; and a crouched man on the flat does not see a crouched man on the crest.
    CHECK(los(g, {400, 32}, {290, 32}, 2.4f, 1.6f) == 0);
    CHECK(los(g, {400, 32}, {285, 32}, 2.4f, 1.6f) == 1);
    CHECK(los(g, {400, 32}, {280, 32}, 2.4f, 1.6f) == 1);
    CHECK(los(g, {400, 32}, {300, 32}, c, c) == 1);
}

TEST_CASE("height sight: T-HLOS-3 stance in spotting (normal, careful, still, pinned)") {
    enum class Case { Normal, Careful, Still, Pinned };
    for (const bool bank : {true, false})
        for (const Hs mode : {Hs::On, Hs::Off, Hs::Absent})
            for (const Case k : {Case::Normal, Case::Careful, Case::Still, Case::Pinned}) {
                CAPTURE(bank);
                CAPTURE(static_cast<int>(mode));
                CAPTURE(static_cast<int>(k));
                auto g = flatGrid(256, 64);
                if (bank) bankColumn(g, 87, Scalar(1.3));
                const auto data = tablesFor(mode);
                World w({.seed = 1, .data = data.get(), .grid = &g});
                WorldTestAccess::spawnUnchecked(w, 0, {101, 65}, 1); // O, cell (50, 32)
                WorldTestAccess::spawnUnchecked(w, 1, {249, 65}, 1); // T, cell (124, 32), 148 m
                WorldTestAccess::place(w, 0, {101, 65});
                WorldTestAccess::place(w, 1, {249, 65});
                if (k != Case::Still) {
                    Command m{
                        .tick = 0, .player = 1, .type = CommandType::Move, .squad = 1, .target = {249, 115}};
                    m.pace = k == Case::Careful ? MovePace::Careful : MovePace::Normal;
                    w.submit(m);
                }
                Tick spotted = kNeverTick;
                for (int i = 0; i < 200 && spotted == kNeverTick; ++i) {
                    if (k == Case::Pinned) // re-applied so recovery cannot unpin him (70: pinned, not broken)
                        WorldTestAccess::setSuppression(w, 1, 70, SuppressionState::Pinned, w.tick(),
                                                        std::nullopt);
                    const Tick now = w.tick();
                    w.step();
                    if (w.spottedBy(0, 1)) spotted = now;
                }
                // The bank decides only with the rule on: (a) standing 1.6 against crouched 1.1 is seen.
                const bool hidden = bank && mode == Hs::On && k != Case::Normal;
                if (hidden) {
                    CHECK(spotted == kNeverTick);
                } else {
                    REQUIRE(spotted != kNeverTick);
                    CHECK(spotted <= (k == Case::Still ? 0u : 10u)); // the first spotting tick after he moves
                }
            }
}

TEST_CASE("height sight: h(s) of every class and stance, and none when the rule is off") {
    auto g = flatGrid(256, 64);
    const auto data = tablesFor(Hs::On);
    World w({.seed = 1, .data = data.get(), .grid = &g});
    for (std::uint32_t u = 0; u <= Rifleman; ++u)
        w.submit(spawnCmd(0, {Scalar(21 + 10 * u), 65}, u));
    w.step();
    // Squads in spawn order; the section is four men (soldiers 0-3), every other unit one.
    const auto man = [&](std::uint32_t u) { return w.squads()[u].members.front(); };
    for (std::uint32_t s = 0; s < w.squads().size(); ++s)
        for (const auto m : w.squads()[s].members)
            WorldTestAccess::setMoved(w, m, false);
    CHECK(w.sightHeight(man(Mbt)) == Scalar(2.4));
    CHECK(w.sightHeight(man(Ifv)) == Scalar(2.6));
    CHECK(w.sightHeight(man(Apc)) == Scalar(2.3));
    CHECK(w.sightHeight(man(Truck)) == Scalar(2.5));
    CHECK(w.sightHeight(man(Gun)) == Scalar(2.3));
    CHECK(w.sightHeight(man(Aa)) == Scalar(2.6));
    CHECK(w.sightHeight(man(Heli)) < 0); // outside ground sight
    CHECK(w.sightHeight(man(Uav)) < 0);
    // A vehicle has its sights whatever it is doing.
    WorldTestAccess::setMoved(w, man(Mbt), true);
    WorldTestAccess::setSuppression(w, man(Mbt), 70, SuppressionState::Pinned, 0, std::nullopt);
    CHECK(w.sightHeight(man(Mbt)) == Scalar(2.4));
    // Infantry and engineers: still = crouched.
    for (const std::uint32_t u : {Section, Sapper, Rifleman}) {
        CAPTURE(u);
        const std::uint32_t i = man(u);
        CHECK(w.sightHeight(i) == Scalar(1.1));
        WorldTestAccess::setMoved(w, i, true);
        for (const MovePace p : {MovePace::Normal, MovePace::Fast})
            for (const bool broken : {false, true}) {
                WorldTestAccess::setPace(w, u, p);
                WorldTestAccess::setBroken(w, u, broken);
                CHECK(w.sightHeight(i) == Scalar(1.6)); // moving at normal or fast: standing
            }
        WorldTestAccess::setPace(w, u, MovePace::Careful);
        WorldTestAccess::setBroken(w, u, false);
        CHECK(w.sightHeight(i) == Scalar(1.1)); // careful: crouched
        WorldTestAccess::setBroken(w, u, true);
        CHECK(w.sightHeight(i) == Scalar(1.6)); // broken: fast, whatever the ordered pace
        WorldTestAccess::setSuppression(w, i, 70, SuppressionState::Pinned, 0, std::nullopt);
        CHECK(w.sightHeight(i) == Scalar(0.4)); // pinned: prone, first of all
        WorldTestAccess::setMoved(w, i, false);
        CHECK(w.sightHeight(i) == Scalar(0.4));
        WorldTestAccess::setSuppression(w, i, 30, SuppressionState::Suppressed, 0, std::nullopt);
        CHECK(w.sightHeight(i) == Scalar(1.1)); // suppressed but not pinned: as unsuppressed
        WorldTestAccess::setBroken(w, u, false);
    }
    CHECK(WorldTestAccess::stanceHeight(w, kProne) == Scalar(0.4));
    CHECK(WorldTestAccess::stanceHeight(w, kCrouched) == Scalar(1.1));
    CHECK(WorldTestAccess::stanceHeight(w, kStanding) == Scalar(1.6));

    // Off (enabled false or absent), without a grid, without combat rules: no height for anyone.
    for (const Hs mode : {Hs::Off, Hs::Absent}) {
        const auto off = tablesFor(mode);
        World o({.seed = 1, .data = off.get(), .grid = &g});
        o.submit(spawnCmd(0, {21, 65}, Mbt));
        o.submit(spawnCmd(0, {41, 65}, Rifleman));
        o.step();
        CHECK(o.sightHeight(0) < 0);
        CHECK(o.sightHeight(1) < 0);
        CHECK(WorldTestAccess::stanceHeight(o, kCrouched) < 0);
    }
    World noGrid({.seed = 1, .data = data.get()});
    noGrid.submit(spawnCmd(0, {21, 65}, Rifleman));
    noGrid.step();
    CHECK(noGrid.sightHeight(0) < 0);
    World plain({.seed = 1});
    WorldTestAccess::spawnUnchecked(plain, 0, {21, 65}, 1);
    CHECK(plain.sightHeight(0) < 0);
    CHECK(w.sightHeight(99999) < 0); // no such soldier
}

namespace {

// T-HLOS-4: buildings.md 15's B0 (cells x 50..59, y 50..55, 2 floors) on a 128 x 128 grid; a one-man squad
// garrisons it as T-BLD-2 (slot (55, 55), floor 1); an enemy crouched at cell (55, 105), 100 m north; a bank
// across row 80, half way, at `bank` metres.
struct Garrison {
    GameplayGrid grid;
    std::vector<MapBuilding> buildings;
    DataTables data;
    std::unique_ptr<World> w;
};

const DataTables& garrisonTables() {
    static const DataTables t = [] {
        DataLoadResult r = loadDataDirectory(CONTENTION_DATA_DIR);
        REQUIRE(r.ok());
        DataTables d = r.tables;
        applyFixtureBuildingRules(d);
        return d;
    }();
    return t;
}

std::unique_ptr<Garrison> garrisonRig(Scalar bank, Hs mode = Hs::On) {
    auto g = GameplayGrid::create(128, 128);
    REQUIRE(g);
    std::vector<MapBuilding> buildings = {{.id = "b",
                                           .kind = "house",
                                           .heightM = 7,
                                           .polygon = {{100, 100}, {120, 100}, {120, 112}, {100, 112}}}};
    for (const CellXY c : polygonCells(buildings[0].polygon, 128))
        g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), Feature::Building);
    if (bank > 0) bankRow(*g, 80, bank);
    g->rebuildCosts(openRules());
    auto r = std::make_unique<Garrison>(Garrison{*g, std::move(buildings), garrisonTables(), nullptr});
    // A deep copy (Garrison::data is a DataTables by value; CombatRules is held by value in its optional), so
    // the shared garrisonTables() keep the rule on.
    if (mode == Hs::Off) r->data.combat->heightSight.enabled = false;
    r->w = std::make_unique<World>(
        WorldConfig{.seed = 7, .data = &r->data, .grid = &r->grid, .buildings = &r->buildings});
    return r;
}

} // namespace

TEST_CASE("height sight: T-HLOS-4 a man upstairs sees over a bank that hides him downstairs") {
    for (const Hs mode : {Hs::On, Hs::Off})
        for (const Scalar bank : {Scalar(2.5), Scalar(0)})
            for (const std::int32_t floor : {1, 0}) {
                CAPTURE(static_cast<int>(mode));
                CAPTURE(bank);
                CAPTURE(floor);
                const bool on = mode == Hs::On;
                auto r = garrisonRig(bank, mode);
                World& w = *r->w;
                WorldTestAccess::spawnUnchecked(w, 0, {111, 79}, 1);
                WorldTestAccess::place(w, 0, {111, 79});
                w.submit({.tick = 0,
                          .player = 0,
                          .type = CommandType::Garrison,
                          .squad = 0,
                          .target = {110, 106}});
                for (int k = 0; k < 400 && w.squadGarrison(0).state != GarrisonState::Garrisoned; ++k)
                    w.step();
                REQUIRE(w.squadGarrison(0).state == GarrisonState::Garrisoned);
                REQUIRE(w.soldierSlot(0));
                REQUIRE(w.soldierSlot(0)->cell == CellXY{55, 55});
                REQUIRE(w.soldierSlot(0)->floor == 1);
                WorldTestAccess::setSlotFloor(w, 0, floor); // the same facade cell, the storey under test
                w.stepN(2);                                 // he has not moved since he entered: crouched
                if (on) {
                    CHECK(w.sightHeight(0) == doctest::Approx(floor == 1 ? 4.6 : 1.1)); // 1.1 + floor x 3.5
                    CHECK(w.sightHeight(0) == Scalar(1.1) + Scalar(floor) * Scalar(3.5));
                } else {
                    CHECK(w.sightHeight(0) < 0); // T-HLOS-8: no heights
                }
                WorldTestAccess::spawnUnchecked(w, 1, {111, 211}, 1); // the enemy, cell (55, 105)
                WorldTestAccess::place(w, 1, {111, 211});
                bool seen = false;
                for (int k = 0; k < 60 && !seen; ++k) {
                    w.step();
                    seen = w.spottedBy(0, 1);
                }
                REQUIRE(w.soldierSlot(0));
                CHECK(w.soldierSlot(0)->floor == floor); // no reslot moved him
                // z at the bank: (4.6 + 1.1) / 2 = 2.85 > 2.5 upstairs; 1.1 < 2.5 downstairs.
                // T-HLOS-8: off, the bank is not there for the rule.
                CHECK(seen == (!on || bank == 0 || floor == 1));
            }
    CHECK(garrisonTables().combat->heightSight.enabled); // the Off copies left the shared tables alone
}

namespace {

// T-HLOS-5: two armed rifle sections 150 m apart on open ground (T-SPOT-3's shape), a bank across column 57
// between them; shots over `ticks` and the tick of the first.
int shotsOverBank(Scalar bank, Hs mode, int ticks, Tick* first) {
    auto g = flatGrid(256, 128);
    if (bank > 0) bankColumn(g, 57, bank);
    const auto data = tablesFor(mode);
    World w({.seed = 3, .data = data.get(), .grid = &g});
    w.submit(spawnCmd(0, GameplayGrid::cellCentre(20, 50), Section));
    w.submit(spawnCmd(1, GameplayGrid::cellCentre(95, 50), Section));
    int shots = 0;
    *first = kNeverTick;
    for (int i = 0; i < ticks; ++i) {
        const Tick now = w.tick();
        w.step();
        const int n = countEvents(w, CombatEventType::Shot);
        if (n > 0 && *first == kNeverTick) *first = now;
        shots += n;
    }
    return shots;
}

} // namespace

TEST_CASE("height sight: T-HLOS-5 no shot over a 2 m bank; remove it and shots begin within 5 ticks") {
    Tick first = 0;
    CHECK(shotsOverBank(Scalar(2), Hs::On, 600, &first) == 0);
    CHECK(shotsOverBank(Scalar(0), Hs::On, 600, &first) > 0);
    CHECK(first < 5);
    // T-HLOS-8: off, the bank is not there for the rule.
    for (const Hs mode : {Hs::Off, Hs::Absent}) {
        CHECK(shotsOverBank(Scalar(2), mode, 600, &first) > 0);
        CHECK(first < 5);
    }
}

namespace {

// A rifleman at cell (20, 50) (soldier 0) and two enemy riflemen (1 at `one`, 2 at cell (20, 110), 120 m
// away), a 1.5 m bank on column 40, rows 40-60. Every squad holds fire through the first step, so no target
// is picked before the rig is placed (a shot then keeps its target through the cooldown); both enemies are
// spotted by force and the shooter's squad is then set to fire at will.
std::unique_ptr<World> bankTargetRig(const GameplayGrid& g, const DataTables* data, CellXY one) {
    auto w = std::make_unique<World>(WorldConfig{.seed = 3, .data = data, .grid = &g});
    w->submit(spawnCmd(0, GameplayGrid::cellCentre(20, 50), Rifleman));
    w->submit(spawnCmd(1, GameplayGrid::cellCentre(std::uint32_t(one.x), std::uint32_t(one.y)), Rifleman));
    w->submit(spawnCmd(1, GameplayGrid::cellCentre(20, 110), Rifleman));
    for (const std::uint32_t s : {0u, 1u, 2u})
        w->submit({.tick = 0,
                   .player = PlayerId(s == 0 ? 0 : 1),
                   .type = CommandType::SetFireMode,
                   .squad = s,
                   .fireMode = FireMode::HoldFire});
    w->step();
    REQUIRE(w->soldierTarget(0) == kNoTarget);
    WorldTestAccess::place(*w, 0, GameplayGrid::cellCentre(20, 50));
    WorldTestAccess::place(*w, 1, GameplayGrid::cellCentre(std::uint32_t(one.x), std::uint32_t(one.y)));
    WorldTestAccess::place(*w, 2, GameplayGrid::cellCentre(20, 110));
    WorldTestAccess::forceSpotted(*w, 0, 1);
    WorldTestAccess::forceSpotted(*w, 0, 2);
    w->submit({.tick = w->tick(),
               .player = 0,
               .type = CommandType::SetFireMode,
               .squad = 0,
               .fireMode = FireMode::FireAtWill});
    w->step(); // the order lands and the shooter picks (and fires: the target is kept through the cooldown)
    return w;
}

} // namespace

TEST_CASE("height sight: target choice and canEngage pass over a man behind a bank for one in the open") {
    for (const Hs mode : {Hs::On, Hs::Off}) {
        CAPTURE(static_cast<int>(mode));
        auto g = flatGrid(256, 128);
        for (std::uint32_t y = 40; y <= 60; ++y)
            g.setHeight(40, y, Scalar(1.5));
        const auto data = tablesFor(mode);
        { // findTarget: the nearer man behind the bank (80 m) is passed over for the one in the open
            auto w = bankTargetRig(g, data.get(), {60, 50});
            CHECK(w->soldierTarget(0) == (mode == Hs::On ? 2u : 1u));
        }
        { // canEngage: a kept target that goes behind the bank is dropped on the next ready tick
            // 1 starts in the open at cell (60, 90) (113 m, nearer than 2) and is picked; then he is put
            // behind the bank at (60, 50) and the shooter's cooldown is cut to 0.
            auto w = bankTargetRig(g, data.get(), {60, 90});
            REQUIRE(w->soldierTarget(0) == 1u);
            WorldTestAccess::place(*w, 1, GameplayGrid::cellCentre(60, 50));
            WorldTestAccess::setCooldown(*w, 0, 0);
            w->step();
            CHECK(w->soldierTarget(0) == (mode == Hs::On ? 2u : 1u));
        }
    }
}

TEST_CASE("height sight: a shot's hit chance reads relief (World::fire)") {
    // Direct fire() calls at a target behind a 1.5 m bank (both crouched): p x (1 - 1) = 0, never a hit; the
    // same shots with the bank gone hit about half the time (acc 0.5, open ground).
    for (const Scalar bank : {Scalar(1.5), Scalar(0)}) {
        CAPTURE(bank);
        auto g = flatGrid(256, 128);
        if (bank > 0) bankColumn(g, 40, bank);
        World w({.seed = 3, .data = &tables(), .grid = &g});
        w.submit(spawnCmd(0, GameplayGrid::cellCentre(20, 50), Rifleman));
        w.submit(spawnCmd(1, GameplayGrid::cellCentre(60, 50), Rifleman));
        for (const std::uint32_t s : {0u, 1u})
            w.submit({.tick = 0,
                      .player = PlayerId(s),
                      .type = CommandType::SetFireMode,
                      .squad = s,
                      .fireMode = FireMode::HoldFire});
        w.step();
        WorldTestAccess::place(w, 0, GameplayGrid::cellCentre(20, 50));
        WorldTestAccess::place(w, 1, GameplayGrid::cellCentre(60, 50));
        w.step(); // a still tick: moved_ clear, both crouched
        for (int k = 0; k < 200; ++k)
            WorldTestAccess::fire(w, 0, 1);
        REQUIRE(countEvents(w, CombatEventType::Shot, 0) == 200);
        const int hits = countEvents(w, CombatEventType::Hit, 0);
        if (bank > 0)
            CHECK(hits == 0);
        else
            CHECK(hits > 0);
    }
}

TEST_CASE("height sight: T-HLOS-7 the observed check reads relief at the aim point's 2 m") {
    for (const Hs mode : {Hs::On, Hs::Off, Hs::Absent})
        for (const Scalar bank : {Scalar(3), Scalar(1.3), Scalar(0)}) {
            CAPTURE(static_cast<int>(mode));
            CAPTURE(bank);
            auto g = flatGrid(256, 64);
            if (bank > 0) bankColumn(g, 135, bank);
            const auto data = tablesFor(mode);
            World w({.seed = 1, .data = data.get(), .grid = &g});
            WorldTestAccess::spawnUnchecked(w, 0, {101, 65}, 1); // o, cell (50, 32), still: crouched
            WorldTestAccess::place(w, 0, {101, 65});
            w.step();
            WorldTestAccess::setMoved(w, 0, false);
            const Vec2 p = GameplayGrid::cellCentre(150, 32); // 200 m
            // Ray height at the bank: 1.1 + (2.0 - 1.1) x 0.85 = 1.865.
            CHECK(WorldTestAccess::observed(w, 0, p) == (mode != Hs::On || bank < Scalar(1.865)));
        }
}

TEST_CASE("height sight: the cue's projected form judges the man at the previewed pace") {
    // An enemy watcher (spotted) crouched at cell (50, 32); our man still at cell (124, 32) behind a 1.3 m
    // bank half way (T-HLOS-3's geometry). Projected at normal or fast he stands (seen), careful he is
    // crouched (not); the plain form reads him as he is now, still (not seen).
    for (const Hs mode : {Hs::On, Hs::Off}) {
        CAPTURE(static_cast<int>(mode));
        auto g = flatGrid(256, 64);
        bankColumn(g, 87, Scalar(1.3));
        const auto data = tablesFor(mode);
        World w({.seed = 1, .data = data.get(), .grid = &g});
        WorldTestAccess::spawnUnchecked(w, 1, {101, 65}, 1); // 0: the enemy
        WorldTestAccess::spawnUnchecked(w, 0, {249, 65}, 1); // 1: ours
        WorldTestAccess::place(w, 0, {101, 65});
        WorldTestAccess::place(w, 1, {249, 65});
        w.step();
        WorldTestAccess::forceSpotted(w, 0, 0);
        WorldTestAccess::setMoved(w, 0, false);
        WorldTestAccess::setMoved(w, 1, false);
        const Vec2 at{249, 65};
        const bool on = mode == Hs::On;
        CHECK(w.knownEnemySees(0, 1, at, MovePace::Normal));
        CHECK(w.knownEnemySees(0, 1, at, MovePace::Fast));
        CHECK(w.knownEnemySees(0, 1, at, MovePace::Careful) == !on);
        CHECK(w.knownEnemySees(0, 1, at) == !on); // still: crouched
        // A broken squad's careful Move is fast: standing.
        WorldTestAccess::setBroken(w, 1, true);
        CHECK(w.knownEnemySees(0, 1, at, MovePace::Careful));
        WorldTestAccess::setBroken(w, 1, false);
        // Pinned is not projected (#1306): a pinned man previewing a normal Move stands.
        WorldTestAccess::setSuppression(w, 1, 70, SuppressionState::Pinned, w.tick(), std::nullopt);
        CHECK(w.knownEnemySees(0, 1, at, MovePace::Normal));
    }
}

TEST_CASE("height sight: cover rank reads relief at the stance each caller passes") {
    // Q crouched at cell (50, 6); a 0.8 m hump at cells (50..51, 56). A cell right behind it is hidden from
    // Q for a man lying flat (z ~ 0.41) and not for a crouched or standing one.
    auto g = flatGrid(128, 128);
    g.setHeight(50, 56, Scalar(0.8));
    g.setHeight(51, 56, Scalar(0.8));
    World w({.seed = 1, .data = &tables(), .grid = &g});
    const CellXY q{50, 6}, behind{50, 57}, open{54, 57};
    CHECK(WorldTestAccess::coverRankAs(w, behind, q, kProne) == 2);
    CHECK(WorldTestAccess::coverRankAs(w, behind, q, kCrouched) == 0);
    CHECK(WorldTestAccess::coverRankAs(w, behind, q, kStanding) == 0);
    CHECK(WorldTestAccess::coverRank(w, behind, q) == 0); // the default is crouched
    CHECK(WorldTestAccess::coverRankAs(w, open, q, kProne) == 0);
    // A taller bank hides a crouched man too, and the default rank sees it (a new World: it reads the grid
    // as it was when it was made).
    g.setHeight(50, 56, Scalar(1.3));
    World t({.seed = 1, .data = &tables(), .grid = &g});
    CHECK(WorldTestAccess::coverRank(t, behind, q) == 2);
    CHECK(WorldTestAccess::coverRankAs(t, behind, q, kStanding) == 0);
    // Q is crouched whatever c is: a 1.3 m bank right in front of Q hides even a standing man's cell from
    // him (the ray is ~1.11 m high there).
    auto front = flatGrid(128, 128);
    front.setHeight(50, 7, Scalar(1.3));
    World f({.seed = 1, .data = &tables(), .grid = &front});
    CHECK(WorldTestAccess::coverRankAs(f, behind, q, kStanding) == 2);
    // Off: the 2D rank, whatever the stance.
    const auto off = tablesFor(Hs::Off);
    World o({.seed = 1, .data = off.get(), .grid = &g});
    CHECK(WorldTestAccess::coverRankAs(o, behind, q, kProne) == 0);
    CHECK(WorldTestAccess::coverRank(o, behind, q) == 0);
}

TEST_CASE("height sight: T-HLOS-9 the shortcut skips every ray of a flat map and changes no result") {
    auto g = flatGrid(512, 512);
    REQUIRE(g.heightBound() == 0);
    int tests = 0;
    for (std::int32_t k = 0; k < 2000; ++k) {
        const CellXY a{(k * 37) % 512, (k * 101) % 512}, b{(k * 211 + 7) % 512, (k * 53 + 11) % 512};
        for (const Scalar h : {Scalar(0.4), Scalar(1.1), Scalar(2.6)}) {
            tests += reliefTestRuns(&g, a, b, {h, Scalar(0.4)}) ? 1 : 0;
            tests += reliefTestRuns(&g, a, b, {Scalar(0.4), h}) ? 1 : 0;
        }
    }
    CHECK(tests == 0);
    // Without the shortcut (or with a hill) the test runs; ends at zero height never skip (0 > 0 - 0.01).
    CHECK(reliefTestRuns(&g, {1, 1}, {400, 300}, {Scalar(0.4), Scalar(0.4), false}));
    CHECK(reliefTestRuns(&g, {1, 1}, {400, 300}, {Scalar(0), Scalar(0)}));
    CHECK_FALSE(reliefTestRuns(&g, {1, 1}, {400, 300}, {Scalar(-1), Scalar(0.4)}));
    CHECK_FALSE(reliefTestRuns(&g, {1, 1}, {1, 1}, {Scalar(0.4), Scalar(0.4)}));
    CHECK_FALSE(reliefTestRuns(nullptr, {1, 1}, {400, 300}, {Scalar(0.4), Scalar(0.4)}));
    // The bound: Hmax <= min(zA, zB) - 0.01 skips. For two prone men (0.4) a 0.38 m hump anywhere skips, a
    // 0.395 m one does not (both clear of the 0.39 edge by more than a float's spacing).
    g.setHeight(200, 200, Scalar(0.38));
    CHECK(g.heightBound() == Scalar(0.38));
    CHECK_FALSE(reliefTestRuns(&g, {1, 1}, {400, 300}, {Scalar(0.4), Scalar(0.4)}));
    g.setHeight(200, 200, Scalar(0.395));
    CHECK(reliefTestRuns(&g, {1, 1}, {400, 300}, {Scalar(0.4), Scalar(0.4)}));
    // Lowering a cell keeps the bound (an upper bound, never too low).
    g.setHeight(200, 200, 0);
    CHECK(g.heightBound() == Scalar(0.395));
    // A ridge: a ray whose lower end is on the crest skips, one from the foot does not.
    auto r = flatGrid(512, 64);
    for (std::uint32_t x = 0; x < 512; ++x)
        for (std::uint32_t y = 0; y < 64; ++y)
            r.setHeight(x, y, ridge(x));
    CHECK_FALSE(reliefTestRuns(&r, {300, 10}, {301, 40}, {Scalar(0.4), Scalar(0.4)}));
    CHECK(reliefTestRuns(&r, {300, 10}, {400, 10}, {Scalar(1.1), Scalar(1.1)}));
}

TEST_CASE(
    "height sight: a hand-built table with height in sight on needs a height for every stance and class") {
    const auto bad = [](const std::function<void(HeightSightRules&)>& edit) {
        DataTables t = tables();
        edit(t.combat->heightSight);
        std::string why;
        const auto w = World::create({.seed = 1, .data = &t}, &why);
        return !w && why.find("height_sight") != std::string::npos;
    };
    CHECK_FALSE(bad([](HeightSightRules&) {})); // the repository's numbers
    CHECK(bad([](HeightSightRules& h) { h.standingM = 0; }));
    CHECK(bad([](HeightSightRules& h) { h.crouchedM = -1; }));
    CHECK(bad([](HeightSightRules& h) { h.proneM = std::numeric_limits<Scalar>::quiet_NaN(); }));
    CHECK(bad([](HeightSightRules& h) { h.aimPointM = -0.5f; }));
    CHECK(bad([](HeightSightRules& h) { h.aimPointM = std::numeric_limits<Scalar>::infinity(); }));
    CHECK_FALSE(bad([](HeightSightRules& h) { h.aimPointM = 0; }));
    for (const UnitClass k : {UnitClass::Mbt, UnitClass::Ifv, UnitClass::Apc, UnitClass::Truck,
                              UnitClass::Artillery, UnitClass::AirDefence}) {
        CAPTURE(static_cast<int>(k));
        CHECK(bad([k](HeightSightRules& h) { h.classM[static_cast<std::size_t>(k)].sightM = 0; }));
        // #1324 (height-sight.md 6): a hull above 0 and no higher than the sights.
        CHECK(bad([k](HeightSightRules& h) { h.classM[static_cast<std::size_t>(k)].hullM = 0; }));
        CHECK(bad([k](HeightSightRules& h) {
            h.classM[static_cast<std::size_t>(k)].hullM = std::numeric_limits<Scalar>::quiet_NaN();
        }));
        CHECK(bad([k](HeightSightRules& h) {
            VehicleSightHeight& v = h.classM[static_cast<std::size_t>(k)];
            v.hullM = v.sightM + Scalar(0.1);
        }));
        CHECK_FALSE(bad([k](HeightSightRules& h) {
            VehicleSightHeight& v = h.classM[static_cast<std::size_t>(k)];
            v.hullM = v.sightM; // equal is allowed (the loader's "at most sight_m")
        }));
    }
    // #1324: hull_down.hit_mult scales a probability: [0, 1], both ends allowed.
    CHECK(bad([](HeightSightRules& h) { h.hullDownHitMult = Scalar(-0.1); }));
    CHECK(bad([](HeightSightRules& h) { h.hullDownHitMult = Scalar(1.5); }));
    CHECK(bad([](HeightSightRules& h) { h.hullDownHitMult = std::numeric_limits<Scalar>::quiet_NaN(); }));
    CHECK_FALSE(bad([](HeightSightRules& h) { h.hullDownHitMult = 0; }));
    CHECK_FALSE(bad([](HeightSightRules& h) { h.hullDownHitMult = 1; }));
    // Off, the numbers are never read: no check.
    CHECK_FALSE(bad([](HeightSightRules& h) {
        h.enabled = false;
        h.standingM = 0;
    }));
    CHECK_FALSE(bad([](HeightSightRules& h) {
        h.enabled = false;
        h.classM[static_cast<std::size_t>(UnitClass::Mbt)].hullM = 0;
        h.hullDownHitMult = 2;
    }));
}

// ---- Hull-down (S-HLOS-2, #1324; height-sight.md 6, T-HLOS-10) ----

TEST_CASE("height sight: reliefBlocked() is losOpacity()'s relief step alone") {
    // On 8.2's ridge with no feature, terrain or smoke, a ray is 0 when the relief does not block it and
    // exactly 1 when it does: reliefBlocked() must agree on every pair, both ways, with and without the
    // shortcut of 5.
    auto r = flatGrid(512, 64);
    for (std::uint32_t x = 0; x < 512; ++x)
        for (std::uint32_t y = 0; y < 64; ++y)
            r.setHeight(x, y, ridge(x));
    int blocked = 0, clear = 0;
    for (std::int32_t ax = 240; ax <= 420; ax += 20)
        for (std::int32_t bx = 250; bx <= 430; bx += 30)
            for (const auto& [ha, hb] :
                 {std::pair{Scalar(1.1), Scalar(1.1)}, std::pair{Scalar(2.4), Scalar(0.4)},
                  std::pair{Scalar(1.6), Scalar(2.0)}})
                for (const bool shortcut : {true, false}) {
                    const CellXY a{ax, 10}, b{bx, 40};
                    CAPTURE(ax);
                    CAPTURE(bx);
                    CAPTURE(ha);
                    const Scalar o = los(r, a, b, ha, hb, shortcut);
                    REQUIRE((o == 0 || o == 1));
                    CHECK(reliefBlocked(&r, a, b, {ha, hb, shortcut}) == (o == 1));
                    CHECK(reliefBlocked(&r, b, a, {hb, ha, shortcut}) == (o == 1));
                    (o == 1 ? blocked : clear) += 1;
                }
    CHECK(blocked > 20); // both outcomes are exercised
    CHECK(clear > 20);
    // It reads the relief only: a hedge across a flat line blocks the sum, not the relief.
    auto h = flatGrid(256, 64);
    for (std::uint32_t y = 0; y < 64; ++y)
        h.setFeature(75, y, Feature::Hedge);
    // The shortcut of 5 would skip this flat ray before any cell is read, so it is off here.
    REQUIRE(los(h, {50, 32}, {100, 32}, Scalar(1.1), Scalar(1.1), false) >= Scalar(1));
    REQUIRE(reliefTestRuns(&h, {50, 32}, {100, 32}, {Scalar(1.1), Scalar(1.1), false}));
    CHECK_FALSE(reliefBlocked(&h, {50, 32}, {100, 32}, {Scalar(1.1), Scalar(1.1), false}));
    // No test, no block: a negative height, the same cell, no grid.
    auto bank = flatGrid(256, 64);
    bankColumn(bank, 75, Scalar(3));
    REQUIRE(reliefBlocked(&bank, {50, 32}, {100, 32}, {Scalar(1.1), Scalar(1.1)}));
    CHECK_FALSE(reliefBlocked(&bank, {50, 32}, {100, 32}, {Scalar(-1), Scalar(1.1)}));
    CHECK_FALSE(reliefBlocked(&bank, {50, 32}, {100, 32}, {Scalar(1.1), Scalar(-1)}));
    CHECK_FALSE(reliefBlocked(&bank, {75, 32}, {75, 32}, {Scalar(0.4), Scalar(0.4)}));
    CHECK_FALSE(reliefBlocked(nullptr, {50, 32}, {100, 32}, {Scalar(1.1), Scalar(1.1)}));
}

TEST_CASE("height sight: hull_m of every ground vehicle class, none for the rest and when off") {
    auto g = flatGrid(256, 64);
    const auto data = tablesFor(Hs::On);
    World w({.seed = 1, .data = data.get(), .grid = &g});
    for (std::uint32_t u = 0; u <= Rifleman; ++u)
        w.submit(spawnCmd(0, {Scalar(21 + 10 * u), 65}, u));
    w.step();
    const auto man = [&](std::uint32_t u) { return w.squads()[u].members.front(); };
    // height-sight.md 2.1's hull_m column (data/combat_rules.json), and each the table's own row.
    const auto row = [&](UnitClass c) {
        return data->combat->heightSight.classM[static_cast<std::size_t>(c)].hullM;
    };
    CHECK(w.hullHeight(man(Mbt)) == Scalar(1.6));
    CHECK(w.hullHeight(man(Ifv)) == Scalar(1.9));
    CHECK(w.hullHeight(man(Apc)) == Scalar(1.9));
    CHECK(w.hullHeight(man(Truck)) == Scalar(2.0));
    CHECK(w.hullHeight(man(Gun)) == Scalar(1.8));
    CHECK(w.hullHeight(man(Aa)) == Scalar(1.9));
    CHECK(w.hullHeight(man(Mbt)) == row(UnitClass::Mbt));
    CHECK(w.hullHeight(man(Gun)) == row(UnitClass::Artillery));
    CHECK(w.hullHeight(man(Aa)) == row(UnitClass::AirDefence));
    for (const std::uint32_t u : {Section, Sapper, Rifleman, Heli, Uav}) {
        CAPTURE(u);
        CHECK(w.hullHeight(man(u)) < 0); // no class_m row: never hull-down
    }
    CHECK(w.hullHeight(99999) < 0);
    for (const Hs mode : {Hs::Off, Hs::Absent}) {
        const auto off = tablesFor(mode);
        World o({.seed = 1, .data = off.get(), .grid = &g});
        o.submit(spawnCmd(0, {21, 65}, Mbt));
        o.step();
        CHECK(o.hullHeight(0) < 0);
    }
    World noGrid({.seed = 1, .data = data.get()});
    noGrid.submit(spawnCmd(0, {21, 65}, Mbt));
    noGrid.step();
    CHECK(noGrid.hullHeight(0) < 0);
}

namespace {

// T-HLOS-10 (height-sight.md 13): a 256 x 64 open grid with a bank across column 75 at `bank` metres (none
// at 0); shooter S (soldier 0, player 0) in cell (50, 32) and target V (soldier 1, player 1) in cell (100,
// 32), 100 m away. Both hold fire and are placed exactly, then one still tick, so only the test's fire()
// calls shoot.
struct HullRig {
    GameplayGrid g;
    std::unique_ptr<DataTables> data;
    std::unique_ptr<World> w;

    HullRig(Scalar bank, std::uint32_t shooterUnit, std::uint32_t targetUnit,
            std::unique_ptr<DataTables> tables = tablesFor(Hs::On))
        : g(flatGrid(256, 64)), data(std::move(tables)) {
        if (bank > 0) bankColumn(g, 75, bank);
        w = std::make_unique<World>(WorldConfig{.seed = 3, .data = data.get(), .grid = &g});
        w->submit(spawnCmd(0, GameplayGrid::cellCentre(50, 32), shooterUnit));
        w->submit(spawnCmd(1, GameplayGrid::cellCentre(100, 32), targetUnit));
        for (const std::uint32_t s : {0u, 1u})
            w->submit({.tick = 0,
                       .player = PlayerId(s),
                       .type = CommandType::SetFireMode,
                       .squad = s,
                       .fireMode = FireMode::HoldFire});
        w->step();
        REQUIRE(w->soldierCount() == 2);
        WorldTestAccess::place(*w, 0, GameplayGrid::cellCentre(50, 32));
        WorldTestAccess::place(*w, 1, GameplayGrid::cellCentre(100, 32));
        w->step(); // a still tick: moved_ clear (a man target is crouched)
    }
    // p of one direct shot. fire() hands it to the missile it launches (vehicles.md 10.5) and draws nothing
    // then, so a missile shooter's p is read exactly; the same lines make a gun's p before that branch.
    Scalar shotP() {
        const std::size_t n = w->missiles().size();
        WorldTestAccess::fire(*w, 0, 1);
        REQUIRE(w->missiles().size() == n + 1);
        return w->missiles().back().hitChance;
    }
};

} // namespace

TEST_CASE("height sight: T-HLOS-10 a hull-down tank is hit at half the chance (World::fire)") {
    const Scalar mult = tables().combat->heightSight.hullDownHitMult;
    REQUIRE(mult == Scalar(0.5)); // height-sight.md 2.1
    // The geometry of 13: at 2.1 m the sights ray clears the bank (2.4 > 2.1), the hull ray does not
    // ((2.4 + 1.6) / 2 = 2.0 < 2.1); at 1.9 m both clear; at 2.5 m neither.
    for (const auto& [bank, sights, hull] :
         {std::tuple{Scalar(2.1), false, true}, std::tuple{Scalar(1.9), false, false},
          std::tuple{Scalar(2.5), true, true}}) {
        CAPTURE(bank);
        HullRig r(bank, MbtAtgm, Mbt);
        CHECK(reliefBlocked(&r.g, {50, 32}, {100, 32}, {Scalar(2.4), Scalar(2.4)}) == sights);
        CHECK(reliefBlocked(&r.g, {50, 32}, {100, 32}, {Scalar(2.4), Scalar(1.6)}) == hull);
        CHECK(r.w->hullDown(0, 1) == (!sights && hull));
        CHECK(r.w->hullDown(1, 0) == (!sights && hull)); // the same line, the other tank
        CHECK_FALSE(r.w->hullDown(0, 99999));            // no such soldier
        CHECK_FALSE(r.w->hullDown(99999, 1));
    }
    const Scalar flat = HullRig(0, MbtAtgm, Mbt).shotP();
    const Scalar low = HullRig(Scalar(1.9), MbtAtgm, Mbt).shotP();
    const Scalar hullDown = HullRig(Scalar(2.1), MbtAtgm, Mbt).shotP();
    const Scalar hidden = HullRig(Scalar(2.5), MbtAtgm, Mbt).shotP();
    REQUIRE(flat > 0);
    CHECK(low == flat);            // the bank hides nothing: the built p
    CHECK(hullDown == low * mult); // one more factor, exactly
    CHECK(hullDown == flat * Scalar(0.5));
    CHECK(hidden == 0); // not seen: p x (1 - 1)
    // The factor is the data's: a copy at 0.25 gives a quarter.
    {
        auto quarter = tablesFor(Hs::On);
        quarter->combat->heightSight.hullDownHitMult = Scalar(0.25);
        CHECK(HullRig(Scalar(2.1), MbtAtgm, Mbt, std::move(quarter)).shotP() == flat * Scalar(0.25));
    }
    // T-HLOS-8: off (enabled false or the block absent), no hull-down: the built p over the 2.1 m bank.
    for (const Hs mode : {Hs::Off, Hs::Absent}) {
        CAPTURE(static_cast<int>(mode));
        HullRig r(Scalar(2.1), MbtAtgm, Mbt, tablesFor(mode));
        CHECK_FALSE(r.w->hullDown(0, 1));
        CHECK(r.shotP() == flat);
    }
}

TEST_CASE("height sight: a gun's hits on a hull-down tank halve, and hull-down draws nothing") {
    // The rifle row (acc 0.5 at every range) on an MBT: 400 shots over the 1.9 m bank and over the 2.1 m
    // bank. Hit counts follow p (0.5, then 0.25).
    const auto hits = [](Scalar bank) {
        HullRig r(bank, MbtGun, Mbt);
        for (int k = 0; k < 400; ++k)
            WorldTestAccess::fire(*r.w, 0, 1);
        REQUIRE(countEvents(*r.w, CombatEventType::Shot, 0) == 400);
        return countEvents(*r.w, CombatEventType::Hit, 0);
    };
    const int seen = hits(Scalar(1.9)), down = hits(Scalar(2.1));
    CAPTURE(seen);
    CAPTURE(down);
    CHECK(seen > 160); // ~200 of 400 at p 0.5
    CHECK(seen < 240);
    CHECK(down > 70); // ~100 of 400 at p 0.25
    CHECK(down < 130);
    // 6: no new draw. A missile's launch draws nothing (its rolls wait for the impact tick), so a hull-down
    // launch leaves the stream exactly as it was.
    HullRig r(Scalar(2.1), MbtAtgm, Mbt);
    REQUIRE(r.w->hullDown(0, 1));
    const Rng before = WorldTestAccess::rng(*r.w);
    r.shotP();
    const Rng after = WorldTestAccess::rng(*r.w);
    for (int k = 0; k < 4; ++k)
        CHECK(before.state()[k] == after.state()[k]);
}

TEST_CASE("height sight: only a ground vehicle target is hull-down, and only to a shooter with a height") {
    // A crouched man (1.1 m) behind a 1.5 m bank: his sight line from the tank clears it ((2.4 + 1.1) / 2 =
    // 1.75 > 1.5), and a ray to his feet would not ((2.4 + 0) / 2 = 1.2): he has no hull, so p is the built
    // p of the same shot over flat ground.
    {
        HullRig flat(0, MbtAtgm, Rifleman);
        HullRig bank(Scalar(1.5), MbtAtgm, Rifleman);
        REQUIRE(bank.w->sightHeight(1) == Scalar(1.1));
        CHECK_FALSE(bank.w->hullDown(0, 1));
        CHECK(bank.shotP() == flat.shotP());
    }
    // A helicopter has no sight height (outside ground sight): no relief test, so no hull-down.
    {
        HullRig r(Scalar(2.1), Heli, Mbt);
        REQUIRE(r.w->sightHeight(0) < 0);
        CHECK_FALSE(r.w->hullDown(0, 1));
    }
    // Hull-down needs the sights seen: over a 2.5 m bank neither the sights nor the hull are, and the tank
    // is not hull-down (it is hidden).
    {
        HullRig r(Scalar(2.5), MbtAtgm, Mbt);
        CHECK_FALSE(r.w->hullDown(0, 1));
    }
}
