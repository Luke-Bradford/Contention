#include "ContentionMapView.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "ContentionAppearance.h"
#include "ContentionBuildingFire.h"
#include "ContentionBuildingModel.h"
#include "ContentionHearth.h"
#include "ContentionRuinKit.h"
#include "Contention.h"
#include "ContentionBattleView.h"
#include "ContentionCoords.h"
#include "ContentionFactions.h"
#include "ContentionGroundMask.h"
#include "ContentionMapMesh.h"
#include "ContentionPasture.h"
#include "ContentionRelief.h"
#include "ContentionProps.h"
#include "ContentionSimSubsystem.h"
#include "ContentionStartZones.h"
#include "ContentionStreetTrees.h"
#include "ContentionValeBough.h"
#include "ContentionValeWattle.h"
#include "ContentionTerrainMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Engine/Texture2D.h"
#include "EngineUtils.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ProceduralMeshComponent.h"
#include "simcore/los.h"

namespace
{
using ContentionCoords::CmPerMetre;

// Start zone outline: a ribbon on the ground this wide (cm), so it reads from the strategic camera; this thin, and this far over the
// drawn ground, so the ground between two of its points (ContentionStartZones::StepM apart) does not show through it (#1309).
constexpr float ZoneLineWidthCm = 150.f;
constexpr float ZoneLineThickCm = 2.f;
constexpr float ZoneLineLiftCm = 25.f;
// The outline's material (#1137), made by tools/unreal/setup_zone_line.py: the side's colour (Color), translucent, faded by Opacity.
// If it is missing, the outlines use the grey box's solid material: they cannot fade, so they stay solid until gone_by_s and are
// then hidden.
const TCHAR* const ZoneLinePath = TEXT("/Game/Vfx/M_ZoneLine.M_ZoneLine");

// Contention.BuildingModels 0: map 01's buildings are drawn procedurally instead of from the run-20 models (#683), for a before
// and after; the intact and lightly damaged buildings are redrawn at the next sync.
TAutoConsoleVariable<int32> CVarBuildingModels(TEXT("Contention.BuildingModels"), 1,
	TEXT("1: map 01's intact buildings are drawn from the run-20 models when imported (#683); 0: the procedural buildings (before and after shots)."),
	ECVF_Default);

// Contention.HalfModels 0: a building at state 3 is drawn without its authored half-down model (SM_<model>_s3_low / _high, #1226),
// by the fallback it had before them (the procedural shell and the ruin kit), for side-by-side stills at the same tick and an
// in-session cost A/B; a change redraws the buildings at state 3 at the next sync.
TAutoConsoleVariable<int32> CVarHalfModels(TEXT("Contention.HalfModels"), 1,
	TEXT("1: a building at state 3 is drawn by its authored half-down model when imported (#1226); 0: the shell and ruin kit (A/B)."));

// Contention.RuinKit 0: damaged buildings are drawn with the procedural ruin instead of the ruin kit (#633), for a before and
// after and for frame-time comparisons; it applies to the next redraw of a building.
TAutoConsoleVariable<int32> CVarRuinKit(TEXT("Contention.RuinKit"), 1,
	TEXT("1 draws building damage with the ruin kit (setup_ruins.py), 0 with the procedural ruin"));

// Contention.BurntRuin 0: a burnt building's ruin kit is drawn with the flat char fallback instead of Codex's burnt materials
// (#1073), for a before and after and an in-session frame-time A/B; a change redraws the charred buildings at the next sync.
TAutoConsoleVariable<int32> CVarBurntRuin(TEXT("Contention.BurntRuin"), 1,
	TEXT("1: from fire stage 3 the ruin kit wears Codex's burnt materials (setup_ruin_fire.py); 0: the flat char fallback (A/B)."));

// -ContentionOwnTrees: the dressing chooses its own lone trees as before #641, for a before and after and for frame-time
// comparisons. Default: the map's trees, which the sim owns. A command-line flag: it is read when the map is drawn.

// Map dressing assets (#222), made by tools/unreal/setup_dressing.py.
const TCHAR* const DressingDir = TEXT("/Game/Environment/Dressing");

// A mesh's triangles as drawn: its Nanite triangles when it has Nanite data, else its first LOD's.
int32 MeshTriangles(const UStaticMesh* Mesh)
{
	return !Mesh ? 0 : Mesh->HasValidNaniteData() ? Mesh->GetNumNaniteTriangles() : Mesh->GetNumTriangles(0);
}

// #1226: the triangles one building's body is drawn with (its model, or its procedural shell and the ruin kit's instances), for the
// cost of a half-down model against the fallback it replaces. The section marks and effects are the same either way: not counted.
int32 BodyTriangles(UProceduralMeshComponent* Shell, const UStaticMeshComponent* Model, TConstArrayView<TWeakObjectPtr<UActorComponent>> Kit)
{
	int32 Count = Model ? MeshTriangles(Model->GetStaticMesh()) : 0;
	if (Shell)
	{
		for (int32 S = 0; S < Shell->GetNumSections(); ++S)
		{
			const FProcMeshSection* Section = Shell->GetProcMeshSection(S);
			Count += Section ? Section->ProcIndexBuffer.Num() / 3 : 0;
		}
	}
	for (const TWeakObjectPtr<UActorComponent>& Part : Kit)
	{
		if (const UInstancedStaticMeshComponent* Ism = Cast<UInstancedStaticMeshComponent>(Part.Get()))
		{
			Count += Ism->GetInstanceCount() * MeshTriangles(Ism->GetStaticMesh());
		}
	}
	return Count;
}
} // namespace

const TCHAR* const ValeStreetPath = TEXT("/Game/Environment/Vale/SM_ValeStreet.SM_ValeStreet"); // Brodek Vale only (#915)
// Brodek Vale's ground (#934): Codex's unique colour and substrate maps under CC0 grain, made by tools/unreal/import_vale_ground.py.
const TCHAR* const ValeGroundPath = TEXT("/Game/Environment/Vale/M_ValeGround.M_ValeGround");
const TCHAR* const AContentionMapView::TerrainMaterialPath = TEXT("/Game/Environment/Ground/M_Terrain.M_Terrain");

AContentionMapView::AContentionMapView()
{
	PrimaryActorTick.bCanEverTick = true; // the Sync* passes: a compare per frame until the sim changes what they draw
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AContentionMapView::BeginPlay()
{
	Super::BeginPlay();
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	if (!Sim || !Sim->GetMap() || !Sim->GetGrid() || !Sim->GetData())
	{
		SetActorTickEnabled(false); // no battle to draw gaps for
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
	DecideValeBough();
	DecideValeWattle();
	DecideValeAlder();
	BuildGround();
	BuildFeatures();
	BuildProps();
	if (bDressed)
	{
		BuildWalls();
		BuildLineRubbleColours(); // #713: wall and fence rubble in their assets' materials
		BuildScatter();
		BuildCover();
		BuildDecals();
		BuildTrim();
	}
	BuildBuildings();
	BuildValeStreet();
	BuildValePlants();
	// #1188: the plant pass's inputs and spacing grids are only needed while the cover and the planting are built. BuildValeTraffic
	// (from BuildTerrain, from BuildGround above) makes them; BuildCover runs only when dressed, which needs TerrainMaterial, which
	// BuildTerrain needs too. Without them (no terrain material, not Vale) ShapePasturePlant keeps every plant unchanged.
	LogPasture();
	Pasture.Reset();
	bPasture = false;
	BuildStartZones();
	// #1382: made now, empty: made at the first impact, the crater came a frame late and grey.
	CraterBatch(false);
	CraterBatch(true);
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
	return Grid ? DrawnGroundM(*Grid, XMetres, YMetres) : 0.f;
}

float AContentionMapView::DrawnGroundM(const simcore::GameplayGrid& Grid, float XMetres, float YMetres) const
{
	// #1284: with the Alloy trial's ground on, its lane landform too, near the camera or not (so a hull seated far off stays seated
	// when the fine strip comes in; far off the 1 m mesh draws without it, within 10.5 cm).
	const float AlloyM = bAlloyGround && Alloy ? Alloy->OffsetM(XMetres, YMetres) : 0.f;
	return GroundM(Grid, XMetres, YMetres) + GroundField.OffsetM(XMetres, YMetres) + AlloyM;
}

float AContentionMapView::GroundWetness(float XMetres, float YMetres) const
{
	return Wetness ? Wetness->At(FVector2f(XMetres, YMetres)) : 0.f;
}

void AContentionMapView::BuildGround()
{
	const simcore::GameplayGrid& Grid = *GetWorld()->GetSubsystem<UContentionSimSubsystem>()->GetGrid();
	Wetness.Reset(); // set again below by the Vale moisture or the baked mask, if the ground has either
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

namespace
{
// What the sim cannot see (#933, golden rule 3): where the drawn ground differs from the heights the sim uses by more than a
// man's height. Logged as 32 m blocks with the vertex count over the limit and the worst difference, so the lead can file
// a sim terrain issue. Cosmetic undulation (at most 0.5 m) is not counted: the limit is on top of it.
void ReportReliefAgainstSim(const simcore::GameplayGrid& Grid, const ContentionTerrain::FSurfaceHeights& Surface)
{
	if (!Surface.Fits(Grid))
	{
		return; // not built for this grid: nothing to index
	}
	constexpr float LimitM = 1.2f;
	constexpr int32 BlockM = 32;
	const float Step = Surface.StepM();
	const int32 FW = static_cast<int32>(Grid.width() * Surface.Steps);
	const int32 FH = static_cast<int32>(Grid.height() * Surface.Steps);
	const int32 BlocksX = (static_cast<int32>(Grid.width()) * 2 + BlockM - 1) / BlockM;
	const int32 BlocksY = (static_cast<int32>(Grid.height()) * 2 + BlockM - 1) / BlockM;
	TArray<int32> Over;
	TArray<float> Worst;
	Over.Init(0, BlocksX * BlocksY);
	Worst.Init(0.f, BlocksX * BlocksY);
	int32 Total = 0;
	for (int32 J = 0; J <= FH; ++J)
	{
		for (int32 I = 0; I <= FW; ++I)
		{
			const float X = I * Step;
			const float Y = J * Step;
			const float Diff = Surface.Corners[J * (FW + 1) + I] - ContentionMapMesh::GroundHeightM(Grid, X, Y);
			if (FMath::Abs(Diff) > LimitM)
			{
				const int32 B = FMath::Min(static_cast<int32>(Y / BlockM), BlocksY - 1) * BlocksX
					+ FMath::Min(static_cast<int32>(X / BlockM), BlocksX - 1);
				++Over[B];
				++Total;
				if (FMath::Abs(Diff) > FMath::Abs(Worst[B]))
				{
					Worst[B] = Diff;
				}
			}
		}
	}
	UE_LOG(LogContention, Display, TEXT("Map view: relief vs sim heights: %d of %d vertices differ by more than %.1f m"), Total,
		(FW + 1) * (FH + 1), LimitM);
	for (int32 B = 0; B < Over.Num(); ++B)
	{
		if (Over[B] > 0)
		{
			UE_LOG(LogContention, Display, TEXT("ReliefBlock x=%d..%d y=%d..%d over=%d worst=%+.2f m"), (B % BlocksX) * BlockM,
				(B % BlocksX + 1) * BlockM, (B / BlocksX) * BlockM, (B / BlocksX + 1) * BlockM, Over[B], Worst[B]);
		}
	}
}
} // namespace

void AContentionMapView::BuildTerrain(const simcore::GameplayGrid& Grid)
{
	// Brodek Vale's drawn landform (#933): the art's grade laid over the sim's heights, the mesh subdivided to carry it.
	ContentionRelief::FRelief Relief;
	uint32 SurfaceSteps = 1;
	if (const UContentionSimSubsystem* ReliefSim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
		ReliefSim && ReliefSim->GetMap() && ReliefSim->GetMap()->id == TCHAR_TO_UTF8(ContentionBuildingModel::ValeMapId)
		&& !FParse::Param(FCommandLine::Get(), TEXT("ContentionNoRelief"))) // the old flat-sim ground, for the A/B
	{
		FString Error;
		const double ReliefStart = FPlatformTime::Seconds();
		if (ContentionRelief::LoadStaged(Relief, Error))
		{
			int32 Asked = 2; // 1 m between vertices
			FParse::Value(FCommandLine::Get(), TEXT("-ContentionTerrainSteps="), Asked);
			SurfaceSteps = static_cast<uint32>(FMath::Clamp(Asked, 1, 8));
			UE_LOG(LogContention, Display, TEXT("Map view: Vale relief %dx%d samples of %.2f m loaded in %.0f ms, ground drawn every %.2f m"),
				Relief.Side, Relief.Side, Relief.SpacingM, (FPlatformTime::Seconds() - ReliefStart) * 1000.0, 2.0 / SurfaceSteps);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("Map view: Vale relief not applied: %s"), *Error);
		}
	}
	Surface = ContentionTerrain::FSurfaceHeights::Build(Grid, Relief.IsValid() ? &Relief : nullptr, SurfaceSteps);
	if (Relief.IsValid())
	{
		ReportReliefAgainstSim(Grid, Surface);
	}
	LoadValeAlloy(); // #1284: Codex's Alloy lane profile, Vale only; the trial starts off (Contention.Alloy)
	// Gardens, paving, verges, shoulders and field kinds from the dressing plan (#293); unpainted without one.
	Paint = bDressed ? ContentionDressing::PaintGround(Plan, Layout, Grid) : ContentionTerrain::FPaint();
	const ContentionTerrain::FPaint* PaintPtr = bDressed ? &Paint : nullptr;
	// The baked ground mask (#665): wear, field rows and edges, hedge feet, at 0.5 m, read by M_Terrain.
	TerrainDrawMaterial = TerrainMaterial;
	BuildValeTraffic(Grid); // #1188: the turnouts and the plant pass's inputs, Vale only, before the ground takes its material
	GroundMaskTexture = nullptr;
	GroundDetailTexture = nullptr;
	GroundMoistureTexture = nullptr;
	const UContentionSimSubsystem* GroundSim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	if (TerrainMaterial && GroundSim && GroundSim->GetMap() && GroundSim->GetMap()->id == TCHAR_TO_UTF8(ContentionBuildingModel::ValeMapId)
		&& !FParse::Param(FCommandLine::Get(), TEXT("ContentionOldValeGround"))) // the old mask-driven ground, for the A/B
	{
		if (UMaterialInterface* Vale = LoadObject<UMaterialInterface>(nullptr, ValeGroundPath, nullptr, LOAD_NoWarn | LOAD_Quiet))
		{
			// Its own world-space maps: no baked mask, nothing from the mesh paint; #1188's traffic mask when it has the reader.
			TerrainDrawMaterial = ValeGroundWithTraffic(Vale);
			UE_LOG(LogContention, Display, TEXT("Map view: Vale ground %s"), ValeGroundPath);
		}
		else
		{
			UE_LOG(LogContention, Warning, TEXT("Map view: %s is not imported (tools/unreal/import_vale_ground.py); Vale keeps the baked-mask ground"), ValeGroundPath);
		}
	}
	if (const UContentionSimSubsystem* Sim = GroundSim; TerrainMaterial && TerrainDrawMaterial == TerrainMaterial && Sim && Sim->GetMap())
	{
		TArray<TArray<FVector2f>> Outlines;
		for (const simcore::MapBuilding& B : Sim->GetMap()->buildings)
		{
			TArray<FVector2f>& Ring = Outlines.AddDefaulted_GetRef();
			for (const simcore::MapPoint& P : B.polygon)
			{
				Ring.Emplace(static_cast<float>(P.x), static_cast<float>(P.y));
			}
		}
		const double MaskStart = FPlatformTime::Seconds();
		// The map's own shapes (#883): field edges, road and track edges, hedge feet and gate ruts from the polygons and
		// lines, not from 2 m cells; without a dressing plan the mask falls back to the cells.
		ContentionGroundMask::FVectorLayers Vectors;
		if (bDressed && !FParse::Param(FCommandLine::Get(), TEXT("ContentionGroundCells"))) // the old cell mask, for the A/B
		{
			Vectors = ContentionDressing::GroundVectors(Plan, Layout, Grid, Paint);
		}
		const ContentionGroundMask::FMask Mask = ContentionGroundMask::Build(Grid, Outlines, &Vectors);
		if (Mask.Size > 0)
		{
			const auto MakeTexture = [](int32 Size, const TArray<FColor>& Texels, TextureFilter Filter) {
				UTexture2D* Tex = UTexture2D::CreateTransient(Size, Size, PF_B8G8R8A8);
				Tex->SRGB = false;
				Tex->Filter = Filter;
				Tex->AddressX = TA_Clamp;
				Tex->AddressY = TA_Clamp;
#if WITH_EDITORONLY_DATA // a transient texture made here has one mip anyway; the setting exists only with editor data (#798)
				Tex->MipGenSettings = TMGS_NoMipmaps;
#endif
				FTexture2DMipMap& Mip = Tex->GetPlatformData()->Mips[0];
				void* Data = Mip.BulkData.Lock(LOCK_READ_WRITE);
				FMemory::Memcpy(Data, Texels.GetData(), Texels.Num() * sizeof(FColor));
				Mip.BulkData.Unlock();
				Tex->UpdateResource();
				return Tex;
			};
			GroundMaskTexture = MakeTexture(Mask.Size, Mask.Texels, TF_Bilinear);
			UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(TerrainMaterial, this);
			Mid->SetTextureParameterValue(TEXT("GroundMask"), GroundMaskTexture);
			Mid->SetScalarParameterValue(TEXT("MaskMapM"), Mask.Size * Mask.TexelM);
			Mid->SetScalarParameterValue(TEXT("MaskOn"), 1.f);
			if (!Mask.Detail.IsEmpty() && Mask.MoistureSize > 0)
			{
				GroundDetailTexture = MakeTexture(Mask.Size, Mask.Detail, TF_Bilinear);
				GroundMoistureTexture = MakeTexture(Mask.MoistureSize, Mask.Moisture, TF_Bilinear);
				// The same wetness for GroundWetness (#1229): R, rows from sim y = 0 as FMoisture's, MoistureTexelM a texel.
				TSharedPtr<ContentionPasture::FMoisture> Wet = MakeShared<ContentionPasture::FMoisture>();
				Wet->Size = Mask.MoistureSize;
				Wet->CellM = ContentionGroundMask::MoistureTexelM;
				Wet->Cells.Reserve(Mask.Moisture.Num());
				for (const FColor& C : Mask.Moisture)
				{
					Wet->Cells.Add(C.R);
				}
				Wetness = Wet;
				Mid->SetTextureParameterValue(TEXT("GroundMask2"), GroundDetailTexture);
				Mid->SetTextureParameterValue(TEXT("GroundMoisture"), GroundMoistureTexture);
				Mid->SetScalarParameterValue(TEXT("DetailOn"), 1.f);
			}
			TerrainDrawMaterial = Mid;
			UE_LOG(LogContention, Display, TEXT("Map view: ground mask %dx%d texels of %.2f m in %.0f ms"), Mask.Size,
				Mask.Size, Mask.TexelM, (FPlatformTime::Seconds() - MaskStart) * 1000.0);
		}
	}
	TArray<ContentionTerrain::FChunk> Chunks = ContentionTerrain::BuildChunks(Grid, 64, PaintPtr, &Surface);
	GroundChunks = Chunks; // kept: a chunk's triangles under a fine damage tile are cut out of it (SetGroundHole)
	GroundChunksX = static_cast<int32>((Grid.width() + 63) / 64);
	GroundHoles.Reset();
	GroundHoles.SetNum(Chunks.Num());
	GroundField.Reset(Grid.width(), Grid.height());
	GroundSimPtr = nullptr;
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
		Mesh->SetMaterial(0, TerrainDrawMaterial);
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
	TStaticArray<TArray<FIntPoint>, simcore::kFeatureCount> InstanceCells; // parallel to Instances: for breaches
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
			InstanceCells[Index].Emplace(static_cast<int32>(X), static_cast<int32>(Y));
		}
	}
	for (int32 Index = 0; Index < static_cast<int32>(simcore::kFeatureCount); ++Index)
	{
		if (Instances[Index].IsEmpty())
		{
			continue;
		}
		UInstancedStaticMeshComponent* Blocks =
			NewBlocks(ContentionMapMesh::FeatureBlockColour(static_cast<simcore::Feature>(Index)));
		Blocks->AddInstances(Instances[Index], false);
		if (Index == static_cast<int32>(simcore::Feature::Wall) || Index == static_cast<int32>(simcore::Feature::Hedge))
		{
			for (int32 I = 0; I < InstanceCells[Index].Num(); ++I)
			{
				CellInstances.FindOrAdd(InstanceCells[Index][I]).Add({Blocks, I}); // a breach hides the block
			}
		}
		UE_LOG(LogContention, Display, TEXT("Map view: %d feature %d blocks"), Instances[Index].Num(), Index);
	}
}

void AContentionMapView::BuildValeStreet()
{
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	if (!Sim || !Sim->GetMap() || Sim->GetMap()->id != TCHAR_TO_UTF8(ContentionBuildingModel::ValeMapId))
	{
		return;
	}
	// Mounted at the plan's centre (500, 500 m) = (50000, -50000) cm, identity rotation, scale 1 (VALE.md): the surface is baked
	// with the heights. No collision: the sim decides movement and cover. The tracks and planting on its footprint are kept off
	// by the map's own dressing plan, so there is no second asphalt overlay.
	UStaticMesh* Street = LoadObject<UStaticMesh>(nullptr, ValeStreetPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Street)
	{
		UE_LOG(LogContention, Warning, TEXT("Map view: %s is not imported (tools/unreal/import_vale.py); Vale draws without its street surface"), ValeStreetPath);
		return;
	}
	UStaticMeshComponent* Component = NewObject<UStaticMeshComponent>(this, TEXT("ValeStreet"));
	Component->SetStaticMesh(Street);
	Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Component->SetupAttachment(RootComponent);
	Component->SetWorldTransform(FTransform(FRotator::ZeroRotator, FVector(50000.0, -50000.0, 0.0)));
	Component->RegisterComponent();
	UE_LOG(LogContention, Display, TEXT("Map view: Vale street %s mounted"), ValeStreetPath);
}

void AContentionMapView::BuildBuildings()
{
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const simcore::LoadedMap& Map = *Sim->GetMap();
	const simcore::DataTables& Data = *Sim->GetData();
	const simcore::World* SimWorld = Sim->GetSim();
	BuildingDraws.Reset();
	BuildingMeshes.Reset();
	BuildingModelsSeen = CVarBuildingModels.GetValueOnGameThread();
	HalfModelsSeen = CVarHalfModels.GetValueOnGameThread();
	TMap<FString, int32> LookCount; // index among buildings of the same look: neighbours differ in colour
	for (const simcore::MapBuilding& B : Map.buildings)
	{
		FBuildingDraw& Draw = BuildingDraws.AddDefaulted_GetRef();
		BuildingMeshes.Add(nullptr);
		if (B.polygon.size() < 3)
		{
			UE_LOG(LogContention, Warning, TEXT("Map view: building %hs has under 3 points; not drawn"), B.id.c_str());
			continue;
		}
		Draw.Kind = UTF8_TO_TCHAR(B.kind.c_str());
		Draw.Spec.Id = UTF8_TO_TCHAR(B.id.c_str());
		float Base = TNumericLimits<float>::Max();
		for (const simcore::MapPoint& P : B.polygon)
		{
			Draw.Spec.Polygon.Emplace(static_cast<float>(P.x), static_cast<float>(P.y));
			Base = FMath::Min(Base, GroundM(Map.grid, P.x, P.y)); // sits into a slope
		}
		Draw.Spec.HeightM = static_cast<float>(B.heightM);
		Draw.Spec.BaseM = Base;
		if (Data.combat && Data.combat->garrison.floorHeightM > 0)
		{
			// The sim's floors(b) (buildings.md 3): clamp(floor(height / floor height), 1, max floors).
			Draw.Spec.StoreyM = static_cast<float>(Data.combat->garrison.floorHeightM);
			Draw.Spec.Floors = FMath::Clamp(FMath::FloorToInt(Draw.Spec.HeightM / Draw.Spec.StoreyM), 1,
				FMath::Max(1, Data.combat->garrison.maxFloors));
		}
		if (bDressed)
		{
			// The real building (map01-dressing.md 2.4-2.5, 6) on the same polygon: storeys, windows and entrances.
			const ContentionDressing::FBuildingPlan* Look = Plan.Buildings.Find(Draw.Spec.Id);
			Draw.Spec.Look = Look ? Look->Look : FString(TEXT("house_rendered"));
			if (Look)
			{
				Draw.Spec.Entrances = Look->Entrances;
				Draw.Massing = Look->Massing; // the model's roof, for the section marks on it (#1199)
			}
			Draw.Spec.Seed = ContentionDressing::StableHash(Draw.Spec.Id, static_cast<uint32>(Plan.Seed));
			Draw.Spec.Variant = LookCount.FindOrAdd(Draw.Spec.Look)++;
		}
		// Drawn as the sim has it now: a battle loaded with damage in it shows it, with no burst (events are for changes).
		const int32 Index = BuildingDraws.Num() - 1;
		DrawBuilding(Index, SimWorld && static_cast<uint32>(Index) < SimWorld->buildingCount() ? SimWorld->buildingState(static_cast<uint32>(Index)) : 0);
	}
}

const ContentionBuildingMesh::FBuildingSpec* AContentionMapView::GetBuildingSpec(int32 Index) const
{
	return BuildingDraws.IsValidIndex(Index) && (BuildingMeshes[Index] || BuildingDraws[Index].Model.IsValid()) ? &BuildingDraws[Index].Spec : nullptr;
}

UStaticMeshComponent* AContentionMapView::GetBuildingModel(int32 Index) const
{
	return BuildingDraws.IsValidIndex(Index) ? BuildingDraws[Index].Model.Get() : nullptr;
}

void AContentionMapView::GetBuildingModelPanes(int32 Index, TArray<ContentionGarrisonWindows::FPane>& Out) const
{
	Out.Reset();
	const UStaticMeshComponent* Model = GetBuildingModel(Index);
	if (const UStaticMesh* Mesh = Model ? Model->GetStaticMesh().Get() : nullptr)
	{
		ContentionGarrisonWindows::MeshPanes(*Mesh, Model->GetComponentTransform(), Out); // as GetSocketTransform(RTS_World) places them
	}
}

FString AContentionMapView::ModelIdOf(const FString& BuildingId) const
{
	const UContentionSimSubsystem* Sim = GetWorld() ? GetWorld()->GetSubsystem<UContentionSimSubsystem>() : nullptr;
	return Sim && Sim->GetMap() ? ContentionBuildingModel::ModelId(UTF8_TO_TCHAR(Sim->GetMap()->id.c_str()), BuildingId) : BuildingId;
}

UStaticMesh* AContentionMapView::BuildingModel(const FString& BuildingId, int32 State, uint8 FallenHalf)
{
	const FString Id = ModelIdOf(BuildingId); // Vale's plots share models: one cache entry per model, not per plot
	const FString Path = ContentionBuildingModel::MeshPath(Id, State, FallenHalf);
	const FString& Key = Path; // the asset path, so each state (and half) caches on its own
	if (const TObjectPtr<UStaticMesh>* Found = BuildingModels.Find(Key))
	{
		return *Found;
	}
	if (BuildingModelsTried.Contains(Key))
	{
		return nullptr;
	}
	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Mesh)
	{
		BuildingModelsTried.Add(Key);
		return nullptr;
	}
	BuildingModels.Add(Key, Mesh);
	return Mesh;
}

bool AContentionMapView::DrawBuildingModel(int32 Index, int32 State, uint8 FallenHalf)
{
	FBuildingDraw& Draw = BuildingDraws[Index];
	UStaticMesh* Mesh = BuildingModel(Draw.Spec.Id, State, FallenHalf);
	if (!Mesh)
	{
		return false;
	}
	// The wall-line footprint, when the model carries it (two sockets from the importer's record, #760): steps and canopies may
	// then overhang the polygon; without it the mesh bounds are tested with the fixed outer margin.
	TOptional<FBox> Footprint;
	const UStaticMeshSocket* FootMin = Mesh->FindSocket(ContentionBuildingModel::FootprintMinSocket);
	const UStaticMeshSocket* FootMax = Mesh->FindSocket(ContentionBuildingModel::FootprintMaxSocket);
	if (FootMin && FootMax)
	{
		Footprint = FBox(FootMin->RelativeLocation, FootMax->RelativeLocation);
	}
	if (!ContentionBuildingModel::FitsModel(Draw.Spec.Polygon, Mesh->GetBoundingBox(), Footprint))
	{
		UE_LOG(LogContention, Warning, TEXT("Map view: the model of %s (state %d) does not fit its polygon (the map changed since the model was made); drawing the procedural building"), *Draw.Spec.Id, State);
		return false;
	}
	// Stands on the lowest ground under the footprint, sunk a little so a slope shows no gap under the plinth.
	const float GroundM = Draw.Spec.BaseM - ContentionBuildingModel::GroundSinkM;
	UStaticMeshComponent* Component = NewObject<UStaticMeshComponent>(this,
		MakeUniqueObjectName(this, UStaticMeshComponent::StaticClass(), *FString::Printf(TEXT("BuildingModel_%s_s%d"), *Draw.Spec.Id, State))); // a redraw must not reuse the name of the component being destroyed
	Component->SetStaticMesh(Mesh);
	Component->SetCollisionEnabled(ECollisionEnabled::NoCollision); // presentation only: the sim decides cover and sight
	Component->SetupAttachment(RootComponent);
	Component->SetWorldTransform(ContentionBuildingModel::PlacementFor(Draw.Spec.Polygon, GroundM));
	Component->RegisterComponent();
	// Its look by building id (#862): the same in every state, since each state's model is a new component.
	if (const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>(); Sim && Sim->GetMap())
	{
		ContentionAppearance::SetPlacementData(*Component, UTF8_TO_TCHAR(Sim->GetMap()->id.c_str()), Draw.Spec.Id);
	}
	Draw.Model = Component;
	// Its storeys (#1228), from the same Window_ sockets garrisoned men stand at (#708): marks placed by the sim's 3.5 m storeys are
	// drawn on the model's own floors and windows. Heights over the ground the marks are drawn from (BaseM, GroundLiftCm over it).
	TArray<ContentionGarrisonWindows::FPane> Panes;
	GetBuildingModelPanes(Index, Panes);
	float EavesM = 0.f;
	for (const ContentionBuildingParts::FPart& Part : Draw.Massing.Parts)
	{
		EavesM = FMath::Max(EavesM, Part.EavesM);
	}
	Draw.Storeys = ContentionModelStoreys::FromPanes(Panes, Draw.Spec.BaseM * CmPerMetre + ContentionMapMesh::GroundLiftCm, Draw.Spec.StoreyM,
		EavesM - ContentionBuildingModel::GroundSinkM - ContentionMapMesh::GroundLiftCm / CmPerMetre);
	FString Bands;
	for (const ContentionModelStoreys::FStorey& S : Draw.Storeys.Storeys)
	{
		Bands += FString::Printf(TEXT(" [%.2f %.2f-%.2f %.2f]"), S.FloorM, S.SillM, S.HeadM, S.CeilingM);
	}
	UE_LOG(LogContention, Display, TEXT("Map view: building %s model storeys (state %d, %d panes) [floor sill-head ceiling]:%s"), *Draw.Spec.Id, State,
		Panes.Num(), Draw.Storeys.IsEmpty() ? TEXT(" none (marks keep the sim's storeys)") : *Bands);
	return true;
}

int32 AContentionMapView::GetBuildingStateDrawn(int32 Index) const
{
	return BuildingDraws.IsValidIndex(Index) ? BuildingDraws[Index].Drawn : -1;
}

void AContentionMapView::DrawBuilding(int32 Index, int32 State)
{
	FBuildingDraw& Draw = BuildingDraws[Index];
	State = FMath::Clamp(State, ContentionBuildingMesh::StateIntact, ContentionBuildingMesh::StateRuined);
	if (UProceduralMeshComponent* Old = BuildingMeshes[Index])
	{
		DressingMeshes.Remove(Old);
		Old->DestroyComponent();
		BuildingMeshes[Index] = nullptr;
	}
	Draw.Drawn = State;
	Draw.DrawnHalf = FallenHalfOf(Index);
	Draw.bCharred = false; // every part below is drawn anew
	Draw.bStreak = false;
	Draw.Frames.Reset();
	++Draw.Serial;
	if (UStaticMeshComponent* OldModel = Draw.Model.Get())
	{
		OldModel->DestroyComponent();
	}
	Draw.Model.Reset();
	Draw.Storeys = {};
	const simcore::DataTables& Data = *GetWorld()->GetSubsystem<UContentionSimSubsystem>()->GetData();
	ContentionBuildingMesh::FBuildingSpec& Spec = Draw.Spec;
	Spec.State = State;
	Spec.FloorsKept = Spec.Floors;
	if (Data.combat && Data.combat->buildingDamage.enabled())
	{
		const simcore::BuildingStateRule& Rule = Data.combat->buildingDamage.state(State);
		Spec.FloorsKept = ContentionBuildingMesh::FloorsKept(Spec.Floors, Rule.floorsLost, Rule.floorsCap);
	}
	checkSlow(Spec.State == State); // set above: PlanRuin and DrawRuinKit read Spec.State
	Spec.bNoSoot = Draw.bFireSoot; // #1105: Codex's soot instead of the panels and the kit's soot decals (not on a model, below)
	FaceStatesFor(Index, State, Spec.FaceState);
	LogFaces(Index, State);
	ClearRuinKit(Index);
	ClearSections(Index);
	if (bDressed)
	{
		// The ruin kit (#633) draws states 2 to 4 (and decals and debris on 1); when its meshes are not imported the
		// procedural ruin is drawn as before.
		Spec.bKitRuin = false;
		Spec.KitBodyM = 0.f;
		const ContentionRuinKit::EFamily Family = ContentionRuinKit::FamilyFor(
			ContentionBuildingMesh::LookWallSurface(Spec));
		const bool bUseKit = CVarRuinKit.GetValueOnGameThread() != 0;
		if (bUseKit && State >= ContentionBuildingMesh::StateLight
			&& RuinMesh(ContentionRuinKit::WallId(Family, 4, 1, TEXT("crest"), 'a')))
		{
			Spec.bKitRuin = true;
			Spec.KitBodyM = State >= ContentionBuildingMesh::StateStructural ? ContentionRuinKit::PlanRuin(Spec, Family).BodyM : 0.f;
		}
		// The run-20 model (#683) is the building at state 0, and at state 1 (light damage: the kit's soot and debris on its
		// walls, no torn shell) when the kit is imported. States 2 to 4 are drawn by the procedural shell and the ruin kit; the
		// model has no torn variant. A holed face keeps the model (the sections draw its holes on it, #616); a face torn down falls back
		// to the shell.
		const bool bModelState = ContentionBuildingModel::IntactModelDraws(State, Spec.bKitRuin, Spec.FaceState);
		const bool bModels = CVarBuildingModels.GetValueOnGameThread() != 0;
		// An authored model of this very state (SM_<id>_s<N>, #760) wins over the shell and the ruin kit, at the same pivot; the
		// face-by-face damage of a standing building is the shell's, so it does not apply to a model that is the whole state.
		// At state 3 the model with the sim's fallen half down comes first (SM_<model>_s3_low / _high, #616, destruction.md 8.3), then
		// the plain state model.
		if (bModels && State > ContentionBuildingMesh::StateIntact)
		{
			const uint8 Half = State == ContentionBuildingMesh::StatePartial && CVarHalfModels.GetValueOnGameThread() != 0
				? Draw.DrawnHalf : ContentionBuildingModel::HalfNone;
			const bool bHalfModel = Half != ContentionBuildingModel::HalfNone && DrawBuildingModel(Index, State, Half);
			if (bHalfModel || DrawBuildingModel(Index, State))
			{
				UE_LOG(LogContention, Display, TEXT("Map view: building %s (%s, %d floors, state %d): authored model %s"), *Spec.Id, *Spec.Look,
					Spec.Floors, State, *FPaths::GetBaseFilename(ContentionBuildingModel::MeshPath(ModelIdOf(Spec.Id), State, bHalfModel ? Half : ContentionBuildingModel::HalfNone)));
				LogBodyTriangles(Index, bHalfModel ? TEXT("half-down model") : TEXT("state model"));
				DrawSections(Index);
				return;
			}
		}
		if (bModelState && bModels && DrawBuildingModel(Index, ContentionBuildingMesh::StateIntact))
		{
			// A model keeps its kit soot. Codex's panes stand in its Window_ sockets (#1231), but a socket is the glass alone: the pane
			// has no wall margin round it for its soot deposit (HEARTH.md "Solid procedural window panels"), and M_Streak is on kit walls.
			Spec.bNoSoot = false;
			if (State == ContentionBuildingMesh::StateLight)
			{
				DrawRuinKit(Index, {}); // decals and debris only: the model has no roof holes
			}
			UE_LOG(LogContention, Display, TEXT("Map view: building %s (%s, %d floors, state %d): run-20 model"), *Spec.Id, *Spec.Look, Spec.Floors, State);
			DrawSections(Index);
			return;
		}
		ContentionBuildingMesh::FBuildingResult Built;
		if (!ContentionBuildingMesh::BuildBuilding(Spec, Built))
		{
			UE_LOG(LogContention, Warning, TEXT("Map view: building %s has no area; not drawn"), *Spec.Id);
			return;
		}
		BuildingMeshes[Index] = NewSurfaceMesh(*FString::Printf(TEXT("Building_%s_s%d"), *Spec.Id, State), Built.Surfaces,
			Built.WallSurface, Built.WallTint);
		Draw.Frames = MoveTemp(Built.Frames);
		const bool bKit = Spec.bKitRuin && DrawRuinKit(Index, Built.RoofHoles);
		UE_LOG(LogContention, Display, TEXT("Map view: building %s (%s, %d floors, state %d): %d windows, %d entrances, %d rubble, top %.1f m%s"),
			*Spec.Id, *Spec.Look, Spec.Floors, State, Built.Windows, Built.Entrances, Built.RubblePieces, Built.RidgeM,
			bKit ? TEXT(", ruin kit") : TEXT(""));
		LogBodyTriangles(Index, bKit ? TEXT("shell and ruin kit") : TEXT("shell"));
		DrawSections(Index); // the war's marks on the walls that still stand in this state (#616)
		return;
	}
	// The grey box (#297): the block, a floor shorter in state 2, one storey in state 3 (the half that falls is not
	// shown), and a low slab of rubble over the footprint when ruined; darker with each state.
	const float Storey = Spec.StoreyM;
	float HeightM = Spec.HeightM;
	if (State == ContentionBuildingMesh::StateStructural)
	{
		HeightM = FMath::Min(HeightM, FMath::Max(1, Spec.FloorsKept) * Storey);
	}
	else if (State == ContentionBuildingMesh::StatePartial)
	{
		HeightM = FMath::Min(HeightM, Storey);
	}
	else if (State == ContentionBuildingMesh::StateRuined)
	{
		HeightM = 0.8f;
	}
	const float BaseCm = Spec.BaseM * CmPerMetre;
	ContentionMapMesh::FSection Mesh;
	if (!ContentionMapMesh::AddPrism(Mesh, Spec.Polygon, BaseCm, BaseCm + HeightM * CmPerMetre + ContentionMapMesh::GroundLiftCm))
	{
		UE_LOG(LogContention, Warning, TEXT("Map view: building %s has no area; not drawn"), *Spec.Id);
		return;
	}
	UProceduralMeshComponent* Component = NewObject<UProceduralMeshComponent>(this, *FString::Printf(TEXT("Building_%s_s%d"), *Spec.Id, State));
	Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Component->SetupAttachment(RootComponent);
	Component->CreateMeshSection(0, Mesh.Vertices, Mesh.Triangles, Mesh.Normals, {}, {}, {}, false);
	Component->SetMaterial(0, Tinted(ContentionMapMesh::BuildingColour(TCHAR_TO_UTF8(*Draw.Kind)) * (1.f - 0.18f * State)));
	Component->RegisterComponent();
	BuildingMeshes[Index] = Component;
}

void AContentionMapView::ClearRuinKit(int32 Index)
{
	for (TWeakObjectPtr<UActorComponent>& Part : BuildingDraws[Index].KitParts)
	{
		if (UActorComponent* C = Part.Get())
		{
			C->DestroyComponent();
		}
	}
	BuildingDraws[Index].KitParts.Reset();
}

UStaticMesh* AContentionMapView::RuinMesh(const FString& Id)
{
	if (const TObjectPtr<UStaticMesh>* Found = RuinMeshes.Find(Id))
	{
		return *Found;
	}
	if (RuinMeshesTried.Contains(Id))
	{
		return nullptr;
	}
	const FString Path = FString::Printf(TEXT("/Game/Environment/Ruins/Pieces/%s/%s/StaticMeshes/SM_%s.SM_%s"), *Id, *Id, *Id, *Id); // where the glTF importer puts it
	UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Mesh)
	{
		RuinMeshesTried.Add(Id);
		return nullptr;
	}
	RuinMeshes.Add(Id, Mesh);
	return Mesh;
}

UMaterialInterface* AContentionMapView::RuinDecalMaterial(FName Id)
{
	if (const TObjectPtr<UMaterialInterface>* Found = RuinDecals.Find(Id))
	{
		return *Found;
	}
	if (RuinDecalsTried.Contains(Id))
	{
		return nullptr;
	}
	const FString Path = FString::Printf(TEXT("/Game/Environment/Ruins/Decals/M_RuinDecal_%s.M_RuinDecal_%s"), *Id.ToString(), *Id.ToString());
	UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!M)
	{
		RuinDecalsTried.Add(Id);
		return nullptr;
	}
	RuinDecals.Add(Id, M);
	return M;
}

void AContentionMapView::FaceStatesFor(int32 Index, int32 State, TArray<uint8>& Out) const
{
	Out.Reset();
	const UContentionSimSubsystem* Sim = SimSubsystem();
	const simcore::World* SimWorld = Sim ? Sim->GetSim() : nullptr;
	if (!SimWorld || ForcedStates.Contains(Index) || static_cast<uint32>(Index) >= SimWorld->buildingCount())
	{
		return;
	}
	const uint32 B = static_cast<uint32>(Index);
	const simcore::BuildingInfo& Info = SimWorld->buildingInfo(B);
	const int32 Faces = static_cast<int32>(SimWorld->buildingFaceCount(B));
	if (Faces == 0 || Faces != BuildingDraws[Index].Spec.Polygon.Num() || Info.faceHalf.size() != static_cast<size_t>(Faces))
	{
		return;
	}
	const uint8 Fallen = SimWorld->buildingFallenHalf(B);
	const simcore::DataTables& Data = *Sim->GetData();
	const int32 HoledState = Data.combat ? Data.combat->destruction.holedState : 0;
	bool bAny = false;
	for (int32 F = 0; F < Faces; ++F)
	{
		int32 S = State;
		if (State >= ContentionBuildingMesh::StatePartial && Fallen != simcore::kHalfNeither && Info.faceHalf[F] == Fallen)
		{
			S = ContentionBuildingMesh::StateRuined;
		}
		if (SimWorld->buildingFaceHoled(B, static_cast<uint32>(F)))
		{
			S = FMath::Max(S, HoledState);
		}
		S = FMath::Clamp(S, ContentionBuildingMesh::StateIntact, ContentionBuildingMesh::StateRuined);
		bAny = bAny || S != State;
		Out.Add(static_cast<uint8>(S));
	}
	if (!bAny && Fallen == simcore::kHalfNeither)
	{
		Out.Reset();
	}
}

void AContentionMapView::LogBodyTriangles(int32 Index, const TCHAR* DrawnBy) const
{
	if (!BuildingDraws.IsValidIndex(Index) || !BuildingMeshes.IsValidIndex(Index)
		|| BuildingDraws[Index].Drawn != ContentionBuildingMesh::StatePartial)
	{
		return; // #1226 compares the half-down models with their fallback: state 3 only, so the log stays quiet
	}
	const FBuildingDraw& Draw = BuildingDraws[Index];
	static const TCHAR* const Halves[] = {TEXT("none"), TEXT("low"), TEXT("high")};
	UE_LOG(LogContention, Display, TEXT("Map view: building %s state 3 (fallen half %s): %d triangles, %s"), *Draw.Spec.Id,
		Halves[FMath::Min<int32>(Draw.DrawnHalf, 2)], BodyTriangles(BuildingMeshes[Index].Get(), Draw.Model.Get(), Draw.KitParts), DrawnBy);
}

uint8 AContentionMapView::FallenHalfOf(int32 Index) const
{
	static_assert(ContentionBuildingModel::HalfLow == simcore::kHalfLow && ContentionBuildingModel::HalfHigh == simcore::kHalfHigh
		&& ContentionBuildingModel::HalfNone == simcore::kHalfNeither, "the model halves are the sim's");
	const UContentionSimSubsystem* Sim = SimSubsystem();
	const simcore::World* SimWorld = Sim ? Sim->GetSim() : nullptr;
	if (ForcedStates.Contains(Index))
	{
		return ForcedHalves.FindRef(Index, ContentionBuildingModel::HalfNone); // look-dev: the half given with the state, if any
	}
	if (!SimWorld || Index < 0 || static_cast<uint32>(Index) >= SimWorld->buildingCount())
	{
		return ContentionBuildingModel::HalfNone;
	}
	const uint8 Half = SimWorld->buildingFallenHalf(static_cast<uint32>(Index));
	return Half == simcore::kHalfLow || Half == simcore::kHalfHigh ? Half : ContentionBuildingModel::HalfNone;
}

void AContentionMapView::LogFaces(int32 Index, int32 State) const
{
	const UContentionSimSubsystem* Sim = SimSubsystem();
	const simcore::World* SimWorld = Sim ? Sim->GetSim() : nullptr;
	const TArray<uint8>& Faces = BuildingDraws[Index].Spec.FaceState;
	if (!SimWorld || Faces.IsEmpty() || static_cast<uint32>(Index) >= SimWorld->buildingCount())
	{
		return;
	}
	const uint32 B = static_cast<uint32>(Index);
	int32 Holed = 0;
	FString States;
	for (int32 F = 0; F < Faces.Num(); ++F)
	{
		Holed += SimWorld->buildingFaceHoled(B, static_cast<uint32>(F)) ? 1 : 0;
		States.AppendInt(Faces[F]);
	}
	static const TCHAR* const Halves[] = {TEXT("none"), TEXT("low"), TEXT("high")};
	const uint8 Fallen = SimWorld->buildingFallenHalf(B);
	UE_LOG(LogContention, Display, TEXT("Map view: building %s faces (state %d, tick %u): %d holed, fallen half %s, face states %s"),
		*BuildingDraws[Index].Spec.Id, State, SimWorld->tick(), Holed, Fallen < UE_ARRAY_COUNT(Halves) ? Halves[Fallen] : TEXT("?"), *States);
}

bool AContentionMapView::DrawRuinKit(int32 Index, const TArray<ContentionBuildingMesh::FRoofHole>& RoofHoles)
{
	FBuildingDraw& Draw = BuildingDraws[Index];
	const ContentionBuildingMesh::FBuildingSpec& Spec = Draw.Spec;
	const ContentionRuinKit::EFamily Family = ContentionRuinKit::FamilyFor(ContentionBuildingMesh::LookWallSurface(Spec));
	ContentionRuinKit::FRecordLook Record;
	const bool bRecord = RecordLookFor(Index, Record); // #713: heaps of its own materials, charred timbers when it burnt
	Draw.bKitCharred = bRecord && Record.bCharred;
	ContentionRuinKit::FPlan KitPlan = ContentionRuinKit::PlanRuin(Spec, Family, bRecord ? &Record : nullptr);
	// A burnt roof bay under each hole cut in the roof (light damage): the bay's charred timbers show through, tilted to the roof's
	// pitch (a piece's +y runs uphill, its roll raises +y) and sunk a little below the plane; 4 m bay scaled to the hole.
	for (const ContentionBuildingMesh::FRoofHole& H : RoofHoles)
	{
		ContentionRuinKit::FPiece& P = KitPlan.Pieces.AddDefaulted_GetRef();
		P.Id = ContentionRuinKit::NamedId(Family, TEXT("roof_burnt"));
		P.AtM = H.CentreM;
		P.ZM = H.ZM - 0.25f;
		P.YawRad = H.UphillYawRad;
		P.PitchRad = H.PitchRad;
		P.Scale = FVector(H.SizeM.X / 4.f * 1.15f, H.SizeM.Y / 4.f * 1.15f, 0.7f);
		++KitPlan.Roofs;
	}
	if (KitPlan.Pieces.IsEmpty() && KitPlan.Decals.IsEmpty())
	{
		return false;
	}
	const float BaseCm = Spec.BaseM * CmPerMetre + ContentionMapMesh::GroundLiftCm;
	// One instanced component per piece id (and heap material, #713): a wall of eight 4 m segments is one draw call.
	TMap<FString, TArray<FTransform>> ById;
	TMap<FString, TPair<FString, FName>> GroupPiece; // group key -> piece id and heap material
	for (const ContentionRuinKit::FPiece& P : KitPlan.Pieces)
	{
		// Pieces standing on the ground (wall feet, mounds) follow the drawn ground; a piece up on a wall or a roof
		// bay sits on the building's base.
		const bool bOnGround = P.ZM < 0.05f && !P.Id.Contains(TEXT("_wall_")) && !P.Id.Contains(TEXT("_corner_"))
			&& !P.Id.Contains(TEXT("_breach_"));
		const float Z = bOnGround ? DrawnGroundM(P.AtM.X, P.AtM.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm + P.ZM * CmPerMetre
								  : BaseCm + P.ZM * CmPerMetre - (P.ZM < 0.05f ? 8.f : 0.f);
		// The kit's frame is the sim's (x east, y north): imported, the interior of a wall is +Y of the sim = -Y of the
		// world, so a sim yaw is the world yaw turned the other way (ContentionCoords).
		const FString Key = P.Material.IsNone() ? P.Id : FString::Printf(TEXT("%s|%s"), *P.Id, *P.Material.ToString());
		GroupPiece.FindOrAdd(Key, TPair<FString, FName>(P.Id, P.Material));
		ById.FindOrAdd(Key).Emplace(FRotator(0.f, -FMath::RadiansToDegrees(P.YawRad), FMath::RadiansToDegrees(P.PitchRad)), ContentionCoords::ToWorld(P.AtM, Z), P.Scale);
	}
	ById.KeySort([](const FString& A, const FString& B) { return A < B; });
	int32 Missing = 0, Tinted = 0;
	for (TPair<FString, TArray<FTransform>>& Group : ById)
	{
		const TPair<FString, FName>& Piece = GroupPiece[Group.Key];
		UStaticMesh* Mesh = RuinMesh(Piece.Key);
		if (!Mesh)
		{
			++Missing;
			continue;
		}
		UInstancedStaticMeshComponent* Ism = NewObject<UInstancedStaticMeshComponent>(this);
		Ism->SetStaticMesh(Mesh);
		if (!Piece.Value.IsNone())
		{
			// #713: the heap's solid slot in its material's tint (the dust skirt keeps the kit's).
			ContentionConstruction::FLook Look;
			const FString Id = Piece.Value.ToString();
			const ContentionRuinKit::EFamily HeapFamily = ContentionConstruction::LookOf(Id, Look) ? Look.Family : Family;
			if (UMaterialInterface* Rubble = RubbleMaterial(HeapFamily, Piece.Value))
			{
				const FString Solid = FString::Printf(TEXT("M_Ruin_%s"), ContentionRuinKit::FamilyName(HeapFamily));
				for (int32 Slot = 0; Slot < Mesh->GetStaticMaterials().Num(); ++Slot)
				{
					const UMaterialInterface* Own = Mesh->GetMaterial(Slot);
					if (Own && Own->GetName() == Solid)
					{
						Ism->SetMaterial(Slot, Rubble);
						++Tinted;
					}
				}
			}
		}
		Ism->SetCollisionEnabled(ECollisionEnabled::NoCollision); // presentation only: the sim decides cover and sight
		Ism->SetupAttachment(RootComponent);
		Ism->RegisterComponent();
		Ism->AddInstances(Group.Value, false);
		Draw.KitParts.Add(Ism);
	}
	int32 DecalsOffModel = 0, DecalsOnStoreys = 0;
	for (const ContentionRuinKit::FDecal& D : KitPlan.Decals)
	{
		UMaterialInterface* Material = RuinDecalMaterial(D.Id);
		if (!Material)
		{
			continue;
		}
		const float GroundCm = DrawnGroundM(D.AtM.X, D.AtM.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
		const FVector2f U(FMath::Cos(D.YawRad), FMath::Sin(D.YawRad));
		// Sizes are the manifest's (width, height, depth) in metres; the extent is half of each.
		static const TMap<FName, FVector> SizeM = {{TEXT("soot_plume"), {1.9, 2.6, 0.5}}, {TEXT("scorch_ground"), {3.8, 3.0, 0.5}},
			{TEXT("dust_layer"), {4.2, 3.0, 0.5}}, {TEXT("shell_pocks_small"), {1.35, 0.95, 0.5}},
			{TEXT("shell_pocks_blast"), {2.4, 1.85, 0.5}}};
		const FVector* Size = SizeM.Find(D.Id);
		const FVector Extent = (Size ? *Size : FVector(1, 1, 0.5)) * 0.5 * CmPerMetre;
		float ZM = D.ZM;
		if (D.bWall && Draw.Model.IsValid())
		{
			// #1199: the plan follows the sim's storeys; the model's wall may stop lower (a 3 m wing under a 9 m prism). A mark centred
			// over the wall's top there has no wall to sit on (projected onto the roof it smears into a dark slab); one that only
			// reaches past the top is lowered under it.
			const float HalfM = static_cast<float>(Extent.Y) * D.Scale / CmPerMetre;
			// #1228: on the model's storey (the soot over a window stays over the model's window). When the model has no storeys (no
			// Window_ sockets) or not this one, the plan's sim height stands, under the wall top as below.
			float OnModelM = 0.f;
			const bool bOnStorey = ContentionModelStoreys::MapSimHeight(Draw.Storeys, D.ZM, Spec.StoreyM, OnModelM);
			ZM = bOnStorey ? OnModelM : ZM;
			float TopM = 0.f;
			if (!ModelWallTopAt(static_cast<uint32>(Index), D.AtM, FVector2f(-U.Y, U.X), TopM) || ZM >= TopM)
			{
				++DecalsOffModel;
				continue;
			}
			ZM = FMath::Min(ZM, TopM - HalfM);
			DecalsOnStoreys += bOnStorey ? 1 : 0;
		}
		UDecalComponent* Decal = NewObject<UDecalComponent>(this);
		UMaterialInstanceDynamic* Instance = UMaterialInstanceDynamic::Create(Material, Decal); // owned by the decal: collected with it
		Instance->SetScalarParameterValue(TEXT("Opacity"), D.Opacity);
		Decal->SetDecalMaterial(Instance);
		Decal->DecalSize = FVector(Extent.Z, Extent.X * D.Scale, Extent.Y * D.Scale);
		FRotator Rot;
		FVector At;
		if (D.bWall)
		{
			// Projects into the wall: the decal's X is the wall's inward direction, Z up, in world space (sim y flips).
			const FVector2f In(-U.Y, U.X);
			Rot = FRotationMatrix::MakeFromXZ(FVector(In.X, -In.Y, 0.f), FVector::UpVector).Rotator();
			At = ContentionCoords::ToWorld(D.AtM, BaseCm + ZM * CmPerMetre);
		}
		else
		{
			Rot = FRotationMatrix::MakeFromXZ(FVector(0, 0, -1), FVector(U.X, -U.Y, 0.f)).Rotator();
			At = ContentionCoords::ToWorld(D.AtM, GroundCm + 5.f);
		}
		Decal->SetWorldLocationAndRotation(At, Rot);
		Decal->SetFadeScreenSize(0.002f);
		Decal->SetupAttachment(RootComponent);
		Decal->RegisterComponent();
		Draw.KitParts.Add(Decal);
	}
	if (Missing > 0)
	{
		UE_LOG(LogContention, Warning, TEXT("Map view: building %s state %d: %d ruin kit pieces missing (run tools/unreal/setup_ruins.py)"),
			*Spec.Id, Spec.State, Missing);
	}
	UE_LOG(LogContention, Display, TEXT("Map view: building %s ruin kit: %d pieces in %d groups, %d decals (%d off the model, %d on its storeys), %d walls, %d breaches, %d mounds, %d roofs, body %.1f m%s"),
		*Spec.Id, KitPlan.Pieces.Num(), ById.Num(), KitPlan.Decals.Num(), DecalsOffModel, DecalsOnStoreys, KitPlan.Walls, KitPlan.Breaches, KitPlan.Mounds, KitPlan.Roofs,
		KitPlan.BodyM, bRecord ? *FString::Printf(TEXT(", %d heap slots tinted, timbers %s"), Tinted, Record.bCharred ? TEXT("charred") : TEXT("unburnt")) : TEXT(""));
	return true;
}

const UContentionSimSubsystem* AContentionMapView::SimSubsystem() const
{
	if (!CachedSim.IsValid())
	{
		CachedSim = GetWorld() ? GetWorld()->GetSubsystem<UContentionSimSubsystem>() : nullptr;
	}
	return CachedSim.Get();
}

void AContentionMapView::SyncBuildings()
{
	const UContentionSimSubsystem* Sim = SimSubsystem();
	const simcore::World* SimWorld = Sim ? Sim->GetSim() : nullptr;
	if (!SimWorld)
	{
		return;
	}
	const int32 ModelsNow = CVarBuildingModels.GetValueOnGameThread();
	const bool bModelsChanged = ModelsNow != BuildingModelsSeen; // look-dev switch (before and after shots)
	BuildingModelsSeen = ModelsNow;
	const int32 HalvesNow = CVarHalfModels.GetValueOnGameThread();
	const bool bHalvesChanged = HalvesNow != HalfModelsSeen; // A/B switch: the buildings at state 3 are drawn again
	HalfModelsSeen = HalvesNow;
	const int32 BurntNow = CVarBurntRuin.GetValueOnGameThread();
	const bool bBurntChanged = BurntNow != BurntRuinSeen; // A/B switch: the charred buildings are drawn and charred again
	BurntRuinSeen = BurntNow;
	for (int32 I = 0; I < BuildingDraws.Num(); ++I)
	{
		if (BuildingDraws[I].Spec.Polygon.Num() < 3)
		{
			continue;
		}
		if (static_cast<uint32>(I) >= SimWorld->buildingCount())
		{
			break;
		}
		const int32* Forced = ForcedStates.Find(I);
		const int32 State = Forced ? *Forced : SimWorld->buildingState(static_cast<uint32>(I));
		FaceStatesFor(I, State, FaceScratch);
		// #1105: a building that catches (or with Contention.Hearth switched) is drawn again without the old soot, or with it back.
		const bool bFireSoot = SimWorld->buildingFireStage(static_cast<uint32>(I)) != ContentionBuildingFire::StageNone && HearthSootOn();
		const bool bSootChanged = bFireSoot != BuildingDraws[I].bFireSoot;
		BuildingDraws[I].bFireSoot = bFireSoot;
		if (State != BuildingDraws[I].Drawn && State > ContentionBuildingMesh::StateIntact && !ConstructionLogged.Contains(I))
		{
			// #713: the construction a building is drawn by, named once, when it first changes state.
			ConstructionLogged.Add(I);
			const ContentionConstruction::FConstruction* Con = Constructions.Building(BuildingDraws[I].Spec.Id);
			ContentionRuinKit::FRecordLook Look;
			RecordLookFor(I, Look);
			FString Mix;
			for (const ContentionRuinKit::FMound& M : Look.Mix)
			{
				Mix += FString::Printf(TEXT("%s%s %.0f%%"), Mix.IsEmpty() ? TEXT("") : TEXT(", "), *M.Material.ToString(), M.Share * 100.f);
			}
			const TArray<FString> DustIds = Con ? ContentionConstruction::DustOrder(Constructions.Records, *Con) : TArray<FString>();
			UE_LOG(LogContention, Display, TEXT("Map view: building %s construction (state %d, tick %u): %s; rubble %s; dust %s; timber roof or floor %s"),
				*BuildingDraws[I].Spec.Id, State, SimWorld->tick(), Con ? *ContentionConstruction::Describe(*Con) : TEXT("none (drawn as before)"),
				Mix.IsEmpty() ? TEXT("-") : *Mix, DustIds.IsEmpty() ? TEXT("-") : *FString::Join(DustIds, TEXT(" then ")),
				Con && ContentionConstruction::TimberRoofOrFloor(Constructions.Records, *Con) ? TEXT("yes") : TEXT("no"));
		}
		if (State != BuildingDraws[I].Drawn || bModelsChanged || FaceScratch != BuildingDraws[I].Spec.FaceState
			|| (bBurntChanged && BuildingDraws[I].bCharred) || bSootChanged
			|| (State == ContentionBuildingMesh::StatePartial && (bHalvesChanged || FallenHalfOf(I) != BuildingDraws[I].DrawnHalf)))
		{
			const bool bRoofWas = ContentionSections::RoofStanding(BuildingDraws[I].Drawn, false);
			const bool bModelWas = DrawnByModel(static_cast<uint32>(I));
			DrawBuilding(I, State);
			if (bRoofWas != ContentionSections::RoofStanding(BuildingDraws[I].Drawn, false) || bModelWas != DrawnByModel(static_cast<uint32>(I)))
			{
				// The drawn roof came or went (state 2 has none, #616), or the model and the shell swapped (their roofs differ, #1199): the
				// section pieces are read again, so the roof markers and wall openings follow what is drawn.
				SectionLedger.MarkStale(static_cast<uint32>(I));
			}
		}
		// The burnt look from fire stage 3 (building-fire.md 8, #1035); a fire that is gone (a new battle, a load) draws it fresh.
		const bool bBurnt = ContentionBuildingFire::RoofGone(SimWorld->buildingFireStage(static_cast<uint32>(I)));
		if (bBurnt && !BuildingDraws[I].bCharred && !BuildingDraws[I].KitParts.IsEmpty())
		{
			// #713 (construction.md 8.2): the kit drawn before the fire fell in has unburnt roof bays; a timber roof or floor that burnt
			// falls as charred timber, so the kit is planned again first.
			ContentionRuinKit::FRecordLook Look;
			if (RecordLookFor(I, Look) && Look.bCharred != BuildingDraws[I].bKitCharred)
			{
				DrawBuilding(I, State);
			}
		}
		if (bBurnt && !BuildingDraws[I].bCharred)
		{
			int32 Burnt = 0;
			const int32 Slots = CharBuilding(I, Burnt);
			UE_LOG(LogContention, Display, TEXT("Map view: building %s burnt (fire stage %d): %d material slots charred, %d on burnt ruin materials"),
				*BuildingDraws[I].Spec.Id, SimWorld->buildingFireStage(static_cast<uint32>(I)), Slots, Burnt);
		}
		else if (!bBurnt && BuildingDraws[I].bCharred)
		{
			DrawBuilding(I, State);
		}
	}
}

int32 AContentionMapView::CharBuilding(int32 Index, int32& OutBurnt)
{
	OutBurnt = 0;
	if (!BuildingDraws.IsValidIndex(Index))
	{
		return 0;
	}
	SetKitStreak(Index, false); // the kit's own materials back first: they decide the burnt ones (#1105)
	FBuildingDraw& Draw = BuildingDraws[Index];
	Draw.bCharred = true;
	TArray<UMeshComponent*> Parts;
	if (BuildingMeshes.IsValidIndex(Index) && BuildingMeshes[Index])
	{
		Parts.Add(BuildingMeshes[Index]);
	}
	if (UStaticMeshComponent* Model = Draw.Model.Get())
	{
		Parts.Add(Model);
	}
	for (const TArray<TWeakObjectPtr<UActorComponent>>* List : {&Draw.KitParts, &Draw.SectionParts})
	{
		for (const TWeakObjectPtr<UActorComponent>& Part : *List)
		{
			if (UMeshComponent* Mesh = Cast<UMeshComponent>(Part.Get()))
			{
				Parts.Add(Mesh);
			}
		}
	}
	const ContentionBuildingFire::FLook Look;
	const FLinearColor Char = Look.CharTint;
	UMaterialInterface* Flat = nullptr; // one flat char material for every untinted slot of this building, made when first needed
	int32 Charred = 0;
	const bool bBurntKit = CVarBurntRuin.GetValueOnGameThread() != 0;
	for (UMeshComponent* Mesh : Parts)
	{
		for (int32 Slot = 0; Slot < Mesh->GetNumMaterials(); ++Slot)
		{
			UMaterialInterface* Material = Mesh->GetMaterial(Slot);
			if (!Material)
			{
				continue;
			}
			// A tinted heap (#713) burns as the kit material it stands for.
			if (const TObjectPtr<UMaterialInterface>* Original = RubbleOriginals.Find(Material))
			{
				Material = *Original;
			}
			// A ruin kit slot: Codex's burnt material first (#1073), before the tint and the flat fallback.
			if (UMaterialInterface* Burnt = bBurntKit ? BurntRuinMaterial(Material, Mesh) : nullptr)
			{
				Mesh->SetMaterial(Slot, Burnt);
				++Charred;
				++OutBurnt;
				continue;
			}
			// M_Surface's and the models' "Tint", the grey box's "Color" (BasicShapeMaterial): the first the material has.
			bool bTinted = false;
			for (const TCHAR* Name : {TEXT("Tint"), TEXT("Color")})
			{
				FLinearColor Base;
				if (Material->GetVectorParameterValue(FHashedMaterialParameterInfo(Name), Base))
				{
					UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Material, this);
					Mid->SetVectorParameterValue(Name, FLinearColor(Base.R * Char.R, Base.G * Char.G, Base.B * Char.B, Base.A));
					Mesh->SetMaterial(Slot, Mid);
					bTinted = true;
					break;
				}
			}
			// No tint to scale (the ruin kit's M_Ruin_* wire their textures straight in) and no burnt material: flat char.
			if (!bTinted && ShapeMaterial)
			{
				if (!Flat)
				{
					Flat = Tinted(Look.CharColour);
				}
				Mesh->SetMaterial(Slot, Flat);
				bTinted = true;
			}
			Charred += bTinted ? 1 : 0;
		}
	}
	return Charred;
}

UMaterialInterface* AContentionMapView::BurntRuinMaterial(UMaterialInterface* Original, const UMeshComponent* Mesh)
{
	const FString Path = ContentionRuinFire::BurntMaterialPath(Original->GetName());
	if (Path.IsEmpty() || BurntRuinMissing.Contains(Path))
	{
		return nullptr;
	}
	// The piece's tile: an instanced kit group is one mesh (SM_<piece id>); anything without a record reads tile 0.
	const UStaticMeshComponent* Static = Cast<UStaticMeshComponent>(Mesh);
	const UStaticMesh* PieceMesh = Static ? Static->GetStaticMesh() : nullptr;
	const int32 Tile = PieceMesh ? ContentionRuinFire::TileOf(ContentionRuinFire::PieceIdOfMesh(PieceMesh->GetName())) : 0;
	// Keyed by the original material it replaces (its path decides the burnt parent and the residue's opacity) and the tile.
	const FString Key = FString::Printf(TEXT("%s#%d"), *Original->GetPathName(), Tile);
	if (const TObjectPtr<UMaterialInstanceDynamic>* Found = BurntRuinMaterials.Find(Key))
	{
		return *Found;
	}
	UMaterialInterface* Parent = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Parent)
	{
		BurntRuinMissing.Add(Path);
		UE_LOG(LogContention, Warning, TEXT("Map view: %s is not imported (run tools/unreal/setup_ruin_fire.py): flat char instead"), *Path);
		return nullptr;
	}
	UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Parent, this);
	Mid->SetScalarParameterValue(ContentionRuinFire::TileParameter, static_cast<float>(Tile));
	float Opacity = 0.f;
	if (Original->GetScalarParameterValue(FHashedMaterialParameterInfo(ContentionRuinFire::DustOpacityParameter), Opacity))
	{
		Mid->SetScalarParameterValue(ContentionRuinFire::DustOpacityParameter, Opacity); // the residue as faint as the kit drew it
	}
	BurntRuinMaterials.Add(Key, Mid);
	return Mid;
}

int32 AContentionMapView::GetBuildingDrawSerial(int32 Index) const
{
	return BuildingDraws.IsValidIndex(Index) ? BuildingDraws[Index].Serial : -1;
}

uint8 AContentionMapView::GetBuildingFallenHalfDrawn(int32 Index) const
{
	return BuildingDraws.IsValidIndex(Index) && BuildingDraws[Index].Drawn == ContentionBuildingMesh::StatePartial
		? BuildingDraws[Index].DrawnHalf
		: ContentionBuildingModel::HalfNone;
}

bool AContentionMapView::GetKitOpenings(int32 Index, TArray<ContentionRuinFire::FAnchor>& Out) const
{
	Out.Reset();
	if (!BuildingDraws.IsValidIndex(Index))
	{
		return false;
	}
	// The kit's instanced groups as drawn (DrawRuinKit adds them in sorted piece-id order, so the windows' ordinals are stable).
	TArray<ContentionRuinFire::FKitGroup> Groups;
	GetKitPieces(Index, Groups);
	return ContentionRuinFire::KitAnchors(Groups, Out);
}

void AContentionMapView::GetKitPieces(int32 Index, TArray<ContentionRuinFire::FKitGroup>& Out) const
{
	Out.Reset();
	TArray<UInstancedStaticMeshComponent*> Isms;
	KitGroups(Index, Isms);
	for (const UInstancedStaticMeshComponent* Ism : Isms)
	{
		ContentionRuinFire::FKitGroup& G = Out.AddDefaulted_GetRef();
		G.PieceId = FString(ContentionRuinFire::PieceIdOfMesh(Ism->GetStaticMesh()->GetName()));
		G.Instances.SetNum(Ism->GetInstanceCount());
		for (int32 I = 0; I < G.Instances.Num(); ++I)
		{
			Ism->GetInstanceTransform(I, G.Instances[I], true);
		}
	}
}

void AContentionMapView::KitGroups(int32 Index, TArray<UInstancedStaticMeshComponent*>& Out) const
{
	Out.Reset();
	if (!BuildingDraws.IsValidIndex(Index))
	{
		return;
	}
	for (const TWeakObjectPtr<UActorComponent>& Part : BuildingDraws[Index].KitParts)
	{
		UInstancedStaticMeshComponent* Ism = Cast<UInstancedStaticMeshComponent>(Part.Get());
		if (Ism && Ism->GetStaticMesh())
		{
			Out.Add(Ism);
		}
	}
}

const TArray<ContentionBuildingMesh::FWindowFrame>* AContentionMapView::GetWindowFrames(int32 Index) const
{
	if (!BuildingDraws.IsValidIndex(Index) || !BuildingMeshes.IsValidIndex(Index) || !BuildingMeshes[Index] || BuildingDraws[Index].Model.IsValid())
	{
		return nullptr;
	}
	return &BuildingDraws[Index].Frames;
}

bool AContentionMapView::HearthSootOn()
{
	if (HearthPane < 0)
	{
		HearthPane = LoadObject<UMaterialInterface>(nullptr, ContentionHearth::PaneMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet) ? 1 : 0;
	}
	return HearthPane == 1 && ContentionHearth::Enabled();
}

int32 AContentionMapView::SetKitStreak(int32 Index, bool bOn)
{
	if (!BuildingDraws.IsValidIndex(Index))
	{
		return 0;
	}
	FBuildingDraw& Draw = BuildingDraws[Index];
	if (!bOn && !Draw.bStreak)
	{
		return 0;
	}
	TArray<UInstancedStaticMeshComponent*> Isms;
	KitGroups(Index, Isms);
	int32 Groups = 0;
	for (UInstancedStaticMeshComponent* Ism : Isms)
	{
		const UStaticMesh* Mesh = Ism->GetStaticMesh();
		const FString MeshName = Mesh->GetName(); // the view below points into it: it must outlive the view
		const FStringView Piece = ContentionRuinFire::PieceIdOfMesh(MeshName);
		const ContentionRuinFire::FPiece* Record = ContentionRuinFire::FindPiece(Piece);
		const int32 First = ContentionHearth::FirstTile(Piece);
		if (!Record || First <= 0 || Record->Openings.IsEmpty())
		{
			continue;
		}
		bool bAny = false;
		for (int32 Slot = 0; Slot < Mesh->GetStaticMaterials().Num(); ++Slot)
		{
			const UMaterialInterface* Own = Mesh->GetMaterial(Slot); // the kit's own (an override is ours)
			const FString Path = Own ? ContentionHearth::StreakMaterialPath(Own->GetName()) : FString();
			if (Path.IsEmpty())
			{
				continue; // the dust skirt and any other slot keep what they wear
			}
			if (!bOn)
			{
				Ism->SetMaterial(Slot, nullptr); // back to the mesh's own
				continue;
			}
			if (StreakMissing.Contains(Path))
			{
				continue;
			}
			const FString Key = FString::Printf(TEXT("%s#%.*s"), *Path, Piece.Len(), Piece.GetData());
			UMaterialInstanceDynamic* Mid = nullptr;
			if (const TObjectPtr<UMaterialInstanceDynamic>* Found = StreakMaterials.Find(Key))
			{
				Mid = *Found;
			}
			else if (UMaterialInterface* Parent = LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet))
			{
				Mid = UMaterialInstanceDynamic::Create(Parent, this);
				Mid->SetScalarParameterValue(ContentionHearth::FirstTileParameter, static_cast<float>(First));
				Mid->SetScalarParameterValue(ContentionHearth::WindowCountParameter, static_cast<float>(Record->Openings.Num()));
				StreakMaterials.Add(Key, Mid);
			}
			else
			{
				StreakMissing.Add(Path);
				UE_LOG(LogContention, Warning, TEXT("Map view: %s is not built (run tools/unreal/setup_hearth.py): the kit walls keep their soot"), *Path);
				continue;
			}
			if (Ism->NumCustomDataFloats != ContentionHearth::WallFloats)
			{
				Ism->SetNumCustomDataFloats(ContentionHearth::WallFloats); // every instance's ten floats zero: no deposit yet
			}
			Ism->SetMaterial(Slot, Mid);
			bAny = true;
		}
		Groups += bAny ? 1 : 0;
	}
	Draw.bStreak = bOn && Groups > 0;
	return Groups;
}

bool AContentionMapView::HasKitStreak(int32 Index) const
{
	return BuildingDraws.IsValidIndex(Index) && BuildingDraws[Index].bStreak;
}

void AContentionMapView::SetKitStreakData(int32 Index, int32 Group, TConstArrayView<float> Data)
{
	if (!BuildingDraws.IsValidIndex(Index) || !BuildingDraws[Index].bStreak)
	{
		return;
	}
	TArray<UInstancedStaticMeshComponent*> Isms;
	KitGroups(Index, Isms);
	UInstancedStaticMeshComponent* Ism = Isms.IsValidIndex(Group) ? Isms[Group] : nullptr;
	const int32 Count = Ism ? Ism->GetInstanceCount() : 0;
	if (Count == 0 || Ism->NumCustomDataFloats != ContentionHearth::WallFloats || Data.Num() != Count * ContentionHearth::WallFloats)
	{
		return;
	}
	Ism->SetCustomData(0, Count - 1, Data, true);
}

void AContentionMapView::BuildStartZones()
{
	// Called once from BeginPlay; a second call redraws: the old outline components are destroyed (each with the material instances
	// NewBlocks and the loop below gave it) and the drawn state is reset. Kept on purpose: bStartZonesHeld and StartZoneFromS are the
	// battle's (a deployment phase's hold and its release second), not the drawing's, so a redraw during a phase keeps the phase.
	// StartZoneFade is read again below (when there is a scenario).
	for (UInstancedStaticMeshComponent* Old : StartZoneLines)
	{
		if (Old)
		{
			Old->DestroyComponent();
		}
	}
	StartZoneLines.Reset();
	StartZoneMaterials.Reset();
	StartZoneOpacityDrawn = 1.f;
	bStartZonesShown = false;
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const simcore::LoadedScenario* Scenario = Sim->GetScenario();
	if (!Scenario)
	{
		return;
	}
	const simcore::GameplayGrid& Grid = *Sim->GetGrid();
	const TMap<FString, FLinearColor> Colours = ContentionFactions::LoadColours();
	ContentionStartZones::LoadFade(StartZoneFade);
	UMaterialInterface* ZoneLine = LoadObject<UMaterialInterface>(nullptr, ZoneLinePath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	int32 PieceTotal = 0;
	for (const simcore::ScenarioSide& Side : Scenario->sides)
	{
		const int32 Num = static_cast<int32>(Side.startZone.size());
		if (Num < 2)
		{
			continue;
		}
		const FLinearColor* Found = Colours.Find(UTF8_TO_TCHAR(Side.faction.c_str()));
		const FLinearColor Colour = Found ? *Found : FLinearColor::White;
		UInstancedStaticMeshComponent* Lines = NewBlocks(Colour);
		// #1309: a mark on the ground, not a kerb in the world: no shadow, no distance-field or bounce-light occlusion.
		Lines->SetCastShadow(false);
		Lines->bAffectDistanceFieldLighting = false;
		Lines->bAffectDynamicIndirectLighting = false;
		Lines->SetVisibleInRayTracing(false);
		Lines->MarkRenderStateDirty();
		if (ZoneLine)
		{
			UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(ZoneLine, this);
			MID->SetVectorParameterValue(TEXT("Color"), Colour);
			MID->SetScalarParameterValue(TEXT("Opacity"), 1.f);
			Lines->SetMaterial(0, MID);
			StartZoneMaterials.Add(MID);
		}
		StartZoneLines.Add(Lines);
		// #1309: on the drawn ground, edge by edge in pieces of at most ContentionStartZones::StepM, each tilted from one ground
		// point to the next (one flat kerb per edge floated over Brodek Vale's valley as a red band through hedges and trees). The
		// pieces meet end to end (overlapping translucent pieces would draw darker joints); each edge's first reaches back half a
		// width, so a corner is covered.
		const auto OnGround = [this, &Grid](FVector2f M) {
			return ContentionCoords::ToWorld(M, DrawnGroundM(Grid, M.X, M.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm);
		};
		TArray<FTransform> Pieces;
		for (int32 I = 0; I < Num; ++I)
		{
			const simcore::MapPoint& A = Side.startZone[I];
			const simcore::MapPoint& B = Side.startZone[(I + 1) % Num];
			const FVector2f From(static_cast<float>(A.x), static_cast<float>(A.y));
			const FVector2f To(static_cast<float>(B.x), static_cast<float>(B.y));
			const int32 Count = ContentionStartZones::PieceCount(FVector2f::Distance(From, To));
			FVector Prev = OnGround(From);
			for (int32 K = 1; K <= Count; ++K)
			{
				const FVector Here = OnGround(FMath::Lerp(From, To, static_cast<float>(K) / static_cast<float>(Count)));
				Pieces.Add(ContentionStartZones::Piece(Prev, Here, ZoneLineWidthCm, ZoneLineThickCm, ZoneLineLiftCm,
					K == 1 ? ZoneLineWidthCm * 0.5f : 0.f));
				Prev = Here;
			}
		}
		Lines->AddInstances(Pieces, /*bShouldReturnIndices=*/false);
		PieceTotal += Pieces.Num();
	}
	if (PieceTotal > 0)
	{
		UE_LOG(LogContention, Display, TEXT("Map view: start zones drawn on the ground in %d pieces of up to %.0f m"), PieceTotal,
			ContentionStartZones::StepM);
	}
	bStartZonesShown = !StartZoneLines.IsEmpty();
	if (bStartZonesShown && !ZoneLine)
	{
		UE_LOG(LogContention, Warning, TEXT("Map view: %s missing (run tools/unreal/setup_zone_line.py); start zones stay solid until %.0f s, then go"),
			ZoneLinePath, StartZoneFade.GoneByS);
	}
}

float AContentionMapView::BattleSeconds() const
{
	const UContentionSimSubsystem* Sim = SimSubsystem();
	const simcore::World* SimWorld = Sim ? Sim->GetSim() : nullptr;
	return SimWorld ? static_cast<float>(static_cast<double>(SimWorld->tick()) / static_cast<double>(simcore::kTicksPerSecond)) : 0.f;
}

void AContentionMapView::SetStartZonesHeld(bool bHeld)
{
	if (bHeld == bStartZonesHeld)
	{
		return;
	}
	bStartZonesHeld = bHeld;
	if (!bHeld)
	{
		StartZoneFromS = BattleSeconds(); // the opening's fade again, from the release
	}
	if (!StartZoneLines.IsEmpty())
	{
		bStartZonesShown = true; // drawn again if they had faded; the next SyncStartZones sets their opacity
	}
	SyncStartZones();
}

void AContentionMapView::SyncStartZones()
{
	if (!bStartZonesShown || StartZoneLines.IsEmpty() || !StartZoneLines[0])
	{
		return; // faded (or no zones): no cost per frame
	}
	const float Opacity = ContentionStartZones::Opacity(StartZoneFade, BattleSeconds(), StartZoneFromS, bStartZonesHeld);
	const bool bVisible = Opacity > 0.f;
	if (Opacity != StartZoneOpacityDrawn || bVisible != StartZoneLines[0]->IsVisible())
	{
		for (UMaterialInstanceDynamic* MID : StartZoneMaterials)
		{
			if (MID)
			{
				MID->SetScalarParameterValue(TEXT("Opacity"), Opacity);
			}
		}
		for (UInstancedStaticMeshComponent* Lines : StartZoneLines)
		{
			if (Lines)
			{
				Lines->SetVisibility(bVisible);
			}
		}
		StartZoneOpacityDrawn = Opacity;
		if (!bVisible)
		{
			UE_LOG(LogContention, Display, TEXT("Map view: start zones faded out at %.1f s of battle"), BattleSeconds());
		}
	}
	bStartZonesShown = bVisible;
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
	// #713: what each building, part and asset is made of (construction.md 4), read once here. Without the file every building is
	// drawn as before.
	FString RecordsText;
	if (FFileHelper::LoadFileToString(RecordsText, *FPaths::Combine(FPaths::ProjectDir(), TEXT("data"), TEXT("constructions.json"))))
	{
		TArray<FString> Problems;
		const bool bRead = ContentionConstruction::BuildTable(RecordsText, MapText, PlanText, Constructions, Problems);
		for (const FString& P : Problems)
		{
			UE_LOG(LogContention, Warning, TEXT("Map view: construction %s does not resolve"), *P);
		}
		UE_LOG(LogContention, Display, TEXT("Map view: constructions for %hs: %d buildings, %d with parts, %d assets%s"), Map.id.c_str(),
			Constructions.Buildings.Num(), Constructions.Parts.Num(), Constructions.Assets.Num(), bRead ? TEXT("") : TEXT(" (unreadable)"));
		if (!bRead)
		{
			Constructions = ContentionConstruction::FTable();
		}
	}
	return true;
}

UStaticMesh* AContentionMapView::DressingMesh(FName Name) const
{
	const FString Path = ContentionValeBough::IsKit(Name)
		? AlderOr(Name, ContentionValeBough::MeshPath(Name))
		: FString::Printf(TEXT("%s/Meshes/SM_%s.SM_%s"), DressingDir, *Name.ToString(), *Name.ToString());
	return LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
}

void AContentionMapView::BuildCover()
{
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const simcore::GameplayGrid& Grid = *Sim->GetGrid();
	const ContentionDressing::FScatter Cover = ContentionDressing::ScatterCover(Plan, Layout, Grid, Paint,
		!FParse::Param(FCommandLine::Get(), TEXT("ContentionGroundCells")));
	TMap<FName, TArray<FTransform>> ByMesh;
	// Vale's kit grass (#1176) is drawn as tall as the dressing clump it replaces at the scatter's scale: one factor per mesh.
	TMap<FName, float> KeepByMesh;
	TMap<FName, FName> SourceOf; // kit name -> the dressing clump it replaces (its cull distances)
	int32 KitClumps = 0;
	for (int32 Index = 0; Index < Cover.Instances.Num(); ++Index)
	{
		const ContentionDressing::FInstance& I = Cover.Instances[Index];
		// #1188 (Vale): the plant pass keeps roots off the turnouts' wheel paths, the ways and the sim's trees, and crops, leans and
		// spaces the grass from its place.
		FQuat Rotation = FRotator(0.f, -I.YawDeg, 0.f).Quaternion();
		FVector Shaped(1.f);
		if (const ContentionPasture::ERole PlantRole = ContentionPasture::CoverRole(I.Asset); bPasture && PlantRole != ContentionPasture::ERole::Untouched
			&& !ShapePasturePlant(static_cast<uint8>(ContentionPasture::ELayer::Grass), PlantRole == ContentionPasture::ERole::Shape, I.AtM,
				ContentionPasture::PlaceHash(I.AtM, static_cast<uint32>(Index)), Rotation, Shaped))
		{
			continue;
		}
		float GroundCm = GroundM(Grid, I.AtM.X, I.AtM.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
		const FName Kit = ValeBoughName(I.Mesh);
		float Keep = 1.f;
		if (Kit != I.Mesh)
		{
			if (const float* Found = KeepByMesh.Find(I.Mesh))
			{
				Keep = *Found;
			}
			else
			{
				const UStaticMesh* Old = DressingMesh(I.Mesh);
				const UStaticMesh* New = DressingMesh(Kit);
				Keep = Old && New ? ContentionValeBough::KeepHeight(Old->GetBoundingBox().Max.Z, New->GetBoundingBox().Max.Z) : 1.f;
				KeepByMesh.Add(I.Mesh, Keep);
				SourceOf.Add(Kit, I.Mesh);
			}
			++KitClumps;
			// Seated on the lowest ground under its base: on a slope the kit's wider clump would hang over the downhill side.
			GroundCm = FMath::Min(GroundCm, BaseGroundCm(I.AtM, ContentionValeBough::BaseRadiusCm(Kit) * I.Scale * Keep));
		}
		ByMesh.FindOrAdd(Kit).Emplace(Rotation, ContentionCoords::ToWorld(I.AtM, GroundCm - 2.f), FVector(I.Scale * Keep) * Shaped);
	}
	ByMesh.KeySort([](const FName& A, const FName& B) { return A.LexicalLess(B); });
	int32 Drawn = 0;
	FBoughContact CoverContact;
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
		const FName* Source = SourceOf.Find(M.Key);
		const FVector2f* Cull = Cover.CullM.Find(Source ? *Source : M.Key);
		const FVector2f CullM = Cull ? *Cull : FVector2f(120.f, 180.f);
		Hism->SetCullDistances(static_cast<int32>(CullM.X * CmPerMetre), static_cast<int32>(CullM.Y * CmPerMetre));
		Hism->SetupAttachment(RootComponent);
		Hism->RegisterComponent();
		Hism->AddInstances(M.Value, false);
		Drawn += M.Value.Num();
		if (bBoughContact)
		{
			for (const FTransform& Placed : M.Value)
			{
				NoteBoughContact(CoverContact, Placed, ContentionValeBough::BaseRadiusCm(M.Key), Mesh->GetBoundingBox().Min.Z);
			}
		}
	}
	if (bBoughContact)
	{
		LogBoughContact(TEXT("ground cover"), CoverContact);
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
	if (bValeBough)
	{
		UE_LOG(LogContention, Display, TEXT("Map view: Vale Bough: %d ground cover clumps drawn as the kit's grass"), KitClumps);
	}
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
	if (WallsMesh)
	{
		DressingMeshes.Remove(WallsMesh);
		WallsMesh->DestroyComponent();
		WallsMesh = nullptr;
	}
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
		[&](float X, float Y) { return GroundM(Grid, X, Y); }, GapCells);
	WallsMesh = NewSurfaceMesh(TEXT("Walls"), Walls.Surfaces);
	UE_LOG(LogContention, Display, TEXT("Map view: walls on %d cells, %d piers"), Walls.Cells, Walls.Piers);
}

void AContentionMapView::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	SyncBreaches();
	SyncBuildings();
	SyncSections();
	SyncAlloy(); // #1284: before SyncGround, which builds the tiles it queues
	SyncGround();
	SyncProps();
	SyncTrees();
	SyncScenery();
	SyncStartZones();
}

void AContentionMapView::SyncBreaches()
{
	const UContentionSimSubsystem* Sim = SimSubsystem();
	const simcore::World* World = Sim && Sim->IsRunning() ? Sim->GetSim() : nullptr;
	const simcore::GameplayGrid* Grid = Sim ? Sim->GetGrid() : nullptr;
	if (!World || !Grid || static_cast<int32>(World->breaches().size()) <= BreachesApplied)
	{
		return;
	}
	// The sim's own list is the truth (engineers.md 7, 12): this view only draws what is in it, in blast order, so a
	// gap already in a loaded battle looks the same as one blown a moment ago. The grid drawn here is the map's, which
	// still has the wall or hedge on those cells: it tells what to cut.
	TArray<FIntPoint> Fresh;
	for (size_t G = static_cast<size_t>(BreachesApplied); G < World->breaches().size(); ++G)
	{
		for (const simcore::CellXY C : World->breaches()[G].cells)
		{
			Fresh.Add(FIntPoint(C.x, C.y));
			GapCells.Add(FIntPoint(C.x, C.y));
		}
	}
	BreachesApplied = static_cast<int32>(World->breaches().size());

	const FLinearColor Rubble(0.2f, 0.18f, 0.16f), Sticks(0.22f, 0.15f, 0.09f), Leaves(0.17f, 0.27f, 0.1f);
	TArray<FTransform> RubbleAt, SticksAt, LeavesAt;
	bool bWallCut = false;
	for (const FIntPoint& C : Fresh)
	{
		if (!Grid->inBounds(C.X, C.Y))
		{
			continue;
		}
		const simcore::Feature F = Grid->featureAt(static_cast<uint32>(C.X), static_cast<uint32>(C.Y));
		bWallCut |= F == simcore::Feature::Wall;
		if (const TArray<FCellInstance>* Standing = CellInstances.Find(C))
		{
			for (const FCellInstance& I : *Standing)
			{
				if (UInstancedStaticMeshComponent* Ism = I.Ism.Get())
				{
					// Out of sight rather than removed: instance indices stay what CellInstances recorded.
					Ism->UpdateInstanceTransform(I.Index, FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector(KINDA_SMALL_NUMBER)),
						true, true, true);
				}
			}
		}
		// Debris on the cell: a low rubble strip for a wall, torn branches and leaf litter for a hedge. Cosmetic dice
		// seeded by the cell, so the same gap looks the same in every run.
		FRandomStream R(static_cast<int32>(static_cast<uint32>(C.X) * 73856093u ^ static_cast<uint32>(C.Y) * 19349663u));
		const simcore::Vec2 Mid = simcore::GameplayGrid::cellCentre(static_cast<uint32>(C.X), static_cast<uint32>(C.Y));
		const float HalfM = static_cast<float>(simcore::kCellSizeM) * 0.5f;
		const auto OnCell = [&](float Zm, const FRotator& Rot, const FVector& SizeM, float Spread) {
			const float X = static_cast<float>(Mid.x) + R.FRandRange(-Spread, Spread) * HalfM;
			const float Y = static_cast<float>(Mid.y) + R.FRandRange(-Spread, Spread) * HalfM;
			return FTransform(Rot, ContentionCoords::ToWorld(X, Y, (GroundM(*Grid, X, Y) + Zm) * CmPerMetre + ContentionMapMesh::GroundLiftCm), SizeM);
		};
		if (F == simcore::Feature::Wall)
		{
			TArray<FTransform> WallRubble; // #713: in the wall asset's material
			for (int32 K = 0; K < 8; ++K)
			{
				const FVector Size(R.FRandRange(0.25f, 0.7f), R.FRandRange(0.2f, 0.5f), R.FRandRange(0.12f, 0.38f));
				WallRubble.Add(OnCell(Size.Z * 0.4f, FRotator(R.FRandRange(-12.f, 12.f), R.FRandRange(0.f, 360.f), R.FRandRange(-12.f, 12.f)), Size, 0.9f));
			}
			if (WallRubbleColour.Contains(C))
			{
				RubbleBlocksIn(WallRubbleColour[C])->AddInstances(WallRubble, false, true);
				++LineCellsByRecord;
			}
			else
			{
				RubbleAt.Append(WallRubble);
			}
		}
		else if (F == simcore::Feature::Hedge)
		{
			// Optional Court pieces (Vale's Wattle kit, #1230, else the dressing set's when it has them). Local X follows the
			// standing hedge; without them, the sticks and leaves below.
			const FName Cut = ContentionValeWattle::BreachMesh(C, bValeWattle);
			if (TreePieceMeshes.Contains(Cut))
			{
				if (UInstancedStaticMeshComponent* Debris = TreePieceIsm(Cut))
				{
					// Use the original row for orientation even when all neighbours were breached.
					const auto Hedge = [Grid](int32 X, int32 Y) {
						return Grid->inBounds(X, Y) && Grid->featureAt(X, Y) == simcore::Feature::Hedge;
					};
					const bool bRow = Hedge(C.X - 1, C.Y) || Hedge(C.X + 1, C.Y);
					const float Yaw = (bRow ? 0.f : 90.f) + R.FRandRange(-7.f, 7.f);
					const float Z = GroundM(*Grid, Mid.x, Mid.y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
					Debris->AddInstance(FTransform(FRotator(0, Yaw, 0), ContentionCoords::ToWorld(Mid.x, Mid.y, Z)), true);
					continue;
				}
			}
			for (int32 K = 0; K < 10; ++K)
			{
				const float Len = R.FRandRange(0.8f, 1.6f);
				SticksAt.Add(OnCell(0.12f, FRotator(R.FRandRange(-35.f, 35.f), R.FRandRange(0.f, 360.f), R.FRandRange(-60.f, 60.f)), FVector(0.05f, Len, 0.05f), 0.8f));
			}
			for (int32 K = 0; K < 5; ++K)
			{
				const FVector Size(R.FRandRange(0.35f, 0.7f), R.FRandRange(0.35f, 0.7f), R.FRandRange(0.12f, 0.25f));
				LeavesAt.Add(OnCell(Size.Z * 0.4f, FRotator(0.f, R.FRandRange(0.f, 360.f), 0.f), Size, 0.85f));
			}
		}
	}
	const auto Add = [this](TObjectPtr<UInstancedStaticMeshComponent>& Blocks, const FLinearColor& Colour, const TArray<FTransform>& At) {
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
	Add(RubbleBlocks, Rubble, RubbleAt);
	Add(BranchSticks, Sticks, SticksAt);
	Add(LeafClumps, Leaves, LeavesAt);
	if (bDressed && bWallCut)
	{
		BuildWalls();
	}
	UE_LOG(LogContention, Display, TEXT("Map view: %d breach gaps drawn (%d cells cut)"), BreachesApplied, Fresh.Num());
}

void AContentionMapView::BuildScatter()
{
	// Preload once. Never request an asset on the crossing frame. CutPiece of cells (0..2, 0) is each of the three pieces.
	for (int32 K = 0; K < 3; ++K)
	{
		const FName Name = ContentionValeWattle::BreachMesh(FIntPoint(K, 0), bValeWattle);
		if (UStaticMesh* Mesh = LoadTreeMesh(Name))
		{
			TreePieceMeshes.Add(Name, Mesh);
		}
	}
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const simcore::GameplayGrid& Grid = *Sim->GetGrid();
	// The map's lone trees are the dressing's trees (#641): the sim owns where they stand and what state they are in.
	const ContentionDressing::FScatter Scatter =
		ContentionDressing::Scatter(Plan, Layout, Grid, Sim->GetMap() && !FParse::Param(FCommandLine::Get(), TEXT("ContentionOwnTrees")) ? &Sim->GetMap()->trees : nullptr);
	TMap<FName, TArray<FTransform>> ByMesh;
	TMap<FName, TArray<FIntPoint>> HedgeCellsByMesh; // parallel to ByMesh: the hedge cell an instance stands on, else (-1, -1)
	TMap<FName, TArray<int32>> SimTreeByMesh;        // parallel to ByMesh: the sim tree an instance is, else -1
	TMap<FName, TArray<int32>> WoodByMesh; // parallel to ByMesh: the WoodTrees entry of an instance on a forest cell, else -1
	WoodTrees.Reset();
	WoodByCell.Reset();
	SimTrees.Reset();
	SimTrees.SetNum(Sim->GetMap() ? static_cast<int32>(Sim->GetMap()->trees.size()) : 0);
	// The street's winter trees (#692) draw the lone trees, hedge standards and the wood edges; models are loaded once for their height.
	TMap<FName, float> ModelHeightsM;
	const auto HeightOfMeshM = [&](FName Name) -> float {
		if (const float* Found = ModelHeightsM.Find(Name))
		{
			return *Found;
		}
		float H = 0.f;
		if (const UStaticMesh* M = LoadTreeMesh(Name))
		{
			const FBoxSphereBounds B = M->GetBounds();
			H = static_cast<float>(B.Origin.Z + B.BoxExtent.Z) / CmPerMetre;
		}
		ModelHeightsM.Add(Name, H);
		return H;
	};
	// A tree of a wood is a street tree only along the wood's edge (its cell has a non-forest cell within EdgeCells), as the
	// interior is deep haze at the game camera and the plan has about 3,400 trees there.
	constexpr int32 EdgeCells = 5;
	const auto OnWoodEdge = [&](int32 X, int32 Y) {
		for (int32 DY = -EdgeCells; DY <= EdgeCells; DY += 1)
		{
			for (int32 DX = -EdgeCells; DX <= EdgeCells; DX += 1)
			{
				if (Grid.inBounds(X + DX, Y + DY)
					&& Grid.terrainAt(static_cast<uint32>(X + DX), static_cast<uint32>(Y + DY)) != simcore::TerrainClass::Forest)
				{
					return true;
				}
			}
		}
		return false;
	};
	int32 StreetTreesDrawn = 0;
	FBoughContact ScatterContact; // -ContentionBoughContact (#1176)
	TMap<FString, int32> BoughSelection; // "<edge> <asset> -> <mesh drawn>" -> count, Vale only (#1176)
	const bool bOldTrees = FParse::Param(FCommandLine::Get(), TEXT("ContentionOldTrees")); // A/B: the dressing's own tree meshes
	for (const ContentionDressing::FInstance& I : Scatter.Instances)
	{
		FName UseMesh = I.Mesh; // the street model when one is chosen below
		float UseScale = I.Scale;
		const float GroundCm = GroundM(Grid, I.AtM.X, I.AtM.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
		FVector2f LeanDeg = FVector2f::ZeroVector;
		{
			const simcore::CellXY C = simcore::cellOf(simcore::Vec2{I.AtM.X, I.AtM.Y});
			const bool bInForest = Grid.inBounds(C.x, C.y)
				&& Grid.terrainAt(static_cast<uint32>(C.x), static_cast<uint32>(C.y)) == simcore::TerrainClass::Forest;
			const bool bLone = I.SimTree >= 0 || I.HeightM > 0.f;
			if (!bOldTrees && (bLone || I.Asset == TEXT("hedge_standard") || (bInForest && I.Asset.StartsWith(TEXT("tree_")) && OnWoodEdge(C.x, C.y))))
			{
				float WantedM = I.HeightM;
				if (WantedM <= 0.f)
				{
					// not a sim tree: as tall as the dressing mesh it replaces would have been at its scale
					const float OldCm = [&]() {
						float Cm = 0.f;
						TreePieceMesh(I.Mesh, Cm);
						return Cm;
					}();
					WantedM = OldCm / CmPerMetre * I.Scale;
				}
				// stable per tree: its sim index, else its place (to a quarter metre)
				const uint32 PlaceX = static_cast<uint32>(FMath::RoundToInt(I.AtM.X * 4.f)); // the map is 0..1024 m: never negative
				const uint32 PlaceY = static_cast<uint32>(FMath::RoundToInt(I.AtM.Y * 4.f));
				const uint32 Key = I.SimTree >= 0 ? static_cast<uint32>(I.SimTree) * 7919u + 13u : (PlaceX * 73856093u) ^ (PlaceY * 19349663u);
				const ContentionStreetTrees::FChoice Pick =
					ContentionStreetTrees::Choose(I.Asset, WantedM, Key, I.SimTree < 0, HeightOfMeshM);
				if (!Pick.Model.IsNone())
				{
					UseMesh = Pick.Model;
					UseScale = Pick.Scale;
					LeanDeg = FVector2f(Pick.LeanPitchDeg, Pick.LeanRollDeg);
					++StreetTreesDrawn;
				}
			}
		}
		// Vale's Bough kit (#1176): a dressing tree or shrub the street models did not take is drawn as the kit's, as tall as the
		// dressing mesh would have been at the scatter's scale (a sim tree is sized from the map's height below either way).
		if (bValeBough && !ContentionStreetTrees::IsStreetModel(UseMesh))
		{
			const FName Kit = ValeBoughName(UseMesh);
			if (Kit != UseMesh)
			{
				UseScale *= ContentionValeBough::KeepHeight(HeightOfMeshM(UseMesh) * CmPerMetre, HeightOfMeshM(Kit) * CmPerMetre);
				UseMesh = Kit;
			}
		}
		// Vale's Wattle kit (#1230): the hedge mass as Codex's laid sections, the same choice, place, turn and scale per cell (the
		// kit keeps the originals' heights; WATTLE.md's study compares them on unchanged transforms).
		if (bValeWattle && I.Asset == TEXT("hedge_mass"))
		{
			const FName Kit = ContentionValeWattle::KitName(UseMesh);
			UseMesh = Kit.IsNone() ? UseMesh : Kit;
		}
		if (bValeBough && (I.Asset.StartsWith(TEXT("tree_")) || I.Asset == TEXT("hedge_standard") || I.Asset == TEXT("shrub_understorey")))
		{
			// The record of what Vale draws where (BOUGH.md: report the mesh actually selected), logged below.
			using ContentionValeBough::EEdge;
			const simcore::CellXY C = simcore::cellOf(simcore::Vec2{I.AtM.X, I.AtM.Y});
			const bool bForest = Grid.inBounds(C.x, C.y)
				&& Grid.terrainAt(static_cast<uint32>(C.x), static_cast<uint32>(C.y)) == simcore::TerrainClass::Forest;
			const EEdge Edge = I.SimTree >= 0 || I.HeightM > 0.f ? EEdge::Lone
				: I.Asset == TEXT("hedge_standard")             ? EEdge::Hedge
				: bForest                                       ? (OnWoodEdge(C.x, C.y) ? EEdge::WoodEdge : EEdge::Wood)
																: EEdge::Open;
			++BoughSelection.FindOrAdd(FString::Printf(TEXT("%s %s -> %s"), ContentionValeBough::EdgeName(Edge), *I.Asset, *UseMesh.ToString()));
		}
		if (I.Asset == TEXT("gravestone"))
		{
			// Stones stand; years of frost give them a small lean, stable per place (#697).
			const uint32 Lx = static_cast<uint32>(FMath::RoundToInt(I.AtM.X * 4.f)) * 73856093u;
			const uint32 Ly = static_cast<uint32>(FMath::RoundToInt(I.AtM.Y * 4.f)) * 19349663u;
			const float A = static_cast<float>((Lx ^ Ly) & 0xFFFu) / 4095.f, B = static_cast<float>(((Lx ^ Ly) >> 12) & 0xFFFu) / 4095.f;
			LeanDeg = FVector2f(FMath::Lerp(-2.5f, 2.5f, A), FMath::Lerp(-2.5f, 2.5f, B));
		}
		if (I.SimTree >= 0 && SimTrees.IsValidIndex(I.SimTree))
		{
			FSimTree& T = SimTrees[I.SimTree];
			T.AtM = I.AtM;
			T.HeightM = I.HeightM;
			T.GroundCm = GroundCm;
			T.YawDeg = I.YawDeg;
			T.Variant = I.Variant;
			T.Mesh = UseMesh;
			// from the mesh actually drawn (a street model or the dressing's), so DrawTreeState rescales a state change from the right height
			if (const float DrawnM = HeightOfMeshM(UseMesh); DrawnM > 0.f) // 0 = the mesh did not load: nothing is drawn, keep the default
			{
				T.MeshHeightCm = DrawnM * CmPerMetre;
			}
			T.LeanDeg = LeanDeg;
			UE_LOG(LogContention, Verbose, TEXT("Map view: lone tree %d (%s) at (%.1f, %.1f), %.1f m, draws %s"), I.SimTree, *I.Asset, I.AtM.X,
				I.AtM.Y, I.HeightM, *UseMesh.ToString());
		}
		SimTreeByMesh.FindOrAdd(UseMesh).Add(I.SimTree);
		// Sim yaw turns from +x toward +y (north); Unreal's y points south, so the world yaw is its negative. Sunk 5 cm
		// so trunks and hedge feet never float on a slope.
		ByMesh.FindOrAdd(UseMesh).Emplace(ContentionStreetTrees::LeanRotation(I.YawDeg, LeanDeg.X, LeanDeg.Y),
			ContentionCoords::ToWorld(I.AtM, GroundCm - 5.f), FVector(UseScale, UseScale * I.ScaleY, UseScale * I.ScaleZ));
		const simcore::CellXY Cell = simcore::cellOf(simcore::Vec2{I.AtM.X, I.AtM.Y});
		const bool bOnHedge = Grid.inBounds(Cell.x, Cell.y)
			&& Grid.featureAt(static_cast<uint32>(Cell.x), static_cast<uint32>(Cell.y)) == simcore::Feature::Hedge;
		HedgeCellsByMesh.FindOrAdd(UseMesh).Add(bOnHedge ? FIntPoint(Cell.x, Cell.y) : FIntPoint(-1, -1));
		// A tree of a wood (#615): swapped by the sim's forest state of its cell. Lone trees have their own sim state.
		const bool bInWood = I.SimTree < 0 && I.HeightM <= 0.f && Grid.inBounds(Cell.x, Cell.y)
			&& Grid.terrainAt(static_cast<uint32>(Cell.x), static_cast<uint32>(Cell.y)) == simcore::TerrainClass::Forest
			&& I.Asset.StartsWith(TEXT("tree_"));
		if (bInWood)
		{
			FWoodTree& W = WoodTrees.AddDefaulted_GetRef();
			W.Cell = FIntPoint(Cell.x, Cell.y);
			W.AtM = I.AtM;
			W.GroundCm = GroundCm;
			W.YawDeg = I.YawDeg;
			W.Variant = I.Variant;
			W.Mesh = UseMesh;
			W.LeanDeg = LeanDeg;
			W.Ordinal = WoodTrees.Num() - 1;
			W.HeightM = 0.f;
			WoodByCell.FindOrAdd(W.Cell).Add(W.Ordinal);
		}
		WoodByMesh.FindOrAdd(UseMesh).Add(bInWood ? WoodTrees.Num() - 1 : -1);
	}
	int32 Drawn = 0;
	TArray<FName> Missing;
	FHedgeContact HedgeContact; // the hedge mass's ground line (#1230), dressing or kit
	ByMesh.KeySort([](const FName& A, const FName& B) { return A.LexicalLess(B); });
	for (TPair<FName, TArray<FTransform>>& M : ByMesh)
	{
		UStaticMesh* Mesh = LoadTreeMesh(M.Key);
		if (!Mesh)
		{
			Missing.Add(M.Key);
			continue;
		}
		if (ContentionValeBough::IsKit(M.Key))
		{
			// Preload a kit tree's folded piece once: never request an asset on the frame a tree falls (#1176).
			float Unused = 0.f;
			TreePieceMesh(ContentionValeBough::LyingMesh(M.Key), Unused);
		}
		// A sim tree is drawn as tall as the map says (its mesh's top, pivot at the foot): the dressing's own random scale
		// is not used for it.
		const FBoxSphereBounds MeshBounds = Mesh->GetBounds();
		const float MeshHeightCm = static_cast<float>(MeshBounds.Origin.Z + MeshBounds.BoxExtent.Z);
		const TArray<int32>& TreeIds = SimTreeByMesh.FindChecked(M.Key);
		for (int32 I = 0; I < M.Value.Num(); ++I)
		{
			if (TreeIds[I] >= 0 && SimTrees.IsValidIndex(TreeIds[I]) && MeshHeightCm > 1.f)
			{
				FSimTree& T = SimTrees[TreeIds[I]];
				T.MeshHeightCm = MeshHeightCm;
				const float S = T.HeightM * CmPerMetre / MeshHeightCm;
				M.Value[I].SetScale3D(FVector(S, S, S));
			}
		}
		UInstancedStaticMeshComponent* Ism = NewTreeIsm(Mesh, M.Key);
		Ism->AddInstances(M.Value, false);
		if (ContentionValeWattle::IsSection(M.Key))
		{
			++HedgeContact.Meshes;
			HedgeContact.NaniteMeshes += Mesh->IsNaniteEnabled() ? 1 : 0;
			HedgeContact.Triangles += static_cast<int64>(Mesh->GetNumTriangles(0)) * M.Value.Num();
			for (const FTransform& Placed : M.Value)
			{
				NoteHedgeContact(HedgeContact, Placed, Mesh->GetBoundingBox());
			}
		}
		if (bBoughContact)
		{
			for (const FTransform& Placed : M.Value)
			{
				NoteBoughContact(ScatterContact, Placed, ContentionValeBough::BaseRadiusCm(M.Key), Mesh->GetBoundingBox().Min.Z);
			}
		}
		for (int32 I = 0; I < TreeIds.Num(); ++I)
		{
			if (TreeIds[I] >= 0 && SimTrees.IsValidIndex(TreeIds[I]))
			{
				SimTrees[TreeIds[I]].Ism = Ism;
				SimTrees[TreeIds[I]].Index = I;
			}
		}
		const TArray<int32>& Woods = WoodByMesh.FindChecked(M.Key);
		for (int32 I = 0; I < Woods.Num() && I < M.Value.Num(); ++I)
		{
			if (Woods[I] >= 0)
			{
				FWoodTree& W = WoodTrees[Woods[I]];
				W.Piece.Ism = Ism;
				W.Piece.Index = I;
				W.Piece.Base = M.Value[I];
				W.MeshHeightCm = MeshHeightCm;
				W.HeightM = MeshHeightCm * M.Value[I].GetScale3D().Z / CmPerMetre;
			}
		}
		const TArray<FIntPoint>& Cells = HedgeCellsByMesh.FindChecked(M.Key);
		for (int32 I = 0; I < Cells.Num(); ++I)
		{
			if (Cells[I].X >= 0)
			{
				CellInstances.FindOrAdd(Cells[I]).Add({Ism, I}); // hedge mass and the trees in it: a breach takes them out
			}
		}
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
	int32 SimTreesDrawn = 0;
	for (const FSimTree& T : SimTrees)
	{
		SimTreesDrawn += T.Ism.IsValid() ? 1 : 0;
	}
	UE_LOG(LogContention, Display, TEXT("Map view: lone trees %d of the sim's %d drawn (#641)"), SimTreesDrawn, SimTrees.Num());
	UE_LOG(LogContention, Display, TEXT("Map view: %d trees drawn as the street's winter trees (#692)"), StreetTreesDrawn);
	if (HedgeContact.Sections > 0)
	{
		UE_LOG(LogContention, Display,
			TEXT("Map view: hedge mass (%s): %d sections in %d meshes (%d Nanite), %lld LOD 0 triangles; ground line %.1f cm above "
				 "the drawn ground at worst (the section at %.1f, %.1f), %d over 5 cm"),
			bValeWattle ? TEXT("Vale Wattle") : TEXT("dressing"), HedgeContact.Sections, HedgeContact.Meshes, HedgeContact.NaniteMeshes,
			HedgeContact.Triangles,
			HedgeContact.WorstCm, HedgeContact.WorstAtM.X, HedgeContact.WorstAtM.Y, HedgeContact.Over5);
	}
	if (bValeBough)
	{
		BoughSelection.KeySort([](const FString& A, const FString& B) { return A < B; });
		for (const TPair<FString, int32>& Row : BoughSelection)
		{
			UE_LOG(LogContention, Display, TEXT("Map view: Vale Bough selection: %s: %d"), *Row.Key, Row.Value);
		}
		if (bBoughContact)
		{
			LogBoughContact(TEXT("scatter"), ScatterContact);
		}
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

void AContentionMapView::ForceBuildingState(int32 Index, int32 State, uint8 Half)
{
	ForcedHalves.Remove(Index);
	if (State < 0)
	{
		ForcedStates.Remove(Index); // back to the sim's state at the next tick
		return;
	}
	ForcedStates.Add(Index, State);
	if (State == ContentionBuildingMesh::StatePartial && (Half == ContentionBuildingModel::HalfLow || Half == ContentionBuildingModel::HalfHigh))
	{
		ForcedHalves.Add(Index, Half);
	}
}

void AContentionMapView::ForceTreeState(int32 Index, int32 State, int32 Dir)
{
	if (!SimTrees.IsValidIndex(Index))
	{
		return;
	}
	if (State < 0)
	{
		ForcedTrees.Remove(Index); // the sim's state is drawn again at the next tick
		return;
	}
	ForcedTrees.Add(Index);
	const FSimTree& T = SimTrees[Index];
	const float LengthM = State == 2 ? T.HeightM * 0.5f : T.HeightM;
	ApplyTree(Index, State, Dir, FMath::CeilToInt(LengthM / 2.f), false);
}

namespace
{
// Contention.TreeState <tree index> <state 0..3 | -1 for the sim's> [dir 0..7]: look-dev only. Draws one lone tree in a sim
// state falling toward a direction (E, NE, N, NW, W, SW, S, SE) without a fight (#641).
FAutoConsoleCommandWithWorldAndArgs TreeStateCommand(TEXT("Contention.TreeState"),
	TEXT("Contention.TreeState <tree index> <state 0..3, -1 = the sim's> [dir 0..7]: draw one lone tree in a state (look-dev)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		int32 Index = 0, State = 0, Dir = 0;
		if (!World || Args.Num() < 2 || Args.Num() > 3 || !LexTryParseString(Index, *Args[0]) || !LexTryParseString(State, *Args[1])
			|| (Args.Num() == 3 && !LexTryParseString(Dir, *Args[2])) || Index < 0 || State < -1 || State > 3 || Dir < 0 || Dir > 7)
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.TreeState <tree index> <state -1..3> [dir 0..7]"));
			return;
		}
		for (TActorIterator<AContentionMapView> It(World); It; ++It)
		{
			It->ForceTreeState(Index, State, Dir);
		}
	}));
} // namespace

namespace
{
// Contention.BuildingState <building index> <state 0..4 | -1 for the sim's> [low|high]: look-dev only. Draws one building in a damage
// state (and the burst the sim's BuildingDamaged event would bring) without a fight, to look at the models at any
// camera height. At state 3, low or high is the half drawn fallen (#1226: the authored half-down models; without it, none fell).
// It is not sim state: nothing reads it, and the sim's own states win again with -1 (#297).
FAutoConsoleCommandWithWorldAndArgs BuildingStateCommand(TEXT("Contention.BuildingState"),
	TEXT("Contention.BuildingState <building index> <state 0..4, -1 = the sim's> [low|high: the half fallen at state 3]: draw one building "
		 "in a damage state (look-dev)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		int32 Index = 0, State = 0;
		uint8 Half = ContentionBuildingModel::HalfNone;
		if (Args.Num() == 3)
		{
			Half = Args[2] == TEXT("low") ? ContentionBuildingModel::HalfLow
				: Args[2] == TEXT("high")  ? ContentionBuildingModel::HalfHigh
										   : ContentionBuildingModel::HalfNone;
		}
		if (!World || Args.Num() < 2 || Args.Num() > 3 || !LexTryParseString(Index, *Args[0]) || !LexTryParseString(State, *Args[1])
			|| Index < 0 || State < -1 || State > ContentionBuildingMesh::StateRuined
			|| (Args.Num() == 3 && (Half == ContentionBuildingModel::HalfNone || State != ContentionBuildingMesh::StatePartial)))
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.BuildingState <building index> <state -1..4> [low|high, at state 3 only]"));
			return;
		}
		for (TActorIterator<AContentionMapView> It(World); It; ++It)
		{
			It->ForceBuildingState(Index, State, Half);
		}
		if (State > 0)
		{
			for (TActorIterator<AContentionBattleView> It(World); It; ++It)
			{
				It->PresentBuildingDamaged(static_cast<uint32>(Index), State, World->GetTimeSeconds());
			}
		}
	}));
} // namespace


// Ground damage (#853). The sim's offsets are the truth; this reads them (cells named by events, or the whole grid when the
// revision moved with nothing named), keeps its own copy in GroundField, and draws the fine tiles over the ones that differ.
void AContentionMapView::NoteGroundCell(int32 X, int32 Y)
{
	if (X >= 0 && Y >= 0 && X < static_cast<int32>(GroundField.Width()) && Y < static_cast<int32>(GroundField.Height()))
	{
		GroundPending.Add((static_cast<int64>(Y) << 32) | static_cast<int64>(X));
	}
}

void AContentionMapView::NoteGroundBuilding(uint32 Building)
{
	const UContentionSimSubsystem* Sim = SimSubsystem();
	if (!Sim || !Sim->GetMap() || Building >= Sim->GetMap()->buildings.size())
	{
		return;
	}
	// The spill is on door cells next to the facade: every cell of the footprint and the ring around it is read again.
	int32 MinX = MAX_int32, MinY = MAX_int32, MaxX = MIN_int32, MaxY = MIN_int32;
	for (const simcore::MapPoint& P : Sim->GetMap()->buildings[Building].polygon)
	{
		MinX = FMath::Min(MinX, FMath::FloorToInt32(static_cast<float>(P.x) / static_cast<float>(simcore::kCellSizeM)));
		MaxX = FMath::Max(MaxX, FMath::FloorToInt32(static_cast<float>(P.x) / static_cast<float>(simcore::kCellSizeM)));
		MinY = FMath::Min(MinY, FMath::FloorToInt32(static_cast<float>(P.y) / static_cast<float>(simcore::kCellSizeM)));
		MaxY = FMath::Max(MaxY, FMath::FloorToInt32(static_cast<float>(P.y) / static_cast<float>(simcore::kCellSizeM)));
	}
	for (int32 Y = MinY - 1; Y <= MaxY + 1; ++Y)
	{
		for (int32 X = MinX - 1; X <= MaxX + 1; ++X)
		{
			NoteGroundCell(X, Y);
		}
	}
}

void AContentionMapView::ReadGroundCell(const simcore::World& Sim, int32 X, int32 Y)
{
	if (GroundField.Set(X, Y, Sim.groundOffsetCm({X, Y})))
	{
		GroundQueue.AddCell(GroundField, X, Y);
	}
}

void AContentionMapView::SyncGround()
{
	const UContentionSimSubsystem* Subsystem = SimSubsystem();
	const simcore::World* Sim = Subsystem && Subsystem->IsRunning() ? Subsystem->GetSim() : nullptr;
	if (!Sim || !Subsystem->GetGrid() || GroundChunks.IsEmpty()) // before anything is popped: a tile taken off the queue is built
	{
		return;
	}
	bool bReadAll = false; // a new sim: every offset it already holds is read, whatever else is named this frame
	if (Sim != GroundSimPtr) // a new battle: the field starts flat and reads what this sim already holds
	{
		GroundSimPtr = Sim;
		bReadAll = true;
		GroundRevSeen = 0;
		GroundPending.Reset();
		for (const auto& Tile : GroundTiles)
		{
			if (Tile.Value)
			{
				Tile.Value->DestroyComponent();
			}
		}
		GroundTiles.Reset();
		for (int32 Chunk = 0; Chunk < GroundHoles.Num(); ++Chunk)
		{
			GroundHoles[Chunk].Reset();
			if (Terrain.IsValidIndex(Chunk) && Terrain[Chunk])
			{
				Terrain[Chunk]->ClearMeshSection(1);
				Terrain[Chunk]->SetMeshSectionVisible(0, true);
			}
		}
		GroundField.Reset(GroundField.Width(), GroundField.Height());
		GroundQueue = ContentionGroundDamage::FTileQueue();
		QueueAlloyTiles(); // #1284: the trial's fine strip, if it is drawn, is not the old battle's
	}
	const double Start = FPlatformTime::Seconds();
	const uint32 Revision = Sim->groundRevision();
	if (Revision != GroundRevSeen || bReadAll)
	{
		GroundRevSeen = Revision;
		if (bReadAll || GroundPending.IsEmpty()) // a new sim, or nothing named the change (a loaded game, an event never told of)
		{
			for (int32 Y = 0; Y < static_cast<int32>(GroundField.Height()); ++Y)
			{
				for (int32 X = 0; X < static_cast<int32>(GroundField.Width()); ++X)
				{
					ReadGroundCell(*Sim, X, Y);
				}
			}
		}
	}
	for (const int64 Packed : GroundPending)
	{
		ReadGroundCell(*Sim, static_cast<int32>(Packed & 0xFFFFFFFF), static_cast<int32>(Packed >> 32));
	}
	GroundPending.Reset();
	// #1285: the fine tiles the track layer sinks, each queued again at most every ContentionTread::StrikeTileGapS (a fine tile is ~10 ms to build).
	if (!TreadTilesPending.IsEmpty())
	{
		const double Now = FPlatformTime::Seconds();
		const int32 TilesX = GroundField.TilesX();
		if (TilesX <= 0)
		{
			TreadTilesPending.Reset(); // no ground tiles to build (QueueTreadTiles adds none then either)
		}
		// View only: the set's order decides only which waiting tile is built first.
		for (auto It = TreadTilesPending.CreateIterator(); It; ++It)
		{
			double& Next = TreadTileNext.FindOrAdd(*It, 0.0);
			if (Now >= Next)
			{
				GroundQueue.AddTile(*It % TilesX, *It / TilesX, TilesX);
				Next = Now + ContentionTread::StrikeTileGapS;
				It.RemoveCurrent();
			}
		}
	}
	// Up to TilesPerFrame tiles, but at most one of the Alloy trial's fine strip (#1284): one of those at 12.5 cm builds in about
	// 10 ms on the home server, so four in a frame would be a 40 ms hitch when the strip comes in.
	int32 Built = 0;
	TArray<FIntPoint> Tiles; // one tile a pop: the fine-tile check comes before the next is taken
	for (int32 N = 0; N < ContentionGroundDamage::TilesPerFrame; ++N)
	{
		Tiles.Reset();
		GroundQueue.Pop(1, GroundField.TilesX(), Tiles);
		if (Tiles.IsEmpty())
		{
			break;
		}
		const bool bFine = AlloyTileFine(Tiles[0].X, Tiles[0].Y);
		RebuildGroundTile(Tiles[0].X, Tiles[0].Y);
		++Built;
		if (bFine)
		{
			break;
		}
	}
	if (Built > 0)
	{
		GroundWorstFrameMs = FMath::Max(GroundWorstFrameMs, static_cast<float>((FPlatformTime::Seconds() - Start) * 1000.0));
	}
}

void AContentionMapView::RebuildGroundTile(int32 TileX, int32 TileY)
{
	const UContentionSimSubsystem* Subsystem = SimSubsystem();
	const simcore::GameplayGrid* Grid = Subsystem ? Subsystem->GetGrid() : nullptr;
	if (!Grid)
	{
		return;
	}
	const int32 Key = TileY * GroundField.TilesX() + TileX;
	TObjectPtr<UProceduralMeshComponent>* Found = GroundTiles.Find(Key);
	const bool bAlloyTile = AlloyTileFine(TileX, TileY); // #1284: the trial's landform, drawn at its own steps
	if (!GroundField.TileActive(TileX, TileY) && !bAlloyTile)
	{
		if (Found)
		{
			if (*Found)
			{
				(*Found)->DestroyComponent();
			}
			GroundTiles.Remove(Key);
		}
		SetGroundHole(TileX, TileY, false);
		return;
	}
	const double TileStart = FPlatformTime::Seconds();
	const ContentionGroundDamage::FOffsets& Field = GroundField;
	// #1285: the Strike soil trial sinks the fine strip under the battle view's retained ink (none when off or no page is near).
	const AContentionBattleView* Battle = bAlloyTile && Subsystem ? Subsystem->GetBattleView() : nullptr;
	const ContentionTread::FLayer* Sink = Battle ? Battle->TreadDepthLayer() : nullptr;
	const float TileM = static_cast<float>(ContentionGroundDamage::TileCells) * static_cast<float>(simcore::kCellSizeM);
	if (Sink)
	{
		bool bNear = false; // a page is a tile (16 m both): this tile's page or a neighbour's holds ink
		for (int32 DY = -1; DY <= 1 && !bNear; ++DY)
		{
			for (int32 DX = -1; DX <= 1 && !bNear; ++DX)
			{
				bNear = Sink->HasPage(FVector2f((TileX + DX + 0.5f) * TileM, (TileY + DY + 0.5f) * TileM));
			}
		}
		Sink = bNear ? Sink : nullptr;
	}
	float Deepest = 0.f;
	const auto SinkM = [&](float X, float Y) {
		// A vertex on an edge against a tile not drawn fine stays where the coarse mesh is (no crack along the strip's edge).
		const float U = X / TileM - static_cast<float>(TileX), V = Y / TileM - static_cast<float>(TileY);
		constexpr float Edge = 1e-3f;
		if ((U < Edge && !AlloyTileFine(TileX - 1, TileY)) || (U > 1.f - Edge && !AlloyTileFine(TileX + 1, TileY))
			|| (V < Edge && !AlloyTileFine(TileX, TileY - 1)) || (V > 1.f - Edge && !AlloyTileFine(TileX, TileY + 1)))
		{
			return 0.f;
		}
		const float D = ContentionTread::StrikeDepthM([Sink](FVector2f AtM) { return Sink->Pressure(AtM); }, FVector2f(X, Y));
		Deepest = FMath::Max(Deepest, D);
		return D;
	};
	const ContentionTerrain::FChunk C = bAlloyTile
		? ContentionGroundDamage::BuildTile(*Grid, Surface, bDressed ? &Paint : nullptr, Field, TileX, TileY, AlloySteps,
			  [this, Sink, &SinkM](float X, float Y) { return Alloy->OffsetM(X, Y) - (Sink ? SinkM(X, Y) : 0.f); })
		: ContentionGroundDamage::BuildTile(*Grid, Surface, bDressed ? &Paint : nullptr, Field, TileX, TileY);
	UMaterialInterface* TileMaterial = GroundMaterialFor(ChunkOfTile(TileX, TileY));
	// The vertex count changes with the steps (the trial's 12.5 or 25 cm, a crater's 25 cm): a section of another size is made anew.
	if (Found && *Found && (*Found)->GetProcMeshSection(0) && (*Found)->GetProcMeshSection(0)->ProcVertexBuffer.Num() == C.Vertices.Num())
	{
		(*Found)->UpdateMeshSection_LinearColor(0, C.Vertices, C.Normals, C.Uv0, C.Uv1, C.Uv2, C.Uv3, C.Colours, {}, false);
		(*Found)->SetMaterial(0, TileMaterial);
	}
	else if (Found && *Found)
	{
		(*Found)->CreateMeshSection_LinearColor(0, C.Vertices, C.Triangles, C.Normals, C.Uv0, C.Uv1, C.Uv2, C.Uv3, C.Colours, {}, /*bCreateCollision=*/false);
		(*Found)->SetMaterial(0, TileMaterial);
	}
	else
	{
		UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(this, MakeUniqueObjectName(this, UProceduralMeshComponent::StaticClass(), *FString::Printf(TEXT("GroundTile%d"), Key)));
		Mesh->SetupAttachment(RootComponent);
		// No collision of its own: the coarse chunk keeps the one it was cooked with (a click lands within a crater's depth).
		Mesh->CreateMeshSection_LinearColor(0, C.Vertices, C.Triangles, C.Normals, C.Uv0, C.Uv1, C.Uv2, C.Uv3, C.Colours, {}, /*bCreateCollision=*/false);
		Mesh->SetMaterial(0, TileMaterial);
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->RegisterComponent();
		GroundTiles.Add(Key, Mesh);
	}
	++GroundTileBuilds;
	if (bAlloyTile)
	{
		++AlloyTileBuilds;
		const float Ms = static_cast<float>((FPlatformTime::Seconds() - TileStart) * 1000.0);
		AlloyWorstTileMs = FMath::Max(AlloyWorstTileMs, Ms);
		if (Battle && Battle->TreadDepthLayer())
		{
			++TreadTileBuilds;
			TreadTilesSunk += Deepest > 0.f ? 1 : 0;
			TreadDeepestMm = FMath::Max(TreadDeepestMm, Deepest * 1000.f);
			TreadWorstTileMs = FMath::Max(TreadWorstTileMs, Ms);
		}
	}
	SetGroundHole(TileX, TileY, true);
}

// The coarse chunk under a fine tile gets a second section without the tile's cells (no collision, so nothing is re-cooked);
// the first section stays, hidden, as the chunk's collision.
void AContentionMapView::SetGroundHole(int32 TileX, int32 TileY, bool bActive)
{
	const int32 ChunkTiles = 64 / ContentionGroundDamage::TileCells;
	const int32 Chunk = (TileY / ChunkTiles) * GroundChunksX + TileX / ChunkTiles;
	if (!GroundChunks.IsValidIndex(Chunk) || !Terrain.IsValidIndex(Chunk) || !Terrain[Chunk])
	{
		return;
	}
	TSet<int32>& Holes = GroundHoles[Chunk];
	const int32 Key = TileY * GroundField.TilesX() + TileX;
	if (bActive == Holes.Contains(Key))
	{
		return;
	}
	if (bActive)
	{
		Holes.Add(Key);
	}
	else
	{
		Holes.Remove(Key);
	}
	UProceduralMeshComponent* Mesh = Terrain[Chunk];
	if (Holes.IsEmpty())
	{
		Mesh->ClearMeshSection(1);
		Mesh->SetMeshSectionVisible(0, true);
		return;
	}
	const ContentionTerrain::FChunk& C = GroundChunks[Chunk];
	const int32 X0 = (Chunk % GroundChunksX) * 64;
	const int32 Y0 = (Chunk / GroundChunksX) * 64;
	const int32 Steps = static_cast<int32>(Surface.Steps);
	const int32 CellsX = FMath::Min<int32>(64, static_cast<int32>(GroundField.Width()) - X0) * Steps;
	const int32 CellsY = FMath::Min<int32>(64, static_cast<int32>(GroundField.Height()) - Y0) * Steps;
	const int32 TilesX = GroundField.TilesX();
	const TArray<int32> Triangles = ContentionGroundDamage::TrianglesWithHoles(C.Triangles, X0, Y0, CellsX, CellsY,
		[&](int32 TX, int32 TY) { return Holes.Contains(TY * TilesX + TX); }, Steps);
	Mesh->CreateMeshSection_LinearColor(1, C.Vertices, Triangles, C.Normals, C.Uv0, C.Uv1, C.Uv2, C.Uv3, C.Colours, {}, /*bCreateCollision=*/false);
	Mesh->SetMaterial(1, GroundMaterialFor(Chunk));
	Mesh->SetMeshSectionVisible(0, false);
}

void AContentionMapView::DemoGroundCell(int32 X, int32 Y, int32 Cm)
{
	if (GroundField.Set(X, Y, Cm))
	{
		GroundQueue.AddCell(GroundField, X, Y);
	}
	const simcore::GameplayGrid* Grid = SimSubsystem() ? SimSubsystem()->GetGrid() : nullptr;
	if (!Grid)
	{
		return;
	}
	const float XM = (static_cast<float>(X) + 0.5f) * static_cast<float>(simcore::kCellSizeM);
	const float YM = (static_cast<float>(Y) + 0.5f) * static_cast<float>(simcore::kCellSizeM);
	UE_LOG(LogContention, Display, TEXT("Contention.GroundDemo: cell %d,%d %d cm: drawn ground at its centre %.3f m (coarse %.3f m), %d tiles waiting"),
		X, Y, Cm, DrawnGroundM(XM, YM), GroundM(*Grid, XM, YM), GroundQueue.Num());
}

namespace
{
// Contention.GroundDemo <cell x> <cell y> <cm> [<cell x> <cell y> <cm> ...]: look-dev only. Gives cells a ground offset (-30 crater,
// -100 crater_large, 40 spill) the way the sim's would arrive, to check the tiles, the seams and where units stand, without a fight.
FAutoConsoleCommandWithWorldAndArgs GroundDemoCommand(TEXT("Contention.GroundDemo"),
	TEXT("Contention.GroundDemo <cell x> <cell y> <cm> ...: give cells a demo ground offset (look-dev)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		if (!World || Args.IsEmpty() || Args.Num() % 3 != 0)
		{
			UE_LOG(LogContention, Warning, TEXT("Contention.GroundDemo <cell x> <cell y> <cm> ..."));
			return;
		}
		for (TActorIterator<AContentionMapView> It(World); It; ++It)
		{
			for (int32 K = 0; K + 2 < Args.Num(); K += 3)
			{
				It->DemoGroundCell(FCString::Atoi(*Args[K]), FCString::Atoi(*Args[K + 1]), FCString::Atoi(*Args[K + 2]));
			}
		}
	}));
} // namespace
