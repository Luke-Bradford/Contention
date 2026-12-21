#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Contention.h"
#include "ContentionMapView.h"
#include "ContentionSimSubsystem.h"
#include "ContentionTread.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "simcore/grid.h"

// The map view's side of Codex's Ardent track contact (#1235, ContentionTread): what a print lands on, the Vale ground's tread pass,
// and the planting's grass pressed under fresh prints. Presentation only (rule 3): no collision, concealment, navigation or sim tree
// is touched (TREAD.md 6).

namespace
{
const FName TreadMaskName(TEXT("TreadMask"));
const FName TreadAreaName(TEXT("TreadArea"));
const FName TreadAmountName(TEXT("TreadAmount"));
// A clump is redrawn only when its pressure moves by a sixteenth.
constexpr float PressSteps = 16.f;
} // namespace

ContentionTread::EBed AContentionMapView::TreadBed(float XMetres, float YMetres) const
{
	const UContentionSimSubsystem* Sim = GetWorld() ? GetWorld()->GetSubsystem<UContentionSimSubsystem>() : nullptr;
	const simcore::GameplayGrid* Grid = Sim ? Sim->GetGrid() : nullptr;
	if (!Grid || !FMath::IsFinite(XMetres) || !FMath::IsFinite(YMetres))
	{
		return ContentionTread::EBed::None;
	}
	const simcore::CellXY C = simcore::cellOf({XMetres, YMetres});
	if (!Grid->inBounds(C.x, C.y))
	{
		return ContentionTread::EBed::None;
	}
	const uint8 Class = static_cast<uint8>(Grid->terrainAt(static_cast<uint32>(C.x), static_cast<uint32>(C.y)));
	bool bPloughed = false;
	if (Class == static_cast<uint8>(simcore::TerrainClass::Field) && Paint.Fits(*Grid))
	{
		// The dressing paint's field kind (0 fallow, 1/3 stubble, 2/3 ploughed, 1 winter wheat) at the nearest grid corner: a kind is
		// a label, never a blend (ContentionGroundDamage, ContentionTerrainMesh).
		constexpr float CellM = static_cast<float>(simcore::kCellSizeM);
		const int32 I = FMath::Clamp(FMath::RoundToInt32(XMetres / CellM), 0, static_cast<int32>(Paint.Width));
		const int32 J = FMath::Clamp(FMath::RoundToInt32(YMetres / CellM), 0, static_cast<int32>(Paint.Height));
		const float Kind = Paint.FieldKind[J * static_cast<int32>(Paint.Width + 1) + I];
		bPloughed = FMath::Abs(Kind - 2.f / 3.f) < 1.f / 6.f;
	}
	return ContentionTread::BedFor(Class, bPloughed, simcore::featureOfCell(Grid, C) != simcore::Feature::None);
}

bool AContentionMapView::HasTreadPass() const
{
	if (!ValeGroundMid)
	{
		return false;
	}
	if (bTreadPassProbe < 0)
	{
		float Probe = 0.f;
		bTreadPassProbe = ValeGroundMid->GetScalarParameterValue(FHashedMaterialParameterInfo(TreadAmountName), Probe) ? 1 : 0;
		UE_LOG(LogContention, Display, TEXT("Map view: Vale ground tread pass %s"), bTreadPassProbe
			? TEXT("present (#1235)") : TEXT("missing: rebuild M_ValeGround with tools/unreal/import_vale_ground.py; no track prints drawn"));
	}
	return bTreadPassProbe > 0;
}

void AContentionMapView::SetTreadPass(UTexture2D* Mask, const FLinearColor& Area, float Amount)
{
	if (!HasTreadPass())
	{
		return;
	}
	// #1284: the Alloy trial's instance draws the same layer, last (setup_vale_alloy.py keeps the tread pass at the end).
	for (UMaterialInstanceDynamic* Mid : {ValeGroundMid.Get(), AlloyMid.Get()})
	{
		if (!Mid)
		{
			continue;
		}
		if (Mask)
		{
			Mid->SetTextureParameterValue(TreadMaskName, Mask);
		}
		Mid->SetVectorParameterValue(TreadAreaName, Area);
		Mid->SetScalarParameterValue(TreadAmountName, Amount);
	}
}

int32 AContentionMapView::PressTreadPlants(TFunctionRef<float(FVector2f AtM)> Pressure, TConstArrayView<FBox2f> Inked, TConstArrayView<FBox2f> Cleared)
{
	// Pages first gathered once each: a box per page touched, many repeats in one tick.
	TArray<int32, TInlineAllocator<16>> Stand, Press;
	for (const FBox2f& B : Cleared)
	{
		Stand.AddUnique(ContentionTread::PageKey(B.GetCenter()));
	}
	for (const FBox2f& B : Inked)
	{
		Press.AddUnique(ContentionTread::PageKey(B.GetCenter()));
	}
	TMap<UHierarchicalInstancedStaticMeshComponent*, TArray<int32>> Moved;
	const auto Shape = [this, &Moved](int32 Plant, uint8 Level) {
		FTreadPlant& P = TreadPlants[Plant];
		UHierarchicalInstancedStaticMeshComponent* Hism = P.Hism.Get();
		if (P.Level == Level || !Hism)
		{
			return;
		}
		TreadPressed += (Level > 0 ? 1 : 0) - (P.Level > 0 ? 1 : 0);
		P.Level = Level;
		Moved.FindOrAdd(Hism).Add(Plant);
	};
	for (const int32 Page : Stand)
	{
		if (const TArray<int32>* Plants = TreadPlantPages.Find(Page))
		{
			for (const int32 Plant : *Plants)
			{
				Shape(Plant, 0);
			}
		}
	}
	for (const int32 Page : Press)
	{
		if (const TArray<int32>* Plants = TreadPlantPages.Find(Page))
		{
			for (const int32 Plant : *Plants)
			{
				const float Force = Pressure(TreadPlants[Plant].AtM);
				Shape(Plant, Force > ContentionTread::BendFrom ? static_cast<uint8>(FMath::Clamp(FMath::RoundToInt32(Force * PressSteps), 1, 16)) : 0);
			}
		}
	}
	int32 Count = 0;
	for (TPair<UHierarchicalInstancedStaticMeshComponent*, TArray<int32>>& M : Moved)
	{
		for (int32 K = 0; K < M.Value.Num(); ++K)
		{
			const FTreadPlant& P = TreadPlants[M.Value[K]];
			FTransform At = P.Base;
			At.SetScale3D(P.Base.GetScale3D() * ContentionTread::BendScale(P.Level / PressSteps));
			// #1279: never bMarkRenderStateDirty. UE 5.8's UpdateInstanceTransform already calls
			// "PrimitiveInstanceDataManager.TransformChanged(InstanceIndex);", which marks the component's render instances dirty, and
			// SendRenderInstanceData_Concurrent then sends only the changed instances to the existing proxy
			// ("GetWorld()->Scene->UpdatePrimitiveInstances(this);"). Marking the render state dirty recreated the whole proxy
			// instead: every clump of that grass component (about 5,000) left the scene and was added again, and a GPU frame two or
			// three frames later ran several ms long (the drive40 p95 rise). A press keeps the clump's location, so the HISM
			// updates its cluster tree in place rather than rebuilding it.
			M.Key->UpdateInstanceTransform(P.Index, At, /*bWorldSpace=*/false, /*bMarkRenderStateDirty=*/false, /*bTeleport=*/true);
		}
		Count += M.Value.Num();
	}
	return Count;
}

int32 AContentionMapView::StandTreadPlants()
{
	TArray<FBox2f> All;
	for (const TPair<int32, TArray<int32>>& Page : TreadPlantPages)
	{
		for (const int32 Plant : Page.Value)
		{
			if (TreadPlants[Plant].Level > 0)
			{
				All.Add(FBox2f(TreadPlants[Plant].AtM, TreadPlants[Plant].AtM));
				break;
			}
		}
	}
	if (All.IsEmpty())
	{
		return 0;
	}
	return PressTreadPlants([](FVector2f) { return 0.f; }, {}, All);
}
