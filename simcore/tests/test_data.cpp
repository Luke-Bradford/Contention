#include <doctest/doctest.h>

#include <algorithm>
#include <clocale>
#include <string>

#include "simcore/data.h"

using namespace simcore;

namespace {

constexpr const char* kWeaponsHeader =
    "id,name,kind,range_m,rof_per_min,acc_short,acc_long,suppression,ke_pen,he_pen,damage\n";
constexpr const char* kUnitsHeader =
    "id,faction,name,class,size,hp,speed_road_kmh,speed_offroad_kmh,"
    "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class,role\n";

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
    return "tank,atlantic,Test Tank,mbt,1,10,65,45,22,8,4,2," + weapons + ",700,western MBT,mbt\n";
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
               offroad + ",22,8,4,2,gun,700,western MBT,mbt\n";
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
    const std::string u = "id,faction,name,class,role,size,hp,speed_road_kmh,speed_offroad_kmh,"
                          "armour_front,armour_side,armour_rear,armour_top,weapons,cost,reference_class\n"
                          "tank,adc,Test Tank,mbt,mbt,1,10,65,45,22,8,4,2,gun,700,western MBT\n"
                          "lorry,adc,Test Lorry,truck,logistics,1,3,85,50,1,1,1,0,,60,6x6 truck\n";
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
                          "uav,adc,Test UAV,drone,1,1,120,120,0,0,0,0,,120,small recon UAV,uav\n"
                          "ad,adc,Test AD,aa,1,5,70,45,4,3,2,1,sam,450,SHORAD vehicle,air_defence\n"
                          "ew,adc,Test EW,truck,1,3,90,50,1,1,1,0,;,200,EW truck,ew\n";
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
                                  "crew,adc,Vehicle Crew,infantry,4,1,6,5,0,0,0,0,rifle,0,crew,crew\n");
    REQUIRE(crew.ok());
    CHECK(crew.tables.units[0].role == UnitRole::Crew);

    const auto bad =
        load(kWeapons, std::string(kUnitsHeader) + "x,adc,X,mbt,1,10,65,45,22,8,4,2,gun,700,MBT,tank\n");
    CHECK(hasError(bad, "units.csv:2: role: 'tank' is not one of"));
    CHECK(bad.tables.units.empty());

    // Role is a stat: changing it changes the content hash.
    std::string swapped = u;
    swapped.replace(swapped.find(",ew\n"), 4, ",hq\n");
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
const std::string kMobility = "id,max_grade_pct\nfoot,100\nwheeled,40\ntracked,60\n";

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
        const auto r = loadRules(kTerrainHeader + kTerrainRows, "id,max_grade_pct\nfoot,100\n");
        CHECK(hasError(r, "terrain.csv: no row for class 'water'"));
        CHECK(hasError(r, "mobility.csv: no row for id 'wheeled'"));
        CHECK(hasError(r, "mobility.csv: no row for id 'tracked'"));
    }
    SUBCASE("duplicate") {
        const auto r =
            loadRules(kTerrainHeader + kTerrainRows + "water,0,0,0\nroad,2,2,2\n", kMobility + "foot,50\n");
        CHECK(hasError(r, "terrain.csv:10: duplicate class 'road'"));
        CHECK(hasError(r, "mobility.csv:5: duplicate id 'foot'"));
        // The first row wins; the duplicate is not applied.
        CHECK(r.tables.terrain.multiplier[std::size_t(TerrainClass::Road)][0] == doctest::Approx(1));
    }
    SUBCASE("unknown") {
        const auto r = loadRules(kTerrainHeader + kTerrainRows + "lava,0,0,0\n", kMobility + "hover,10\n");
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
    steeper.replace(steeper.find("40"), 2, "45");
    const auto c = loadRules(kTerrainHeader + kTerrainRows + "water,0,0,0\n", steeper);
    CHECK(a.tables.contentHash() != b.tables.contentHash());
    CHECK(a.tables.contentHash() != c.tables.contentHash());
}

#ifdef CONTENTION_DATA_DIR
TEST_CASE("data: grid costs build from the repository's terrain rules") {
    const auto r = loadDataDirectory(CONTENTION_DATA_DIR);
    REQUIRE(r.ok());
    auto grid = GameplayGrid::create(kChunkCells, kChunkCells);
    REQUIRE(grid);
    grid->setTerrain(0, 0, TerrainClass::Road);
    grid->setTerrain(1, 0, TerrainClass::Forest);
    grid->setTerrain(2, 0, TerrainClass::Water);
    grid->rebuildCosts(r.tables.terrain);
    CHECK(grid->costAt(0, 0, Mobility::Wheeled) == 16); // road = normal speed
    CHECK(grid->passable(1, 0, Mobility::Foot));
    CHECK(grid->passable(1, 0, Mobility::Tracked));
    CHECK_FALSE(grid->passable(1, 0, Mobility::Wheeled)); // no wheels through forest
    for (auto m : {Mobility::Foot, Mobility::Wheeled, Mobility::Tracked})
        CHECK_FALSE(grid->passable(2, 0, m));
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
