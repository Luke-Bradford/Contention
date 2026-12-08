#include "ContentionMapView.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Contention.h"
#include "ContentionCoords.h"
#include "ContentionFactions.h"
#include "ContentionMapMesh.h"
#include "ContentionSimSubsystem.h"
#include "ContentionTerrainMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

namespace
{
using ContentionCoords::CmPerMetre;

// Start zone outline: a low kerb this wide and tall (cm), so it reads from the strategic camera.
constexpr float ZoneLineWidthCm = 150.f;
constexpr float ZoneLineHeightCm = 40.f;
} // namespace

const TCHAR* const AContentionMapView::TerrainMaterialPath = TEXT("/Game/Environment/Ground/M_Terrain.M_Terrain");

AContentionMapView::AContentionMapView()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AContentionMapView::BeginPlay()
{
	Super::BeginPlay();
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	if (!Sim || !Sim->GetMap())
	{
		return;
	}
	Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	ShapeMaterial =
		LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (!Cube || !ShapeMaterial)
	{
		UE_LOG(LogContention, Error, TEXT("Map view: engine basic shapes missing; map not drawn"));
		return;
	}
	// The lit ground's material (#221), made by tools/unreal/setup_battle_map.py. Without it: the grey box.
	TerrainMaterial = LoadObject<UMaterialInterface>(nullptr, TerrainMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	const double Start = FPlatformTime::Seconds();
	BuildGround();
	BuildFeatures();
	BuildBuildings();
	BuildStartZones();
	UE_LOG(LogContention, Display, TEXT("Map view: %hs drawn in %.0f ms"), Sim->GetMap()->id.c_str(),
		(FPlatformTime::Seconds() - Start) * 1000.0);
}

UMaterialInterface* AContentionMapView::Tinted(const FLinearColor& Colour)
{
	UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(ShapeMaterial, this);
	MID->SetVectorParameterValue(TEXT("Color"), Colour); // BasicShapeMaterial's tint
	return MID;
}

UInstancedStaticMeshComponent* AContentionMapView::NewBlocks(const FLinearColor& Colour)
{
	UInstancedStaticMeshComponent* Blocks = NewObject<UInstancedStaticMeshComponent>(this);
	Blocks->SetStaticMesh(Cube);
	Blocks->SetMaterial(0, Tinted(Colour));
	Blocks->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Blocks->SetupAttachment(RootComponent);
	Blocks->RegisterComponent();
	return Blocks;
}

float AContentionMapView::GroundM(const simcore::GameplayGrid& Grid, float XMetres, float YMetres) const
{
	if (!TerrainMaterial)
	{
		return ContentionMapMesh::GroundHeightM(Grid, XMetres, YMetres);
	}
	// Soldiers ask every frame: use the cached corners once built (BuildTerrain), the grid itself before that.
	return Surface.Corners.IsEmpty() ? ContentionTerrain::SurfaceHeightM(Grid, XMetres, YMetres)
									 : Surface.At(XMetres, YMetres);
}

float AContentionMapView::DrawnGroundM(float XMetres, float YMetres) const
{
	const UContentionSimSubsystem* Sim = GetWorld() ? GetWorld()->GetSubsystem<UContentionSimSubsystem>() : nullptr;
	const simcore::GameplayGrid* Grid = Sim ? Sim->GetGrid() : nullptr;
	return Grid ? GroundM(*Grid, XMetres, YMetres) : 0.f;
}

void AContentionMapView::BuildGround()
{
	const simcore::GameplayGrid& Grid = *GetWorld()->GetSubsystem<UContentionSimSubsystem>()->GetGrid();
	if (TerrainMaterial)
	{
		BuildTerrain(Grid);
		return;
	}
	UE_LOG(LogContention, Warning, TEXT("Map view: %s missing (run tools/unreal/setup_battle_map.py); grey-box ground"),
		TerrainMaterialPath);
	ContentionMapMesh::FGround Mesh = ContentionMapMesh::BuildGround(Grid);
	Ground = NewObject<UProceduralMeshComponent>(this, TEXT("Ground"));
	Ground->bUseAsyncCooking = true;
	Ground->SetupAttachment(RootComponent);
	Ground->RegisterComponent();
	int32 Triangles = 0;
	for (int32 Class = 0; Class < static_cast<int32>(simcore::kTerrainClassCount); ++Class)
	{
		ContentionMapMesh::FSection& S = Mesh.Sections[Class];
		if (S.Triangles.IsEmpty())
		{
			continue; // no cell of this class
		}
		Triangles += S.Triangles.Num() / 3;
		Ground->CreateMeshSection(Class, S.Vertices, S.Triangles, S.Normals, {}, {}, {}, /*bCreateCollision=*/true);
		Ground->SetMaterial(Class, Tinted(ContentionMapMesh::GroundColour(static_cast<simcore::TerrainClass>(Class))));
	}
	// Only the ground blocks the visibility channel: the camera rides it and clicks land on it.
	Ground->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Ground->SetCollisionResponseToAllChannels(ECR_Block);
	UE_LOG(LogContention, Display, TEXT("Map view: ground %ux%u cells as %d quads (%d triangles)"), Grid.width(),
		Grid.height(), Mesh.Quads, Triangles);
}

void AContentionMapView::BuildTerrain(const simcore::GameplayGrid& Grid)
{
	Surface = ContentionTerrain::FSurfaceHeights::Build(Grid);
	TArray<ContentionTerrain::FChunk> Chunks = ContentionTerrain::BuildChunks(Grid);
	Chunks.Add(ContentionTerrain::BuildSkirt(Grid));
	int32 Triangles = 0;
	for (int32 Index = 0; Index < Chunks.Num(); ++Index)
	{
		const ContentionTerrain::FChunk& C = Chunks[Index];
		UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(this, *FString::Printf(TEXT("Terrain%d"), Index));
		Mesh->bUseAsyncCooking = true;
		Mesh->SetupAttachment(RootComponent);
		Mesh->CreateMeshSection_LinearColor(0, C.Vertices, C.Triangles, C.Normals, C.Uv0, C.Uv1, {}, {}, C.Colours, {},
			/*bCreateCollision=*/true);
		Mesh->SetMaterial(0, TerrainMaterial);
		// Only the ground blocks the visibility channel: the camera rides it, clicks and soldiers' feet land on it.
		Mesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Mesh->SetCollisionResponseToAllChannels(ECR_Block);
		Mesh->RegisterComponent();
		Terrain.Add(Mesh);
		Triangles += C.Triangles.Num() / 3;
	}
	UE_LOG(LogContention, Display, TEXT("Map view: terrain %ux%u cells in %d chunks + skirt, %d triangles"), Grid.width(),
		Grid.height(), Chunks.Num() - 1, Triangles);
}

void AContentionMapView::BuildFeatures()
{
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const simcore::GameplayGrid& Grid = *Sim->GetGrid();
	const simcore::DataTables& Data = *Sim->GetData();
	const float CellCm = static_cast<float>(simcore::kCellSizeM) * CmPerMetre;
	// One block per feature cell, height from features.csv. Building cells are drawn from their polygons instead.
	TStaticArray<TArray<FTransform>, simcore::kFeatureCount> Instances;
	for (uint32 Y = 0; Y < Grid.height(); ++Y)
	{
		for (uint32 X = 0; X < Grid.width(); ++X)
		{
			const simcore::Feature F = Grid.featureAt(X, Y);
			const int32 Index = static_cast<int32>(F);
			if (F == simcore::Feature::None || F == simcore::Feature::Building || Index >= Instances.Num()
				|| static_cast<size_t>(Index) >= Data.featureHeightM.size())
			{
				continue;
			}
			const float HeightCm = static_cast<float>(Data.featureHeightM[Index]) * CmPerMetre;
			if (HeightCm <= 0.f)
			{
				continue;
			}
			const simcore::Vec2 C = simcore::GameplayGrid::cellCentre(X, Y);
			const float GroundCm = GroundM(Grid, C.x, C.y) * CmPerMetre
				+ ContentionMapMesh::GroundLiftCm;
			// The basic cube is 1 m, centred on its origin.
			Instances[Index].Emplace(FRotator::ZeroRotator, ContentionCoords::ToWorld(C.x, C.y, GroundCm + HeightCm * 0.5f),
				FVector(CellCm, CellCm, HeightCm) / 100.0);
		}
	}
	for (int32 Index = 0; Index < static_cast<int32>(simcore::kFeatureCount); ++Index)
	{
		if (Instances[Index].IsEmpty())
		{
			continue;
		}
		NewBlocks(ContentionMapMesh::FeatureBlockColour(static_cast<simcore::Feature>(Index)))
			->AddInstances(Instances[Index], false);
		UE_LOG(LogContention, Display, TEXT("Map view: %d feature %d blocks"), Instances[Index].Num(), Index);
	}
}

void AContentionMapView::BuildBuildings()
{
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const simcore::LoadedMap& Map = *Sim->GetMap();
	Buildings = NewObject<UProceduralMeshComponent>(this, TEXT("Buildings"));
	Buildings->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Buildings->SetupAttachment(RootComponent);
	Buildings->RegisterComponent();
	int32 Section = 0;
	for (const simcore::MapBuilding& B : Map.buildings)
	{
		if (B.polygon.size() < 3)
		{
			UE_LOG(LogContention, Warning, TEXT("Map view: building %hs has under 3 points; not drawn"), B.id.c_str());
			continue;
		}
		TArray<FVector2f> Polygon;
		float Base = TNumericLimits<float>::Max();
		for (const simcore::MapPoint& P : B.polygon)
		{
			Polygon.Emplace(static_cast<float>(P.x), static_cast<float>(P.y));
			Base = FMath::Min(Base, GroundM(Map.grid, P.x, P.y)); // sits into a slope
		}
		const float BaseCm = Base * CmPerMetre;
		ContentionMapMesh::FSection Mesh;
		if (!ContentionMapMesh::AddPrism(
				Mesh, Polygon, BaseCm, BaseCm + static_cast<float>(B.heightM) * CmPerMetre + ContentionMapMesh::GroundLiftCm))
		{
			UE_LOG(LogContention, Warning, TEXT("Map view: building %hs has no area; not drawn"), B.id.c_str());
			continue;
		}
		Buildings->CreateMeshSection(Section, Mesh.Vertices, Mesh.Triangles, Mesh.Normals, {}, {}, {}, false);
		Buildings->SetMaterial(Section, Tinted(ContentionMapMesh::BuildingColour(B.kind)));
		++Section;
	}
}

void AContentionMapView::BuildStartZones()
{
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const simcore::LoadedScenario* Scenario = Sim->GetScenario();
	if (!Scenario)
	{
		return;
	}
	const simcore::GameplayGrid& Grid = *Sim->GetGrid();
	const TMap<FString, FLinearColor> Colours = ContentionFactions::LoadColours();
	for (const simcore::ScenarioSide& Side : Scenario->sides)
	{
		const int32 Num = static_cast<int32>(Side.startZone.size());
		if (Num < 2)
		{
			continue;
		}
		const FLinearColor* Colour = Colours.Find(UTF8_TO_TCHAR(Side.faction.c_str()));
		UInstancedStaticMeshComponent* Lines = NewBlocks(Colour ? *Colour : FLinearColor::White);
		for (int32 I = 0; I < Num; ++I)
		{
			const simcore::MapPoint& A = Side.startZone[I];
			const simcore::MapPoint& B = Side.startZone[(I + 1) % Num];
			const FVector2f From(static_cast<float>(A.x), static_cast<float>(A.y));
			const FVector2f To(static_cast<float>(B.x), static_cast<float>(B.y));
			const float LengthCm = FVector2f::Distance(From, To) * CmPerMetre;
			if (LengthCm <= 0.f)
			{
				continue;
			}
			// Drawn flat at the higher end's ground: zones are a few metres of relief at most.
			const float GroundCm = FMath::Max(GroundM(Grid, From.X, From.Y),
									   GroundM(Grid, To.X, To.Y))
				* CmPerMetre + ContentionMapMesh::GroundLiftCm;
			const FVector2f Mid = (From + To) * 0.5f;
			const FRotator Yaw(0.f, ContentionCoords::YawOf(To.X - From.X, To.Y - From.Y), 0.f);
			Lines->AddInstance(FTransform(Yaw, ContentionCoords::ToWorld(Mid, GroundCm + ZoneLineHeightCm * 0.5f),
				FVector(LengthCm + ZoneLineWidthCm, ZoneLineWidthCm, ZoneLineHeightCm) / 100.0));
		}
	}
}
