#include "ContentionMapView.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Contention.h"
#include "ContentionCoords.h"
#include "ContentionSimSubsystem.h"
#include "ContentionStreetTrees.h"
#include "ContentionTreeSwap.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"

// Lone trees as sim objects (#641, destruction.md 10 and 16): the dressing draws the map's trees where the sim has them,
// and this swaps each to the picture of its sim state the frame the state changes (a rule swap: never queued).
// ContentionTrees::PiecesFor says what to draw; nothing here reads a mesh, a collision or a physics body, and the fall
// direction is the sim's treeFallDir (rule 3). Cosmetic foliage shake is not drawn yet.

namespace
{
using ContentionCoords::CmPerMetre;

const TCHAR* const DressingDir = TEXT("/Game/Environment/Dressing");

// A stump is drawn this tall (m) at most, from the tree's height; its mesh scales to it.
constexpr float StumpPerHeight = 0.05f;
constexpr float StumpMinM = 0.45f;
constexpr float StumpMaxM = 1.1f;
// A tree lying on the ground rests on its crown: its axis is this share of its height above the ground, so the branches
// are not half buried. (The trunk's cells are the sim's; this is only how high the picture floats.)
constexpr float LyingLiftPerHeight = 0.05f;
// Hidden pieces are scaled to nothing, not removed: instance indices stay what the tree recorded.
const FVector HiddenScale(KINDA_SMALL_NUMBER);
} // namespace

UStaticMesh* AContentionMapView::LoadTreeMesh(FName Name)
{
	const FString Path = ContentionStreetTrees::IsStreetModel(Name)
		? ContentionStreetTrees::MeshPath(Name)
		: FString::Printf(TEXT("%s/Meshes/SM_%s.SM_%s"), DressingDir, *Name.ToString(), *Name.ToString());
	return LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
}

UInstancedStaticMeshComponent* AContentionMapView::NewTreeIsm(UStaticMesh* Mesh, FName Name)
{
	UInstancedStaticMeshComponent* Ism = NewObject<UInstancedStaticMeshComponent>(this);
	Ism->SetStaticMesh(Mesh);
	Ism->SetCollisionEnabled(ECollisionEnabled::NoCollision); // never blocks a click, the camera or a soldier
	if (ContentionStreetTrees::IsStreetModel(Name))
	{
		// As the street sets them up (street_overrides_plan.TREE_FLAGS): the dimmed-foot bark, and out of the distance
		// fields, where a winter crown is a solid blob that shades the ground round it.
		Ism->bAffectDistanceFieldLighting = false;
		if (UMaterialInterface* Bark = LoadObject<UMaterialInterface>(nullptr, *ContentionStreetTrees::OverridePath(Name), nullptr,
				LOAD_NoWarn | LOAD_Quiet))
		{
			Ism->SetMaterial(0, Bark);
		}
	}
	Ism->SetupAttachment(RootComponent);
	Ism->RegisterComponent();
	return Ism;
}

UStaticMesh* AContentionMapView::TreePieceMesh(FName Name, float& OutHeightCm)
{
	OutHeightCm = 0.f;
	if (TreePieceMissing.Contains(Name))
	{
		return nullptr;
	}
	TObjectPtr<UStaticMesh>* Cached = TreePieceMeshes.Find(Name);
	UStaticMesh* Mesh = Cached ? Cached->Get() : nullptr;
	if (!Mesh)
	{
		Mesh = LoadTreeMesh(Name);
		if (!Mesh)
		{
			TreePieceMissing.Add(Name); // tried once, not on every state change
			UE_LOG(LogContention, Warning, TEXT("Map view: tree piece mesh %s missing (run tools/unreal/setup_dressing.py)"), *Name.ToString());
			return nullptr;
		}
		TreePieceMeshes.Add(Name, Mesh);
	}
	const FBoxSphereBounds B = Mesh->GetBounds();
	OutHeightCm = static_cast<float>(B.Origin.Z + B.BoxExtent.Z);
	return Mesh;
}

UInstancedStaticMeshComponent* AContentionMapView::TreePieceIsm(FName Name)
{
	if (TObjectPtr<UInstancedStaticMeshComponent>* Found = TreePieceIsms.Find(Name))
	{
		return Found->Get();
	}
	float Unused = 0.f;
	UStaticMesh* Mesh = TreePieceMesh(Name, Unused);
	if (!Mesh)
	{
		return nullptr;
	}
	UInstancedStaticMeshComponent* Ism = NewTreeIsm(Mesh, Name);
	TreePieceIsms.Add(Name, Ism);
	return Ism;
}

void AContentionMapView::SyncTrees()
{
	if (SimTrees.IsEmpty())
	{
		return;
	}
	const UContentionSimSubsystem* Subsystem = SimSubsystem();
	const simcore::World* World = Subsystem ? Subsystem->GetSim() : nullptr;
	// A world built without the map's trees (or without the destruction rules' tree class) has none to follow.
	if (!World || World->treeCount() != static_cast<uint32>(SimTrees.Num()))
	{
		return;
	}
	for (int32 I = 0; I < SimTrees.Num(); ++I)
	{
		const uint32 T = static_cast<uint32>(I);
		if (ForcedTrees.Contains(I))
		{
			continue; // look-dev (Contention.TreeState)
		}
		const FSimTree& Tree = SimTrees[I];
		const int32 State = World->treeState(T);
		const int32 Dir = World->treeFallDir(T);
		const bool bCleared = World->treeCleared(T);
		if (State != Tree.DrawnState || Dir != Tree.DrawnDir || bCleared != Tree.bDrawnCleared)
		{
			ApplyTree(I, State, Dir, static_cast<int32>(World->treeTrunk(T).size()), bCleared);
		}
	}
}

void AContentionMapView::ApplyTree(int32 Index, int32 State, int32 Dir, int32 Cells, bool bCleared)
{
	FSimTree& Tree = SimTrees[Index];
	// A tree with no drawn standing mesh (its mesh is missing) has nothing to swap; its state is still remembered.
	Tree.DrawnState = State;
	Tree.DrawnDir = Dir;
	Tree.bDrawnCleared = bCleared;
	DrawTreeState(Tree.Ism.Get(), Tree.Index, Tree.AtM, Tree.GroundCm, Tree.HeightM, Tree.MeshHeightCm, Tree.YawDeg, Tree.Variant,
		Tree.Mesh, State, Dir, Cells, bCleared, Tree.Pieces, Tree.LeanDeg);
}

void AContentionMapView::DrawTreeState(UInstancedStaticMeshComponent* Standing, int32 StandingIndex, const FVector2f& AtM, float GroundCm,
	float HeightM, float MeshHeightCm, float YawDeg, int32 Variant, FName TreeMesh, int32 State, int32 Dir, int32 Cells, bool bCleared,
	TArray<FCellInstance>& PiecesDrawn, const FVector2f& LeanDeg)
{
	if (!Standing)
	{
		return;
	}
	const FVector Foot = ContentionCoords::ToWorld(AtM, GroundCm - 5.f);
	const TArray<ContentionTrees::FPiece> Pieces = ContentionTrees::PiecesFor(State, Dir, Cells, bCleared, HeightM);
	// Sim state is the only input: the pieces of the previous state are hidden, the standing tree too once it is not drawn.
	for (const FCellInstance& Old : PiecesDrawn)
	{
		if (UInstancedStaticMeshComponent* Ism = Old.Ism.Get())
		{
			Ism->UpdateInstanceTransform(Old.Index, FTransform(FQuat::Identity, Foot, HiddenScale), true, true, true);
		}
	}
	PiecesDrawn.Reset();
	const bool bStandingDrawn = Pieces.Num() == 1 && Pieces[0].Kind == ContentionTrees::EPiece::Crown;
	if (bStandingDrawn)
	{
		const float S = HeightM * CmPerMetre / FMath::Max(MeshHeightCm, 1.f);
		Standing->UpdateInstanceTransform(StandingIndex, FTransform(ContentionStreetTrees::LeanRotation(YawDeg, LeanDeg.X, LeanDeg.Y), Foot, FVector(S, S, S)), true, true, true);
		return;
	}
	Standing->UpdateInstanceTransform(StandingIndex, FTransform(FQuat::Identity, Foot, HiddenScale), true, true, true);
	for (const ContentionTrees::FPiece& P : Pieces)
	{
		const FName Name = ContentionTrees::MeshFor(P.Kind, TreeMesh, Variant);
		float MeshCm = 0.f;
		if (!TreePieceMesh(Name, MeshCm) || MeshCm < 1.f)
		{
			continue;
		}
		UInstancedStaticMeshComponent* Ism = TreePieceIsm(Name);
		if (!Ism)
		{
			continue;
		}
		FTransform At;
		switch (P.Kind)
		{
		case ContentionTrees::EPiece::Snag:
		{
			const float S = HeightM * CmPerMetre / MeshCm;
			At = FTransform(ContentionTrees::StandingRotation(YawDeg), Foot, FVector(S, S, S));
			break;
		}
		case ContentionTrees::EPiece::Stump:
		{
			const float S = FMath::Clamp(HeightM * StumpPerHeight, StumpMinM, StumpMaxM) * CmPerMetre / MeshCm;
			At = FTransform(ContentionTrees::StandingRotation(YawDeg), Foot, FVector(S, S, S));
			break;
		}
		case ContentionTrees::EPiece::Lying:
		{
			// The tree's own mesh, its top turned to the sim's fall direction; across the trunk it keeps the tree's scale,
			// along it the sim's length.
			const float Across = HeightM * CmPerMetre / FMath::Max(MeshHeightCm, 1.f);
			const float Along = P.LengthM * CmPerMetre / FMath::Max(MeshHeightCm, 1.f);
			const FVector Lifted = Foot + FVector(0.0, 0.0, HeightM * LyingLiftPerHeight * CmPerMetre);
			At = FTransform(ContentionTrees::LyingRotation(P.YawDeg), Lifted, FVector(Across, Across, Along));
			break;
		}
		default:
			continue;
		}
		FCellInstance Ref;
		Ref.Ism = Ism;
		Ref.Index = Ism->AddInstance(At, true);
		PiecesDrawn.Add(Ref);
	}
}
