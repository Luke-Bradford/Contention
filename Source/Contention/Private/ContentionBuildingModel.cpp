#include "ContentionBuildingModel.h"

#include "ContentionCoords.h"

namespace ContentionBuildingModel
{
FString MeshPath(const FString& Id, int32 State)
{
	const FString Name = State > 0 ? FString::Printf(TEXT("%s_s%d"), *Id, State) : Id;
	return FString::Printf(TEXT("%s/SM_%s.SM_%s"), MeshFolder, *Name, *Name);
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
