#pragma once

#include "CoreMinimal.h"

// The one conversion between sim space and Unreal world space (#91). Every place that turns a sim position into a
// world location, or back, goes through here.
//
// simcore: metres, x east, y north, a right-handed ground plane (maps and docs/design/maps.md use the same frame).
// Unreal: centimetres, left-handed (X forward, Y right, Z up). Copying y straight into Y mirrors the map east-west
// when seen from above, so north is -Y: world = (x * 100, -y * 100). A yaw of -90 degrees looks north.
namespace ContentionCoords
{
inline constexpr float CmPerMetre = 100.f;

// A sim point (metres) to world space at height Zcm.
inline FVector ToWorld(float XMetres, float YMetres, double ZCm = 0.0)
{
	return FVector(XMetres * CmPerMetre, -YMetres * CmPerMetre, ZCm);
}
inline FVector ToWorld(FVector2f Metres, double ZCm = 0.0) { return ToWorld(Metres.X, Metres.Y, ZCm); }

// A world location to sim metres (height dropped).
inline FVector2f ToSim(const FVector& World)
{
	return FVector2f(static_cast<float>(World.X) / CmPerMetre, static_cast<float>(-World.Y) / CmPerMetre);
}

// Unreal yaw (degrees) that faces along a sim-space direction.
inline float YawOf(float DxMetres, float DyMetres)
{
	return FMath::RadiansToDegrees(FMath::Atan2(-DyMetres, DxMetres));
}
} // namespace ContentionCoords
