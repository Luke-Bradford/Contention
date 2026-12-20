#include "ContentionBuildingModel.h"

#include "ContentionBuildingMesh.h"
#include "ContentionCoords.h"

namespace ContentionBuildingModel
{
FString MeshPath(const FString& Id, int32 State)
{
	const FString Name = State > 0 ? FString::Printf(TEXT("%s_s%d"), *Id, State) : Id;
	return FString::Printf(TEXT("%s/SM_%s.SM_%s"), MeshFolder, *Name, *Name);
}

FString MeshPath(const FString& Id, int32 State, uint8 FallenHalf)
{
	if (State <= 0 || (FallenHalf != HalfLow && FallenHalf != HalfHigh))
	{
		return MeshPath(Id, State);
	}
	const FString Name = FString::Printf(TEXT("%s_s%d_%s"), *Id, State, FallenHalf == HalfLow ? TEXT("low") : TEXT("high"));
	return FString::Printf(TEXT("%s/SM_%s.SM_%s"), MeshFolder, *Name, *Name);
}

uint8 HalfAt(TConstArrayView<FVector2f> Polygon, FVector2f PointM)
{
	// The sim's halfOf (simcore/src/building.cpp) takes the box of the map's polygon, whose points are whole metres
	// (simcore::MapPoint: std::int64_t x, y), and its line is (min + max) / 2: a whole or half metre, exact in a float, so the
	// line here is the sim's to the bit. This only places cosmetic fire; the half that fell is read from the sim (FallenHalfOf).
	if (Polygon.Num() < 3)
	{
		return HalfNone;
	}
	FBox2f Box(ForceInit);
	for (const FVector2f& P : Polygon)
	{
		Box += P;
	}
	const FVector2f Size = Box.GetSize();
	const bool bSplitY = Size.X >= Size.Y; // the long side is east to west: the line runs east to west too
	const float Line = bSplitY ? (Box.Min.Y + Box.Max.Y) * 0.5f : (Box.Min.X + Box.Max.X) * 0.5f;
	const float At = bSplitY ? PointM.Y : PointM.X;
	return At < Line ? HalfLow : At > Line ? HalfHigh : HalfNone;
}

bool IntactModelDraws(int32 State, bool bKitRuin, TConstArrayView<uint8> FaceStates)
{
	using namespace ContentionBuildingMesh;
	if (State != StateIntact && !(State == StateLight && bKitRuin))
	{
		return false;
	}
	for (const uint8 Face : FaceStates)
	{
		if (Face >= StatePartial) // a fallen or ruined face: the shell draws it
		{
			return false;
		}
	}
	return true;
}

namespace
{
// Brodek Vale's 45 plots, each drawn with one of map 01's models (VALE.md "Battle integration", layout.json "models"): the survey
// offset is already in the polygon, so the model's own pivot is used as is. The church has a model of its own, SM_church.
struct FModelAlias
{
	const TCHAR* Building;
	const TCHAR* Model;
};
const FModelAlias ValeModels[] = {
	{TEXT("west_0"), TEXT("village_cottage")},
	{TEXT("west_1"), TEXT("village_house_3")},
	{TEXT("west_1_store"), TEXT("village_barn")},
	{TEXT("west_2"), TEXT("village_house_1")},
	{TEXT("west_2_store"), TEXT("village_barn")},
	{TEXT("west_3"), TEXT("village_house_2")},
	{TEXT("west_3_store"), TEXT("farm_shed")},
	{TEXT("west_4"), TEXT("village_cottage")},
	{TEXT("west_6"), TEXT("village_house_3")},
	{TEXT("west_6_store"), TEXT("village_barn")},
	{TEXT("west_7"), TEXT("village_house_2")},
	{TEXT("west_7_store"), TEXT("farm_shed")},
	{TEXT("west_8"), TEXT("village_cottage")},
	{TEXT("east_0"), TEXT("village_workshop")},
	{TEXT("east_1"), TEXT("village_house_4")},
	{TEXT("east_1_store"), TEXT("village_barn")},
	{TEXT("east_2"), TEXT("village_house_5")},
	{TEXT("east_2_store"), TEXT("farm_shed")},
	{TEXT("east_3"), TEXT("village_house_4")},
	{TEXT("vale_shop"), TEXT("village_shop")},
	{TEXT("east_4_store"), TEXT("farm_shed")},
	{TEXT("east_5"), TEXT("village_house_5")},
	{TEXT("east_5_store"), TEXT("village_barn")},
	{TEXT("east_6"), TEXT("village_house_4")},
	{TEXT("east_6_store"), TEXT("farm_shed")},
	{TEXT("east_7"), TEXT("village_house_5")},
	{TEXT("east_7_store"), TEXT("village_barn")},
	{TEXT("orchard_farm_barn"), TEXT("farm_barn")},
	{TEXT("orchard_farm_home"), TEXT("farmhouse")},
	{TEXT("orchard_farm_byre"), TEXT("village_workshop")},
	{TEXT("orchard_farm_shed"), TEXT("farm_shed")},
	{TEXT("dairy_barn"), TEXT("farm_barn")},
	{TEXT("dairy_home"), TEXT("farmhouse")},
	{TEXT("dairy_byre"), TEXT("farm_barn")},
	{TEXT("dairy_shed"), TEXT("village_barn")},
	{TEXT("mill_barn"), TEXT("farm_barn")},
	{TEXT("mill_home"), TEXT("farmhouse")},
	{TEXT("mill_byre"), TEXT("village_workshop")},
	{TEXT("mill_shed"), TEXT("village_barn")},
	{TEXT("south_fold_home"), TEXT("village_house_4")},
	{TEXT("south_fold_stable"), TEXT("village_barn")},
	{TEXT("north_fold_home"), TEXT("village_cottage")},
	{TEXT("north_fold_stable"), TEXT("farm_barn")},
	{TEXT("north_fold_lean"), TEXT("farm_shed")},
};
} // namespace

int32 ValeModelCount()
{
	return UE_ARRAY_COUNT(ValeModels);
}

FString ModelId(const FString& MapId, const FString& BuildingId)
{
	if (MapId == ValeMapId)
	{
		for (const FModelAlias& Alias : ValeModels)
		{
			if (BuildingId == Alias.Building)
			{
				return Alias.Model;
			}
		}
	}
	return BuildingId;
}

FVector2f PolygonCentroid(const TArray<FVector2f>& Polygon)
{
	double Area = 0.0, Cx = 0.0, Cy = 0.0;
	const int32 N = Polygon.Num();
	for (int32 I = 0; I < N; ++I)
	{
		const FVector2f& A = Polygon[I];
		const FVector2f& B = Polygon[(I + 1) % N];
		const double Cross = static_cast<double>(A.X) * B.Y - static_cast<double>(B.X) * A.Y;
		Area += Cross;
		Cx += (static_cast<double>(A.X) + B.X) * Cross;
		Cy += (static_cast<double>(A.Y) + B.Y) * Cross;
	}
	if (FMath::Abs(Area) < 1e-9)
	{
		return N > 0 ? Polygon[0] : FVector2f::ZeroVector;
	}
	return FVector2f(static_cast<float>(Cx / (3.0 * Area)), static_cast<float>(Cy / (3.0 * Area)));
}

FVector2f MeshToSimLocal(const FVector& MeshLocalCm)
{
	// The glTF importer's basis for the run's (east, up, south) files: see setup_buildings_r20.py's bounds log.
	return FVector2f(static_cast<float>(MeshLocalCm.X) / ContentionCoords::CmPerMetre, static_cast<float>(-MeshLocalCm.Y) / ContentionCoords::CmPerMetre);
}

// Yaw is zero on purpose: the run's meshes have each building's yaw baked in (UNREAL.md "Placement"), so only the pivot is placed.
FTransform PlacementFor(const TArray<FVector2f>& Polygon, float GroundM)
{
	return FTransform(FRotator::ZeroRotator, ContentionCoords::ToWorld(PolygonCentroid(Polygon), GroundM * ContentionCoords::CmPerMetre));
}

bool FitsPolygon(const TArray<FVector2f>& Polygon, const FBox& MeshBoundsCm, float OuterMarginM, float InnerSlackM)
{
	if (Polygon.Num() < 3 || !MeshBoundsCm.IsValid)
	{
		return false;
	}
	const FVector2f Centre = PolygonCentroid(Polygon);
	FVector2f PolyMin(TNumericLimits<float>::Max(), TNumericLimits<float>::Max());
	FVector2f PolyMax(-TNumericLimits<float>::Max(), -TNumericLimits<float>::Max());
	for (const FVector2f& P : Polygon)
	{
		PolyMin = FVector2f::Min(PolyMin, P - Centre);
		PolyMax = FVector2f::Max(PolyMax, P - Centre);
	}
	// The mesh bounds' corners in sim-local metres: the mapping may swap or mirror axes, so take the min and max of both.
	const FVector2f A = MeshToSimLocal(MeshBoundsCm.Min);
	const FVector2f B = MeshToSimLocal(MeshBoundsCm.Max);
	const FVector2f ModelMin = FVector2f::Min(A, B);
	const FVector2f ModelMax = FVector2f::Max(A, B);
	for (int32 Axis = 0; Axis < 2; ++Axis)
	{
		if (ModelMin[Axis] > PolyMin[Axis] + InnerSlackM || ModelMax[Axis] < PolyMax[Axis] - InnerSlackM
			|| ModelMin[Axis] < PolyMin[Axis] - OuterMarginM || ModelMax[Axis] > PolyMax[Axis] + OuterMarginM)
		{
			return false;
		}
	}
	return true;
}

bool FitsModel(const TArray<FVector2f>& Polygon, const FBox& MeshBoundsCm, const TOptional<FBox>& FootprintCm)
{
	if (!FootprintCm.IsSet())
	{
		return FitsPolygon(Polygon, MeshBoundsCm);
	}
	if (!MeshBoundsCm.IsValid) // an empty mesh is no model, whatever its sockets say
	{
		return false;
	}
	return FitsPolygon(Polygon, *FootprintCm, FootprintMarginM, FootprintMarginM);
}
} // namespace ContentionBuildingModel
