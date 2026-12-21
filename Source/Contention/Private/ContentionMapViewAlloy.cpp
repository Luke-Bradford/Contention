#include "Contention.h"
#include "ContentionAlloy.h"
#include "ContentionBattleView.h"
#include "ContentionBuildingModel.h"
#include "ContentionCoords.h"
#include "ContentionMapMesh.h"
#include "ContentionMapView.h"
#include "ContentionSimSubsystem.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ProceduralMeshComponent.h"
#include "simcore/map.h"

// Codex's Alloy west-lane trial on Brodek Vale (#1284; tools/art/court/ALLOY.md): the map view's and the battle view's sides of
// ContentionAlloy, and the console switches. Presentation only (CLAUDE.md rule 3): the sim reads none of it.
//
//   Contention.Alloy [0|1|2|3]   bit 1: the lane's landform and the trial ground material; bit 2: the ADC paint. No argument: report.
//   Contention.AlloySteps 8|16   the fine strip's steps per 2 m cell: 25 cm or 12.5 cm (Codex's nodes; the default)
//   Contention.AlloyNearM <m>    the camera distance within which the strip is drawn finely (0..1000, default 100)

using ContentionCoords::CmPerMetre;
namespace CA = ContentionAlloy;

namespace
{
// tools/unreal/setup_vale_alloy.py builds these; the ground material's strip parameters are its AlloyStrip and AlloyArea.
const TCHAR* const AlloyGroundPath = TEXT("/Game/Environment/Vale/M_ValeGround_Alloy.M_ValeGround_Alloy");
const FName AlloyStripName(TEXT("AlloyStrip"));
const FName AlloyAreaName(TEXT("AlloyArea"));

// Whole numbers only, at most four digits (no sign, no exponent: LexTryParseString alone takes "1x" as 1).
bool ParseWhole(const FString& Arg, int32 Max, int32& Out)
{
	if (Arg.IsEmpty() || Arg.Len() > 4)
	{
		return false;
	}
	for (const TCHAR Ch : Arg)
	{
		if (Ch < TEXT('0') || Ch > TEXT('9'))
		{
			return false;
		}
	}
	Out = FCString::Atoi(*Arg);
	return Out <= Max;
}

#if !UE_BUILD_SHIPPING
FAutoConsoleCommandWithWorldAndArgs AlloyCommand(TEXT("Contention.Alloy"),
	TEXT("Contention.Alloy [0|1|2|3]: Codex's Alloy west-lane trial on Brodek Vale (#1284). Bit 1: the lane's landform and the trial "
		 "ground material; bit 2: the ADC paint. No argument logs the trial's state, tiles, triangles and timings."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		int32 Mode = 0;
		if (!World || Args.Num() > 1 || (Args.Num() == 1 && !ParseWhole(Args[0], 3, Mode)))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.Alloy [0|1|2|3] (bit 1 ground, bit 2 ADC paint)"));
			return;
		}
		for (TActorIterator<AContentionMapView> It(World); It; ++It)
		{
			FString Error;
			if (Args.Num() == 1 && !It->SetValeAlloyGround((Mode & 1) != 0, Error))
			{
				UE_LOG(LogContention, Warning, TEXT("Contention.Alloy %d: ground not changed: %s"), Mode, *Error);
			}
			UE_LOG(LogContention, Display, TEXT("Contention.Alloy%s ground: %s"), Args.Num() == 1 ? *FString::Printf(TEXT(" %d"), Mode) : TEXT(""),
				*It->DescribeValeAlloy());
		}
		for (TActorIterator<AContentionBattleView> It(World); It; ++It)
		{
			FString Error;
			if (Args.Num() == 1 && !It->SetAlloyPaint((Mode & 2) != 0, Error))
			{
				UE_LOG(LogContention, Warning, TEXT("Contention.Alloy %d: paint not changed: %s"), Mode, *Error);
			}
			UE_LOG(LogContention, Display, TEXT("Contention.Alloy%s paint: %s"), Args.Num() == 1 ? *FString::Printf(TEXT(" %d"), Mode) : TEXT(""),
				*It->AlloyPaintSummary());
		}
	}));

FAutoConsoleCommandWithWorldAndArgs AlloyStepsCommand(TEXT("Contention.AlloySteps"),
	TEXT("Contention.AlloySteps <8|16>: the Alloy trial's fine strip, vertex steps per 2 m cell: 8 is 25 cm, 16 is 12.5 cm (Codex's nodes)."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		int32 Steps = 0;
		if (!World || Args.Num() != 1 || !ParseWhole(Args[0], CA::StepsFine, Steps) || (Steps != CA::StepsFine && Steps != CA::StepsCoarse))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.AlloySteps <%d|%d>"), CA::StepsCoarse, CA::StepsFine);
			return;
		}
		for (TActorIterator<AContentionMapView> It(World); It; ++It)
		{
			It->SetValeAlloySteps(Steps);
			UE_LOG(LogContention, Display, TEXT("Contention.AlloySteps %d: %s"), Steps, *It->DescribeValeAlloy());
		}
	}));

FAutoConsoleCommandWithWorldAndArgs AlloyNearCommand(TEXT("Contention.AlloyNearM"),
	TEXT("Contention.AlloyNearM <0..1000>: the Alloy trial's fine strip is drawn while the camera is within this many metres of it "
		 "(and until it is 20 m farther); beyond, the 1 m mesh with the material's normal-only passes."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World) {
		int32 NearM = 0;
		if (!World || Args.Num() != 1 || !ParseWhole(Args[0], 1000, NearM))
		{
			UE_LOG(LogContention, Warning, TEXT("usage: Contention.AlloyNearM <0..1000>"));
			return;
		}
		for (TActorIterator<AContentionMapView> It(World); It; ++It)
		{
			It->SetValeAlloyNearM(static_cast<float>(NearM));
			UE_LOG(LogContention, Display, TEXT("Contention.AlloyNearM %d: %s"), NearM, *It->DescribeValeAlloy());
		}
	}));
#endif
} // namespace

void AContentionMapView::LoadValeAlloy()
{
	// Everything this owns, reset first: a second BeginPlay on this actor must not keep the last map's.
	const bool bWasOn = bAlloyGround;
	Alloy.Reset();
	AlloyMissing.Reset();
	bAlloyGround = false;
	bAlloyFine = false;
	AlloyCameraM = -1.f;
	AlloyChunks.Reset();
	AlloyMid = nullptr;
	AlloyStripTexture = nullptr;
	AlloyTileBuilds = 0;
	AlloyFineSwitches = 0;
	AlloyWorstTileMs = 0.f;
	// #1285: the Strike soil trial's tiles belong to the strip loaded here.
	TreadTilesPending.Reset();
	TreadTileNext.Reset();
	TreadTileBuilds = 0;
	TreadTilesSunk = 0;
	TreadWorstTileMs = 0.f;
	TreadDeepestMm = 0.f;
	if (bWasOn)
	{
		// No component keeps the old trial instance: every chunk and tile that exists now goes back to the default material
		// (GroundMaterialFor with bAlloyGround false). The chunks BuildTerrain makes after this call start on it too
		// (`Mesh->SetMaterial(0, TerrainDrawMaterial);`), and its `GroundSimPtr = nullptr;` makes the next SyncGround destroy
		// every ground tile (`Tile.Value->DestroyComponent();`).
		ApplyGroundMaterials();
	}
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	if (!Sim || !Sim->GetMap() || Sim->GetMap()->id != TCHAR_TO_UTF8(ContentionBuildingModel::ValeMapId))
	{
		AlloyMissing = TEXT("not Brodek Vale");
		return;
	}
	const double Start = FPlatformTime::Seconds();
	const FString File = FPaths::ProjectContentDir() / CA::ContentFile;
	TArray<uint8> Raw;
	FString Error;
	TSharedPtr<CA::FLandform> Loaded = MakeShared<CA::FLandform>();
	if (!FFileHelper::LoadFileToArray(Raw, *File, FILEREAD_Silent))
	{
		AlloyMissing = FString::Printf(TEXT("%s is missing (tools/unreal/setup_vale_alloy.py writes it from Codex's lane.bin)"), *File);
	}
	else if (!Loaded->Load(MoveTemp(Raw), Error))
	{
		AlloyMissing = FString::Printf(TEXT("%s: %s"), *File, *Error);
	}
	if (!AlloyMissing.IsEmpty())
	{
		// The fallback: the ground is drawn as without the trial, and Contention.Alloy says why it cannot turn the ground on.
		UE_LOG(LogContention, Display, TEXT("Map view: Alloy lane trial unavailable: %s"), *AlloyMissing);
		return;
	}
	const FBox2f B = Loaded->Bounds();
	const FVector2f Mid = B.GetCenter();
	AlloyGroundCm = Surface.At(Mid.X, Mid.Y) * CmPerMetre + ContentionMapMesh::GroundLiftCm;
	Alloy = Loaded;
	UE_LOG(LogContention, Display, TEXT("Map view: Alloy lane profile: %d nodes offset over x %.2f..%.2f y %.2f..%.2f, %d ground tiles, read in %.0f ms (off until Contention.Alloy)"),
		Alloy->NonZeroNodes(), B.Min.X, B.Max.X, B.Min.Y, B.Max.Y, Alloy->Tiles().Num(), (FPlatformTime::Seconds() - Start) * 1000.0);
}

bool AContentionMapView::SetValeAlloyGround(bool bOn, FString& Error)
{
	if (!bOn)
	{
		if (bAlloyGround)
		{
			bAlloyGround = false;
			bAlloyFine = false;
			ApplyGroundMaterials();
			QueueAlloyTiles(); // drawn coarse again (or as a crater's tile alone)
		}
		return true;
	}
	if (!Alloy)
	{
		Error = AlloyMissing.IsEmpty() ? FString(TEXT("no profile")) : AlloyMissing;
		return false;
	}
	if (!ValeGroundMid)
	{
		Error = TEXT("no Vale ground instance in this view (the ground material without the traffic reader)");
		return false;
	}
	UMaterialInterface* Trial = LoadObject<UMaterialInterface>(nullptr, AlloyGroundPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	UTexture* Probe = nullptr;
	if (!Trial || !Trial->GetTextureParameterValue(FHashedMaterialParameterInfo(AlloyStripName), Probe))
	{
		Error = FString::Printf(TEXT("%s is not imported or has no %s (tools/unreal/setup_vale_alloy.py)"), AlloyGroundPath, *AlloyStripName.ToString());
		return false;
	}
	if (!AlloyStripTexture)
	{
		AlloyStripTexture = CA::MakeStripTexture(this, CA::StripMips(Alloy->StripTexels()));
	}
	if (!AlloyMid || AlloyMid->Parent != Trial)
	{
		AlloyMid = UMaterialInstanceDynamic::Create(Trial, this);
	}
	// This view's ground parameters as they are now (the maps drawn, the traffic mask, the tread layer); the setters keep both after.
	AlloyMid->CopyParameterOverrides(ValeGroundMid);
	AlloyMid->SetTextureParameterValue(AlloyStripName, AlloyStripTexture);
	AlloyMid->SetVectorParameterValue(AlloyAreaName, CA::StripArea());
	if (AlloyChunks.IsEmpty() && GroundChunksX > 0)
	{
		const FBox2f Reach(FVector2f(CA::ReachWestM, CA::ReachSouthM), FVector2f(CA::ReachEastM, CA::ReachNorthM));
		const float ChunkM = 64.f * static_cast<float>(simcore::kCellSizeM);
		for (int32 Chunk = 0; Chunk < GroundChunks.Num(); ++Chunk)
		{
			const FVector2f Low(static_cast<float>(Chunk % GroundChunksX) * ChunkM, static_cast<float>(Chunk / GroundChunksX) * ChunkM);
			if (Reach.Intersect(FBox2f(Low, Low + FVector2f(ChunkM, ChunkM))))
			{
				AlloyChunks.Add(Chunk);
			}
		}
	}
	if (!bAlloyGround)
	{
		bAlloyGround = true;
		bAlloyFine = false;
		AlloyCameraM = -1.f;
		ApplyGroundMaterials();
		SyncAlloy(); // the camera's distance now, and the fine strip queued if it is near
	}
	return true;
}

bool AContentionMapView::SetValeAlloySteps(int32 Steps)
{
	if (Steps != CA::StepsFine && Steps != CA::StepsCoarse)
	{
		return false;
	}
	if (Steps != AlloySteps)
	{
		AlloySteps = Steps;
		QueueAlloyTiles();
	}
	return true;
}

void AContentionMapView::SetValeAlloyNearM(float NearM)
{
	AlloyNearM = FMath::Max(NearM, 0.f);
	SyncAlloy();
}

void AContentionMapView::SyncAlloy()
{
	if (!bAlloyGround || !Alloy)
	{
		return;
	}
	const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!Camera)
	{
		return;
	}
	AlloyCameraM = CA::CameraDistanceM(Alloy->Bounds(), AlloyGroundCm, Camera->GetCameraLocation());
	const bool bWant = CA::WantFine(bAlloyFine, AlloyCameraM, AlloyNearM);
	if (bWant != bAlloyFine)
	{
		bAlloyFine = bWant;
		++AlloyFineSwitches;
		QueueAlloyTiles();
		UE_LOG(LogContention, Display, TEXT("Alloy: fine strip %s (camera %.0f m from it, near %.0f m)"), bWant ? TEXT("in") : TEXT("out"),
			AlloyCameraM, AlloyNearM);
	}
}

bool AContentionMapView::AlloyTileFine(int32 TileX, int32 TileY) const
{
	return bAlloyGround && bAlloyFine && Alloy && Alloy->HasTile(TileX, TileY);
}

void AContentionMapView::QueueAlloyTiles()
{
	if (!Alloy || GroundField.TilesX() <= 0)
	{
		return;
	}
	for (const FIntPoint& T : Alloy->Tiles())
	{
		if (T.X < GroundField.TilesX() && T.Y < GroundField.TilesY())
		{
			GroundQueue.AddTile(T.X, T.Y, GroundField.TilesX());
		}
	}
}

int32 AContentionMapView::ChunkOfTile(int32 TileX, int32 TileY) const
{
	const int32 ChunkTiles = 64 / ContentionGroundDamage::TileCells;
	return (TileY / ChunkTiles) * GroundChunksX + TileX / ChunkTiles;
}

UMaterialInterface* AContentionMapView::GroundMaterialFor(int32 Chunk) const
{
	return bAlloyGround && AlloyMid && AlloyChunks.Contains(Chunk) ? static_cast<UMaterialInterface*>(AlloyMid) : TerrainDrawMaterial.Get();
}

void AContentionMapView::ApplyGroundMaterials()
{
	for (int32 Chunk = 0; Chunk < GroundChunks.Num() && Chunk < Terrain.Num(); ++Chunk)
	{
		if (UProceduralMeshComponent* Mesh = Terrain[Chunk])
		{
			UMaterialInterface* M = GroundMaterialFor(Chunk);
			for (int32 Section = 0; Section < Mesh->GetNumSections(); ++Section)
			{
				Mesh->SetMaterial(Section, M);
			}
		}
	}
	const int32 TilesX = GroundField.TilesX();
	for (const auto& Tile : GroundTiles)
	{
		if (Tile.Value && TilesX > 0)
		{
			Tile.Value->SetMaterial(0, GroundMaterialFor(ChunkOfTile(Tile.Key % TilesX, Tile.Key / TilesX)));
		}
	}
}

FString AContentionMapView::DescribeValeAlloy() const
{
	if (!Alloy)
	{
		return FString::Printf(TEXT("unavailable: %s"), *AlloyMissing);
	}
	int32 Drawn = 0, Triangles = 0;
	const int32 TilesX = GroundField.TilesX();
	for (const auto& Tile : GroundTiles)
	{
		if (Tile.Value && TilesX > 0 && AlloyTileFine(Tile.Key % TilesX, Tile.Key / TilesX))
		{
			++Drawn;
			if (const FProcMeshSection* S = Tile.Value->GetProcMeshSection(0))
			{
				Triangles += S->ProcIndexBuffer.Num() / 3;
			}
		}
	}
	return FString::Printf(TEXT("%s; strip %s (camera %.0f m, near %.0f m); %d steps a cell (%.1f cm); %d of %d tiles drawn fine, %d triangles; "
								"%d tile builds, worst %.1f ms; %d switches; %d chunks on the trial material"),
		bAlloyGround ? TEXT("on") : TEXT("off"), bAlloyFine ? TEXT("fine") : TEXT("normal-only"), AlloyCameraM, AlloyNearM, AlloySteps,
		200.f / static_cast<float>(AlloySteps), Drawn, Alloy->Tiles().Num(), Triangles, AlloyTileBuilds, AlloyWorstTileMs,
		AlloyFineSwitches, bAlloyGround ? AlloyChunks.Num() : 0);
}
