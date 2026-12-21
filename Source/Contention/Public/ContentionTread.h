#pragma once

#include "CoreMinimal.h"
#include "Templates/Function.h"
#include "Templates/UniquePtr.h"

class UObject;
class UTexture2D;

// Codex's Ardent track contact (#1235; tools/art/court/TREAD.md, RIDE.md, tread_contact.h, tread_field.h, ride.h, ride_contact.h),
// used as he ships it. Presentation only (rule 3): the sim reads none of it, and nothing here asks the sim anything it did not
// already decide; the battle view feeds it the poses the local player saw.
//
// - The seat (RIDE.md): the hull of a drawn ADC tank is fitted to the drawn ground under its two belts by CourtRide::solve, a
//   geometric fit with limited wheel travel and a belt that spans dips: a pivot height, a pitch and a roll. The turret, the gun,
//   the fittings, the plates and the firing origins are all under the hull's transform, so they tilt with it.
// - The marks (TREAD.md): one CourtTread::Trail per observed tank stamps belt impressions into a bounded set of 16 m pages
//   (CourtTread::Field, 16 texels a metre, LRU reuse) from consecutive observed sim ticks. Each print is kept in proportion to the
//   most support a fitted shoe gave its texel in the seen stretch (CourtRide::contacts; RIDE.md: "apply support to incoming ink
//   before retaining it"; ride_bake.contact_mask scales by the maximum over the drive), so ink laid at the raised front of the run
//   waits until a shoe reaches it, and a texel no shoe touches (a dip the belt spans) is never kept. A square window of the
//   pages around the camera is drawn by M_ValeGround's tread pass (tools/art/court/tread_material.py, bound by
//   tools/unreal/import_vale_ground.py): TreadMask, TreadArea (west m, south m, 1 / width m, 0), TreadAmount.
// - The plants: the Vale planting's grass clumps over fresh prints are pressed down from the retained pressure at the root and
//   four points round it (tread_grade.pressure, tread_study.Passage.blades), and stood up again when their page is reused.
//
// Viewer permission (TREAD.md 2): a tank is observed only on a tick it is drawn for the local player (fog of war); a hidden tick
// resets its trail, so no print ever joins two seen stretches across unseen movement. Our fog hides units, not ground, so a
// receiving texel is refused only for what the ground is (water, marsh, a feature's cell, off the map). At display time the whole
// layer belongs to the viewer it was observed for: a change of local player, of the fog switch, a rewind or a fresh battle clears
// it (and stands every pressed plant up).
namespace ContentionTread
{
inline constexpr int32 TexelsPerM = 16;     // CourtTread::density (static_assert in the .cpp)
inline constexpr int32 PageTexels = 256;    // CourtTread::pageSide: a 16 m page
inline constexpr int32 MapTexels = 16384;   // CourtTread::Field::side: Vale's 1 km at 16 texels a metre
inline constexpr int32 WindowTexels = 2048; // the drawn window: 128 m, 8 x 8 pages, linear RGBA8
inline constexpr int32 WindowMips = 8;      // 2048 .. 16 texels: mip 7 is a metre a texel at 1/16 the window
inline constexpr float WindowM = static_cast<float>(WindowTexels) / TexelsPerM;
// The window moves (by whole pages) once the camera's ground focus is more than this far from its centre.
inline constexpr float RecentreM = 24.f;
// Page pools Contention.TreadPages may choose (Codex's trial: 24 dropped fresh marks under 32 tanks, 96 held them, TREAD.md).
inline constexpr int32 PageBudgets[] = {24, 48, 96, 192};
inline constexpr int32 DefaultPageBudget = 96;

// The 16 m page a map point is on, as one key (page x + 4096 page y), for indexing what stands on the ground by page.
inline int32 PageKey(FVector2f AtM)
{
	return FMath::FloorToInt32(AtM.X * TexelsPerM / PageTexels) + 4096 * FMath::FloorToInt32(AtM.Y * TexelsPerM / PageTexels);
}

// What a receiving texel is (TREAD.md 3: "classify the surface at the sample, not the hull centre").
enum class EBed : uint8
{
	None,  // water, marsh, a feature's cell, off the map: no print
	Turf,  // grass: open ground, verges, fallow, stubble, wheat
	Soil,  // tracks and ploughed fields
	Paving // roads, yards, built-up ground: rubber scuffs only
};
// TREAD.md 3's trial wetness for the decorative mark: turf 0.22, soil 0.47, paving 0.
CONTENTION_API double BedWet(EBed Bed);
// The bed for the grid's terrain class index (simcore::TerrainClass), a ploughed field (dressing field kind 2/3) and whether the
// cell holds a feature (hedge, wall, building, prop, ruin).
CONTENTION_API EBed BedFor(uint8 TerrainClass, bool bPloughed, bool bFeature);

// A map yaw (radians from +X east towards +Y north, Codex's frame) from an Unreal yaw in degrees (ContentionCoords::YawOf).
CONTENTION_API double MapYaw(float UnrealYawDeg);

// The hull's world rotation for a ride fit (CourtRide::Rig: pitch nose-up and roll left-side-up, radians) at UnrealYawDeg. Built
// from Codex's own local axes (ride_contact.h: forward, left, up), so no Unreal sign convention is assumed. Unit quaternion.
CONTENTION_API FQuat SeatRotation(float UnrealYawDeg, double PitchRad, double RollRad);

// Drawn ground height in metres at a map point (NaN where there is none: off the map). The same frame the hull stands in.
using FHeightFn = TFunctionRef<double(double XM, double YM)>;
using FBedFn = TFunctionRef<EBed(double XM, double YM)>;

// One ride fit (CourtRide::solve) at a pose. False when Codex's solver refuses it (an unknown sample, a bank too steep, three raises
// not enough): then keep the last good seat.
struct FSeat
{
	double HeightM = 0.0;
	double PitchRad = 0.0;
	double RollRad = 0.0;
};
CONTENTION_API bool Seat(double XM, double YM, double YawRad, FHeightFn Height, FSeat& Out);

// Counts since the layer was made (Reset keeps them), for the run summary and the cost windows.
struct FStats
{
	int64 Observed = 0;     // vehicle ticks offered
	int64 Hidden = 0;       // of them, not drawn for the local player (trail reset)
	int64 Printed = 0;      // of them, with new ink before the support gate
	int64 InkTexels = 0;    // texels offered by the trails
	int64 KeptTexels = 0;   // of them, supported by a fitted shoe and written
	int64 Fits = 0;         // ride fits for support (failures in FitsFailed)
	int64 FitsFailed = 0;
	int64 Evicted = 0;      // pages reused for newer ink (LRU)
	int64 Resets = 0;       // whole-layer clears
	int64 Recentres = 0;    // window moves (each repacks and sends the pages with ink, before or after)
	int64 UploadBytes = 0;  // texel bytes sent to the GPU, every mip
	int64 Uploads = 0;      // UpdateTextureRegions calls
	double ObserveSeconds = 0.0; // trails, fits, support and page writes
	double TrailSeconds = 0.0;   // of it: the trails' prints into the ledgers
	double SupportSeconds = 0.0; // the support fits and their shoe contacts
	double RetainSeconds = 0.0;  // the supported ink into the pages and the window
	double PruneSeconds = 0.0;   // the ledgers pruned behind the hulls
	double PackSeconds = 0.0;    // window repacks, mips and copies for upload
	double WorstTickMs = 0.0;    // the costliest single tick's Observe calls together
	int32 PagesUsed = 0;
	int32 PageBudget = 0;
};

class CONTENTION_API FLayer
{
public:
	explicit FLayer(int32 PageBudget);
	~FLayer();
	FLayer(const FLayer&) = delete;
	FLayer& operator=(const FLayer&) = delete;

	int32 PageBudget() const;
	// Clears every page, trail and the window (to neutral), and reports every page as cleared (TakeChanges).
	void Reset();
	// One observed sim tick of one tank (Key: its soldier index). bVisible false resets its trail and support (TREAD.md 2: "call
	// with visibility false or reset on lost contact"). Ticks must rise by one to join prints; anything else starts a new stretch.
	void Observe(uint32 Key, int64 Tick, double XM, double YM, double YawRad, bool bVisible, FBedFn Bed, FHeightFn Height);
	// Closes one tick's observations (the worst-tick timer).
	void EndTick();

	// The window: moved by whole pages when FocusM is more than RecentreM from its centre (only the window pages with ink before or
	// after the move are repacked and sent again). True if it moved.
	bool Recentre(FVector2f FocusM);
	// TreadArea for the material: west m, south m, 1 / width m, 0.
	FLinearColor Area() const;
	FIntPoint WindowOrigin() const; // SW corner, map texels
	// The window texture (made on first call, linear BGRA8, WindowMips mips, clamped), Outer its owner.
	UTexture2D* Texture(UObject* Outer);
	// Sends what changed since the last call (every level of each dirty rectangle). Returns the bytes sent.
	int64 Upload();

	// tread_grade.pressure at a map point: retained pressure over the root and four points 2 texels round it, the root counted three
	// times, times 1.48, at most 1. Reads the pages; never allocates or refreshes one.
	float Pressure(FVector2f AtM) const;
	// #1285: whether the 16 m page under a map point holds retained ink now (a page the pool has not given away).
	bool HasPage(FVector2f AtM) const;
	// The ground (map metres) with new ink, and the pages cleared (reused or reset), since the last call. OutInk (optional, #1285):
	// the texels written, one box per page per call (the union of that page's new ink, a texel's own square each), for the
	// refined ground that sinks under it.
	void TakeChanges(TArray<FBox2f>& OutInked, TArray<FBox2f>& OutCleared, TArray<FBox2f>* OutInk = nullptr);

	const FStats& Stats() const;
	// The CPU window texel at a map texel (neutral outside the window), for the tests.
	FColor WindowTexel(int32 MapX, int32 MapY, int32 Mip = 0) const;
	// The pages' texel at a map texel, encoded as the window draws it (neutral where no page holds it), for the tests.
	FColor PageTexel(int32 MapX, int32 MapY) const;

private:
	struct FImpl;
	TUniquePtr<FImpl> Impl;
};

// Neutral: undisturbed ground (TREAD.md 3: R = 255 - compression, G turned earth, B loose straw, A 255).
inline const FColor Neutral(255, 0, 0, 255);
// A clump's shape for a pressure (tread_study.Passage.blades): none below 0.07; else wider by 0.23 f and lower by 0.87 f.
inline constexpr float BendFrom = 0.07f;
CONTENTION_API FVector BendScale(float Force);

// #1285, Codex's Strike study (tools/art/court/STRIKE.md, strike_ground.py, reed_contact.py, tread_grade.py, sod_ground.py,
// strike_study.py), as a trial behind Contention.TreadStrike. Map metres; headings are map yaws (radians from +X towards +Y).
//
// The stems (strike_ground.bend with strike_study.Passage.contact at sod=True): a clump's load is the most of
//   - the wheel (reed_contact.crush): retained pressure at its root and at eight points r = min(0.79, 0.54 w) round it, those x 0.87;
//   - the belly (tread_grade.scrub_contact): 1 - clearance / 0.72 from the hull's 3.32 x 1.92 m half box, x 0.52 for grass;
//   - the projected belt: 1 - outside / reach, outside the shoe run (2.98 m behind to 2.79 m ahead of the centre, 1.49 m to either
//     side, 0.282 m half wide), reach = 0.12 + min(0.89, 0.54 w): a run over a hollow brushes tall stems without a soil mark;
// times 1.38 (the sod layer), at most 1. w is the clump's planted width (its scale). Poses only within 5 m (both axes) count.
struct FBrush
{
	float Load = 0.f;
	double HeadingRad = 0.0; // the pose's heading that gave the load: a clump loaded past StrikeLayFrom lies along it
};
// Belly and belt of one observed pose on a clump (no pressure; StrikeWheel is the pressure part).
CONTENTION_API FBrush StrikeBrush(FVector2f PlantM, float Width, double XM, double YM, double YawRad);
CONTENTION_API float StrikeWheel(TFunctionRef<float(FVector2f AtM)> Pressure, FVector2f PlantM, float Width);
// The clump's load from its wheel and its best brush: min(1, 1.38 max(wheel, brush)).
CONTENTION_API float StrikeLoad(float Wheel, float Brush);
inline constexpr float StrikeSod = 1.38f;
inline constexpr float StrikeLayFrom = 0.55f;
// The clump's scale for a load (strike_study.Passage.plant, grass): length kept, width x (1 - 0.31 L), height x (1 - 0.97 L).
CONTENTION_API FVector StrikeScale(float Load);
// The soil pressure (strike_ground.compression, alloy_grade.Grade.node): the refined ground sinks round(26 c) mm, c the mean
// tread_grade.pressure at four points 1/32 m round the node. Pressure comes from the retained (support-gated) pages, so it is
// only where a fitted shoe was. Metres, >= 0.
inline constexpr float StrikeDepthMm = 26.f;
CONTENTION_API float StrikeDepthM(TFunctionRef<float(FVector2f AtM)> Pressure, FVector2f AtM);
// A fine tile is about 10 ms to build at 12.5 cm (#1284): one sinking under the layer is built again at most this often.
inline constexpr double StrikeTileGapS = 0.5;
} // namespace ContentionTread
