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
//
// With vector layers (#883, FVectorLayers: the map's field polygons, road, track and hedge lines, desire lines and
// gates) the same four channels are cut from the shapes themselves instead of from 2 m grid cells, so a field edge,
// a road edge or a worn strip is where the polygon or line is, to a texel (0.5 m), and a second texture, "Detail"
// (FMask::Detail, the material's "GroundMask2"), carries what cells cannot:
//   R  signed distance to the asphalt edge: 0.5 on the edge, 0 at -DetailReachM (inside), 1 at +DetailReachM (out)
//   G  the same for tracks, gates and paths
//   B  mown lawn: 255 on lawn (a threshold of the paint's bilinear lawn share, so the edge is not a 2 m ramp)
//   A  wheel ruts: 255 on the two ruts through each field gate
// and "Moisture" (FMask::Moisture, "GroundMoisture"; MoistureTexelM per texel): R wetter (255) or drier (0) ground
// from the terrain height against its 40 m neighbourhood, the distance to water and marsh, and broad patches of noise.
namespace ContentionGroundMask
{
inline constexpr int32 TexelsPerCell = 4;         // 0.5 m
inline constexpr float WearReachM = 2.5f;         // worn strip beside roads and tracks
inline constexpr float BuildingWearReachM = 3.0f; // and round building outlines
inline constexpr float HedgeFootReachM = 1.6f;
inline constexpr float FieldEdgeMaxM = 12.f;      // B = 255 at this distance in and beyond
inline constexpr float DetailReachM = 8.f;        // Detail R, G: signed distance range, either side of the edge
inline constexpr float DesireReachM = 0.9f;       // a worn desire line is about a metre wide
inline constexpr float MoistureTexelM = 4.f;
inline constexpr float MoistureHollowM = 40.f;    // the neighbourhood a rise or a hollow is measured against
inline constexpr float MoistureWaterReachM = 70.f;
inline constexpr float MoisturePatchGain = 1.1f;  // amplitude of the 60 m / 25 m wet and dry patches (of 0..1)

struct FMask
{
	int32 Size = 0;     // texels along each side (the map is square)
	float TexelM = 0.f; // metres per texel
	TArray<FColor> Texels; // Size x Size, row by row from sim y = 0; FColor channels R, G, B, A as above (bgra storage)
	TArray<FColor> Detail; // same layout; empty without vector layers
	int32 MoistureSize = 0; // texels along each side of Moisture; 0 without vector layers
	TArray<FColor> Moisture; // MoistureSize x MoistureSize, MoistureTexelM per texel, R as above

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

// A line with a half width (metres): a road, a track, a hedge, a worn strip.
struct FPolyline
{
	TArray<FVector2f> Pts;
	float HalfWidthM = 0.f;
};

// A field gate: where its track meets the field's edge (At) and the way in (unit, from outside into the field).
struct FGate
{
	FVector2f At = FVector2f::ZeroVector;
	FVector2f In = FVector2f(1.f, 0.f);
};

// The map's own shapes (sim metres), for the mask's vector pass (#883). Built by ContentionDressing::GroundVectors.
struct FVectorLayers
{
	TArray<TArray<FVector2f>> FieldPolys; // field-class polygons, fields and garden plots
	TArray<FPolyline> Roads;
	TArray<FPolyline> Tracks;             // tracks, gates and paths
	TArray<FPolyline> Hedges;             // hedge and wall lines (half width 1 m, a 2 m cell)
	TArray<FPolyline> Desire;             // worn strips between doors, sheds and gates
	TArray<FVector2f> Mud;                // spill from track ends onto road or field (radius MudRadiusM)
	TArray<FGate> Gates;
	TArray<float> LawnCorners;            // paint's lawn share per grid corner, (cells + 1)^2; empty = no lawn
	bool IsEmpty() const { return FieldPolys.IsEmpty() && Roads.IsEmpty() && Tracks.IsEmpty(); }
};
inline constexpr float MudRadiusM = 5.f;
inline constexpr float RutOffsetM = 0.75f;  // each rut this far off the gate track's line
inline constexpr float RutHalfWidthM = 0.22f;
inline constexpr float RutLengthInM = 14.f; // into the field
inline constexpr float RutLengthOutM = 6.f;

// Signed distance (metres) from each texel centre of an N x N mask of TexelM texels to the nearest line's edge (the
// distance to the line less its half width), min over Lines, capped at Reach. A negative value is inside the line.
TArray<float> LineDistance(int32 N, float TexelM, const TArray<FPolyline>& Lines, float ReachM);

// True when P is inside the ring (even-odd).
bool PointInRing(const TArray<FVector2f>& Ring, FVector2f P);

// The mask for a map: the grid's terrain and features, and the buildings' outlines (sim metres, each a closed ring
// without the repeated first point).
FMask Build(const simcore::GameplayGrid& Grid, const TArray<TArray<FVector2f>>& BuildingOutlines,
	const FVectorLayers* Vectors = nullptr);
} // namespace ContentionGroundMask
