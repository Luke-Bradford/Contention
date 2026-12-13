#pragma once

#include "CoreMinimal.h"

// How a mortar team is drawn (#812): the tube on its baseplate on the ground with the crew kneeling at it while the team
// is halted and serving it, carried while it moves, and a short recoil on each launch (the sim's RoundLaunched event).
// Presentation only (CLAUDE.md rule 3): the sim's fire mission, set-up and launches decide; nothing here feeds back. The
// battle view (ContentionBattleView.cpp) applies these rules to every infantry indirect squad
// (ContentionFireMission::IsIndirectSquad); its props are placeholders from engine shapes until the art owner models a
// mortar (the tube, bipod and baseplate sizes below are those of a real 81 mm tube, a little larger for a 120 mm one).
namespace ContentionMortar
{
// Deployed: the tube stands on its baseplate and the crew kneels at it. Carried: the tube rides on the gunner's back.
enum class ETubeState : uint8
{
	Carried,
	Deployed,
};

// What the sim says the team is doing (read by the battle view each frame).
struct FTeamInput
{
	bool bMoving = false;        // the squad is moving (Squad::moving)
	bool bMissionActive = false; // a fire mission runs (Squad::missionActive)
	bool bInside = false;        // garrisoned or aboard a carrier: no tube on the ground
	float HaltedSeconds = 0.f;   // since the squad last halted (Squad::setUpTick)
	float SetUpSeconds = 0.f;    // the tube's he rule setup_s
};
// Deployed while the team is halted and either has a mission (the crew sets up the moment it halts for one) or has stood
// at least its set-up time (a team that stops digs its tube in, ready for the next call); carried otherwise.
CONTENTION_API ETubeState TubeState(const FTeamInput& In);

// The tube's elevation (degrees above the ground): mortars fire high angle, steepest at short range. 85 at 0 m, 45 at the
// weapon's range, linear between; RangeM <= 0 (no mission yet) gives the travelling-ready 65.
CONTENTION_API float ElevationDeg(float DistanceM, float RangeM);
inline constexpr float ReadyElevationDeg = 65.f;

// Where each crew man kneels, in the tube's frame (metres: +X toward the target, +Y to the tube's left), and which way he
// faces (degrees off the line of fire, + to the left). Crew slot 0 is the gunner (the sim's tube soldier) behind the
// bipod on the left; slot 1 the assistant gunner who drops the rounds, on the right beside the muzzle. Further men are not
// placed: they stay where the sim has them (ammunition bearers).
inline constexpr int32 CrewSlots = 2;
struct FCrewSpot
{
	FVector2f Offset = FVector2f::ZeroVector;
	float YawOffsetDeg = 0.f;
};
CONTENTION_API FCrewSpot CrewSpot(int32 Slot);
// The crew spot in sim metres for a tube at Tube whose line of fire is the unit vector Dir (sim metres, x east, y north).
CONTENTION_API FVector2f CrewSpotAt(int32 Slot, FVector2f Tube, FVector2f Dir);
// The assistant is the nearest other living man to his spot within this distance (sim metres); with nobody that close the
// slot stays empty and everyone else stays where the sim has him. The gunner always kneels at the tube (it went down at
// his position).
inline constexpr float MaxCrewPullM = 12.f;
// How long a man takes to walk to his crew spot when the tube goes down, and back to his sim place when it is picked up.
inline constexpr float CrewBlendSeconds = 1.2f;

// The recoil SinceLaunch seconds after a launch (negative or none: no recoil): how far the tube has slid back along its
// own axis (cm, toward the baseplate) and how far the baseplate has been driven into the ground (cm). A sharp kick that
// settles in RecoilSeconds.
struct FRecoil
{
	float TubeCm = 0.f;
	float BaseCm = 0.f;
};
inline constexpr float RecoilSeconds = 0.45f;
inline constexpr float RecoilTubeCm = 9.f;
inline constexpr float RecoilBaseCm = 2.5f;
CONTENTION_API FRecoil Recoil(float SinceLaunch);
// The crew turns away and ducks for this long from each launch (their kneeling hit clip, played once).
inline constexpr float CrewDuckSeconds = 0.6f;

// Prop sizes (cm). An 81 mm tube is about 1.3 m long and weighs 15 kg; a 120 mm about 1.75 m: Calibre picks between the two
// (weapon ids with "120" are the heavy tube).
struct FTubeSize
{
	float LengthCm = 130.f;
	float DiameterCm = 10.f;
	float BaseplateCm = 55.f; // across
	float BipodCm = 95.f;     // leg length
};
CONTENTION_API FTubeSize TubeSize(const FString& WeaponId);
inline constexpr float BaseplateThickCm = 6.f;
inline constexpr float BipodClampAlong = 0.6f;  // the bipod's clamp, as a fraction of the tube from the breech
inline constexpr float BipodAheadM = 0.12f;     // its feet stand this far ahead of the clamp
inline constexpr float BipodSpreadCm = 28.f;    // each foot this far to the side of the line of fire
inline constexpr float BipodLegCm = 4.f;        // leg thickness
} // namespace ContentionMortar
