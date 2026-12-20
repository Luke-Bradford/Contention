#pragma once

#include "CoreMinimal.h"
#include "ContentionGroundMask.h"

// Field entrances and cut pasture on Brodek Vale (#1188): the engine side of Codex's private field-entrance and pasture studies
// (tools/art/court/MARL.md, PASTURE.md; #1179, #1183), fed from the map's own shapes instead of the study's staged strip.
//
// - A turnout (field gateway) is a run of a field's edge that a track or road reaches with no hedge or wall in the way. Its wheel
//   paths come in from the lane on two turns, one from each way along it, tangent to the lane, then run on into the field and
//   fade. These are the ground's wheel paths, the same for every game on the map; live tread marks from the sim's vehicles are
//   #855's.
// - The material pass: the wheel paths, their wear and the broken turf beside the turns, rasterised once into a map-wide mask
//   that Vale's ground material reads (FTraffic::Rasterise; tools/unreal/import_vale_ground.py builds the reader).
// - The plant pass: per cosmetic plant, from its place only (land use, the ground's wetness, the drawn slope, how far it is from
//   traffic, a hedge or a sim tree): kept or not, cropped or left long, and leaning downhill. It only removes, shortens and leans:
//   nothing is added and nothing is drawn taller than before, so no new visual cover (the sim's trees, cover and line of sight
//   are unchanged, CLAUDE.md rule 3).
//
// Presentation only: nothing here is read by the sim. Plain functions and classes: no world, no mesh, no texture.
namespace ContentionPasture
{
using ContentionGroundMask::FPolyline;

// Turnouts.
inline constexpr float MinFieldAreaM2 = 3000.f; // a garden bed is not a field with a gateway
inline constexpr float EdgeStepM = 1.f;         // a field's edge is tested every metre
inline constexpr float TrackReachM = 5.f;       // an edge point this close to a track's or road's edge is reached from it
inline constexpr float HedgeClearM = 2.f;       // and open when no hedge or wall line's edge is this close
inline constexpr float MinOpenM = 6.f;          // the shortest open run that is a gateway
inline constexpr float MouthMaxM = 12.f;        // a longer open run (an unhedged roadside) still gets one gateway this wide

// Wheel paths.
inline constexpr float GaugeM = 1.8f;    // wheel centre to wheel centre (a farm tractor)
inline constexpr float RutHalfM = 0.24f; // the compacted path's half width
inline constexpr float TurnLeadM = 10.f; // a turn leaves the lane this far along it from the gateway
inline constexpr float FieldRunM = 24.f; // the paths run this far into the field, fading
inline constexpr float WanderM = 0.25f;  // their sideways wander in the field (no ruler-straight lines)
inline constexpr float WanderWaveM = 17.f;
inline constexpr float SideTurnWear = 0.55f; // the less used of the two turns (the main one is 1)
inline constexpr float ApronM = 1.1f;        // broken turf and gravel this far outside the outer wheel path of a turn
inline constexpr float StepM = 0.5f;         // wheel lines are sampled every half metre

// The mask (FTraffic::Rasterise): one texel per MaskTexelM over the whole map, linear, bilinear, clamped.
//   R  distance from the texel centre to the nearest wheel line's centre, 0..MaskReachM -> 0..255 (bilinear keeps a rut's
//      edge sharper than a texel)
//   G  that nearest line's wear there, 0..1 (1 at the gateway, fading into the field; the side turn less)
//   B  broken turf and gravel beside the turns, 0..1
//   A  0 (spare)
inline constexpr float MaskTexelM = 0.5f;
inline constexpr float MaskReachM = 2.f;

struct FTurnout
{
	FVector2f At = FVector2f::ZeroVector;     // the middle of the open edge run, on the field's edge (sim metres)
	FVector2f In = FVector2f(1.f, 0.f);       // unit, from the edge into the field
	FVector2f LaneAt = FVector2f::ZeroVector; // the nearest point of the way that reaches it
	FVector2f Along = FVector2f(1.f, 0.f);    // unit, the way's direction there
	float WidthM = 0.f;                       // the open run's length, capped at MouthMaxM
	int32 Field = -1;                         // index into the fields given to FindTurnouts
	int32 Way = -1;                           // index into the ways
};

// Every turnout of the map, in field order then edge order. Fields under MinFieldAreaM2 are skipped. Ways are tracks and roads;
// hedges are hedge and wall lines (their half widths are used).
TArray<FTurnout> FindTurnouts(const TArray<TArray<FVector2f>>& Fields, const TArray<FPolyline>& Ways, const TArray<FPolyline>& Hedges);

// A drawn line with a wear per point: a turn's or the field run's centre, or one of their wheel paths.
struct FPath
{
	TArray<FVector2f> Pts;
	TArray<float> Wear; // one per point, 0..1
	bool bTurn = false; // a turn from the lane (its outer side gets the apron), or the run into the field
};

// A turnout's centre paths: two turns (one from each way along the lane, the main one picked by Seed) and the run into the field.
TArray<FPath> CentrePaths(const FTurnout& T, uint32 Seed);
// The two wheel paths of a centre path, GaugeM apart, with its wear.
TArray<FPath> WheelPaths(const FPath& Centre);

// A stable hash of a place (to a centimetre) and a salt (a record index, a seed).
uint32 PlaceHash(FVector2f P, uint32 Salt);

// Distance from P to segment AB and where along it (0..1).
float SegmentDistance(FVector2f P, FVector2f A, FVector2f B, float& OutT);

// A bucket grid of line segments, each with a half width and the wear at its two ends, for "how far to the nearest edge" queries
// over many points. Segments are filed in every bucket their box, grown by Reach, touches, so a query within Reach is exact.
class FSegmentIndex
{
public:
	explicit FSegmentIndex(float InBucketM = 4.f, float InReachM = 3.f) : BucketM(InBucketM), ReachM(InReachM) {}
	void Add(FVector2f A, FVector2f B, float HalfWidthM, float WearA = 1.f, float WearB = 1.f);
	void AddLine(const FPolyline& Line);
	void AddPath(const FPath& Path, float HalfWidthM);
	// The distance from P to the nearest segment's edge (its centre distance less its half width; negative inside one), capped at
	// Reach when none is that close. OutWear: the nearest segment's wear there (0 when none).
	float EdgeDistance(FVector2f P, float* OutWear = nullptr) const;
	float Reach() const { return ReachM; }
	int32 Num() const { return Segs.Num(); }

private:
	struct FSeg
	{
		FVector2f A, B;
		float Half, WearA, WearB;
	};
	FIntPoint Bucket(FVector2f P) const;
	float BucketM, ReachM;
	TArray<FSeg> Segs;
	TMap<FIntPoint, TArray<int32>> Buckets;
};

// The traffic of a map: turnouts, their paths, the ways. Build once per map.
class FTraffic
{
public:
	void Build(const TArray<TArray<FVector2f>>& Fields, const TArray<FPolyline>& Ways, const TArray<FPolyline>& Hedges, uint32 Seed);
	const TArray<FTurnout>& Turnouts() const { return Gates; }
	const TArray<FPath>& Centres() const { return CentreLines; }
	const TArray<FPath>& Wheels() const { return WheelLines; }
	// Distance from P to the nearest edge of traffic: a wheel path or a way (track, road). Negative on one; capped at 3 m.
	float ClearM(FVector2f P) const;
	// Broken turf beside the turns at P, 0..1 (the mask's B).
	float ApronAt(FVector2f P) const;
	// The mask over a MapM square map (see the channel table above); row by row from sim y = 0, FColor (B, G, R, A storage).
	TArray<FColor> Rasterise(float MapM, int32& OutSize) const;

private:
	TArray<FTurnout> Gates;
	TArray<FPath> CentreLines;
	TArray<FPath> WheelLines;
	FSegmentIndex Clear{4.f, 3.f};   // wheel paths (half RutHalfM) and ways (their half widths)
	FSegmentIndex Aprons{4.f, 3.5f}; // turn centres (half 0), for ApronAt
};

// The broken turf at a distance D (metres) from a turn's centre with wear W: none on the crown between the wheels beyond a trace,
// full just outside the outer wheel path, gone ApronM further out.
float ApronFromCentre(float D, float W);

// The plant pass.
enum class ELayer : uint8
{
	Grass, // grass and rush clumps
	Shrub, // scrub: the woody regrowth
	Tree   // cosmetic trees of the planting (alders, fruit): only their roots are kept off traffic
};
enum class ELand : uint8
{
	Field, // cut pasture, stubble, plough (the grid's field class)
	Open,  // other open ground: rough grass
	Wet    // marsh
};

// Roots stay this far from a traffic edge (a wheel path's or way's), per layer. Stems may overhang a rut; roots may not.
inline constexpr float RootClearM[] = {0.15f, 1.0f, 2.0f};
// And this far from a sim tree's trunk (the sim's trees are authoritative: nothing grows into them).
inline constexpr float TreeClearM[] = {0.5f, 1.2f, 3.f};
// Codex's minimum spacing between centres within a layer (PASTURE.md: grass 0.281 m, shrubs 1.41 m; MARL.md: trees 4.1 m).
inline constexpr float LayerSpacingM[] = {0.281f, 1.41f, 4.1f};
inline constexpr float GrassFieldHeight = 0.55f; // cut pasture: a share of the clump's own height
inline constexpr float GrassOpenHeight = 0.8f;   // rough open ground
inline constexpr float ShrubDryHeight = 0.75f;   // regrowth on dry flat ground
inline constexpr float ShrubDryKeep = 0.35f;     // share of regrowth kept on dry, flat field ground
inline constexpr float MaxLeanDeg = 12.f;
// Wet ground (FSite::Moisture): Vale's substrate moisture is 0.01 on most of the map, 0.4 in the lane's wheel marks and 0.95 in
// the wet hollow (1 m means, #1188), so damp starts low.
inline constexpr float WetFrom = 0.25f;
inline constexpr float WetFull = 0.6f;

struct FSite
{
	ELand Land = ELand::Open;
	float ClearM = 3.f;    // FTraffic::ClearM
	float Apron = 0.f;     // FTraffic::ApronAt
	float SlopeDeg = 0.f;  // the drawn ground's slope
	FVector2f Downhill = FVector2f::ZeroVector; // unit (sim frame), or zero on the flat
	float Moisture = 0.f;  // 0 dry .. 1 wet: the ground's own wetness (Vale: the substrate's moisture)
	float HedgeM = 99.f;   // to the nearest hedge or wall line's edge
	float TreeM = 99.f;    // to the nearest sim tree's trunk
};

// Why a plant was not kept (FShape::Drop), for the log.
enum class EDrop : uint8
{
	None,
	Traffic, // root within RootClearM of a wheel path or a way
	Tree,    // root within TreeClearM of a sim tree
	Turf,    // broken turf beside a turn
	Dry      // regrowth thinned on dry, flat field ground
};

struct FShape
{
	bool bKeep = true;
	EDrop Drop = EDrop::None;
	float HeightScale = 1.f;           // times the plant's own height; never above 1
	float LeanDeg = 0.f;               // tilt from upright
	FVector2f LeanTo = FVector2f::ZeroVector; // unit, sim frame
};

// What the plant pass does to a ground cover clump of a dressing asset (dressing.json): grass is shaped (grass_rough, grass_verge,
// field_fallow, hedge_weeds); stubble, bracken, reeds and sedge keep their look and only their roots are kept off traffic and the
// sim's trees; anything else (logs, stumps) is left alone.
enum class ERole : uint8
{
	Untouched,
	ClearOnly,
	Shape
};
ERole CoverRole(const FString& Asset);

// How much "long" a grass site is, 0..1: a bank (slope), a hedge foot, the verge beside traffic, or wet ground.
float Longness(const FSite& S);
// The shape of a plant of Layer at S. Hash: the plant's stable place hash (a salt for thinning, the broken turf and wobble).
FShape Shape(ELayer Layer, const FSite& S, uint32 Hash);

// The world rotation that tilts a plant's up axis LeanDeg towards LeanTo (sim frame: y north, world -Y), after its yaw.
FQuat LeanQuat(FVector2f LeanTo, float LeanDeg);

// Minimum spacing within one layer: a candidate is refused when a kept centre is closer than SpacingM. Buckets SpacingM wide;
// a query looks at the 3x3 buckets round the point (negative coordinates floor, so the cells across x = 0 or y = 0 are neighbours).
class FSpacing
{
public:
	explicit FSpacing(float InSpacingM) : SpacingM(InSpacingM) {}
	bool IsFree(FVector2f P) const;
	void Add(FVector2f P);
	// IsFree then Add.
	bool TryAdd(FVector2f P);
	int32 Num() const { return Count; }

private:
	FIntPoint Bucket(FVector2f P) const;
	float SpacingM;
	int32 Count = 0;
	TMap<FIntPoint, TArray<FVector2f>> Buckets;
};

// A square byte grid of the ground's wetness (0 dry .. 255 wet), CellM a cell, first row at sim y = 0. Bilinear between cell
// centres, clamped at the edges. Empty: 0 (dry) everywhere, so a missing file adds no wet-ground growth.
struct FMoisture
{
	int32 Size = 0;
	float CellM = 1.f;
	TArray<uint8> Cells;
	// Size * Size bytes of a MapM square map, or false (left empty).
	bool Set(TArray<uint8>&& Bytes, float MapM);
	float At(FVector2f P) const;
};

// #1234: Vale ground trials. A trial delivery's two maps are imported beside the default ones under a variant tag
// (tools/unreal/import_vale_ground.py with CONTENTION_VALE_GROUND_VARIANT; vale_ground_rules.variant_names): the asset names for
// Tag, or false when Tag is not letters and digits (at most GroundVariantMax), which the Python refuses too. An empty tag names the
// default maps.
inline constexpr int32 GroundVariantMax = 24;
bool GroundVariantNames(const FString& Tag, FString& OutAlbedo, FString& OutSubstrate);
} // namespace ContentionPasture
