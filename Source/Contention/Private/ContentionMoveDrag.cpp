// Right-button drag orders (#911, orders.md 5.1, formations.md 11.7): the preview of where each man would halt and the
// order itself. The preview only reads the sim (World::planHalts: no state change, no Rng); the order is the same
// Move command a click sends, with Command::finalHeading. Presentation never decides (CLAUDE.md rule 3).

#include "Contention.h"
#include "ContentionApproachCue.h"
#include "ContentionCoords.h"
#include "ContentionHUD.h"
#include "ContentionOrderSettings.h"
#include "ContentionPlayerController.h"
#include "ContentionSimSubsystem.h"
#include "Engine/World.h"
#include "simcore/world.h"

void AContentionPlayerController::BeginMoveDrag(FVector2D Pixel)
{
	bMoveDown = false;
	bMoveEligible = false;
	bMoveCancelled = false;
	MoveDragGround.Reset();
	Preview = FOrderPreview();
	CueLines.Reset();
	const AContentionHUD* Hud = GetContentionHud();
	if (Hud && Hud->HitTest(Pixel).Kind != FContentionHudHit::EKind::None)
	{
		return; // a right click on the panel or bar is not a point on the ground
	}
	bMoveDown = true;
	MovePressPixel = Pixel;
	MoveLastPixel = Pixel;
	// Only a plain point on the ground can start a drag: an enemy, a carrier or a building under the press is a click
	// whose order OrderMoveAt picks on release.
	bool bGhost = false;
	FVector Ground;
	simcore::CellXY Cell;
	if (Selection.IsEmpty() || EnemyTargetAt(Pixel, bGhost) != INDEX_NONE || CarrierTargetAt(Pixel) != INDEX_NONE
		|| (BuildingAtPixel(Pixel, Cell) && SelectedInfantryLiving() > 0) || !PixelToGround(Pixel, Ground))
	{
		return;
	}
	MovePressWorld = Ground;
	MovePressGround = ContentionCoords::ToSim(Ground);
	bMoveEligible = FMath::Abs(MovePressGround.X) <= BoundsHalfExtentMetres && FMath::Abs(MovePressGround.Y) <= BoundsHalfExtentMetres;
	RebuildPreview();
}

void AContentionPlayerController::UpdateMoveDrag(FVector2D Pixel)
{
	if (!bMoveDown || !bMoveEligible || bMoveCancelled || !Settings)
	{
		return;
	}
	MoveLastPixel = Pixel;
	MoveDragGround.Reset();
	if (FVector2D::Distance(Pixel, MovePressPixel) > Settings->DragThresholdPixels)
	{
		FVector Ground;
		// The same on-map test OrderMove puts on DragTo: a drag that ends off the map shows no arrow or line, so the
		// preview never promises a heading the order would drop.
		if (PixelToGround(Pixel, Ground))
		{
			const FVector2f Sim = ContentionCoords::ToSim(Ground);
			if (FMath::Abs(Sim.X) <= BoundsHalfExtentMetres && FMath::Abs(Sim.Y) <= BoundsHalfExtentMetres)
			{
				MoveDragGround = Sim;
			}
		}
	}
	RebuildPreview();
}

bool AContentionPlayerController::CancelMoveDrag()
{
	if (!bMoveDown || bMoveCancelled)
	{
		return false;
	}
	bMoveCancelled = true;
	UE_LOG(LogContention, Display, TEXT("Orders: move drag cancelled"));
	return true;
}

void AContentionPlayerController::EndMoveDrag(FVector2D Pixel, bool bCareful, bool bAdd)
{
	if (!bMoveDown)
	{
		return;
	}
	UpdateMoveDrag(Pixel);
	const bool bCancelled = bMoveCancelled;
	const FVector2f A = MovePressGround;
	const TOptional<FVector2f> B = MoveDragGround;
	// From the drag itself, not the preview: an empty preview (match over) must not lose the heading.
	const bool bDragged = bMoveEligible && B.IsSet() && ContentionSelection::DragIsOrder(A, *B, ContentionSelection::MinDragMetres);
	const FVector2D ClickPixel = MovePressPixel;
	bMoveDown = false;
	bMoveEligible = false;
	bMoveCancelled = false;
	MoveDragGround.Reset();
	Preview = FOrderPreview();
	if (bCancelled)
	{
		return;
	}
	if (!bDragged || !B)
	{
		OrderMoveAt(ClickPixel, bCareful, bAdd); // a click, or a drag too short to count
		return;
	}
	// A drag is not the first click of a double click, and it spends an armed pace like any ground order.
	LastGroundClickTime = -1.f;
	const ContentionHud::EPace Pace = GroundMovePace(true, bCareful, bAdd, -1.f); // a drag: no double click
	ArmedPace.Reset();
	if (OrderMove(A, Pace, B))
	{
		LastOrderWhere = MovePressWorld; // the flash is where the press hit the ground, as a click's is
		LastOrderTime = GetWorld()->GetTimeSeconds();
	}
}

void AContentionPlayerController::RebuildPreview()
{
	Preview = FOrderPreview();
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Sim->GetSim() || !Settings || Sim->IsMatchOver())
	{
		CueLines.Reset();
		return;
	}
	if (Selection.IsEmpty())
	{
		CueLines.Reset();
		return; // PlayerTick prunes the dead from the selection each frame
	}
	const simcore::World& World = *Sim->GetSim();
	TArray<FVector2f> Centres;
	for (uint32 Q : Selection)
	{
		FVector2f Sum = FVector2f::ZeroVector;
		int32 N = 0;
		for (uint32 M : World.squads()[Q].members)
		{
			if (World.soldierAlive(M))
			{
				const simcore::Vec2 P = World.soldierPosition(M);
				Sum += FVector2f(P.x, P.y);
				++N;
			}
		}
		Centres.Add(N > 0 ? Sum / static_cast<float>(N) : Sum);
	}
	const FVector2f A = MovePressGround;
	const bool bDrag = MoveDragGround.IsSet() && ContentionSelection::DragIsOrder(A, *MoveDragGround, ContentionSelection::MinDragMetres);
	const bool bLine = bDrag && Centres.Num() > 1;
	// The same targets and facing OrderMove sends. Before a drag: where a plain click would send them, facing the way
	// they would walk (the halt turns to the route when the move has no final heading).
	const TArray<FVector2f> Targets = bLine ? ContentionSelection::LineTargets(Centres, A, *MoveDragGround)
											: ContentionSelection::GroupMoveTargets(Centres, A, Settings->GroupRadiusMetres);
	const FVector2f DragFacing = bDrag ? ContentionSelection::DragFacing(Centres, A, *MoveDragGround) : FVector2f::ZeroVector;
	TArray<simcore::HaltPlanRequest> Requests;
	TArray<FVector2f> Facings;
	for (int32 I = 0; I < Selection.Num(); ++I)
	{
		FVector2f Face = DragFacing;
		if (!bDrag)
		{
			Face = Targets[I] - Centres[I];
			if (!Face.Normalize(UE_KINDA_SMALL_NUMBER))
			{
				Face = FVector2f(0.f, 1.f);
			}
		}
		Facings.Add(Face);
		simcore::HaltPlanRequest R;
		R.squad = Selection[I];
		R.destination = {Targets[I].X, Targets[I].Y};
		R.heading = {Face.X, Face.Y};
		// A drag's order carries DragFacing as Command::finalHeading (OrderMove): the plan must use it as the
		// halt's Q too (rule 2a). A click's order carries none, and Face is only the walking-direction guess (#999).
		R.hasFinalHeading = bDrag;
		Requests.Add(R);
	}
	const std::vector<simcore::HaltPlan> Plans = World.planHalts(std::span<const simcore::HaltPlanRequest>(Requests.GetData(), Requests.Num())); // squad index order: Selection is ascending
	Preview.bDragging = bDrag;
	Preview.bLine = bLine;
	Preview.A = A;
	Preview.B = bDrag ? *MoveDragGround : A;
	Preview.Facing = DragFacing;
	for (int32 I = 0; I < Selection.Num() && I < static_cast<int32>(Plans.size()); ++I)
	{
		FGhostSquad& G = Preview.Squads.AddDefaulted_GetRef();
		G.Squad = Selection[I];
		G.Destination = Targets[I];
		G.Facing = Facings[I];
		for (const simcore::HaltPlanMember& M : Plans[I].members)
		{
			FGhostMan Man;
			Man.Stand = FVector2f(M.stand.x, M.stand.y);
			Man.Cover = ContentionSelection::CoverGhost(M.rank, M.hidden);
			if (M.seeker)
			{
				++G.Seekers;
				G.Heavy += M.rank >= 2 ? 1 : 0;
				G.Covered += M.rank >= 1 ? 1 : 0;
			}
			G.Men.Add(Man);
		}
	}
	// The pace the release would send (EndMoveDrag, OrderMoveAt), from the keys held now.
	UpdateApproachCue(GroundMovePace(bDrag, IsCarefulHeld(), IsAddHeld(), LastGroundClickTime));
}

void AContentionPlayerController::UpdateApproachCue(ContentionHud::EPace Pace)
{
	using namespace ContentionApproachCue;
	const UContentionSimSubsystem* Sim = GetSim();
	if (!Sim || !Sim->GetSim() || !Settings || Settings->LocalPlayer < 0)
	{
		CueLines.Reset();
		return;
	}
	const simcore::World& World = *Sim->GetSim();
	TArray<FCueLine> Next;
	for (const FGhostSquad& G : Preview.Squads)
	{
		const int64 Vehicle = CueVehicle(World, G.Squad);
		if (Vehicle == INDEX_NONE)
		{
			continue; // infantry, or a knocked-out vehicle: no cue
		}
		const simcore::Vec2 P = World.soldierPosition(static_cast<uint32>(Vehicle));
		const FVector2f Now(P.x, P.y);
		FCueLine* Old = CueLines.FindByPredicate([&G, Vehicle](const FCueLine& L) {
			return L.Squad == G.Squad && L.Vehicle == static_cast<uint32>(Vehicle);
		});
		FCueLine Line = Old ? MoveTemp(*Old) : FCueLine();
		// previewRoute() runs a path search: asked when the target or the vehicle has moved, not every frame.
		const bool bReroute = !Old || FVector2f::Distance(Line.Target, G.Destination) > RetargetMetres
			|| FVector2f::Distance(Line.AskedFrom, Now) > RerouteMetres;
		if (bReroute)
		{
			Line.Squad = G.Squad;
			Line.Vehicle = static_cast<uint32>(Vehicle);
			Line.Target = G.Destination;
			Line.AskedFrom = Now;
			Line.Route = CueRoute(World, G.Squad, G.Destination);
		}
		// Who is spotted changes with the sim tick, the posture with the pace.
		if (bReroute || Line.SeenTick != World.tick() || Line.Pace != Pace)
		{
			TArray<FVector2f> Drawn = Line.Route;
			if (!Drawn.IsEmpty())
			{
				Drawn[0] = Now; // the line starts where the vehicle stands now
			}
			Line.Samples = SampleRoute(Drawn);
			Line.Seen = SeenAt(World, static_cast<uint8>(Settings->LocalPlayer), Line.Vehicle, Line.Samples, Pace);
			Line.SeenTick = World.tick();
			Line.Pace = Pace;
			// Logged when the target, the pace or the seen stretches change (not the route's length as the vehicle drives).
			const FString Key = FString::Printf(TEXT("%.1f %.1f %d "), Line.Target.X, Line.Target.Y, static_cast<int32>(Pace))
				+ FString::Join(SeenStretches(Line.Samples, Line.Seen), TEXT(" ")) + (Line.Route.IsEmpty() ? TEXT("none") : TEXT(""));
			if (Key != Line.Logged)
			{
				Line.Logged = Key;
				UE_LOG(LogContention, Display, TEXT("%s on tick %u"), *CueLine(G.Squad, Line.Target, Pace, Line.Samples, Line.Seen),
					World.tick());
			}
		}
		Next.Add(MoveTemp(Line));
	}
	CueLines = MoveTemp(Next);
}
