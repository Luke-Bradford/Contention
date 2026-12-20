// Victory HUD (#129; docs/design/hud.md 7.5 and 9, scenarios.md 7): capture points on the ground, the top bar (tickets,
// bleed, clock, point chips), point toasts and the end-of-match banner. Everything here reads simcore's victory API
// (World::victory, pointStatus, sideTickets, ticksRemaining, matchOutcome) and its PointCaptured / PointNeutralised /
// MatchEnded events; it decides nothing (CLAUDE.md rule 3). The formatting rules are in ContentionHudModel.h, tested on
// their own (T-HUD-9 and Contention.Hud.Points / Banner).
//
// The toast feed (hud.md 9.2, #140) is drawn here too: the point toasts, the vehicle damage lines (#151), breaches,
// collapses and garrisons, and the feed's own news (ContentionToasts.h: under fire, broken, rallied, lost, enemy vehicle
// spotted, enemy squad destroyed). Each line keeps a jump point; a click on it, or Space for the newest, centres the
// camera there (AContentionPlayerController).

#include "CanvasItem.h"
#include "CanvasTypes.h"
#include "ContentionBreach.h"
#include "ContentionCoords.h"
#include "ContentionCrossingHud.h"
#include "ContentionBuildingFire.h"
#include "ContentionBuildingHud.h"
#include "ContentionArcs.h"
#include "ContentionHUD.h"
#include "ContentionHudSettings.h"
#include "ContentionMapMesh.h"
#include "ContentionMapView.h"
#include "ContentionOrderSettings.h"
#include "ContentionSimSubsystem.h"
#include "ContentionToasts.h"
#include "ContentionWeather.h"
#include "Engine/Canvas.h"
#include "Engine/World.h"
#include "simcore/victory.h"
#include "simcore/world.h"

using namespace ContentionHud;

namespace
{
using ContentionCoords::CmPerMetre;
const FLinearColor White(1.f, 1.f, 1.f, 1.f);
const FLinearColor Track(0.08f, 0.08f, 0.08f, 0.9f); // the empty part of a ticket bar or meter ring
constexpr int32 GroundSegments = 48;  // a capture circle on the ground
constexpr int32 ChipSegments = 20;    // a chip's disc and ring on screen
constexpr float PadPixels = 8.f;      // between the pieces of the top bar (reference px)
constexpr float ChipRingGapPixels = 2.5f; // the meter ring sits this far outside a chip's disc
constexpr float BannerWidthPixels = 440.f;
constexpr float BannerHeightPixels = 128.f;
constexpr float BannerStripePixels = 4.f;

FLinearColor Lin(const FColor& C)
{
	return FLinearColor::FromSRGBColor(C);
}

FLinearColor WithAlpha(FLinearColor C, float A)
{
	C.A *= A;
	return C;
}

FString PointName(const simcore::VictoryConfig& V, uint32 P)
{
	return FString(UTF8_TO_TCHAR(V.points[P].name.c_str()));
}

// Screen-space points on an arc round Centre: from straight up, clockwise, Fraction of a turn.
TArray<FVector2D> ScreenArc(FVector2D Centre, float Radius, float Fraction, int32 Segments)
{
	TArray<FVector2D> Out;
	const int32 N = FMath::Max(1, FMath::CeilToInt(Segments * Fraction));
	for (int32 I = 0; I <= N; ++I)
	{
		const double A = -HALF_PI + 2.0 * PI * Fraction * I / N; // screen y points down: increasing = clockwise
		Out.Add(Centre + Radius * FVector2D(FMath::Cos(A), FMath::Sin(A)));
	}
	return Out;
}
} // namespace

int32 AContentionHUD::LocalSide(const simcore::World& World) const
{
	const simcore::VictoryConfig* V = World.victory();
	const int32 Local = GetDefault<UContentionOrderSettings>()->LocalPlayer;
	if (!V)
	{
		return INDEX_NONE;
	}
	return Local == static_cast<int32>(V->sideA) ? 0 : Local == static_cast<int32>(V->sideB) ? 1 : INDEX_NONE;
}

FLinearColor AContentionHUD::SideColour(const simcore::World& World, int32 Side) const
{
	const simcore::VictoryConfig* V = World.victory();
	const int32 Player = !V ? INDEX_NONE : Side == 0 ? static_cast<int32>(V->sideA) : static_cast<int32>(V->sideB);
	return PlayerColours.IsValidIndex(Player) ? PlayerColours[Player] : Lin(HudSettings->NoFactionColour);
}

FLinearColor AContentionHUD::PointColour(const simcore::World& World, simcore::PointOwner Holder) const
{
	switch (Holder)
	{
	case simcore::PointOwner::A:
		return SideColour(World, 0);
	case simcore::PointOwner::B:
		return SideColour(World, 1);
	case simcore::PointOwner::None:
		break;
	}
	return Lin(HudSettings->NeutralPointColour);
}

bool AContentionHUD::IsContestedFlashOn() const
{
	return FMath::Frac(GetWorld()->GetRealTimeSeconds() * HudSettings->ContestedFlashHz) < 0.5f;
}

void AContentionHUD::FillPolygon(TConstArrayView<FVector2D> Ring, FVector2D Centre, const FLinearColor& Colour)
{
	// A translucent fan from Centre (canvas lines are opaque; triangles take the alpha).
	TArray<FCanvasUVTri> Tris;
	for (int32 I = 0; I < Ring.Num(); ++I)
	{
		FCanvasUVTri T;
		T.V0_Pos = Centre;
		T.V1_Pos = Ring[I];
		T.V2_Pos = Ring[(I + 1) % Ring.Num()];
		T.V0_Color = T.V1_Color = T.V2_Color = Colour;
		Tris.Add(T);
	}
	FCanvasTriangleItem Item(Tris, GWhiteTexture);
	Item.BlendMode = SE_BLEND_Translucent;
	Canvas->DrawItem(Item);
}

void AContentionHUD::DrawPolyline(TConstArrayView<FVector2D> Points, const FLinearColor& Colour, float Thickness,
	bool bClosed)
{
	const int32 N = Points.Num();
	for (int32 I = 0; I + 1 < N + (bClosed ? 1 : 0); ++I)
	{
		const FVector2D& A = Points[I];
		const FVector2D& B = Points[(I + 1) % N];
		DrawLine(A.X, A.Y, B.X, B.Y, Colour, Thickness);
	}
}

void AContentionHUD::TakeMatchEvents(UContentionSimSubsystem& Sim)
{
	const simcore::World& World = *Sim.GetSim();
	const float Now = GetWorld()->GetRealTimeSeconds();
	if (VictoryBattle != Sim.GetBattleSerial())
	{
		// A new battle: nothing carried over.
		VictoryBattle = Sim.GetBattleSerial();
		Toasts.Reset();
		ContactClock.Reset();
		ScreenFlashUntil.Reset();
		ReaimFlashUntil.Reset();
		for (int32 Side = 0; Side < 2; ++Side)
		{
			SeenTickets[Side] = World.sideTickets(Side);
			PulseUntil[Side] = 0.f;
		}
	}
	const TArray<simcore::CombatEvent> Events = Sim.ConsumeMatchEvents();
	// Vehicle damage (#151) and breaches (#450) first: they need no victory block.
	for (const simcore::CombatEvent& E : Events)
	{
		if (E.type == simcore::CombatEventType::VehicleDamaged || E.type == simcore::CombatEventType::CrewBailed)
		{
			TakeVehicleEvent(Sim, E, Now);
		}
		else if (E.type == simcore::CombatEventType::Breached)
		{
			TakeBreachEvent(Sim, E, Now);
		}
		else if (E.type == simcore::CombatEventType::ArcReaim && E.squad < World.squads().size())
		{
			// arcs.md 10 H-5: the team turned to face its shooter: its icon flashes (the fan swings with the men).
			if (ReaimFlashUntil.Num() <= static_cast<int32>(E.squad))
			{
				ReaimFlashUntil.SetNumZeroed(static_cast<int32>(E.squad) + 1);
			}
			ReaimFlashUntil[E.squad] = Now + ContentionArcs::ReaimFlashSeconds;
		}
		else if (E.type == simcore::CombatEventType::SmokeLaunched && E.drill && E.squad < World.squads().size())
		{
			// drills.md 10 H-7: the squad's own drill threw a grenade: its SCREEN cloud flashes.
			if (ScreenFlashUntil.Num() <= static_cast<int32>(E.squad))
			{
				ScreenFlashUntil.SetNumZeroed(static_cast<int32>(E.squad) + 1);
			}
			ScreenFlashUntil[E.squad] = Now + ContentionDrillHud::ScreenFlashSeconds;
		}
	}
	TakeCollapseNews(Sim, Now);
	TakeGarrisonNews(Sim, Now);
	TakeFireNews(Sim, Now);
	TakeToastNews(Sim, Now);
	const simcore::VictoryConfig* V = World.victory();
	if (!V)
	{
		return;
	}
	// A bleeding side's bar pulses once each time it loses tickets (hud.md 9.1).
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const uint32 Tickets = World.sideTickets(Side);
		if (Tickets < SeenTickets[Side])
		{
			PulseUntil[Side] = Now + HudSettings->BleedPulseSeconds;
		}
		SeenTickets[Side] = Tickets;
	}
	const int32 Local = GetDefault<UContentionOrderSettings>()->LocalPlayer;
	const int32 Own = LocalSide(World);
	const FLinearColor OwnColour = Own == INDEX_NONE ? White : SideColour(World, Own);
	const FLinearColor EnemyColour = Own == INDEX_NONE ? White : SideColour(World, 1 - Own);
	for (const simcore::CombatEvent& E : Events)
	{
		if (E.point >= V->points.size()
			|| (E.type != simcore::CombatEventType::PointCaptured && E.type != simcore::CombatEventType::PointNeutralised))
		{
			continue; // MatchEnded: the banner reads the outcome itself
		}
		const bool bOurs = static_cast<int32>(E.player) == Local; // the new owner, or the previous one
		const FPointToast T = E.type == simcore::CombatEventType::PointCaptured
			? CapturedToast(PointName(*V, E.point), bOurs)
			: NeutralisedToast(PointName(*V, E.point), bOurs);
		const simcore::Vec2 C = V->points[E.point].centre;
		PushToast(T.Text, T.bGoodForUs ? OwnColour : EnemyColour, Now,
			FVector2f(static_cast<float>(C.x), static_cast<float>(C.y)));
	}
}

void AContentionHUD::TakeCollapseNews(UContentionSimSubsystem& Sim, float Now)
{
	const simcore::LoadedMap* Map = Sim.GetMap();
	for (const ContentionBuildingHud::FCollapseNews& News : Sim.ConsumeCollapseNews())
	{
		if (!Map || News.Building >= Map->buildings.size())
		{
			continue;
		}
		const FString Name = UTF8_TO_TCHAR(Map->buildings[News.Building].id.c_str());
		const TOptional<FVector2f> Jump = BuildingCentre(*Sim.GetSim(), News.Building);
		PushToast(ContentionBuildingHud::CollapsedText(Name), Lin(HudSettings->SuppressedColour), Now, Jump);
		for (const TPair<uint32, int32>& Loss : News.Lost)
		{
			const FString Squad = Names.IsValidIndex(static_cast<int32>(Loss.Key)) ? Names[Loss.Key].Name : FString(TEXT("Squad"));
			PushToast(ContentionBuildingHud::CollapseLossText(Squad, Loss.Value), Lin(HudSettings->EngageColour), Now, Jump);
		}
	}
}

void AContentionHUD::TakeGarrisonNews(UContentionSimSubsystem& Sim, float Now)
{
	const simcore::LoadedMap* Map = Sim.GetMap();
	for (const ContentionBuildingHud::FGarrisonNews& News : Sim.ConsumeGarrisonNews())
	{
		if (!Map || News.Building >= Map->buildings.size())
		{
			continue;
		}
		const FString Kind = UTF8_TO_TCHAR(Map->buildings[News.Building].kind.c_str());
		const FString Squad = Names.IsValidIndex(static_cast<int32>(News.Squad)) ? Names[News.Squad].Name : FString(TEXT("Squad"));
		PushToast(News.bEntered ? GarrisonEnteredText(Squad, Kind) : GarrisonLeftText(Squad, Kind),
			News.bEntered ? White : Lin(HudSettings->SuppressedColour), Now, BuildingCentre(*Sim.GetSim(), News.Building));
	}
}

void AContentionHUD::TakeFireNews(UContentionSimSubsystem& Sim, float Now)
{
	const simcore::LoadedMap* Map = Sim.GetMap();
	const AContentionMapView* MapView = Sim.GetMapView();
	for (const ContentionBuildingFire::FFireNews& News : Sim.ConsumeFireNews())
	{
		if (!Map || News.Building >= Map->buildings.size())
		{
			continue;
		}
		const FString Name = UTF8_TO_TCHAR(Map->buildings[News.Building].id.c_str());
		const TOptional<FVector2f> Jump = BuildingCentre(*Sim.GetSim(), News.Building);
		if (News.Stage == ContentionBuildingFire::StageBurning)
		{
			// In view: the building's centre is on the screen now (fire is seen by both sides, like smoke).
			bool bInView = false;
			if (Jump && Canvas && MapView)
			{
				const FVector At = ContentionCoords::ToWorld(Jump->X, Jump->Y, MapView->DrawnGroundM(Jump->X, Jump->Y) * ContentionCoords::CmPerMetre);
				const FVector S = Project(At, false);
				bInView = S.Z > 0.f && S.X >= 0.f && S.Y >= 0.f && S.X <= Canvas->ClipX && S.Y <= Canvas->ClipY;
			}
			if (News.bOwnInside || bInView)
			{
				PushToast(ContentionBuildingFire::OnFireText(Name), Lin(HudSettings->SuppressedColour), Now, Jump);
			}
		}
		for (const uint32 Squad : News.DrivenOut)
		{
			const FString Who = Names.IsValidIndex(static_cast<int32>(Squad)) ? Names[Squad].Name : FString(TEXT("Squad"));
			PushToast(ContentionBuildingFire::DrivenOutText(Who), Lin(HudSettings->EngageColour), Now, Jump);
		}
	}
}

void AContentionHUD::TakeVehicleEvent(const UContentionSimSubsystem& Sim, const simcore::CombatEvent& E, float Now)
{
	const simcore::World& World = *Sim.GetSim();
	const simcore::DataTables* Data = Sim.GetData();
	if (E.target >= World.soldierCount())
	{
		return;
	}
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	const bool bOurs = World.soldierOwner(E.target) == Local;
	// An enemy vehicle's damage is news only while we see the vehicle (hud.md 8: nothing about what is not spotted).
	if (!bOurs && !ContentionFog::IsShown(World, Sim.GetFog(), Local, E.target))
	{
		return;
	}
	FString Who;
	if (bOurs)
	{
		const int32 Squad = static_cast<int32>(World.soldierSquad(E.target));
		Who = Names.IsValidIndex(Squad) ? Names[Squad].Name : FString(TEXT("Vehicle"));
	}
	else
	{
		const uint32 Type = World.soldierUnitType(E.target);
		Who = EnemyVehicleWord(Data && Type < Data->units.size() ? Data->units[Type].unitClass : simcore::UnitClass::Truck);
	}
	const TOptional<FPointToast> T = E.type == simcore::CombatEventType::VehicleDamaged
		? VehicleDamageToast(Who, E.outcome, bOurs)
		: CrewLostToast(Who, E.survived, bOurs);
	if (!T)
	{
		return;
	}
	// Good for us in our colour, bad in the enemy's, as the point toasts; white for a spectator.
	const int32 Own = LocalSide(World);
	const FLinearColor Colour = Own == INDEX_NONE ? White : SideColour(World, T->bGoodForUs ? Own : 1 - Own);
	const simcore::Vec2 At = World.soldierPosition(E.target);
	PushToast(T->Text, Colour, Now, FVector2f(static_cast<float>(At.x), static_cast<float>(At.y)));
}

void AContentionHUD::TakeBreachEvent(const UContentionSimSubsystem& Sim, const simcore::CombatEvent& E, float Now)
{
	const simcore::World& World = *Sim.GetSim();
	if (E.squad >= World.squads().size())
	{
		return;
	}
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	const bool bOurs = World.squads()[E.squad].owner == Local;
	// An enemy breach is news only while we see the man who set the charge (hud.md 8: nothing about what is not spotted;
	// the gap itself is terrain and is drawn either way).
	if (!bOurs && (E.shooter >= World.soldierCount() || !ContentionFog::IsShown(World, Sim.GetFog(), Local, E.shooter)))
	{
		return;
	}
	const FString Who = Names.IsValidIndex(static_cast<int32>(E.squad)) ? Names[E.squad].Name : FString(TEXT("Engineers"));
	const FPointToast T = ContentionBreach::BreachToast(Who, bOurs);
	const int32 Own = LocalSide(World);
	const FLinearColor Colour = Own == INDEX_NONE ? White : SideColour(World, T.bGoodForUs ? Own : 1 - Own);
	const simcore::Vec2 At = simcore::GameplayGrid::cellCentre(static_cast<uint32>(E.cell.x), static_cast<uint32>(E.cell.y));
	PushToast(T.Text, Colour, Now, FVector2f(static_cast<float>(At.x), static_cast<float>(At.y)));
}

void AContentionHUD::TakeToastNews(UContentionSimSubsystem& Sim, float Now)
{
	using namespace ContentionToasts;
	const simcore::World& World = *Sim.GetSim();
	const simcore::DataTables* Data = Sim.GetData();
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	// "Own colour" (hud.md 9.2) is the local player's faction colour, with or without a victory block.
	const FLinearColor OwnColour = PlayerColours.IsValidIndex(Local) ? PlayerColours[Local] : White;
	const FLinearColor Yellow = Lin(HudSettings->SuppressedColour);
	const FLinearColor Red = Lin(HudSettings->BrokenColour);
	for (const FNews& N : Sim.ConsumeToastNews())
	{
		const FString Squad = Names.IsValidIndex(static_cast<int32>(N.Squad)) ? Names[N.Squad].Name : FString(TEXT("Squad"));
		FString Word = TEXT("unit");
		if (N.Soldier < World.soldierCount() && Data && World.soldierUnitType(N.Soldier) < Data->units.size())
		{
			const simcore::UnitDef& Unit = Data->units[World.soldierUnitType(N.Soldier)];
			Word = EnemyWord(Unit.unitClass, Unit.role);
		}
		switch (N.Kind)
		{
		case ENews::UnderFire: PushToast(UnderFireText(Squad), Yellow, Now, N.Where); break;
		case ENews::Broken: PushToast(BrokenText(Squad), Red, Now, N.Where); break;
		case ENews::Rallied: PushToast(RalliedText(Squad), White, Now, N.Where); break;
		case ENews::SquadLost: PushToast(LostText(Squad), Red, Now, N.Where); break;
		case ENews::EnemySpotted: PushToast(EnemySpottedText(Word), Yellow, Now, N.Where); break;
		case ENews::EnemyDestroyed: PushToast(EnemyDestroyedText(Word), OwnColour, Now, N.Where); break;
		case ENews::Shellfire: PushToast(ShellfireText(Squad), Yellow, Now, N.Where); break;
		case ENews::Contact: PushToast(ContactText(Squad), Yellow, Now, N.Where); break;
		}
	}
}

void AContentionHUD::PushToast(const FString& Text, const FLinearColor& Colour, float Now, TOptional<FVector2f> Jump)
{
	FFeedLine Line;
	Line.Text = Text;
	Line.Colour = Colour;
	Line.BornSeconds = Now;
	Line.Jump = Jump;
	Toasts.Push(Line, HudSettings->MaxToasts, HudSettings->ToastMergeSeconds);
}

TOptional<FVector2f> AContentionHUD::BuildingCentre(const simcore::World& World, uint32 Building) const
{
	if (Building >= World.buildingCount() || World.buildingInfo(Building).cells.empty())
	{
		return {};
	}
	FVector2f Sum = FVector2f::ZeroVector;
	const std::vector<simcore::CellXY>& Cells = World.buildingInfo(Building).cells;
	for (const simcore::CellXY& C : Cells)
	{
		const simcore::Vec2 P = simcore::GameplayGrid::cellCentre(static_cast<uint32>(C.x), static_cast<uint32>(C.y));
		Sum += FVector2f(static_cast<float>(P.x), static_cast<float>(P.y));
	}
	return Sum / static_cast<float>(Cells.size());
}

void AContentionHUD::DrawPointMarkers(const UContentionSimSubsystem& Sim)
{
	// hud.md 7.5: each point a circle of radius_m on the ground, filled in its owner's colour (grey if none), a ring
	// filling |m| / C in the colour of the side the meter leans to, the outline flashing while contested; its chip and
	// name above the centre, in screen space.
	const simcore::World& World = *Sim.GetSim();
	const simcore::VictoryConfig* V = World.victory();
	const simcore::GameplayGrid* Grid = Sim.GetGrid();
	if (!V || !Grid)
	{
		return;
	}
	const bool bFlash = IsContestedFlashOn();
	const float Thick = FMath::Max(1.f, Px(HudSettings->PointLinePixels));
	const auto Ground = [Grid](double X, double Y) {
		return ContentionCoords::ToWorld(static_cast<float>(X), static_cast<float>(Y),
			ContentionMapMesh::GroundHeightM(*Grid, static_cast<float>(X), static_cast<float>(Y)) * CmPerMetre
				+ ContentionMapMesh::GroundLiftCm);
	};
	for (uint32 P = 0; P < V->points.size(); ++P)
	{
		const simcore::VictoryPointConfig& Cfg = V->points[P];
		const simcore::PointStatus& St = World.pointStatus()[P];
		const double Cx = Cfg.centre.x;
		const double Cy = Cfg.centre.y;
		const double R = Cfg.radius;
		// Project the circle (following the ground) and the meter ring; skip the point if any of it is behind the camera.
		TArray<FVector2D> Outline;
		TArray<FVector2D> Meter;
		const float Fill = MeterFill(St.meter, V->captureTicks);
		const double Inner = R * (1.0 - HudSettings->MeterRingInset);
		bool bVisible = true;
		for (int32 I = 0; I < GroundSegments && bVisible; ++I)
		{
			const double A = 2.0 * PI * I / GroundSegments;
			const FVector S = Project(Ground(Cx + R * FMath::Cos(A), Cy + R * FMath::Sin(A)), false);
			bVisible = S.Z > 0.f;
			Outline.Add(FVector2D(S.X, S.Y));
		}
		const int32 MeterSegments = FMath::CeilToInt(GroundSegments * Fill);
		for (int32 I = 0; I <= MeterSegments && bVisible && Fill > 0.f; ++I)
		{
			// From map north, clockwise seen from above.
			const double A = HALF_PI - 2.0 * PI * Fill * I / FMath::Max(1, MeterSegments);
			const FVector S = Project(Ground(Cx + Inner * FMath::Cos(A), Cy + Inner * FMath::Sin(A)), false);
			bVisible = S.Z > 0.f;
			Meter.Add(FVector2D(S.X, S.Y));
		}
		const FVector Centre = Project(Ground(Cx, Cy), false);
		if (!bVisible || Centre.Z <= 0.f)
		{
			continue;
		}
		const FLinearColor OwnerColour = PointColour(World, St.owner);
		FillPolygon(Outline, FVector2D(Centre.X, Centre.Y), WithAlpha(OwnerColour, HudSettings->PointFillOpacity));
		const bool bContested = IsContested(St.presentA, St.presentB);
		DrawPolyline(Outline, bContested && bFlash ? White : OwnerColour, bContested ? Thick * 1.5f : Thick, true);
		if (Meter.Num() > 1)
		{
			const ELean Lean = MeterLean(St.meter);
			DrawPolyline(Meter, Lean == ELean::A ? SideColour(World, 0) : SideColour(World, 1), Thick, false);
		}
		const FVector Label = Project(Ground(Cx, Cy) + FVector(0.f, 0.f, HudSettings->PointLabelUpMetres * CmPerMetre), false);
		if (Label.Z > 0.f)
		{
			DrawPointChip(World, P, FVector2D(Label.X, Label.Y), true);
		}
	}
}

FBox2D AContentionHUD::DrawPointChip(const simcore::World& World, uint32 P, FVector2D Centre, bool bName)
{
	const simcore::VictoryConfig& V = *World.victory();
	const simcore::PointStatus& St = World.pointStatus()[P];
	const float R = Px(HudSettings->ChipPixels) * 0.5f;
	const float RingR = R + Px(ChipRingGapPixels);
	const float Thick = FMath::Max(1.f, Px(1.5f));
	const FLinearColor OwnerColour = PointColour(World, St.owner);
	TArray<FVector2D> Disc = ScreenArc(Centre, R, 1.f, ChipSegments);
	Disc.Pop(); // closed: the last point repeats the first
	FillPolygon(Disc, Centre, OwnerColour);
	// The meter ring: a dark track, the filled part in the leaning side's colour.
	DrawPolyline(ScreenArc(Centre, RingR, 1.f, ChipSegments), Track, Thick, false);
	const float Fill = MeterFill(St.meter, V.captureTicks);
	if (Fill > 0.f)
	{
		const FLinearColor Lean = MeterLean(St.meter) == ELean::A ? SideColour(World, 0) : SideColour(World, 1);
		DrawPolyline(ScreenArc(Centre, RingR, Fill, ChipSegments), Lean, Thick, false);
	}
	if (IsContested(St.presentA, St.presentB) && IsContestedFlashOn())
	{
		DrawPolyline(ScreenArc(Centre, RingR + Px(2.f), 1.f, ChipSegments), White, Thick, false);
	}
	const FString Name = PointName(V, P);
	const FString Initial = Name.Left(1).ToUpper();
	const FVector2D InitialSize = TextSizePx(Initial, HudSettings->TextPixels);
	DrawTextPx(Initial, Centre.X - InitialSize.X * 0.5f, Centre.Y - InitialSize.Y * 0.5f, HudSettings->TextPixels, White);
	FBox2D Box(Centre - FVector2D(RingR, RingR), Centre + FVector2D(RingR, RingR));
	if (bName)
	{
		const FVector2D NameSize = TextSizePx(Name, HudSettings->NamePixels);
		const float X = Centre.X + RingR + Px(4.f);
		DrawTextPx(Name, X, Centre.Y - NameSize.Y * 0.5f, HudSettings->NamePixels, White);
		Box.Max.X = X + NameSize.X;
	}
	return Box;
}

void AContentionHUD::DrawVictory(const UContentionSimSubsystem& Sim)
{
	const simcore::World& World = *Sim.GetSim();
	DrawTopBar(World);
	DrawCrossingPanel(World); // under the top bar, right (#1257); nothing without a crossing
	DrawToasts();
	DrawBanner(World);
}

void AContentionHUD::DrawTopBar(const simcore::World& World)
{
	// hud.md 9.1: own side on the left, enemy on the right (mirrored): short id, ticket bar, number, bleed; the clock in
	// the centre; the point chips in a row under it. With no victory block, only the clock, counting up.
	const simcore::VictoryConfig* V = World.victory();
	const float W = Canvas->ClipX;
	const float H = Px(HudSettings->TopBarPixels);
	const float M = Px(HudSettings->MarginPixels);
	const float Pad = Px(PadPixels);
	const FLinearColor Panel = Lin(HudSettings->PanelColour);
	DrawRect(Panel, 0.f, 0.f, W, H);
	Hits.Add({FBox2D(FVector2D(0.0, 0.0), FVector2D(W, H)), {FContentionHudHit::EKind::Panel}});

	// Once the match is over the sim says 0 remain; the clock stops at what was left when it ended instead.
	// A crossing (#1257) counts its own time limit down the same way (World::ticksRemaining covers both).
	const simcore::MatchOutcome& Outcome = World.matchOutcome();
	const simcore::CrossingConfig* Crossing = World.crossing();
	const bool bLimit = V || Crossing;
	const uint32 Limit = V ? V->timeLimitTicks : Crossing ? Crossing->timeLimitTicks : 0;
	const uint32 Remaining = !bLimit ? 0
		: Outcome.state == simcore::MatchState::Running
		? World.ticksRemaining()
		: (Outcome.endTick < Limit ? Limit - Outcome.endTick : 0);
	const FString Clock = bLimit ? ClockText(Remaining) : ElapsedText(World.tick());
	const bool bRed = bLimit && IsClockRed(Remaining, static_cast<uint32>(HudSettings->ClockRedTicks));
	const FVector2D ClockSize = TextSizePx(Clock, HudSettings->ClockPixels);
	DrawTextPx(Clock, (W - ClockSize.X) * 0.5f, (H - ClockSize.Y) * 0.5f, HudSettings->ClockPixels,
		bRed ? Lin(HudSettings->BrokenColour) : White);
	// The weather readout beside the clock (weather.md 6, #940): "fog, sight 300 m", "mist -> fog, sight 460 m" (an arrow
	// on screen), "fog in 0:45".
	const UContentionSimSubsystem* Sub = GetWorld() ? GetWorld()->GetSubsystem<UContentionSimSubsystem>() : nullptr;
	const FString Weather = ContentionWeather::Readout(Sub ? Sub->GetWeather() : nullptr, World.tick());
	if (!Weather.IsEmpty())
	{
		const FVector2D WeatherSize = TextSizePx(Weather, HudSettings->TextPixels);
		DrawTextPx(Weather, (W + ClockSize.X) * 0.5f + Pad * 2.f, (H - WeatherSize.Y) * 0.5f, HudSettings->TextPixels, White);
	}
	if (!V)
	{
		return;
	}

	// Tickets, one side each half.
	uint32 Owned[2] = {0, 0};
	for (const simcore::PointStatus& St : World.pointStatus())
	{
		Owned[0] += St.owner == simcore::PointOwner::A ? 1 : 0;
		Owned[1] += St.owner == simcore::PointOwner::B ? 1 : 0;
	}
	const FBleed Bleed = Outcome.state == simcore::MatchState::Running ? BleedFor(Owned[0], Owned[1])
																					  : FBleed{};
	const int32 Own = LocalSide(World);
	const int32 LeftSide = Own == 1 ? 1 : 0;
	const float Now = GetWorld()->GetRealTimeSeconds();
	const FVector2D Bar(Px(HudSettings->TicketBarPixels.X), Px(HudSettings->TicketBarPixels.Y));
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const bool bRight = Side != LeftSide;
		const int32 Player = Side == 0 ? static_cast<int32>(V->sideA) : static_cast<int32>(V->sideB);
		const FString Id = PlayerShortIds.IsValidIndex(Player) ? PlayerShortIds[Player] : FString::FromInt(Player);
		const FLinearColor Colour = SideColour(World, Side);
		const uint32 Tickets = World.sideTickets(Side);
		const FString Number = FString::FromInt(static_cast<int32>(Tickets));
		const FString BleedLabel = Bleed.Side == Side ? BleedText(Bleed.Rate, V->bleedTicks) : FString();
		const FVector2D IdSize = TextSizePx(Id, HudSettings->CardTitlePixels);
		const FVector2D NumberSize = TextSizePx(Number, HudSettings->CardTitlePixels);
		const FVector2D BleedSize = TextSizePx(BleedLabel, HudSettings->TextPixels);
		// Pieces outward-in: id, bar, number, bleed. Left: from the left edge rightwards; right: mirrored.
		float X = bRight ? W - M : M;
		auto Place = [&](float Width) {
			const float At = bRight ? X - Width : X;
			X = bRight ? X - Width - Pad : X + Width + Pad;
			return At;
		};
		// The id in white: the faction colours are dark on the panel; the bar carries the colour.
		DrawTextPx(Id, Place(IdSize.X), (H - IdSize.Y) * 0.5f, HudSettings->CardTitlePixels, White);
		const float BarX = Place(Bar.X);
		const float BarY = (H - Bar.Y) * 0.5f;
		const float Fill = V->tickets > 0 ? FMath::Clamp(static_cast<float>(Tickets) / V->tickets, 0.f, 1.f) : 0.f;
		const FLinearColor BarColour = Now < PulseUntil[Side] ? FMath::Lerp(Colour, White, 0.5f) : Colour;
		DrawRect(Track, BarX, BarY, Bar.X, Bar.Y);
		DrawRect(BarColour, bRight ? BarX + Bar.X * (1.f - Fill) : BarX, BarY, Bar.X * Fill, Bar.Y);
		DrawBox(FBox2D(FVector2D(BarX, BarY), FVector2D(BarX + Bar.X, BarY + Bar.Y)), WithAlpha(Colour, 0.8f), 1.f);
		DrawTextPx(Number, Place(NumberSize.X), (H - NumberSize.Y) * 0.5f, HudSettings->CardTitlePixels, White);
		if (!BleedLabel.IsEmpty())
		{
			// The side's colour, lifted toward white so it reads on the dark panel.
			DrawTextPx(BleedLabel, Place(BleedSize.X), (H - BleedSize.Y) * 0.5f, HudSettings->TextPixels,
				FMath::Lerp(Colour, White, 0.35f));
		}
	}

	// Point chips, centred under the clock, in file order; a click centres the camera on the point.
	const float RowH = Px(HudSettings->ChipRowPixels);
	const float Ring = Px(HudSettings->ChipPixels) * 0.5f + Px(ChipRingGapPixels);
	const float Gap = Px(HudSettings->ChipGapPixels);
	TArray<float> Widths;
	float Total = 0.f;
	for (uint32 P = 0; P < V->points.size(); ++P)
	{
		Widths.Add(2.f * Ring + Px(4.f) + TextSizePx(PointName(*V, P), HudSettings->NamePixels).X);
		Total += Widths.Last() + (P > 0 ? Gap : 0.f);
	}
	const float RowX = (W - Total) * 0.5f;
	DrawRect(Panel, RowX - Pad, H, Total + 2.f * Pad, RowH);
	Hits.Add({FBox2D(FVector2D(RowX - Pad, H), FVector2D(RowX + Total + Pad, H + RowH)), {FContentionHudHit::EKind::Panel}});
	float X = RowX;
	for (uint32 P = 0; P < V->points.size(); ++P)
	{
		const FBox2D Box = DrawPointChip(World, P, FVector2D(X + Ring, H + RowH * 0.5f), true);
		FContentionHudHit Hit;
		Hit.Kind = FContentionHudHit::EKind::PointChip;
		Hit.Point = P;
		Hits.Add({Box, Hit});
		X += Widths[P] + Gap;
	}
}

void AContentionHUD::DrawToasts()
{
	// hud.md 9.2: left edge, under the top bar, newest on top; each lasts ToastSeconds of real time, fading over the
	// last ToastFadeSeconds. A click on a line centres the camera on its jump point (the controller reads the hit).
	const float Now = GetWorld()->GetRealTimeSeconds();
	Toasts.Expire(Now, HudSettings->ToastSeconds);
	const FVector2D Size(Px(HudSettings->ToastPixels.X), Px(HudSettings->ToastPixels.Y));
	float Y = Px(HudSettings->ToastTopPixels);
	for (const FFeedLine& T : Toasts.Lines())
	{
		const float Left = HudSettings->ToastSeconds - (Now - T.BornSeconds);
		const float Alpha = HudSettings->ToastFadeSeconds > 0.f ? FMath::Clamp(Left / HudSettings->ToastFadeSeconds, 0.f, 1.f) : 1.f;
		const float X = Px(HudSettings->MarginPixels);
		DrawRect(WithAlpha(Lin(HudSettings->PanelColour), Alpha), X, Y, Size.X, Size.Y);
		DrawRect(WithAlpha(T.Colour, Alpha), X, Y, Px(4.f), Size.Y); // a stripe in the toast's colour
		const FString Text = FeedLineText(T);
		const FVector2D TextSize = TextSizePx(Text, HudSettings->NamePixels);
		DrawTextPx(Text, X + Px(PadPixels) + Px(4.f), Y + (Size.Y - TextSize.Y) * 0.5f, HudSettings->NamePixels,
			WithAlpha(White, Alpha));
		FContentionHudHit Hit;
		Hit.Kind = FContentionHudHit::EKind::Toast;
		Hit.Jump = T.Jump;
		Hits.Add({FBox2D(FVector2D(X, Y), FVector2D(X + Size.X, Y + Size.Y)), Hit});
		Y += Size.Y + Px(4.f);
	}
}

void AContentionHUD::DrawBanner(const simcore::World& World)
{
	// hud.md 9.3: a centred banner, Victory / Defeat / Draw from the local player's view, the reason, and the keys.
	const UContentionOrderSettings* Orders = GetDefault<UContentionOrderSettings>();
	// A crossing has its own reasons and the count treated (crossing.md 4.2, #1257).
	const simcore::CrossingConfig* Crossing = World.crossing();
	const TOptional<FBanner> Banner = Crossing
		? ContentionCrossingHud::BannerFor(World.matchOutcome(), static_cast<uint32>(Orders->LocalPlayer),
			  ContentionCrossingHud::CountsFor(ContentionCrossingHud::WoundedMarks(World), static_cast<int32>(Crossing->woundedNeeded)))
		: BannerFor(World.matchOutcome(), static_cast<uint32>(Orders->LocalPlayer));
	if (!Banner)
	{
		return;
	}
	const int32 Own = LocalSide(World);
	const FLinearColor Stripe = Banner->Result == EBannerResult::Draw || Own == INDEX_NONE ? White
		: Banner->Result == EBannerResult::Victory											   ? SideColour(World, Own)
																							   : SideColour(World, 1 - Own);
	const FVector2D Size(Px(BannerWidthPixels), Px(BannerHeightPixels));
	const FVector2D TopLeft((Canvas->ClipX - Size.X) * 0.5f, (Canvas->ClipY - Size.Y) * 0.5f);
	DrawRect(Lin(HudSettings->PanelColour), TopLeft.X, TopLeft.Y, Size.X, Size.Y);
	DrawRect(Stripe, TopLeft.X, TopLeft.Y, Size.X, Px(BannerStripePixels));
	Hits.Add({FBox2D(TopLeft, TopLeft + Size), {FContentionHudHit::EKind::Panel}});

	auto KeyName = [](const TArray<FKey>& Keys) {
		return Keys.IsEmpty() ? FString(TEXT("?")) : Keys[0].GetDisplayName().ToString();
	};
	const FString Keys =
		FString::Printf(TEXT("%s: restart  ·  %s: quit"), *KeyName(Orders->RestartKeys), *KeyName(Orders->CancelKeys));
	float Y = TopLeft.Y + Px(14.f);
	for (const TPair<FString, float>& Line : {TPair<FString, float>(Banner->Title, HudSettings->BannerTitlePixels),
			 TPair<FString, float>(Banner->Reason, HudSettings->BannerReasonPixels),
			 TPair<FString, float>(Keys, HudSettings->NamePixels)})
	{
		const FVector2D LineSize = TextSizePx(Line.Key, Line.Value);
		DrawTextPx(Line.Key, (Canvas->ClipX - LineSize.X) * 0.5f, Y, Line.Value, White);
		Y += LineSize.Y + Px(8.f);
	}
}
