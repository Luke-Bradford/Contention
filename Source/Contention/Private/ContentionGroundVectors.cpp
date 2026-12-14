#include "ContentionDressing.h"

// The map's shapes for the ground mask's vector pass (#883). Presentation only; see ContentionDressing.h.

namespace ContentionDressing
{
namespace
{
constexpr float CellM = static_cast<float>(simcore::kCellSizeM);

// The centre of the cell a point is in. The sim draws a road, track, hedge or wall on cells; its line's points sit
// anywhere inside theirs. Snapping them puts the shape on the cells the kerbs, hedge meshes and buildings sit on.
FVector2f Snap(FVector2f P)
{
	return FVector2f((FMath::FloorToFloat(P.X / CellM) + 0.5f) * CellM, (FMath::FloorToFloat(P.Y / CellM) + 0.5f) * CellM);
}

TArray<FVector2f> Snapped(const TArray<FVector2f>& Line)
{
	TArray<FVector2f> Out;
	for (const FVector2f& P : Line)
	{
		Out.Add(Snap(P));
	}
	return Out;
}

FVector2f CellCentre(FIntPoint C) { return FVector2f((C.X + 0.5f) * CellM, (C.Y + 0.5f) * CellM); }

FVector2f Centroid(const TArray<FIntPoint>& Cells)
{
	FVector2f Sum = FVector2f::ZeroVector;
	for (const FIntPoint& C : Cells)
	{
		Sum += CellCentre(C);
	}
	return Cells.IsEmpty() ? Sum : Sum / static_cast<float>(Cells.Num());
}

// Closest point of a polyline to P.
FVector2f ClosestOnLine(const TArray<FVector2f>& Line, FVector2f P)
{
	FVector2f Best = Line.IsEmpty() ? P : Line[0];
	float BestD = MAX_flt;
	for (int32 I = 0; I + 1 < Line.Num(); ++I)
	{
		const FVector2f AB = Line[I + 1] - Line[I];
		const float L2 = AB.SizeSquared();
		const float T = L2 > 1e-6f ? FMath::Clamp(FVector2f::DotProduct(P - Line[I], AB) / L2, 0.f, 1.f) : 0.f;
		const FVector2f Q = Line[I] + AB * T;
		const float D = FVector2f::Distance(P, Q);
		if (D < BestD)
		{
			BestD = D;
			Best = Q;
		}
	}
	return Best;
}
} // namespace

ContentionGroundMask::FVectorLayers GroundVectors(const FPlan& Plan, const FMapLayout& Layout,
	const simcore::GameplayGrid& Grid, const ContentionTerrain::FPaint& Paint)
{
	using namespace ContentionGroundMask;
	FVectorLayers Out;
	// Sorted ids, so the layers never depend on the map's iteration order.
	TArray<FString> TerrainIds;
	Layout.TerrainClassOf.GetKeys(TerrainIds);
	TerrainIds.Sort();
	TArray<FVector2f> GatePoints;
	// Pass 1: every field polygon, so pass 2's gate test sees them all whatever the ids sort to.
	for (const FString& Id : TerrainIds)
	{
		if (Layout.TerrainClassOf[Id] == TEXT("field"))
		{
			if (const TArray<FVector2f>* P = Layout.Polygons.Find(Id))
			{
				Out.FieldPolys.Add(*P);
			}
		}
	}
	// Pass 2: roads and tracks, their mud and gates.
	for (const FString& Id : TerrainIds)
	{
		const FString& Class = Layout.TerrainClassOf[Id];
		const TArray<FVector2f>* Line = Layout.Lines.Find(Id);
		if (!Line || Line->Num() < 2 || (Class != TEXT("road") && Class != TEXT("track")))
		{
			continue;
		}
		const float Half = (Layout.HalfWidthCells.FindRef(Id) + 0.5f) * CellM;
		FPolyline L;
		L.Pts = Snapped(*Line);
		L.HalfWidthM = Half;
		(Class == TEXT("road") ? Out.Roads : Out.Tracks).Add(L);
		if (Class == TEXT("track") && !Id.StartsWith(TEXT("path_")))
		{
			// A track's two ends spill mud; a gate is the end of a track that lies in a field.
			for (const FVector2f End : {L.Pts.Last(), L.Pts[0]})
			{
				Out.Mud.Add(End);
			}
			for (int32 Which = 0; Which < 2; ++Which)
			{
				const FVector2f A = Which == 0 ? L.Pts[0] : L.Pts.Last();
				const FVector2f B = Which == 0 ? L.Pts[1] : L.Pts[L.Pts.Num() - 2];
				const FVector2f Dir = (A - B).GetSafeNormal(); // along the track, out through this end
				const FVector2f Probe = A + Dir * (2.f * CellM);
				for (const TArray<FVector2f>& Poly : Out.FieldPolys)
				{
					// A gate: the track comes from outside this field (its next point is not in it) and ends inside.
					if (PointInRing(Poly, Probe) && !PointInRing(Poly, B) && Id.StartsWith(TEXT("gate_")))
					{
						FGate G;
						G.At = A;
						G.In = Dir;
						Out.Gates.Add(G);
						GatePoints.Add(A);
						break;
					}
				}
			}
		}
	}
	// Hedge and wall lines, in id order: a 2 m cell wide.
	TArray<FString> FeatureIds;
	Layout.FeatureType.GetKeys(FeatureIds);
	FeatureIds.Sort();
	TArray<FVector2f> Sheds;
	for (const FString& Id : FeatureIds)
	{
		const FString& Type = Layout.FeatureType[Id];
		if (Type == TEXT("shed"))
		{
			if (const TArray<FIntPoint>* Cells = Layout.Cells.Find(Id))
			{
				Sheds.Add(Centroid(*Cells));
			}
			continue;
		}
		const TArray<FVector2f>* Line = Layout.Lines.Find(Id);
		if ((Type == TEXT("hedge") || Type == TEXT("wall")) && Line && Line->Num() >= 2)
		{
			FPolyline L;
			L.Pts = Snapped(*Line);
			L.HalfWidthM = CellM * 0.5f;
			Out.Hedges.Add(L);
		}
	}
	// Desire lines: from each building's doors to the nearest shed within 25 m and the nearest field gate within 45 m.
	TArray<FString> BuildingIds;
	Plan.Buildings.GetKeys(BuildingIds);
	BuildingIds.Sort();
	for (const FString& Id : BuildingIds)
	{
		for (const ContentionBuildingMesh::FEntrance& E : Plan.Buildings[Id].Entrances)
		{
			const FVector2f Door = CellCentre(E.Cell);
			auto Nearest = [&](const TArray<FVector2f>& Targets, float MaxM, FVector2f& Hit) {
				float Best = MaxM;
				bool bFound = false;
				for (const FVector2f& T : Targets)
				{
					const float D = FVector2f::Distance(Door, T);
					if (D > 3.f && D < Best)
					{
						Best = D;
						Hit = T;
						bFound = true;
					}
				}
				return bFound;
			};
			FVector2f Target;
			for (const auto& Pair : {TPair<const TArray<FVector2f>*, float>(&Sheds, 25.f),
					 TPair<const TArray<FVector2f>*, float>(&GatePoints, 45.f)})
			{
				if (Nearest(*Pair.Key, Pair.Value, Target))
				{
					FPolyline L;
					L.Pts = {Door, Target};
					L.HalfWidthM = 0.35f;
					Out.Desire.Add(L);
				}
			}
		}
	}
	if (Paint.Fits(Grid))
	{
		Out.LawnCorners.SetNumUninitialized(Paint.Layers.Num());
		for (int32 K = 0; K < Paint.Layers.Num(); ++K)
		{
			Out.LawnCorners[K] = Paint.Layers[K].X;
		}
	}
	return Out;
}
} // namespace ContentionDressing
