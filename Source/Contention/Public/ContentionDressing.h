#pragma once

#include "CoreMinimal.h"
#include "ContentionBuildingMesh.h"
#include "simcore/grid.h"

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
};

struct FPlan
{
	FString Map;
	int32 Seed = 0;
	TArray<FArea> Areas;
	TMap<FString, FString> AssetClass;        // asset key -> sim, soft, small, bulky
	TMap<FString, FBuildingPlan> Buildings;   // building id -> look and entrances
};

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
};
bool ParseMapLayout(const FString& Json, uint32 GridCells, FMapLayout& Out, FString& Error);

struct FInstance
{
	FString Asset;       // the plan asset it draws (tree_pine, hedge_mass, ...)
	FName Mesh;          // e.g. tree_pine_1: /Game/Environment/Dressing/Meshes/SM_<Mesh>
	FVector2f AtM;       // sim metres
	float YawDeg = 0.f;  // sim yaw (from +x toward +y)
	float Scale = 1.f;   // uniform
	float ScaleZ = 1.f;  // extra vertical scale (hedges)
	bool bSim = false;   // draws a sim feature (hedge mass)
};

struct FScatter
{
	TArray<FInstance> Instances;
	TMap<FString, int32> Placed;   // per plan asset
	TArray<FString> NotDrawn;      // plan assets this pass does not draw yet (ground cover, decals, bulky props)
};

// Places every object of the plan this pass draws. Pure and deterministic.
FScatter Scatter(const FPlan& Plan, const FMapLayout& Layout, const simcore::GameplayGrid& Grid);

// The wall asset (wall_fieldstone, wall_brick_garden, wall_churchyard) the plan gives each wall feature id: a wall
// whose id is an asset key takes it, else the wall asset of the area that lists the wall, else wall_fieldstone.
TMap<FString, FString> WallAssets(const FPlan& Plan, const FMapLayout& Layout);
} // namespace ContentionDressing
