#include "ContentionSmokePlume.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Contention.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Math/RandomStream.h"

namespace
{
const TCHAR* const PlanePath = TEXT("/Engine/BasicShapes/Plane.Plane"); // 100 x 100 cm, normal +Z
const TCHAR* const PuffPath = TEXT("/Game/Vfx/M_VfxPuff.M_VfxPuff");    // setup_vfx.py: custom data 0-2 colour, 3 alpha, 4-5 cell
constexpr int32 CustomFloats = 6;
constexpr float CmPerMetre = 100.f;
// The puff's life: fade in over the first FadeInT, out over the rest; the column's shape exponents (rise is quick at the
// foot, the lean grows with height).
constexpr float FadeInT = 0.06f;
constexpr float FadeOutPower = 1.3f;
constexpr float RisePower = 0.8f;
constexpr float DriftPower = 1.4f;
constexpr float SwayPeriodS = 18.f;
} // namespace

AContentionSmokePlume::AContentionSmokePlume()
{
	PrimaryActorTick.bCanEverTick = true;
	Ism = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Puffs"));
	SetRootComponent(Ism);
	Ism->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Ism->SetCastShadow(false);
	Ism->SetCanEverAffectNavigation(false);
	Ism->bAffectDistanceFieldLighting = false;
	Ism->bNeverDistanceCull = true;
	Ism->SetTranslucentSortPriority(1);
	Ism->SetNumCustomDataFloats(CustomFloats);
}

void AContentionSmokePlume::BeginPlay()
{
	Super::BeginPlay();
	UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, PlanePath);
	UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, PuffPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Plane || !Mat)
	{
		UE_LOG(LogContention, Warning, TEXT("Smoke plume %s: /Game/Vfx/M_VfxPuff missing (run setup_vfx.py); not drawn"), *GetName());
		SetActorTickEnabled(false);
		return;
	}
	Ism->SetStaticMesh(Plane);
	Ism->SetMaterial(0, Mat);
	FRandomStream R(Seed);
	const int32 N = FMath::Clamp(PuffCount, 1, 400);
	Puffs.Reset(N);
	for (int32 I = 0; I < N; ++I)
	{
		FPuff P;
		P.Phase = (I + R.FRandRange(0.f, 0.9f)) / N; // evenly spread over the column's life, jittered
		P.Scatter = FVector2D(R.FRandRange(-1.f, 1.f), R.FRandRange(-1.f, 1.f));
		P.Roll = R.FRandRange(0.f, 360.f);
		P.Spin = R.FRandRange(-4.f, 4.f);
		P.Cell = R.RandRange(0, 3);
		P.Wobble = R.FRandRange(0.f, 2.f * UE_PI);
		P.Size = R.FRandRange(0.45f, 1.25f);
		P.Gap = R.FRandRange(0.f, 1.f);
		P.Lift = R.FRandRange(-1.f, 1.f);
		Puffs.Add(P);
	}
	TArray<FTransform> Parked;
	Parked.Init(FTransform(FQuat::Identity, GetActorLocation(), FVector(0.001f)), N);
	Ism->AddInstances(Parked, false, true, false);
}

void AContentionSmokePlume::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	if (!PC || !PC->PlayerCameraManager || Puffs.IsEmpty() || Ism->GetInstanceCount() != Puffs.Num())
	{
		return;
	}
	const FVector Eye = PC->PlayerCameraManager->GetCameraLocation();
	const FRotationMatrix CamM(PC->PlayerCameraManager->GetCameraRotation());
	const FVector Forward = CamM.GetUnitAxis(EAxis::X);
	const FVector Right = CamM.GetUnitAxis(EAxis::Y);
	const FVector Up = CamM.GetUnitAxis(EAxis::Z);

	// The properties are editable at runtime, where ClampMin does not apply: keep the arithmetic below finite.
	const float Life = FMath::Max(LifeS, 0.1f);
	const float Height = FMath::Max(HeightM, 0.f);
	const float Now = GetWorld()->GetTimeSeconds();
	const float Yaw = FMath::DegreesToRadians(WindYawDeg);
	const FVector Wind(FMath::Cos(Yaw), FMath::Sin(Yaw), 0.f);
	const FVector Across(-Wind.Y, Wind.X, 0.f);
	const FVector Foot = GetActorLocation();
	const float Rag = FMath::Clamp(Raggedness, 0.f, 1.f);
	const float BaseCm = FMath::Max(BaseRadiusM, 0.01f) * CmPerMetre;
	const float TopCm = FMath::Max(TopRadiusM, 0.01f) * CmPerMetre;

	struct FDrawn
	{
		FTransform Xf;
		float Data[CustomFloats];
		float Dist;
	};
	TArray<FDrawn> Drawn;
	Drawn.Reserve(Puffs.Num());
	for (const FPuff& P : Puffs)
	{
		const float T = FMath::Frac(P.Phase + Now / Life);
		const float Radius = FMath::Lerp(BaseCm, TopCm, FMath::Sqrt(T)) * FMath::Lerp(1.f, P.Size, Rag);
		const float Sway = FMath::Sin(Now * 2.f * UE_PI / SwayPeriodS + P.Wobble + T * 5.f) * (BaseCm + T * TopCm) * 0.5f;
		FVector Pos = Foot;
		Pos.Z += BaseCm * 0.5f + Height * CmPerMetre * FMath::Pow(T, RisePower);
		Pos += Wind * (DriftM * CmPerMetre * FMath::Pow(T, DriftPower));
		Pos += Across * (Sway + P.Scatter.X * BaseCm * (1.f - T)) + Wind * (P.Scatter.Y * BaseCm * (1.f - T));
		// A ragged column wanders: the scatter widens with height, so the ribbon breaks into clumps as it rises.
		Pos += Across * (P.Scatter.X * TopCm * Rag * T * 0.9f) + FVector(0.f, 0.f, P.Lift * TopCm * Rag * T * 0.6f);

		const float Rad = FMath::DegreesToRadians(P.Roll + P.Spin * Now);
		const FVector X = Right * FMath::Cos(Rad) + Up * FMath::Sin(Rad);
		const float S = Radius * 2.f / 100.f;
		const float In = FMath::Min(1.f, T / FadeInT);
		const float Thinned = P.Gap < Rag * 0.5f ? FMath::Lerp(1.f, 0.25f, Rag) : 1.f; // a gap in the column
		const float Alpha = Opacity * In * FMath::Pow(1.f - T, FadeOutPower) * Thinned;
		const FLinearColor C = FMath::Lerp(FootColour, TopColour, T);

		FDrawn& D = Drawn.AddDefaulted_GetRef();
		D.Xf = FTransform(FRotationMatrix::MakeFromXZ(X, -Forward).ToQuat(), Pos, FVector(S, S, 1.f));
		D.Data[0] = C.R;
		D.Data[1] = C.G;
		D.Data[2] = C.B;
		D.Data[3] = Alpha;
		D.Data[4] = (P.Cell % 2) * 0.5f;
		D.Data[5] = (P.Cell / 2) * 0.5f;
		D.Dist = static_cast<float>(FVector::Dist(Pos, Eye));
	}
	// Translucent puffs draw in instance order: far to near.
	Drawn.Sort([](const FDrawn& A, const FDrawn& B) { return A.Dist > B.Dist; });
	TArray<FTransform> Xf;
	TArray<float> Data;
	Xf.Reserve(Drawn.Num());
	Data.Reserve(Drawn.Num() * CustomFloats);
	for (const FDrawn& D : Drawn)
	{
		Xf.Add(D.Xf);
		Data.Append(D.Data, CustomFloats);
	}
	Ism->BatchUpdateInstancesTransforms(0, Xf, true, false, true); // the render state is dirtied once, by SetCustomData
	Ism->SetCustomData(0, Xf.Num() - 1, Data, true);
}
