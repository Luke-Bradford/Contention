#include "ContentionBattleView.h"

#include "Animation/AnimSequence.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Contention.h"
#include "ContentionSimSubsystem.h"
#include "DrawDebugHelpers.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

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

constexpr float CmPerMetre = 100.f;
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
} // namespace

AContentionBattleView::AContentionBattleView()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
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

	Camera = GetWorld()->SpawnActor<ACameraActor>();
	Camera->GetCameraComponent()->SetFieldOfView(50.f);
	if (APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0))
	{
		PC->SetViewTarget(Camera);
	}
	FParse::Value(FCommandLine::Get(), TEXT("ContentionCapture="), CaptureDir);
	FParse::Value(FCommandLine::Get(), TEXT("ContentionSeconds="), CaptureSeconds);
	StartTime = GetWorld()->GetTimeSeconds();
}

void AContentionBattleView::EndPlay(const EEndPlayReason::Type Reason)
{
	// The camera is a separate actor: take it with us when a restarted battle replaces this view.
	if (Camera)
	{
		Camera->Destroy();
		Camera = nullptr;
	}
	Super::EndPlay(Reason);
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
	const FVector From(Metres.X * CmPerMetre, Metres.Y * CmPerMetre, 500000.0);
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
		WantYaw = FMath::RadiansToDegrees(FMath::Atan2(T.y - Cur.y, T.x - Cur.x));
	}
	else if (Alive && Speed > WalkThresholdMps)
	{
		WantYaw = FMath::RadiansToDegrees(FMath::Atan2(Cur.y - Prev.Y, Cur.x - Prev.X));
	}
	V.Yaw = FMath::FixedTurn(V.Yaw, WantYaw, TurnDegPerSec * DeltaSeconds);
	const FVector Location(P.X * CmPerMetre, P.Y * CmPerMetre, V.GroundZ);

	if (V.Body)
	{
		// Template mannequins face +Y, so turn them -90 degrees to face along the yaw.
		V.Body->SetWorldLocationAndRotation(Location, FRotator(0, V.Yaw - 90.f, 0));
		if (!Alive)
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
		if (!Alive && V.Pose != EPose::Dead)
		{
			V.Pose = EPose::Dead;
			for (UMaterialInstanceDynamic* MID : V.Paint)
			{
				MID->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.02f, 0.02f, 0.02f));
			}
		}
	}
}

void AContentionBattleView::DrawEvents(float Now)
{
	const simcore::World* Sim = Subsystem->GetSim();
	const simcore::DataTables* Data = Subsystem->GetData();
	for (const simcore::CombatEvent& E : Subsystem->ConsumeEvents())
	{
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
		const FVector Muzzle(A.x * CmPerMetre, A.y * CmPerMetre, From.GroundZ + (From.Vehicle ? 210.f : 145.f));
		const FVector Impact(B.x * CmPerMetre, B.y * CmPerMetre, To.GroundZ + (To.Vehicle ? 120.f : 110.f));
		if (E.type == simcore::CombatEventType::Shot)
		{
			DrawDebugLine(GetWorld(), Muzzle, Impact, Heavy ? FColor(255, 190, 90) : FColor(255, 230, 160), false,
				Heavy ? 0.12f : 0.05f, 0, Heavy ? 6.f : 1.5f);
			RecentShots.Add({Now, Impact}); // the receiving end: shots span hundreds of metres of empty ground
			FSoldierView& Shooter = Views[E.shooter];
			if (Shooter.Body && Sim->soldierAlive(E.shooter))
			{
				// Hold the aimed pose while firing (MM_Rifle_Fire is additive: it needs an anim blueprint).
				SetPose(Shooter, EPose::Fire, static_cast<int32>(E.shooter));
				Shooter.PoseUntil = Now + 1.5f;
			}
		}
		else if (E.type == simcore::CombatEventType::Hit && Heavy)
		{
			DrawDebugSphere(GetWorld(), Impact, 180.f, 12, FColor(255, 140, 40), false, 0.25f, 0, 4.f);
		}
	}
}

void AContentionBattleView::UpdateCamera(float Now)
{
	// Look where the shooting is (last few seconds of shots); before contact, the middle of the advancing
	// ADC line. Eased, so it never jerks, from close RTS height, slowly orbiting.
	const simcore::World* Sim = Subsystem->GetSim();
	RecentShots.RemoveAll([Now](const FShotMark& M) { return Now - M.Time > 4.f; });
	FVector Sum = FVector::ZeroVector;
	int32 N = 0;
	for (const FShotMark& M : RecentShots)
	{
		Sum += M.Where;
		++N;
	}
	if (N == 0)
	{
		for (int32 I = 0; I < Views.Num(); ++I)
		{
			const uint32 S = static_cast<uint32>(I);
			if (Sim->soldierAlive(S) && Sim->soldierOwner(S) == 0)
			{
				const simcore::Vec2 P = Sim->soldierPosition(S);
				Sum += FVector(P.x * CmPerMetre, P.y * CmPerMetre, Views[I].GroundZ);
				++N;
			}
		}
	}
	if (N == 0)
	{
		return;
	}
	const FVector Target = Sum / N;
	CamFocus = bCamFocusSet ? FMath::VInterpTo(CamFocus, Target, GetWorld()->GetDeltaSeconds(), 0.6f) : Target;
	bCamFocusSet = true;
	const float T = Now - StartTime;
	const float Orbit = FMath::DegreesToRadians(-150.f + T * 1.5f); // 1.5 deg/s around the focus
	const float Range = 60.f * CmPerMetre;
	const FVector Eye = CamFocus + FVector(FMath::Cos(Orbit) * Range, FMath::Sin(Orbit) * Range, 24.f * CmPerMetre);
	Camera->SetActorLocationAndRotation(Eye, (CamFocus - Eye).Rotation());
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
	DrawEvents(Now);
	for (int32 I = 0; I < Views.Num(); ++I)
	{
		UpdateSoldier(I, Now, DeltaSeconds);
	}
	UpdateCamera(Now);

	// -ContentionSeconds=N runs for N game seconds then quits; with -ContentionCapture=DIR each frame is saved
	// as a PNG (slow: the game clock waits for every save). Logs real frame rate either way.
	if (WallStart == 0.0)
	{
		WallStart = FPlatformTime::Seconds();
	}
	++FrameCount;
	if (!CaptureDir.IsEmpty())
	{
		FScreenshotRequest::RequestScreenshot(
			FPaths::Combine(CaptureDir, FString::Printf(TEXT("frame_%05d.png"), CaptureFrame++)), false, false);
	}
	if (CaptureSeconds > 0.f && Now - StartTime >= CaptureSeconds)
	{
		const double Wall = FPlatformTime::Seconds() - WallStart;
		UE_LOG(LogContention, Display, TEXT("Battle view done: %d frames in %.1f s wall clock = %.1f fps%s%s"),
			FrameCount, Wall, FrameCount / Wall, CaptureDir.IsEmpty() ? TEXT("") : TEXT(", frames in "), *CaptureDir);
		FPlatformMisc::RequestExit(false, TEXT("ContentionBattleView"));
	}
}
