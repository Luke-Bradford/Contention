#include "simcore/data.h"

#include <algorithm>
#include <charconv>
#include <cmath>
#include <fstream>
#include <iterator>
#include <span>
#include <sstream>
#include <utility>

#include "simcore/hash.h"
#include "simcore/json.h"

namespace simcore {
namespace {

// ---------------------------------------------------------------------------
// Enum spellings. These must match the "enum" lists in data/schema/*.json.

constexpr std::pair<std::string_view, WeaponKind> kWeaponKinds[] = {
    {"small_arms", WeaponKind::SmallArms}, {"mg", WeaponKind::MachineGun},
    {"cannon", WeaponKind::Cannon},        {"atgm", WeaponKind::Atgm},
    {"he", WeaponKind::HighExplosive},     {"sam", WeaponKind::SurfaceToAir},
};

constexpr std::pair<std::string_view, UnitRole> kUnitRoles[] = {
    {"rifle", UnitRole::Rifle},
    {"mg", UnitRole::MachineGun},
    {"at", UnitRole::AntiTank},
    {"recon", UnitRole::Recon},
    {"mortar", UnitRole::Mortar},
    {"engineer", UnitRole::Engineer},
    {"ltv", UnitRole::Ltv},
    {"apc", UnitRole::Apc},
    {"ifv", UnitRole::Ifv},
    {"mbt", UnitRole::Mbt},
    {"artillery", UnitRole::Artillery},
    {"air_defence", UnitRole::AirDefence},
    {"uav", UnitRole::Uav},
    {"logistics", UnitRole::Logistics},
    {"ew", UnitRole::ElectronicWarfare},
    {"hq", UnitRole::Headquarters},
    {"fire_support", UnitRole::FireSupport},
    {"crew", UnitRole::Crew},
};

constexpr std::pair<std::string_view, UnitClass> kUnitClasses[] = {
    {"infantry", UnitClass::Infantry},
    {"mbt", UnitClass::Mbt},
    {"ifv", UnitClass::Ifv},
    {"apc", UnitClass::Apc},
    {"truck", UnitClass::Truck},
    {"helicopter", UnitClass::Helicopter},
    {"artillery", UnitClass::Artillery},
    {"aa", UnitClass::AirDefence},
    {"drone", UnitClass::Drone},
    {"engineer", UnitClass::Engineer},
};

constexpr std::pair<std::string_view, TerrainClass> kTerrainClasses[] = {
    {"open", TerrainClass::Open},   {"road", TerrainClass::Road},     {"track", TerrainClass::Track},
    {"field", TerrainClass::Field}, {"forest", TerrainClass::Forest}, {"urban", TerrainClass::Urban},
    {"marsh", TerrainClass::Marsh}, {"water", TerrainClass::Water},
};
static_assert(std::size(kTerrainClasses) == kTerrainClassCount, "every TerrainClass needs a spelling");

constexpr std::pair<std::string_view, Mobility> kMobilities[] = {
    {"foot", Mobility::Foot}, {"wheeled", Mobility::Wheeled}, {"tracked", Mobility::Tracked}};
static_assert(std::size(kMobilities) == kMobilityCount, "every Mobility needs a spelling");
// units.csv `mobility` (vehicles.md 2.2): the three grid types, and `air`, which is not a ground mover and
// so has no Mobility value.
constexpr std::pair<std::string_view, std::optional<Mobility>> kUnitMobilities[] = {
    {"foot", Mobility::Foot},
    {"wheeled", Mobility::Wheeled},
    {"tracked", Mobility::Tracked},
    {"air", std::nullopt}};
// mobility.csv ranges, as data/schema/mobility.schema.json (vehicles.md 2.1, 4.6).
constexpr Scalar kMaxChassisAccel = 20;
constexpr Scalar kMaxTurnRateDegS = 180;
constexpr Scalar kMaxTurnRadiusM = 100;
constexpr Scalar kMinPivotAngleDeg = 10, kMaxPivotAngleDeg = 90;
constexpr Scalar kMaxLateralAccel = 20; // max_lateral_accel_ms2 (vehicles.md 4.4, #98)
// tight_cost_mult (vehicles.md 9.2, #161): 1 for foot, the schema's range for the vehicles.
constexpr std::int32_t kMaxTightCostMult = 16;
constexpr std::int32_t kMinVehicleTightCostMult = 2;
constexpr Scalar kMaxManoeuvreSpeed = 5; // manoeuvre_speed_ms (vehicles.md 9.2, #162)
static_assert(std::size(kUnitClasses) == kUnitClassCount, "every UnitClass needs a spelling");

constexpr std::pair<std::string_view, CoverClass> kCoverClasses[] = {
    {"none", CoverClass::None}, {"light", CoverClass::Light}, {"heavy", CoverClass::Heavy}};
static_assert(std::size(kCoverClasses) == kCoverClassCount, "every CoverClass needs a spelling");

constexpr std::pair<std::string_view, MovePace> kMovePaces[] = {
    {"normal", MovePace::Normal}, {"fast", MovePace::Fast}, {"careful", MovePace::Careful}};
static_assert(std::size(kMovePaces) == kMovePaceCount, "every MovePace needs a spelling");

constexpr std::pair<std::string_view, HeDelivery> kHeDeliveries[] = {{"indirect", HeDelivery::Indirect},
                                                                     {"direct", HeDelivery::Direct},
                                                                     {"direct_soft", HeDelivery::DirectSoft}};

// Feature::None has no entry in the file: it is the absence of a feature.
constexpr std::pair<std::string_view, Feature> kFeatures[] = {{"hedge", Feature::Hedge},
                                                              {"wall", Feature::Wall},
                                                              {"building", Feature::Building},
                                                              {"hulk", Feature::Hulk}};
// Map props (#274): rows of props.json, not of features.csv / combat_rules.json. Fence is the line type.
constexpr std::pair<std::string_view, Feature> kPropTypes[] = {{"vehicle", Feature::Vehicle},
                                                               {"shed", Feature::Shed},
                                                               {"pile", Feature::Pile},
                                                               {"bales", Feature::Bales},
                                                               {"fence", Feature::Fence}};
// None, Ruin (#295) and BurningHulk (#1335): no map file or data file names them.
static_assert(std::size(kFeatures) + std::size(kPropTypes) + 3 == kFeatureCount,
              "every Feature but None, Ruin and BurningHulk needs a spelling");

// Upper bound on durations in combat_rules.json that the sim turns into ticks (an hour = 72,000 ticks), so
// lround and the tick additions stay well-defined whatever the file says.
constexpr Scalar kMaxRuleSeconds = 3600;

// Smoke (#195): "none" is first so the source rows skip it. Bounds are the schema's
// (data/schema/combat_rules.schema.json).
constexpr std::pair<std::string_view, SmokeSource> kSmokeSources[] = {
    {"none", SmokeSource::None}, {"grenade", SmokeSource::Grenade}, {"discharger", SmokeSource::Discharger}};
static_assert(std::size(kSmokeSources) == kSmokeSourceCount, "every SmokeSource needs a spelling");
constexpr std::int32_t kMaxSmokeClouds = 4096;
constexpr std::int32_t kMaxSmokeRadiusM = 100;
constexpr std::int32_t kMaxSmokeCharges = 20;
constexpr std::size_t kMaxDischargerOffsets = 16;

// vehicle_damage (#149, vehicles.md 8): the outcome rows by facing and the outcomes in walk order.
constexpr std::pair<std::string_view, ArmourFacing> kArmourFacings[] = {
    {"front", ArmourFront}, {"side", ArmourSide}, {"rear", ArmourRear}, {"top", ArmourTop}};
constexpr std::pair<std::string_view, MissileGuidance> kMissileGuidances[] = {
    {"fire_and_forget", MissileGuidance::FireAndForget}, {"command", MissileGuidance::Command}};
constexpr std::pair<std::string_view, VehicleOutcome> kVehicleOutcomes[] = {
    {"no_effect", VehicleOutcome::NoEffect},     {"shaken", VehicleOutcome::Shaken},
    {"mobility", VehicleOutcome::Mobility},      {"firepower", VehicleOutcome::Firepower},
    {"knocked_out", VehicleOutcome::KnockedOut}, {"brewed_up", VehicleOutcome::BrewedUp}};
static_assert(std::size(kArmourFacings) == kArmourFacingCount, "every facing needs a row");
static_assert(std::size(kVehicleOutcomes) == kVehicleOutcomeCount, "every outcome needs a spelling");

// take_cover bounds, the same as data/schema/combat_rules.schema.json (#173).
constexpr std::int32_t kMaxTakeCoverRadiusCells = 16;
constexpr Scalar kMaxTakeCoverGuessAheadM = 1000;
constexpr std::int32_t kMaxTakeCoverUnderFireRadiusCells = 8;
constexpr Scalar kMaxTakeCoverUnderFireGapS = 60;

// Column order here is the order rows are read in; the file may order its
// columns differently. Must match "required" in the schema (which also sets
// additionalProperties: false, so no extra columns either).
constexpr std::string_view kWeaponColumns[] = {"id",          "name",      "kind",     "range_m",
                                               "rof_per_min", "acc_short", "acc_long", "suppression",
                                               "ke_pen",      "he_pen",    "damage"};
constexpr std::string_view kUnitColumns[] = {"id",
                                             "faction",
                                             "name",
                                             "class",
                                             "size",
                                             "hp",
                                             "speed_road_kmh",
                                             "speed_offroad_kmh",
                                             "armour_front",
                                             "armour_side",
                                             "armour_rear",
                                             "armour_top",
                                             "weapons",
                                             "cost",
                                             "reference_class",
                                             "role",
                                             "mobility"};
constexpr std::string_view kTerrainColumns[] = {"class", "mult_foot", "mult_wheeled", "mult_tracked"};
constexpr std::string_view kMobilityColumns[] = {"id",
                                                 "max_grade_pct",
                                                 "accel_ms2",
                                                 "decel_ms2",
                                                 "turn_rate_degs",
                                                 "min_turn_radius_m",
                                                 "pivot_angle_deg",
                                                 "max_lateral_accel_ms2",
                                                 "tight_cost_mult",
                                                 "manoeuvre_speed_ms"};
constexpr std::string_view kFormationColumns[] = {
    "id",          "side_spacing_m",  "back_spacing_m", "lead_s",     "pace_band_m", "hurry_factor",
    "ease_factor", "turn_rate_deg_s", "reslot_deg",     "wide_ranks", "jitter_m"};
// Auto has no row (it resolves to wedge), so it has no spelling here.
constexpr std::pair<std::string_view, Formation> kFormationIds[] = {
    {"line", Formation::Line}, {"wedge", Formation::Wedge}, {"column", Formation::Column}};
constexpr std::string_view kFeatureColumns[] = {"id", "mult_foot", "mult_wheeled", "mult_tracked",
                                                "height_m"};

// ---------------------------------------------------------------------------
// Minimal RFC 4180 CSV: comma separated, optional "quoted" fields with ""
// escapes, LF or CRLF line ends, optional UTF-8 BOM. Newlines inside quoted
// fields are rejected: our data never needs them and they would make error
// line numbers lie.

struct CsvLine {
    std::size_t lineNo = 0;
    std::vector<std::string> fields;
};

std::string at(std::string_view file, std::size_t line) {
    return std::string(file) + ":" + std::to_string(line) + ": ";
}

bool splitCsv(std::string_view text, std::string_view file, std::vector<CsvLine>& lines,
              std::vector<std::string>& errors) {
    if (text.substr(0, 3) == "\xEF\xBB\xBF") text.remove_prefix(3);
    std::size_t lineNo = 0;
    bool ok = true;
    while (!text.empty()) {
        ++lineNo;
        const auto nl = text.find('\n');
        std::string_view raw = text.substr(0, nl);
        text = nl == std::string_view::npos ? std::string_view{} : text.substr(nl + 1);
        if (!raw.empty() && raw.back() == '\r') raw.remove_suffix(1);
        if (raw.empty()) continue; // blank lines (incl. trailing newline) are ignored

        CsvLine line{lineNo, {}};
        std::string field;
        bool quoted = false, wasQuoted = false;
        for (std::size_t i = 0; i < raw.size(); ++i) {
            const char c = raw[i];
            if (quoted) {
                if (c == '"') {
                    if (i + 1 < raw.size() && raw[i + 1] == '"') {
                        field += '"';
                        ++i;
                    } else
                        quoted = false;
                } else {
                    field += c;
                }
            } else if (c == '"' && field.empty() && !wasQuoted) {
                quoted = wasQuoted = true;
            } else if (c == ',') {
                line.fields.push_back(std::move(field));
                field.clear();
                wasQuoted = false;
            } else if (wasQuoted) {
                errors.push_back(at(file, lineNo) + "text after closing quote");
                ok = false;
                break;
            } else {
                field += c;
            }
        }
        if (quoted) {
            errors.push_back(at(file, lineNo) + "unterminated quoted field");
            ok = false;
            continue;
        }
        line.fields.push_back(std::move(field));
        lines.push_back(std::move(line));
    }
    return ok;
}

// Map the file's header onto the expected columns. colOf[i] = file column of
// expected column i.
template <std::size_t N>
bool mapHeader(const CsvLine& header, const std::string_view (&expected)[N], std::string_view file,
               std::array<std::size_t, N>& colOf, std::vector<std::string>& errors) {
    bool ok = true;
    colOf.fill(SIZE_MAX);
    for (std::size_t c = 0; c < header.fields.size(); ++c) {
        const auto& name = header.fields[c];
        const auto it = std::find(std::begin(expected), std::end(expected), name);
        if (it == std::end(expected)) {
            errors.push_back(at(file, header.lineNo) + "unknown column '" + name + "'");
            ok = false;
            continue;
        }
        auto& slot = colOf[static_cast<std::size_t>(it - std::begin(expected))];
        if (slot != SIZE_MAX) {
            errors.push_back(at(file, header.lineNo) + "duplicate column '" + name + "'");
            ok = false;
        }
        slot = c;
    }
    for (std::size_t i = 0; i < N; ++i) {
        if (colOf[i] == SIZE_MAX) {
            errors.push_back(at(file, header.lineNo) + "missing column '" + std::string(expected[i]) + "'");
            ok = false;
        }
    }
    return ok;
}

// Reads typed fields of one row, collecting errors instead of throwing.
class RowReader {
  public:
    RowReader(const CsvLine& line, const std::size_t* colOf, const std::string_view* names,
              std::string_view file, std::vector<std::string>& errors)
        : line_(line), colOf_(colOf), names_(names), file_(file), errors_(errors) {}

    bool ok() const { return ok_; }

    const std::string& text(std::size_t col) { return line_.fields[colOf_[col]]; }

    std::string id(std::size_t col) {
        const auto& v = text(col);
        const bool valid = !v.empty() && std::all_of(v.begin(), v.end(), [](char c) {
            return (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_';
        });
        if (!valid) fail(col, "'" + v + "' is not a valid id (lowercase letters, digits, _)");
        return v;
    }

    std::string nonEmpty(std::size_t col) {
        const auto& v = text(col);
        if (v.empty()) fail(col, "must not be empty");
        return v;
    }

    std::int32_t integer(std::size_t col) {
        const auto& v = text(col);
        std::int32_t out = 0;
        const auto [p, ec] = std::from_chars(v.data(), v.data() + v.size(), out);
        if (v.empty() || ec != std::errc{} || p != v.data() + v.size())
            fail(col, "'" + v + "' is not an integer");
        return out;
    }

    Scalar number(std::size_t col) {
        const auto& v = text(col);
        Scalar out = 0;
        const auto [p, ec] = std::from_chars(v.data(), v.data() + v.size(), out);
        if (v.empty() || ec != std::errc{} || p != v.data() + v.size() || !std::isfinite(out))
            fail(col, "'" + v + "' is not a finite number");
        return out;
    }

    template <typename E, std::size_t N>
    E oneOf(std::size_t col, const std::pair<std::string_view, E> (&table)[N]) {
        const auto& v = text(col);
        for (const auto& [name, value] : table)
            if (name == v) return value;
        std::string allowed;
        for (const auto& entry : table)
            allowed += (allowed.empty() ? "" : ", ") + std::string(entry.first);
        fail(col, "'" + v + "' is not one of: " + allowed);
        return table[0].second;
    }

    void fail(std::size_t col, const std::string& message) {
        errors_.push_back(at(file_, line_.lineNo) + std::string(names_[col]) + ": " + message);
        ok_ = false;
    }

  private:
    const CsvLine& line_;
    const std::size_t* colOf_;
    const std::string_view* names_;
    std::string_view file_;
    std::vector<std::string>& errors_;
    bool ok_ = true;
};

// Shared driver: split, map header, check field counts, then hand each data
// row (with its file line number) to `readRow`.
template <std::size_t N, typename ReadRow>
void parseTable(std::string_view text, std::string_view file, const std::string_view (&columns)[N],
                std::vector<std::string>& errors, ReadRow&& readRow) {
    std::vector<CsvLine> lines;
    splitCsv(text, file, lines, errors);
    if (lines.empty()) {
        errors.push_back(std::string(file) + ": empty file (no header row)");
        return;
    }
    std::array<std::size_t, N> colOf{};
    if (!mapHeader(lines[0], columns, file, colOf, errors)) return;
    const std::size_t width = lines[0].fields.size();
    for (std::size_t r = 1; r < lines.size(); ++r) {
        const auto& line = lines[r];
        if (line.fields.size() != width) {
            errors.push_back(at(file, line.lineNo) + "expected " + std::to_string(width) + " fields, found " +
                             std::to_string(line.fields.size()));
            continue;
        }
        RowReader row(line, colOf.data(), columns, file, errors);
        readRow(row, line.lineNo);
    }
}

template <typename Def>
std::optional<std::uint32_t> findById(const std::vector<Def>& rows, std::string_view id) {
    for (std::size_t i = 0; i < rows.size(); ++i)
        if (rows[i].id == id) return static_cast<std::uint32_t>(i);
    return std::nullopt;
}

void hashString(StateHasher& h, const std::string& s) {
    h.add(static_cast<std::uint64_t>(s.size()));
    h.addBytes(s.data(), s.size());
}

bool readFile(const std::filesystem::path& path, std::string& out) {
    std::ifstream in(path, std::ios::binary);
    if (!in) return false;
    std::ostringstream ss;
    ss << in.rdbuf();
    out = std::move(ss).str();
    return true;
}

} // namespace

// ---------------------------------------------------------------------------

std::optional<TerrainClass> terrainClassFromName(std::string_view name) {
    for (const auto& [spelling, value] : kTerrainClasses)
        if (spelling == name) return value;
    return std::nullopt;
}

std::optional<Feature> featureFromName(std::string_view name) {
    for (const auto& [spelling, value] : kFeatures)
        if (spelling == name) return value;
    for (const auto& [spelling, value] : kPropTypes)
        if (spelling == name) return value;
    return std::nullopt;
}

std::optional<std::uint32_t> DataTables::weaponIndex(std::string_view id) const {
    return findById(weapons, id);
}
std::optional<std::uint32_t> DataTables::unitIndex(std::string_view id) const {
    return findById(units, id);
}

void parseWeaponsCsv(std::string_view text, std::string_view file, DataLoadResult& out) {
    parseTable(text, file, kWeaponColumns, out.errors, [&](RowReader& row, std::size_t lineNo) {
        WeaponDef w;
        w.id = row.id(0);
        w.name = row.nonEmpty(1);
        w.kind = row.oneOf(2, kWeaponKinds);
        w.rangeM = row.integer(3);
        w.roundsPerMinute = row.number(4);
        w.accuracyShort = row.number(5);
        w.accuracyLong = row.number(6);
        w.suppression = row.number(7);
        w.kineticPen = row.integer(8);
        w.hePen = row.integer(9);
        w.damage = row.number(10);
        if (!row.ok()) return;
        if (out.tables.weaponIndex(w.id)) {
            out.errors.push_back(at(file, lineNo) + "duplicate id '" + w.id + "'");
            return;
        }
        out.tables.weapons.push_back(std::move(w));
    });
}

void parseUnitsCsv(std::string_view text, std::string_view file, DataLoadResult& out) {
    parseTable(text, file, kUnitColumns, out.errors, [&](RowReader& row, std::size_t lineNo) {
        UnitDef u;
        u.id = row.id(0);
        u.faction = row.id(1);
        u.name = row.nonEmpty(2);
        u.unitClass = row.oneOf(3, kUnitClasses);
        u.size = row.integer(4);
        u.hp = row.number(5);
        u.speedRoadKmh = row.number(6);
        u.speedOffroadKmh = row.number(7);
        // #96: the World spawns `size` soldiers and drives a vehicle at this speed, so neither may be
        // negative (a negative size would wrap to a spawn of billions) and a squad has at most
        // kMaxSquadSize members. number() has already refused NaN and infinity.
        if (row.ok() && (u.size < 1 || u.size > kMaxSquadSize))
            row.fail(4, "must be between 1 and " + std::to_string(kMaxSquadSize));
        if (row.ok() && u.speedRoadKmh < 0) row.fail(6, "must not be negative");
        if (row.ok() && u.speedOffroadKmh < 0) row.fail(7, "must not be negative");
        u.armour[ArmourFront] = row.integer(8);
        u.armour[ArmourSide] = row.integer(9);
        u.armour[ArmourRear] = row.integer(10);
        u.armour[ArmourTop] = row.integer(11);
        // ';'-separated weapon ids; empty pieces are ignored (matches validate.py).
        // An empty list is a deliberately unarmed unit (recon UAV, EW, supply truck).
        std::string_view list = row.text(12);
        while (!list.empty()) {
            const auto semi = list.find(';');
            const auto piece = list.substr(0, semi);
            list = semi == std::string_view::npos ? std::string_view{} : list.substr(semi + 1);
            if (piece.empty()) continue;
            if (const auto idx = out.tables.weaponIndex(piece))
                u.weapons.push_back(*idx);
            else
                row.fail(12, "unknown weapon '" + std::string(piece) + "'");
        }
        u.cost = row.integer(13);
        u.referenceClass = row.text(14);
        u.role = row.oneOf(15, kUnitRoles);
        u.mobility = row.oneOf(16, kUnitMobilities);
        // vehicles.md 2.2, as the schema: men walk, aircraft fly, every other class is a ground vehicle. The
        // World relies on it (a squad of men must not get the vehicle mover).
        if (row.ok()) {
            const bool foot = u.unitClass == UnitClass::Infantry || u.unitClass == UnitClass::Engineer;
            const bool air = u.unitClass == UnitClass::Helicopter || u.unitClass == UnitClass::Drone;
            if (foot && u.mobility != Mobility::Foot)
                row.fail(16, "class '" + row.text(3) + "' must be foot");
            else if (air && u.mobility.has_value())
                row.fail(16, "class '" + row.text(3) + "' must be air");
            else if (!foot && !air && !u.drives())
                row.fail(16, "class '" + row.text(3) + "' must be wheeled or tracked");
        }
        if (!row.ok()) return;
        if (out.tables.unitIndex(u.id)) {
            out.errors.push_back(at(file, lineNo) + "duplicate id '" + u.id + "'");
            return;
        }
        out.tables.units.push_back(std::move(u));
    });
}

namespace {
// Both rule tables must name every enum value exactly once: the sim has no defaults to fall back on.
template <typename E, std::size_t N>
void checkComplete(const std::array<bool, N>& seen, const std::pair<std::string_view, E> (&names)[N],
                   std::string_view file, std::string_view column, std::vector<std::string>& errors) {
    for (std::size_t i = 0; i < N; ++i)
        if (!seen[static_cast<std::size_t>(names[i].second)])
            errors.push_back(std::string(file) + ": no row for " + std::string(column) + " '" +
                             std::string(names[i].first) + "'");
}
} // namespace

void parseTerrainCsv(std::string_view text, std::string_view file, DataLoadResult& out) {
    std::array<bool, kTerrainClassCount> seen{};
    parseTable(text, file, kTerrainColumns, out.errors, [&](RowReader& row, std::size_t lineNo) {
        const TerrainClass cls = row.oneOf(0, kTerrainClasses);
        std::array<Scalar, kMobilityCount> mult{};
        for (std::size_t m = 0; m < kMobilityCount; ++m)
            mult[m] = row.number(1 + m);
        if (!row.ok()) return;
        auto& done = seen[static_cast<std::size_t>(cls)];
        if (done) {
            out.errors.push_back(at(file, lineNo) + "duplicate class '" + row.text(0) + "'");
            return;
        }
        done = true;
        out.tables.terrain.multiplier[static_cast<std::size_t>(cls)] = mult;
    });
    checkComplete(seen, kTerrainClasses, file, "class", out.errors);
}

void parseMobilityCsv(std::string_view text, std::string_view file, DataLoadResult& out) {
    std::array<bool, kMobilityCount> seen{};
    parseTable(text, file, kMobilityColumns, out.errors, [&](RowReader& row, std::size_t lineNo) {
        const Mobility m = row.oneOf(0, kMobilities);
        const Scalar grade = row.number(1);
        // vehicles.md 2.1 (#97): the chassis numbers. Ranges and per-type rules as the schema; they are also
        // what the mover needs (chassisValid(): a rate or radius of 0 would divide by zero), and the mover
        // reads minTurnRadius > 0 as "wheeled", so a column that does not apply must be 0.
        const Scalar accel = row.number(2), decel = row.number(3), turnDegS = row.number(4);
        const Scalar radius = row.number(5), pivotDeg = row.number(6);
        const Scalar lateral = row.number(7);      // 4.4 (#98): the cornering limit
        const std::int32_t tight = row.integer(8); // 9.3 (#161): the tight-cell cost multiplier
        const Scalar manoeuvre = row.number(9);    // 9.2 (#162): the speed of K-turn legs and back-offs
        if (row.ok()) {
            const auto range = [&](std::size_t col, Scalar v, Scalar max) {
                if (!(v >= 0 && v <= max)) row.fail(col, "must be between 0 and " + std::to_string(int(max)));
            };
            range(2, accel, kMaxChassisAccel);
            range(3, decel, kMaxChassisAccel);
            range(4, turnDegS, kMaxTurnRateDegS);
            range(5, radius, kMaxTurnRadiusM);
            range(6, pivotDeg, kMaxPivotAngleDeg);
            range(7, lateral, kMaxLateralAccel);
            if (tight < 1 || tight > kMaxTightCostMult)
                row.fail(8, "must be between 1 and " + std::to_string(kMaxTightCostMult));
            range(9, manoeuvre, kMaxManoeuvreSpeed);
        }
        if (row.ok()) {
            const auto zero = [&](std::size_t col, Scalar v) {
                if (v != 0) row.fail(col, "must be 0 for " + row.text(0));
            };
            const auto positive = [&](std::size_t col, Scalar v) {
                if (!(v > 0)) row.fail(col, "must be greater than 0 for " + row.text(0));
            };
            // The schema's rule: a vehicle always pays for a tight cell (1 would switch rule V1 off).
            const auto clearance = [&](std::int32_t v) {
                if (v < kMinVehicleTightCostMult)
                    row.fail(8, "must be at least " + std::to_string(kMinVehicleTightCostMult) + " for " +
                                    row.text(0));
            };
            switch (m) {
            case Mobility::Foot: // infantry do not use the vehicle mover: nothing to tune
                zero(2, accel);
                zero(3, decel);
                zero(4, turnDegS);
                zero(5, radius);
                zero(6, pivotDeg);
                zero(7, lateral);
                if (tight != 1) row.fail(8, "must be 1 for foot"); // the foot layer never changes (9.3)
                zero(9, manoeuvre);
                break;
            case Mobility::Wheeled:
                positive(2, accel);
                positive(3, decel);
                zero(4, turnDegS);
                positive(5, radius);
                zero(6, pivotDeg);
                positive(7, lateral);
                clearance(tight);
                positive(9, manoeuvre);
                break;
            case Mobility::Tracked:
                positive(2, accel);
                positive(3, decel);
                positive(4, turnDegS);
                zero(5, radius);
                if (!(pivotDeg >= kMinPivotAngleDeg))
                    row.fail(6, "must be between " + std::to_string(int(kMinPivotAngleDeg)) + " and " +
                                    std::to_string(int(kMaxPivotAngleDeg)) + " for tracked");
                positive(7, lateral);
                clearance(tight);
                positive(9, manoeuvre);
                break;
            }
        }
        if (!row.ok()) return;
        auto& done = seen[static_cast<std::size_t>(m)];
        if (done) {
            out.errors.push_back(at(file, lineNo) + "duplicate id '" + row.text(0) + "'");
            return;
        }
        done = true;
        out.tables.terrain.maxGradePct[static_cast<std::size_t>(m)] = grade;
        out.tables.terrain.tightCostMult[static_cast<std::size_t>(m)] = static_cast<std::uint32_t>(tight);
        // 4.6: degrees per second to radians per second, and the pivot angle to its cosine, once, here. The
        // series is good on 0..90 degrees; only a tracked chassis pivots, the others keep the struct's value.
        ChassisParams& c = out.tables.chassis[static_cast<std::size_t>(m)];
        c = ChassisParams{};
        c.accel = accel;
        c.decel = decel;
        c.turnRate = turnDegS * kRadiansPerDegree;
        c.minTurnRadius = radius;
        if (m == Mobility::Tracked) c.pivotCos = cosDegreesSeries(pivotDeg);
        c.maxLateralAccel = lateral;
        c.manoeuvreSpeed = manoeuvre;
    });
    checkComplete(seen, kMobilities, file, "id", out.errors);
}

void parseFormationsCsv(std::string_view text, std::string_view file, DataLoadResult& out) {
    FormationTable table;
    std::array<bool, kFormationCount> seen{};
    const std::size_t errorsBefore = out.errors.size();
    parseTable(text, file, kFormationColumns, out.errors, [&](RowReader& row, std::size_t lineNo) {
        const Formation f = row.oneOf(0, kFormationIds);
        FormationRow r;
        r.sideSpacingM = row.number(1);
        r.backSpacingM = row.number(2);
        r.leadS = row.number(3);
        r.paceBandM = row.number(4);
        r.hurryFactor = row.number(5);
        r.easeFactor = row.number(6);
        r.turnRateDegS = row.number(7);
        r.reslotDeg = row.number(8);
        const Scalar wide = row.number(9);
        r.jitterM = row.number(10);
        if (!row.ok()) return;
        auto& done = seen[static_cast<std::size_t>(f)];
        if (done) {
            out.errors.push_back(at(file, lineNo) + "duplicate id '" + row.text(0) + "'");
            return;
        }
        done = true;
        // The schema's ranges (formations.schema.json). Each test is written as !(inside) so a NaN fails.
        const auto need = [&](bool good, const char* message) {
            if (!good) out.errors.push_back(at(file, lineNo) + message);
        };
        const Scalar side = r.sideSpacingM, back = r.backSpacingM;
        need(side >= 0 && side <= 20, "side_spacing_m must be between 0 and 20");
        need(back >= 0 && back <= 20, "back_spacing_m must be between 0 and 20");
        if (f == Formation::Line) {
            need(side > 0, "line needs side_spacing_m above 0");
            need(back == 0, "line needs back_spacing_m 0");
        } else if (f == Formation::Column) {
            need(side == 0, "column needs side_spacing_m 0");
            need(back > 0, "column needs back_spacing_m above 0");
        } else {
            need(side > 0, "wedge needs side_spacing_m above 0");
            need(back > 0, "wedge needs back_spacing_m above 0");
        }
        need(r.leadS >= 0 && r.leadS <= 5, "lead_s must be between 0 and 5");
        need(r.paceBandM > 0 && r.paceBandM <= 10, "pace_band_m must be above 0 and at most 10");
        need(r.hurryFactor >= 1 && r.hurryFactor <= 2, "hurry_factor must be between 1 and 2");
        need(r.easeFactor > 0 && r.easeFactor <= 1, "ease_factor must be above 0 and at most 1");
        need(r.turnRateDegS > 0 && r.turnRateDegS <= 572, "turn_rate_deg_s must be above 0 and at most 572");
        need(r.reslotDeg >= 0 && r.reslotDeg <= 90, "reslot_deg must be between 0 and 90");
        // formations.md 13.8: wide_ranks is an integer 0-8, at least 1 in the wedge and 0 in the others.
        need(wide >= 0 && wide <= 8 && wide == std::floor(wide),
             "wide_ranks must be a whole number between 0 and 8");
        if (f == Formation::Wedge)
            need(wide >= 1, "wedge needs wide_ranks of at least 1");
        else
            need(wide == 0, "line and column need wide_ranks 0");
        need(r.jitterM >= 0 && r.jitterM <= Scalar(1.5), "jitter_m must be between 0 and 1.5");
        // A NaN or out-of-range `wide` was reported above, and the table is dropped on any error.
        if (wide >= 0 && wide <= 8) r.wideRanks = static_cast<std::uint32_t>(wide); // the cast is in range
        table.rows[static_cast<std::size_t>(f)] = r;
    });
    for (const auto& [name, f] : kFormationIds)
        if (!seen[static_cast<std::size_t>(f)])
            out.errors.push_back(std::string(file) + ": no row for id '" + std::string(name) + "'");
    if (out.errors.size() == errorsBefore) out.tables.formations = table;
}

void parseFeaturesCsv(std::string_view text, std::string_view file, DataLoadResult& out) {
    std::array<bool, kFeatureCount> seen{};
    parseTable(text, file, kFeatureColumns, out.errors, [&](RowReader& row, std::size_t lineNo) {
        const Feature f = row.oneOf(0, kFeatures);
        std::array<Scalar, kMobilityCount> mult{};
        for (std::size_t m = 0; m < kMobilityCount; ++m)
            mult[m] = row.number(1 + m);
        const Scalar height = row.number(1 + kMobilityCount);
        if (!row.ok()) return;
        auto& done = seen[static_cast<std::size_t>(f)];
        if (done) {
            out.errors.push_back(at(file, lineNo) + "duplicate id '" + row.text(0) + "'");
            return;
        }
        done = true;
        out.tables.terrain.featureMultiplier[static_cast<std::size_t>(f)] = mult;
        out.tables.featureHeightM[static_cast<std::size_t>(f)] = height;
    });
    for (const auto& [name, f] : kFeatures)
        if (!seen[static_cast<std::size_t>(f)])
            out.errors.push_back(std::string(file) + ": no row for id '" + std::string(name) + "'");
}

namespace {

// Typed access to a parsed JSON document, collecting "file: path: message" errors instead of throwing.
class JsonReader {
  public:
    JsonReader(std::string_view file, std::vector<std::string>& errors) : file_(file), errors_(errors) {}

    bool ok() const { return ok_; }

    void fail(std::string_view path, const std::string& message) {
        errors_.push_back(std::string(file_) + ": " + std::string(path) + ": " + message);
        ok_ = false;
    }

    // The member `key` of `obj` (which lives at `path`), reporting it if missing.
    const JsonValue* member(const JsonValue& obj, std::string_view key, std::string_view path) {
        const JsonValue* v = obj.find(key);
        if (!v) fail(path.empty() ? "(top level)" : path, "missing '" + std::string(key) + "'");
        return v;
    }

    // Like member(), and the member must be an object.
    const JsonValue* object(const JsonValue& obj, std::string_view key, std::string_view path) {
        const JsonValue* v = member(obj, key, path);
        if (v && v->kind != JsonValue::Kind::Object) {
            fail(join(path, key), "must be an object");
            return nullptr;
        }
        return v;
    }

    Scalar number(const JsonValue& obj, std::string_view key, std::string_view path) {
        const JsonValue* v = member(obj, key, path);
        if (!v) return 0;
        Scalar out = 0;
        if (v->kind == JsonValue::Kind::Number) {
            const auto& t = v->text;
            const auto [p, ec] = std::from_chars(t.data(), t.data() + t.size(), out);
            if (ec == std::errc{} && p == t.data() + t.size() && std::isfinite(out)) return out;
        }
        fail(join(path, key), "must be a finite number");
        return 0;
    }

    std::int32_t integer(const JsonValue& obj, std::string_view key, std::string_view path) {
        const JsonValue* v = member(obj, key, path);
        if (!v) return 0;
        // JSON Schema's "integer" is any number with no fractional part, so 2.0 and 1e1 count (as in
        // validate.py). Parsed as a double, which holds every int32 exactly.
        if (v->kind == JsonValue::Kind::Number) {
            const auto& t = v->text;
            double d = 0;
            const auto [p, ec] = std::from_chars(t.data(), t.data() + t.size(), d);
            if (ec == std::errc{} && p == t.data() + t.size() && d == std::floor(d) && d >= -2147483648.0 &&
                d <= 2147483647.0)
                return static_cast<std::int32_t>(d);
        }
        fail(join(path, key), "must be an integer (32-bit)");
        return 0;
    }

    bool boolean(const JsonValue& obj, std::string_view key, std::string_view path) {
        const JsonValue* v = member(obj, key, path);
        if (!v) return false;
        if (v->kind == JsonValue::Kind::Bool) return v->boolean;
        fail(join(path, key), "must be true or false");
        return false;
    }

    template <typename E, std::size_t N>
    E oneOf(const JsonValue& obj, std::string_view key, std::string_view path,
            const std::pair<std::string_view, E> (&table)[N]) {
        const JsonValue* v = member(obj, key, path);
        if (!v) return table[0].second;
        if (v->kind == JsonValue::Kind::String)
            for (const auto& [name, value] : table)
                if (name == v->text) return value;
        std::string allowed;
        for (const auto& entry : table)
            allowed += (allowed.empty() ? "" : ", ") + std::string(entry.first);
        fail(join(path, key), "must be one of: " + allowed);
        return table[0].second;
    }

    // A keyed table such as "terrain": every spelling in `names` must have an object entry (the sim has no
    // defaults), and no other key may appear. readRow(row object, its path, enum value) reads each entry.
    // `parent` is the path of `root` ("" for the top level; "orders" for orders.pace).
    template <typename E, std::size_t N, typename ReadRow>
    void table(const JsonValue& root, std::string_view key, const std::pair<std::string_view, E> (&names)[N],
               ReadRow&& readRow, std::string_view parent = "") {
        const JsonValue* t = object(root, key, parent);
        if (!t) return;
        const std::string path = join(parent, key);
        for (const auto& member : t->members) {
            const bool known = std::any_of(std::begin(names), std::end(names),
                                           [&](const auto& entry) { return entry.first == member.first; });
            if (!known) fail(path, "unknown entry '" + member.first + "'");
        }
        for (const auto& [name, value] : names)
            if (const JsonValue* row = object(*t, name, path)) readRow(*row, join(path, name), value);
    }

    static std::string join(std::string_view path, std::string_view key) {
        return path.empty() ? std::string(key) : std::string(path) + "." + std::string(key);
    }

  private:
    std::string_view file_;
    std::vector<std::string>& errors_;
    bool ok_ = true;
};

} // namespace

// destruction (#612, docs/design/destruction.md 3-8). The block is optional: absent = nothing wears. Exactly
// the keys the design names, and the shapes the sim relies on are checked here (T-DESTR-1); the cross-file
// checks (passability never shrinks, the building halves) are the validator's (#611), and a matrix row for
// every non-sam weapons.csv id is checked in loadDataDirectory, where the weapons table is known.
namespace {

constexpr std::pair<std::string_view, DestructionClass> kDestructionClasses[] = {
    {"vehicle", DestructionClass::Vehicle}, {"shed", DestructionClass::Shed},
    {"pile", DestructionClass::Pile},       {"bales", DestructionClass::Bales},
    {"fence", DestructionClass::Fence},     {"hedge", DestructionClass::Hedge},
    {"wall", DestructionClass::Wall},       {"forest", DestructionClass::Forest},
    {"ground", DestructionClass::Ground},   {"building", DestructionClass::Building},
    {"tree", DestructionClass::Tree}};
static_assert(std::size(kDestructionClasses) == kDestructionClassCount, "every class needs a spelling");

// The classes whose non-initial rows are grid features (the others: forest and ground rows combine with the
// cell's terrain; the building has no rows).
constexpr bool isFeatureClass(DestructionClass c) {
    return c <= DestructionClass::Wall || c == DestructionClass::Tree; // a tree's rows are its trunk (10)
}
// Low features (buildings.md 7.2): props of every type and hedges; a wall is not.
constexpr bool isLowClass(DestructionClass c) {
    return c <= DestructionClass::Hedge || c == DestructionClass::Tree; // a lying trunk is low
}

void parseDestruction(const JsonValue& d, JsonReader& r, CombatRules& c) {
    DestructionRules& out = c.destruction;
    constexpr std::string_view p = "destruction";
    if (d.kind != JsonValue::Kind::Object) {
        r.fail(p, "must be an object");
        return;
    }
    out.enabled = true;
    for (const auto& member : d.members)
        if (member.first != "doc" && member.first != "max_points" && member.first != "flip_points" &&
            member.first != "crush_mobility" && member.first != "max_cells_damaged" &&
            member.first != "splash_cells" && member.first != "matrix" && member.first != "classes")
            r.fail(p, "unknown key '" + member.first + "'");
    const auto bounded = [&](const JsonValue& obj, std::string_view key, std::string_view path,
                             std::int32_t lo, std::int32_t hi) {
        const std::int32_t v = r.integer(obj, key, path);
        if (v < lo || v > hi)
            r.fail(JsonReader::join(path, key),
                   "must be between " + std::to_string(lo) + " and " + std::to_string(hi));
        return v;
    };
    out.maxPoints = bounded(d, "max_points", p, 1, 1000000);
    out.flipPoints = bounded(d, "flip_points", p, 1, 1000000);
    out.maxCellsDamaged = bounded(d, "max_cells_damaged", p, 1, 1000000);
    if (const JsonValue* cm = r.member(d, "crush_mobility", p)) {
        if (cm->kind != JsonValue::Kind::Array) {
            r.fail("destruction.crush_mobility", "must be an array of mobilities");
        } else {
            for (const JsonValue& name : cm->items) {
                const auto* e = name.kind == JsonValue::Kind::String
                                    ? std::find_if(std::begin(kMobilities), std::end(kMobilities),
                                                   [&](const auto& k) { return k.first == name.text; })
                                    : std::end(kMobilities);
                if (e == std::end(kMobilities)) {
                    r.fail("destruction.crush_mobility", "must be an array of mobilities");
                    continue;
                }
                out.crushMobility[static_cast<std::size_t>(e->second)] = true;
            }
        }
    }
    // splash_cells: an HE weapon (he.weapons) or the breach weapon, 0..3 cells.
    if (const JsonValue* sc = r.object(d, "splash_cells", p)) {
        for (const auto& member : sc->members) {
            const std::string& id = member.first;
            const std::string path = "destruction.splash_cells." + id;
            const bool he = std::any_of(c.he.weapons.begin(), c.he.weapons.end(),
                                        [&](const HeWeaponRule& w) { return w.weapon == id; });
            if (!he && !(c.breach.enabled && c.breach.weapon == id))
                r.fail(path, "must be a he.weapons id or the breach weapon");
            out.splash.emplace_back(id, bounded(*sc, id, "destruction.splash_cells", 0, 3));
        }
    }
    if (const JsonValue* m = r.object(d, "matrix", p)) {
        for (const auto& [id, row] : m->members) {
            const std::string path = "destruction.matrix." + id;
            if (row.kind != JsonValue::Kind::Object) {
                r.fail(path, "must be an object");
                continue;
            }
            for (const auto& member : row.members) {
                const bool known = std::any_of(std::begin(kDestructionClasses), std::end(kDestructionClasses),
                                               [&](const auto& k) { return k.first == member.first; });
                if (!known) r.fail(path, "unknown class '" + member.first + "'");
            }
            std::array<std::int32_t, kDestructionClassCount> pts{};
            for (const auto& [name, cls] : kDestructionClasses) {
                // The `tree` column is optional (#617): a row without it gives trees no points.
                if (cls == DestructionClass::Tree && !row.find(name)) continue;
                pts[static_cast<std::size_t>(cls)] = bounded(row, name, path, 0, out.maxPoints);
            }
            out.matrix.emplace_back(id, pts);
        }
    }

    const JsonValue* cl = r.object(d, "classes", p);
    if (!cl) return;
    for (const auto& member : cl->members) {
        const bool known = std::any_of(std::begin(kDestructionClasses), std::end(kDestructionClasses),
                                       [&](const auto& k) { return k.first == member.first; });
        if (!known) r.fail("destruction.classes", "unknown class '" + member.first + "'");
    }
    std::int32_t slots = 0;
    for (const auto& [name, cls] : kDestructionClasses) {
        if (cls == DestructionClass::Tree && !cl->find(name)) continue; // optional (#617): no trees that fall
        const JsonValue* cv = r.object(*cl, name, "destruction.classes");
        if (!cv) continue;
        const std::string path = JsonReader::join("destruction.classes", name);
        DestructionClassRules& cr = out.classes[static_cast<std::size_t>(cls)];
        if (cls == DestructionClass::Building) {
            for (const auto& member : cv->members)
                if (member.first != "face_holed_points" && member.first != "holed_state")
                    r.fail(path, "unknown key '" + member.first + "'");
            out.faceHoledPoints = bounded(*cv, "face_holed_points", path, 1, out.maxPoints);
            out.holedState = bounded(*cv, "holed_state", path, 0, 4);
            continue;
        }
        for (const auto& member : cv->members)
            if (member.first != "states" && member.first != "flip" && member.first != "crush" &&
                member.first != "crush_half_cells")
                r.fail(path, "unknown key '" + member.first + "'");
        if (cv->find("crush_half_cells")) cr.crushHalfCells = bounded(*cv, "crush_half_cells", path, 0, 3);
        const JsonValue* sv = r.member(*cv, "states", path);
        if (!sv) continue;
        if (sv->kind != JsonValue::Kind::Array || sv->items.empty() || sv->items.size() > 16) {
            r.fail(JsonReader::join(path, "states"), "must be an array of 1 to 16 states");
            continue;
        }
        std::vector<std::string> thens;
        std::int32_t lastPoints = 0;
        for (std::size_t k = 0; k < sv->items.size(); ++k) {
            const JsonValue& st = sv->items[k];
            const std::string spath = path + ".states[" + std::to_string(k) + "]";
            thens.emplace_back();
            DestructionState s;
            if (st.kind != JsonValue::Kind::Object) {
                r.fail(spath, "must be an object");
                cr.states.push_back(std::move(s));
                continue;
            }
            for (const auto& member : st.members)
                if (member.first != "id" && member.first != "points" && member.first != "lasts_s" &&
                    member.first != "then" && member.first != "row" && member.first != "overlay" &&
                    member.first != "gone")
                    r.fail(spath, "unknown key '" + member.first + "'");
            if (const JsonValue* idv = r.member(st, "id", spath)) {
                if (idv->kind == JsonValue::Kind::String && !idv->text.empty())
                    s.id = idv->text;
                else
                    r.fail(spath + ".id", "must be a non-empty string");
            }
            for (const DestructionState& o : cr.states)
                if (!s.id.empty() && o.id == s.id) r.fail(spath + ".id", "'" + s.id + "' is used twice");
            if (st.find("points")) {
                s.points = bounded(st, "points", spath, 1, out.maxPoints);
                if (s.points <= lastPoints)
                    r.fail(spath + ".points",
                           "must be above the previous threshold (" + std::to_string(lastPoints) + ")");
                lastPoints = std::max(lastPoints, s.points);
            }
            if (k == 0 && (st.find("points") || st.find("row") || st.find("lasts_s") || st.find("gone") ||
                           st.find("overlay")))
                r.fail(spath, "state 0 is the map's own state: no points, row, overlay, lasts_s or gone");
            if (st.find("lasts_s")) {
                s.timed = true;
                s.lastsS = r.number(st, "lasts_s", spath);
                if (!(s.lastsS > 0 && s.lastsS <= kMaxRuleSeconds))
                    r.fail(spath + ".lasts_s", "must be above 0 and at most " +
                                                   std::to_string(int(kMaxRuleSeconds)) + " seconds");
                if (!st.find("then")) r.fail(spath, "lasts_s needs a 'then' state");
            }
            if (const JsonValue* tv = st.find("then")) {
                if (tv->kind == JsonValue::Kind::String && !tv->text.empty())
                    thens.back() = tv->text;
                else
                    r.fail(spath + ".then", "must be a state id");
                if (!st.find("lasts_s")) r.fail(spath, "'then' needs lasts_s");
            }
            if (const JsonValue* gv = st.find("gone")) {
                if (gv->kind == JsonValue::Kind::Bool)
                    s.gone = gv->boolean;
                else
                    r.fail(spath + ".gone", "must be true or false");
                if (s.gone && !isFeatureClass(cls))
                    r.fail(spath + ".gone", "only a feature class can be gone");
            }
            const auto readMult = [&](const JsonValue& obj, const std::string& path2,
                                      std::array<Scalar, kMobilityCount>& mult) {
                for (const auto& [mobility, mob] : kMobilities) {
                    const std::string key = "mult_" + std::string(mobility);
                    const Scalar v = r.number(obj, key, path2);
                    if (!(v >= 0 && v <= 100))
                        r.fail(JsonReader::join(path2, key), "must be between 0 and 100");
                    mult[static_cast<std::size_t>(mob)] = v;
                }
            };
            const auto rowKeys = [&](const JsonValue& obj, const std::string& path2,
                                     std::initializer_list<std::string_view> keys) {
                for (const auto& member : obj.members)
                    if (std::find(keys.begin(), keys.end(), member.first) == keys.end())
                        r.fail(path2, "unknown key '" + member.first + "'");
            };
            if (const JsonValue* rv = st.find("row")) {
                const std::string rpath = spath + ".row";
                if (rv->kind != JsonValue::Kind::Object ||
                    !(isFeatureClass(cls) || cls == DestructionClass::Forest)) {
                    r.fail(rpath, "must be an object (feature and forest classes only)");
                } else {
                    DestructionRow row;
                    row.sight.cover = r.oneOf(*rv, "cover", rpath, kCoverClasses);
                    row.sight.concealment = r.number(*rv, "concealment", rpath);
                    if (!(row.sight.concealment >= 0 && row.sight.concealment <= 1))
                        r.fail(rpath + ".concealment", "must be between 0 and 1");
                    if (cls == DestructionClass::Forest) {
                        rowKeys(*rv, rpath,
                                {"cover", "concealment", "opacity_per_m", "mult_foot", "mult_wheeled",
                                 "mult_tracked"});
                        row.opacityPerM = r.number(*rv, "opacity_per_m", rpath);
                        if (!(row.opacityPerM >= 0)) r.fail(rpath + ".opacity_per_m", "must be 0 or more");
                    } else {
                        rowKeys(*rv, rpath,
                                {"cover", "concealment", "opacity", "peek", "mult_foot", "mult_wheeled",
                                 "mult_tracked", "height_m"});
                        row.sight.opacity = r.number(*rv, "opacity", rpath);
                        if (!(row.sight.opacity >= 0)) r.fail(rpath + ".opacity", "must be 0 or more");
                        row.sight.peek = r.boolean(*rv, "peek", rpath);
                        row.heightM = r.number(*rv, "height_m", rpath);
                        if (!(row.heightM >= 0 && row.heightM <= 100))
                            r.fail(rpath + ".height_m", "must be between 0 and 100");
                    }
                    readMult(*rv, rpath, row.mult);
                    s.row = row;
                }
            }
            if (const JsonValue* ov = st.find("overlay")) {
                const std::string opath = spath + ".overlay";
                if (ov->kind != JsonValue::Kind::Object || cls != DestructionClass::Ground) {
                    r.fail(opath, "must be an object (ground only)");
                } else {
                    rowKeys(*ov, opath,
                            {"cover", "concealment", "mult_foot", "mult_wheeled", "mult_tracked"});
                    DestructionOverlay o;
                    o.cover = r.oneOf(*ov, "cover", opath, kCoverClasses);
                    o.concealment = r.number(*ov, "concealment", opath);
                    if (!(o.concealment >= 0 && o.concealment <= 1))
                        r.fail(opath + ".concealment", "must be between 0 and 1");
                    readMult(*ov, opath, o.mult);
                    s.overlay = o;
                }
            }
            if (cls == DestructionClass::Ground && k > 0 && !s.overlay)
                r.fail(spath, "a ground state needs an overlay");
            if (s.row && s.gone) r.fail(spath, "a gone state has no row");
            // The row of a non-initial state of a feature class becomes the next grid feature value.
            if (s.row && isFeatureClass(cls)) {
                if (slots >= std::int32_t(kDestructionFeatureSlots)) {
                    r.fail(spath + ".row", "more rows than the sim has feature slots (" +
                                               std::to_string(kDestructionFeatureSlots) + ")");
                } else {
                    s.slot = slots++;
                    c.features[kFeatureCount + std::size_t(s.slot)] = s.row->sight;
                    c.destructionLow[std::size_t(s.slot)] = isLowClass(cls);
                }
            }
            cr.states.push_back(std::move(s));
        }
        // then, flip and crush name states by id: then above the state that has it, flip and crush above 0.
        const auto indexOf = [&](const std::string& id) -> std::int32_t {
            for (std::size_t k = 0; k < cr.states.size(); ++k)
                if (cr.states[k].id == id) return std::int32_t(k);
            return -1;
        };
        for (std::size_t k = 0; k < cr.states.size(); ++k) {
            if (thens[k].empty()) continue;
            const std::int32_t t = indexOf(thens[k]);
            const std::string tpath = path + ".states[" + std::to_string(k) + "].then";
            if (t < 0)
                r.fail(tpath, "unknown state '" + thens[k] + "'");
            else if (t <= std::int32_t(k))
                r.fail(tpath, "must name a state with a higher index than '" + cr.states[k].id + "'");
            cr.states[k].then = t;
        }
        for (const char* key : {"flip", "crush"}) {
            const JsonValue* v = cv->find(key);
            if (!v) continue;
            const std::string kpath = JsonReader::join(path, key);
            if (v->kind != JsonValue::Kind::String) {
                r.fail(kpath, "must be a state id");
                continue;
            }
            const std::int32_t t = indexOf(v->text);
            if (t < 1) r.fail(kpath, "must name a state above state 0 (got '" + v->text + "')");
            (std::string_view(key) == "flip" ? cr.flip : cr.crush) = t;
        }
        if (cr.flip >= 0 && cls != DestructionClass::Vehicle)
            r.fail(JsonReader::join(path, "flip"), "vehicle only");
        if (cls == DestructionClass::Tree) {
            // destruction.md 10: `snapped` (the top half falls) and `felled` (the whole tree falls) are the
            // two states with a trunk row; a crusher gives `crush`. The class needs both, in that order.
            for (std::size_t k = 0; k < cr.states.size(); ++k) {
                if (cr.states[k].id == "snapped") out.treeSnapped = std::int32_t(k);
                if (cr.states[k].id == "felled") out.treeFelled = std::int32_t(k);
            }
            const auto rowOf = [&](std::int32_t k) { return k > 0 && cr.states[std::size_t(k)].slot >= 0; };
            if (!(rowOf(out.treeSnapped) && rowOf(out.treeFelled) && out.treeSnapped < out.treeFelled))
                r.fail(path, "needs states 'snapped' then 'felled', each with a trunk row");
            if (cr.crush < 0) r.fail(path, "needs a crush state ('felled')");
        }
    }
    out.slotsUsed = slots;
}

// destruction_v2 (#848, docs/design/destruction-v2.md 3). Optional: absent = v1 exactly. Strict keys at every
// level and every bound of data/schema/combat_rules.schema.json (the schema is the contract; the cross-file
// checks, which need the other tables, are checkDestructionV2). Each error names its path.
void parseDestructionV2(const JsonValue& d, JsonReader& r, CombatRules& c) {
    DestructionV2Rules& out = c.destructionV2;
    constexpr std::string_view p = "destruction_v2";
    if (d.kind != JsonValue::Kind::Object) {
        r.fail(p, "must be an object");
        return;
    }
    out.enabled = true;
    const auto keys = [&](const JsonValue& obj, std::string_view path,
                          std::initializer_list<std::string_view> allowed) {
        for (const auto& m : obj.members)
            if (std::find(allowed.begin(), allowed.end(), m.first) == allowed.end())
                r.fail(path, "unknown key '" + m.first + "'");
    };
    const auto objectAt = [&](const JsonValue& obj, std::string_view key, std::string_view path) {
        const JsonValue* v = r.object(obj, key, path);
        return v;
    };
    const auto intIn = [&](const JsonValue& obj, std::string_view key, std::string_view path, std::int32_t lo,
                           std::int32_t hi) {
        const std::int32_t v = r.integer(obj, key, path);
        if (v < lo || v > hi)
            r.fail(JsonReader::join(path, key),
                   "must be between " + std::to_string(lo) + " and " + std::to_string(hi));
        return v;
    };
    // [lo, hi], or (lo, hi] when `openLo`.
    const auto numIn = [&](const JsonValue& obj, std::string_view key, std::string_view path, Scalar lo,
                           Scalar hi, bool openLo = false) {
        const Scalar v = r.number(obj, key, path);
        if (!(openLo ? v > lo : v >= lo) || !(v <= hi))
            r.fail(JsonReader::join(path, key),
                   std::string("must be ") + (openLo ? "above " : "between ") + std::to_string(lo) +
                       (openLo ? " and at most " : " and ") + std::to_string(hi));
        return v;
    };
    keys(d, p, {"doc", "section", "roof", "floors", "grenade", "ram", "ground", "ruts"});
    r.member(d, "doc", p);
    if (const JsonValue* s = objectAt(d, "section", p)) {
        const std::string path = "destruction_v2.section";
        keys(*s, path,
             {"holed_points", "breached_points", "holed_state", "breached_state", "breach_kill",
              "breach_supp", "breach_door_interval_mult"});
        out.sectionHoledPoints = intIn(*s, "holed_points", path, 1, 10000);
        out.sectionBreachedPoints = intIn(*s, "breached_points", path, 2, 10000);
        out.sectionHoledState = intIn(*s, "holed_state", path, 1, 3);
        out.sectionBreachedState = intIn(*s, "breached_state", path, 1, 3);
        out.breachKill = numIn(*s, "breach_kill", path, 0, 1);
        out.breachSupp = intIn(*s, "breach_supp", path, 0, 200);
        out.breachDoorIntervalMult = numIn(*s, "breach_door_interval_mult", path, 0, 1, true);
        if (out.sectionHoledPoints >= out.sectionBreachedPoints)
            r.fail(path + ".breached_points", "must be above holed_points");
        if (out.sectionBreachedState < out.sectionHoledState)
            r.fail(path + ".breached_state", "must be at least holed_state");
    }
    if (const JsonValue* s = objectAt(d, "roof", p)) {
        const std::string path = "destruction_v2.roof";
        keys(*s, path, {"holed_points", "open_points", "intact_burst_mult"});
        out.roofHoledPoints = intIn(*s, "holed_points", path, 1, 10000);
        out.roofOpenPoints = intIn(*s, "open_points", path, 2, 10000);
        out.roofIntactBurstMult = numIn(*s, "intact_burst_mult", path, 0, 1, true);
        if (out.roofHoledPoints >= out.roofOpenPoints)
            r.fail(path + ".open_points", "must be above holed_points");
    }
    if (const JsonValue* s = objectAt(d, "floors", p)) {
        const std::string path = "destruction_v2.floors";
        keys(*s, path, {"collapse_pct", "between_mult", "collapse_kill", "collapse_supp"});
        out.collapsePct = intIn(*s, "collapse_pct", path, 1, 100);
        out.betweenMult = numIn(*s, "between_mult", path, 0, 1);
        out.collapseKill = numIn(*s, "collapse_kill", path, 0, 1);
        out.collapseSupp = intIn(*s, "collapse_supp", path, 0, 200);
    }
    const auto classList = [&](const JsonValue& obj, std::string_view key, std::string_view path,
                               std::vector<UnitClass>& dst, bool carriersOnly) {
        const JsonValue* a = r.member(obj, key, path);
        if (!a) return;
        const std::string kpath = JsonReader::join(path, key);
        if (a->kind != JsonValue::Kind::Array || a->items.empty()) {
            r.fail(kpath, "must be a non-empty array of unit classes");
            return;
        }
        for (const JsonValue& item : a->items) {
            const UnitClass* found = nullptr;
            if (item.kind == JsonValue::Kind::String)
                for (const auto& [name, cls] : kUnitClasses)
                    if (name == item.text) found = &cls;
            if (!found || (carriersOnly && *found != UnitClass::Infantry && *found != UnitClass::Engineer)) {
                r.fail(kpath,
                       carriersOnly
                           ? "carriers are 'infantry' or 'engineer'"
                           : "'" + (item.kind == JsonValue::Kind::String ? item.text : std::string("?")) +
                                 "' is not a unit class");
                continue;
            }
            if (std::find(dst.begin(), dst.end(), *found) != dst.end())
                r.fail(kpath, "'" + item.text + "' is listed twice");
            else
                dst.push_back(*found);
        }
    };
    if (const JsonValue* s = objectAt(d, "grenade", p)) {
        const std::string path = "destruction_v2.grenade";
        DestructionV2Rules::Grenade& g = out.grenade;
        keys(*s, path,
             {"weapon", "carriers", "per_squad", "min_range_m", "throw_range_m", "max_floor", "in_window",
              "delay_s", "cooldown_s", "inner_m", "outer_m", "supp_radius_m", "room_exposure",
              "out_offset_m"});
        if (const JsonValue* w = r.member(*s, "weapon", path)) {
            const bool ok = w->kind == JsonValue::Kind::String && !w->text.empty() &&
                            std::all_of(w->text.begin(), w->text.end(), [](char ch) {
                                return (ch >= 'a' && ch <= 'z') || (ch >= '0' && ch <= '9') || ch == '_';
                            });
            if (ok)
                g.weapon = w->text;
            else
                r.fail(path + ".weapon", "must be a weapons.csv id ([a-z0-9_]+)");
        }
        classList(*s, "carriers", path, g.carriers, true);
        g.perSquad = intIn(*s, "per_squad", path, 0, 50);
        g.minRangeM = numIn(*s, "min_range_m", path, 0, 100);
        g.throwRangeM = numIn(*s, "throw_range_m", path, 0, 100, true);
        g.maxFloor = intIn(*s, "max_floor", path, 0, 2);
        if (const JsonValue* w = r.member(*s, "in_window", path)) {
            if (w->kind != JsonValue::Kind::Array || w->items.empty() || w->items.size() > 3) {
                r.fail(path + ".in_window", "must be an array of 1 to 3 chances");
            } else {
                for (std::size_t k = 0; k < w->items.size(); ++k) {
                    JsonValue wrap;
                    wrap.kind = JsonValue::Kind::Object;
                    wrap.members.emplace_back("v", w->items[k]);
                    g.inWindow.push_back(
                        numIn(wrap, "v", path + ".in_window[" + std::to_string(k) + "]", 0, 1));
                }
                if (std::int32_t(g.inWindow.size()) != g.maxFloor + 1)
                    r.fail(path + ".in_window", "must have max_floor + 1 entries");
            }
        }
        g.delayS = numIn(*s, "delay_s", path, 0, 10);
        g.cooldownS = numIn(*s, "cooldown_s", path, 0, 120);
        g.innerM = numIn(*s, "inner_m", path, 0, 20);
        g.outerM = numIn(*s, "outer_m", path, 0, 50, true);
        g.suppRadiusM = numIn(*s, "supp_radius_m", path, 0, 100, true);
        g.roomExposure = numIn(*s, "room_exposure", path, 0, 1);
        g.outOffsetM = numIn(*s, "out_offset_m", path, 0, 5);
        if (g.minRangeM >= g.throwRangeM) r.fail(path + ".throw_range_m", "must be above min_range_m");
        if (g.innerM >= g.outerM) r.fail(path + ".outer_m", "must be above inner_m");
    }
    if (const JsonValue* s = objectAt(d, "ram", p)) {
        const std::string path = "destruction_v2.ram";
        keys(*s, path, {"classes", "max_wall_cm", "points", "half_bays", "upper_pct", "reach_m"});
        classList(*s, "classes", path, out.ram.classes, false);
        out.ram.maxWallCm = intIn(*s, "max_wall_cm", path, 0, 200);
        out.ram.points = intIn(*s, "points", path, 1, 10000);
        out.ram.halfBays = intIn(*s, "half_bays", path, 0, 3);
        out.ram.upperPct = intIn(*s, "upper_pct", path, 0, 100);
        out.ram.reachM = numIn(*s, "reach_m", path, 0, 5, true);
    }
    if (const JsonValue* s = objectAt(d, "ground", p)) {
        const std::string path = "destruction_v2.ground";
        keys(*s, path, {"crater_cm", "spill"});
        if (const JsonValue* cc = objectAt(*s, "crater_cm", path)) {
            if (cc->members.empty()) r.fail(path + ".crater_cm", "must have at least one crater state");
            for (const auto& m : cc->members) {
                JsonValue wrap;
                wrap.kind = JsonValue::Kind::Object;
                wrap.members.push_back(m);
                out.craterCm.emplace_back(m.first, intIn(wrap, m.first, path + ".crater_cm", -200, 0));
            }
        }
        if (const JsonValue* sp = objectAt(*s, "spill", path)) {
            const std::string spath = path + ".spill";
            keys(*sp, spath, {"cm", "cover", "concealment", "mult_foot", "mult_wheeled", "mult_tracked"});
            out.spill.cm = intIn(*sp, "cm", spath, 0, 200);
            constexpr std::pair<std::string_view, CoverClass> kCover[] = {
                {"none", CoverClass::None}, {"light", CoverClass::Light}, {"heavy", CoverClass::Heavy}};
            out.spill.cover = r.oneOf(*sp, "cover", spath, kCover);
            out.spill.concealment = numIn(*sp, "concealment", spath, 0, 1);
            out.spill.multFoot = numIn(*sp, "mult_foot", spath, 0, 15.9f, true);
            out.spill.multWheeled = numIn(*sp, "mult_wheeled", spath, 0, 15.9f, true);
            out.spill.multTracked = numIn(*sp, "mult_tracked", spath, 0, 15.9f, true);
        }
    }
    if (const JsonValue* s = objectAt(d, "ruts", p)) {
        const std::string path = "destruction_v2.ruts";
        keys(*s, path, {"pass_points", "terrain_pct", "wetness_pct", "max_cells", "states"});
        if (const JsonValue* pp = objectAt(*s, "pass_points", path)) {
            keys(*pp, path + ".pass_points", {"wheeled", "tracked"});
            out.rutPassWheeled = intIn(*pp, "wheeled", path + ".pass_points", 0, 1000);
            out.rutPassTracked = intIn(*pp, "tracked", path + ".pass_points", 0, 1000);
        }
        if (const JsonValue* tp = objectAt(*s, "terrain_pct", path))
            for (const auto& m : tp->members) {
                JsonValue wrap;
                wrap.kind = JsonValue::Kind::Object;
                wrap.members.push_back(m);
                out.rutTerrainPct.emplace_back(m.first, intIn(wrap, m.first, path + ".terrain_pct", 0, 500));
            }
        if (const JsonValue* wp = objectAt(*s, "wetness_pct", path)) {
            keys(*wp, path + ".wetness_pct", {"dry", "wet", "frozen"});
            out.wetnessDry = intIn(*wp, "dry", path + ".wetness_pct", 0, 500);
            out.wetnessWet = intIn(*wp, "wet", path + ".wetness_pct", 0, 500);
            out.wetnessFrozen = intIn(*wp, "frozen", path + ".wetness_pct", 0, 500);
        }
        out.rutMaxCells = intIn(*s, "max_cells", path, 1024, 1048576);
        if (const JsonValue* st = r.member(*s, "states", path)) {
            if (st->kind != JsonValue::Kind::Array || st->items.size() < 2 || st->items.size() > 8) {
                r.fail(path + ".states", "must be an array of 2 to 8 states");
            } else {
                for (std::size_t k = 0; k < st->items.size(); ++k) {
                    const JsonValue& item = st->items[k];
                    const std::string spath = path + ".states[" + std::to_string(k) + "]";
                    if (item.kind != JsonValue::Kind::Object) {
                        r.fail(spath, "must be an object");
                        continue;
                    }
                    DestructionV2Rules::RutState rs;
                    if (const JsonValue* id = r.member(item, "id", spath)) {
                        if (id->kind == JsonValue::Kind::String && !id->text.empty())
                            rs.id = id->text;
                        else
                            r.fail(spath + ".id", "must be a state id");
                    }
                    if (k == 0) {
                        keys(item, spath, {"id"});
                        if (rs.id != "none") r.fail(spath + ".id", "the first state is 'none'");
                    } else {
                        keys(item, spath,
                             {"id", "points", "cm", "mult_foot", "mult_wheeled", "mult_tracked"});
                        rs.points = intIn(item, "points", spath, 1, 10000);
                        rs.cm = intIn(item, "cm", spath, -200, 0);
                        rs.multFoot = numIn(item, "mult_foot", spath, 0, 15.9f, true);
                        rs.multWheeled = numIn(item, "mult_wheeled", spath, 0, 15.9f, true);
                        rs.multTracked = numIn(item, "mult_tracked", spath, 0, 15.9f, true);
                        if (k > 1 && rs.points <= out.rutStates.back().points)
                            r.fail(spath + ".points", "must ascend");
                    }
                    out.rutStates.push_back(std::move(rs));
                }
            }
        }
    }
}

// height_sight (#1323, docs/design/height-sight.md 2.1). Optional: absent = 2D line of sight. Strict keys at
// every level and the schema's bounds; also the validator's two cross-field checks that need this block only
// (prone < crouched < standing, hull_m <= sight_m), since the World relies on the heights being positive.
// `enabled` false parses the whole block and leaves the rules off.
void parseHeightSight(const JsonValue& d, JsonReader& r, CombatRules& c) {
    HeightSightRules& out = c.heightSight;
    constexpr std::string_view p = "height_sight";
    if (d.kind != JsonValue::Kind::Object) {
        r.fail(p, "must be an object");
        return;
    }
    const auto keys = [&](const JsonValue& obj, std::string_view path,
                          std::initializer_list<std::string_view> allowed) {
        for (const auto& m : obj.members)
            if (std::find(allowed.begin(), allowed.end(), m.first) == allowed.end())
                r.fail(path, "unknown key '" + m.first + "'");
    };
    // [lo, hi], or (lo, hi] when `openLo`. Written as !(inside) so that a NaN fails too.
    const auto numIn = [&](const JsonValue& obj, std::string_view key, std::string_view path, Scalar lo,
                           Scalar hi, bool openLo) {
        const Scalar v = r.number(obj, key, path);
        if (!(openLo ? v > lo : v >= lo) || !(v <= hi))
            r.fail(JsonReader::join(path, key),
                   std::string("must be ") + (openLo ? "above " : "between ") + std::to_string(lo) +
                       (openLo ? " and at most " : " and ") + std::to_string(hi));
        return v;
    };
    keys(d, p, {"doc", "enabled", "stance_m", "class_m", "aim_point_m", "hull_down"});
    r.member(d, "doc", p);
    const bool enabled = r.boolean(d, "enabled", p);
    if (const JsonValue* s = r.object(d, "stance_m", p)) {
        const std::string sp = "height_sight.stance_m";
        keys(*s, sp, {"standing", "crouched", "prone"});
        out.standingM = numIn(*s, "standing", sp, 0, 6, true);
        out.crouchedM = numIn(*s, "crouched", sp, 0, 6, true);
        out.proneM = numIn(*s, "prone", sp, 0, 6, true);
        if (!(out.proneM < out.crouchedM && out.crouchedM < out.standingM))
            r.fail(sp, "must be prone < crouched < standing");
    }
    if (const JsonValue* cm = r.object(d, "class_m", p)) {
        const std::string cp = "height_sight.class_m";
        // 2.1: the ground vehicle classes of unit_classes, by their spelling there.
        static constexpr std::pair<std::string_view, UnitClass> kVehicles[] = {
            {"mbt", UnitClass::Mbt},
            {"ifv", UnitClass::Ifv},
            {"apc", UnitClass::Apc},
            {"truck", UnitClass::Truck},
            {"artillery", UnitClass::Artillery},
            {"aa", UnitClass::AirDefence}};
        keys(*cm, cp, {"mbt", "ifv", "apc", "truck", "artillery", "aa"});
        for (const auto& [name, cls] : kVehicles) {
            const JsonValue* row = r.object(*cm, name, cp);
            if (!row) continue;
            const std::string rp = cp + "." + std::string(name);
            keys(*row, rp, {"sight_m", "hull_m"});
            VehicleSightHeight& v = out.classM[static_cast<std::size_t>(cls)];
            v.sightM = numIn(*row, "sight_m", rp, 0, 6, true);
            v.hullM = numIn(*row, "hull_m", rp, 0, 6, true);
            if (!(v.hullM <= v.sightM)) r.fail(rp + ".hull_m", "must be at most sight_m");
        }
    }
    out.aimPointM = numIn(d, "aim_point_m", p, 0, 10, false);
    if (const JsonValue* hd = r.object(d, "hull_down", p)) {
        const std::string hp = "height_sight.hull_down";
        keys(*hd, hp, {"hit_mult"});
        out.hullDownHitMult = numIn(*hd, "hit_mult", hp, 0, 1, false);
    }
    out.enabled = enabled;
}

// hulks (#1335, docs/design/wrecks.md 10). Optional: absent = no hulk. Present, exactly the schema's keys,
// every one required, with the schema's shapes and ranges (the sim relies on them: length_m <= 8 and width_m
// <= 4 keep every footprint cell within Chebyshev 2 of the vehicle's cell, 3.1). The cross-field checks
// (length_m >= width_m, footprint keys = vehicle_damage.crew keys, build_s + fade_s <= burn_s, peek) are the
// validator's (#1334).
void parseHulks(const JsonValue& d, JsonReader& r, CombatRules& c) {
    HulkRules& h = c.hulks;
    constexpr std::string_view p = "hulks";
    if (d.kind != JsonValue::Kind::Object) {
        r.fail(p, "must be an object");
        return;
    }
    h.present = true;
    const auto exactKeys = [&](const JsonValue& obj, std::string_view path,
                               std::initializer_list<std::string_view> keys) {
        for (const auto& m : obj.members)
            if (std::find(keys.begin(), keys.end(), m.first) == keys.end())
                r.fail(path, "unknown key '" + std::string(m.first) + "'");
        for (const std::string_view key : keys)
            r.member(obj, key, path);
    };
    // [lo, hi], or (lo, hi] when `openLo`. Written as !(inside) so that a NaN fails too.
    const auto numIn = [&](const JsonValue& obj, std::string_view key, std::string_view path, Scalar lo,
                           Scalar hi, bool openLo) {
        if (!obj.find(key)) return Scalar(0); // exactKeys reported it
        const Scalar v = r.number(obj, key, path);
        if (!(openLo ? v > lo : v >= lo) || !(v <= hi))
            r.fail(JsonReader::join(path, key),
                   std::string("must be ") + (openLo ? "above " : "between ") + std::to_string(lo) +
                       (openLo ? " and at most " : " and ") + std::to_string(hi));
        return v;
    };
    const auto intIn = [&](const JsonValue& obj, std::string_view key, std::string_view path, std::int32_t lo,
                           std::int32_t hi) {
        if (!obj.find(key)) return std::int32_t(0); // exactKeys reported it
        const std::int32_t v = r.integer(obj, key, path);
        if (v < lo || v > hi)
            r.fail(JsonReader::join(path, key),
                   "must be between " + std::to_string(lo) + " and " + std::to_string(hi));
        return v;
    };
    exactKeys(d, p, {"doc", "enabled", "immobilised", "footprint_m", "stop_armour", "burning"});
    if (const JsonValue* v = d.find("doc"); v && v->kind != JsonValue::Kind::String)
        r.fail("hulks.doc", "must be a string");
    if (d.find("enabled")) h.enabled = r.boolean(d, "enabled", p);
    if (d.find("immobilised")) h.immobilised = r.boolean(d, "immobilised", p);
    // 3.1: the six ground vehicle classes, by their units.csv spelling.
    constexpr std::pair<std::string_view, UnitClass> kHullClasses[] = {{"mbt", UnitClass::Mbt},
                                                                       {"ifv", UnitClass::Ifv},
                                                                       {"apc", UnitClass::Apc},
                                                                       {"truck", UnitClass::Truck},
                                                                       {"artillery", UnitClass::Artillery},
                                                                       {"aa", UnitClass::AirDefence}};
    if (const JsonValue* f = d.find("footprint_m")) {
        const std::string fp = "hulks.footprint_m";
        if (f->kind != JsonValue::Kind::Object) {
            r.fail(fp, "must be an object");
        } else {
            exactKeys(*f, fp, {"mbt", "ifv", "apc", "truck", "artillery", "aa"});
            for (const auto& [name, cls] : kHullClasses) {
                const JsonValue* row = f->find(name);
                if (!row) continue;
                const std::string rp = JsonReader::join(fp, name);
                if (row->kind != JsonValue::Kind::Object) {
                    r.fail(rp, "must be an object");
                    continue;
                }
                exactKeys(*row, rp, {"length_m", "width_m"});
                HulkFootprint& k = h.footprint[static_cast<std::size_t>(cls)];
                k.lengthM = numIn(*row, "length_m", rp, 0, 8, true);
                k.widthM = numIn(*row, "width_m", rp, 0, 4, true);
            }
        }
    }
    if (d.find("stop_armour")) {
        // `none` first: the oneOf fallback on a bad value (an error is reported then anyway).
        constexpr std::pair<std::string_view, std::int32_t> kStop[] = {{"none", -1},
                                                                       {"front", ArmourFront},
                                                                       {"side", ArmourSide},
                                                                       {"rear", ArmourRear},
                                                                       {"top", ArmourTop}};
        const std::int32_t s = r.oneOf(d, "stop_armour", p, kStop);
        if (s >= 0) h.stopArmour = static_cast<ArmourFacing>(s);
    }
    if (const JsonValue* b = d.find("burning")) {
        const std::string bp = "hulks.burning";
        if (b->kind != JsonValue::Kind::Object) {
            r.fail(bp, "must be an object");
            return;
        }
        exactKeys(*b, bp, {"burn_s", "heat_cells", "row", "smoke"});
        h.burnS = intIn(*b, "burn_s", bp, 1, 3600);
        h.heatCells = intIn(*b, "heat_cells", bp, 0, 4);
        if (const JsonValue* row = b->find("row")) {
            const std::string rp = "hulks.burning.row";
            if (row->kind != JsonValue::Kind::Object) {
                r.fail(rp, "must be an object");
            } else {
                exactKeys(
                    *row, rp,
                    {"cover", "concealment", "opacity", "peek", "mult_foot", "mult_wheeled", "mult_tracked"});
                FeatureSight& s = h.burningSight;
                if (row->find("cover")) s.cover = r.oneOf(*row, "cover", rp, kCoverClasses);
                s.concealment = numIn(*row, "concealment", rp, 0, 1, false);
                s.opacity = numIn(*row, "opacity", rp, 0, 1, false);
                if (row->find("peek")) s.peek = r.boolean(*row, "peek", rp);
                for (const auto& [mobility, m] : kMobilities)
                    h.burningMult[static_cast<std::size_t>(m)] =
                        numIn(*row, "mult_" + std::string(mobility), rp, 0, kMaxCostMultiplier, false);
            }
        }
        if (const JsonValue* sm = b->find("smoke")) {
            const std::string sp = "hulks.burning.smoke";
            if (sm->kind != JsonValue::Kind::Object) {
                r.fail(sp, "must be an object");
            } else {
                exactKeys(*sm, sp, {"radius_m", "build_s", "fade_s"});
                h.smokeRadiusM = intIn(*sm, "radius_m", sp, 2, 40);
                if (h.smokeRadiusM % 2 != 0) r.fail(sp + ".radius_m", "must be even (whole cells)");
                h.smokeBuildS = intIn(*sm, "build_s", sp, 1, 600);
                h.smokeFadeS = intIn(*sm, "fade_s", sp, 1, 600);
            }
        }
    }
}

// cover_use (#1364, docs/design/formations.md 14.5). Optional: absent = all of section 14 off. Present,
// exactly the schema's keys, every one required, with the schema's shapes and ranges.
void parseCoverUse(const JsonValue& d, JsonReader& r, CombatRules& c) {
    CoverUseRules& u = c.coverUse;
    constexpr std::string_view p = "cover_use", rp = "cover_use.route", dp = "cover_use.dash";
    // An object with exactly `keys`; false when it is not an object at all.
    const auto exactObject = [&](const JsonValue& obj, std::string_view path,
                                 std::initializer_list<std::string_view> keys) {
        if (obj.kind != JsonValue::Kind::Object) {
            r.fail(path, "must be an object");
            return false;
        }
        for (const auto& m : obj.members)
            if (std::find(keys.begin(), keys.end(), m.first) == keys.end())
                r.fail(path, "unknown key '" + std::string(m.first) + "'");
        for (const std::string_view key : keys)
            r.member(obj, key, path);
        return true;
    };
    const auto intIn = [&](const JsonValue& obj, std::string_view key, std::string_view path, std::int32_t lo,
                           std::int32_t hi) {
        if (!obj.find(key)) return std::int32_t(0); // exactObject reported it
        const std::int32_t v = r.integer(obj, key, path);
        if (v < lo || v > hi)
            r.fail(JsonReader::join(path, key),
                   "must be between " + std::to_string(lo) + " and " + std::to_string(hi));
        return v;
    };
    // [0, hi], or (0, hi] when `above0`. Written as !(inside) so that a NaN fails too.
    const auto numTo = [&](const JsonValue& obj, std::string_view key, std::string_view path, Scalar hi,
                           bool above0 = false) {
        if (!obj.find(key)) return Scalar(0); // exactObject reported it
        const Scalar v = r.number(obj, key, path);
        if (!(above0 ? v > 0 : v >= 0) || !(v <= hi))
            r.fail(JsonReader::join(path, key), std::string("must be ") + (above0 ? "above" : "at least") +
                                                    " 0 and at most " + std::to_string(int(hi)));
        return v;
    };
    if (!exactObject(d, p, {"doc", "route", "dash", "run_to_cover"})) return;
    u.present = true;
    if (const JsonValue* v = d.find("doc"); v && v->kind != JsonValue::Kind::String)
        r.fail("cover_use.doc", "must be a string");
    if (d.find("run_to_cover")) u.runToCover = r.boolean(d, "run_to_cover", p);
    if (const JsonValue* v = d.find("route"); v && exactObject(*v, rp, {"open_penalty_pct", "near_cells"})) {
        u.openPenaltyPct = intIn(*v, "open_penalty_pct", rp, 0, 400);
        u.nearCells = intIn(*v, "near_cells", rp, 0, 8);
    }
    if (const JsonValue* v = d.find("dash");
        v && exactObject(*v, dp,
                         {"radius_cells", "block_cells", "gain_men", "light_value", "metres_per_man",
                          "forward_m", "back_m", "standoff_m", "settle_s"})) {
        u.dashRadiusCells = intIn(*v, "radius_cells", dp, 0, 12);
        u.dashBlockCells = intIn(*v, "block_cells", dp, 1, 4);
        u.dashGainMen = intIn(*v, "gain_men", dp, 1, 12);
        u.dashLightValue = numTo(*v, "light_value", dp, 1);
        u.dashMetresPerMan = numTo(*v, "metres_per_man", dp, 100, true);
        u.dashForwardM = numTo(*v, "forward_m", dp, 50);
        u.dashBackM = numTo(*v, "back_m", dp, 50);
        u.dashStandoffM = numTo(*v, "standoff_m", dp, 100);
        u.dashSettleS = numTo(*v, "settle_s", dp, 10);
    }
}

} // namespace

void parseCombatRulesJson(std::string_view text, std::string_view file, DataLoadResult& out) {
    std::string syntax;
    const auto doc = parseJson(text, syntax);
    if (!doc) {
        out.errors.push_back(std::string(file) + ": invalid JSON at " + syntax);
        return;
    }
    if (doc->kind != JsonValue::Kind::Object) {
        out.errors.push_back(std::string(file) + ": top level must be an object");
        return;
    }
    JsonReader r(file, out.errors);
    if (const JsonValue* v = r.member(*doc, "version", "");
        v && !(v->kind == JsonValue::Kind::Number && v->text == "1"))
        r.fail("version", "must be 1");

    CombatRules c;
    if (const JsonValue* los = r.object(*doc, "los", "")) {
        c.peekCells = r.integer(*los, "peek_cells", "los");
        c.coverReachCells = r.integer(*los, "cover_reach_cells", "los");
        if (c.peekCells < 0) r.fail("los.peek_cells", "must not be negative");
        if (c.coverReachCells < 0) r.fail("los.cover_reach_cells", "must not be negative");
    }
    if (const JsonValue* sp = r.object(*doc, "spotting", "")) {
        const std::int32_t every = r.integer(*sp, "update_every_ticks", "spotting");
        // Ranges are the schema's job, but a zero here would divide by zero in the sim, so it is checked.
        if (every < 1) r.fail("spotting.update_every_ticks", "must be at least 1");
        c.spotEveryTicks = every < 1 ? 1u : std::uint32_t(every);
        c.memoryS = r.number(*sp, "memory_s", "spotting");
        c.fireRevealS = r.number(*sp, "fire_reveal_s", "spotting");
        // Turned into ticks with lround and added to the tick counter: keep them in a range where both are
        // well-defined (an hour of memory is far beyond any sensible value).
        for (const auto& [name, seconds] :
             {std::pair{"memory_s", c.memoryS}, std::pair{"fire_reveal_s", c.fireRevealS}})
            if (!(seconds >= 0 && seconds <= kMaxRuleSeconds))
                r.fail(std::string("spotting.") + name,
                       "must be between 0 and " + std::to_string(int(kMaxRuleSeconds)) + " seconds");
    }
    if (const JsonValue* po = r.object(*doc, "posture", "")) {
        c.postureFiring = r.number(*po, "firing", "posture");
        c.postureMoving = r.number(*po, "moving", "posture");
        c.postureStationary = r.number(*po, "stationary", "posture");
        c.posturePinned = r.number(*po, "pinned", "posture");
    }
    // man_target (#816, combat.md 3.6). Optional: absent = no factors. The schema's shape and ranges are
    // checked here too: the World divides by half_m and multiplies by the posture numbers.
    if (const JsonValue* mt = doc->find("man_target")) {
        ManTargetRules& m = c.manTarget;
        constexpr std::string_view p = "man_target";
        if (mt->kind != JsonValue::Kind::Object) {
            r.fail(p, "must be an object");
        } else {
            m.enabled = true;
            for (const auto& member : mt->members)
                if (member.first != "half_m" && member.first != "posture")
                    r.fail(p, "unknown key '" + member.first + "'");
            if (const JsonValue* hm = r.object(*mt, "half_m", p)) {
                static constexpr std::pair<std::string_view, WeaponKind> kKinds[] = {
                    {"small_arms", WeaponKind::SmallArms},
                    {"mg", WeaponKind::MachineGun},
                    {"cannon", WeaponKind::Cannon},
                    {"atgm", WeaponKind::Atgm}};
                if (hm->members.empty()) r.fail("man_target.half_m", "must list at least one weapon kind");
                for (const auto& member : hm->members) {
                    bool known = false;
                    for (const auto& [name, kind] : kKinds) {
                        if (name != member.first) continue;
                        known = true;
                        const Scalar v = r.number(*hm, name, "man_target.half_m");
                        // Written as !(inside) so that a NaN fails too.
                        if (!(v > 0 && v <= 100000))
                            r.fail("man_target.half_m." + std::string(name),
                                   "must be above 0 and at most 100000");
                        else
                            m.halfM[static_cast<std::size_t>(kind)] = v;
                    }
                    if (!known) r.fail("man_target.half_m", "unknown weapon kind '" + member.first + "'");
                }
            }
            if (const JsonValue* po = r.object(*mt, "posture", p)) {
                for (const auto& member : po->members)
                    if (member.first != "moving" && member.first != "stationary" && member.first != "pinned")
                        r.fail("man_target.posture", "unknown key '" + member.first + "'");
                const auto factor = [&](const char* key) {
                    const Scalar v = r.number(*po, key, "man_target.posture");
                    if (!(v > 0 && v <= 1))
                        r.fail(std::string("man_target.posture.") + key, "must be above 0 and at most 1");
                    return v;
                };
                m.moving = factor("moving");
                m.stationary = factor("stationary");
                m.pinned = factor("pinned");
            }
        }
    }
    r.table(*doc, "cover", kCoverClasses, [&](const JsonValue& row, const std::string& path, CoverClass cls) {
        CoverEffect& e = c.cover[static_cast<std::size_t>(cls)];
        e.hitMult = r.number(row, "hit_mult", path);
        e.blockChance = r.number(row, "block_chance", path);
        e.blockPen = r.integer(row, "block_pen", path);
        e.suppMult = r.number(row, "supp_mult", path);
        e.recoveryMult = r.number(row, "recovery_mult", path);
    });
    r.table(*doc, "terrain", kTerrainClasses,
            [&](const JsonValue& row, const std::string& path, TerrainClass t) {
                TerrainSight& e = c.terrain[static_cast<std::size_t>(t)];
                e.cover = r.oneOf(row, "cover", path, kCoverClasses);
                e.concealment = r.number(row, "concealment", path);
                e.opacityPerM = r.number(row, "opacity_per_m", path);
            });
    r.table(*doc, "features", kFeatures, [&](const JsonValue& row, const std::string& path, Feature f) {
        FeatureSight& e = c.features[static_cast<std::size_t>(f)];
        e.cover = r.oneOf(row, "cover", path, kCoverClasses);
        e.concealment = r.number(row, "concealment", path);
        e.opacity = r.number(row, "opacity", path);
        e.peek = r.boolean(row, "peek", path);
    });
    r.table(*doc, "unit_classes", kUnitClasses,
            [&](const JsonValue& row, const std::string& path, UnitClass u) {
                ClassSight& e = c.classes[static_cast<std::size_t>(u)];
                e.air = r.boolean(row, "air", path);
                e.spotRangeM = r.number(row, "spot_range_m", path);
                e.signature = r.number(row, "signature", path);
                e.suppressible = r.boolean(row, "suppressible", path);
                e.usesCover = r.boolean(row, "uses_cover", path);
            });
    if (const JsonValue* su = r.object(*doc, "suppression", "")) {
        SuppressionRules& s = c.suppression;
        constexpr std::string_view p = "suppression";
        s.cap = r.number(*su, "cap", p);
        s.nearMissRadiusM = r.number(*su, "near_miss_radius_m", p);
        s.nearMissFrac = r.number(*su, "near_miss_frac", p);
        s.casualtyPoints = r.number(*su, "casualty_points", p);
        s.casualtyRadiusM = r.number(*su, "casualty_radius_m", p);
        s.quietS = r.number(*su, "quiet_s", p);
        s.decayPerS = r.number(*su, "decay_per_s", p);
        s.rallyS = r.number(*su, "rally_s", p);
        s.rallyMult = r.number(*su, "rally_mult", p);
        // Same tick-conversion guard as the spotting seconds above.
        for (const auto& [name, seconds] : {std::pair{"quiet_s", s.quietS}, std::pair{"rally_s", s.rallyS}})
            if (!(seconds >= 0 && seconds <= kMaxRuleSeconds))
                r.fail(std::string("suppression.") + name,
                       "must be between 0 and " + std::to_string(int(kMaxRuleSeconds)) + " seconds");
        if (const JsonValue* st = r.object(*su, "states", p)) {
            for (const auto& [name, rule] :
                 {std::pair<std::string_view, SuppressionStateRule*>{"suppressed", &s.suppressed},
                  std::pair<std::string_view, SuppressionStateRule*>{"pinned", &s.pinned}}) {
                const std::string path = "suppression.states." + std::string(name);
                if (const JsonValue* row = r.object(*st, name, "suppression.states")) {
                    rule->enter = r.number(*row, "enter", path);
                    rule->exit = r.number(*row, "exit", path);
                    rule->accMult = r.number(*row, "acc_mult", path);
                    // Direct HE divides its spread by it (indirect-fire.md 4 step 2, #187).
                    if (!(rule->accMult > 0)) r.fail(path + ".acc_mult", "must be greater than 0");
                    rule->cooldownMult = r.number(*row, "cooldown_mult", path);
                    rule->speedMult = r.number(*row, "speed_mult", path);
                }
            }
        }
        if (const JsonValue* br = r.object(*su, "broken", p)) {
            s.brokenEnterMean = r.number(*br, "enter_mean", "suppression.broken");
            s.brokenExitMean = r.number(*br, "exit_mean", "suppression.broken");
            s.fallbackM = r.number(*br, "fallback_m", "suppression.broken");
        }
    }
    // orders: the pace rows (#118, orders.md 3) and the return-fire window (#119, orders.md 4.1).
    if (const JsonValue* od = r.object(*doc, "orders", "")) {
        c.returnFireS = r.number(*od, "return_fire_s", "orders");
        c.walkMps = r.number(*od, "walk_mps", "orders"); // #822
        // The upper bound is the schema's job; zero would leave every squad moving forever (as for
        // speed_mult).
        if (!(c.walkMps > 0)) r.fail("orders.walk_mps", "must be greater than 0");
        r.table(
            *od, "pace", kMovePaces,
            [&](const JsonValue& row, const std::string& path, MovePace p) {
                PaceRule& e = c.paces[static_cast<std::size_t>(p)];
                e.speedMult = r.number(row, "speed_mult", path);
                e.postureMult = r.number(row, "posture_mult", path);
                e.fireOnMove = r.boolean(row, "fire_on_move", path);
                e.haltOnContact = r.boolean(row, "halt_on_contact", path);
                // Ranges are the schema's job, but a pace that never moves would leave a squad moving
                // forever, so this one is checked.
                if (!(e.speedMult > 0)) r.fail(path + ".speed_mult", "must be greater than 0");
            },
            "orders");
    }
    // take_cover (#173, formations.md 11.8). The schema holds the ranges; they are checked here too, since a
    // huge radius would make every halt scan a vast square and a non-positive guess would put Q on the squad.
    if (const JsonValue* tc = r.object(*doc, "take_cover", "")) {
        c.takeCoverRadiusCells = r.integer(*tc, "radius_cells", "take_cover");
        c.takeCoverGuessAheadM = r.number(*tc, "guess_ahead_m", "take_cover");
        c.takeCoverUnderFireRadiusCells = r.integer(*tc, "under_fire_radius_cells", "take_cover");
        c.takeCoverUnderFireGapS = r.number(*tc, "under_fire_gap_s", "take_cover");
        if (c.takeCoverUnderFireRadiusCells < 0 ||
            c.takeCoverUnderFireRadiusCells > kMaxTakeCoverUnderFireRadiusCells)
            r.fail("take_cover.under_fire_radius_cells",
                   "must be between 0 and " + std::to_string(kMaxTakeCoverUnderFireRadiusCells));
        if (!(c.takeCoverUnderFireGapS > 0 && c.takeCoverUnderFireGapS <= kMaxTakeCoverUnderFireGapS))
            r.fail("take_cover.under_fire_gap_s",
                   "must be greater than 0 and at most " + std::to_string(int(kMaxTakeCoverUnderFireGapS)));
        if (c.takeCoverRadiusCells < 0 || c.takeCoverRadiusCells > kMaxTakeCoverRadiusCells)
            r.fail("take_cover.radius_cells",
                   "must be between 0 and " + std::to_string(kMaxTakeCoverRadiusCells));
        if (!(c.takeCoverGuessAheadM > 0 && c.takeCoverGuessAheadM <= kMaxTakeCoverGuessAheadM))
            r.fail("take_cover.guess_ahead_m",
                   "must be greater than 0 and at most " + std::to_string(int(kMaxTakeCoverGuessAheadM)));
    }
    // vehicle_damage (#149, vehicles.md 8). The schema and tools/data/validate.py hold the ranges, the row
    // sums and the cross-file checks; what is checked here is what the walk and the arcs need to make sense
    // (a row that sums to 100 always picks an outcome; arcs inside the Taylor series' range). bail_survive
    // is read since #400 (transport.md 8), crew_units since #150 (8.6): its unit ids are resolved by the
    // World, and what a row must be (faction, class, role) is validator check 4b.
    if (const JsonValue* vd = r.object(*doc, "vehicle_damage", "")) {
        VehicleDamageRules& v = c.vehicleDamage;
        constexpr std::string_view p = "vehicle_damage";
        v.enabled = true;
        if (const JsonValue* bs = r.object(*vd, "bail_survive", p)) {
            v.bailSurviveKnockedOut = r.number(*bs, "knocked_out", "vehicle_damage.bail_survive");
            v.bailSurviveBrewedUp = r.number(*bs, "brewed_up", "vehicle_damage.bail_survive");
            for (const auto& [name, pr] : {std::pair{"knocked_out", v.bailSurviveKnockedOut},
                                           std::pair{"brewed_up", v.bailSurviveBrewedUp}})
                if (!(pr >= 0 && pr <= 1))
                    r.fail(std::string("vehicle_damage.bail_survive.") + name, "must be between 0 and 1");
        }
        v.frontHalfArcDeg = r.number(*vd, "front_half_arc_deg", p);
        v.rearHalfArcDeg = r.number(*vd, "rear_half_arc_deg", p);
        for (const auto& [name, deg] : {std::pair{"front_half_arc_deg", v.frontHalfArcDeg},
                                        std::pair{"rear_half_arc_deg", v.rearHalfArcDeg}})
            if (!(deg >= 10 && deg <= 90)) r.fail(std::string(p) + "." + name, "must be between 10 and 90");
        v.cosF = cosDegreesSeries(v.frontHalfArcDeg);
        v.cosR = cosDegreesSeries(v.rearHalfArcDeg);
        v.penBand = r.integer(*vd, "pen_band", p);
        if (v.penBand < 1 || v.penBand > 10) r.fail("vehicle_damage.pen_band", "must be between 1 and 10");
        if (const JsonValue* ta = r.member(*vd, "top_attack_weapons", p)) {
            if (ta->kind != JsonValue::Kind::Array)
                r.fail("vehicle_damage.top_attack_weapons", "must be an array of weapon ids");
            else
                for (const JsonValue& id : ta->items) {
                    if (id.kind == JsonValue::Kind::String)
                        v.topAttackWeapons.push_back(id.text);
                    else
                        r.fail("vehicle_damage.top_attack_weapons", "must be an array of weapon ids");
                }
        }
        v.shakeMinDamage = r.integer(*vd, "shake_min_damage", p);
        if (const JsonValue* sh = r.object(*vd, "shaken", p)) {
            v.shakenDurationS = r.number(*sh, "duration_s", "vehicle_damage.shaken");
            v.shakenAccMult = r.number(*sh, "acc_mult", "vehicle_damage.shaken");
            v.shakenCooldownMult = r.number(*sh, "cooldown_mult", "vehicle_damage.shaken");
            if (!(v.shakenDurationS > 0 && v.shakenDurationS <= 120))
                r.fail("vehicle_damage.shaken.duration_s", "must be greater than 0 and at most 120");
            if (!(v.shakenCooldownMult >= 1 && v.shakenCooldownMult <= 10))
                r.fail("vehicle_damage.shaken.cooldown_mult", "must be between 1 and 10");
        }
        r.table(
            *vd, "outcomes", kArmourFacings,
            [&](const JsonValue& row, const std::string& path, ArmourFacing f) {
                auto& weights = v.outcomes[f];
                for (const auto& member : row.members)
                    if (std::none_of(std::begin(kVehicleOutcomes), std::end(kVehicleOutcomes),
                                     [&](const auto& e) { return e.first == member.first; }))
                        r.fail(path, "unknown entry '" + member.first + "'");
                std::int32_t sum = 0;
                for (const auto& [name, o] : kVehicleOutcomes) {
                    const std::int32_t wgt = r.integer(row, name, path);
                    if (wgt < 0 || wgt > 100)
                        r.fail(path + "." + std::string(name), "must be between 0 and 100");
                    weights[static_cast<std::size_t>(o)] = wgt;
                    sum += std::clamp(wgt, 0, 100);
                }
                if (sum != 100) r.fail(path, "weights must sum to 100");
            },
            p);
        if (const JsonValue* cr = r.object(*vd, "crew", p)) {
            for (const auto& [name, value] : cr->members) {
                const auto* e = std::find_if(std::begin(kUnitClasses), std::end(kUnitClasses),
                                             [&](const auto& k) { return k.first == name; });
                if (e == std::end(kUnitClasses)) {
                    r.fail("vehicle_damage.crew", "unknown class '" + name + "'");
                    continue;
                }
                const std::int32_t n = r.integer(*cr, name, "vehicle_damage.crew");
                if (n < 1 || n > 20) r.fail("vehicle_damage.crew." + name, "must be between 1 and 20");
                v.crew[static_cast<std::size_t>(e->second)] = n;
            }
        }
        if (const JsonValue* cu = r.object(*vd, "crew_units", p)) {
            for (const auto& [faction, value] : cu->members) {
                if (value.kind == JsonValue::Kind::String && !value.text.empty())
                    v.crewUnits.emplace_back(faction, value.text);
                else
                    r.fail("vehicle_damage.crew_units." + faction, "must be a unit id");
            }
        }
    }
    // he (#186, indirect-fire.md 2). The schema and tools/data/validate.py hold the ranges and the cross-file
    // checks (weapon ids and kinds); what is checked here is what would divide by zero, loop or overflow
    // ticks.
    if (const JsonValue* he = r.object(*doc, "he", "")) {
        HeRules& h = c.he;
        constexpr std::string_view p = "he";
        h.deflectionRatio = r.number(*he, "deflection_ratio", p);
        h.reuseRadiusM = r.number(*he, "reuse_radius_m", p);
        if (const JsonValue* sc = r.object(*he, "short_crew", p)) {
            h.shortCrewMinCrew = r.integer(*sc, "min_crew", "he.short_crew");
            h.shortCrewCooldownMult = r.number(*sc, "cooldown_mult", "he.short_crew");
            if (!(h.shortCrewCooldownMult >= 1 && h.shortCrewCooldownMult <= 10))
                r.fail("he.short_crew.cooldown_mult", "must be between 1 and 10");
        }
        if (const JsonValue* pe = r.object(*he, "posture_exposure", p)) {
            h.exposureMoving = r.number(*pe, "moving", "he.posture_exposure");
            h.exposureHalted = r.number(*pe, "halted", "he.posture_exposure");
            h.exposurePinned = r.number(*pe, "pinned", "he.posture_exposure");
        }
        if (const JsonValue* ce = r.object(*he, "cover_exposure", p)) {
            for (const auto& member : ce->members)
                if (std::none_of(std::begin(kCoverClasses), std::end(kCoverClasses),
                                 [&](const auto& e) { return e.first == member.first; }))
                    r.fail("he.cover_exposure", "unknown entry '" + member.first + "'");
            for (const auto& [name, cls] : kCoverClasses)
                h.coverExposure[static_cast<std::size_t>(cls)] = r.number(*ce, name, "he.cover_exposure");
        }
        if (const JsonValue* ny = r.member(*he, "not_yet", p)) {
            if (ny->kind != JsonValue::Kind::Array)
                r.fail("he.not_yet", "must be an array of weapon ids");
            else
                for (const JsonValue& id : ny->items) {
                    if (id.kind == JsonValue::Kind::String)
                        h.notYet.push_back(id.text);
                    else
                        r.fail("he.not_yet", "must be an array of weapon ids");
                }
        }
        if (const JsonValue* ws = r.object(*he, "weapons", p)) {
            for (const auto& [id, row] : ws->members) {
                const std::string path = "he.weapons." + id;
                if (row.kind != JsonValue::Kind::Object) {
                    r.fail(path, "must be an object");
                    continue;
                }
                HeWeaponRule w;
                w.weapon = id;
                w.delivery = r.oneOf(row, "delivery", path, kHeDeliveries);
                if (w.delivery == HeDelivery::Indirect) {
                    w.minRangeM = r.number(row, "min_range_m", path);
                    w.setupS = r.number(row, "setup_s", path);
                    w.tofBaseS = r.number(row, "tof_base_s", path);
                    w.tofPerKmS = r.number(row, "tof_per_km_s", path);
                    w.spreadFirstM = r.number(row, "spread_first_m", path);
                    w.spreadFinalM = r.number(row, "spread_final_m", path);
                    w.adjustRounds = r.integer(row, "adjust_rounds", path);
                    w.missionRounds = r.integer(row, "mission_rounds", path);
                    // 3.4 divides by distance(tube, P) >= min_range_m; set-up and flight become ticks.
                    if (!(w.minRangeM > 0)) r.fail(path + ".min_range_m", "must be greater than 0");
                    for (const auto& [name, v] :
                         {std::pair{"setup_s", w.setupS}, std::pair{"tof_base_s", w.tofBaseS},
                          std::pair{"tof_per_km_s", w.tofPerKmS}})
                        if (!(v >= 0 && v <= kMaxRuleSeconds))
                            r.fail(path + "." + name, "must be between 0 and " +
                                                          std::to_string(int(kMaxRuleSeconds)) + " seconds");
                    if (w.adjustRounds < 0 || w.adjustRounds > 10)
                        r.fail(path + ".adjust_rounds", "must be between 0 and 10");
                    if (w.missionRounds < 1 || w.missionRounds > 100)
                        r.fail(path + ".mission_rounds", "must be between 1 and 100");
                } else {
                    w.spreadNearM = r.number(row, "spread_near_m", path);
                    w.spreadFarM = r.number(row, "spread_far_m", path);
                }
                w.innerM = r.number(row, "inner_m", path);
                w.outerM = r.number(row, "outer_m", path);
                w.suppRadiusM = r.number(row, "supp_radius_m", path);
                w.vehicleHitM = r.number(row, "vehicle_hit_m", path);
                // 5.1 divides by outer_m - inner_m, 5.3 by supp_radius_m.
                if (!(w.innerM >= 0 && w.outerM > w.innerM))
                    r.fail(path + ".outer_m", "must be greater than inner_m (and inner_m not negative)");
                if (!(w.suppRadiusM > 0)) r.fail(path + ".supp_radius_m", "must be greater than 0");
                h.weapons.push_back(std::move(w));
            }
        }
    }
    // smoke (#195, combat.md 6). The schema and tools/data/validate.py hold the ranges and cross-checks (even
    // radii, build + fade within life, class and unit ids, sources that fit the class); what is checked here
    // is what would divide by zero, overflow ticks or make the per-tick layer rebuild unbounded.
    if (const JsonValue* sm = r.object(*doc, "smoke", "")) {
        SmokeRules& s = c.smoke;
        constexpr std::string_view p = "smoke";
        s.opacityPerM = r.number(*sm, "opacity_per_m", p);
        if (!(s.opacityPerM > 0 && s.opacityPerM <= 10))
            r.fail("smoke.opacity_per_m", "must be greater than 0 and at most 10");
        s.maxClouds = r.integer(*sm, "max_clouds", p);
        if (s.maxClouds < 1 || s.maxClouds > kMaxSmokeClouds)
            r.fail("smoke.max_clouds", "must be between 1 and " + std::to_string(kMaxSmokeClouds));
        if (const JsonValue* so = r.object(*sm, "sources", p)) {
            for (const auto& member : so->members)
                if (std::none_of(std::begin(kSmokeSources) + 1, std::end(kSmokeSources),
                                 [&](const auto& e) { return e.first == member.first; }))
                    r.fail("smoke.sources", "unknown entry '" + member.first + "'");
            for (const auto& [name, src] : std::span(kSmokeSources).subspan(1)) {
                const JsonValue* row = r.object(*so, name, "smoke.sources");
                if (!row) continue;
                const std::string path = "smoke.sources." + std::string(name);
                SmokeSourceRule& e = s.sources[static_cast<std::size_t>(src)];
                if (src == SmokeSource::Grenade) {
                    e.throwRangeM = r.number(*row, "throw_range_m", path);
                    if (!(e.throwRangeM > 0)) r.fail(path + ".throw_range_m", "must be greater than 0");
                } else if (const JsonValue* offs = r.member(*row, "offsets_m", path)) {
                    // [forward, side] pairs; forward > 0 is the validator's (6.4 still works without it).
                    bool good = offs->kind == JsonValue::Kind::Array && !offs->items.empty() &&
                                offs->items.size() <= kMaxDischargerOffsets;
                    for (std::size_t i = 0; good && i < offs->items.size(); ++i) {
                        const JsonValue& pair = offs->items[i];
                        good = pair.kind == JsonValue::Kind::Array && pair.items.size() == 2;
                        Vec2 o{};
                        for (std::size_t k = 0; good && k < 2; ++k) {
                            const JsonValue& v = pair.items[k];
                            Scalar x = 0;
                            const auto [end, ec] =
                                std::from_chars(v.text.data(), v.text.data() + v.text.size(), x);
                            good = v.kind == JsonValue::Kind::Number && ec == std::errc{} &&
                                   end == v.text.data() + v.text.size() && std::isfinite(x) && x >= -200 &&
                                   x <= 200;
                            (k == 0 ? o.x : o.y) = x;
                        }
                        if (good) e.offsetsM.push_back(o);
                    }
                    if (!good)
                        r.fail(path + ".offsets_m", "must be 1 to " + std::to_string(kMaxDischargerOffsets) +
                                                        " [forward_m, side_m] pairs within +-200 m");
                }
                e.delayS = r.number(*row, "delay_s", path);
                e.cooldownS = r.number(*row, "cooldown_s", path);
                const std::int32_t radius = r.integer(*row, "radius_m", path);
                e.radiusM = static_cast<Scalar>(radius);
                e.buildS = r.number(*row, "build_s", path);
                e.lifeS = r.number(*row, "life_s", path);
                e.fadeS = r.number(*row, "fade_s", path);
                if (radius < 2 || radius > kMaxSmokeRadiusM)
                    r.fail(path + ".radius_m", "must be between 2 and " + std::to_string(kMaxSmokeRadiusM));
                for (const auto& [key, v] :
                     {std::pair{"delay_s", e.delayS}, std::pair{"cooldown_s", e.cooldownS},
                      std::pair{"build_s", e.buildS}, std::pair{"life_s", e.lifeS},
                      std::pair{"fade_s", e.fadeS}})
                    if (!(v >= 0 && v <= kMaxRuleSeconds))
                        r.fail(path + "." + key,
                               "must be between 0 and " + std::to_string(int(kMaxRuleSeconds)) + " seconds");
            }
        }
        // carriers by class, unit_overrides by unit id: {source, charges}.
        const auto carrier = [&](const JsonValue& row, const std::string& path) {
            SmokeCarrier e;
            if (row.kind != JsonValue::Kind::Object) {
                r.fail(path, "must be an object");
                return e;
            }
            e.source = r.oneOf(row, "source", path, kSmokeSources);
            e.charges = r.integer(row, "charges", path);
            if (e.charges < 0 || e.charges > kMaxSmokeCharges)
                r.fail(path + ".charges", "must be between 0 and " + std::to_string(kMaxSmokeCharges));
            return e;
        };
        if (const JsonValue* ca = r.object(*sm, "carriers", p)) {
            for (const auto& [name, row] : ca->members) {
                const auto cls = std::find_if(std::begin(kUnitClasses), std::end(kUnitClasses),
                                              [&](const auto& e) { return e.first == name; });
                if (cls == std::end(kUnitClasses)) {
                    r.fail("smoke.carriers", "unknown entry '" + name + "'");
                    continue;
                }
                s.carriers[static_cast<std::size_t>(cls->second)] = carrier(row, "smoke.carriers." + name);
            }
        }
        if (const JsonValue* uo = r.object(*sm, "unit_overrides", p))
            for (const auto& [id, row] : uo->members)
                s.unitOverrides.emplace_back(id, carrier(row, "smoke.unit_overrides." + id));
        // shells (#196, 6.5): weapon id -> {mission_rounds, radius_m, build_s, life_s, fade_s}. That the id
        // is an indirect he.weapons row is the validator's cross-check; a row for a weapon with none is never
        // read (FireMission rule 2 refuses the squad first).
        if (const JsonValue* sh = r.object(*sm, "shells", p)) {
            for (const auto& [id, row] : sh->members) {
                const std::string path = "smoke.shells." + id;
                if (row.kind != JsonValue::Kind::Object) {
                    r.fail(path, "must be an object");
                    continue;
                }
                SmokeShellRule e;
                e.weapon = id;
                e.missionRounds = r.integer(row, "mission_rounds", path);
                const std::int32_t radius = r.integer(row, "radius_m", path);
                e.radiusM = static_cast<Scalar>(radius);
                e.buildS = r.number(row, "build_s", path);
                e.lifeS = r.number(row, "life_s", path);
                e.fadeS = r.number(row, "fade_s", path);
                if (e.missionRounds < 1 || e.missionRounds > 100)
                    r.fail(path + ".mission_rounds", "must be between 1 and 100");
                if (radius < 2 || radius > kMaxSmokeRadiusM)
                    r.fail(path + ".radius_m", "must be between 2 and " + std::to_string(kMaxSmokeRadiusM));
                for (const auto& [key, v] : {std::pair{"build_s", e.buildS}, std::pair{"life_s", e.lifeS},
                                             std::pair{"fade_s", e.fadeS}})
                    if (!(v >= 0 && v <= kMaxRuleSeconds))
                        r.fail(path + "." + key,
                               "must be between 0 and " + std::to_string(int(kMaxRuleSeconds)) + " seconds");
                s.shells.push_back(std::move(e));
            }
        }
    }
    // weather (#938, weather.md 2.1), optional: exactly the keys doc and presets; at least one preset, named
    // as the schema's pattern, each with exactly smoke_life_mult, dust_life_mult and optionally sight_m, in
    // the schema's ranges (the file is untrusted: k = 1 / sight_m and the smoke ticks are computed from
    // them).
    if (const JsonValue* we = doc->find("weather")) {
        constexpr std::string_view p = "weather";
        if (we->kind != JsonValue::Kind::Object) {
            r.fail(p, "must be an object");
        } else {
            for (const auto& member : we->members)
                if (member.first != "doc" && member.first != "presets")
                    r.fail(p, "unknown key '" + member.first + "'");
            if (const JsonValue* d = r.member(*we, "doc", p); d && d->kind != JsonValue::Kind::String)
                r.fail("weather.doc", "must be a string");
            if (const JsonValue* ps = r.object(*we, "presets", p)) {
                if (ps->members.empty()) r.fail("weather.presets", "needs at least one preset");
                for (const auto& [name, row] : ps->members) {
                    const std::string path = "weather.presets." + name;
                    const bool named =
                        !name.empty() && name[0] >= 'a' && name[0] <= 'z' &&
                        std::all_of(name.begin(), name.end(), [](char ch) {
                            return (ch >= 'a' && ch <= 'z') || (ch >= '0' && ch <= '9') || ch == '_';
                        });
                    if (!named) r.fail(path, "name must match ^[a-z][a-z0-9_]*$");
                    if (row.kind != JsonValue::Kind::Object) {
                        r.fail(path, "must be an object");
                        continue;
                    }
                    for (const auto& member : row.members)
                        if (member.first != "sight_m" && member.first != "smoke_life_mult" &&
                            member.first != "dust_life_mult")
                            r.fail(path, "unknown key '" + member.first + "'");
                    WeatherPreset w;
                    w.name = name;
                    if (row.find("sight_m")) {
                        w.sightM = r.number(row, "sight_m", path);
                        if (!(w.sightM >= 50 && w.sightM <= 20000))
                            r.fail(path + ".sight_m", "must be between 50 and 20000");
                    }
                    w.smokeLifeMult = r.number(row, "smoke_life_mult", path);
                    w.dustLifeMult = r.number(row, "dust_life_mult", path);
                    for (const auto& [key, v] : {std::pair{"smoke_life_mult", w.smokeLifeMult},
                                                 std::pair{"dust_life_mult", w.dustLifeMult}})
                        if (!(v >= Scalar(0.25) && v <= 4))
                            r.fail(path + "." + key, "must be between 0.25 and 4");
                    c.weather.presets.push_back(std::move(w));
                }
            }
        }
    }
    // blast_dust (#939, weather.md 2.2), optional: exactly the schema's keys, density in (0, 1], max_clouds
    // 1 to 256, no_dust_terrain known terrain names, each weapons row exactly radius_m, build_s, life_s and
    // fade_s in the smoke shells' ranges (the file is untrusted: the cap bounds the per-tick layer rebuild
    // and the ticks are computed from the seconds). That a weapons key is an indirect he.weapons id, radius_m
    // even and build_s + fade_s <= life_s are the validator's cross-checks (weather.md 11 L-WX).
    if (const JsonValue* bd = doc->find("blast_dust")) {
        constexpr std::string_view p = "blast_dust";
        BlastDustRules& b = c.blastDust;
        if (bd->kind != JsonValue::Kind::Object) {
            r.fail(p, "must be an object");
        } else {
            b.present = true;
            for (const auto& member : bd->members)
                if (member.first != "doc" && member.first != "density" && member.first != "max_clouds" &&
                    member.first != "no_dust_terrain" && member.first != "weapons")
                    r.fail(p, "unknown key '" + member.first + "'");
            if (const JsonValue* d = r.member(*bd, "doc", p); d && d->kind != JsonValue::Kind::String)
                r.fail("blast_dust.doc", "must be a string");
            b.density = r.number(*bd, "density", p);
            if (!(b.density > 0 && b.density <= 1))
                r.fail("blast_dust.density", "must be greater than 0 and at most 1");
            b.maxClouds = r.integer(*bd, "max_clouds", p);
            if (b.maxClouds < 1 || b.maxClouds > 256)
                r.fail("blast_dust.max_clouds", "must be between 1 and 256");
            if (const JsonValue* nd = r.member(*bd, "no_dust_terrain", p)) {
                if (nd->kind != JsonValue::Kind::Array)
                    r.fail("blast_dust.no_dust_terrain", "must be an array");
                else
                    for (const JsonValue& item : nd->items) {
                        const auto t = item.kind == JsonValue::Kind::String ? terrainClassFromName(item.text)
                                                                            : std::nullopt;
                        if (!t) {
                            r.fail("blast_dust.no_dust_terrain",
                                   "every entry must be a terrain class name (terrain.csv id)");
                            continue;
                        }
                        b.noDust[static_cast<std::size_t>(*t)] = true;
                    }
            }
            if (const JsonValue* we = r.object(*bd, "weapons", p)) {
                for (const auto& [id, row] : we->members) {
                    const std::string path = "blast_dust.weapons." + id;
                    if (row.kind != JsonValue::Kind::Object) {
                        r.fail(path, "must be an object");
                        continue;
                    }
                    for (const auto& member : row.members)
                        if (member.first != "radius_m" && member.first != "build_s" &&
                            member.first != "life_s" && member.first != "fade_s")
                            r.fail(path, "unknown key '" + member.first + "'");
                    BlastDustWeapon e;
                    e.weapon = id;
                    const std::int32_t radius = r.integer(row, "radius_m", path);
                    e.radiusM = static_cast<Scalar>(radius);
                    e.buildS = r.number(row, "build_s", path);
                    e.lifeS = r.number(row, "life_s", path);
                    e.fadeS = r.number(row, "fade_s", path);
                    if (radius < 2 || radius > kMaxSmokeRadiusM)
                        r.fail(path + ".radius_m",
                               "must be between 2 and " + std::to_string(kMaxSmokeRadiusM));
                    for (const auto& [key, v] : {std::pair{"build_s", e.buildS}, std::pair{"life_s", e.lifeS},
                                                 std::pair{"fade_s", e.fadeS}})
                        if (!(v >= 0 && v <= kMaxRuleSeconds))
                            r.fail(path + "." + key, "must be between 0 and " +
                                                         std::to_string(int(kMaxRuleSeconds)) + " seconds");
                    b.weapons.push_back(std::move(e));
                }
            }
        }
    }
    // garrison (#225, buildings.md 2). Every key, with the schema's ranges: buildings are computed from them
    // at map load (a zero floor height or area per soldier would divide by zero) and S2/S3 turn the seconds
    // into ticks. The cross-checks door_radius_m >= 1 and reslot_hold_s < reslot_s are the validator's (18
    // item 4).
    if (const JsonValue* ga = r.object(*doc, "garrison", "")) {
        GarrisonRules& g = c.garrison;
        constexpr std::string_view p = "garrison";
        // [lo, hi], or (lo, hi] when `open`; the message names the schema's bounds.
        const auto range = [&](const std::string& path, Scalar v, Scalar lo, Scalar hi, const char* bounds,
                               bool open = false) {
            if (!((open ? v > lo : v >= lo) && v <= hi)) r.fail(path, std::string("must be ") + bounds);
        };
        g.floorHeightM = r.number(*ga, "floor_height_m", p);
        range("garrison.floor_height_m", g.floorHeightM, 2, 10, "between 2 and 10");
        g.maxFloors = r.integer(*ga, "max_floors", p);
        range("garrison.max_floors", Scalar(g.maxFloors), 1, 10, "between 1 and 10");
        g.m2PerSoldier = r.integer(*ga, "m2_per_soldier", p);
        range("garrison.m2_per_soldier", Scalar(g.m2PerSoldier), 4, 400, "between 4 and 400");
        g.maxCapacity = r.integer(*ga, "max_capacity", p);
        range("garrison.max_capacity", Scalar(g.maxCapacity), 1, 100, "between 1 and 100");
        g.doorRadiusM = r.number(*ga, "door_radius_m", p);
        range("garrison.door_radius_m", g.doorRadiusM, 0, 10, "greater than 0 and at most 10", true);
        g.doorIntervalS = r.number(*ga, "door_interval_s", p);
        range("garrison.door_interval_s", g.doorIntervalS, Scalar(0.05), 10, "between 0.05 and 10");
        g.reslotS = r.number(*ga, "reslot_s", p);
        range("garrison.reslot_s", g.reslotS, Scalar(0.05), 60, "between 0.05 and 60");
        g.reslotHoldS = r.number(*ga, "reslot_hold_s", p);
        range("garrison.reslot_hold_s", g.reslotHoldS, 0, 60, "between 0 and 60");
        g.elevatedSpotMult = r.number(*ga, "elevated_spot_mult", p);
        range("garrison.elevated_spot_mult", g.elevatedSpotMult, 1, 3, "between 1 and 3");
        if (const JsonValue* co = r.object(*ga, "cover", p)) {
            constexpr std::string_view cp = "garrison.cover";
            CoverEffect& e = g.cover;
            e.hitMult = r.number(*co, "hit_mult", cp);
            e.blockChance = r.number(*co, "block_chance", cp);
            e.blockPen = r.integer(*co, "block_pen", cp);
            e.suppMult = r.number(*co, "supp_mult", cp);
            e.recoveryMult = r.number(*co, "recovery_mult", cp);
            range("garrison.cover.hit_mult", e.hitMult, 0, 1, "between 0 and 1");
            range("garrison.cover.block_chance", e.blockChance, 0, 1, "between 0 and 1");
            if (e.blockPen < 0) r.fail("garrison.cover.block_pen", "must not be negative");
            range("garrison.cover.supp_mult", e.suppMult, 0, 1, "between 0 and 1");
            if (!(e.recoveryMult >= 1)) r.fail("garrison.cover.recovery_mult", "must be at least 1");
        }
        if (const JsonValue* he = r.object(*ga, "he_exposure", p)) {
            g.heExposureInside = r.number(*he, "inside", "garrison.he_exposure");
            g.heExposureOutside = r.number(*he, "outside", "garrison.he_exposure");
            range("garrison.he_exposure.inside", g.heExposureInside, 0, 1, "between 0 and 1");
            range("garrison.he_exposure.outside", g.heExposureOutside, 0, 1, "between 0 and 1");
        }
    }
    // transport (#400, transport.md 2, 18). The schema's ranges are checked here too: the World divides
    // nothing by them, but turns seconds into ticks and compares distances. The cross-file checks (seats keys
    // are apc / ifv units, seats >= the faction's largest rider, board_radius_m < ramp_offset_m) are the
    // validator's.
    if (const JsonValue* tr = r.object(*doc, "transport", "")) {
        TransportRules& t = c.transport;
        constexpr std::string_view p = "transport";
        const auto range = [&](const std::string& path, Scalar v, Scalar lo, Scalar hi, const char* bounds) {
            if (!(v >= lo && v <= hi)) r.fail(path, std::string("must be between ") + bounds);
        };
        if (const JsonValue* se = r.object(*tr, "seats", p)) {
            if (se->members.empty()) r.fail("transport.seats", "needs at least one entry");
            for (const auto& [id, value] : se->members) {
                const std::int32_t n = r.integer(*se, id, "transport.seats");
                if (n < 1 || n > 12) r.fail("transport.seats." + id, "must be between 1 and 12");
                t.seats.emplace_back(id, n);
            }
        }
        t.rampOffsetM = r.number(*tr, "ramp_offset_m", p);
        range("transport.ramp_offset_m", t.rampOffsetM, 0, 10, "0 and 10");
        t.boardRadiusM = r.number(*tr, "board_radius_m", p);
        range("transport.board_radius_m", t.boardRadiusM, Scalar(0.5), 10, "0.5 and 10");
        t.rampMaxSpeedMps = r.number(*tr, "ramp_max_speed_mps", p);
        range("transport.ramp_max_speed_mps", t.rampMaxSpeedMps, 0, 5, "0 and 5");
        t.rampS = r.number(*tr, "ramp_s", p);
        range("transport.ramp_s", t.rampS, 0, 10, "0 and 10");
        t.intervalS = r.number(*tr, "interval_s", p);
        range("transport.interval_s", t.intervalS, Scalar(0.05), 5, "0.05 and 5");
    }
    // building_damage (#295, buildings.md 19.2). The schema's ranges and shape are checked here too: the
    // World multiplies and divides by these numbers, rolls against the chances and indexes states by number.
    // The cross-checks (every map's facade >= capacity) are the validator's (19.15). An old file's
    // structure_per_hit key is not read (the matrix is the source, #614).
    if (const JsonValue* bd = r.object(*doc, "building_damage", "")) {
        BuildingDamageRules& d = c.buildingDamage;
        constexpr std::string_view p = "building_damage";
        const auto range = [&](const std::string& path, Scalar v, Scalar lo, Scalar hi) {
            if (!(v >= lo && v <= hi))
                r.fail(path,
                       "must be between " + std::to_string(int(lo)) + " and " + std::to_string(int(hi)));
        };
        d.pointsPerCellFloor = r.integer(*bd, "points_per_cell_floor", p);
        range("building_damage.points_per_cell_floor", Scalar(d.pointsPerCellFloor), 1, 100);
        static constexpr std::string_view kStateIds[] = {"intact", "light", "structural", "partial_collapse",
                                                         "ruined"};
        static_assert(std::size(kStateIds) == kBuildingDamageStateCount);
        if (const JsonValue* st = r.member(*bd, "states", p)) {
            if (st->kind != JsonValue::Kind::Array || st->items.size() != kBuildingDamageStateCount) {
                r.fail("building_damage.states", "must be an array of exactly 5 states");
            } else {
                for (std::size_t k = 0; k < kBuildingDamageStateCount; ++k) {
                    const JsonValue& row = st->items[k];
                    const std::string path = "building_damage.states[" + std::to_string(k) + "]";
                    BuildingStateRule e;
                    if (row.kind != JsonValue::Kind::Object) {
                        r.fail(path, "must be an object");
                        d.states.push_back(e);
                        continue;
                    }
                    if (const JsonValue* id = r.member(row, "id", path);
                        id && !(id->kind == JsonValue::Kind::String && id->text == kStateIds[k]))
                        r.fail(path + ".id", "must be \"" + std::string(kStateIds[k]) + "\"");
                    e.minPct = r.integer(row, "min_pct", path);
                    e.collapseKill = r.number(row, "collapse_kill", path);
                    e.collapseSupp = r.integer(row, "collapse_supp", path);
                    range(path + ".collapse_kill", e.collapseKill, 0, 1);
                    range(path + ".collapse_supp", Scalar(e.collapseSupp), 0, 100);
                    if (k + 1 < kBuildingDamageStateCount) { // 0..3: the states that can still be garrisoned
                        range(path + ".min_pct", Scalar(e.minPct), 0, 99);
                        e.floorsLost = r.integer(row, "floors_lost", path);
                        range(path + ".floors_lost", Scalar(e.floorsLost), 0, 10);
                        if (row.find("floors_cap")) {
                            e.floorsCap = r.integer(row, "floors_cap", path);
                            range(path + ".floors_cap", Scalar(e.floorsCap), 1, 10);
                        }
                        e.capacityPct = r.integer(row, "capacity_pct", path);
                        range(path + ".capacity_pct", Scalar(e.capacityPct), 1, 100);
                        if (row.find("cover")) {
                            if (const JsonValue* co = r.object(row, "cover", path)) {
                                const std::string cp = path + ".cover";
                                CoverEffect ce;
                                ce.hitMult = r.number(*co, "hit_mult", cp);
                                ce.blockChance = r.number(*co, "block_chance", cp);
                                ce.blockPen = r.integer(*co, "block_pen", cp);
                                ce.suppMult = r.number(*co, "supp_mult", cp);
                                ce.recoveryMult = r.number(*co, "recovery_mult", cp);
                                range(cp + ".hit_mult", ce.hitMult, 0, 1);
                                range(cp + ".block_chance", ce.blockChance, 0, 1);
                                if (ce.blockPen < 0) r.fail(cp + ".block_pen", "must not be negative");
                                range(cp + ".supp_mult", ce.suppMult, 0, 1);
                                if (!(ce.recoveryMult >= 1))
                                    r.fail(cp + ".recovery_mult", "must be at least 1");
                                e.cover = ce;
                            }
                        }
                        if (row.find("he_inside")) {
                            e.heInside = r.number(row, "he_inside", path);
                            range(path + ".he_inside", *e.heInside, 0, 1);
                        }
                    } else if (e.minPct != 100) {
                        r.fail(path + ".min_pct", "must be 100");
                    }
                    d.states.push_back(e);
                }
                // 19.1: state 0 is the identity, and the thresholds rise (the schema fixes 0 and 100).
                const BuildingStateRule& s0 = d.states[0];
                if (s0.minPct != 0 || s0.floorsLost != 0 || s0.floorsCap != 0 || s0.capacityPct != 100 ||
                    s0.collapseKill != 0 || s0.collapseSupp != 0 || s0.cover || s0.heInside)
                    r.fail("building_damage.states[0]", "must be the identity (min_pct 0, nothing lost)");
                for (std::size_t k = 1; k < kBuildingDamageStateCount; ++k)
                    if (d.states[k].minPct <= d.states[k - 1].minPct)
                        r.fail("building_damage.states[" + std::to_string(k) + "].min_pct",
                               "must be greater than the previous state's");
            }
        }
        if (const JsonValue* ru = r.object(*bd, "ruin", p)) {
            constexpr std::string_view rp = "building_damage.ruin";
            FeatureSight& s = d.ruinSight;
            s.cover = r.oneOf(*ru, "cover", rp, kCoverClasses);
            s.concealment = r.number(*ru, "concealment", rp);
            s.opacity = r.number(*ru, "opacity", rp);
            s.peek = r.boolean(*ru, "peek", rp);
            range("building_damage.ruin.concealment", s.concealment, 0, 1);
            range("building_damage.ruin.opacity", s.opacity, 0, 2);
            for (const auto& [mobility, m] : kMobilities) {
                const std::string key = "mult_" + std::string(mobility);
                Scalar& v = d.ruinMult[static_cast<std::size_t>(m)];
                v = r.number(*ru, key, rp);
                if (!(v >= 0 && v <= kMaxCostMultiplier))
                    r.fail("building_damage.ruin." + key, "must be between 0 and 15.9");
            }
            c.features[static_cast<std::size_t>(Feature::Ruin)] =
                s; // 19.7: LOS and cover read the feature row
        }
    }
    // ai (#207, opponent-ai.md 8). The schema holds the ranges; checked here is what the Commander divides by
    // or turns into ticks (think_s must give at least one tick, seconds within kMaxRuleSeconds), counts that
    // drive loops, and that default_level names a level (also the validator's, #206).
    if (const JsonValue* ai = r.object(*doc, "ai", "")) {
        AiRules& a = c.ai;
        if (const JsonValue* d = r.member(*ai, "default_level", "ai")) {
            if (d->kind == JsonValue::Kind::String)
                a.defaultLevel = d->text;
            else
                r.fail("ai.default_level", "must be a string");
        }
        std::array<Scalar, 2> assault{}, threat{};
        if (const JsonValue* curve = r.object(*ai, "aggression_curve", "ai")) {
            for (const auto& [key, dst] :
                 {std::pair{"assault_ratio", &assault}, std::pair{"threat_cost_m", &threat}}) {
                const std::string path = std::string("ai.aggression_curve.") + key;
                const JsonValue* arr = r.member(*curve, key, "ai.aggression_curve");
                if (!arr) continue;
                bool good = arr->kind == JsonValue::Kind::Array && arr->items.size() == 2;
                for (std::size_t k = 0; good && k < 2; ++k) {
                    const auto& t = arr->items[k].text;
                    const auto [end, ec] = std::from_chars(t.data(), t.data() + t.size(), (*dst)[k]);
                    good = arr->items[k].kind == JsonValue::Kind::Number && ec == std::errc{} &&
                           end == t.data() + t.size() && std::isfinite((*dst)[k]) && (*dst)[k] >= 0 &&
                           (*dst)[k] <= 1000;
                }
                if (!good) r.fail(path, "must be two numbers between 0 and 1000");
            }
        }
        if (const JsonValue* levels = r.object(*ai, "levels", "ai")) {
            if (levels->members.empty()) r.fail("ai.levels", "must have at least one level");
            using SecondsKey = std::pair<const char*, Scalar AiLevel::*>;
            static constexpr SecondsKey kSeconds[] = {{"think_s", &AiLevel::thinkS},
                                                      {"reaction_s", &AiLevel::reactionS},
                                                      {"contact_memory_s", &AiLevel::contactMemoryS},
                                                      {"fresh_s", &AiLevel::freshS},
                                                      {"regroup_s", &AiLevel::regroupS},
                                                      {"max_wait_s", &AiLevel::maxWaitS},
                                                      {"rest_s", &AiLevel::restS},
                                                      {"stalemate_after_s", &AiLevel::stalemateAfterS},
                                                      {"ride_wait_s", &AiLevel::rideWaitS}};
            static constexpr std::pair<const char*, Scalar AiLevel::*> kNumbers[] = {
                {"aggression", &AiLevel::aggression},
                {"threat_radius_m", &AiLevel::threatRadiusM},
                {"retake_bonus_m", &AiLevel::retakeBonusM},
                {"switch_margin_m", &AiLevel::switchMarginM},
                {"stage_m", &AiLevel::stageM},
                {"flank", &AiLevel::flank},
                {"frontage_m", &AiLevel::frontageM},
                {"slot_spacing_m", &AiLevel::slotSpacingM},
                {"careful_within_m", &AiLevel::carefulWithinM},
                {"vehicle_standoff_m", &AiLevel::vehicleStandoffM},
                {"spent_frac", &AiLevel::spentFrac},
                {"smoke_throw_m", &AiLevel::smokeThrowM},
                {"face_min_cos", &AiLevel::faceMinCos},
                {"reissue_m", &AiLevel::reissueM},
                {"discharger_at_m", &AiLevel::dischargerAtM},
                {"discharger_back_m", &AiLevel::dischargerBackM},
                {"ride_max_m", &AiLevel::rideMaxM},
                {"ride_min_m", &AiLevel::rideMinM},
                {"breach_max_m", &AiLevel::breachMaxM}};
            static constexpr std::pair<const char*, std::int32_t AiLevel::*> kCounts[] = {
                {"home_guard_squads", &AiLevel::homeGuardSquads},
                {"holders_per_point", &AiLevel::holdersPerPoint},
                {"reinforce_squads", &AiLevel::reinforceSquads},
                {"min_squads_enemy_point", &AiLevel::minSquadsEnemyPoint},
                {"second_wave_min_squads", &AiLevel::secondWaveMinSquads},
                {"press_spent_min_men", &AiLevel::pressSpentMinMen}};
            for (const auto& [name, row] : levels->members) {
                const std::string path = "ai.levels." + name;
                if (row.kind != JsonValue::Kind::Object) {
                    r.fail(path, "must be an object");
                    continue;
                }
                AiLevel lv;
                for (const auto& [key, field] : kSeconds) {
                    lv.*field = r.number(row, key, path);
                    if (!(lv.*field >= 0 && lv.*field <= kMaxRuleSeconds))
                        r.fail(path + "." + key,
                               "must be between 0 and " + std::to_string(int(kMaxRuleSeconds)) + " seconds");
                }
                if (std::lround(lv.thinkS * Scalar(kTicksPerSecond)) < 1)
                    r.fail(path + ".think_s", "must be at least one tick");
                for (const auto& [key, field] : kNumbers) {
                    lv.*field = r.number(row, key, path);
                    if (!(lv.*field >= 0 && lv.*field <= 100000))
                        r.fail(path + "." + key, "must be between 0 and 100000");
                }
                for (const auto& [key, field] : kCounts) {
                    lv.*field = r.integer(row, key, path);
                    if (lv.*field < 0 || lv.*field > 100)
                        r.fail(path + "." + key, "must be between 0 and 100");
                }
                if (lv.secondWaveMinSquads < 1 || lv.secondWaveMinSquads > 10)
                    r.fail(path + ".second_wave_min_squads", "must be between 1 and 10");
                // Garrisons (opponent-ai.md 5.7, #1061): roles are line roles (rifle, recon, engineer), each
                // once; the share 0..100; the leave state 1..4 (buildings.md 19.1: 4 = ruined).
                if (const JsonValue* roles = r.member(row, "garrison_roles", path)) {
                    const std::string rpath = path + ".garrison_roles";
                    if (roles->kind != JsonValue::Kind::Array) {
                        r.fail(rpath, "must be an array of unit roles");
                    } else {
                        for (const JsonValue& item : roles->items) {
                            const UnitRole* found = nullptr;
                            if (item.kind == JsonValue::Kind::String)
                                for (const auto& [roleName, role] : kUnitRoles)
                                    if (roleName == item.text) found = &role;
                            if (!found || (*found != UnitRole::Rifle && *found != UnitRole::Recon &&
                                           *found != UnitRole::Engineer)) {
                                r.fail(rpath, "'" +
                                                  (item.kind == JsonValue::Kind::String ? item.text
                                                                                        : std::string("?")) +
                                                  "' is not a line role (rifle, recon, engineer)");
                                continue;
                            }
                            if (std::find(lv.garrisonRoles.begin(), lv.garrisonRoles.end(), *found) !=
                                lv.garrisonRoles.end())
                                r.fail(rpath, "'" + item.text + "' is listed twice");
                            else
                                lv.garrisonRoles.push_back(*found);
                        }
                    }
                }
                lv.garrisonInCirclePct = r.integer(row, "garrison_in_circle_pct", path);
                if (lv.garrisonInCirclePct < 0 || lv.garrisonInCirclePct > 100)
                    r.fail(path + ".garrison_in_circle_pct", "must be between 0 and 100");
                lv.garrisonLeaveState = r.integer(row, "garrison_leave_state", path);
                if (lv.garrisonLeaveState < 1 || lv.garrisonLeaveState > 4)
                    r.fail(path + ".garrison_leave_state", "must be between 1 and 4");
                lv.assaultRatioCurve = assault;
                lv.threatCostCurve = threat;
                a.levels.emplace_back(name, lv);
            }
        }
        if (!a.defaultLevel.empty() && !a.level(a.defaultLevel))
            r.fail("ai.default_level", "'" + a.defaultLevel + "' is not an entry of ai.levels");
    }
    // optics (#423, combat.md 2.6, 2.8 T-OPT-5). The block is optional: absent = no unit listed. The schema's
    // shape and ranges are checked here too (the World multiplies ranges by these numbers). The unit ids are
    // checked across files by checkOpticsUnits(), once units.csv is loaded as well.
    if (const JsonValue* op = doc->find("optics")) {
        if (op->kind != JsonValue::Kind::Object) {
            r.fail("optics", "must be an object");
        } else if (const JsonValue* un = r.object(*op, "units", "optics")) {
            for (const auto& [id, entry] : un->members) {
                const std::string path = "optics.units." + id;
                if (entry.kind != JsonValue::Kind::Object) {
                    r.fail(path, "must be an object");
                    continue;
                }
                for (const auto& member : entry.members)
                    if (member.first != "spot_range_m" && member.first != "stationary_posture")
                        r.fail(path, "unknown key '" + member.first + "'");
                OpticsUnit u{
                    .id = id, .spotRangeM = r.number(entry, "spot_range_m", path), .stationaryPosture = {}};
                // Written as !(inside) so that a NaN fails too.
                if (entry.find("spot_range_m") && !(u.spotRangeM > 0 && u.spotRangeM <= 2000))
                    r.fail(path + ".spot_range_m", "must be above 0 and at most 2000");
                if (entry.find("stationary_posture")) {
                    const Scalar still = r.number(entry, "stationary_posture", path);
                    if (!(still > 0 && still <= 1))
                        r.fail(path + ".stationary_posture", "must be above 0 and at most 1");
                    u.stationaryPosture = still;
                }
                c.optics.units.push_back(std::move(u));
            }
        }
    }
    // breach (#448, engineers.md 2.1, 18). The block is optional: absent = no breaching. The schema's ranges
    // are checked here too: the World turns the seconds into ticks, walks standoff_m in whole metres, loops
    // over gap_half_cells and divides by outer_m - inner_m. The cross-file checks (the weapon is a kind-he
    // weapons.csv id outside he.weapons, only engineer units carry it, standoff_m > outer_m) are the
    // validator's.
    if (const JsonValue* br = doc->find("breach")) {
        BreachRules& b = c.breach;
        constexpr std::string_view p = "breach";
        if (br->kind != JsonValue::Kind::Object) {
            r.fail(p, "must be an object");
        } else {
            b.enabled = true;
            if (const JsonValue* w = r.member(*br, "weapon", p)) {
                if (w->kind == JsonValue::Kind::String && !w->text.empty())
                    b.weapon = w->text;
                else
                    r.fail("breach.weapon", "must be a weapon id");
            }
            // Written as !(inside) so that a NaN fails too.
            const auto number = [&](const char* key, Scalar lo, Scalar hi, bool aboveLo, const char* bounds) {
                const Scalar v = r.number(*br, key, p);
                if (!((aboveLo ? v > lo : v >= lo) && v <= hi))
                    r.fail(std::string("breach.") + key, std::string("must be ") + bounds);
                return v;
            };
            const auto integer = [&](const char* key, std::int32_t lo, std::int32_t hi, const char* bounds) {
                const std::int32_t v = r.integer(*br, key, p);
                if (v < lo || v > hi)
                    r.fail(std::string("breach.") + key, std::string("must be between ") + bounds);
                return v;
            };
            b.charges = integer("charges", 1, 10, "1 and 10");
            b.reachM = number("reach_m", 1, 5, false, "between 1 and 5");
            b.placeS = number("place_s", 1, 120, false, "between 1 and 120");
            b.fuseS = number("fuse_s", 1, 120, false, "between 1 and 120");
            b.giveUpS = number("give_up_s", 0, 600, true, "above 0 and at most 600");
            b.standoffM = number("standoff_m", 0, 100, false, "between 0 and 100");
            b.gapHalfCells = integer("gap_half_cells", 0, 3, "0 and 3");
            b.innerM = number("inner_m", 0, 1000, false, "between 0 and 1000");
            b.outerM = number("outer_m", 0, 1000, true, "above 0 and at most 1000");
            b.suppRadiusM = number("supp_radius_m", 0, 1000, false, "between 0 and 1000");
            b.vehicleHitM = number("vehicle_hit_m", 0, 1000, false, "between 0 and 1000");
            // The blast's falloff divides by outer_m - inner_m (indirect-fire.md 5.1).
            if (!(b.innerM < b.outerM)) r.fail("breach.inner_m", "must be below outer_m");
        }
    }
    // missiles (#384, vehicles.md 10.5-10.6). The block is optional: absent = no missiles. Exactly the
    // schema's keys, and its ranges are checked here too: the World divides a distance by speed_mps and turns
    // the result into a tick count (capped there, so a tiny speed cannot overflow it), and draws against
    // smoke_lost_ff. The cap on warning_react_s is this loader's own (kMaxRuleSeconds). The cross-file checks
    // (each key a kind-atgm weapons.csv id with min_range_m below its range; warning classes not air) are the
    // validator's (#382).
    if (const JsonValue* ms = doc->find("missiles")) {
        MissileRules& m = c.missiles;
        constexpr std::string_view p = "missiles";
        if (ms->kind != JsonValue::Kind::Object) {
            r.fail(p, "must be an object");
        } else {
            m.enabled = true;
            for (const auto& member : ms->members)
                if (member.first != "weapons" && member.first != "smoke_lost_ff" &&
                    member.first != "warning_classes" && member.first != "warning_react_s")
                    r.fail(p, "unknown key '" + member.first + "'");
            if (const JsonValue* ws = r.object(*ms, "weapons", p)) {
                if (ws->members.empty()) r.fail("missiles.weapons", "must have at least one weapon");
                for (const auto& [id, row] : ws->members) {
                    const std::string path = "missiles.weapons." + id;
                    if (row.kind != JsonValue::Kind::Object) {
                        r.fail(path, "must be an object");
                        continue;
                    }
                    for (const auto& member : row.members)
                        if (member.first != "guidance" && member.first != "speed_mps" &&
                            member.first != "min_range_m")
                            r.fail(path, "unknown key '" + member.first + "'");
                    MissileWeaponRule w{.weapon = id,
                                        .guidance = r.oneOf(row, "guidance", path, kMissileGuidances),
                                        .speedMps = r.number(row, "speed_mps", path),
                                        .minRangeM = r.number(row, "min_range_m", path)};
                    // Written as !(inside) so that a NaN fails too.
                    if (row.find("speed_mps") && !(w.speedMps > 0))
                        r.fail(path + ".speed_mps", "must be above 0");
                    if (!(w.minRangeM >= 0)) r.fail(path + ".min_range_m", "must be 0 or more");
                    m.weapons.push_back(std::move(w));
                }
            }
            m.smokeLostFf = r.number(*ms, "smoke_lost_ff", p);
            if (!(m.smokeLostFf >= 0 && m.smokeLostFf <= 1))
                r.fail("missiles.smoke_lost_ff", "must be between 0 and 1");
            if (const JsonValue* wc = r.member(*ms, "warning_classes", p)) {
                if (wc->kind != JsonValue::Kind::Array)
                    r.fail("missiles.warning_classes", "must be an array of unit classes");
                else
                    for (const JsonValue& name : wc->items) {
                        const auto* e =
                            name.kind == JsonValue::Kind::String
                                ? std::find_if(std::begin(kUnitClasses), std::end(kUnitClasses),
                                               [&](const auto& k) { return k.first == name.text; })
                                : std::end(kUnitClasses);
                        if (e == std::end(kUnitClasses)) {
                            r.fail("missiles.warning_classes",
                                   name.kind == JsonValue::Kind::String
                                       ? "unknown class '" + name.text + "'"
                                       : std::string("must be an array of unit classes"));
                            continue;
                        }
                        bool& listed = m.warningClasses[static_cast<std::size_t>(e->second)];
                        if (listed) r.fail("missiles.warning_classes", "lists '" + name.text + "' twice");
                        listed = true;
                    }
            }
            m.warningReactS = r.number(*ms, "warning_react_s", p);
            if (!(m.warningReactS >= 0 && m.warningReactS <= kMaxRuleSeconds))
                r.fail("missiles.warning_react_s",
                       "must be between 0 and " + std::to_string(int(kMaxRuleSeconds)) + " seconds");
        }
    }
    // arcs (#912, #928, arcs.md 2): the whole block, every key required when the block is present, exactly
    // the schema's keys and ranges (the World divides by none of them, but a zero traverse would freeze a gun
    // and a zero-width arc would never fire). The cross-file checks (turret ids are vehicles, team weapons
    // are the unit's, mortar ids are indirect weapons) are the validator's (#927). Cosines of the half-angles
    // are computed once here by cosDegreesSeries(), never std::cos (ADR-0003); above 90 degrees the series is
    // out of its range, so the cosine is -cosDegreesSeries(180 - half).
    if (const JsonValue* av = doc->find("arcs")) {
        if (av->kind != JsonValue::Kind::Object) {
            r.fail("arcs", "must be an object");
        } else {
            ArcRules& a = c.arcs;
            a.enabled = true;
            constexpr std::string_view p = "arcs";
            for (const auto& member : av->members)
                if (member.first != "doc" && member.first != "turrets" && member.first != "teams" &&
                    member.first != "mortars" && member.first != "ai_reface_s")
                    r.fail(p, "unknown key '" + member.first + "'");
            const auto cosHalf = [](Scalar halfDeg) {
                return halfDeg > Scalar(90) ? -cosDegreesSeries(Scalar(180) - halfDeg)
                                            : cosDegreesSeries(halfDeg);
            };
            // Written as !(inside) so that a NaN fails too (r.number() already refuses non-finite).
            const auto inRange = [&](Scalar v, bool openLow, Scalar lo, Scalar hi, const std::string& path) {
                if (!((openLow ? v > lo : v >= lo) && v <= hi))
                    r.fail(path, std::string("must be ") + (openLow ? "greater than " : "at least ") +
                                     std::to_string(int(lo)) + " and at most " + std::to_string(int(hi)));
            };
            const auto rowKeys = [&](const JsonValue& row, const std::string& path,
                                     std::initializer_list<std::string_view> keys) {
                for (const auto& member : row.members)
                    if (std::find(keys.begin(), keys.end(), member.first) == keys.end())
                        r.fail(path, "unknown key '" + member.first + "'");
            };
            if (const JsonValue* ts = r.object(*av, "turrets", p))
                for (const auto& [id, row] : ts->members) {
                    const std::string path = "arcs.turrets." + id;
                    if (row.kind != JsonValue::Kind::Object) {
                        r.fail(path, "must be an object");
                        continue;
                    }
                    rowKeys(row, path, {"traverse_degs"});
                    TurretArc t;
                    t.unit = id;
                    t.traverseDegs = r.number(row, "traverse_degs", path);
                    inRange(t.traverseDegs, true, 0, 360, path + ".traverse_degs");
                    t.stepRad = t.traverseDegs * kRadiansPerDegree *
                                kTickSeconds; // kTickSeconds = 1 / 20: the 0.05 of arcs.md 4.1
                    a.turrets.push_back(std::move(t));
                }
            if (const JsonValue* ts = r.object(*av, "teams", p))
                for (const auto& [id, row] : ts->members) {
                    const std::string path = "arcs.teams." + id;
                    if (row.kind != JsonValue::Kind::Object) {
                        r.fail(path, "must be an object");
                        continue;
                    }
                    rowKeys(row, path, {"weapons", "arc_deg", "setup_s", "teardown_s"});
                    TeamArc t;
                    t.unit = id;
                    if (const JsonValue* ws = r.member(row, "weapons", path)) {
                        if (ws->kind != JsonValue::Kind::Array || ws->items.empty())
                            r.fail(path + ".weapons", "must be a non-empty array of weapon ids");
                        else
                            for (const JsonValue& wv : ws->items) {
                                if (wv.kind != JsonValue::Kind::String) {
                                    r.fail(path + ".weapons", "must be a non-empty array of weapon ids");
                                    continue;
                                }
                                if (std::find(t.weapons.begin(), t.weapons.end(), wv.text) != t.weapons.end())
                                    r.fail(path + ".weapons", "lists '" + wv.text + "' twice");
                                t.weapons.push_back(wv.text);
                            }
                    }
                    t.arcDeg = r.number(row, "arc_deg", path);
                    t.setupS = r.number(row, "setup_s", path);
                    t.teardownS = r.number(row, "teardown_s", path);
                    inRange(t.arcDeg, false, 10, 360, path + ".arc_deg");
                    inRange(t.setupS, false, 0, 120, path + ".setup_s");
                    inRange(t.teardownS, false, 0, 60, path + ".teardown_s");
                    t.cosHalfArc = t.arcDeg >= Scalar(360) ? Scalar(-1) : cosHalf(t.arcDeg / Scalar(2));
                    a.teams.push_back(std::move(t));
                }
            if (const JsonValue* ms = r.object(*av, "mortars", p))
                for (const auto& [id, row] : ms->members) {
                    const std::string path = "arcs.mortars." + id;
                    if (row.kind != JsonValue::Kind::Object) {
                        r.fail(path, "must be an object");
                        continue;
                    }
                    rowKeys(row, path, {"lay_half_deg"});
                    MortarArc m;
                    m.weapon = id;
                    m.layHalfDeg = r.number(row, "lay_half_deg", path);
                    inRange(m.layHalfDeg, false, 0, 180, path + ".lay_half_deg");
                    m.cosLayHalf = cosHalf(m.layHalfDeg);
                    a.mortars.push_back(std::move(m));
                }
            a.aiRefaceS = r.number(*av, "ai_reface_s", p);
            inRange(a.aiRefaceS, true, 0, 600, "arcs.ai_reface_s");
        }
    }
    // drills (#820, #836, drills.md 2): the whole block, every key required when the block is present. The
    // schema holds the ranges; they are checked here too. Only `react` is read by the World so far; the rest
    // is parsed, validated and hashed now so the data hash moves once. The schema cannot compare two keys:
    // far_m <= ahead_m is refused here.
    if (const JsonValue* drv = doc->find("drills")) {
        const JsonValue* dr = drv;
        if (drv->kind != JsonValue::Kind::Object) {
            r.fail("drills", "must be an object");
            dr = nullptr;
        }
        if (dr) {
            DrillRules& d = c.drills;
            d.enabled = true;
            const auto inRange = [&](Scalar v, bool openLow, Scalar lo, Scalar hi, const std::string& path) {
                if (!((openLow ? v > lo : v >= lo) && v <= hi))
                    r.fail(path, std::string("must be ") + (openLow ? "greater than " : "at least ") +
                                     std::to_string(int(lo)) + " and at most " + std::to_string(int(hi)));
            };
            const auto inRangeInt = [&](std::int32_t v, std::int32_t lo, std::int32_t hi,
                                        const std::string& path) {
                if (v < lo || v > hi)
                    r.fail(path, "must be between " + std::to_string(lo) + " and " + std::to_string(hi));
            };
            if (const JsonValue* re = r.object(*dr, "react", "drills")) {
                d.reactFreshS = r.number(*re, "fresh_s", "drills.react");
                d.reactPauseS = r.number(*re, "pause_s", "drills.react");
                inRange(d.reactFreshS, true, 0, 60, "drills.react.fresh_s");
                inRange(d.reactPauseS, false, 0, 10, "drills.react.pause_s");
            }
            if (const JsonValue* bo = r.object(*dr, "bound", "drills")) {
                d.boundLengthM = r.number(*bo, "length_m", "drills.bound");
                d.boundThreatS = r.number(*bo, "threat_s", "drills.bound");
                d.boundMaxS = r.number(*bo, "max_s", "drills.bound");
                d.boundMinMen = r.integer(*bo, "min_men", "drills.bound");
                inRange(d.boundLengthM, false, 0, 50, "drills.bound.length_m");
                inRange(d.boundThreatS, true, 0, 60, "drills.bound.threat_s");
                inRange(d.boundMaxS, true, 0, 60, "drills.bound.max_s");
                inRangeInt(d.boundMinMen, 2, 12, "drills.bound.min_men");
            }
            if (const JsonValue* sc = r.object(*dr, "screen", "drills")) {
                d.screenAheadM = r.number(*sc, "ahead_m", "drills.screen");
                d.screenFarM = r.number(*sc, "far_m", "drills.screen");
                d.screenOffsetM = r.number(*sc, "offset_m", "drills.screen");
                inRange(d.screenAheadM, true, 0, 30, "drills.screen.ahead_m");
                inRange(d.screenFarM, true, 0, 30, "drills.screen.far_m");
                inRange(d.screenOffsetM, false, 0, 20, "drills.screen.offset_m");
                if (!(d.screenFarM > d.screenAheadM))
                    r.fail("drills.screen.far_m", "must be greater than ahead_m");
            }
            if (const JsonValue* ca = r.object(*dr, "casualty", "drills")) {
                constexpr std::string_view p = "drills.casualty";
                d.casWoundedShare = r.number(*ca, "wounded_share", p);
                d.casCrawlMps = r.number(*ca, "crawl_mps", p);
                d.casCrawlRadiusCells = r.integer(*ca, "crawl_radius_cells", p);
                d.casDragQuietS = r.number(*ca, "drag_quiet_s", p);
                d.casDragReachM = r.number(*ca, "drag_reach_m", p);
                d.casDragRadiusCells = r.integer(*ca, "drag_radius_cells", p);
                d.casDragMps = r.number(*ca, "drag_mps", p);
                d.casMinFighters = r.integer(*ca, "min_fighters", p);
                inRange(d.casWoundedShare, false, 0, 1, "drills.casualty.wounded_share");
                inRange(d.casCrawlMps, true, 0, 2, "drills.casualty.crawl_mps");
                inRangeInt(d.casCrawlRadiusCells, 0, 4, "drills.casualty.crawl_radius_cells");
                inRange(d.casDragQuietS, true, 0, 60, "drills.casualty.drag_quiet_s");
                inRange(d.casDragReachM, false, 0, 50, "drills.casualty.drag_reach_m");
                inRangeInt(d.casDragRadiusCells, 0, 8, "drills.casualty.drag_radius_cells");
                inRange(d.casDragMps, true, 0, 2, "drills.casualty.drag_mps");
                inRangeInt(d.casMinFighters, 1, 8, "drills.casualty.min_fighters");
            }
        }
    }
    // casevac (#1248, #1256, crossing.md 5): exactly the keys doc, carry_mps, pickup_s and reach_m, ranges as
    // the schema's. Not hashed into contentHash() (see CasevacRules in data.h).
    if (const JsonValue* cv = doc->find("casevac")) {
        constexpr std::string_view p = "casevac";
        if (cv->kind != JsonValue::Kind::Object) {
            r.fail(p, "must be an object");
        } else {
            CasevacRules& k = c.casevac;
            k.enabled = true;
            constexpr std::array<std::string_view, 4> kKeys = {"doc", "carry_mps", "pickup_s", "reach_m"};
            for (const auto& member : cv->members)
                if (std::find(kKeys.begin(), kKeys.end(), member.first) == kKeys.end())
                    r.fail(std::string(p), "unknown key '" + member.first + "'");
            if (const JsonValue* d = r.member(*cv, "doc", p); d && d->kind != JsonValue::Kind::String)
                r.fail("casevac.doc", "must be a string");
            k.carryMps = r.number(*cv, "carry_mps", p);
            k.pickupS = r.number(*cv, "pickup_s", p);
            k.reachM = r.number(*cv, "reach_m", p);
            if (!(k.carryMps > 0 && k.carryMps <= 2))
                r.fail("casevac.carry_mps", "must be greater than 0 and at most 2");
            if (!(k.pickupS >= 0 && k.pickupS <= 10))
                r.fail("casevac.pickup_s", "must be at least 0 and at most 10");
            if (!(k.reachM > 0 && k.reachM <= 50))
                r.fail("casevac.reach_m", "must be greater than 0 and at most 50");
        }
    }
    // building_fire (#1036, building-fire.md 3): exactly the keys doc, classes (exactly shell, upper, whole,
    // each with exactly its six keys) and smoke (exactly margin_m, build_s, fade_s), ranges as the schema's.
    // The schema cannot compare two keys: untenable_s < fall_s < burn_s per class and build_s + fade_s <=
    // every class's burn_s are refused here (the cross-block checks are the validator's, #1034).
    if (const JsonValue* bf = doc->find("building_fire")) {
        constexpr std::string_view p = "building_fire";
        if (bf->kind != JsonValue::Kind::Object) {
            r.fail(p, "must be an object");
        } else {
            BuildingFireRules& f = c.buildingFire;
            f.enabled = true;
            const auto exactKeys = [&](const JsonValue& obj, const std::string& path,
                                       std::initializer_list<std::string_view> keys) {
                for (const auto& member : obj.members)
                    if (std::find(keys.begin(), keys.end(), member.first) == keys.end())
                        r.fail(path, "unknown key '" + member.first + "'");
                for (const std::string_view key : keys)
                    r.member(obj, key, path);
            };
            const auto intIn = [&](const JsonValue& obj, std::string_view key, const std::string& path,
                                   std::int32_t lo, std::int32_t hi) {
                if (!obj.find(key)) return std::int32_t(0); // exactKeys reported it
                const std::int32_t v = r.integer(obj, key, path);
                if (v < lo || v > hi)
                    r.fail(JsonReader::join(path, key),
                           "must be between " + std::to_string(lo) + " and " + std::to_string(hi));
                return v;
            };
            exactKeys(*bf, std::string(p), {"doc", "classes", "smoke"});
            if (const JsonValue* d = bf->find("doc"); d && d->kind != JsonValue::Kind::String)
                r.fail("building_fire.doc", "must be a string");
            constexpr std::array<std::pair<std::string_view, FireClass>, kFireClassCount> kClasses = {
                {{"shell", FireClass::Shell}, {"upper", FireClass::Upper}, {"whole", FireClass::Whole}}};
            if (const JsonValue* cl = bf->find("classes")) {
                const std::string cp = "building_fire.classes";
                if (cl->kind != JsonValue::Kind::Object) {
                    r.fail(cp, "must be an object");
                } else {
                    exactKeys(*cl, cp, {"shell", "upper", "whole"});
                    for (const auto& [name, fc] : kClasses) {
                        const JsonValue* row = cl->find(name);
                        if (!row) continue;
                        const std::string rp = JsonReader::join(cp, name);
                        if (row->kind != JsonValue::Kind::Object) {
                            r.fail(rp, "must be an object");
                            continue;
                        }
                        exactKeys(
                            *row, rp,
                            {"ignite_points", "untenable_s", "fall_s", "burn_s", "burnt_state", "spread_m"});
                        FireClassRule& k = f.classes[static_cast<std::size_t>(fc) - 1];
                        k.ignitePoints = intIn(*row, "ignite_points", rp, 1, 10000);
                        k.untenableS = intIn(*row, "untenable_s", rp, 1, 3600);
                        k.fallS = intIn(*row, "fall_s", rp, 1, 3600);
                        k.burnS = intIn(*row, "burn_s", rp, 1, 3600);
                        k.burntState = intIn(*row, "burnt_state", rp, 2, 4);
                        if (row->find("spread_m")) {
                            k.spreadM = r.number(*row, "spread_m", rp);
                            if (!(k.spreadM >= 0 && k.spreadM <= 50))
                                r.fail(rp + ".spread_m", "must be between 0 and 50");
                        }
                        if (row->find("untenable_s") && row->find("fall_s") && k.untenableS >= k.fallS)
                            r.fail(rp + ".untenable_s", "must be less than fall_s");
                        if (row->find("fall_s") && row->find("burn_s") && k.fallS >= k.burnS)
                            r.fail(rp + ".fall_s", "must be less than burn_s");
                    }
                }
            }
            if (const JsonValue* sm = bf->find("smoke")) {
                const std::string sp = "building_fire.smoke";
                if (sm->kind != JsonValue::Kind::Object) {
                    r.fail(sp, "must be an object");
                } else {
                    exactKeys(*sm, sp, {"margin_m", "build_s", "fade_s"});
                    f.smokeMarginM = intIn(*sm, "margin_m", sp, 0, 40);
                    if (f.smokeMarginM % 2 != 0) r.fail(sp + ".margin_m", "must be even (whole cells)");
                    f.smokeBuildS = intIn(*sm, "build_s", sp, 1, 600);
                    f.smokeFadeS = intIn(*sm, "fade_s", sp, 1, 600);
                    // 9: the cloud grows and fades within the shortest fire.
                    if (const JsonValue* cl = bf->find("classes"); cl && cl->kind == JsonValue::Kind::Object)
                        for (const auto& [name, fc] : kClasses)
                            if (const JsonValue* row = cl->find(name);
                                row && row->kind == JsonValue::Kind::Object && row->find("burn_s") &&
                                std::int64_t(f.smokeBuildS) + f.smokeFadeS >
                                    f.classes[static_cast<std::size_t>(fc) - 1].burnS)
                                r.fail(sp, "build_s + fade_s must be at most building_fire.classes." +
                                               std::string(name) + ".burn_s");
                }
            }
        }
    }
    // destruction (#612): after he and breach, whose weapon ids splash_cells keys must be.
    if (const JsonValue* ds = doc->find("destruction")) parseDestruction(*ds, r, c);
    if (const JsonValue* d2 = doc->find("destruction_v2")) parseDestructionV2(*d2, r, c); // #848
    if (const JsonValue* hs = doc->find("height_sight")) parseHeightSight(*hs, r, c);     // #1323
    if (const JsonValue* hk = doc->find("hulks")) parseHulks(*hk, r, c);                  // #1335
    if (const JsonValue* cu = doc->find("cover_use")) parseCoverUse(*cu, r, c);           // #1364
    if (!r.ok()) return;
    // wrecks.md 5.1: a burning hulk cell reads the block's row, for sight and cover here and for movement in
    // the loaded terrain rules (every World copy of them carries it). Without the block both stay at their
    // defaults: no cell ever holds the feature.
    if (c.hulks.present) {
        c.features[static_cast<std::size_t>(Feature::BurningHulk)] = c.hulks.burningSight;
        out.tables.terrain.featureMultiplier[static_cast<std::size_t>(Feature::BurningHulk)] =
            c.hulks.burningMult;
    }
    out.tables.combat = c;
}

void parsePropsJson(std::string_view text, std::string_view file, DataLoadResult& out) {
    std::string syntax;
    const auto doc = parseJson(text, syntax);
    if (!doc) {
        out.errors.push_back(std::string(file) + ": invalid JSON at " + syntax);
        return;
    }
    if (doc->kind != JsonValue::Kind::Object) {
        out.errors.push_back(std::string(file) + ": top level must be an object");
        return;
    }
    JsonReader r(file, out.errors);
    // Exactly the keys the design names (props.md 2.2): a typo must fail, not silently drop a number.
    const auto exactKeys = [&](const JsonValue& obj, std::string_view path,
                               std::initializer_list<std::string_view> keys) {
        for (const auto& member : obj.members)
            if (std::find(keys.begin(), keys.end(), member.first) == keys.end())
                r.fail(path.empty() ? "(top level)" : path, "unknown key '" + member.first + "'");
        for (const std::string_view key : keys)
            r.member(obj, key, path);
    };
    exactKeys(*doc, "", {"version", "doc", "max_cells", "props"});
    if (const JsonValue* v = doc->find("version");
        v && !(v->kind == JsonValue::Kind::Number && v->text == "1"))
        r.fail("version", "must be 1");
    if (const JsonValue* v = doc->find("doc"); v && v->kind != JsonValue::Kind::String)
        r.fail("doc", "must be a string");
    // Schema range 1..16: the loader's per-prop cell budget, so it must be positive.
    const std::int32_t maxCells = doc->find("max_cells") ? r.integer(*doc, "max_cells", "") : 0;
    if (doc->find("max_cells") && (maxCells < 1 || maxCells > 16))
        r.fail("max_cells", "must be between 1 and 16");

    struct Row {
        FeatureSight sight;
        std::array<Scalar, kMobilityCount> mult{};
        Scalar heightM = 0;
    };
    std::array<Row, kFeatureCount> rows{};
    if (doc->find("props"))
        r.table(*doc, "props", kPropTypes, [&](const JsonValue& row, const std::string& path, Feature f) {
            exactKeys(row, path,
                      {"shape", "what", "cover", "concealment", "opacity", "peek", "mult_foot",
                       "mult_wheeled", "mult_tracked", "height_m"});
            // The sim places fences as lines and every other type as polygons (props.md 2): the data must
            // agree.
            const std::string_view shape = f == Feature::Fence ? "line" : "polygon";
            if (const JsonValue* s = row.find("shape");
                s && !(s->kind == JsonValue::Kind::String && s->text == shape))
                r.fail(JsonReader::join(path, "shape"), "must be \"" + std::string(shape) + "\"");
            if (const JsonValue* w = row.find("what"); w && w->kind != JsonValue::Kind::String)
                r.fail(JsonReader::join(path, "what"), "must be a string");
            Row& e = rows[static_cast<std::size_t>(f)];
            e.sight.cover = r.oneOf(row, "cover", path, kCoverClasses);
            e.sight.concealment = r.number(row, "concealment", path);
            e.sight.opacity = r.number(row, "opacity", path);
            e.sight.peek = r.boolean(row, "peek", path);
            for (const auto& [mobility, m] : kMobilities)
                e.mult[static_cast<std::size_t>(m)] = r.number(row, "mult_" + std::string(mobility), path);
            e.heightM = r.number(row, "height_m", path);
        });
    // The sight rows extend combat_rules.json -> features, and parseCombatRulesJson replaces that whole
    // table: loaded the other way round, the prop rows would silently vanish, so the order is enforced.
    if (!out.tables.combat)
        r.fail("(top level)", "load combat_rules.json first (props.json adds rows to its feature table)");
    if (!r.ok()) return;

    for (const auto& [name, f] : kPropTypes) {
        const Row& e = rows[static_cast<std::size_t>(f)];
        out.tables.terrain.featureMultiplier[static_cast<std::size_t>(f)] = e.mult;
        out.tables.featureHeightM[static_cast<std::size_t>(f)] = e.heightM;
        out.tables.combat->features[static_cast<std::size_t>(f)] = e.sight;
    }
    out.tables.terrain.propMaxCells = static_cast<std::uint32_t>(maxCells);
}

// destruction (#612, 3.2): a matrix row for every weapon that is not surface-to-air, and none for an id the
// weapons table does not have.
void checkDestructionMatrix(std::string_view fileLabel, DataLoadResult& out) {
    if (!out.tables.combat || !out.tables.combat->destruction.enabled) return;
    const DestructionRules& d = out.tables.combat->destruction;
    for (const WeaponDef& w : out.tables.weapons) {
        if (w.kind == WeaponKind::SurfaceToAir) continue;
        const bool has =
            std::any_of(d.matrix.begin(), d.matrix.end(), [&](const auto& row) { return row.first == w.id; });
        if (!has)
            out.errors.push_back(std::string(fileLabel) + ": destruction.matrix." + w.id +
                                 ": missing (a row for every weapons.csv id that is not surface-to-air)");
    }
    for (const auto& row : d.matrix)
        if (!out.tables.weaponIndex(row.first))
            out.errors.push_back(std::string(fileLabel) + ": destruction.matrix." + row.first +
                                 ": is not a weapons.csv id");
}

// destruction_v2 (#848): the checks that need other tables. The grenade weapon is not in weapons.csv until
// the grenade issue (#850) adds it, so it is checked when it is there (kind he); ram classes must be unit
// classes that some unit of units.csv has; crater_cm names ground states of `destruction`; ruts.terrain_pct
// names terrain classes.
void checkDestructionV2(std::string_view fileLabel, DataLoadResult& out) {
    if (!out.tables.combat || !out.tables.combat->destructionV2.enabled) return;
    const DestructionV2Rules& v = out.tables.combat->destructionV2;
    const std::string label(fileLabel);
    if (const auto w = out.tables.weaponIndex(v.grenade.weapon);
        w && out.tables.weapons[*w].kind != WeaponKind::HighExplosive)
        out.errors.push_back(label + ": destruction_v2.grenade.weapon: '" + v.grenade.weapon +
                             "' is not of kind he");
    for (const UnitClass u : v.ram.classes)
        if (std::none_of(out.tables.units.begin(), out.tables.units.end(),
                         [&](const UnitDef& d) { return d.unitClass == u; }))
            out.errors.push_back(label + ": destruction_v2.ram.classes: no unit of that class in units.csv");
    if (const DestructionRules& d = out.tables.combat->destruction; d.enabled) {
        const auto& ground = d.cls(DestructionClass::Ground).states;
        for (const auto& [id, cm] : v.craterCm)
            if (std::none_of(ground.begin() + (ground.empty() ? 0 : 1), ground.end(),
                             [&](const DestructionState& st) { return st.id == id; }))
                out.errors.push_back(label + ": destruction_v2.ground.crater_cm." + id +
                                     ": is not a ground state of destruction.classes.ground");
    }
    for (const auto& [id, pct] : v.rutTerrainPct)
        if (std::none_of(std::begin(kTerrainClasses), std::end(kTerrainClasses),
                         [&](const auto& e) { return e.first == id; }))
            out.errors.push_back(label + ": destruction_v2.ruts.terrain_pct." + id +
                                 ": is not a terrain class");
}

std::optional<std::uint32_t> ConstructionRules::wallIndex(std::string_view id) const {
    for (std::uint32_t i = 0; i < walls.size(); ++i)
        if (walls[i].id == id) return i;
    return std::nullopt;
}

namespace {
std::optional<std::uint32_t> partIndex(const std::vector<PartRule>& parts, std::string_view id) {
    for (std::uint32_t i = 0; i < parts.size(); ++i)
        if (parts[i].id == id) return i;
    return std::nullopt;
}
} // namespace

std::optional<std::uint32_t> ConstructionRules::roofIndex(std::string_view id) const {
    return partIndex(roofs, id);
}

std::optional<std::uint32_t> ConstructionRules::floorIndex(std::string_view id) const {
    return partIndex(floors, id);
}

FireClass ConstructionRules::fireClass(const ConstructionSpec& spec) const {
    const auto wallBurns = [&](std::uint32_t w) { return w < walls.size() && walls[w].burns; };
    if (wallBurns(wallAt(spec, aimHeightM))) return FireClass::Whole; // sw = wallAt(b, aim_height_m)
    if (spec.upperWalls && wallBurns(*spec.upperWalls)) return FireClass::Upper;
    if ((spec.roof && *spec.roof < roofs.size() && roofs[*spec.roof].burns) ||
        (spec.floors && *spec.floors < floors.size() && floors[*spec.floors].burns))
        return FireClass::Shell;
    return FireClass::None;
}

const ConstructionSpec* ConstructionRules::defaultFor(std::string_view kind) const {
    for (const auto& [k, spec] : defaults)
        if (k == kind) return &spec;
    return nullptr;
}

bool resolveConstruction(const ConstructionRules& rules, std::string_view kind, const MapConstruction* key,
                         ConstructionSpec& out, std::string& error) {
    if (!key) {
        const ConstructionSpec* d = rules.defaultFor(kind);
        if (!d) {
            error = "construction: no defaults entry for building kind '" + std::string(kind) + "'";
            return false;
        }
        out = *d;
        return true;
    }
    const auto wall = [&](const std::string& id, const char* field, std::uint32_t& index) {
        const auto w = rules.wallIndex(id);
        if (!w) {
            error =
                std::string("construction.") + field + ": '" + id + "' is not a wall of constructions.json";
            return false;
        }
        if (!rules.walls[*w].hasSim) {
            error = std::string("construction.") + field + ": wall '" + id + "' has no sim block";
            return false;
        }
        index = *w;
        return true;
    };
    if (!key->malformed.empty()) {
        error = key->malformed;
        return false;
    }
    ConstructionSpec spec;
    if (!wall(key->walls, "walls", spec.walls)) return false;
    if (key->upperWalls) {
        if (!key->upperFromM) {
            error = "construction.upper_walls: needs upper_from_m";
            return false;
        }
        std::uint32_t upper = 0;
        if (!wall(*key->upperWalls, "upper_walls", upper)) return false;
        spec.upperWalls = upper;
        spec.upperFromM = *key->upperFromM;
    } else if (key->upperFromM) {
        error = "construction.upper_from_m: needs upper_walls";
        return false;
    }
    // #1036 (building-fire.md 4): roof and floors, each a record of its own kind when given.
    if (key->roof) {
        spec.roof = rules.roofIndex(*key->roof);
        if (!spec.roof) {
            error = "construction.roof: '" + *key->roof + "' is not a roof of constructions.json";
            return false;
        }
    }
    if (key->floors) {
        spec.floors = rules.floorIndex(*key->floors);
        if (!spec.floors) {
            error =
                "construction.floors: '" + *key->floors + "' is not a floors record of constructions.json";
            return false;
        }
    }
    out = spec;
    return true;
}

// constructions.json (construction.md 3, #712). Only what the sim reads; the art's keys are the validator's.
void parseConstructionsJson(std::string_view text, std::string_view file, DataLoadResult& out) {
    std::string syntax;
    const auto doc = parseJson(text, syntax);
    if (!doc) {
        out.errors.push_back(std::string(file) + ": invalid JSON at " + syntax);
        return;
    }
    if (doc->kind != JsonValue::Kind::Object) {
        out.errors.push_back(std::string(file) + ": top level must be an object");
        return;
    }
    const std::size_t errorsBefore = out.errors.size();
    JsonReader r(file, out.errors);
    ConstructionRules rules;
    rules.aimHeightM = r.number(*doc, "aim_height_m", "");
    if (!(rules.aimHeightM > 0 && rules.aimHeightM <= 3))
        r.fail("aim_height_m", "must be above 0 and at most 3");
    // #1036 (building-fire.md 4): each material's `burns` (a boolean; absent reads false, the schema requires
    // it), then whether the `structure` of each wall, roof and floors record burns. A `structure` that is not
    // a material is an error naming the record.
    std::vector<std::pair<std::string, bool>> materials;
    if (const JsonValue* mats = doc->find("materials")) {
        if (mats->kind != JsonValue::Kind::Object) {
            r.fail("materials", "must be an object");
        } else {
            for (const auto& [id, m] : mats->members) {
                bool burns = false;
                if (m.kind == JsonValue::Kind::Object && m.find("burns"))
                    burns = r.boolean(m, "burns", JsonReader::join("materials", id));
                materials.emplace_back(id, burns);
            }
        }
    }
    const auto structureBurns = [&](const JsonValue& record, const std::string& path) {
        const JsonValue* s = record.find("structure");
        if (!s) return false;
        if (s->kind == JsonValue::Kind::String)
            for (const auto& [id, burns] : materials)
                if (id == s->text) return burns;
        r.fail(JsonReader::join(path, "structure"),
               (s->kind == JsonValue::Kind::String ? "'" + s->text + "' is not a material"
                                                   : "must be a material id"));
        return false;
    };
    for (const auto& [key, parts] :
         {std::pair<std::string_view, std::vector<PartRule>*>{"roofs", &rules.roofs},
          std::pair<std::string_view, std::vector<PartRule>*>{"floors", &rules.floors}}) {
        const JsonValue* recs = doc->find(key);
        if (!recs) continue;
        if (recs->kind != JsonValue::Kind::Object) {
            r.fail(key, "must be an object");
            continue;
        }
        for (const auto& [id, rec] : recs->members) {
            const std::string path = JsonReader::join(key, id);
            if (rec.kind != JsonValue::Kind::Object) {
                r.fail(path, "must be an object");
                continue;
            }
            parts->push_back({id, structureBurns(rec, path)});
        }
    }
    if (const JsonValue* walls = r.object(*doc, "walls", "")) {
        for (const auto& [id, w] : walls->members) {
            const std::string path = JsonReader::join("walls", id);
            if (w.kind != JsonValue::Kind::Object) {
                r.fail(path, "must be an object");
                continue;
            }
            WallRule rule;
            rule.id = id;
            rule.burns = structureBurns(w, path); // #1036
            if (w.find("thickness_cm")) {
                rule.thicknessCm = r.integer(w, "thickness_cm", path);
                if (rule.thicknessCm < 1 || rule.thicknessCm > 200)
                    r.fail(JsonReader::join(path, "thickness_cm"), "must be between 1 and 200");
            }
            if (const JsonValue* sim = w.find("sim")) {
                const std::string sp = JsonReader::join(path, "sim");
                if (sim->kind != JsonValue::Kind::Object) {
                    r.fail(sp, "must be an object");
                } else {
                    rule.hasSim = true;
                    rule.blockChance = r.number(*sim, "block_chance", sp);
                    if (!(rule.blockChance >= 0 && rule.blockChance <= 1))
                        r.fail(JsonReader::join(sp, "block_chance"), "must be between 0 and 1");
                    rule.stopsPen = r.integer(*sim, "stops_pen", sp);
                    if (rule.stopsPen < 0 || rule.stopsPen > 50)
                        r.fail(JsonReader::join(sp, "stops_pen"), "must be between 0 and 50");
                    if (const JsonValue* pct = r.object(*sim, "points_pct", sp)) {
                        const std::string pp = JsonReader::join(sp, "points_pct");
                        const std::pair<std::string_view, WallGroup> groups[] = {
                            {"bullet", WallGroup::Bullet},
                            {"shaped", WallGroup::Shaped},
                            {"blast", WallGroup::Blast},
                            {"charge", WallGroup::Charge}};
                        for (const auto& [name, g] : groups) {
                            const std::int32_t v = r.integer(*pct, name, pp);
                            if (v < 0 || v > 1000)
                                r.fail(JsonReader::join(pp, name), "must be between 0 and 1000");
                            rule.pointsPct[static_cast<std::size_t>(g)] = v;
                        }
                    }
                }
            }
            rules.walls.push_back(std::move(rule));
        }
    }
    // defaults: each building kind the data names, with walls (a wall with a sim block) and, together,
    // upper_walls and upper_from_m. A kind a map building needs and the table lacks is the map loader's
    // error.
    if (const JsonValue* defaults = r.object(*doc, "defaults", "")) {
        for (const auto& [kind, d] : defaults->members) {
            const std::string path = JsonReader::join("defaults", kind);
            if (d.kind != JsonValue::Kind::Object) {
                r.fail(path, "must be an object");
                continue;
            }
            MapConstruction key;
            if (const JsonValue* v = d.find("walls"); v && v->kind == JsonValue::Kind::String)
                key.walls = v->text;
            else
                r.fail(JsonReader::join(path, "walls"), "must be a wall id");
            if (const JsonValue* v = d.find("upper_walls")) {
                if (v->kind == JsonValue::Kind::String)
                    key.upperWalls = v->text;
                else
                    r.fail(JsonReader::join(path, "upper_walls"), "must be a wall id");
            }
            if (d.find("upper_from_m")) key.upperFromM = r.number(d, "upper_from_m", path);
            // #1036: roof and floors (each a record of its kind, checked by resolveConstruction).
            for (const auto& [name, field] :
                 {std::pair<std::string_view, std::optional<std::string>*>{"roof", &key.roof},
                  std::pair<std::string_view, std::optional<std::string>*>{"floors", &key.floors}})
                if (const JsonValue* v = d.find(name)) {
                    if (v->kind == JsonValue::Kind::String)
                        *field = v->text;
                    else
                        r.fail(JsonReader::join(path, name), "must be a record id");
                }
            ConstructionSpec spec;
            std::string why;
            if (!resolveConstruction(rules, kind, &key, spec, why)) {
                r.fail(path, why);
                continue;
            }
            rules.defaults.emplace_back(kind, spec);
        }
    }
    if (out.errors.size() == errorsBefore) out.tables.constructions = std::move(rules);
}

DataLoadResult loadDataDirectory(const std::filesystem::path& dir) {
    DataLoadResult out;
    std::string text;
    for (const auto& [name, parse] :
         {std::pair{"weapons.csv", &parseWeaponsCsv}, std::pair{"units.csv", &parseUnitsCsv},
          std::pair{"terrain.csv", &parseTerrainCsv}, std::pair{"features.csv", &parseFeaturesCsv},
          std::pair{"mobility.csv", &parseMobilityCsv}, std::pair{"formations.csv", &parseFormationsCsv},
          std::pair{"combat_rules.json", &parseCombatRulesJson},
          std::pair{"props.json", &parsePropsJson}}) { // after combat_rules.json: fills its feature rows
        if (!readFile(dir / name, text)) {
            out.errors.push_back((dir / name).generic_string() + ": cannot open file");
            continue;
        }
        parse(text, name, out);
    }
    // constructions.json (#712) is optional: without it every building plays as before (construction.md 5.5).
    if (std::error_code ec; std::filesystem::exists(dir / "constructions.json", ec)) {
        if (readFile(dir / "constructions.json", text))
            parseConstructionsJson(text, "constructions.json", out);
        else
            out.errors.push_back((dir / "constructions.json").generic_string() + ": cannot open file");
    }
    checkOpticsUnits("combat_rules.json", out);
    checkDestructionMatrix("combat_rules.json", out);
    checkDestructionV2("combat_rules.json", out);
    return out;
}

void checkOpticsUnits(std::string_view fileLabel, DataLoadResult& out) {
    if (!out.tables.combat) return;
    const CombatRules& c = *out.tables.combat;
    for (const OpticsUnit& u : c.optics.units) {
        const auto fail = [&](const std::string& message) {
            out.errors.push_back(std::string(fileLabel) + ": optics.units." + u.id + ": " + message);
        };
        const auto unit = out.tables.unitIndex(u.id);
        if (!unit)
            fail("is not a units.csv id");
        else if (c.classSight(out.tables.units[*unit].unitClass).air)
            fail("is an air unit (air units are outside ground spotting)");
    }
}

const AiLevel* AiRules::level(std::string_view name) const {
    if (name.empty()) name = defaultLevel;
    for (const auto& [id, lv] : levels)
        if (id == name) return &lv;
    return nullptr;
}

Scalar cosDegreesSeries(Scalar degrees) {
    const Scalar x = degrees * kRadiansPerDegree;
    const Scalar x2 = x * x;
    // Horner form of 1 - x^2/2! + x^4/4! - ... + x^12/12!: each factor divides by the next two integers.
    Scalar s = Scalar(1) - x2 / Scalar(132);
    s = Scalar(1) - x2 / Scalar(90) * s;
    s = Scalar(1) - x2 / Scalar(56) * s;
    s = Scalar(1) - x2 / Scalar(30) * s;
    s = Scalar(1) - x2 / Scalar(12) * s;
    return Scalar(1) - x2 / Scalar(2) * s;
}

std::uint64_t DataTables::contentHash() const {
    StateHasher h;
    h.add(static_cast<std::uint64_t>(weapons.size()));
    // Display names and referenceClass are left out on purpose: renaming a unit
    // (ADR-0008) must not invalidate replays. Everything the sim reads is in.
    for (const auto& w : weapons) {
        hashString(h, w.id);
        h.add(static_cast<std::uint8_t>(w.kind));
        h.add(w.rangeM);
        h.add(w.roundsPerMinute);
        h.add(w.accuracyShort);
        h.add(w.accuracyLong);
        h.add(w.suppression);
        h.add(w.kineticPen);
        h.add(w.hePen);
        h.add(w.damage);
    }
    h.add(static_cast<std::uint64_t>(units.size()));
    for (const auto& u : units) {
        hashString(h, u.id);
        hashString(h, u.faction);
        h.add(static_cast<std::uint8_t>(u.unitClass));
        h.add(static_cast<std::uint8_t>(u.role));
        h.add(u.size);
        h.add(u.hp);
        h.add(u.speedRoadKmh);
        h.add(u.speedOffroadKmh);
        // #97: 0..2 = Mobility, 3 = air.
        h.add(u.mobility ? static_cast<std::uint8_t>(*u.mobility) : std::uint8_t(kMobilityCount));
        for (auto a : u.armour)
            h.add(a);
        h.add(static_cast<std::uint64_t>(u.weapons.size()));
        for (auto wi : u.weapons)
            h.add(wi);
        h.add(u.cost);
    }
    for (const auto& row : terrain.multiplier)
        for (auto m : row)
            h.add(m);
    for (auto g : terrain.maxGradePct)
        h.add(g);
    for (auto t : terrain.tightCostMult) // #161 (vehicles.md 9.3)
        h.add(t);
    // #97, the cornering limit from #98 and the manoeuvre speed from #162 (maxSpeed is per unit, hashed above
    // as its speed).
    for (const ChassisParams& c : chassis)
        for (const Scalar x :
             {c.accel, c.decel, c.turnRate, c.minTurnRadius, c.pivotCos, c.maxLateralAccel, c.manoeuvreSpeed})
            h.add(x);
    // #90; featureHeightM is presentation only. Only the rows of the features a map file can hold: the
    // destruction rows' movement numbers (#612) are in the destruction block's own hash.
    // #1335: BurningHulk's row is hashed with the hulks block, so tables without it keep their hash.
    for (std::size_t f = 0; f < kFeatureCount; ++f)
        if (f != static_cast<std::size_t>(Feature::BurningHulk))
            for (auto m : terrain.featureMultiplier[f])
                h.add(m);
    h.add(terrain.propMaxCells); // #274 (props.json; the prop rows are in the two feature tables)
    // Tables without combat rules keep the hash they had before #83, so their replays stay valid.
    if (combat) {
        const CombatRules& c = *combat;
        h.add(c.peekCells);
        h.add(c.coverReachCells);
        h.add(c.spotEveryTicks);
        h.add(c.memoryS);
        h.add(c.fireRevealS);
        h.add(c.postureFiring);
        h.add(c.postureMoving);
        h.add(c.postureStationary);
        h.add(c.posturePinned);
        for (const auto& e : c.cover) {
            h.add(e.hitMult);
            h.add(e.blockChance);
            h.add(e.blockPen);
            h.add(e.suppMult);
            h.add(e.recoveryMult);
        }
        for (const auto& e : c.terrain) {
            h.add(static_cast<std::uint8_t>(e.cover));
            h.add(e.concealment);
            h.add(e.opacityPerM);
        }
        // The destruction slots are hashed with their block, BurningHulk's row with the hulks block (#1335).
        for (std::size_t f = 0; f < kFeatureCount; ++f) {
            if (f == static_cast<std::size_t>(Feature::BurningHulk)) continue;
            const FeatureSight& e = c.features[f];
            h.add(static_cast<std::uint8_t>(e.cover));
            h.add(e.concealment);
            h.add(e.opacity);
            h.add(static_cast<std::uint8_t>(e.peek));
        }
        for (const auto& e : c.classes) {
            h.add(static_cast<std::uint8_t>(e.air));
            h.add(e.spotRangeM);
            h.add(e.signature);
            h.add(static_cast<std::uint8_t>(e.suppressible));
            h.add(static_cast<std::uint8_t>(e.usesCover));
        }
        const SuppressionRules& s = c.suppression;
        for (Scalar v : {s.cap, s.nearMissRadiusM, s.nearMissFrac, s.casualtyPoints, s.casualtyRadiusM,
                         s.quietS, s.decayPerS, s.rallyS, s.rallyMult})
            h.add(v);
        for (const SuppressionStateRule* st : {&s.suppressed, &s.pinned})
            for (Scalar v : {st->enter, st->exit, st->accMult, st->cooldownMult, st->speedMult})
                h.add(v);
        for (Scalar v : {s.brokenEnterMean, s.brokenExitMean, s.fallbackM})
            h.add(v);
        for (const PaceRule& p : c.paces) { // #118
            h.add(p.speedMult);
            h.add(p.postureMult);
            h.add(static_cast<std::uint8_t>(p.fireOnMove));
            h.add(static_cast<std::uint8_t>(p.haltOnContact));
        }
        h.add(c.returnFireS);          // #119
        h.add(c.walkMps);              // #822
        h.add(c.takeCoverRadiusCells); // #173
        h.add(c.takeCoverGuessAheadM);
        h.add(c.takeCoverUnderFireRadiusCells); // #823
        h.add(c.takeCoverUnderFireGapS);
        // #149 (vehicles.md 8). cosF / cosR follow from the arcs, so the arcs alone are hashed. Every --data
        // reference hash moves with this block even where no vehicle fights (lead ruling, #149).
        const VehicleDamageRules& vd = c.vehicleDamage;
        h.add(static_cast<std::uint8_t>(vd.enabled));
        h.add(vd.frontHalfArcDeg);
        h.add(vd.rearHalfArcDeg);
        h.add(vd.penBand);
        h.add(static_cast<std::uint64_t>(vd.topAttackWeapons.size()));
        for (const auto& id : vd.topAttackWeapons)
            hashString(h, id);
        h.add(vd.shakeMinDamage);
        for (Scalar v : {vd.shakenDurationS, vd.shakenAccMult, vd.shakenCooldownMult})
            h.add(v);
        for (const auto& row : vd.outcomes)
            for (std::int32_t wgt : row)
                h.add(wgt);
        for (std::int32_t n : vd.crew)
            h.add(n);
        // #150 (vehicles.md 8.6): the World reads crew_units. Nothing at all for tables without entries.
        if (!vd.crewUnits.empty()) {
            h.add(static_cast<std::uint64_t>(vd.crewUnits.size()));
            for (const auto& [faction, unit] : vd.crewUnits) {
                hashString(h, faction);
                hashString(h, unit);
            }
        }
        const HeRules& he = c.he; // #186
        for (Scalar v : {he.deflectionRatio, he.reuseRadiusM, he.shortCrewCooldownMult, he.exposureMoving,
                         he.exposureHalted, he.exposurePinned})
            h.add(v);
        h.add(he.shortCrewMinCrew);
        for (Scalar v : he.coverExposure)
            h.add(v);
        h.add(static_cast<std::uint64_t>(he.notYet.size()));
        for (const auto& id : he.notYet)
            hashString(h, id);
        h.add(static_cast<std::uint64_t>(he.weapons.size()));
        for (const HeWeaponRule& w : he.weapons) {
            hashString(h, w.weapon);
            h.add(static_cast<std::uint8_t>(w.delivery));
            for (Scalar v : {w.minRangeM, w.setupS, w.tofBaseS, w.tofPerKmS, w.spreadFirstM, w.spreadFinalM,
                             w.spreadNearM, w.spreadFarM, w.innerM, w.outerM, w.suppRadiusM, w.vehicleHitM})
                h.add(v);
            h.add(w.adjustRounds);
            h.add(w.missionRounds);
        }
        const SmokeRules& sm = c.smoke; // #195
        h.add(sm.opacityPerM);
        h.add(sm.maxClouds);
        for (const SmokeSourceRule& e : sm.sources) {
            for (Scalar v : {e.throwRangeM, e.delayS, e.cooldownS, e.radiusM, e.buildS, e.lifeS, e.fadeS})
                h.add(v);
            h.add(static_cast<std::uint64_t>(e.offsetsM.size()));
            for (const Vec2& o : e.offsetsM) {
                h.add(o.x);
                h.add(o.y);
            }
        }
        for (const SmokeCarrier& e : sm.carriers) {
            h.add(static_cast<std::uint8_t>(e.source));
            h.add(e.charges);
        }
        h.add(static_cast<std::uint64_t>(sm.unitOverrides.size()));
        for (const auto& [id, e] : sm.unitOverrides) {
            hashString(h, id);
            h.add(static_cast<std::uint8_t>(e.source));
            h.add(e.charges);
        }
        h.add(static_cast<std::uint64_t>(sm.shells.size())); // #196
        for (const SmokeShellRule& e : sm.shells) {
            hashString(h, e.weapon);
            h.add(e.missionRounds);
            for (Scalar v : {e.radiusM, e.buildS, e.lifeS, e.fadeS})
                h.add(v);
        }
        // #938 (weather.md 8.2): only when the block is there, so data without it keeps its hash.
        if (!c.weather.presets.empty()) {
            h.add(static_cast<std::uint64_t>(c.weather.presets.size()));
            for (const WeatherPreset& w : c.weather.presets) {
                hashString(h, w.name);
                for (Scalar v : {w.sightM, w.smokeLifeMult, w.dustLifeMult})
                    h.add(v);
            }
        }
        // #939 (weather.md 8.2): only when the block is there, so data without it keeps its hash.
        if (const BlastDustRules& b = c.blastDust; b.present) {
            h.add(b.density);
            h.add(b.maxClouds);
            for (const bool v : b.noDust)
                h.add(static_cast<std::uint8_t>(v));
            h.add(static_cast<std::uint64_t>(b.weapons.size()));
            for (const BlastDustWeapon& e : b.weapons) {
                hashString(h, e.weapon);
                for (Scalar v : {e.radiusM, e.buildS, e.lifeS, e.fadeS})
                    h.add(v);
            }
        }
        // #1335 (wrecks.md 10): only when the block is there, so data without it keeps its hash; `enabled`
        // false is hashed too (it changes nothing in play but is a different file).
        if (const HulkRules& k = c.hulks; k.present) {
            h.add(static_cast<std::uint8_t>(k.enabled));
            h.add(static_cast<std::uint8_t>(k.immobilised));
            for (const HulkFootprint& f : k.footprint) {
                h.add(f.lengthM);
                h.add(f.widthM);
            }
            h.add(static_cast<std::uint8_t>(k.stopArmour ? *k.stopArmour : kArmourFacingCount));
            h.add(k.burnS);
            h.add(k.heatCells);
            h.add(static_cast<std::uint8_t>(k.burningSight.cover));
            h.add(k.burningSight.concealment);
            h.add(k.burningSight.opacity);
            h.add(static_cast<std::uint8_t>(k.burningSight.peek));
            for (const Scalar m : k.burningMult)
                h.add(m);
            h.add(k.smokeRadiusM);
            h.add(k.smokeBuildS);
            h.add(k.smokeFadeS);
        }
        // #1364 (formations.md 14.5): the whole block, and only when it is there, so data without it keeps
        // its hash.
        if (const CoverUseRules& u = c.coverUse; u.present) {
            for (const std::int32_t v :
                 {u.openPenaltyPct, u.nearCells, u.dashRadiusCells, u.dashBlockCells, u.dashGainMen})
                h.add(v);
            for (const Scalar v : {u.dashLightValue, u.dashMetresPerMan, u.dashForwardM, u.dashBackM,
                                   u.dashStandoffM, u.dashSettleS})
                h.add(v);
            h.add(static_cast<std::uint8_t>(u.runToCover));
        }
        const GarrisonRules& g = c.garrison; // #225 (buildings.md 2): the World reads it from S1
        h.add(g.floorHeightM);
        h.add(g.maxFloors);
        h.add(g.m2PerSoldier);
        h.add(g.maxCapacity);
        for (Scalar v : {g.doorRadiusM, g.doorIntervalS, g.reslotS, g.reslotHoldS, g.elevatedSpotMult,
                         g.cover.hitMult, g.cover.blockChance, g.cover.suppMult, g.cover.recoveryMult,
                         g.heExposureInside, g.heExposureOutside})
            h.add(v);
        h.add(g.cover.blockPen);
        // #295 (buildings.md 19.9): the World reads building_damage (the ruin sight row is in features
        // above).
        const BuildingDamageRules& bd = c.buildingDamage;
        h.add(bd.pointsPerCellFloor);
        h.add(static_cast<std::uint64_t>(bd.states.size()));
        for (const BuildingStateRule& e : bd.states) {
            for (std::int32_t v : {e.minPct, e.floorsLost, e.floorsCap, e.capacityPct, e.collapseSupp})
                h.add(v);
            h.add(e.collapseKill);
            h.add(static_cast<std::uint8_t>(e.cover.has_value()));
            if (e.cover) {
                for (Scalar v :
                     {e.cover->hitMult, e.cover->blockChance, e.cover->suppMult, e.cover->recoveryMult})
                    h.add(v);
                h.add(e.cover->blockPen);
            }
            h.add(static_cast<std::uint8_t>(e.heInside.has_value()));
            if (e.heInside) h.add(*e.heInside);
        }
        for (Scalar v : bd.ruinMult)
            h.add(v);
        // #400 (transport.md 11): the World reads transport and vehicle_damage.bail_survive. Every --data
        // reference hash moves with them.
        const TransportRules& tr = c.transport;
        h.add(static_cast<std::uint64_t>(tr.seats.size()));
        for (const auto& [id, n] : tr.seats) {
            hashString(h, id);
            h.add(n);
        }
        for (Scalar v : {tr.rampOffsetM, tr.boardRadiusM, tr.rampMaxSpeedMps, tr.rampS, tr.intervalS,
                         vd.bailSurviveKnockedOut, vd.bailSurviveBrewedUp})
            h.add(v);
        // #816 (combat.md 3.6): the World reads man_target. Nothing at all for tables without it, so they
        // hash exactly as they did before the block existed.
        if (const ManTargetRules& m = c.manTarget; m.enabled) {
            for (Scalar v : m.halfM)
                h.add(v);
            for (Scalar v : {m.moving, m.stationary, m.pinned})
                h.add(v);
        }
        // #1323 (height-sight.md 4): the World reads height_sight. Nothing at all for tables without it or
        // with it switched off, so they hash exactly as they did before the block existed.
        if (const HeightSightRules& hs = c.heightSight; hs.enabled) {
            for (Scalar v : {hs.standingM, hs.crouchedM, hs.proneM})
                h.add(v);
            for (const VehicleSightHeight& v : hs.classM) {
                h.add(v.sightM);
                h.add(v.hullM);
            }
            h.add(hs.aimPointM);
            h.add(hs.hullDownHitMult);
        }
        // #423 (combat.md 2.8 T-OPT-5): the optics entries, and nothing at all when no unit is listed, so
        // tables without entries hash exactly as they did before the block existed.
        if (!c.optics.units.empty()) {
            h.add(static_cast<std::uint64_t>(c.optics.units.size()));
            for (const OpticsUnit& u : c.optics.units) {
                hashString(h, u.id);
                h.add(u.spotRangeM);
                h.add(static_cast<std::uint8_t>(u.stationaryPosture.has_value()));
                if (u.stationaryPosture) h.add(*u.stationaryPosture);
            }
        }
        // #448 (engineers.md 12): the World reads the breach block. Nothing at all for tables without it, so
        // they hash exactly as they did before the block existed.
        if (const BreachRules& b = c.breach; b.enabled) {
            hashString(h, b.weapon);
            for (std::int32_t v : {b.charges, b.gapHalfCells})
                h.add(v);
            for (Scalar v : {b.reachM, b.placeS, b.fuseS, b.giveUpS, b.standoffM, b.innerM, b.outerM,
                             b.suppRadiusM, b.vehicleHitM})
                h.add(v);
        }
        // #384 (vehicles.md 10.5): the World reads the missiles block. The whole block is hashed now, the
        // two warning values of 10.6 (#385) included, so the data hash moves once. Nothing at all for tables
        // without it, so they hash exactly as they did before the block existed.
        if (const MissileRules& m = c.missiles; m.enabled) {
            h.add(static_cast<std::uint64_t>(m.weapons.size()));
            for (const MissileWeaponRule& w : m.weapons) {
                hashString(h, w.weapon);
                h.add(static_cast<std::uint8_t>(w.guidance));
                h.add(w.speedMps);
                h.add(w.minRangeM);
            }
            h.add(m.smokeLostFf);
            for (const bool listed : m.warningClasses)
                h.add(static_cast<std::uint8_t>(listed));
            h.add(m.warningReactS);
        }
        // #928 (arcs.md 2): the whole arcs block, every row (ids and numbers; the cosines and the per-tick
        // step derive from them), so the data hash moves once. Nothing for tables without it.
        if (const ArcRules& a = c.arcs; a.enabled) {
            h.add(static_cast<std::uint64_t>(a.turrets.size()));
            for (const TurretArc& t : a.turrets) {
                hashString(h, t.unit);
                h.add(t.traverseDegs);
            }
            h.add(static_cast<std::uint64_t>(a.teams.size()));
            for (const TeamArc& t : a.teams) {
                hashString(h, t.unit);
                h.add(static_cast<std::uint64_t>(t.weapons.size()));
                for (const std::string& w : t.weapons)
                    hashString(h, w);
                h.add(t.arcDeg);
                h.add(t.setupS);
                h.add(t.teardownS);
            }
            h.add(static_cast<std::uint64_t>(a.mortars.size()));
            for (const MortarArc& m : a.mortars) {
                hashString(h, m.weapon);
                h.add(m.layHalfDeg);
            }
            h.add(a.aiRefaceS);
        }
        // #836 (drills.md 2): the whole drills block, every sub-block, so the data hash moves once. Nothing
        // for tables without it.
        if (const DrillRules& d = c.drills; d.enabled) {
            for (const Scalar v : {d.reactFreshS, d.reactPauseS, d.boundLengthM, d.boundThreatS, d.boundMaxS,
                                   d.screenAheadM, d.screenFarM, d.screenOffsetM, d.casWoundedShare,
                                   d.casCrawlMps, d.casDragQuietS, d.casDragReachM, d.casDragMps})
                h.add(v);
            for (const std::int32_t v :
                 {d.boundMinMen, d.casCrawlRadiusCells, d.casDragRadiusCells, d.casMinFighters})
                h.add(v);
        }
        // #612 (destruction.md 13): the World reads the destruction block. Nothing at all for tables without
        // it, so they hash exactly as they did before the block existed.
        if (const DestructionRules& ds = c.destruction; ds.enabled) {
            for (const std::int32_t v : {ds.maxPoints, ds.flipPoints, ds.maxCellsDamaged, ds.faceHoledPoints,
                                         ds.holedState, ds.slotsUsed})
                h.add(v);
            for (const bool crushes : ds.crushMobility)
                h.add(static_cast<std::uint8_t>(crushes));
            h.add(static_cast<std::uint64_t>(ds.splash.size()));
            for (const auto& [id, k] : ds.splash) {
                hashString(h, id);
                h.add(k);
            }
            h.add(static_cast<std::uint64_t>(ds.matrix.size()));
            // The `tree` column and class (#617) are hashed only when the class is there, so tables without
            // them (hand-built, older data) hash exactly as they did before.
            const bool trees = ds.treeSnapped >= 0;
            for (const auto& [id, pts] : ds.matrix) {
                hashString(h, id);
                for (std::size_t ci = 0; ci < pts.size(); ++ci)
                    if (trees || ci != static_cast<std::size_t>(DestructionClass::Tree)) h.add(pts[ci]);
            }
            for (std::size_t k = 0; k < ds.classes.size(); ++k) {
                if (!trees && k == static_cast<std::size_t>(DestructionClass::Tree)) continue;
                const DestructionClassRules& cr = ds.classes[k];
                h.add(cr.flip);
                h.add(cr.crush);
                h.add(cr.crushHalfCells);
                h.add(static_cast<std::uint64_t>(cr.states.size()));
                for (const DestructionState& st : cr.states) {
                    hashString(h, st.id);
                    h.add(st.points);
                    h.add(static_cast<std::uint8_t>(st.timed));
                    h.add(st.lastsS);
                    h.add(st.then);
                    h.add(static_cast<std::uint8_t>(st.gone));
                    h.add(st.slot);
                    h.add(static_cast<std::uint8_t>(st.row.has_value()));
                    if (st.row) {
                        h.add(static_cast<std::uint8_t>(st.row->sight.cover));
                        h.add(st.row->sight.concealment);
                        h.add(st.row->sight.opacity);
                        h.add(static_cast<std::uint8_t>(st.row->sight.peek));
                        h.add(st.row->opacityPerM);
                        h.add(st.row->heightM);
                        for (const Scalar v : st.row->mult)
                            h.add(v);
                    }
                    h.add(static_cast<std::uint8_t>(st.overlay.has_value()));
                    if (st.overlay) {
                        h.add(static_cast<std::uint8_t>(st.overlay->cover));
                        h.add(st.overlay->concealment);
                        for (const Scalar v : st.overlay->mult)
                            h.add(v);
                    }
                }
            }
            for (std::size_t k = 0; k < kDestructionFeatureSlots; ++k)
                h.add(static_cast<std::uint8_t>(c.destructionLow[k]));
        }
        // #848 (destruction-v2.md 12): the parsed values of the destruction_v2 block, only when it is there.
        if (const DestructionV2Rules& v = c.destructionV2; v.enabled) {
            h.add(std::uint8_t{0xD2});
            for (const std::int32_t x :
                 {v.sectionHoledPoints, v.sectionBreachedPoints, v.sectionHoledState, v.sectionBreachedState,
                  v.breachSupp, v.roofHoledPoints, v.roofOpenPoints, v.collapsePct, v.collapseSupp})
                h.add(x);
            for (const Scalar x : {v.breachKill, v.breachDoorIntervalMult, v.roofIntactBurstMult,
                                   v.betweenMult, v.collapseKill})
                h.add(x);
            const DestructionV2Rules::Grenade& gr = v.grenade;
            hashString(h, gr.weapon);
            h.add(static_cast<std::uint64_t>(gr.carriers.size()));
            for (const UnitClass u : gr.carriers)
                h.add(static_cast<std::uint8_t>(u));
            h.add(gr.perSquad);
            h.add(gr.maxFloor);
            h.add(static_cast<std::uint64_t>(gr.inWindow.size()));
            for (const Scalar x : gr.inWindow)
                h.add(x);
            for (const Scalar x : {gr.minRangeM, gr.throwRangeM, gr.delayS, gr.cooldownS, gr.innerM,
                                   gr.outerM, gr.suppRadiusM, gr.roomExposure, gr.outOffsetM})
                h.add(x);
            h.add(static_cast<std::uint64_t>(v.ram.classes.size()));
            for (const UnitClass u : v.ram.classes)
                h.add(static_cast<std::uint8_t>(u));
            for (const std::int32_t x : {v.ram.maxWallCm, v.ram.points, v.ram.halfBays, v.ram.upperPct})
                h.add(x);
            h.add(v.ram.reachM);
            h.add(static_cast<std::uint64_t>(v.craterCm.size()));
            for (const auto& [id, cm] : v.craterCm) {
                hashString(h, id);
                h.add(cm);
            }
            h.add(v.spill.cm);
            h.add(static_cast<std::uint8_t>(v.spill.cover));
            for (const Scalar x :
                 {v.spill.concealment, v.spill.multFoot, v.spill.multWheeled, v.spill.multTracked})
                h.add(x);
            for (const std::int32_t x : {v.rutPassWheeled, v.rutPassTracked, v.rutMaxCells, v.wetnessDry,
                                         v.wetnessWet, v.wetnessFrozen})
                h.add(x);
            h.add(static_cast<std::uint64_t>(v.rutTerrainPct.size()));
            for (const auto& [id, pct] : v.rutTerrainPct) {
                hashString(h, id);
                h.add(pct);
            }
            h.add(static_cast<std::uint64_t>(v.rutStates.size()));
            for (const DestructionV2Rules::RutState& rs : v.rutStates) {
                hashString(h, rs.id);
                h.add(rs.points);
                h.add(rs.cm);
                for (const Scalar x : {rs.multFoot, rs.multWheeled, rs.multTracked})
                    h.add(x);
            }
        }
    }
    // #712 (construction.md 5.6): the rules numbers of constructions.json, only when the file is loaded, so
    // tables without it keep their hash. The art keys are not in.
    if (constructions) {
        const ConstructionRules& k = *constructions;
        h.add(k.aimHeightM);
        h.add(static_cast<std::uint64_t>(k.walls.size()));
        for (const WallRule& w : k.walls) {
            hashString(h, w.id);
            h.add(static_cast<std::uint8_t>(w.hasSim));
            h.add(w.blockChance);
            h.add(w.stopsPen);
            for (const std::int32_t v : w.pointsPct)
                h.add(v);
            // #849: the ram reads thickness_cm, so it counts when the destruction_v2 block is there (tables
            // without the block keep the hash they had).
            if (combat && combat->destructionV2.enabled) h.add(w.thicknessCm);
        }
        h.add(static_cast<std::uint64_t>(k.defaults.size()));
        for (const auto& [kind, spec] : k.defaults) {
            hashString(h, kind);
            h.add(spec.walls);
            h.add(static_cast<std::uint8_t>(spec.upperWalls.has_value()));
            if (spec.upperWalls) {
                h.add(*spec.upperWalls);
                h.add(spec.upperFromM);
            }
        }
    }
    // #1036 (building-fire.md 11): the building_fire block and what the fire classes are derived from (each
    // wall's, roof's and floors record's `burns`, each default's roof and floors), only when fire is on (the
    // block and constructions.json), so tables without either keep their hash.
    if (combat && combat->buildingFire.enabled && constructions) {
        const BuildingFireRules& f = combat->buildingFire;
        for (const FireClassRule& k : f.classes) {
            h.add(k.ignitePoints);
            h.add(k.untenableS);
            h.add(k.fallS);
            h.add(k.burnS);
            h.add(k.burntState);
            h.add(k.spreadM);
        }
        h.add(f.smokeMarginM);
        h.add(f.smokeBuildS);
        h.add(f.smokeFadeS);
        const ConstructionRules& k = *constructions;
        for (const WallRule& w : k.walls)
            h.add(static_cast<std::uint8_t>(w.burns));
        for (const std::vector<PartRule>* parts : {&k.roofs, &k.floors}) {
            h.add(static_cast<std::uint64_t>(parts->size()));
            for (const PartRule& p : *parts) {
                hashString(h, p.id);
                h.add(static_cast<std::uint8_t>(p.burns));
            }
        }
        for (const auto& [kind, spec] : k.defaults) {
            h.add(spec.roof.value_or(kNoWall));
            h.add(spec.floors.value_or(kNoWall));
        }
    }
    // #104: formations.csv, every value of the three rows. Nothing for tables without it (hand-built).
    if (formations)
        for (const auto& [name, f] : kFormationIds) {
            const FormationRow& r = formations->row(f);
            for (Scalar v : {r.sideSpacingM, r.backSpacingM, r.leadS, r.paceBandM, r.hurryFactor,
                             r.easeFactor, r.turnRateDegS, r.reslotDeg, r.jitterM})
                h.add(v);
            h.add(r.wideRanks);
        }
    return h.value();
}

} // namespace simcore
