#pragma once

#include "CoreMinimal.h"
#include "Containers/StaticArray.h"
#include "simcore/grid.h"

// The lit ground for a loaded map (#221): a smooth, shared-vertex surface over the sim's gameplay grid, plus a skirt of
// countryside out to the horizon, for the layered ground material (tools/unreal/setup_battle_map.py, M_Terrain).
//
// Pure functions of the sim's grid, like ContentionMapMesh: nothing here feeds back into the sim (CLAUDE.md rule 3).
// The surface passes through the sim's own heights (ContentionMapMesh::CornerHeightM) plus a small cosmetic undulation
// (at most UndulationMaxM) so open ground is not billiard-table flat. Undulation is held at zero on roads, built-up
// ground and water, and everything that stands on the ground (soldiers trace it; hedges, walls and buildings use
// SurfaceHeightM) meets the drawn surface, so there is no gap between feet and ground.
//
// Each vertex carries the share of each terrain class among the cells touching it, so the material blends classes
// smoothly instead of drawing 2 m stair steps:
//   vertex colour RGBA = Field, Forest, Marsh, Urban;  UV0 = (Road, Track);  UV1 = (Water, 0);  Open = the rest.
namespace ContentionTerrain
{
// Highest cosmetic undulation above the sim's height (m).
inline constexpr float UndulationMaxM = 0.5f;
// How far the skirt reaches past each map edge (m): beyond the haze at every camera height.
inline constexpr float SkirtReachM = 6000.f;

// One mesh section with shared vertices and the per-vertex terrain weights above.
struct FChunk
{
	TArray<FVector> Vertices; // world space (cm), lifted by ContentionMapMesh::GroundLiftCm
	TArray<FVector> Normals;
	TArray<int32> Triangles; // front faces up (Unreal: (C - A) x (B - A) points along +Z)
	TArray<FLinearColor> Colours;
	TArray<FVector2D> Uv0;
	TArray<FVector2D> Uv1;
};

// Share of each terrain class (index = TerrainClass) among the up-to-four cells touching corner (I, J). Sums to 1.
TStaticArray<float, simcore::kTerrainClassCount> CornerWeights(const simcore::GameplayGrid& Grid, uint32 I, uint32 J);

// Cosmetic undulation (m, 0..UndulationMaxM) at sim point (X, Y): smooth value noise, a pure function of position.
float UndulationM(float XMetres, float YMetres);

// How much undulation a corner takes: 1 on open ground, fields, woods and marsh; 0 if any touching cell is road,
// built-up or water, so roads, yards and ponds stay at the sim's height.
float UndulationMask(const TStaticArray<float, simcore::kTerrainClassCount>& Weights);

// Height (m, not lifted) of the drawn surface at corner (I, J): the sim's corner height plus masked undulation.
float CornerSurfaceM(const simcore::GameplayGrid& Grid, uint32 I, uint32 J);

// Height (m, not lifted) of the drawn surface under sim point (X, Y), interpolated on the same two triangles per cell
// that BuildChunks draws (diagonal from corner (I, J) to (I + 1, J + 1)), so it matches the mesh exactly. Points off
// the map clamp to the edge.
float SurfaceHeightM(const simcore::GameplayGrid& Grid, float XMetres, float YMetres);

// Every corner's surface height computed once, for lookups every frame (each soldier asks where the ground is).
// At() gives exactly what SurfaceHeightM gives for the grid it was built from.
struct FSurfaceHeights
{
	uint32 Width = 0;  // cells
	uint32 Height = 0; // cells
	TArray<float> Corners; // (Width + 1) x (Height + 1), row by row: CornerSurfaceM

	static FSurfaceHeights Build(const simcore::GameplayGrid& Grid);
	float At(float XMetres, float YMetres) const;
};

// The map's surface in square chunks of up to ChunkCells x ChunkCells cells (one component each, so they cull).
// Neighbouring chunks share their edge vertices' positions exactly (no cracks).
TArray<FChunk> BuildChunks(const simcore::GameplayGrid& Grid, uint32 ChunkCells = 64);

// The countryside around the map: a ring from each edge out to SkirtReachM, its rows spaced finely near the map and
// coarsely far out. Its inner edge has the map surface's edge vertices exactly. Roads and tracks run on straight out of
// the map; other classes fade to open ground within a few tens of metres; far out the ground rolls into low hills.
FChunk BuildSkirt(const simcore::GameplayGrid& Grid);
} // namespace ContentionTerrain
