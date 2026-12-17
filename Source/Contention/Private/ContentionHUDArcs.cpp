// Firing arcs on the ground (docs/design/arcs.md 10, #930): a selected directed team's fan (H-3), a selected vehicle's guard
// chevron (H-2), the laid sector of a mortar while the fire-mission cursor is up (H-6), the Face cursor's fan (H-8) and the
// right-drag ghost's fans and chevrons (H-7). Every bearing and number is the sim's (squadArc, soldierGuard, squadLay, unitArc);
// this only draws (CLAUDE.md rule 3). Canvas lines ignore alpha, so edges and chevrons are dimmed instead.

#include "ContentionArcs.h"
#include "ContentionBattleView.h"
#include "ContentionCoords.h"
#include "ContentionFireMission.h"
#include "ContentionHUD.h"
#include "ContentionHudModel.h"
#include "ContentionHudSettings.h"
#include "ContentionPlayerController.h"
#include "ContentionSimSubsystem.h"
#include "Engine/Canvas.h"

namespace
{
constexpr float LiftCm = 20.f;
constexpr int32 FanSteps = 24;
constexpr float EdgeSegmentMetres = 20.f;
constexpr int32 MaxEdgeSegments = 60;
// How fast a fan swings to a new heading, degrees a second: the men turn in about a second (arcs.md 5.3).
constexpr float FanSwingDegPerSec = 240.f;
const FLinearColor Amber(0.98f, 0.72f, 0.2f, 1.f);

FLinearColor Dim(const FLinearColor& C, float F)
{
	return FLinearColor(C.R * F, C.G * F, C.B * F, 1.f);
}

float BearingDeg(FVector2f V)
{
	return FMath::RadiansToDegrees(FMath::Atan2(V.Y, V.X));
}

FVector2f FromBearingDeg(float Deg)
{
	return FVector2f(FMath::Cos(FMath::DegreesToRadians(Deg)), FMath::Sin(FMath::DegreesToRadians(Deg)));
}
} // namespace

FLinearColor AContentionHUD::SideColour(uint32 OwnerPlayer) const
{
	return PlayerColours.IsValidIndex(static_cast<int32>(OwnerPlayer)) ? PlayerColours[OwnerPlayer] : ContentionHud::SelectionGreen;
}

void AContentionHUD::DrawDashedGroundRay(const AContentionBattleView& View, FVector2f From, FVector2f Dir, float LengthM,
	const FLinearColor& Colour, float Thickness)
{
	if (!(LengthM > 0.f) || !(Dir.SizeSquared() > 1e-12f))
	{
		return;
	}
	const float Scaled = Canvas ? Canvas->ClipY / HudSettings->ReferenceHeightPixels : 1.f;
	const int32 Segments = FMath::Clamp(FMath::CeilToInt(LengthM / EdgeSegmentMetres), 1, MaxEdgeSegments);
	const FVector2f D = Dir.GetSafeNormal();
	FVector2f Prev = From;
	for (int32 I = 1; I <= Segments; ++I)
	{
		const FVector2f Next = From + D * (LengthM * static_cast<float>(I) / static_cast<float>(Segments));
		DrawWorldLine(ContentionCoords::ToWorld(Prev, View.GroundAt(Prev) + LiftCm),
			ContentionCoords::ToWorld(Next, View.GroundAt(Next) + LiftCm), Colour, 6.f * Scaled, 5.f * Scaled, Thickness);
		Prev = Next;
	}
}

void AContentionHUD::DrawArcFan(const AContentionBattleView& View, FVector2f Centre, FVector2f Bearing, float ArcDeg,
	float RangeM, const FLinearColor& Colour)
{
	const TArray<FVector2f> Edge = ContentionArcs::ArcPoints(Centre, Bearing, ArcDeg,
		FMath::Min(RangeM > 0.f ? RangeM : ContentionArcs::FanFillMetres, ContentionArcs::FanFillMetres), FanSteps);
	if (Edge.IsEmpty())
	{
		return; // 360: no cone
	}
	const FVector Pivot = Project(ContentionCoords::ToWorld(Centre, View.GroundAt(Centre) + LiftCm), false);
	TArray<FVector2D> Ring;
	bool bAllInFront = Pivot.Z > 0.f;
	for (const FVector2f& P : Edge)
	{
		const FVector S = Project(ContentionCoords::ToWorld(P, View.GroundAt(P) + LiftCm), false);
		bAllInFront = bAllInFront && S.Z > 0.f;
		Ring.Add(FVector2D(S.X, S.Y));
	}
	if (bAllInFront)
	{
		// A wedge, not a closed ring: one triangle per step from the pivot, none from the last point back to the first.
		TArray<FCanvasUVTri> Tris;
		const FLinearColor Fill(Colour.R, Colour.G, Colour.B, ContentionArcs::FanFillAlpha);
		for (int32 I = 0; I + 1 < Ring.Num(); ++I)
		{
			FCanvasUVTri T;
			T.V0_Pos = FVector2D(Pivot.X, Pivot.Y);
			T.V1_Pos = Ring[I];
			T.V2_Pos = Ring[I + 1];
			T.V0_Color = T.V1_Color = T.V2_Color = Fill;
			Tris.Add(T);
		}
		FCanvasTriangleItem Item(Tris, GWhiteTexture);
		Item.BlendMode = SE_BLEND_Translucent;
		Canvas->DrawItem(Item);
	}
	// The two edges, dashed out to the weapon's range (to the fill's end when the range is not known).
	const float Edges = FMath::Max(RangeM, ContentionArcs::FanFillMetres);
	const FLinearColor Line = Dim(Colour, 0.85f);
	DrawDashedGroundRay(View, Centre, ContentionArcs::Turned(Bearing, -0.5f * ArcDeg), Edges, Line, 1.5f);
	DrawDashedGroundRay(View, Centre, ContentionArcs::Turned(Bearing, 0.5f * ArcDeg), Edges, Line, 1.5f);
}

void AContentionHUD::DrawGuardChevron(const AContentionBattleView& View, FVector2f At, FVector2f Bearing,
	const FLinearColor& Colour)
{
	if (!(Bearing.SizeSquared() > 1e-12f))
	{
		return;
	}
	const FVector2f B = Bearing.GetSafeNormal();
	const FVector2f Side(-B.Y, B.X);
	const FVector2f Tip = At + B * (ContentionArcs::GuardChevronMetres + 0.8f);
	const FLinearColor Line = Dim(Colour, ContentionArcs::GuardAlpha + 0.25f);
	const auto Up = [&View](FVector2f M) { return ContentionCoords::ToWorld(M, View.GroundAt(M) + LiftCm); };
	DrawWorldLine(Up(Tip), Up(Tip - B * 1.6f + Side * 1.3f), Line, 0.f, 0.f, 3.f);
	DrawWorldLine(Up(Tip), Up(Tip - B * 1.6f - Side * 1.3f), Line, 0.f, 0.f, 3.f);
}

void AContentionHUD::DrawLaySector(const AContentionBattleView& View, FVector2f Tube, FVector2f Lay, float HalfDeg, float MinM,
	float MaxM, const FLinearColor& Colour)
{
	const TArray<float> Radii = ContentionArcs::BandRadii(MinM, MaxM, ContentionArcs::LayBandRatio, ContentionArcs::LayBandMaxRings);
	if (!Canvas || Radii.IsEmpty() || !(Lay.SizeSquared() > 1e-12f) || !(HalfDeg > 0.f))
	{
		return;
	}
	// The tint: quads between neighbouring rings, two triangles each. A quad with a corner behind the camera is left out
	// (its projection would fold), so a sector reaching behind the eye loses only those far pieces.
	constexpr int32 Steps = 8;
	TArray<FVector> Prev;
	TArray<FCanvasUVTri> Tris;
	const FLinearColor Fill(Colour.R, Colour.G, Colour.B, ContentionArcs::LayFillAlpha);
	for (const float R : Radii)
	{
		TArray<FVector> Row;
		for (const FVector2f& P : ContentionArcs::ArcPoints(Tube, Lay, 2.f * HalfDeg, R, Steps))
		{
			Row.Add(Project(ContentionCoords::ToWorld(P, View.GroundAt(P) + LiftCm), false));
		}
		for (int32 I = 0; Prev.Num() == Row.Num() && I + 1 < Row.Num(); ++I)
		{
			if (Prev[I].Z <= 0.f || Prev[I + 1].Z <= 0.f || Row[I].Z <= 0.f || Row[I + 1].Z <= 0.f)
			{
				continue;
			}
			FCanvasUVTri A;
			A.V0_Pos = FVector2D(Prev[I].X, Prev[I].Y);
			A.V1_Pos = FVector2D(Row[I].X, Row[I].Y);
			A.V2_Pos = FVector2D(Row[I + 1].X, Row[I + 1].Y);
			A.V0_Color = A.V1_Color = A.V2_Color = Fill;
			FCanvasUVTri B = A;
			B.V1_Pos = FVector2D(Row[I + 1].X, Row[I + 1].Y);
			B.V2_Pos = FVector2D(Prev[I + 1].X, Prev[I + 1].Y);
			Tris.Add(A);
			Tris.Add(B);
		}
		Prev = MoveTemp(Row);
	}
	if (!Tris.IsEmpty())
	{
		FCanvasTriangleItem Item(Tris, GWhiteTexture);
		Item.BlendMode = SE_BLEND_Translucent;
		Canvas->DrawItem(Item);
	}
	// The edges, dashed from the tube to the range, so the sector's apex sits on the tube.
	const FLinearColor Line = Dim(Colour, 0.85f);
	DrawDashedGroundRay(View, Tube, ContentionArcs::Turned(Lay, -HalfDeg), MaxM, Line, 1.5f);
	DrawDashedGroundRay(View, Tube, ContentionArcs::Turned(Lay, HalfDeg), MaxM, Line, 1.5f);
}

void AContentionHUD::DrawSetUpRing(const FBox2D& Rect, float Fill, const FLinearColor& Colour)
{
	const FVector2D C = Rect.GetCenter();
	const float R = 0.5f * static_cast<float>(FMath::Max(Rect.GetSize().X, Rect.GetSize().Y)) * 1.3f + Px(5.f);
	constexpr int32 Segments = 48;
	const float T = FMath::Max(1.f, Px(2.f));
	const int32 Lit = FMath::RoundToInt(FMath::Clamp(Fill, 0.f, 1.f) * Segments);
	for (int32 I = 0; I < Segments; ++I)
	{
		const float A0 = UE_TWO_PI * static_cast<float>(I) / Segments - UE_HALF_PI;
		const float A1 = UE_TWO_PI * static_cast<float>(I + 1) / Segments - UE_HALF_PI;
		// The unfilled part stays as a dim track, so an empty ring (packing nearly done) still reads as a ring.
		DrawLine(C.X + R * FMath::Cos(A0), C.Y + R * FMath::Sin(A0), C.X + R * FMath::Cos(A1), C.Y + R * FMath::Sin(A1),
			I < Lit ? Colour : Dim(Colour, 0.3f), T);
	}
}

void AContentionHUD::DrawArcs(const AContentionPlayerController& PC, const AContentionBattleView& View,
	const UContentionSimSubsystem& Sim)
{
	const simcore::DataTables* Data = Sim.GetData();
	if (!Data || !Canvas || !LoadHudSettings())
	{
		return;
	}
	const simcore::World& World = *Sim.GetSim();
	const float Dt = GetWorld() ? GetWorld()->GetDeltaSeconds() : 0.f;
	if (ArcShownBattle != Sim.GetBattleSerial())
	{
		ArcShownBattle = Sim.GetBattleSerial();
		ArcShownDeg.Reset();
	}
	for (const uint32 Q : PC.GetSelection())
	{
		if (Q >= World.squads().size())
		{
			continue;
		}
		const simcore::Squad& S = World.squads()[Q];
		const FLinearColor Colour = SideColour(S.owner);
		FVector2f Centre;
		if (const std::optional<simcore::SquadArc> Arc = World.squadArc(Q);
			Arc && ContentionArcs::CentroidOf(World, Q, Centre))
		{
			// H-3. The fan turns to the sim's heading at the men's pace (H-5), so it swings with them.
			const float Want = BearingDeg(FVector2f(Arc->centre.x, Arc->centre.y));
			float& Shown = ArcShownDeg.FindOrAdd(Q, Want);
			Shown = FMath::FixedTurn(Shown, Want, FanSwingDegPerSec * Dt);
			DrawArcFan(View, Centre, FromBearingDeg(Shown), static_cast<float>(Arc->arcDeg),
				ContentionArcs::EdgeRangeMetres(World, *Data, Q), Colour);
		}
		else if (S.members.size() == 1 && World.soldierAlive(S.members[0]))
		{
			// H-2: a vehicle with a bearing guard.
			if (const std::optional<simcore::Vec2> G = World.soldierGuard(S.members[0]))
			{
				const simcore::Vec2 P = World.soldierPosition(S.members[0]);
				DrawGuardChevron(View, FVector2f(P.x, P.y), FVector2f(G->x, G->y), Colour);
			}
		}
		// H-6: a selected mortar's laid sector, whether or not the fire-mission cursor is up, so the player sees where a re-lay
		// starts before choosing a target. Its own test, not part of the chain above: a squad with a team arc and a lay would
		// show both (squadLay is bounds-checked by the sim too).
		if (const std::optional<simcore::SquadLay> Lay = World.squadLay(Q))
		{
			ContentionFireMission::FBand Band;
			const uint32 Tube = ContentionFireMission::TubeOf(World, Q);
			if (Tube != simcore::kNoSoldier && ContentionFireMission::BandOf(World, *Data, Q, Band))
			{
				const simcore::Vec2 At = World.soldierPosition(Tube);
				DrawLaySector(View, FVector2f(At.x, At.y), FVector2f(Lay->bearing.x, Lay->bearing.y),
					static_cast<float>(Lay->layHalfDeg), Band.MinM, Band.MaxM, Colour);
			}
		}
	}
	FVector2f Cursor;
	if (!PC.IsFireMissionArmed() && PC.IsFaceArmed() && PC.GetPointerGround(Cursor))
	{
		// H-8: the fan each selected directed team would get, and SET UP n s by the cursor.
		for (const uint32 Q : PC.GetSelection())
		{
			FVector2f Centre;
			const std::optional<simcore::SquadArc> Arc = Q < World.squads().size() ? World.squadArc(Q) : std::nullopt;
			if (Arc && ContentionArcs::CentroidOf(World, Q, Centre) && (Cursor - Centre).SizeSquared() > 1.f)
			{
				DrawArcFan(View, Centre, Cursor - Centre, static_cast<float>(Arc->arcDeg),
					ContentionArcs::EdgeRangeMetres(World, *Data, Q), SideColour(World.squads()[Q].owner));
			}
			else if (Q < World.squads().size() && World.squads()[Q].members.size() == 1)
			{
				const simcore::Vec2 P = World.soldierPosition(World.squads()[Q].members[0]);
				if (World.unitArc(World.soldierUnitType(World.squads()[Q].members[0])).kind == simcore::UnitArc::Kind::Turret)
				{
					DrawGuardChevron(View, FVector2f(P.x, P.y), Cursor - FVector2f(P.x, P.y), SideColour(World.squads()[Q].owner));
				}
			}
		}
	}
}

void AContentionHUD::DrawArcCursorText(const AContentionPlayerController& PC, const UContentionSimSubsystem& Sim)
{
	// H-6 / H-8: words by the cursor. Outside a mortar's laid sector the click costs a re-lay, amber; the Face cursor says
	// what set-up the teams would face.
	float X = 0.f;
	float Y = 0.f;
	if (!Canvas || !LoadHudSettings() || !PC.GetPointerPixel(X, Y))
	{
		return;
	}
	const simcore::World& World = *Sim.GetSim();
	FString Text;
	FVector2f Cursor;
	if (PC.IsFireMissionArmed() && PC.GetFireMissionHover() && Sim.GetData())
	{
		// RE-LAY only for a click the tubes would take: out of range the cursor is red and the click is refused.
		const simcore::Vec2 H{PC.GetFireMissionHover()->X, PC.GetFireMissionHover()->Y};
		const TOptional<float> Relay = ContentionArcs::RelaySecondsAt(World, PC.GetSelection(), H);
		if (ContentionArcs::ShowsRelay(ContentionFireMission::CursorFor(World, *Sim.GetData(), PC.GetSelection(), H).bInRange, Relay))
		{
			Text = ContentionArcs::RelayText(Relay.GetValue());
		}
	}
	else if (PC.IsFaceArmed() && PC.GetPointerGround(Cursor))
	{
		if (const TOptional<float> SetUp = ContentionArcs::FaceSetUpSecondsOf(World, PC.GetSelection()))
		{
			Text = ContentionArcs::FaceSetUpText(SetUp.GetValue());
		}
	}
	if (!Text.IsEmpty())
	{
		const float Offset = Px(HudSettings->CursorTextOffsetPixels);
		// Below the cursor's own text (FIRE MISSION, FACE), one line down.
		DrawTextPx(Text, X + Offset, Y + Offset + Px(HudSettings->TextPixels + 2.f), HudSettings->TextPixels,
			PC.IsFireMissionArmed() ? Amber : FLinearColor::White);
	}
}

void AContentionHUD::DrawGhostArcs(const AContentionPlayerController& PC, const AContentionBattleView& View,
	const UContentionSimSubsystem& Sim)
{
	const AContentionPlayerController::FOrderPreview* Preview = PC.GetOrderPreview();
	// H-7: each directed team's fan, and each listed vehicle's guard chevron, where the ghost would halt, along the arrow.
	const simcore::DataTables* Data = Sim.GetData();
	if (!Preview || !Preview->bDragging || !Data || !LoadHudSettings())
	{
		return;
	}
	const simcore::World& World = *Sim.GetSim();
	for (const AContentionPlayerController::FGhostSquad& G : Preview->Squads)
	{
		if (G.Squad >= World.squads().size() || World.squads()[G.Squad].members.empty() || G.Facing.SizeSquared() < 1e-6f)
		{
			continue;
		}
		const simcore::Squad& S = World.squads()[G.Squad];
		const simcore::UnitArc Arc = World.unitArc(World.soldierUnitType(S.members[0]));
		const FLinearColor Colour = SideColour(S.owner);
		if (Arc.kind == simcore::UnitArc::Kind::Team)
		{
			DrawArcFan(View, G.Destination, G.Facing, static_cast<float>(Arc.arcDeg),
				ContentionArcs::EdgeRangeMetres(World, *Data, G.Squad), Colour);
		}
		else if (Arc.kind == simcore::UnitArc::Kind::Turret)
		{
			DrawGuardChevron(View, G.Destination, G.Facing, Colour);
		}
	}
}
