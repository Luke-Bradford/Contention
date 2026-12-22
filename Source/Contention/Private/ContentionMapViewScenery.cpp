#include "ContentionMapView.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Contention.h"
#include "ContentionCivilFleet.h"
#include "ContentionCoords.h"
#include "ContentionMapMesh.h"
#include "ContentionProps.h"
#include "ContentionSimSubsystem.h"
#include "ContentionTreeSwap.h"
#include "ContentionVfx.h"
#include "DrawDebugHelpers.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"

// Destruction presentation A (#615, docs/design/destruction.md 2, 4-7, 16): the rule swaps of every scenery class the sim
// wears that has no swap of its own yet (cars are SyncProps, lone trees SyncTrees, buildings SyncBuildings): the other
// map props, wall / hedge / fence cells, the trees of woods and craters. Every swap is a pure function of the sim's state
// (World::propState, cellDamages), applied in the frame the state changes: nothing is queued or capped, nothing is
// read back, and no rule rests on a mesh (CLAUDE.md rule 3). No physics anywhere.

namespace
{
using ContentionCoords::CmPerMetre;

TAutoConsoleVariable<int32> CVarDestructionDebug(TEXT("Contention.DestructionDebug"), 0,
	TEXT("1: label every map prop with its state and points, box every cell the sim has worn (wall, hedge, fence, wood, crater)."),
	ECVF_Default);

// The craters, as the spec's "small, large" two meshes. Diameters on the ground (m): an 81 mm bomb to a 155 shell
// (destruction.md 6: "3-5 m across"). For the older meshes this is the whole footprint (bounds).
constexpr float SmallCraterM = 1.6f;
constexpr float LargeCraterM = 3.8f;
// Codex's craters (#906, tools/art/court/COMBAT.md): a torn rim with the spoil thrown outside it, sized by the rim. Small = the
// 81-120 mm crater (rim about 1.8 m), large = the 152/155 mm one (about 4 m). Each mesh's own rim is its record's diameter_m.
struct FCraterArt
{
	const TCHAR* Path;
	float MeshRimM;
	float TargetRimM;
};
const FCraterArt CodexCraters[2] = {
	{TEXT("/Game/Bench/Court/Combat/Craters/SM_crater_medium.SM_crater_medium"), 2.5f, 1.8f},
	{TEXT("/Game/Bench/Court/Combat/Craters/SM_crater_large.SM_crater_large"), 5.0f, 4.0f},
};
// vfx.json destruction.craters_live: past it no more crater meshes are drawn (the decal fallback is not built yet).
constexpr int32 CratersLive = 2000;
const FVector Hidden(KINDA_SMALL_NUMBER);

// One table entry in one number: cell index, class and state, exactly (the cell below 2^32, the class and state below 256).
uint64 PackCell(const simcore::CellDamage& E)
{
	return static_cast<uint64>(E.cell) << 16 | static_cast<uint64>(E.cls) << 8 | static_cast<uint64>(E.state & 255);
}

uint32 CellKey(uint32 CellIndex, simcore::DestructionClass Class)
{
	return CellIndex * 16u + static_cast<uint32>(Class);
}

// A state of a class is "gone" when the rules say so, or one past the last state (the sim's goneState).
bool IsGone(const simcore::DestructionClassRules& Rules, int32 State)
{
	return State >= static_cast<int32>(Rules.states.size()) || (State >= 0 && Rules.states[static_cast<size_t>(State)].gone);
}

FString StateId(const simcore::DestructionClassRules& Rules, int32 State)
{
	return State >= 0 && State < static_cast<int32>(Rules.states.size()) ? FString(UTF8_TO_TCHAR(Rules.states[static_cast<size_t>(State)].id.c_str()))
																		   : FString();
}
} // namespace

UStaticMesh* AContentionMapView::CraterMesh(bool bLarge)
{
	if (!bCraterTried)
	{
		bCraterTried = true;
		const TCHAR* const OldIds[2] = {TEXT("crater_soil_150"), TEXT("crater_soil_300")};
		for (int32 I = 0; I < 2; ++I)
		{
			TObjectPtr<UStaticMesh>& Slot = I == 0 ? CraterSmall : CraterLarge;
			Slot = LoadObject<UStaticMesh>(nullptr, CodexCraters[I].Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
			CraterRimM[I] = Slot ? CodexCraters[I].MeshRimM : 0.f;
			if (!Slot) // Codex's package not imported here: the older crater
			{
				Slot = LoadObject<UStaticMesh>(nullptr, *ContentionCivilFleet::MeshPath(OldIds[I]), nullptr, LOAD_NoWarn | LOAD_Quiet);
			}
		}
		auto Which = [this](const UStaticMesh* M, int32 I) { return !M ? TEXT("MISSING") : CraterRimM[I] > 0.f ? TEXT("Codex #906") : TEXT("older"); };
		UE_LOG(LogContention, Display, TEXT("Map view: crater meshes small %s, large %s"), Which(CraterSmall, 0), Which(CraterLarge, 1));
	}
	return bLarge ? CraterLarge.Get() : CraterSmall.Get();
}

UInstancedStaticMeshComponent* AContentionMapView::CraterBatch(bool bLarge)
{
	TObjectPtr<UInstancedStaticMeshComponent>& Ism = bLarge ? CraterIsmLarge : CraterIsmSmall;
	UStaticMesh* Mesh = Ism ? nullptr : CraterMesh(bLarge);
	if (Mesh)
	{
		for (const FStaticMaterial& Slot : Mesh->GetStaticMaterials())
		{
			ContentionVfx::ReadyMaterial(Slot.MaterialInterface);
		}
		Ism = NewObject<UInstancedStaticMeshComponent>(this);
		Ism->SetStaticMesh(Mesh);
		Ism->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Ism->SetupAttachment(RootComponent);
		Ism->RegisterComponent();
	}
	return Ism;
}

void AContentionMapView::SyncScenery()
{
	const UContentionSimSubsystem* Subsystem = SimSubsystem();
	const simcore::World* World = Subsystem && Subsystem->IsRunning() ? Subsystem->GetSim() : nullptr;
	const simcore::DataTables* Data = Subsystem ? Subsystem->GetData() : nullptr;
	const simcore::DestructionRules* Rules = Data && Data->combat ? &Data->combat->destruction : nullptr;
	if (!World || !Rules || !Rules->enabled || !Subsystem->GetGrid())
	{
		return;
	}
	for (int32 I = 0; I < PropDraws.Num(); ++I)
	{
		const FPropDraw& P = PropDraws[I];
		if (static_cast<uint32>(P.SimProp) < World->propCount() && World->propState(static_cast<uint32>(P.SimProp)) != P.Drawn)
		{
			ApplyPropState(I, World->propState(static_cast<uint32>(P.SimProp)));
		}
	}
	// The cell table is sorted and holds only worn cells. It is compared entry by entry with the last one seen (no hash, so no
	// collision can hide a change), and with the number of breaches: a cut can free a cell a crater waits under.
	const std::vector<simcore::CellDamage>& Table = World->cellDamages();
	bool bChanged = Table.size() != SceneryTable.Num() || World->breaches().size() != SceneryBreaches;
	for (size_t I = 0; !bChanged && I < Table.size(); ++I)
	{
		bChanged = SceneryTable[static_cast<int32>(I)] != PackCell(Table[I]);
	}
	if (bChanged)
	{
		SceneryTable.Reset();
		for (const simcore::CellDamage& E : Table)
		{
			SceneryTable.Add(PackCell(E));
		}
		SceneryBreaches = World->breaches().size();
		const uint32 Width = Subsystem->GetGrid()->width();
		bool bWallsCut = false;
		int32 Swapped = 0;
		for (const simcore::CellDamage& E : Table)
		{
			int32* Drawn = DrawnCells.Find(CellKey(E.cell, E.cls));
			if ((Drawn ? *Drawn : 0) != E.state)
			{
				// A draw that had to wait (a crater under a feature) is tried again at the next change of the table.
				if (ApplyCellState(FIntPoint(static_cast<int32>(E.cell % Width), static_cast<int32>(E.cell / Width)), E.cls, E.state, bWallsCut))
				{
					DrawnCells.Add(CellKey(E.cell, E.cls), E.state);
					++Swapped;
				}
			}
		}
		if (bWallsCut && bDressed)
		{
			BuildWalls();
		}
		if (Swapped > 0)
		{
			UE_LOG(LogContention, Display, TEXT("Map view: scenery %d cell states drawn (%d tracked, %d craters, %d wall and fence cells in their construction's material)"),
				Swapped, DrawnCells.Num(), CratersDrawn, LineCellsByRecord);
		}
	}
	if (CVarDestructionDebug.GetValueOnGameThread() != 0)
	{
		DrawDestructionDebug();
	}
}

void AContentionMapView::ApplyPropState(int32 Index, int32 State)
{
	FPropDraw& P = PropDraws[Index];
	P.Drawn = State;
	UInstancedStaticMeshComponent* Ism = P.Piece.Ism.Get();
	const UContentionSimSubsystem* Subsystem = SimSubsystem();
	const simcore::DestructionClassRules& Rules = Subsystem->GetData()->combat->destruction.cls(P.Class);
	if (!Ism || State < 0 || State >= static_cast<int32>(Rules.states.size()))
	{
		return;
	}
	const simcore::DestructionState& S = Rules.states[static_cast<size_t>(State)];
	const FString Id = FString(UTF8_TO_TCHAR(S.id.c_str()));
	const float Ratio = S.row ? FMath::Clamp(S.row->heightM / FMath::Max(P.StandHeightM, 0.1f), 0.1f, 1.f) : 1.f;
	const ContentionProps::EStateLook Look = ContentionProps::StateLook(Id, S.gone, Ratio);
	const UStaticMesh* Mesh = Ism->GetStaticMesh();
	const FTransform At = ContentionProps::StateTransform(P.Piece.Base, Look, Ratio, Mesh ? Mesh->GetBounds() : FBoxSphereBounds(ForceInit));
	Ism->UpdateInstanceTransform(P.Piece.Index, At, true, true, true);
	UE_LOG(LogContention, Display, TEXT("Map view: prop %d (class %d) drawn as %s"), P.SimProp, static_cast<int32>(P.Class), *Id);
	LayPropRubble(Index, Id); // #713: a shed's holed and flattened steps in what it is built of
}

bool AContentionMapView::ApplyCellState(FIntPoint Cell, simcore::DestructionClass Class, int32 State, bool& bWallsCut)
{
	const UContentionSimSubsystem* Subsystem = SimSubsystem();
	const simcore::DataTables& Data = *Subsystem->GetData();
	const simcore::GameplayGrid& Grid = *Subsystem->GetGrid();
	const simcore::DestructionClassRules& Rules = Data.combat->destruction.cls(Class);
	const bool bGone = IsGone(Rules, State);
	const FString Id = bGone ? FString(TEXT("gone")) : StateId(Rules, State);
	FRandomStream R(static_cast<int32>(static_cast<uint32>(Cell.X) * 73856093u ^ static_cast<uint32>(Cell.Y) * 19349663u ^ static_cast<uint32>(State) * 83492791u));
	const simcore::Vec2 Mid = simcore::GameplayGrid::cellCentre(static_cast<uint32>(Cell.X), static_cast<uint32>(Cell.Y));
	const float HalfM = static_cast<float>(simcore::kCellSizeM) * 0.5f;
	const auto OnCell = [&](float Zm, const FRotator& Rot, const FVector& SizeM, float Spread) {
		const float X = static_cast<float>(Mid.x) + R.FRandRange(-Spread, Spread) * HalfM;
		const float Y = static_cast<float>(Mid.y) + R.FRandRange(-Spread, Spread) * HalfM;
		return FTransform(Rot, ContentionCoords::ToWorld(X, Y, (GroundM(Grid, X, Y) + Zm) * CmPerMetre + ContentionMapMesh::GroundLiftCm), SizeM);
	};
	const auto Hide = [](const FCellInstance& I) {
		if (UInstancedStaticMeshComponent* Ism = I.Ism.Get())
		{
			Ism->UpdateInstanceTransform(I.Index, FTransform(FQuat::Identity, FVector::ZeroVector, Hidden), true, true, true);
		}
	};
	const auto Lay = [this](TObjectPtr<UInstancedStaticMeshComponent>& Blocks, const FLinearColor& Colour, const TArray<FTransform>& At) {
		if (At.IsEmpty())
		{
			return;
		}
		if (!Blocks)
		{
			Blocks = NewBlocks(Colour);
		}
		Blocks->AddInstances(At, false, true);
	};
	// A cell a breach already drew (SyncBreaches: cut, rubble and all) is not drawn twice.
	const bool bBreached = GapCells.Contains(Cell);
	TArray<FTransform> RubbleAt, SticksAt, LeavesAt;
	switch (Class)
	{
	case simcore::DestructionClass::Wall:
	{
		const int32 Blocks = bBreached ? 0 : (bGone || Id == TEXT("rubble")) ? 8 : 3;
		for (int32 K = 0; K < Blocks; ++K)
		{
			const FVector Size(R.FRandRange(0.25f, 0.7f), R.FRandRange(0.2f, 0.5f), R.FRandRange(0.12f, 0.38f));
			RubbleAt.Add(OnCell(Size.Z * 0.4f, FRotator(R.FRandRange(-12.f, 12.f), R.FRandRange(0.f, 360.f), R.FRandRange(-12.f, 12.f)), Size, 0.9f));
		}
		if ((bGone || Id == TEXT("rubble")) && !bBreached && bDressed)
		{
			GapCells.Add(Cell); // dressed maps only (below); the wall mesh is rebuilt without the cell (BuildWalls); a holed wall keeps its span
			bWallsCut = true;
		}
		break;
	}
	case simcore::DestructionClass::Hedge:
	{
		if (const TArray<FCellInstance>* Standing = CellInstances.Find(Cell))
		{
			for (int32 I = 0; I < Standing->Num(); ++I)
			{
				if (bGone || Id == TEXT("gapped") || (I & 1) == 1) // thinned: every other piece of the hedge mass is gone
				{
					Hide((*Standing)[I]);
				}
			}
		}
		const int32 Sticks = bBreached ? 0 : bGone || Id == TEXT("gapped") ? 10 : 4;
		for (int32 K = 0; K < Sticks; ++K)
		{
			const float Len = R.FRandRange(0.8f, 1.6f);
			SticksAt.Add(OnCell(0.12f, FRotator(R.FRandRange(-35.f, 35.f), R.FRandRange(0.f, 360.f), R.FRandRange(-60.f, 60.f)), FVector(0.05f, Len, 0.05f), 0.8f));
		}
		for (int32 K = 0; K < Sticks / 2; ++K)
		{
			const FVector Size(R.FRandRange(0.35f, 0.7f), R.FRandRange(0.35f, 0.7f), R.FRandRange(0.12f, 0.25f));
			LeavesAt.Add(OnCell(Size.Z * 0.4f, FRotator(0.f, R.FRandRange(0.f, 360.f), 0.f), Size, 0.85f));
		}
		break;
	}
	case simcore::DestructionClass::Fence:
		for (const FFencePanel& F : FencePanels)
		{
			if (F.Cell == Cell)
			{
				Hide({F.Piece.Ism, F.Piece.Index});
			}
		}
		if (FenceRubbleColour.Contains(Cell) && !bBreached)
		{
			// #713 (construction.md 9.2): a fence down leaves its pickets on the ground, in its asset's material.
			TArray<FTransform> Pickets;
			for (int32 K = 0; K < 5; ++K)
			{
				Pickets.Add(OnCell(0.03f, FRotator(R.FRandRange(-4.f, 4.f), R.FRandRange(0.f, 360.f), R.FRandRange(-4.f, 4.f)),
					FVector(R.FRandRange(0.6f, 1.1f), 0.08f, 0.025f), 0.8f));
			}
			RubbleBlocksIn(FenceRubbleColour[Cell])->AddInstances(Pickets, false, true);
			++LineCellsByRecord;
		}
		break;
	case simcore::DestructionClass::Forest:
		if (const TArray<int32>* Trees = WoodByCell.Find(Cell))
		{
			for (const int32 T : *Trees)
			{
				FWoodTree& W = WoodTrees[T];
				// stripped: every tree of the cell a bare crown, one in three snapped; felled: all down. The fall direction is
				// the cell's own (hash), not away from the first impact: the sim does not name an impact direction for a cell.
				int32 TreeState = static_cast<int32>(ContentionTrees::EState::Felled);
				if (Id == TEXT("stripped"))
				{
					TreeState = W.Ordinal % 3 == 0 ? static_cast<int32>(ContentionTrees::EState::Snapped)
												   : static_cast<int32>(ContentionTrees::EState::Stripped);
				}
				const int32 Dir = static_cast<int32>((static_cast<uint32>(W.Ordinal) * 2654435761u >> 7) % 8u);
				const int32 Cells = FMath::Max(1, FMath::CeilToInt(W.HeightM / 2.f));
				if (W.DrawnTreeState == TreeState)
				{
					continue; // the same look again would hide and lay its pieces anew
				}
				W.DrawnTreeState = TreeState;
				DrawTreeState(W.Piece.Ism.Get(), W.Piece.Index, W.AtM, W.GroundCm, W.HeightM, W.MeshHeightCm, W.YawDeg, W.Variant, W.Mesh,
					TreeState, Dir, Cells, false, W.Pieces, W.LeanDeg);
			}
		}
		break;
	case simcore::DestructionClass::Ground:
	{
		// A crater under a prop or line cell waits for its feature to go (destruction.md 6); here a feature-less cell shows it.
		if (Grid.featureAt(static_cast<uint32>(Cell.X), static_cast<uint32>(Cell.Y)) != simcore::Feature::None)
		{
			return false; // waits under the feature: not recorded as drawn, tried again when the table next changes
		}
		if (CratersDrawn >= CratersLive)
		{
			break; // past the cap (destruction.md 16): no more crater meshes
		}
		const bool bLarge = State >= 2;
		UStaticMesh* Mesh = CraterMesh(bLarge);
		UInstancedStaticMeshComponent* Ism = CraterBatch(bLarge);
		if (!Mesh || !Ism)
		{
			break;
		}
		const int32 Size = bLarge ? 1 : 0;
		// One crater per shell: a crater nearby stands for this cell's (presentation only, the sim's cell keeps its state). Claimed
		// first, so a cell whose large crater merges into a neighbour keeps its own small one.
		if (!CraterSpacing.Claim(FVector2f(static_cast<float>(Mid.x), static_cast<float>(Mid.y)), bLarge))
		{
			break;
		}
		// The large crater replaces the small one of the cell (drawn just below): the small instance goes out of sight.
		if (bLarge)
		{
			if (const int32* Small = CraterSmallIndex.Find(Cell))
			{
				if (CraterIsmSmall)
				{
					CraterIsmSmall->UpdateInstanceTransform(*Small, FTransform(FQuat::Identity, FVector::ZeroVector, Hidden), true, true, true);
				}
				CraterSmallIndex.Remove(Cell);
				--CratersDrawn; // the replaced small crater no longer counts against the cap
			}
		}
		const FBoxSphereBounds B = Mesh->GetBounds();
		const float Diameter = FMath::Max(static_cast<float>(B.BoxExtent.X + B.BoxExtent.Y), 1.f); // XY extent: sum of half sizes
		const float S = CraterRimM[Size] > 0.f ? CodexCraters[Size].TargetRimM / CraterRimM[Size] // Codex art: by the rim
											   : (bLarge ? LargeCraterM : SmallCraterM) * CmPerMetre / Diameter;
		const float X = static_cast<float>(Mid.x) + R.FRandRange(-0.6f, 0.6f), Y = static_cast<float>(Mid.y) + R.FRandRange(-0.6f, 0.6f);
		const FTransform At(FRotator(0.f, R.FRandRange(0.f, 360.f), 0.f),
			ContentionCoords::ToWorld(X, Y, GroundM(Grid, X, Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm - 3.f), FVector(S, S, S));
		const int32 NewIndex = Ism->AddInstance(At, true);
		if (!bLarge)
		{
			CraterSmallIndex.Add(Cell, NewIndex);
		}
		++CratersDrawn;
		break;
	}
	default:
		break;
	}
	if (Class == simcore::DestructionClass::Wall && WallRubbleColour.Contains(Cell) && !RubbleAt.IsEmpty())
	{
		RubbleBlocksIn(WallRubbleColour[Cell])->AddInstances(RubbleAt, false, true); // #713: in the wall asset's material
		RubbleAt.Reset();
		++LineCellsByRecord;
	}
	Lay(RubbleBlocks, FLinearColor(0.2f, 0.18f, 0.16f), RubbleAt);
	Lay(BranchSticks, FLinearColor(0.22f, 0.15f, 0.09f), SticksAt);
	Lay(LeafClumps, FLinearColor(0.17f, 0.27f, 0.1f), LeavesAt);
	return true;
}

void AContentionMapView::DrawDestructionDebug() const
{
#if ENABLE_DRAW_DEBUG
	const UContentionSimSubsystem* Subsystem = SimSubsystem();
	const simcore::World* World = Subsystem ? Subsystem->GetSim() : nullptr;
	const simcore::DataTables* Data = Subsystem ? Subsystem->GetData() : nullptr;
	if (!World || !Data || !Data->combat)
	{
		return;
	}
	const simcore::DestructionRules& Rules = Data->combat->destruction;
	UWorld* Where = GetWorld();
	for (uint32 P = 0; P < World->propCount(); ++P)
	{
		const simcore::DestructionClass Class = simcore::destructionClassOf(World->propType(P));
		const std::vector<simcore::CellXY>& Cells = World->propCells(P);
		if (Cells.empty())
		{
			continue;
		}
		const simcore::Vec2 At = simcore::GameplayGrid::cellCentre(static_cast<uint32>(Cells[0].x), static_cast<uint32>(Cells[0].y));
		const FVector Pos = ContentionCoords::ToWorld(static_cast<float>(At.x), static_cast<float>(At.y), 400.f);
		DrawDebugString(Where, Pos, FString::Printf(TEXT("P%u %s %d pts"), P, *StateId(Rules.cls(Class), World->propState(P)), World->propPoints(P)),
			nullptr, FColor::Yellow, 0.f, false, 1.2f);
	}
	static const FColor Colours[] = {FColor::Cyan, FColor::Cyan, FColor::Cyan, FColor::Cyan, FColor::Cyan, FColor::Green, FColor::Orange,
		FColor::Emerald, FColor::Red, FColor::Cyan, FColor::Cyan};
	const uint32 Width = Subsystem->GetGrid()->width();
	int32 Drawn = 0;
	for (const simcore::CellDamage& E : World->cellDamages())
	{
		if (E.state <= 0 || ++Drawn > 600)
		{
			continue;
		}
		const simcore::Vec2 At = simcore::GameplayGrid::cellCentre(E.cell % Width, E.cell / Width);
		DrawDebugBox(Where, ContentionCoords::ToWorld(static_cast<float>(At.x), static_cast<float>(At.y), 80.f), FVector(90.f, 90.f, 60.f),
			Colours[static_cast<size_t>(E.cls) % UE_ARRAY_COUNT(Colours)], false, 0.f, 0, 4.f);
	}
#endif
}
