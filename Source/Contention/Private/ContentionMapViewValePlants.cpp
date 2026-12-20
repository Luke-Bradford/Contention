#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Contention.h"
#include "ContentionBuildingModel.h"
#include "ContentionCoords.h"
#include "ContentionMapMesh.h"
#include "ContentionMapView.h"
#include "ContentionPasture.h"
#include "ContentionSimSubsystem.h"
#include "ContentionValeBough.h"
#include "ContentionValePlants.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

namespace
{
using ContentionCoords::CmPerMetre;

// Contention.ValePlants: a share of Codex's planting drawn on top of the foliage-quality budget (1 = all that quality allows,
// 0 = none), for the frame-time A/B and to cut the budget (#935). Read when the map is drawn. -ContentionNoValePlants: none.
TAutoConsoleVariable<float> CVarValePlants(TEXT("Contention.ValePlants"), 1.f,
	TEXT("Brodek Vale's supplemental planting (#935): the share kept, 0..1, times the sg.FoliageQuality budget"), ECVF_Default);

constexpr float MinScale = 0.25f, MaxScale = 4.f;

// The plant pass's layer of a planting kind (#1188): grass and rush are grass, scrub the woody regrowth, fruit and alder trees.
ContentionPasture::ELayer PastureLayer(ContentionValePlants::EKind Kind)
{
	switch (Kind)
	{
	case ContentionValePlants::EKind::Grass:
	case ContentionValePlants::EKind::Rush:
		return ContentionPasture::ELayer::Grass;
	case ContentionValePlants::EKind::Scrub:
		return ContentionPasture::ELayer::Shrub;
	default:
		return ContentionPasture::ELayer::Tree;
	}
}
} // namespace

void AContentionMapView::BuildValePlants()
{
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	if (!Sim || !Sim->GetMap() || Sim->GetMap()->id != TCHAR_TO_UTF8(ContentionBuildingModel::ValeMapId)
		|| FParse::Param(FCommandLine::Get(), TEXT("ContentionNoValePlants")))
	{
		return;
	}
	// plants.json is copied beside the other Vale assets by tools/unreal/import_vale_plants.py (hash-checked against the map).
	const FString File = FPaths::ProjectContentDir() / TEXT("Environment/Vale/plants.json");
	FString Text, Error;
	TArray<ContentionValePlants::FPlant> Plants;
	if (!FFileHelper::LoadFileToString(Text, *File))
	{
		UE_LOG(LogContention, Warning, TEXT("Map view: %s is not there (tools/unreal/import_vale_plants.py); Vale draws without the supplemental planting"), *File);
		return;
	}
	if (!ContentionValePlants::Parse(Text, Plants, Error))
	{
		UE_LOG(LogContention, Warning, TEXT("Map view: Vale planting not drawn: %s"), *Error);
		return;
	}
	IConsoleVariable* Foliage = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.FoliageQuality"));
	const float Budget = FMath::Clamp(CVarValePlants.GetValueOnGameThread(), 0.f, 1.f)
		* ContentionValePlants::BudgetForQuality(Foliage ? Foliage->GetInt() : 3);
	const double Start = FPlatformTime::Seconds();
	TreadPlants.Reset();
	TreadPlantPages.Reset();
	TreadPressed = 0;

	// One component per mesh: the model of a plant is picked by its place hash, so the same map is the same planting.
	struct FBatch
	{
		UStaticMesh* Mesh = nullptr;
		float HeightCm = 1.f;
		ContentionValePlants::EKind Kind = ContentionValePlants::EKind::Grass;
		TArray<FTransform> At;
	};
	TMap<FName, FBatch> Batches;
	int32 Kept = 0, Missing = 0, Cleared = 0;
	for (const ContentionValePlants::FPlant& P : Plants)
	{
		if (!ContentionValePlants::Keep(P, Budget))
		{
			continue;
		}
		const TArray<FName> Meshes = ContentionValePlants::MeshesFor(P.Kind);
		if (Meshes.IsEmpty())
		{
			++Missing;
			continue;
		}
		// Grass, scrub and alder are the Bough kit's (#1176) when it is drawn; a plant is as tall as plants.json says either way.
		const FName Name = ValeBoughName(Meshes[(ContentionValePlants::PlaceHash(P) >> 8) % Meshes.Num()]);
		FBatch* B = Batches.Find(Name);
		if (!B)
		{
			B = &Batches.Add(Name);
			B->Kind = P.Kind;
			B->Mesh = DressingMesh(Name);
			if (B->Mesh)
			{
				B->HeightCm = FMath::Max(1.f, B->Mesh->GetBounds().BoxExtent.Z * 2.f);
			}
		}
		if (!B->Mesh)
		{
			++Missing;
			continue;
		}
		// Map metres to world: Y is reflected, and so is the yaw (plants.json: radians from east towards north).
		const float Scale = FMath::Clamp(P.HeightM * CmPerMetre / B->HeightCm, MinScale, MaxScale);
		// A kit plant is seated on the lowest ground under its base, so its downhill side does not hang on a slope (#1176).
		const float BaseCm = ContentionValeBough::BaseRadiusCm(Name) * Scale;
		const float GroundCm = BaseCm > 0.f ? BaseGroundCm(FVector2f(P.X, P.Y), BaseCm)
											: DrawnGroundM(P.X, P.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
		FQuat Rotation = FRotator(0.f, -FMath::RadiansToDegrees(P.YawRad), 0.f).Quaternion();
		FVector Scale3(Scale);
		if (!ShapePasturePlant(static_cast<uint8>(PastureLayer(P.Kind)), P.Kind == ContentionValePlants::EKind::Grass
				|| P.Kind == ContentionValePlants::EKind::Scrub, FVector2f(P.X, P.Y), ContentionValePlants::PlaceHash(P), Rotation, Scale3))
		{
			++Cleared;
			continue;
		}
		B->At.Emplace(Rotation, ContentionCoords::ToWorld(FVector2f(P.X, P.Y), GroundCm - 2.f), Scale3);
		++Kept;
	}
	Batches.KeySort([](const FName& A, const FName& B) { return A.LexicalLess(B); });
	FBoughContact PlantContact; // -ContentionBoughContact (#1176)
	FString ByMesh; // the meshes drawn and how many of each: the record of what the planting selects (#1176)
	for (TPair<FName, FBatch>& M : Batches)
	{
		FBatch& B = M.Value;
		if (!B.Mesh || B.At.IsEmpty())
		{
			continue;
		}
		ByMesh += FString::Printf(TEXT(" %s %d"), *M.Key.ToString(), B.At.Num());
		// Cosmetic (rule 3): no collision, so a click goes through to the ground; shadows only from the trees, as the cover
		// clumps cast none. The cull distances remove whole clusters; the dressing meshes' materials (the cover's fade) may
		// dither between the two, the trees' may not, so a far plant can pop at its end distance.
		UHierarchicalInstancedStaticMeshComponent* Hism = NewObject<UHierarchicalInstancedStaticMeshComponent>(this);
		Hism->SetStaticMesh(B.Mesh);
		Hism->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Hism->SetGenerateOverlapEvents(false);
		Hism->SetCanEverAffectNavigation(false);
		Hism->SetCastShadow(B.Kind == ContentionValePlants::EKind::Fruit || B.Kind == ContentionValePlants::EKind::Alder);
		const float EndCm = ContentionValePlants::CullEndM(B.Kind) * CmPerMetre;
		Hism->SetCullDistances(static_cast<int32>(EndCm * 0.75f), static_cast<int32>(EndCm));
		Hism->SetupAttachment(RootComponent);
		Hism->RegisterComponent();
		// #1235: the grass and rush clumps are kept by tread page, so a fresh track print can press them down (PressTreadPlants).
		const bool bTread = B.Kind == ContentionValePlants::EKind::Grass || B.Kind == ContentionValePlants::EKind::Rush;
		const TArray<int32> Ids = Hism->AddInstances(B.At, bTread);
		for (int32 K = 0; bTread && K < Ids.Num() && K < B.At.Num(); ++K)
		{
			const FVector2f AtM = ContentionCoords::ToSim(B.At[K].GetLocation());
			TreadPlantPages.FindOrAdd(ContentionTread::PageKey(AtM)).Add(TreadPlants.Num());
			TreadPlants.Add({Hism, Ids[K], B.At[K], AtM, 0});
		}
		if (bBoughContact)
		{
			for (const FTransform& Placed : B.At)
			{
				NoteBoughContact(PlantContact, Placed, ContentionValeBough::BaseRadiusCm(M.Key), B.Mesh->GetBoundingBox().Min.Z);
			}
		}
	}
	if (bBoughContact)
	{
		LogBoughContact(TEXT("planting"), PlantContact);
	}
	UE_LOG(LogContention, Display, TEXT("Map view: Vale planting %d of %d plants (budget %.2f) in %d meshes, %d lacked a mesh, %d left out by the pasture pass, %.0f ms"),
		Kept, Plants.Num(), Budget, Batches.Num(), Missing, Cleared, (FPlatformTime::Seconds() - Start) * 1000.0);
	UE_LOG(LogContention, Display, TEXT("Map view: Vale planting meshes:%s"), *ByMesh);
	UE_LOG(LogContention, Display, TEXT("Map view: %d grass and rush clumps on %d tread pages (#1235)"), TreadPlants.Num(), TreadPlantPages.Num());
}
