#include "ContentionDressing.h"

#include "Math/RandomStream.h"

// Ground decals (#293): shell craters, scorch, tyre ruts along the tracks, mud at gateways and dug garden plots, from the
// plan's soft decal items (map01-dressing.md 5). Flat marks only, so they may lie on roads and tracks (2.1 table, soft).
// Presentation only: the sim has no craters (craters are cosmetic, map01-dressing.md 4).

namespace ContentionDressing
{
namespace
{
using simcore::Feature;
using simcore::TerrainClass;

constexpr float CellM = static_cast<float>(simcore::kCellSizeM);

class FDecaler
{
public:
	FDecaler(const FPlan& InPlan, const FMapLayout& InLayout, const simcore::GameplayGrid& InGrid,
		const ContentionTerrain::FPaint& InPaint)
		: Plan(InPlan), Layout(InLayout), Grid(InGrid), Paint(InPaint), W(static_cast<int32>(InGrid.width())),
		  H(static_cast<int32>(InGrid.height()))
	{
	}

	TArray<FDecal> Run()
	{
		for (const FArea& Area : Plan.Areas)
		{
			const TArray<FIntPoint> Cells = AreaCells(Area, Layout, Grid);
			for (const FItem& Item : Area.Items)
			{
				FRandomStream R(static_cast<int32>(StableHash(TEXT("decal/") + Area.Id + TEXT("/") + Item.Asset,
					static_cast<uint32>(Plan.Seed))));
				if (Item.Asset == TEXT("crater_decal") && Item.Count > 0)
				{
					// Not on the road: a round dark patch in a cobbled street, with no broken cobbles round it, read as a hole (#697).
					Scatter(TEXT("crater"), Item.Count, Cells, FVector2f(3.f, 6.f), R, [&](int32 X, int32 Y) { return Terr(X, Y) != TerrainClass::Road && Terr(X, Y) != TerrainClass::Urban; });
				}
				else if (Item.Asset == TEXT("scorch_decal") && Item.Count > 0)
				{
					// Scorch is a burn at a facade (#697: not on the road, where a round black patch with nothing beside it
					// read as a hole), and smaller than before, so it reads as soot, not a pit.
					Scatter(TEXT("scorch"), Item.Count, Cells, FVector2f(1.5f, 3.f), R,
						[&](int32 X, int32 Y) { return NearFeature(X, Y, Feature::Building) && Terr(X, Y) != TerrainClass::Road; });
				}
				else if (Item.Asset == TEXT("track_dirt"))
				{
					Ruts(Area, R);
				}
				else if (Item.Asset == TEXT("garden_plot"))
				{
					Plots(Area, R);
				}
			}
		}
		GateMud();
		return MoveTemp(Out);
	}

private:
	bool In(int32 X, int32 Y) const { return X >= 0 && Y >= 0 && X < W && Y < H; }
	Feature Feat(int32 X, int32 Y) const { return Grid.featureAt(static_cast<uint32>(X), static_cast<uint32>(Y)); }
	TerrainClass Terr(int32 X, int32 Y) const { return Grid.terrainAt(static_cast<uint32>(X), static_cast<uint32>(Y)); }

	bool NearFeature(int32 X, int32 Y, Feature F) const
	{
		for (int32 DY = -1; DY <= 1; ++DY)
		{
			for (int32 DX = -1; DX <= 1; ++DX)
			{
				if (In(X + DX, Y + DY) && Feat(X + DX, Y + DY) == F)
				{
					return true;
				}
			}
		}
		return false;
	}

	float Garden(int32 X, int32 Y) const
	{
		const int32 CW = W + 1;
		return (Paint.Layers[Y * CW + X].X + Paint.Layers[Y * CW + X + 1].X + Paint.Layers[(Y + 1) * CW + X].X
				   + Paint.Layers[(Y + 1) * CW + X + 1].X)
			* 0.25f;
	}

	void Add(const TCHAR* Kind, FVector2f AtM, float YawDeg, FVector2f SizeM)
	{
		Out.Add({FName(Kind), AtM, YawDeg, SizeM});
	}

	// Count decals on distinct cells of the pool that pass Where (not on walls, hedges or buildings).
	template <typename FWhere>
	void Scatter(const TCHAR* Kind, int32 Count, const TArray<FIntPoint>& Cells, FVector2f SizeRange, FRandomStream& R, FWhere&& Where)
	{
		TArray<FIntPoint> Pool = Cells.FilterByPredicate([&](const FIntPoint& C) {
			return In(C.X, C.Y) && Feat(C.X, C.Y) == Feature::None && Terr(C.X, C.Y) != TerrainClass::Water && Where(C.X, C.Y);
		});
		for (int32 N = 0; N < Count && Pool.Num() > 0; ++N)
		{
			const int32 Pick = R.RandRange(0, Pool.Num() - 1);
			const FIntPoint C = Pool[Pick];
			Pool.RemoveAtSwap(Pick);
			const float Size = R.FRandRange(SizeRange.X, SizeRange.Y);
			Add(Kind, FVector2f((C.X + R.FRand()) * CellM, (C.Y + R.FRand()) * CellM), R.FRandRange(0.f, 360.f),
				FVector2f(Size, Size * R.FRandRange(0.8f, 1.0f)));
		}
	}

	// Tyre ruts: overlapping strips every 5 m along each track line, turned along it.
	void Ruts(const FArea& Area, FRandomStream& R)
	{
		for (const FString& Id : Area.TerrainIds)
		{
			const TArray<FVector2f>* Line = Layout.Lines.Find(Id);
			if (!Line || Line->Num() < 2)
			{
				continue;
			}
			const float WidthM = (Layout.HalfWidthCells.FindRef(Id) * 2.f + 1.f) * CellM + 0.4f;
			for (int32 I = 0; I + 1 < Line->Num(); ++I)
			{
				const FVector2f A = (*Line)[I], B = (*Line)[I + 1];
				const float Len = FVector2f::Distance(A, B);
				if (Len < 1.f)
				{
					continue;
				}
				const float Yaw = FMath::RadiansToDegrees(FMath::Atan2(B.Y - A.Y, B.X - A.X));
				for (float S = 2.5f; S < Len; S += 5.f)
				{
					const FVector2f P = A + (B - A) * (S / Len);
					if (!In(FMath::FloorToInt32(P.X / CellM), FMath::FloorToInt32(P.Y / CellM)))
					{
						continue;
					}
					Add(TEXT("ruts"), P, Yaw + R.FRandRange(-2.f, 2.f), FVector2f(6.5f, WidthM));
				}
			}
		}
	}

	// Dug vegetable plots behind the houses (dressing.json village garden_plot): one per building, on garden cells 4-12 m
	// out from its garden door (the door that is not the front, away from the road).
	void Plots(const FArea& Area, FRandomStream& R)
	{
		for (const FString& Id : Area.FeatureIds)
		{
			const FBuildingPlan* B = Plan.Buildings.Find(Id);
			const TArray<FIntPoint>* BC = Layout.Cells.Find(Id);
			if (!B || !BC)
			{
				continue;
			}
			for (const ContentionBuildingMesh::FEntrance& E : B->Entrances)
			{
				if (E.Kind != TEXT("door"))
				{
					continue;
				}
				FIntPoint Dir(0, 0);
				for (const FIntPoint D : {FIntPoint(1, 0), FIntPoint(-1, 0), FIntPoint(0, 1), FIntPoint(0, -1)})
				{
					if (BC->Contains(E.Cell - D))
					{
						Dir = D; // the building is behind the door, so outward is D
					}
				}
				const FIntPoint C = E.Cell + Dir * 4;
				if (Dir == FIntPoint(0, 0) || !In(C.X, C.Y) || Garden(C.X, C.Y) < 0.75f || NearRoad(C))
				{
					continue;
				}
				const float Yaw = Dir.X != 0 ? 0.f : 90.f;
				Add(TEXT("plot"), FVector2f((C.X + 0.5f) * CellM, (C.Y + 0.5f) * CellM), Yaw + R.FRandRange(-4.f, 4.f),
					FVector2f(R.FRandRange(5.f, 8.f), R.FRandRange(4.f, 6.f)));
				break;
			}
		}
	}

	bool NearRoad(const FIntPoint& C) const
	{
		for (int32 DY = -3; DY <= 3; ++DY)
		{
			for (int32 DX = -3; DX <= 3; ++DX)
			{
				if (In(C.X + DX, C.Y + DY) && Terr(C.X + DX, C.Y + DY) == TerrainClass::Road)
				{
					return true;
				}
			}
		}
		return false;
	}

	// Mud where a track goes through a hedge or wall gap: every track cell with a hedge or wall cell beside it.
	void GateMud()
	{
		FRandomStream R(static_cast<int32>(StableHash(TEXT("decal/gates"), static_cast<uint32>(Plan.Seed))));
		TSet<FIntPoint> Done;
		for (int32 Y = 0; Y < H; ++Y)
		{
			for (int32 X = 0; X < W; ++X)
			{
				if (Terr(X, Y) != TerrainClass::Track || !(NearFeature(X, Y, Feature::Hedge) || NearFeature(X, Y, Feature::Wall)))
				{
					continue;
				}
				const FIntPoint Key(X / 4, Y / 4); // one splash per 8 m
				if (Done.Contains(Key))
				{
					continue;
				}
				Done.Add(Key);
				// Tracked-out mud (#697): a long, narrow smear along the way the track runs, not a round blob at the hedge end.
				const bool bTrackAlongX = (In(X + 1, Y) && Terr(X + 1, Y) == TerrainClass::Track) || (In(X - 1, Y) && Terr(X - 1, Y) == TerrainClass::Track);
				const float Len = R.FRandRange(4.f, 6.f);
				Add(TEXT("mud"), FVector2f((X + 0.5f) * CellM, (Y + 0.5f) * CellM), (bTrackAlongX ? 0.f : 90.f) + R.FRandRange(-6.f, 6.f),
					FVector2f(Len, Len * 0.4f));
			}
		}
	}

	const FPlan& Plan;
	const FMapLayout& Layout;
	const simcore::GameplayGrid& Grid;
	const ContentionTerrain::FPaint& Paint;
	const int32 W;
	const int32 H;
	TArray<FDecal> Out;
};
} // namespace

TArray<FDecal> PlaceDecals(const FPlan& Plan, const FMapLayout& Layout, const simcore::GameplayGrid& Grid,
	const ContentionTerrain::FPaint& Paint)
{
	if (!Paint.Fits(Grid))
	{
		return {};
	}
	return FDecaler(Plan, Layout, Grid, Paint).Run();
}
} // namespace ContentionDressing
