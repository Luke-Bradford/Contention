#include "ContentionBattleView.h"
#include "ContentionArcs.h"
#include "ContentionBore.h"

#include "Algo/StableSort.h"
#include "Animation/AnimSequence.h"
#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Contention.h"
#include "ContentionBuildingHud.h"
#include "ContentionBuildingModel.h"
#include "ContentionCollapseDust.h"
#include "ContentionCoords.h"
#include "ContentionCrownFade.h"
#include "ContentionFactions.h"
#include "ContentionFireMission.h"
#include "ContentionFog.h"
#include "ContentionHudModel.h"
#include "ContentionHudSettings.h"
#include "ContentionMapMesh.h"
#include "ContentionMapView.h"
#include "ContentionOverlay.h"
#include "ContentionSimSubsystem.h"
#include "ContentionSoldierAnimInstance.h"
#include "ContentionUnitArt.h"
#include "ContentionBreachComponent.h"
#include "ContentionCameraSettings.h"
#include "ContentionDestructionFxComponent.h"
#include "ContentionVfxComponent.h"
#include "ContentionWeatherComponent.h"
#include "ContentionAudioComponent.h"
#include "DrawDebugHelpers.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "StaticMeshResources.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "ProceduralMeshComponent.h"
#include "UnrealClient.h"
#include "simcore/los.h"

#include <limits>

namespace
{
// Placeholder art (engine template content copied into Content/, which lives in Perforce, never git).
const TCHAR* const ManneyPath = TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple");
const TCHAR* const QuinnPath = TEXT("/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple.SKM_Quinn_Simple");
const TCHAR* const RiflePath = TEXT("/Game/Weapons/Rifle/Meshes/SM_Rifle.SM_Rifle");
const TCHAR* const IdlePath = TEXT("/Game/Characters/Mannequins/Anims/Rifle/MF_Rifle_Idle_ADS.MF_Rifle_Idle_ADS");
const TCHAR* const WalkPath = TEXT("/Game/Characters/Mannequins/Anims/Rifle/Walk/MF_Rifle_Walk_Fwd.MF_Rifle_Walk_Fwd");
// The combat clips tools/unreal/soldier_anims.py authors on the mannequin's own skeleton (#378): the placeholders play
// them directly (the models play their retargeted copies).
FString SourceAnimPath(const TCHAR* Name)
{
	return FString::Printf(TEXT("/Game/Units/SourceAnims/SRC_%s.SRC_%s"), Name, Name);
}
const TCHAR* const DeathPaths[] = {
	TEXT("/Game/Characters/Mannequins/Anims/Death/MM_Death_Front_01.MM_Death_Front_01"),
	TEXT("/Game/Characters/Mannequins/Anims/Death/MM_Death_Front_02.MM_Death_Front_02"),
	TEXT("/Game/Characters/Mannequins/Anims/Death/MM_Death_Back_01.MM_Death_Back_01"),
	TEXT("/Game/Characters/Mannequins/Anims/Death/MM_Death_Left_01.MM_Death_Left_01"),
	TEXT("/Game/Characters/Mannequins/Anims/Death/MM_Death_Right_01.MM_Death_Right_01"),
};

// Faction tints for the placeholders: data/factions.json "colour" (UI side colour) for ADC and EDP.
const FLinearColor SideColour[2] = {FLinearColor::FromSRGBColor(FColor(0x3B, 0x6E, 0xA5)),
	FLinearColor::FromSRGBColor(FColor(0xA3, 0x3B, 0x3B))};

using ContentionCoords::CmPerMetre;
constexpr float TurnDegPerSec = 360.f;
// How fast a halted man steps out of a hedge or wall cell to the side of it (#908), sim metres per second.
constexpr float CoverStepMps = 2.f;
constexpr double FullRateClimbDistanceCm = 8500.;
// The speed look-dev poses play their clips at: ContentionUnitArt::RunMps before #824 raised it to 3.0, kept so the look-dev
// crowd and pose shots play as before.
constexpr float LookDevSpeedMps = 1.9f;
constexpr float DeathBlendSeconds = 0.2f; // a death clip blends in from the pose he was in

template <typename T>
T* LoadAsset(const TCHAR* Path, TArray<TObjectPtr<UObject>>& Keep)
{
	T* Asset = LoadObject<T>(nullptr, Path);
	if (Asset)
	{
		Keep.Add(Asset);
	}
	else
	{
		UE_LOG(LogContention, Warning, TEXT("Battle view: missing asset %s"), Path);
	}
	return Asset;
}

bool IsVehicle(simcore::UnitClass C)
{
	return C != simcore::UnitClass::Infantry && C != simcore::UnitClass::Engineer;
}

// The looks so far (#862): how many, the new ones, the book's fingerprint (equal across a rebuilt view, a restart of the
// same battle and a reload) and the kits per faction.
void LogLooks(const ContentionAppearance::FSoldierLookBook& Looks, int32 Added)
{
	FString Kits;
	for (const TPair<FString, TMap<FString, int32>>& F : Looks.KitCounts())
	{
		Kits += FString::Printf(TEXT(" %s:"), *F.Key);
		for (const TPair<FString, int32>& K : F.Value)
		{
			Kits += FString::Printf(TEXT(" %s %d"), *K.Key, K.Value);
		}
	}
	UE_LOG(LogContention, Display, TEXT("Battle view: looks %d (%d new), fingerprint %016llx, kits%s"), Looks.Num(), Added,
		static_cast<unsigned long long>(Looks.Fingerprint()), *Kits);
}

// The model rifle in the hand bone's frame (#360): cm and degrees, tuned by eye on the retargeted rifle idle (a
// Contention.LookDev side view: muzzle forward, magazine down). Contention.RifleInHand changes it live (look-dev only),
// bumping the generation so drawn rifles move.
FTransform GRifleInHand(FRotator(0.f, -90.f, 0.f), FVector(0.f, 0.f, 0.f));
int32 GRifleTuning = 1;

constexpr float VehicleTurnDegPerSec = 120.f; // hull: follows the sim's heading, smoothed between ticks
constexpr float TurretDegPerSec = 60.f;
constexpr float GunPitchDegPerSec = 10.f; // vehicle gun elevation (#379)
constexpr float GunHeightCm = 220.f;      // a gun's height above the ground, for its pitch toward a target

#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithArgsAndOutputDevice RifleInHandCommand(TEXT("Contention.RifleInHand"),
	TEXT("Contention.RifleInHand <x> <y> <z> <pitch> <yaw> <roll>: place the model soldiers' rifles in the hand bone's "
		 "frame (cm, degrees). Look-dev only."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Out) {
		float V[6] = {};
		bool bOk = Args.Num() == 6;
		for (int32 I = 0; bOk && I < 6; ++I)
		{
			bOk = LexTryParseString(V[I], *Args[I]) && FMath::IsFinite(V[I]) && FMath::Abs(V[I]) <= 360.f;
		}
		if (!bOk)
		{
			Out.Log(TEXT("usage: Contention.RifleInHand <x> <y> <z> <pitch> <yaw> <roll> (each within +-360)"));
			return;
		}
		GRifleInHand = FTransform(FRotator(V[3], V[4], V[5]), FVector(V[0], V[1], V[2]));
		++GRifleTuning;
	}));
#endif

// A look-dev lineup (#360): every faction's soldier variants and every vehicle model, standing still in rows at a sim
// point, outside the sim (they are not soldiers: no hash, no orders). Set by Contention.LookDev, built on the next tick.
TOptional<FVector2f> GLookDevAt;

// The model soldiers' side tint (#380) on or off: Contention.SoldierTint 0 shows the bare models, for before/after
// shots in one run (camera framing is not repeatable between runs).
bool GSoldierTint = true;

#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithArgsAndOutputDevice SoldierTintCommand(TEXT("Contention.SoldierTint"),
	TEXT("Contention.SoldierTint <0|1>: hide or show the side-colour overlay the model soldiers wear at distance."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Out) {
		if (Args.Num() != 1 || (Args[0] != TEXT("0") && Args[0] != TEXT("1")))
		{
			Out.Log(TEXT("usage: Contention.SoldierTint <0|1>"));
			return;
		}
		GSoldierTint = Args[0] == TEXT("1");
	}));
#endif

// Individual looks (#862) on or off for the soldiers made from now on: Contention.SoldierLooks 0 makes them as before
// (shared materials, no custom data, no kit), for frame-time A/B in one run. Men already drawn keep theirs.
bool GSoldierLooks = true;

#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithArgsAndOutputDevice SoldierLooksCommand(TEXT("Contention.SoldierLooks"),
	TEXT("Contention.SoldierLooks <0|1>: give soldiers made from now on their individual look (Cut, Weather, kit) or not."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Out) {
		if (Args.Num() != 1 || (Args[0] != TEXT("0") && Args[0] != TEXT("1")))
		{
			Out.Log(TEXT("usage: Contention.SoldierLooks <0|1>"));
			return;
		}
		GSoldierLooks = Args[0] == TEXT("1");
		UE_LOG(LogContention, Display, TEXT("Soldier looks %s for soldiers made from now on"), GSoldierLooks ? TEXT("on") : TEXT("off"));
	}));
#endif

#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithArgsAndOutputDevice LookDevCommand(TEXT("Contention.LookDev"),
	TEXT("Contention.LookDev <x> <y>: stand every unit model in rows facing south at this sim point (metres): soldiers "
		 "3 m apart, then vehicles 12 m apart in a row per faction 10 m north and 14 m apart, then the same vehicles "
		 "destroyed in one more row (#379). Look-dev only; the sim never sees them."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Out) {
		FVector2f At;
		if (Args.Num() != 2 || !LexTryParseString(At.X, *Args[0]) || !LexTryParseString(At.Y, *Args[1])
			|| !FMath::IsFinite(At.X) || !FMath::IsFinite(At.Y) || FMath::Abs(At.X) > 1e5f || FMath::Abs(At.Y) > 1e5f)
		{
			Out.Log(TEXT("usage: Contention.LookDev <x> <y> (sim metres)"));
			return;
		}
		GLookDevAt = At;
	}));
#endif

// Look-dev vehicles' wheels and guns (#379): Contention.LookDevDrive sets every intact look-dev vehicle's distance
// driven and gun pitch, to show the running gear turn and the gun elevate in stills.
TOptional<FVector2f> GLookDevDrive;

#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithArgsAndOutputDevice LookDevDriveCommand(TEXT("Contention.LookDevDrive"),
	TEXT("Contention.LookDevDrive <metres> <gun pitch degrees>: set the look-dev vehicles' distance driven (turns the "
		 "wheels and runs the tracks) and gun pitch. Look-dev only."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Out) {
		FVector2f Drive;
		if (Args.Num() != 2 || !LexTryParseString(Drive.X, *Args[0]) || !LexTryParseString(Drive.Y, *Args[1])
			|| !FMath::IsFinite(Drive.X) || !FMath::IsFinite(Drive.Y))
		{
			Out.Log(TEXT("usage: Contention.LookDevDrive <metres> <gun pitch degrees>"));
			return;
		}
		GLookDevDrive = Drive;
	}));
#endif

// Look-dev split doors (#907 step 4): Contention.LtvDoors gives every split-door vehicle of the look-dev lineup these doors.
TOptional<ContentionLtvDoors::FDoors> GLookDevDoors;

#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithArgsAndOutputDevice LtvDoorsCommand(TEXT("Contention.LtvDoors"),
	TEXT("Contention.LtvDoors <neg_front> <neg_rear> <pos_front> <pos_rear>, each whole|broken|bent|missing: the doors of every "
		 "split-door vehicle in the look-dev lineup (Contention.LookDev), alive and wrecked (neg: its right, pos: its left). "
		 "Look-dev only; in battle the sim's hits choose them (#907)."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Out) {
		using ContentionLtvDoors::ESkin;
		static const TCHAR* const Names[] = {TEXT("whole"), TEXT("broken"), TEXT("bent"), TEXT("missing")};
		ContentionLtvDoors::FDoors Doors;
		bool bOk = Args.Num() == ContentionLtvDoors::KeyCount;
		for (int32 K = 0; bOk && K < ContentionLtvDoors::KeyCount; ++K)
		{
			bOk = false;
			for (int32 S = 0; S < UE_ARRAY_COUNT(Names); ++S)
			{
				if (Args[K].Equals(Names[S], ESearchCase::IgnoreCase))
				{
					Doors.Skin[K] = static_cast<ESkin>(S);
					bOk = true;
				}
			}
		}
		if (!bOk)
		{
			Out.Log(TEXT("usage: Contention.LtvDoors <neg_front> <neg_rear> <pos_front> <pos_rear>, each whole|broken|bent|missing"));
			return;
		}
		GLookDevDoors = Doors;
	}));
#endif

// Look-dev door hits and the forced split (#1174): Contention.LtvDoorHit queues a plate hit for every split-door vehicle of the
// lineup, Contention.LtvSplit draws them on their carriers; both applied on the next tick (LookDevDoorHit, SetLookDevSplit).
struct FLookDevDoorHit
{
	ContentionLtvDoors::EKey Key = ContentionLtvDoors::EKey::NegFront;
	bool bPenetration = false;
	bool bHeavy = false;
	double U = 0.5, V = 0.5, Along = 0.5;
};
TArray<FLookDevDoorHit> GLookDevDoorHits;
TOptional<bool> GLookDevSplit;
// The A/B switches (#1174), read when a vehicle is drawn (a hit, a swap, a new lineup): Contention.ClosedHulls 0 draws the run-13
// singles in place of Codex's closed hulls, Contention.DoorMarks 0 draws no marks (the doors keep their own materials, and a
// mark alone splits nothing). Marks are still recorded, so turning them back on shows them.
bool GClosedHulls = true;
bool GDoorMarks = true;

#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithArgsAndOutputDevice LtvDoorHitCommand(TEXT("Contention.LtvDoorHit"),
	TEXT("Contention.LtvDoorHit <neg_front|neg_rear|pos_front|pos_rear> <bounce|pen> [u v] [along] [heavy]: a confirmed hit on that "
		 "door's plate at u, v (0..1 on its sheet, default 0.5 0.5; u toward the hinge, v up) of every split-door vehicle in the "
		 "look-dev lineup, alive and wrecked, from outside that side, travelling along (default 0.5) cm along the hull per cm "
		 "inward; heavy: an anti-tank round. Runs the battle's door path: the mark, then the door's new shape (#1174). Look-dev only."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Out) {
		FLookDevDoorHit Hit;
		bool bOk = Args.Num() >= 2 && Args.Num() <= 6;
		bool bKey = false;
		for (int32 K = 0; bOk && K < ContentionLtvDoors::KeyCount; ++K)
		{
			if (Args[0].Equals(ContentionLtvDoors::KeyName(static_cast<ContentionLtvDoors::EKey>(K)), ESearchCase::IgnoreCase))
			{
				Hit.Key = static_cast<ContentionLtvDoors::EKey>(K);
				bKey = true;
			}
		}
		bOk = bOk && bKey && (Args[1].Equals(TEXT("bounce"), ESearchCase::IgnoreCase) || Args[1].Equals(TEXT("pen"), ESearchCase::IgnoreCase));
		Hit.bPenetration = bOk && Args[1].Equals(TEXT("pen"), ESearchCase::IgnoreCase);
		int32 Next = 2;
		if (bOk && Args.Num() >= 4 && !Args[2].Equals(TEXT("heavy"), ESearchCase::IgnoreCase))
		{
			bOk = LexTryParseString(Hit.U, *Args[2]) && LexTryParseString(Hit.V, *Args[3]) && Hit.U >= 0.0 && Hit.U <= 1.0 && Hit.V >= 0.0
				&& Hit.V <= 1.0;
			Next = 4;
		}
		if (bOk && Args.IsValidIndex(Next) && !Args[Next].Equals(TEXT("heavy"), ESearchCase::IgnoreCase))
		{
			bOk = LexTryParseString(Hit.Along, *Args[Next]) && FMath::Abs(Hit.Along) <= ContentionLtvDoors::MaxAlongPerInward;
			++Next;
		}
		if (bOk && Args.IsValidIndex(Next))
		{
			bOk = Args[Next].Equals(TEXT("heavy"), ESearchCase::IgnoreCase) && Next == Args.Num() - 1;
			Hit.bHeavy = bOk;
		}
		if (!bOk)
		{
			Out.Log(TEXT("usage: Contention.LtvDoorHit <neg_front|neg_rear|pos_front|pos_rear> <bounce|pen> [u v] [along] [heavy]"));
			return;
		}
		GLookDevDoorHits.Add(Hit);
	}));
FAutoConsoleCommandWithArgsAndOutputDevice LtvSplitCommand(TEXT("Contention.LtvSplit"),
	TEXT("Contention.LtvSplit 0|1: 1 draws every split-door vehicle of the look-dev lineup on its carrier with its four door panels "
		 "even while they are whole and unmarked (the swap a first scrape makes); 0 puts them back on the single hull (#1174). "
		 "Look-dev only."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Out) {
		if (Args.Num() != 1 || (Args[0] != TEXT("0") && Args[0] != TEXT("1")))
		{
			Out.Log(TEXT("usage: Contention.LtvSplit 0|1"));
			return;
		}
		GLookDevSplit = Args[0] == TEXT("1");
	}));
FAutoConsoleVariableRef ClosedHullsVar(TEXT("Contention.ClosedHulls"), GClosedHulls,
	TEXT("1 (default): split-door light vehicles draw Codex's closed hulls while their doors are whole and unmarked (#1174); 0: the "
		 "run-13 single hulls. Read when a vehicle is drawn (a hit, a swap, a new look-dev lineup)."));
FAutoConsoleVariableRef DoorMarksVar(TEXT("Contention.DoorMarks"), GDoorMarks,
	TEXT("1 (default): the split doors draw their marks (#1174); 0: no marks, and a mark alone splits nothing. Marks are still "
		 "recorded. Read when a vehicle is drawn."));
#endif

// The look-dev soldiers' clip (#378): Contention.LookDevPose sets every look-dev soldier to one combat clip (Count: dead),
// for close shots of each pose.
TOptional<ContentionUnitArt::ESoldierAnim> GLookDevPose;
int32 LookDevDeath = 0; // the next death clip a look-dev soldier plays

#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithArgsAndOutputDevice LookDevPoseCommand(TEXT("Contention.LookDevPose"),
	TEXT("Contention.LookDevPose <Idle|Walk|Run|Fire|Hit|Kneel|KneelFire|KneelHit|Prone|ProneFire|ProneHit|Crawl|"
		 "CrouchWalk|Dive|TurnLeft|TurnRight|Dead>: "
		 "play that clip on every look-dev soldier (Contention.LookDev). Look-dev only."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Out) {
		using ContentionUnitArt::ESoldierAnim;
		if (Args.Num() == 1 && Args[0].Equals(TEXT("Dead"), ESearchCase::IgnoreCase))
		{
			GLookDevPose = ESoldierAnim::Count;
			return;
		}
		for (int32 A = 0; Args.Num() == 1 && A < static_cast<int32>(ESoldierAnim::Count); ++A)
		{
			if (Args[0].Equals(ContentionUnitArt::SoldierAnimName(static_cast<ESoldierAnim>(A)), ESearchCase::IgnoreCase))
			{
				GLookDevPose = static_cast<ESoldierAnim>(A);
				return;
			}
		}
		Out.Log(TEXT("usage: Contention.LookDevPose <clip name, e.g. Kneel, or Dead>"));
	}));
#endif

// Dead soldiers fall as ragdolls (#818); Contention.Ragdoll 0 plays the authored death clips instead (#443), for
// before/after shots in one run. Read when a man dies: bodies already down stay as they are.
bool GRagdoll = true;
FAutoConsoleVariableRef RagdollVar(TEXT("Contention.Ragdoll"), GRagdoll,
	TEXT("1 (default): dead soldiers fall as ragdolls (#818); 0: they play the authored death clips."));

// The look-dev wreck row's fates (#1164): 0 (default) mixed by lineup order (every other one brewed up, every fourth knocked out
// after immobilisation); 1 all knocked out (Wreck13's burnt body); 2 all knocked out after immobilisation (the disabled body);
// 3 all brewed up (turret off). Read when Contention.LookDev builds the lineup: lets a still show one body on every vehicle,
// e.g. the LTVs' disabled carrier, which the mixed order never gives an LTV. Look-dev only: not registered in shipping builds.
int32 GLookDevWreck = 0;
#if !UE_BUILD_SHIPPING
FAutoConsoleVariableRef LookDevWreckVar(TEXT("Contention.LookDevWreck"), GLookDevWreck,
	TEXT("0 (default, and any value outside 1..3): the look-dev wreck row mixed by order; 1: all knocked out (burnt body); 2: all "
		 "knocked out after immobilisation (disabled body); 3: all brewed up. Read when Contention.LookDev builds the lineup."));
#endif
// The look-dev vehicle rows drawn immobilised (#1174): 1 stands every living look-dev vehicle on its immobilised model (lowered and
// leaning; Codex's closed damaged hull for a split-door LTV), for the closed-hull switch on both driving poses. Read when
// Contention.LookDev builds the lineup. Look-dev only: not registered in shipping builds.
bool GLookDevImmobilised = false;
#if !UE_BUILD_SHIPPING
FAutoConsoleVariableRef LookDevImmobilisedVar(TEXT("Contention.LookDevImmobilised"), GLookDevImmobilised,
	TEXT("0 (default): the look-dev vehicle rows stand intact; 1: on their immobilised models. Read when Contention.LookDev builds "
		 "the lineup."));
#endif
// Which track the look-dev immobilised vehicles threw (#1258): 0 the model's own (its right), 1 the left (the hull drawn
// mirrored), -1 the right, 2 alternating along a row or column (the first right, the next left). Look-dev only.
int32 GLookDevTrackSide = 0;
#if !UE_BUILD_SHIPPING
FAutoConsoleVariableRef LookDevTrackSideVar(TEXT("Contention.LookDevTrackSide"), GLookDevTrackSide,
	TEXT("0 (default): look-dev immobilised vehicles show the model's own thrown track (right); 1 left; -1 right; 2 alternating. "
		 "Read when Contention.LookDev builds the lineup, with Contention.LookDevImmobilised 1."));
#endif

// The look-dev track side for the Index-th vehicle of a row or column.
int32 LookDevTrackSide(int32 Index)
{
	return GLookDevTrackSide == 2 ? (Index % 2 == 0 ? -1 : 1) : FMath::Clamp(GLookDevTrackSide, -1, 1);
}

// Wrecks draw Codex's Wreck13 pairs (#907 step 3) where complete, else the step-2 kit; Contention.WreckKit 1 draws the step-2
// kit only and 0 the older Hull_Wreck, for before/after shots and frame time in one run. Read when a vehicle is wrecked: wrecks
// already drawn stay as they are.
int32 GWreckKit = 2;
FAutoConsoleVariableRef WreckKitVar(TEXT("Contention.WreckKit"), GWreckKit,
	TEXT("2 (default): wrecks draw Codex's Wreck13 pairs, turret seated at its last bearing or thrown (#907 step 3), else the "
		 "step-2 kit; 1: the step-2 kit only; 0: the older wreck hull."));
// The Wreck13 pairs a wreck may draw under Contention.WreckKit.
uint8 Wreck13PairsAllowed(uint8 Pairs) { return GWreckKit >= 2 ? Pairs : 0; }

// #1236, a trial: a brewed-up ADC tank's thrown Wreck13 top meets the drawn ground on Codex's ring (ContentionKeel); 0 throws it on
// the older arc (#907 step 2). Read when a turret is thrown: tops already thrown keep theirs. Nothing in the sim reads it.
int32 GKeel = 1;
FAutoConsoleVariableRef KeelVar(TEXT("Contention.Keel"), GKeel,
	TEXT("1 (default): a brewed-up ADC tank's thrown turret meets the drawn ground on Codex's ring (#1236), its contacts timing "
		 "the dust, sound and ground mark; 0: the older arc. Read when a turret is thrown."));
#if !UE_BUILD_SHIPPING
// Contention.KeelReplay's request, applied by the next Tick (developer builds only).
bool GKeelReplay = false;
FAutoConsoleCommand KeelReplayCommand(TEXT("Contention.KeelReplay"),
	TEXT("Throws every look-dev brewed-up turret again from now (#1236), on Codex's ring or the older arc as Contention.Keel says "
		 "now: the throw's flight, contacts, dust, sound and marks played live. A developer command (not in shipping)."),
	FConsoleCommandDelegate::CreateLambda([]() { GKeelReplay = true; }));
#endif

// Codex's close-camera fittings (#1175): Contention.Fittings 0 draws vehicles without them, for before/after shots and frame time
// in one run. Read when a vehicle is made (a battle's vehicles, a new look-dev lineup): vehicles already drawn keep theirs.
bool GFittings = true;
#if !UE_BUILD_SHIPPING
FAutoConsoleVariableRef FittingsVar(TEXT("Contention.Fittings"), GFittings,
	TEXT("1 (default): vehicles with Codex's close-camera fittings draw them (#1175); 0: without. Read when a vehicle is made."));
#endif
// Codex's moving plates (#1187, ContentionPlates): the set an ADC tank is made with. 2 (the default, the lead's pick in #1187: the
// running gear shows under them at 40 m) Codex's shorter Spur plates, 1 the original ArdentDamage916 plates (kept for comparison),
// 0 #1175's fixed fittings instead. One set per vehicle (ARDENT.md: "Choose one set of fittings per vehicle"), read when a vehicle
// is made: vehicles already drawn keep theirs, so a battle is run once per set for the same hit stream.
int32 GPlates = 2;
#if !UE_BUILD_SHIPPING
FAutoConsoleVariableRef PlatesVar(TEXT("Contention.Plates"), GPlates,
	TEXT("Codex's moving side plates on the ADC tank (#1187): 2 (default) the shorter Spur plates, 1 the original ArdentDamage916 "
		 "plates, 0 #1175's fixed fittings instead. Read when a vehicle is made."));
#endif
// Codex's turret stowage (#1250, ContentionPlates' Pannier section): 1 (default) draws the carrier, cage and canvas load in place
// of the rail and rack on every ADC tank with plates, and lets a confirmed hit through the load tear it; 0 the old rail and rack
// (the load's mark is kept, and drawn again when it is switched back on). Read every frame, so one run can compare both.
int32 GPannier = 1;
#if !UE_BUILD_SHIPPING
FAutoConsoleVariableRef PannierVar(TEXT("Contention.Pannier"), GPannier,
	TEXT("1 (default): Codex's turret stowage (carrier, cage and canvas load, #1250) in place of the ADC tank's rail and rack; 0: the "
		 "rail and rack. Read every frame."));
#endif
// The loose sheets' ground marks (#1229, ContentionPlates::FMark): Contention.PlateMarks 0 makes none and hides the ones made (the
// on/off comparison in one run); Contention.PlateMarkCullM, when above 0, stops drawing a square of marks past that many metres from
// the camera (a draw cut only: the marks stay, and come back as the camera does). Both read every frame.
bool GPlateMarks = true;
float GPlateMarkCullM = 0.f;
#if !UE_BUILD_SHIPPING
FAutoConsoleVariableRef PlateMarksVar(TEXT("Contention.PlateMarks"), GPlateMarks,
	TEXT("1 (default): a loose Spur plate that strikes the ground leaves Codex's mark (#1229); 0: no new marks, and the ones made are "
		 "hidden."));
FAutoConsoleVariableRef PlateMarkCullVar(TEXT("Contention.PlateMarkCullM"), GPlateMarkCullM,
	TEXT("The plate marks' draw distance in metres (#1229); 0 (default): no cut."));
// Contention.PlateHit's queue, applied by the next Tick (developer builds only).
struct FLookDevPlateHit
{
	int32 Side = 0;
	double X = 0.0, Z = 0.0, Along = 0.0;
	bool bPenetration = false;
	bool bLoss = false;
};
TArray<FLookDevPlateHit> GLookDevPlateHits;
constexpr int32 MaxLookDevPlateHits = 64; // per tick: more than every seat of a column of four tanks
int32 GPlateHitSquad = -1;
FAutoConsoleVariableRef PlateHitSquadVar(TEXT("Contention.PlateHitSquad"), GPlateHitSquad,
	TEXT("Contention.PlateHit's target (#1187): -1 (default) every tank it can reach, else only that battle squad's (staging one tank "
		 "while others stand on the map)."));
FAutoConsoleCommandWithArgsAndOutputDevice PlateHitCommand(TEXT("Contention.PlateHit"),
	TEXT("Contention.PlateHit <left|right> <x cm> <z cm> <bounce|pen|loss> [along]: a confirmed armour hit through the battle's plate "
		 "path (#1187) on every living, drawn ADC tank with moving plates: on its hull box's left or right face, x cm along the hull "
		 "from its centre (forward +, within 1000), z cm above its foot (0..500), from outside that side, travelling along (default 0, "
		 "within 3) cm along the hull per cm inward. bounce scrapes, pen tears a hole, loss is a penetration the sim also damaged the "
		 "vehicle with (the plate may come off). The look-dev lineup's tanks and the battle's alike; a developer command (not in shipping)."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Out) {
		FLookDevPlateHit Hit;
		bool bOk = Args.Num() == 4 || Args.Num() == 5;
		if (bOk)
		{
			Hit.Side = Args[0].Equals(TEXT("left"), ESearchCase::IgnoreCase) ? 1 : Args[0].Equals(TEXT("right"), ESearchCase::IgnoreCase) ? -1 : 0;
			// A NaN fails every comparison below, so only finite values within the bounds pass.
			bOk = Hit.Side != 0 && LexTryParseString(Hit.X, *Args[1]) && LexTryParseString(Hit.Z, *Args[2]) && FMath::Abs(Hit.X) <= 1000.0
				&& Hit.Z >= 0.0 && Hit.Z <= 500.0;
		}
		if (bOk)
		{
			Hit.bLoss = Args[3].Equals(TEXT("loss"), ESearchCase::IgnoreCase);
			Hit.bPenetration = Hit.bLoss || Args[3].Equals(TEXT("pen"), ESearchCase::IgnoreCase);
			bOk = Hit.bPenetration || Args[3].Equals(TEXT("bounce"), ESearchCase::IgnoreCase);
		}
		if (bOk && Args.Num() == 5)
		{
			bOk = LexTryParseString(Hit.Along, *Args[4]) && FMath::Abs(Hit.Along) <= 3.0;
		}
		if (!bOk)
		{
			Out.Log(TEXT("usage: Contention.PlateHit <left|right> <x cm> <z cm> <bounce|pen|loss> [along]"));
			return;
		}
		// A cap on what one tick applies: a script cannot grow the queue without limit between ticks.
		if (GLookDevPlateHits.Num() >= MaxLookDevPlateHits)
		{
			Out.Log(FString::Printf(TEXT("Contention.PlateHit: %d hits already queued for this tick; this one is dropped"), MaxLookDevPlateHits));
			return;
		}
		GLookDevPlateHits.Add(Hit);
	}));
// Contention.CargoHit's queue (#1250), applied by the next Tick.
struct FLookDevCargoHit
{
	FVector RingCm = FVector::ZeroVector;
	double Bearing = 0.0, Elevation = 0.0;
	bool bPenetration = false;
};
TArray<FLookDevCargoHit> GLookDevCargoHits;
FAutoConsoleCommandWithArgsAndOutputDevice CargoHitCommand(TEXT("Contention.CargoHit"),
	TEXT("Contention.CargoHit <x cm> <y cm> <z cm> <bearing deg> <elevation deg> <bounce|pen>: a confirmed armour hit through the "
		 "battle's plate path (#1250) on every living, drawn ADC tank whose turret stowage is drawn, aimed at (x, y, z) in its turret's "
		 "ring frame (+x forward, +y right, z up from the ring; each within 500), from bearing degrees round the turret (0 ahead, 90 "
		 "its right, 180 behind) and elevation degrees above the horizontal (-30..89), 30 m out. Contention.PlateHitSquad picks one "
		 "squad as for Contention.PlateHit. A developer command (not in shipping)."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Out) {
		FLookDevCargoHit Hit;
		bool bOk = Args.Num() == 6 && LexTryParseString(Hit.RingCm.X, *Args[0]) && LexTryParseString(Hit.RingCm.Y, *Args[1])
			&& LexTryParseString(Hit.RingCm.Z, *Args[2]) && LexTryParseString(Hit.Bearing, *Args[3])
			&& LexTryParseString(Hit.Elevation, *Args[4]);
		// A NaN fails every comparison below, so only finite values within the bounds pass.
		bOk = bOk && FMath::Abs(Hit.RingCm.X) <= 500.0 && FMath::Abs(Hit.RingCm.Y) <= 500.0 && FMath::Abs(Hit.RingCm.Z) <= 500.0
			&& FMath::Abs(Hit.Bearing) <= 360.0 && Hit.Elevation >= -30.0 && Hit.Elevation <= 89.0;
		if (bOk)
		{
			Hit.bPenetration = Args[5].Equals(TEXT("pen"), ESearchCase::IgnoreCase);
			bOk = Hit.bPenetration || Args[5].Equals(TEXT("bounce"), ESearchCase::IgnoreCase);
		}
		if (!bOk)
		{
			Out.Log(TEXT("usage: Contention.CargoHit <x cm> <y cm> <z cm> <bearing deg> <elevation deg> <bounce|pen>"));
			return;
		}
		if (GLookDevCargoHits.Num() >= MaxLookDevPlateHits)
		{
			Out.Log(FString::Printf(TEXT("Contention.CargoHit: %d hits already queued for this tick; this one is dropped"), MaxLookDevPlateHits));
			return;
		}
		GLookDevCargoHits.Add(Hit);
	}));
#endif
// The look-dev column (#1175): Contention.LookDevColumn puts Count copies of one vehicle in a column in place of the lineup (no
// soldiers, no other vehicles), for a unit's close look and its frame time; with wrecks, its three Wreck13 fates beside it. Read
// when Contention.LookDev builds. Look-dev only.
struct FLookDevColumn
{
	FString UnitId;
	int32 Count = 0;
	float TraverseDeg = 0.f; // every other turret (the 2nd, 4th, ...) turned this far off the hull's heading, and every wreck's
	bool bWrecks = false;
};
TOptional<FLookDevColumn> GLookDevColumn;
#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithArgsAndOutputDevice LookDevColumnCommand(TEXT("Contention.LookDevColumn"),
	TEXT("Contention.LookDevColumn <unit> <count 1..16> <traverse degrees> <wrecks 0|1> | off: the next Contention.LookDev <x> <y> "
		 "stands <count> of that vehicle facing south in a column 12 m apart from 10 m north of the point, every other turret turned "
		 "<traverse> degrees; with wrecks, the unit knocked out, knocked out after immobilisation and brewed up (its turret thrown and "
		 "landed) 16 m east of the column's first three, turrets at the same traverse (#1175). off: the usual lineup. Look-dev only."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Out) {
		if (Args.Num() == 1 && Args[0].Equals(TEXT("off"), ESearchCase::IgnoreCase))
		{
			GLookDevColumn.Reset();
			return;
		}
		FLookDevColumn Column;
		// LexTryParseString is lenient ("8x" reads as 8), so the count is one or two digits before it is read.
		bool bCountDigits = Args.Num() == 4 && Args[1].Len() >= 1 && Args[1].Len() <= 2;
		for (int32 I = 0; bCountDigits && I < Args[1].Len(); ++I)
		{
			bCountDigits = FChar::IsDigit(Args[1][I]);
		}
		if (!bCountDigits || Args[0].IsEmpty() || !LexTryParseString(Column.Count, *Args[1]) || Column.Count < 1 || Column.Count > 16
			|| !LexTryParseString(Column.TraverseDeg, *Args[2]) || !FMath::IsFinite(Column.TraverseDeg) || FMath::Abs(Column.TraverseDeg) > 360.f
			|| (Args[3] != TEXT("0") && Args[3] != TEXT("1")))
		{
			Out.Log(TEXT("usage: Contention.LookDevColumn <unit> <count 1..16> <traverse degrees, -360..360> <wrecks 0|1> | off"));
			return;
		}
		Column.UnitId = Args[0];
		Column.bWrecks = Args[3] == TEXT("1");
		GLookDevColumn = Column;
	}));
#endif

// The split-door wreck bodies (#907 step 4, FVehicleArt::WreckDoorCarrier order): Codex's labels and the Wreck13 pair each stands
// in for; the set a wreck draws picks one (INDEX_NONE: a set without split-door bodies).
const TCHAR* WreckDoorLabel(int32 Body)
{
	return Body == 0 ? TEXT("burnt") : Body == 1 ? TEXT("disabled") : TEXT("turret_off");
}
ContentionUnitArt::EWreck13Pair WreckDoorPair(int32 Body)
{
	using ContentionUnitArt::EWreck13Pair;
	return Body == 0 ? EWreck13Pair::Burnt : Body == 1 ? EWreck13Pair::Disabled : EWreck13Pair::Thrown;
}
int32 WreckDoorBody(ContentionUnitArt::EWreckSet Set)
{
	using ContentionUnitArt::EWreckSet;
	return Set == EWreckSet::Burnt13 ? 0 : Set == EWreckSet::Disabled13 ? 1 : Set == EWreckSet::Thrown13 ? 2 : INDEX_NONE;
}

// The ground scorch under kit wrecks (#1041); Contention.WreckScorch 0 hides it (battle wrecks at once, the look-dev lineup when
// rebuilt), for before/after shots of one frame. Laid either way, so turning it back on shows every battle wreck's again.
bool GWreckScorch = true;
FAutoConsoleVariableRef WreckScorchVar(TEXT("Contention.WreckScorch"), GWreckScorch,
	TEXT("1 (default): a ground scorch under each wreck drawn with Codex's kit (#1041); 0: hidden."));

// A look-dev crowd (#818): Contention.LookDevCrowd stands this many soldiers in a grid, each playing a clip, for frame
// time with hundreds of men on screen. Built on the next tick, in place of the lineup.
struct FLookDevCrowd
{
	FVector2f At;
	int32 Count = 0;
};
TOptional<FLookDevCrowd> GLookDevCrowd;

#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithArgsAndOutputDevice LookDevCrowdCommand(TEXT("Contention.LookDevCrowd"),
	TEXT("Contention.LookDevCrowd <x> <y> <count>: stand <count> soldier models (1-2000) in a grid 2 m apart from this sim "
		 "point (metres) going east and north, each playing a clip (walk, run, crouch-walk, kneel, prone, crawl, fire...). "
		 "Contention.LookDevPose then sets them all. Look-dev only; the sim never sees them."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Out) {
		FLookDevCrowd Crowd;
		if (Args.Num() != 3 || !LexTryParseString(Crowd.At.X, *Args[0]) || !LexTryParseString(Crowd.At.Y, *Args[1])
			|| !LexTryParseString(Crowd.Count, *Args[2]) || !FMath::IsFinite(Crowd.At.X) || !FMath::IsFinite(Crowd.At.Y)
			|| FMath::Abs(Crowd.At.X) > 1e5f || FMath::Abs(Crowd.At.Y) > 1e5f || Crowd.Count < 1 || Crowd.Count > 2000)
		{
			Out.Log(TEXT("usage: Contention.LookDevCrowd <x> <y> <count 1-2000> (sim metres)"));
			return;
		}
		GLookDevCrowd = Crowd;
	}));
#endif

// A burst of consecutive frames (#341): proof that a short-lived effect is drawn, where one still rarely catches it.
FString GBurstDir;
int32 GBurstLeft = 0;
int32 GBurstFrame = 0;

#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithArgsAndOutputDevice CaptureBurstCommand(TEXT("Contention.CaptureBurst"),
	TEXT("Contention.CaptureBurst <frames> <name>: write the next <frames> frames (scene, no HUD) as "
		 "Saved/Capture/<name>/frame_NN.png."),
	FConsoleCommandWithArgsAndOutputDeviceDelegate::CreateLambda([](const TArray<FString>& Args, FOutputDevice& Out) {
		int32 Frames = 0;
		// The name becomes a folder under Saved/Capture: letters, digits, '_' and '-' only, so it can never be "." or ".."
		// or hold a separator.
		bool bName = Args.Num() == 2 && !Args[1].IsEmpty() && Args[1].Len() <= 64;
		for (int32 I = 0; bName && I < Args[1].Len(); ++I)
		{
			const TCHAR C = Args[1][I];
			bName = FChar::IsAlnum(C) || C == TEXT('_') || C == TEXT('-');
		}
		if (!bName || !LexTryParseString(Frames, *Args[0]) || Frames < 1 || Frames > 600)
		{
			Out.Log(TEXT("usage: Contention.CaptureBurst <1..600 frames> <name: letters, digits, _ and - only>"));
			return;
		}
		GBurstDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Capture"), Args[1]);
		GBurstLeft = Frames;
		GBurstFrame = 0;
	}));
#endif
} // namespace

AContentionBattleView::AContentionBattleView()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Vfx = CreateDefaultSubobject<UContentionVfxComponent>(TEXT("CombatEffects"));
	Audio = CreateDefaultSubobject<UContentionAudioComponent>(TEXT("CombatAudio"));
	Audio->SetupAttachment(RootComponent);
	Vfx->SetupAttachment(RootComponent);
	DestructionFx = CreateDefaultSubobject<UContentionDestructionFxComponent>(TEXT("DestructionEffects"));
	DestructionFx->SetupAttachment(RootComponent);
	Breach = CreateDefaultSubobject<UContentionBreachComponent>(TEXT("BreachCharges"));
	Breach->SetupAttachment(RootComponent);
	WeatherFx = CreateDefaultSubobject<UContentionWeatherComponent>(TEXT("Weather"));
	WeatherFx->SetupAttachment(RootComponent);
}

float AContentionBattleView::GetCameraShake() const
{
	return Vfx && GetWorld() ? Vfx->GetShake(GetWorld()->GetTimeSeconds()) : 0.f;
}

void AContentionBattleView::BeginPlay()
{
	Super::BeginPlay();
	Subsystem = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	// Placeholder soldiers for factions with no model yet: the template mannequins, tinted by side.
	UStaticMesh* PlaceholderRifle = LoadAsset<UStaticMesh>(RiflePath, Loaded);
	UAnimSequence* PlaceholderIdle = LoadAsset<UAnimSequence>(IdlePath, Loaded);
	UAnimSequence* PlaceholderWalk = LoadAsset<UAnimSequence>(WalkPath, Loaded);
	// Deaths: the lying versions soldier_anims.py authors (#443), else the template clips they are made from.
	TArray<UAnimSequence*> PlaceholderDeaths;
	for (int32 D = 0; D < UE_ARRAY_COUNT(DeathPaths); ++D)
	{
		const FString Lying = SourceAnimPath(*FString::Printf(TEXT("Death%d"), D));
		UAnimSequence* Anim = LoadObject<UAnimSequence>(nullptr, *Lying, nullptr, LOAD_NoWarn);
		if (Anim)
		{
			Loaded.Add(Anim);
		}
		else
		{
			Anim = LoadAsset<UAnimSequence>(DeathPaths[D], Loaded);
		}
		if (Anim)
		{
			PlaceholderDeaths.Add(Anim);
		}
	}
	// The authored combat clips, where setup has made them (optional: SoldierAnimFallback covers the gaps).
	UAnimSequence* PlaceholderAnims[static_cast<int32>(ESoldierAnim::Count)] = {};
	PlaceholderAnims[static_cast<int32>(ESoldierAnim::Idle)] = PlaceholderIdle;
	PlaceholderAnims[static_cast<int32>(ESoldierAnim::Walk)] = PlaceholderWalk;
	for (int32 A = 0; A < static_cast<int32>(ESoldierAnim::Count); ++A)
	{
		if (A != static_cast<int32>(ESoldierAnim::Idle))
		{
			const FString Path = SourceAnimPath(ContentionUnitArt::SoldierAnimName(static_cast<ESoldierAnim>(A)));
			if (UAnimSequence* Anim = LoadObject<UAnimSequence>(nullptr, *Path, nullptr, LOAD_NoWarn))
			{
				PlaceholderAnims[A] = Anim; // Walk: the in-place copy, when there is one
				Loaded.Add(Anim);
			}
		}
	}
	for (const TCHAR* Path : {ManneyPath, QuinnPath})
	{
		USkeletalMesh* Mesh = LoadAsset<USkeletalMesh>(Path, Loaded);
		if (Mesh && PlaceholderIdle && PlaceholderWalk) // the rifle and death animations are optional
		{
			FSoldierArt& Art = Placeholders.AddDefaulted_GetRef();
			Art.Mesh = Mesh;
			Art.Rifle = PlaceholderRifle;
			Art.RifleBone = TEXT("HandGrip_R"); // grip socket on SKM_Manny/Quinn_Simple
			FMemory::Memcpy(Art.Anims, PlaceholderAnims, sizeof(PlaceholderAnims));
			Art.Deaths = PlaceholderDeaths;
			Art.bTinted = true;
			Art.Rig.Build(Mesh->GetRefSkeleton());
		}
	}
	Cube = LoadAsset<UStaticMesh>(TEXT("/Engine/BasicShapes/Cube.Cube"), Loaded);
	Cylinder = LoadAsset<UStaticMesh>(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"), Loaded);
	ShapeMaterial = LoadAsset<UMaterialInterface>(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"), Loaded);
	// Models and mannequins live in Content/ (Perforce), so a fresh git clone has none: draw what there is rather than
	// crash (soldiers with neither a model nor a mannequin are not drawn).
	bAssetsReady = Cube && Cylinder && ShapeMaterial;
	if (!bAssetsReady || Placeholders.Num() == 0)
	{
		UE_LOG(LogContention, Error,
			TEXT("Battle view: placeholder assets missing (see warnings above); factions without a model are not drawn. "
				 "Copy the template mannequins into Content/Characters (STATUS.md)."));
	}

	FParse::Value(FCommandLine::Get(), TEXT("ContentionCapture="), CaptureDir);
	FParse::Value(FCommandLine::Get(), TEXT("ContentionSeconds="), CaptureSeconds);
	FParse::Value(FCommandLine::Get(), TEXT("ContentionCaptureFrom="), CaptureFrom);
	bCaptureUI = FParse::Param(FCommandLine::Get(), TEXT("ContentionCaptureUI"));
	if (Subsystem)
	{
		Film = ContentionFilm::FRecorder::FromCommandLine(*Subsystem);
	}
	StartTime = GetWorld()->GetTimeSeconds();
}

const TArray<AContentionBattleView::FSoldierArt>& AContentionBattleView::SoldierArtFor(const FString& Faction)
{
	if (const TArray<FSoldierArt>* Found = SoldierArts.Find(Faction))
	{
		return *Found;
	}
	TArray<FSoldierArt>& Arts = SoldierArts.Add(Faction);
	// The faction's rifle, and its LMG for the gunner variant (#650); the meshes carry their own Kit and Face materials.
	auto LoadWeapon = [&](const FString& Path) {
		return Path.IsEmpty() ? nullptr : LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn);
	};
	UStaticMesh* Rifle = LoadWeapon(ContentionUnitArt::RiflePath(Faction));
	UStaticMesh* Lmg = LoadWeapon(ContentionUnitArt::LmgPath(Faction));
	for (int32 N = 0; N < ContentionUnitArt::MaxSoldierVariants; ++N)
	{
		const FString MeshPath = ContentionUnitArt::SoldierMeshPath(Faction, N);
		USkeletalMesh* Mesh = MeshPath.IsEmpty() ? nullptr : LoadObject<USkeletalMesh>(nullptr, *MeshPath, nullptr, LOAD_NoWarn);
		if (!Mesh)
		{
			break; // variants are numbered from 0 without gaps
		}
		// The authored LODs (#650). The old five-LOD first-pass soldiers keep the engine's default sizes. This changes the
		// loaded asset in memory only; the game never saves it.
		if (Mesh->GetLODNum() == UE_ARRAY_COUNT(ContentionUnitArt::SoldierLodScreenSizes))
		{
			for (int32 L = 0; L < Mesh->GetLODNum(); ++L)
			{
				if (FSkeletalMeshLODInfo* Info = Mesh->GetLODInfo(L))
				{
					Info->ScreenSize.Default = ContentionUnitArt::SoldierLodScreenSizes[L];
				}
			}
		}
		auto Anim = [&](const FString& Name) {
			return LoadObject<UAnimSequence>(nullptr, *ContentionUnitArt::SoldierAnimPath(Faction, N, Name), nullptr, LOAD_NoWarn);
		};
		FSoldierArt Art;
		Art.Mesh = Mesh;
		Art.Rig.Build(Mesh->GetRefSkeleton());
		if (!Art.Rig.IsValid())
		{
			UE_LOG(LogContention, Warning, TEXT("Battle view: %s lacks a ragdoll bone: its men play death clips (#818)"), *MeshPath);
		}
		for (int32 A = 0; A < static_cast<int32>(ESoldierAnim::Count); ++A)
		{
			Art.Anims[A] = Anim(ContentionUnitArt::SoldierAnimName(static_cast<ESoldierAnim>(A)));
		}
		for (int32 D = 0; D < ContentionUnitArt::DeathAnimCount; ++D)
		{
			if (UAnimSequence* Death = Anim(FString::Printf(TEXT("Death%d"), D)))
			{
				Art.Deaths.Add(Death);
			}
		}
		if (!Art.Anims[static_cast<int32>(ESoldierAnim::Idle)] || !Art.Anims[static_cast<int32>(ESoldierAnim::Walk)])
		{
			UE_LOG(LogContention, Warning, TEXT("Battle view: %s has no retargeted idle/walk (run tools/unreal/setup_units.py)"),
				*MeshPath);
			continue;
		}
		// Variant N is role N; N can only exceed the roles if MaxSoldierVariants grows, then it is a rifleman.
		const bool bGunner = N < static_cast<int32>(ContentionUnitArt::ESoldierRole::Count) &&
							 ContentionUnitArt::SoldierHoldsLmg(static_cast<ContentionUnitArt::ESoldierRole>(N));
		UStaticMesh* Weapon = bGunner && Lmg ? Lmg : Rifle;
		Art.Rifle = Weapon;
		Art.RifleBone = ContentionUnitArt::RifleBone;
		Loaded.Add(Mesh);
		for (UAnimSequence* Clip : Art.Anims)
		{
			if (Clip)
			{
				Loaded.Add(Clip);
			}
		}
		for (UAnimSequence* Death : Art.Deaths)
		{
			Loaded.Add(Death);
		}
		if (Weapon)
		{
			Loaded.Add(Weapon);
		}
		Arts.Add(MoveTemp(Art));
	}
	if (Arts.Num() == 0)
	{
		Arts = Placeholders; // no model for this faction (yet): tinted mannequins
	}
	if (Arts.Num() > 0 && !Arts[0].bTinted && Arts.Num() < static_cast<int32>(ContentionUnitArt::ESoldierRole::Count))
	{
		UE_LOG(LogContention, Warning, TEXT("Battle view: faction %s has %d of %d soldier variants: the missing roles are drawn as the rifleman"),
			*Faction, Arts.Num(), static_cast<int32>(ContentionUnitArt::ESoldierRole::Count));
	}
	UE_LOG(LogContention, Display, TEXT("Battle view: faction %s drawn with %d %s"), *Faction, Arts.Num(),
		Arts.Num() > 0 && !Arts[0].bTinted ? TEXT("soldier model variant(s)") : TEXT("placeholder mannequin(s)"));
	return Arts;
}

const AContentionBattleView::FVehicleArt& AContentionBattleView::VehicleArtFor(const FString& UnitId)
{
	if (const FVehicleArt* Found = VehicleArts.Find(UnitId))
	{
		return *Found;
	}
	FVehicleArt& Art = VehicleArts.Add(UnitId);
	const FString HullPath = ContentionUnitArt::VehiclePartPath(UnitId, TEXT("Hull"));
	const FString TurretPath = ContentionUnitArt::VehiclePartPath(UnitId, TEXT("Turret"));
	Art.Hull = HullPath.IsEmpty() ? nullptr : LoadObject<UStaticMesh>(nullptr, *HullPath, nullptr, LOAD_NoWarn);
	Art.Turret = Art.Hull ? LoadObject<UStaticMesh>(nullptr, *TurretPath, nullptr, LOAD_NoWarn) : nullptr; // optional
	auto LoadPart = [&](ContentionUnitArt::EVehicleLook Look, bool bTurret) -> UStaticMesh*
	{
		const TCHAR* Part = ContentionUnitArt::VehicleLookPart(Look, bTurret);
		return Part && Art.Hull ? LoadObject<UStaticMesh>(nullptr, *ContentionUnitArt::VehiclePartPath(UnitId, Part), nullptr, LOAD_NoWarn) : nullptr;
	};
	Art.HullImmobilised = LoadPart(ContentionUnitArt::EVehicleLook::Immobilised, false);
	Art.TurretImmobilised = Art.HullImmobilised ? LoadPart(ContentionUnitArt::EVehicleLook::Immobilised, true) : nullptr;
	Art.HullWreck = LoadPart(ContentionUnitArt::EVehicleLook::Wreck, false);
	// Codex's wreck kit (#907 step 2), for a vehicle drawn with a model: referenced where Codex's importer put it, never
	// copied. The thrown turret needs its mount from the committed table as well as both pieces.
	auto LoadKit = [&](ContentionUnitArt::EWreckPiece Piece) -> UStaticMesh*
	{
		const FString Path = ContentionUnitArt::WreckKitPath(UnitId, Piece);
		return Art.Hull && !Path.IsEmpty() ? LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn) : nullptr;
	};
	Art.WreckBurnt = LoadKit(ContentionUnitArt::EWreckPiece::Burnt);
	if (const TOptional<FVector> Mount = Art.Hull ? ContentionUnitArt::WreckTurretMount(UnitId) : TOptional<FVector>())
	{
		Art.WreckTurretOff = LoadKit(ContentionUnitArt::EWreckPiece::TurretOff);
		Art.WreckTurret = Art.WreckTurretOff ? LoadKit(ContentionUnitArt::EWreckPiece::Detached) : nullptr;
		Art.TurretMount = *Mount;
	}
	// Codex's Wreck13 pairs (#907 step 3), cut from the run-13 bodies drawn alive: referenced like the step-2 kit. A pair is
	// bound only when both pieces load and both carry the Turret socket the seat and the throw are placed from (WRECK_KIT.md:
	// "bind only complete pairs"); a missing one leaves that outcome on the step-2 kit.
	using ContentionUnitArt::EWreck13Pair;
	using ContentionUnitArt::EWreck13Part;
	for (int32 P = 0; Art.Hull && P < static_cast<int32>(EWreck13Part::Count); ++P)
	{
		const FString Path = ContentionUnitArt::Wreck13Path(UnitId, static_cast<EWreck13Part>(P));
		Art.Wreck13[P] = Path.IsEmpty() ? nullptr : LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	}
	FString Pairs;
	for (int32 P = 0; P < static_cast<int32>(EWreck13Pair::Count); ++P)
	{
		const EWreck13Pair Pair = static_cast<EWreck13Pair>(P);
		const UStaticMesh* Body = Art.Wreck13[static_cast<int32>(ContentionUnitArt::Wreck13Body(Pair))];
		const UStaticMesh* Top = Art.Wreck13[static_cast<int32>(ContentionUnitArt::Wreck13Top(Pair))];
		if (Body && Top && Body->FindSocket(ContentionUnitArt::TurretSocket) && Top->FindSocket(ContentionUnitArt::TurretSocket))
		{
			Art.Wreck13Pairs |= ContentionUnitArt::Wreck13Bit(Pair);
			Pairs += Pairs.IsEmpty() ? TEXT("") : TEXT(", ");
			Pairs += Pair == EWreck13Pair::Burnt ? TEXT("burnt") : Pair == EWreck13Pair::Disabled ? TEXT("disabled") : TEXT("thrown");
		}
	}
	// Codex's split light-vehicle kit (#907 step 4, tools/unreal/setup_ltv_doors.py), bound only complete (DOORS.md: "bind a
	// complete set or retain the normal Wreck13 fallback"): the driving set needs both carriers (with the Turret socket when the
	// vehicle has a turret) and all 12 panels; a wreck body its carrier with the Turret and four Door_<key> sockets and its 12
	// panels, and the Wreck13 pair it stands in for.
	FString DoorKit = TEXT("none");
	if (Art.Hull && ContentionLtvDoors::HasKit(UnitId))
	{
		using ContentionLtvDoors::EKey;
		using ContentionLtvDoors::EPose;
		using ContentionLtvDoors::ESkin;
		auto Load = [](const FString& Path) -> UStaticMesh* {
			return Path.IsEmpty() ? nullptr : LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		};
		auto Seats = [&](const UStaticMesh* Mesh) { return Mesh && (!Art.Turret || Mesh->FindSocket(ContentionUnitArt::TurretSocket)); };
		bool bAll = true;
		for (int32 P = 0; P < static_cast<int32>(EPose::Count); ++P)
		{
			Art.DoorCarrier[P] = Load(ContentionLtvDoors::DrivingCarrierPath(UnitId, static_cast<EPose>(P)));
			bAll &= Seats(Art.DoorCarrier[P]);
		}
		for (int32 K = 0; K < ContentionLtvDoors::KeyCount; ++K)
		{
			for (int32 S = 0; S < ContentionLtvDoors::ShapeCount; ++S)
			{
				Art.DoorPanel[K][S] = Load(ContentionLtvDoors::DrivingPanelPath(UnitId, static_cast<EKey>(K), static_cast<ESkin>(S)));
				bAll &= Art.DoorPanel[K][S] != nullptr;
			}
		}
		Art.bDoors = bAll;
		DoorKit = bAll ? TEXT("driving") : TEXT("driving incomplete");
		for (int32 B = 0; B < UE_ARRAY_COUNT(Art.WreckDoorCarrier); ++B)
		{
			UStaticMesh* Carrier = Load(ContentionLtvDoors::WreckCarrierPath(UnitId, WreckDoorLabel(B)));
			bool bBody = Seats(Carrier) && (Art.Wreck13Pairs & ContentionUnitArt::Wreck13Bit(WreckDoorPair(B))) != 0;
			for (int32 K = 0; K < ContentionLtvDoors::KeyCount; ++K)
			{
				bBody &= Carrier && Carrier->FindSocket(ContentionLtvDoors::DoorSocket(static_cast<EKey>(K))) != nullptr;
				for (int32 S = 0; S < ContentionLtvDoors::ShapeCount; ++S)
				{
					Art.WreckDoorPanel[B][K][S] = Load(ContentionLtvDoors::WreckPanelPath(UnitId, WreckDoorLabel(B), static_cast<EKey>(K),
						static_cast<ESkin>(S)));
					bBody &= Art.WreckDoorPanel[B][K][S] != nullptr;
				}
			}
			Art.WreckDoorCarrier[B] = Carrier;
			Art.WreckDoorBodies |= static_cast<uint8>(bBody ? (1u << B) : 0u);
			DoorKit += FString::Printf(TEXT(", %s wreck %s"), WreckDoorLabel(B), bBody ? TEXT("yes") : TEXT("no"));
		}
		// Codex's closed hulls (#1174, CLOSED_HULLS.md 4: "only when the complete matching set is ready"): both poses, seated
		// like the carriers, and only with the driving kit they match.
		bool bClosed = Art.bDoors;
		for (int32 P = 0; P < static_cast<int32>(EPose::Count); ++P)
		{
			Art.ClosedHull[P] = Load(ContentionLtvDoors::ClosedHullPath(UnitId, static_cast<EPose>(P)));
			bClosed &= Seats(Art.ClosedHull[P]);
		}
		Art.bClosed = bClosed;
		DoorKit += Art.bClosed ? TEXT(", closed hulls") : TEXT(", no closed hulls");
		// The marks' materials (#1174, ContentionLtvPaint): Plate13 for the faction and the char, a Dent instance per bent mesh of
		// the driving kit and of each complete wreck body. All or none: a door is never left half bound.
		using ContentionLtvPaint::EBody;
		auto LoadMaterial = [](const FString& Path) -> UMaterialInterface* {
			return Path.IsEmpty() ? nullptr : LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		};
		Art.PlateMaterial[0] = LoadMaterial(ContentionLtvPaint::PlateMaterialPath(UnitId, EBody::Driving));
		Art.PlateMaterial[1] = LoadMaterial(ContentionLtvPaint::PlateMaterialPath(UnitId, EBody::Burnt));
		bool bMarks = Art.bDoors && Art.PlateMaterial[0] && Art.PlateMaterial[1];
		for (int32 B = 0; B < static_cast<int32>(EBody::Count); ++B)
		{
			const bool bUsed = B == 0 || (Art.WreckDoorBodies & (1u << (B - 1)));
			for (int32 K = 0; bUsed && K < ContentionLtvDoors::KeyCount; ++K)
			{
				Art.DentInstance[B][K] = LoadMaterial(ContentionLtvPaint::DentInstancePath(UnitId, static_cast<EBody>(B), static_cast<EKey>(K)));
				bMarks &= Art.DentInstance[B][K] != nullptr;
			}
		}
		Art.bMarks = bMarks;
		DoorKit += Art.bMarks ? TEXT(", marks") : TEXT(", no marks");
		if (Art.bDoors && !Art.bMarks)
		{
			// Some or none of the marks' materials loaded: name the first missing one, so a half-installed kit is not silent.
			FString Missing = !Art.PlateMaterial[0] ? ContentionLtvPaint::PlateMaterialPath(UnitId, EBody::Driving)
				: !Art.PlateMaterial[1]			   ? ContentionLtvPaint::PlateMaterialPath(UnitId, EBody::Burnt)
												   : FString();
			for (int32 B = 0; Missing.IsEmpty() && B < static_cast<int32>(EBody::Count); ++B)
			{
				const bool bUsed = B == 0 || (Art.WreckDoorBodies & (1u << (B - 1)));
				for (int32 K = 0; Missing.IsEmpty() && bUsed && K < ContentionLtvDoors::KeyCount; ++K)
				{
					if (!Art.DentInstance[B][K])
					{
						Missing = ContentionLtvPaint::DentInstancePath(UnitId, static_cast<EBody>(B), static_cast<EKey>(K));
					}
				}
			}
			UE_LOG(LogContention, Warning, TEXT("Battle view: %s draws no door marks: %s did not load (tools/unreal/setup_ltv_marks.py build)"),
				*UnitId, Missing.IsEmpty() ? TEXT("a marks material") : *Missing);
		}
	}
	// Codex's close-camera fittings (#1175, setup_ardent_fittings.py), for a vehicle drawn with a model; each part on its own (a
	// turret fitting needs the turret). Drawn while the hull is above its last LOD (ContentionFittings::MaxDrawCm).
	FString Fittings = TEXT("none");
	for (int32 P = 0; Art.Hull && P < ContentionFittings::PartCount; ++P)
	{
		const ContentionFittings::EPart Part = static_cast<ContentionFittings::EPart>(P);
		const FString Path = Part == ContentionFittings::EPart::Turret && !Art.Turret ? FString() : ContentionFittings::MeshPath(UnitId, Part);
		Art.Fitting[P] = Path.IsEmpty() ? nullptr : LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (Art.Fitting[P])
		{
			Loaded.Add(Art.Fitting[P]);
			Fittings = (Fittings == TEXT("none") ? FString() : Fittings + TEXT(", ")) + ContentionFittings::PartName(Part);
		}
	}
	// The hull's last-LOD distance (ContentionFittings::MaxDrawCm): the fittings and the moving plates are drawn nearer than it. Without
	// one (no render data, one LOD, a bad bound) there is nowhere to stop them: they are not drawn rather than drawn at every range.
	auto LastLodCm = [&Art]() -> float
	{
		const FStaticMeshRenderData* Render = Art.Hull->GetRenderData();
		const int32 Lods = Render ? FMath::Min(Render->LODResources.Num(), MAX_STATIC_MESH_LODS) : 0;
		return Lods > 1 ? ContentionFittings::MaxDrawCm(static_cast<float>(Art.Hull->GetBounds().SphereRadius),
							  Render->ScreenSize[Lods - 1].GetValue(), GetDefault<UContentionCameraSettings>()->FieldOfView, ContentionFittings::DrawAspect)
						: 0.f;
	};
	if (Art.Fitting[0] || Art.Fitting[1])
	{
		Art.FittingDrawCm = LastLodCm();
		if (Art.FittingDrawCm > 0.f)
		{
			Fittings += FString::Printf(TEXT(" to %.0f m"), Art.FittingDrawCm / 100.f);
		}
		else
		{
			Art.Fitting[0] = Art.Fitting[1] = nullptr;
			Fittings = FString::Printf(TEXT("none (the hull has no last-LOD distance to draw %s to)"), *Fittings);
		}
	}
	// Codex's moving plates (#1187, setup_ardent_plates.py): the whole kit or none, and only on the ADC tank's hull and turret models.
	FString Plates = TEXT("none");
	if (Art.Hull && Art.Turret && ContentionPlates::HasKit(UnitId))
	{
		FString Missing, MissingStowage;
		for (int32 M = 0; M < ContentionPlates::MeshCount; ++M)
		{
			const FString Path = ContentionPlates::MeshPath(static_cast<ContentionPlates::EMesh>(M));
			Art.PlateMesh[M] = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
			FString& Gap = M < ContentionPlates::PlateKitMeshes ? Missing : MissingStowage;
			if (Art.PlateMesh[M])
			{
				Loaded.Add(Art.PlateMesh[M]);
			}
			else if (Gap.IsEmpty())
			{
				Gap = Path;
			}
		}
		Art.PlateDrawCm = Missing.IsEmpty() ? LastLodCm() : 0.f;
		Art.bPlates = Missing.IsEmpty() && ContentionPlates::TablesReady() && Art.PlateDrawCm > 0.f;
		Plates = Art.bPlates ? FString::Printf(TEXT("rail and rack to %.0f m, %d plates at every range (Contention.Plates %d)"),
								   Art.PlateDrawCm / 100.f, ContentionPlates::Stations, GPlates)
			: !Missing.IsEmpty()			 ? FString::Printf(TEXT("none (%s did not load: tools/unreal/setup_ardent_plates.py)"), *Missing)
			: !ContentionPlates::TablesReady() ? FString(TEXT("none (the compiled-in contact tables did not load)"))
											   : FString(TEXT("none (the hull has no last-LOD distance to draw them to)"));
		// #1250: the stowage needs the plates, its three meshes and the traced tables in Content.
		Art.bPannier = Art.bPlates && MissingStowage.IsEmpty() && ContentionPlates::PannierTablesReady();
		Plates += Art.bPannier ? FString::Printf(TEXT("; turret stowage (Contention.Pannier %d)"), GPannier)
			: !Art.bPlates			   ? FString()
			: !MissingStowage.IsEmpty() ? FString::Printf(TEXT("; no turret stowage (%s did not load: tools/unreal/setup_pannier.py)"),
										  *MissingStowage)
										: FString(TEXT("; no turret stowage (its traced tables are not in Content/Units/Vehicles/Combat/Plates/"
														"Pannier: tools/unreal/setup_pannier.py)"));
	}
	for (UStaticMesh* Mesh : {Art.Hull, Art.Turret, Art.HullImmobilised, Art.TurretImmobilised, Art.HullWreck, Art.WreckBurnt,
			 Art.WreckTurretOff, Art.WreckTurret})
	{
		if (Mesh)
		{
			Loaded.Add(Mesh);
		}
	}
	for (UStaticMesh* Mesh : Art.Wreck13)
	{
		if (Mesh)
		{
			Loaded.Add(Mesh);
		}
	}
	auto Keep = [&](UStaticMesh* Mesh) {
		if (Mesh)
		{
			Loaded.Add(Mesh);
		}
	};
	for (UStaticMesh* Mesh : Art.DoorCarrier)
	{
		Keep(Mesh);
	}
	for (UStaticMesh* Mesh : Art.ClosedHull)
	{
		Keep(Mesh);
	}
	for (UMaterialInterface* Material : Art.PlateMaterial)
	{
		if (Material)
		{
			Loaded.Add(Material);
		}
	}
	for (const auto& Body : Art.DentInstance)
	{
		for (UMaterialInterface* Material : Body)
		{
			if (Material)
			{
				Loaded.Add(Material);
			}
		}
	}
	for (UStaticMesh* Mesh : Art.WreckDoorCarrier)
	{
		Keep(Mesh);
	}
	for (int32 K = 0; K < ContentionLtvDoors::KeyCount; ++K)
	{
		for (int32 S = 0; S < ContentionLtvDoors::ShapeCount; ++S)
		{
			Keep(Art.DoorPanel[K][S]);
			for (int32 B = 0; B < UE_ARRAY_COUNT(Art.WreckDoorCarrier); ++B)
			{
				Keep(Art.WreckDoorPanel[B][K][S]);
			}
		}
	}
	UE_LOG(LogContention, Display, TEXT("Battle view: vehicle %s drawn with %s (immobilised model %s, wreck model %s, wreck kit %s, Wreck13 %s, "
		"split doors %s, fittings %s, moving plates %s)"),
		*UnitId, Art.Hull ? (Art.Turret ? TEXT("its hull and turret models") : TEXT("its hull model")) : TEXT("placeholder boxes"),
		Art.HullImmobilised ? TEXT("yes") : TEXT("no"), Art.HullWreck ? TEXT("yes") : TEXT("no"),
		!Art.WreckBurnt ? TEXT("none") : Art.WreckTurret ? TEXT("burnt, turret off and thrown turret") : TEXT("burnt"),
		Pairs.IsEmpty() ? TEXT("none") : *Pairs, *DoorKit, *Fittings, *Plates);
	return Art;
}

ContentionUnitArt::EWreckSet AContentionBattleView::FVehicleArt::WreckSet(bool bBrewedUp, bool bImmobilised) const
{
	return ContentionUnitArt::ChooseWreck(bBrewedUp, bImmobilised, Wreck13PairsAllowed(Wreck13Pairs),
		ContentionUnitArt::WreckBody(bBrewedUp, WreckBurnt != nullptr, WreckTurretOff != nullptr, WreckTurret != nullptr));
}

UStaticMesh* AContentionBattleView::FVehicleArt::WreckBodyMesh(ContentionUnitArt::EWreckSet Set) const
{
	using ContentionUnitArt::EWreckSet;
	if (const TOptional<ContentionUnitArt::EWreck13Pair> Pair = ContentionUnitArt::Wreck13PairOf(Set))
	{
		return Wreck13[static_cast<int32>(ContentionUnitArt::Wreck13Body(*Pair))];
	}
	return Set == EWreckSet::KitThrown ? WreckTurretOff : Set == EWreckSet::KitBurnt ? WreckBurnt : nullptr;
}

UStaticMesh* AContentionBattleView::FVehicleArt::WreckTopMesh(ContentionUnitArt::EWreckSet Set) const
{
	if (const TOptional<ContentionUnitArt::EWreck13Pair> Pair = ContentionUnitArt::Wreck13PairOf(Set))
	{
		return Wreck13[static_cast<int32>(ContentionUnitArt::Wreck13Top(*Pair))];
	}
	return Set == ContentionUnitArt::EWreckSet::KitThrown ? WreckTurret : nullptr;
}

bool AContentionBattleView::WreckAnchors(uint32 Soldier, bool bBrewedUp, ContentionUnitArt::FWreckAnchors& Out) const
{
	const FSoldierView* V = Views.IsValidIndex(static_cast<int32>(Soldier)) ? &Views[Soldier] : nullptr;
	if (!V || !V->bPlaced)
	{
		return false;
	}
	if (V->Pose == EPose::Dead)
	{
		return AnchorsOf(*V, V->WreckSet, Out); // the body it draws
	}
	// Not drawn dead yet (the effects start on the fate's event): the body its death will draw (Wreck reads the same flag).
	const FVehicleArt* Art = !V->UnitId.IsEmpty() ? VehicleArts.Find(V->UnitId) : nullptr;
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	const bool bImmobilised = Sim && Soldier < Sim->soldierCount() && Sim->soldierImmobilised(Soldier);
	return Art && GWreckKit > 0 && AnchorsOf(*V, Art->WreckSet(bBrewedUp, bImmobilised), Out);
}

bool AContentionBattleView::WreckAnchorsNear(FVector2f Metres, ContentionUnitArt::FWreckAnchors& Out) const
{
	for (const TArray<FSoldierView>* List : {&LookDev, &Views})
	{
		for (const FSoldierView& V : *List)
		{
			if (V.Vehicle && V.Pose == EPose::Dead
				&& FVector2f::Distance(ContentionCoords::ToSim(V.Vehicle->GetComponentLocation()), Metres) < 3.f
				&& AnchorsOf(V, V.WreckSet, Out))
			{
				return true;
			}
		}
	}
	return false;
}

bool AContentionBattleView::AnchorsOf(const FSoldierView& V, ContentionUnitArt::EWreckSet Set, ContentionUnitArt::FWreckAnchors& Out) const
{
	const FVehicleArt* Art = V.Vehicle && !V.UnitId.IsEmpty() ? VehicleArts.Find(V.UnitId) : nullptr;
	const UStaticMesh* Body = Art ? Art->WreckBodyMesh(Set) : nullptr;
	const UStaticMeshSocket* Fire = Body ? Body->FindSocket(ContentionUnitArt::WreckFireSocket) : nullptr;
	if (!Fire)
	{
		return false;
	}
	// The vehicle's frame as drawn (it stops where it died; the sim does not move a dead vehicle), the kit turned onto it.
	const FTransform Frame = V.Vehicle->GetComponentTransform();
	auto World = [&](const UStaticMeshSocket* S) { return Frame.TransformPosition(ContentionUnitArt::KitToHull(S->RelativeLocation)); };
	Out.Fire = World(Fire);
	Out.bWreck13 = ContentionUnitArt::Wreck13PairOf(Set).IsSet();
	const UStaticMeshSocket* Smoke = Body->FindSocket(ContentionUnitArt::WreckSmokeSocket);
	Out.Smoke = Smoke ? World(Smoke) : Out.Fire;
	Out.Hatches.Reset();
	for (int32 H = 0; H < ContentionUnitArt::MaxWreckHatches; ++H)
	{
		if (const UStaticMeshSocket* Hatch = Body->FindSocket(ContentionUnitArt::WreckHatchSocket(H)))
		{
			Out.Hatches.Add(World(Hatch));
		}
	}
	return true;
}

void AContentionBattleView::MakeSoldier(FSoldierView& V, int32 Index, int32 Side, const FString& Faction,
	ContentionUnitArt::ESoldierRole ModelRole, const ContentionAppearance::FSoldierLook* Look)
{
	const TArray<FSoldierArt>& Arts = SoldierArtFor(Faction);
	if (Arts.Num() == 0)
	{
		return; // nothing to draw him with
	}
	// Placeholders: Manny twice, Quinn once (as before #360); models: the variant of his role (#650), the rifleman if the
	// faction has fewer variants than roles.
	const int32 RoleVariant = static_cast<int32>(ModelRole);
	const int32 Pick = Arts[0].bTinted ? (Arts.Num() == 2 ? (Index % 3 == 2 ? 1 : 0) : Index % Arts.Num())
									   : (RoleVariant < Arts.Num() ? RoleVariant : 0);
	const FSoldierArt& Art = Arts[Pick];
	V.Art = &Art;
	V.Body = NewObject<USkeletalMeshComponent>(this);
	V.bRestoreClimbRate = false; // The override belongs to one body.
	V.Body->SetSkeletalMesh(Art.Mesh);
	// Our own anim instance (no Blueprint): one clip at a time, cross-faded on change (#378).
	V.Body->SetAnimationMode(EAnimationMode::AnimationBlueprint);
	V.Body->SetAnimInstanceClass(UContentionSoldierAnimInstance::StaticClass());
	V.Body->SetupAttachment(RootComponent);
	V.Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	// Hundreds of men: pose only those on screen, and animate distant ones at a lower rate.
	V.Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	V.Body->bEnableUpdateRateOptimizations = true;
	// The model soldiers' bounds come from the mesh, not its physics asset (#380): the importer's physics asset for the
	// MPFB skeleton has centimetre-sized bodies, so the component's bounds were a ~2 x 4 x 24 cm sliver at chest height.
	// GPU occlusion tests on a box that thin fail most frames, so the body vanished on those frames: men looked
	// see-through close up (TSR blends the frames) and were all but gone at 100 m, leaving the rifle and the shadow.
	V.Body->bComponentUseFixedSkelBounds = !Art.bTinted;
	V.Body->RegisterComponent();
	if (Art.bTinted)
	{
		for (int32 M = 0; M < V.Body->GetNumMaterials(); ++M)
		{
			UMaterialInstanceDynamic* MID = V.Body->CreateDynamicMaterialInstance(M);
			MID->SetVectorParameterValue(TEXT("Paint Tint"), SideColour[Side]); // M_Mannequin's paint colour
			V.Paint.Add(MID);
		}
	}
	if (!Art.bTinted) // the camouflaged models (not the side-painted mannequins): side colour at distance (#380)
	{
		V.SideTint = SideTintFor(Side);
		ApplySideTint(V);
	}
	if (Art.Rifle)
	{
		V.Rifle = NewObject<UStaticMeshComponent>(this);
		V.Rifle->SetStaticMesh(Art.Rifle);
		V.Rifle->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		V.Rifle->SetupAttachment(V.Body, Art.RifleBone);
		V.Rifle->RegisterComponent();
	}
	if (Look && GSoldierLooks && !Art.bTinted) // the mannequin placeholders have no kit or cloth parameters
	{
		ApplyLook(V, *Look);
	}
}

void AContentionBattleView::ApplyLook(FSoldierView& V, const ContentionAppearance::FSoldierLook& Look)
{
	if (!V.Body)
	{
		return;
	}
	V.LookId = Look.Id;
	// Custom primitive data costs no material instance: a material reads it or ignores it.
	float Data[ContentionAppearance::SoldierDataFloats];
	ContentionAppearance::SoldierData(Look, Data);
	for (int32 I = 0; I < ContentionAppearance::SoldierDataFloats; ++I)
	{
		V.Body->SetCustomPrimitiveDataFloat(I, Data[I]);
	}
	// The art side's cloth materials take Cut and Weather as vector parameters (claude-brief.md, 13 December): an
	// instance only where a material has one of them, so other models keep their shared materials.
	const FLinearColor Cut(static_cast<float>(Look.Cut.X), static_cast<float>(Look.Cut.Y), static_cast<float>(Look.Cut.Z), 0.f);
	const FLinearColor Weather(static_cast<float>(Look.Weather.X), static_cast<float>(Look.Weather.Y),
		static_cast<float>(Look.Weather.Z), 0.f);
	for (int32 M = 0; M < V.Body->GetNumMaterials(); ++M)
	{
		const UMaterialInterface* Material = V.Body->GetMaterial(M);
		FLinearColor Unused;
		const bool bCut = Material && Material->GetVectorParameterValue(FHashedMaterialParameterInfo(ContentionAppearance::CutParam), Unused);
		const bool bWeather =
			Material && Material->GetVectorParameterValue(FHashedMaterialParameterInfo(ContentionAppearance::WeatherParam), Unused);
		if (bCut || bWeather)
		{
			UMaterialInstanceDynamic* MID = V.Body->CreateDynamicMaterialInstance(M);
			MID->SetVectorParameterValue(ContentionAppearance::CutParam, Cut);
			MID->SetVectorParameterValue(ContentionAppearance::WeatherParam, Weather);
			++LookMaterials;
		}
	}
	// His kit (march_cast.py: snapped to spine_03, no weld, no collision); plain, or a kit not imported, adds nothing.
	UStaticMesh* KitMesh = KitMeshFor(Look);
	if (KitMesh && V.Body->GetBoneIndex(ContentionAppearance::KitBone) != INDEX_NONE)
	{
		V.Kit = NewObject<UStaticMeshComponent>(this);
		V.Kit->SetStaticMesh(KitMesh);
		V.Kit->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		V.Kit->SetupAttachment(V.Body, ContentionAppearance::KitBone);
		V.Kit->RegisterComponent();
		ApplySideTint(V);
	}
}

UStaticMesh* AContentionBattleView::KitMeshFor(const ContentionAppearance::FSoldierLook& Look)
{
	const FString Path = ContentionAppearance::KitModelPath(Look);
	if (Path.IsEmpty())
	{
		return nullptr;
	}
	if (UStaticMesh* const* Found = KitMeshes.Find(Path))
	{
		return *Found;
	}
	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn);
	KitMeshes.Add(Path, Mesh);
	if (Mesh)
	{
		Loaded.Add(Mesh);
	}
	UE_LOG(LogContention, Display, TEXT("Battle view: kit model %s %s"), *Path, Mesh ? TEXT("loaded") : TEXT("not imported (plain)"));
	return Mesh;
}

UMaterialInstanceDynamic* AContentionBattleView::SideTintFor(int32 Side)
{
	// Callers run from Tick after its IsRunning() guard, so the sim exists; checked anyway (a null here would crash).
	// Without a sim nothing is loaded or marked tried, so the next soldier tries again (Contention.Units.SideTint).
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	if (!Sim)
	{
		return nullptr;
	}
	if (!bSideTintTried)
	{
		bSideTintTried = true;
		UMaterialInterface* Tint = LoadObject<UMaterialInterface>(nullptr, ContentionUnitArt::SoldierSideTintPath, nullptr, LOAD_NoWarn);
		const UContentionHudSettings* Settings = GetDefault<UContentionHudSettings>();
		const FString Invalid = Settings->Validate();
		if (!Tint || !Invalid.IsEmpty())
		{
			UE_LOG(LogContention, Warning, TEXT("Battle view: model soldiers drawn without a side tint (%s)"),
				Tint ? *Invalid : TEXT("no M_SoldierSideTint: run tools/unreal/setup_units.py"));
			return nullptr;
		}
		// The HUD's side colours (data/factions.json, by the faction each player fights for), else the built-in pair.
		const TMap<FString, FLinearColor> Colours = ContentionFactions::LoadColours();
		const TArray<FString> Factions =
			ContentionFactions::PlayerFactions(*Sim, Subsystem->GetData(), Subsystem->GetScenario());
		for (int32 S = 0; S < 2; ++S)
		{
			const FLinearColor* Colour = Factions.IsValidIndex(S) ? Colours.Find(Factions[S]) : nullptr;
			UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(Tint, this);
			MID->SetVectorParameterValue(TEXT("SideColour"), Colour ? *Colour : SideColour[S]);
			MID->SetScalarParameterValue(TEXT("NearMetres"), Settings->SoldierTintNearMetres);
			MID->SetScalarParameterValue(TEXT("FarMetres"), Settings->SoldierTintFarMetres);
			MID->SetScalarParameterValue(TEXT("Opacity"), Settings->SoldierTintOpacity);
			MID->SetScalarParameterValue(TEXT("RimOpacity"), Settings->SoldierTintRimOpacity);
			MID->SetScalarParameterValue(TEXT("TopOpacity"), Settings->SoldierTintTopOpacity);
			MID->SetScalarParameterValue(TEXT("Glow"), Settings->SoldierTintGlow);
			SideTints[S] = MID;
			Loaded.Add(MID);
		}
	}
	return SideTints[Side == 0 ? 0 : 1];
}

void AContentionBattleView::ApplySideTint(FSoldierView& V) const
{
	if (V.Body && V.Art && !V.Art->bTinted)
	{
		V.Body->SetOverlayMaterial(bSideTintOn ? V.SideTint : nullptr);
		if (V.Kit)
		{
			V.Kit->SetOverlayMaterial(bSideTintOn ? V.SideTint : nullptr); // his pack reads as his side too (#862)
		}
	}
}

void AContentionBattleView::MakeVehicle(FSoldierView& V, int32 Side, const FString& UnitId)
{
	V.Vehicle = NewObject<USceneComponent>(this);
	V.Vehicle->SetupAttachment(RootComponent);
	V.Vehicle->RegisterComponent();
	const FVehicleArt& Art = VehicleArtFor(UnitId);
	if (Art.Hull)
	{
		// The model (#360): the hull follows the sim's heading, the turret turns toward the target on its own.
		UStaticMeshComponent* Hull = NewObject<UStaticMeshComponent>(this);
		UStaticMesh* HullMesh = SingleHull(Art, ContentionUnitArt::EVehicleLook::Sound);
		Hull->SetStaticMesh(HullMesh);
		Hull->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Hull->SetupAttachment(V.Vehicle);
		Hull->RegisterComponent();
		V.Hull = Hull;
		V.UnitId = UnitId;
		V.bModelPaint = true;
		for (int32 M = 0; M < Hull->GetNumMaterials(); ++M)
		{
			V.Paint.Add(Hull->CreateDynamicMaterialInstance(M));
		}
		if (Art.Turret)
		{
			UStaticMeshComponent* Turret = NewObject<UStaticMeshComponent>(this);
			Turret->SetStaticMesh(Art.Turret);
			Turret->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			// The turret ring: the hull's socket if the model has one, else the hull's origin.
			Turret->SetupAttachment(Hull, HullMesh->FindSocket(ContentionUnitArt::TurretSocket) ? ContentionUnitArt::TurretSocket : NAME_None);
			Turret->RegisterComponent();
			for (int32 M = 0; M < Turret->GetNumMaterials(); ++M)
			{
				V.Paint.Add(Turret->CreateDynamicMaterialInstance(M));
			}
			V.Turret = Turret;
		}
		ApplyAlloyPaint(V); // #1284: the Alloy paint trial, if it is on
		// Codex's moving plates (#1187): one set per vehicle, chosen now; drawn in the shared instanced batches (UpdatePlates), in
		// place of the fixed fittings (SPUR.md: "Exclude the fixed fittings in Ardent916 throughout").
		const ContentionPlates::ESet PlateSet = !Art.bPlates || GPlates <= 0 ? ContentionPlates::ESet::Fixed
			: GPlates >= 2 ? ContentionPlates::ESet::Spur : ContentionPlates::ESet::Original;
		if (PlateSet != ContentionPlates::ESet::Fixed)
		{
			V.Plates = MakeShared<ContentionPlates::FTank>(PlateSet);
		}
		// The fittings (#1175): plain components with the mesh's own material, on the live parts (PlaceFittings); the battle view
		// makes their instances with the others' when the look changes (a wreck chars them).
		for (int32 P = 0; GFittings && !V.Plates && P < ContentionFittings::PartCount; ++P)
		{
			if (Art.Fitting[P])
			{
				UStaticMeshComponent* Fitting = NewObject<UStaticMeshComponent>(this);
				Fitting->SetStaticMesh(Art.Fitting[P]);
				Fitting->SetCollisionEnabled(ECollisionEnabled::NoCollision); // presentation only (rule 3)
				Fitting->SetCullDistance(Art.FittingDrawCm);
				Fitting->SetupAttachment(Hull);
				Fitting->RegisterComponent();
				V.Fitting[P] = Fitting;
			}
		}
		PlaceFittings(V);
		return;
	}
	// Placeholder vehicle: hull, turret and gun from engine basic shapes (1 m cubes and cylinders).
	struct FPart { UStaticMesh* Mesh; FVector Offset; FVector Scale; FRotator Rot; };
	const FPart Parts[] = {
		{Cube, FVector(0, 0, 90), FVector(7.0, 3.6, 1.2), FRotator::ZeroRotator},
		{Cube, FVector(-40, 0, 205), FVector(3.4, 2.6, 0.9), FRotator::ZeroRotator},
		{Cylinder, FVector(330, 0, 210), FVector(0.16, 0.16, 4.6), FRotator(-90, 0, 0)},
		{Cube, FVector(0, 190, 60), FVector(7.2, 0.5, 0.9), FRotator::ZeroRotator},
		{Cube, FVector(0, -190, 60), FVector(7.2, 0.5, 0.9), FRotator::ZeroRotator},
	};
	for (const FPart& Part : Parts)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
		C->SetStaticMesh(Part.Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetupAttachment(V.Vehicle);
		C->SetRelativeLocation(Part.Offset);
		C->SetRelativeRotation(Part.Rot);
		C->SetRelativeScale3D(Part.Scale);
		C->RegisterComponent();
		UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(ShapeMaterial, this);
		MID->SetVectorParameterValue(TEXT("Color"), SideColour[Side] * 0.45f + FLinearColor(0.08f, 0.09f, 0.06f));
		C->SetMaterial(0, MID);
		V.Paint.Add(MID);
	}
}

void AContentionBattleView::PlaceRifle(FSoldierView& V) const
{
	if (V.Rifle && V.Art && !V.Art->bTinted && !V.bRifleDown && V.RifleTuning != GRifleTuning)
	{
		V.Rifle->SetRelativeTransform(GRifleInHand);
		V.RifleTuning = GRifleTuning;
	}
}

void AContentionBattleView::BuildLookDev(FVector2f At, int32 Crowd)
{
	for (FSoldierView& V : LookDev)
	{
		if (V.Plates)
		{
			LoosePlates.Retire(V.Plates->Lifetime()); // its torn plates go with it (ARDENT.md 3: "retire loose bodies ... on reset")
		}
		if (V.Rifle && V.bRifleDown)
		{
			V.Rifle->DestroyComponent(); // on the ground: no longer under the body
			V.Rifle = nullptr;
			V.bRifleDown = false;
		}
		for (USceneComponent* C : {static_cast<USceneComponent*>(V.Body), V.Vehicle})
		{
			if (C)
			{
				TArray<USceneComponent*> Attached;
				C->GetChildrenComponents(true, Attached);
				for (USceneComponent* Child : Attached)
				{
					Child->DestroyComponent();
				}
				C->DestroyComponent();
			}
		}
	}
	LookDev.Reset();
	const simcore::DataTables* Data = Subsystem->GetData();
	TArray<FString> Factions;
	for (const simcore::UnitDef& U : Data->units)
	{
		Factions.AddUnique(UTF8_TO_TCHAR(U.faction.c_str()));
	}
	const float South = ContentionCoords::YawOf(0.f, -1.f);
	if (GLookDevColumn.IsSet())
	{
		// Contention.LookDevColumn (#1175): one vehicle, Count times in a column, and its three wreck fates beside it.
		const FLookDevColumn& C = *GLookDevColumn;
		const simcore::UnitDef* Unit = nullptr;
		for (const simcore::UnitDef& U : Data->units)
		{
			if (IsVehicle(U.unitClass) && C.UnitId.Equals(UTF8_TO_TCHAR(U.id.c_str()), ESearchCase::IgnoreCase))
			{
				Unit = &U;
			}
		}
		const FString Id = Unit ? FString(UTF8_TO_TCHAR(Unit->id.c_str())) : FString();
		if (Id.IsEmpty() || !VehicleArtFor(Id).Hull)
		{
			UE_LOG(LogContention, Warning, TEXT("Battle view: Contention.LookDevColumn %s is not a vehicle drawn with a model"), *C.UnitId);
			return;
		}
		const int32 Side = Factions.IndexOfByKey(FString(UTF8_TO_TCHAR(Unit->faction.c_str()))) == 0 ? 0 : 1;
		for (int32 I = 0; I < C.Count; ++I)
		{
			FSoldierView& V = LookDev.AddDefaulted_GetRef();
			MakeVehicle(V, Side, Id);
			const FVector2f P(At.X, At.Y + 10.f + 12.f * I);
			V.Vehicle->SetWorldLocationAndRotation(ContentionCoords::ToWorld(P, GroundAt(P)), FRotator(0, South, 0));
			V.Yaw = South;
			V.TurretYaw = South + (I % 2 == 1 ? C.TraverseDeg : 0.f);
			if (V.Turret)
			{
				V.Turret->SetWorldRotation(FRotator(0, V.TurretYaw, 0));
			}
			if (GLookDevImmobilised)
			{
				V.TrackSide = LookDevTrackSide(I);
				SetVehicleLook(V, ContentionUnitArt::EVehicleLook::Immobilised);
			}
		}
		for (int32 K = 0; C.bWrecks && K < 3; ++K)
		{
			// Knocked out, knocked out after immobilisation, brewed up (its turret landed where the throw put it).
			FSoldierView& V = LookDev.AddDefaulted_GetRef();
			MakeVehicle(V, Side, Id);
			const FVector2f P(At.X + 16.f, At.Y + 10.f + 12.f * K);
			V.Vehicle->SetWorldLocationAndRotation(ContentionCoords::ToWorld(P, GroundAt(P)), FRotator(0, South, 0));
			V.Yaw = South;
			V.TurretYaw = South + C.TraverseDeg;
			V.bImmobilisedWreck = K == 1;
			V.bBrewedUp = K == 2;
			Wreck(V, static_cast<uint32>(K), 0.f);
			UpdateThrownTurret(V, 1e4f);
		}
		UE_LOG(LogContention, Display, TEXT("Battle view: look-dev column of %d %s at (%.0f, %.0f)%s"), C.Count, *Id, At.X, At.Y,
			C.bWrecks ? TEXT(" with its three wrecks") : TEXT(""));
		return;
	}
	if (Crowd > 0 && Factions.Num() > 0)
	{
		// Contention.LookDevCrowd (#818): the factions and roles in turn, a grid 2 m apart, each man in a clip of the mix.
		static const ESoldierAnim Mix[] = {ESoldierAnim::Walk, ESoldierAnim::Run, ESoldierAnim::CrouchWalk, ESoldierAnim::Kneel,
			ESoldierAnim::KneelFire, ESoldierAnim::Prone, ESoldierAnim::ProneFire, ESoldierAnim::Crawl, ESoldierAnim::Idle,
			ESoldierAnim::Fire};
		const int32 Columns = FMath::CeilToInt(FMath::Sqrt(static_cast<float>(Crowd)));
		// Their own looks (#862), keyed lookdev<I>, balanced per faction as a battle's are; not the battle's book.
		auto RoleOf = [&Factions](int32 I) { return (I / Factions.Num()) % static_cast<int32>(ContentionUnitArt::ESoldierRole::Count); };
		auto KeyOf = [](int32 I) { return FString::Printf(TEXT("lookdev%d"), I); };
		ContentionAppearance::FSoldierLookBook CrowdLooks;
		for (int32 F = 0; F < Factions.Num(); ++F)
		{
			TArray<ContentionAppearance::FSoldierLookBook::FPerson> People;
			for (int32 I = F; I < Crowd; I += Factions.Num())
			{
				People.Add({KeyOf(I), RoleOf(I)});
			}
			CrowdLooks.Assign(Factions[F], People);
		}
		LogLooks(CrowdLooks, CrowdLooks.Num());
		for (int32 I = 0; I < Crowd; ++I)
		{
			const int32 F = I % Factions.Num();
			const int32 RoleIndex = RoleOf(I);
			FSoldierView& V = LookDev.AddDefaulted_GetRef();
			MakeSoldier(V, I, F == 0 ? 0 : 1, Factions[F], static_cast<ContentionUnitArt::ESoldierRole>(RoleIndex),
				CrowdLooks.Find(Factions[F], KeyOf(I)));
			if (!V.Body)
			{
				LookDev.Pop(); // no model and no mannequin to draw him with
				continue;
			}
			const FVector2f P(At.X + 2.f * (I % Columns), At.Y + 2.f * (I / Columns));
			V.Yaw = South;
			V.Body->SetWorldLocationAndRotation(ContentionCoords::ToWorld(P, GroundAt(P)), FRotator(0, South - 90.f, 0));
			PlaySoldierAnim(V, Mix[I % UE_ARRAY_COUNT(Mix)], LookDevSpeedMps);
			PlaceRifle(V);
		}
		int32 WithLook = 0, WithKit = 0;
		for (const FSoldierView& V : LookDev)
		{
			WithLook += V.LookId.IsEmpty() ? 0 : 1;
			WithKit += V.Kit ? 1 : 0;
		}
		UE_LOG(LogContention, Display,
			TEXT("Battle view: look-dev crowd of %d soldiers at (%.0f, %.0f); %d with their look, %d with a kit model, %d look materials so far"),
			LookDev.Num(), At.X, At.Y, WithLook, WithKit, LookMaterials);
		return;
	}
	int32 Column = 0;
	for (int32 F = 0; F < Factions.Num(); ++F)
	{
		const TArray<FSoldierArt>& Arts = SoldierArtFor(Factions[F]);
		for (int32 N = 0; N < Arts.Num() && !Arts[N].bTinted; ++N)
		{
			FSoldierView& V = LookDev.AddDefaulted_GetRef();
			// Side tint as the vehicle rows: the first faction is side 0. Each model in the look of a man keyed lineup<N> (#862).
			const ContentionAppearance::FSoldierLook Look =
				ContentionAppearance::SoldierLook(Factions[F], N, FString::Printf(TEXT("lineup%d"), N),
					ContentionAppearance::KitsFor(Factions[F])[N % ContentionAppearance::KitsFor(Factions[F]).Num()]);
			MakeSoldier(V, N, F == 0 ? 0 : 1, Factions[F], static_cast<ContentionUnitArt::ESoldierRole>(N), &Look);
			const FVector2f P(At.X + 3.f * Column++, At.Y);
			V.Yaw = South;
			V.Body->SetWorldLocationAndRotation(ContentionCoords::ToWorld(P, GroundAt(P)), FRotator(0, South - 90.f, 0));
			PlaySoldierAnim(V, ESoldierAnim::Idle, 0.f);
			PlaceRifle(V);
		}
	}
	int32 Rows = 0;                        // vehicle rows placed so far (factions without models get none)
	TArray<TPair<FString, int32>> Wrecks; // (unit id, side) for the wreck row
	for (int32 Row = 0; Row < Factions.Num(); ++Row)
	{
		Column = 0;
		for (const simcore::UnitDef& U : Data->units)
		{
			const FString Id = UTF8_TO_TCHAR(U.id.c_str());
			if (!IsVehicle(U.unitClass) || Factions[Row] != UTF8_TO_TCHAR(U.faction.c_str()) || !VehicleArtFor(Id).Hull)
			{
				continue;
			}
			FSoldierView& V = LookDev.AddDefaulted_GetRef();
			MakeVehicle(V, Row == 0 ? 0 : 1, Id);
			const FVector2f P(At.X + 12.f * Column, At.Y + 10.f + 14.f * Rows);
			V.Vehicle->SetWorldLocationAndRotation(ContentionCoords::ToWorld(P, GroundAt(P)), FRotator(0, South, 0));
			V.TurretYaw = South + 30.f * ++Column; // turrets slewed, to show they turn
			if (V.Turret)
			{
				V.Turret->SetWorldRotation(FRotator(0, V.TurretYaw, 0));
			}
			if (GLookDevImmobilised)
			{
				V.TrackSide = LookDevTrackSide(Column - 1);
				SetVehicleLook(V, ContentionUnitArt::EVehicleLook::Immobilised); // its immobilised model, where it has one
			}
			Wrecks.Emplace(Id, Row == 0 ? 0 : 1);
		}
		Rows += Column > 0 ? 1 : 0;
	}
	// Then every vehicle again, destroyed, in one row behind the factions' rows (#379). Contention.LookDevWreck outside 1..3 is
	// the mixed row.
	const int32 Fate = GLookDevWreck >= 1 && GLookDevWreck <= 3 ? GLookDevWreck : 0;
	for (int32 I = 0; I < Wrecks.Num(); ++I)
	{
		FSoldierView& V = LookDev.AddDefaulted_GetRef();
		MakeVehicle(V, Wrecks[I].Value, Wrecks[I].Key);
		const FVector2f P(At.X + 12.f * I, At.Y + 10.f + 14.f * Rows);
		V.Vehicle->SetWorldLocationAndRotation(ContentionCoords::ToWorld(P, GroundAt(P)), FRotator(0, South, 0));
		V.Yaw = South;
		V.TurretYaw = South + 30.f * (I % 4 + 1);
		// Mixed: every other one brewed up (its turret lies where the throw put it), every fourth knocked out after its tracks
		// went (Wreck13's disabled body); or one fate for all (Contention.LookDevWreck).
		V.bBrewedUp = Fate == 0 ? I % 2 == 1 : Fate == 3;
		V.bImmobilisedWreck = Fate == 0 ? I % 4 == 2 : Fate == 2;
		Wreck(V, static_cast<uint32>(I), 0.f);
		UpdateThrownTurret(V, 1e4f); // already landed
		if (V.Turret)
		{
			const ContentionUnitArt::FWreckPose& W = V.Wreck;
			V.Turret->SetWorldRotation(FRotator(W.Pitch, V.TurretYaw + W.Yaw, W.Roll));
		}
	}
	UE_LOG(LogContention, Display, TEXT("Battle view: look-dev lineup of %d models at (%.0f, %.0f)"), LookDev.Num(), At.X, At.Y);
}

void AContentionBattleView::CreateViews()
{
	const simcore::World* Sim = Subsystem->GetSim();
	const simcore::DataTables* Data = Subsystem->GetData();
	const int32 Count = static_cast<int32>(Sim->soldierCount());
	ContentionAppearance::FSoldierLookBook& Looks = Subsystem->GetLooks();
	if (Count > Views.Num())
	{
		// Every man on foot so far gets his look before any is drawn, so the kits balance across the faction (#862); men
		// with one (an earlier batch, or a view rebuilt in this battle) keep it.
		const int32 Added = ContentionAppearance::AssignBattle(Looks, *Sim, *Data);
		LogLooks(Looks, Added);
	}
	for (int32 I = Views.Num(); I < Count; ++I)
	{
		FSoldierView& V = Views.AddDefaulted_GetRef();
		const uint32 S = static_cast<uint32>(I);
		const uint32 Type = Sim->soldierUnitType(S);
		const int32 Side = Sim->soldierOwner(S) == 0 ? 0 : 1;
		const simcore::UnitDef* Unit = Type < Data->units.size() ? &Data->units[Type] : nullptr; // kNoUnitType fails
		const FString Faction = Unit ? UTF8_TO_TCHAR(Unit->faction.c_str()) : FString();
		if (Unit && IsVehicle(Unit->unitClass))
		{
			MakeVehicle(V, Side, UTF8_TO_TCHAR(Unit->id.c_str()));
			const simcore::Vec2 H = Sim->soldierHeading(S);
			V.Yaw = V.TurretYaw = ContentionCoords::YawOf(H.x, H.y);
		}
		else
		{
			// His model follows what the sim gave him (#650): the squad's leader, a launcher carrier or a machine gunner. His
			// look is his own (#862), by roster key, whatever view or actor draws him.
			MakeSoldier(V, I, Side, Faction,
				static_cast<ContentionUnitArt::ESoldierRole>(ContentionAppearance::SoldierRole(*Sim, *Data, S)),
				Looks.Find(Faction, ContentionAppearance::SoldierRosterKey(S)));
			SetUpCrewKit(V, Faction, S);
		}
	}
}

float AContentionBattleView::GroundOnMapCm(const AContentionMapView* Map, const simcore::GameplayGrid& Grid, FVector2f Metres)
{
	const float HeightM = Map ? Map->DrawnGroundM(Grid, Metres.X, Metres.Y) : ContentionMapMesh::GroundHeightM(Grid, Metres.X, Metres.Y);
	return HeightM * CmPerMetre + ContentionMapMesh::GroundLiftCm;
}

float AContentionBattleView::GroundAt(FVector2f Metres) const
{
	// On a map: the drawn ground's height, from the sim's grid as the map view draws it (a trace would land on hedges
	// and roofs). The lit terrain (#221) adds a small undulation to the sim's heights, so ask the map view.
	if (const simcore::GameplayGrid* Grid = Subsystem ? Subsystem->GetGrid() : nullptr)
	{
		return GroundOnMapCm(Subsystem->GetMapView(), *Grid, Metres);
	}
	const FVector From = ContentionCoords::ToWorld(Metres, 500000.0);
	const FVector To(From.X, From.Y, -500000.0);
	FHitResult Hit;
	FCollisionQueryParams Params(TEXT("ContentionGround"), false, this);
	if (GetWorld()->LineTraceSingleByChannel(Hit, From, To, ECC_Visibility, Params))
	{
		return static_cast<float>(Hit.ImpactPoint.Z);
	}
	return 0.f;
}

UAnimSequence* AContentionBattleView::FSoldierArt::Get(ESoldierAnim Anim, ESoldierAnim& OutPlayed) const
{
	// Every fallback chain ends at Idle, which every look has; a few steps at most.
	for (int32 Step = 0; Step < static_cast<int32>(ESoldierAnim::Count); ++Step)
	{
		if (UAnimSequence* Clip = Anims[static_cast<int32>(Anim)])
		{
			OutPlayed = Anim;
			return Clip;
		}
		Anim = ContentionUnitArt::SoldierAnimFallback(Anim);
	}
	OutPlayed = ESoldierAnim::Idle;
	return Anims[static_cast<int32>(ESoldierAnim::Idle)];
}

void AContentionBattleView::PlaySoldierAnim(FSoldierView& View, ESoldierAnim Anim, float Speed, uint32 Soldier) const
{
	UContentionSoldierAnimInstance* Instance =
		View.Body ? Cast<UContentionSoldierAnimInstance>(View.Body->GetAnimInstance()) : nullptr;
	if (!Instance || !View.Art)
	{
		return;
	}
	ESoldierAnim Played = Anim;
	const UAnimSequence* Clip = View.Art->Get(Anim, Played);
	const float Rate = ContentionUnitArt::SoldierAnimRate(Played, Speed);
	if (Played == View.Anim)
	{
		Instance->SetRate(Rate);
		return;
	}
	const float Blend = View.Anim == ESoldierAnim::Count ? 0.f : ContentionUnitArt::SoldierAnimBlendSeconds(View.Anim, Played);
	const UAnimSequence* PreviousClip = Instance->GetSequence();
	const float Length = PreviousClip ? PreviousClip->GetPlayLength() : 0.f;
	const float Start = ContentionUnitArt::GaitStart(View.Anim, Played, Soldier, Length > 0.f ? Instance->GetTime() / Length : 0.f);
	Instance->Play(Clip, ContentionUnitArt::SoldierAnimLoops(Played), Blend, Rate, Start);
	View.Anim = Played;
	View.Pose = EPose::Alive;
}

void AContentionBattleView::DropRifle(FSoldierView& V, float Now) const
{
	if (V.Pose != EPose::Dead || V.bRifleDown || V.RifleDownAt < 0.f || Now < V.RifleDownAt || !V.Rifle || !V.Body)
	{
		return;
	}
	V.RifleDownAt = -1.f;
	V.bRifleDown = true;
	V.Rifle->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
	V.Rifle->SetVisibility(V.bShown); // fog: as the body (later changes: UpdateSoldier sets it with the body)
	// Lay the rifle's long axis flat where the hand left it, then lift it so its lowest point just touches the ground.
	const FBoxSphereBounds Local = V.Rifle->CalcBounds(FTransform::Identity);
	const FVector E = Local.BoxExtent;
	const FVector LongLocal = E.X >= E.Y && E.X >= E.Z ? FVector::XAxisVector
	                          : (E.Y >= E.Z ? FVector::YAxisVector : FVector::ZAxisVector);
	const FQuat Rot = V.Rifle->GetComponentQuat();
	const FVector Long = Rot.RotateVector(LongLocal);
	const FVector Flat = FVector(Long.X, Long.Y, 0.f).GetSafeNormal(UE_SMALL_NUMBER, FVector::XAxisVector);
	V.Rifle->SetWorldRotation(FQuat::FindBetweenNormals(Long, Flat) * Rot);
	const FBoxSphereBounds Laid = V.Rifle->CalcBounds(V.Rifle->GetComponentTransform());
	const float Bottom = Laid.Origin.Z - Laid.BoxExtent.Z;
	// A ragdoll's ground is under the body even when he died at a window (the component stays where he stood).
	const float Ground = V.Ragdoll ? V.Ragdoll->Ground.HeightAt(Laid.Origin.X, Laid.Origin.Y) : V.Body->GetComponentLocation().Z;
	V.Rifle->AddWorldOffset(FVector(0.f, 0.f, Ground + 0.5f - Bottom));
}

void AContentionBattleView::RaiseRifle(FSoldierView& V) const
{
	V.RifleDownAt = -1.f;
	if (V.bRifleDown && V.Rifle && V.Body && V.Art)
	{
		V.bRifleDown = false;
		V.Rifle->AttachToComponent(V.Body, FAttachmentTransformRules::SnapToTargetNotIncludingScale, V.Art->RifleBone);
		if (V.Art->bTinted)
		{
			V.Rifle->SetRelativeTransform(FTransform::Identity); // placeholders hold it at the grip socket itself
		}
		else
		{
			V.RifleTuning = GRifleTuning - 1; // PlaceRifle puts it back in the hand grip (GRifleInHand)
		}
	}
}

void AContentionBattleView::PlayDeath(FSoldierView& View, int32 Index, float Now)
{
	if (View.Pose == EPose::Dead || !View.Body || !View.Art)
	{
		return;
	}
	const bool bLying = View.Anim != ESoldierAnim::Count && ContentionUnitArt::SoldierDiesLying(View.Anim);
	View.Pose = EPose::Dead;
	View.DeadAs = ESoldierAnim::Prone; // every death ends lying (#443): SRC_Death*, or the prone hit
	View.bHitAgain = false; // no stale flinch restart if a look-dev man is stood up again
	View.Anim = ESoldierAnim::Count; // no clip of the living (a look-dev man made to stand again starts afresh)
	View.SideTint = nullptr; // the dead lose the side colour: at distance it marks the living
	ApplySideTint(View);
	const FSoldierArt& Art = *View.Art;
	if (GRagdoll && Art.Rig.IsValid() && StartRagdoll(View, Now))
	{
		return; // falls where the round put him (#818)
	}
	StopRagdoll(View); // one he was knocked down with (#1345): the clip draws him now
	UContentionSoldierAnimInstance* Instance = Cast<UContentionSoldierAnimInstance>(View.Body->GetAnimInstance());
	ESoldierAnim Played = ESoldierAnim::Count;
	UAnimSequence* ProneHit = bLying ? Art.Get(ESoldierAnim::ProneHit, Played) : nullptr;
	if (Instance && ProneHit && ContentionUnitArt::SoldierDiesLying(Played))
	{
		Instance->Play(ProneHit, false, 0.15f); // shot where he lay: one jerk, then still
	}
	else if (Instance && Art.Deaths.Num() > 0)
	{
		// A short blend: he falls from the pose he was in (a kneeling man starts lower).
		if (UAnimSequence* Death = Art.Deaths[Index % Art.Deaths.Num()]) // the loaders add only clips that loaded
		{
			Instance->Play(Death, false, DeathBlendSeconds);
			// Lying still by then (#443): the blend in, then the clip, whose last 0.2 s are already still (DEATH_HOLD).
			View.RifleDownAt = Now + DeathBlendSeconds + Death->GetPlayLength();
		}
	}
}

namespace
{
// The push a killing round gives the body (cm/s, #818): a rifle round knocks him off his feet, a heavy one throws him.
constexpr float RifleKnockCmPerSec = 160.f;
constexpr float HeavyThrowCmPerSec = 450.f;
constexpr float HeavyLiftCmPerSec = 300.f;
constexpr float MaxCarriedCmPerSec = 800.f; // his own movement carried into the fall, at most (a window snap is a jump)
constexpr float RagdollBoundsScale = 2.f; // a body lying full length reaches out of the standing bounds
constexpr float ReGroundCm = 60.f; // #1345: a thrown body this far from where its ground was sampled samples it again
// #1345: how long a man near a blast that did not kill him stays flat, and how near: this share of the round's outer_m (where its
// fragments still reach).
constexpr float BlastDownSeconds = 2.5f;
constexpr float BlastDownOuterX = 0.75f;
} // namespace

bool AContentionBattleView::StartRagdoll(FSoldierView& View, float Now, bool bLives)
{
	using namespace ContentionRagdoll;
	UContentionSoldierAnimInstance* Instance = Cast<UContentionSoldierAnimInstance>(View.Body->GetAnimInstance());
	const TArray<FTransform>& Pose = View.Body->GetComponentSpaceTransforms();
	const FRig& Rig = View.Art->Rig;
	if (!Instance || Pose.Num() != Rig.Parent.Num())
	{
		return false;
	}
	for (int32 I = 0; I < PointCount; ++I)
	{
		if (!Pose.IsValidIndex(Rig.PointBone[I]))
		{
			return false; // a rig from another skeleton: he plays a death clip
		}
	}
	TSharedPtr<FRagdollState> R = MakeShared<FRagdollState>();
	R->bLives = bLives;
	R->StartedAt = Now;
	R->Component = View.Body->GetComponentTransform();
	R->Start = Pose;
	FVector Points[PointCount];
	for (int32 I = 0; I < PointCount; ++I)
	{
		R->StartPoints[I] = Pose[Rig.PointBone[I]].GetLocation();
		Points[I] = R->Component.TransformPosition(R->StartPoints[I]);
	}
	R->Ground = RagdollGround(ContentionCoords::ToSim(R->Component.GetLocation())); // the ground under him
	// Pushed away from where the round came from (no shooter known: from in front of him), along the ground.
	const FVector Facing = FRotator(0.f, View.Yaw, 0.f).Vector();
	FVector Away = View.bHitFromSet ? R->Component.GetLocation() - View.HitFrom : -Facing;
	Away.Z = 0.f;
	Away = Away.GetSafeNormal(UE_SMALL_NUMBER, -Facing);
	FVector Push = View.bHeavyHit ? Away * HeavyThrowCmPerSec + FVector(0.f, 0.f, HeavyLiftCmPerSec) : Away * RifleKnockCmPerSec;
	FVector Carried = View.MoveVelocity.GetClampedToMaxSize(MaxCarriedCmPerSec);
	float InAirS = 0.f;
	if (View.BlastInnerM > 0.f && Now - View.BlastHitAt > BlastDeathWindowS)
	{
		Push = FVector::ZeroVector; // #1345: wounded by it, dying later where he lies
	}
	else if (View.BlastInnerM > 0.f && View.bHitFromSet)
	{
		// #1345: an HE blast throws him away from where it went off; a man at a window is only knocked back (the wall is round him).
		const float DistM = static_cast<float>(FVector::Dist2D(R->Component.GetLocation(), View.HitFrom)) / ContentionCoords::CmPerMetre;
		const FBlastThrow T = BlastThrow(Away, DistM, View.BlastInnerM, View.bInWindow ? 0.f : ThrowClearCm(R->Component.GetLocation(), Away));
		Push = T.Push;
		if (bLives)
		{
			Carried = FVector(0.f, 0.f, T.Body.Z * KnockLiftX); // the sim owns where he lies: lifted and turned over, not carried off
		}
		else if (!View.bInWindow)
		{
			Carried += T.Body;
			InAirS = 2.f * static_cast<float>(T.Body.Z) / GravityCmPerS2;
			R->bThrown = T.Body.Z > 0.0;
			BlastThrows += R->bThrown ? 1 : 0;
		}
	}
	R->Body.Init(Points, Carried, Push);
	View.Ragdoll = R;
	Instance->SetPoseWeight(1.f);
	View.Body->SetBoundsScale(RagdollBoundsScale);
	View.RifleDownAt = Now + 0.35f + InAirS; // it leaves his hands as he goes down
	++(bLives ? BlastKnocks : RagdollsStarted);
	UpdateRagdoll(View, 0.f); // this frame's pose: the one he died in
	return true;
}

void AContentionBattleView::KnockLiving(FSoldierView& View, float Now, float DeltaSeconds, bool bLetGo)
{
	using namespace ContentionRagdoll;
	if (View.bBlastKnock)
	{
		View.bBlastKnock = false; // once a hit
		const bool bLying = View.Anim != ESoldierAnim::Count && ContentionUnitArt::SoldierDiesLying(View.Anim);
		if (GRagdoll && !bLetGo && !bLying && !View.bInWindow && Now - View.BlastHitAt <= BlastDeathWindowS && View.Art && View.Art->Rig.IsValid())
		{
			StartRagdoll(View, Now, true);
		}
	}
	if (!View.Ragdoll || !View.Ragdoll->bLives)
	{
		return;
	}
	if (bLetGo)
	{
		View.Ragdoll->StartedAt = FMath::Min(View.Ragdoll->StartedAt, Now - KnockFallS); // he runs on, or is moved: start easing now
	}
	UpdateRagdoll(View, DeltaSeconds);
	const float Weight = KnockWeight(Now - View.Ragdoll->StartedAt);
	UContentionSoldierAnimInstance* Instance = Cast<UContentionSoldierAnimInstance>(View.Body->GetAnimInstance());
	if (Instance && Weight > 0.f)
	{
		Instance->SetPoseWeight(Weight);
	}
	else
	{
		StopRagdoll(View);
	}
}

float AContentionBattleView::ThrowClearCm(const FVector& From, const FVector& Away) const
{
	// The sim's own cells: a man is not thrown through a wall or into a building (a hedge or a fence gives).
	const simcore::GameplayGrid* Grid = Subsystem ? Subsystem->GetLiveGrid() : nullptr;
	const simcore::DataTables* Data = Subsystem ? Subsystem->GetData() : nullptr;
	const simcore::CombatRules* Rules = Data && Data->combat ? &*Data->combat : nullptr;
	constexpr float MostCm = 1000.f;
	constexpr float StepCm = 50.f;
	constexpr float BodyCm = 60.f; // his own reach past the pelvis: he stops this short of the face
	if (!Grid)
	{
		return MostCm;
	}
	for (float Cm = StepCm; Cm <= MostCm + BodyCm; Cm += StepCm)
	{
		const FVector2f At = ContentionCoords::ToSim(From + Away * Cm);
		const FString Surface = ContentionVfx::SurfaceAt(Grid, At, Rules);
		if (Surface.IsEmpty() || Surface == TEXT("wall") || Surface == TEXT("building"))
		{
			return FMath::Max(0.f, Cm - StepCm - BodyCm);
		}
	}
	return MostCm;
}

ContentionRagdoll::FGround AContentionBattleView::RagdollGround(FVector2f At) const
{
	// A plane through the drawn ground here, a metre east and a metre north.
	const FVector Here = ContentionCoords::ToWorld(At, GroundAt(At));
	const FVector East = ContentionCoords::ToWorld(At + FVector2f(1.f, 0.f), GroundAt(At + FVector2f(1.f, 0.f)));
	const FVector North = ContentionCoords::ToWorld(At + FVector2f(0.f, 1.f), GroundAt(At + FVector2f(0.f, 1.f)));
	ContentionRagdoll::FGround G;
	G.Origin = Here;
	G.SlopeX = FMath::Abs(East.X - Here.X) > 1.f ? (East.Z - Here.Z) / (East.X - Here.X) : 0.f;
	G.SlopeY = FMath::Abs(North.Y - Here.Y) > 1.f ? (North.Z - Here.Z) / (North.Y - Here.Y) : 0.f;
	return G;
}

void AContentionBattleView::UpdateRagdoll(FSoldierView& View, float DeltaSeconds)
{
	using namespace ContentionRagdoll;
	if (!View.Ragdoll || !View.Body || !View.Art)
	{
		return;
	}
	FRagdollState& R = *View.Ragdoll;
	if (R.Body.bSettled && R.Local.Num() > 0)
	{
		return; // lying still: the anim instance keeps drawing the last pose
	}
	const bool bWasSettled = R.Body.bSettled;
	if (R.bThrown && FVector::DistSquared2D(R.Body.P[Pelvis], R.Ground.Origin) > FMath::Square(ReGroundCm))
	{
		R.Ground = RagdollGround(ContentionCoords::ToSim(R.Body.P[Pelvis])); // #1345: thrown metres away: the ground where he is now
	}
	R.Body.Advance(DeltaSeconds, R.Ground);
	FVector Points[PointCount];
	for (int32 I = 0; I < PointCount; ++I)
	{
		Points[I] = R.Component.InverseTransformPosition(R.Body.P[I]);
	}
	SolvePose(View.Art->Rig, R.Start, R.StartPoints, Points, R.Local);
	if (UContentionSoldierAnimInstance* Instance = Cast<UContentionSoldierAnimInstance>(View.Body->GetAnimInstance()))
	{
		Instance->SetPose(R.Local);
	}
	if (R.Body.bSettled && !bWasSettled && !R.bLives)
	{
		++RagdollsSettled;
		RagdollSettleSum += R.Body.Age;
	}
}

void AContentionBattleView::StopRagdoll(FSoldierView& View) const
{
	if (!View.Ragdoll)
	{
		return;
	}
	View.Ragdoll.Reset();
	if (View.Body)
	{
		View.Body->SetBoundsScale(1.f);
		if (UContentionSoldierAnimInstance* Instance = Cast<UContentionSoldierAnimInstance>(View.Body->GetAnimInstance()))
		{
			Instance->ClearPose();
		}
	}
}

AContentionBattleView::ESoldierAnim AContentionBattleView::DrawnStance(uint32 Soldier) const
{
	if (!Views.IsValidIndex(static_cast<int32>(Soldier)))
	{
		return ESoldierAnim::Idle;
	}
	const FSoldierView& V = Views[Soldier];
	if (V.Pose == EPose::Dead)
	{
		return V.DeadAs; // a round into a body ends where the body lies
	}
	return V.Anim == ESoldierAnim::Count ? ESoldierAnim::Idle : V.Anim;
}

float AContentionBattleView::GetSoldierMuzzleCm(uint32 Soldier) const
{
	return ContentionUnitArt::SoldierMuzzleCm(DrawnStance(Soldier));
}

float AContentionBattleView::GetSoldierChestCm(uint32 Soldier) const
{
	return ContentionUnitArt::SoldierChestCm(DrawnStance(Soldier));
}

bool AContentionBattleView::GetCrewMuzzle(uint32 Soldier, FVector& Out) const
{
	if (!Views.IsValidIndex(static_cast<int32>(Soldier)))
	{
		return false;
	}
	const FSoldierView::FCrewKit& K = Views[Soldier].Crew;
	if (!K.Prop || !(K.Look.bDeployed || K.Look.bShoulder) || !K.Prop->DoesSocketExist(ContentionCrewKit::MuzzleSocket))
	{
		return false;
	}
	Out = K.Prop->GetSocketLocation(ContentionCrewKit::MuzzleSocket);
	return true;
}

bool AContentionBattleView::GetVehicleBarrel(uint32 Soldier, FVector& OutPivot, FVector& OutLip) const
{
	if (!Views.IsValidIndex(static_cast<int32>(Soldier)))
	{
		return false;
	}
	const FSoldierView& V = Views[Soldier];
	FVector PivotM, LipM;
	// Not yet drawn (a tank firing on the step it was spawned): its turret still stands at the world's origin.
	if (!V.bPlaced || !V.Turret || V.Look == ContentionUnitArt::EVehicleLook::Wreck
		|| !ContentionBore::Barrel(V.UnitId, V.Look == ContentionUnitArt::EVehicleLook::Immobilised, V.GunPitch, PivotM, LipM))
	{
		return false;
	}
	const FTransform& X = V.Turret->GetComponentTransform();
	OutPivot = X.TransformPosition(PivotM * CmPerMetre);
	OutLip = X.TransformPosition(LipM * CmPerMetre);
	return true;
}

template <typename T> T* AContentionBattleView::CrewKitAsset(const FString& Path)
{
	if (Path.IsEmpty())
	{
		return nullptr;
	}
	if (UObject* const* Found = CrewKitAssets.Find(Path))
	{
		return Cast<T>(*Found);
	}
	T* Asset = LoadObject<T>(nullptr, *Path, nullptr, LOAD_NoWarn);
	CrewKitAssets.Add(Path, Asset);
	if (Asset)
	{
		Loaded.Add(Asset);
	}
	UE_LOG(LogContention, Display, TEXT("Battle view: crew kit %s %s"), *Path,
		Asset ? TEXT("loaded") : TEXT("not imported (tools/unreal/setup_crew_kit.py)"));
	return Asset;
}

void AContentionBattleView::SetUpCrewKit(FSoldierView& V, const FString& Faction, uint32 Soldier)
{
	using namespace ContentionCrewKit;
	const simcore::World* Sim = Subsystem->GetSim();
	const simcore::DataTables* Data = Subsystem->GetData();
	if (!V.Body || !V.Art || V.Art->bTinted || !Sim || !Data)
	{
		return; // the mannequin placeholders carry no kit
	}
	const uint32 Weapon = Sim->soldierWeapon(Soldier);
	const TOptional<EFamily> Family =
		Weapon < Data->weapons.size() ? FamilyOfWeapon(UTF8_TO_TCHAR(Data->weapons[Weapon].id.c_str())) : TOptional<EFamily>();
	if (!Family)
	{
		return;
	}
	FSoldierView::FCrewKit& K = V.Crew;
	K.Family = *Family;
	// The command launcher's folded (carried) model is not drawn: moving or packing, he wears his own body with the tube on its back.
	K.Carried = K.Family == EFamily::AtgmCommand ? nullptr : CrewKitAsset<UStaticMesh>(PropPath(Faction, K.Family, false));
	K.Deployed = K.Family == EFamily::AtgmLight ? nullptr : CrewKitAsset<UStaticMesh>(PropPath(Faction, K.Family, true));
	if (K.Family != EFamily::Gpmg)
	{
		// Swapped onto his component without restarting the clip: only on the skeleton his own body and clips use.
		USkeletalMesh* Empty = CrewKitAsset<USkeletalMesh>(EmptyBackPath(Faction));
		if (Empty && Empty->GetSkeleton() == V.Art->Mesh->GetSkeleton())
		{
			K.EmptyBack = Empty;
			if (Empty->GetLODNum() == UE_ARRAY_COUNT(ContentionUnitArt::SoldierLodScreenSizes)) // as SoldierArtFor does for his own
			{
				for (int32 L = 0; L < Empty->GetLODNum(); ++L)
				{
					if (FSkeletalMeshLODInfo* Info = Empty->GetLODInfo(L))
					{
						Info->ScreenSize.Default = ContentionUnitArt::SoldierLodScreenSizes[L];
					}
				}
			}
		}
		else if (Empty)
		{
			UE_LOG(LogContention, Warning, TEXT("Battle view: %s is not on %s's skeleton: soldier %u keeps the tube on his back"),
				*EmptyBackPath(Faction), *V.Art->Mesh->GetName(), Soldier);
		}
	}
	// The team's machine gun in his hands from the start (the squad LMG model otherwise): its grip is the hand origin, as the LMG's.
	if (K.Family == EFamily::Gpmg && K.Carried && V.Rifle)
	{
		V.Rifle->EmptyOverrideMaterials(); // none are set on a rifle today; the kit's own Kit slot material, whatever comes later
		V.Rifle->SetStaticMesh(K.Carried);
	}
}

void AContentionBattleView::UpdateCrewKit(FSoldierView& V, uint32 Soldier, ContentionUnitArt::ECrewSetUp SetUp, bool bAlive)
{
	using namespace ContentionCrewKit;
	FSoldierView::FCrewKit& K = V.Crew;
	if (K.Family == EFamily::Count || !V.Body || !V.Art)
	{
		return;
	}
	const FLook Want = bAlive
		? ChooseLook(K.Family, SetUp, IsDown(V.Anim), FHave{K.Carried != nullptr, K.Deployed != nullptr, K.EmptyBack != nullptr})
		: LeftBehind(K.Look);
	if (!(Want == K.Look))
	{
		if (Want.bEmptyBack != K.Look.bEmptyBack)
		{
			V.Body->SetSkeletalMesh(Want.bEmptyBack ? K.EmptyBack : V.Art->Mesh, false); // false: the clip plays on
		}
		if (V.Rifle)
		{
			V.Rifle->SetHiddenInGame(Want.bHandsEmpty); // in his hand or, once he is dead, on the ground (DropRifle)
		}
		if ((Want.bDeployed || Want.bShoulder) && !K.Prop)
		{
			K.Prop = NewObject<UStaticMeshComponent>(this);
			K.Prop->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			K.Prop->SetupAttachment(RootComponent);
			K.Prop->RegisterComponent();
		}
		if (K.Prop && (Want.bDeployed || Want.bShoulder))
		{
			K.Prop->SetStaticMesh(Want.bDeployed ? K.Deployed : K.Carried);
		}
		UE_LOG(LogContention, Display, TEXT("Crew kit: soldier %u %s %s%s%s"), Soldier, FamilyName(K.Family),
			Want.bDeployed ? TEXT("deployed") : Want.bShoulder ? TEXT("on the shoulder") : TEXT("carried"),
			Want.bEmptyBack ? TEXT(", tube off his back") : TEXT(""), Want.bHandsEmpty ? TEXT(", hands empty") : TEXT(""));
		K.Look = Want;
	}
	if (!K.Prop)
	{
		return;
	}
	const bool bOut = K.Look.bDeployed || K.Look.bShoulder;
	// Fog (hud.md 8.1): shown with his body, a weapon left behind too, so the ground never shows a man the fog hides; the
	// mortar tube does the same (PlaceTubes).
	K.Prop->SetVisibility(bOut && V.bShown);
	if (!bOut || !bAlive)
	{
		return; // a weapon left on the ground stays where it was last placed
	}
	const FRotator Facing(0.f, V.Yaw, 0.f);
	if (K.Look.bShoulder)
	{
		// The pad (its origin) on top of his right shoulder, the tube along the way he faces.
		const FVector Shoulder = V.Body->GetBoneIndex(ShoulderBone) != INDEX_NONE ? V.Body->GetBoneLocation(ShoulderBone)
																				   : V.Location + FVector(0.f, 0.f, 100.f);
		K.Prop->SetWorldLocationAndRotation(Shoulder + FVector(0.f, 0.f, ShoulderPadUpCm), Facing);
		return;
	}
	// On the ground in front of him, along the way he faces, laid on the grade.
	const FVector2D Offset = DeployedOffsetCm(K.Family);
	const FVector Pivot = V.Location + Facing.RotateVector(FVector(Offset.X, Offset.Y, 0.0));
	auto Ground = [&](const FVector& Local) {
		return GroundAt(ContentionCoords::ToSim(Pivot + Facing.RotateVector(Local)));
	};
	const float H = GradeHalfSpanCm;
	const FRotator Rot = GroundRotation(V.Yaw, Ground(FVector(H, 0, 0)), Ground(FVector(-H, 0, 0)), Ground(FVector(0, H, 0)),
		Ground(FVector(0, -H, 0)), H);
	K.Prop->SetWorldLocationAndRotation(FVector(Pivot.X, Pivot.Y, Ground(FVector::ZeroVector)), Rot);
}

namespace
{
constexpr float DeadFallCmPerSec = 600.f; // a dead man's drop from his window: a storey in about a second (presentation only)
} // namespace

void AContentionBattleView::UpdateSoldier(int32 I, float Now, float DeltaSeconds)
{
	const simcore::World* Sim = Subsystem->GetSim();
	FSoldierView& V = Views[I];
	const uint32 S = static_cast<uint32>(I);
	const simcore::Vec2 Cur = Sim->soldierPosition(S);
	const bool Alive = Sim->soldierAlive(S);
	// Drills (drills.md 6, 10, #840): a wounded man lies, crawls and is dragged instead of falling as a ragdoll; a dragger
	// with the man in tow walks backwards, bent low. Hauling: the sim has put the wounded man on the dragger's position.
	const bool bWounded = !Alive && Sim->soldierWounded(S);
	const uint32 DraggedBy = bWounded ? Sim->soldierDraggedBy(S) : simcore::kNoSoldier;
	const uint32 Dragging = Alive ? Sim->soldierDragging(S) : simcore::kNoSoldier;
	const auto SimAt = [Sim](uint32 Soldier) {
		const simcore::Vec2 At = Sim->soldierPosition(Soldier);
		return FVector2f(At.x, At.y);
	};
	const FVector2f CurAt(Cur.x, Cur.y);
	const bool bHauled = DraggedBy != simcore::kNoSoldier && ContentionUnitArt::IsHauling(SimAt(DraggedBy), CurAt);
	const bool bHauling = Dragging != simcore::kNoSoldier && ContentionUnitArt::IsHauling(CurAt, SimAt(Dragging));
	// The carry (crossing.md 5.4, #1257): a wounded man on a bearer's back once the lift is over (not while he is fetched or
	// lifted: he lies where he is). The sim has him on the bearer's position; he is drawn across the bearer's shoulders.
	const uint32 CarriedBy = bWounded ? Sim->soldierCarriedBy(S) : simcore::kNoSoldier;
	const bool bCarried = CarriedBy < static_cast<uint32>(Views.Num()) && Sim->soldierCarryPhase(CarriedBy) == simcore::CarryPhase::Carrying;
	const float YawBefore = V.Yaw; // how fast he turns this frame picks the turn-in-place clip (#818)
	// Garrison (buildings.md 13): a man inside is drawn at his window; entering and leaving have no animation, so he
	// appears there (and at the door) instead of gliding across the wall for the tick he changes place.
	const bool bWasInWindow = V.bInWindow;
	if (!Alive)
	{
		// A man killed at his window falls from it to the ground (he keeps his place at the wall, not his height).
		V.LiftCm = FMath::Max(0.f, V.LiftCm - DeadFallCmPerSec * DeltaSeconds);
	}
	else
	{
		if (const std::optional<simcore::SoldierSlot> Slot = Sim->soldierSlot(S))
		{
			SetWindow(V, S, *Slot);
		}
		else
		{
			V.bInWindow = false;
			V.LiftCm = 0.f;
		}
	}
	const bool bSnap = V.bInWindow || bWasInWindow;
	const simcore::WallClimb& Climb = Sim->soldierClimb(S);
	const bool bClimbing = Alive && Climb.active() && !bSnap && !bHauling && !Sim->soldierAboard(S);
	const FVector2f Normal(Climb.normal().x, Climb.normal().y);
	const FVector2f Prev = bSnap ? FVector2f(Cur.x, Cur.y) : Subsystem->GetPrevPosition(S);
	const float Alpha = Subsystem->GetAlpha();
	const FVector2f P = V.bInWindow ? V.WindowAt : FMath::Lerp(Prev, FVector2f(Cur.x, Cur.y), Alpha);
	if (FVector2f::DistSquared(P, V.LastTraced) > 0.25f)
	{
		V.GroundZ = GroundAt(P);
		V.LastTraced = P;
	}
	const float Speed = FVector2f::Distance(Prev, FVector2f(Cur.x, Cur.y)) / simcore::kTickSeconds;

	// Face the current target; otherwise the way we are walking. A vehicle with a model: the hull keeps the sim's
	// heading and only the turret looks at the target.
	float WantYaw = V.Yaw;
	TOptional<float> TargetYaw;
	const uint32 Target = Sim->soldierTarget(S);
	if (Alive && Target != simcore::kNoTarget)
	{
		const simcore::Vec2 T = Sim->soldierPosition(Target);
		TargetYaw = ContentionCoords::YawOf(T.x - Cur.x, T.y - Cur.y);
	}
	if (V.Turret)
	{
		const simcore::Vec2 H = Sim->soldierHeading(S);
		V.Yaw = FMath::FixedTurn(V.Yaw, ContentionCoords::YawOf(H.x, H.y), VehicleTurnDegPerSec * DeltaSeconds);
		if (Alive) // a dead turret stays where it was
		{
			if (const std::optional<simcore::Vec2> Gun = Sim->soldierGunYaw(S))
			{
				// A listed vehicle (arcs.md 4, 10 H-1): the sim's gun yaw, drawn between the last two ticks like the hull's
				// position. No aiming of its own: the sim already turned it at the traverse rate.
				const float ToYaw = ContentionCoords::YawOf(Gun->x, Gun->y);
				const uint32 Tick = static_cast<uint32>(Sim->tick());
				if (V.GunTick == UINT32_MAX)
				{
					V.GunFromYaw = V.GunToYaw = ToYaw;
				}
				else if (Tick != V.GunTick)
				{
					V.GunFromYaw = V.GunToYaw;
					V.GunToYaw = ToYaw;
				}
				V.GunTick = Tick;
				V.TurretYaw = FRotator::NormalizeAxis(ContentionArcs::LerpBearingDeg(V.GunFromYaw, V.GunToYaw, Alpha));
			}
			else if (!Sim->soldierDisarmed(S))
			{
				V.TurretYaw = ContentionUnitArt::TurretYaw(V.TurretYaw, V.Yaw, TargetYaw, TurretDegPerSec * DeltaSeconds);
			}
			// else disarmed (#1258, vehicles.md 8.5): the gun stays where it was, as the sim keeps a listed gun's yaw (arcs.md
			// "Frozen guns": a disarmed vehicle "keeps `Y` as it was: no slew").
		}
	}
	else
	{
		// Halted with no target, an infantryman faces his squad's cover threat point Q (#824, formations.md 13.5), so a man
		// who stepped sideways into cover looks over it, not along it. Not a mortar crewman at (or on his way to or from)
		// his tube: the crew code below turns him.
		TOptional<FVector2f> Threat;
		const uint32 ThreatSquad = Sim->soldierSquad(S);
		if (Alive && V.Body && !V.bCrewWanted && V.CrewWeight <= 0.f && ThreatSquad < Sim->squads().size())
		{
			if (const std::optional<simcore::Vec2> Q = Sim->squadCoverThreat(ThreatSquad))
			{
				Threat = FVector2f(Q->x, Q->y);
			}
		}
		// A crawling or hauled wounded man faces the way he goes (a hauled man head first, toward his dragger); a dragger
		// with him in tow faces him, walking backwards.
		const FVector2f Step(Cur.x - Prev.X, Cur.y - Prev.Y);
		WantYaw = ContentionUnitArt::SoldierWantYaw(V.Yaw, TargetYaw,
			Alive ? Speed > ContentionUnitArt::MovingMps : bWounded && Speed > ContentionUnitArt::WoundedMovingMps,
			bHauling ? -Step : Step, FVector2f(Cur.x, Cur.y), Threat);
		if (Alive && !TargetYaw.IsSet() && Threat.IsSet() && Speed <= ContentionUnitArt::MovingMps && V.Body && !V.bInWindow &&
			Sim->soldierCoverRank(S) > 0)
		{
			// Behind cover each man looks over it a little off Q, his own way (#908), so neighbours do not point alike.
			WantYaw += ContentionUnitArt::CoverYawSpreadDeg(S);
		}
		if (bClimbing)
		{
			// Square up during the plant and stay on that bearing through the stationary recovery.
			WantYaw = ContentionUnitArt::SoldierWantYaw(V.Yaw, {}, true, Normal, CurAt, {});
		}
		V.Yaw = FMath::FixedTurn(V.Yaw, WantYaw, TurnDegPerSec * DeltaSeconds);
		if (bCarried)
		{
			// Square across his bearer's shoulders: the bearer's drawn yaw (this frame's if he is drawn first, else last frame's).
			V.Yaw = FRotator::NormalizeAxis(Views[CarriedBy].Yaw + ContentionUnitArt::CarriedYawDeg);
		}
	}
	// Transport (transport.md 13): a passenger is not drawn; a man who just got out walks from the hull to the ramp
	// point (the sim puts him there in one tick) over RampExitSeconds.
	const std::optional<uint32> Aboard = Sim->soldierAboard(S);
	FVector2f Drawn = P;
	float DrawnSpeed = Speed;
	if (Aboard)
	{
		// The hull centre while he rides: World::updateTransport sets a passenger's position to his carrier's every tick
		// (simcore/src/transport.cpp, transport.md 6). RampFrom is read only after a frame like this one (bWasAboard),
		// fog or not, so its zero default is never used.
		V.RampFrom = P;
		V.RampExitAt = -1.f;
	}
	else if (V.bWasAboard && Alive)
	{
		V.RampExitAt = Now;
	}
	V.bWasAboard = Aboard.has_value();
	if (!Aboard && V.RampExitAt >= 0.f)
	{
		const float T = (Now - V.RampExitAt) / ContentionUnitArt::RampExitSeconds;
		if (T >= 1.f || !Alive)
		{
			V.RampExitAt = -1.f;
		}
		else
		{
			Drawn = FMath::Lerp(V.RampFrom, P, T);
			DrawnSpeed = FVector2f::Distance(V.RampFrom, P) / ContentionUnitArt::RampExitSeconds;
			if (!TargetYaw.IsSet() && !V.Turret)
			{
				V.Yaw = ContentionCoords::YawOf(P.X - V.RampFrom.X, P.Y - V.RampFrom.Y);
			}
			if (FVector2f::DistSquared(Drawn, V.LastTraced) > 0.25f)
			{
				V.GroundZ = GroundAt(Drawn);
				V.LastTraced = Drawn;
			}
		}
	}
	// Crew bail-out (#907 step 5): a man of a crew the sim just put on its dead vehicle's centre climbs out of a hatch, crosses the
	// deck, jumps down beside the hull and eases onto where the sim has him by then. Before his turn he is inside: not drawn.
	using ContentionUnitArt::EBailPhase;
	const ContentionUnitArt::FBailPose Bail = V.Body ? BailPoseOf(V, S, Alive, Now) : ContentionUnitArt::FBailPose();
	const bool bBailing = Bail.Phase != EBailPhase::Done;
	float BailLiftCm = 0.f;
	V.bBailDrawn = false;
	const FBail* B = bBailing ? Bails.Find(S) : nullptr; // none for a man who fell getting out (V.bBailFell)
	if (bBailing && (B ? B->bPlaced : V.bBailFell))
	{
		const FVector2f Land2 = ContentionCoords::ToSim(B ? B->Land : V.BailFellAt);
		if (Bail.Phase == EBailPhase::Catch)
		{
			Drawn = FMath::Lerp(Land2, Drawn, Bail.Catch); // a man killed getting out: Catch 0, he lies where he landed
			if (Alive)
			{
				DrawnSpeed = FMath::Max(DrawnSpeed, FVector2f::Distance(Land2, P) / ContentionUnitArt::BailCatchSeconds);
			}
			if (Alive && !TargetYaw.IsSet() && FVector2f::DistSquared(Drawn, P) > 0.01f)
			{
				V.Yaw = FMath::FixedTurn(V.Yaw, ContentionCoords::YawOf(P.X - Drawn.X, P.Y - Drawn.Y), TurnDegPerSec * DeltaSeconds);
			}
		}
		else if (B)
		{
			// On the vehicle: his feet where the pose has them, lifted off the ground under him; facing the way he gets off.
			Drawn = ContentionCoords::ToSim(Bail.At);
			const FVector2f Off = Land2 - ContentionCoords::ToSim(B->Hatch);
			V.Yaw = ContentionCoords::YawOf(Off.X, Off.Y);
			DrawnSpeed = Bail.Phase == EBailPhase::Cross ? FVector::Dist(B->Hatch, B->Edge) / CmPerMetre / ContentionUnitArt::BailCrossSeconds
					   : Bail.Phase == EBailPhase::Drop  ? FVector2f::Distance(ContentionCoords::ToSim(B->Edge), Land2) / ContentionUnitArt::BailDropSeconds
														 : 0.f;
		}
		V.GroundZ = GroundAt(Drawn);
		V.LastTraced = Drawn;
		BailLiftCm = Bail.Phase == EBailPhase::Catch ? 0.f : FMath::Max(0.f, static_cast<float>(Bail.At.Z) - V.GroundZ);
		V.bBailDrawn = true;
		V.BailDrawn = Drawn;
		V.BailLiftCm = BailLiftCm;
	}
	// Mortar crew (#812): a man serving a deployed tube walks to his crew spot and kneels there facing along the line of
	// fire; when the tube is picked up he walks back to where the sim has him. A dead man stays where he fell.
	if (Alive)
	{
		const float Step = DeltaSeconds / ContentionMortar::CrewBlendSeconds;
		const float WasWeight = V.CrewWeight;
		V.CrewWeight = V.bCrewWanted && !Aboard ? FMath::Min(1.f, V.CrewWeight + Step) : FMath::Max(0.f, V.CrewWeight - Step);
		if (V.CrewWeight != WasWeight)
		{
			// On his way: walking pace, facing where he goes.
			const FVector2f Way = V.bCrewWanted ? V.CrewAt - Drawn : Drawn - V.CrewAt;
			DrawnSpeed = FMath::Max(DrawnSpeed, Way.Size() / ContentionMortar::CrewBlendSeconds);
			if (!TargetYaw.IsSet() && Way.SizeSquared() > 0.01f)
			{
				V.Yaw = FMath::FixedTurn(V.Yaw, ContentionCoords::YawOf(Way.X, Way.Y), TurnDegPerSec * DeltaSeconds);
			}
		}
		else if (V.bCrewWanted && V.CrewWeight >= 1.f)
		{
			V.Yaw = FMath::FixedTurn(V.Yaw, V.CrewYaw, TurnDegPerSec * DeltaSeconds);
		}
	}
	if (!Alive && V.CrewWeight > 0.f)
	{
		// Killed at (or on his way to) the tube: he lies where he was drawn when he fell. CrewDrawn is set: the weight only
		// rises while he is alive, and the frame it first rises the branch below writes CrewDrawn.
		Drawn = V.CrewDrawn;
		V.GroundZ = GroundAt(Drawn);
		V.LastTraced = Drawn;
	}
	else if (V.CrewWeight > 0.f)
	{
		// At his spot the sim's small moves (his formation place settling) no longer move him.
		const float AtSpot = FMath::SmoothStep(0.f, 1.f, V.CrewWeight);
		if (V.CrewWeight >= 1.f)
		{
			DrawnSpeed = 0.f;
		}
		Drawn = FMath::Lerp(Drawn, V.CrewAt, AtSpot);
		V.CrewDrawn = Drawn;
		// His ground, for his body and for the muzzle and impact heights that read GroundZ (with DrawnSimAt).
		V.GroundZ = GroundAt(Drawn);
		V.LastTraced = Drawn;
	}
	// Sample the live grid under the interpolated feet. A demolished panel is open on this tick.
	ContentionUnitArt::FCrossing Crossing;
	ContentionUnitArt::FWallPose Wall;
	FVector2f CoverShiftTarget = FVector2f::ZeroVector;
	if (const simcore::GameplayGrid* Grid = Sim->grid(); Grid && Alive && V.Body && !V.bInWindow && !Aboard &&
		V.CrewWeight <= 0.f && !V.bCrewWanted && !bBailing)
	{
		const auto FeatureAt = [Grid](int32 X, int32 Y) {
			return X >= 0 && Y >= 0 && X < static_cast<int32>(Grid->width()) && Y < static_cast<int32>(Grid->height())
					   ? Grid->featureAt(static_cast<uint32>(X), static_cast<uint32>(Y))
					   : simcore::Feature::None;
		};
		const auto Solid = [&FeatureAt](int32 X, int32 Y) { return ContentionUnitArt::IsSolidFeature(FeatureAt(X, Y)); };
		constexpr float CellM = static_cast<float>(simcore::kCellSizeM);
		const int32 Cx = FMath::FloorToInt(Cur.x / CellM);
		const int32 Cy = FMath::FloorToInt(Cur.y / CellM);
		if (bClimbing && FeatureAt(Cx, Cy) == simcore::Feature::Wall && Subsystem->GetData())
		{
			const float Phase = (static_cast<float>(Climb.elapsed) - 1.f + Alpha) / Climb.duration;
			const FVector2f Centre((Cx + 0.5f) * CellM, (Cy + 0.5f) * CellM);
			const float Height = Subsystem->GetData()->featureHeightM[static_cast<size_t>(simcore::Feature::Wall)];
			Wall = ContentionUnitArt::WallPose(Phase, FVector2f::DotProduct(Drawn - Centre, Normal) * CmPerMetre, Height * CmPerMetre, S);
		}
		else if (DrawnSpeed > ContentionUnitArt::MovingMps)
		{
			if (FeatureAt(Cx, Cy) != simcore::Feature::Wall && !bHauling && Sim->soldierSuppressionState(S) != simcore::SuppressionState::Pinned &&
				!Sim->squadReacting(Sim->soldierSquad(S)))
			{
				Crossing = ContentionUnitArt::CrossingAt(*Grid, Drawn, CurAt - Prev, Subsystem->GetData());
			}
		}
		else if (Solid(Cx, Cy))
		{
			TOptional<FVector2f> Q;
			if (const std::optional<simcore::Vec2> Threat = Sim->squadCoverThreat(Sim->soldierSquad(S)))
			{
				Q = FVector2f(Threat->x, Threat->y);
			}
			CoverShiftTarget = ContentionUnitArt::OutOfSolidCell(CurAt, Q, Solid) - CurAt;
		}
		else if (Sim->soldierCoverRank(S) > 0)
		{
			// Loose spacing (#908): the sim's cover cells line a squad up evenly; each halted man behind cover is drawn a
			// little off his cell by a fixed per-man offset, so the line reads as men, not a ruler. Kept off solid cells.
			TOptional<FVector2f> Q;
			if (const std::optional<simcore::Vec2> Threat = Sim->squadCoverThreat(Sim->soldierSquad(S)))
			{
				Q = FVector2f(Threat->x, Threat->y);
			}
			bool bAgainstFace = false;
			const FVector2f Loose = ContentionUnitArt::AgainstCoverOffset(S, FVector2f(Cur.x, Cur.y), Q,
				[&FeatureAt](int32 X, int32 Y) {
					const simcore::Feature F = FeatureAt(X, Y);
					return ContentionUnitArt::IsSolidFeature(F) ? ContentionUnitArt::CoverFaceInsetMetres(F) : -1.f;
				},
				ContentionUnitArt::CoverStandOffFor(V.Anim == ESoldierAnim::Count ? ESoldierAnim::Kneel : V.Anim), &bAgainstFace);
			const FVector2f At = FVector2f(Cur.x, Cur.y) + Loose;
			// Against a face he may stand in the near strip of the solid cell (the wall is drawn on its centre line).
			if (bAgainstFace || !Solid(FMath::FloorToInt(At.X / CellM), FMath::FloorToInt(At.Y / CellM)))
			{
				CoverShiftTarget = Loose;
			}
		}
	}
	{
		const FVector2f ToGo = CoverShiftTarget - V.CoverShift;
		const float MaxStep = CoverStepMps * DeltaSeconds;
		V.CoverShift = ToGo.Size() <= MaxStep ? CoverShiftTarget : V.CoverShift + ToGo.GetSafeNormal() * MaxStep;
	}
	// Drive the root and the knees from exactly the same distance, even on fast-forward or pause.
	V.CrossLiftCm = Wall.LiftCm + Crossing.Scale * ContentionUnitArt::VaultLiftCm * ContentionUnitArt::VaultWeight(Crossing.VaultPhase);
	if (V.Body)
	{
		if (UContentionSoldierAnimInstance* Instance = Cast<UContentionSoldierAnimInstance>(V.Body->GetAnimInstance()))
		{
			Instance->SetCrossing(Crossing.VaultPhase, Crossing.Scale, Wall);
		}
	}
	if (!V.CoverShift.IsZero())
	{
		Drawn += V.CoverShift;
		if (FVector2f::DistSquared(Drawn, V.LastTraced) > 0.25f)
		{
			V.GroundZ = GroundAt(Drawn);
			V.LastTraced = Drawn;
		}
	}
	if (bWounded)
	{
		if (bCarried)
		{
			V.HaulOffset = FVector2f::ZeroVector; // on the bearer's back, not behind a dragger
		}
		else if (bHauled)
		{
			V.HaulOffset = ContentionUnitArt::HaulOffset(CurAt - Prev, V.HaulOffset);
		}
		else if (DraggedBy != simcore::kNoSoldier)
		{
			V.HaulOffset = FVector2f::ZeroVector; // a dragger on his way to him: he lies where the sim has him
		}
		if (!V.HaulOffset.IsZero())
		{
			Drawn += V.HaulOffset;
			if (FVector2f::DistSquared(Drawn, V.LastTraced) > 0.25f)
			{
				V.GroundZ = GroundAt(Drawn);
				V.LastTraced = Drawn;
			}
		}
	}
	const float CarryLiftCm = bCarried ? ContentionUnitArt::CarriedLiftCm : 0.f;
	const FVector Location = ContentionCoords::ToWorld(Drawn, V.GroundZ + V.LiftCm + V.CrossLiftCm + BailLiftCm + CarryLiftCm);
	V.MoveVelocity = V.bPlaced && DeltaSeconds > 0.f ? (Location - V.Location) / DeltaSeconds : FVector::ZeroVector;
	V.Location = Location;
	V.bPlaced = true;

	// Fog of war (hud.md 8.1): an enemy the local side does not spot is not drawn, nor one that died out of sight; nor a
	// passenger, nor a crewman still inside his dead vehicle (#907 step 5) (bShown is "drawn").
	const bool bShown = !Aboard && Bail.Phase != EBailPhase::Inside
		&& ContentionFog::IsShown(*Sim, Subsystem->GetFog(), UContentionSimSubsystem::GetLocalPlayer(), S);
	if (bShown != V.bShown)
	{
		V.bShown = bShown;
		if (V.Body)
		{
			V.Body->SetVisibility(bShown, true); // and the rifle
			if (V.Rifle && V.bRifleDown)
			{
				V.Rifle->SetVisibility(bShown); // dropped: no longer attached
			}
		}
		if (V.Vehicle)
		{
			V.Vehicle->SetVisibility(bShown, true);
		}
	}

	if (V.Body)
	{
		// At game zoom a skipped pose can move a knee through the coping.
		// Only nearby climbers need a fresh pose on each rendered frame.
		bool bNearClimb = false;
		if (bShown && Wall.Phase >= 0.f)
		{
			const APlayerController* Player = GetWorld()->GetFirstPlayerController();
			bNearClimb = Player && Player->PlayerCameraManager &&
				FVector::DistSquared(Location, Player->PlayerCameraManager->GetCameraLocation()) < FMath::Square(FullRateClimbDistanceCm);
		}
		// Only restore throttling if this climb disabled it. Off-screen meshes still skip poses.
		if (bNearClimb && V.Body->bEnableUpdateRateOptimizations)
		{
			V.Body->bEnableUpdateRateOptimizations = false;
			V.bRestoreClimbRate = true;
		}
		else if (!bNearClimb && V.bRestoreClimbRate)
		{
			V.Body->bEnableUpdateRateOptimizations = true;
			V.bRestoreClimbRate = false;
		}
		// Template mannequins and the MPFB soldiers face +Y, so turn them -90 degrees to face along the yaw. A ragdoll's
		// body falls in world space from where he died: the component stays put under it. A living or wounded man keeps his place.
		if (!V.Ragdoll || V.Ragdoll->bLives)
		{
			V.Body->SetWorldLocationAndRotation(Location, FRotator(0, V.Yaw - (V.Art && V.Art->bFacesY ? 90.f : 0.f), 0));
		}
		PlaceRifle(V);
		if (!Alive && !bWounded && Now >= V.DieAt)
		{
			PlayDeath(V, I, Now);
			UpdateRagdoll(V, DeltaSeconds);
			DropRifle(V, Now);
			UpdateCrewKit(V, S, ContentionUnitArt::ECrewSetUp::None, false);
		}
		else if (V.Pose != EPose::Dead)
		{
			// The clip from what the sim says he is doing (#378): pinned men lie flat, halted men kneel, firing and hits
			// play their stance's own clip (presentation only, CLAUDE.md rule 3).
			if (DrawnSpeed > ContentionUnitArt::MovingMps)
			{
				V.StillSince = Now;
			}
			// Rounds cracking past (he just gained suppression, combat.md 4.2) make him flinch too, at most every few
			// seconds: rifle hits kill outright (hp 1), so near misses are most of what a man reacts to.
			const simcore::Tick Suppressed = Sim->soldierLastSuppressedTick(S);
			if (Suppressed != V.LastSuppressedTick)
			{
				if (Suppressed != simcore::kNeverTick && Now >= V.HitUntil + ContentionUnitArt::FlinchGapSeconds)
				{
					V.HitUntil = Now + ContentionUnitArt::HitHoldSeconds;
				}
				V.LastSuppressedTick = Suppressed;
			}
			ContentionUnitArt::FSoldierAnimInput In;
			In.SpeedMps = DrawnSpeed;
			const simcore::SuppressionState Suppression = Sim->soldierSuppressionState(S);
			In.bPinned = Alive && Suppression == simcore::SuppressionState::Pinned;
			In.bSuppressed = Alive && Suppression == simcore::SuppressionState::Suppressed;
			In.bWalkingToCover = Alive && Sim->soldierWalkingToCover(S); // the scramble under fire runs (#824)
			// Drills (drills.md 10): a contact puts the squad on the ground; the wounded lie from the moment the round lands.
			In.bWounded = bWounded && Now >= V.DieAt;
			In.bHauled = In.bWounded && (bHauled || bCarried); // carried: still, in the prone pose, no crawl
			In.bHauling = bHauling;
			// His squad's pace (orders.md 3): a rush runs, a careful advance goes bent low (#818).
			const uint32 SquadIndex = Sim->soldierSquad(S);
			// #1345: a blast near him: down flat for a moment (not at a window, nor a crewman kneeling at his tube).
			const bool bBlastNow = Alive && Now >= V.BlastFrom && Now < V.BlastUntil;
			In.bBlastDown = bBlastNow && !V.bInWindow && V.CrewWeight <= 0.f;
			In.bReacting = Alive && SquadIndex < Sim->squads().size() && Sim->squadReacting(SquadIndex);
			In.bRushing = Alive && Sim->soldierRushing(S);
			In.bBoundDown = Alive && !In.bRushing && SquadIndex < Sim->squads().size() && Sim->squadBoundPhase(SquadIndex) != 0;
			if (SquadIndex < Sim->squads().size())
			{
				const simcore::MovePace Pace = Sim->squads()[SquadIndex].pace;
				In.Pace = Pace == simcore::MovePace::Fast	   ? ContentionUnitArt::ESoldierPace::Fast
						  : Pace == simcore::MovePace::Careful ? ContentionUnitArt::ESoldierPace::Careful
															   : ContentionUnitArt::ESoldierPace::Normal;
			}
			// TurnDegPerSec: this file's unchanged soldier turn rate, `constexpr float TurnDegPerSec = 360.f;` near its top.
			In.TurnDegPerSec = ContentionUnitArt::SoldierTurnDegPerSec(YawBefore, V.Yaw, DeltaSeconds, TurnDegPerSec);
			In.Was = V.Anim;
			if (const UContentionSoldierAnimInstance* Playing = Cast<UContentionSoldierAnimInstance>(V.Body->GetAnimInstance()))
			{
				In.bWasDone = Playing->IsCurrentDone();
			}
			// Crouched behind the window while he holds a slot (buildings.md 13).
			In.StillSeconds = V.bInWindow ? ContentionUnitArt::KneelAfterSeconds : Now - V.StillSince;
			if (!V.bInWindow && V.bCrewWanted && V.CrewWeight >= 1.f)
			{
				// So is a mortar crewman at his tube (#812), at once.
				In.StillSeconds = FMath::Max(In.StillSeconds, ContentionUnitArt::KneelAfterSeconds);
			}
			In.bFiring = Now < V.FireUntil;
			In.bHit = Now < V.HitUntil || (bBlastNow && Now < V.BlastFrom + ContentionUnitArt::HitHoldSeconds);
			In.bPushThrough = Crossing.bPushThrough;
			In.CoverRank = Alive && !V.bInWindow ? Sim->soldierCoverRank(S) : 0;
			// His team's crew weapon (arcs.md 5.2, #1030): the sim's set-up state; not in a window or aboard (a garrison or a
			// passenger has its own pose).
			if (Alive && !V.bInWindow && !Aboard && SquadIndex < Sim->squads().size())
			{
				In.SetUp = ContentionArcs::CrewSetUpOf(Sim->squadSetUp(SquadIndex).state);
			}
			if ((In.CoverRank > 0 || In.SetUp != ContentionUnitArt::ECrewSetUp::None) && SquadIndex < Sim->squads().size())
			{
				const simcore::DataTables* RoleData = Subsystem ? Subsystem->GetData() : nullptr;
				if (RoleData) // the same table the model choice read at spawn; absent only before a battle is loaded
				{
					const auto ManRole = static_cast<ContentionUnitArt::ESoldierRole>(ContentionAppearance::SoldierRole(*Sim, *RoleData, S));
					In.bKeepsKneeling = In.CoverRank > 0
						&& (ManRole == ContentionUnitArt::ESoldierRole::Leader || ManRole == ContentionUnitArt::ESoldierRole::Gunner);
					In.bCrewGunner = In.SetUp != ContentionUnitArt::ECrewSetUp::None && ManRole == ContentionUnitArt::ESoldierRole::Gunner;
				}
			}
			if (In.bWounded || In.bBlastDown || (V.Ragdoll && V.Ragdoll->bLives))
			{
				// Before his clip: it reads the one he was in. Let go of a man who is moved, or who runs on.
				KnockLiving(V, Now, DeltaSeconds, bHauled || bCarried || (Alive && DrawnSpeed > ContentionUnitArt::MovingMps));
			}
			const ESoldierAnim Was = V.Anim;
			// Blend out of running before lifting. Do not cycle the legs during a plant or a landing.
			const ESoldierAnim Action = Wall.Phase >= 0.f ? ESoldierAnim::Idle : ContentionUnitArt::ChooseSoldierAnim(In);
			PlaySoldierAnim(V, Action, DrawnSpeed, S);
			if (V.bHitAgain && V.Anim == Was && !ContentionUnitArt::SoldierAnimLoops(V.Anim))
			{
				// Hit again mid-flinch: the flinch starts over (a new clip, chosen above, already starts at 0).
				if (UContentionSoldierAnimInstance* Instance = Cast<UContentionSoldierAnimInstance>(V.Body->GetAnimInstance()))
				{
					Instance->Restart(0.1f);
				}
			}
			V.bHitAgain = false;
			// A man hit (wounded, or killed with the round still in flight) leaves a deployed weapon where it stands.
			UpdateCrewKit(V, S, In.SetUp, Alive);
		}
	}
	else if (V.Vehicle)
	{
		// #1235: an ADC tank on the Vale ground stands on its ride fit (ContentionTread::Seat); anything else is drawn level.
		if (!SeatVehicle(V, Drawn))
		{
			V.Vehicle->SetWorldLocationAndRotation(Location, FRotator(0, V.Yaw, 0));
		}
		if (!Alive && Now >= V.DieAt && V.Pose != EPose::Dead)
		{
			V.bImmobilisedWreck = Sim->soldierImmobilised(S); // the sim never clears it: set if its tracks went before it died
			Wreck(V, S, Now);
			// #1236: a battle brew-up throws its top live from the mount, on Codex's ring when it fits. A look-dev lineup's wreck is
			// drawn already landed on the arc (solving a whole ring throw at once costs ~10 ms in one frame); Contention.KeelReplay
			// throws it live. Once per death: Wreck's first line is "V.Pose = EPose::Dead;", and this branch needs
			// "V.Pose != EPose::Dead". A wrecked vehicle stays Dead: the only writers of EPose::Alive are PlaySoldierAnim, which
			// returns first without a soldier body ("if (!Instance || !View.Art)"; a vehicle view has no Body), and Tick's look-dev
			// pose loop, which reaches only LookDev views.
			ThrowOnRing(V);
		}
		else if (V.Pose != EPose::Dead)
		{
			// Tracks hit (vehicles.md): the sim's flag decides, the immobilised model is only its picture (rule 3). It is drawn
			// once the round that did it lands (#1258, NoteTrackOff; at once for a vehicle loaded immobilised).
			SetVehicleLook(V, ContentionUnitArt::VehicleLook(false, Alive && Sim->soldierImmobilised(S) && Now >= V.TrackOffAt));
		}
		UpdateThrownTurret(V, Now);
		UpdateDoorHits(V, S, Now);
		if (V.Scorch && V.Scorch->IsVisible() != GWreckScorch)
		{
			V.Scorch->SetVisibility(GWreckScorch);
		}
		if (V.Turret)
		{
			// Seated on the hull's ring (RIDE.md: "seat the turret on the tilted ring and apply its relative bearing there"): the bearing
			// relative to the hull, under the hull's rotation. On a level hull this is the world yaw V.TurretYaw, as before.
			const ContentionUnitArt::FWreckPose& W = V.Wreck;
			const float Bearing = V.TurretYaw - V.Yaw;
			V.Turret->SetWorldRotation(V.Vehicle->GetComponentQuat()
				* (V.Pose == EPose::Dead ? FRotator(W.Pitch, Bearing + W.Yaw, W.Roll) : FRotator(0, Bearing, 0)).Quaternion());
		}
		if (V.bModelPaint && V.Pose != EPose::Dead)
		{
			// Wheels and tracks run with the distance driven along the hull's heading; the gun follows its target's
			// height (cosmetic: the sim's fire does not depend on it, CLAUDE.md rule 3).
			const simcore::Vec2 H = Sim->soldierHeading(S);
			if (V.bPlaced && V.LastDrawn != FVector2f::ZeroVector)
			{
				V.Driven += FVector2f::DotProduct(P - V.LastDrawn, FVector2f(H.x, H.y));
			}
			V.LastDrawn = P;
			TOptional<float> Pitch;
			if (Target != simcore::kNoTarget && Views.IsValidIndex(static_cast<int32>(Target)))
			{
				const FSoldierView& T = Views[static_cast<int32>(Target)];
				const simcore::Vec2 TP = Sim->soldierPosition(Target);
				const float Rise = (T.GroundZ + (T.Vehicle ? 120.f : 90.f) - V.GroundZ - GunHeightCm) / 100.f;
				Pitch = ContentionUnitArt::GunPitchToward(Rise, FVector2f::Distance(P, FVector2f(TP.x, TP.y)));
				if (V.bSeated && V.Turret)
				{
					// #1235: the gun's pitch is on the turret's ring; a ring tilted along the bearing already raises (or lowers) it by that much.
					*Pitch -= static_cast<float>(FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(V.Turret->GetForwardVector().Z, -1.0, 1.0))));
				}
			}
			V.GunPitch = ContentionUnitArt::GunPitch(V.GunPitch, Pitch, GunPitchDegPerSec * DeltaSeconds);
			for (UMaterialInstanceDynamic* MID : V.Paint)
			{
				MID->SetScalarParameterValue(ContentionUnitArt::VehicleDistParam, V.Driven);
				MID->SetScalarParameterValue(ContentionUnitArt::VehicleGunPitchParam, V.GunPitch);
			}
		}
	}
}

void AContentionBattleView::SetVehicleLook(FSoldierView& V, ContentionUnitArt::EVehicleLook Look, bool bRefresh)
{
	using ContentionUnitArt::EVehicleLook;
	const FVehicleArt* Art = V.Hull ? VehicleArts.Find(V.UnitId) : nullptr;
	if (!Art || (V.Look == Look && !bRefresh))
	{
		return;
	}
	// A wreck draws Codex's kit body for its set where there is one (#907 steps 2-3, chosen by Wreck), turned from the kit's +Y
	// to the hull's +X. A vehicle whose doors are no longer all whole draws the split carrier for that body or pose instead
	// (#907 step 4), in the same frame as the body it stands in for.
	UStaticMesh* Kit = Look == EVehicleLook::Wreck ? Art->WreckBodyMesh(V.WreckSet) : nullptr;
	UStaticMesh* Carrier = DoorCarrierFor(V, *Art, Look);
	UStaticMesh* Hull = Carrier			   ? Carrier
		: Kit						   ? Kit
		: Look == EVehicleLook::Wreck ? Art->HullWreck
									   : SingleHull(*Art, Look);
	if (!Hull)
	{
		return; // no model for this look: the last one stays
	}
	V.Look = Look;
	V.Hull->SetStaticMesh(Hull);
	// The hull's own rotation is otherwise always zero (MakeVehicle; the heading is on V.Vehicle): only the kit turns it.
	V.Hull->SetRelativeRotation(FRotator(0.f, Kit ? ContentionUnitArt::WreckKitYawDeg : 0.f, 0.f));
	// #1258: the immobilised hull mirrored across its centre line when its track came off on the side the model does not have
	// it; everything on the hull (the turret, the fittings) mirrors with it. The turret keeps its world bearing: UE's
	// SetWorldRotation solves for it under a mirrored parent (its forward axis is not the one mirrored).
	const FQuat TurretWorld = V.Turret ? V.Turret->GetComponentQuat() : FQuat::Identity;
	const FVector Scale = HullScale(V, *Art, Look);
	TracksMirrored += Scale.Y < 0.0 && V.Hull->GetRelativeScale3D().Y > 0.0 ? 1 : 0; // once per hull mirrored, not per redraw
	V.Hull->SetRelativeScale3D(Scale);
	if (V.Turret && Look != EVehicleLook::Wreck)
	{
		V.Turret->SetWorldRotation(TurretWorld);
	}
	ParkFittings(V); // off the turret before it may go, and off the old mesh's frame
	if (Look == EVehicleLook::Wreck)
	{
		if (V.Turret)
		{
			V.Turret->DestroyComponent(); // the wreck draws its own turret: in its hull, seated or thrown (Wreck)
			V.Turret = nullptr;
		}
	}
	else if (UStaticMesh* Turret = Look == EVehicleLook::Immobilised ? Art->TurretImmobilised : Art->Turret; Turret && V.Turret)
	{
		Cast<UStaticMeshComponent>(V.Turret)->SetStaticMesh(Turret);
	}
	// A new mesh brings its own materials: the instances made for the old one are no longer on it. SetStaticMesh keeps a
	// component's override materials, so they are cleared first: otherwise the wreck wears the sound hull's atlas (#634).
	V.Paint.Reset();
	for (UStaticMeshComponent* C : {V.Hull, Cast<UStaticMeshComponent>(V.Turret), V.Fitting[0], V.Fitting[1]})
	{
		if (C)
		{
			C->EmptyOverrideMaterials();
		}
		for (int32 M = 0; C && M < C->GetNumMaterials(); ++M)
		{
			V.Paint.Add(C->CreateDynamicMaterialInstance(M));
		}
	}
	ApplyAlloyPaint(V); // #1284: the Alloy paint trial, if it is on (an intact or immobilised ADC look only)
	// What hangs on the hull's sockets (the turret, a seated Wreck13 top) moves with the new mesh's sockets now, not when the
	// vehicle next moves (a wreck never does); the split carriers keep the bodies' Turret socket (DOORS.md).
	V.Hull->UpdateChildTransforms();
	PlaceDoorPanels(V);
	PlaceFittings(V);
}

bool AContentionBattleView::CanMirrorHull(const FVehicleArt& Art)
{
	// The moving plates (#1187) ride a frame HullFromRail rebuilds from the rail's unit axes, which drops the mirror and keeps the
	// mirrored pose's lean: the rack stays as built (left plates on the left) on the mirrored hull, and a hit meets the plate on its
	// own side. The split doors' hit table is by side in the hull's own frame: not mirrored.
	return !Art.bDoors;
}

FVector AContentionBattleView::HullScale(const FSoldierView& V, const FVehicleArt& Art, ContentionUnitArt::EVehicleLook Look)
{
	const bool bMirror = Look == ContentionUnitArt::EVehicleLook::Immobilised && CanMirrorHull(Art)
		&& ContentionUnitArt::MirrorDamagedHull(V.TrackSide);
	return bMirror ? FVector(1.0, -1.0, 1.0) : FVector::OneVector;
}

void AContentionBattleView::NoteTrackOff(TConstArrayView<simcore::CombatEvent> Events, const TMap<uint32, float>& Delay, float Now)
{
	static const TCHAR* const Facings[] = {TEXT("front"), TEXT("side"), TEXT("rear"), TEXT("top")};
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	for (int32 I = 0; Sim && I < Events.Num(); ++I)
	{
		const simcore::CombatEvent& E = Events[I];
		if (E.type != simcore::CombatEventType::VehicleDamaged || E.outcome != simcore::VehicleOutcome::Mobility
			|| E.target >= Sim->soldierCount() || !Views.IsValidIndex(static_cast<int32>(E.target)) || !Views[E.target].Vehicle)
		{
			continue;
		}
		// The shooter of the hit that set the mark: the last Penetration on it before this event in the step, its contact the
		// one the event carries where one matches (several penetrations in one step), else the last one.
		uint32 Shooter = simcore::kNoSoldier;
		for (int32 J = I - 1; J >= 0; --J)
		{
			const simcore::CombatEvent& P = Events[J];
			if (P.type == simcore::CombatEventType::Penetration && P.target == E.target && P.shooter < Sim->soldierCount())
			{
				if (Shooter == simcore::kNoSoldier)
				{
					Shooter = P.shooter;
				}
				if (P.contact == E.contact)
				{
					Shooter = P.shooter;
					break;
				}
			}
		}
		const simcore::Vec2 H = Sim->soldierHeading(E.target);
		const simcore::Vec2 At = Sim->soldierPosition(E.target);
		TOptional<FVector2f> ToShooter;
		if (Shooter != simcore::kNoSoldier)
		{
			const simcore::Vec2 S = Sim->soldierPosition(Shooter);
			ToShooter = FVector2f(static_cast<float>(S.x - At.x), static_cast<float>(S.y - At.y));
		}
		FSoldierView& V = Views[E.target];
		V.TrackSide = ContentionUnitArt::TrackOffSide(E.contact.hit ? E.contact.side : 0, FVector2f(H.x, H.y), ToShooter);
		const float* Wait = Delay.Find(E.target);
		V.TrackOffAt = Now + (Wait ? *Wait : 0.f);
		++TracksShed;
		const TCHAR* Facing = TEXT("no contact");
		if (E.contact.hit)
		{
			Facing = E.contact.facing < UE_ARRAY_COUNT(Facings) ? Facings[E.contact.facing] : TEXT("unknown");
		}
		const FString Who = Shooter == simcore::kNoSoldier ? FString(TEXT("none")) : FString::FromInt(static_cast<int32>(Shooter));
		UE_LOG(LogContention, Display, TEXT("Track off: vehicle %u, %s hit (contact side %d, shooter %s), track off its %s, drawn at "
			"game time %.2f s"), E.target, Facing, static_cast<int32>(E.contact.side), *Who,
			V.TrackSide > 0 ? TEXT("left") : V.TrackSide < 0 ? TEXT("right") : TEXT("model's own side (not known)"), V.TrackOffAt);
	}
}

void AContentionBattleView::ParkFittings(FSoldierView& V) const
{
	// Under the vehicle (destroyed with it by BuildLookDev, like every component under V.Vehicle) and hidden until placed again.
	for (UStaticMeshComponent* Fitting : V.Fitting)
	{
		if (Fitting && V.Vehicle)
		{
			Fitting->AttachToComponent(V.Vehicle, FAttachmentTransformRules::KeepRelativeTransform);
			Fitting->SetHiddenInGame(true);
		}
	}
}

void AContentionBattleView::PlaceFittings(FSoldierView& V) const
{
	for (int32 P = 0; P < ContentionFittings::PartCount; ++P)
	{
		UStaticMeshComponent* Fitting = V.Fitting[P];
		if (!Fitting)
		{
			continue;
		}
		FTransform Rel;
		UStaticMeshComponent* Parent = FittingParent(V, static_cast<ContentionFittings::EPart>(P), false, Rel);
		// Fitted or not is bHiddenInGame: fog shows and hides the whole vehicle with SetVisibility(bShown, true), which reaches
		// every child and would bring back a fitting hidden here.
		if (Parent)
		{
			Fitting->AttachToComponent(Parent, FAttachmentTransformRules::KeepRelativeTransform);
			Fitting->SetRelativeTransform(Rel);
		}
		Fitting->SetHiddenInGame(!Parent);
	}
}

UStaticMeshComponent* AContentionBattleView::FittingParent(const FSoldierView& V, ContentionFittings::EPart Part, bool bMoving,
	FTransform& OutRelative) const
{
	using ContentionFittings::EPart;
	using ContentionFittings::EPose;
	using ContentionUnitArt::EWreck13Part;
	using ContentionUnitArt::EWreckSet;
	const FVehicleArt* Art = V.Hull ? VehicleArts.Find(V.UnitId) : nullptr;
	if (!Art)
	{
		return nullptr;
	}
	const bool bWreck = V.Look == ContentionUnitArt::EVehicleLook::Wreck;
	auto Wreck13 = [Art](EWreck13Part P) { return Art->Wreck13[static_cast<int32>(P)]; };
	// The parent this part fits and the run-13 state its mesh was cut from. The hull's: the live hulls, and the Wreck13 bodies
	// cut from them; the brewed-up turret_off body is stripped for the fixed fittings (BREW.md: the study "drops the side equipment
	// when changing hulls") but keeps the moving plates' rail (bMoving; ARDENT.md: "The carrier stays with the hull", through the
	// throw in Codex's film), and the other wreck hulls are other models. The turret's: the live turrets, a Wreck13 top seated on
	// the ring or thrown (BREW.md: "retains the upper equipment through the throw"; ARDENT.md: "The rack stays with the turret"),
	// on its Turret socket.
	UStaticMeshComponent* Parent = nullptr;
	EPose Pose = EPose::Intact;
	bool bKit = false;
	if (Part == EPart::Hull)
	{
		const UStaticMesh* Mesh = V.Hull->GetStaticMesh();
		const bool bBurnt = bWreck && V.WreckSet == EWreckSet::Burnt13 && Mesh == Wreck13(EWreck13Part::Burnt);
		const bool bDisabled = bWreck && V.WreckSet == EWreckSet::Disabled13 && Mesh == Wreck13(EWreck13Part::Disabled);
		const bool bStripped = bMoving && bWreck && V.WreckSet == EWreckSet::Thrown13 && Mesh == Wreck13(EWreck13Part::TurretOff);
		if ((!bWreck && Mesh && (Mesh == Art->Hull || Mesh == Art->HullImmobilised)) || bBurnt || bDisabled || bStripped)
		{
			Parent = V.Hull;
			Pose = Mesh == Art->HullImmobilised || bDisabled ? EPose::Damaged : EPose::Intact;
			bKit = bWreck;
		}
	}
	else if (UStaticMeshComponent* Live = !bWreck ? Cast<UStaticMeshComponent>(V.Turret) : nullptr)
	{
		const UStaticMesh* Mesh = Live->GetStaticMesh();
		Parent = Mesh && (Mesh == Art->Turret || Mesh == Art->TurretImmobilised) ? Live : nullptr;
		Pose = Mesh == Art->TurretImmobilised ? EPose::Damaged : EPose::Intact;
	}
	else if (bWreck && V.Seated && (V.WreckSet == EWreckSet::Burnt13 || V.WreckSet == EWreckSet::Disabled13))
	{
		Parent = V.Seated;
		Pose = V.WreckSet == EWreckSet::Disabled13 ? EPose::Damaged : EPose::Intact;
		bKit = true;
	}
	else if (bWreck && V.Thrown && V.WreckSet == EWreckSet::Thrown13)
	{
		Parent = V.Thrown; // the knocked-out turret, unturned in its own frame
		bKit = true;
	}
	const UStaticMeshSocket* Socket = bKit && Parent && Parent != V.Hull && Parent->GetStaticMesh()
		? Parent->GetStaticMesh()->FindSocket(ContentionUnitArt::TurretSocket) : nullptr;
	const TOptional<FTransform> Rel = Parent && (!bKit || Parent == V.Hull || Socket)
		? ContentionFittings::OnParent(V.UnitId, Pose, Part, bKit, Socket ? Socket->RelativeLocation : FVector::ZeroVector)
		: TOptional<FTransform>();
	if (!Rel.IsSet())
	{
		return nullptr;
	}
	OutRelative = *Rel;
	return Parent;
}

UStaticMesh* AContentionBattleView::DoorCarrierFor(const FSoldierView& V, const FVehicleArt& Art, ContentionUnitArt::EVehicleLook Look) const
{
	// Never struck on a door, or only on a pane or a pillar: the single hull (DOORS.md: "keep undamaged vehicles on their single
	// hull"). A mark splits it too, so a scrape shows on a whole door (DENTS.md 3: "split for Doors.IsSplit() || history.any()").
	if (!V.Doors.IsSplit() && !(Art.bMarks && GDoorMarks && V.DoorPaint.Any()) && !V.bLookDevSplit)
	{
		return nullptr;
	}
	if (Look == ContentionUnitArt::EVehicleLook::Wreck)
	{
		const int32 B = WreckDoorBody(V.WreckSet);
		return B != INDEX_NONE && (Art.WreckDoorBodies & (1u << B)) ? Art.WreckDoorCarrier[B] : nullptr;
	}
	return Art.bDoors ? Art.DoorCarrier[static_cast<int32>(Look == ContentionUnitArt::EVehicleLook::Immobilised
		? ContentionLtvDoors::EPose::Damaged : ContentionLtvDoors::EPose::Intact)] : nullptr;
}

void AContentionBattleView::PlaceDoorPanels(FSoldierView& V)
{
	using ContentionLtvDoors::EKey;
	using ContentionLtvDoors::ESkin;
	const FVehicleArt* Art = V.Hull ? VehicleArts.Find(V.UnitId) : nullptr;
	const UStaticMesh* Carrier = Art ? DoorCarrierFor(V, *Art, V.Look) : nullptr;
	const bool bOnCarrier = Carrier && V.Hull->GetStaticMesh() == Carrier;
	const int32 Body = V.Look == ContentionUnitArt::EVehicleLook::Wreck ? WreckDoorBody(V.WreckSet) : INDEX_NONE;
	const ContentionLtvDoors::EPose Pose = V.Look == ContentionUnitArt::EVehicleLook::Immobilised ? ContentionLtvDoors::EPose::Damaged
																									: ContentionLtvDoors::EPose::Intact;
	for (int32 K = 0; K < ContentionLtvDoors::KeyCount; ++K)
	{
		const ESkin Skin = V.Doors.Skin[K];
		const int32 Shape = static_cast<int32>(Skin);
		UStaticMesh* Mesh = !bOnCarrier || Skin == ESkin::Missing ? nullptr
			: Body != INDEX_NONE								  ? Art->WreckDoorPanel[Body][K][Shape]
																  : Art->DoorPanel[K][Shape];
		UStaticMeshComponent*& Panel = V.DoorPanels[K];
		if (!Mesh)
		{
			// A missing door leaves its opening empty (never refilled); off the carrier there is no opening to fill.
			if (Panel)
			{
				Panel->DestroyComponent();
				Panel = nullptr;
			}
			continue;
		}
		if (!Panel)
		{
			// Owned by this actor and under the hull like the turret (BuildLookDev destroys every component under a look-dev
			// V.Vehicle); presentation only (rule 3).
			Panel = NewObject<UStaticMeshComponent>(this);
			Panel->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Panel->SetupAttachment(V.Hull);
			Panel->RegisterComponent();
		}
		Panel->SetStaticMesh(Mesh);
		if (Body != INDEX_NONE)
		{
			// On the wreck carrier: at its Door_<key> socket, which already holds the mount; the panel carries the wreck's lean,
			// so it takes no rotation of its own (DOORS.md "Keeping gaps open on a wreck", 3).
			Panel->AttachToComponent(V.Hull, FAttachmentTransformRules::KeepRelativeTransform, ContentionLtvDoors::DoorSocket(static_cast<EKey>(K)));
			Panel->SetRelativeTransform(FTransform::Identity);
		}
		else
		{
			// On the driving carrier: hung on its pin, turned by the pose (a point p of the door at Pin + R p).
			FVector Pin;
			FQuat Rotation;
			ContentionLtvDoors::DoorMount(V.UnitId, Pose, static_cast<EKey>(K), Pin, Rotation);
			Panel->AttachToComponent(V.Hull, FAttachmentTransformRules::KeepRelativeTransform, NAME_None);
			Panel->SetRelativeLocationAndRotation(Pin, Rotation);
		}
		BindDoorPaint(Panel, V, *Art, static_cast<EKey>(K), Skin, Body);
		Panel->SetVisibility(V.Vehicle->IsVisible()); // made or moved while the vehicle is hidden by fog: hidden too
	}
}

void AContentionBattleView::BindDoorPaint(UStaticMeshComponent* Panel, const FSoldierView& V, const FVehicleArt& Art,
	ContentionLtvDoors::EKey Key, ContentionLtvDoors::ESkin Shape, int32 Body) const
{
	using ContentionLtvPaint::EBody;
	// PLATE_SCARS.md 4-5, DENTS.md 4: packed for the mesh drawn (its body's sheet; the driving sheets serve both poses).
	const EBody PaintBody = Body == INDEX_NONE ? EBody::Driving : static_cast<EBody>(Body + 1);
	const ContentionLtvPaint::FPaintData Data = Art.bMarks && GDoorMarks
		? V.DoorPaint.Pack(ContentionLtvPaint::Sheet(V.UnitId, PaintBody, Key, Shape), Key)
		: ContentionLtvPaint::FPaintData();
	UMaterialInterface* Marked = !Data.IsMarked()				  ? nullptr
		: Shape == ContentionLtvDoors::ESkin::Bent ? Art.DentInstance[static_cast<int32>(PaintBody)][static_cast<int32>(Key)]
												   : Art.PlateMaterial[Body == INDEX_NONE ? 0 : 1];
	// A reused component keeps its override and its data through SetStaticMesh: both go first ("reset old overrides and all 32
	// custom primitive floats when changing or pooling a mesh"). Unmarked, the mesh's own slot 0 draws: the stock paint, or the
	// fold on a bent door (Crease907).
	Panel->EmptyOverrideMaterials();
	Panel->ResetCustomPrimitiveData();
	if (Marked)
	{
		Panel->SetMaterial(0, Marked);
		Panel->SetCustomPrimitiveDataFloatArray(0, TConstArrayView<float>(Data.Values, UE_ARRAY_COUNT(Data.Values)));
	}
}

UStaticMesh* AContentionBattleView::SingleHull(const FVehicleArt& Art, ContentionUnitArt::EVehicleLook Look) const
{
	// CLOSED_HULLS.md 4: the closed singles stand in for the run-13 hulls of a vehicle with the complete kit; the run-13 hulls stay
	// the fallback (and the A/B, Contention.ClosedHulls 0).
	const bool bClosed = Art.bClosed && GClosedHulls;
	if (Look == ContentionUnitArt::EVehicleLook::Immobilised)
	{
		return bClosed ? Art.ClosedHull[static_cast<int32>(ContentionLtvDoors::EPose::Damaged)] : Art.HullImmobilised;
	}
	return bClosed ? Art.ClosedHull[static_cast<int32>(ContentionLtvDoors::EPose::Intact)] : Art.Hull;
}

TOptional<FVector> AContentionBattleView::QueueDoorHit(uint32 Target, const FVector& From, const FVector& To, int32 Side, bool bPenetration,
	bool bHeavy, float At)
{
	FSoldierView* V = Views.IsValidIndex(static_cast<int32>(Target)) ? &Views[Target] : nullptr;
	const FVehicleArt* Art = V && V->Hull ? VehicleArts.Find(V->UnitId) : nullptr;
	// Death freezes the doors: a round fired at a vehicle already drawn dead changes none (the killing round itself was fired
	// before, and arrives as the death plays).
	if (!Art || !Art->bDoors || !V->bPlaced || V->Pose == EPose::Dead || Side == 0 || !FMath::IsFinite(At))
	{
		return {};
	}
	FSoldierView::FDoorHit Hit;
	const FTransform Frame = V->Vehicle->GetComponentTransform();
	Hit.At = At;
	Hit.From = Frame.InverseTransformPosition(From);
	Hit.To = ContentionLtvDoors::ThroughHull(Hit.From, Frame.InverseTransformPosition(To)); // To is the aim point short of the hull
	Hit.Side = Side;
	Hit.bPenetration = bPenetration;
	Hit.bHeavy = bHeavy;
	// Kept by arrival; a later arrival time goes after, an equal one after those already queued (the sim's event order).
	const int32 Before = V->DoorHits.IndexOfByPredicate([&](const FSoldierView::FDoorHit& H) { return H.At > At; });
	V->DoorHits.Insert(Hit, Before == INDEX_NONE ? V->DoorHits.Num() : Before);
	const ContentionLtvDoors::FContact Now = ContentionLtvDoors::Resolve(V->UnitId,
		V->Look == ContentionUnitArt::EVehicleLook::Immobilised ? ContentionLtvDoors::EPose::Damaged : ContentionLtvDoors::EPose::Intact,
		V->Doors, Side, Hit.From, Hit.To);
	return Now.Surface == ContentionLtvDoors::ESurface::None ? TOptional<FVector>() : TOptional<FVector>(Frame.TransformPosition(Now.Point));
}

void AContentionBattleView::UpdateDoorHits(FSoldierView& V, uint32 Soldier, float Now)
{
	bool bChanged = false;
	while (V.DoorHits.Num() > 0 && V.DoorHits[0].At <= Now)
	{
		const FSoldierView::FDoorHit Hit = V.DoorHits[0];
		V.DoorHits.RemoveAt(0);
		bChanged |= ApplyDoorHit(V, Hit, Soldier, Now);
	}
	// A wreck redraws only on a split-door body: any other wreck body keeps the materials Wreck set (and has no openings).
	if (bChanged && (V.Look != ContentionUnitArt::EVehicleLook::Wreck || WreckDoorBody(V.WreckSet) != INDEX_NONE))
	{
		SetVehicleLook(V, V.Look, true);
	}
}

bool AContentionBattleView::ApplyDoorHit(FSoldierView& V, const FSoldierView::FDoorHit& Hit, uint32 Soldier, float Now)
{
	using ContentionLtvDoors::ESkin;
	using ContentionLtvDoors::ESurface;
	// Against the pose it was struck in: the driving carrier's (a killing round lands on the body before the wreck swap).
	const bool bDamaged = V.Pose == EPose::Dead ? V.bImmobilisedWreck : V.Look == ContentionUnitArt::EVehicleLook::Immobilised;
	const ContentionLtvDoors::EPose Pose = bDamaged ? ContentionLtvDoors::EPose::Damaged : ContentionLtvDoors::EPose::Intact;
	const ContentionLtvDoors::FContact Contact = ContentionLtvDoors::Resolve(V.UnitId, Pose, V.Doors, Hit.Side, Hit.From, Hit.To);
	if (Contact.Surface == ESurface::None)
	{
		return false; // a pillar, the bonnet, an empty opening: the door states stay
	}
	const int32 K = static_cast<int32>(Contact.Key);
	const ESkin Was = V.Doors.Skin[K];
	const ESkin Next = ContentionLtvDoors::Respond(Was, Contact.Surface, Hit.bPenetration, Hit.bHeavy);
	// The mark first, on the door as it was struck (DENTS.md 1-2, PLATE_SCARS.md 2): a plate only, the contact and the round's
	// travel in that door's frame in the struck pose, against the driving sheet of its shape then. The sim's verdict decides the
	// finish; a mark that does not take never stops the shape change.
	ContentionLtvPaint::FSlot Mark;
	const FVehicleArt* Art = VehicleArts.Find(V.UnitId);
	if (Art && Art->bMarks)
	{
		ContentionLtvPaint::RecordHit(V.DoorPaint, V.UnitId, Pose, Contact, Was, Hit.From, Hit.To, Hit.bPenetration, Hit.bHeavy, &Mark);
	}
	static const TCHAR* const Skins[] = {TEXT("whole"), TEXT("broken"), TEXT("bent"), TEXT("missing")};
	const FString Marked = Mark.Radius == 0.f ? FString(TEXT("no mark"))
		: FString::Printf(TEXT("%s %.1f cm at u %.2f v %.2f"), Mark.Radius < 0.f ? TEXT("scrape") : TEXT("pit"), FMath::Abs(Mark.Radius),
			Mark.U, Mark.V);
	UE_LOG(LogContention, Display, TEXT("LTV door: soldier %u %s, %s %s by a %s%s, %s -> %s, %s, game time %.2f s"), Soldier,
		Hit.Side > 0 ? TEXT("left") : TEXT("right"), ContentionLtvDoors::KeyName(Contact.Key),
		Contact.Surface == ESurface::Glass ? TEXT("pane") : TEXT("plate"), Hit.bHeavy ? TEXT("heavy ") : TEXT(""),
		Hit.bPenetration ? TEXT("penetration") : TEXT("bounce"), Skins[static_cast<int32>(Was)], Skins[static_cast<int32>(Next)], *Marked,
		Now);
	V.Doors.Skin[K] = Next;
	// A new mark (only recorded with Art->bMarks, above) redraws only while marks are drawn (Contention.DoorMarks): with them off
	// it changes nothing on screen.
	return Next != Was || (Mark.Radius != 0.f && GDoorMarks);
}

int32 AContentionBattleView::SetLookDevDoors(const ContentionLtvDoors::FDoors& Doors)
{
	int32 Changed = 0;
	for (FSoldierView& V : LookDev)
	{
		const FVehicleArt* Art = V.Hull ? VehicleArts.Find(V.UnitId) : nullptr;
		if (!Art || !Art->bDoors)
		{
			continue;
		}
		V.Doors = Doors;
		V.DoorPaint = ContentionLtvPaint::FHistory(); // a new state: no marks (Contention.LtvDoorHit adds them)
		V.bLookDevSplit = false;                     // and no forced split: whole doors go back on the single hull
		if (V.Look != ContentionUnitArt::EVehicleLook::Wreck || WreckDoorBody(V.WreckSet) != INDEX_NONE)
		{
			SetVehicleLook(V, V.Look, true);
			++Changed;
		}
	}
	return Changed;
}

int32 AContentionBattleView::LookDevDoorHit(ContentionLtvDoors::EKey Key, bool bPenetration, bool bHeavy, double U, double V, double AlongPerInward)
{
	using ContentionLtvDoors::EKey;
	const float Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
	int32 Changed = 0;
	for (int32 I = 0; I < LookDev.Num(); ++I)
	{
		FSoldierView& View = LookDev[I];
		const FVehicleArt* Art = View.Hull ? VehicleArts.Find(View.UnitId) : nullptr;
		if (!Art || !Art->bDoors)
		{
			continue;
		}
		// The point on the door's plate as it is now (its driving sheet), in the pose ApplyDoorHit resolves against.
		const bool bDamaged = View.Pose == EPose::Dead ? View.bImmobilisedWreck : View.Look == ContentionUnitArt::EVehicleLook::Immobilised;
		const ContentionLtvDoors::EPose Pose = bDamaged ? ContentionLtvDoors::EPose::Damaged : ContentionLtvDoors::EPose::Intact;
		const ContentionLtvPaint::FQuad* Sheet = ContentionLtvPaint::Sheet(View.UnitId, ContentionLtvPaint::EBody::Driving, Key,
			View.Doors.Skin[static_cast<int32>(Key)]);
		FVector Pin;
		FQuat Rotation;
		if (!Sheet || !ContentionLtvDoors::DoorMount(View.UnitId, Pose, Key, Pin, Rotation))
		{
			continue; // a missing door: nothing to hit
		}
		const FVector Point = Pin + Rotation.RotateVector(Sheet->At(U, V));
		// The neg doors are the vehicle's right (+Y, the sim's side -1): a round from outside travels toward -Y; pos: its left.
		const bool bLeft = Key == EKey::PosFront || Key == EKey::PosRear;
		const FVector Travel(AlongPerInward, bLeft ? 1.0 : -1.0, 0.0);
		FSoldierView::FDoorHit Hit;
		Hit.At = Now;
		Hit.From = Point - Travel * 300.0;
		Hit.To = ContentionLtvDoors::ThroughHull(Hit.From, Point);
		Hit.Side = bLeft ? 1 : -1;
		Hit.bPenetration = bPenetration;
		Hit.bHeavy = bHeavy;
		if (ApplyDoorHit(View, Hit, static_cast<uint32>(I), Now)
			&& (View.Look != ContentionUnitArt::EVehicleLook::Wreck || WreckDoorBody(View.WreckSet) != INDEX_NONE))
		{
			SetVehicleLook(View, View.Look, true);
			++Changed;
		}
	}
	return Changed;
}

int32 AContentionBattleView::SetLookDevSplit(bool bSplit)
{
	int32 Changed = 0;
	for (FSoldierView& V : LookDev)
	{
		const FVehicleArt* Art = V.Hull ? VehicleArts.Find(V.UnitId) : nullptr;
		if (!Art || !Art->bDoors)
		{
			continue;
		}
		if (V.Pose == EPose::Dead)
		{
			continue; // the switch under test is a driving one (CLOSED_HULLS.md); the wreck row keeps its bodies
		}
		V.bLookDevSplit = bSplit;
		SetVehicleLook(V, V.Look, true);
		++Changed;
	}
	return Changed;
}

TOptional<FTransform> AContentionBattleView::PlateHull(const FSoldierView& V) const
{
	FTransform Rel;
	const UStaticMeshComponent* Parent = V.Plates ? FittingParent(V, ContentionFittings::EPart::Hull, true, Rel) : nullptr;
	if (!Parent)
	{
		return {};
	}
	return ContentionPlates::HullFromRail(Rel * Parent->GetComponentTransform());
}

const UStaticMeshComponent* AContentionBattleView::CargoTurret(const FSoldierView& V, FTransform& OutRelative) const
{
	const FVehicleArt* Art = V.Plates && GPannier > 0 ? VehicleArts.Find(V.UnitId) : nullptr;
	if (!Art || !Art->bPannier || V.Look != ContentionUnitArt::EVehicleLook::Sound || !V.Hull || V.Hull->GetStaticMesh() != Art->Hull)
	{
		return nullptr;
	}
	// The live turret, intact (FittingParent gives the immobilised turret too, and a wreck's seated or thrown top).
	const UStaticMeshComponent* Turret = FittingParent(V, ContentionFittings::EPart::Turret, true, OutRelative);
	return Turret && Turret == V.Turret && Turret->GetStaticMesh() == Art->Turret ? Turret : nullptr;
}

TOptional<FVector> AContentionBattleView::QueuePlateHit(uint32 Target, const FVector& From, const FVector& Wear, const FVector& WearNormal,
	bool bPenetration, bool bLoss, float At)
{
	FSoldierView* V = Views.IsValidIndex(static_cast<int32>(Target)) ? &Views[Target] : nullptr;
	if (!V || !V->bPlaced)
	{
		return {};
	}
	return QueuePlateHitOn(*V, From, Wear, WearNormal, bPenetration, bLoss, At);
}

TOptional<FVector> AContentionBattleView::QueuePlateHitOn(FSoldierView& V, const FVector& From, const FVector& Wear, const FVector& WearNormal,
	bool bPenetration, bool bLoss, float At) const
{
	if (!V.Plates || !FMath::IsFinite(At) || From.ContainsNaN() || Wear.ContainsNaN() || !WearNormal.IsUnit(1e-4))
	{
		return {};
	}
	const TOptional<FTransform> Hull = PlateHull(V);
	if (!Hull)
	{
		return {}; // an older wreck model: no rail to hang plates on
	}
	// Kept in the hull's frame: on arrival it is the same line on the hull as it is drawn then (it may have driven on).
	FSoldierView::FPlateHit Hit;
	Hit.At = At;
	Hit.From = Hull->InverseTransformPosition(From);
	Hit.Wear = Hull->InverseTransformPosition(Wear);
	Hit.Normal = Hull->InverseTransformVectorNoScale(WearNormal);
	Hit.bPenetration = bPenetration;
	Hit.bLoss = bLoss;
	// By arrival; an equal time after those already queued (the sim's event order: ARDENT.md 2, "Feed admitted events in order").
	const int32 Before = V.PlateHits.IndexOfByPredicate([At](const FSoldierView::FPlateHit& H) { return H.At > At; });
	V.PlateHits.Insert(Hit, Before == INDEX_NONE ? V.PlateHits.Num() : Before);
	const ContentionPlates::FHit Now = V.Plates->Predict(*Hull, From, Wear, WearNormal, bPenetration);
	return Now.Station == INDEX_NONE ? TOptional<FVector>() : TOptional<FVector>(Now.Point);
}

int32 AContentionBattleView::LookDevPlateHit(int32 Side, double X, double Z, bool bPenetration, bool bLoss, double AlongPerInward,
	int32 OnlySquad)
{
	const float Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	int32 Took = 0;
	for (TArray<FSoldierView>* List : {&Views, &LookDev})
	{
		for (int32 I = 0; I < List->Num(); ++I)
		{
			FSoldierView& V = (*List)[I];
			if (!V.Plates || !V.Vehicle || !V.Hull || !V.Hull->GetStaticMesh() || V.Pose == EPose::Dead || !V.bShown
				|| (List == &Views && !V.bPlaced))
			{
				continue;
			}
			// One battle squad only: a battle view's index is its soldier's.
			if (OnlySquad >= 0
				&& (List != &Views || !Sim || static_cast<uint32>(I) >= Sim->soldierCount()
					|| Sim->soldierSquad(static_cast<uint32>(I)) != static_cast<uint32>(OnlySquad)))
			{
				continue;
			}
			// The hull box as GetVehicleHull gives it (the face HullContactLocal puts a real hit on), without its height clamp: a
			// look-dev hit may go under the plates.
			const FTransform Frame = V.Vehicle->GetComponentTransform();
			const FBox Box = V.Hull->CalcBounds(V.Hull->GetRelativeTransform()).GetBox();
			const FVector Wear(X, Side > 0 ? Box.Min.Y : Box.Max.Y, Box.Min.Z + Z); // +1: the hull's left, -Y
			const FVector Inward(AlongPerInward, Side > 0 ? 1.0 : -1.0, 0.0);
			const FVector Normal(0.0, Side > 0 ? -1.0 : 1.0, 0.0);
			QueuePlateHitOn(V, Frame.TransformPosition(Wear - Inward * 3000.0), Frame.TransformPosition(Wear),
				Frame.TransformVectorNoScale(Normal), bPenetration, bLoss, Now);
			++Took;
		}
	}
	return Took;
}

int32 AContentionBattleView::LookDevCargoHit(const FVector& RingCm, double BearingDeg, double ElevationDeg, bool bPenetration,
	int32 OnlySquad)
{
	const float Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
	const simcore::World* Sim = Subsystem ? Subsystem->GetSim() : nullptr;
	// Towards the shooter in the ring frame: bearing round from ahead (+X) to the right (+Y), raised by the elevation.
	const double B = FMath::DegreesToRadians(BearingDeg);
	const double E = FMath::DegreesToRadians(ElevationDeg);
	const FVector Back(FMath::Cos(E) * FMath::Cos(B), FMath::Cos(E) * FMath::Sin(B), FMath::Sin(E));
	int32 Took = 0;
	for (TArray<FSoldierView>* List : {&Views, &LookDev})
	{
		for (int32 I = 0; I < List->Num(); ++I)
		{
			FSoldierView& V = (*List)[I];
			FTransform Rel;
			const UStaticMeshComponent* Turret = V.Pose != EPose::Dead && V.bShown && (List != &Views || V.bPlaced) ? CargoTurret(V, Rel)
																										   : nullptr;
			if (!Turret || (OnlySquad >= 0
				&& (List != &Views || !Sim || static_cast<uint32>(I) >= Sim->soldierCount()
					|| Sim->soldierSquad(static_cast<uint32>(I)) != static_cast<uint32>(OnlySquad))))
			{
				continue;
			}
			// The aimed point stands for the hull contact: the cargo trace runs on past it through the tank (RecordCargo), and the
			// plates' trace stops there (a line from above or behind the turret meets no side plate before it).
			const FTransform Ring = Turret->GetComponentTransform();
			const FVector Aim = Ring.TransformPosition(RingCm);
			const FVector Towards = Ring.TransformVectorNoScale(Back);
			QueuePlateHitOn(V, Aim + Towards * 3000.0, Aim, Towards, bPenetration, false, Now);
			++Took;
		}
	}
	return Took;
}

void AContentionBattleView::UpdatePlates(float Now, float DeltaSeconds)
{
	using ContentionPlates::FInstance;
	PlateInstances.Reset();
	const int32 Falling = LoosePlates.Moving();
	if (Falling > 0)
	{
		// #1229: Codex's mark material, looked for once a battle has a loose plate (SKID.md 1: "Missing material means skip these
		// marks").
		EnsurePlateMarkMaterial();
		// The ground and its wetness as drawn (SKID.md 3); the drawn ground's height, none off the map (the mark is then dropped).
		const auto Surface = [this](double X, double Y) { return MarkGroundAt(X, Y); };
		const auto Height = [this](double X, double Y) { return MarkHeightAt(X, Y); };
		// Fog of war (hud.md 8.1): a strike makes a mark only while the player sees the vehicle the sheet came off (SKID.md: "skip
		// hidden events"). A mark once made stays, as a body seen falling does.
		TArray<uint64, TInlineAllocator<16>> Seen;
		for (const TArray<FSoldierView>* List : {&Views, &LookDev})
		{
			for (const FSoldierView& V : *List)
			{
				if (V.Plates && V.bShown)
				{
					Seen.Add(V.Plates->Lifetime());
				}
			}
		}
		const auto IsSeen = [&Seen](uint64 Lifetime) { return Seen.Contains(Lifetime); };
		const ContentionPlates::FMarkInput Marks{Surface, Height, IsSeen};
		TArray<ContentionPlates::FLoose::FLanding> Landed;
		LoosePlates.Tick(DeltaSeconds, [this](double X, double Y) {
			return static_cast<double>(GroundAt(ContentionCoords::ToSim(FVector(X, Y, 0.0))));
		}, &Landed, GPlateMarks && PlateMarkMaterial ? &Marks : nullptr);
		for (const ContentionPlates::FLoose::FLanding& L : Landed)
		{
			const FVector2f Sim = ContentionCoords::ToSim(L.At);
			UE_LOG(LogContention, Display, TEXT("Ardent plate: a loose plate came to rest at (%.1f, %.1f) m on ground tilted %.1f deg; %d "
				"loose falling, %d lying, game time %.2f s"), Sim.X, Sim.Y, L.TiltDeg, LoosePlates.Moving(), LoosePlates.Resting(), Now);
		}
	}
	for (int32 I = 0; I < Views.Num(); ++I)
	{
		if (Views[I].Plates)
		{
			UpdateVehiclePlates(Views[I], static_cast<uint32>(I), Now, DeltaSeconds, PlateInstances);
		}
	}
	for (FSoldierView& V : LookDev)
	{
		if (V.Plates)
		{
			UpdateVehiclePlates(V, MAX_uint32, Now, DeltaSeconds, PlateInstances);
		}
	}
	PeakLoosePlates = FMath::Max(PeakLoosePlates, LoosePlates.Moving());
	LoosePlates.Draw([this](const FInstance& I) { PlateInstances.Add(I); });
	UpdatePlateMarks();

	// One batch per mesh, from this frame's instances (world space). A batch whose instances did not change is left alone, and one
	// whose count did not change is updated in place (its render proxy kept: rebuilding all six every frame cost 1.4 ms of GPU on
	// eight standing tanks in the #1187 frame-time runs); only a count change rebuilds it.
	// The kit is one unit's (ContentionPlates::KitUnit): its art gives the meshes and the rail and rack's cut, never a map order.
	const FVehicleArt* Art = VehicleArts.Find(ContentionPlates::KitUnit);
	Art = Art && Art->bPlates ? Art : nullptr;
	TArray<FTransform> Transforms;
	TArray<float> Data;
	for (int32 M = 0; M < ContentionPlates::MeshCount; ++M)
	{
		TObjectPtr<UInstancedStaticMeshComponent>& Batch = PlateBatches[M];
		Transforms.Reset();
		Data.Reset();
		for (const FInstance& I : PlateInstances)
		{
			if (static_cast<int32>(I.Mesh) == M)
			{
				Transforms.Add(I.Transform);
				Data.Append(I.Data, ContentionPlates::CustomFloats);
			}
		}
		if (!Batch && (Transforms.IsEmpty() || !Art || !Art->PlateMesh[M]))
		{
			continue;
		}
		if (!Batch)
		{
			Batch = NewObject<UInstancedStaticMeshComponent>(this);
			Batch->SetStaticMesh(Art->PlateMesh[M]);
			Batch->SetMobility(EComponentMobility::Movable);
			Batch->SetCollisionEnabled(ECollisionEnabled::NoCollision); // presentation only (rule 3)
			Batch->SetCanEverAffectNavigation(false);
			Batch->SetNumCustomDataFloats(ContentionPlates::CustomFloats);
			if (M == static_cast<int32>(ContentionPlates::EMesh::Load))
			{
				// PANNIER.md: "Enable evaluation of world position offset on the load" (its tear slumps the cloth).
				Batch->SetEvaluateWorldPositionOffset(true);
			}
			Batch->RegisterComponent();
		}
		if (!Art || !Art->PlateMesh[M])
		{
			// Nothing sizes, cuts or shapes the batch without the kit's art and its mesh, so it draws nothing. Not expected:
			// VehicleArtFor only adds to VehicleArts and nothing removes an entry, bPlates needs all six meshes loaded, and a tank
			// has plates only while its art has them.
			if (Batch->GetInstanceCount() > 0)
			{
				Batch->ClearInstances();
				Batch->MarkRenderStateDirty();
			}
			PlateDrawnTransforms[M].Reset();
			PlateDrawnData[M].Reset();
			continue;
		}
		if (Batch->GetStaticMesh() != Art->PlateMesh[M])
		{
			Batch->SetStaticMesh(Art->PlateMesh[M]); // the batch draws the art's mesh, whichever art made it
		}
		// The rail and the rack are close-camera detail, cut where the fittings are (the hull's last LOD, read from the art each frame
		// so a rebuilt art is followed); the plates are the hull's skirt, part of its outline at every range (cut with them, the tank
		// lost its skirts past 130 m in the #1187 stills).
		// The stowage (#1250) stands in for the rail and rack, and its load is fitting detail too: cut with them.
		if (M == static_cast<int32>(ContentionPlates::EMesh::Rail) || M == static_cast<int32>(ContentionPlates::EMesh::Rack)
			|| ContentionPlates::IsPannier(static_cast<ContentionPlates::EMesh>(M)))
		{
			int32 Start = 0;
			int32 End = 0;
			Batch->GetCullDistances(Start, End);
			const int32 Cut = FMath::CeilToInt32(Art->PlateDrawCm); // > 0: bPlates needs a positive PlateDrawCm (VehicleArtFor)
			if (Start != 0 || End != Cut)
			{
				Batch->SetCullDistances(0, Cut);
			}
		}
		if (M == static_cast<int32>(ContentionPlates::EMesh::Load))
		{
			PeakCargoDrawn = FMath::Max(PeakCargoDrawn, Transforms.Num());
		}
		TArray<FTransform>& DrawnTransforms = PlateDrawnTransforms[M];
		TArray<float>& DrawnData = PlateDrawnData[M];
		const bool bSameCount = Batch->GetInstanceCount() == Transforms.Num() && DrawnTransforms.Num() == Transforms.Num();
		bool bMoved = !bSameCount;
		for (int32 N = 0; N < Transforms.Num() && !bMoved; ++N)
		{
			bMoved = !Transforms[N].Equals(DrawnTransforms[N], 0.01);
		}
		const bool bNewData = !bSameCount || DrawnData != Data;
		if (!bMoved && !bNewData)
		{
			continue; // as drawn last frame
		}
		if (!bSameCount)
		{
			Batch->ClearInstances();
			Batch->AddInstances(Transforms, false, true, false);
		}
		else if (bMoved)
		{
			Batch->BatchUpdateInstancesTransforms(0, Transforms, true, false, true);
		}
		if (bNewData)
		{
			for (int32 N = 0; N < Transforms.Num(); ++N)
			{
				Batch->SetCustomData(N, TArrayView<const float>(&Data[N * ContentionPlates::CustomFloats], ContentionPlates::CustomFloats),
					false);
			}
		}
		if (!bSameCount)
		{
			Batch->MarkRenderStateDirty();
		}
		DrawnTransforms = Transforms;
		DrawnData = Data;
	}
}

void AContentionBattleView::UpdateVehiclePlates(FSoldierView& V, uint32 Soldier, float Now, float DeltaSeconds,
	TArray<ContentionPlates::FInstance>& Out)
{
	using ContentionPlates::FInstance;
	const TOptional<FTransform> Hull = PlateHull(V);
	if (Hull)
	{
		V.Plates->Observe(*Hull, Now);
	}
	V.Plates->Advance(DeltaSeconds); // the hinges swing on while unseen too (ARDENT.md 3)
	while (V.PlateHits.Num() > 0 && V.PlateHits[0].At <= Now)
	{
		const FSoldierView::FPlateHit Hit = V.PlateHits[0];
		V.PlateHits.RemoveAt(0);
		if (!Hull)
		{
			continue; // its rail went with an older wreck model: nothing to strike
		}
		const ContentionPlates::FHit R = V.Plates->Record(*Hull, Hull->TransformPosition(Hit.From), Hull->TransformPosition(Hit.Wear),
			Hull->TransformVectorNoScale(Hit.Normal), Hit.bPenetration, Hit.bLoss ? &LoosePlates : nullptr);
		++PlateHitsApplied;
		PlateContacts += R.Station != INDEX_NONE ? 1 : 0;
		PlatesReleased += R.bReleased ? 1 : 0;
		const FString Who = Soldier == MAX_uint32 ? FString(TEXT("look-dev")) : FString::Printf(TEXT("soldier %u"), Soldier);
		const TCHAR* Verdict = Hit.bLoss ? TEXT("penetration with damage") : Hit.bPenetration ? TEXT("penetration") : TEXT("bounce");
		// #1250: the same hit offered to the turret stowage's load while it is drawn, with the ring as it is at the hit (PANNIER.md:
		// "ring pose at the hit"). Its mark stays with the vehicle (FTank) whatever is drawn later.
		FTransform CargoRel;
		if (const UStaticMeshComponent* Turret = CargoTurret(V, CargoRel))
		{
			const double Start = FPlatformTime::Seconds();
			const ContentionPlates::FCargoHit C = V.Plates->RecordCargo(V.Hull->GetComponentTransform(), Turret->GetComponentTransform(),
				Hull->TransformPosition(Hit.From), Hull->TransformPosition(Hit.Wear), Hit.bPenetration);
			CargoSeconds += FPlatformTime::Seconds() - Start;
			++CargoOffered;
			CargoTurretFirst += C.Part == ContentionPlates::FCargoHit::EPart::Turret ? 1 : 0;
			CargoChanged += C.bChanged ? 1 : 0;
			static const TCHAR* const Parts[] = {TEXT("no steel"), TEXT("the hull first"), TEXT("the turret first")};
			static const TCHAR* const Loads[] = {TEXT("clean"), TEXT("scuffed"), TEXT("torn")};
			const FVector Ring = Turret->GetComponentTransform().InverseTransformPosition(C.Face);
			UE_LOG(LogContention, Display, TEXT("Ardent cargo: %s, %s meets %s at ring (%.0f, %.0f, %.0f): load %s%s, game time %.2f s"), *Who,
				Verdict, Parts[static_cast<int32>(C.Part)], Ring.X, Ring.Y, Ring.Z, Loads[FMath::Clamp(C.Mark, 0, 2)],
				C.bChanged ? TEXT(" by this hit") : TEXT(""), Now);
		}
		if (R.Station == INDEX_NONE)
		{
			UE_LOG(LogContention, Display, TEXT("Ardent plate: %s (%s), %s at hull (%.0f, %.0f, %.0f) meets no plate: the hull contact "
				"stands, game time %.2f s"), *Who, ContentionPlates::SetName(V.Plates->GetSet()), Verdict, Hit.Wear.X, Hit.Wear.Y,
				Hit.Wear.Z, Now);
			continue;
		}
		const FVector At = Hull->InverseTransformPosition(R.Point);
		static const TCHAR* const Marks[] = {TEXT("clean"), TEXT("scrape"), TEXT("hole")};
		UE_LOG(LogContention, Display, TEXT("Ardent plate: %s (%s), %s on station %d (%s) at hull (%.0f, %.0f, %.0f): %s%s; %d seats lost, "
			"%d loose falling, game time %.2f s"), *Who, ContentionPlates::SetName(V.Plates->GetSet()), Verdict, R.Station,
			ContentionPlates::MeshName(ContentionPlates::StationMesh(V.Plates->GetSet(), R.Station)), At.X, At.Y, At.Z,
			Marks[FMath::Clamp(V.Plates->Damage(R.Station), 0, 2)], R.bReleased ? TEXT(", torn off") : Hit.bLoss ? TEXT(", kept (no loose slot or no release)") : TEXT(""),
			V.Plates->Lost(), LoosePlates.Moving(), Now);
	}
	if (!Hull || !V.bShown)
	{
		return; // fog: as the vehicle (the batches are not under it, so its SetVisibility does not reach them)
	}
	// A wreck chars over time (ardent_study.py: the rail's heat min(.92, .35 t), the rack's min(.73, .91 t), t seconds since the hit).
	const float Burning = V.WreckedAt >= 0.f ? Now - V.WreckedAt : 0.f;
	const float RailHeat = FMath::Min(0.92f, 0.35f * Burning);
	const float RackHeat = FMath::Min(0.73f, 0.91f * Burning);
	// #1250: the stowage's carrier and cage in place of the rail and rack (never both: PANNIER.md "Never stack the two racks"), on
	// the same poses, with the same seeds and heat (pannier_study.py: "seed, zero, zero, zero, heat, zero"); they burn and go with
	// the wreck as the rail and rack did. The load only on the live intact turret (CargoTurret).
	const FVehicleArt* Art = VehicleArts.Find(V.UnitId);
	const bool bStowage = GPannier > 0 && Art && Art->bPannier;
	FInstance Rail;
	Rail.Mesh = ContentionPlates::Stowed(ContentionPlates::EMesh::Rail, bStowage);
	Rail.Transform = ContentionPlates::RenderTransform(Hull->GetLocation(), Hull->GetUnitAxis(EAxis::X), Hull->GetUnitAxis(EAxis::Y),
		Hull->GetUnitAxis(EAxis::Z));
	Rail.Data[0] = ContentionPlates::CarrierSeed; // ardent_study.py: the rail's and the rack's paint seeds; no damage on either
	Rail.Data[4] = RailHeat;
	Out.Add(Rail);
	FTransform Rel;
	if (const UStaticMeshComponent* Turret = FittingParent(V, ContentionFittings::EPart::Turret, true, Rel))
	{
		FInstance Rack;
		Rack.Mesh = ContentionPlates::Stowed(ContentionPlates::EMesh::Rack, bStowage);
		Rack.Transform = Rel * Turret->GetComponentTransform();
		Rack.Data[0] = ContentionPlates::CargoSeed;
		Rack.Data[4] = RackHeat;
		Out.Add(Rack);
	}
	FTransform CargoRel;
	if (const UStaticMeshComponent* Turret = bStowage ? CargoTurret(V, CargoRel) : nullptr)
	{
		// Live, so no heat: a wreck draws no load (its cloth is gone with the fire that made it a wreck).
		FInstance Load;
		Load.Mesh = ContentionPlates::EMesh::Load;
		Load.Transform = CargoRel * Turret->GetComponentTransform();
		V.Plates->CargoData(0.f, Load.Data);
		Out.Add(Load);
	}
	V.Plates->DrawPlates(*Hull, RailHeat, [&Out](const FInstance& I) { Out.Add(I); });
}

void AContentionBattleView::UpdatePlateMarks()
{
	using ContentionPlates::FMark;
	// Shown or hidden as a whole (Contention.PlateMarks), and the draw cut (Contention.PlateMarkCullM): both read every frame and
	// written to the squares only when they change.
	const bool bShow = GPlateMarks;
	const int32 CullCm = GPlateMarkCullM > 0.f ? FMath::CeilToInt32(GPlateMarkCullM * CmPerMetre) : 0;
	if (bShow != bPlateMarksShown || CullCm != PlateMarkCullCm)
	{
		bPlateMarksShown = bShow;
		PlateMarkCullCm = CullCm;
		for (const TPair<FIntPoint, TObjectPtr<UProceduralMeshComponent>>& T : PlateMarkTiles)
		{
			if (T.Value)
			{
				T.Value->SetVisibility(bShow);
				T.Value->SetCullDistance(static_cast<float>(CullCm));
			}
		}
	}
	const uint64 Serial = LoosePlates.MarkSerial();
	if (Serial == PlateMarksDrawnSerial || !PlateMarkMaterial)
	{
		return; // no mark made or dropped since the squares were built (SKID.md 4: update on a new contact or an eviction only)
	}
	PlateMarksDrawnSerial = Serial;
	const double Start = FPlatformTime::Seconds();
	const TConstArrayView<FMark> Marks = LoosePlates.Marks();
	TMap<FIntPoint, TArray<const FMark*>> ByTile;
	int32 Triangles = 0;
	for (const FMark& M : Marks)
	{
		ByTile.FindOrAdd(ContentionPlates::MarkTile(M.Origin)).Add(&M);
		Triangles += M.Colours.Num();
	}
	PeakPlateMarks = FMath::Max(PeakPlateMarks, Marks.Num());
	PeakPlateMarkTriangles = FMath::Max(PeakPlateMarkTriangles, Triangles);
	PeakPlateMarkBytes = FMath::Max(PeakPlateMarkBytes, LoosePlates.MarkBytes());
	// The squares that had marks and the ones that have them now, each rebuilt only if its list of marks changed.
	TArray<FIntPoint> Keys;
	PlateMarkTileIds.GetKeys(Keys);
	for (const TPair<FIntPoint, TArray<const FMark*>>& T : ByTile)
	{
		Keys.AddUnique(T.Key);
	}
	TArray<uint64> Ids;
	for (const FIntPoint& Key : Keys)
	{
		Ids.Reset();
		if (const TArray<const FMark*>* Now = ByTile.Find(Key))
		{
			for (const FMark* M : *Now)
			{
				Ids.Add(M->Id);
			}
		}
		const TArray<uint64>* Was = PlateMarkTileIds.Find(Key);
		if (Was ? *Was == Ids : Ids.IsEmpty())
		{
			continue;
		}
		TObjectPtr<UProceduralMeshComponent>& Tile = PlateMarkTiles.FindOrAdd(Key);
		if (Ids.IsEmpty())
		{
			if (Tile)
			{
				Tile->ClearAllMeshSections(); // its last mark went with its plate; kept for the next one here
			}
			PlateMarkTileIds.Remove(Key);
			++PlateMarkSectionUpdates;
			continue;
		}
		if (!Tile)
		{
			Tile = NewObject<UProceduralMeshComponent>(this, MakeUniqueObjectName(this, UProceduralMeshComponent::StaticClass(),
				*FString::Printf(TEXT("PlateMarks_%d_%d"), Key.X, Key.Y)));
			Tile->SetUsingAbsoluteLocation(true);
			Tile->SetUsingAbsoluteRotation(true);
			Tile->SetUsingAbsoluteScale(true);
			Tile->SetCollisionEnabled(ECollisionEnabled::NoCollision); // presentation only (rule 3)
			Tile->SetCanEverAffectNavigation(false);
			Tile->SetCastShadow(false); // SKID.md 4: "no collision or shadow casting"
			Tile->SetVisibility(bPlateMarksShown);
			Tile->SetCullDistance(static_cast<float>(PlateMarkCullCm));
			Tile->RegisterComponent();
			Tile->SetWorldLocation(ContentionPlates::MarkTileOrigin(Key));
		}
		ContentionPlates::BuildMarkSection(*ByTile.Find(Key), ContentionPlates::MarkTileOrigin(Key), PlateMarkScratch);
		Tile->CreateMeshSection(0, PlateMarkScratch.Vertices, PlateMarkScratch.Triangles, PlateMarkScratch.Normals, TArray<FVector2D>(),
			PlateMarkScratch.Colours, TArray<FProcMeshTangent>(), false);
		Tile->SetMaterial(0, PlateMarkMaterial);
		PlateMarkTileIds.Add(Key, Ids);
		++PlateMarkSectionUpdates;
	}
	const double Seconds = FPlatformTime::Seconds() - Start;
	PlateMarkUploadSeconds += Seconds;
	PlateMarkUploadWorstMs = FMath::Max(PlateMarkUploadWorstMs, Seconds * 1000.0);
	const ContentionPlates::FMarkStats& Ms = LoosePlates.MarkStats();
	UE_LOG(LogContention, Display, TEXT("Ardent plate marks: %d now (%d triangles in %d squares, %.1f KiB), %d made, %d dropped, %d strikes "
		"hidden by fog, %d on no ground; squares rebuilt in %.3f ms"), Marks.Num(), Triangles, PlateMarkTileIds.Num(),
		LoosePlates.MarkBytes() / 1024.0, Ms.Made, Ms.Dropped, Ms.Hidden, Ms.NoGround, Seconds * 1000.0);
}

bool AContentionBattleView::GetVehicleHull(uint32 Soldier, FTransform& OutFrame, FBox& OutHull) const
{
	const FSoldierView* V = Views.IsValidIndex(static_cast<int32>(Soldier)) ? &Views[Soldier] : nullptr;
	if (!V || !V->Vehicle || !V->bPlaced)
	{
		return false;
	}
	OutFrame = V->Vehicle->GetComponentTransform();
	// The hull drawn now (a kit wreck body is turned onto the hull by its own relative rotation), else MakeVehicle's placeholder
	// hull block: a 1 m cube scaled 7.0 x 3.6 x 1.2 at 90 cm up.
	OutHull = V->Hull && V->Hull->GetStaticMesh() ? V->Hull->CalcBounds(V->Hull->GetRelativeTransform()).GetBox()
												  : FBox(FVector(-350.f, -180.f, 30.f), FVector(350.f, 180.f, 150.f));
	return true;
}

bool AContentionBattleView::PlaceBail(FBail& B)
{
	using namespace ContentionUnitArt;
	FTransform Frame;
	FBox Hull;
	if (!GetVehicleHull(B.Vehicle, Frame, Hull))
	{
		return false;
	}
	// Out of one of the wreck's hatches (its kit body's Hatch_N sockets), else the middle of the deck.
	FWreckAnchors Anchors;
	const bool bHatch = WreckAnchors(B.Vehicle, Views[B.Vehicle].bBrewedUp, Anchors) && Anchors.Hatches.Num() > 0;
	const int32 Exits = bHatch ? Anchors.Hatches.Num() : 1;
	const FVector HatchLocal = bHatch ? Frame.InverseTransformPosition(Anchors.Hatches[B.Order % Exits])
									  : FVector(Hull.GetCenter().X, Hull.GetCenter().Y, Hull.Max.Z);
	FVector EdgeLocal, LandLocal;
	BailEdgeLocal(Hull, HatchLocal, EdgeLocal, LandLocal, B.Order / Exits);
	B.Hatch = Frame.TransformPosition(HatchLocal);
	B.Edge = Frame.TransformPosition(EdgeLocal);
	B.Land = Frame.TransformPosition(LandLocal);
	B.Land.Z = GroundAt(ContentionCoords::ToSim(B.Land));
	B.bPlaced = true;
	B.bFromHatch = bHatch;
	return true;
}

ContentionUnitArt::FBailPose AContentionBattleView::BailPoseOf(FSoldierView& V, uint32 S, bool bAlive, float Now)
{
	using namespace ContentionUnitArt;
	// A man who fell getting out lies where he landed (Catch 0: none of the sim's place); held on his view, not in Bails.
	auto Fallen = [](const FVector& At)
	{
		FBailPose Fell;
		Fell.Phase = EBailPhase::Catch;
		Fell.At = At;
		Fell.Catch = 0.f;
		return Fell;
	};
	if (V.bBailFell)
	{
		if (!bAlive)
		{
			return Fallen(V.BailFellAt);
		}
		V.bBailFell = false; // alive again: not the man who fell (a reused slot); drawn as the sim has him
	}
	FBail* B = Bails.Find(S);
	if (!B)
	{
		return FBailPose();
	}
	if (!bAlive)
	{
		// Killed before his turn or on his way out (a crew spawned in the open is often cut down at once): he made it out and
		// fell beside the hull, at his landing point, and lies there; never drawn inside the wreck where the sim has him.
		UE_LOG(LogContention, Display, TEXT("Crew bail-out: soldier %u killed %s, game time %.2f s"), S,
			B->bPlaced ? TEXT("getting out") : TEXT("before his turn"), Now);
		if (!B->bPlaced && !PlaceBail(*B))
		{
			Bails.Remove(S); // the vehicle is not drawn: where the sim has him
			return FBailPose();
		}
		++BailDied;
		V.bBailFell = true;
		V.BailFellAt = B->Land;
		Bails.Remove(S); // B dangles from here
		return Fallen(V.BailFellAt);
	}
	if (!B->bPlaced && Now >= B->Start)
	{
		if (!PlaceBail(*B))
		{
			UE_LOG(LogContention, Display, TEXT("Crew bail-out: soldier %u, vehicle %u not drawn: none"), S, B->Vehicle);
			Bails.Remove(S);
			return FBailPose();
		}
		++BailMenDrawn;
		BailFromHatch += B->bFromHatch ? 1 : 0;
	}
	const FBailPose Pose = B->bPlaced ? BailOutPose(Now - B->Start, B->Hatch, B->Edge, B->Land) : BailOutPose(-1.f, FVector::ZeroVector,
		FVector::ZeroVector, FVector::ZeroVector);
	if (Pose.Phase == EBailPhase::Done)
	{
		Bails.Remove(S);
	}
	return Pose;
}

void AContentionBattleView::UpdateThrownTurret(FSoldierView& V, float Now)
{
	if (!V.Thrown || V.bThrownLanded)
	{
		return;
	}
	if (V.Keel)
	{
		// #1236: Codex's solver, run as far as this frame needs; the top drawn between its 240 Hz poses.
		ContentionKeel::FThrow& K = *V.Keel;
		const double Age = static_cast<double>(Now) - V.ThrownAt;
		KeelScratch.Reset();
		const double Solved = K.Stats().SolverSeconds;
		K.Advance(Age, KeelScratch);
		KeelFrameSeconds += K.Stats().SolverSeconds - Solved; // this frame's, summed over every throw in Tick
		// The Ardent rack rides along: PlaceFittings attaches it to this top ("Fitting->AttachToComponent(Parent, ...)", the parent
		// from FittingParent: ARDENT.md "The rack stays with the turret").
		V.Thrown->SetWorldTransform(K.MeshAt(Age));
		for (const ContentionKeel::FContact& C : KeelScratch)
		{
			KeelContact(V, C, Now);
		}
		if (K.State() != ContentionKeel::FThrow::EState::Flying && Age * ContentionKeel::Hz >= K.EndTick())
		{
			const ContentionKeel::FStats& St = K.Stats();
			const bool bRest = K.State() == ContentionKeel::FThrow::EState::Resting;
			const FVector2f AtM = ContentionCoords::ToSim(V.Thrown->GetComponentLocation());
			UE_LOG(LogContention, Display, TEXT("Keel turret (#1236): %s %s at +%.3f s (tick %d) at (%.1f, %.1f) m; %d contacts of %d "
				"strikes, %lld ticks, %lld ground nodes, %.2f ms in the solver, %.1f KiB, %d replays, game time %.2f s"), *V.UnitId,
				bRest ? TEXT("came to rest") : TEXT("stopped (no ground, or not still by 10 s)"), static_cast<double>(K.EndTick()) / ContentionKeel::Hz,
				K.EndTick(), AtM.X, AtM.Y, St.Contacts, St.Strikes, St.Ticks, St.GroundNodes, St.SolverSeconds * 1000.0, K.Bytes() / 1024.0,
				St.Replays, Now);
			KeelTicks += St.Ticks;
			KeelGroundNodes += St.GroundNodes;
			KeelSolverSeconds += St.SolverSeconds;
			KeelWorstMs = FMath::Max(KeelWorstMs, St.SolverSeconds * 1000.0);
			PeakKeelBytes = FMath::Max(PeakKeelBytes, K.Bytes());
			V.bThrownLanded = true;
			V.Keel.Reset(); // lying still: its pose stays on the component, the solver's memory goes
		}
		return;
	}
	const ContentionUnitArt::FThrownPose P = ContentionUnitArt::ThrownTurretPose(V.Throw, Now - V.ThrownAt, V.ThrowDropCm);
	// The kit piece faces +Y like its body: turned onto the hull (and, Wreck13, to its last bearing) first, then spun by the throw.
	const FQuat Spin = P.Rotation.Quaternion() * V.ThrownStart;
	V.Thrown->SetRelativeLocationAndRotation(V.ThrownFrom + P.OffsetCm, Spin);
	V.bThrownLanded = P.bLanded;
}

bool AContentionBattleView::ThrowOnRing(FSoldierView& V)
{
	using ContentionUnitArt::EWreckSet;
	V.Keel.Reset(); // thrown again (Contention.KeelReplay): the earlier throw is gone
	const FVehicleArt* Art = V.Hull ? VehicleArts.Find(V.UnitId) : nullptr;
	const UStaticMesh* Body = Art ? Art->WreckBodyMesh(V.WreckSet) : nullptr;
	const UStaticMesh* Top = Art ? Art->WreckTopMesh(V.WreckSet) : nullptr;
	if (GKeel == 0 || !V.Thrown || !V.Vehicle || V.WreckSet != EWreckSet::Thrown13 || !Body || !Top)
	{
		return false;
	}
	// Both sockets were checked when the Wreck13 pair was bound; the ring belongs to the meshes it was measured on (KEEL.md: "Use
	// only with the matching Wreck13 top").
	const UStaticMeshSocket* BodySocket = Body->FindSocket(ContentionUnitArt::TurretSocket);
	const UStaticMeshSocket* TopSocket = Top->FindSocket(ContentionUnitArt::TurretSocket);
	if (!BodySocket || !TopSocket || !ContentionKeel::Matches(BodySocket->RelativeLocation, TopSocket->RelativeLocation))
	{
		return false;
	}
	// The battle's launch (TurretThrow, by the sim's brew-up) from the top's place on the mount: its velocity and the old arc's spin,
	// from the hull's frame to the world's.
	const FQuat Hull = V.Vehicle->GetComponentQuat();
	const float FlightS = ContentionUnitArt::TurretFlightS(V.Throw.VelocityCmps.Z, V.ThrowDropCm);
	const FVector Velocity = Hull.RotateVector(V.Throw.VelocityCmps);
	const FVector Spin = Hull.RotateVector(ContentionKeel::Spin(V.Throw.Rest, V.Throw.Turns, FlightS));
	TSharedPtr<ContentionKeel::FThrow> Throw = MakeShared<ContentionKeel::FThrow>();
	const FTransform Mesh = V.Thrown->GetComponentTransform();
	const FVector2f AtM = ContentionCoords::ToSim(Mesh.GetLocation());
	if (!Throw->Release(Mesh, Velocity, Spin, [this](double X, double Y) { return KeelGroundCm(X, Y); }))
	{
		++KeelRefused;
		UE_LOG(LogContention, Warning, TEXT("Keel turret (#1236): %s at (%.1f, %.1f) m refused by the ring's release (launch %s cm/s, "
			"spin %s rad/s, or no ground under it): thrown on the arc"), *V.UnitId, AtM.X, AtM.Y, *Velocity.ToCompactString(),
			*Spin.ToCompactString());
		return false;
	}
	V.Keel = Throw;
	++KeelThrows;
	UE_LOG(LogContention, Display, TEXT("Keel turret (#1236): %s thrown on Codex's ring from (%.1f, %.1f) m, launch (%.0f, %.0f, %.0f) "
		"cm/s, spin (%.2f, %.2f, %.2f) rad/s, game time %.2f s"), *V.UnitId, AtM.X, AtM.Y, Velocity.X, Velocity.Y, Velocity.Z,
		Spin.X, Spin.Y, Spin.Z, V.ThrownAt);
	return true;
}

void AContentionBattleView::KeelContact(FSoldierView& V, const ContentionKeel::FContact& C, float Now)
{
	const float At = V.ThrownAt + static_cast<float>(C.Seconds()); // the contact's own game time
	const FVector2f AtM = ContentionCoords::ToSim(C.Point);
	const simcore::GameplayGrid* Grid = Subsystem ? Subsystem->GetGrid() : nullptr;
	const FString Surface = ContentionVfx::GroundSurfaceAt(Grid, AtM);
	const bool bStale = Now - At > ContentionKeel::StaleS;
	// Fog of war: only a vehicle the player sees makes its turret's contacts seen and heard (SKID.md: "skip hidden events").
	const TCHAR* Made = TEXT("dust and sound");
	if (bStale || !V.bShown)
	{
		Made = bStale ? TEXT("stale: no effects") : TEXT("hidden: no effects");
	}
	else if (Surface.IsEmpty())
	{
		Made = TEXT("sound (no ground for dust)");
	}
	bool bMark = false;
	if (bStale)
	{
		++KeelStale;
	}
	else if (!V.bShown)
	{
		++KeelHidden;
	}
	else
	{
		++KeelShown;
		// From whole centimetres and the tick, not GetTypeHash(FVector): the same seed on every build and platform.
		const uint32 Seed = HashCombine(HashCombine(GetTypeHash(FMath::RoundToInt32(C.Point.X)), GetTypeHash(FMath::RoundToInt32(C.Point.Y))),
			HashCombine(GetTypeHash(FMath::RoundToInt32(C.Point.Z)), GetTypeHash(C.Tick)));
		if (Vfx && !Surface.IsEmpty())
		{
			Vfx->GroundContact(Surface, FMath::Lerp(ContentionKeel::DustMinM, ContentionKeel::DustMaxM, static_cast<float>(C.Force())),
				C.Point, At, Seed);
		}
		if (Audio)
		{
			Audio->GroundContact(AtM, static_cast<float>(C.Gain()), At, Seed);
		}
		// The mark, through the plates' pool (#1229): with the vehicle's plate history, Contention.PlateMarks and Codex's material.
		if (V.Plates && GPlateMarks && EnsurePlateMarkMaterial())
		{
			const uint64 Lifetime = V.Plates->Lifetime();
			const auto Ground = [this](double X, double Y) { return MarkGroundAt(X, Y); };
			const auto Height = [this](double X, double Y) { return MarkHeightAt(X, Y); };
			const auto Seen = [Lifetime](uint64 L) { return L == Lifetime; }; // shown: checked above
			const ContentionPlates::FMarkInput Marks{Ground, Height, Seen};
			bMark = LoosePlates.MarkTurret(Lifetime, Seed, C.Seconds(), C.Point, C.Normal, C.Incoming, C.Impulse, Marks);
			KeelMarks += bMark ? 1 : 0;
		}
	}
	UE_LOG(LogContention, Display, TEXT("Keel turret (#1236): %s contact at +%.3f s (tick %d), impulse %.0f, force %.2f, at (%.1f, %.1f) m "
		"on %s; %s%s; game time %.2f s"), *V.UnitId, C.Seconds(), C.Tick, C.Impulse, C.Force(), AtM.X, AtM.Y,
		Surface.IsEmpty() ? TEXT("no ground") : *Surface, Made, bMark ? TEXT(", marked") : TEXT(""), Now);
}

double AContentionBattleView::KeelGroundCm(double X, double Y) const
{
	return MarkHeightAt(X, Y);
}

ContentionPlates::FMarkGround AContentionBattleView::MarkGroundAt(double X, double Y) const
{
	const simcore::GameplayGrid* Grid = Subsystem ? Subsystem->GetGrid() : nullptr;
	const AContentionMapView* MapView = Subsystem ? Subsystem->GetMapView() : nullptr;
	const FVector2f AtM = ContentionCoords::ToSim(FVector(X, Y, 0.0));
	return ContentionPlates::FMarkGround{ContentionPlates::GroundUnder(Grid, AtM),
		MapView ? static_cast<double>(MapView->GroundWetness(AtM.X, AtM.Y)) : 0.0};
}

double AContentionBattleView::MarkHeightAt(double X, double Y) const
{
	const simcore::GameplayGrid* Grid = Subsystem ? Subsystem->GetGrid() : nullptr;
	const FVector2f AtM = ContentionCoords::ToSim(FVector(X, Y, 0.0));
	const simcore::CellXY C = simcore::cellOf({AtM.X, AtM.Y});
	return Grid && !Grid->inBounds(C.x, C.y) ? std::numeric_limits<double>::quiet_NaN() : static_cast<double>(GroundAt(AtM));
}

bool AContentionBattleView::EnsurePlateMarkMaterial()
{
	if (!bPlateMarkMaterialTried)
	{
		bPlateMarkMaterialTried = true;
		PlateMarkMaterial = LoadObject<UMaterialInterface>(nullptr, ContentionPlates::MarkMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
		UE_LOG(LogContention, Display, TEXT("Ardent plate marks (#1229): %s"), PlateMarkMaterial
			? TEXT("on (Codex's M_PlateScuff)") : TEXT("none: M_PlateScuff is not built (tools/unreal/setup_plate_marks.py)"));
	}
	return PlateMarkMaterial != nullptr;
}

void AContentionBattleView::LayWreckScorch(FSoldierView& V, const FVehicleArt& Art, uint32 Seed)
{
	using namespace ContentionUnitArt;
	if (!bWreckScorchTried)
	{
		bWreckScorchTried = true;
		WreckScorchMaterial = LoadObject<UMaterialInterface>(nullptr, WreckScorchMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (WreckScorchMaterial)
		{
			Loaded.Add(WreckScorchMaterial);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("Battle view: no %s (run tools/unreal/build_vfx.py --scorch-only): kit wrecks have no ground scorch"),
				WreckScorchMaterialPath);
		}
	}
	// The footprint: the body without its turret where the kit has one (the burnt body's gun would stretch the burn forward),
	// so a vehicle's scorch is the same size whether it brewed up or was knocked out. Wreck13 (#907 step 3): its turret_off
	// body, else the body drawn (Wreck13 bodies have no gun: the top is separate).
	using ContentionUnitArt::EWreckSet;
	const bool b13 = ContentionUnitArt::Wreck13PairOf(V.WreckSet).IsSet();
	const UStaticMesh* Thrown13 = Art.WreckBodyMesh(EWreckSet::Thrown13);
	const UStaticMesh* Footprint = b13 ? ((Art.Wreck13Pairs & ContentionUnitArt::Wreck13Bit(ContentionUnitArt::EWreck13Pair::Thrown)) && Thrown13
												 ? Thrown13
												 : Art.WreckBodyMesh(V.WreckSet))
		: Art.WreckTurretOff ? Art.WreckTurretOff
							 : Art.WreckBurnt;
	if (!WreckScorchMaterial || !Footprint)
	{
		return;
	}
	const FBoxSphereBounds Bounds = Footprint->GetBounds();
	const FWreckScorch S = WreckScorch(Bounds.Origin, Bounds.BoxExtent, Seed);
	// Owned by this actor and attached under V.Vehicle (yaw only), like the thrown turret: BuildLookDev destroys every component
	// under a look-dev V.Vehicle before rebuilding; a battle view lives as long as the actor (CreateViews only adds).
	UDecalComponent* D = NewObject<UDecalComponent>(this);
	D->SetDecalMaterial(WreckScorchMaterial);
	const FWreckScorchDecal Box = WreckScorchDecal(S); // pitched down, the burn's length along the hull
	D->DecalSize = Box.Size;
	D->SortOrder = 1 + WreckScorchesLaid++; // over the blast scorches (0); the later wreck's over the earlier one's
	D->FadeScreenSize = 0.f; // the point is the read at 150 m: never faded out by distance
	D->SetupAttachment(V.Vehicle);
	D->SetRelativeLocationAndRotation(Box.Location, Box.Rotation);
	D->SetVisibility(GWreckScorch);
	D->RegisterComponent();
	V.Scorch = D;
	// The wreck and its pieces stand inside the box: the burn is on the ground, not projected down their sides.
	for (UPrimitiveComponent* P : {static_cast<UPrimitiveComponent*>(V.Hull), Cast<UPrimitiveComponent>(V.Turret),
			 static_cast<UPrimitiveComponent*>(V.Thrown), static_cast<UPrimitiveComponent*>(V.Seated)})
	{
		if (P)
		{
			P->SetReceivesDecals(false);
		}
	}
	// The drawn ground under its centre against the box (it must lie inside it), for the log.
	const FVector At = D->GetComponentLocation();
	UE_LOG(LogContention, Display, TEXT("Battle view: wreck scorch under %s, %.1f x %.1f m, yaw %.0f, sort %d, ground %+.0f cm from the box's centre"),
		*V.UnitId, S.HalfLongCm / 50.f, S.HalfWideCm / 50.f, S.YawDeg, D->SortOrder,
		GroundAt(ContentionCoords::ToSim(At)) - static_cast<float>(At.Z));
}

void AContentionBattleView::Wreck(FSoldierView& V, uint32 Seed, float Now)
{
	using ContentionUnitArt::EWreckSet;
	V.Pose = EPose::Dead;
	V.WreckedAt = Now; // the plates' char starts (#1187)
	V.Wreck = ContentionUnitArt::WreckPose(Seed);
	const FVehicleArt* Art = V.Hull ? VehicleArts.Find(V.UnitId) : nullptr;
	// The set for the sim's fate (#907 steps 2-3): read once, so Contention.WreckKit changes only wrecks to come.
	V.WreckSet = Art && GWreckKit > 0 ? Art->WreckSet(V.bBrewedUp, V.bImmobilisedWreck) : EWreckSet::Hull;
	SetVehicleLook(V, ContentionUnitArt::EVehicleLook::Wreck);
	UStaticMesh* Body = Art ? Art->WreckBodyMesh(V.WreckSet) : nullptr;
	UStaticMesh* Top = Art ? Art->WreckTopMesh(V.WreckSet) : nullptr;
	// The body, or the split-door carrier cut from it (#907 step 4: the same Turret, Fire, Smoke and Hatch_N sockets).
	const bool bBodyDrawn = Body && (V.Hull->GetStaticMesh() == Body
		|| V.Hull->GetStaticMesh() == DoorCarrierFor(V, *Art, ContentionUnitArt::EVehicleLook::Wreck));
	// The turret's last bearing off the hull's heading: a Wreck13 top keeps it, seated or at the throw's start (WRECK_KIT.md).
	const float RelYaw = FRotator::NormalizeAxis(V.TurretYaw - V.Yaw);
	if (bBodyDrawn && Top && !V.Seated && (V.WreckSet == EWreckSet::Burnt13 || V.WreckSet == EWreckSet::Disabled13))
	{
		// Seated on the body's Turret socket (its origin is on the ring), turned once to the last bearing. Under the hull, so it
		// keeps the kit yaw and any slump of the disabled body; owned by this actor like the hull (BuildLookDev destroys every
		// component under a look-dev V.Vehicle, children's children included).
		UStaticMeshComponent* Seated = NewObject<UStaticMeshComponent>(this);
		Seated->SetStaticMesh(Top);
		Seated->SetCollisionEnabled(ECollisionEnabled::NoCollision); // presentation only (rule 3)
		Seated->SetupAttachment(V.Hull, ContentionUnitArt::TurretSocket);
		Seated->SetRelativeRotation(FRotator(0.f, RelYaw, 0.f));
		Seated->RegisterComponent();
		V.Seated = Seated;
	}
	// A brew-up with a turret_off body (#907 steps 2-3): the cook-off throws the turret, from its place on the body.
	if (bBodyDrawn && Top && !V.Thrown && (V.WreckSet == EWreckSet::Thrown13 || V.WreckSet == EWreckSet::KitThrown))
	{
		// Owned by this actor and attached under V.Vehicle like the hull and turret: a battle view lives as long as the actor
		// (CreateViews only adds), and BuildLookDev destroys every component under a look-dev V.Vehicle before rebuilding.
		UStaticMeshComponent* Thrown = NewObject<UStaticMeshComponent>(this);
		Thrown->SetStaticMesh(Top);
		Thrown->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Thrown->SetupAttachment(V.Vehicle);
		Thrown->RegisterComponent();
		V.Thrown = Thrown;
		V.Throw = ContentionUnitArt::TurretThrow(Seed);
		V.ThrownAt = Now;
		if (V.WreckSet == EWreckSet::Thrown13)
		{
			// Its Turret socket laid on the body's at the last bearing (both sockets checked when the pair was bound).
			V.ThrownStart = ContentionUnitArt::Wreck13TopRotation(RelYaw);
			V.ThrownFrom = ContentionUnitArt::Wreck13ThrowStart(
				ContentionUnitArt::KitToHull(Body->FindSocket(ContentionUnitArt::TurretSocket)->RelativeLocation),
				Top->FindSocket(ContentionUnitArt::TurretSocket)->RelativeLocation, V.ThrownStart);
		}
		else
		{
			// The step-2 kit: its centre on the committed mount, unturned (that kit's turret is drawn forward).
			V.ThrownStart = FRotator(0.f, ContentionUnitArt::WreckKitYawDeg, 0.f).Quaternion();
			V.ThrownFrom = ContentionUnitArt::KitToHull(Art->TurretMount);
		}
		V.bThrownLanded = false;
		// It rests with its centre half its height above the ground: the drop from the mount, corrected once for the ground's
		// height where it lands (the vehicle's origin is on the ground under it).
		const float HalfCm = static_cast<float>(Top->GetBounds().BoxExtent.Z);
		V.ThrowDropCm = FMath::Max(0.f, static_cast<float>(V.ThrownFrom.Z) - HalfCm);
		const FVector Landing = V.Vehicle->GetComponentTransform().TransformPosition(
			V.ThrownFrom + ContentionUnitArt::ThrownTurretPose(V.Throw, 1e4f, V.ThrowDropCm).OffsetCm);
		const float Rise = GroundAt(ContentionCoords::ToSim(Landing)) - static_cast<float>(V.Vehicle->GetComponentLocation().Z);
		V.ThrowDropCm = FMath::Max(0.f, V.ThrowDropCm - Rise);
		UpdateThrownTurret(V, Now); // on the mount
	}
	PlaceFittings(V); // on the seated or thrown top made above (#1175)
	// The ground scorch (#1041), under a kit body only: the older Hull_Wreck carries its own residue quad.
	if (bBodyDrawn && !V.Scorch)
	{
		LayWreckScorch(V, *Art, Seed);
	}
	if (V.Turret)
	{
		V.Turret->SetRelativeLocation(FVector(0, 0, V.Wreck.LiftCm));
	}
	for (UMaterialInstanceDynamic* MID : V.Paint)
	{
		if (V.bModelPaint)
		{
			MID->SetScalarParameterValue(ContentionUnitArt::VehicleBurntParam, 1.f); // M_Vehicle: burnt out
			MID->SetScalarParameterValue(ContentionUnitArt::VehicleGunPitchParam, V.Wreck.GunPitch);
		}
		else
		{
			MID->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.02f, 0.02f, 0.02f));
		}
	}
}

FVector2f ContentionImpacts::CoverImpactPoint(const simcore::GameplayGrid* Grid, const simcore::CombatRules& Rules,
	FVector2f Shooter, FVector2f Target)
{
	const FVector2f Line = Shooter - Target;
	const float Length = Line.Size();
	const FVector2f Short = Length > ShortOfTargetMetres ? Target + Line * (ShortOfTargetMetres / Length) : Target;
	const simcore::CellXY At = simcore::cellOf({Target.X, Target.Y});
	const simcore::CellXY From = simcore::cellOf({Shooter.X, Shooter.Y});
	const simcore::CoverClass Stopper = simcore::coverAgainst(Grid, Rules, At, From, true).cover;
	TOptional<simcore::CellXY> Found;
	auto Consider = [&](simcore::CellXY C) {
		const simcore::Feature F = simcore::featureOfCell(Grid, C);
		if (F != simcore::Feature::None && Rules.featureSight(F).cover == Stopper)
		{
			Found = C;
		}
		return !Found.IsSet();
	};
	if (Grid && Stopper != simcore::CoverClass::None && Consider(At))
	{
		simcore::walkRay(At, From, [&](simcore::CellXY C) {
			return simcore::chebyshev(C, At) <= Rules.coverReachCells && Consider(C);
		});
	}
	if (!Found.IsSet() || Length <= UE_KINDA_SMALL_NUMBER)
	{
		return Short;
	}
	// The face the round strikes: where the shot's line, coming from the shooter, enters that cell. The sim's walk runs
	// cell centre to cell centre, so the men's own line can just miss the cell's corner: then the point on the line
	// nearest the cell's centre.
	const simcore::Vec2 C = simcore::GameplayGrid::cellCentre(static_cast<uint32>(Found->x), static_cast<uint32>(Found->y));
	const FVector2D Centre(C.x, C.y); // a feature cell, so inside the grid
	const double Half = static_cast<double>(simcore::kCellSizeM) * 0.5;
	double Enter = 0.0;
	double Leave = 0.0;
	if (ContentionHud::ClipSegment(FVector2D(Shooter), FVector2D(Target), FBox2D(Centre - Half, Centre + Half), Enter, Leave))
	{
		return Shooter + (Target - Shooter) * static_cast<float>(Enter);
	}
	const float T = FMath::Clamp(FVector2f::DotProduct(FVector2f(Centre) - Target, Line) / (Length * Length), 0.f, 1.f);
	return Target + Line * T;
}

TSet<int32> ContentionImpacts::StoppedShots(TConstArrayView<simcore::CombatEvent> Events)
{
	TSet<int32> Stopped;
	for (int32 I = 0; I < Events.Num(); ++I)
	{
		if (Events[I].type != simcore::CombatEventType::CoverHit)
		{
			continue;
		}
		for (int32 J = I - 1; J >= 0; --J)
		{
			if (Events[J].type == simcore::CombatEventType::Shot && Events[J].shooter == Events[I].shooter
				&& Events[J].target == Events[I].target && !Stopped.Contains(J))
			{
				Stopped.Add(J);
				break;
			}
		}
	}
	return Stopped;
}

void AContentionBattleView::PresentBuildingDamaged(uint32 Building, int32 State, float Now)
{
	const simcore::LoadedMap* Map = Subsystem->GetMap();
	if (!Vfx || !Map || Building >= Map->buildings.size())
	{
		return;
	}
	const std::vector<simcore::MapPoint>& Poly = Map->buildings[Building].polygon;
	TArray<FVector2f> Polygon;
	Polygon.Reserve(static_cast<int32>(Poly.size()));
	FVector2f Centre(0.f);
	for (const simcore::MapPoint& P : Poly)
	{
		Polygon.Add(FVector2f(static_cast<float>(P.x), static_cast<float>(P.y)));
		Centre += Polygon.Last();
	}
	Centre /= static_cast<float>(FMath::Max(1, Polygon.Num()));
	float RadiusM = 0.f;
	for (const FVector2f& P : Polygon)
	{
		RadiusM = FMath::Max(RadiusM, FVector2f::Distance(Centre, P));
	}
	const AContentionMapView* MapView = Subsystem->GetMapView();
	const float GroundM = MapView ? MapView->DrawnGroundM(Centre.X, Centre.Y) : 0.f;
	TArray<FLinearColor> Dust; // #713: the skin's and the structure's dust (construction.md 7.3)
	if (MapView)
	{
		MapView->GetCollapseDust(static_cast<int32>(Building), Dust);
	}
	// #1227: the walls that failed, from the sim's faces (the fallen half, the holed faces, the face hit most), and the rolls of
	// dust along them, each on the drawn ground just outside its wall.
	const int32 Faces = ContentionCollapseDust::FaceCount(Polygon);
	const simcore::World* Sim = Subsystem->GetSim();
	TArray<uint8> Holed;
	TArray<int32> Points;
	uint8 FallenHalf = ContentionBuildingModel::HalfNone;
	if (Sim && Building < Sim->buildingCount() && static_cast<int32>(Sim->buildingFaceCount(Building)) == Faces)
	{
		for (int32 F = 0; F < Faces; ++F)
		{
			Holed.Add(Sim->buildingFaceHoled(Building, static_cast<uint32>(F)) ? 1 : 0);
			Points.Add(Sim->buildingFacePoints(Building, static_cast<uint32>(F)));
		}
		FallenHalf = Sim->buildingFallenHalf(Building);
	}
	if (MapView)
	{
		FallenHalf = MapView->FallenHalfOf(static_cast<int32>(Building)); // the sim's, or the look-dev half of a forced state
	}
	TArray<ContentionCollapseDust::FSpan> Spans;
	ContentionCollapseDust::FailedSpans(Polygon, State, FallenHalf, Holed, Points, Spans);
	TArray<ContentionCollapseDust::FRollSite> Sites;
	const int32 MaxSites = ContentionCollapseDust::MaxSitesByState[FMath::Clamp(State, 0, 4)];
	const float StepM = ContentionCollapseDust::LayRolls(Spans, ContentionCollapseDust::SpacingM, MaxSites, Sites);
	TArray<ContentionCollapseDust::FRoll> Rolls;
	Rolls.Reserve(Sites.Num());
	for (const ContentionCollapseDust::FRollSite& Site : Sites)
	{
		Rolls.Add(ContentionCollapseDust::MakeRoll(Site, StepM, MapView ? MapView->DrawnGroundM(Site.AtM.X, Site.AtM.Y) : GroundM));
	}
	const int32 Laid = Vfx->BuildingDamaged(ContentionCoords::ToWorld(Centre.X, Centre.Y, GroundM * ContentionCoords::CmPerMetre), RadiusM,
		State, Now, HashCombine(Building, static_cast<uint32>(State)), Dust, Rolls);
	FString SpanFaces;
	for (const ContentionCollapseDust::FSpan& S : Spans)
	{
		SpanFaces += FString::Printf(TEXT("%s%d:%.1fm"), SpanFaces.IsEmpty() ? TEXT("") : TEXT(" "), S.Face, S.LengthM());
	}
	const TCHAR* HalfName = TEXT("none");
	if (FallenHalf == ContentionBuildingModel::HalfLow)
	{
		HalfName = TEXT("low");
	}
	else if (FallenHalf == ContentionBuildingModel::HalfHigh)
	{
		HalfName = TEXT("high");
	}
	const IConsoleVariable* Mode = IConsoleManager::Get().FindConsoleVariable(TEXT("Contention.CollapseDust"));
	UE_LOG(LogContention, Display,
		TEXT("Collapse dust: building %s state %d (fallen half %s): %d spans emitted on %d faces [face:length %s], %d roll sites %.2f m "
			 "apart, %d dust particles laid (Contention.CollapseDust %d: 1, 2 or 3 the rolls, 0 the old ring's puffs)"),
		UTF8_TO_TCHAR(Map->buildings[Building].id.c_str()), State, HalfName, Spans.Num(), Faces, *SpanFaces,
		Sites.Num(), StepM, Laid, Mode ? Mode->GetInt() : -1);
}

void AContentionBattleView::NoteBlasts()
{
	// #1345: men near a blast that did not kill them flinch and drop when it goes off. Posture only: the sim suppresses them itself.
	const simcore::World* Sim = Subsystem->GetSim();
	for (const UContentionVfxComponent::FBlastAt& B : Vfx->TakeBlasts())
	{
		const simcore::HeWeaponRule* He = Sim->heRule(B.Weapon);
		if (!He)
		{
			continue;
		}
		const float ReachM = static_cast<float>(He->outerM) * BlastDownOuterX;
		for (int32 I = 0; I < Views.Num() && I < static_cast<int32>(Sim->soldierCount()); ++I)
		{
			FSoldierView& V = Views[I];
			if (!V.Body || !Sim->soldierAlive(I))
			{
				continue;
			}
			const float DistM = FVector2f::Distance(DrawnSimAt(I), B.AtM);
			if (DistM <= static_cast<float>(He->innerM))
			{
				// Alive this close: off his feet too.
				V.HitFrom = ContentionCoords::ToWorld(B.AtM, GroundAt(B.AtM));
				V.bHitFromSet = true;
				V.BlastInnerM = static_cast<float>(He->innerM);
				V.BlastHitAt = B.Time;
				V.bBlastKnock = true;
			}
			if (DistM <= ReachM)
			{
				V.BlastFrom = B.Time;
				V.BlastUntil = B.Time + BlastDownSeconds;
			}
		}
	}
}

void AContentionBattleView::DrawEvents(float Now)
{
	const simcore::World* Sim = Subsystem->GetSim();
	const simcore::DataTables* Data = Subsystem->GetData();
	TArray<bool> ShooterSeen;
	TArray<simcore::Tick> Ticks;
	const TArray<simcore::CombatEvent> Events = Subsystem->ConsumeEvents(&ShooterSeen, &Ticks);
	// The combat effects (#223) read one step at a time: a Shot is paired with its outcome inside its own step.
	for (int32 First = 0; First < Events.Num() && Ticks.Num() == Events.Num();)
	{
		int32 Last = First;
		while (Last + 1 < Events.Num() && Ticks[Last + 1] == Ticks[First])
		{
			++Last;
		}
		const int32 Count = Last - First + 1;
		TMap<uint32, float> DeathDelay;
		TMap<uint32, float> TrackDelay;
		Vfx->PresentStep(TConstArrayView<simcore::CombatEvent>(Events.GetData() + First, Count),
			ShooterSeen.Num() == Events.Num() ? TConstArrayView<bool>(ShooterSeen.GetData() + First, Count) : TConstArrayView<bool>(),
			static_cast<uint32>(Ticks[First]), Now, DeathDelay, TrackDelay);
		// TrackDelay is empty when the effects are not loaded (PresentStep returns at once): the track then comes off at once.
		NoteTrackOff(TConstArrayView<simcore::CombatEvent>(Events.GetData() + First, Count), TrackDelay, Now);
		Audio->PresentStep(TConstArrayView<simcore::CombatEvent>(Events.GetData() + First, Count),
			ShooterSeen.Num() == Events.Num() ? TConstArrayView<bool>(ShooterSeen.GetData() + First, Count) : TConstArrayView<bool>(),
			static_cast<uint32>(Ticks[First]), Now);
		for (const TPair<uint32, float>& D : DeathDelay)
		{
			if (Views.IsValidIndex(static_cast<int32>(D.Key)))
			{
				Views[D.Key].DieAt = Now + D.Value;
			}
		}
		First = Last + 1;
	}
	NoteBlasts();
	DestructionFx->Present(Events, Now); // the cosmetic layer of destruction (#616): dust, debris, chips, sections, fire, shake
	// A vehicle's death fate (#907 step 2): a brew-up throws its turret when its death plays (UpdateSoldier, after this).
	// The sim pushes VehicleDamaged in the step that zeroes the hp (World::applyDamage); the subsystem steps between view
	// ticks and buffers every event, and Tick consumes them all here before any UpdateSoldier reads the death. So the fate
	// is always known before Wreck runs: the ensure is that order's guard.
	for (const simcore::CombatEvent& E : Events)
	{
		if (E.type == simcore::CombatEventType::VehicleDamaged && E.outcome == simcore::VehicleOutcome::BrewedUp
			&& Views.IsValidIndex(static_cast<int32>(E.target)))
		{
			FSoldierView& V = Views[E.target];
			ensureMsgf(V.Pose != EPose::Dead, TEXT("vehicle %u wrecked before its brew-up arrived"), E.target);
			V.bBrewedUp = true;
		}
	}
	// Crew bail-out (#907 step 5, vehicles.md 8.6): the sim spawned the survivors as a new squad on the hull centre. Each man is
	// drawn climbing out of a hatch once the vehicle's death has played (its DieAt, set above from this step's death delays), one
	// after another; until his turn he is inside, not drawn. A crew of none (all lost) draws nothing.
	for (const simcore::CombatEvent& E : Events)
	{
		if (E.type != simcore::CombatEventType::CrewBailed || E.squad >= Sim->squads().size()
			|| !Views.IsValidIndex(static_cast<int32>(E.target)) || !Views[E.target].Vehicle)
		{
			continue;
		}
		const float Out = FMath::Max(Now, Views[E.target].DieAt) + ContentionUnitArt::BailFirstSeconds;
		int32 Order = 0;
		for (const uint32 M : Sim->squads()[E.squad].members)
		{
			FBail& B = Bails.Add(M);
			B.Vehicle = E.target;
			B.Start = Out + ContentionUnitArt::BailGapSeconds * static_cast<float>(Order);
			B.Order = Order++;
		}
		++BailOutsDrawn;
		UE_LOG(LogContention, Display, TEXT("Crew bail-out drawn: vehicle %u, crew of %d from game time %.2f s"), E.target, Order, Out);
	}
	// Buildings reaching a damage state (#297): the dust over the footprint where AContentionMapView swaps the model.
	for (const simcore::CombatEvent& E : Events)
	{
		if (E.type == simcore::CombatEventType::BuildingDamaged)
		{
			PresentBuildingDamaged(E.building, E.buildingState, Now);
		}
		else if (E.type == simcore::CombatEventType::RoundLaunched)
		{
			// The tube recoils (#812) and the crew at it ducks away from the blast.
			for (FTubeView& T : Tubes)
			{
				if (T.Squad != E.squad)
				{
					continue;
				}
				T.LaunchedAt = Now;
				++LaunchesDrawn;
				for (const uint32 M : Sim->squads()[E.squad].members)
				{
					if (Views.IsValidIndex(static_cast<int32>(M)) && Views[M].bCrewWanted && Views[M].CrewWeight >= 1.f)
					{
						Views[M].HitUntil = Now + ContentionMortar::CrewDuckSeconds;
					}
				}
			}
		}
	}
	// Launch warnings (#388): an own vehicle the sim warned is marked until its missile arrives. The arrival tick is the
	// missile's impact tick in World::missiles(); a missile already resolved (several steps in one frame) needs no mark.
	MissileWarnings.RemoveAll([&](const FMissileWarning& W) { return W.ImpactTick <= Sim->tick(); });
	for (const simcore::CombatEvent& E : Events)
	{
		if (E.type != simcore::CombatEventType::MissileWarning || E.target >= Sim->soldierCount()
			|| Sim->soldierOwner(E.target) != UContentionSimSubsystem::GetLocalPlayer())
		{
			continue;
		}
		for (const simcore::MissileInFlight& M : Sim->missiles())
		{
			// The first of this salvo not yet marked: a second missile at the same target gets its own impact tick.
			const bool bMarked = MissileWarnings.ContainsByPredicate(
				[&](const FMissileWarning& W) { return W.Target == M.target && W.ImpactTick == M.impactTick; });
			if (M.shooter == E.shooter && M.target == E.target && M.weapon == E.weapon && !bMarked)
			{
				MissileWarnings.Add({E.target, M.impactTick});
				UE_LOG(LogContention, Display, TEXT("Missile warning: own vehicle soldier %u, missile arrives at tick %u"), E.target, M.impactTick);
				break;
			}
		}
	}
	// A round its target's cover stopped: the Shot's tracer ends on the cover.
	const TSet<int32> Stopped = ContentionImpacts::StoppedShots(Events);
	for (int32 EventIndex = 0; EventIndex < Events.Num(); ++EventIndex)
	{
		const simcore::CombatEvent& E = Events[EventIndex];
		if (!Views.IsValidIndex(static_cast<int32>(E.shooter)) || !Views.IsValidIndex(static_cast<int32>(E.target))
			|| E.weapon >= Data->weapons.size())
		{
			continue;
		}
		const FVector2f A = DrawnSimAt(E.shooter); // a man inside shoots from, and is hit at, his window (#228)
		const FVector2f B = DrawnSimAt(E.target);
		const FSoldierView& From = Views[E.shooter];
		const FSoldierView& To = Views[E.target];
		const bool Heavy = Data->weapons[E.weapon].kind == simcore::WeaponKind::Cannon
			|| Data->weapons[E.weapon].kind == simcore::WeaponKind::Atgm;
		FVector Muzzle =
			ContentionCoords::ToWorld(A.X, A.Y, From.GroundZ + From.LiftCm + (From.Vehicle ? 210.f : GetSoldierMuzzleCm(E.shooter)));
		if (!From.Vehicle)
		{
			GetCrewMuzzle(E.shooter, Muzzle); // a crew weapon in action fires from its own muzzle (#1031)
		}
		FVector Impact = ContentionCoords::ToWorld(B.X, B.Y, To.GroundZ + To.LiftCm + (To.Vehicle ? 120.f : GetSoldierChestCm(E.target)));
		const bool bOnCover = (E.type == simcore::CombatEventType::CoverHit || Stopped.Contains(EventIndex))
			&& Data->combat.has_value();
		if (bOnCover)
		{
			// Chest-high on the cover, at the ground height between the target and the shooter.
			const FVector2f P = ContentionImpacts::CoverImpactPoint(Sim->grid(), *Data->combat,
				A, B);
			const float Along = (B - A).Size();
			const float T = Along > 0.f ? 1.f - FVector2f(B.X - P.X, B.Y - P.Y).Size() / Along : 1.f;
			Impact = ContentionCoords::ToWorld(P.X, P.Y, FMath::Lerp(From.GroundZ + From.LiftCm, To.GroundZ + To.LiftCm, T) + 100.f);
		}
		// Debug lines and markers are an overlay (`Contention.Overlay shots`), off by default: the game view stays clean
		// until real tracers and impact effects land (#223).
		const bool bDebugShots = ContentionOverlay::IsOn(ContentionOverlay::Shots);
		if (E.type == simcore::CombatEventType::Shot)
		{
			// A shooter the player cannot see (hud.md 8.3): only the last stretch before the target, so the player sees
			// where fire comes from, not who fires it. TracerClipMetres <= 0 (an unusable HUD config) draws none of it.
			FVector Start = Muzzle;
			// Decided at the step that fired it (the subsystem), not now: the shooter may have died or gone out of sight.
			const bool bShooterShown =
				!ContentionFog::IsFogOn() || (ShooterSeen.IsValidIndex(EventIndex) && ShooterSeen[EventIndex]);
			if (!bShooterShown)
			{
				const float Clip = FMath::Max(0.f, GetDefault<UContentionHudSettings>()->TracerClipMetres);
				const FVector2f From2 = ContentionCoords::ToSim(Muzzle);
				const FVector2f To2 = ContentionCoords::ToSim(Impact);
				const FVector2f S2 = ContentionFog::TracerStart(From2, To2, false, Clip);
				const float Along = FVector2f::Distance(From2, To2);
				const float T = Along > 0.f ? FVector2f::Distance(From2, S2) / Along : 1.f;
				Start = FMath::Lerp(Muzzle, Impact, T);
				++TracersClipped;
			}
			if (bDebugShots && !Start.Equals(Impact, 1.f))
			{
				DrawDebugLine(GetWorld(), Start, Impact, Heavy ? FColor(255, 190, 90) : FColor(255, 230, 160), false,
					Heavy ? 0.12f : 0.05f, 0, Heavy ? 6.f : 1.5f);
			}
			RecentShots.Add({Now, Impact}); // the receiving end: shots span hundreds of metres of empty ground
			++TracersDrawn; // counted with the overlay off too: the run summary tallies shots presented
			FSoldierView& Shooter = Views[E.shooter];
			if (Shooter.Body && Sim->soldierAlive(E.shooter))
			{
				// His stance's firing clip (recoil) for a while: UpdateSoldier picks it (#378).
				Shooter.FireUntil = Now + ContentionUnitArt::FireHoldSeconds;
			}
		}
		else if (E.type == simcore::CombatEventType::Hit)
		{
			// A man hit and still alive flinches (#378); one killed falls when the round arrives (DieAt) instead.
			FSoldierView& Target = Views[E.target];
			if (Target.Body && Sim->soldierAlive(E.target))
			{
				Target.bHitAgain |= Now < Target.HitUntil;
				Target.HitUntil = Now + ContentionUnitArt::HitHoldSeconds;
			}
			// Which way he falls if this round killed him (#818): away from the shooter, thrown by a heavy round.
			if (Views.IsValidIndex(static_cast<int32>(E.shooter)))
			{
				Target.HitFrom = Views[E.shooter].Location;
				Target.bHitFromSet = Views[E.shooter].bPlaced;
			}
			Target.bHeavyHit = Heavy;
			Target.BlastInnerM = 0.f;
			Target.bBlastKnock = false;
			// When it goes off, not when the sim ruled the Hit: a direct round is still in flight then. This frame's PresentStep and
			// NoteBlasts, both above, have set DieAt (a man it downed) and BlastFrom (a man it left alive) to the arrival; an older one is past.
			Target.BlastHitAt = FMath::Max3(Now, Target.DieAt, Target.BlastFrom);
			// #1345: caught by an HE blast (the Impact of the same shooter and weapon in the same tick, the nearest to him): he is
			// thrown from where it went off, not from the tube. A grenade in a room throws nobody out of it.
			float NearestM = TNumericLimits<float>::Max();
			const int32 Bursts = Sim->heRule(E.weapon) ? Events.Num() : 0; // a bullet's hit looks for none
			for (int32 J = 0; J < Bursts; ++J)
			{
				const simcore::CombatEvent& Burst = Events[J];
				if (Burst.type != simcore::CombatEventType::Impact || Burst.shooter != E.shooter || Burst.weapon != E.weapon
					|| !Ticks.IsValidIndex(J) || !Ticks.IsValidIndex(EventIndex) || Ticks[J] != Ticks[EventIndex] || Burst.interior)
				{
					continue;
				}
				const simcore::HeWeaponRule* He = Sim->heRule(Burst.weapon);
				const FVector2f BlastAt(Burst.at.x, Burst.at.y);
				const float M = FVector2f::Distance(DrawnSimAt(E.target), BlastAt);
				if (He && M < NearestM)
				{
					NearestM = M;
					Target.HitFrom = ContentionCoords::ToWorld(BlastAt, GroundAt(BlastAt));
					Target.bHitFromSet = true;
					Target.BlastInnerM = static_cast<float>(He->innerM);
					Target.bBlastKnock = true;
				}
			}
			if (Heavy && bDebugShots)
			{
				DrawDebugSphere(GetWorld(), Impact, 180.f, 12, FColor(255, 140, 40), false, 0.25f, 0, 4.f);
			}
		}
		else if (E.type == simcore::CombatEventType::CoverHit)
		{
			// Placeholder dust and sparks on the cover (#125); no hit reaction on the soldier.
			if (bDebugShots)
			{
				DrawDebugSphere(GetWorld(), Impact, Heavy ? 120.f : 35.f, 8, FColor(200, 180, 140), false, 0.3f, 0, 2.f);
				DrawDebugPoint(GetWorld(), Impact, Heavy ? 14.f : 8.f, FColor(255, 220, 120), false, 0.15f);
			}
			++CoverHitsDrawn;
		}
	}
}

int32 AContentionBattleView::GetMissileWarningTicks(uint32 Soldier, uint32 NowTick) const
{
	int32 Left = 0;
	for (const FMissileWarning& W : MissileWarnings)
	{
		if (W.Target == Soldier)
		{
			Left = FMath::Max(Left, ContentionHud::ShakenTicksLeft(NowTick, W.ImpactTick)); // "ticks until": the same rule
		}
	}
	return Left;
}

bool AContentionBattleView::GetActionFocus(FVector& Out) const
{
	if (RecentShots.Num() > 0)
	{
		FVector Sum = FVector::ZeroVector;
		for (const FShotMark& M : RecentShots)
		{
			Sum += M.Where;
		}
		Out = Sum / RecentShots.Num();
		return true;
	}
	return GetSideCentre(0, Out);
}

bool AContentionBattleView::GetSideCentre(int32 Side, FVector& Out) const
{
	if (!Subsystem || !Subsystem->IsRunning())
	{
		return false;
	}
	const simcore::World* Sim = Subsystem->GetSim();
	FVector Sum = FVector::ZeroVector;
	int32 N = 0;
	for (int32 I = 0; I < Views.Num(); ++I)
	{
		const uint32 S = static_cast<uint32>(I);
		if (Sim->soldierAlive(S) && static_cast<int32>(Sim->soldierOwner(S)) == Side)
		{
			const simcore::Vec2 P = Sim->soldierPosition(S);
			Sum += ContentionCoords::ToWorld(P.x, P.y, Views[I].GroundZ);
			++N;
		}
	}
	if (N == 0)
	{
		return false;
	}
	Out = Sum / N;
	return true;
}

int32 AContentionBattleView::FModelWindows::SlotIndex(const simcore::SoldierSlot& Slot) const
{
	const int32* Facade = FacadeIndex.Find(FIntPoint(Slot.cell.x, Slot.cell.y));
	return Facade && Floors > 0 ? *Facade * Floors + FMath::Clamp(Slot.floor, 0, Floors - 1) : INDEX_NONE;
}

AContentionBattleView::FModelWindows* AContentionBattleView::ModelWindowsFor(uint32 Building)
{
	const AContentionMapView* Map = Subsystem->GetMapView();
	const simcore::World* Sim = Subsystem->GetSim();
	const UStaticMeshComponent* Model = Map ? Map->GetBuildingModel(static_cast<int32>(Building)) : nullptr;
	const UStaticMesh* Mesh = Model ? Model->GetStaticMesh().Get() : nullptr;
	if (!Mesh || !Sim || Building >= Sim->buildingCount())
	{
		return nullptr;
	}
	FModelWindows* Found = ModelWindows.Find(Building);
	if (Found && Found->Model.Get() == Model)
	{
		return Found->Book.NumPanes() == 0 ? nullptr : Found;
	}
	// Kept for this component even when it has no panes: its mesh's sockets do not change while it is drawn, so it is not read again.
	// A table made for an earlier component is replaced, book and all: SyncModelWindows places the men inside afresh.
	FModelWindows& Table = ModelWindows.Add(Building);
	Table.Model = Model;
	Table.MeshName = Mesh->GetName();
	// The model's panes, from its Window_00.. sockets, in world space (Map is set: Model came from it).
	TArray<ContentionGarrisonWindows::FPane> Panes;
	Map->GetBuildingModelPanes(static_cast<int32>(Building), Panes);
	if (Panes.IsEmpty())
	{
		return nullptr;
	}
	// Every slot of the building (buildings.md 1: facade cell x floor), in facade order then floor.
	const simcore::BuildingInfo& Info = Sim->buildingInfo(Building);
	Table.Floors = FMath::Max(1, Info.floors);
	TArray<ContentionGarrisonWindows::FSlot> Slots;
	for (int32 F = 0; F < static_cast<int32>(Info.facade.size()); ++F)
	{
		const simcore::CellXY Cell = Info.facade[F];
		Table.FacadeIndex.Add(FIntPoint(Cell.x, Cell.y), F);
		const simcore::Vec2 Centre = simcore::GameplayGrid::cellCentre(static_cast<uint32>(Cell.x), static_cast<uint32>(Cell.y));
		ContentionGarrisonWindows::FSlot Slot;
		Slot.CellM = FVector2f(static_cast<float>(Centre.x), static_cast<float>(Centre.y));
		const uint32 Face = F < static_cast<int32>(Info.facadeFace.size()) ? Info.facadeFace[F] : simcore::kNoFace;
		if (Face != simcore::kNoFace && Face < Info.faces.size() && Face < Info.faceNormal.size())
		{
			Slot.OutM = FVector2f(static_cast<float>(Info.faceNormal[Face].x), static_cast<float>(Info.faceNormal[Face].y));
			Slot.FaceFromM = FVector2f(static_cast<float>(Info.faces[Face].a.x), static_cast<float>(Info.faces[Face].a.y));
			Slot.FaceToM = FVector2f(static_cast<float>(Info.faces[Face].b.x), static_cast<float>(Info.faces[Face].b.y));
		}
		else
		{
			const auto Outside = [&](int32 Dx, int32 Dy) {
				const std::optional<std::uint32_t> B = Sim->buildingAt({Cell.x + Dx, Cell.y + Dy});
				return !B || *B != Building;
			};
			Slot.OutM = ContentionBuildingHud::WindowOffset(Outside(1, 0), Outside(0, 1), Outside(-1, 0), Outside(0, -1)).GetSafeNormal();
		}
		for (int32 Floor = 0; Floor < Table.Floors; ++Floor)
		{
			Slot.Floor = Floor;
			Slots.Add(Slot);
		}
	}
	const int32 NumPanes = Panes.Num();
	Table.Book = ContentionGarrisonWindows::FWindowBook(MoveTemp(Panes), MoveTemp(Slots));
	// Evidence for a capture run: the slot count is the sim's (facade x floors), unchanged.
	UE_LOG(LogContention, Display, TEXT("Garrison windows: building %u drawn by %s: %d panes, %d slots (%d facade cells x %d floors)"),
		Building, *Table.MeshName, NumPanes, Table.Book.NumSlots(), static_cast<int32>(Info.facade.size()), Table.Floors);
	return &Table;
}

void AContentionBattleView::SyncModelWindows()
{
	const simcore::World* Sim = Subsystem->GetSim();
	if (!Sim)
	{
		return;
	}
	// Every man inside, in soldier order, then grouped by building (a stable sort keeps soldier order within each building).
	WindowEntries.Reset();
	const uint32 Soldiers = static_cast<uint32>(Sim->soldierCount());
	for (uint32 S = 0; S < Soldiers; ++S)
	{
		if (const std::optional<simcore::SoldierSlot> Slot = Sim->soldierSlot(S)) // the dead hold none
		{
			WindowEntries.Emplace(S, *Slot);
		}
	}
	Algo::StableSortBy(WindowEntries, [](const TPair<uint32, simcore::SoldierSlot>& E) { return E.Value.building; });
	const uint32 Buildings = static_cast<uint32>(Sim->buildingCount());
	int32 E = 0;
	for (uint32 B = 0; B < Buildings; ++B)
	{
		const int32 First = E;
		while (E < WindowEntries.Num() && WindowEntries[E].Value.building == B)
		{
			++E;
		}
		FModelWindows* Table = E > First ? ModelWindowsFor(B) : nullptr;
		if (!Table)
		{
			// Nobody inside, or no model with panes now (it went away while men were inside): whoever the old table holds is released,
			// and SetWindow draws anyone still inside by the shell's rule.
			FModelWindows* Old = ModelWindows.Find(B);
			if (Old && Old->Book.MenInside() > 0)
			{
				Old->Book.Update(TConstArrayView<ContentionGarrisonWindows::FOccupant>());
				UE_LOG(LogContention, Display, TEXT("Garrison windows: building %u (%s): all released"), B, *Old->MeshName);
			}
			continue;
		}
		WindowOccupants.Reset();
		for (int32 I = First; I < E; ++I)
		{
			WindowOccupants.Add({WindowEntries[I].Key, Table->SlotIndex(WindowEntries[I].Value)});
		}
		if (Table->Book.Update(WindowOccupants))
		{
			// Evidence for a capture run (#1202): a newcomer shares only when no pane is free, so while men only come in,
			// "sharing" stays 0 until "free" is 0. Men who shared keep sharing when a pane frees later (nobody moves).
			const int32 Used = Table->Book.PanesUsed();
			UE_LOG(LogContention, Display, TEXT("Garrison windows: building %u (%s): %d men at %d of %d panes (%d free), %d sharing"), B,
				*Table->MeshName, Table->Book.MenInside(), Used, Table->Book.NumPanes(), Table->Book.NumPanes() - Used,
				Table->Book.MenSharing());
		}
	}
}

void AContentionBattleView::SetWindow(FSoldierView& V, uint32 S, const simcore::SoldierSlot& Slot) const
{
	if (const FModelWindows* Table = ModelWindows.Find(Slot.building))
	{
		if (const ContentionGarrisonWindows::FPlace* Place = Table->Book.PlaceOf(S))
		{
			V.bInWindow = true;
			V.WindowAt = Place->AtM;
			V.LiftCm = Place->FeetCm - GroundAt(Place->AtM);
			return;
		}
	}
	const simcore::World* Sim = Subsystem->GetSim();
	// The slot cell's centre moved onto the wall face: toward its first 4-neighbour outside the building, E, N, W, S.
	const auto Outside = [&](int32 Dx, int32 Dy) {
		const std::optional<std::uint32_t> B = Sim->buildingAt({Slot.cell.x + Dx, Slot.cell.y + Dy});
		return !B || *B != Slot.building;
	};
	const simcore::Vec2 Centre =
		simcore::GameplayGrid::cellCentre(static_cast<uint32>(Slot.cell.x), static_cast<uint32>(Slot.cell.y));
	const FVector2f Off = ContentionBuildingHud::WindowOffset(Outside(1, 0), Outside(0, 1), Outside(-1, 0), Outside(0, -1));
	const simcore::DataTables* Data = Subsystem->GetData();
	const float StoreyM = Data && Data->combat ? static_cast<float>(Data->combat->garrison.floorHeightM) : 3.5f;
	V.bInWindow = true;
	V.WindowAt = FVector2f(static_cast<float>(Centre.x), static_cast<float>(Centre.y)) + Off;
	V.LiftCm = ContentionBuildingHud::WindowHeightM(Slot.floor, StoreyM) * CmPerMetre;
}

FVector2f AContentionBattleView::DrawnSimAt(uint32 Soldier) const
{
	if (Views.IsValidIndex(static_cast<int32>(Soldier)) && Views[Soldier].bInWindow)
	{
		return Views[Soldier].WindowAt;
	}
	if (Views.IsValidIndex(static_cast<int32>(Soldier)) && Views[Soldier].CrewWeight > 0.f)
	{
		return Views[Soldier].CrewDrawn; // a mortar crewman at (or on his way to) his tube (#812)
	}
	if (Views.IsValidIndex(static_cast<int32>(Soldier)) && Views[Soldier].bBailDrawn)
	{
		return Views[Soldier].BailDrawn; // a crewman getting out of his dead vehicle (#907 step 5)
	}
	const simcore::Vec2 P = Subsystem->GetSim()->soldierPosition(Soldier);
	// A wounded man drawn behind his dragger (#840): every reader of where he is drawn sees the same place.
	const FVector2f Haul = Views.IsValidIndex(static_cast<int32>(Soldier)) ? Views[Soldier].HaulOffset : FVector2f::ZeroVector;
	return FVector2f(P.x, P.y) + Haul;
}

float AContentionBattleView::DrawnLiftCm(uint32 Soldier) const
{
	return Views.IsValidIndex(static_cast<int32>(Soldier))
		? Views[Soldier].LiftCm + (Views[Soldier].bBailDrawn ? Views[Soldier].BailLiftCm : 0.f) // #907 step 5: on the deck
		: 0.f;
}

bool AContentionBattleView::GetSoldierLocation(uint32 Soldier, FVector& Out) const
{
	const int32 I = static_cast<int32>(Soldier);
	if (!Views.IsValidIndex(I) || !Views[I].bPlaced)
	{
		return false;
	}
	Out = Views[I].Location;
	return true;
}

bool AContentionBattleView::GetSquadLocation(uint32 Squad, FVector& Out) const
{
	if (!Subsystem || !Subsystem->IsRunning())
	{
		return false;
	}
	const simcore::World* Sim = Subsystem->GetSim();
	if (!Sim || Squad >= Sim->squads().size())
	{
		return false;
	}
	const simcore::Squad& S = Sim->squads()[Squad];
	if (S.leader != simcore::kNoSoldier && GetSoldierLocation(S.leader, Out))
	{
		return true;
	}
	for (const uint32 Member : S.members)
	{
		if (Sim->soldierAlive(Member) && GetSoldierLocation(Member, Out))
		{
			return true;
		}
	}
	return false;
}

void AContentionBattleView::FadeCrowns(float DeltaSeconds)
{
	// Crown fade (#309): the units the player sees now (alive, drawn: own, or spotted enemies, ContentionFog::IsShown) are the
	// targets; a crown between one of them and the camera is drawn see-through by the map view.
	AContentionMapView* Map = Subsystem->GetMapViewForPresentation();
	if (!Map)
	{
		return; // no trees drawn, so none faded
	}
	CrownTargets.Reset();
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (!Player || !Player->PlayerCameraManager)
	{
		// No camera this frame: no targets, so crowns already faded still ease back and are restored.
		Map->FadeCrowns(CrownTargets, FVector::ZeroVector, DeltaSeconds);
		return;
	}
	for (const FSoldierView& V : Views)
	{
		if (V.bShown && V.bPlaced && V.Pose != EPose::Dead)
		{
			CrownTargets.Add(V.Location + FVector(0.f, 0.f, CrownTargetLiftCm));
		}
	}
	Map->FadeCrowns(CrownTargets, Player->PlayerCameraManager->GetCameraLocation(), DeltaSeconds);
}

namespace
{
// The placeholder mortar's paint (#812): dark olive, the engine shape material's Color.
const FLinearColor TubePaint(0.035f, 0.04f, 0.028f);
// Bones the carried tube is placed between (#812): the hips and the neck of the game skeleton (UE mannequin names, which
// the run 15-b soldiers keep: pelvis and neck_01 found in the #812 capture); a skeleton without them carries it at fixed
// heights. Which ones were found is logged once per tube.
const FName CarryLowBones[] = {TEXT("pelvis"), TEXT("spine_01")};
const FName CarryHighBones[] = {TEXT("neck_01"), TEXT("spine_05"), TEXT("spine_03"), TEXT("head")};

// Puts a basic-shape cylinder (100 cm tall along Z, 100 cm across, pivot at its centre) between two world points.
void PlaceRod(UStaticMeshComponent* C, const FVector& A, const FVector& B, float DiameterCm)
{
	const FVector Axis = B - A;
	const double Length = Axis.Size();
	if (Length < 1.0)
	{
		return;
	}
	C->SetWorldLocationAndRotation((A + B) * 0.5, FRotationMatrix::MakeFromZ(Axis / Length).Rotator());
	C->SetWorldScale3D(FVector(DiameterCm / 100.f, DiameterCm / 100.f, Length / 100.0));
}
} // namespace

void AContentionBattleView::MakeTubes()
{
	const simcore::World* Sim = Subsystem->GetSim();
	const int32 Squads = static_cast<int32>(Sim->squads().size());
	for (; TubeSquadsSeen < Squads; ++TubeSquadsSeen)
	{
		const uint32 Squad = static_cast<uint32>(TubeSquadsSeen);
		const uint32 Tube = ContentionFireMission::TubeOf(*Sim, Squad);
		// Infantry only: an indirect vehicle (a howitzer, a rocket launcher) has its gun in its model.
		if (!ContentionFireMission::IsIndirectSquad(*Sim, Squad) || !Views.IsValidIndex(static_cast<int32>(Tube))
			|| !Views[Tube].Body)
		{
			continue;
		}
		const uint32 Weapon = Sim->soldierWeapon(Tube);
		const simcore::DataTables* Data = Subsystem->GetData();
		FTubeView& T = Tubes.AddDefaulted_GetRef();
		T.Squad = Squad;
		T.Size = ContentionMortar::TubeSize(Weapon < Data->weapons.size() ? UTF8_TO_TCHAR(Data->weapons[Weapon].id.c_str()) : TEXT(""));
		UMaterialInstanceDynamic* Paint = UMaterialInstanceDynamic::Create(ShapeMaterial, this);
		Paint->SetVectorParameterValue(TEXT("Color"), TubePaint);
		Loaded.Add(Paint);
		auto Part = [&]() {
			UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
			C->SetStaticMesh(Cylinder);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetMaterial(0, Paint);
			C->SetupAttachment(RootComponent);
			C->RegisterComponent();
			return C;
		};
		T.Tube = Part();
		T.Base = Part();
		T.Legs[0] = Part();
		T.Legs[1] = Part();
	}
}

void AContentionBattleView::UpdateTubes(float Now)
{
	using namespace ContentionMortar;
	const simcore::World* Sim = Subsystem->GetSim();
	const simcore::DataTables* Data = Subsystem->GetData();
	for (FSoldierView& V : Views)
	{
		V.bCrewWanted = false;
	}
	for (FTubeView& T : Tubes)
	{
		const simcore::Squad& S = Sim->squads()[T.Squad];
		const uint32 Gunner = ContentionFireMission::TubeOf(*Sim, T.Squad);
		T.Gunner = Gunner == simcore::kNoSoldier ? UINT32_MAX : Gunner;
		if (T.Gunner == UINT32_MAX)
		{
			continue; // the whole team is dead: a tube on the ground stays there, a carried one is hidden by PlaceTubes
		}
		const uint32 Weapon = Sim->soldierWeapon(Gunner);
		const simcore::HeWeaponRule* He = Sim->heRule(Weapon);
		FTeamInput In;
		In.bMoving = S.moving;
		In.bMissionActive = S.missionActive;
		In.bInside = S.garrisonState != simcore::GarrisonState::None || S.mountState != simcore::MountState::None
			|| Sim->soldierAboard(Gunner).has_value();
		In.HaltedSeconds = static_cast<float>(Sim->tick() - FMath::Min(Sim->tick(), S.setUpTick)) * simcore::kTickSeconds;
		// A gunner whose weapon has no he rule (the tube's weapon gone with its men) never digs in on halting: the tube goes
		// down only for a mission, which the sim will not give him, so it is carried (and picked up, crew and all, if down).
		In.SetUpSeconds = He ? static_cast<float>(He->setupS) : TNumericLimits<float>::Max();
		const ETubeState Was = T.State;
		T.State = TubeState(In);
		const simcore::Vec2 G = Sim->soldierPosition(Gunner);
		if (T.State != Was)
		{
			UE_LOG(LogContention, Display, TEXT("Mortar team squad %u: tube %s by soldier %u at (%.1f, %.1f)"), T.Squad,
				T.State == ETubeState::Deployed ? TEXT("down") : TEXT("picked up"), Gunner, static_cast<float>(G.x), static_cast<float>(G.y));
		}
		if (T.State == ETubeState::Deployed && Was != ETubeState::Deployed)
		{
			T.At = FVector2f(G.x, G.y); // the tube goes down where the gunner is: the sim launches from his position
			if (!T.bHasDir) // no line of fire yet: the way he faces
			{
				const float Yaw = FMath::DegreesToRadians(Views[Gunner].Yaw);
				T.Dir = FVector2f(FMath::Cos(Yaw), -FMath::Sin(Yaw));
				T.bHasDir = true;
			}
		}
		if (T.State != ETubeState::Deployed)
		{
			continue;
		}
		if (S.missionActive)
		{
			const FVector2f ToP(static_cast<float>(S.missionPoint.x) - T.At.X, static_cast<float>(S.missionPoint.y) - T.At.Y);
			if (ToP.SizeSquared() > 1.f)
			{
				T.Dir = ToP.GetSafeNormal();
				T.bHasDir = true;
				const int32 Range = Weapon < Data->weapons.size() ? Data->weapons[Weapon].rangeM : 0;
				T.Elevation = ElevationDeg(ToP.Size(), static_cast<float>(Range));
			}
		}
		// The crew: the gunner, then the nearest other living man to the assistant's spot (not too far off).
		uint32 Crew[CrewSlots] = {Gunner, simcore::kNoSoldier};
		const FVector2f Spot1 = CrewSpotAt(1, T.At, T.Dir);
		float Best = MaxCrewPullM * MaxCrewPullM;
		for (const uint32 M : S.members)
		{
			if (M == Gunner || !Sim->soldierAlive(M) || !Views.IsValidIndex(static_cast<int32>(M)) || !Views[M].Body)
			{
				continue;
			}
			const simcore::Vec2 MP = Sim->soldierPosition(M);
			const float D = FVector2f::DistSquared(FVector2f(MP.x, MP.y), Spot1);
			if (D < Best)
			{
				Best = D;
				Crew[1] = M;
			}
		}
		for (int32 Slot = 0; Slot < CrewSlots; ++Slot)
		{
			if (Crew[Slot] == simcore::kNoSoldier)
			{
				continue;
			}
			FSoldierView& V = Views[Crew[Slot]];
			V.bCrewWanted = true;
			V.CrewAt = CrewSpotAt(Slot, T.At, T.Dir);
			const float Turn = FMath::DegreesToRadians(CrewSpot(Slot).YawOffsetDeg);
			const FVector2f Face(T.Dir.X * FMath::Cos(Turn) - T.Dir.Y * FMath::Sin(Turn), T.Dir.X * FMath::Sin(Turn) + T.Dir.Y * FMath::Cos(Turn));
			V.CrewYaw = ContentionCoords::YawOf(Face.X, Face.Y);
		}
	}
}

void AContentionBattleView::PlaceTubes(float Now)
{
	using namespace ContentionMortar;
	for (FTubeView& T : Tubes)
	{
		const FSoldierView* G = Views.IsValidIndex(static_cast<int32>(T.Gunner)) ? &Views[T.Gunner] : nullptr;
		// Hidden: a carried tube with nobody to carry it, or whose carrier is not drawn (fog, aboard); a deployed one with a
		// gunner the player cannot see (fog). A deployed tube whose team is dead stays where it is.
		const bool bShown = T.State == ETubeState::Deployed ? (!G || G->bShown) : (G && G->bShown && G->Pose != EPose::Dead);
		if (bShown != T.bShown)
		{
			T.bShown = bShown;
			for (UStaticMeshComponent* C : {T.Tube, T.Base, T.Legs[0], T.Legs[1]})
			{
				C->SetVisibility(bShown);
			}
		}
		if (!bShown || !G || !G->Body)
		{
			continue;
		}
		if (T.State == ETubeState::Carried)
		{
			// On his back, between hips and neck (so it follows him down when he goes prone or crawls), tilted across.
			FName Found[2];
			auto BoneAt = [&](TConstArrayView<FName> Names, float FallbackCm, FName& OutFound) {
				for (const FName& Name : Names)
				{
					if (G->Body->GetBoneIndex(Name) != INDEX_NONE)
					{
						OutFound = Name;
						return G->Body->GetBoneLocation(Name);
					}
				}
				return G->Location + FVector(0.f, 0.f, FallbackCm);
			};
			const FVector Low = BoneAt(CarryLowBones, 95.f, Found[0]);
			const FVector High = BoneAt(CarryHighBones, 150.f, Found[1]);
			if (!T.bCarryLogged)
			{
				T.bCarryLogged = true;
				UE_LOG(LogContention, Display, TEXT("Mortar team squad %u: tube carried between bones %s and %s"), T.Squad,
					Found[0].IsNone() ? TEXT("(none: 95 cm up)") : *Found[0].ToString(),
					Found[1].IsNone() ? TEXT("(none: 150 cm up)") : *Found[1].ToString());
			}
			const FVector Up = (High - Low).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
			const float YawRad = FMath::DegreesToRadians(G->Yaw);
			const FVector Facing(FMath::Cos(YawRad), FMath::Sin(YawRad), 0.f);
			const FVector Back = -(Facing - Up * FVector::DotProduct(Facing, Up)).GetSafeNormal(UE_SMALL_NUMBER, -Facing);
			const FVector Side = FVector::CrossProduct(Up, Back);
			const FVector Axis = (Up * 0.94f + Side * 0.34f).GetSafeNormal(); // about 20 degrees across the back
			const FVector Mid = FMath::Lerp(Low, High, 0.5f) + Back * 18.f;
			PlaceRod(T.Tube, Mid - Axis * (T.Size.LengthCm * 0.5f), Mid + Axis * (T.Size.LengthCm * 0.5f), T.Size.DiameterCm);
			const FVector Plate = FMath::Lerp(Low, High, 0.3f) + Back * 24.f;
			PlaceRod(T.Base, Plate - Back * 2.5f, Plate + Back * 2.5f, T.Size.BaseplateCm * 0.8f);
			T.Legs[0]->SetVisibility(false);
			T.Legs[1]->SetVisibility(false);
			continue;
		}
		T.Legs[0]->SetVisibility(true);
		T.Legs[1]->SetVisibility(true);
		// Deployed: baseplate on the ground, tube from it along the line of fire at its elevation, bipod to the ground.
		const FRecoil R = Recoil(T.LaunchedAt >= 0.f ? Now - T.LaunchedAt : -1.f);
		const float Ground = GroundAt(T.At);
		const FVector Plate = ContentionCoords::ToWorld(T.At, Ground - R.BaseCm);
		const FVector PlateTop = Plate + FVector(0.f, 0.f, BaseplateThickCm);
		PlaceRod(T.Base, Plate, PlateTop, T.Size.BaseplateCm);
		const FVector Fire = ContentionCoords::ToWorld(T.Dir).GetSafeNormal2D();
		const float E = FMath::DegreesToRadians(T.Elevation);
		const FVector Axis = Fire * FMath::Cos(E) + FVector::UpVector * FMath::Sin(E);
		const FVector Breech = PlateTop - Axis * R.TubeCm;
		PlaceRod(T.Tube, Breech, Breech + Axis * T.Size.LengthCm, T.Size.DiameterCm);
		// The bipod clamps on at about 60% of the tube and stands a little ahead of it, legs spread.
		const FVector Clamp = Breech + Axis * (T.Size.LengthCm * BipodClampAlong);
		const FVector Across = FVector::CrossProduct(FVector::UpVector, Fire);
		const FVector2f FootMid = ContentionCoords::ToSim(Clamp) + T.Dir * BipodAheadM;
		const float FootZ = GroundAt(FootMid);
		for (int32 L = 0; L < 2; ++L)
		{
			const FVector Foot = ContentionCoords::ToWorld(FootMid, FootZ) + Across * (L == 0 ? BipodSpreadCm : -BipodSpreadCm);
			PlaceRod(T.Legs[L], Foot, Clamp, BipodLegCm);
		}
	}
}

void AContentionBattleView::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Subsystem || !Subsystem->IsRunning() || !bAssetsReady)
	{
		return;
	}
	const float Now = GetWorld()->GetTimeSeconds();
	CreateViews();
	MakeTubes();
	if (!bVfxTried)
	{
		bVfxTried = true;
		Vfx->Init(Subsystem, this); // logs and draws nothing if data/vfx.json or the /Game/Vfx assets are missing
		bBreachReady = Breach->Init(Subsystem);
		DestructionFx->Init(Subsystem, Vfx);
		Audio->Init(Subsystem, this); // logs and plays nothing if data/audio.json does not load; sets with no files are silent
		WeatherFx->Init(Subsystem, this);
	}
	DrawEvents(Now);
	if (GLookDevAt.IsSet())
	{
		const FVector2f At = *GLookDevAt;
		GLookDevAt.Reset();
		BuildLookDev(At);
	}
	if (GLookDevCrowd.IsSet())
	{
		const FLookDevCrowd Crowd = *GLookDevCrowd;
		GLookDevCrowd.Reset();
		BuildLookDev(Crowd.At, Crowd.Count);
	}
#if !UE_BUILD_SHIPPING
	if (GKeelReplay) // Contention.KeelReplay (#1236): the look-dev lineup's turrets thrown again from now
	{
		GKeelReplay = false;
		int32 Thrown = 0, OnRing = 0;
		for (FSoldierView& V : LookDev)
		{
			if (V.Thrown)
			{
				V.Keel.Reset(); // one still flying on the ring: dropped, thrown again below
				V.ThrownAt = Now;
				V.bThrownLanded = false;
				UpdateThrownTurret(V, Now); // the arc at its start: back on the mount
				OnRing += ThrowOnRing(V) ? 1 : 0;
				++Thrown;
			}
		}
		UE_LOG(LogContention, Display, TEXT("Contention.KeelReplay: %d look-dev turret(s) thrown again, %d on Codex's ring (Contention.Keel %d)"),
			Thrown, OnRing, GKeel);
	}
#endif
	for (FSoldierView& V : LookDev)
	{
		PlaceRifle(V);
		UpdateThrownTurret(V, Now); // #1236: a look-dev turret thrown again (Contention.KeelReplay) flies; a landed one stays
		if (GLookDevPose.IsSet() && V.Body)
		{
			if (*GLookDevPose == ESoldierAnim::Count)
			{
				PlayDeath(V, LookDevDeath++, Now);
			}
			else
			{
				V.Pose = EPose::Alive; // a dead look-dev man stands up again
				StopRagdoll(V);
				RaiseRifle(V);
				PlaySoldierAnim(V, *GLookDevPose, LookDevSpeedMps);
			}
		}
		UpdateRagdoll(V, DeltaSeconds);
		DropRifle(V, Now);
		if (GLookDevDrive.IsSet() && V.bModelPaint && V.Pose != EPose::Dead)
		{
			for (UMaterialInstanceDynamic* MID : V.Paint)
			{
				MID->SetScalarParameterValue(ContentionUnitArt::VehicleDistParam, GLookDevDrive->X);
				MID->SetScalarParameterValue(ContentionUnitArt::VehicleGunPitchParam, GLookDevDrive->Y);
			}
		}
	}
	GLookDevDrive.Reset();
	GLookDevPose.Reset();
	if (GLookDevDoors.IsSet())
	{
		const int32 Changed = SetLookDevDoors(*GLookDevDoors);
		UE_LOG(LogContention, Display, TEXT("Contention.LtvDoors: %d look-dev vehicle(s) changed"), Changed);
		GLookDevDoors.Reset();
	}
	for (const FLookDevDoorHit& Hit : GLookDevDoorHits)
	{
		const int32 Changed = LookDevDoorHit(Hit.Key, Hit.bPenetration, Hit.bHeavy, Hit.U, Hit.V, Hit.Along);
		UE_LOG(LogContention, Display, TEXT("Contention.LtvDoorHit: %s %s at %.2f %.2f: %d look-dev vehicle(s) changed"),
			ContentionLtvDoors::KeyName(Hit.Key), Hit.bPenetration ? TEXT("pen") : TEXT("bounce"), Hit.U, Hit.V, Changed);
	}
	GLookDevDoorHits.Reset();
#if !UE_BUILD_SHIPPING
	for (const FLookDevPlateHit& Hit : GLookDevPlateHits)
	{
		const int32 Took = LookDevPlateHit(Hit.Side, Hit.X, Hit.Z, Hit.bPenetration, Hit.bLoss, Hit.Along, GPlateHitSquad);
		UE_LOG(LogContention, Display, TEXT("Contention.PlateHit: %s x %.0f z %.0f %s along %.2f (squad %d): %d vehicle(s)"),
			Hit.Side > 0 ? TEXT("left") : TEXT("right"), Hit.X, Hit.Z, Hit.bLoss ? TEXT("loss") : Hit.bPenetration ? TEXT("pen") : TEXT("bounce"),
			Hit.Along, GPlateHitSquad, Took);
	}
	GLookDevPlateHits.Reset();
	for (const FLookDevCargoHit& Hit : GLookDevCargoHits)
	{
		const int32 Took = LookDevCargoHit(Hit.RingCm, Hit.Bearing, Hit.Elevation, Hit.bPenetration, GPlateHitSquad);
		UE_LOG(LogContention, Display, TEXT("Contention.CargoHit: ring (%.0f, %.0f, %.0f) from bearing %.0f elevation %.0f %s (squad %d): "
			"%d vehicle(s)"), Hit.RingCm.X, Hit.RingCm.Y, Hit.RingCm.Z, Hit.Bearing, Hit.Elevation, Hit.bPenetration ? TEXT("pen")
			: TEXT("bounce"), GPlateHitSquad, Took);
	}
	GLookDevCargoHits.Reset();
#endif
	if (GLookDevSplit.IsSet())
	{
		const int32 Changed = SetLookDevSplit(*GLookDevSplit);
		UE_LOG(LogContention, Display, TEXT("Contention.LtvSplit %d: %d look-dev vehicle(s) changed"), *GLookDevSplit ? 1 : 0, Changed);
		GLookDevSplit.Reset();
	}
	int32 Hidden = 0;
	UpdateTubes(Now);
	SyncModelWindows(); // before the soldiers: each man's pane for this frame (#1202)
	for (int32 I = 0; I < Views.Num(); ++I)
	{
		UpdateSoldier(I, Now, DeltaSeconds);
		Hidden += Views[I].bShown ? 0 : 1;
	}
	PlaceTubes(Now);
	UpdateTread(); // #1235: after the soldiers (their bShown and seats), before the plates read the hulls
	UpdatePlates(Now, DeltaSeconds);
	// #1236: the tops in flight on the ring now, read from the views (a rebuilt look-dev lineup drops its own).
	KeelLive = 0;
	for (const TArray<FSoldierView>* List : {&Views, &LookDev})
	{
		for (const FSoldierView& V : *List)
		{
			KeelLive += V.Keel ? 1 : 0;
		}
	}
	PeakKeelLive = FMath::Max(PeakKeelLive, KeelLive);
	// The solver's time this frame, every throw's (UpdateThrownTurret runs above: the KeelReplay and look-dev loops, UpdateSoldier).
	KeelWorstFrameMs = FMath::Max(KeelWorstFrameMs, KeelFrameSeconds * 1000.0);
	KeelFrameSeconds = 0.0;
	MaxHidden = FMath::Max(MaxHidden, Hidden);
	FadeCrowns(DeltaSeconds);
	if (GSoldierTint != bSideTintOn) // Contention.SoldierTint
	{
		bSideTintOn = GSoldierTint;
		for (TArray<FSoldierView>* List : {&Views, &LookDev})
		{
			for (FSoldierView& V : *List)
			{
				ApplySideTint(V);
			}
		}
	}
	Vfx->Render(Now, DeltaSeconds);
	WeatherFx->Update(Now, DeltaSeconds);
	Audio->Update(Now, DeltaSeconds);
	DestructionFx->Render(Now, DeltaSeconds);
	if (bBreachReady)
	{
		Breach->Sync();
	}
	RecentShots.RemoveAll([Now](const FShotMark& M) { return Now - M.Time > 4.f; }); // the last few seconds

	// -ContentionSeconds=N runs for N game seconds then quits; with -ContentionCapture=DIR each frame is saved
	// as a PNG (slow: the game clock waits for every save). Logs real frame rate either way.
	if (WallStart == 0.0)
	{
		WallStart = FPlatformTime::Seconds();
	}
	++FrameCount;
	if (Film)
	{
		const int32 FramesBefore = Film->FramesWritten();
		Film->Update(*GetWorld(), *Subsystem, *this);
		if (Film->FramesWritten() > FramesBefore && Vfx->IsReadOn())
		{
			// #1344: what the frame just filmed shows of the shot effects (Vfx->Render ran before it this frame).
			UE_LOG(LogContention, Display, TEXT("Film read: frame %d: %s"), FramesBefore, *Vfx->ReadLine());
		}
		if (Film->IsDone() && Subsystem->IsMatchOver() && CaptureSeconds > 0.f)
		{
			// The match ended inside the film and its tail is filmed: nothing more will be stepped or filmed, so the run ends a
			// second later (the sim stopped at the same tick in a run without the film, so its end hash is the same).
			CaptureSeconds = FMath::Min(CaptureSeconds, Now - StartTime + 1.f);
		}
	}
	if (GBurstLeft > 0)
	{
		--GBurstLeft;
		FScreenshotRequest::RequestScreenshot(
			FPaths::Combine(GBurstDir, FString::Printf(TEXT("frame_%02d.png"), GBurstFrame++)), false, false);
	}
	else if (!CaptureDir.IsEmpty() && Now - StartTime >= CaptureFrom)
	{
		FScreenshotRequest::RequestScreenshot(
			FPaths::Combine(CaptureDir, FString::Printf(TEXT("frame_%05d.png"), CaptureFrame++)), bCaptureUI, false);
	}
	if (CaptureSeconds > 0.f && Now - StartTime >= CaptureSeconds)
	{
		const double Wall = FPlatformTime::Seconds() - WallStart;
		UE_LOG(LogContention, Display,
			TEXT("Battle view done: %d frames in %.1f s wall clock = %.1f fps; %d tracers, %d on cover, %d clipped (fog %s, "
				 "up to %d soldiers hidden)%s%s"),
			FrameCount, Wall, FrameCount / Wall, TracersDrawn, CoverHitsDrawn, TracersClipped,
			ContentionFog::IsFogOn() ? TEXT("on") : TEXT("off"), MaxHidden, CaptureDir.IsEmpty() ? TEXT("") : TEXT(", frames in "),
			*CaptureDir);
		int32 Deployed = 0;
		for (const FTubeView& T : Tubes)
		{
			Deployed += T.State == ContentionMortar::ETubeState::Deployed ? 1 : 0;
		}
		UE_LOG(LogContention, Display, TEXT("Mortar teams: %d tubes (%d deployed at the end), %d launches drawn with recoil"),
			Tubes.Num(), Deployed, LaunchesDrawn);
		UE_LOG(LogContention, Display, TEXT("Soldier ragdolls (#818): %d fell (%d thrown by a blast, #1345; %d more knocked down, living), %d settled (%.1f s on average), %d still falling"),
			RagdollsStarted, BlastThrows, BlastKnocks, RagdollsSettled, RagdollsSettled > 0 ? RagdollSettleSum / RagdollsSettled : 0.f,
			RagdollsStarted - RagdollsSettled);
		UE_LOG(LogContention, Display, TEXT("Tracks off (#1258): %d vehicles immobilised (VehicleDamaged mobility), %d immobilised "
			"hulls drawn with the model mirrored (track off the left)"), TracksShed, TracksMirrored);
		UE_LOG(LogContention, Display, TEXT("Crew bail-outs (#907): %d crews, %d men drawn climbing out (%d from a model's hatch), "
			"%d killed before or while getting out (drawn fallen beside the hull)"), BailOutsDrawn, BailMenDrawn, BailFromHatch, BailDied);
		UE_LOG(LogContention, Display, TEXT("Ardent plates (#1187): %d hits applied, %d met a plate, %d plates torn off; %d loose at most, "
			"%d falling and %d lying at the end"), PlateHitsApplied, PlateContacts, PlatesReleased, PeakLoosePlates, LoosePlates.Moving(),
			LoosePlates.Resting());
		UE_LOG(LogContention, Display, TEXT("Ardent cargo (#1250): %d hits offered to a drawn load, %d met the turret steel first, %d "
			"marked or changed a load; %d load instances at most (before the draw cut); %.3f ms in the steel traces (%.4f ms a hit)"), CargoOffered,
			CargoTurretFirst, CargoChanged, PeakCargoDrawn, CargoSeconds * 1000.0, CargoOffered > 0 ? CargoSeconds * 1000.0 / CargoOffered : 0.0);
		const ContentionPlates::FMarkStats& Ms = LoosePlates.MarkStats();
		UE_LOG(LogContention, Display, TEXT("Ardent plate marks (#1229): %d strikes offered, %d hidden by fog, %d on no ground, %d marks "
			"made, %d dropped with their plates, %d at the end (%d at most, %d triangles at most, %.1f KiB at most); %lld surface and "
			"%lld height queries, %.3f ms in the trail and its ground reads; %d squares rebuilt or cleared, %.3f ms in all (worst %.3f ms); "
			"%d squares made"), Ms.Offered,
			Ms.Hidden, Ms.NoGround, Ms.Made, Ms.Dropped, LoosePlates.Marks().Num(), PeakPlateMarks, PeakPlateMarkTriangles,
			PeakPlateMarkBytes / 1024.0, Ms.SurfaceQueries, Ms.HeightQueries, Ms.RecordSeconds * 1000.0, PlateMarkSectionUpdates,
			PlateMarkUploadSeconds * 1000.0, PlateMarkUploadWorstMs, PlateMarkTiles.Num());
		UE_LOG(LogContention, Display, TEXT("Track contact (#1235): %s"), *TreadSummary());
		UE_LOG(LogContention, Display, TEXT("Keel turret (#1236, Contention.Keel %d at the end): %d thrown on Codex's ring, %d refused (the arc drawn); "
			"%d in flight at most, %d at the end; contacts: %d seen (each heard; dust where there is ground; %d marked), %d hidden by fog, %d stale; finished "
			"throws: %lld ticks, %lld ground nodes, %.2f ms in the solver (worst throw %.2f ms; worst frame %.2f ms over every throw), %.1f KiB per throw at most"), GKeel,
			KeelThrows, KeelRefused, PeakKeelLive, KeelLive, KeelShown, KeelMarks, KeelHidden, KeelStale, KeelTicks, KeelGroundNodes,
			KeelSolverSeconds * 1000.0, KeelWorstMs, KeelWorstFrameMs, PeakKeelBytes / 1024.0);
		UE_LOG(LogContention, Display, TEXT("%s"), *Vfx->Summary());
		UE_LOG(LogContention, Display, TEXT("%s"), *Audio->Summary());
		UE_LOG(LogContention, Display, TEXT("%s"), *DestructionFx->Summary());
		UE_LOG(LogContention, Display, TEXT("%s"), *Subsystem->VehicleDamageSummary());
		if (Film)
		{
			UE_LOG(LogContention, Display, TEXT("%s"), *Film->Summary());
		}
		if (const simcore::World* Sim = Subsystem->GetSim())
		{
			// The run's last sim state, for comparing a run with another of the same battle (a film's against the same run
			// without it, #1321).
			UE_LOG(LogContention, Display, TEXT("Battle end: tick %u hash %016llx"), Sim->tick(),
				static_cast<unsigned long long>(Sim->stateHash()));
		}
		if (const AContentionMapView* Map = Subsystem->GetMapView())
		{
			UE_LOG(LogContention, Display, TEXT("Crown fade: %s, %d crowns see-through now, %d at most"),
				ContentionCrownFade::IsOn() ? TEXT("on") : TEXT("off"), Map->CrownsFadedNow(), Map->CrownsFadedMost());
		}
		FPlatformMisc::RequestExit(false, TEXT("ContentionBattleView"));
	}
}
