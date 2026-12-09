#pragma once

#include "CoreMinimal.h"

// The look-dev street's three shot cameras (#462, #550): the views tools/unreal/run_street_shots.ps1 captures for the
// compare sheets, so the free camera of play.ps1 -Street (AContentionFreeCameraPawn) shows the PO exactly those.
// Each is an RTS-camera framing: look at a sim point on the ground from Height metres up at Pitch degrees, with the
// eye pulled back along the view direction (AContentionCameraPawn::PlaceEye does the same sum). The run_street_shots
// schedule holds the same numbers as console commands; Contention.StreetShots.Table (ContentionStreetShotsTests.cpp) fails
// if the two drift apart.
namespace ContentionStreetShots
{
struct FShot
{
	const TCHAR* Name;
	float FocusXMetres; // sim metres (x east, y north)
	float FocusYMetres;
	float YawDegrees;   // Unreal yaw; -90 looks north
	float HeightMetres; // above the focus point
	float PitchDegrees; // -89..-2
};

inline constexpr FShot Shots[] = {
	{TEXT("concept"), 0.f, 90.f, -90.f, 26.f, -11.f}, // the concept frame's camera
	{TEXT("rts150"), 0.f, 70.f, -90.f, 150.f, -48.f}, // the RTS preset (Contention.CameraPreset rts150)
	{TEXT("close5"), 0.f, 40.f, -90.f, 5.f, -10.f},   // 5 m up behind where the lead fireteam will be (the RTS camera's
	                                                    // lowest band raises it to 12 m: the free camera does the same)
};
inline constexpr int32 ShotCount = UE_ARRAY_COUNT(Shots);

// The eye's offset from the focus point (world cm): back along the view direction until it stands HeightMetres above.
inline FVector EyeOffsetCm(const FShot& Shot)
{
	const FVector Dir = FRotator(Shot.PitchDegrees, Shot.YawDegrees, 0.f).Vector();
	const float DistanceCm = Shot.HeightMetres * 100.f / FMath::Sin(FMath::DegreesToRadians(-Shot.PitchDegrees));
	return -Dir * DistanceCm;
}
} // namespace ContentionStreetShots
