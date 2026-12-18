// Blast dust S-WX2 (#939; docs/design/weather.md 2.2, 5, 8): the blast_dust block, the dust cloud an indirect
// HE burst raises, its own cap, the dust(c) and seen(c) layers, the read API, and dust life x md(t). T-DUST-1
// to 4 and 6 are the design's acceptance tests (12); T-DUST-5 (the observer sees the fall of shot) needs
// indirect-fire.md's mission rig and is in test_indirect.cpp. The cases marked "(not in the design's list)"
// pin rules the list does not reach. Open 256 x 128 grid; the rules are the repository's combat_rules.json
// (with destruction off: a crater on the burst cell would add its own opacity to the rays measured here);
// positions are cell centres (cell (x, y) has centre (2x + 1, 2y + 1) m). Rounds that must land at an exact
// cell use WorldTestAccess::queueRound, which lands them through the same step-5b code (landRound) as a
// launched round.

#include <doctest/doctest.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <optional>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/weather.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {

const char* kWeapons =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
    "mortar_81,81mm mortar,he,5000,15,0.00,0.00,20,0,3,6\n"            // 0: as data/weapons.csv
    "cannon_120,120mm smoothbore,cannon,3000,8,0.80,0.55,10,26,12,9\n" // 1: as data/weapons.csv
    "agl_40,G-40 grenade launcher,he,1800,60,0.30,0.10,10,0,2,2\n"     // 2: as data/weapons.csv
    "mortar_120,120mm mortar,he,7000,12,0.00,0.00,25,0,5,8\n";         // 3

const char* kUnits =
    "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
    "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
    "mortar,a,Mortar,infantry,mortar,4,1000,6,5,0,0,0,0,mortar_81,1,x,foot\n"               // 0
    "man,a,Man,infantry,rifle,1,1000000,6,5,0,0,0,0,,1,x,foot\n"                            // 1
    "tank,a,Tank,mbt,mbt,1,1000,60,40,10,6,4,2,cannon_120,1,x,tracked\n"                    // 2
    "gl,a,Grenadiers,infantry,rifle,4,1000000,6,5,0,0,0,0,agl_40,1,x,foot\n"                // 3
    "heavy_mortar,a,Heavy mortar,infantry,mortar,4,1000,6,5,0,0,0,0,mortar_120,1,x,foot\n"; // 4

enum : std::uint32_t { Mortar, Man, Tank120, Grenadiers, HeavyMortar };
constexpr std::uint32_t kMortar81 = 0, kCannon120 = 1, kAgl40 = 2, kMortar120 = 3;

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

const DataTables& tables() {
    static const DataLoadResult r = [] {
        DataLoadResult out = load(repoCombatRules());
        // A burst on a fresh field makes a crater (destruction.md 6), whose concealment would add to the rays
        // measured here; destruction has its own tests.
        if (out.tables.combat) out.tables.combat->destruction = {};
        return out;
    }();
    REQUIRE(r.ok());
    return r.tables;
}

// The same tables with `edit` applied to the blast_dust rules. The copy is deep (DataTables::combat is a
// std::optional<CombatRules>, held by value), so the shared tables() never change: the data test checks it.
template <typename Edit> DataTables tablesWith(Edit edit) {
    DataTables t = tables();
    edit(t.combat->blastDust);
    return t;
}

// The repository's combat_rules.json with `from` replaced by `to` (exactly once).
std::string rulesWith(const std::string& from, const std::string& to) {
    std::string s = repoCombatRules();
    const auto at = s.find(from);
    REQUIRE(at != std::string::npos);
    REQUIRE(s.find(from, at + 1) == std::string::npos);
    return s.replace(at, from.size(), to);
}

bool rulesFail(const std::string& rules, const std::string& message) {
    const DataLoadResult r = load(rules);
    if (r.ok()) return false;
    for (const std::string& e : r.errors)
        if (e.find(message) != std::string::npos) return true;
    for (const std::string& e : r.errors)
        MESSAGE(e);
    return false;
}

// Open ground, with `terrain` and `features` painted on single cells before the World is built on it.
GameplayGrid openGrid(const std::vector<std::pair<CellXY, TerrainClass>>& terrain = {},
                      const std::vector<std::pair<CellXY, Feature>>& features = {}) {
    auto g = GameplayGrid::create(256, 128);
    REQUIRE(g);
    for (const auto& [c, t] : terrain)
        g->setTerrain(std::uint32_t(c.x), std::uint32_t(c.y), t);
    for (const auto& [c, f] : features)
        g->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), f);
    g->rebuildCosts(openRules());
    return *g;
}

// A World on its own grid (and optional weather); the World keeps pointers to both. Soldier 0 is the firer of
// every queued round: a mortar squad at cell (5, 5), far from every burst.
struct Field {
    GameplayGrid grid;
    std::optional<WeatherConfig> weather;
    World w;
    explicit Field(const DataTables& data = tables(), std::optional<WeatherConfig> wx = std::nullopt,
                   GameplayGrid g = openGrid())
        : grid(std::move(g)), weather(std::move(wx)),
          w(WorldConfig{.seed = 1, .data = &data, .grid = &grid, .weather = weather ? &*weather : nullptr}) {
        w.submit({.tick = 0,
                  .player = 0,
                  .type = CommandType::SpawnSquad,
                  .target = GameplayGrid::cellCentre(5, 5),
                  .unitType = Mortar});
        w.step();
    }
    // A round of `weapon` lands at cell c in the next step (step 5b); returns that step's tick.
    Tick land(CellXY c, std::uint32_t weapon = kMortar81, Shell shell = Shell::HE) {
        const Tick t = w.tick();
        WorldTestAccess::queueRound(w, 0, weapon,
                                    GameplayGrid::cellCentre(std::uint32_t(c.x), std::uint32_t(c.y)), shell);
        w.step();
        return t;
    }
    // Steps until tick() == t: dustDensity() and smokeClouds() then read tick t.
    void runTo(Tick t) {
        while (w.tick() < t)
            w.step();
    }
    // Steps until step `t` has run: the layers and sight() are then those of tick t.
    void runThrough(Tick t) {
        while (w.tick() <= t)
            w.step();
    }
};

std::vector<SmokeCloud> cloudsOf(const World& w, SmokeSource s) {
    std::vector<SmokeCloud> out;
    for (const SmokeCloud& c : WorldTestAccess::clouds(w))
        if (c.source == s) out.push_back(c);
    return out;
}

// Cells with dust (read API) in the square of half-size 12 around (cx, cy).
int dustCells(const World& w, std::int32_t cx, std::int32_t cy) {
    int n = 0;
    for (std::int32_t y = cy - 12; y <= cy + 12; ++y)
        for (std::int32_t x = cx - 12; x <= cx + 12; ++x)
            if (w.dustDensity({x, y}) > 0) ++n;
    return n;
}

// The layers step t builds equal the read API at tick t over the square around (cx, cy). Call at tick() == t.
void checkLayersMatchReadApi(Field& f, std::int32_t cx, std::int32_t cy) {
    std::vector<std::pair<Scalar, Scalar>> expected;
    for (std::int32_t y = cy - 12; y <= cy + 12; ++y)
        for (std::int32_t x = cx - 12; x <= cx + 12; ++x)
            expected.emplace_back(f.w.smokeDensity({x, y}), f.w.dustDensity({x, y}));
    f.w.step();
    std::size_t k = 0;
    for (std::int32_t y = cy - 12; y <= cy + 12; ++y)
        for (std::int32_t x = cx - 12; x <= cx + 12; ++x) {
            const auto [smoke, dust] = expected[k++];
            CHECK(WorldTestAccess::layer(f.w, {x, y}) == smoke);
            CHECK(WorldTestAccess::dustLayer(f.w, {x, y}) == dust);
            CHECK(WorldTestAccess::seenLayer(f.w, {x, y}) == std::max(smoke, dust));
        }
}

bool sameRng(const World& a, const World& b) {
    const Rng ra = WorldTestAccess::rng(a), rb = WorldTestAccess::rng(b);
    return std::equal(ra.state(), ra.state() + 4, rb.state());
}

constexpr Scalar kTol = Scalar(1e-4);

} // namespace

// ---- Data (2.2) ----------------------------------------------------------------------------------------

TEST_CASE("blast dust: the repository block loads with the designed numbers and joins the content hash "
          "(not in the design's list)") {
    const BlastDustRules& b = tables().combat->blastDust;
    REQUIRE(b.present);
    CHECK(b.density == doctest::Approx(0.4));
    CHECK(b.maxClouds == 48);
    for (std::size_t t = 0; t < kTerrainClassCount; ++t)
        CHECK(b.noDust[t] ==
              (t == std::size_t(TerrainClass::Marsh) || t == std::size_t(TerrainClass::Water)));
    REQUIRE(b.weapons.size() == 6);
    CHECK(b.weapons[0].weapon == "mortar_81");
    CHECK(b.weapons[0].radiusM == 6);
    CHECK(b.weapons[0].buildS == doctest::Approx(1));
    CHECK(b.weapons[0].lifeS == doctest::Approx(12));
    CHECK(b.weapons[0].fadeS == doctest::Approx(8));
    CHECK(b.weapons[4].weapon == "howitzer_152");
    CHECK(b.weapons[4].buildS == doctest::Approx(1.5));

    // Every number is in the data hash; without the block the hash is what it was before S-WX2.
    const std::uint64_t base = tables().contentHash();
    CHECK(tablesWith([](BlastDustRules& r) { r.density = Scalar(0.5); }).contentHash() != base);
    CHECK(tablesWith([](BlastDustRules& r) { r.maxClouds = 47; }).contentHash() != base);
    CHECK(tablesWith([](BlastDustRules& r) { r.noDust[0] = true; }).contentHash() != base);
    CHECK(tablesWith([](BlastDustRules& r) { r.weapons[1].fadeS = 9; }).contentHash() != base);
    CHECK(tablesWith([](BlastDustRules& r) { r.weapons[2].weapon = "mortar_12"; }).contentHash() != base);
    CHECK(tablesWith([](BlastDustRules& r) { r.weapons.pop_back(); }).contentHash() != base);
    CHECK(tables().contentHash() == base); // the edits were on copies
    CHECK(tables().combat->blastDust.weapons.size() == 6);
    // Absent, the block adds nothing: the repository's data without it hashes as the rules with it emptied.
    const DataLoadResult without = load(rulesWith(R"("blast_dust": {)", R"("blast_dust_off": {)"));
    REQUIRE(without.ok()); // an unknown top-level block is ignored, as before S-WX2
    CHECK_FALSE(without.tables.combat->blastDust.present);
    DataLoadResult emptied = load(repoCombatRules());
    REQUIRE(emptied.ok());
    CHECK(emptied.tables.contentHash() != without.tables.contentHash());
    emptied.tables.combat->blastDust = {};
    CHECK(emptied.tables.contentHash() == without.tables.contentHash());
}

TEST_CASE("blast dust: load errors, each alone (not in the design's list)") {
    CHECK(rulesFail(rulesWith(R"("density": 0.4,)", R"("density": 0,)"), "blast_dust.density"));
    CHECK(rulesFail(rulesWith(R"("density": 0.4,)", R"("density": 1.01,)"), "blast_dust.density"));
    CHECK(load(rulesWith(R"("density": 0.4,)", R"("density": 1,)")).ok());
    CHECK(rulesFail(rulesWith(R"("max_clouds": 48,)", R"("max_clouds": 0,)"), "blast_dust.max_clouds"));
    CHECK(rulesFail(rulesWith(R"("max_clouds": 48,)", R"("max_clouds": 257,)"), "blast_dust.max_clouds"));
    CHECK(load(rulesWith(R"("max_clouds": 48,)", R"("max_clouds": 256,)")).ok());
    CHECK(
        rulesFail(rulesWith(R"(["marsh", "water"])", R"(["swamp", "water"])"), "blast_dust.no_dust_terrain"));
    CHECK(rulesFail(rulesWith(R"(["marsh", "water"])", R"(["marsh", 7])"), "blast_dust.no_dust_terrain"));
    CHECK(rulesFail(rulesWith(R"("max_clouds": 48,)", R"("max_clouds": 48, "wind": 1,)"),
                    "unknown key 'wind'"));
    CHECK(rulesFail(rulesWith(R"("mortar_81": {"radius_m": 6,)", R"("mortar_81": {"radius_m": 1,)"),
                    "blast_dust.weapons.mortar_81.radius_m"));
    CHECK(rulesFail(
        rulesWith(R"("mortar_81": {"radius_m": 6,)", R"("mortar_81": {"drift_m": 2, "radius_m": 6,)"),
        "unknown key 'drift_m'"));
    CHECK(rulesFail(rulesWith(R"("mortar_81": {"radius_m": 6,)", R"("mortar_81": {"radius_m": 6.5,)"),
                    "blast_dust.weapons.mortar_81.radius_m"));
    // A weapon listed twice never reaches the loop: the JSON parser refuses a repeated key in any object.
    CHECK(rulesFail(rulesWith(R"("mortar_81": {"radius_m": 6,)",
                              R"("mortar_81": {"radius_m": 8, "build_s": 1, "life_s": 12, "fade_s": 8},)"
                              R"("mortar_81": {"radius_m": 6,)"),
                    "duplicate key 'mortar_81'"));
}

// ---- T-DUST-1 to 4, 6 (12) -----------------------------------------------------------------------------

TEST_CASE("T-DUST-1: one 81 mm burst") {
    Field f;
    const Tick t = f.land({100, 64});
    const auto dust = cloudsOf(f.w, SmokeSource::Dust);
    REQUIRE(dust.size() == 1);
    const SmokeCloud& c = dust[0];
    CHECK(c.weapon == kMortar81);
    CHECK(c.centre == CellXY{100, 64});
    CHECK(c.startTick == t + 1);
    CHECK(c.rc == 3);
    CHECK(c.buildTicks == 20);
    CHECK(c.lifeTicks == 240);
    CHECK(c.fadeTicks == 160);
    const Tick s = c.startTick;

    // The read API: source Dust, the weapon, r and d (density x the built fade).
    f.runTo(s + 80);
    REQUIRE(f.w.smokeClouds().size() == 1);
    CHECK(f.w.smokeClouds()[0].source == SmokeSource::Dust);
    CHECK(f.w.smokeClouds()[0].weapon == kMortar81);
    CHECK(f.w.smokeClouds()[0].radius == 3);
    CHECK(f.w.smokeClouds()[0].density == doctest::Approx(0.4).epsilon(1e-6));

    Field g;
    const Tick s2 = g.land({100, 64}) + 1;
    for (const auto& [age, d] :
         {std::pair{Tick(0), 0.4}, std::pair{Tick(80), 0.4}, std::pair{Tick(200), 0.1}}) {
        CAPTURE(age);
        g.runTo(s2 + age);
        CHECK(g.w.dustDensity({100, 64}) == doctest::Approx(d).epsilon(1e-6));
        CHECK(g.w.smokeDensity({100, 64}) == 0); // dust is not smoke
    }

    Field h;
    const Tick s3 = h.land({100, 64}) + 1;
    for (const auto& [age, n] : {std::pair{Tick(5), 1}, std::pair{Tick(6), 5}, std::pair{Tick(12), 5},
                                 std::pair{Tick(13), 13}, std::pair{Tick(18), 13}, std::pair{Tick(19), 29}}) {
        CAPTURE(age);
        h.runTo(s3 + age);
        CHECK(dustCells(h.w, 100, 64) == n);
        checkLayersMatchReadApi(h, 100, 64); // the layer step t builds is the read API's tick t
    }

    // Opacity along row 64 through the middle (5.4): 0.25 x 2 x d per intermediate cell.
    Field k;
    const Tick s4 = k.land({100, 64}) + 1;
    for (const auto& [age, o] :
         {std::pair{Tick(5), 0.2}, std::pair{Tick(12), 0.6}, std::pair{Tick(18), 1.0},
          std::pair{Tick(19), 1.4}, std::pair{Tick(125), 1.00625}, std::pair{Tick(126), 0.9975}}) {
        CAPTURE(age);
        k.runThrough(s4 + age);
        CHECK(WorldTestAccess::sight(k.w, {10, 64}, {190, 64}) == doctest::Approx(o).epsilon(kTol));
        CHECK(WorldTestAccess::sight(k.w, {190, 64}, {10, 64}) ==
              WorldTestAccess::sight(k.w, {10, 64}, {190, 64}));
        CHECK(WorldTestAccess::smokeSight(k.w, {10, 64}, {190, 64}) == 0); // the observed ray: no dust
    }
    CHECK(WorldTestAccess::sight(k.w, {10, 64}, {190, 64}) < 1); // age 126: clear

    // Removed at age 240: gone from the read API at once, and from the list in step 1b.
    g.runTo(s2 + 239);
    CHECK(g.w.dustDensity({100, 64}) == doctest::Approx(Scalar(0.4) / 160).epsilon(1e-6));
    g.runTo(s2 + 240);
    CHECK(g.w.smokeClouds().empty());
    CHECK(g.w.dustDensity({100, 64}) == 0);
    CHECK(WorldTestAccess::cloudCount(g.w) == 1);
    g.w.step();
    CHECK(WorldTestAccess::cloudCount(g.w) == 0);
    CHECK(WorldTestAccess::dustLayer(g.w, {100, 64}) == 0);
    CHECK(WorldTestAccess::seenLayer(g.w, {100, 64}) == 0);
}

TEST_CASE("T-DUST-2: water, marsh, a smoke shell and direct HE raise no dust; a building cell does") {
    // Water and marsh (no_dust_terrain): no cloud. An open cell beside them: a cloud.
    Field f(tables(), std::nullopt,
            openGrid({{{50, 64}, TerrainClass::Water}, {{60, 64}, TerrainClass::Marsh}},
                     {{{70, 64}, Feature::Building}}));
    f.land({50, 64});
    CHECK(WorldTestAccess::cloudCount(f.w) == 0);
    f.land({60, 64});
    CHECK(WorldTestAccess::cloudCount(f.w) == 0);
    // A building cell: plaster and brick (its terrain is not listed).
    f.land({70, 64});
    REQUIRE(cloudsOf(f.w, SmokeSource::Dust).size() == 1);
    CHECK(cloudsOf(f.w, SmokeSource::Dust)[0].centre == CellXY{70, 64});
    // Every terrain class not listed raises dust (forest, urban, road, track, field, open).
    for (const TerrainClass t : {TerrainClass::Open, TerrainClass::Road, TerrainClass::Track,
                                 TerrainClass::Field, TerrainClass::Forest, TerrainClass::Urban}) {
        Field g(tables(), std::nullopt, openGrid({{{80, 64}, t}}));
        g.land({80, 64});
        CHECK(cloudsOf(g.w, SmokeSource::Dust).size() == 1);
    }

    // A smoke round: its smoke cloud only.
    Field s;
    s.land({100, 64}, kMortar81, Shell::Smoke);
    CHECK(cloudsOf(s.w, SmokeSource::Shell).size() == 1);
    CHECK(WorldTestAccess::cloudCount(s.w) == 1);

    // A weapon not listed (mortar_120 here has no blast_dust row): none.
    const DataTables noRow = tablesWith([](BlastDustRules& b) {
        std::erase_if(b.weapons, [](const BlastDustWeapon& e) { return e.weapon == "mortar_120"; });
    });
    Field u(noRow);
    u.land({100, 64}, kMortar120);
    CHECK(WorldTestAccess::cloudCount(u.w) == 0);
    Field v; // with the repository's row: a cloud of mortar_120's size
    v.land({100, 64}, kMortar120);
    REQUIRE(cloudsOf(v.w, SmokeSource::Dust).size() == 1);
    CHECK(cloudsOf(v.w, SmokeSource::Dust)[0].rc == 4);
    CHECK(cloudsOf(v.w, SmokeSource::Dust)[0].weapon == kMortar120);

    // Direct HE (fireHe): cannon_120 and agl_40 at an unarmed man; bursts land, no cloud.
    for (const std::uint32_t shooterType : {Tank120, Grenadiers}) {
        CAPTURE(shooterType);
        Field d;
        const auto first = static_cast<std::uint32_t>(d.w.soldierCount());
        d.w.submit({.tick = d.w.tick(),
                    .player = 0,
                    .type = CommandType::SpawnSquad,
                    .target = {21, 129},
                    .unitType = shooterType});
        d.w.submit({.tick = d.w.tick(),
                    .player = 1,
                    .type = CommandType::SpawnSquad,
                    .target = {221, 129},
                    .unitType = Man});
        d.w.step();
        const auto man = static_cast<std::uint32_t>(d.w.soldierCount() - 1);
        WorldTestAccess::place(d.w, first, {21, 129});
        WorldTestAccess::place(d.w, man, {221, 129});
        int bursts = 0; // a squad of grenadiers can burst more than once in a tick
        while (d.w.tick() < 2000 && bursts < 3) {
            d.w.step();
            for (const auto& e : d.w.events())
                if (e.type == CombatEventType::Impact) {
                    CHECK_FALSE(e.indirect);
                    CHECK(e.weapon == (shooterType == Tank120 ? kCannon120 : kAgl40));
                    ++bursts;
                }
        }
        CHECK(bursts >= 3);
        CHECK(cloudsOf(d.w, SmokeSource::Dust).empty());
    }
}

TEST_CASE("T-DUST-3: dust and smoke have their own caps") {
    // 49 dust clouds, one a tick: 48 remain, the lowest id is gone, ids keep counting.
    Field f;
    for (std::int32_t k = 0; k < 49; ++k) {
        WorldTestAccess::addDust(f.w, kMortar81, {k, 10});
        f.w.step();
    }
    auto views = f.w.smokeClouds();
    REQUIRE(views.size() == 48);
    CHECK(views.front().id == 1);
    CHECK(views.front().centre == CellXY{1, 10});
    CHECK(views.back().id == 48);

    // Waiting clouds count: 48 added on one tick (all waiting until the next) plus one more on the same tick
    // leaves 48 and removes the first of them.
    Field g;
    for (std::int32_t k = 0; k < 49; ++k)
        WorldTestAccess::addDust(g.w, kMortar81, {k, 10});
    views = g.w.smokeClouds();
    REQUIRE(views.size() == 48);
    CHECK(views.front().id == 1);
    CHECK(views.back().id == 48);
    CHECK(views.front().density == 0); // still waiting

    // 128 smoke clouds plus 48 dust clouds: all 176 alive. One more smoke cloud removes the lowest-id smoke
    // cloud and no dust cloud; one more dust cloud the lowest-id dust cloud and no smoke cloud.
    Field h;
    for (std::int32_t k = 0; k < 48; ++k)
        WorldTestAccess::addDust(h.w, kMortar81, {k, 20}); // ids 0..47
    for (std::int32_t k = 0; k < 128; ++k)
        WorldTestAccess::addCloud(h.w, SmokeSource::Grenade, {k, 40}, h.w.tick() + 1); // ids 48..175
    REQUIRE(WorldTestAccess::cloudCount(h.w) == 176);
    WorldTestAccess::addCloud(h.w, SmokeSource::Grenade, {200, 40}, h.w.tick() + 1); // id 176
    auto dust = cloudsOf(h.w, SmokeSource::Dust);
    auto smoke = cloudsOf(h.w, SmokeSource::Grenade);
    REQUIRE(dust.size() == 48);
    REQUIRE(smoke.size() == 128);
    CHECK(dust.front().id == 0);
    CHECK(smoke.front().id == 49);
    CHECK(smoke.back().id == 176);
    WorldTestAccess::addDust(h.w, kMortar81, {200, 20}); // id 177
    dust = cloudsOf(h.w, SmokeSource::Dust);
    smoke = cloudsOf(h.w, SmokeSource::Grenade);
    REQUIRE(dust.size() == 48);
    REQUIRE(smoke.size() == 128);
    CHECK(dust.front().id == 1);
    CHECK(dust.back().id == 177);
    CHECK(smoke.front().id == 49);
    // One list in id order, one counter.
    const auto& all = WorldTestAccess::clouds(h.w);
    for (std::size_t k = 1; k < all.size(); ++k)
        CHECK(all[k - 1].id < all[k].id);
}

TEST_CASE("T-DUST-4: the layers: seen is the larger, dust is not smoke") {
    // The grenade cloud grows over 80 ticks and the dust clouds start fading at age 80: the dust comes later.
    Field f;
    WorldTestAccess::addCloud(f.w, SmokeSource::Grenade, {100, 64}, f.w.tick() + 1); // rc 4: x 96..104
    f.runTo(80);
    WorldTestAccess::addDust(f.w, kMortar81, {100, 64});  // rc 3: x 97..103
    WorldTestAccess::addDust(f.w, kMortar81, {106, 64});  // x 103..109
    WorldTestAccess::addDust(f.w, kMortar81, {150, 100}); // alone
    f.runTo(120); // the grenade cloud full (d 1, age 119), the dust clouds full (d 0.4, age 39)
    CHECK(f.w.smokeDensity({100, 64}) == doctest::Approx(1).epsilon(1e-6));
    CHECK(f.w.dustDensity({100, 64}) == doctest::Approx(0.4).epsilon(1e-6));
    CHECK(f.w.smokeDensity({150, 100}) == 0);
    CHECK(f.w.dustDensity({150, 100}) == doctest::Approx(0.4).epsilon(1e-6));
    checkLayersMatchReadApi(f, 100, 64); // step 120 builds the layers of tick 120
    CHECK(WorldTestAccess::seenLayer(f.w, {100, 64}) == doctest::Approx(1).epsilon(1e-6)); // max, not 1.4
    CHECK(WorldTestAccess::seenLayer(f.w, {104, 64}) == doctest::Approx(1).epsilon(1e-6));
    CHECK(WorldTestAccess::seenLayer(f.w, {105, 64}) == doctest::Approx(0.4).epsilon(1e-6));
    CHECK(WorldTestAccess::layer(f.w, {150, 100}) == 0);
    CHECK(WorldTestAccess::dustLayer(f.w, {150, 100}) == doctest::Approx(0.4).epsilon(1e-6));
    CHECK(WorldTestAccess::seenLayer(f.w, {150, 100}) == doctest::Approx(0.4).epsilon(1e-6));
    // Row 64: x 96..104 read 1 (smoke over dust: the max), 105..109 dust 0.4: 9 x 0.5 + 5 x 0.2 = 5.5. The
    // observed check's ray reads smoke only: 4.5. Row 100 (the lone dust cloud): 7 x 0.2 = 1.4 and 0.
    CHECK(WorldTestAccess::sight(f.w, {10, 64}, {190, 64}) == doctest::Approx(5.5).epsilon(kTol));
    CHECK(WorldTestAccess::smokeSight(f.w, {10, 64}, {190, 64}) == doctest::Approx(4.5).epsilon(kTol));
    CHECK(WorldTestAccess::sight(f.w, {10, 100}, {190, 100}) == doctest::Approx(1.4).epsilon(kTol));
    CHECK(WorldTestAccess::smokeSight(f.w, {10, 100}, {190, 100}) == 0);
}

TEST_CASE("blast dust: step 1b lists each written cell once, whichever layers cover it (not in the design's "
          "list)") {
    // Two dust clouds overlap with no smoke (cells x 103..105 on row 100), a smoke cloud lies over one dust
    // cloud's edge, and a dust cloud lies inside a smoke cloud. A cell already written by either layer is not
    // listed again: every active cloud writes d > 0 (d >= 1 / fade, and blast_dust.density > 0).
    Field f;
    WorldTestAccess::addDust(f.w, kMortar81, {100, 100});
    WorldTestAccess::addDust(f.w, kMortar81, {105, 100});
    WorldTestAccess::addCloud(f.w, SmokeSource::Grenade, {60, 60}, f.w.tick() + 1);
    WorldTestAccess::addDust(f.w, kMortar81, {64, 60});
    WorldTestAccess::addCloud(f.w, SmokeSource::Grenade, {150, 40}, f.w.tick() + 1);
    WorldTestAccess::addDust(f.w, kMortar81, {150, 40});
    f.runTo(f.w.tick() + 60);
    REQUIRE(WorldTestAccess::dustLayer(f.w, {103, 100}) > 0);
    REQUIRE(WorldTestAccess::dustLayer(f.w, {64, 60}) > 0);
    REQUIRE(WorldTestAccess::layer(f.w, {62, 60}) > 0);
    std::vector<std::uint32_t> set = WorldTestAccess::smokeSet(f.w);
    std::sort(set.begin(), set.end());
    CHECK(std::adjacent_find(set.begin(), set.end()) == set.end());
    std::size_t written = 0;
    for (std::uint32_t y = 0; y < f.grid.height(); ++y)
        for (std::uint32_t x = 0; x < f.grid.width(); ++x)
            if (WorldTestAccess::seenLayer(f.w, {std::int32_t(x), std::int32_t(y)}) > 0) ++written;
    CHECK(set.size() == written);
}

TEST_CASE("T-DUST-6: dust life under the weather") {
    const auto made = [](std::optional<WeatherConfig> wx) {
        Field f(tables(), std::move(wx));
        f.land({100, 64});
        const auto dust = cloudsOf(f.w, SmokeSource::Dust);
        REQUIRE(dust.size() == 1);
        return dust[0];
    };
    const auto wx = [](std::string_view name) { return weatherFromPreset(tables().combat->weather, name); };
    const SmokeCloud rain = made(wx("heavy_rain")); // 12 x 0.25 x 20, 8 x 0.25 x 20
    CHECK(rain.lifeTicks == 60);
    CHECK(rain.fadeTicks == 40);
    CHECK(rain.buildTicks == 20);            // build_s is not scaled
    const SmokeCloud wet = made(wx("rain")); // dust_life_mult 0.5
    CHECK(wet.lifeTicks == 120);
    CHECK(wet.fadeTicks == 80);
    const SmokeCloud fog = made(wx("fog")); // dust_life_mult 1: the built ticks
    CHECK(fog.lifeTicks == 240);
    CHECK(fog.fadeTicks == 160);
    const SmokeCloud none = made(std::nullopt);
    CHECK(none.lifeTicks == 240);
    CHECK(none.fadeTicks == 160);
}

// ---- Not in the design's list -------------------------------------------------------------------------

TEST_CASE("blast dust: landing draws nothing from the Rng, and without the block no burst raises dust "
          "(not in the design's list)") {
    const DataTables none = tablesWith([](BlastDustRules& b) { b = {}; });
    Field on;
    Field off(none);
    on.land({100, 64});
    off.land({100, 64});
    CHECK(cloudsOf(on.w, SmokeSource::Dust).size() == 1);
    CHECK(WorldTestAccess::cloudCount(off.w) == 0);
    CHECK(sameRng(on.w, off.w));
    off.runThrough(30);
    CHECK(WorldTestAccess::sight(off.w, {10, 64}, {190, 64}) == 0);
    CHECK(off.w.dustDensity({100, 64}) == 0);
}

TEST_CASE("blast dust: a world without a grid keeps dust clouds but no layer (not in the design's list)") {
    World w(WorldConfig{.seed = 1, .data = &tables()});
    w.submit(
        {.tick = 0, .player = 0, .type = CommandType::SpawnSquad, .target = {11, 11}, .unitType = Mortar});
    w.step();
    WorldTestAccess::queueRound(w, 0, kMortar81, {201, 129});
    w.step();
    REQUIRE(cloudsOf(w, SmokeSource::Dust).size() == 1);
    w.stepN(30);
    CHECK(w.dustDensity({100, 64}) == 0);
    CHECK(w.smokeClouds().size() == 1);
}

TEST_CASE("blast dust: a cloud keeps its ticks after the weather changes (not in the design's list)") {
    // heavy_rain, then clear at 10 s: a cloud made in the rain keeps life 60; one made after the change 240.
    const DataTables& t = tables();
    WeatherConfig wx = *weatherFromPreset(t.combat->weather, "heavy_rain");
    const WeatherPreset& clear = *t.combat->weather.preset("clear");
    wx.changes.push_back({.at = 200, .over = 0, .to = "clear", .values = weatherPresetValues(clear)});
    Field f(t, wx);
    f.land({100, 64});
    f.runTo(200);
    f.land({150, 64});
    const auto dust = cloudsOf(f.w, SmokeSource::Dust);
    REQUIRE(dust.size() == 1); // the first is gone (life 60)
    CHECK(dust[0].lifeTicks == 240);
    Field g(t, wx);
    g.land({100, 64});
    g.runTo(30);
    REQUIRE(cloudsOf(g.w, SmokeSource::Dust).size() == 1);
    CHECK(cloudsOf(g.w, SmokeSource::Dust)[0].lifeTicks == 60);
}

TEST_CASE("blast dust: a save mid-cloud loads with the same layers and hash, and the state hash covers dust "
          "(not in the design's list)") {
    Field f;
    WorldTestAccess::addCloud(f.w, SmokeSource::Grenade, {96, 64}, f.w.tick() + 1);
    f.land({100, 64});
    f.runThrough(60);
    const std::vector<std::uint8_t> blob = f.w.saveSnapshot();
    const WorldConfig config{.seed = 1, .data = &tables(), .grid = &f.grid};
    auto loaded = World::loadSnapshot(blob, config);
    REQUIRE(loaded);
    CHECK(loaded->stateHash() == f.w.stateHash());
    for (std::int32_t x = 85; x <= 110; ++x) {
        CHECK(WorldTestAccess::dustLayer(*loaded, {x, 64}) == WorldTestAccess::dustLayer(f.w, {x, 64}));
        CHECK(WorldTestAccess::seenLayer(*loaded, {x, 64}) == WorldTestAccess::seenLayer(f.w, {x, 64}));
    }
    CHECK(WorldTestAccess::sight(*loaded, {10, 64}, {190, 64}) ==
          WorldTestAccess::sight(f.w, {10, 64}, {190, 64}));
    // A layer density that is not finite or not in [0, 1] is refused. The dust values are the save's last
    // bytes (World::saveSnapshot writes them last); without the block the smoke values are.
    const auto refusedWithLast = [](std::vector<std::uint8_t> bytes, const WorldConfig& cfg,
                                    std::uint32_t bits) {
        for (std::size_t k = 0; k < 4; ++k)
            bytes[bytes.size() - 4 + k] = static_cast<std::uint8_t>(bits >> (8 * k)); // little-endian f32
        return !World::loadSnapshot(bytes, cfg).has_value();
    };
    CHECK_FALSE(refusedWithLast(blob, config, 0x3F000000u)); // 0.5 loads
    CHECK(refusedWithLast(blob, config, 0x7FC00000u));       // NaN
    CHECK(refusedWithLast(blob, config, 0x40000000u));       // 2
    CHECK(refusedWithLast(blob, config, 0xBF800000u));       // -1
    const DataTables noDust = tablesWith([](BlastDustRules& b) { b = {}; });
    Field s(noDust);
    WorldTestAccess::addCloud(s.w, SmokeSource::Grenade, {96, 64}, s.w.tick() + 1);
    s.runThrough(60);
    const WorldConfig smokeConfig{.seed = 1, .data = &noDust, .grid = &s.grid};
    const std::vector<std::uint8_t> smokeBlob = s.w.saveSnapshot();
    CHECK_FALSE(refusedWithLast(smokeBlob, smokeConfig, 0x3F000000u));
    CHECK(refusedWithLast(smokeBlob, smokeConfig, 0x7FC00000u));
    CHECK(refusedWithLast(smokeBlob, smokeConfig, 0x40000000u));
    // A Dust cloud in a save of a World without the block is refused. The cloud's source byte is the first
    // byte where a save with a Grenade cloud and one with a Discharger cloud differ (the list holds only that
    // cloud).
    const auto oneCloud = [&](const DataTables& data, SmokeSource source) {
        Field one(data);
        WorldTestAccess::addCloud(one.w, source, {96, 64}, one.w.tick() + 1);
        return one.w.saveSnapshot();
    };
    for (const DataTables* data : {&noDust, &tables()}) {
        const std::vector<std::uint8_t> a = oneCloud(*data, SmokeSource::Grenade);
        const std::vector<std::uint8_t> b = oneCloud(*data, SmokeSource::Discharger);
        REQUIRE(a.size() == b.size());
        std::size_t at = 0;
        while (at < a.size() && a[at] == b[at])
            ++at;
        REQUIRE(at < a.size());
        REQUIRE(a[at] == std::uint8_t(SmokeSource::Grenade));
        REQUIRE(b[at] == std::uint8_t(SmokeSource::Discharger));
        Field host(*data);
        const WorldConfig cfg{.seed = 1, .data = data, .grid = &host.grid};
        std::vector<std::uint8_t> dusty = a;
        dusty[at] = std::uint8_t(SmokeSource::Dust);
        CHECK(World::loadSnapshot(a, cfg).has_value());
        CHECK(World::loadSnapshot(dusty, cfg).has_value() == (data == &tables())); // with the block only
    }
    // A save with dust does not load into a World without the block (the data hash differs), nor the reverse.
    CHECK_FALSE(
        World::loadSnapshot(blob, WorldConfig{.seed = 1, .data = &noDust, .grid = &f.grid}).has_value());
    CHECK_FALSE(World::loadSnapshot(smokeBlob, WorldConfig{.seed = 1, .data = &tables(), .grid = &s.grid})
                    .has_value());

    for (int k = 0; k < 300; ++k) {
        f.w.step();
        loaded->step();
    }
    CHECK(loaded->stateHash() == f.w.stateHash());

    // The cloud list is hashed: the same world without the burst differs.
    Field g;
    WorldTestAccess::addCloud(g.w, SmokeSource::Grenade, {96, 64}, g.w.tick() + 1);
    Field h;
    WorldTestAccess::addCloud(h.w, SmokeSource::Grenade, {96, 64}, h.w.tick() + 1);
    h.land({100, 64});
    g.w.step();
    CHECK(g.w.tick() == h.w.tick());
    CHECK(g.w.stateHash() != h.w.stateHash());
}
