#include "ContentionMapView.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Contention.h"
#include "ContentionBuildingModel.h"
#include "ContentionCoords.h"
#include "ContentionMapMesh.h"
#include "ContentionSimSubsystem.h"
#include "ContentionStreetTrees.h"
#include "ContentionTreeSwap.h"
#include "ContentionValeAlder.h"
#include "ContentionValeBough.h"
#include "ContentionValeWattle.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"

// Lone trees as sim objects (#641, destruction.md 10 and 16): the dressing draws the map's trees where the sim has them,
// and this swaps each to the picture of its sim state the frame the state changes (a rule swap: never queued).
// ContentionTrees::PiecesFor says what to draw; nothing here reads a mesh, a collision or a physics body, and the fall
// direction is the sim's treeFallDir (rule 3). Cosmetic foliage shake is not drawn yet. On Brodek Vale the kit trees of Codex's
// Bough916Kit lie as their folded `_down` pieces, and every lying piece follows the slope under it (#1176).

namespace
{
using ContentionCoords::CmPerMetre;

const TCHAR* const DressingDir = TEXT("/Game/Environment/Dressing");

// A stump is drawn this tall (m) at most, from the tree's height; its mesh scales to it.
constexpr float StumpPerHeight = 0.05f;
constexpr float StumpMinM = 0.45f;
constexpr float StumpMaxM = 1.1f;
// Hidden pieces are scaled to nothing, not removed: instance indices stay what the tree recorded.
const FVector HiddenScale(KINDA_SMALL_NUMBER);
// Where the slope under a lying tree is read (#1176), as shares of the length it lies: along it, and across its crown.
constexpr float TiltAlongShare = 0.7f;
constexpr float TiltMidShare = 0.55f;
constexpr float TiltAcrossShare = 0.3f;
} // namespace

void AContentionMapView::DecideValeBough()
{
	bValeBough = false;
	bBoughContact = false;
	const UContentionSimSubsystem* Sim = GetWorld() ? GetWorld()->GetSubsystem<UContentionSimSubsystem>() : nullptr;
	if (!Sim || !Sim->GetMap() || Sim->GetMap()->id != TCHAR_TO_UTF8(ContentionBuildingModel::ValeMapId))
	{
		return;
	}
	if (FParse::Param(FCommandLine::Get(), TEXT("ContentionOldBough")))
	{
		UE_LOG(LogContention, Display, TEXT("Map view: Vale Bough off (-ContentionOldBough): the dressing set's plants"));
		return;
	}
	// One mesh stands for the import (tools/unreal/import_vale_bough.py makes all 24 or fails): without it the dressing set draws.
	bValeBough = LoadTreeMesh(ContentionValeBough::KitName(TEXT("tree_oak_0"))) != nullptr;
	bBoughContact = bValeBough && FParse::Param(FCommandLine::Get(), TEXT("ContentionBoughContact"));
	UE_LOG(LogContention, Display, TEXT("Map view: Vale Bough %s"),
		bValeBough ? TEXT("on: Codex's field margin kit draws the birch, alder, oak, pine, shrubs and grass")
				   : TEXT("off: the kit is not imported (run tools/unreal/import_vale_bough.py)"));
}

void AContentionMapView::DecideValeWattle()
{
	bValeWattle = false;
	const UContentionSimSubsystem* Sim = GetWorld() ? GetWorld()->GetSubsystem<UContentionSimSubsystem>() : nullptr;
	if (!Sim || !Sim->GetMap() || Sim->GetMap()->id != TCHAR_TO_UTF8(ContentionBuildingModel::ValeMapId))
	{
		return;
	}
	if (FParse::Param(FCommandLine::Get(), TEXT("ContentionOldWattle")))
	{
		UE_LOG(LogContention, Display, TEXT("Map view: Vale Wattle off (-ContentionOldWattle): the dressing set's hedges"));
		return;
	}
	// One standing and one sheared mesh stand for the import (tools/unreal/import_vale_wattle.py makes all ten or fails).
	bValeWattle = LoadTreeMesh(ContentionValeWattle::KitName(TEXT("hedge_0"))) != nullptr
		&& LoadTreeMesh(ContentionValeWattle::KitName(TEXT("hedge_cut_0"))) != nullptr;
	UE_LOG(LogContention, Display, TEXT("Map view: Vale Wattle %s"),
		bValeWattle ? TEXT("on: Codex's laid hedges draw the hedge mass, its sheared pieces the breached cells")
					: TEXT("off: the kit is not imported (run tools/unreal/import_vale_wattle.py)"));
}

void AContentionMapView::NoteHedgeContact(FHedgeContact& Contact, const FTransform& At, const FBox& MeshBox) const
{
	float Worst = -1000.f;
	for (const double X : {MeshBox.Min.X, MeshBox.Max.X})
	{
		for (const double Y : {MeshBox.Min.Y, MeshBox.Max.Y})
		{
			const FVector P = At.TransformPosition(FVector(X, Y, 0.0));
			const FVector2f AtM = ContentionCoords::ToSim(P);
			const float GroundCm = DrawnGroundM(AtM.X, AtM.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
			Worst = FMath::Max(Worst, static_cast<float>(P.Z) - GroundCm);
		}
	}
	++Contact.Sections;
	Contact.Over5 += Worst > 5.f ? 1 : 0;
	if (Worst > Contact.WorstCm)
	{
		Contact.WorstCm = Worst;
		Contact.WorstAtM = ContentionCoords::ToSim(At.GetLocation());
	}
}

FName AContentionMapView::ValeBoughName(FName Name) const
{
	if (!bValeBough)
	{
		return Name;
	}
	const FName Kit = ContentionValeBough::KitName(Name);
	return Kit.IsNone() ? Name : Kit;
}

float AContentionMapView::BaseGroundCm(const FVector2f& AtM, float RadiusCm) const
{
	const float LowestM = ContentionValeBough::LowestOnRingM(AtM, RadiusCm / CmPerMetre, [this](float X, float Y) { return DrawnGroundM(X, Y); });
	return LowestM * CmPerMetre + ContentionMapMesh::GroundLiftCm;
}

void AContentionMapView::NoteBoughContact(FBoughContact& Contact, const FTransform& At, float BaseRadiusCm, float MeshBottomCm) const
{
	if (BaseRadiusCm <= 0.f)
	{
		return;
	}
	const FVector Foot = At.GetLocation() + FVector(0.0, 0.0, MeshBottomCm * At.GetScale3D().Z);
	const float LowestCm = BaseGroundCm(ContentionCoords::ToSim(Foot), BaseRadiusCm * static_cast<float>(At.GetScale3D().X));
	const float Gap = static_cast<float>(Foot.Z) - LowestCm; // the mesh's lowest point above the ground on the base's downhill side
	++Contact.Plants;
	Contact.Over5 += Gap > 5.f ? 1 : 0;
	Contact.WorstCm = FMath::Max(Contact.WorstCm, Gap);
}

void AContentionMapView::LogBoughContact(const TCHAR* Where, const FBoughContact& Contact) const
{
	UE_LOG(LogContention, Display, TEXT("Map view: Vale Bough contact (%s): %d standing kit plants, base %.1f cm above the ground at worst, %d over 5 cm"),
		Where, Contact.Plants, Contact.Plants > 0 ? Contact.WorstCm : 0.f, Contact.Over5);
}

UStaticMesh* AContentionMapView::LoadTreeMesh(FName Name)
{
	const FString Path = ContentionValeBough::IsKit(Name) ? AlderOr(Name, ContentionValeBough::MeshPath(Name))
		: ContentionValeWattle::IsKit(Name)             ? AlderOr(Name, ContentionValeWattle::MeshPath(Name))
		: ContentionStreetTrees::IsStreetModel(Name)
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
		Tree.Mesh, State, Dir, Cells, bCleared, Tree.Pieces, Tree.LeanDeg, Index);
}

void AContentionMapView::DrawTreeState(UInstancedStaticMeshComponent* Standing, int32 StandingIndex, const FVector2f& AtM, float GroundCm,
	float HeightM, float MeshHeightCm, float YawDeg, int32 Variant, FName TreeMesh, int32 State, int32 Dir, int32 Cells, bool bCleared,
	TArray<FCellInstance>& PiecesDrawn, const FVector2f& LeanDeg, int32 LogTree)
{
	if (!Standing)
	{
		return;
	}
	const FVector Foot = ContentionCoords::ToWorld(AtM, GroundCm - ContentionTrees::FootSinkCm);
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
		// A kit tree lies as its folded piece (its crown spread on the ground side); every other tree as its own mesh (#1176).
		const FName Name = P.Kind == ContentionTrees::EPiece::Lying ? ContentionValeBough::LyingMesh(TreeMesh)
																   : ContentionTrees::MeshFor(P.Kind, TreeMesh, Variant);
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
			// The tree's own mesh (or its folded piece, the same height), its top turned to the sim's fall direction; across the
			// trunk it keeps the standing tree's scale, along it the sim's length. On a slope it is tilted about its foot onto the
			// ground plane under its crown (#1176): the lift is along that plane's normal.
			At = ContentionTrees::LyingTransform(Foot, P.YawDeg, HeightM, MeshHeightCm, P.LengthM, LyingTilt(AtM, P.YawDeg, P.LengthM));
			// Sampled only when a line will be written: a lone tree's (Display), or a kit wood tree's with LogContention at Verbose.
			const bool bLogContact = LogTree >= 0 || (ContentionValeBough::IsKit(Name) && UE_LOG_ACTIVE(LogContention, Verbose));
			if (const UStaticMesh* Lying = TreePieceMesh(Name, MeshCm); Lying && bLogContact)
			{
				float MinCm = 0.f, MaxCm = 0.f;
				ContentionValeBough::LyingContactCm(Lying->GetBoundingBox(), At, [this](double X, double Y) {
					const FVector2f M = ContentionCoords::ToSim(FVector(X, Y, 0.0));
					return DrawnGroundM(M.X, M.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
				}, MinCm, MaxCm);
				// Lone trees at Display (few, and each fall is a sim event), the trees of a felled wood cell at Verbose.
				if (LogTree >= 0)
				{
					UE_LOG(LogContention, Display, TEXT("Map view: tree %d lies as %s toward %.0f deg, %.1f m: ground side %.0f..%.0f cm off the ground"),
						LogTree, *Name.ToString(), P.YawDeg, P.LengthM, MinCm, MaxCm);
				}
				else
				{
					UE_LOG(LogContention, Verbose, TEXT("Map view: a wood tree at (%.1f, %.1f) lies as %s toward %.0f deg, %.1f m: ground side %.0f..%.0f cm off the ground"),
						AtM.X, AtM.Y, *Name.ToString(), P.YawDeg, P.LengthM, MinCm, MaxCm);
				}
			}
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

FQuat AContentionMapView::LyingTilt(const FVector2f& AtM, float YawDeg, float LengthM) const
{
	// The ground the trees stand on (the drawn ground: relief and craters), read where the crown lies.
	const float Yaw = FMath::DegreesToRadians(YawDeg);
	const FVector2f Dir(FMath::Cos(Yaw), FMath::Sin(Yaw));
	const FVector2f Left(-Dir.Y, Dir.X);
	const FVector2f Far = AtM + Dir * (LengthM * TiltAlongShare);
	const FVector2f Mid = AtM + Dir * (LengthM * TiltMidShare);
	const float AcrossM = LengthM * TiltAcrossShare;
	const FVector2f L = Mid + Left * AcrossM, R = Mid - Left * AcrossM;
	const float Foot = DrawnGroundM(AtM.X, AtM.Y);
	return ContentionValeBough::GroundTilt(YawDeg, DrawnGroundM(Far.X, Far.Y) - Foot, LengthM * TiltAlongShare,
		DrawnGroundM(L.X, L.Y) - DrawnGroundM(R.X, R.Y), 2.f * AcrossM);
}
