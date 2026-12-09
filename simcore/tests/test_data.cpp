#include <doctest/doctest.h>

#include <algorithm>
#include <array>
#include <clocale>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

#include "simcore/data.h"
#include "simcore/json.h"
#include "simcore/vehicle.h"
#include "simcore/world.h"

using namespace simcore;

namespace {

constexpr const char* kWeaponsHeader =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n";
constexpr const char* kUnitsHeader =
    "id,faction,name,class,size,hp,speed_road_kmh,speed_offroad_kmh,"
    "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,role,mobility\n";

const std::string kWeapons = std::string(kWeaponsHeader) +
                             "rifle,Test Rifle,small_arms,400,60,0.35,0.08,1,0,0,1\n"
                             "gun,Test Gun,cannon,3000,8,0.80,0.55,10,26,12,9\n";

DataLoadResult load(const std::string& weapons, const std::string& units) {
    DataLoadResult r;
    parseWeaponsCsv(weapons, "weapons.csv", r);
    parseUnitsCsv(units, "units.csv", r);
    return r;
}

bool hasError(const DataLoadResult& r, const std::string& needle) {
    for (const auto& e : r.errors)
        if (e.find(needle) != std::string::npos) return true;
    return false;
}

std::string unitRow(const std::string& weapons) {
    return "tank,atlantic,Test Tank,mbt,1,10,65,45,22,8,4,2," + weapons + ",700,western MBT,mbt,tracked\n";
}

} // namespace

TEST_CASE("data: parses weapons and units with typed values") {
    const auto r = load(kWeapons, std::string(kUnitsHeader) + unitRow("gun;rifle"));
    REQUIRE(r.ok());
    REQUIRE(r.tables.weapons.size() == 2);
    REQUIRE(r.tables.units.size() == 1);

    const auto& rifle = r.tables.weapons[0];
    CHECK(rifle.id == "rifle");
    CHECK(rifle.kind == WeaponKind::SmallArms);
    CHECK(rifle.rangeM == 400);
    CHECK(rifle.accuracyShort == doctest::Approx(0.35));

    const auto& tank = r.tables.units[0];
    CHECK(tank.unitClass == UnitClass::Mbt);
    CHECK(tank.role == UnitRole::Mbt);
    CHECK(tank.armour[ArmourFront] == 22);
    CHECK(tank.armour[ArmourTop] == 2);
    // Weapons resolve to dense indices in file order.
    REQUIRE(tank.weapons.size() == 2);
    CHECK(tank.weapons[0] == 1);
    CHECK(tank.weapons[1] == 0);
    CHECK(r.tables.unitIndex("tank") == 0u);
    CHECK_FALSE(r.tables.weaponIndex("nope").has_value());
}

// #96: the World spawns `size` soldiers and drives at speed_offroad_kmh, so the loader refuses what the
// World would (worldConfigError()): a size outside 1..kMaxSquadSize and negative speeds.
TEST_CASE("data #96: units.csv size must be 1..kMaxSquadSize and speeds not negative") {
    const auto row = [](const std::string& size, const std::string& road, const std::string& offroad) {
        return std::string(kUnitsHeader) + "tank,atlantic,Test Tank,mbt," + size + ",10," + road + "," +
               offroad + ",22,8,4,2,gun,700,western MBT,mbt,tracked\n";
    };
    const std::string cap = std::to_string(kMaxSquadSize);
    for (const std::string size : {std::string("0"), std::string("-1"), std::to_string(kMaxSquadSize + 1)}) {
        CAPTURE(size);
        const auto r = load(kWeapons, row(size, "65", "45"));
        CHECK_FALSE(r.ok());
        CHECK(hasError(r, "units.csv:2: size: must be between 1 and " + cap));
        CHECK(r.tables.units.empty());
    }
    for (const std::string size : {std::string("1"), cap}) {
        CAPTURE(size);
        CHECK(load(kWeapons, row(size, "65", "45")).ok());
    }
    {
        const auto r = load(kWeapons, row("1", "-1", "45"));
        CHECK(hasError(r, "units.csv:2: speed_road_kmh: must not be negative"));
        CHECK(r.tables.units.empty());
    }
    {
        const auto r = load(kWeapons, row("1", "65", "-0.5"));
        CHECK(hasError(r, "units.csv:2: speed_offroad_kmh: must not be negative"));
        CHECK(r.tables.units.empty());
    }
    CHECK(load(kWeapons, row("1", "0", "0")).ok()); // 0 is a unit that does not move, as the schema allows
    for (const char* notFinite : {"nan", "inf", "1e39"}) {
        CAPTURE(notFinite);
        CHECK(hasError(load(kWeapons, row("1", "65", notFinite)), "speed_offroad_kmh"));
    }
}

TEST_CASE("data: columns are matched by name, not position") {
    const std::string w =
        "name,id,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n"
        "Test Rifle,rifle,small_arms,400,60,0.35,0.08,1,0,0,1\n";
    DataLoadResult r;
    parseWeaponsCsv(w, "weapons.csv", r);
    REQUIRE(r.ok());
    CHECK(r.tables.weapons[0].id == "rifle");
    CHECK(r.tables.weapons[0].name == "Test Rifle");
}

TEST_CASE("data: unit columns are matched by name (role fifth, as in data/units.csv)") {
    const std::string u =
        "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
        "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,mobility\n"
        "tank,adc,Test Tank,mbt,mbt,1,10,65,45,22,8,4,2,gun,700,western MBT,tracked\n"
        "lorry,adc,Test Lorry,truck,logistics,1,3,85,50,1,1,1,0,,60,6x6 truck,wheeled\n";
    const auto r = load(kWeapons, u);
    REQUIRE(r.ok());
    REQUIRE(r.tables.units.size() == 2);
    CHECK(r.tables.units[0].role == UnitRole::Mbt);
    CHECK(r.tables.units[0].size == 1);
    CHECK(r.tables.units[0].cost == 700);
    CHECK(r.tables.units[0].referenceClass == "western MBT");
    CHECK(r.tables.units[1].role == UnitRole::Logistics);
    CHECK(r.tables.units[1].weapons.empty());
}

TEST_CASE("data: CRLF, BOM, blank lines and quoted fields") {
    const std::string w = "\xEF\xBB\xBF" + std::string(kWeaponsHeader) +
                          "\r\nrifle,\"Rifle, \"\"Mk 2\"\"\",small_arms,400,60,0.35,0.08,1,0,0,1\r\n\r\n";
    DataLoadResult r;
    parseWeaponsCsv(w, "weapons.csv", r);
    REQUIRE(r.ok());
    REQUIRE(r.tables.weapons.size() == 1);
    CHECK(r.tables.weapons[0].name == "Rifle, \"Mk 2\"");
}

TEST_CASE("data: structural errors are reported with file and line") {
    SUBCASE("missing and unknown columns") {
        DataLoadResult r;
        parseWeaponsCsv("id,name,colour\n", "weapons.csv", r);
        CHECK(hasError(r, "weapons.csv:1: unknown column 'colour'"));
        CHECK(hasError(r, "missing column 'damage'"));
    }
    SUBCASE("wrong field count") {
        DataLoadResult r;
        parseWeaponsCsv(std::string(kWeaponsHeader) + "rifle,Rifle,small_arms\n", "weapons.csv", r);
        CHECK(hasError(r, "weapons.csv:2: expected 11 fields, found 3"));
    }
    SUBCASE("empty file") {
        DataLoadResult r;
        parseWeaponsCsv("", "weapons.csv", r);
        CHECK(hasError(r, "empty file"));
    }
    SUBCASE("unterminated quote") {
        DataLoadResult r;
        parseWeaponsCsv(std::string(kWeaponsHeader) + "rifle,\"Rifle,small_arms\n", "weapons.csv", r);
        CHECK(hasError(r, "weapons.csv:2: unterminated quoted field"));
    }
}

TEST_CASE("data: value errors are reported per field") {
    const auto bad = [](const std::string& row) {
        DataLoadResult r;
        parseWeaponsCsv(std::string(kWeaponsHeader) + row, "weapons.csv", r);
        return r;
    };
    CHECK(hasError(bad("rifle,R,laser,400,60,0.35,0.08,1,0,0,1\n"), "kind: 'laser' is not one of"));
    CHECK(hasError(bad("rifle,R,mg,4e2x,60,0.35,0.08,1,0,0,1\n"), "range_m: '4e2x' is not an integer"));
    CHECK(hasError(bad("rifle,R,mg,400,60,0;35,0.08,1,0,0,1\n"), "acc_short: '0;35' is not a finite number"));
    CHECK(hasError(bad("rifle,R,mg,400,60,nan,0.08,1,0,0,1\n"), "acc_short: 'nan' is not a finite number"));
    CHECK(hasError(bad("rifle,R,mg,400,,0.35,0.08,1,0,0,1\n"), "rof_per_min: '' is not a finite number"));
    CHECK(hasError(bad("Rifle,R,mg,400,60,0.35,0.08,1,0,0,1\n"), "id: 'Rifle' is not a valid id"));
    CHECK(hasError(bad("rifle,,mg,400,60,0.35,0.08,1,0,0,1\n"), "name: must not be empty"));
    // A rejected row is not added.
    CHECK(bad("rifle,R,laser,400,60,0.35,0.08,1,0,0,1\n").tables.weapons.empty());
}

TEST_CASE("data: duplicate ids and unknown weapon references") {
    auto r = load(kWeapons + "rifle,Again,mg,1,1,0,0,0,0,0,0\n",
                  std::string(kUnitsHeader) + unitRow("gun;plasma"));
    CHECK(hasError(r, "weapons.csv:4: duplicate id 'rifle'"));
    CHECK(hasError(r, "units.csv:2: weapons: unknown weapon 'plasma'"));
    CHECK(r.tables.weapons.size() == 2);
    CHECK(r.tables.units.empty());
}

TEST_CASE("data: unarmed units, roles and surface-to-air weapons") {
    const std::string w = kWeapons + "sam,Test SAM,sam,6000,4,0.7,0.5,2,0,10,6\n";
    const std::string u = std::string(kUnitsHeader) +
                          "uav,adc,Test UAV,drone,1,1,120,120,0,0,0,0,,120,small recon UAV,uav,air\n"
                          "ad,adc,Test AD,aa,1,5,70,45,4,3,2,1,sam,450,SHORAD vehicle,air_defence,wheeled\n"
                          "ew,adc,Test EW,truck,1,3,90,50,1,1,1,0,;,200,EW truck,ew,wheeled\n";
    const auto r = load(w, u);
    REQUIRE(r.ok());
    CHECK(r.tables.weapons[2].kind == WeaponKind::SurfaceToAir);
    REQUIRE(r.tables.units.size() == 3);
    CHECK(r.tables.units[0].weapons.empty());
    CHECK(r.tables.units[0].role == UnitRole::Uav);
    CHECK(r.tables.units[1].role == UnitRole::AirDefence);
    CHECK(r.tables.units[2].weapons.empty()); // only empty pieces: unarmed, not an error
    CHECK(r.tables.units[2].role == UnitRole::ElectronicWarfare);
    // #150 (vehicles.md 8.6): the bailed-out crew's role.
    const auto crew = load(w, std::string(kUnitsHeader) +
                                  "crew,adc,Vehicle Crew,infantry,4,1,6,5,0,0,0,0,rifle,0,crew,crew,foot\n");
    REQUIRE(crew.ok());
    CHECK(crew.tables.units[0].role == UnitRole::Crew);

    const auto bad = load(kWeapons, std::string(kUnitsHeader) +
                                        "x,adc,X,mbt,1,10,65,45,22,8,4,2,gun,700,MBT,tank,tracked\n");
    CHECK(hasError(bad, "units.csv:2: role: 'tank' is not one of"));
    CHECK(bad.tables.units.empty());

    // Role is a stat: changing it changes the content hash.
    std::string swapped = u;
    swapped.replace(swapped.find(",ew,"), 4, ",hq,");
    CHECK(load(w, swapped).tables.contentHash() != r.tables.contentHash());
}

TEST_CASE("data: number parsing ignores the C locale") {
    // Under a comma-decimal locale strtod("0.35") stops at the '.', which would
    // make the same file load differently per machine (ADR-0003).
    const char* previous = std::setlocale(LC_NUMERIC, nullptr);
    const std::string saved = previous ? previous : "C";
    bool switched = false;
    for (const char* name : {"de_DE.UTF-8", "de_DE.utf8", "de_DE", "German_Germany.1252", "German"}) {
        if (std::setlocale(LC_NUMERIC, name)) {
            switched = true;
            break;
        }
    }
    DataLoadResult r;
    parseWeaponsCsv(kWeapons, "weapons.csv", r);
    std::setlocale(LC_NUMERIC, saved.c_str());

    if (!switched) MESSAGE("no comma-decimal locale installed; checked under the default locale only");
    REQUIRE(r.ok());
    CHECK(r.tables.weapons[0].accuracyShort == doctest::Approx(0.35));
    CHECK(r.tables.weapons[1].accuracyLong == doctest::Approx(0.55));
}

TEST_CASE("data: content hash tracks stats, not display names") {
    const auto base = load(kWeapons, std::string(kUnitsHeader) + unitRow("gun"));
    REQUIRE(base.ok());
    const auto same = load(kWeapons, std::string(kUnitsHeader) + unitRow("gun"));
    CHECK(base.tables.contentHash() == same.tables.contentHash());

    std::string renamed = kWeapons;
    renamed.replace(renamed.find("Test Rifle"), 10, "Other Name");
    CHECK(load(renamed, std::string(kUnitsHeader) + unitRow("gun")).tables.contentHash() ==
          base.tables.contentHash());

    std::string buffed = kWeapons;
    buffed.replace(buffed.find("0.35"), 4, "0.36");
    CHECK(load(buffed, std::string(kUnitsHeader) + unitRow("gun")).tables.contentHash() !=
          base.tables.contentHash());
}

namespace {
const std::string kTerrainHeader = "class,mult_foot,mult_wheeled,mult_tracked\n";
const std::string kTerrainRows = "open,1.0,1.6,1.3\nroad,1,1,1\ntrack,1,1.25,1.1\nfield,1.2,2,1.4\n"
                                 "forest,1.5,0,3\nurban,1.1,1.3,1.5\nmarsh,2.5,0,4\n";
const std::string kMobilityHeader =
    "id,max_grade_pct,accel_ms2,decel_ms2,turn_rate_degs,min_turn_radius_m,"
    "pivot_angle_deg,max_lateral_accel_ms2,tight_cost_mult,manoeuvre_speed_ms\n";
const std::string kMobility =
    kMobilityHeader +
    "foot,100,0,0,0,0,0,0,1,0\nwheeled,40,1.5,5.0,0,9,0,3.0,8,2.0\ntracked,60,1.2,4.0,20,0,45,3.0,8,2.0\n";

DataLoadResult loadRules(const std::string& terrain, const std::string& mobility) {
    DataLoadResult r;
    parseTerrainCsv(terrain, "terrain.csv", r);
    parseMobilityCsv(mobility, "mobility.csv", r);
    return r;
}
} // namespace

TEST_CASE("data: terrain and mobility rules load into TerrainRules") {
    const auto r = loadRules(kTerrainHeader + kTerrainRows + "water,0,0,0\n", kMobility);
    REQUIRE(r.ok());
    const auto& t = r.tables.terrain;
    CHECK(t.multiplier[std::size_t(TerrainClass::Open)][std::size_t(Mobility::Wheeled)] ==
          doctest::Approx(1.6));
    CHECK(t.multiplier[std::size_t(TerrainClass::Forest)][std::size_t(Mobility::Tracked)] ==
          doctest::Approx(3));
    CHECK(t.maxGradePct[std::size_t(Mobility::Wheeled)] == doctest::Approx(40));
}

TEST_CASE("data: every terrain class and mobility class needs exactly one row") {
    SUBCASE("missing") {
        const auto r =
            loadRules(kTerrainHeader + kTerrainRows, kMobilityHeader + "foot,100,0,0,0,0,0,0,1,0\n");
        CHECK(hasError(r, "terrain.csv: no row for class 'water'"));
        CHECK(hasError(r, "mobility.csv: no row for id 'wheeled'"));
        CHECK(hasError(r, "mobility.csv: no row for id 'tracked'"));
    }
    SUBCASE("duplicate") {
        const auto r = loadRules(kTerrainHeader + kTerrainRows + "water,0,0,0\nroad,2,2,2\n",
                                 kMobility + "foot,50,0,0,0,0,0,0,1,0\n");
        CHECK(hasError(r, "terrain.csv:10: duplicate class 'road'"));
        CHECK(hasError(r, "mobility.csv:5: duplicate id 'foot'"));
        // The first row wins; the duplicate is not applied.
        CHECK(r.tables.terrain.multiplier[std::size_t(TerrainClass::Road)][0] == doctest::Approx(1));
    }
    SUBCASE("unknown") {
        const auto r = loadRules(kTerrainHeader + kTerrainRows + "lava,0,0,0\n",
                                 kMobility + "hover,10,1,1,0,5,0,3.0,8,2.0\n");
        CHECK(hasError(r, "terrain.csv:9: class: 'lava' is not one of"));
        CHECK(hasError(r, "mobility.csv:5: id: 'hover' is not one of"));
    }
}

TEST_CASE("data: out-of-range multipliers load but quantise safely") {
    // Ranges are the schema's job (validate.py, CI). If a hand edit slips past it, the grid still
    // cannot overflow: rebuildCosts caps the multiplier at 15.9 and treats <= 0 as impassable.
    const auto r = loadRules(kTerrainHeader + "open,1000,-3,15.9\n" +
                                 kTerrainRows.substr(kTerrainRows.find("road")) + "water,0,0,0\n",
                             kMobility);
    REQUIRE(r.ok());
    auto grid = GameplayGrid::create(kChunkCells, kChunkCells);
    REQUIRE(grid);
    grid->rebuildCosts(r.tables.terrain);             // every cell is Open
    CHECK(grid->costAt(3, 3, Mobility::Foot) == 254); // capped at 15.9 (maps.md 4)
    CHECK_FALSE(grid->passable(3, 3, Mobility::Wheeled));
    CHECK(grid->costAt(3, 3, Mobility::Tracked) == 254); // 15.9 * 16 = 254.4
    CHECK(hasError(loadRules(kTerrainHeader + "open,inf,1,1\n", kMobility),
                   "terrain.csv:2: mult_foot: 'inf' is not a finite number"));
}

TEST_CASE("data: content hash tracks terrain rules") {
    const auto a = loadRules(kTerrainHeader + kTerrainRows + "water,0,0,0\n", kMobility);
    const auto b = loadRules(kTerrainHeader + kTerrainRows + "water,0,0.5,0\n", kMobility);
    std::string steeper = kMobility;
    steeper.replace(steeper.find("wheeled,40"), 10, "wheeled,45");
    const auto c = loadRules(kTerrainHeader + kTerrainRows + "water,0,0,0\n", steeper);
    CHECK(a.tables.contentHash() != b.tables.contentHash());
    CHECK(a.tables.contentHash() != c.tables.contentHash());
}

// --- #97: units.csv `mobility` and mobility.csv's chassis columns (vehicles.md 2, 4.6, 6) ---

namespace {
// kMobility with one row replaced (the rows are "foot,...", "wheeled,...", "tracked,...").
std::string mobilityWith(const std::string& row) {
    const std::string id = row.substr(0, row.find(','));
    std::string text = kMobility;
    const std::size_t at = text.find("\n" + id + ",") + 1;
    text.replace(at, text.find('\n', at) - at, row);
    return text;
}
DataLoadResult loadMobility(const std::string& text) {
    DataLoadResult r;
    parseMobilityCsv(text, "mobility.csv", r);
    return r;
}
// One unit row of `cls` with `mobility` (role mbt: the role does not matter here).
DataLoadResult loadUnit(const std::string& cls, const std::string& mobility) {
    return load(kWeapons, std::string(kUnitsHeader) + "u,adc,U," + cls + ",1,10,65,45,0,0,0,0,,1,x,mbt," +
                              mobility + "\n");
}
} // namespace

TEST_CASE("data #97: a unit's mobility is foot, wheeled, tracked or air, and its class limits the choice") {
    const auto mobilityOf = [](const std::string& cls, const std::string& mobility) {
        const auto r = loadUnit(cls, mobility);
        REQUIRE(r.ok());
        return r.tables.units[0];
    };
    CHECK(mobilityOf("infantry", "foot").mobility == Mobility::Foot);
    CHECK(mobilityOf("engineer", "foot").mobility == Mobility::Foot);
    CHECK(mobilityOf("ifv", "wheeled").mobility == Mobility::Wheeled); // not the class's old default
    CHECK(mobilityOf("ifv", "tracked").mobility == Mobility::Tracked);
    CHECK(mobilityOf("artillery", "tracked").mobility == Mobility::Tracked);
    CHECK(mobilityOf("artillery", "wheeled").mobility == Mobility::Wheeled);
    for (const char* cls : {"mbt", "ifv", "apc", "truck", "artillery", "aa"}) {
        CAPTURE(cls);
        CHECK(mobilityOf(cls, "wheeled").drives());
        CHECK(mobilityOf(cls, "tracked").drives());
    }
    CHECK_FALSE(mobilityOf("drone", "air").mobility.has_value()); // air: no ground Mobility
    CHECK_FALSE(mobilityOf("helicopter", "air").mobility.has_value());
    CHECK_FALSE(mobilityOf("drone", "air").drives());
    CHECK_FALSE(mobilityOf("infantry", "foot").drives());

    CHECK(hasError(loadUnit("mbt", "hover"), "units.csv:2: mobility: 'hover' is not one of: foot, wheeled, "
                                             "tracked, air"));
    CHECK(hasError(loadUnit("mbt", ""), "units.csv:2: mobility: '' is not one of"));
    for (const char* bad : {"wheeled", "tracked", "air"}) {
        CAPTURE(bad);
        CHECK(hasError(loadUnit("infantry", bad), "units.csv:2: mobility: class 'infantry' must be foot"));
        CHECK(hasError(loadUnit("engineer", bad), "units.csv:2: mobility: class 'engineer' must be foot"));
    }
    for (const char* bad : {"foot", "wheeled", "tracked"}) {
        CAPTURE(bad);
        CHECK(hasError(loadUnit("drone", bad), "units.csv:2: mobility: class 'drone' must be air"));
        CHECK(hasError(loadUnit("helicopter", bad), "mobility: class 'helicopter' must be air"));
    }
    for (const char* cls : {"mbt", "ifv", "apc", "truck", "artillery", "aa"})
        for (const char* bad : {"foot", "air"}) {
            CAPTURE(cls);
            CAPTURE(bad);
            const auto r = loadUnit(cls, bad);
            CHECK(hasError(r, std::string("mobility: class '") + cls + "' must be wheeled or tracked"));
            CHECK(r.tables.units.empty());
        }
}

TEST_CASE("data #97: units.csv without the mobility column is refused") {
    std::string header = kUnitsHeader;
    header.replace(header.find(",mobility"), 9, "");
    const auto r = load(kWeapons, header + "u,adc,U,mbt,1,10,65,45,0,0,0,0,,1,x,mbt\n");
    CHECK(hasError(r, "units.csv:1: missing column 'mobility'"));
    CHECK(r.tables.units.empty());
}

TEST_CASE("data #97: mobility.csv chassis columns load, converted once (vehicles.md 4.6)") {
    const auto r = loadMobility(kMobility);
    REQUIRE(r.ok());
    const ChassisParams& foot = r.tables.chassis[std::size_t(Mobility::Foot)];
    const ChassisParams& wheeled = r.tables.chassis[std::size_t(Mobility::Wheeled)];
    const ChassisParams& tracked = r.tables.chassis[std::size_t(Mobility::Tracked)];
    CHECK(wheeled.accel == Scalar(1.5));
    CHECK(wheeled.decel == Scalar(5));
    CHECK(wheeled.minTurnRadius == Scalar(9));
    CHECK(wheeled.turnRate == 0);
    CHECK(tracked.accel == Scalar(1.2));
    CHECK(tracked.decel == Scalar(4));
    CHECK(tracked.minTurnRadius == 0);
    CHECK(double(tracked.turnRate) == doctest::Approx(0.349066).epsilon(1e-5)); // 20 deg/s
    CHECK(std::abs(double(tracked.pivotCos) - 0.70711) < 1e-5);                 // cos 45 deg
    for (const ChassisParams* c : {&foot, &wheeled, &tracked})
        CHECK(c->maxSpeed == 0); // per unit, from speed_offroad_kmh
    CHECK(foot.accel == 0);
    CHECK(foot.decel == 0);
    CHECK(foot.turnRate == 0);
    CHECK(foot.minTurnRadius == 0);
    CHECK(chassisValid(wheeled));
    CHECK(chassisValid(tracked));
    CHECK_FALSE(chassisValid(foot)); // nobody drives it

    // Other pivot angles, the schema's ends included.
    const auto pivotCos = [](const std::string& deg) {
        const auto t = loadMobility(mobilityWith("tracked,60,1.2,4.0,20,0," + deg + ",3.0,8,2.0"));
        REQUIRE(t.ok());
        return double(t.tables.chassis[std::size_t(Mobility::Tracked)].pivotCos);
    };
    CHECK(std::abs(pivotCos("10") - 0.984808) < 1e-5);
    CHECK(std::abs(pivotCos("60") - 0.5) < 1e-5);
    CHECK(std::abs(pivotCos("90")) < 1e-5);
    // The top of each range loads.
    CHECK(loadMobility(mobilityWith("tracked,60,20,20,180,0,90,3.0,8,2.0")).ok());
    CHECK(loadMobility(mobilityWith("wheeled,40,20,20,0,100,0,3.0,8,2.0")).ok());
}

TEST_CASE("data #98: max_lateral_accel_ms2 loads as read; foot must be 0, wheeled and tracked above 0") {
    const auto r = loadMobility(kMobility);
    REQUIRE(r.ok());
    CHECK(r.tables.chassis[std::size_t(Mobility::Foot)].maxLateralAccel == 0);
    CHECK(r.tables.chassis[std::size_t(Mobility::Wheeled)].maxLateralAccel == Scalar(3));
    CHECK(r.tables.chassis[std::size_t(Mobility::Tracked)].maxLateralAccel == Scalar(3));
    // Each row keeps its own value, and the ends of the schema's range (above 0 .. 20) load.
    const auto lateral = [](const std::string& row, Mobility m) {
        const auto t = loadMobility(mobilityWith(row));
        REQUIRE(t.ok());
        return t.tables.chassis[std::size_t(m)].maxLateralAccel;
    };
    CHECK(lateral("wheeled,40,1.5,5.0,0,9,0,4.5,8,2.0", Mobility::Wheeled) == Scalar(4.5));
    CHECK(lateral("wheeled,40,1.5,5.0,0,9,0,4.5,8,2.0", Mobility::Tracked) == Scalar(3));
    CHECK(lateral("tracked,60,1.2,4.0,20,0,45,20,8,2.0", Mobility::Tracked) == Scalar(20));
    CHECK(lateral("tracked,60,1.2,4.0,20,0,45,0.01,8,2.0", Mobility::Tracked) == Scalar(0.01));

    struct Case {
        const char* row;
        const char* error;
    };
    for (const Case& c : {
             // Shipped data can never switch the cornering limit off for a vehicle (0 = no limit in the
             // mover).
             Case{"wheeled,40,1.5,5.0,0,9,0,0,8,2.0",
                  "mobility.csv:3: max_lateral_accel_ms2: must be greater than 0 for wheeled"},
             Case{"tracked,60,1.2,4.0,20,0,45,0,8,2.0",
                  "mobility.csv:4: max_lateral_accel_ms2: must be greater than 0 for tracked"},
             Case{"foot,100,0,0,0,0,0,3.0,1,0", "mobility.csv:2: max_lateral_accel_ms2: must be 0 for foot"},
             Case{"wheeled,40,1.5,5.0,0,9,0,20.5,8,2.0",
                  "mobility.csv:3: max_lateral_accel_ms2: must be between 0 and 20"},
             Case{"tracked,60,1.2,4.0,20,0,45,-3,8,2.0",
                  "mobility.csv:4: max_lateral_accel_ms2: must be between 0 and 20"},
             Case{"tracked,60,1.2,4.0,20,0,45,nan,8,2.0",
                  "mobility.csv:4: max_lateral_accel_ms2: 'nan' is not a finite number"},
             Case{"wheeled,40,1.5,5.0,0,9,0,inf,8,2.0",
                  "mobility.csv:3: max_lateral_accel_ms2: 'inf' is not a finite number"},
         }) {
        CAPTURE(c.row);
        const auto bad = loadMobility(mobilityWith(c.row));
        CHECK(hasError(bad, c.error));
        const std::string id = std::string(c.row).substr(0, std::string(c.row).find(','));
        CHECK(hasError(bad, "mobility.csv: no row for id '" + id + "'")); // the refused row sets nothing
    }
    // A file from before #98 (no such column) is refused whole.
    const auto old =
        loadMobility("id,max_grade_pct,accel_ms2,decel_ms2,turn_rate_degs,min_turn_radius_m,pivot_angle_deg\n"
                     "foot,100,0,0,0,0,0\nwheeled,40,1.5,5.0,0,9,0\ntracked,60,1.2,4.0,20,0,45\n");
    CHECK(hasError(old, "mobility.csv:1: missing column 'max_lateral_accel_ms2'"));
    // chassisValid() is declared in simcore/vehicle.h, which this file includes directly (at the top, between
    // simcore/data.h and simcore/world.h, since #97): no transitive include is relied on.
    CHECK_FALSE(chassisValid(old.tables.chassis[std::size_t(Mobility::Wheeled)]));
}

TEST_CASE("data #161: tight_cost_mult loads as a whole number; foot must be 1, wheeled and tracked 2..16") {
    const auto r = loadMobility(kMobility);
    REQUIRE(r.ok());
    CHECK(r.tables.terrain.tightCostMult == std::array<std::uint32_t, kMobilityCount>{1, 8, 8});
    // Each row keeps its own value, and both ends of the vehicles' range load.
    const auto tight = [](const std::string& row) {
        const auto t = loadMobility(mobilityWith(row));
        REQUIRE(t.ok());
        return t.tables.terrain.tightCostMult;
    };
    CHECK(tight("wheeled,40,1.5,5.0,0,9,0,3.0,2,2.0") == std::array<std::uint32_t, kMobilityCount>{1, 2, 8});
    CHECK(tight("tracked,60,1.2,4.0,20,0,45,3.0,16,2.0") ==
          std::array<std::uint32_t, kMobilityCount>{1, 8, 16});

    struct Case {
        const char* row;
        const char* error;
    };
    for (const Case& c : {
             // Shipped data can never switch rule V1 off for a vehicle, or on for men on foot.
             Case{"wheeled,40,1.5,5.0,0,9,0,3.0,1,2.0",
                  "mobility.csv:3: tight_cost_mult: must be at least 2 for wheeled"},
             Case{"tracked,60,1.2,4.0,20,0,45,3.0,1,2.0",
                  "mobility.csv:4: tight_cost_mult: must be at least 2 for tracked"},
             Case{"foot,100,0,0,0,0,0,0,2,0", "mobility.csv:2: tight_cost_mult: must be 1 for foot"},
             Case{"foot,100,0,0,0,0,0,0,0,0", "mobility.csv:2: tight_cost_mult: must be between 1 and 16"},
             Case{"wheeled,40,1.5,5.0,0,9,0,3.0,0,2.0",
                  "mobility.csv:3: tight_cost_mult: must be between 1 and 16"},
             Case{"wheeled,40,1.5,5.0,0,9,0,3.0,17,2.0",
                  "mobility.csv:3: tight_cost_mult: must be between 1 and 16"},
             Case{"tracked,60,1.2,4.0,20,0,45,3.0,-8,2.0",
                  "mobility.csv:4: tight_cost_mult: must be between 1 and 16"},
             Case{"tracked,60,1.2,4.0,20,0,45,3.0,8.5,2.0", "mobility.csv:4: tight_cost_mult:"},
             Case{"wheeled,40,1.5,5.0,0,9,0,3.0,nan,2.0", "mobility.csv:3: tight_cost_mult:"},
             Case{"wheeled,40,1.5,5.0,0,9,0,3.0,,2.0", "mobility.csv:3: tight_cost_mult:"},
         }) {
        CAPTURE(c.row);
        const auto bad = loadMobility(mobilityWith(c.row));
        CHECK(hasError(bad, c.error));
        const std::string id = std::string(c.row).substr(0, std::string(c.row).find(','));
        CHECK(hasError(bad, "mobility.csv: no row for id '" + id + "'")); // the refused row sets nothing
    }
    // A file from before #161 (no such column) is refused whole.
    const auto old =
        loadMobility("id,max_grade_pct,accel_ms2,decel_ms2,turn_rate_degs,min_turn_radius_m,pivot_angle_deg,"
                     "max_lateral_accel_ms2\nfoot,100,0,0,0,0,0,0\nwheeled,40,1.5,5.0,0,9,0,3.0\ntracked,60,"
                     "1.2,4.0,20,0,45,3.0\n");
    CHECK(hasError(old, "mobility.csv:1: missing column 'tight_cost_mult'"));
    // The content hash tracks each vehicle's value.
    const auto hash = [](const std::string& row) {
        const auto t = loadMobility(mobilityWith(row));
        REQUIRE(t.ok());
        return t.tables.contentHash();
    };
    const std::uint64_t base = hash("wheeled,40,1.5,5.0,0,9,0,3.0,8,2.0");
    CHECK(hash("wheeled,40,1.5,5.0,0,9,0,3.0,9,2.0") != base);
    CHECK(hash("tracked,60,1.2,4.0,20,0,45,3.0,9,2.0") != base);
    CHECK(hash("wheeled,40,1.5,5.0,0,9,0,3.0,9,2.0") != hash("tracked,60,1.2,4.0,20,0,45,3.0,9,2.0"));
    // The shipped file (vehicles.md 9.2): foot 1, wheeled 8, tracked 8.
    const auto shipped = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(shipped.ok());
    CHECK(shipped.tables.terrain.tightCostMult == std::array<std::uint32_t, kMobilityCount>{1, 8, 8});
}

TEST_CASE("data: every column of the shipped mobility.csv has a schema property and is required by it") {
    // The schema (data/schema/mobility.schema.json) is what tools/data/validate.py checks the file against;
    // the loader repeats its ranges. A column in the CSV without a `properties` entry is refused by the
    // schema's additionalProperties: false, and one missing from `required` could be left out of a row
    // unnoticed. `properties` already had tight_cost_mult and manoeuvre_speed_ms before #161 and #162 (the
    // design PR for #155 added them, with their ranges and per-row rules); those two PRs only had to add
    // them to `required`, which is why their diffs show no `properties` line.
    const auto read = [](const std::filesystem::path& p) {
        std::ifstream in(p, std::ios::binary);
        REQUIRE(in.good());
        return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
    };
    const std::filesystem::path data(CONTENTION_DATA_DIR);
    std::string error;
    const auto schema = parseJson(read(data / "schema/mobility.schema.json"), error);
    REQUIRE_MESSAGE(schema, error);
    const JsonValue* properties = schema->find("properties");
    const JsonValue* required = schema->find("required");
    const JsonValue* extra = schema->find("additionalProperties");
    REQUIRE(properties);
    REQUIRE(required);
    REQUIRE(extra);
    CHECK(extra->kind == JsonValue::Kind::Bool);
    CHECK_FALSE(extra->boolean);
    const std::string csv = read(data / "mobility.csv");
    std::string header = csv.substr(0, csv.find('\n'));
    if (!header.empty() && header.back() == '\r') header.pop_back();
    std::vector<std::string> columns;
    for (std::size_t at = 0; at <= header.size();) {
        const std::size_t comma = std::min(header.find(',', at), header.size());
        columns.push_back(header.substr(at, comma - at));
        at = comma + 1;
    }
    CHECK(columns.size() == 10);
    CHECK(properties->members.size() == columns.size()); // the schema describes no column the file lacks
    for (const std::string& column : columns) {
        CAPTURE(column);
        const JsonValue* property = properties->find(column);
        REQUIRE(property);
        CHECK((property->find("type") || property->find("enum"))); // a type, or the list of spellings
        CHECK(std::any_of(required->items.begin(), required->items.end(),
                          [&](const JsonValue& v) { return v.text == column; }));
    }
    // The two #155 columns' ranges, which the loader repeats (kMaxTightCostMult, kMaxManoeuvreSpeed).
    const auto bound = [&](const char* column, const char* key) {
        const JsonValue* v = properties->find(column)->find(key);
        REQUIRE(v);
        return v->text;
    };
    CHECK(bound("tight_cost_mult", "minimum") == "1");
    CHECK(bound("tight_cost_mult", "maximum") == "16");
    CHECK(bound("manoeuvre_speed_ms", "minimum") == "0");
    CHECK(bound("manoeuvre_speed_ms", "maximum") == "5");
}

TEST_CASE("data #162: manoeuvre_speed_ms loads as read; foot must be 0, wheeled and tracked above 0") {
    const auto r = loadMobility(kMobility);
    REQUIRE(r.ok());
    CHECK(r.tables.chassis[std::size_t(Mobility::Foot)].manoeuvreSpeed == 0);
    CHECK(r.tables.chassis[std::size_t(Mobility::Wheeled)].manoeuvreSpeed == Scalar(2));
    CHECK(r.tables.chassis[std::size_t(Mobility::Tracked)].manoeuvreSpeed == Scalar(2));
    // Each row keeps its own value, and the ends of the schema's range (above 0 .. 5) load.
    const auto speed = [](const std::string& row, Mobility m) {
        const auto t = loadMobility(mobilityWith(row));
        REQUIRE(t.ok());
        return t.tables.chassis[std::size_t(m)].manoeuvreSpeed;
    };
    CHECK(speed("wheeled,40,1.5,5.0,0,9,0,3.0,8,1.5", Mobility::Wheeled) == Scalar(1.5));
    CHECK(speed("wheeled,40,1.5,5.0,0,9,0,3.0,8,1.5", Mobility::Tracked) == Scalar(2));
    CHECK(speed("tracked,60,1.2,4.0,20,0,45,3.0,8,5", Mobility::Tracked) == Scalar(5));
    CHECK(speed("tracked,60,1.2,4.0,20,0,45,3.0,8,0.01", Mobility::Tracked) == Scalar(0.01));

    struct Case {
        const char* row;
        const char* error;
    };
    for (const Case& c : {
             // Shipped data can never leave a vehicle without a manoeuvre speed (0 = no back-off in the
             // World).
             Case{"wheeled,40,1.5,5.0,0,9,0,3.0,8,0",
                  "mobility.csv:3: manoeuvre_speed_ms: must be greater than 0 for wheeled"},
             Case{"tracked,60,1.2,4.0,20,0,45,3.0,8,0",
                  "mobility.csv:4: manoeuvre_speed_ms: must be greater than 0 for tracked"},
             Case{"foot,100,0,0,0,0,0,0,1,2.0", "mobility.csv:2: manoeuvre_speed_ms: must be 0 for foot"},
             Case{"wheeled,40,1.5,5.0,0,9,0,3.0,8,5.5",
                  "mobility.csv:3: manoeuvre_speed_ms: must be between 0 and 5"},
             Case{"tracked,60,1.2,4.0,20,0,45,3.0,8,-2",
                  "mobility.csv:4: manoeuvre_speed_ms: must be between 0 and 5"},
             Case{"tracked,60,1.2,4.0,20,0,45,3.0,8,nan",
                  "mobility.csv:4: manoeuvre_speed_ms: 'nan' is not a finite number"},
             Case{"wheeled,40,1.5,5.0,0,9,0,3.0,8,inf",
                  "mobility.csv:3: manoeuvre_speed_ms: 'inf' is not a finite number"},
         }) {
        CAPTURE(c.row);
        const auto bad = loadMobility(mobilityWith(c.row));
        CHECK(hasError(bad, c.error));
        const std::string id = std::string(c.row).substr(0, std::string(c.row).find(','));
        CHECK(hasError(bad, "mobility.csv: no row for id '" + id + "'")); // the refused row sets nothing
    }
    // A file from before #162 (no such column) is refused whole.
    const auto old = loadMobility(
        "id,max_grade_pct,accel_ms2,decel_ms2,turn_rate_degs,min_turn_radius_m,pivot_angle_deg,"
        "max_lateral_accel_ms2,tight_cost_mult\nfoot,100,0,0,0,0,0,0,1\nwheeled,40,1.5,5.0,0,9,0,3.0,8\n"
        "tracked,60,1.2,4.0,20,0,45,3.0,8\n");
    CHECK(hasError(old, "mobility.csv:1: missing column 'manoeuvre_speed_ms'"));
    // The content hash tracks each vehicle's value.
    const auto hash = [](const std::string& row) {
        const auto t = loadMobility(mobilityWith(row));
        REQUIRE(t.ok());
        return t.tables.contentHash();
    };
    const std::uint64_t base = hash("wheeled,40,1.5,5.0,0,9,0,3.0,8,2.0");
    CHECK(hash("wheeled,40,1.5,5.0,0,9,0,3.0,8,2.5") != base);
    CHECK(hash("tracked,60,1.2,4.0,20,0,45,3.0,8,2.5") != base);
    CHECK(hash("wheeled,40,1.5,5.0,0,9,0,3.0,8,2.5") != hash("tracked,60,1.2,4.0,20,0,45,3.0,8,2.5"));
    // The shipped file (vehicles.md 9.2): foot 0, wheeled 2.0, tracked 2.0.
    const auto shipped = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(shipped.ok());
    CHECK(shipped.tables.chassis[std::size_t(Mobility::Foot)].manoeuvreSpeed == 0);
    CHECK(shipped.tables.chassis[std::size_t(Mobility::Wheeled)].manoeuvreSpeed == Scalar(2));
    CHECK(shipped.tables.chassis[std::size_t(Mobility::Tracked)].manoeuvreSpeed == Scalar(2));
}

TEST_CASE("data #97: a mobility row the mover cannot use, or outside the schema's ranges, is refused") {
    struct Case {
        const char* row;
        const char* error;
    };
    for (const Case& c : {
             // The mover's needs (vehicles.md 6): accel, decel, and a way to turn.
             Case{"tracked,60,1.2,4.0,0,0,45,3.0,8,2.0",
                  "mobility.csv:4: turn_rate_degs: must be greater than 0 for tracked"},
             Case{"tracked,60,0,4.0,20,0,45,3.0,8,2.0",
                  "mobility.csv:4: accel_ms2: must be greater than 0 for tracked"},
             Case{"tracked,60,1.2,0,20,0,45,3.0,8,2.0",
                  "mobility.csv:4: decel_ms2: must be greater than 0 for tracked"},
             Case{"wheeled,40,1.5,5.0,0,0,0,3.0,8,2.0",
                  "mobility.csv:3: min_turn_radius_m: must be greater than 0 for wheeled"},
             Case{"wheeled,40,0,5.0,0,9,0,3.0,8,2.0",
                  "mobility.csv:3: accel_ms2: must be greater than 0 for wheeled"},
             Case{"wheeled,40,1.5,0,0,9,0,3.0,8,2.0",
                  "mobility.csv:3: decel_ms2: must be greater than 0 for wheeled"},
             // A column that does not apply is 0: the mover reads a radius above 0 as "wheeled".
             Case{"tracked,60,1.2,4.0,20,9,45,3.0,8,2.0",
                  "mobility.csv:4: min_turn_radius_m: must be 0 for tracked"},
             Case{"wheeled,40,1.5,5.0,20,9,0,3.0,8,2.0",
                  "mobility.csv:3: turn_rate_degs: must be 0 for wheeled"},
             Case{"wheeled,40,1.5,5.0,0,9,45,3.0,8,2.0",
                  "mobility.csv:3: pivot_angle_deg: must be 0 for wheeled"},
             Case{"foot,100,1,0,0,0,0,0,1,0", "mobility.csv:2: accel_ms2: must be 0 for foot"},
             Case{"foot,100,0,1,0,0,0,0,1,0", "mobility.csv:2: decel_ms2: must be 0 for foot"},
             Case{"foot,100,0,0,1,0,0,0,1,0", "mobility.csv:2: turn_rate_degs: must be 0 for foot"},
             Case{"foot,100,0,0,0,1,0,0,1,0", "mobility.csv:2: min_turn_radius_m: must be 0 for foot"},
             Case{"foot,100,0,0,0,0,45,0,1,0", "mobility.csv:2: pivot_angle_deg: must be 0 for foot"},
             // The pivot angle is 10..90 degrees (the cosine series is good on 0..90).
             Case{"tracked,60,1.2,4.0,20,0,0,3.0,8,2.0",
                  "mobility.csv:4: pivot_angle_deg: must be between 10 and 90 for tracked"},
             Case{"tracked,60,1.2,4.0,20,0,9.9,3.0,8,2.0",
                  "mobility.csv:4: pivot_angle_deg: must be between 10 and 90 for tracked"},
             Case{"tracked,60,1.2,4.0,20,0,90.5,3.0,8,2.0",
                  "mobility.csv:4: pivot_angle_deg: must be between 0 and 90"},
             // Ranges.
             Case{"tracked,60,20.5,4.0,20,0,45,3.0,8,2.0",
                  "mobility.csv:4: accel_ms2: must be between 0 and 20"},
             Case{"tracked,60,-1,4.0,20,0,45,3.0,8,2.0",
                  "mobility.csv:4: accel_ms2: must be between 0 and 20"},
             Case{"tracked,60,1.2,21,20,0,45,3.0,8,2.0",
                  "mobility.csv:4: decel_ms2: must be between 0 and 20"},
             Case{"tracked,60,1.2,-4,20,0,45,3.0,8,2.0",
                  "mobility.csv:4: decel_ms2: must be between 0 and 20"},
             Case{"tracked,60,1.2,4.0,181,0,45,3.0,8,2.0",
                  "mobility.csv:4: turn_rate_degs: must be between 0 and 180"},
             Case{"tracked,60,1.2,4.0,-20,0,45,3.0,8,2.0",
                  "mobility.csv:4: turn_rate_degs: must be between 0 and 180"},
             Case{"wheeled,40,1.5,5.0,0,101,0,3.0,8,2.0",
                  "mobility.csv:3: min_turn_radius_m: must be between 0 and 100"},
             Case{"wheeled,40,1.5,5.0,0,-9,0,3.0,8,2.0",
                  "mobility.csv:3: min_turn_radius_m: must be between 0 and 100"},
             Case{"tracked,60,1.2,4.0,20,0,-45,3.0,8,2.0",
                  "mobility.csv:4: pivot_angle_deg: must be between 0 and 90"},
             Case{"tracked,60,nan,4.0,20,0,45,3.0,8,2.0",
                  "mobility.csv:4: accel_ms2: 'nan' is not a finite number"},
             Case{"tracked,60,1.2,4.0,inf,0,45,3.0,8,2.0",
                  "mobility.csv:4: turn_rate_degs: 'inf' is not a finite number"},
         }) {
        CAPTURE(c.row);
        const auto r = loadMobility(mobilityWith(c.row));
        CHECK(hasError(r, c.error));
        // The refused row sets nothing, and its id then has no row.
        const std::string id = std::string(c.row).substr(0, std::string(c.row).find(','));
        CHECK(hasError(r, "mobility.csv: no row for id '" + id + "'"));
        const Mobility m = id == "foot"      ? Mobility::Foot
                           : id == "wheeled" ? Mobility::Wheeled
                                             : Mobility::Tracked;
        CHECK_FALSE(chassisValid(r.tables.chassis[std::size_t(m)]));
        CHECK(r.tables.chassis[std::size_t(m)].accel == 0);
    }
    // A missing column is an error for the whole file.
    const auto old = loadMobility("id,max_grade_pct\nfoot,100\nwheeled,40\ntracked,60\n");
    for (const char* column :
         {"accel_ms2", "decel_ms2", "turn_rate_degs", "min_turn_radius_m", "pivot_angle_deg",
          "max_lateral_accel_ms2", "tight_cost_mult", "manoeuvre_speed_ms"})
        CHECK(hasError(old, std::string("mobility.csv:1: missing column '") + column + "'"));
}

TEST_CASE("data #97: the content hash tracks a unit's mobility and every chassis number") {
    const auto unitHash = [](const std::string& cls, const std::string& mobility) {
        const auto r = loadUnit(cls, mobility);
        REQUIRE(r.ok());
        return r.tables.contentHash();
    };
    CHECK(unitHash("ifv", "wheeled") != unitHash("ifv", "tracked"));
    CHECK(unitHash("ifv", "wheeled") == unitHash("ifv", "wheeled"));
    const auto hash = [](const std::string& row) {
        const auto r = loadMobility(mobilityWith(row));
        REQUIRE(r.ok());
        return r.tables.contentHash();
    };
    const std::uint64_t base = hash("tracked,60,1.2,4.0,20,0,45,3.0,8,2.0");
    CHECK(hash("tracked,60,1.2,4.0,20,0,45,3.0,8,2.0") == base);
    CHECK(hash("tracked,60,1.3,4.0,20,0,45,3.0,8,2.0") != base); // accel
    CHECK(hash("tracked,60,1.2,4.5,20,0,45,3.0,8,2.0") != base); // decel
    CHECK(hash("tracked,60,1.2,4.0,30,0,45,3.0,8,2.0") != base); // turn rate
    CHECK(hash("tracked,60,1.2,4.0,20,0,60,3.0,8,2.0") != base); // pivot angle
    CHECK(hash("wheeled,40,1.5,5.0,0,10,0,3.0,8,2.0") != base);  // turn radius
    CHECK(hash("wheeled,40,1.8,5.0,0,9,0,3.0,8,2.0") != base);
    CHECK(hash("tracked,60,1.2,4.0,20,0,45,3.5,8,2.0") != base); // #98: the cornering limit, each row's
    CHECK(hash("wheeled,40,1.5,5.0,0,9,0,3.5,8,2.0") != base);
    CHECK(hash("wheeled,40,1.5,5.0,0,9,0,3.5,8,2.0") != hash("tracked,60,1.2,4.0,20,0,45,3.5,8,2.0"));
}

#ifdef CONTENTION_DATA_DIR
// #97: the shipped files, as vehicles.md 2.1 and 3 list them.
TEST_CASE("data #97: the repository's units carry a mobility and its chassis rows are vehicles.md 2.1's") {
    const auto r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    const auto unit = [&](const char* id) -> const UnitDef& {
        const auto u = r.tables.unitIndex(id);
        REQUIRE(u);
        return r.tables.units[*u];
    };
    CHECK(unit("adc_artillery").mobility == Mobility::Tracked); // wheeled under the old class map
    CHECK(unit("psa_ifv").mobility == Mobility::Wheeled);       // tracked under the old class map
    CHECK(unit("adc_rifle_squad").mobility == Mobility::Foot);
    CHECK_FALSE(unit("adc_uav").mobility.has_value()); // air
    // Section 3: exactly these 17 are tracked; 35 are wheeled.
    const std::vector<std::string> trackedIds = {
        "adc_ifv",       "adc_mbt",        "adc_artillery",   "edp_ifv", "edp_mbt",
        "edp_heavy_mbt", "edp_artillery",  "edp_air_defence", "psa_mbt", "scu_mbt",
        "dsa_ifv",       "dsa_mbt",        "iof_company_hq",  "iof_ifv", "iof_mbt",
        "iof_artillery", "iof_air_defence"};
    std::size_t tracked = 0, wheeled = 0;
    for (const UnitDef& u : r.tables.units) {
        const bool listed = std::find(trackedIds.begin(), trackedIds.end(), u.id) != trackedIds.end();
        CAPTURE(u.id);
        CHECK((u.mobility == Mobility::Tracked) == listed);
        tracked += u.mobility == Mobility::Tracked;
        wheeled += u.mobility == Mobility::Wheeled;
    }
    CHECK(tracked == trackedIds.size());
    CHECK(tracked == 17);
    CHECK(wheeled == 35);
    const ChassisParams& t = r.tables.chassis[std::size_t(Mobility::Tracked)];
    CHECK(t.accel == Scalar(1.2));
    CHECK(t.decel == Scalar(4));
    CHECK(double(t.turnRate) == doctest::Approx(0.349066).epsilon(1e-5));
    CHECK(std::abs(double(t.pivotCos) - 0.70711) < 1e-5);
    CHECK(t.minTurnRadius == 0);
    const ChassisParams& w = r.tables.chassis[std::size_t(Mobility::Wheeled)];
    CHECK(w.accel == Scalar(1.5));
    CHECK(w.decel == Scalar(5));
    CHECK(w.minTurnRadius == Scalar(9));
    CHECK(w.turnRate == 0);
    // #98 (vehicles.md 4.4): 3.0 m/s^2 for both, and above 0 for every chassis a unit drives, so no shipped
    // vehicle corners without the limit (0 would mean "no limit" in the mover).
    CHECK(t.maxLateralAccel == Scalar(3));
    CHECK(w.maxLateralAccel == Scalar(3));
    CHECK(r.tables.chassis[std::size_t(Mobility::Foot)].maxLateralAccel == 0);
    for (const UnitDef& u : r.tables.units)
        if (u.drives()) {
            CAPTURE(u.id);
            CHECK(r.tables.chassis[std::size_t(*u.mobility)].maxLateralAccel > 0);
        }
    // And a World takes them (worldConfigError(), #96).
    CHECK(worldConfigError({.data = &r.tables}).empty());
}

TEST_CASE("data: grid costs build from the repository's terrain rules") {
    const auto r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    auto grid = GameplayGrid::create(kChunkCells, kChunkCells);
    REQUIRE(grid);
    // Away from the map edge and from each other, so no cell here is tight (vehicles.md 9.3, #161).
    grid->setTerrain(10, 10, TerrainClass::Road);
    grid->setTerrain(1, 0, TerrainClass::Forest);
    grid->setTerrain(20, 20, TerrainClass::Water);
    grid->rebuildCosts(r.tables.terrain);
    CHECK(grid->costAt(10, 10, Mobility::Wheeled) == 16); // road = normal speed
    CHECK(grid->passable(1, 0, Mobility::Foot));
    CHECK(grid->passable(1, 0, Mobility::Tracked));
    CHECK_FALSE(grid->passable(1, 0, Mobility::Wheeled)); // no wheels through forest
    for (auto m : {Mobility::Foot, Mobility::Wheeled, Mobility::Tracked})
        CHECK_FALSE(grid->passable(20, 20, m));
    // A 1.5 m rise over one 2 m cell is a 75% grade: too steep for wheels (40%), fine on foot (100%).
    grid->setHeight(5, 5, Scalar(1.5));
    grid->rebuildCosts(r.tables.terrain);
    CHECK_FALSE(grid->passable(5, 5, Mobility::Wheeled));
    CHECK_FALSE(grid->passable(5, 5, Mobility::Tracked)); // 60%
    CHECK(grid->passable(5, 5, Mobility::Foot));
}

TEST_CASE("data: the repository's data/ directory loads cleanly") {
    const auto r = loadDataDirectory(CONTENTION_DATA_DIR);
    for (const auto& e : r.errors)
        MESSAGE(e);
    REQUIRE(r.ok());
    CHECK(r.tables.weapons.size() >= 1);
    CHECK(r.tables.units.size() >= 1);
    for (const auto& u : r.tables.units) {
        for (auto wi : u.weapons)
            CHECK(wi < r.tables.weapons.size());
    }
}

// vehicles.md 8.6 / 8.12 check 4b, as far as the sim relies on it: every faction that fields an armoured
// unit has a crew_units entry naming an infantry row of that faction with role crew, armed, and big enough
// for the largest crew.
TEST_CASE("data: every faction with a vehicle has a crew unit (crew_units, role crew)") {
    const auto r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    REQUIRE(r.tables.combat);
    const VehicleDamageRules& vd = r.tables.combat->vehicleDamage;
    std::int32_t maxCrew = 0;
    for (std::int32_t n : vd.crew)
        maxCrew = std::max(maxCrew, n);
    std::size_t vehicles = 0;
    for (const auto& u : r.tables.units) {
        if (!vd.armoured(u.unitClass)) continue;
        ++vehicles;
        CAPTURE(u.id);
        const auto e = std::find_if(vd.crewUnits.begin(), vd.crewUnits.end(),
                                    [&](const auto& p) { return p.first == u.faction; });
        REQUIRE(e != vd.crewUnits.end());
        const auto c = r.tables.unitIndex(e->second);
        REQUIRE(c);
        const UnitDef& crew = r.tables.units[*c];
        CHECK(crew.faction == u.faction);
        CHECK(crew.unitClass == UnitClass::Infantry);
        CHECK(crew.role == UnitRole::Crew);
        CHECK(crew.size >= maxCrew);
        CHECK_FALSE(crew.weapons.empty());
    }
    CHECK(vehicles > 0);
    // crew_units is data the World reads: it is in the content hash.
    DataTables other = r.tables;
    other.combat->vehicleDamage.crewUnits[0].second = "x";
    CHECK(other.contentHash() != r.tables.contentHash());
}

TEST_CASE("data: missing directory reports which file") {
    const auto r = loadDataDirectory(std::filesystem::path(CONTENTION_DATA_DIR) / "does-not-exist");
    CHECK(hasError(r, "weapons.csv: cannot open file"));
    CHECK(hasError(r, "units.csv: cannot open file"));
    CHECK(hasError(r, "terrain.csv: cannot open file"));
    CHECK(hasError(r, "mobility.csv: cannot open file"));
}
#endif
