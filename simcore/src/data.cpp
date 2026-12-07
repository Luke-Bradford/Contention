#include "simcore/data.h"

#include <algorithm>
#include <charconv>
#include <cmath>
#include <fstream>
#include <iterator>
#include <sstream>
#include <utility>

#include "simcore/hash.h"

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
                                             "role"};
constexpr std::string_view kTerrainColumns[] = {"class", "mult_foot", "mult_wheeled", "mult_tracked"};
constexpr std::string_view kMobilityColumns[] = {"id", "max_grade_pct"};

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
        if (!row.ok()) return;
        auto& done = seen[static_cast<std::size_t>(m)];
        if (done) {
            out.errors.push_back(at(file, lineNo) + "duplicate id '" + row.text(0) + "'");
            return;
        }
        done = true;
        out.tables.terrain.maxGradePct[static_cast<std::size_t>(m)] = grade;
    });
    checkComplete(seen, kMobilities, file, "id", out.errors);
}

DataLoadResult loadDataDirectory(const std::filesystem::path& dir) {
    DataLoadResult out;
    std::string text;
    for (const auto& [name, parse] :
         {std::pair{"weapons.csv", &parseWeaponsCsv}, std::pair{"units.csv", &parseUnitsCsv},
          std::pair{"terrain.csv", &parseTerrainCsv}, std::pair{"mobility.csv", &parseMobilityCsv}}) {
        if (!readFile(dir / name, text)) {
            out.errors.push_back((dir / name).generic_string() + ": cannot open file");
            continue;
        }
        parse(text, name, out);
    }
    return out;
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
    return h.value();
}

} // namespace simcore
