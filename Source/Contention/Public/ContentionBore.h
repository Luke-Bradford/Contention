#pragma once

#include "CoreMinimal.h"

#include <cstdint>

namespace simcore
{
enum class TerrainClass : std::uint8_t;
}

// Codex's tank gun blast (#1081, Part of #904; tools/art/court/MUZZLE.md): a flat ring of dust thrown along the ground from the
// muzzle (M_Lift) and the grey muzzle gas (M_Jet), two volume flipbooks drawn on instanced 100 cm cubes. Pure rules over the
// compiled-in reference (ContentionBoreTable.inl, written from tools/art/court/muzzle.py by tools/unreal/bore_table.py): the
// per-instance floats, the ground the dust is laid on, the ground's pigment and the run-13 MBT barrel. Cosmetic only: the sim's
// Shot event decides that a gun fired (CLAUDE.md rule 3); nothing here is read back. Tested in ContentionBoreTests.cpp.
namespace ContentionBore
{
// The lane's copies of Codex's two materials (tools/unreal/setup_bore.py).
inline const TCHAR* const LiftMaterialPath = TEXT("/Game/Fx/Bore/M_Lift.M_Lift");
inline const TCHAR* const JetMaterialPath = TEXT("/Game/Fx/Bore/M_Jet.M_Jet");
// The Lift material's texture parameter for the shared ground atlas (a rough-ground shot's 32 x 32 height profile).
inline const TCHAR* const GroundAtlasParameter = TEXT("GroundAtlas");

inline constexpr int32 LiftFloats = 17; // per-instance floats: muzzle.py COMMON + HEIGHTS
inline constexpr int32 JetFloats = 12;  // COMMON
inline constexpr int32 ProfileSide = 32; // a rough-ground profile's samples per axis, endpoints included
inline constexpr int32 AtlasSide = 256;  // the shared R8 ground atlas: 8 x 8 slots of ProfileSide
inline constexpr int32 AtlasSlots = 64;
inline constexpr float MaxGradeM = 10.22f; // the nine-height packing's range either side of the muzzle's ground
// Rough ground: where the nine heights miss the 32 x 32 profile by more than one voxel of the dust field (muzzle_grade.py's limit),
// the shot sends the profile instead.
inline constexpr float RoughMissM = 0.1875f;

enum class EPart : uint8
{
	Lift, // the dust: a 24 x 24 m box on the ground, its frame the gun's bearing laid flat, its origin the ground under the lip
	Jet,  // the gas: 12 x 6 x 6 m, its frame the barrel, its origin the lip
};

// The clip's length (s): 3.25 for the dust, 1.575 for the gas.
CONTENTION_API float LifeS(EPart Part);

// A ground's dust colour (linear) and how much it lifts (0..1: wet mud little, water none).
struct FPigment
{
	FLinearColor Colour = FLinearColor::Black;
	float Amount = 0.f;
};
// muzzle.py PIGMENT by name (dry_grass, earth, track, wet_mud, hard, snow, water); unset for another name.
CONTENTION_API TOptional<FPigment> Pigment(const FString& Name);
// The gas's grey (muzzle.py GAS: never tinted by the ground).
CONTENTION_API FPigment Gas();
// The engine's choice of pigment for the sim's terrain class under the muzzle: grass for open ground, earth for fields and woods,
// track, hard for roads and built-up ground, wet mud for marsh, none for water. The sim keeps no season or wetness yet, so the
// dry pigments are used everywhere else.
CONTENTION_API const TCHAR* PigmentFor(simcore::TerrainClass Class);

// The nine ground samples in the dust's frame (metres, +X along the bearing, +Y right), Index 0..8, rows from -Y to +Y.
CONTENTION_API FVector2f SampleM(int32 Index);
// A profile sample (I along X, J along Y, 0..ProfileSide-1) over the same 24 x 24 m square, endpoints included.
CONTENTION_API FVector2f ProfileSampleM(int32 I, int32 J);

// The ground the dust is laid on, as the Lift material reads it: floats 12-16 and the lowest and highest ground (m, relative to the
// ground under the lip) that size the box.
struct FGround
{
	float Floats[5] = {};
	float LowM = 0.f;
	float HighM = 0.f;
};
// Even ground (muzzle.py terrain()): the nine heights (m, relative), each within MaxGradeM, packed two to a float in 2 cm steps.
CONTENTION_API bool PackNine(TConstArrayView<float> HeightsM, FGround& Out);
// The fallback when neither PackNine nor a profile slot can take a shot's ground: each height clamped to MaxGradeM, a
// non-finite one as 0 (the ground under the lip), then packed. False only for a count other than nine: an unpacked FGround
// reads as every height at -10.24 m, so the caller then lays no dust.
CONTENTION_API bool PackNineClamped(TConstArrayView<float> HeightsM, FGround& Out);
// Rough ground (muzzle.py profile()): ProfileSide^2 heights (X fastest) as an R8 tile for atlas slot Slot (0..AtlasSlots-1),
// and the floats that point the material at it (low, high, 0, 0, -1 - slot).
CONTENTION_API bool PackProfile(TConstArrayView<float> HeightsM, int32 Slot, FGround& Out, TArray<uint8>& OutTile);
// The ground height the material draws from the nine heights at a point of the dust's frame (its piecewise bilinear grid).
CONTENTION_API float NineHeightAt(TConstArrayView<float> Nine, FVector2f LocalM);
// The largest miss (m) between the nine-height ground and a profile's heights at their own points.
CONTENTION_API float NineMissM(TConstArrayView<float> Nine, TConstArrayView<float> Profile);

// One instance at one moment (muzzle.py pose()): the box's centre and size in its frame (metres) and its floats.
struct FPose
{
	FVector CentreM = FVector::ZeroVector;
	FVector ScaleM = FVector::OneVector; // = the 100 cm cube's scale
	float Data[LiftFloats] = {};
	int32 NumData = 0;
};
// Age 0..LifeS; Ground for the dust only (null for the gas); WindMps the wind in the part's frame (m/s); Sun the X and Y of the
// unit vector toward the sun in the part's frame; Light the light gain (1 in full daylight). False for inputs muzzle.py refuses.
CONTENTION_API bool Pose(EPart Part, float AgeS, const FPigment& Pigment, uint32 Seed, const FGround* Ground, FVector2f WindMps,
	FVector2f Sun, float Light, FPose& Out);

// The run-13 MBTs' trunnion and barrel lip in the turret's frame (metres, +X forward, +Y right, Z up) at gun pitch PitchDeg (the
// material's GunPitch, applied about the trunnion); bDamaged: the damaged turret, whose angles are baked in. False for a unit with
// no measured barrel (only adc_mbt and edp_mbt have one).
CONTENTION_API bool Barrel(const FString& Unit, bool bDamaged, float PitchDeg, FVector& OutPivotM, FVector& OutLipM);

// The ground atlas's slots: a free one (marked used; INDEX_NONE when all are taken), and giving one back.
CONTENTION_API int32 TakeSlot(uint64& Used);
CONTENTION_API void FreeSlot(uint64& Used, int32 Slot);
} // namespace ContentionBore
