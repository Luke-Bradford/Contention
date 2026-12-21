#include "simcore/map.h"

#include <algorithm>
#include <charconv>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <sstream>

#include "simcore/json.h"
#include "simcore/world.h"

namespace simcore {
namespace {

// maps.md "Coordinates": size_m is a multiple of 64 (whole 32-cell chunks), at most 4096.
constexpr std::int64_t kMapSizeStepM = 64;
constexpr std::int64_t kMaxMapSizeM = 4096;
// Ranges from data/schema/map.schema.json that keep the loops and the 64-bit products bounded.
constexpr std::int64_t kMaxHalfWidthCells = 8;
constexpr std::int64_t kMinRidgeHalfWidthM = 2, kMaxRidgeHalfWidthM = 2048;
constexpr double kMaxRidgeHeightM = 200, kMaxBuildingHeightM = 60;
// Untrusted input caps (not in the schema): entries per array, points per shape, and a budget on the
// rasterisation work (cells tested x edges), so a hostile file fails fast instead of hanging the loader.
// Map 01 uses ~0.1% of the work budget.
constexpr std::size_t kMaxEntries = 4096;
constexpr std::size_t kMaxShapePoints = 1024;
constexpr std::int64_t kMaxRasterWork = std::int64_t(1) << 28;

constexpr std::string_view kBuildingKinds[] = {"house", "shop", "church", "barn", "shed"};

// Typed access to a parsed JSON document, collecting "file: path: message" errors instead of throwing.
class Reader {
  public:
    Reader(std::string_view file, std::vector<std::string>& errors) : file_(file), errors_(errors) {}

    void fail(const std::string& path, const std::string& message) {
        errors_.push_back(std::string(file_) + ": " + (path.empty() ? "(top level)" : path) + ": " + message);
    }

    static std::string join(const std::string& path, std::string_view key) {
        return path.empty() ? std::string(key) : path + "." + std::string(key);
    }
    static std::string index(const std::string& path, std::size_t i) {
        return path + "[" + std::to_string(i) + "]";
    }

    const JsonValue* member(const JsonValue& obj, std::string_view key, const std::string& path) {
        const JsonValue* v = obj.find(key);
        if (!v) fail(path, "missing '" + std::string(key) + "'");
        return v;
    }

    const JsonValue* array(const JsonValue& obj, std::string_view key, const std::string& path) {
        const JsonValue* v = member(obj, key, path);
        if (v && v->kind != JsonValue::Kind::Array) {
            fail(join(path, key), "must be an array");
            return nullptr;
        }
        return v;
    }

    // A top-level list of entries (terrain, relief, features, sides, forces), at most kMaxEntries long.
    const JsonValue* entries(const JsonValue& obj, std::string_view key) {
        const JsonValue* v = array(obj, key, "");
        if (v && v->items.size() > kMaxEntries) {
            fail(std::string(key), "has more than " + std::to_string(kMaxEntries) + " entries");
            return nullptr;
        }
        return v;
    }

    std::optional<std::string> string(const JsonValue& obj, std::string_view key, const std::string& path) {
        const JsonValue* v = member(obj, key, path);
        if (!v) return std::nullopt;
        if (v->kind != JsonValue::Kind::String) {
            fail(join(path, key), "must be a string");
            return std::nullopt;
        }
        return v->text;
    }

    // A whole number written as an integer literal (no fraction, no exponent: coordinates must be exact).
    std::optional<std::int64_t> integer(const JsonValue& v, const std::string& path) {
        std::int64_t out = 0;
        if (v.kind == JsonValue::Kind::Number) {
            const auto& t = v.text;
            const auto [p, ec] = std::from_chars(t.data(), t.data() + t.size(), out);
            if (ec == std::errc{} && p == t.data() + t.size()) return out;
        }
        fail(path, "must be an integer");
        return std::nullopt;
    }

    std::optional<std::int64_t> integer(const JsonValue& obj, std::string_view key, const std::string& path,
                                        std::int64_t lo, std::int64_t hi) {
        const JsonValue* v = member(obj, key, path);
        if (!v) return std::nullopt;
        const auto out = integer(*v, join(path, key));
        if (out && (*out < lo || *out > hi)) {
            fail(join(path, key), "must be between " + std::to_string(lo) + " and " + std::to_string(hi));
            return std::nullopt;
        }
        return out;
    }

    // A finite number in (0, hi].
    std::optional<double> positive(const JsonValue& obj, std::string_view key, const std::string& path,
                                   double hi) {
        const JsonValue* v = member(obj, key, path);
        if (!v) return std::nullopt;
        double out = 0;
        if (v->kind == JsonValue::Kind::Number) {
            const auto& t = v->text;
            const auto [p, ec] = std::from_chars(t.data(), t.data() + t.size(), out);
            if (ec == std::errc{} && p == t.data() + t.size() && std::isfinite(out) && out > 0 && out <= hi)
                return out;
        }
        fail(join(path, key), "must be a number above 0 and at most " + std::to_string(int(hi)));
        return std::nullopt;
    }

    // An array of at least `minPoints` [x, y] points with 0 <= x, y < limit.
    std::optional<std::vector<MapPoint>> points(const JsonValue& obj, std::string_view key,
                                                const std::string& path, std::size_t minPoints,
                                                std::int64_t limit) {
        const JsonValue* arr = array(obj, key, path);
        if (!arr) return std::nullopt;
        const std::string here = join(path, key);
        if (arr->items.size() > kMaxShapePoints) {
            fail(here, "has more than " + std::to_string(kMaxShapePoints) + " points");
            return std::nullopt;
        }
        if (arr->items.size() < minPoints) {
            fail(here, "needs at least " + std::to_string(minPoints) + " points");
            return std::nullopt;
        }
        std::vector<MapPoint> out;
        bool ok = true;
        for (std::size_t i = 0; i < arr->items.size(); ++i) {
            if (auto p = point(arr->items[i], index(here, i), limit))
                out.push_back(*p);
            else
                ok = false;
        }
        if (!ok) return std::nullopt;
        return out;
    }

    // One [x, y] point with 0 <= x, y < limit.
    std::optional<MapPoint> point(const JsonValue& p, const std::string& at, std::int64_t limit) {
        if (p.kind != JsonValue::Kind::Array || p.items.size() != 2) {
            fail(at, "must be an [x, y] pair");
            return std::nullopt;
        }
        const auto x = integer(p.items[0], at + "[0]"), y = integer(p.items[1], at + "[1]");
        if (!x || !y) return std::nullopt;
        if (*x < 0 || *y < 0 || *x >= limit || *y >= limit) {
            fail(at, "must lie in [0, " + std::to_string(limit) + ")");
            return std::nullopt;
        }
        return MapPoint{*x, *y};
    }

    // One [x, y] point in metres as numbers (decimals allowed) with 0 <= x, y < limit; double-precision,
    // narrowed to Scalar by the caller.
    std::optional<std::pair<double, double>> metrePoint(const JsonValue& p, const std::string& at,
                                                        std::int64_t limit) {
        if (p.kind != JsonValue::Kind::Array || p.items.size() != 2) {
            fail(at, "must be an [x, y] pair");
            return std::nullopt;
        }
        double v[2] = {0, 0};
        for (std::size_t k = 0; k < 2; ++k) {
            const JsonValue& c = p.items[k];
            bool ok = false;
            if (c.kind == JsonValue::Kind::Number) {
                const auto& t = c.text;
                const auto [ptr, ec] = std::from_chars(t.data(), t.data() + t.size(), v[k]);
                ok = ec == std::errc{} && ptr == t.data() + t.size() && std::isfinite(v[k]) && v[k] >= 0 &&
                     v[k] < double(limit);
            }
            if (!ok) {
                fail(at, "must lie in [0, " + std::to_string(limit) + ") as numbers");
                return std::nullopt;
            }
        }
        return std::pair<double, double>{v[0], v[1]};
    }

  private:
    std::string_view file_;
    std::vector<std::string>& errors_;
};

bool readFile(const std::filesystem::path& path, std::string& out) {
    std::ifstream in(path, std::ios::binary);
    if (!in) return false;
    std::ostringstream ss;
    ss << in.rdbuf();
    out = std::move(ss).str();
    return true;
}

// The top-level object of a JSON document with "version": 1, or nullopt with an error.
std::optional<JsonValue> parseDocument(std::string_view text, std::string_view file,
                                       std::vector<std::string>& errors) {
    std::string syntax;
    auto doc = parseJson(text, syntax);
    if (!doc) {
        errors.push_back(std::string(file) + ": invalid JSON at " + syntax);
        return std::nullopt;
    }
    if (doc->kind != JsonValue::Kind::Object) {
        errors.push_back(std::string(file) + ": top level must be an object");
        return std::nullopt;
    }
    const JsonValue* v = doc->find("version");
    if (!v || v->kind != JsonValue::Kind::Number || v->text != "1") {
        errors.push_back(std::string(file) + ": version: must be 1");
        return std::nullopt;
    }
    return doc;
}

struct TerrainEntry {
    TerrainClass cls = TerrainClass::Open;
    std::vector<MapPoint> polygon; // either this...
    std::vector<MapPoint> line;    // ...or this
    std::int64_t halfWidthCells = 0;
};

struct Ridge {
    std::vector<MapPoint> crest;
    double heightM = 0;
    std::int64_t halfWidthM = 0;
};

struct FeatureEntry {
    std::string id;
    std::string typeName; // as the file spells it, for error messages
    Feature type = Feature::None;
    std::vector<MapPoint> shape; // line for hedge/wall/fence, polygon for building and the polygon props
    std::size_t prop = SIZE_MAX; // index into LoadedMap::props, or SIZE_MAX
};

// props.md 2: the polygon prop types (fence is the line one).
bool isPolygonProp(Feature f) {
    return f == Feature::Vehicle || f == Feature::Shed || f == Feature::Pile || f == Feature::Bales;
}
bool isPolygonShape(Feature f) {
    return f == Feature::Building || isPolygonProp(f);
}

} // namespace

// Rule P (maps.md 1): is the point (px, py) inside the polygon? Even-odd, half-open, no division.
bool insidePolygon(const std::vector<MapPoint>& poly, std::int64_t px, std::int64_t py) {
    bool inside = false;
    const std::size_t n = poly.size();
    for (std::size_t i = 0; i < n; ++i) {
        const MapPoint a = poly[i], b = poly[(i + 1) % n];
        if ((a.y > py) != (b.y > py)) {
            const std::int64_t lhs = (px - a.x) * (b.y - a.y);
            const std::int64_t rhs = (py - a.y) * (b.x - a.x);
            if (b.y > a.y ? lhs < rhs : lhs > rhs) inside = !inside;
        }
    }
    return inside;
}

namespace {

// One feature per cell (combat.md "Map features", props.md 2.1 item 3):
// building > shed > vehicle > pile > bales > wall > hedge > fence. Hulk is never placed by a map.
int featurePriority(Feature f) {
    switch (f) {
    case Feature::Fence:
        return 1;
    case Feature::Hedge:
        return 2;
    case Feature::Wall:
        return 3;
    case Feature::Bales:
        return 4;
    case Feature::Pile:
        return 5;
    case Feature::Vehicle:
        return 6;
    case Feature::Shed:
        return 7;
    case Feature::Building:
        return 8;
    case Feature::None:
    case Feature::Hulk:
    case Feature::Ruin:        // never placed by a map: only a World's own grid holds it (#295)
    case Feature::BurningHulk: // likewise (#1335, wrecks.md 5.1)
        return 0;
    }
    return 0;
}

bool cutsGaps(TerrainClass t) {
    return t == TerrainClass::Road || t == TerrainClass::Track;
}

// Cells in the bounding box of `pts` grown by `marginM` metres (an upper bound on the cells a shape tests).
std::int64_t boxCells(const std::vector<MapPoint>& pts, std::int64_t marginM) {
    std::int64_t minX = pts[0].x, maxX = minX, minY = pts[0].y, maxY = minY;
    for (const MapPoint& p : pts) {
        minX = std::min(minX, p.x);
        maxX = std::max(maxX, p.x);
        minY = std::min(minY, p.y);
        maxY = std::max(maxY, p.y);
    }
    return ((maxX - minX + 2 * marginM) / 2 + 3) * ((maxY - minY + 2 * marginM) / 2 + 3);
}

// Upper bound on the cells the walk of a polyline visits (at most 3 per step, plus each start cell).
std::int64_t walkCells(const std::vector<MapPoint>& line) {
    std::int64_t n = 0;
    for (std::size_t i = 0; i + 1 < line.size(); ++i)
        n += 3 * (std::abs(line[i + 1].x / 2 - line[i].x / 2) + std::abs(line[i + 1].y / 2 - line[i].y / 2)) +
             1;
    return n;
}

} // namespace

// ---------------------------------------------------------------------------
// Rasterisation primitives

std::vector<CellXY> polygonCells(const std::vector<MapPoint>& polygon, std::uint32_t cells) {
    std::vector<CellXY> out;
    if (polygon.size() < 3 || cells == 0) return out;
    std::int64_t minX = polygon[0].x, maxX = minX, minY = polygon[0].y, maxY = minY;
    for (const MapPoint& p : polygon) {
        minX = std::min(minX, p.x);
        maxX = std::max(maxX, p.x);
        minY = std::min(minY, p.y);
        maxY = std::max(maxY, p.y);
    }
    // Every cell whose centre could be inside, one cell of margin each way (floor division of metres).
    const auto cellFloor = [](std::int64_t m) { return m >= 0 ? m / 2 : -((-m + 1) / 2); };
    const std::int64_t last = std::int64_t(cells) - 1;
    const std::int64_t x0 = std::max<std::int64_t>(0, cellFloor(minX) - 1);
    const std::int64_t x1 = std::min<std::int64_t>(last, cellFloor(maxX) + 1);
    const std::int64_t y0 = std::max<std::int64_t>(0, cellFloor(minY) - 1);
    const std::int64_t y1 = std::min<std::int64_t>(last, cellFloor(maxY) + 1);
    for (std::int64_t y = y0; y <= y1; ++y)
        for (std::int64_t x = x0; x <= x1; ++x)
            if (insidePolygon(polygon, 2 * x + 1, 2 * y + 1))
                out.push_back({static_cast<std::int32_t>(x), static_cast<std::int32_t>(y)});
    return out;
}

std::vector<CellXY> lineCells(const std::vector<MapPoint>& line) {
    std::vector<CellXY> out;
    for (std::size_t i = 0; i + 1 < line.size(); ++i) {
        const CellXY a{static_cast<std::int32_t>(line[i].x / 2), static_cast<std::int32_t>(line[i].y / 2)};
        const CellXY b{static_cast<std::int32_t>(line[i + 1].x / 2),
                       static_cast<std::int32_t>(line[i + 1].y / 2)};
        out.push_back(a); // the walk itself starts after a
        walkRay(a, b, [&](CellXY c) {
            out.push_back(c);
            return true;
        });
    }
    return out;
}

double ridgeHeightAt(const std::vector<MapPoint>& crest, double heightM, std::int64_t halfWidthM,
                     std::uint32_t x, std::uint32_t y) {
    const std::int64_t px = 2 * std::int64_t(x) + 1, py = 2 * std::int64_t(y) + 1;
    const std::int64_t w2 = halfWidthM * halfWidthM;
    double best = 0;
    for (std::size_t i = 0; i + 1 < crest.size(); ++i) {
        const MapPoint a = crest[i], b = crest[i + 1];
        const std::int64_t dx = b.x - a.x, dy = b.y - a.y;
        const std::int64_t vx = px - a.x, vy = py - a.y;
        const std::int64_t l2 = dx * dx + dy * dy, t = vx * dx + vy * dy;
        std::int64_t num = 0, den = 1;
        if (l2 == 0 || t <= 0) {
            num = vx * vx + vy * vy; // nearest point is A
        } else if (t >= l2) {
            const std::int64_t ux = px - b.x, uy = py - b.y;
            num = ux * ux + uy * uy; // nearest point is B
        } else {
            num = (vx * vx + vy * vy) * l2 - t * t; // = d^2 x L2, exact
            den = l2;
        }
        if (num < w2 * den) {
            // maps.md 2: exact integers to double, one multiply and one divide, left to right as written.
            const double h = heightM * double(w2 * den - num) / double(w2 * den);
            best = std::max(best, h);
        }
    }
    return best;
}

// ---------------------------------------------------------------------------
// Maps

namespace {
// #712 (construction.md 4, 5.5): a building's `construction` key. Read as written (ids and the course height;
// the art keys are ignored). A key that is not well formed is kept with the first thing wrong in
// MapConstruction::malformed, so a World given the constructions table later refuses the map instead of
// quietly reading defaults[kind]. With the table here each building is resolved and a failure is an error
// naming the building and the key; without it nothing is checked.
void readConstruction(Reader& r, const JsonValue& entry, const std::string& path, MapBuilding& b,
                      const ConstructionRules* constructions) {
    if (const JsonValue* c = entry.find("construction")) {
        MapConstruction k;
        const auto bad = [&](std::string_view key, const std::string& message) {
            if (k.malformed.empty())
                k.malformed =
                    (key.empty() ? std::string("construction") : "construction." + std::string(key)) + ": " +
                    message;
        };
        const auto id = [&](std::string_view key) -> std::optional<std::string> {
            const JsonValue* v = c->find(key);
            if (!v) return std::nullopt;
            if (v->kind != JsonValue::Kind::String) {
                bad(key, "must be a string");
                return std::nullopt;
            }
            return v->text;
        };
        if (c->kind != JsonValue::Kind::Object) {
            bad("", "must be an object");
        } else {
            if (auto w = id("walls"))
                k.walls = *w;
            else if (!c->find("walls"))
                bad("walls", "is missing");
            k.upperWalls = id("upper_walls");
            k.roof = id("roof");     // #1036 (building-fire.md 4)
            k.floors = id("floors"); // #1036
            if (const JsonValue* v = c->find("upper_from_m")) {
                double d = 0;
                const auto [p, ec] = std::from_chars(v->text.data(), v->text.data() + v->text.size(), d);
                if (v->kind == JsonValue::Kind::Number && ec == std::errc{} &&
                    p == v->text.data() + v->text.size() && std::isfinite(d) && d > 0 && d <= 30)
                    k.upperFromM = Scalar(d);
                else
                    bad("upper_from_m", "must be a number above 0 and at most 30");
            }
        }
        b.construction = std::move(k);
    }
    if (!constructions) return;
    ConstructionSpec spec;
    std::string why;
    if (!resolveConstruction(*constructions, b.kind, b.construction ? &*b.construction : nullptr, spec,
                             why)) {
        // `why` is "construction[.key]: message": the key part goes after the building's path.
        const auto colon = why.find(": ");
        const std::string where = colon == std::string::npos ? "construction" : why.substr(0, colon);
        const std::string message = colon == std::string::npos ? why : why.substr(colon + 2);
        r.fail(Reader::join(path, where), "building '" + b.id + "': " + message);
    }
}
} // namespace

MapLoadResult parseMapJson(std::string_view text, std::string_view file, const TerrainRules& rules,
                           const DestructionRules* destruction, const ConstructionRules* constructions) {
    MapLoadResult out;
    const auto doc = parseDocument(text, file, out.errors);
    if (!doc) return out;
    Reader r(file, out.errors);

    LoadedMap map;
    if (auto v = r.string(*doc, "id", "")) map.id = *v;
    if (auto v = r.string(*doc, "name", "")) map.name = *v;
    const auto size = r.integer(*doc, "size_m", "", kMapSizeStepM, kMaxMapSizeM);
    if (size && *size % kMapSizeStepM != 0) r.fail("size_m", "must be a multiple of 64");
    // Without a valid size no point can be checked: stop here.
    if (!out.errors.empty()) return out;
    map.sizeM = static_cast<std::uint32_t>(*size);
    const std::int64_t limit = *size;

    std::optional<TerrainClass> defaultTerrain;
    if (auto v = r.string(*doc, "default_terrain", "")) {
        defaultTerrain = terrainClassFromName(*v);
        if (!defaultTerrain) r.fail("default_terrain", "unknown terrain class '" + *v + "'");
    }

    std::vector<TerrainEntry> terrain;
    if (const JsonValue* arr = r.entries(*doc, "terrain")) {
        for (std::size_t i = 0; i < arr->items.size(); ++i) {
            const JsonValue& e = arr->items[i];
            const std::string path = Reader::index("terrain", i);
            if (e.kind != JsonValue::Kind::Object) {
                r.fail(path, "must be an object");
                continue;
            }
            TerrainEntry t;
            r.string(e, "id", path);
            if (auto v = r.string(e, "class", path)) {
                if (const auto c = terrainClassFromName(*v))
                    t.cls = *c;
                else
                    r.fail(Reader::join(path, "class"), "unknown terrain class '" + *v + "'");
            }
            const bool hasPolygon = e.find("polygon") != nullptr, hasLine = e.find("line") != nullptr;
            if (hasPolygon == hasLine) {
                r.fail(path, "needs exactly one of 'polygon' or 'line'");
                continue;
            }
            if (hasPolygon) {
                if (auto p = r.points(e, "polygon", path, 3, limit)) t.polygon = std::move(*p);
            } else {
                if (auto p = r.points(e, "line", path, 2, limit)) t.line = std::move(*p);
                if (auto w = r.integer(e, "half_width_cells", path, 0, kMaxHalfWidthCells))
                    t.halfWidthCells = *w;
            }
            terrain.push_back(std::move(t));
        }
    }

    std::vector<Ridge> ridges;
    if (const JsonValue* arr = r.entries(*doc, "relief")) {
        for (std::size_t i = 0; i < arr->items.size(); ++i) {
            const JsonValue& e = arr->items[i];
            const std::string path = Reader::index("relief", i);
            if (e.kind != JsonValue::Kind::Object) {
                r.fail(path, "must be an object");
                continue;
            }
            Ridge g;
            r.string(e, "id", path);
            if (auto p = r.points(e, "crest", path, 2, limit)) g.crest = std::move(*p);
            if (auto h = r.positive(e, "height_m", path, kMaxRidgeHeightM)) g.heightM = *h;
            if (auto w = r.integer(e, "half_width_m", path, kMinRidgeHalfWidthM, kMaxRidgeHalfWidthM))
                g.halfWidthM = *w;
            ridges.push_back(std::move(g));
        }
    }

    std::vector<FeatureEntry> features;
    if (const JsonValue* arr = r.entries(*doc, "features")) {
        for (std::size_t i = 0; i < arr->items.size(); ++i) {
            const JsonValue& e = arr->items[i];
            const std::string path = Reader::index("features", i);
            if (e.kind != JsonValue::Kind::Object) {
                r.fail(path, "must be an object");
                continue;
            }
            FeatureEntry f;
            if (auto v = r.string(e, "id", path)) f.id = *v;
            const auto type = r.string(e, "type", path);
            if (!type) continue;
            f.typeName = *type;
            f.type = featureFromName(*type).value_or(Feature::None);
            if (isPolygonProp(f.type) || f.type == Feature::Fence) {
                // props.md 2: polygon types with `polygon`, fence with `line`, both with `asset`.
                const bool line = f.type == Feature::Fence;
                const std::string_view want = line ? "line" : "polygon", other = line ? "polygon" : "line";
                if (e.find(other)) {
                    r.fail(path, f.typeName + " '" + f.id + "' needs a '" + std::string(want) + "', not a '" +
                                     std::string(other) + "'");
                    continue;
                }
                if (auto p = r.points(e, want, path, line ? 2 : 3, limit)) f.shape = std::move(*p);
                MapProp prop;
                prop.id = f.id;
                prop.type = f.type;
                if (auto a = r.string(e, "asset", path)) {
                    if (a->empty()) r.fail(Reader::join(path, "asset"), "must not be empty");
                    prop.asset = *a;
                }
                // destruction.md 4.1 (#612): the optional starting state. With the destruction rules at hand
                // it must be a state of the prop's type without lasts_s (a timed state needs the tick it
                // began).
                if (e.find("state")) {
                    if (const auto st = r.string(e, "state", path)) {
                        prop.state = *st;
                        if (f.type == Feature::Fence) {
                            r.fail(Reader::join(path, "state"), "a fence has no starting state");
                        } else if (destruction && destruction->enabled) {
                            const DestructionClassRules& cr = destruction->cls(destructionClassOf(f.type));
                            const auto it =
                                std::find_if(cr.states.begin(), cr.states.end(),
                                             [&](const DestructionState& d) { return d.id == *st; });
                            if (it == cr.states.end())
                                r.fail(Reader::join(path, "state"),
                                       f.typeName + " '" + f.id + "' has no state '" + *st + "'");
                            else if (it->timed)
                                r.fail(Reader::join(path, "state"),
                                       f.typeName + " '" + f.id + "': state '" + *st +
                                           "' lasts a time and cannot be a starting state");
                        }
                    }
                }
                f.prop = map.props.size();
                map.props.push_back(std::move(prop));
            } else if (f.type == Feature::Hedge || f.type == Feature::Wall) {
                if (auto p = r.points(e, "line", path, 2, limit)) f.shape = std::move(*p);
            } else if (f.type == Feature::Building) {
                if (auto p = r.points(e, "polygon", path, 3, limit)) f.shape = std::move(*p);
                MapBuilding b;
                b.id = f.id;
                if (auto h = r.positive(e, "height_m", path, kMaxBuildingHeightM)) b.heightM = Scalar(*h);
                if (auto k = r.string(e, "kind", path)) {
                    if (std::find(std::begin(kBuildingKinds), std::end(kBuildingKinds), *k) ==
                        std::end(kBuildingKinds))
                        r.fail(Reader::join(path, "kind"), "unknown building kind '" + *k + "'");
                    b.kind = *k;
                }
                b.polygon = f.shape;
                readConstruction(r, e, path, b, constructions);
                map.buildings.push_back(std::move(b));
            } else {
                r.fail(Reader::join(path, "type"),
                       "must be hedge, wall, building, vehicle, shed, pile, bales or fence (not '" + *type +
                           "')");
                continue;
            }
            features.push_back(std::move(f));
        }
    }
    // Lone trees (#617, destruction.md 10): the optional top-level "trees" array. Shape and range only: which
    // cells may hold a tree is the validator's check (tools/data/map_checks.py tree_map_errors).
    if (const JsonValue* arr = doc->find("trees")) {
        if (arr->kind != JsonValue::Kind::Array) {
            r.fail("trees", "must be an array");
        } else if (arr->items.size() > kMaxMapTrees) {
            r.fail("trees", "has more than " + std::to_string(kMaxMapTrees) + " entries");
        } else {
            for (std::size_t i = 0; i < arr->items.size(); ++i) {
                const JsonValue& e = arr->items[i];
                const std::string path = Reader::index("trees", i);
                if (e.kind != JsonValue::Kind::Object) {
                    r.fail(path, "must be an object");
                    continue;
                }
                MapTree t;
                if (auto v = r.string(e, "id", path)) {
                    t.id = *v;
                    for (const MapTree& other : map.trees)
                        if (other.id == t.id) r.fail(Reader::join(path, "id"), "'" + t.id + "' listed twice");
                }
                if (auto v = r.string(e, "asset", path)) t.asset = *v;
                if (auto h = r.positive(e, "height_m", path, kMaxTreeHeightM)) t.heightM = Scalar(*h);
                if (const JsonValue* at = r.member(e, "at", path))
                    if (const auto xy = r.metrePoint(*at, Reader::join(path, "at"), limit)) {
                        t.x = Scalar(xy->first);
                        t.y = Scalar(xy->second);
                    }
                map.trees.push_back(std::move(t));
            }
        }
    }
    if (!out.errors.empty()) return out;

    // Bound the work before doing it. Every term is small (points < 4096 m, <= 1024 points, <= 4096
    // entries), so the sum cannot overflow before the check stops it.
    std::int64_t work = 0;
    for (const TerrainEntry& t : terrain)
        work += t.polygon.empty()
                    ? walkCells(t.line) * (2 * t.halfWidthCells + 1) * (2 * t.halfWidthCells + 1)
                    : boxCells(t.polygon, 2) * std::int64_t(t.polygon.size());
    for (const Ridge& g : ridges)
        work += boxCells(g.crest, g.halfWidthM) * std::int64_t(g.crest.size());
    for (const FeatureEntry& f : features)
        work += isPolygonShape(f.type)
                    ? boxCells(f.shape, 2) * std::int64_t(f.shape.size())
                    : walkCells(f.shape); // props count as buildings / lines (props.md 2.2)
    if (work > kMaxRasterWork) {
        r.fail("", "too complex to rasterise (" + std::to_string(work) + " steps, limit " +
                       std::to_string(kMaxRasterWork) + "): fewer or simpler shapes");
        return out;
    }

    // 1. Terrain classes: default, then every entry in file order (later entries win).
    const std::uint32_t cells = map.sizeM / 2;
    auto grid = GameplayGrid::create(cells, cells);
    if (!grid) { // unreachable: size_m was checked to give whole chunks
        r.fail("size_m", "gives no valid grid");
        return out;
    }
    for (std::uint32_t y = 0; y < cells; ++y)
        for (std::uint32_t x = 0; x < cells; ++x)
            grid->setTerrain(x, y, *defaultTerrain);
    for (const TerrainEntry& t : terrain) {
        if (!t.polygon.empty()) {
            for (const CellXY c : polygonCells(t.polygon, cells))
                grid->setTerrain(std::uint32_t(c.x), std::uint32_t(c.y), t.cls);
            continue;
        }
        const std::int64_t w = t.halfWidthCells;
        for (const CellXY c : lineCells(t.line))
            for (std::int64_t y = c.y - w; y <= c.y + w; ++y)
                for (std::int64_t x = c.x - w; x <= c.x + w; ++x)
                    if (grid->inBounds(x, y)) grid->setTerrain(std::uint32_t(x), std::uint32_t(y), t.cls);
    }

    // 2. Relief: the highest ridge contribution, or 0. Only cells whose centre lies within half_width_m of
    // the crest's bounding box can be raised. Rounding to Scalar is monotonic, so comparing the stored
    // Scalar keeps the maximum.
    for (const Ridge& g : ridges) {
        std::int64_t minX = g.crest[0].x, maxX = minX, minY = g.crest[0].y, maxY = minY;
        for (const MapPoint& p : g.crest) {
            minX = std::min(minX, p.x);
            maxX = std::max(maxX, p.x);
            minY = std::min(minY, p.y);
            maxY = std::max(maxY, p.y);
        }
        // Cell centre 2c + 1 within [min - w, max + w]  <=>  c within [(min - w - 1) / 2, (max + w - 1) / 2].
        const auto lo = [](std::int64_t m) { return std::max<std::int64_t>(0, (m - 1) / 2); };
        const auto hi = [&](std::int64_t m) { return std::min<std::int64_t>(cells - 1, (m - 1) / 2); };
        const std::int64_t x0 = lo(minX - g.halfWidthM), x1 = hi(maxX + g.halfWidthM);
        const std::int64_t y0 = lo(minY - g.halfWidthM), y1 = hi(maxY + g.halfWidthM);
        for (std::int64_t y = y0; y <= y1; ++y) {
            for (std::int64_t x = x0; x <= x1; ++x) {
                const auto ux = std::uint32_t(x), uy = std::uint32_t(y);
                const auto h = Scalar(ridgeHeightAt(g.crest, g.heightM, g.halfWidthM, ux, uy));
                if (h > grid->heightAt(ux, uy)) grid->setHeight(ux, uy, h);
            }
        }
    }

    // 3. Features: one per cell by precedence (so file order does not matter); roads and tracks cut gaps
    // in hedges and walls. Buildings must not stand on road, track or water (lead ruling on #90: the
    // validator only approximates this, so the loader is the authority), nor share a cell (buildings.md 1,
    // 18 item 1: a cell belongs to at most one building).
    // Polygon props (props.md 2.1) follow the building rules, plus a size cap of props.json max_cells.
    std::vector<std::pair<std::uint64_t, std::uint32_t>> buildingCells; // (y * cells + x, feature index)
    std::vector<std::vector<CellXY>> propCells(map.props.size());       // candidate cells, before precedence
    for (std::uint32_t k = 0; k < features.size(); ++k) {
        const FeatureEntry& f = features[k];
        const bool building = f.type == Feature::Building;
        const bool polygon = isPolygonShape(f.type);
        const std::vector<CellXY> marked = polygon ? polygonCells(f.shape, cells) : lineCells(f.shape);
        if (polygon && marked.empty())
            r.fail("features", f.typeName + " '" + f.id + "' covers no cell centre");
        if (isPolygonProp(f.type) && marked.size() > rules.propMaxCells)
            r.fail("features", f.typeName + " '" + f.id + "' covers " + std::to_string(marked.size()) +
                                   " cells, more than props.json max_cells (" +
                                   std::to_string(rules.propMaxCells) + ")");
        if (building)
            for (const CellXY c : marked)
                buildingCells.emplace_back(std::uint64_t(c.y) * cells + std::uint64_t(c.x), k);
        for (const CellXY c : marked) {
            const auto x = std::uint32_t(c.x), y = std::uint32_t(c.y);
            const TerrainClass ground = grid->terrainAt(x, y);
            if (polygon && (cutsGaps(ground) || ground == TerrainClass::Water)) {
                r.fail("features", f.typeName + " '" + f.id + "' covers cell (" + std::to_string(x) + ", " +
                                       std::to_string(y) + "), which is road, track or water");
                break; // one report per shape is enough
            }
            if (!polygon && cutsGaps(ground)) continue;
            if (f.prop != SIZE_MAX) propCells[f.prop].push_back(c);
            if (featurePriority(f.type) > featurePriority(grid->featureAt(x, y)))
                grid->setFeature(x, y, f.type);
        }
    }
    // Each prop keeps the cells it won (props.md 2.2: for drawing), each once, in walk / row order (a fence
    // walk lists the cell where two segments meet twice). Sorting (cell, position) keeps the first visit of
    // each cell in O(n log n), so a hostile fence within kMaxRasterWork stays cheap.
    for (std::size_t p = 0; p < map.props.size(); ++p) {
        MapProp& prop = map.props[p];
        const std::vector<CellXY>& list = propCells[p];
        std::vector<std::pair<std::uint64_t, std::uint32_t>> order; // (y * cells + x, position in list)
        order.reserve(list.size());
        for (std::uint32_t i = 0; i < list.size(); ++i)
            order.emplace_back(std::uint64_t(list[i].y) * cells + std::uint64_t(list[i].x), i);
        std::sort(order.begin(), order.end());
        std::vector<bool> first(list.size(), false);
        for (std::size_t i = 0; i < order.size(); ++i)
            if (i == 0 || order[i].first != order[i - 1].first) first[order[i].second] = true;
        for (std::uint32_t i = 0; i < list.size(); ++i)
            if (first[i] && grid->featureAt(std::uint32_t(list[i].x), std::uint32_t(list[i].y)) == prop.type)
                prop.cells.push_back(list[i]);
    }
    // Sorted by cell, then feature index: a shared cell is two neighbours. One report per pair of buildings,
    // at its first shared cell in row order (y, then x), as tools/data/map_checks.py words it. The cell list
    // is bounded by kMaxRasterWork (counted above); reports stop at kMaxOverlapReports so a hostile file with
    // thousands of overlapping pairs costs neither a quadratic scan nor a huge error list.
    constexpr std::size_t kMaxOverlapReports = 10;
    std::sort(buildingCells.begin(), buildingCells.end());
    std::vector<std::pair<std::uint32_t, std::uint32_t>> reported;
    for (std::size_t i = 1; i < buildingCells.size() && reported.size() < kMaxOverlapReports; ++i) {
        const auto [cell, b] = buildingCells[i];
        const auto [prevCell, a] = buildingCells[i - 1];
        if (cell != prevCell || a == b) continue; // a == b: rule P never gives a cell twice; defensive
        if (std::find(reported.begin(), reported.end(), std::pair{a, b}) != reported.end()) continue;
        reported.emplace_back(a, b);
        r.fail("features", "buildings '" + features[a].id + "' and '" + features[b].id + "' share cell (" +
                               std::to_string(cell % cells) + ", " + std::to_string(cell / cells) + ")");
    }
    if (!out.errors.empty()) return out;

    // 4. Movement cost: terrain x feature, then slope and quantisation.
    grid->rebuildCosts(rules);
    map.grid = std::move(*grid);
    out.map = std::move(map);
    return out;
}

MapLoadResult loadMapFile(const std::filesystem::path& file, const TerrainRules& rules,
                          const DestructionRules* destruction, const ConstructionRules* constructions) {
    std::string text;
    if (!readFile(file, text)) {
        MapLoadResult out;
        out.errors.push_back(file.generic_string() + ": cannot open file");
        return out;
    }
    return parseMapJson(text, file.filename().generic_string(), rules, destruction, constructions);
}

// ---------------------------------------------------------------------------
// Scenarios

namespace {

// The `victory` block (scenarios.md 2, #128). Ranges are the schema's: the file is untrusted, and the
// rules rely on C >= 20 (3.3) and bleed ticks > 0. Needs the sides parsed first.
void parseVictory(Reader& r, const JsonValue& v, LoadedScenario& s) {
    const std::string path = "victory";
    if (v.kind != JsonValue::Kind::Object) {
        r.fail(path, "must be an object");
        return;
    }
    VictoryConfig cfg;
    if (s.sides.size() != 2)
        r.fail(path, "control needs exactly two sides, found " + std::to_string(s.sides.size()));
    else {
        cfg.sideA = s.sides[0].player;
        cfg.sideB = s.sides[1].player;
    }
    if (auto m = r.string(v, "mode", path); m && *m != "control")
        r.fail(Reader::join(path, "mode"), "must be \"control\" (the only mode in M1)");
    constexpr auto toTicks = [](std::int64_t seconds) { return std::uint32_t(seconds) * kTicksPerSecond; };
    if (auto t = r.integer(v, "tickets", path, 1, 10000)) cfg.tickets = std::uint32_t(*t);
    if (auto t = r.integer(v, "bleed_interval_s", path, 1, 60)) cfg.bleedTicks = toTicks(*t);
    if (auto t = r.integer(v, "capture_s", path, 1, 600)) cfg.captureTicks = toTicks(*t);
    if (auto t = r.integer(v, "time_limit_s", path, 60, 14400)) cfg.timeLimitTicks = toTicks(*t);

    const JsonValue* arr = r.array(v, "points", path);
    if (!arr) return;
    const std::string here = Reader::join(path, "points");
    if (arr->items.empty() || arr->items.size() > 16) {
        r.fail(here, "needs 1 to 16 points");
        return;
    }
    for (std::size_t i = 0; i < arr->items.size(); ++i) {
        const JsonValue& e = arr->items[i];
        const std::string at = Reader::index(here, i);
        if (e.kind != JsonValue::Kind::Object) {
            r.fail(at, "must be an object");
            continue;
        }
        VictoryPointConfig p;
        if (auto id = r.string(e, "id", at)) {
            p.id = *id;
            if (p.id.empty()) r.fail(Reader::join(at, "id"), "must not be empty");
            for (const VictoryPointConfig& other : cfg.points)
                if (other.id == p.id) r.fail(Reader::join(at, "id"), "'" + p.id + "' listed twice");
        }
        if (auto n = r.string(e, "name", at)) p.name = *n;
        if (const JsonValue* c = r.member(e, "at", at))
            if (auto pt = r.point(*c, Reader::join(at, "at"), kMaxMapSizeM))
                p.centre = {Scalar(pt->x), Scalar(pt->y)};
        if (auto rad = r.integer(e, "radius_m", at, 5, 200)) p.radius = Scalar(*rad);
        if (const JsonValue* o = r.member(e, "owner", at); o && o->kind != JsonValue::Kind::Null) {
            const std::string op = Reader::join(at, "owner");
            if (auto pl = r.integer(*o, op)) {
                const bool side =
                    s.sides.size() == 2 && (*pl == s.sides[0].player || *pl == s.sides[1].player);
                if (side)
                    p.owner = PlayerId(*pl);
                else
                    r.fail(op, "player " + std::to_string(*pl) + " is not one of the two sides");
            }
        }
        cfg.points.push_back(std::move(p));
    }
    s.victory = std::move(cfg);
}

// The `weather` block (weather.md 2.3, #938): exactly start and the optional changes (at most 16), each
// change exactly at_s, to and over_s; start and every to are combat_rules.json weather.presets keys; at_s,
// over_s >= 0 and at_s[i] + over_s[i] <= at_s[i+1] (in seconds, as the validator words it). The file is
// untrusted: seconds are also capped at kMaxWeatherSeconds (not in the schema) so the ticks fit.
constexpr double kMaxWeatherSeconds = 10'000'000; // 2 x 10^8 ticks: T + D fits a Tick
void parseWeather(Reader& r, const JsonValue& v, const DataTables& data, LoadedScenario& s) {
    const std::string path = "weather";
    if (v.kind != JsonValue::Kind::Object) {
        r.fail(path, "must be an object");
        return;
    }
    for (const auto& member : v.members)
        if (member.first != "start" && member.first != "changes")
            r.fail(path, "unknown key '" + member.first + "'");
    const WeatherRules* rules = data.combat ? &data.combat->weather : nullptr;
    WeatherConfig cfg; // kept only when the whole file loads (parseScenarioJson drops it on any error)
    // A preset key: its numbers, or an error.
    const auto preset = [&](const JsonValue& obj, std::string_view key,
                            const std::string& at) -> std::optional<std::pair<std::string, WeatherValues>> {
        const auto name = r.string(obj, key, at);
        if (!name) return std::nullopt;
        const WeatherPreset* p = rules ? rules->preset(*name) : nullptr;
        if (!p) {
            r.fail(Reader::join(at, key), "'" + *name + "' is not a combat_rules.json weather.presets key");
            return std::nullopt;
        }
        return std::pair{*name, weatherPresetValues(*p)};
    };
    // Seconds >= 0 (fractions allowed) -> round(s x 20) ticks; the seconds are kept for the order rule.
    const auto seconds = [&](const JsonValue& obj, std::string_view key,
                             const std::string& at) -> std::optional<double> {
        const JsonValue* n = r.member(obj, key, at);
        if (!n) return std::nullopt;
        double out = 0;
        bool parsed = false;
        if (n->kind == JsonValue::Kind::Number) {
            const auto& t = n->text;
            const auto [p, ec] = std::from_chars(t.data(), t.data() + t.size(), out);
            parsed = ec == std::errc{} && p == t.data() + t.size() && std::isfinite(out);
        }
        if (!parsed || out < 0 || out > kMaxWeatherSeconds) {
            r.fail(Reader::join(at, key),
                   "must be a number from 0 to " + std::to_string(std::int64_t(kMaxWeatherSeconds)));
            return std::nullopt;
        }
        return out;
    };
    const auto toTicks = [](double sec) { return static_cast<Tick>(std::llround(sec * kTicksPerSecond)); };
    if (auto st = preset(v, "start", path)) {
        cfg.start = st->first;
        cfg.startValues = st->second;
    }
    if (const JsonValue* arr = v.find("changes")) {
        const std::string here = Reader::join(path, "changes");
        if (arr->kind != JsonValue::Kind::Array) {
            r.fail(here, "must be an array");
            return;
        }
        if (arr->items.size() > kMaxWeatherChanges) {
            r.fail(here, "has more than " + std::to_string(kMaxWeatherChanges) + " changes");
            return;
        }
        // at_s + over_s of the change just before, in seconds and as the tick T + D it ends at; none when its
        // times did not parse (the order rule then cannot be judged for this change, and is not reported
        // against an older one).
        std::optional<double> prevEnd;
        std::optional<std::uint64_t> prevEndTick;
        for (std::size_t i = 0; i < arr->items.size(); ++i) {
            const JsonValue& e = arr->items[i];
            const std::string at = Reader::index(here, i);
            if (e.kind != JsonValue::Kind::Object) {
                r.fail(at, "must be an object");
                prevEnd.reset();
                prevEndTick.reset();
                continue;
            }
            for (const auto& member : e.members)
                if (member.first != "at_s" && member.first != "to" && member.first != "over_s")
                    r.fail(at, "unknown key '" + member.first + "'");
            const auto atS = seconds(e, "at_s", at);
            const auto overS = seconds(e, "over_s", at);
            const auto to = preset(e, "to", at);
            if (atS && prevEnd && *prevEnd > *atS)
                r.fail(Reader::join(at, "at_s"),
                       "starts before the change before it has finished (at_s[i-1] + "
                       "over_s[i-1] must be at most at_s[i])");
            // The same rule in ticks (PR #1086): weather.md 3.2 reads the value before a change under way as
            // the previous change's, which needs T[i-1] + D[i-1] <= T[i]. Rounding each time to ticks can
            // break that by one tick where the seconds hold (at_s 0.025, over_s 0.025, next at_s 0.05: 1 + 1
            // > 1); only times finer than 0.05 s can do it.
            else if (atS && prevEndTick && *prevEndTick > toTicks(*atS))
                r.fail(Reader::join(at, "at_s"), "starts at tick " + std::to_string(toTicks(*atS)) +
                                                     ", before the change before it has finished at tick " +
                                                     std::to_string(*prevEndTick) +
                                                     " (times round to 0.05 s ticks)");
            prevEnd = atS && overS ? std::optional<double>(*atS + *overS) : std::nullopt;
            prevEndTick = atS && overS
                              ? std::optional<std::uint64_t>(std::uint64_t(toTicks(*atS)) + toTicks(*overS))
                              : std::nullopt;
            if (!atS || !overS || !to) continue;
            cfg.changes.push_back(
                {.at = toTicks(*atS), .over = toTicks(*overS), .to = to->first, .values = to->second});
        }
    }
    s.weather = std::move(cfg);
}

// The `crossing` block (#1255, crossing.md 4.1, 10). Ranges are the schema's (the file is untrusted); then
// crossing.md 10's checks 1-6, which the data validator also runs. Needs the sides and forces parsed first.
void parseCrossing(Reader& r, const JsonValue& v, const DataTables& data, LoadedScenario& s,
                   bool hasVictory) {
    const std::string path = "crossing";
    if (v.kind != JsonValue::Kind::Object) {
        r.fail(path, "must be an object");
        return;
    }
    for (const auto& member : v.members)
        if (member.first != "side" && member.first != "exit_zone" && member.first != "vehicles" &&
            member.first != "deadlines_s" && member.first != "wounded_needed" &&
            member.first != "time_limit_s")
            r.fail(path, "unknown key '" + member.first + "'");
    if (hasVictory) r.fail(path, "a scenario has crossing or victory, never both");
    CrossingConfig cfg;
    if (s.sides.size() != 2)
        r.fail(path, "needs exactly two sides (the other one wins if the crossing fails), found " +
                         std::to_string(s.sides.size()));
    if (auto side = r.integer(v, "side", path, 0, 7)) {
        cfg.side = PlayerId(*side);
        const bool known = std::any_of(s.sides.begin(), s.sides.end(),
                                       [&](const ScenarioSide& sd) { return sd.player == cfg.side; });
        if (!known)
            r.fail(Reader::join(path, "side"), "player " + std::to_string(*side) + " is not a side"); // 1
        else if (s.sides.size() == 2)
            cfg.other = s.sides[0].player == cfg.side ? s.sides[1].player : s.sides[0].player;
    }
    if (auto zone = r.points(v, "exit_zone", path, 3, kMaxMapSizeM)) {
        if (zone->size() > 64) r.fail(Reader::join(path, "exit_zone"), "has more than 64 points");
        cfg.exitZone = std::move(*zone);
    }
    // A list of whole numbers within [lo, hi], with `minItems` to `maxItems` entries.
    const auto integers = [&](std::string_view key, std::size_t minItems, std::size_t maxItems,
                              std::int64_t lo, std::int64_t hi) -> std::optional<std::vector<std::int64_t>> {
        const JsonValue* arr = r.array(v, key, path);
        if (!arr) return std::nullopt;
        const std::string here = Reader::join(path, key);
        if (arr->items.size() < minItems || arr->items.size() > maxItems) {
            r.fail(here,
                   "needs " + std::to_string(minItems) + " to " + std::to_string(maxItems) + " entries");
            return std::nullopt;
        }
        std::vector<std::int64_t> out;
        for (std::size_t i = 0; i < arr->items.size(); ++i) {
            const std::string at = Reader::index(here, i);
            const auto n = r.integer(arr->items[i], at);
            if (!n) return std::nullopt;
            if (*n < lo || *n > hi) {
                r.fail(at, "must be between " + std::to_string(lo) + " and " + std::to_string(hi));
                return std::nullopt;
            }
            out.push_back(*n);
        }
        return out;
    };
    if (auto vehicles = integers("vehicles", 1, 8, 0, std::int64_t(kMaxEntries))) { // 2
        for (std::size_t i = 0; i < vehicles->size(); ++i) {
            const std::string at = Reader::index(Reader::join(path, "vehicles"), i);
            const auto k = std::uint32_t((*vehicles)[i]);
            if (k >= s.forces.size()) {
                r.fail(at, "force " + std::to_string(k) + " does not exist (there are " +
                               std::to_string(s.forces.size()) + " forces)");
                continue;
            }
            if (std::find(cfg.vehicles.begin(), cfg.vehicles.end(), k) != cfg.vehicles.end()) {
                r.fail(at, "force " + std::to_string(k) + " is listed twice");
                continue;
            }
            const ScenarioForce& f = s.forces[k];
            bool good = true;
            if (f.player != cfg.side) {
                good = false;
                r.fail(at, "force " + std::to_string(k) + " is player " + std::to_string(f.player) +
                               "'s, not the crossing side's");
            }
            if (f.unitType < data.units.size() && !data.units[f.unitType].drives()) {
                good = false;
                r.fail(at, "force " + std::to_string(k) + " (" + data.units[f.unitType].id +
                               ") is not a wheeled or tracked vehicle");
            }
            if (good) cfg.vehicles.push_back(k); // check 5 below reads only the listed vehicles that passed
        }
    }
    std::vector<std::int64_t> deadlines;
    if (auto d = integers("deadlines_s", 1, 64, 0, 14400)) deadlines = std::move(*d);
    if (auto n = r.integer(v, "wounded_needed", path, 0, 64)) {
        cfg.woundedNeeded = std::uint32_t(*n);
        if (!deadlines.empty() && *n > std::int64_t(deadlines.size())) // 4
            r.fail(Reader::join(path, "wounded_needed"), std::to_string(*n) + " is more than the " +
                                                             std::to_string(deadlines.size()) +
                                                             " listed wounded");
    }
    if (auto t = r.integer(v, "time_limit_s", path, 60, 14400))
        cfg.timeLimitTicks = Tick(*t) * kTicksPerSecond;
    // 3, 6, and the listed wounded W1 .. Wn: each force of the side in file order, its last k members.
    std::size_t sideWounded = 0;
    for (std::size_t i = 0; i < s.forces.size(); ++i) {
        const ScenarioForce& f = s.forces[i];
        if (f.wounded == 0) continue;
        const std::string at = Reader::join(Reader::index("forces", i), "wounded");
        if (f.player != cfg.side) {
            r.fail(at, "only the crossing side's forces may have wounded"); // 3
            continue;
        }
        sideWounded += f.wounded;
        if (f.unitType >= data.units.size()) continue; // an unknown unit already failed the load
        const UnitDef& u = data.units[f.unitType];
        if (u.unitClass != UnitClass::Infantry && u.unitClass != UnitClass::Engineer) { // 6
            r.fail(at, "unit '" + u.id + "' is not infantry or engineers");
            continue;
        }
        if (std::int64_t(f.wounded) >= u.size) {
            r.fail(at, std::to_string(f.wounded) + " is not below unit '" + u.id + "''s size " +
                           std::to_string(u.size) + " (the leader is fit)");
            continue;
        }
        for (std::uint32_t m = std::uint32_t(u.size) - f.wounded; m < std::uint32_t(u.size); ++m)
            cfg.wounded.push_back({.squad = std::uint32_t(i), .member = m});
    }
    if (!deadlines.empty() && sideWounded != deadlines.size()) // 3
        r.fail(Reader::join(path, "deadlines_s"), "lists " + std::to_string(deadlines.size()) +
                                                      " deadlines but the side's forces have " +
                                                      std::to_string(sideWounded) + " wounded");
    for (const std::int64_t d : deadlines)
        cfg.deadlineTicks.push_back(Tick(d) * kTicksPerSecond);
    for (const std::uint32_t k : cfg.vehicles) // 5
        if (!cfg.exitZone.empty() && insidePolygon(cfg.exitZone, s.forces[k].at.x, s.forces[k].at.y))
            r.fail(Reader::join(path, "vehicles"), "force " + std::to_string(k) + " starts in the exit zone");
    s.crossing =
        std::move(cfg); // kept only when the whole file loads (parseScenarioJson drops it on any error)
}

} // namespace

ScenarioLoadResult parseScenarioJson(std::string_view text, std::string_view file, const DataTables& data) {
    ScenarioLoadResult out;
    const auto doc = parseDocument(text, file, out.errors);
    if (!doc) return out;
    Reader r(file, out.errors);

    LoadedScenario s;
    if (auto v = r.string(*doc, "id", "")) s.id = *v;
    if (auto v = r.string(*doc, "map", "")) s.map = *v;

    if (const JsonValue* arr = r.entries(*doc, "sides")) {
        for (std::size_t i = 0; i < arr->items.size(); ++i) {
            const JsonValue& e = arr->items[i];
            const std::string path = Reader::index("sides", i);
            if (e.kind != JsonValue::Kind::Object) {
                r.fail(path, "must be an object");
                continue;
            }
            ScenarioSide side;
            if (auto p = r.integer(e, "player", path, 0, 255)) side.player = PlayerId(*p);
            if (auto f = r.string(e, "faction", path)) side.faction = *f;
            if (auto z = r.points(e, "start_zone", path, 3, kMaxMapSizeM)) side.startZone = std::move(*z);
            for (const ScenarioSide& other : s.sides)
                if (other.player == side.player)
                    r.fail(Reader::join(path, "player"),
                           "player " + std::to_string(side.player) + " listed twice");
            s.sides.push_back(std::move(side));
        }
    }

    if (const JsonValue* arr = r.entries(*doc, "forces")) {
        for (std::size_t i = 0; i < arr->items.size(); ++i) {
            const JsonValue& e = arr->items[i];
            const std::string path = Reader::index("forces", i);
            if (e.kind != JsonValue::Kind::Object) {
                r.fail(path, "must be an object");
                continue;
            }
            ScenarioForce f;
            if (auto p = r.integer(e, "player", path, 0, 255)) {
                f.player = PlayerId(*p);
                const bool known = std::any_of(s.sides.begin(), s.sides.end(), [&](const ScenarioSide& side) {
                    return side.player == f.player;
                });
                if (!known)
                    r.fail(Reader::join(path, "player"), "player " + std::to_string(*p) + " has no side");
            }
            if (auto u = r.string(e, "unit", path)) {
                if (const auto idx = data.unitIndex(*u))
                    f.unitType = *idx;
                else
                    r.fail(Reader::join(path, "unit"), "unknown unit '" + *u + "'");
            }
            if (const JsonValue* at = r.member(e, "at", path))
                if (auto p = r.point(*at, Reader::join(path, "at"), kMaxMapSizeM)) f.at = *p;
            if (const JsonValue* face = e.find("face")) // optional (vehicles.md 10.7, #406)
                if (auto p = r.point(*face, Reader::join(path, "face"), kMaxMapSizeM)) f.face = *p;
            if (e.find("wounded")) // optional (crossing.md 5.1, #1255); the schema's range
                if (auto k = r.integer(e, "wounded", path, 1, 11)) f.wounded = std::uint32_t(*k);
            s.forces.push_back(f);
        }
    }
    if (const JsonValue* v = doc->find("victory")) parseVictory(r, *v, s);
    if (const JsonValue* v = doc->find("weather")) parseWeather(r, *v, data, s); // #938
    if (const JsonValue* v = doc->find("crossing"))                              // #1255
        parseCrossing(r, *v, data, s, doc->find("victory") != nullptr);
    else
        for (std::size_t i = 0; i < s.forces.size(); ++i)
            if (s.forces[i].wounded > 0)
                r.fail(Reader::index("forces", i), "has wounded but the scenario has no crossing block");
    if (out.errors.empty()) out.scenario = std::move(s);
    return out;
}

ScenarioLoadResult loadScenarioFile(const std::filesystem::path& file, const DataTables& data) {
    std::string text;
    if (!readFile(file, text)) {
        ScenarioLoadResult out;
        out.errors.push_back(file.generic_string() + ": cannot open file");
        return out;
    }
    return parseScenarioJson(text, file.filename().generic_string(), data);
}

Vec2 scenarioSpawnHeading(const LoadedScenario& scenario, const ScenarioForce& force) {
    const Vec2 at{Scalar(force.at.x), Scalar(force.at.y)};
    if (force.face) {
        if (*force.face == force.at) return {0, 1};
        return Vec2{Scalar(force.face->x), Scalar(force.face->y)} - at;
    }
    bool found = false;
    PlayerId bestPlayer = 0;
    Scalar bestDistSq = 0;
    Vec2 best{};
    for (const ScenarioSide& side : scenario.sides) {
        if (side.player == force.player || side.startZone.empty()) continue;
        // Integer sums (exact), each rounded once to Scalar, then one division per axis: deterministic.
        std::int64_t sx = 0, sy = 0;
        for (const MapPoint& p : side.startZone) {
            sx += p.x;
            sy += p.y;
        }
        const auto n = Scalar(side.startZone.size());
        const Vec2 centre{Scalar(sx) / n, Scalar(sy) / n};
        const Scalar dSq = lengthSq(centre - at);
        if (!found || dSq < bestDistSq || (dSq == bestDistSq && side.player < bestPlayer)) {
            found = true;
            bestPlayer = side.player;
            bestDistSq = dSq;
            best = centre;
        }
    }
    if (!found || bestDistSq == Scalar(0)) return {0, 1};
    return best - at;
}

void submitScenario(World& world, const LoadedScenario& scenario) {
    for (const ScenarioForce& f : scenario.forces) {
        Command spawn;
        spawn.tick = 0;
        spawn.player = f.player;
        spawn.type = CommandType::SpawnSquad;
        spawn.target = {Scalar(f.at.x), Scalar(f.at.y)};
        spawn.unitType = f.unitType;
        spawn.heading = scenarioSpawnHeading(scenario, f);
        spawn.wounded = f.wounded; // crossing.md 5.1 (#1255): its last `wounded` members spawn wounded
        world.submit(spawn);
    }
}

void submitScenarioAdvance(World& world, const LoadedScenario& scenario, MapPoint to) {
    const auto base = std::uint32_t(world.squads().size());
    for (std::size_t i = 0; i < scenario.forces.size(); ++i) {
        Command move;
        move.tick = 0;
        move.player = scenario.forces[i].player;
        move.type = CommandType::Move;
        move.squad = base + std::uint32_t(i);
        move.target = {Scalar(to.x), Scalar(to.y)};
        world.submit(move);
    }
}

std::optional<MapPoint> parseMapPointArg(std::string_view text, std::uint32_t sizeM) {
    const auto comma = text.find(',');
    if (comma == std::string_view::npos) return std::nullopt;
    const auto whole = [sizeM](std::string_view s) -> std::optional<std::int64_t> {
        if (s.empty() || s.front() < '0' || s.front() > '9') return std::nullopt; // no sign, no space
        std::int64_t v = 0;
        const auto [end, ec] = std::from_chars(s.data(), s.data() + s.size(), v);
        if (ec != std::errc() || end != s.data() + s.size() || v >= std::int64_t(sizeM)) return std::nullopt;
        return v;
    };
    const auto x = whole(text.substr(0, comma));
    const auto y = whole(text.substr(comma + 1));
    if (!x || !y) return std::nullopt;
    return MapPoint{*x, *y};
}

} // namespace simcore
