#include "Components/InstancedStaticMeshComponent.h"
#include "Contention.h"
#include "ContentionMapView.h"
#include "ContentionValeAlder.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"

// Codex's Alder foliage light on Brodek Vale (#1251): the map view's side of ContentionValeAlder. Alder's meshes share the names,
// heights and pivots of the Bough and Wattle meshes they stand in for, so the same instances draw either set: the choice is made
// once per map before the dressing is built (DecideValeAlder; LoadTreeMesh and DressingMesh then load Alder's), and
// Contention.ValeAlder swaps the meshes of the drawn components in place afterwards, for an A/B in one battle. Presentation only
// (rule 3).
//
// -ContentionOldAlder: Vale draws the Bough and Wattle meshes (Contention.ValeAlder 1 swaps Alder's in later).

namespace
{
UStaticMesh* LoadAlderMesh(const FString& Path)
{
	return Path.IsEmpty() ? nullptr : LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
}

// The import makes all 20 meshes or fails (tools/unreal/import_vale_alder.py): one oak and one sheared hedge piece stand for it.
bool AlderImported()
{
	return LoadAlderMesh(ContentionValeAlder::MeshPath(TEXT("bough_tree_oak_0"))) != nullptr
		&& LoadAlderMesh(ContentionValeAlder::MeshPath(TEXT("wattle_hedge_cut_0"))) != nullptr;
}
} // namespace

void AContentionMapView::DecideValeAlder()
{
	bValeAlder = false;
	if (!bValeBough && !bValeWattle)
	{
		return; // not Vale, or neither kit drawn: Alder stands in for nothing
	}
	if (FParse::Param(FCommandLine::Get(), TEXT("ContentionOldAlder")))
	{
		UE_LOG(LogContention, Display, TEXT("Map view: Vale Alder off (-ContentionOldAlder): the Bough and Wattle meshes"));
		return;
	}
	bValeAlder = AlderImported();
	UE_LOG(LogContention, Display, TEXT("Map view: Vale Alder %s"),
		bValeAlder ? TEXT("on: Codex's lit-through leaves draw the oaks, shrubs, grass and hedges")
				   : TEXT("off: the kit is not imported (run tools/unreal/import_vale_alder.py)"));
}

FString AContentionMapView::AlderOr(FName Name, const FString& KitPath) const
{
	if (!bValeAlder)
	{
		return KitPath;
	}
	const FString Alder = ContentionValeAlder::MeshPath(Name);
	return Alder.IsEmpty() ? KitPath : Alder;
}

bool AContentionMapView::SetValeAlder(bool bOn, FString& OutReport)
{
	if (!bValeBough && !bValeWattle)
	{
		OutReport = TEXT("not Brodek Vale, or neither the Bough nor the Wattle kit is drawn");
		return false;
	}
	if (bOn && !AlderImported())
	{
		OutReport = TEXT("the Alder kit is not imported (run tools/unreal/import_vale_alder.py)");
		return false;
	}
	TMap<FString, UStaticMesh*> Loaded; // counterpart path -> mesh (null: failed to load)
	auto Counterpart = [&Loaded, bOn](const UStaticMesh* Mesh) -> UStaticMesh* {
		const FString To = Mesh ? ContentionValeAlder::SwapPath(Mesh->GetPathName(), bOn) : FString();
		if (To.IsEmpty())
		{
			return nullptr;
		}
		if (UStaticMesh** Found = Loaded.Find(To))
		{
			return *Found;
		}
		return Loaded.Add(To, LoadAlderMesh(To));
	};
	int32 Components = 0, Missing = 0;
	int64 Instances = 0;
	TArray<UInstancedStaticMeshComponent*> Isms;
	GetComponents<UInstancedStaticMeshComponent>(Isms);
	for (UInstancedStaticMeshComponent* Ism : Isms)
	{
		const UStaticMesh* From = Ism->GetStaticMesh();
		if (!From || ContentionValeAlder::SwapPath(From->GetPathName(), bOn).IsEmpty())
		{
			continue;
		}
		UStaticMesh* To = Counterpart(From);
		if (!To)
		{
			++Missing;
			continue;
		}
		// The instances and their transforms stay, and so do the heights the view derived from the old mesh (FSimTree::MeshHeightCm,
		// the planting's scale): each Alder mesh is its namesake's height on the same foot (Contention.ValeAlder.Assets checks both).
		// An override material stays too: only a crown's see-through copy has one (every slot M_CrownFade), and it should.
		Ism->SetStaticMesh(To);
		++Components;
		Instances += Ism->GetInstanceCount();
	}
	// The caches keyed by mesh follow the swap, so a later state change draws (and fades) the set now shown.
	for (TPair<FName, TObjectPtr<UStaticMesh>>& Piece : TreePieceMeshes)
	{
		if (UStaticMesh* To = Counterpart(Piece.Value.Get()))
		{
			Piece.Value = To;
		}
	}
	TMap<TObjectPtr<UStaticMesh>, TObjectPtr<UInstancedStaticMeshComponent>> Ghosts;
	for (const TPair<TObjectPtr<UStaticMesh>, TObjectPtr<UInstancedStaticMeshComponent>>& Ghost : CrownGhosts)
	{
		Ghosts.Add(Ghost.Value ? TObjectPtr<UStaticMesh>(Ghost.Value->GetStaticMesh()) : Ghost.Key, Ghost.Value);
	}
	CrownGhosts = MoveTemp(Ghosts);
	bValeAlder = bOn;
	OutReport = FString::Printf(TEXT("%s: %d instanced components (%lld instances) swapped%s"),
		bOn ? TEXT("Alder's meshes") : TEXT("Bough's and Wattle's meshes"), Components, Instances,
		Missing > 0 ? *FString::Printf(TEXT(", %d left as they were (counterpart missing)"), Missing) : TEXT(""));
	return true;
}

namespace
{
#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithWorldAndArgs ValeAlderCommand(TEXT("Contention.ValeAlder"),
	TEXT("Contention.ValeAlder <0|1>: Brodek Vale's oaks, shrubs, grass and hedges drawn with Codex's Alder meshes (1: leaves and "
		 "blades lit through, #1251) or the Bough and Wattle ones (0), swapped in place. Presentation only."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		if (!World || Args.Num() != 1 || (Args[0] != TEXT("0") && Args[0] != TEXT("1")))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.ValeAlder <0|1> (in a game on Brodek Vale)"));
			return;
		}
		int32 Views = 0;
		for (TActorIterator<AContentionMapView> It(World); It; ++It)
		{
			++Views;
			FString Report;
			const bool bSet = It->SetValeAlder(Args[0] == TEXT("1"), Report);
			UE_LOG(LogContention, Display, TEXT("Contention.ValeAlder %s: %s%s"), *Args[0], bSet ? TEXT("") : TEXT("not set: "), *Report);
		}
		if (Views == 0)
		{
			UE_LOG(LogContention, Display, TEXT("Contention.ValeAlder %s: no map view in this world"), *Args[0]);
		}
	}));
#endif
} // namespace
