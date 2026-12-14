#include "ContentionDressing.h"

#include "Math/RandomStream.h"

// Ground cover (#293): grass, verge grass, weeds, dead bracken, reeds, tussocks, fallen logs, stumps and molehills, the
// plan's "soft" items (map01-dressing.md 2: walked through or stepped over, so they never need the sim). Drawn near the
// camera only and faded out with distance (AContentionMapView::BuildCover). Presentation only.

namespace ContentionDressing
{
namespace
{
using simcore::Feature;
using simcore::TerrainClass;

constexpr float CellM = static_cast<float>(simcore::kCellSizeM);

// How each cover asset is drawn. PerM2 = clumps per square metre at 100 % cover (cover_pct items); per_ha items use the
// plan's number. Cull distances (m) are where the fade starts and where the clump is gone. Presentation constants.
struct FCoverDraw
{
	const TCHAR* Asset;
	const TCHAR* Mesh;
	int32 Variants;
	float ScaleMin;
	float ScaleMax;
	float PerM2;
	float FadeFromM;
	float GoneAtM;
};
const FCoverDraw CoverDraws[] = {
	{TEXT("grass_rough"), TEXT("grass"), 3, 0.9f, 1.5f, 0.90f, 110.f, 170.f}, // 0.40 per m2 before #665: no relief at 40 m
	{TEXT("grass_verge"), TEXT("tussock"), 1, 0.9f, 1.4f, 0.45f, 130.f, 200.f},
	{TEXT("sedge_tussock"), TEXT("tussock"), 1, 0.8f, 1.2f, 0.40f, 130.f, 200.f},
	{TEXT("field_fallow"), TEXT("weeds"), 2, 0.8f, 1.2f, 0.10f, 120.f, 180.f},
	// Crop stubble (#883): short dead clumps over the stubble fields, the weeds mesh at a third of its size until the
	// scatter meshes from art arrive. A mesh's fade is shared by every asset that draws it, so these fade with the weeds.
	{TEXT("field_stubble"), TEXT("weeds"), 2, 0.30f, 0.55f, 0.22f, 120.f, 180.f},
	{TEXT("bracken_dead"), TEXT("bracken"), 2, 0.8f, 1.2f, 0.30f, 150.f, 230.f},
	// Reeds stay under 1.2 m (map01-dressing.md 4): the mesh tops out at 1.15 m.
	{TEXT("reeds_low"), TEXT("reeds"), 2, 0.8f, 1.0f, 0.55f, 160.f, 240.f},
	{TEXT("log_fallen"), TEXT("log"), 2, 0.8f, 1.2f, 0.f, 220.f, 320.f},
	{TEXT("stump"), TEXT("stump"), 2, 0.75f, 0.95f, 0.f, 220.f, 320.f},
	{TEXT("molehill"), TEXT("molehill"), 1, 0.7f, 1.1f, 0.f, 100.f, 150.f},
	{TEXT("rock_low"), TEXT("rock"), 2, 0.5f, 0.75f, 0.f, 260.f, 360.f},
};

// Weeds along fences, hedges and walls (#883): rank growth in the strip the mower and the plough miss, one cell wide each side.
const FCoverDraw HedgeWeedDraw = {TEXT("hedge_weeds"), TEXT("weeds"), 2, 0.9f, 1.5f, 0.55f, 120.f, 180.f};

const FCoverDraw* CoverDrawFor(const FString& Asset)
{
	for (const FCoverDraw& D : CoverDraws)
	{
		if (Asset == D.Asset)
		{
			return &D;
		}
	}
	return nullptr;
}

// Presentation-only lattice noise in [0, 1], and its smooth version: patchiness of cover.
float Lattice(int32 X, int32 Y, uint32 Seed)
{
	uint32 H = static_cast<uint32>(X) * 0x8DA6B343u ^ static_cast<uint32>(Y) * 0xD8163841u ^ Seed * 0xCB1AB31Fu;
	H ^= H >> 13;
	H *= 0x5BD1E995u;
	H ^= H >> 15;
	return static_cast<float>(H & 0xFFFFFFu) / static_cast<float>(0xFFFFFFu);
}
float Smooth(float X, float Y, uint32 Seed)
{
	const int32 X0 = FMath::FloorToInt32(X), Y0 = FMath::FloorToInt32(Y);
	const float U = FMath::SmoothStep(0.f, 1.f, X - X0), V = FMath::SmoothStep(0.f, 1.f, Y - Y0);
	return FMath::Lerp(FMath::Lerp(Lattice(X0, Y0, Seed), Lattice(X0 + 1, Y0, Seed), U),
		FMath::Lerp(Lattice(X0, Y0 + 1, Seed), Lattice(X0 + 1, Y0 + 1, Seed), U), V);
}

class FCoverer
{
public:
	FCoverer(const FPlan& InPlan, const FMapLayout& InLayout, const simcore::GameplayGrid& InGrid,
		const ContentionTerrain::FPaint& InPaint, bool bInGroundV2)
		: Plan(InPlan), Layout(InLayout), Grid(InGrid), Paint(InPaint), bGroundV2(bInGroundV2), W(static_cast<int32>(InGrid.width())),
		  H(static_cast<int32>(InGrid.height()))
	{
		NearWater = DistanceField(W, H, [&](int32 X, int32 Y) { return Terr(X, Y) == TerrainClass::Water; }, 4);
		NearLand = DistanceField(W, H, [&](int32 X, int32 Y) { return Terr(X, Y) != TerrainClass::Water; }, 4);
	}

	FScatter Run()
	{
		FScatter Out;
		if (!Paint.Fits(Grid))
		{
			return Out;
		}
		TSet<FString> Once; // verge grass is listed by three areas but painted once
		for (const FArea& Area : Plan.Areas)
		{
			const TArray<FIntPoint> Cells = AreaCells(Area, Layout, Grid);
			for (const FItem& Item : Area.Items)
			{
				const FCoverDraw* D = CoverDrawFor(Item.Asset);
				if (!bGroundV2 && Item.Asset == TEXT("field_stubble"))
				{
					continue;
				}
				if (!D || (Item.Asset == TEXT("grass_verge") && Once.Contains(Item.Asset)))
				{
					continue;
				}
				if (Item.Asset == TEXT("grass_verge"))
				{
					Once.Add(Item.Asset);
				}
				FRandomStream R(static_cast<int32>(StableHash(TEXT("cover/") + Area.Id + TEXT("/") + Item.Asset,
					static_cast<uint32>(Plan.Seed))));
				const TArray<FIntPoint> Pool = Item.Asset == TEXT("grass_verge") ? VergeCells()
					: IsFringeReeds(Area, Item)                                ? FringeCells(Cells)
																			   : Cells;
				float PerCell = 0.f;
				if (Item.CoverPct > 0.f && D->PerM2 > 0.f)
				{
					PerCell = Item.CoverPct / 100.f * D->PerM2 * CellM * CellM;
				}
				else if (Item.PerHa > 0.f)
				{
					PerCell = Item.PerHa * CellM * CellM / 10000.f;
				}
				else if (Item.Count > 0)
				{
					PlaceCount(*D, Item, Pool, R, Out);
					continue;
				}
				for (const FIntPoint& C : Pool)
				{
					if (!Allowed(Item.Asset, C.X, C.Y))
					{
						continue;
					}
					// Patchy: clumps thicken and thin over ~15 m.
					const float Patch = 0.25f + 1.5f * Smooth(C.X / 7.5f, C.Y / 7.5f, StableHash(Item.Asset, 7u));
					const float Want = PerCell * Patch;
					const int32 N = FMath::FloorToInt32(Want) + (R.FRand() < FMath::Frac(Want) ? 1 : 0);
					for (int32 K = 0; K < N; ++K)
					{
						// Not FRand(): C + 0.99999 rounds up to the next cell in float at x ~ 500.
						Emit(*D, R, FVector2f((C.X + R.FRandRange(0.02f, 0.98f)) * CellM, (C.Y + R.FRandRange(0.02f, 0.98f)) * CellM),
							Out);
					}
				}
			}
		}
		if (bGroundV2)
		{
			PlaceHedgeWeeds(Out);
		}
		for (const FCoverDraw& D : CoverDraws)
		{
			for (int32 V = 0; V < D.Variants; ++V)
			{
				Out.CullM.Add(FName(*FString::Printf(TEXT("%s_%d"), D.Mesh, V)), FVector2f(D.FadeFromM, D.GoneAtM));
			}
		}
		return Out;
	}

private:
	// Weeds in the one-cell ring round every hedge, fence and wall cell, not on a feature, road, track, water or built-up
	// cell, patchy like the rest of the cover. Same seed, same weeds.
	void PlaceHedgeWeeds(FScatter& Out)
	{
		FRandomStream R(static_cast<int32>(StableHash(TEXT("cover/hedge_weeds"), static_cast<uint32>(Plan.Seed))));
		for (int32 Y = 0; Y < H; ++Y)
		{
			for (int32 X = 0; X < W; ++X)
			{
				if (!Allowed(HedgeWeedDraw.Asset, X, Y))
				{
					continue;
				}
				bool bNear = false;
				for (int32 DY = -1; DY <= 1 && !bNear; ++DY)
				{
					for (int32 DX = -1; DX <= 1 && !bNear; ++DX)
					{
						const Feature F = In(X + DX, Y + DY) ? Feat(X + DX, Y + DY) : Feature::None;
						bNear = F == Feature::Hedge || F == Feature::Fence || F == Feature::Wall;
					}
				}
				if (!bNear)
				{
					continue;
				}
				const float Patch = 0.3f + 1.4f * Smooth(X / 5.f, Y / 5.f, StableHash(HedgeWeedDraw.Asset, 11u));
				const float Want = HedgeWeedDraw.PerM2 * CellM * CellM * Patch;
				const int32 N = FMath::FloorToInt32(Want) + (R.FRand() < FMath::Frac(Want) ? 1 : 0);
				for (int32 K = 0; K < N; ++K)
				{
					Emit(HedgeWeedDraw, R,
						FVector2f((X + R.FRandRange(0.02f, 0.98f)) * CellM, (Y + R.FRandRange(0.02f, 0.98f)) * CellM), Out);
				}
			}
		}
	}

	bool In(int32 X, int32 Y) const { return X >= 0 && Y >= 0 && X < W && Y < H; }
	Feature Feat(int32 X, int32 Y) const { return Grid.featureAt(static_cast<uint32>(X), static_cast<uint32>(Y)); }
	TerrainClass Terr(int32 X, int32 Y) const { return Grid.terrainAt(static_cast<uint32>(X), static_cast<uint32>(Y)); }

	// The cell's paint: the mean of its four corners.
	FVector4f CellPaint(int32 X, int32 Y) const
	{
		const int32 CW = W + 1;
		return (Paint.Layers[Y * CW + X] + Paint.Layers[Y * CW + X + 1] + Paint.Layers[(Y + 1) * CW + X]
				   + Paint.Layers[(Y + 1) * CW + X + 1])
			* 0.25f;
	}

	// Pond fringe (dressing.json farm reeds_low, band_m [0, 4]): within 4 m of the water's edge, in the water or on the bank.
	bool OnFringe(int32 X, int32 Y) const
	{
		const int32 K = Y * W + X;
		return Terr(X, Y) == TerrainClass::Water ? NearLand[K] <= 2.f * CellM : NearWater[K] <= 2.f * CellM;
	}

	bool IsFringeReeds(const FArea& Area, const FItem& Item) const
	{
		return Item.Asset == TEXT("reeds_low")
			&& Area.TerrainIds.ContainsByPredicate([&](const FString& Id) {
				   const TArray<FIntPoint>* C = Layout.Cells.Find(Id);
				   return C && C->Num() > 0 && Terr((*C)[0].X, (*C)[0].Y) == TerrainClass::Water;
			   });
	}

	// The area's water cells and the bank round them.
	TArray<FIntPoint> FringeCells(const TArray<FIntPoint>& Cells) const
	{
		TSet<FIntPoint> Seen;
		TArray<FIntPoint> Out;
		for (const FIntPoint& C : Cells)
		{
			if (!In(C.X, C.Y) || Terr(C.X, C.Y) != TerrainClass::Water)
			{
				continue;
			}
			for (int32 DY = -2; DY <= 2; ++DY)
			{
				for (int32 DX = -2; DX <= 2; ++DX)
				{
					const FIntPoint N(C.X + DX, C.Y + DY);
					if (In(N.X, N.Y) && !Seen.Contains(N) && OnFringe(N.X, N.Y))
					{
						Seen.Add(N);
						Out.Add(N);
					}
				}
			}
		}
		Out.Sort([](const FIntPoint& A, const FIntPoint& B) { return A.Y != B.Y ? A.Y < B.Y : A.X < B.X; });
		return Out;
	}

	TArray<FIntPoint> VergeCells() const
	{
		TArray<FIntPoint> Out;
		for (int32 Y = 0; Y < H; ++Y)
		{
			for (int32 X = 0; X < W; ++X)
			{
				if (CellPaint(X, Y).Z >= 0.5f)
				{
					Out.Add(FIntPoint(X, Y));
				}
			}
		}
		return Out;
	}

	// Soft cover never stands on a road, track, wall, building or hedge cell; reeds stand in the pond's shallow edge and
	// along its bank; on built-up ground only lawn grass, and only on garden cells.
	bool Allowed(const FString& Asset, int32 X, int32 Y) const
	{
		if (!In(X, Y) || Feat(X, Y) != Feature::None)
		{
			return false;
		}
		const TerrainClass T = Terr(X, Y);
		if (T == TerrainClass::Road || T == TerrainClass::Track)
		{
			return false;
		}
		if (Asset == TEXT("reeds_low") && T != TerrainClass::Marsh)
		{
			return OnFringe(X, Y);
		}
		if (T == TerrainClass::Water)
		{
			return false;
		}
		if (T == TerrainClass::Urban)
		{
			return Asset == TEXT("grass_rough") && CellPaint(X, Y).X >= 0.75f;
		}
		const FVector4f P = CellPaint(X, Y);
		if (Asset == TEXT("field_fallow") && P.Z >= 0.5f)
		{
			return false; // the verge strip has its own grass
		}
		return true;
	}

	void PlaceCount(const FCoverDraw& D, const FItem& Item, const TArray<FIntPoint>& Cells, FRandomStream& R, FScatter& Out)
	{
		TArray<FIntPoint> Pool = Cells.FilterByPredicate([&](const FIntPoint& C) { return Allowed(Item.Asset, C.X, C.Y); });
		for (int32 N = 0; N < Item.Count && Pool.Num() > 0; ++N)
		{
			const int32 Pick = R.RandRange(0, Pool.Num() - 1);
			const FIntPoint C = Pool[Pick];
			Pool.RemoveAtSwap(Pick);
			Emit(D, R, FVector2f((C.X + 0.5f) * CellM, (C.Y + 0.5f) * CellM), Out);
		}
	}

	void Emit(const FCoverDraw& D, FRandomStream& R, FVector2f At, FScatter& Out)
	{
		FInstance I;
		I.Asset = D.Asset;
		I.Mesh = FName(*FString::Printf(TEXT("%s_%d"), D.Mesh, R.RandRange(0, D.Variants - 1)));
		I.AtM = At;
		I.YawDeg = R.FRandRange(0.f, 360.f);
		I.Scale = R.FRandRange(D.ScaleMin, D.ScaleMax);
		Out.Instances.Add(I);
		Out.Placed.FindOrAdd(D.Asset)++;
	}

	const FPlan& Plan;
	const FMapLayout& Layout;
	const simcore::GameplayGrid& Grid;
	const ContentionTerrain::FPaint& Paint;
	const bool bGroundV2; // false: the cover as before #883 (for the frame-time A/B)
	const int32 W;
	const int32 H;
	TArray<float> NearWater;
	TArray<float> NearLand;
};
} // namespace

FScatter ScatterCover(const FPlan& Plan, const FMapLayout& Layout, const simcore::GameplayGrid& Grid,
	const ContentionTerrain::FPaint& Paint, bool bGroundV2)
{
	return FCoverer(Plan, Layout, Grid, Paint, bGroundV2).Run();
}
} // namespace ContentionDressing
