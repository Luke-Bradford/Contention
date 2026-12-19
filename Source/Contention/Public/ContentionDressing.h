#pragma once

#include "CoreMinimal.h"
#include "ContentionBuildingMesh.h"
#include "ContentionBuildingParts.h"
#include "ContentionGroundMask.h"
#include "ContentionTerrainMesh.h"
#include "simcore/grid.h"
#include "simcore/map.h"

#include <vector>

// Map dressing (#222): what stands on map 01 besides the sim's own features, read from the design's plan
// (data/maps/<map>/dressing.json, docs/design/map01-dressing.md) and placed by rule on the sim's grid.
//
// Presentation only (CLAUDE.md rule 3): nothing here is read by the sim, and the scatter uses its own seeded stream
// (the plan's seed), never simcore::Rng. Same plan, map and grid: the same layout, every run, every machine.
// The class rules of map01-dressing.md 2 are applied to every object: sim-class objects (hedge mass) only on their
// feature's cells; trees, poles and props ("small") never on a road, track, water, feature or building cell, at most
// one per cell, and trees in the open at least 2 cells from any building; "bulky" props are not placed (section 4).
namespace ContentionDressing
{
// A seed from text that is the same on every platform and engine version (FNV-1a), for presentation layouts that
// must come out the same run to run.
uint32 StableHash(const FString& Text, uint32 Seed);

struct FItem
{
	FString Asset;
	float PerHa = -1.f;    // objects per hectare of the area (or -1)
	float SpacingM = -1.f; // along a line
	float CoverPct = -1.f; // share of the area's ground
	int32 Count = -1;      // in the whole area
	float BandFrom = 0.f;  // metres in from the area's edge
	float BandTo = -1.f;   // -1 = no limit
};

struct FArea
{
	FString Id;
	TArray<FString> TerrainIds;
	TArray<FString> FeatureIds;
	TArray<FString> TerrainClasses;
	TArray<FItem> Items;
};

struct FBuildingPlan
{
	FString Look;
	TArray<ContentionBuildingMesh::FEntrance> Entrances;
	ContentionBuildingParts::FMassing Massing; // front and parts (#1199): the roof of the model built from them
};

struct FPlan
{
	FString Map;
	int32 Seed = 0;
	TArray<FArea> Areas;
	TMap<FString, FString> AssetClass;        // asset key -> sim, soft, small, bulky
	TMap<FString, FBuildingPlan> Buildings;   // building id -> look and entrances
	// Tree clearance under power lines (map01-dressing.md 2.6.1): each tree asset's crown_radius_m, and power_lines.
	// WireClearM < 0 (no power_lines block): no clearance rule.
	TMap<FString, float> CrownRadiusM;
	float WireClearM = -1.f;
	float WoodsCorridorM = 0.f;
};

// Chamfer distance (m) from every cell of a W x H cell grid to the nearest cell where Source(X, Y) holds, capped a little
// past MaxCells. Row by row.
TArray<float> DistanceField(int32 W, int32 H, TFunctionRef<bool(int32, int32)> Source, int32 MaxCells);

// Parses dressing.json (shape: data/schema/dressing.schema.json; the lead's validator checks it in CI).
bool ParsePlan(const FString& Json, FPlan& Out, FString& Error);

// Cells of the map's named terrain areas and features, rasterised by the sim's own rules (simcore polygonCells,
// lineCells), plus the lines themselves, from map.json.
struct FMapLayout
{
	TMap<FString, TArray<FIntPoint>> Cells;      // terrain and feature ids; "<id>#inside" for a closed wall's interior
	TMap<FString, TArray<FVector2f>> Lines;      // line features and line terrain (roads, tracks), metres
	TMap<FString, float> HalfWidthCells;         // line terrain: half_width_cells
	TMap<FString, FString> FeatureType;          // feature id -> hedge, wall, building
	TMap<FString, TArray<FVector2f>> Polygons;   // terrain polygons (fields, woods, urban, marsh), metres, file order
	TMap<FString, FString> TerrainClassOf;       // terrain id -> field, road, track, ...
};
bool ParseMapLayout(const FString& Json, uint32 GridCells, FMapLayout& Out, FString& Error);

// An area's cells: its terrain and feature ids' cells and its terrain classes' cells (only "open": open ground with no
// feature), each once, sorted by row then column.
TArray<FIntPoint> AreaCells(const FArea& Area, const FMapLayout& Layout, const simcore::GameplayGrid& Grid);

struct FInstance
{
	FString Asset;       // the plan asset it draws (tree_pine, hedge_mass, ...)
	FName Mesh;          // e.g. tree_pine_1: /Game/Environment/Dressing/Meshes/SM_<Mesh>
	FVector2f AtM;       // sim metres
	float YawDeg = 0.f;  // sim yaw (from +x toward +y)
	float Scale = 1.f;   // uniform
	float ScaleZ = 1.f;  // extra vertical scale (hedges)
	float ScaleY = 1.f;  // extra scale across the mesh's length axis (hedge width)
	bool bSim = false;   // draws a sim feature (hedge mass)
	int32 Line = -1;     // power poles: which pole line (wires join consecutive poles of one line, in order)
	// A lone tree of the map's `trees` (#641): the sim's tree index, its height (the view scales the mesh to it) and the
	// mesh variant number; -1 for every other instance. The sim owns the position: nothing moves or drops it.
	int32 SimTree = -1;
	float HeightM = 0.f;
	int32 Variant = 0;
};

struct FScatter
{
	TArray<FInstance> Instances;
	TMap<FString, int32> Placed;   // per plan asset
	TArray<FString> NotDrawn;      // plan assets this pass does not draw yet (ground cover, decals, bulky props)
	TMap<FName, FVector2f> CullM;  // ground cover: per mesh, where its distance fade starts and where it is gone (m)
	int32 WireMoved = 0;           // trees moved (up to 2 m) to clear a wire span (2.6.1)
	int32 WireDropped = 0;         // trees and tall forest shrubs dropped for one
};

// Overhead wires (#293, map01-dressing.md 2.6.1), seen from above.
constexpr float MaxSpanM = 70.f;          // poles further apart than this are not joined (a gap in the line)
constexpr float ServiceDropReachM = 45.f; // a house or the shop this close to a pole gets a service drop
constexpr float WireMoveM = 2.f;          // 2.6.1: a tree in a span's way moves up to this far, else it goes
struct FSpan
{
	int32 Pole = INDEX_NONE;  // index in FScatter::Instances of the pole it starts at
	int32 PoleB = INDEX_NONE; // the pole it ends at; INDEX_NONE for a service drop
	FVector2f A;              // sim metres
	FVector2f B;              // the other pole, or where the drop meets the building
};
// Every wire span: consecutive poles of each pole line (FInstance::Line, in emit order) no more than MaxSpanM apart, and
// a service drop from the nearest pole to each house and the shop within ServiceDropReachM. Pure and deterministic.
TArray<FSpan> WireSpans(const FScatter& Scatter, const FPlan& Plan, const FMapLayout& Layout);
// Horizontal distance (m) from a point to the nearest point of a span.
float SpanDistance(FVector2f At, const FSpan& Span);

// Places every object of the plan this pass draws. Pure and deterministic. Trees then keep clear of the wires
// (map01-dressing.md 2.6.1): crown_radius_m + wire_clear_m from every span (WireSpans), or woods_corridor_m / 2 in
// forest (tall shrubs too); a tree that fails moves straight away from the span by up to WireMoveM, or is dropped.
//
// SimTrees (#641): the map's `trees` (LoadedMap::trees, the sim's tree list). When given, they are the lone trees: one
// instance each at the sim's point, with a mesh variant and yaw from a stream of the tree's id (SimTree = its index), and
// every plan item whose asset is one of theirs is skipped outside the "woods" area (the avenue, yard, fruit, willow, alder,
// churchyard and snag items, the ridge and open-ground birches); the woods' trees and the hedge standards stay the plan's.
// A sim tree is never moved or dropped by the wire clearance (its point is the sim's); null = the plan places every tree.
FScatter Scatter(const FPlan& Plan, const FMapLayout& Layout, const simcore::GameplayGrid& Grid,
	const std::vector<simcore::MapTree>* SimTrees = nullptr);

// Ground cover (#293): the plan's soft items that have a mesh (grass_rough, grass_verge, sedge_tussock, field_fallow
// weeds, bracken_dead, reeds_low, log_fallen, stump, molehill, rock_low), scattered per cell with the plan's seed. Never
// on a road, track or feature cell; built-up ground only where Paint has garden lawn; verge grass where Paint has
// verge; reeds in marsh and round the pond's edge. Pure and deterministic. Drawn near the camera only (CullM).
// bGroundV2 (#883): also stubble clumps in the stubble fields and weeds along hedges, fences and walls; false is the cover
// as it was, for the frame-time A/B (-ContentionGroundCells).
FScatter ScatterCover(const FPlan& Plan, const FMapLayout& Layout, const simcore::GameplayGrid& Grid,
	const ContentionTerrain::FPaint& Paint, bool bGroundV2 = true);

// A flat mark projected onto the ground (#293).
struct FDecal
{
	FName Kind;        // crater, scorch, ruts, mud, plot: material /Game/Environment/Dressing/M_Decal_<Kind>
	FVector2f AtM;     // centre, sim metres
	float YawDeg = 0.f; // sim yaw of the decal's length (SizeM.X)
	FVector2f SizeM;   // length and width
};

// Ground decals from the plan's soft decal items: crater_decal and scorch_decal counts (scorch next to buildings or on the
// road), tyre ruts every 5 m along each track (track_dirt), a dug plot behind each garden door (garden_plot), and mud
// where a track passes a hedge or wall. Pure and deterministic.
TArray<FDecal> PlaceDecals(const FPlan& Plan, const FMapLayout& Layout, const simcore::GameplayGrid& Grid,
	const ContentionTerrain::FPaint& Paint);

// Ground paint for the terrain material (#293, ContentionTerrain::FPaint), from the plan's ground items on the sim's grid.
// Pure and deterministic. Rules (map01-dressing.md 5):
// - field kind: each field area's field_* item (fallow, stubble, ploughed, winter wheat), spread 2 cells past the
//   field so the kind never changes inside a field's blend edge;
// - garden lawn: built-up cells of an area with grass_rough (the village gardens and the churchyard), except paving,
//   gravel and a 1-cell bare yard round each building; an area with mud_yard keeps its built-up cells as yard;
// - paving: an area with "pavement" paves its built-up cells next to road cells, and with "paving_path" lays a path
//   from each building's entrance nearest the road straight to the road;
// - gravel: an area with "gravel" gravels the built-up cells within 2 cells of its shop and workshop;
// - shoulder: the edge corners of road cells, outside areas with "pavement" (asphalt_patched's gravel shoulder);
// - verge: around the cells of each area with grass_verge, out to its band_m (2 m hedges and roads, 1 m tracks), on
//   cells that are not built-up, road, track or water, with a little noise in the width.
ContentionTerrain::FPaint PaintGround(const FPlan& Plan, const FMapLayout& Layout, const simcore::GameplayGrid& Grid);

// The map's shapes for the ground mask's vector pass (#883): field polygons, road, track and hedge lines, worn desire
// lines between each building's doors and the sheds and field gates near them, field gates (a track that ends in a
// field), mud at track ends, and Paint's lawn share per corner. Pure and deterministic.
// `Layout.TerrainClassOf` tells fields, roads and tracks apart; a line terrain's width is its half_width_cells, as the
// sim rasterises it ((cells + 0.5) * a cell). Ids that start with `path_` are footpaths: tracks, no mud and no gate.
ContentionGroundMask::FVectorLayers GroundVectors(const FPlan& Plan, const FMapLayout& Layout,
	const simcore::GameplayGrid& Grid, const ContentionTerrain::FPaint& Paint);

// The wall asset (wall_fieldstone, wall_brick_garden, wall_churchyard) the plan gives each wall feature id: a wall
// whose id is an asset key takes it, else the wall asset of the area that lists the wall, else wall_fieldstone.
TMap<FString, FString> WallAssets(const FPlan& Plan, const FMapLayout& Layout);
} // namespace ContentionDressing
