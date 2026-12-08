#include "ContentionMapView.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Contention.h"
#include "ContentionCoords.h"
#include "ContentionFactions.h"
#include "ContentionMapMesh.h"
#include "ContentionProps.h"
#include "ContentionSimSubsystem.h"
#include "ContentionTerrainMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ProceduralMeshComponent.h"

namespace
{
using ContentionCoords::CmPerMetre;

// Start zone outline: a low kerb this wide and tall (cm), so it reads from the strategic camera.
constexpr float ZoneLineWidthCm = 150.f;
constexpr float ZoneLineHeightCm = 40.f;

// Map dressing assets (#222), made by tools/unreal/setup_dressing.py.
const TCHAR* const DressingDir = TEXT("/Game/Environment/Dressing");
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
	if (!Sim || !Sim->GetMap() || !Sim->GetGrid() || !Sim->GetData())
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
	// -ContentionGreyBox draws the grey box even when the assets are there (to check it, e.g. a new feature's colour).
	TerrainMaterial = FParse::Param(FCommandLine::Get(), TEXT("ContentionGreyBox"))
		? nullptr
		: LoadObject<UMaterialInterface>(nullptr, TerrainMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	const double Start = FPlatformTime::Seconds();
	bDressed = TerrainMaterial && LoadDressing();
	BuildGround();
	BuildFeatures();
	BuildProps();
	if (bDressed)
	{
		BuildWalls();
		BuildScatter();
		BuildCover();
		BuildDecals();
		BuildTrim();
	}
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
	// Gardens, paving, verges, shoulders and field kinds from the dressing plan (#293); unpainted without one.
	Paint = bDressed ? ContentionDressing::PaintGround(Plan, Layout, Grid) : ContentionTerrain::FPaint();
	const ContentionTerrain::FPaint* PaintPtr = bDressed ? &Paint : nullptr;
	TArray<ContentionTerrain::FChunk> Chunks = ContentionTerrain::BuildChunks(Grid, 64, PaintPtr);
	Chunks.Add(ContentionTerrain::BuildSkirt(Grid, PaintPtr));
	int32 Triangles = 0;
	for (int32 Index = 0; Index < Chunks.Num(); ++Index)
	{
		const ContentionTerrain::FChunk& C = Chunks[Index];
		UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(this, *FString::Printf(TEXT("Terrain%d"), Index));
		Mesh->bUseAsyncCooking = true;
		Mesh->SetupAttachment(RootComponent);
		Mesh->CreateMeshSection_LinearColor(0, C.Vertices, C.Triangles, C.Normals, C.Uv0, C.Uv1, C.Uv2, C.Uv3, C.Colours,
			{}, /*bCreateCollision=*/true);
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
			// Dressed maps draw hedges and walls as real objects on the same cells (BuildWalls, BuildScatter).
			// Map props are drawn from the map's prop list, dressed or grey (BuildProps).
			const bool bDrawnElsewhere = (bDressed && (F == simcore::Feature::Hedge || F == simcore::Feature::Wall))
				|| ContentionProps::IsProp(F);
			if (F == simcore::Feature::None || F == simcore::Feature::Building || bDrawnElsewhere || Index >= Instances.Num()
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
	TMap<FString, int32> LookCount; // index among buildings of the same look: neighbours differ in colour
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
		if (bDressed)
		{
			// The real building (map01-dressing.md 2.4-2.5, 6) on the same polygon: storeys, windows and entrances.
			ContentionBuildingMesh::FBuildingSpec Spec;
			Spec.Id = UTF8_TO_TCHAR(B.id.c_str());
			const ContentionDressing::FBuildingPlan* Look = Plan.Buildings.Find(Spec.Id);
			Spec.Look = Look ? Look->Look : FString(TEXT("house_rendered"));
			Spec.Polygon = Polygon;
			Spec.HeightM = static_cast<float>(B.heightM);
			const simcore::DataTables& Data = *Sim->GetData();
			if (Data.combat && Data.combat->garrison.floorHeightM > 0)
			{
				// The sim's floors(b) (buildings.md 3): clamp(floor(height / floor height), 1, max floors).
				Spec.StoreyM = static_cast<float>(Data.combat->garrison.floorHeightM);
				Spec.Floors = FMath::Clamp(FMath::FloorToInt(Spec.HeightM / Spec.StoreyM), 1,
					FMath::Max(1, Data.combat->garrison.maxFloors));
			}
			Spec.BaseM = Base;
			if (Look)
			{
				Spec.Entrances = Look->Entrances;
			}
			Spec.Seed = ContentionDressing::StableHash(Spec.Id, static_cast<uint32>(Plan.Seed));
			Spec.Variant = LookCount.FindOrAdd(Spec.Look)++;
			ContentionBuildingMesh::FBuildingResult Built;
			if (!ContentionBuildingMesh::BuildBuilding(Spec, Built))
			{
				UE_LOG(LogContention, Warning, TEXT("Map view: building %s has no area; not drawn"), *Spec.Id);
				continue;
			}
			NewSurfaceMesh(*FString::Printf(TEXT("Building_%s"), *Spec.Id), Built.Surfaces, Built.WallSurface, Built.WallTint);
			UE_LOG(LogContention, Display, TEXT("Map view: building %s (%s, %d floors): %d windows, %d entrances, top %.1f m"),
				*Spec.Id, *Spec.Look, Spec.Floors, Built.Windows, Built.Entrances, Built.RidgeM);
			continue;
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

bool AContentionMapView::LoadDressing()
{
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const simcore::LoadedMap& Map = *Sim->GetMap();
	if (!SurfaceMaterial(ContentionBuildingMesh::Surface::Plaster))
	{
		UE_LOG(LogContention, Warning, TEXT("Map view: %s missing (run tools/unreal/setup_dressing.py); grey-box features"),
			DressingDir);
		return false;
	}
	// The map id passed the sim subsystem's name check (letters, digits, _ and -), so this stays inside data/maps.
	const FString MapDir = FPaths::Combine(FPaths::ProjectDir(), TEXT("data"), TEXT("maps"), UTF8_TO_TCHAR(Map.id.c_str()));
	FString PlanText, MapText, Error;
	if (!FFileHelper::LoadFileToString(PlanText, *FPaths::Combine(MapDir, TEXT("dressing.json"))))
	{
		UE_LOG(LogContention, Display, TEXT("Map view: no dressing.json for %hs; grey-box features"), Map.id.c_str());
		return false;
	}
	if (!ContentionDressing::ParsePlan(PlanText, Plan, Error)
		|| !FFileHelper::LoadFileToString(MapText, *FPaths::Combine(MapDir, TEXT("map.json")))
		|| !ContentionDressing::ParseMapLayout(MapText, Map.grid.width(), Layout, Error))
	{
		UE_LOG(LogContention, Warning, TEXT("Map view: dressing for %hs unreadable (%s); grey-box features"), Map.id.c_str(),
			*Error);
		return false;
	}
	return true;
}

UStaticMesh* AContentionMapView::DressingMesh(FName Name) const
{
	const FString Path = FString::Printf(TEXT("%s/Meshes/SM_%s.SM_%s"), DressingDir, *Name.ToString(), *Name.ToString());
	return LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
}

void AContentionMapView::BuildCover()
{
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const simcore::GameplayGrid& Grid = *Sim->GetGrid();
	const ContentionDressing::FScatter Cover = ContentionDressing::ScatterCover(Plan, Layout, Grid, Paint);
	TMap<FName, TArray<FTransform>> ByMesh;
	for (const ContentionDressing::FInstance& I : Cover.Instances)
	{
		const float GroundCm = GroundM(Grid, I.AtM.X, I.AtM.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
		ByMesh.FindOrAdd(I.Mesh).Emplace(FRotator(0.f, -I.YawDeg, 0.f), ContentionCoords::ToWorld(I.AtM, GroundCm - 2.f),
			FVector(I.Scale));
	}
	ByMesh.KeySort([](const FName& A, const FName& B) { return A.LexicalLess(B); });
	int32 Drawn = 0;
	for (TPair<FName, TArray<FTransform>>& M : ByMesh)
	{
		UStaticMesh* Mesh = DressingMesh(M.Key);
		if (!Mesh)
		{
			UE_LOG(LogContention, Warning, TEXT("Map view: cover mesh %s missing (run tools/unreal/setup_dressing.py)"),
				*M.Key.ToString());
			continue;
		}
		// Hierarchical instances cull per cluster by distance; the cover material dithers each clump out between the two
		// distances (PerInstanceFadeAmount), so the near-camera scatter never pops.
		UHierarchicalInstancedStaticMeshComponent* Hism = NewObject<UHierarchicalInstancedStaticMeshComponent>(this);
		Hism->SetStaticMesh(Mesh);
		Hism->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Hism->SetCastShadow(false);
		const FVector2f* Cull = Cover.CullM.Find(M.Key);
		const FVector2f CullM = Cull ? *Cull : FVector2f(120.f, 180.f);
		Hism->SetCullDistances(static_cast<int32>(CullM.X * CmPerMetre), static_cast<int32>(CullM.Y * CmPerMetre));
		Hism->SetupAttachment(RootComponent);
		Hism->RegisterComponent();
		Hism->AddInstances(M.Value, false);
		Drawn += M.Value.Num();
	}
	TArray<FString> Keys;
	Cover.Placed.GetKeys(Keys);
	Keys.Sort();
	FString Counts;
	for (const FString& K : Keys)
	{
		Counts += FString::Printf(TEXT(" %s %d"), *K, Cover.Placed[K]);
	}
	UE_LOG(LogContention, Display, TEXT("Map view: ground cover %d clumps:%s"), Drawn, *Counts);
}

UMaterialInterface* AContentionMapView::SurfaceMaterial(FName SurfaceName)
{
	if (TObjectPtr<UMaterialInterface>* Found = SurfaceMaterials.Find(SurfaceName))
	{
		return *Found;
	}
	const FString Path = FString::Printf(TEXT("%s/MI_%s.MI_%s"), DressingDir, *SurfaceName.ToString(), *SurfaceName.ToString());
	UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (M)
	{
		SurfaceMaterials.Add(SurfaceName, M);
	}
	return M;
}

UProceduralMeshComponent* AContentionMapView::NewSurfaceMesh(const TCHAR* Name,
	const ContentionBuildingMesh::FSurfaces& Surfaces, FName TintSurface, const FLinearColor& Tint)
{
	UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(this, Name);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision); // presentation only: the sim decides cover and sight
	Mesh->SetupAttachment(RootComponent);
	int32 Section = 0;
	for (const TPair<FName, ContentionBuildingMesh::FSurfaceMesh>& S : Surfaces)
	{
		const ContentionBuildingMesh::FSurfaceMesh& M = S.Value;
		if (M.Triangles.IsEmpty())
		{
			continue;
		}
		Mesh->CreateMeshSection_LinearColor(Section, M.Vertices, M.Triangles, M.Normals, M.Uvs, M.Colours, {}, false);
		UMaterialInterface* Material = SurfaceMaterial(S.Key);
		if (Material && S.Key == TintSurface && !Tint.Equals(FLinearColor::White))
		{
			UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(Material, this);
			MID->SetVectorParameterValue(TEXT("Tint"), Tint);
			Material = MID;
		}
		Mesh->SetMaterial(Section, Material ? Material : Tinted(FLinearColor(1.f, 0.f, 1.f))); // magenta = missing
		++Section;
	}
	Mesh->RegisterComponent();
	DressingMeshes.Add(Mesh);
	return Mesh;
}

void AContentionMapView::BuildWalls()
{
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const simcore::GameplayGrid& Grid = *Sim->GetGrid();
	const simcore::DataTables& Data = *Sim->GetData();
	// Each wall cell takes the look of the wall feature it was rasterised from (map.json walked by simcore's own line
	// rule); the grid's wall cells alone decide where walls stand.
	TMap<FIntPoint, ContentionBuildingMesh::FWallStyle> Styles;
	for (const TPair<FString, FString>& W : ContentionDressing::WallAssets(Plan, Layout))
	{
		if (const TArray<FIntPoint>* Cells = Layout.Cells.Find(W.Key))
		{
			for (const FIntPoint& C : *Cells)
			{
				Styles.Add(C, ContentionBuildingMesh::WallStyleFor(W.Value));
			}
		}
	}
	const ContentionBuildingMesh::FWallStyle Default = ContentionBuildingMesh::WallStyleFor(TEXT("wall_fieldstone"));
	const float HeightM = static_cast<float>(Data.featureHeightM[static_cast<size_t>(simcore::Feature::Wall)]);
	const ContentionBuildingMesh::FWallResult Walls = ContentionBuildingMesh::BuildWalls(
		Grid, HeightM,
		[&](FIntPoint C) {
			const ContentionBuildingMesh::FWallStyle* S = Styles.Find(C);
			return S ? *S : Default;
		},
		[&](float X, float Y) { return GroundM(Grid, X, Y); });
	NewSurfaceMesh(TEXT("Walls"), Walls.Surfaces);
	UE_LOG(LogContention, Display, TEXT("Map view: walls on %d cells, %d piers"), Walls.Cells, Walls.Piers);
}

void AContentionMapView::BuildScatter()
{
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const simcore::GameplayGrid& Grid = *Sim->GetGrid();
	const ContentionDressing::FScatter Scatter = ContentionDressing::Scatter(Plan, Layout, Grid);
	TMap<FName, TArray<FTransform>> ByMesh;
	for (const ContentionDressing::FInstance& I : Scatter.Instances)
	{
		const float GroundCm = GroundM(Grid, I.AtM.X, I.AtM.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
		// Sim yaw turns from +x toward +y (north); Unreal's y points south, so the world yaw is its negative. Sunk 5 cm
		// so trunks and hedge feet never float on a slope.
		ByMesh.FindOrAdd(I.Mesh).Emplace(FRotator(0.f, -I.YawDeg, 0.f), ContentionCoords::ToWorld(I.AtM, GroundCm - 5.f),
			FVector(I.Scale, I.Scale, I.Scale * I.ScaleZ));
	}
	int32 Drawn = 0;
	TArray<FName> Missing;
	ByMesh.KeySort([](const FName& A, const FName& B) { return A.LexicalLess(B); });
	for (TPair<FName, TArray<FTransform>>& M : ByMesh)
	{
		const FString Path = FString::Printf(TEXT("%s/Meshes/SM_%s.SM_%s"), DressingDir, *M.Key.ToString(), *M.Key.ToString());
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Mesh)
		{
			Missing.Add(M.Key);
			continue;
		}
		UInstancedStaticMeshComponent* Ism = NewObject<UInstancedStaticMeshComponent>(this);
		Ism->SetStaticMesh(Mesh);
		Ism->SetCollisionEnabled(ECollisionEnabled::NoCollision); // never blocks a click, the camera or a soldier
		Ism->SetupAttachment(RootComponent);
		Ism->RegisterComponent();
		Ism->AddInstances(M.Value, false);
		Drawn += M.Value.Num();
	}
	TArray<FString> Keys;
	Scatter.Placed.GetKeys(Keys);
	Keys.Sort();
	FString Counts;
	for (const FString& K : Keys)
	{
		Counts += FString::Printf(TEXT(" %s %d"), *K, Scatter.Placed[K]);
	}
	UE_LOG(LogContention, Display, TEXT("Map view: dressing %d objects:%s"), Drawn, *Counts);
	UE_LOG(LogContention, Display, TEXT("Map view: dressing not drawn yet: %s"), *FString::Join(Scatter.NotDrawn, TEXT(", ")));
	UE_LOG(LogContention, Display, TEXT("Map view: wire clearance (2.6.1): %d trees moved, %d dropped"), Scatter.WireMoved,
		Scatter.WireDropped);
	BuildWires(Scatter);
	for (const FName& M : Missing)
	{
		UE_LOG(LogContention, Warning, TEXT("Map view: dressing mesh %s missing (run tools/unreal/setup_dressing.py)"),
			*M.ToString());
	}
}
