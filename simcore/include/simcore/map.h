#pragma once
// Vector maps and scenarios (docs/design/maps.md, #90).
//
// A map file (data/maps/<id>/map.json) is a handful of shapes: terrain areas and routes, ridges and
// features. The loader rasterises them onto a GameplayGrid in the order maps.md fixes (terrain, relief,
// features, movement cost), so every number on a cell comes from integer maths and the same file gives
// the same grid, bit for bit, on every platform (ADR-0003). Feed the result to the World through
// WorldConfig::grid; Unreal reads the same grid (terrainAt, heightAt, featureAt) to draw it, plus the
// building list below for the extruded blocks, and never re-parses the file (CLAUDE.md rule 3).
//
// Input is untrusted: every shape is checked (integer coordinates, inside the map, sane sizes) and a bad
// file gives errors, never undefined behaviour. Rasterisation maths is 64-bit integer; only the ridge
// height ends in one floating divide and one multiply (maps.md 2).

#include <cstdint>
#include <filesystem>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/types.h"
#include "simcore/victory.h"
#include "simcore/weather.h"

namespace simcore {

class World;

// A building as the map file gives it: the cells it blocks are in the grid's feature layer; the polygon,
// height and kind are kept for drawing it as one extruded block (maps.md 3.4). No rule reads them yet.
struct MapBuilding {
    std::string id;
    std::string kind; // house, shop, church, barn, shed
    Scalar heightM = 0;
    std::vector<MapPoint> polygon; // file order
    // #712 (construction.md 4): the building's `construction` key as written (walls, upper_walls,
    // upper_from_m; the art keys are ignored). Absent: constructions.json defaults[kind].
    std::optional<MapConstruction> construction;
};

// A map prop (#274, props.md 2): a vehicle, shed, pile or bales polygon, or a fence line. Its rules live in
// the grid's feature layer (numbers from data/props.json); this entry is kept only so the presentation can
// draw it. `asset` is a key of the map's dressing.json -> assets, stored for drawing and never read by the
// sim.
struct MapProp {
    std::string id;
    Feature type = Feature::None; // Vehicle, Shed, Pile, Bales or Fence
    std::string asset;
    // destruction.md 4.1: the starting state id ("" = the map's own, state 0). Polygon props only.
    std::string state;
    // The cells whose feature is this prop after rasterising (rule P for polygons; a fence's walked cells
    // minus the road/track gaps, once each, in walk order), so a cell lost to a higher feature is not drawn
    // twice. Polygon props: row order (y, then x).
    std::vector<CellXY> cells;
};

// A lone tree (#617, destruction.md 10): a point in metres (decimals allowed: the dressing's jitter), its
// height and the dressing asset that draws it. `height_m` sets the length of its trunk when it falls; the
// asset is stored for drawing and never read by the sim. File order = the World's tree index.
struct MapTree {
    std::string id;
    Scalar x = 0, y = 0; // metres, x east, y north; 0 <= x, y < size_m
    Scalar heightM = 0;  // above 0, at most kMaxTreeHeightM
    std::string asset;
};
inline constexpr std::size_t kMaxMapTrees = 1024;
inline constexpr double kMaxTreeHeightM = 60;

struct LoadedMap {
    std::string id;
    std::string name;
    std::uint32_t sizeM = 0; // square edge in metres; the grid is sizeM / 2 cells a side
    GameplayGrid grid;       // terrain, heights, features and cost layers, ready for WorldConfig::grid
    std::vector<MapBuilding> buildings; // file order
    std::vector<MapProp> props;         // file order (#274)
    std::vector<MapTree> trees;         // file order (#617); the optional top-level "trees" array
};

struct MapLoadResult {
    std::optional<LoadedMap> map; // set only when there are no errors
    std::vector<std::string> errors;
    bool ok() const { return errors.empty(); }
};

// Parse and rasterise a map. `rules` builds the cost layers (DataTables::terrain). `fileLabel` only
// prefixes error messages. Besides the shape checks, a building cell on road, track or water after
// terrain painting, or a building that covers no cell, is an error. The same holds for polygon props
// (props.md 2.1), which also must not cover more than rules.propMaxCells cells (props.json max_cells).
//
// destruction.md 4.1 (#612): a prop entry may carry "state": "<id>", its starting state. It is stored as
// written (MapProp::state; the World resolves it). With `destruction` (DataTables::combat->destruction) an id
// that is not a state of the prop's type, or one with lasts_s, is a load error naming the entry; without it
// the id is kept unchecked.
//
// construction.md 5.5 (#712): with `constructions` (DataTables::constructions) each building is resolved
// (resolveConstruction) and a failure is a load error naming the building and the key: a wall that is not in
// the file, a wall without a sim block, upper_walls without upper_from_m, a kind with no defaults entry.
// Without it (no constructions.json) the key is read but not checked.
MapLoadResult parseMapJson(std::string_view text, std::string_view fileLabel, const TerrainRules& rules,
                           const DestructionRules* destruction = nullptr,
                           const ConstructionRules* constructions = nullptr);
MapLoadResult loadMapFile(const std::filesystem::path& file, const TerrainRules& rules,
                          const DestructionRules* destruction = nullptr,
                          const ConstructionRules* constructions = nullptr);

// --- Rasterisation primitives (maps.md 1-2), exposed for tests and tools ---------------------------
// `cells` is the grid's edge in cells; results are clipped to [0, cells).

// Rule P (maps.md 1): is the point (px, py), in whole metres, inside the polygon? Even-odd, half-open, exact
// integer maths. A cell is inside when its centre (2x + 1, 2y + 1) is.
bool insidePolygon(const std::vector<MapPoint>& poly, std::int64_t px, std::int64_t py);
// Rule P: every cell whose centre is inside the polygon, in row order (y outer, x inner).
std::vector<CellXY> polygonCells(const std::vector<MapPoint>& polygon, std::uint32_t cells);
// A polyline's cells: the walk of combat.md 1.1 from each point's cell to the next, both ends included,
// in walk order (a cell where two segments meet appears twice). Not clipped: map points are in bounds.
std::vector<CellXY> lineCells(const std::vector<MapPoint>& line);
// Height of the ridge at cell (x, y), or 0 outside its reach (maps.md 2).
double ridgeHeightAt(const std::vector<MapPoint>& crest, double heightM, std::int64_t halfWidthM,
                     std::uint32_t x, std::uint32_t y);

// --- Scenarios (data/maps/<id>/scenario_<name>.json) ------------------------------------------------

struct ScenarioSide {
    PlayerId player = 0;
    std::string faction;
    // For the deployment UI; taking cover guesses the enemy's direction from it (formations.md 11.3 rule 3).
    std::vector<MapPoint> startZone;
};

struct ScenarioForce {
    PlayerId player = 0;
    std::uint32_t unitType = 0; // index into DataTables::units
    MapPoint at;
    // vehicles.md 10.7 (#406): the optional point the squad spawns facing; same point rules as `at`.
    std::optional<MapPoint> face;
    // crossing.md 5.1 (#1255): the optional `wounded` count, 0 = none. Its SpawnSquad carries it
    // (Command::wounded): the squad's last `wounded` members spawn wounded and the squad spawns with carry
    // on.
    std::uint32_t wounded = 0;
};

struct LoadedScenario {
    std::string id;
    std::string map; // map id
    std::vector<ScenarioSide> sides;
    std::vector<ScenarioForce> forces; // file order = squad order
    // The optional `victory` block (#128, scenarios.md 2); nullopt = no win condition. Feed it to the
    // World through WorldConfig::victory.
    std::optional<VictoryConfig> victory;
    // The optional `weather` block (#938, weather.md 2.3), its presets resolved against combat_rules.json ->
    // weather; nullopt = no weather. Feed it to the World through WorldConfig::weather.
    std::optional<WeatherConfig> weather;
    // The optional `crossing` block (#1255, crossing.md 4.1), with its listed wounded resolved from the
    // forces' `wounded` counts and the units' sizes; nullopt = none. Never set together with `victory`. Feed
    // it to the World through WorldConfig::crossing.
    std::optional<CrossingConfig> crossing;
};

struct ScenarioLoadResult {
    std::optional<LoadedScenario> scenario; // set only when there are no errors
    std::vector<std::string> errors;
    bool ok() const { return errors.empty(); }
};

// Resolves unit ids against `data`: an unknown unit fails the load. Each force's player must be one of
// the sides. A `victory` block fails the load unless there are exactly two sides, `mode` is "control",
// its numbers are in the schema's ranges, point ids are unique and each point `owner` is null or a side's
// player (scenarios.md 2, 10; the data validator checks the rest, e.g. circles inside the map). Points are
// checked against nothing but being non-negative integers (the map's validator checks they sit in their start
// zone). A `weather` block (#938, weather.md 2.3) fails the load unless it has exactly `start` and the
// optional `changes` (at most 16, each exactly at_s, to, over_s), every name is a key of data's weather
// presets, the seconds are 0 to 10,000,000 and each change starts no earlier than the one before it ends.
// A `crossing` block (#1255, crossing.md 4.1) fails the load with a `victory` block, without exactly two
// sides (the other side is the one that wins when the crossing fails), outside the schema's keys and ranges,
// or when one of crossing.md 10's checks fails: 1 side is a side's player; 2 each `vehicles` entry is a
// distinct force index of a force of that side whose unit drives; 3 the side's forces' `wounded` add up to
// the length of `deadlines_s` and no other force has any; 4 `wounded_needed` is at most that length; 5 no
// listed vehicle's `at` is in the exit zone (rule P on the point; the zone's "inside the map" half is the
// World's, worldConfigError(), as this loader has no map); 6 a force's `wounded` k needs an infantry or
// engineer unit with k below its size. A force's `wounded` (1 to 11) without a `crossing` block fails the
// load too.
ScenarioLoadResult parseScenarioJson(std::string_view text, std::string_view fileLabel,
                                     const DataTables& data);
ScenarioLoadResult loadScenarioFile(const std::filesystem::path& file, const DataTables& data);

// vehicles.md 10.7 (#386, #406): the heading a force spawns with. With `face`: face - at ((0, 1) when
// face == at, which the data validator rejects; a safety net). Without: toward the centre (vertex mean) of
// the nearest other side's start zone, nearest by distance from `at` to that centre (ties: lower player).
// (0, 1) when no other side has a start zone or the centre is `at` itself. Not normalised (the World
// normalises spawns).
Vec2 scenarioSpawnHeading(const LoadedScenario& scenario, const ScenarioForce& force);

// Queues one SpawnSquad per force on tick 0, in file order (maps.md "Scenarios"): squad index = position
// in the list, counting from the squads that exist when it is called. Gives no orders. Each spawn faces
// scenarioSpawnHeading() and carries the force's `wounded` count (crossing.md 5.1, #1255).
void submitScenario(World& world, const LoadedScenario& scenario);

// A scripted advance for reference runs (#131): queues one tick-0 Move per force, in file order, every
// squad of every side to `to` in the default formation. Call it right after submitScenario on the same
// world (same squad numbering: position in the list, counting from the squads that exist when called).
// Commands on one tick run in submission order, so each squad exists before its order arrives.
void submitScenarioAdvance(World& world, const LoadedScenario& scenario, MapPoint to);

// Parses "X,Y" (two whole metres, no spaces, no signs) and checks the point lies on a square map of edge
// `sizeM` (0 <= X, Y < sizeM). nullopt for anything else. simcli --advance-to uses it.
std::optional<MapPoint> parseMapPointArg(std::string_view text, std::uint32_t sizeM);

} // namespace simcore
