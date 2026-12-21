// Debug overlays (#14): what the sim knows, drawn over the battle. See ContentionOverlay.h. Every value drawn here is
// read from simcore (positions only through the battle view, which interpolates the sim's own positions); nothing is
// measured from the rendered scene except where on screen to draw (CLAUDE.md rule 3).

#include "Camera/PlayerCameraManager.h"
#include "CanvasItem.h"
#include "ContentionAi.h"
#include "ContentionBattleView.h"
#include "ContentionHUD.h"
#include "ContentionCoords.h"
#include "ContentionHudSettings.h"
#include "ContentionOrderSettings.h"
#include "ContentionOverlay.h"
#include "ContentionPlayerController.h"
#include "ContentionSimSubsystem.h"
#include "ContentionWeather.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/World.h"
#include "simcore/los.h"
#include "simcore/world.h"

namespace
{
using ContentionCoords::CmPerMetre;
constexpr float EyeHeightCm = 150.f;   // LOS lines run between chests, so they clear the ground rings
constexpr float LabelHeightCm = 450.f; // squad labels float above the squad
constexpr float MarkHeightCm = 230.f;  // spotting marks above the head
constexpr float GridLiftCm = 15.f;     // grid cells drawn just above the ground
constexpr int32 GridRadiusCells = 48;  // cells drawn each way from the screen centre (97 x 97 = 2 m x 194 m)
constexpr float MinCellPixels = 6.f;   // cell outlines drawn only while a cell is at least this big on screen
// LOS rays (losOpacity calls) per frame: keeps a big selection from stalling the frame. Only the rays are capped:
// target lines and spot-range rings, one per selected soldier at most, are always drawn.
constexpr int32 MaxLosRays = 4000;
const FLinearColor OwnColour(0.35f, 0.9f, 0.47f, 1.f);
const FLinearColor EnemyColour(1.f, 0.4f, 0.3f, 1.f);
const FLinearColor TextColour(0.95f, 0.95f, 0.9f, 1.f);
const FLinearColor SpottedColour(1.f, 0.6f, 0.1f, 1.f);
const FLinearColor UnspottedColour(0.6f, 0.6f, 0.6f, 1.f);
const FLinearColor ExposedColour(1.f, 0.15f, 0.1f, 0.9f);
const FLinearColor TargetColour(1.f, 0.95f, 0.2f, 1.f);

// Every side that owns a squad, ascending.
TArray<simcore::PlayerId> SidesOf(const simcore::World& Sim)
{
	TArray<simcore::PlayerId> Sides;
	for (const simcore::Squad& S : Sim.squads())
	{
		Sides.AddUnique(S.owner);
	}
	Sides.Sort();
	return Sides;
}

bool SpottedByAnotherSide(const simcore::World& Sim, TConstArrayView<simcore::PlayerId> Sides, uint32 Soldier)
{
	const simcore::PlayerId Own = Sim.soldierOwner(Soldier);
	for (simcore::PlayerId P : Sides)
	{
		if (P != Own && Sim.spottedBy(P, Soldier))
		{
			return true;
		}
	}
	return false;
}

simcore::PlayerId LocalPlayer()
{
	return static_cast<simcore::PlayerId>(GetDefault<UContentionOrderSettings>()->LocalPlayer);
}

struct FOverlayContext
{
	const UContentionSimSubsystem* Subsystem = nullptr;
	const simcore::World* Sim = nullptr;
	const AContentionBattleView* View = nullptr;
};

FOverlayContext GetContext(const UWorld* World)
{
	FOverlayContext Out;
	Out.Subsystem = World ? World->GetSubsystem<UContentionSimSubsystem>() : nullptr;
	if (Out.Subsystem && Out.Subsystem->IsRunning())
	{
		Out.Sim = Out.Subsystem->GetSim();
		Out.View = Out.Subsystem->GetBattleView();
	}
	return Out;
}
} // namespace

void AContentionHUD::DrawWorldText(const FString& Text, const FVector& Where, const FLinearColor& Colour, float DownPixels)
{
	FVector S = Project(Where, false);
	if (S.Z <= 0.f)
	{
		return;
	}
	S.Y += DownPixels;
	UFont* Font = GEngine->GetSmallFont();
	float W = 0.f;
	float H = 0.f;
	GetTextSize(Text, W, H, Font);
	DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.45f), S.X - W * 0.5f - 3.f, S.Y - H * 0.5f - 1.f, W + 6.f, H + 2.f);
	DrawText(Text, Colour, S.X - W * 0.5f, S.Y - H * 0.5f, Font);
}

void AContentionHUD::DrawOverlays()
{
	using namespace ContentionOverlay;
	if (GetMask() == None)
	{
		return;
	}
	// Ground first, then lines, then marks and text on top.
	if (IsOn(Grid))
	{
		DrawGridCells();
	}
	if (IsOn(Los))
	{
		DrawLineOfSight();
	}
	if (IsOn(Spotting))
	{
		DrawSpotting();
	}
	if (IsOn(Squads))
	{
		DrawSquadLabels();
	}
	if (IsOn(Buildings))
	{
		DrawBuildingOverlay();
	}
	if (IsOn(Smoke))
	{
		DrawSmokeCells();
	}
	if (IsOn(Dust))
	{
		DrawSmokeCells(true);
	}
	if (IsOn(Ai))
	{
		DrawAiIntent();
	}
	DrawSimTime(); // also says which overlays are on
}

void AContentionHUD::DrawSquadLabels()
{
	const FOverlayContext C = GetContext(GetWorld());
	if (!C.Sim || !C.View)
	{
		return;
	}
	const simcore::World& Sim = *C.Sim;
	const TArray<simcore::PlayerId> Sides = SidesOf(Sim);
	const simcore::PlayerId Local = LocalPlayer();
	for (uint32 Q = 0; Q < Sim.squads().size(); ++Q)
	{
		const simcore::Squad& S = Sim.squads()[Q];
		ContentionOverlay::FSquadSummary Summary;
		Summary.Index = Q;
		Summary.Owner = S.owner;
		Summary.Formation = S.formation;
		Summary.bMoving = S.moving;
		Summary.Total = static_cast<int32>(S.members.size());
		FVector Sum = FVector::ZeroVector;
		int32 Drawn = 0;
		for (uint32 M : S.members)
		{
			if (!Sim.soldierAlive(M))
			{
				continue;
			}
			++Summary.Alive;
			Summary.Firing += Sim.soldierTarget(M) != simcore::kNoTarget ? 1 : 0;
			Summary.Spotted += SpottedByAnotherSide(Sim, Sides, M) ? 1 : 0;
			FVector Where;
			if (C.View->GetSoldierLocation(M, Where))
			{
				Sum += Where;
				++Drawn;
			}
		}
		if (Drawn > 0)
		{
			DrawWorldText(ContentionOverlay::SquadLabel(Summary), Sum / Drawn + FVector(0.f, 0.f, LabelHeightCm),
				S.owner == Local ? OwnColour : EnemyColour);
		}
	}
}

void AContentionHUD::DrawSpotting()
{
	const FOverlayContext C = GetContext(GetWorld());
	if (!C.Sim || !C.View)
	{
		return;
	}
	const simcore::World& Sim = *C.Sim;
	const TArray<simcore::PlayerId> Sides = SidesOf(Sim);
	const simcore::PlayerId Local = LocalPlayer();
	const uint32 Count = static_cast<uint32>(Sim.soldierCount());
	for (uint32 I = 0; I < Count; ++I)
	{
		FVector Where;
		if (!Sim.soldierAlive(I) || !C.View->GetSoldierLocation(I, Where))
		{
			continue;
		}
		if (Sim.soldierOwner(I) != Local)
		{
			// An enemy: a filled orange square if the local side has it spotted, a hollow grey one if not.
			const FVector S = Project(Where + FVector(0.f, 0.f, MarkHeightCm), false);
			if (S.Z <= 0.f)
			{
				continue;
			}
			constexpr float Half = 4.f;
			if (Sim.spottedBy(Local, I))
			{
				DrawRect(SpottedColour, S.X - Half, S.Y - Half, 2.f * Half, 2.f * Half);
			}
			else
			{
				DrawLine(S.X - Half, S.Y - Half, S.X + Half, S.Y - Half, UnspottedColour, 1.f);
				DrawLine(S.X - Half, S.Y + Half, S.X + Half, S.Y + Half, UnspottedColour, 1.f);
				DrawLine(S.X - Half, S.Y - Half, S.X - Half, S.Y + Half, UnspottedColour, 1.f);
				DrawLine(S.X + Half, S.Y - Half, S.X + Half, S.Y + Half, UnspottedColour, 1.f);
			}
		}
		else if (SpottedByAnotherSide(Sim, Sides, I))
		{
			// One of ours the enemy can see.
			DrawGroundRing(Where, 6.f, 80.f, ExposedColour);
		}
	}
}

void AContentionHUD::DrawLineOfSight()
{
	const FOverlayContext C = GetContext(GetWorld());
	const AContentionPlayerController* PC = Cast<AContentionPlayerController>(PlayerOwner);
	const simcore::DataTables* Data = C.Subsystem ? C.Subsystem->GetData() : nullptr;
	if (!C.Sim || !C.View || !PC || PC->GetSelection().IsEmpty())
	{
		return;
	}
	const simcore::World& Sim = *C.Sim;
	const FVector Eye(0.f, 0.f, EyeHeightCm);
	const uint32 Count = static_cast<uint32>(Sim.soldierCount());
	if (!Data || !Data->combat)
	{
		// The v0 rules (#12): no spotting or LOS, every enemy is visible. Only the targets mean anything.
		for (uint32 Q : PC->GetSelection())
		{
			if (Q >= Sim.squads().size())
			{
				continue;
			}
			for (uint32 M : Sim.squads()[Q].members)
			{
				const uint32 T = Sim.soldierAlive(M) ? Sim.soldierTarget(M) : simcore::kNoTarget;
				FVector A;
				FVector B;
				if (T != simcore::kNoTarget && C.View->GetSoldierLocation(M, A) && C.View->GetSoldierLocation(T, B))
				{
					DrawWorldLine(A + Eye, B + Eye, TargetColour);
				}
			}
		}
		return;
	}
	const simcore::CombatRules& Rules = *Data->combat;
	const simcore::GameplayGrid* Grid = C.Subsystem->GetGrid();
	int32 Rays = 0;
	const float SightM = ContentionWeather::SightM(Sim.weather());
	for (uint32 Q : PC->GetSelection())
	{
		if (Q >= Sim.squads().size())
		{
			continue; // the controller drops it next tick
		}
		const simcore::Squad& S = Sim.squads()[Q];
		for (uint32 M : S.members)
		{
			FVector A;
			if (!Sim.soldierAlive(M) || !C.View->GetSoldierLocation(M, A))
			{
				continue;
			}
			const simcore::Vec2 From = Sim.soldierPosition(M);
			// The sim's per-soldier eye (#423): recon optics and the elevated multiplier, not the class value.
			const float Range = Sim.soldierEye(M);
			if (M == S.leader)
			{
				// Under weather the ring shrinks to eye x S / (eye + S), where a moving man in the open is seen (weather.md 6).
				DrawGroundRing(A, 0.f, ContentionWeather::SightRingM(Range, SightM) * CmPerMetre,
					OwnColour * FLinearColor(1.f, 1.f, 1.f, 0.35f));
			}
			for (uint32 E = 0; E < Count && Rays < MaxLosRays; ++E)
			{
				if (!Sim.soldierAlive(E) || Sim.soldierOwner(E) == S.owner)
				{
					continue;
				}
				const simcore::Vec2 To = Sim.soldierPosition(E);
				FVector B;
				if (simcore::lengthSq(To - From) > Range * Range || !C.View->GetSoldierLocation(E, B))
				{
					continue;
				}
				++Rays;
				// Height in sight (#1325): the sim's sight heights of both men, so the ground blocks the ray where it
				// blocks spotting.
				const float Opacity = ContentionOverlay::LosRayOpacity(Sim, Grid, Rules, M, From, E, To);
				DrawWorldLine(A + Eye, B + Eye, ContentionOverlay::LosColour(Opacity));
			}
			const uint32 T = Sim.soldierTarget(M);
			FVector B;
			if (T != simcore::kNoTarget && C.View->GetSoldierLocation(T, B))
			{
				DrawWorldLine(A + Eye, B + Eye, TargetColour);
			}
		}
	}
}

void AContentionHUD::DrawGridCells()
{
	const FOverlayContext C = GetContext(GetWorld());
	const APlayerCameraManager* Camera = PlayerOwner ? PlayerOwner->PlayerCameraManager.Get() : nullptr;
	if (!C.Sim || !Camera || !Canvas)
	{
		return;
	}
	// The ground under the screen centre: where to centre the patch and how high to draw it. Presentation only: the
	// cells and their classes come from the sim's grid below.
	const FVector EyeAt = Camera->GetCameraLocation();
	const FVector Forward = Camera->GetCameraRotation().Vector();
	FHitResult Hit;
	FCollisionQueryParams Params(TEXT("ContentionOverlayGround"), false);
	FVector Centre;
	if (GetWorld()->LineTraceSingleByChannel(Hit, EyeAt, EyeAt + Forward * 1.0e7, ECC_Visibility, Params))
	{
		Centre = Hit.ImpactPoint;
	}
	else if (Forward.Z < -0.01)
	{
		Centre = EyeAt + Forward * (-EyeAt.Z / Forward.Z); // the z = 0 plane
	}
	else
	{
		return; // looking at the sky
	}
	const float Z = static_cast<float>(Centre.Z) + GridLiftCm;
	const simcore::GameplayGrid* Grid = C.Subsystem->GetGrid();
	const FVector2f CentreM = ContentionCoords::ToSim(Centre);
	const simcore::CellXY Mid = simcore::cellOf(simcore::Vec2{CentreM.X, CentreM.Y});
	const float CellCm = static_cast<float>(simcore::kCellSizeM) * CmPerMetre;

	// Project the lattice corners once: (2R + 2)^2 points for (2R + 1)^2 cells.
	constexpr int32 Side = 2 * GridRadiusCells + 2;
	TArray<FVector> Corners;
	Corners.SetNumUninitialized(Side * Side);
	const int32 X0 = Mid.x - GridRadiusCells;
	const int32 Y0 = Mid.y - GridRadiusCells;
	// Cell corner (I, J) is sim point (I, J) * cell size.
	const float CellM = static_cast<float>(simcore::kCellSizeM);
	auto CornerAt = [&](int32 I, int32 J) { return ContentionCoords::ToWorld(I * CellM, J * CellM, Z); };
	for (int32 J = 0; J < Side; ++J)
	{
		for (int32 I = 0; I < Side; ++I)
		{
			Corners[J * Side + I] = Project(CornerAt(X0 + I, Y0 + J), false);
		}
	}
	auto Corner = [&](int32 I, int32 J) -> const FVector& { return Corners[J * Side + I]; };

	TArray<FCanvasUVTri> Tris;
	Tris.Reserve((Side - 1) * (Side - 1) * 2);
	const bool bOutlines = CmPerPixelAt(Centre) * MinCellPixels <= CellCm;
	// Canvas lines draw opaque (their alpha is ignored), so a faint line is a dark one.
	const FLinearColor LatticeColour(0.28f, 0.3f, 0.22f, 1.f);
	for (int32 J = 0; J + 1 < Side; ++J)
	{
		for (int32 I = 0; I + 1 < Side; ++I)
		{
			const FVector& A = Corner(I, J);
			const FVector& B = Corner(I + 1, J);
			const FVector& D = Corner(I + 1, J + 1);
			const FVector& E = Corner(I, J + 1);
			if (A.Z <= 0.f || B.Z <= 0.f || D.Z <= 0.f || E.Z <= 0.f)
			{
				continue; // behind the camera
			}
			const simcore::CellXY Cell{X0 + I, Y0 + J};
			FLinearColor Fill = ContentionOverlay::TerrainColour(simcore::terrainOfCell(Grid, Cell));
			if (Grid && Grid->inBounds(Cell.x, Cell.y)
				&& !Grid->passable(static_cast<uint32>(Cell.x), static_cast<uint32>(Cell.y), simcore::Mobility::Foot))
			{
				Fill = FLinearColor(0.05f, 0.05f, 0.05f, 0.6f); // no one walks here
			}
			FCanvasUVTri T1;
			T1.V0_Pos = FVector2D(A.X, A.Y);
			T1.V1_Pos = FVector2D(B.X, B.Y);
			T1.V2_Pos = FVector2D(D.X, D.Y);
			T1.V0_Color = T1.V1_Color = T1.V2_Color = Fill;
			FCanvasUVTri T2 = T1;
			T2.V1_Pos = FVector2D(D.X, D.Y);
			T2.V2_Pos = FVector2D(E.X, E.Y);
			Tris.Add(T1);
			Tris.Add(T2);

			const simcore::Feature F = simcore::featureOfCell(Grid, Cell);
			if (F != simcore::Feature::None)
			{
				const FLinearColor Edge = ContentionOverlay::FeatureColour(F);
				DrawLine(A.X, A.Y, B.X, B.Y, Edge, 2.f);
				DrawLine(B.X, B.Y, D.X, D.Y, Edge, 2.f);
				DrawLine(D.X, D.Y, E.X, E.Y, Edge, 2.f);
				DrawLine(E.X, E.Y, A.X, A.Y, Edge, 2.f);
			}
			if (C.Sim && C.Sim->isBreachedCell(Cell))
			{
				// A cell a breaching charge opened (engineers.md 7, #450): the grid above is the map's, which still has the
				// wall or hedge there, so these are the cells the sim has cleared.
				const FLinearColor Gap(1.f, 0.2f, 0.9f, 1.f);
				DrawLine(A.X, A.Y, B.X, B.Y, Gap, 3.f);
				DrawLine(B.X, B.Y, D.X, D.Y, Gap, 3.f);
				DrawLine(D.X, D.Y, E.X, E.Y, Gap, 3.f);
				DrawLine(E.X, E.Y, A.X, A.Y, Gap, 3.f);
			}
		}
	}
	if (bOutlines)
	{
		// Cell edges as whole grid lines (a straight line stays straight in perspective), one per row and column.
		for (int32 K = 0; K < Side; ++K)
		{
			DrawWorldLine(CornerAt(X0, Y0 + K), CornerAt(X0 + Side - 1, Y0 + K),
				LatticeColour);
			DrawWorldLine(CornerAt(X0 + K, Y0), CornerAt(X0 + K, Y0 + Side - 1),
				LatticeColour);
		}
	}
	if (!Tris.IsEmpty())
	{
		FCanvasTriangleItem Item(Tris, GWhiteTexture);
		Item.BlendMode = SE_BLEND_Translucent;
		Canvas->DrawItem(Item);
	}
	const FString Label = Grid ? FString::Printf(TEXT("grid %ux%u cells"), Grid->width(), Grid->height())
							   : FString(TEXT("no grid: open plain (WorldConfig.grid null until map 01 loads, #90)"));
	DrawWorldText(Label, FVector(Centre.X, Centre.Y, Z), TextColour);
}

void AContentionHUD::DrawSmokeCells(bool bDust)
{
	const FOverlayContext C = GetContext(GetWorld());
	if (!C.Sim || !C.View || !Canvas)
	{
		return;
	}
	// Every cell the sim says has smoke now: the cells of each active cloud's disc, read back through smokeDensity so the
	// tint is the sim's own layer and not a second copy of the disc rule. A cell covered by two clouds is tinted once.
	TSet<int64> Done;
	TArray<FCanvasUVTri> Tris;
	constexpr float LiftCm = 20.f;
	const float CellM = static_cast<float>(simcore::kCellSizeM);
	for (const simcore::SmokeCloudView& Cloud : C.Sim->smokeClouds())
	{
		if (Cloud.density <= 0 || (Cloud.source == simcore::SmokeSource::Dust) != bDust)
		{
			continue; // waiting to start: no cell has smoke yet; or the other layer's cloud
		}
		const int32 R = static_cast<int32>(Cloud.radius);
		for (int32 Dy = -R; Dy <= R; ++Dy)
		{
			for (int32 Dx = -R; Dx <= R; ++Dx)
			{
				const simcore::CellXY Cell{Cloud.centre.x + Dx, Cloud.centre.y + Dy};
				const float D = static_cast<float>(bDust ? C.Sim->dustDensity(Cell) : C.Sim->smokeDensity(Cell));
				bool bSeen = false;
				Done.Add((static_cast<int64>(Cell.y) << 32) | static_cast<uint32>(Cell.x), &bSeen);
				if (D <= 0.f || bSeen)
				{
					continue;
				}
				FVector Corner[4];
				bool bVisible = true;
				for (int32 K = 0; K < 4; ++K)
				{
					const float X = (Cell.x + (K == 1 || K == 2 ? 1 : 0)) * CellM;
					const float Y = (Cell.y + (K >= 2 ? 1 : 0)) * CellM;
					Corner[K] = Project(ContentionCoords::ToWorld(X, Y, C.View->GroundAt(FVector2f(X, Y)) + LiftCm), false);
					bVisible = bVisible && Corner[K].Z > 0.f; // not behind the camera
				}
				if (!bVisible)
				{
					continue;
				}
				FCanvasUVTri T1;
				T1.V0_Pos = FVector2D(Corner[0].X, Corner[0].Y);
				T1.V1_Pos = FVector2D(Corner[1].X, Corner[1].Y);
				T1.V2_Pos = FVector2D(Corner[2].X, Corner[2].Y);
				T1.V0_Color = T1.V1_Color = T1.V2_Color =
					bDust ? ContentionOverlay::DustCellColour(D) : ContentionOverlay::SmokeCellColour(D);
				FCanvasUVTri T2 = T1;
				T2.V1_Pos = FVector2D(Corner[2].X, Corner[2].Y);
				T2.V2_Pos = FVector2D(Corner[3].X, Corner[3].Y);
				Tris.Add(T1);
				Tris.Add(T2);
			}
		}
	}
	if (!Tris.IsEmpty())
	{
		FCanvasTriangleItem Item(Tris, GWhiteTexture);
		Item.BlendMode = SE_BLEND_Translucent;
		Canvas->DrawItem(Item);
	}
}

void AContentionHUD::DrawAiIntent()
{
	const FOverlayContext C = GetContext(GetWorld());
	if (!C.Sim || !C.View || !Canvas)
	{
		return;
	}
	const simcore::World& Sim = *C.Sim;
	const simcore::VictoryConfig* Victory = Sim.victory();
	const simcore::PlayerId Local = LocalPlayer();
	// The sim's own point names (file order, as the commander's point indices); empty when the index is none or unknown.
	auto PointName = [Victory](uint32 Point) -> FString
	{
		return Victory && Point < Victory->points.size() ? FString(UTF8_TO_TCHAR(Victory->points[Point].name.c_str())) : FString();
	};
	auto GroundPoint = [&C](simcore::Vec2 P, float LiftCm)
	{
		return ContentionCoords::ToWorld(static_cast<float>(P.x), static_cast<float>(P.y),
			C.View->GroundAt(FVector2f(static_cast<float>(P.x), static_cast<float>(P.y))) + LiftCm);
	};
	for (const simcore::Commander& Commander : C.Subsystem->GetCommanders())
	{
		const FLinearColor Colour = Commander.player() == Local ? OwnColour : EnemyColour;
		const simcore::AiIntent& Intent = Commander.intent();
		for (const simcore::AiSquadIntent& SquadIntent : Intent.squads)
		{
			if (SquadIntent.squad >= Sim.squads().size())
			{
				continue;
			}
			FVector From;
			const uint32 Leader = Sim.squads()[SquadIntent.squad].leader;
			if (Leader == simcore::kNoSoldier || !C.View->GetSoldierLocation(Leader, From))
			{
				continue;
			}
			From.Z += EyeHeightCm;
			if (SquadIntent.hasGoal)
			{
				DrawWorldLine(From, GroundPoint(SquadIntent.goal, EyeHeightCm), Colour, 12.f, 8.f);
				DrawGroundRing(GroundPoint(SquadIntent.goal, 20.f), 0.f, 150.f, Colour);
			}
			DrawWorldText(ContentionAi::SquadLabel(SquadIntent.job, PointName(SquadIntent.point), SquadIntent.phase,
							  SquadIntent.resting),
				From + FVector(0.f, 0.f, LabelHeightCm - EyeHeightCm), Colour);
		}
		const simcore::AiPlanIntent& Plan = Intent.plan;
		if (Plan.active)
		{
			const FLinearColor PlanColour(1.f, 0.85f, 0.2f, 1.f);
			const FVector Stage = GroundPoint(Plan.stage, 30.f);
			DrawGroundRing(Stage, 0.f, 500.f, PlanColour); // the stage point S
			DrawWorldText(ContentionAi::PlanLabel(PointName(Plan.target), Plan.phase, Intent.standing),
				Stage + FVector(0.f, 0.f, 400.f), PlanColour);
			if (Victory && Plan.target < Victory->points.size())
			{
				const simcore::VictoryPointConfig& Target = Victory->points[Plan.target];
				const FVector Centre = GroundPoint(Target.centre, 30.f);
				DrawGroundRing(Centre, 0.f, static_cast<float>(Target.radius) * CmPerMetre, PlanColour); // the target ring
				DrawWorldLine(Stage, Centre, PlanColour, 24.f, 12.f);
			}
		}
		for (const simcore::AiContact& Contact : Intent.contacts)
		{
			// A cross, faded by age (opponent-ai.md 9); canvas lines ignore alpha, so fade the colour toward black.
			const float Fade = ContentionAi::ContactAlpha(Sim.tick() > Contact.seen ? Sim.tick() - Contact.seen : 0);
			const FLinearColor Faded(EnemyColour.R * Fade, EnemyColour.G * Fade, EnemyColour.B * Fade, 1.f);
			const FVector At = GroundPoint(Contact.pos, 60.f);
			constexpr float ArmCm = 150.f;
			DrawWorldLine(At + FVector(-ArmCm, -ArmCm, 0.f), At + FVector(ArmCm, ArmCm, 0.f), Faded);
			DrawWorldLine(At + FVector(-ArmCm, ArmCm, 0.f), At + FVector(ArmCm, -ArmCm, 0.f), Faded);
			DrawWorldText(ContentionAi::ContactLabel(Contact.men, Contact.vehicle), At + FVector(0.f, 0.f, 250.f), Faded);
		}
	}
}

void AContentionHUD::DrawSimTime()
{
	const FOverlayContext C = GetContext(GetWorld());
	UFont* Font = GEngine->GetSmallFont();
	float X = 12.f;
	float Y = 12.f;
	if (C.Sim && Canvas && LoadHudSettings())
	{
		// hud.md 2: under the player HUD's top bar (#129), pushed down by 64 reference px.
		Y += 64.f * Canvas->ClipY / HudSettings->ReferenceHeightPixels;
	}
	float W = 0.f;
	float H = 0.f;
	TArray<FString> Lines;
	Lines.Add(FString::Printf(TEXT("Overlays: %s  (console: Contention.Overlay)"),
		*ContentionOverlay::Describe(ContentionOverlay::GetMask())));
	if (ContentionOverlay::IsOn(ContentionOverlay::SimTime))
	{
		if (C.Sim)
		{
			const ContentionOverlay::FStepTiming& T = C.Subsystem->GetStepTiming();
			Lines.Add(FString::Printf(TEXT("Sim tick %u  soldiers %d  step %.3f ms (avg %.3f, worst %.3f, budget %.0f)"),
				C.Sim->tick(), static_cast<int32>(C.Sim->soldierCount()), T.Last(), T.Average(), T.Max(),
				static_cast<double>(simcore::kTickSeconds) * 1000.0));
		}
		else
		{
			Lines.Add(TEXT("Sim not running (Contention.Battle starts the demo)"));
		}
	}
	for (const FString& Line : Lines)
	{
		GetTextSize(Line, W, H, Font);
		DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.5f), X - 4.f, Y - 1.f, W + 8.f, H + 2.f);
		DrawText(Line, TextColour, X, Y, Font);
		Y += H + 4.f;
	}
}
