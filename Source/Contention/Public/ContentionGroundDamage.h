#pragma once

#include "CoreMinimal.h"
#include "ContentionTerrainMesh.h"
#include "simcore/grid.h"

// The battle ground follows the sim's ground offsets (#853, docs/design/destruction-v2.md 9 and 11.4): crater depth and
// rubble spill. The sim gives one offset in whole centimetres per 2 m cell (World::groundOffsetCm); this keeps its own copy,
// draws the surface between cell centres on fine tiles (16 m a side, 0.25 m between vertices) that replace the coarse chunk
// triangles under them, and answers "how high is the ground here" for everything that stands on it.
//
// Presentation only (CLAUDE.md rule 3): nothing here is read back by the sim. The shape between cell centres (a rounded
// bowl) is cosmetic; the crater rim, spoil, scorch and the rubble pieces are the art's.
namespace ContentionGroundDamage
{
// A tile is TileCells x TileCells cells (16 m); a coarse terrain chunk (64 cells) holds a whole number of them.
inline constexpr int32 TileCells = 8;
// Vertex steps per 2 m cell on a fine tile: 8 is 0.25 m between vertices (Codex's trial, #833).
inline constexpr int32 StepsPerCell = 8;
// Tiles rebuilt and uploaded per frame; the rest wait their turn (the sim's own cell offsets already apply to units).
inline constexpr int32 TilesPerFrame = 4;

// The offset (m) of the drawn ground under sim point (X, Y) from per-cell offsets (cm) given by CellCm(X, Y): between cell
// centres, with a smoothstep across each cell, so a crater is a rounded bowl and not a pyramid. FOffsets::OffsetM is this over its
// own copy; #1116's surface bursts call it over the sim's offsets with the hit's own crater cells left out.
template <typename FCellCm>
float BlendOffsetM(float XMetres, float YMetres, FCellCm&& CellCm)
{
	const float CellSizeM = static_cast<float>(simcore::kCellSizeM);
	// Cell centres sit half a cell in from the cell edges.
	const float U = XMetres / CellSizeM - 0.5f;
	const float V = YMetres / CellSizeM - 0.5f;
	const int32 I = FMath::FloorToInt32(U);
	const int32 J = FMath::FloorToInt32(V);
	const float FU = FMath::SmoothStep(0.f, 1.f, U - static_cast<float>(I));
	const float FV = FMath::SmoothStep(0.f, 1.f, V - static_cast<float>(J));
	const float Low = FMath::Lerp(static_cast<float>(CellCm(I, J)), static_cast<float>(CellCm(I + 1, J)), FU);
	const float High = FMath::Lerp(static_cast<float>(CellCm(I, J + 1)), static_cast<float>(CellCm(I + 1, J + 1)), FU);
	return FMath::Lerp(Low, High, FV) * 0.01f;
}

// The ground offset (cm) of every cell, copied from the sim.
class FOffsets
{
public:
	void Reset(uint32 InWidth, uint32 InHeight);
	uint32 Width() const { return W; }
	uint32 Height() const { return H; }
	int32 TilesX() const { return static_cast<int32>((W + TileCells - 1) / TileCells); }
	int32 TilesY() const { return static_cast<int32>((H + TileCells - 1) / TileCells); }

	// 0 outside the grid.
	int32 Get(int32 X, int32 Y) const;
	// True if the value changed.
	bool Set(int32 X, int32 Y, int32 Cm);
	int32 NonZeroCells() const { return NonZero; }

	// The offset (m) of the drawn ground under sim point (X, Y): between cell centres, with a smoothstep across each
	// cell so a crater is a rounded bowl and not a pyramid; 0 beyond the cells next to a non-zero one.
	float OffsetM(float XMetres, float YMetres) const;

	// A tile is drawn finely when a cell in it, or in the ring of cells around it, has an offset: the surface inside a tile
	// reads exactly those cells, so a tile whose ring is flat has a flat edge and meets the coarse mesh without a crack.
	bool TileActive(int32 TileX, int32 TileY) const;

private:
	uint32 W = 0;
	uint32 H = 0;
	int32 NonZero = 0;
	TArray<int16> Cm;
};

// Tiles waiting to be rebuilt: each once, in the order they were first asked for.
class FTileQueue
{
public:
	// The tiles whose surface reads cell (X, Y): the ones holding it and its neighbours.
	void AddCell(const FOffsets& Field, int32 X, int32 Y);
	void AddTile(int32 TileX, int32 TileY, int32 TilesX);
	// Up to Max tiles as (TileX, TileY), oldest first.
	void Pop(int32 Max, int32 TilesX, TArray<FIntPoint>& Out);
	int32 Num() const { return Order.Num(); }

private:
	TArray<int32> Order;
	TSet<int32> Queued;
};

// The fine surface of tile (TileX, TileY): the coarse surface (Surface, what DrawnGroundM gives without damage) plus the field,
// on a regular grid of StepsPerCell vertices per cell, same diagonal as the coarse mesh, terrain weights and paint carried
// over. A tile at the map edge is clipped to the grid. World space in cm, lifted like the coarse terrain.
ContentionTerrain::FChunk BuildTile(const simcore::GameplayGrid& Grid, const ContentionTerrain::FSurfaceHeights& Surface,
	const ContentionTerrain::FPaint* Paint, const FOffsets& Field, int32 TileX, int32 TileY, int32 Steps = StepsPerCell);
// The same with ExtraM(X, Y) (m) added to every vertex's height and slope (#1284: Codex's Alloy lane landform, ContentionAlloy). The
// caller keeps ExtraM at 0 on every edge the tile shares with a tile drawn without it, so the two meet without a crack.
ContentionTerrain::FChunk BuildTile(const simcore::GameplayGrid& Grid, const ContentionTerrain::FSurfaceHeights& Surface,
	const ContentionTerrain::FPaint* Paint, const FOffsets& Field, int32 TileX, int32 TileY, int32 Steps,
	TFunctionRef<float(float, float)> ExtraM);

// The triangles of a coarse chunk (cells [X0, X0 + CellsX) x [Y0, Y0 + CellsY), six indices per cell in row order, as
// ContentionTerrain::BuildChunks writes them; with Steps > 1 the chunk is subdivided and CellsX, CellsY count quads, Steps per sim cell) without the cells that lie in a tile for which IsActive is true.
TArray<int32> TrianglesWithHoles(const TArray<int32>& Triangles, int32 X0, int32 Y0, int32 CellsX, int32 CellsY,
	TFunctionRef<bool(int32, int32)> IsActive, int32 Steps = 1);
// Crater spacing (#904): a shell's blast marks every ground cell in its radius, so one 81 mm round drew a rosette of 4-8
// craters, one per 2 m cell (r12-r14 barrage). A crater is drawn only where no crater already drawn lies within CraterMergeM;
// a small crater also yields to a large one, a large one only to a large one. Presentation only: the sim's cells keep
// their own states. The cost: two shells landing within 6 m of each other show one crater.
inline constexpr float CraterMergeM = 6.f; // 3 m still left a 2 x 2 group per 81 mm shell (r14)

class FCraterSpacing
{
public:
	// True (and remembered) when a crater of this size is to be drawn at CentreM (metres); false when one already drawn
	// stands for it.
	bool Claim(FVector2f CentreM, bool bLarge)
	{
		const auto Near = [CentreM](const TArray<FVector2f>& Drawn)
		{ return Drawn.ContainsByPredicate([CentreM](const FVector2f& D) { return FVector2f::DistSquared(D, CentreM) < CraterMergeM * CraterMergeM; }); };
		if (Near(DrawnM[1]) || (!bLarge && Near(DrawnM[0])))
		{
			return false;
		}
		DrawnM[bLarge ? 1 : 0].Add(CentreM);
		return true;
	}

private:
	TArray<FVector2f> DrawnM[2]; // small, large
};
} // namespace ContentionGroundDamage
