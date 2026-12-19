#include "ContentionMapView.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Contention.h"
#include "ContentionAppearance.h"
#include "ContentionCoords.h"
#include "ContentionCivilFleet.h"
#include "ContentionDressing.h"
#include "ContentionMapMesh.h"
#include "ContentionProps.h"
#include "ContentionSimSubsystem.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"

// Map props (#307, docs/design/props.md 8): vehicles, sheds, piles, bales and fences from the map's prop list
// (simcore::MapProp), drawn on exactly the cells the sim gave each one. Dressed: the prop's asset mesh (SM_prop_<asset>_N,
// made by tools/unreal/dressing_meshes.py and setup_dressing.py) centred on its cells, fences as panels along them.
// Otherwise, or when a mesh is missing: one grey block a cell, fences a thin panel. Presentation only (rule 3).

namespace
{
using ContentionCoords::CmPerMetre;

// Props sink this far into the ground, so a slope never shows a gap under them.
constexpr float SinkCm = 4.f;
constexpr float GreyFenceThickM = 0.1f;
// Variants per asset looked for (SM_prop_<asset>_0 .. _N-1); the first gap ends the list.
constexpr int32 MaxVariants = 8;
} // namespace

void AContentionMapView::BuildProps()
{
	const UContentionSimSubsystem* Sim = GetWorld()->GetSubsystem<UContentionSimSubsystem>();
	const simcore::LoadedMap& Map = *Sim->GetMap();
	const simcore::GameplayGrid& Grid = *Sim->GetGrid();
	const simcore::DataTables& Data = *Sim->GetData();

	// Variants of one asset's mesh. Only dressed maps look; the components below hold the meshes they use.
	TMap<FString, TArray<UStaticMesh*>> Variants;
	// Returned by value (a few pointers): a reference into the map would dangle once a later Add rehashes it.
	auto MeshesFor = [&](const FString& Asset) -> TArray<UStaticMesh*> {
		if (const TArray<UStaticMesh*>* Found = Variants.Find(Asset))
		{
			return *Found;
		}
		TArray<UStaticMesh*>& Out = Variants.Add(Asset);
		for (int32 N = 0; bDressed && N < MaxVariants; ++N)
		{
			UStaticMesh* Mesh = DressingMesh(*FString::Printf(TEXT("prop_%s_%d"), *Asset, N));
			if (!Mesh)
			{
				break;
			}
			Out.Add(Mesh);
		}
		if (bDressed && Out.IsEmpty())
		{
			UE_LOG(LogContention, Warning, TEXT("Map view: prop mesh SM_prop_%s_0 missing (run tools/unreal/setup_dressing.py); grey"),
				*Asset);
		}
		return Out;
	};
	// A shed's door faces the nearest house (props.md 8): building centres, sim metres.
	TArray<FVector2f> BuildingCentres;
	for (const simcore::MapBuilding& B : Map.buildings)
	{
		FVector2f Sum = FVector2f::ZeroVector;
		for (const simcore::MapPoint& P : B.polygon)
		{
			Sum += FVector2f(static_cast<float>(P.x), static_cast<float>(P.y));
		}
		if (!B.polygon.empty())
		{
			BuildingCentres.Add(Sum / static_cast<float>(B.polygon.size()));
		}
	}

	TMap<UStaticMesh*, TArray<FTransform>> ByMesh;
	// Parallel to ByMesh: each instance's placement look (#862), PlacementDataFloats per instance, by "<map>/<prop id>"
	// (a fence panel: "<prop id>/<panel>"), so a prop keeps its look through damage, draw order and culling.
	const FString MapId = UTF8_TO_TCHAR(Map.id.c_str());
	TMap<UStaticMesh*, TArray<float>> LookData;
	auto AddLook = [&](UStaticMesh* Mesh, const FString& PlacementId) {
		float Data[ContentionAppearance::PlacementDataFloats];
		ContentionAppearance::PlacementData(ContentionAppearance::PlacementLook(MapId, PlacementId), Data);
		LookData.FindOrAdd(Mesh).Append(Data, ContentionAppearance::PlacementDataFloats);
	};
	// Parallel to ByMesh: what each instance is, so its state can swap it later (#615): PropDraws index, or FencePanels index.
	struct FRef
	{
		int32 Prop = -1;
		int32 Fence = -1;
	};
	TMap<UStaticMesh*, TArray<FRef>> Refs;
	PropDraws.Reset();
	FencePanels.Reset();
	TStaticArray<TArray<FTransform>, simcore::kFeatureCount> Blocks;
	int32 Dressed = 0, Grey = 0, Panels = 0;
	int32 PolygonProps = 0; // World::propState's index: the map's polygon props (all but fences) in file order
	CarProps.Reset();
	for (const simcore::MapProp& Prop : Map.props)
	{
		const int32 SimProp = Prop.type == simcore::Feature::Fence ? -1 : PolygonProps++;
		TArray<FIntPoint> Cells;
		Cells.Reserve(static_cast<int32>(Prop.cells.size()));
		float LowM = TNumericLimits<float>::Max();
		for (const simcore::CellXY& C : Prop.cells)
		{
			Cells.Emplace(static_cast<int32>(C.x), static_cast<int32>(C.y));
			const simcore::Vec2 At = simcore::GameplayGrid::cellCentre(static_cast<uint32>(C.x), static_cast<uint32>(C.y));
			LowM = FMath::Min(LowM, GroundM(Grid, static_cast<float>(At.x), static_cast<float>(At.y)));
		}
		const size_t Type = static_cast<size_t>(Prop.type);
		if (Cells.IsEmpty() || !ContentionProps::IsProp(Prop.type) || Type >= Data.featureHeightM.size())
		{
			continue; // every cell lost to a higher feature, or not a prop: nothing of it to draw
		}
		const FString Id = UTF8_TO_TCHAR(Prop.id.c_str());
		const uint32 Hash = ContentionDressing::StableHash(Id, static_cast<uint32>(Plan.Seed));
		if (bDressed && Prop.type == simcore::Feature::Vehicle && ContentionCivilFleet::IsCarAsset(UTF8_TO_TCHAR(Prop.asset.c_str())))
		{
			// A car of the civilian fleet (#628): a body that fits the footprint, in the sim's state for it.
			const FBox2f Box = ContentionProps::CellBox(Cells);
			const TConstArrayView<ContentionCivilFleet::FBody> Bodies = ContentionCivilFleet::Bodies();
			const FVector2f BoxSize = Box.GetSize();
			const FString Body = Bodies[ContentionCivilFleet::PickBody(Hash, FMath::Max(BoxSize.X, BoxSize.Y))].Id;
			FCarProp Car;
			Car.SimProp = SimProp;
			Car.Body = Body;
			Car.StartState = Prop.state.empty() ? FString(TEXT("parked")) : FString(UTF8_TO_TCHAR(Prop.state.c_str()));
			UStaticMesh* Parked = CarMesh(Body, TEXT("parked"));
			if (Parked)
			{
				const FVector Size = Parked->GetBoundingBox().GetSize() / CmPerMetre;
				const ContentionProps::FPlacement P = ContentionProps::Fit(
					Box, FVector2f(static_cast<float>(Size.X), static_cast<float>(Size.Y)), Hash, nullptr);
				Car.Component = NewObject<UStaticMeshComponent>(this);
				Car.Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Car.Component->SetupAttachment(RootComponent);
				Car.Component->RegisterComponent();
				ContentionAppearance::SetPlacementData(*Car.Component, MapId, Id); // kept as its state swaps the mesh
				const float CarBaseCm = LowM * CmPerMetre + ContentionMapMesh::GroundLiftCm - SinkCm;
				Car.Component->SetWorldTransform(FTransform(FRotator(0.f, -P.YawDeg, 0.f), ContentionCoords::ToWorld(P.CentreM, CarBaseCm),
					FVector(P.Scale)));
				CarProps.Add(MoveTemp(Car));
				++Dressed;
				continue;
			}
		}
		const TArray<UStaticMesh*> Meshes = MeshesFor(UTF8_TO_TCHAR(Prop.asset.c_str()));
		UStaticMesh* Mesh = Meshes.IsEmpty() ? nullptr : Meshes[Hash % static_cast<uint32>(Meshes.Num())];
		const float HeightM = static_cast<float>(Data.featureHeightM[Type]);
		const float BaseCm = LowM * CmPerMetre + ContentionMapMesh::GroundLiftCm - SinkCm;

		if (Prop.type == simcore::Feature::Fence)
		{
			const float MeshLongM = Mesh ? static_cast<float>(Mesh->GetBoundingBox().GetSize().X) / CmPerMetre : 0.f;
			int32 Panel = 0;
			for (const ContentionProps::FSegment& S : ContentionProps::FenceSegments(Cells))
			{
				const int32 ThisPanel = Panel++;
				const FVector2f Along = S.To - S.From;
				const float LengthM = Along.Size();
				const FVector2f Mid = (S.From + S.To) * 0.5f;
				const float GroundCm = FMath::Min(GroundM(Grid, S.From.X, S.From.Y), GroundM(Grid, S.To.X, S.To.Y)) * CmPerMetre
					+ ContentionMapMesh::GroundLiftCm - SinkCm;
				// YawOf already gives the Unreal yaw (it negates the sim y), unlike Fit's sim yaw below.
				const FRotator Yaw(0.f, ContentionCoords::YawOf(Along.X, Along.Y), 0.f);
				if (Mesh && MeshLongM > 0.f)
				{
					ByMesh.FindOrAdd(Mesh).Emplace(Yaw, ContentionCoords::ToWorld(Mid, GroundCm), FVector(LengthM / MeshLongM, 1.0, 1.0));
					AddLook(Mesh, FString::Printf(TEXT("%s/%d"), *Id, ThisPanel));
					FRef Ref;
					Ref.Fence = FencePanels.Num();
					Refs.FindOrAdd(Mesh).Add(Ref);
					FencePanels.AddDefaulted_GetRef().Cell = FIntPoint(FMath::FloorToInt(Mid.X / 2.f), FMath::FloorToInt(Mid.Y / 2.f));
				}
				else
				{
					// The basic cube is 1 m, centred on its origin.
					Blocks[Type].Emplace(Yaw, ContentionCoords::ToWorld(Mid, GroundCm + HeightM * CmPerMetre * 0.5f),
						FVector(LengthM, GreyFenceThickM, HeightM));
				}
				++Panels;
			}
			++(Mesh ? Dressed : Grey);
			continue;
		}

		if (Mesh)
		{
			const FVector Size = Mesh->GetBoundingBox().GetSize() / CmPerMetre;
			const FBox2f Box = ContentionProps::CellBox(Cells);
			const FVector2f* Toward = nullptr;
			FVector2f Nearest;
			// A shed by a road (a bus shelter) opens onto it; any other shed's door faces the nearest house (props.md 8).
			if (Prop.type == simcore::Feature::Shed
				&& ContentionProps::NearestRoad(Grid, Cells, ContentionProps::RoadReachCells, Nearest))
			{
				Toward = &Nearest;
			}
			else if (Prop.type == simcore::Feature::Shed && !BuildingCentres.IsEmpty())
			{
				const FVector2f Centre = Box.GetCenter();
				Nearest = BuildingCentres[0];
				for (const FVector2f& B : BuildingCentres)
				{
					Nearest = FVector2f::DistSquared(B, Centre) < FVector2f::DistSquared(Nearest, Centre) ? B : Nearest;
				}
				Toward = &Nearest;
			}
			const ContentionProps::FPlacement P = ContentionProps::Fit(
				Box, FVector2f(static_cast<float>(Size.X), static_cast<float>(Size.Y)), Hash, Toward);
			// Sim yaw turns from +x toward +y (north); Unreal's y points south, so the world yaw is its negative.
			ByMesh.FindOrAdd(Mesh).Emplace(FRotator(0.f, -P.YawDeg, 0.f), ContentionCoords::ToWorld(P.CentreM, BaseCm),
				FVector(P.Scale));
			AddLook(Mesh, Id);
			FRef Ref;
			if (SimProp >= 0)
			{
				Ref.Prop = PropDraws.Num();
				FPropDraw& Draw = PropDraws.AddDefaulted_GetRef();
				Draw.SimProp = SimProp;
				Draw.Class = simcore::destructionClassOf(Prop.type);
				Draw.StandHeightM = HeightM;
				Draw.Asset = UTF8_TO_TCHAR(Prop.asset.c_str());
				Draw.CentreM = P.CentreM;
				Draw.RadiusM = FMath::Max(0.5f, 0.5f * Box.GetSize().GetMax());
			}
			Refs.FindOrAdd(Mesh).Add(Ref);
			++Dressed;
			continue;
		}
		const float CellCm = static_cast<float>(simcore::kCellSizeM) * CmPerMetre;
		for (const simcore::CellXY& C : Prop.cells)
		{
			const simcore::Vec2 At = simcore::GameplayGrid::cellCentre(static_cast<uint32>(C.x), static_cast<uint32>(C.y));
			const float GroundCm = GroundM(Grid, static_cast<float>(At.x), static_cast<float>(At.y)) * CmPerMetre
				+ ContentionMapMesh::GroundLiftCm;
			Blocks[Type].Emplace(FRotator::ZeroRotator,
				ContentionCoords::ToWorld(static_cast<float>(At.x), static_cast<float>(At.y), GroundCm + HeightM * CmPerMetre * 0.5f),
				FVector(CellCm, CellCm, HeightM * CmPerMetre) / 100.0);
		}
		++Grey;
	}

	for (TPair<UStaticMesh*, TArray<FTransform>>& M : ByMesh)
	{
		UInstancedStaticMeshComponent* Ism = NewObject<UInstancedStaticMeshComponent>(this);
		Ism->SetStaticMesh(M.Key);
		Ism->SetCollisionEnabled(ECollisionEnabled::NoCollision); // never blocks a click, the camera or a soldier
		Ism->SetupAttachment(RootComponent);
		Ism->RegisterComponent();
		Ism->SetNumCustomDataFloats(ContentionAppearance::PlacementDataFloats); // before the instances, so each gets room
		Ism->AddInstances(M.Value, false);
		const TArray<float>& Looks = LookData.FindChecked(M.Key);
		if (Looks.Num() == M.Value.Num() * ContentionAppearance::PlacementDataFloats && M.Value.Num() > 0)
		{
			Ism->SetCustomData(0, M.Value.Num() - 1, Looks, true);
		}
		const TArray<FRef>& Rs = Refs.FindChecked(M.Key);
		for (int32 I = 0; I < M.Value.Num() && I < Rs.Num(); ++I)
		{
			FScenePiece* Piece = Rs[I].Prop >= 0 ? &PropDraws[Rs[I].Prop].Piece : Rs[I].Fence >= 0 ? &FencePanels[Rs[I].Fence].Piece : nullptr;
			if (Piece)
			{
				Piece->Ism = Ism;
				Piece->Index = I;
				Piece->Base = M.Value[I];
			}
		}
	}
	for (int32 Index = 0; Index < static_cast<int32>(simcore::kFeatureCount); ++Index)
	{
		if (!Blocks[Index].IsEmpty())
		{
			NewBlocks(ContentionMapMesh::FeatureBlockColour(static_cast<simcore::Feature>(Index)))
				->AddInstances(Blocks[Index], false);
		}
	}
	SyncProps(); // the cars take their first mesh now: the sim's state, or the map's own
	UE_LOG(LogContention, Display,
		TEXT("Map view: props %d (%d dressed, %d of them civilian cars, %d grey), %d fence panels"),
		static_cast<int32>(Map.props.size()), Dressed, CarProps.Num(), Grey, Panels);
}

UStaticMesh* AContentionMapView::CarMesh(const FString& Body, const FString& State, FString* Used) const
{
	for (const FString& Try : ContentionCivilFleet::StateFallbacks(State))
	{
		const FString Id = ContentionCivilFleet::AssetId(Body, Try);
		if (UStaticMesh* Mesh = Id.IsEmpty() ? nullptr : LoadObject<UStaticMesh>(nullptr, *ContentionCivilFleet::MeshPath(Id), nullptr, LOAD_NoWarn))
		{
			if (Used)
			{
				*Used = Try;
			}
			return Mesh;
		}
	}
	return nullptr;
}

void AContentionMapView::SyncProps()
{
	if (CarProps.IsEmpty())
	{
		return;
	}
	const UContentionSimSubsystem* Subsystem = SimSubsystem();
	const simcore::World* World = Subsystem ? Subsystem->GetSim() : nullptr;
	const simcore::DataTables* Data = Subsystem ? Subsystem->GetData() : nullptr;
	const simcore::DestructionRules* Rules = Data && Data->combat ? &Data->combat->destruction : nullptr;
	const std::vector<simcore::DestructionState>* States =
		Rules && Rules->enabled ? &Rules->cls(simcore::DestructionClass::Vehicle).states : nullptr;
	for (FCarProp& Car : CarProps)
	{
		FString Want = Car.StartState;
		if (World && States && Car.SimProp >= 0 && static_cast<uint32>(Car.SimProp) < World->propCount())
		{
			const int32 State = World->propState(static_cast<uint32>(Car.SimProp));
			if (State >= 0 && static_cast<size_t>(State) < States->size())
			{
				Want = UTF8_TO_TCHAR((*States)[static_cast<size_t>(State)].id.c_str());
			}
		}
		// A state the fleet has no look for keeps what is drawn (and a car with nothing drawn yet shows it parked).
		FString Fleet = ContentionCivilFleet::FleetState(Want);
		if (Fleet.IsEmpty())
		{
			Fleet = Car.Drawn.IsEmpty() ? FString(TEXT("parked")) : Car.Drawn;
		}
		if (Fleet != Car.Drawn && Fleet != Car.Tried && Car.Component)
		{
			// Drawn is set only with a mesh; a look with none is tried once (Tried), not loaded again every frame.
			if (UStaticMesh* Mesh = CarMesh(Car.Body, Fleet))
			{
				Car.Component->SetStaticMesh(Mesh);
				Car.Drawn = Fleet;
			}
			else
			{
				Car.Tried = Fleet;
			}
		}
	}
}
