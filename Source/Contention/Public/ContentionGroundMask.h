#pragma once

#include "CoreMinimal.h"
#include "simcore/grid.h"

// The ground detail mask (#665): one texel per half metre over the whole map, baked at load from the sim's grid and the
// map's building outlines, read by the terrain material (tools/unreal/setup_battle_map.py, M_Terrain). The terrain
// mesh carries class shares per 2 m cell corner, which is too coarse for field edges, rows and worn strips; this is
// the detail layer. Presentation only (CLAUDE.md rule 3): a pure function of the map, never read by the sim.
//
// Channels (the material's "GroundMask" texture, linear, bilinear, clamped):
//   R  wear: 255 on a building footprint, a road or a track, falling to 0 at WearReachM (tracks and roads) or
//      BuildingWearReachM (buildings) out from it. Bare, trodden ground in the material.
//   G  field: 0 off fields; on a field 1 + hash (0..126, per field), plus 128 when the field's rows run along x (its
//      long side east-west). See FieldRowsAlongX / FieldHash.
//   B  metres in from the field's edge (a field is its Field cells without hedge, wall or building), / FieldEdgeMaxM.
//   A  hedge foot: 255 on a hedge or wall cell, falling to 0 at HedgeFootReachM out from it.
namespace ContentionGroundMask
{
inline constexpr int32 TexelsPerCell = 4;         // 0.5 m
inline constexpr float WearReachM = 2.5f;         // worn strip beside roads and tracks
inline constexpr float BuildingWearReachM = 3.0f; // and round building outlines
inline constexpr float HedgeFootReachM = 1.6f;
inline constexpr float FieldEdgeMaxM = 12.f;      // B = 255 at this distance in and beyond

struct FMask
{
	int32 Size = 0;     // texels along each side (the map is square)
	float TexelM = 0.f; // metres per texel
	TArray<FColor> Texels; // Size x Size, row by row from sim y = 0; FColor channels R, G, B, A as above (bgra storage)

	FColor At(int32 X, int32 Y) const { return Texels[FMath::Clamp(Y, 0, Size - 1) * Size + FMath::Clamp(X, 0, Size - 1)]; }
	FColor AtM(float XMetres, float YMetres) const
	{
		return At(FMath::FloorToInt32(XMetres / TexelM), FMath::FloorToInt32(YMetres / TexelM));
	}
};

inline bool FieldRowsAlongX(uint8 G) { return G >= 128; }
inline int32 FieldHash(uint8 G) { return (G & 127) - 1; }

// Chamfer distance in texels from every texel of an N x N grid to the nearest texel where Source holds (0 on Source).
// Capped at Cap. Orthogonal step 1, diagonal 1.4142.
TArray<float> ChamferDistance(int32 N, const TArray<uint8>& Source, float Cap);

// The mask for a map: the grid's terrain and features, and the buildings' outlines (sim metres, each a closed ring
// without the repeated first point).
FMask Build(const simcore::GameplayGrid& Grid, const TArray<TArray<FVector2f>>& BuildingOutlines);
} // namespace ContentionGroundMask
