// The crossing test's HUD (docs/design/crossing.md 7, U-CROSS #1257): the exit zone outlined on the ground, each listed
// wounded man's countdown over him (over his carrier while he rides), the listed vehicle's "MUST CROSS" marker, and the
// objective panel under the top bar. The words and states come from ContentionCrossingHud, which only reads the sim.

#include "ContentionBattleView.h"
#include "ContentionCoords.h"
#include "ContentionCrossingHud.h"
#include "ContentionFog.h"
#include "ContentionHUD.h"
#include "ContentionHudSettings.h"
#include "ContentionSimSubsystem.h"
#include "Engine/Canvas.h"
#include "simcore/victory.h"
#include "simcore/world.h"

namespace
{
const FLinearColor White(1.f, 1.f, 1.f, 1.f);
const FLinearColor ZoneColour(0.35f, 0.85f, 0.45f, 1.f); // the friendly lines: green, apart from both sides' colours
const FLinearColor LostColour(0.55f, 0.55f, 0.55f, 1.f);
constexpr float ZoneStepMetres = 4.f;       // the outline follows the ground in steps this long
constexpr float ZoneLiftCm = 30.f;          // above the drawn ground, so the line is not buried in it
constexpr float ZoneFillOpacity = 0.08f;
constexpr float ZoneLabelUpCm = 400.f;
constexpr float WoundedLabelUpCm = 230.f;   // over a man lying or carried
constexpr float VehicleLabelUpCm = 520.f;   // over a carrier's roof: where the wounded men aboard are listed
constexpr float VehicleMarkDownPixels = 36.f; // the must-cross mark, this far (reference px) under the hull's ground point
constexpr float PanelWidthPixels = 300.f;
constexpr float PanelPadPixels = 8.f;

FLinearColor Lin(const FColor& C)
{
	return FLinearColor(C);
}

FLinearColor WithAlpha(FLinearColor C, float A)
{
	C.A = A;
	return C;
}
} // namespace

FLinearColor AContentionHUD::CrossingMarkColour(const ContentionCrossingHud::FWoundedMark& Mark) const
{
	using ContentionCrossingHud::EWoundedState;
	switch (Mark.State)
	{
	case EWoundedState::Treated:
		return ZoneColour;
	case EWoundedState::Lost:
		return LostColour;
	case EWoundedState::Waiting:
	case EWoundedState::Carried:
	case EWoundedState::Aboard:
		break;
	}
	return ContentionCrossingHud::IsUrgent(Mark) ? Lin(HudSettings->BrokenColour) : White;
}

void AContentionHUD::DrawCrossingGround(const UContentionSimSubsystem& Sim)
{
	const AContentionBattleView* View = Sim.GetBattleView();
	const simcore::World& World = *Sim.GetSim();
	const simcore::CrossingConfig* Crossing = World.crossing();
	if (!View || !Crossing || Crossing->exitZone.size() < 3)
	{
		return;
	}
	// The exit zone: its polygon (whole map metres) on the drawn ground, edge by edge in ZoneStepMetres steps.
	const auto OnGround = [View](FVector2f M, float UpCm) { return ContentionCoords::ToWorld(M, View->GroundAt(M) + UpCm); };
	const float Thick = FMath::Max(1.f, Px(HudSettings->PointLinePixels));
	TArray<FVector2D> Outline;
	bool bAllVisible = true;
	FVector2f Sum = FVector2f::ZeroVector;
	const int32 Corners = static_cast<int32>(Crossing->exitZone.size());
	for (int32 C = 0; C < Corners; ++C)
	{
		const simcore::MapPoint& P0 = Crossing->exitZone[C];
		const simcore::MapPoint& P1 = Crossing->exitZone[(C + 1) % Corners];
		const FVector2f A(static_cast<float>(P0.x), static_cast<float>(P0.y));
		const FVector2f B(static_cast<float>(P1.x), static_cast<float>(P1.y));
		Sum += A;
		const int32 Steps = FMath::Max(1, FMath::CeilToInt(FVector2f::Distance(A, B) / ZoneStepMetres));
		FVector Prev = OnGround(A, ZoneLiftCm);
		for (int32 K = 1; K <= Steps; ++K)
		{
			const FVector Here = OnGround(FMath::Lerp(A, B, static_cast<float>(K) / Steps), ZoneLiftCm);
			DrawWorldLine(Prev, Here, ZoneColour, 0.f, 0.f, Thick);
			Prev = Here;
		}
		const FVector S = Project(OnGround(A, ZoneLiftCm), false);
		bAllVisible = bAllVisible && S.Z > 0.f;
		Outline.Add(FVector2D(S.X, S.Y));
	}
	const FVector2f Centre = Sum / static_cast<float>(Corners);
	const FVector CentreScreen = Project(OnGround(Centre, ZoneLiftCm), false);
	if (bAllVisible && CentreScreen.Z > 0.f)
	{
		FillPolygon(Outline, FVector2D(CentreScreen.X, CentreScreen.Y), WithAlpha(ZoneColour, ZoneFillOpacity));
	}
	DrawWorldText(TEXT("EXIT ZONE"), OnGround(Centre, ZoneLabelUpCm), ZoneColour);

	// The marks over the men and the vehicle: only for the local player's own crossing (an enemy's wounded are not his to
	// see, hud.md 8.1).
	if (Crossing->side != UContentionSimSubsystem::GetLocalPlayer())
	{
		return;
	}
	for (uint32 K = 0; K < Crossing->vehicles.size(); ++K)
	{
		FVector At;
		if (View->GetSquadLocation(Crossing->vehicles[K], At))
		{
			const simcore::World::CrossingVehicle State = World.crossingVehicleState(K);
			const FLinearColor Colour = State == simcore::World::CrossingVehicle::Lost ? Lin(HudSettings->BrokenColour)
				: State == simcore::World::CrossingVehicle::Across					   ? ZoneColour
																					   : White;
			// Under the hull on screen: its squad icon and seat count sit over the roof.
			DrawWorldText(ContentionCrossingHud::VehicleMarkText(static_cast<uint8>(State)), At, Colour, Px(VehicleMarkDownPixels));
		}
	}
	// Each pending man over himself, or over his carrier while aboard (a passenger is not drawn, transport.md 13); several
	// men aboard one carrier stack upwards. Treated and lost men are only on the panel.
	TMap<uint32, int32> StackedOnCarrier;
	for (const ContentionCrossingHud::FWoundedMark& Mark : ContentionCrossingHud::WoundedMarks(World))
	{
		using ContentionCrossingHud::EWoundedState;
		if (Mark.State == EWoundedState::Treated || Mark.State == EWoundedState::Lost)
		{
			continue;
		}
		FVector At;
		float Up = WoundedLabelUpCm;
		if (Mark.State == EWoundedState::Aboard)
		{
			if (!View->GetSquadLocation(Mark.Carrier, At))
			{
				continue;
			}
			int32& Stack = StackedOnCarrier.FindOrAdd(Mark.Carrier);
			Up = VehicleLabelUpCm + 120.f * static_cast<float>(++Stack);
		}
		else if (Mark.Soldier == MAX_uint32 || !View->GetSoldierLocation(Mark.Soldier, At))
		{
			continue;
		}
		DrawWorldText(ContentionCrossingHud::WoundedLabel(Mark), At + FVector(0.f, 0.f, Up), CrossingMarkColour(Mark));
	}
}

void AContentionHUD::DrawCrossingPanel(const simcore::World& World)
{
	// Top right, under the top bar: the objective in a few lines, the same states as the marks (crossing.md 7).
	const simcore::CrossingConfig* Crossing = World.crossing();
	if (!Crossing)
	{
		return;
	}
	const TArray<ContentionCrossingHud::FWoundedMark> Marks = ContentionCrossingHud::WoundedMarks(World);
	const ContentionCrossingHud::FCounts Counts = ContentionCrossingHud::CountsFor(Marks, static_cast<int32>(Crossing->woundedNeeded));
	struct FLine
	{
		FString Text;
		FLinearColor Colour;
	};
	TArray<FLine> Lines;
	Lines.Add({TEXT("CROSSING: vehicle and wounded to the exit zone"), White});
	Lines.Add({ContentionCrossingHud::CountsText(Counts), White});
	for (uint32 K = 0; K < Crossing->vehicles.size(); ++K)
	{
		const simcore::World::CrossingVehicle State = World.crossingVehicleState(K);
		const uint32 Squad = Crossing->vehicles[K];
		const FString Name = Names.IsValidIndex(static_cast<int32>(Squad)) ? Names[Squad].Name : FString::Printf(TEXT("Vehicle %u"), Squad);
		Lines.Add({FString::Printf(TEXT("%s: %s"), *Name, *ContentionCrossingHud::VehicleMarkText(static_cast<uint8>(State)).ToLower()),
			State == simcore::World::CrossingVehicle::Lost ? Lin(HudSettings->BrokenColour)
			: State == simcore::World::CrossingVehicle::Across ? ZoneColour
																 : White});
	}
	using ContentionCrossingHud::EWoundedState;
	for (const ContentionCrossingHud::FWoundedMark& Mark : Marks)
	{
		const TCHAR* Where = Mark.State == EWoundedState::Carried ? TEXT(" (carried)")
			: Mark.State == EWoundedState::Aboard				   ? TEXT(" (aboard)")
																   : TEXT("");
		Lines.Add({ContentionCrossingHud::WoundedLabel(Mark) + Where, CrossingMarkColour(Mark)});
	}
	const float Pad = Px(PanelPadPixels);
	const float W = Px(PanelWidthPixels);
	float H = Pad;
	for (const FLine& L : Lines)
	{
		H += TextSizePx(L.Text, HudSettings->NamePixels).Y + Px(2.f);
	}
	H += Pad;
	const float X = Canvas->ClipX - Px(HudSettings->MarginPixels) - W;
	const float Top = Px(HudSettings->TopBarPixels) + Px(HudSettings->MarginPixels);
	DrawRect(Lin(HudSettings->PanelColour), X, Top, W, H);
	DrawRect(ZoneColour, X, Top, Px(4.f), H); // a stripe in the zone's colour
	Hits.Add({FBox2D(FVector2D(X, Top), FVector2D(X + W, Top + H)), {FContentionHudHit::EKind::Panel}});
	float Y = Top + Pad;
	for (const FLine& L : Lines)
	{
		DrawTextPx(L.Text, X + Pad + Px(4.f), Y, HudSettings->NamePixels, L.Colour);
		Y += TextSizePx(L.Text, HudSettings->NamePixels).Y + Px(2.f);
	}
}
