#include "ContentionHUD.h"

#include "Camera/PlayerCameraManager.h"
#include "Contention.h"
#include "ContentionArcs.h"
#include "ContentionOverlay.h"
#include "ContentionBattleView.h"
#include "ContentionBreachComponent.h"
#include "ContentionCoords.h"
#include "ContentionHudSettings.h"
#include "ContentionOrderSettings.h"
#include "ContentionPlayerController.h"
#include "ContentionSimSubsystem.h"
#include "ContentionFireMission.h"
#include "ContentionSmoke.h"
#include "Engine/Canvas.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "simcore/grid.h"

namespace
{
using ContentionCoords::CmPerMetre;
constexpr int32 RingSegments = 20;
constexpr float OrderFlashSeconds = 0.8f;
constexpr float SelectedLineBrightness = 0.8f; // a selected squad's move line, a little darker than its ring (#94)
const FLinearColor SelectedColour = ContentionHud::SelectionGreen;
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
		const TArray<FString> Tokens = ContentionOverlay::StartupTokens(Start);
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
	DrawPlayerHud(); // icons, panel, order bar (#138): over the rings and lines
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

void AContentionHUD::DrawWorldLine(const FVector& A, const FVector& B, const FLinearColor& Colour, float DashPixels,
	float GapPixels, float Thickness)
{
	const FVector SA = Project(A, false);
	const FVector SB = Project(B, false);
	if (SA.Z <= 0.f || SB.Z <= 0.f) // behind the camera
	{
		return;
	}
	DrawScreenLine(FVector2D(SA.X, SA.Y), FVector2D(SB.X, SB.Y), Colour, Thickness, DashPixels, GapPixels);
}

void AContentionHUD::DrawScreenLine(FVector2D From, FVector2D To, const FLinearColor& Colour, float Thickness,
	float DashPixels, float GapPixels)
{
	if (DashPixels <= 0.f)
	{
		DrawLine(From.X, From.Y, To.X, To.Y, Colour, Thickness);
		return;
	}
	// Dashed in screen space, so the pattern keeps its size at every zoom.
	const double Length = FVector2D::Distance(From, To);
	const FVector2D Dir = Length > 0.0 ? (To - From) / Length : FVector2D::ZeroVector;
	// Only the part on the canvas: a point just in front of the camera projects thousands of screens away, and
	// dashing all of that would be millions of lines. The pattern stays anchored at From.
	double Enter = 0.0;
	double Leave = 0.0;
	if (!Canvas || Length <= 0.0
		|| !ContentionHud::ClipSegment(From, To, FBox2D(FVector2D::ZeroVector, FVector2D(Canvas->ClipX, Canvas->ClipY)),
			Enter, Leave))
	{
		return;
	}
	const double Period = DashPixels + GapPixels;
	for (double T = FMath::FloorToDouble(Enter * Length / Period) * Period; T < Leave * Length; T += Period)
	{
		const FVector2D P = From + Dir * T;
		const FVector2D Q = From + Dir * FMath::Min(Length, T + DashPixels);
		DrawLine(P.X, P.Y, Q.X, Q.Y, Colour, Thickness);
	}
}

void AContentionHUD::DrawGroundRing(const FVector& Where, float RadiusPixels, float MinRadiusCm,
	const FLinearColor& Colour, float Thickness)
{
	const float Radius = FMath::Max(MinRadiusCm, RadiusPixels * CmPerPixelAt(Where));
	FVector Prev = Where + FVector(Radius, 0.f, 0.f);
	for (int32 I = 1; I <= RingSegments; ++I)
	{
		const float Angle = 2.f * PI * I / RingSegments;
		const FVector Next = Where + FVector(Radius * FMath::Cos(Angle), Radius * FMath::Sin(Angle), 0.f);
		DrawWorldLine(Prev, Next, Colour, 0.f, 0.f, Thickness);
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
	DrawMemberRings(*PC, *View, *Sim);
	DrawMoveLines(*PC, World);
	DrawArcs(*PC, *View, *Sim);
	DrawOrderPreview(*PC, *View);
	DrawGhostArcs(*PC, *View, *Sim);
	DrawBreach(*PC, *View, World);
	DrawSmokePreview(*PC, *View, *Sim);
	DrawFireMission(*PC, *View, *Sim);
	DrawArcCursorText(*PC, *Sim);
	DrawIncomingRings(*View, *Sim);
	DrawOrderDrops(*Sim, *View);
	FVector OrderWhere;
	float Age = 0.f;
	if (PC->GetLastOrder(OrderWhere, Age) && Age < OrderFlashSeconds)
	{
		// The order flash grows and fades.
		const float T = Age / OrderFlashSeconds;
		DrawGroundRing(OrderWhere, FMath::Lerp(10.f, 22.f, T), 100.f, OrderColour * FLinearColor(1.f, 1.f, 1.f, 1.f - T));
	}
}

void AContentionHUD::DrawMemberRings(const AContentionPlayerController& PC, const AContentionBattleView& View,
	const UContentionSimSubsystem& Sim)
{
	// drills.md 10 H-1 (#840): the selected squads and the hovered own squad. A squad both hovered and selected keeps the
	// selection green. Rings are 1 px on the ground under the men (H-8), so the icons never cover them.
	const simcore::World& World = *Sim.GetSim();
	const simcore::DataTables* Data = Sim.GetData();
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	const int32 Hover = PC.GetHoverSquad();
	TArray<uint32> Squads = PC.GetSelection();
	if (Hover >= 0 && !Squads.Contains(static_cast<uint32>(Hover)))
	{
		Squads.Add(static_cast<uint32>(Hover));
	}
	const float AnchorUpCm = LoadHudSettings() ? HudSettings->AnchorUpMetres * CmPerMetre : 0.f;
	for (const uint32 Q : Squads)
	{
		if (Q >= World.squads().size())
		{
			continue; // the controller drops it next tick
		}
		const simcore::Squad& S = World.squads()[Q];
		const bool bSelected = PC.GetSelection().Contains(Q);
		if (!bSelected && S.owner != Local)
		{
			continue; // the hover rings are for own soldiers only
		}
		TArray<ContentionDrillHud::FRingMember> Members;
		for (const uint32 M : S.members)
		{
			const simcore::Vec2 At = World.soldierPosition(M);
			Members.Add({M, World.soldierAlive(M), !World.soldierAboard(M).has_value(), FVector2f(At.x, At.y)});
		}
		TOptional<FVector2f> LeaderAt;
		FVector LeaderWorld;
		const bool bLeaderDrawn = S.leader != simcore::kNoSoldier && World.soldierAlive(S.leader)
			&& View.GetSoldierLocation(S.leader, LeaderWorld);
		if (bLeaderDrawn)
		{
			const simcore::Vec2 At = World.soldierPosition(S.leader);
			LeaderAt = FVector2f(At.x, At.y);
		}
		const FLinearColor Colour = bSelected ? SelectedColour : FLinearColor::White;
		for (const ContentionDrillHud::FRing& Ring :
			ContentionDrillHud::MembersToRing(Members, LeaderAt, PC.GetHoverSquad() == static_cast<int32>(Q), bSelected))
		{
			FVector Where;
			if (!View.GetSoldierLocation(Ring.Soldier, Where))
			{
				continue;
			}
			const bool bVehicle = IsVehicleSoldier(World, Data, Ring.Soldier);
			DrawGroundRing(Where, bVehicle ? 22.f : 8.f, bVehicle ? 420.f : 60.f, Colour, 1.f);
			if (Ring.bStraggler && bLeaderDrawn)
			{
				// To the icon's anchor (hud.md 7.1: above the leader), the point the icon stands on before any declutter.
				DrawWorldLine(Where, LeaderWorld + FVector(0.f, 0.f, AnchorUpCm), Colour, 0.f, 0.f, 1.f);
			}
		}
	}
}

void AContentionHUD::DrawOrderDrops(const UContentionSimSubsystem& Sim, const AContentionBattleView& View)
{
	// orders.md 9 U2: a refused order never looks like a bug: a short red flash at the squad's leader that shrinks to
	// nothing over OrderDroppedFlashTicks. Drawn for any own squad, selected or not (a drop can outlive a deselect).
	if (!LoadHudSettings())
	{
		return;
	}
	const simcore::World& World = *Sim.GetSim();
	const simcore::Tick Now = World.tick();
	const FLinearColor Red = FLinearColor::FromSRGBColor(HudSettings->BrokenColour);
	for (const UContentionSimSubsystem::FOrderDrop& Drop : Sim.GetOrderDrops())
	{
		const int64 Age = static_cast<int64>(Now) - static_cast<int64>(Drop.Tick);
		if (Age < 0 || Age >= HudSettings->OrderDroppedFlashTicks || Drop.Squad >= World.squads().size()
			|| World.squads()[Drop.Squad].leader == simcore::kNoSoldier)
		{
			continue;
		}
		FVector Where;
		if (!View.GetSoldierLocation(World.squads()[Drop.Squad].leader, Where))
		{
			continue;
		}
		const float T = static_cast<float>(Age) / static_cast<float>(HudSettings->OrderDroppedFlashTicks);
		DrawGroundRing(Where, FMath::Lerp(26.f, 12.f, T), 120.f, Red * FLinearColor(1.f, 1.f, 1.f, 1.f - T));
	}
}

void AContentionHUD::DrawCellBox(const AContentionBattleView& View, int32 CellX, int32 CellY, const FLinearColor& Colour)
{
	// A wire box on a cell, a wall's height, in perspective: it reads on a hedge, a wall and a facade alike.
	constexpr float BoxHighCm = 160.f;
	const float CellM = static_cast<float>(simcore::kCellSizeM);
	FVector Bottom[4];
	FVector Top[4];
	for (int32 K = 0; K < 4; ++K)
	{
		const float X = (CellX + (K == 1 || K == 2 ? 1 : 0)) * CellM;
		const float Y = (CellY + (K >= 2 ? 1 : 0)) * CellM;
		const float Ground = View.GroundAt(FVector2f(X, Y));
		Bottom[K] = ContentionCoords::ToWorld(X, Y, Ground + 5.f);
		Top[K] = Bottom[K] + FVector(0.f, 0.f, BoxHighCm);
	}
	for (int32 K = 0; K < 4; ++K)
	{
		const int32 Next = K == 0 ? 1 : K == 1 ? 2 : K == 2 ? 3 : 0;
		DrawWorldLine(Bottom[K], Bottom[Next], Colour);
		DrawWorldLine(Top[K], Top[Next], Colour);
		DrawWorldLine(Bottom[K], Top[K], Colour);
	}
}

void AContentionHUD::DrawBreach(const AContentionPlayerController& PC, const AContentionBattleView& View,
	const simcore::World& World)
{
	const FLinearColor Aim(1.f, 0.78f, 0.2f, 1.f); // an order given: amber
	if (const TOptional<simcore::CellXY> Hover = PC.GetBreachHover())
	{
		DrawCellBox(View, Hover->x, Hover->y, SelectedColour); // the cell a click would aim at
	}
	for (uint32 Q : PC.GetSelection())
	{
		if (Q < World.squads().size())
		{
			const simcore::SquadBreach B = World.squadBreach(Q);
			if (B.state != simcore::BreachState::None)
			{
				DrawCellBox(View, B.aim.x, B.aim.y, Aim); // the sim's own A (engineers.md 3.1)
			}
		}
	}
	if (const UContentionBreachComponent* Charges = View.GetBreach())
	{
		for (const UContentionBreachComponent::FMark& Mark : Charges->GetOwnMarks())
		{
			DrawWorldText(Mark.Text, Mark.Where, Aim);
		}
	}
}

void AContentionHUD::DrawSmokePreview(const AContentionPlayerController& PC, const AContentionBattleView& View,
	const UContentionSimSubsystem& Sim)
{
	const TOptional<FVector2f> Hover = PC.GetSmokeHover();
	const simcore::DataTables* Data = Sim.GetData();
	if (!PC.IsSmokeArmed() || !Hover || !Data || !LoadHudSettings())
	{
		return;
	}
	const simcore::World& World = *Sim.GetSim();
	const simcore::Vec2 P{Hover->X, Hover->Y};
	const ContentionSmoke::FCursor Cursor = ContentionSmoke::CursorFor(World, *Data, PC.GetSelection(), P);
	if (!Cursor.bAny)
	{
		return;
	}
	// White when at least one selected squad would accept; red when none would.
	const FLinearColor Colour = Cursor.bAccept ? FLinearColor::White : FLinearColor::FromSRGBColor(HudSettings->BrokenColour);
	const FLinearColor Scatter(Colour.R * 0.6f, Colour.G * 0.6f, Colour.B * 0.6f, 1.f); // canvas lines ignore alpha: dim
	constexpr int32 Segments = 48;
	constexpr float LiftCm = 25.f;
	const auto Ring = [&](simcore::Vec2 Centre, float RadiusM, const FLinearColor& Line) {
		FVector Prev = FVector::ZeroVector;
		for (int32 K = 0; K <= Segments; ++K)
		{
			const float A = UE_TWO_PI * static_cast<float>(K) / Segments;
			const FVector2f M(Centre.x + RadiusM * FMath::Cos(A), Centre.y + RadiusM * FMath::Sin(A));
			const FVector Here = ContentionCoords::ToWorld(M.X, M.Y, View.GroundAt(M) + LiftCm);
			if (K > 0)
			{
				DrawWorldLine(Prev, Here, Line);
			}
			Prev = Here;
		}
	};
	for (const ContentionSmoke::FDisc& Disc : ContentionSmoke::PreviewDiscs(World, *Data, PC.GetSelection(), P))
	{
		Ring(Disc.Centre, Disc.RadiusM, Colour);
		if (Disc.SpreadM > 0.f)
		{
			Ring(Disc.Centre, Disc.SpreadM, Scatter);
		}
	}
}

void AContentionHUD::DrawGroundCircle(const AContentionBattleView& View, FVector2f Centre, float RadiusM, const FLinearColor& Colour,
	bool bDashed)
{
	constexpr int32 Segments = 64;
	constexpr float LiftCm = 25.f;
	if (!(RadiusM > 0.f))
	{
		return;
	}
	FVector Prev = FVector::ZeroVector;
	for (int32 K = 0; K <= Segments; ++K)
	{
		const float A = UE_TWO_PI * static_cast<float>(K) / Segments;
		const FVector2f M(Centre.X + RadiusM * FMath::Cos(A), Centre.Y + RadiusM * FMath::Sin(A));
		const FVector Here = ContentionCoords::ToWorld(M.X, M.Y, View.GroundAt(M) + LiftCm);
		if (K > 0 && (!bDashed || K % 2 == 1))
		{
			DrawWorldLine(Prev, Here, Colour);
		}
		Prev = Here;
	}
}

void AContentionHUD::DrawFireMission(const AContentionPlayerController& PC, const AContentionBattleView& View,
	const UContentionSimSubsystem& Sim)
{
	const simcore::DataTables* Data = Sim.GetData();
	if (!Data || !LoadHudSettings())
	{
		return;
	}
	const simcore::World& World = *Sim.GetSim();
	const FLinearColor Red = FLinearColor::FromSRGBColor(HudSettings->BrokenColour);
	const auto Dim = [](const FLinearColor& C, float F) { return FLinearColor(C.R * F, C.G * F, C.B * F, 1.f); }; // canvas lines ignore alpha
	constexpr float LiftCm = 25.f;
	if (PC.IsFireMissionArmed())
	{
		// The selected squads' bands: faint rings at min and max range round each tube.
		for (const uint32 Q : PC.GetSelection())
		{
			ContentionFireMission::FBand Band;
			const uint32 Tube = ContentionFireMission::TubeOf(World, Q);
			if (Q >= World.squads().size() || Tube == simcore::kNoSoldier || !ContentionFireMission::BandOf(World, *Data, Q, Band))
			{
				continue;
			}
			const simcore::Vec2 At = World.soldierPosition(Tube);
			const FVector2f From(At.x, At.y);
			DrawGroundCircle(View, From, Band.MaxM, Dim(SelectedColour, 0.7f));
			DrawGroundCircle(View, From, Band.MinM, Dim(SelectedColour, 0.45f), true);
		}
		// The reticle: a ring and a cross at the cursor's ground point.
		if (const TOptional<FVector2f> Hover = PC.GetFireMissionHover())
		{
			const ContentionFireMission::FCursor Cursor = ContentionFireMission::CursorFor(World, *Data, PC.GetSelection(),
				simcore::Vec2{Hover->X, Hover->Y});
			if (Cursor.bAny)
			{
				// Inside the band but outside a mortar's laid sector: amber, the click costs a re-lay (arcs.md 10 H-6).
				const bool bRelay = ContentionArcs::RelaySecondsAt(World, PC.GetSelection(), simcore::Vec2{Hover->X, Hover->Y}).IsSet();
				const FLinearColor Colour = !Cursor.bInRange ? Red : (bRelay ? FLinearColor(0.98f, 0.72f, 0.2f, 1.f) : FLinearColor::White);
				constexpr float ReticleM = 4.f;
				DrawGroundCircle(View, *Hover, ReticleM, Colour);
				const auto Spoke = [&](float Dx, float Dy) {
					const FVector2f A(Hover->X + Dx * ReticleM * 0.5f, Hover->Y + Dy * ReticleM * 0.5f);
					const FVector2f B(Hover->X + Dx * ReticleM * 1.5f, Hover->Y + Dy * ReticleM * 1.5f);
					DrawWorldLine(ContentionCoords::ToWorld(A.X, A.Y, View.GroundAt(A) + LiftCm),
						ContentionCoords::ToWorld(B.X, B.Y, View.GroundAt(B) + LiftCm), Colour);
				};
				Spoke(1.f, 0.f);
				Spoke(-1.f, 0.f);
				Spoke(0.f, 1.f);
				Spoke(0.f, -1.f);
			}
		}
	}
	// The own mission marker: for each selected squad with a running mission.
	const float Scaled = Canvas ? Canvas->ClipY / HudSettings->ReferenceHeightPixels : 1.f;
	for (const uint32 Q : PC.GetSelection())
	{
		if (Q >= World.squads().size() || !ContentionFireMission::IsIndirectSquad(World, Q))
		{
			continue;
		}
		const simcore::Squad& S = World.squads()[Q];
		const uint32 Tube = ContentionFireMission::TubeOf(World, Q);
		if (!S.missionActive || Tube == simcore::kNoSoldier)
		{
			continue;
		}
		const FLinearColor Faction = PlayerColours.IsValidIndex(static_cast<int32>(S.owner)) ? PlayerColours[S.owner] : SelectedColour;
		const FVector2f P(S.missionPoint.x, S.missionPoint.y);
		DrawGroundCircle(View, P, static_cast<float>(World.missionSpread(Q)), Faction, true);
		const simcore::Vec2 At = World.soldierPosition(Tube);
		const FVector2f From(At.x, At.y);
		DrawWorldLine(ContentionCoords::ToWorld(From.X, From.Y, View.GroundAt(From) + LiftCm),
			ContentionCoords::ToWorld(P.X, P.Y, View.GroundAt(P) + LiftCm), Dim(Faction, SelectedLineBrightness), 6.f * Scaled, 4.f * Scaled);
	}
}

void AContentionHUD::DrawIncomingRings(const AContentionBattleView& View, const UContentionSimSubsystem& Sim)
{
	if (!LoadHudSettings())
	{
		return;
	}
	const FLinearColor Red = FLinearColor::FromSRGBColor(HudSettings->BrokenColour);
	const FLinearColor Yellow = FLinearColor::FromSRGBColor(HudSettings->SuppressedColour);
	const float Time = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
	for (const ContentionFireMission::FIncomingRing& Ring :
		ContentionFireMission::IncomingRings(*Sim.GetSim(), UContentionSimSubsystem::GetLocalPlayer()))
	{
		// Faint, pulsing faster as it lands (canvas lines ignore alpha: the pulse darkens the line).
		const float Pulse = 0.5f + 0.5f * FMath::Sin(Time * UE_TWO_PI * (1.5f + 3.f * Ring.Progress));
		const float Brightness = 0.35f + 0.4f * Pulse;
		const FLinearColor Base = Ring.bOwn ? Yellow : Red;
		DrawGroundCircle(View, Ring.At, Ring.RadiusM, FLinearColor(Base.R * Brightness, Base.G * Brightness, Base.B * Brightness, 1.f));
	}
}

void AContentionHUD::DrawMoveLines(const AContentionPlayerController& PC, const simcore::World& World)
{
	// Where each squad is going (hud.md 7.2): the sim's destination, drawn at the leader's ground height. Selected
	// squads always; with the show-all key (Alt) held, every own squad, fainter.
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const AContentionBattleView* View = Sim ? Sim->GetBattleView() : nullptr;
	if (!View || !Canvas || !LoadHudSettings())
	{
		return;
	}
	const bool bAll = PC.IsShowAllHeld();
	const int32 Local = GetDefault<UContentionOrderSettings>()->LocalPlayer;
	const float Scaled = Canvas->ClipY / HudSettings->ReferenceHeightPixels;
	const auto& Squads = World.squads();
	for (uint32 Q = 0; Q < Squads.size(); ++Q)
	{
		const simcore::Squad& S = Squads[Q];
		const bool bSelected = PC.GetSelection().Contains(Q);
		FVector From;
		if ((!bSelected && !(bAll && static_cast<int32>(S.owner) == Local)) || !S.moving
			|| S.leader == simcore::kNoSoldier || !View->GetSoldierLocation(S.leader, From))
		{
			continue;
		}
		ContentionHud::FOrderInputs In;
		In.bBroken = S.broken;
		In.bMoving = S.moving;
		In.Pace = ContentionHud::PaceOf(S.pace);
		In.bFallingBack = S.fallingBack;
		const ContentionHud::EMoveLine Kind = ContentionHud::MoveLineFor(In);
		FLinearColor Colour = SelectedColour;
		switch (Kind)
		{
		case ContentionHud::EMoveLine::Fast:
			Colour = FLinearColor::FromSRGBColor(HudSettings->FastColour);
			break;
		case ContentionHud::EMoveLine::Careful:
			Colour = FLinearColor::FromSRGBColor(HudSettings->CarefulColour);
			break;
		case ContentionHud::EMoveLine::FallBack:
			Colour = FLinearColor::FromSRGBColor(HudSettings->FallBackColour);
			break;
		case ContentionHud::EMoveLine::Normal:
			break;
		}
		// Canvas lines ignore alpha (batched opaque): fade by darkening instead.
		const float Fade = bSelected ? SelectedLineBrightness : HudSettings->AllLinesOpacity;
		const FLinearColor LineColour(Colour.R * Fade, Colour.G * Fade, Colour.B * Fade, 1.f);
		const FVector To = ContentionCoords::ToWorld(S.destination.x, S.destination.y, From.Z);
		const bool bDashed = ContentionHud::IsDashed(Kind);
		DrawWorldLine(From, To, LineColour, bDashed ? 6.f * Scaled : 0.f, bDashed ? 4.f * Scaled : 0.f);
		DrawGroundRing(To, 5.f, 100.f, LineColour);
		if (Kind == ContentionHud::EMoveLine::Fast)
		{
			const FVector Mark = Project(To, false);
			if (Mark.Z > 0.f)
			{
				DrawText(TEXT("»"), LineColour, Mark.X + 8.f * Scaled, Mark.Y - 8.f * Scaled);
			}
		}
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
