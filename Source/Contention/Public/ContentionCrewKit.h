#pragma once

#include "CoreMinimal.h"
#include "ContentionUnitArt.h"

// The crew weapon going into action (#1031): Codex's kit (tools/art/court/CREW_KIT.md), imported by
// tools/unreal/setup_crew_kit.py. A team's machine gun goes down on its bipod with its ammunition tin, the command launcher on
// its tripod, the light launcher onto the gunner's shoulder, while the sim says the team is setting up or set up
// (World::squadSetUp, arcs.md 5.2); packing, they come back to how the team carries them. Presentation only (CLAUDE.md rule 3):
// the sim's set-up clock, heading and fire decide; nothing here feeds back.
namespace ContentionCrewKit
{
// The kit's weapon families (crew_kit.FAMILIES), from the sim weapon a man carries.
enum class EFamily : uint8
{
	Gpmg,        // gpmg_762: carried in the hands, deployed on its bipod
	AtgmCommand, // atgm_command: on the back, deployed on its tripod
	AtgmLight,   // atgm_light: on the back, set up on the gunner's shoulder
	Count
};
// The family of a data weapon id; unset for every other weapon (a rifle squad's LMG, the rocket, the heavy ATGM).
CONTENTION_API TOptional<EFamily> FamilyOfWeapon(const FString& WeaponId);
CONTENTION_API const TCHAR* FamilyName(EFamily Family);

// Object paths (empty when the faction id has nothing usable): the prop, carried or deployed, and the AT soldier (variant 3) without
// the launcher on his back (setup_crew_kit.py: crew_kit.asset_name, empty_back_name).
CONTENTION_API FString PropPath(const FString& Faction, EFamily Family, bool bDeployed);
CONTENTION_API FString EmptyBackPath(const FString& Faction);
// The prop sockets from attach_m (setup_crew_kit.py): the muzzle, where the flash starts.
inline const FName MuzzleSocket(TEXT("Muzzle"));

// What of the kit was imported for a faction and family.
struct FHave
{
	bool bCarried = false;
	bool bDeployed = false;
	bool bEmptyBack = false;
};
// How the man on the weapon is drawn.
struct FLook
{
	bool bDeployed = false;   // the deployed prop on the ground in front of him
	bool bShoulder = false;   // the carried prop on his shoulder (the light launcher)
	bool bEmptyBack = false;  // he wears the body without the launcher on his back (so the tube is not drawn twice)
	bool bHandsEmpty = false; // the weapon in his hands is hidden (the gun is on the ground, or he holds the launcher)
	bool operator==(const FLook& O) const
	{
		return bDeployed == O.bDeployed && bShoulder == O.bShoulder && bEmptyBack == O.bEmptyBack && bHandsEmpty == O.bHandsEmpty;
	}
};
// Setting up or set up (SetUp), the weapon is in action; moving, packing or not a listed team, it is carried:
// - Gpmg: on its bipod in front of him while he lies behind it (bDown: prone, or diving there); behind cover he kneels over it
//   (#1006) and keeps it in his hands (the carried model, a man the cover hides from the waist down).
// - AtgmCommand: on its tripod in front of him, and he wears the body without the stowed tube; his rifle stays in his hands.
// - AtgmLight: on his shoulder, and he wears the body without it on his back; his rifle is put away.
// Missing art: as carried (an AT man then keeps the original body with the tube on his back, the brief's fallback).
CONTENTION_API FLook ChooseLook(EFamily Family, ContentionUnitArt::ECrewSetUp SetUp, bool bDown, const FHave& Have);
// The look once the man on the weapon is hit (killed or wounded): a deployed weapon stays where it stands, and his hands
// stay empty (his gun is on the ground); a shouldered launcher goes with his fall, and his own weapon is drawn again (in his
// hands, or dropped beside him as any dead man's is). The body he wears stays.
CONTENTION_API FLook LeftBehind(const FLook& Look);
// Lying or dropping to lie: the clips a machine gunner is drawn behind his bipod in.
CONTENTION_API bool IsDown(ContentionUnitArt::ESoldierAnim Anim);

// Where the deployed prop's ground pivot stands from the gunner's root, in his frame (cm: X the way he faces, Y his right).
// The gun's stock (crew_kit attach_m stock, 35-39 cm behind its pivot) at a prone man's shoulder (his root is at his chest, his
// head 15 cm ahead of it, ContentionUnitArt::CoverStandOffProneMetres), a little to his right; the tripod's rear legs (47 cm
// behind its pivot) just clear of a kneeling man's knee.
CONTENTION_API FVector2D DeployedOffsetCm(EFamily Family);
// The light launcher's shoulder pad (its origin) this far above the shoulder joint (upperarm_r), cm.
inline constexpr float ShoulderPadUpCm = 7.f;
inline const FName ShoulderBone(TEXT("upperarm_r"));
// The ground is sampled this far (cm) either side of the pivot, along and across the prop, to lay it on the local grade.
inline constexpr float GradeHalfSpanCm = 40.f;
// A rotation yawed YawDeg (Unreal degrees) and tilted onto the plane through the four ground heights sampled GradeHalfSpanCm
// ahead, behind, right and left of the pivot (cm, world Z): its X axis follows the grade along YawDeg, its Z axis the plane's
// normal.
CONTENTION_API FRotator GroundRotation(float YawDeg, float FrontZ, float BackZ, float RightZ, float LeftZ, float HalfSpanCm);
} // namespace ContentionCrewKit
