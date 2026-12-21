#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Contention.h"
#include "ContentionGroundDamage.h"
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

int32 AContentionMapView::PressTreadPlants(TFunctionRef<float(FVector2f AtM)> Pressure, TConstArrayView<FBox2f> Inked, TConstArrayView<FBox2f> Cleared,
	const FTreadStems* Stems)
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
	const auto Shape = [this, &Moved](int32 Plant, uint8 Level, bool bStrike, bool bLaid) {
		FTreadPlant& P = TreadPlants[Plant];
		UHierarchicalInstancedStaticMeshComponent* Hism = P.Hism.Get();
		bLaid = bLaid && Level > 0;
		bStrike = bStrike && Level > 0;
		const bool bTurn = bLaid && (!P.bLaid || P.LaidYawRad != P.BrushYawRad);
		if ((P.Level == Level && P.bStrike == bStrike && P.bLaid == bLaid && !bTurn) || !Hism)
		{
			return;
		}
		TreadPressed += (Level > 0 ? 1 : 0) - (P.Level > 0 ? 1 : 0);
		P.Level = Level;
		P.bStrike = bStrike;
		P.bLaid = bLaid;
		P.LaidYawRad = bLaid ? P.BrushYawRad : 0.f;
		Moved.FindOrAdd(Hism).Add(Plant); // a clump stood and pressed again in one call is sent twice, its last shape both times
	};
	for (const int32 Page : Stand)
	{
		if (const TArray<int32>* Plants = TreadPlantPages.Find(Page))
		{
			for (const int32 Plant : *Plants)
			{
				TreadPlants[Plant].Brush = 0; // a brush lasts as long as the page it lies on
				Shape(Plant, 0, false, false);
			}
		}
	}
	if (Stems)
	{
		// #1285: each observed pose brushes the clumps within 5 m of it (StrikeBrush's gate), on the pages that box reaches.
		for (const FVector3d& Pose : Stems->Poses)
		{
			constexpr float PageM = static_cast<float>(ContentionTread::PageTexels) / ContentionTread::TexelsPerM;
			const FVector2f At(static_cast<float>(Pose.X), static_cast<float>(Pose.Y));
			const int32 PX0 = FMath::FloorToInt32((At.X - 5.f) / PageM), PX1 = FMath::FloorToInt32((At.X + 5.f) / PageM);
			const int32 PY0 = FMath::FloorToInt32((At.Y - 5.f) / PageM), PY1 = FMath::FloorToInt32((At.Y + 5.f) / PageM);
			for (int32 PY = PY0; PY <= PY1; ++PY)
			{
				for (int32 PX = PX0; PX <= PX1; ++PX)
				{
					const int32 Page = ContentionTread::PageKey(FVector2f((PX + 0.5f) * PageM, (PY + 0.5f) * PageM));
					const TArray<int32>* Plants = TreadPlantPages.Find(Page);
					if (!Plants)
					{
						continue;
					}
					bool bAny = false;
					for (const int32 Plant : *Plants)
					{
						FTreadPlant& P = TreadPlants[Plant];
						const ContentionTread::FBrush B = ContentionTread::StrikeBrush(P.AtM, static_cast<float>(P.Base.GetScale3D().X), Pose.X, Pose.Y, Pose.Z);
						const uint8 Level = static_cast<uint8>(FMath::Clamp(FMath::RoundToInt32(B.Load * 255.f), 0, 255));
						if (Level > P.Brush)
						{
							P.Brush = Level;
							P.BrushYawRad = static_cast<float>(B.HeadingRad);
							bAny = true;
							++TreadBrushes;
						}
					}
					if (bAny)
					{
						Press.AddUnique(Page);
					}
				}
			}
		}
	}
	for (const int32 Page : Press)
	{
		if (const TArray<int32>* Plants = TreadPlantPages.Find(Page))
		{
			for (const int32 Plant : *Plants)
			{
				const FTreadPlant& P = TreadPlants[Plant];
				if (!Stems)
				{
					const float Force = Pressure(P.AtM);
					Shape(Plant, Force > ContentionTread::BendFrom ? static_cast<uint8>(FMath::Clamp(FMath::RoundToInt32(Force * PressSteps), 1, 16)) : 0,
						false, false);
					continue;
				}
				// The Strike stems: nothing where the page holds no retained ink (the brush lasts only with it).
				const float Load = Stems->HasPage(P.AtM)
					? ContentionTread::StrikeLoad(ContentionTread::StrikeWheel(Pressure, P.AtM, static_cast<float>(P.Base.GetScale3D().X)), P.Brush / 255.f)
					: 0.f;
				const uint8 Level = Load > ContentionTread::BendFrom ? static_cast<uint8>(FMath::Clamp(FMath::RoundToInt32(Load * PressSteps), 1, 16)) : 0;
				Shape(Plant, Level, true, Load > ContentionTread::StrikeLayFrom);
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
			At.SetScale3D(P.Base.GetScale3D() * (P.bStrike ? ContentionTread::StrikeScale(P.Level / PressSteps) : ContentionTread::BendScale(P.Level / PressSteps)));
			if (P.bLaid)
			{
				// Laid along the belt (strike_study.Passage.plant: "angle = direction if load > .55"): the clump's yaw is the pose's
				// heading, in Unreal's frame (map yaw reflected, as the planting places it).
				At.SetRotation(FRotator(0.f, -FMath::RadiansToDegrees(P.LaidYawRad), 0.f).Quaternion());
			}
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

void AContentionMapView::QueueTreadTiles(TConstArrayView<FBox2f> Ink, TConstArrayView<FBox2f> Cleared)
{
	const int32 TilesX = GroundField.TilesX(), TilesY = GroundField.TilesY();
	if (TilesX <= 0 || !Alloy)
	{
		return;
	}
	const float TileM = static_cast<float>(ContentionGroundDamage::TileCells) * static_cast<float>(simcore::kCellSizeM);
	// A vertex's depth reads texels up to 1/32 m + 2 texels (StrikeDepthM over FLayer::Pressure) from it: ink that near a tile's edge
	// sinks the next tile's edge too.
	constexpr float Reach = 1.f / 32.f + 2.f / ContentionTread::TexelsPerM + 0.01f;
	for (const TConstArrayView<FBox2f> List : {Ink, Cleared})
	{
		for (const FBox2f& B : List)
		{
			const int32 X0 = FMath::Max(0, FMath::FloorToInt32((B.Min.X - Reach) / TileM)), X1 = FMath::Min(TilesX - 1, FMath::FloorToInt32((B.Max.X + Reach) / TileM));
			const int32 Y0 = FMath::Max(0, FMath::FloorToInt32((B.Min.Y - Reach) / TileM)), Y1 = FMath::Min(TilesY - 1, FMath::FloorToInt32((B.Max.Y + Reach) / TileM));
			for (int32 TY = Y0; TY <= Y1; ++TY)
			{
				for (int32 TX = X0; TX <= X1; ++TX)
				{
					if (Alloy->HasTile(TX, TY))
					{
						TreadTilesPending.Add(TY * TilesX + TX);
					}
				}
			}
		}
	}
}

FString AContentionMapView::TreadTileSummary() const
{
	return FString::Printf(TEXT("sunk tiles: %d builds (%d with ground sunk, deepest %.0f mm), worst %.1f ms, %d waiting"), TreadTileBuilds,
		TreadTilesSunk, TreadDeepestMm, TreadWorstTileMs, TreadTilesPending.Num());
}

void AContentionMapView::ClearTreadBrushes()
{
	for (FTreadPlant& P : TreadPlants)
	{
		P.Brush = 0;
	}
}

int32 AContentionMapView::StandTreadPlants()
{
	// #1285: every brush goes too, also on a page with no pressed clump (a brush on a page without retained ink is kept, not drawn).
	ClearTreadBrushes();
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
