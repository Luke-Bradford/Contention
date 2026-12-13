#include "ContentionMortar.h"

namespace ContentionMortar
{
ETubeState TubeState(const FTeamInput& In)
{
	if (In.bMoving || In.bInside)
	{
		return ETubeState::Carried;
	}
	return In.bMissionActive || In.HaltedSeconds >= In.SetUpSeconds ? ETubeState::Deployed : ETubeState::Carried;
}

float ElevationDeg(float DistanceM, float RangeM)
{
	if (!(RangeM > 0.f) || !FMath::IsFinite(DistanceM))
	{
		return ReadyElevationDeg;
	}
	const float T = FMath::Clamp(DistanceM / RangeM, 0.f, 1.f);
	return FMath::Lerp(85.f, 45.f, T);
}

FCrewSpot CrewSpot(int32 Slot)
{
	switch (Slot)
	{
	case 0: // the gunner: behind the bipod, left of the tube, looking along the line of fire (over the sight)
		return {FVector2f(0.35f, 0.65f), 0.f};
	case 1: // the assistant: right of the muzzle, turned to the tube to drop the rounds in
		return {FVector2f(0.75f, -0.7f), 90.f};
	default:
		return {};
	}
}

FVector2f CrewSpotAt(int32 Slot, FVector2f Tube, FVector2f Dir)
{
	const FVector2f Left(-Dir.Y, Dir.X); // sim frame is right-handed: left of Dir is Dir turned 90 degrees anticlockwise
	const FCrewSpot Spot = CrewSpot(Slot);
	return Tube + Dir * Spot.Offset.X + Left * Spot.Offset.Y;
}

FRecoil Recoil(float SinceLaunch)
{
	constexpr float KickSeconds = 0.04f; // the tube slams back almost at once, then the bipod springs it forward again
	if (!(SinceLaunch >= 0.f) || SinceLaunch >= RecoilSeconds)
	{
		return {};
	}
	float W;
	if (SinceLaunch < KickSeconds)
	{
		W = SinceLaunch / KickSeconds;
	}
	else
	{
		const float Back = 1.f - (SinceLaunch - KickSeconds) / (RecoilSeconds - KickSeconds);
		W = Back * Back;
	}
	return {RecoilTubeCm * W, RecoilBaseCm * W};
}

FTubeSize TubeSize(const FString& WeaponId)
{
	if (WeaponId.Contains(TEXT("120")))
	{
		return {175.f, 14.f, 75.f, 115.f};
	}
	return {};
}
} // namespace ContentionMortar
