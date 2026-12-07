#include "ContentionHUD.h"

#include "Camera/PlayerCameraManager.h"
#include "Contention.h"
#include "ContentionOverlay.h"
#include "ContentionBattleView.h"
#include "ContentionPlayerController.h"
#include "ContentionSimSubsystem.h"
#include "Engine/Canvas.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace
{
constexpr float CmPerMetre = 100.f;
constexpr float LinePixels = 2.f;
constexpr int32 RingSegments = 20;
constexpr float OrderFlashSeconds = 0.8f;
const FLinearColor SelectedColour(0.35f, 0.9f, 0.47f, 1.f);
const FLinearColor OrderColour(0.95f, 0.86f, 0.35f, 1.f);

bool IsVehicleSoldier(const simcore::World& Sim, const simcore::DataTables* Data, uint32 Soldier)
{
	const uint32 Type = Sim.soldierUnitType(Soldier);
	if (!Data || Type >= Data->units.size())
	{
		return false;
	}
	const simcore::UnitClass C = Data->units[Type].unitClass;
	return C != simcore::UnitClass::Infantry && C != simcore::UnitClass::Engineer;
}
} // namespace

void AContentionHUD::BeginPlay()
{
	Super::BeginPlay();
	FString Start;
	if (FParse::Value(FCommandLine::Get(), TEXT("ContentionOverlay="), Start, false))
	{
		TArray<FString> Tokens;
		Start.ParseIntoArray(Tokens, TEXT(","));
		for (FString& Token : Tokens)
		{
			Token = TEXT("+") + Token.TrimStartAndEnd(); // on, never toggled off
		}
		FString Error;
		if (const TOptional<uint32> Mask = ContentionOverlay::ApplyTokens(Tokens, ContentionOverlay::GetMask(), Error))
		{
			ContentionOverlay::SetMask(*Mask);
			UE_LOG(LogContention, Display, TEXT("Overlays: %s"), *ContentionOverlay::Describe(*Mask));
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("-ContentionOverlay: %s (names: %s)"), *Error,
				*ContentionOverlay::Describe(ContentionOverlay::All));
		}
	}
}

void AContentionHUD::DrawHUD()
{
	Super::DrawHUD();
	DrawOverlays(); // under the selection, so the rings stay readable
	DrawSelection();
	DrawDragBox();
}

float AContentionHUD::CmPerPixelAt(const FVector& Where) const
{
	const APlayerCameraManager* Camera = PlayerOwner ? PlayerOwner->PlayerCameraManager.Get() : nullptr;
	if (!Camera || !Canvas || Canvas->ClipX <= 0.f)
	{
		return 1.f;
	}
	const float Distance = FVector::Dist(Camera->GetCameraLocation(), Where);
	return 2.f * Distance * FMath::Tan(FMath::DegreesToRadians(Camera->GetFOVAngle() * 0.5f)) / Canvas->ClipX;
}

void AContentionHUD::DrawWorldLine(const FVector& A, const FVector& B, const FLinearColor& Colour)
{
	const FVector SA = Project(A, false);
	const FVector SB = Project(B, false);
	if (SA.Z > 0.f && SB.Z > 0.f) // Z <= 0: behind the camera
	{
		DrawLine(SA.X, SA.Y, SB.X, SB.Y, Colour, LinePixels);
	}
}

void AContentionHUD::DrawGroundRing(const FVector& Where, float RadiusPixels, float MinRadiusCm,
	const FLinearColor& Colour)
{
	const float Radius = FMath::Max(MinRadiusCm, RadiusPixels * CmPerPixelAt(Where));
	FVector Prev = Where + FVector(Radius, 0.f, 0.f);
	for (int32 I = 1; I <= RingSegments; ++I)
	{
		const float Angle = 2.f * PI * I / RingSegments;
		const FVector Next = Where + FVector(Radius * FMath::Cos(Angle), Radius * FMath::Sin(Angle), 0.f);
		DrawWorldLine(Prev, Next, Colour);
		Prev = Next;
	}
}

void AContentionHUD::DrawSelection()
{
	const AContentionPlayerController* PC = Cast<AContentionPlayerController>(PlayerOwner);
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const AContentionBattleView* View = Sim && Sim->IsRunning() ? Sim->GetBattleView() : nullptr;
	if (!PC || !View)
	{
		return;
	}
	const simcore::World& World = *Sim->GetSim();
	const simcore::DataTables* Data = Sim->GetData();
	for (uint32 Q : PC->GetSelection())
	{
		if (Q >= World.squads().size())
		{
			continue; // the controller drops it next tick
		}
		const simcore::Squad& S = World.squads()[Q];
		for (uint32 M : S.members)
		{
			FVector Where;
			if (World.soldierAlive(M) && View->GetSoldierLocation(M, Where))
			{
				const bool bVehicle = IsVehicleSoldier(World, Data, M);
				DrawGroundRing(Where, bVehicle ? 22.f : 8.f, bVehicle ? 420.f : 60.f, SelectedColour);
			}
		}
		// Where the squad is going: the sim's destination, drawn at the leader's ground height (no ground is drawn
		// there to trace yet).
		FVector From;
		if (S.moving && S.leader != simcore::kNoSoldier && View->GetSoldierLocation(S.leader, From))
		{
			const FVector To(S.destination.x * CmPerMetre, S.destination.y * CmPerMetre, From.Z);
			DrawWorldLine(From, To, SelectedColour * FLinearColor(1.f, 1.f, 1.f, 0.6f));
			DrawGroundRing(To, 5.f, 100.f, SelectedColour);
		}
	}
	FVector OrderWhere;
	float Age = 0.f;
	if (PC->GetLastOrder(OrderWhere, Age) && Age < OrderFlashSeconds)
	{
		// The order flash grows and fades.
		const float T = Age / OrderFlashSeconds;
		DrawGroundRing(OrderWhere, FMath::Lerp(10.f, 22.f, T), 100.f, OrderColour * FLinearColor(1.f, 1.f, 1.f, 1.f - T));
	}
}

void AContentionHUD::DrawDragBox()
{
	const AContentionPlayerController* PC = Cast<AContentionPlayerController>(PlayerOwner);
	FVector2D A;
	FVector2D B;
	if (!PC || !PC->GetDragBox(A, B))
	{
		return;
	}
	const FVector2D Min(FMath::Min(A.X, B.X), FMath::Min(A.Y, B.Y));
	const FVector2D Size = FVector2D(FMath::Max(A.X, B.X), FMath::Max(A.Y, B.Y)) - Min;
	DrawRect(SelectedColour * FLinearColor(1.f, 1.f, 1.f, 0.12f), Min.X, Min.Y, Size.X, Size.Y);
	const FLinearColor Edge = SelectedColour * FLinearColor(1.f, 1.f, 1.f, 0.9f);
	DrawLine(Min.X, Min.Y, Min.X + Size.X, Min.Y, Edge, 1.5f);
	DrawLine(Min.X, Min.Y + Size.Y, Min.X + Size.X, Min.Y + Size.Y, Edge, 1.5f);
	DrawLine(Min.X, Min.Y, Min.X, Min.Y + Size.Y, Edge, 1.5f);
	DrawLine(Min.X + Size.X, Min.Y, Min.X + Size.X, Min.Y + Size.Y, Edge, 1.5f);
}
