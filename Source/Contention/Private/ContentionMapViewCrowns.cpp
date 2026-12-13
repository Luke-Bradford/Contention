#include "ContentionMapView.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Contention.h"
#include "ContentionCrownFade.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"

// Crown fade (#309, map01-dressing.md 2.7): a crown between the camera and a unit the player sees is drawn see-through.
// The tree's own instance is hidden (scaled to nothing, below the ground: the marker) and an instance of the same mesh in
// M_CrownFade stands in its place, its crown dithered to the opacity in its custom data; when no unit is behind it any more
// it fades back and the tree's own instance is put back. Only presentation: the targets are the units the battle view draws,
// the test is ContentionCrownFade::Hides on the drawn transforms, and nothing is read by the sim (CLAUDE.md rule 3).
//
// Other code swaps the same instances (tree states, wood cell states, foliage shake). This never fights it: a tree being
// shaken is not faded, and a faded tree whose instance is no longer the marker was swapped by someone else, so its copy is
// dropped and the tree is left as that code drew it.

namespace
{
using namespace ContentionCrownFade;

const TCHAR* const CrownFadePath = TEXT("/Game/Environment/Dressing/M_CrownFade.M_CrownFade");
constexpr float CrownCellCm = 2000.f;   // ground buckets for the search (20 m)
constexpr float MarkerDropCm = 5000.f;  // a faded tree's own instance waits 50 m under its foot, scaled to nothing
const FVector HiddenScale(UE_KINDA_SMALL_NUMBER);
constexpr float HiddenBelow = 0.02f;    // an instance scaled under this is hidden (as ShakeFoliage reads it)
// Custom data of the see-through copy (M_CrownFade): world z (cm) where its crown starts, and the crown's opacity.
constexpr int32 DataCrownBaseZ = 0;
constexpr int32 DataOpacity = 1;
constexpr int32 DataFloats = 2;

FIntPoint CellOf(double X, double Y)
{
	return FIntPoint(FMath::FloorToInt32(X / CrownCellCm), FMath::FloorToInt32(Y / CrownCellCm));
}

const FRules& Rules()
{
	static const FRules R;
	return R;
}

bool IsMarker(const FTransform& Current, const FTransform& Marker)
{
	return Current.GetScale3D().GetAbsMax() < HiddenBelow && Current.GetLocation().Equals(Marker.GetLocation(), 1.0);
}
} // namespace

void AContentionMapView::BuildCrownTrees()
{
	CrownTrees.Reset();
	CrownGrid.Reset();
	CrownMaxRadiusCm = 0.f;
	auto Add = [this](UInstancedStaticMeshComponent* Ism, int32 Index) {
		FTransform At;
		if (!Ism || !Ism->GetStaticMesh() || !Ism->GetInstanceTransform(Index, At, true))
		{
			return;
		}
		const int32 Id = CrownTrees.Add({Ism, Index});
		const FVector Foot = At.GetLocation();
		CrownGrid.FindOrAdd(CellOf(Foot.X, Foot.Y)).Add(Id);
		if (At.GetScale3D().GetAbsMax() >= HiddenBelow)
		{
			CrownMaxRadiusCm = FMath::Max(CrownMaxRadiusCm, CrownOf(Ism->GetStaticMesh()->GetBoundingBox(), At, Rules()).RadiusCm);
		}
	};
	for (const FWoodTree& W : WoodTrees)
	{
		Add(W.Piece.Ism.Get(), W.Piece.Index);
	}
	for (const FSimTree& T : SimTrees)
	{
		Add(T.Ism.Get(), T.Index);
	}
	CrownTreesBuiltFrom = WoodTrees.Num() + SimTrees.Num();
	UE_LOG(LogContention, Display, TEXT("Crown fade: %d trees, widest crown %.1f m"), CrownTrees.Num(), CrownMaxRadiusCm / 100.f);
}

UInstancedStaticMeshComponent* AContentionMapView::CrownGhostIsm(UStaticMesh* Mesh)
{
	if (!bCrownFadeTried)
	{
		bCrownFadeTried = true;
		CrownFadeMaterial = LoadObject<UMaterialInterface>(nullptr, CrownFadePath, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!CrownFadeMaterial)
		{
			UE_LOG(LogContention, Warning, TEXT("Crown fade: %s missing (run tools/unreal/setup_crown_fade.py); crowns stay solid"), CrownFadePath);
		}
	}
	if (!CrownFadeMaterial || !Mesh)
	{
		return nullptr;
	}
	if (TObjectPtr<UInstancedStaticMeshComponent>* Found = CrownGhosts.Find(Mesh))
	{
		return Found->Get();
	}
	UInstancedStaticMeshComponent* Ism = NewObject<UInstancedStaticMeshComponent>(this);
	Ism->SetStaticMesh(Mesh);
	Ism->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Ism->bAffectDistanceFieldLighting = false;
	Ism->NumCustomDataFloats = DataFloats;
	for (int32 Slot = 0; Slot < FMath::Max(Mesh->GetStaticMaterials().Num(), 1); ++Slot)
	{
		Ism->SetMaterial(Slot, CrownFadeMaterial);
	}
	Ism->SetupAttachment(RootComponent);
	Ism->RegisterComponent();
	CrownGhosts.Add(Mesh, Ism);
	return Ism;
}

void AContentionMapView::ReleaseCrown(const FFadedCrown& Faded, bool bRestore)
{
	if (UInstancedStaticMeshComponent* Ghost = Faded.Ghost.Get())
	{
		Ghost->UpdateInstanceTransform(Faded.GhostIndex, FTransform(FQuat::Identity, Faded.Base.GetLocation(), HiddenScale), true, false, true);
		CrownGhostFree.FindOrAdd(Ghost).Add(Faded.GhostIndex);
	}
	if (bRestore && CrownTrees.IsValidIndex(Faded.Tree))
	{
		if (UInstancedStaticMeshComponent* Ism = CrownTrees[Faded.Tree].Ism.Get())
		{
			FTransform Current;
			if (Ism->GetInstanceTransform(CrownTrees[Faded.Tree].Index, Current, true) && IsMarker(Current, Faded.Marker))
			{
				Ism->UpdateInstanceTransform(CrownTrees[Faded.Tree].Index, Faded.Base, true, false, true);
			}
		}
	}
}

void AContentionMapView::FadeCrowns(TConstArrayView<FVector> Targets, const FVector& Camera, float DeltaSeconds)
{
	const FRules& R = Rules();
	CrownClockS += FMath::Max(DeltaSeconds, 0.f);
	if (CrownTreesBuiltFrom != WoodTrees.Num() + SimTrees.Num())
	{
		// The trees are placed once, when the dressing is built: this follows them if that happens after the first call.
		for (const FFadedCrown& F : FadedCrowns)
		{
			ReleaseCrown(F, true);
		}
		FadedCrowns.Reset();
		BuildCrownTrees();
	}

	// Which trees hide a target now, nearest to a target first (the cap keeps the closest ones).
	TMap<int32, double> Wanted; // CrownTrees index -> squared ground distance to the nearest target it hides
	TMap<int32, int32> FadedAt; // CrownTrees index -> FadedCrowns index
	for (int32 I = 0; I < FadedCrowns.Num(); ++I)
	{
		FadedAt.Add(FadedCrowns[I].Tree, I);
	}
	if (IsOn() && !CrownTrees.IsEmpty())
	{
		for (const FVector& Target : Targets)
		{
			const FBox2D Box = Window(Camera, Target, CrownMaxRadiusCm, R);
			const FIntPoint Lo = CellOf(Box.Min.X, Box.Min.Y);
			const FIntPoint Hi = CellOf(Box.Max.X, Box.Max.Y);
			for (int32 Y = Lo.Y; Y <= Hi.Y; ++Y)
			{
				for (int32 X = Lo.X; X <= Hi.X; ++X)
				{
					const TArray<int32>* Cell = CrownGrid.Find(FIntPoint(X, Y));
					if (!Cell)
					{
						continue;
					}
					for (const int32 Id : *Cell)
					{
						const FCrownTree& Tree = CrownTrees[Id];
						UInstancedStaticMeshComponent* Ism = Tree.Ism.Get();
						if (!Ism)
						{
							continue;
						}
						FTransform At;
						if (const int32* F = FadedAt.Find(Id))
						{
							At = FadedCrowns[*F].Base;
						}
						else if (!Ism->GetInstanceTransform(Tree.Index, At, true) || At.GetScale3D().GetAbsMax() < HiddenBelow)
						{
							continue; // swapped for its pieces (snag, stump, lying), or cut by a breach: no crown here
						}
						if (Hides(Camera, Target, CrownOf(Ism->GetStaticMesh()->GetBoundingBox(), At, R), R))
						{
							const double D2 = FVector2D::DistSquared(FVector2D(At.GetLocation()), FVector2D(Target));
							double& Best = Wanted.FindOrAdd(Id, D2);
							Best = FMath::Min(Best, D2);
						}
					}
				}
			}
		}
	}
	if (Wanted.Num() > R.MaxFaded)
	{
		// Keep the MaxFaded nearest; equal distances go by tree index, so the same scene always keeps the same trees.
		TArray<TPair<int32, double>> ByDistance = Wanted.Array();
		ByDistance.Sort([](const TPair<int32, double>& A, const TPair<int32, double>& B) {
			return A.Value != B.Value ? A.Value < B.Value : A.Key < B.Key;
		});
		Wanted.Reset();
		for (int32 I = 0; I < R.MaxFaded; ++I)
		{
			Wanted.Add(ByDistance[I].Key, ByDistance[I].Value);
		}
	}

	TSet<UInstancedStaticMeshComponent*> Dirty;
	// The faded trees: still ours? still wanted? Fade toward the goal; put a tree back once it is solid and not wanted for a while.
	TArray<FFadedCrown> Next;
	Next.Reserve(FadedCrowns.Num() + Wanted.Num());
	for (FFadedCrown& F : FadedCrowns)
	{
		const FCrownTree& Tree = CrownTrees[F.Tree];
		UInstancedStaticMeshComponent* Ism = Tree.Ism.Get();
		UInstancedStaticMeshComponent* Ghost = F.Ghost.Get();
		FTransform Current;
		if (!Ism || !Ghost || !Ism->GetInstanceTransform(Tree.Index, Current, true) || !IsMarker(Current, F.Marker))
		{
			ReleaseCrown(F, false); // someone else swapped the tree (its state changed): theirs is the picture now
			if (Ghost)
			{
				Dirty.Add(Ghost);
			}
			continue;
		}
		const bool bWanted = Wanted.Contains(F.Tree);
		if (bWanted)
		{
			F.LastWantedS = CrownClockS;
		}
		F.Opacity = StepOpacity(F.Opacity, bWanted, DeltaSeconds, R);
		if (!bWanted && F.Opacity >= 1.f && CrownClockS - F.LastWantedS >= R.HoldSeconds)
		{
			ReleaseCrown(F, true);
			Dirty.Add(Ism);
			Dirty.Add(Ghost);
			continue;
		}
		Ghost->SetCustomDataValue(F.GhostIndex, DataOpacity, F.Opacity, false);
		Dirty.Add(Ghost);
		Next.Add(F);
	}
	// Newly hiding trees: hide the tree's own instance and stand the see-through copy in its place.
	for (const TPair<int32, double>& W : Wanted)
	{
		if (FadedAt.Contains(W.Key))
		{
			continue;
		}
		const FCrownTree& Tree = CrownTrees[W.Key];
		UInstancedStaticMeshComponent* Ism = Tree.Ism.Get();
		if (!Ism || Shaken.ContainsByPredicate([&](const FShaken& S) { return S.Ism.Get() == Ism && S.Index == Tree.Index; }))
		{
			continue; // shaking from a blast: faded once it is still
		}
		UInstancedStaticMeshComponent* Ghost = CrownGhostIsm(Ism->GetStaticMesh());
		FTransform Base;
		if (!Ghost || !Ism->GetInstanceTransform(Tree.Index, Base, true))
		{
			continue;
		}
		FFadedCrown F;
		F.Tree = W.Key;
		F.Base = Base;
		F.Marker = FTransform(FQuat::Identity, Base.GetLocation() - FVector(0.f, 0.f, MarkerDropCm), HiddenScale);
		F.Ghost = Ghost;
		F.LastWantedS = CrownClockS;
		F.Opacity = StepOpacity(1.f, true, DeltaSeconds, R);
		TArray<int32>* Free = CrownGhostFree.Find(Ghost);
		if (Free && !Free->IsEmpty())
		{
			F.GhostIndex = Free->Pop(EAllowShrinking::No);
			Ghost->UpdateInstanceTransform(F.GhostIndex, Base, true, false, true);
		}
		else
		{
			F.GhostIndex = Ghost->AddInstance(Base, true);
		}
		const FCrown Crown = CrownOf(Ism->GetStaticMesh()->GetBoundingBox(), Base, R);
		Ghost->SetCustomDataValue(F.GhostIndex, DataCrownBaseZ, Crown.Foot.Z + R.CrownFrom * Crown.HeightCm, false);
		Ghost->SetCustomDataValue(F.GhostIndex, DataOpacity, F.Opacity, false);
		Ism->UpdateInstanceTransform(Tree.Index, F.Marker, true, false, true);
		Dirty.Add(Ism);
		Dirty.Add(Ghost);
		Next.Add(F);
	}
	for (UInstancedStaticMeshComponent* Ism : Dirty)
	{
		Ism->MarkRenderStateDirty();
	}
	FadedCrowns = MoveTemp(Next);
	CrownsFadedPeak = FMath::Max(CrownsFadedPeak, FadedCrowns.Num());
}
