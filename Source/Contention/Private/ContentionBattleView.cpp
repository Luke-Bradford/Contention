#include "ContentionBattleView.h"

#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Contention.h"
#include "ContentionCoords.h"
#include "ContentionFog.h"
#include "ContentionHudModel.h"
#include "ContentionHudSettings.h"
#include "ContentionMapMesh.h"
#include "ContentionMapView.h"
#include "ContentionOverlay.h"
#include "ContentionSimSubsystem.h"
#include "ContentionVfxComponent.h"
#include "DrawDebugHelpers.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"
#include "simcore/los.h"

namespace
{
// Placeholder art (engine template content copied into Content/, which lives in Perforce, never git).
const TCHAR* const ManneyPath = TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple");
const TCHAR* const QuinnPath = TEXT("/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple.SKM_Quinn_Simple");
const TCHAR* const RiflePath = TEXT("/Game/Weapons/Rifle/Meshes/SM_Rifle.SM_Rifle");
const TCHAR* const IdlePath = TEXT("/Game/Characters/Mannequins/Anims/Rifle/MF_Rifle_Idle_ADS.MF_Rifle_Idle_ADS");
const TCHAR* const WalkPath = TEXT("/Game/Characters/Mannequins/Anims/Rifle/Walk/MF_Rifle_Walk_Fwd.MF_Rifle_Walk_Fwd");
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
constexpr float WalkThresholdMps = 0.3f;
constexpr float TurnDegPerSec = 360.f;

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
	Vfx->SetupAttachment(RootComponent);
}

float AContentionBattleView::GetCameraShake() const
{
	return Vfx && GetWorld() ? Vfx->GetShake(GetWorld()->GetTimeSeconds()) : 0.f;
}

void AContentionBattleView::BeginPlay()
{
	Super::BeginPlay();
	Subsystem = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	BodyMeshes[0] = LoadAsset<USkeletalMesh>(ManneyPath, Loaded);
	BodyMeshes[1] = LoadAsset<USkeletalMesh>(QuinnPath, Loaded);
	RifleMesh = LoadAsset<UStaticMesh>(RiflePath, Loaded);
	IdleAnim = LoadAsset<UAnimSequence>(IdlePath, Loaded);
	WalkAnim = LoadAsset<UAnimSequence>(WalkPath, Loaded);
	for (const TCHAR* Path : DeathPaths)
	{
		if (UAnimSequence* Anim = LoadAsset<UAnimSequence>(Path, Loaded))
		{
			DeathAnims.Add(Anim);
		}
	}
	Cube = LoadAsset<UStaticMesh>(TEXT("/Engine/BasicShapes/Cube.Cube"), Loaded);
	Cylinder = LoadAsset<UStaticMesh>(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"), Loaded);
	ShapeMaterial = LoadAsset<UMaterialInterface>(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"), Loaded);
	// The mannequins live in Content/ (Perforce), so a fresh git clone has none: draw nothing rather than crash.
	// The rifle and death animations are optional.
	bAssetsReady = BodyMeshes[0] && BodyMeshes[1] && IdleAnim && WalkAnim && Cube && Cylinder && ShapeMaterial;
	if (!bAssetsReady)
	{
		UE_LOG(LogContention, Error,
			TEXT("Battle view: placeholder assets missing (see warnings above); the sim runs but nothing is drawn. "
				 "Copy the template mannequins into Content/Characters (STATUS.md)."));
	}

	FParse::Value(FCommandLine::Get(), TEXT("ContentionCapture="), CaptureDir);
	FParse::Value(FCommandLine::Get(), TEXT("ContentionSeconds="), CaptureSeconds);
	FParse::Value(FCommandLine::Get(), TEXT("ContentionCaptureFrom="), CaptureFrom);
	StartTime = GetWorld()->GetTimeSeconds();
}

void AContentionBattleView::CreateViews()
{
	const simcore::World* Sim = Subsystem->GetSim();
	const simcore::DataTables* Data = Subsystem->GetData();
	const int32 Count = static_cast<int32>(Sim->soldierCount());
	for (int32 I = Views.Num(); I < Count; ++I)
	{
		FSoldierView& V = Views.AddDefaulted_GetRef();
		const uint32 Type = Sim->soldierUnitType(static_cast<uint32>(I));
		const int32 Side = Sim->soldierOwner(static_cast<uint32>(I)) == 0 ? 0 : 1;
		const bool Vehicle = Type < Data->units.size() && IsVehicle(Data->units[Type].unitClass); // kNoUnitType fails
		if (!Vehicle)
		{
			V.Body = NewObject<USkeletalMeshComponent>(this);
			V.Body->SetSkeletalMesh(BodyMeshes[I % 3 == 2 ? 1 : 0]);
			V.Body->SetupAttachment(RootComponent);
			V.Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			V.Body->RegisterComponent();
			for (int32 M = 0; M < V.Body->GetNumMaterials(); ++M)
			{
				UMaterialInstanceDynamic* MID = V.Body->CreateDynamicMaterialInstance(M);
				MID->SetVectorParameterValue(TEXT("Paint Tint"), SideColour[Side]); // M_Mannequin's paint colour
				V.Paint.Add(MID);
			}
			if (RifleMesh)
			{
				UStaticMeshComponent* Rifle = NewObject<UStaticMeshComponent>(this);
				Rifle->SetStaticMesh(RifleMesh);
				Rifle->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Rifle->SetupAttachment(V.Body, TEXT("HandGrip_R")); // grip socket on SKM_Manny/Quinn_Simple
				Rifle->RegisterComponent();
			}
			continue;
		}
		// Placeholder vehicle: hull, turret and gun from engine basic shapes (1 m cubes and cylinders).
		V.Vehicle = NewObject<USceneComponent>(this);
		V.Vehicle->SetupAttachment(RootComponent);
		V.Vehicle->RegisterComponent();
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
}

float AContentionBattleView::GroundAt(FVector2f Metres) const
{
	// On a map: the drawn ground's height, from the sim's grid as the map view draws it (a trace would land on hedges
	// and roofs). The lit terrain (#221) adds a small undulation to the sim's heights, so ask the map view.
	if (const simcore::GameplayGrid* Grid = Subsystem ? Subsystem->GetGrid() : nullptr)
	{
		const AContentionMapView* MapView = Subsystem->GetMapView();
		const float HeightM = MapView ? MapView->DrawnGroundM(Metres.X, Metres.Y)
									  : ContentionMapMesh::GroundHeightM(*Grid, Metres.X, Metres.Y);
		return HeightM * CmPerMetre + ContentionMapMesh::GroundLiftCm;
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

void AContentionBattleView::SetPose(FSoldierView& View, EPose Pose, int32 Index)
{
	if (View.Pose == Pose || !View.Body)
	{
		return;
	}
	View.Pose = Pose;
	switch (Pose)
	{
	case EPose::Idle: View.Body->PlayAnimation(IdleAnim, true); break;
	case EPose::Walk: View.Body->PlayAnimation(WalkAnim, true); break;
	case EPose::Fire: View.Body->PlayAnimation(IdleAnim, true); break;
	case EPose::Dead:
		if (DeathAnims.Num() > 0)
		{
			View.Body->PlayAnimation(DeathAnims[Index % DeathAnims.Num()], false);
		}
		break;
	default: break;
	}
}

void AContentionBattleView::UpdateSoldier(int32 I, float Now, float DeltaSeconds)
{
	const simcore::World* Sim = Subsystem->GetSim();
	FSoldierView& V = Views[I];
	const uint32 S = static_cast<uint32>(I);
	const simcore::Vec2 Cur = Sim->soldierPosition(S);
	const FVector2f Prev = Subsystem->GetPrevPosition(S);
	const float Alpha = Subsystem->GetAlpha();
	const FVector2f P = FMath::Lerp(Prev, FVector2f(Cur.x, Cur.y), Alpha);
	if (FVector2f::DistSquared(P, V.LastTraced) > 0.25f)
	{
		V.GroundZ = GroundAt(P);
		V.LastTraced = P;
	}
	const bool Alive = Sim->soldierAlive(S);
	const float Speed = FVector2f::Distance(Prev, FVector2f(Cur.x, Cur.y)) / simcore::kTickSeconds;

	// Face the current target; otherwise the way we are walking.
	float WantYaw = V.Yaw;
	const uint32 Target = Sim->soldierTarget(S);
	if (Alive && Target != simcore::kNoTarget)
	{
		const simcore::Vec2 T = Sim->soldierPosition(Target);
		WantYaw = ContentionCoords::YawOf(T.x - Cur.x, T.y - Cur.y);
	}
	else if (Alive && Speed > WalkThresholdMps)
	{
		WantYaw = ContentionCoords::YawOf(Cur.x - Prev.X, Cur.y - Prev.Y);
	}
	V.Yaw = FMath::FixedTurn(V.Yaw, WantYaw, TurnDegPerSec * DeltaSeconds);
	const FVector Location = ContentionCoords::ToWorld(P, V.GroundZ);
	V.Location = Location;
	V.bPlaced = true;

	// Fog of war (hud.md 8.1): an enemy the local side does not spot is not drawn, nor one that died out of sight.
	const bool bShown =
		ContentionFog::IsShown(*Sim, Subsystem->GetFog(), UContentionSimSubsystem::GetLocalPlayer(), S);
	if (bShown != V.bShown)
	{
		V.bShown = bShown;
		if (V.Body)
		{
			V.Body->SetVisibility(bShown, true); // and the rifle
		}
		if (V.Vehicle)
		{
			V.Vehicle->SetVisibility(bShown, true);
		}
	}

	if (V.Body)
	{
		// Template mannequins face +Y, so turn them -90 degrees to face along the yaw.
		V.Body->SetWorldLocationAndRotation(Location, FRotator(0, V.Yaw - 90.f, 0));
		if (!Alive && Now >= V.DieAt)
		{
			SetPose(V, EPose::Dead, I);
		}
		else if (V.Pose != EPose::Fire || Now >= V.PoseUntil) // a firing soldier holds the pose a moment
		{
			SetPose(V, Speed > WalkThresholdMps ? EPose::Walk : EPose::Idle, I);
		}
	}
	else if (V.Vehicle)
	{
		V.Vehicle->SetWorldLocationAndRotation(Location, FRotator(0, V.Yaw, 0));
		if (!Alive && Now >= V.DieAt && V.Pose != EPose::Dead)
		{
			V.Pose = EPose::Dead;
			for (UMaterialInstanceDynamic* MID : V.Paint)
			{
				MID->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.02f, 0.02f, 0.02f));
			}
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
		Vfx->PresentStep(TConstArrayView<simcore::CombatEvent>(Events.GetData() + First, Count),
			ShooterSeen.Num() == Events.Num() ? TConstArrayView<bool>(ShooterSeen.GetData() + First, Count) : TConstArrayView<bool>(),
			static_cast<uint32>(Ticks[First]), Now, DeathDelay);
		for (const TPair<uint32, float>& D : DeathDelay)
		{
			if (Views.IsValidIndex(static_cast<int32>(D.Key)))
			{
				Views[D.Key].DieAt = Now + D.Value;
			}
		}
		First = Last + 1;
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
		const simcore::Vec2 A = Sim->soldierPosition(E.shooter);
		const simcore::Vec2 B = Sim->soldierPosition(E.target);
		const FSoldierView& From = Views[E.shooter];
		const FSoldierView& To = Views[E.target];
		const bool Heavy = Data->weapons[E.weapon].kind == simcore::WeaponKind::Cannon
			|| Data->weapons[E.weapon].kind == simcore::WeaponKind::Atgm;
		const FVector Muzzle = ContentionCoords::ToWorld(A.x, A.y, From.GroundZ + (From.Vehicle ? 210.f : 145.f));
		FVector Impact = ContentionCoords::ToWorld(B.x, B.y, To.GroundZ + (To.Vehicle ? 120.f : 110.f));
		const bool bOnCover = (E.type == simcore::CombatEventType::CoverHit || Stopped.Contains(EventIndex))
			&& Data->combat.has_value();
		if (bOnCover)
		{
			// Chest-high on the cover, at the ground height between the target and the shooter.
			const FVector2f P = ContentionImpacts::CoverImpactPoint(Subsystem->GetGrid(), *Data->combat,
				FVector2f(A.x, A.y), FVector2f(B.x, B.y));
			const float Along = FVector2f(B.x - A.x, B.y - A.y).Size();
			const float T = Along > 0.f ? 1.f - FVector2f(B.x - P.X, B.y - P.Y).Size() / Along : 1.f;
			Impact = ContentionCoords::ToWorld(P.X, P.Y, FMath::Lerp(From.GroundZ, To.GroundZ, T) + 100.f);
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
				// Hold the aimed pose while firing (MM_Rifle_Fire is additive: it needs an anim blueprint).
				SetPose(Shooter, EPose::Fire, static_cast<int32>(E.shooter));
				Shooter.PoseUntil = Now + 1.5f;
			}
		}
		else if (E.type == simcore::CombatEventType::Hit && Heavy && bDebugShots)
		{
			DrawDebugSphere(GetWorld(), Impact, 180.f, 12, FColor(255, 140, 40), false, 0.25f, 0, 4.f);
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

void AContentionBattleView::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Subsystem || !Subsystem->IsRunning() || !bAssetsReady)
	{
		return;
	}
	const float Now = GetWorld()->GetTimeSeconds();
	CreateViews();
	if (!bVfxTried)
	{
		bVfxTried = true;
		Vfx->Init(Subsystem, this); // logs and draws nothing if data/vfx.json or the /Game/Vfx assets are missing
	}
	DrawEvents(Now);
	int32 Hidden = 0;
	for (int32 I = 0; I < Views.Num(); ++I)
	{
		UpdateSoldier(I, Now, DeltaSeconds);
		Hidden += Views[I].bShown ? 0 : 1;
	}
	MaxHidden = FMath::Max(MaxHidden, Hidden);
	Vfx->Render(Now, DeltaSeconds);
	RecentShots.RemoveAll([Now](const FShotMark& M) { return Now - M.Time > 4.f; }); // the last few seconds

	// -ContentionSeconds=N runs for N game seconds then quits; with -ContentionCapture=DIR each frame is saved
	// as a PNG (slow: the game clock waits for every save). Logs real frame rate either way.
	if (WallStart == 0.0)
	{
		WallStart = FPlatformTime::Seconds();
	}
	++FrameCount;
	if (GBurstLeft > 0)
	{
		--GBurstLeft;
		FScreenshotRequest::RequestScreenshot(
			FPaths::Combine(GBurstDir, FString::Printf(TEXT("frame_%02d.png"), GBurstFrame++)), false, false);
	}
	else if (!CaptureDir.IsEmpty() && Now - StartTime >= CaptureFrom)
	{
		FScreenshotRequest::RequestScreenshot(
			FPaths::Combine(CaptureDir, FString::Printf(TEXT("frame_%05d.png"), CaptureFrame++)), false, false);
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
		UE_LOG(LogContention, Display, TEXT("%s"), *Vfx->Summary());
		FPlatformMisc::RequestExit(false, TEXT("ContentionBattleView"));
	}
}
