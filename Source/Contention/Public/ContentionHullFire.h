#pragma once

#include "CoreMinimal.h"

namespace ContentionVfx
{
struct FBrewUp;
}

// Codex's hull fire and black smoke (#907 step 6, tools/art/court/HULL_FIRE.md, hull_fire.py): one ray-marched gas volume per
// burning Wreck13 wreck, a 100 cm cube (/Engine/BasicShapes/Cube, unrotated) with M_HullFire and eleven per-instance floats, rooted
// just under the wreck's Fire socket. It replaces the wreck's twin flame cards and the black column's base together; the grey
// smoulder, the cook-off jets, the turret throw and the hit flash stay. These are the pure rules ContentionVfxComponent draws it by:
// the presenter's levels over the wreck's age, hull_fire.cue (the cube, the eleven floats, the lamp) and the payload's order.
// Presentation only: the sim's death fate and timings are read, nothing here is read back by the sim (CLAUDE.md rule 3).
namespace ContentionHullFire
{
// The material tools/unreal/setup_hull_fire.py builds with Codex's builder (hull_import.py), reading /Game/Fx/RoofSmoke/V_RoofSmoke.
inline constexpr const TCHAR* MaterialPath = TEXT("/Game/Fx/HullFire/M_HullFire.M_HullFire");
inline constexpr int32 Floats = 11; // HULL_FIRE.md's slot table, in its order (Pack)

// hull_fire.py: the box is 8.1 m across before the lean widens it and 14.4 m tall, its floor 0.18 m under the socket; the lean (wind
// over the smoke's rise) is capped at 0.8. The gas field is 48 voxels tall (SIZE[2]): the lamp's height is a share of it.
inline constexpr float WidthM = 8.1f;
inline constexpr float HeightM = 14.4f;
inline constexpr float DropM = 0.18f;
inline constexpr float MaxLean = 0.8f;
inline constexpr float FieldVoxelsZ = 48.f;
inline constexpr int32 Frames = 64;
// The sky fill (slot 4): 1, as HULL_FIRE.md's GPU check and the roof column's daylight start (ROOF_SMOKE.md).
inline constexpr float Sky = 1.f;
// The smoke left in the column when the fire goes out: the mean fire level over the last column transit, sampled this many times.
inline constexpr int32 RemainingSamples = 8;

// One frame of Codex's light track (hull_light.json, compiled into ContentionHullFireLight.inl by tools/unreal/hull_fire_table.py):
// the luminous centroid's height as a share of the field's height, and the relative power.
struct FPulse
{
	float Gain;
	float Rise;
};
CONTENTION_API TConstArrayView<FPulse> LightTrack();
CONTENTION_API FStringView LightSha256(); // hull_light.json's sha256 the table was made from

// What the volume shows of a wreck at one age (HULL_FIRE.md "Presenter contract"): Heat the flame (ContentionVfx::WreckLevels' Fire),
// Oil the black column's strength, BottomM..TopM the visible black smoke in metres over the box floor. During the burn TopM rises
// from 0 at ignition at the smoke's rise speed and Oil follows the fire; once the fire is out Heat is 0, Oil is the smoke still in
// the column (RemainingOil) and BottomM rises the same way, so the last column lifts away. Both ends are clamped to HeightM.
struct FLevels
{
	float Heat = 0.f;
	float Oil = 0.f;
	float BottomM = 0.f;
	float TopM = 0.f;
	// Neither signal: nothing to draw (HULL_FIRE.md: "Drop the instance once both signals are absent").
	bool IsEmpty() const { return !(Heat > 0.f) && !(Oil > 0.f && TopM > BottomM); }
};
// AgeS: seconds since the wreck's death played; FireFromS as WreckLevels (0 a brew-up, later a knocked-out vehicle that catches,
// < 0 never: empty); RiseMps the smoke's rise speed (FBrewUp::SmokeRiseMps). NaN or a bad rise: empty.
CONTENTION_API FLevels LevelsAt(float AgeS, float FireFromS, float RiseMps, const ContentionVfx::FBrewUp& Look);
// The mean WreckLevels fire over the last HeightM / RiseMps seconds before the fire goes out: the smoke still between the floor and
// the top when the last of it is released (a fire that fades out slowly leaves little, one that stops at once a full column).
CONTENTION_API float RemainingOil(float FireFromS, float RiseMps, const ContentionVfx::FBrewUp& Look);

// The column's lean, horizontal metres per metre of rise along UE XY: the wind over the rise, the rise raised so the lean stays
// within MaxLean (cue's speed). A rise that is not positive or a bad wind: upright.
CONTENTION_API FVector2f LeanFor(FVector2f WindMps, float RiseMps);

// hull_fire.cue's result, in world centimetres on UE axes.
struct FCue
{
	FVector CentreCm = FVector::ZeroVector; // the cube's centre
	FVector Scale = FVector::OneVector;     // the 100 cm cube's scale (metres)
	float Controls[Floats] = {};            // Cycle, Heat, LeanX, LeanY, Sky, Drift, Oil, SunX, SunY, Bottom, Top
	FVector LampCm = FVector::ZeroVector;   // the light track's luminous centroid this frame
	float Power = 0.f;                      // the lamp's intensity multiplier, Heat included
};
// hull_fire.cue for the socket SocketCm (the lower mesh's world Fire socket), Seconds since the wreck's death and its saved Phase
// (0..1), its Levels, the world wind WindMps (UE XY) and the smoke's RiseMps, SunXY the XY of the world unit vector toward the sun
// (zero without direct sun). False (Out untouched) for anything cue refuses: a non-finite number, a negative age, a phase, heat, oil
// or sky outside 0..1, a span not within 0..HeightM, a sun longer than 1, a rise that is not positive.
CONTENTION_API bool Cue(const FVector& SocketCm, float Seconds, float Phase, const FLevels& Levels, FVector2f WindMps, float RiseMps,
	FVector2f SunXY, FCue& Out);
// The cube's world transform: unrotated, centred at CentreCm, scaled by Scale.
CONTENTION_API FTransform CubeTransform(const FCue& C);
// Appends the eleven floats in HULL_FIRE.md's order.
CONTENTION_API void Pack(const FCue& C, TArray<float>& Out);
} // namespace ContentionHullFire
