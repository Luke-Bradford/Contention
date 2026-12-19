#include "ContentionMapView.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Contention.h"
#include "ContentionBuildingFire.h"
#include "ContentionConstruction.h"
#include "ContentionCoords.h"
#include "ContentionMapMesh.h"
#include "ContentionSimSubsystem.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "simcore/map.h"
#include "simcore/world.h"

// Buildings, props, walls and fences drawn by their construction records (#713, docs/design/construction.md 7.3, 8.2, 9.2): the
// map view's side of ContentionConstruction. Every step drawn here is triggered by sim state (a building's state and fire stage, a
// prop's or a cell's state); the records only say what it is made of (CLAUDE.md rule 3). Nothing is read back.

namespace
{
using ContentionCoords::CmPerMetre;

// tools/unreal/setup_construction_rubble.py: the ruin kit's solid material with its textures and a Tint as parameters.
const TCHAR* const RubbleParentPath = TEXT("/Game/Environment/Ruins/Rubble/M_RuinRubble.M_RuinRubble");

uint32 ColourKey(const FLinearColor& C)
{
	const FColor Q = C.QuantizeRound();
	return (static_cast<uint32>(Q.R) << 16) | (static_cast<uint32>(Q.G) << 8) | Q.B;
}
} // namespace

bool AContentionMapView::RecordLookFor(int32 Index, ContentionRuinKit::FRecordLook& Out) const
{
	Out = ContentionRuinKit::FRecordLook();
	if (!BuildingDraws.IsValidIndex(Index))
	{
		return false;
	}
	const FString& Id = BuildingDraws[Index].Spec.Id;
	const ContentionConstruction::FConstruction* Con = Constructions.Building(Id);
	if (!Con)
	{
		return false;
	}
	for (const ContentionConstruction::FMixPart& P : ContentionConstruction::BuildingMix(Constructions, Id))
	{
		ContentionConstruction::FLook Look;
		ContentionConstruction::LookOf(P.Material, Look); // an id without a look keeps the render family
		Out.Mix.Add({FName(*P.Material), Look.Family, P.Share});
	}
	// 8.2: charred timber where the roof or the floors burn and the sim's fire burnt it (the roof fell in: stage 3 on).
	const UContentionSimSubsystem* Sim = SimSubsystem();
	const simcore::World* World = Sim ? Sim->GetSim() : nullptr;
	const int32 Stage = World && static_cast<uint32>(Index) < World->buildingCount() ? World->buildingFireStage(static_cast<uint32>(Index)) : 0;
	Out.bCharred = ContentionConstruction::TimberRoofOrFloor(Constructions.Records, *Con) && ContentionBuildingFire::RoofGone(Stage);
	return true;
}

void AContentionMapView::GetCollapseDust(int32 Index, TArray<FLinearColor>& Out) const
{
	Out.Reset();
	const ContentionConstruction::FConstruction* Con = BuildingDraws.IsValidIndex(Index) ? Constructions.Building(BuildingDraws[Index].Spec.Id) : nullptr;
	if (!Con)
	{
		return;
	}
	for (const FString& M : ContentionConstruction::DustOrder(Constructions.Records, *Con))
	{
		ContentionConstruction::FLook Look;
		if (ContentionConstruction::LookOf(M, Look))
		{
			Out.Add(FLinearColor::FromSRGBColor(Look.Dust));
		}
	}
}

UMaterialInterface* AContentionMapView::RubbleMaterial(ContentionRuinKit::EFamily Family, FName Material)
{
	ContentionConstruction::FLook Look;
	if (!ContentionConstruction::LookOf(Material.ToString(), Look) || Look.Tint.Equals(FLinearColor::White))
	{
		return nullptr; // no tint: the kit's own material draws it
	}
	const FString Key = FString::Printf(TEXT("%s/%s"), ContentionRuinKit::FamilyName(Family), *Material.ToString());
	if (const TObjectPtr<UMaterialInstanceDynamic>* Found = RubbleMaterials.Find(Key))
	{
		return *Found;
	}
	if (RubbleMissing.Contains(Key))
	{
		return nullptr;
	}
	if (RubbleMaterialState < 0)
	{
		RubbleParent = LoadObject<UMaterialInterface>(nullptr, RubbleParentPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
		RubbleMaterialState = RubbleParent ? 1 : 0;
		if (!RubbleParent)
		{
			UE_LOG(LogContention, Warning, TEXT("Map view: %s is not built (run tools/unreal/setup_construction_rubble.py): heaps keep their kit family's colour"),
				RubbleParentPath);
		}
	}
	if (RubbleMaterialState == 0)
	{
		return nullptr;
	}
	const TCHAR* FamilyId = ContentionRuinKit::FamilyName(Family);
	const auto Texture = [FamilyId](const TCHAR* Map) {
		const FString Path = FString::Printf(TEXT("/Game/Environment/Ruins/Textures/T_Ruin_%s_%s.T_Ruin_%s_%s"), FamilyId, Map, FamilyId, Map);
		return LoadObject<UTexture2D>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	};
	UTexture2D* Colour = Texture(TEXT("basecolor"));
	UTexture2D* Normal = Texture(TEXT("normal"));
	UTexture2D* Orm = Texture(TEXT("orm"));
	const FString OriginalPath = FString::Printf(TEXT("/Game/Environment/Ruins/Materials/M_Ruin_%s.M_Ruin_%s"), FamilyId, FamilyId);
	UMaterialInterface* Original = LoadObject<UMaterialInterface>(nullptr, *OriginalPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Colour || !Normal || !Orm || !Original)
	{
		RubbleMissing.Add(Key);
		UE_LOG(LogContention, Warning, TEXT("Map view: the %s ruin kit's textures or material are not imported (tools/unreal/setup_ruins.py): %s heaps keep the kit's colour"),
			FamilyId, *Material.ToString());
		return nullptr;
	}
	UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(RubbleParent, this, *FString::Printf(TEXT("MID_Rubble_%s_%s"), FamilyId, *Material.ToString()));
	Mid->SetTextureParameterValue(TEXT("BaseColor"), Colour);
	Mid->SetTextureParameterValue(TEXT("Normal"), Normal);
	Mid->SetTextureParameterValue(TEXT("ORM"), Orm);
	Mid->SetVectorParameterValue(TEXT("Tint"), Look.Tint);
	RubbleMaterials.Add(Key, Mid);
	RubbleOriginals.Add(Mid, Original);
	return Mid;
}

UInstancedStaticMeshComponent* AContentionMapView::RubbleBlocksIn(const FLinearColor& Colour)
{
	TObjectPtr<UInstancedStaticMeshComponent>& Blocks = RubbleByColour.FindOrAdd(ColourKey(Colour));
	if (!Blocks)
	{
		Blocks = NewBlocks(Colour);
	}
	return Blocks;
}

void AContentionMapView::BuildLineRubbleColours()
{
	WallRubbleColour.Reset();
	FenceRubbleColour.Reset();
	if (Constructions.Assets.IsEmpty())
	{
		return;
	}
	const auto ColourOfAsset = [this](const FString& Asset, FLinearColor& Out) {
		const ContentionConstruction::FConstruction* Con = Constructions.Asset(Asset);
		const ContentionConstruction::FWall* Wall = Con ? Constructions.Records.Walls.Find(ContentionConstruction::StructureWall(Constructions.Records, *Con)) : nullptr;
		if (!Wall)
		{
			return false;
		}
		Out = ContentionConstruction::BlockColour(Wall->Structure);
		return true;
	};
	for (const TPair<FString, FString>& W : ContentionDressing::WallAssets(Plan, Layout))
	{
		FLinearColor Colour;
		const TArray<FIntPoint>* Cells = Layout.Cells.Find(W.Key);
		if (Cells && ColourOfAsset(W.Value, Colour))
		{
			for (const FIntPoint& C : *Cells)
			{
				WallRubbleColour.Add(C, Colour);
			}
		}
	}
	const UContentionSimSubsystem* Sim = SimSubsystem();
	const simcore::LoadedMap* Map = Sim ? Sim->GetMap() : nullptr;
	if (Map)
	{
		for (const simcore::MapProp& Prop : Map->props)
		{
			FLinearColor Colour;
			if (Prop.type == simcore::Feature::Fence && ColourOfAsset(UTF8_TO_TCHAR(Prop.asset.c_str()), Colour))
			{
				for (const simcore::CellXY& C : Prop.cells)
				{
					FenceRubbleColour.Add(FIntPoint(static_cast<int32>(C.x), static_cast<int32>(C.y)), Colour);
				}
			}
		}
	}
	UE_LOG(LogContention, Display, TEXT("Map view: construction rubble colours for %d wall cells and %d fence cells"), WallRubbleColour.Num(),
		FenceRubbleColour.Num());
}

FLinearColor AContentionMapView::LineRubbleColour(FIntPoint Cell, simcore::DestructionClass Class) const
{
	const TMap<FIntPoint, FLinearColor>& Colours = Class == simcore::DestructionClass::Fence ? FenceRubbleColour : WallRubbleColour;
	const FLinearColor* Found = Colours.Find(Cell);
	return Found ? *Found : FLinearColor(0.2f, 0.18f, 0.16f); // the rubble grey of a cell with no record
}

void AContentionMapView::LayPropRubble(int32 Index, const FString& StateId)
{
	FPropDraw& P = PropDraws[Index];
	const bool bHoled = StateId == TEXT("holed");
	const bool bFlat = StateId == TEXT("flattened");
	const ContentionConstruction::FConstruction* Con = Constructions.Asset(P.Asset);
	if ((!bHoled && !bFlat) || !Con || P.Laid.Contains(StateId))
	{
		return;
	}
	// construction.md 9.2: holed draws the walls' holed step (a few pieces of the wall at its foot), flattened the ruined step (a heap
	// of what it was built of round the squashed mesh, by the mix's shares).
	TArray<ContentionConstruction::FMixPart> Mix = ContentionConstruction::RubbleMix(Constructions.Records, *Con);
	if (Mix.IsEmpty())
	{
		return;
	}
	if (bHoled)
	{
		Mix.SetNum(1); // the structure material alone
		Mix[0].Share = 1.f;
	}
	const UContentionSimSubsystem* Sim = SimSubsystem();
	const simcore::GameplayGrid* Grid = Sim ? Sim->GetGrid() : nullptr;
	if (!Grid)
	{
		return;
	}
	FRandomStream R(static_cast<int32>(static_cast<uint32>(P.SimProp) * 2654435761u ^ (bFlat ? 0x5bd1e995u : 0x1b873593u)));
	const int32 Count = bFlat ? 14 : 4;
	TMap<uint32, TPair<FLinearColor, TArray<FTransform>>> ByColour;
	for (int32 K = 0; K < Count; ++K)
	{
		const FString Material = ContentionConstruction::PickMaterial(Mix, R.FRand());
		const FLinearColor Colour = ContentionConstruction::BlockColour(Material);
		const float A = R.FRandRange(0.f, UE_TWO_PI);
		const float D = P.RadiusM * (bFlat ? R.FRandRange(0.f, 1.15f) : R.FRandRange(0.9f, 1.2f));
		const float X = P.CentreM.X + FMath::Cos(A) * D;
		const float Y = P.CentreM.Y + FMath::Sin(A) * D;
		// Boards and sheets lie as long thin slabs; masonry as chunks.
		const bool bSlab = Material.Contains(TEXT("timber")) || Material.Contains(TEXT("sheet")) || Material.Contains(TEXT("felt"));
		const FVector Size = bSlab ? FVector(R.FRandRange(0.8f, 1.6f), R.FRandRange(0.12f, 0.3f), 0.04f)
								   : FVector(R.FRandRange(0.2f, 0.5f), R.FRandRange(0.15f, 0.4f), R.FRandRange(0.1f, 0.3f));
		const FTransform At(FRotator(R.FRandRange(-10.f, 10.f), R.FRandRange(0.f, 360.f), R.FRandRange(-10.f, 10.f)),
			ContentionCoords::ToWorld(X, Y, (GroundM(*Grid, X, Y) + Size.Z * 0.4f) * CmPerMetre + ContentionMapMesh::GroundLiftCm), Size);
		TPair<FLinearColor, TArray<FTransform>>& Group = ByColour.FindOrAdd(ColourKey(Colour));
		Group.Key = Colour;
		Group.Value.Add(At);
	}
	P.Laid.Add(StateId); // laid once: the state can be drawn again (a redraw) without a second heap
	ByColour.KeySort([](uint32 A, uint32 B) { return A < B; });
	for (TPair<uint32, TPair<FLinearColor, TArray<FTransform>>>& Group : ByColour)
	{
		RubbleBlocksIn(Group.Value.Key)->AddInstances(Group.Value.Value, false, true);
	}
	UE_LOG(LogContention, Display, TEXT("Map view: prop %d (%s) %s by its construction: %d pieces in %d colours (%s)"), P.SimProp, *P.Asset, *StateId,
		Count, ByColour.Num(), *ContentionConstruction::Describe(*Con));
}
