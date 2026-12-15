#pragma once

#include "CoreMinimal.h"
#include "Containers/StaticArray.h"
#include "simcore/grid.h"

namespace ContentionRelief
{
struct FRelief;
}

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

// Ground paint beyond the terrain classes (#293), one value set per grid corner, made from the map's dressing plan
// (ContentionDressing::PaintGround). Presentation only. Streams the material reads:
//   UV1.y = field kind (0 fallow, 1/3 stubble, 2/3 ploughed, 1 winter wheat; only where the field weight is > 0);
//   UV2 = (garden lawn, paving), shares of the built-up weight (the rest of it is a bare earth or mud yard);
//   UV3 = (verge grass, gravel shoulder), weights of their own that the open-ground share gives way to.
struct FPaint
{
	uint32 Width = 0;  // cells, as the grid
	uint32 Height = 0;
	TArray<float> FieldKind;  // (Width + 1) x (Height + 1), row by row
	TArray<FVector4f> Layers; // the same corners: Garden, Paving, Verge, Shoulder

	bool Fits(const simcore::GameplayGrid& Grid) const
	{
		const int32 N = static_cast<int32>((Grid.width() + 1) * (Grid.height() + 1));
		return Width == Grid.width() && Height == Grid.height() && FieldKind.Num() == N && Layers.Num() == N;
	}
};

// One mesh section with shared vertices and the per-vertex terrain weights above.
struct FChunk
{
	TArray<FVector> Vertices; // world space (cm), lifted by ContentionMapMesh::GroundLiftCm
	TArray<FVector> Normals;
	TArray<int32> Triangles; // front faces up (Unreal: (C - A) x (B - A) points along +Z)
	TArray<FLinearColor> Colours;
	TArray<FVector2D> Uv0;
	TArray<FVector2D> Uv1;
	TArray<FVector2D> Uv2;
	TArray<FVector2D> Uv3;
};

// Share of each terrain class (index = TerrainClass) among the up-to-four cells touching corner (I, J). Sums to 1.
TStaticArray<float, simcore::kTerrainClassCount> CornerWeights(const simcore::GameplayGrid& Grid, uint32 I, uint32 J);

// Packs the weights and the paint of one vertex into the streams the material reads (the layout above), for every mesh that
// draws ground: the chunks, the skirt and the fine damage tiles (ContentionGroundDamage).
void PushWeights(FChunk& Out, const TStaticArray<float, simcore::kTerrainClassCount>& Weights, float FieldKind = 0.f,
	const FVector4f& Layers = FVector4f::Zero());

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
// At() gives exactly what SurfaceHeightM gives for the grid it was built from, unless a relief is laid over it (#933).
// With Steps > 1 the corners lie every CellM / Steps metres (the drawn mesh is subdivided the same way), and a relief's
// target heights are mixed in at each of them: this is the one height function for everything that stands on the ground.
struct FSurfaceHeights
{
	uint32 Width = 0;  // sim cells
	uint32 Height = 0; // sim cells
	uint32 Steps = 1;  // corners per cell edge
	TArray<float> Corners; // (Width * Steps + 1) x (Height * Steps + 1), row by row

	// A relief that does not fit (invalid) is ignored. Steps is clamped to 1..8.
	static FSurfaceHeights Build(const simcore::GameplayGrid& Grid, const ContentionRelief::FRelief* Relief = nullptr,
		uint32 Steps = 1);
	float At(float XMetres, float YMetres) const;
	float StepM() const;
	bool Fits(const simcore::GameplayGrid& Grid) const;
};

// The map's surface in square chunks of up to ChunkCells x ChunkCells cells (one component each, so they cull).
// Neighbouring chunks share their edge vertices' positions exactly (no cracks).
// With a Paint that fits the grid its values go into UV1.y, UV2 and UV3; without one they are zero.
// With Heights that fit the grid the surface is drawn at its Steps (a vertex every CellM / Steps metres, weights and paint
// blended between the sim corners) and a chunk holds ChunkCells * Steps quads a side, in row order, six triangles each.
TArray<FChunk> BuildChunks(const simcore::GameplayGrid& Grid, uint32 ChunkCells = 64, const FPaint* Paint = nullptr,
	const FSurfaceHeights* Heights = nullptr);

// The countryside around the map: a ring from each edge out to SkirtReachM, its rows spaced finely near the map and
// coarsely far out. Its inner edge has the map surface's edge vertices exactly. Roads and tracks run on straight out of
// the map; other classes fade to open ground within a few tens of metres; far out the ground rolls into low hills.
// The paint carries on from the nearest map corner: field kinds, verges and shoulders run on with the roads, gardens and
// paving fade with the built-up share.
FChunk BuildSkirt(const simcore::GameplayGrid& Grid, const FPaint* Paint = nullptr);
} // namespace ContentionTerrain
