#include "ContentionDressing.h"

#include "Dom/JsonObject.h"
#include "Math/RandomStream.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "simcore/map.h"

namespace ContentionDressing
{
namespace
{
using simcore::Feature;
using simcore::TerrainClass;

constexpr float CellM = static_cast<float>(simcore::kCellSizeM);
constexpr float CellAreaM2 = CellM * CellM;

// How each plan asset this pass draws is drawn: mesh name, variants (<mesh>_0..), scale range. Presentation constants.
struct FDraw
{
	const TCHAR* Asset;
	const TCHAR* Mesh;
	int32 Variants;
	float ScaleMin;
	float ScaleMax;
	bool bTree; // a tree in the open keeps 2 cells from buildings
};
const FDraw Draws[] = {
	{TEXT("tree_birch"), TEXT("tree_birch"), 3, 1.05f, 1.45f, true},
	{TEXT("tree_oak"), TEXT("tree_oak"), 2, 1.1f, 1.4f, true},
	{TEXT("tree_hornbeam"), TEXT("tree_hornbeam"), 2, 1.0f, 1.3f, true},
	{TEXT("tree_pine"), TEXT("tree_pine"), 3, 0.85f, 1.1f, true},
	{TEXT("tree_alder"), TEXT("tree_alder"), 1, 1.0f, 1.3f, true},
	{TEXT("tree_willow"), TEXT("tree_willow"), 1, 1.1f, 1.3f, true},
	{TEXT("tree_lime_avenue"), TEXT("tree_lime"), 2, 1.1f, 1.3f, true},
	{TEXT("tree_yard"), TEXT("tree_lime"), 2, 0.9f, 1.1f, true},
	{TEXT("tree_pine_yard"), TEXT("tree_pine"), 3, 0.85f, 1.1f, true}, // the yard pines (#698): the woods' pine mesh, sized by the sim tree's height
	{TEXT("tree_fruit"), TEXT("tree_fruit"), 2, 0.9f, 1.2f, true},
	{TEXT("snag_dead"), TEXT("snag"), 2, 0.8f, 1.2f, true},
	{TEXT("shrub_understorey"), TEXT("shrub"), 3, 0.9f, 1.1f, false},
	{TEXT("hedge_standard"), TEXT("tree_oak"), 2, 1.1f, 1.3f, false},
	{TEXT("gravestone"), TEXT("gravestone"), 3, 0.92f, 1.08f, false},
	{TEXT("power_pole"), TEXT("pole"), 1, 1.3f, 1.4f, false},
	{TEXT("street_lamp"), TEXT("lamp"), 1, 1.6f, 1.7f, false},
	{TEXT("barrel"), TEXT("barrel"), 1, 0.95f, 1.05f, false},
	{TEXT("tyre"), TEXT("tyre"), 1, 0.9f, 1.1f, false},
	{TEXT("bin"), TEXT("bin"), 1, 0.95f, 1.05f, false},
	{TEXT("utility_box"), TEXT("utility_box"), 1, 0.95f, 1.05f, false},
};

const FDraw* DrawFor(const FString& Asset)
{
	for (const FDraw& D : Draws)
	{
		if (Asset == D.Asset)
		{
			return &D;
		}
	}
	return nullptr;
}

// Typed JSON access for untrusted files: the wrong type gives nothing (never a null object to call through).
TSharedPtr<FJsonObject> ObjectOf(const TSharedPtr<FJsonValue>& V)
{
	return V.IsValid() && V->Type == EJson::Object ? V->AsObject() : nullptr;
}

bool NumberOf(const TSharedPtr<FJsonValue>& V, double& Out)
{
	return V.IsValid() && V->Type == EJson::Number && V->TryGetNumber(Out);
}

// A whole number, as simcore's map loader requires for coordinates (maps.md: integers only, no fractions).
bool IntegerOf(const TSharedPtr<FJsonValue>& V, std::int64_t& Out)
{
	constexpr double Limit = 9007199254740992.0; // 2^53: every integer below is exact in a double
	double D = 0;
	if (!NumberOf(V, D) || D != FMath::FloorToDouble(D) || FMath::Abs(D) >= Limit)
	{
		return false;
	}
	Out = static_cast<std::int64_t>(D);
	return true;
}

TArray<FString> Strings(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field)
{
	TArray<FString> Out;
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (Obj->TryGetArrayField(Field, Arr))
	{
		for (const TSharedPtr<FJsonValue>& V : *Arr)
		{
			FString S;
			if (V.IsValid() && V->TryGetString(S))
			{
				Out.Add(S);
			}
		}
	}
	return Out;
}

bool Points(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field, std::vector<simcore::MapPoint>& Out)
{
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Obj->TryGetArrayField(Field, Arr))
	{
		return false;
	}
	for (const TSharedPtr<FJsonValue>& V : *Arr)
	{
		const TArray<TSharedPtr<FJsonValue>>* P = nullptr;
		simcore::MapPoint Point{};
		if (!V.IsValid() || !V->TryGetArray(P) || P->Num() != 2 || !IntegerOf((*P)[0], Point.x)
			|| !IntegerOf((*P)[1], Point.y))
		{
			return false; // not a shape simcore would have loaded: draw nothing rather than the wrong cells
		}
		Out.push_back(Point);
	}
	return Out.size() >= 2;
}

TArray<FIntPoint> ToCells(const std::vector<simcore::CellXY>& In, uint32 GridCells)
{
	TArray<FIntPoint> Out;
	for (const simcore::CellXY& C : In)
	{
		if (C.x >= 0 && C.y >= 0 && static_cast<uint32>(C.x) < GridCells && static_cast<uint32>(C.y) < GridCells)
		{
			Out.AddUnique(FIntPoint(C.x, C.y));
		}
	}
	return Out;
}

// Smooth value noise in [0, 1] (presentation only): clumps of pines.
float Hash01(int32 X, int32 Y, uint32 Seed)
{
	uint32 H = static_cast<uint32>(X) * 73856093u ^ static_cast<uint32>(Y) * 19349663u ^ Seed * 83492791u;
	H ^= H >> 13;
	H *= 0x5bd1e995u;
	H ^= H >> 15;
	return static_cast<float>(H & 0xFFFFFF) / static_cast<float>(0xFFFFFF);
}
float ValueNoise(float X, float Y, uint32 Seed)
{
	const int32 X0 = FMath::FloorToInt(X), Y0 = FMath::FloorToInt(Y);
	const float Fx = FMath::SmoothStep(0.f, 1.f, X - X0), Fy = FMath::SmoothStep(0.f, 1.f, Y - Y0);
	const float A = FMath::Lerp(Hash01(X0, Y0, Seed), Hash01(X0 + 1, Y0, Seed), Fx);
	const float B = FMath::Lerp(Hash01(X0, Y0 + 1, Seed), Hash01(X0 + 1, Y0 + 1, Seed), Fx);
	return FMath::Lerp(A, B, Fy);
}

FVector2f ClosestOnSpan(FVector2f At, const FSpan& S)
{
	const FVector2f AB = S.B - S.A;
	const float L2 = AB.SizeSquared();
	const float T = L2 > 1e-6f ? FMath::Clamp(FVector2f::DotProduct(At - S.A, AB) / L2, 0.f, 1.f) : 0.f;
	return S.A + AB * T;
}

class FScatterer
{
public:
	FScatterer(const FPlan& InPlan, const FMapLayout& InLayout, const simcore::GameplayGrid& InGrid,
		const std::vector<simcore::MapTree>* InSimTrees)
		: Plan(InPlan), Layout(InLayout), Grid(InGrid), W(static_cast<int32>(InGrid.width())), H(static_cast<int32>(InGrid.height()))
	{
		Taken.Init(false, W * H);
		BuildingDistance = Distance([&](int32 X, int32 Y) { return Feat(X, Y) == Feature::Building; }, 3);
		if (InSimTrees)
		{
			for (const simcore::MapTree& T : *InSimTrees)
			{
				SimTrees.Add(T);
				SimAssets.Add(UTF8_TO_TCHAR(T.asset.c_str()));
			}
		}
	}

	FScatter Run()
	{
		PlaceSimTrees();
		for (const FArea& Area : Plan.Areas)
		{
			const TArray<FIntPoint> Cells = AreaCells(Area);
			TArray<bool> InArea;
			InArea.Init(false, W * H);
			for (const FIntPoint& C : Cells)
			{
				InArea[C.Y * W + C.X] = true;
			}
			// Metres from the area's edge (to the nearest cell outside it), for band_m.
			const TArray<float> Depth = Distance([&](int32 X, int32 Y) { return !InArea[Y * W + X]; }, 200);
			// A wood mass (every cell forest: the woods, copses, orchards) keeps its own trees; elsewhere the sim's lone
			// trees are the only ones of their assets. Decided by the sim's terrain, not the area's id (#828).
			bool bWoodMass = !Cells.IsEmpty();
			for (const FIntPoint& C : Cells)
			{
				bWoodMass &= Terr(C.X, C.Y) == TerrainClass::Forest;
			}
			for (const FItem& Item : Area.Items)
			{
				PlaceItem(Area, Item, Cells, Depth, bWoodMass);
			}
		}
		PlaceHedges();
		ClearWires();
		Out.NotDrawn.Sort();
		return MoveTemp(Out);
	}

private:
	Feature Feat(int32 X, int32 Y) const { return Grid.featureAt(static_cast<uint32>(X), static_cast<uint32>(Y)); }
	TerrainClass Terr(int32 X, int32 Y) const { return Grid.terrainAt(static_cast<uint32>(X), static_cast<uint32>(Y)); }
	bool In(int32 X, int32 Y) const { return X >= 0 && Y >= 0 && X < W && Y < H; }

	template <typename F> TArray<float> Distance(F Source, int32 MaxCells) const
	{
		return DistanceField(W, H, Source, MaxCells);
	}

	TArray<FIntPoint> AreaCells(const FArea& Area) const
	{
		return ContentionDressing::AreaCells(Area, Layout, Grid);
	}

	// Keep-clear rules for rigid objects (map01-dressing.md 2.6): no road, track, water, feature or building cell; one
	// per cell; trees in the open 2 cells from buildings.
	bool Clear(int32 X, int32 Y, bool bTree) const
	{
		if (!In(X, Y) || Taken[Y * W + X] || Feat(X, Y) != Feature::None)
		{
			return false;
		}
		const TerrainClass T = Terr(X, Y);
		if (T == TerrainClass::Road || T == TerrainClass::Track || T == TerrainClass::Water)
		{
			return false;
		}
		return !bTree || BuildingDistance[Y * W + X] > 2.f * CellM;
	}

	void Emit(const FDraw& D, FRandomStream& R, int32 X, int32 Y, float ScaleMul = 1.f, float Jitter = 0.8f)
	{
		Emit(D, R, FVector2f((X + 0.5f) * CellM + R.FRandRange(-Jitter, Jitter), (Y + 0.5f) * CellM + R.FRandRange(-Jitter, Jitter)),
			ScaleMul);
		Taken[Y * W + X] = true;
	}

	void Emit(const FDraw& D, FRandomStream& R, FVector2f At, float ScaleMul = 1.f)
	{
		FInstance I;
		I.Asset = D.Asset;
		I.Mesh = FName(*FString::Printf(TEXT("%s_%d"), D.Mesh, R.RandRange(0, D.Variants - 1)));
		I.AtM = At;
		I.YawDeg = R.FRandRange(0.f, 360.f);
		I.Scale = R.FRandRange(D.ScaleMin, D.ScaleMax) * ScaleMul;
		Out.Instances.Add(I);
		Out.Placed.FindOrAdd(D.Asset)++;
	}

	void NotDrawn(const FString& Asset)
	{
		Out.NotDrawn.AddUnique(Asset);
	}

	// The map's lone trees (#641): one instance each at the sim's own point. Their cells are taken first, so nothing else
	// the plan scatters lands on one. Variant and yaw come from a stream of the tree's id: the same map, the same trees.
	void PlaceSimTrees()
	{
		for (int32 N = 0; N < SimTrees.Num(); ++N)
		{
			const simcore::MapTree& T = SimTrees[N];
			const FString Asset = UTF8_TO_TCHAR(T.asset.c_str());
			const FDraw* D = DrawFor(Asset);
			if (!D)
			{
				NotDrawn(Asset); // an asset this pass has no mesh for: the sim still has the tree
				continue;
			}
			FRandomStream R(static_cast<int32>(StableHash(UTF8_TO_TCHAR(T.id.c_str()), static_cast<uint32>(Plan.Seed))));
			FInstance I;
			I.Asset = Asset;
			I.Variant = R.RandRange(0, D->Variants - 1);
			I.Mesh = FName(*FString::Printf(TEXT("%s_%d"), D->Mesh, I.Variant));
			I.AtM = FVector2f(T.x, T.y);
			I.YawDeg = R.FRandRange(0.f, 360.f);
			I.HeightM = T.heightM;
			I.SimTree = N;
			Out.Instances.Add(I);
			Out.Placed.FindOrAdd(Asset)++;
			const int32 X = FMath::FloorToInt(T.x / CellM), Y = FMath::FloorToInt(T.y / CellM);
			if (In(X, Y))
			{
				Taken[Y * W + X] = true;
			}
		}
	}

	void PlaceItem(const FArea& Area, const FItem& Item, const TArray<FIntPoint>& Cells, const TArray<float>& Depth,
		bool bWoodMass)
	{
		if (SimAssets.Contains(Item.Asset) && !bWoodMass)
		{
			return; // the sim's trees are these (PlaceSimTrees); a wood mass's own trees stay the plan's
		}
		const FDraw* D = DrawFor(Item.Asset);
		const FString* Class = Plan.AssetClass.Find(Item.Asset);
		if (!D || (Class && *Class == TEXT("bulky")))
		{
			// Ground cover, decals, walls (drawn from the grid) and bulky props (map01-dressing.md 4) are not scattered.
			if (!Item.Asset.StartsWith(TEXT("wall_")) && Item.Asset != TEXT("hedge_mass"))
			{
				NotDrawn(Item.Asset);
			}
			return;
		}
		FRandomStream R(static_cast<int32>(StableHash(Area.Id + TEXT("/") + Item.Asset, static_cast<uint32>(Plan.Seed))));
		auto InBand = [&](const FIntPoint& C) {
			const float Dm = Depth[C.Y * W + C.X] - CellM / 2;
			return Dm >= Item.BandFrom && (Item.BandTo < 0.f || Dm < Item.BandTo);
		};
		if (Item.PerHa > 0.f || (Item.CoverPct > 0.f && Item.Asset == TEXT("shrub_understorey")))
		{
			// Density: each cell in band draws its chance from its own share of a hectare.
			float P = Item.PerHa > 0.f ? Item.PerHa * CellAreaM2 / 10000.f : Item.CoverPct / 100.f * CellAreaM2 / 4.9f;
			// Shrub height grows with depth (map01-dressing.md 2.3: <= 1.0 m, <= 1.5 m, up to 2.5 m on a ~1.7 m mesh).
			const float ShrubScale = Item.BandTo < 0.f ? 1.25f : (Item.BandTo <= 10.f ? 0.6f : 0.85f);
			for (const FIntPoint& C : Cells)
			{
				if (!InBand(C) || !Clear(C.X, C.Y, D->bTree))
				{
					continue;
				}
				float Pc = P;
				if (Item.Asset == TEXT("tree_pine"))
				{
					Pc *= ValueNoise(C.X * CellM / 28.f, C.Y * CellM / 28.f, Plan.Seed) > 0.45f ? 1.8f : 0.15f; // clumps
				}
				else if (Item.Asset == TEXT("tree_birch") && Item.PerHa > 1.f)
				{
					Pc *= Depth[C.Y * W + C.X] < 12.f ? 1.8f : 0.7f; // favours the edge
				}
				if (R.FRand() < Pc)
				{
					Emit(*D, R, C.X, C.Y, Item.Asset == TEXT("shrub_understorey") ? ShrubScale : 1.f);
				}
			}
			return;
		}
		if (Item.Count > 0)
		{
			TArray<FIntPoint> Pool;
			for (const FIntPoint& C : SpecialPool(Area, Item, Cells, Depth))
			{
				if (InBand(C) && Clear(C.X, C.Y, D->bTree))
				{
					Pool.Add(C);
				}
			}
			for (int32 N = 0; N < Item.Count && Pool.Num() > 0; ++N)
			{
				const int32 Pick = R.RandRange(0, Pool.Num() - 1);
				const FIntPoint C = Pool[Pick];
				Pool.RemoveAtSwap(Pick);
				if (Clear(C.X, C.Y, D->bTree))
				{
					const bool bGrave = Item.Asset == TEXT("gravestone");
					const int32 Before = Out.Instances.Num();
					Emit(*D, R, C.X, C.Y, 1.f, bGrave ? 0.12f : 0.8f);
					if (bGrave && Out.Instances.Num() > Before) // Emit always adds one; the check keeps Last() from ever being another stone
					{
						// Churchyard stones stand in rows, all facing the same way, give or take a few degrees (#697).
						Out.Instances.Last().YawDeg = R.FRandRange(-3.f, 3.f);
					}
				}
			}
			return;
		}
		if (Item.SpacingM > 0.f)
		{
			PlaceAlongLines(Area, Item, *D, R);
			return;
		}
		NotDrawn(Item.Asset);
	}

	// Cells a counted item may go in, by the plan's rule for it.
	TArray<FIntPoint> SpecialPool(const FArea& Area, const FItem& Item, const TArray<FIntPoint>& Cells, const TArray<float>& Depth) const
	{
		TArray<FIntPoint> Pool;
		if (Item.Asset == TEXT("gravestone") || (Item.Asset == TEXT("tree_lime_avenue")))
		{
			// The churchyard, between its wall and the church.
			for (const TPair<FString, TArray<FIntPoint>>& P : Layout.Cells)
			{
				if (P.Key.EndsWith(TEXT("#inside")) && P.Key.Contains(TEXT("church")))
				{
					for (const FIntPoint& C : P.Value)
					{
						// Gravestones go in rows (every other cell row), not scattered (#697).
						if (Item.Asset != TEXT("gravestone") || (C.Y & 1) == 0)
						{
							Pool.Add(C);
						}
					}
				}
			}
			return Pool;
		}
		for (const FIntPoint& C : Cells)
		{
			const TerrainClass T = Terr(C.X, C.Y);
			bool bNearWater = false;
			for (int32 Dy = -2; Dy <= 2; ++Dy)
			{
				for (int32 Dx = -2; Dx <= 2; ++Dx)
				{
					bNearWater |= In(C.X + Dx, C.Y + Dy) && Terr(C.X + Dx, C.Y + Dy) == TerrainClass::Water;
				}
			}
			if (Item.Asset == TEXT("tree_willow") && !bNearWater)
			{
				continue; // pond bank
			}
			if (Item.Asset == TEXT("tree_alder") && Depth[C.Y * W + C.X] > 6.f)
			{
				continue; // along the edge
			}
			if (Area.Id == TEXT("village") && T != TerrainClass::Urban)
			{
				continue;
			}
			Pool.Add(C);
		}
		return Pool;
	}

	void PlaceAlongLines(const FArea& Area, const FItem& Item, const FDraw& D, FRandomStream& R)
	{
		for (const FString& Id : Area.TerrainIds)
		{
			const TArray<FVector2f>* Line = Layout.Lines.Find(Id);
			if (!Line || Line->Num() < 2 || (Id == TEXT("track_ridge") && Item.Asset == TEXT("power_pole")))
			{
				continue; // track_ridge has no pole line (dressing.json tracks: track_farm only)
			}
			const float HalfRoadM = (Layout.HalfWidthCells.FindRef(Id) + 0.5f) * CellM;
			// 2.6.1 rule 2: where the area also has a pole line, the avenue stands on the other side of the road only.
			const bool bAvenueOneSide = Item.Asset == TEXT("tree_lime_avenue") && !Id.StartsWith(TEXT("track"))
				&& Area.Items.ContainsByPredicate([](const FItem& I) { return I.Asset == TEXT("power_pole"); });
			const int32 PoleLine = NextPoleLine++;
			TArray<float> Offsets;
			if (Item.Asset == TEXT("tree_lime_avenue"))
			{
				Offsets = {HalfRoadM + 4.f, -(HalfRoadM + 4.f)}; // both sides, 4 m outside the road cells
			}
			else if (Item.Asset == TEXT("power_pole"))
			{
				Offsets = {Id.StartsWith(TEXT("track")) ? 4.f : 8.f}; // west of the road (left going north) / north of the track
			}
			else
			{
				NotDrawn(Item.Asset);
				return;
			}
			float Carry = Item.SpacingM * 0.5f;
			for (int32 I = 0; I + 1 < Line->Num(); ++I)
			{
				const FVector2f A = (*Line)[I], B = (*Line)[I + 1];
				const float Len = FVector2f::Distance(A, B);
				const FVector2f U = (B - A) / FMath::Max(Len, 1e-3f);
				FVector2f Left(-U.Y, U.X);
				for (float S = Carry; S < Len; S += Item.SpacingM)
				{
					for (float Off : Offsets)
					{
						// The pole side is -Left where Left points east (below): the avenue keeps the other one.
						if (bAvenueOneSide && (Off > 0.f) != (Left.X > 0.f))
						{
							continue;
						}
						FVector2f Side = Left;
						if (Item.Asset == TEXT("power_pole") && Id.StartsWith(TEXT("track")) && Left.Y < 0.f)
						{
							Side = -Left; // north of the track
						}
						if (Item.Asset == TEXT("power_pole") && !Id.StartsWith(TEXT("track")) && Left.X > 0.f)
						{
							Side = -Left; // west of the road
						}
						const FVector2f P = A + U * S + Side * Off;
						const int32 X = FMath::FloorToInt(P.X / CellM), Y = FMath::FloorToInt(P.Y / CellM);
						if (!Clear(X, Y, false) || NearGapOrVillage(X, Y, Item.Asset))
						{
							continue;
						}
						Emit(D, R, P);
						Taken[Y * W + X] = true;
						if (Item.Asset == TEXT("power_pole"))
						{
							// Wires run pole to pole along this line (#293): number the line, and turn the crossarm across it.
							Out.Instances.Last().Line = PoleLine;
							Out.Instances.Last().YawDeg = FMath::RadiansToDegrees(FMath::Atan2(U.Y, U.X)) + 90.f;
						}
						if (Item.Asset == TEXT("power_pole") && Terr(X, Y) == TerrainClass::Urban)
						{
							// Street lamps hang on the west-side poles in the village (dressing.json village).
							if (const FDraw* Lamp = DrawFor(TEXT("street_lamp")))
							{
								Emit(*Lamp, R, P + Side * -0.4f);
								Out.Instances.Last().YawDeg = FMath::RadiansToDegrees(FMath::Atan2(-Side.Y, -Side.X));
							}
						}
					}
				}
				Carry = FMath::Fmod(Carry - Len, Item.SpacingM);
				if (Carry < 0.f)
				{
					Carry += Item.SpacingM;
				}
			}
		}
	}

	// Avenue trees skip the village and the cell either side of a hedge or wall gap (map01-dressing.md 2.6).
	bool NearGapOrVillage(int32 X, int32 Y, const FString& Asset) const
	{
		if (Asset != TEXT("tree_lime_avenue"))
		{
			return false;
		}
		for (int32 Dy = -2; Dy <= 2; ++Dy)
		{
			for (int32 Dx = -2; Dx <= 2; ++Dx)
			{
				if (!In(X + Dx, Y + Dy))
				{
					continue;
				}
				const Feature F = Feat(X + Dx, Y + Dy);
				if (F == Feature::Hedge || F == Feature::Wall || Terr(X + Dx, Y + Dy) == TerrainClass::Urban
					|| Terr(X + Dx, Y + Dy) == TerrainClass::Track)
				{
					return true;
				}
			}
		}
		return false;
	}

	// Tree clearance under power lines (map01-dressing.md 2.6.1), once every pole is placed. A tree whose trunk is
	// closer to a span than its crown radius + wire_clear_m (in forest: also woods_corridor_m / 2, tall shrubs too)
	// moves straight away from the nearest span by what it lacks, if that is at most WireMoveM and the new spot keeps
	// the section 2.6 rules; otherwise it is dropped. Poles, lamps and ground cover are not trees.
	void ClearWires()
	{
		if (Plan.WireClearM < 0.f)
		{
			return;
		}
		const TArray<FSpan> Spans = WireSpans(Out, Plan, Layout);
		if (Spans.IsEmpty())
		{
			return;
		}
		auto Nearest = [&](FVector2f At, FVector2f& Away) {
			float Best = TNumericLimits<float>::Max();
			for (const FSpan& S : Spans)
			{
				const FVector2f Q = ClosestOnSpan(At, S);
				const float D = FVector2f::Distance(At, Q);
				if (D < Best)
				{
					Best = D;
					Away = At - Q;
				}
			}
			return Best;
		};
		auto CellOf = [](FVector2f At) { return FIntPoint(FMath::FloorToInt(At.X / CellM), FMath::FloorToInt(At.Y / CellM)); };
		// The distance this object must keep from every span; 0 = not subject to the rule.
		auto Needed = [&](const FInstance& I, FVector2f At) {
			const float* Crown = Plan.CrownRadiusM.Find(I.Asset);
			float Need = Crown ? *Crown + Plan.WireClearM : 0.f;
			const FIntPoint C = CellOf(At);
			if ((Crown || I.Asset == TEXT("shrub_understorey")) && In(C.X, C.Y) && Terr(C.X, C.Y) == TerrainClass::Forest)
			{
				Need = FMath::Max(Need, Plan.WoodsCorridorM * 0.5f);
			}
			return Need;
		};
		TArray<FInstance> Kept;
		Kept.Reserve(Out.Instances.Num());
		for (FInstance& I : Out.Instances)
		{
			if (I.SimTree >= 0)
			{
				Kept.Add(MoveTemp(I)); // the sim's point: the map's generator already kept it clear of the wires (2.6.1)
				continue;
			}
			FVector2f Away;
			const float Need = Needed(I, I.AtM);
			const float D = Need > 0.f ? Nearest(I.AtM, Away) : 0.f;
			if (Need <= 0.f || D >= Need)
			{
				Kept.Add(MoveTemp(I));
				continue;
			}
			const FIntPoint From = CellOf(I.AtM);
			const float Move = Need - D; // the 2 m limit applies to what it lacks; the move adds 1 cm so it lands past the line
			if (Move <= WireMoveM && D > 1e-3f)
			{
				const FVector2f To = I.AtM + Away / D * (Move + 0.01f);
				const FIntPoint C = CellOf(To);
				const bool bCellOk = C == From
					|| (I.Asset == TEXT("hedge_standard") ? In(C.X, C.Y) && !Taken[C.Y * W + C.X] && Feat(C.X, C.Y) == Feature::Hedge
														  : Clear(C.X, C.Y, true));
				FVector2f Unused;
				if (bCellOk && Nearest(To, Unused) >= Needed(I, To))
				{
					if (C != From)
					{
						Taken[From.Y * W + From.X] = false;
						Taken[C.Y * W + C.X] = true;
					}
					I.AtM = To;
					++Out.WireMoved;
					Kept.Add(MoveTemp(I));
					continue;
				}
			}
			if (In(From.X, From.Y))
			{
				Taken[From.Y * W + From.X] = false;
			}
			Out.Placed.FindOrAdd(I.Asset)--;
			++Out.WireDropped;
		}
		Out.Instances = MoveTemp(Kept);
	}

	// Hedge mass on every hedge cell and nowhere else (map01-dressing.md 2.1), laid along its line; a standard tree
	// about every 40 m inside the hedge cells.
	void PlaceHedges()
	{
		const FItem* Standard = nullptr;
		for (const FArea& A : Plan.Areas)
		{
			for (const FItem& I : A.Items)
			{
				if (I.Asset == TEXT("hedge_standard"))
				{
					Standard = &I;
				}
			}
		}
		FRandomStream R(static_cast<int32>(StableHash(TEXT("hedge_mass"), static_cast<uint32>(Plan.Seed))));
		const FDraw* Tree = DrawFor(TEXT("hedge_standard"));
		const int32 Every = Standard && Standard->SpacingM > 0.f ? FMath::Max(1, FMath::RoundToInt(Standard->SpacingM / CellM)) : 0;
		int32 Count = 0;
		for (int32 Y = 0; Y < H; ++Y)
		{
			for (int32 X = 0; X < W; ++X)
			{
				if (Feat(X, Y) != Feature::Hedge)
				{
					continue;
				}
				const bool bAlongX = (In(X + 1, Y) && Feat(X + 1, Y) == Feature::Hedge) || (In(X - 1, Y) && Feat(X - 1, Y) == Feature::Hedge);
				FInstance I;
				I.Asset = TEXT("hedge_mass");
				// Hedges are not one tube (#697): height, width and species change along a run, on smooth noise, so a stretch is
				// clipped low, another is left to grow, a few cells are thin, and a stretch is a different plant. Cosmetic only:
				// the sim's hedge cell is the cover (rule 3). Stable per place (the same map, the same hedge).
				const float Px = (X + 0.5f) * CellM, Py = (Y + 0.5f) * CellM;
				const float Tall = ValueNoise(Px / 14.f, Py / 14.f, Plan.Seed + 11u);
				const float Wide = ValueNoise(Px / 9.f, Py / 9.f, Plan.Seed + 23u);
				const float Gap = ValueNoise(Px / 5.f, Py / 5.f, Plan.Seed + 37u);
				const float Kind = ValueNoise(Px / 22.f, Py / 22.f, Plan.Seed + 51u);
				const int32 Pick = R.RandRange(0, 3);
				I.Mesh = FName(*FString::Printf(TEXT("hedge_%d"), Kind > 0.78f ? 4 + (Pick & 1) : (Kind < 0.2f ? 6 : Pick)));
				I.AtM = FVector2f(Px + R.FRandRange(-0.15f, 0.15f), Py + R.FRandRange(-0.15f, 0.15f));
				I.YawDeg = (bAlongX ? 0.f : 90.f) + (R.FRand() < 0.5f ? 180.f : 0.f);
				I.Scale = R.FRandRange(0.95f, 1.05f);
				I.ScaleY = FMath::Lerp(0.72f, 1.3f, Wide);
				I.ScaleZ = FMath::Lerp(0.62f, 1.12f, Tall) * R.FRandRange(0.94f, 1.0f); // a clipped 1.2 m to a grown-out 2.3 m
				if (Gap < 0.14f)
				{
					I.ScaleZ *= 0.5f; // a thin stretch: stems and the post-and-wire fence show through
					I.ScaleY *= 0.7f;
				}
				I.bSim = true;
				Out.Instances.Add(I);
				Out.Placed.FindOrAdd(TEXT("hedge_mass"))++;
				if (Every > 0 && Tree && (Count++ % Every) == Every / 2 && !Taken[Y * W + X])
				{
					Emit(*Tree, R, I.AtM);
					Taken[Y * W + X] = true;
				}
			}
		}
	}

	const FPlan& Plan;
	const FMapLayout& Layout;
	const simcore::GameplayGrid& Grid;
	const int32 W;
	const int32 H;
	TArray<bool> Taken;
	TArray<simcore::MapTree> SimTrees; // copied: the map's trees (empty without them)
	TSet<FString> SimAssets;           // the assets they use
	TArray<float> BuildingDistance;
	int32 NextPoleLine = 0;
	FScatter Out;
};
} // namespace

TArray<FIntPoint> AreaCells(const FArea& Area, const FMapLayout& Layout, const simcore::GameplayGrid& Grid)
{
	const int32 W = static_cast<int32>(Grid.width()), H = static_cast<int32>(Grid.height());
	TArray<FIntPoint> Cells;
	TSet<FIntPoint> Seen;
	auto AddAll = [&](const TArray<FIntPoint>& From) {
		for (const FIntPoint& C : From)
		{
			if (!Seen.Contains(C))
			{
				Seen.Add(C);
				Cells.Add(C);
			}
		}
	};
	for (const TArray<FString>* Ids : {&Area.TerrainIds, &Area.FeatureIds})
	{
		for (const FString& Id : *Ids)
		{
			if (const TArray<FIntPoint>* C = Layout.Cells.Find(Id))
			{
				AddAll(*C);
			}
		}
	}
	for (const FString& Class : Area.TerrainClasses)
	{
		TArray<FIntPoint> Match;
		for (int32 Y = 0; Y < H && Class == TEXT("open"); ++Y)
		{
			for (int32 X = 0; X < W; ++X)
			{
				const uint32 UX = static_cast<uint32>(X), UY = static_cast<uint32>(Y);
				if (Grid.terrainAt(UX, UY) == TerrainClass::Open && Grid.featureAt(UX, UY) == Feature::None)
				{
					Match.Add(FIntPoint(X, Y));
				}
			}
		}
		AddAll(Match);
	}
	Cells.Sort([](const FIntPoint& A, const FIntPoint& B) { return A.Y != B.Y ? A.Y < B.Y : A.X < B.X; });
	return Cells;
}

TArray<float> DistanceField(int32 W, int32 H, TFunctionRef<bool(int32, int32)> Source, int32 MaxCells)
{
	const float Inf = (MaxCells + 1) * CellM;
	TArray<float> D;
	D.Init(Inf, FMath::Max(W * H, 0));
	auto In = [&](int32 X, int32 Y) { return X >= 0 && Y >= 0 && X < W && Y < H; };
	for (int32 Y = 0; Y < H; ++Y)
	{
		for (int32 X = 0; X < W; ++X)
		{
			if (Source(X, Y))
			{
				D[Y * W + X] = 0.f;
			}
		}
	}
	const float Diag = CellM * UE_SQRT_2;
	for (int32 Pass = 0; Pass < 2; ++Pass)
	{
		const int32 Step = Pass == 0 ? 1 : -1;
		for (int32 Y = Pass == 0 ? 0 : H - 1; Y >= 0 && Y < H; Y += Step)
		{
			for (int32 X = Pass == 0 ? 0 : W - 1; X >= 0 && X < W; X += Step)
			{
				float& V = D[Y * W + X];
				for (const FIntPoint N : {FIntPoint(-Step, 0), FIntPoint(0, -Step), FIntPoint(-Step, -Step), FIntPoint(Step, -Step)})
				{
					const int32 Nx = X + N.X, Ny = Y + N.Y;
					if (In(Nx, Ny))
					{
						V = FMath::Min(V, D[Ny * W + Nx] + (N.X != 0 && N.Y != 0 ? Diag : CellM));
					}
				}
			}
		}
	}
	return D;
}

uint32 StableHash(const FString& Text, uint32 Seed)
{
	// FNV-1a over the UTF-16 code units, seed mixed in first: the same text and seed give the same number on every
	// platform and engine version.
	uint32 H = 2166136261u;
	auto Mix = [&H](uint32 Byte) {
		H ^= Byte;
		H *= 16777619u;
	};
	for (int32 I = 0; I < 4; ++I)
	{
		Mix((Seed >> (8 * I)) & 0xFF);
	}
	for (const TCHAR C : Text)
	{
		const uint32 U = static_cast<uint16>(C);
		Mix(U & 0xFF);
		Mix(U >> 8);
	}
	return H;
}

float SpanDistance(FVector2f At, const FSpan& Span)
{
	return FVector2f::Distance(At, ClosestOnSpan(At, Span));
}

TArray<FSpan> WireSpans(const FScatter& Scatter, const FPlan& Plan, const FMapLayout& Layout)
{
	// By line number; within a line, in Scatter's emit order, which walks the line from its start (one offset per pole
	// line), so consecutive entries are neighbouring poles. A skipped pole leaves a gap that MaxSpanM drops.
	TArray<TArray<int32>> Lines;
	TArray<int32> All;
	for (int32 K = 0; K < Scatter.Instances.Num(); ++K)
	{
		const FInstance& I = Scatter.Instances[K];
		if (I.Line < 0)
		{
			continue;
		}
		if (Lines.Num() <= I.Line)
		{
			Lines.SetNum(I.Line + 1);
		}
		Lines[I.Line].Add(K);
		All.Add(K);
	}
	TArray<FSpan> Out;
	for (const TArray<int32>& L : Lines)
	{
		for (int32 K = 0; K + 1 < L.Num(); ++K)
		{
			const FVector2f A = Scatter.Instances[L[K]].AtM, B = Scatter.Instances[L[K + 1]].AtM;
			if (FVector2f::Distance(A, B) <= MaxSpanM)
			{
				Out.Add({L[K], L[K + 1], A, B});
			}
		}
	}
	// Service drops (dressing.json main_road power_wire): from the nearest pole to each house and the shop, ending at the
	// wall (the nearest cell centre, half a cell back toward the pole).
	for (const TPair<FString, FBuildingPlan>& B : Plan.Buildings)
	{
		const TArray<FIntPoint>* Cells = Layout.Cells.Find(B.Key);
		if (!Cells || Cells->IsEmpty() || !(B.Value.Look.StartsWith(TEXT("house")) || B.Value.Look == TEXT("shop")))
		{
			continue;
		}
		float Best = ServiceDropReachM;
		int32 Pole = INDEX_NONE;
		FVector2f Near;
		for (const int32 P : All)
		{
			for (const FIntPoint& C : *Cells)
			{
				const FVector2f Cm((C.X + 0.5f) * CellM, (C.Y + 0.5f) * CellM);
				const float D = FVector2f::Distance(Cm, Scatter.Instances[P].AtM);
				if (D < Best)
				{
					Best = D;
					Pole = P;
					Near = Cm;
				}
			}
		}
		if (Pole != INDEX_NONE)
		{
			const FVector2f At = Scatter.Instances[Pole].AtM;
			Out.Add({Pole, INDEX_NONE, At, Near + (At - Near).GetSafeNormal() * (CellM * 0.5f)});
		}
	}
	return Out;
}

bool ParsePlan(const FString& Json, FPlan& Out, FString& Error)
{
	Out = FPlan();
	TSharedPtr<FJsonObject> Root;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Root) || !Root.IsValid())
	{
		Error = TEXT("not JSON");
		return false;
	}
	Root->TryGetStringField(TEXT("map"), Out.Map);
	Root->TryGetNumberField(TEXT("seed"), Out.Seed);
	const TSharedPtr<FJsonObject>* Assets = nullptr;
	if (Root->TryGetObjectField(TEXT("assets"), Assets))
	{
		for (const TPair<FString, TSharedPtr<FJsonValue>>& A : (*Assets)->Values)
		{
			FString Class;
			const TSharedPtr<FJsonObject>* Obj = nullptr;
			if (A.Value.IsValid() && A.Value->TryGetObject(Obj) && Obj->IsValid() && (*Obj)->TryGetStringField(TEXT("class"), Class))
			{
				Out.AssetClass.Add(A.Key, Class);
				double Crown = 0;
				if (NumberOf((*Obj)->TryGetField(TEXT("crown_radius_m")), Crown) && Crown >= 0)
				{
					Out.CrownRadiusM.Add(A.Key, static_cast<float>(Crown));
				}
			}
		}
	}
	if (const TSharedPtr<FJsonObject> Lines = ObjectOf(Root->TryGetField(TEXT("power_lines"))))
	{
		double Clear = 0, Corridor = 0;
		if (NumberOf(Lines->TryGetField(TEXT("wire_clear_m")), Clear) && Clear >= 0)
		{
			Out.WireClearM = static_cast<float>(Clear);
		}
		if (NumberOf(Lines->TryGetField(TEXT("woods_corridor_m")), Corridor) && Corridor >= 0)
		{
			Out.WoodsCorridorM = static_cast<float>(Corridor);
		}
	}
	const TArray<TSharedPtr<FJsonValue>>* Areas = nullptr;
	if (!Root->TryGetArrayField(TEXT("areas"), Areas))
	{
		Error = TEXT("no areas");
		return false;
	}
	for (const TSharedPtr<FJsonValue>& V : *Areas)
	{
		const TSharedPtr<FJsonObject> A = ObjectOf(V);
		const TSharedPtr<FJsonObject>* Where = nullptr;
		if (!A.IsValid() || !A->TryGetObjectField(TEXT("where"), Where))
		{
			Error = TEXT("area without where");
			return false;
		}
		FArea Area;
		A->TryGetStringField(TEXT("id"), Area.Id);
		Area.TerrainIds = Strings(*Where, TEXT("terrain_ids"));
		Area.FeatureIds = Strings(*Where, TEXT("feature_ids"));
		Area.TerrainClasses = Strings(*Where, TEXT("terrain_classes"));
		const TArray<TSharedPtr<FJsonValue>>* Items = nullptr;
		if (A->TryGetArrayField(TEXT("items"), Items))
		{
			for (const TSharedPtr<FJsonValue>& IV : *Items)
			{
				const TSharedPtr<FJsonObject> I = ObjectOf(IV);
				FItem Item;
				if (!I.IsValid() || !I->TryGetStringField(TEXT("asset"), Item.Asset))
				{
					Error = FString::Printf(TEXT("area %s: item without asset"), *Area.Id);
					return false;
				}
				I->TryGetNumberField(TEXT("per_ha"), Item.PerHa);
				I->TryGetNumberField(TEXT("spacing_m"), Item.SpacingM);
				I->TryGetNumberField(TEXT("cover_pct"), Item.CoverPct);
				I->TryGetNumberField(TEXT("count"), Item.Count);
				const TArray<TSharedPtr<FJsonValue>>* Band = nullptr;
				if (I->HasField(TEXT("band_m")))
				{
					// [from, to] metres in from the area's edge; to may be null (no far edge). Anything else is an error.
					double From = 0, To = -1;
					const bool bPair = I->TryGetArrayField(TEXT("band_m"), Band) && Band->Num() == 2;
					const bool bOpen = bPair && (*Band)[1].IsValid() && (*Band)[1]->IsNull();
					if (!bPair || !NumberOf((*Band)[0], From) || (!bOpen && !NumberOf((*Band)[1], To)))
					{
						Error = FString::Printf(TEXT("area %s: item %s: bad band_m"), *Area.Id, *Item.Asset);
						return false;
					}
					Item.BandFrom = static_cast<float>(From);
					Item.BandTo = bOpen ? -1.f : static_cast<float>(To);
				}
				Area.Items.Add(Item);
			}
		}
		Out.Areas.Add(MoveTemp(Area));
	}
	const TArray<TSharedPtr<FJsonValue>>* Buildings = nullptr;
	if (Root->TryGetArrayField(TEXT("buildings"), Buildings))
	{
		for (const TSharedPtr<FJsonValue>& V : *Buildings)
		{
			const TSharedPtr<FJsonObject> B = ObjectOf(V);
			FString Id;
			FBuildingPlan Plan;
			if (!B.IsValid() || !B->TryGetStringField(TEXT("id"), Id) || !B->TryGetStringField(TEXT("look"), Plan.Look))
			{
				Error = TEXT("building without id or look");
				return false;
			}
			const TArray<TSharedPtr<FJsonValue>>* Entrances = nullptr;
			if (B->TryGetArrayField(TEXT("entrances"), Entrances))
			{
				for (const TSharedPtr<FJsonValue>& EV : *Entrances)
				{
					const TSharedPtr<FJsonObject> E = ObjectOf(EV);
					FString Side, Kind;
					const TArray<TSharedPtr<FJsonValue>>* Cell = nullptr;
					std::int64_t CellX = 0, CellY = 0;
					ContentionBuildingMesh::FEntrance En;
					if (!E.IsValid() || !E->TryGetStringField(TEXT("side"), Side) || !ContentionBuildingMesh::ParseSide(Side, En.Side)
						|| !E->TryGetStringField(TEXT("kind"), Kind) || !E->TryGetArrayField(TEXT("cell"), Cell) || Cell->Num() != 2
						|| !IntegerOf((*Cell)[0], CellX) || !IntegerOf((*Cell)[1], CellY) || CellX < 0 || CellY < 0
						|| CellX > MAX_int32 || CellY > MAX_int32)
					{
						Error = FString::Printf(TEXT("building %s: bad entrance"), *Id);
						return false;
					}
					En.Kind = FName(*Kind);
					En.Cell = FIntPoint(static_cast<int32>(CellX), static_cast<int32>(CellY));
					Plan.Entrances.Add(En);
				}
			}
			// The massing (#1199): the front and the parts the run-20 model was built from, for the model's roof.
			FString Front;
			if (B->TryGetStringField(TEXT("front"), Front) && !ContentionBuildingMesh::ParseSide(Front, Plan.Massing.Front))
			{
				Error = FString::Printf(TEXT("building %s: bad front"), *Id);
				return false;
			}
			const TArray<TSharedPtr<FJsonValue>>* Parts = nullptr;
			if (B->TryGetArrayField(TEXT("parts"), Parts))
			{
				for (const TSharedPtr<FJsonValue>& PV : *Parts)
				{
					const TSharedPtr<FJsonObject> P = ObjectOf(PV);
					ContentionBuildingParts::FPart Part;
					FString Roof;
					double Eaves = 0, Ridge = 0;
					std::vector<simcore::MapPoint> Poly;
					if (!P.IsValid() || !Points(P, TEXT("polygon"), Poly) || Poly.size() < 3 || !P->TryGetNumberField(TEXT("eaves_m"), Eaves)
						|| !P->TryGetNumberField(TEXT("ridge_m"), Ridge) || !FMath::IsFinite(Eaves) || !FMath::IsFinite(Ridge) || Eaves <= 0.0
						|| Ridge < Eaves || Ridge > 1000.0
						|| !P->TryGetStringField(TEXT("roof"), Roof) || !ContentionBuildingParts::ParseRoof(Roof, Part.Roof))
					{
						Error = FString::Printf(TEXT("building %s: bad part"), *Id);
						return false;
					}
					for (const simcore::MapPoint& Q : Poly)
					{
						Part.Polygon.Emplace(static_cast<float>(Q.x), static_cast<float>(Q.y));
					}
					Part.EavesM = static_cast<float>(Eaves);
					Part.RidgeM = static_cast<float>(Ridge);
					Plan.Massing.Parts.Add(MoveTemp(Part));
				}
			}
			Out.Buildings.Add(Id, MoveTemp(Plan));
		}
	}
	return true;
}

bool ParseMapLayout(const FString& Json, uint32 GridCells, FMapLayout& Out, FString& Error)
{
	Out = FMapLayout();
	TSharedPtr<FJsonObject> Root;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Root) || !Root.IsValid())
	{
		Error = TEXT("not JSON");
		return false;
	}
	auto Read = [&](const TCHAR* Field, bool bFeatures) {
		const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
		if (!Root->TryGetArrayField(Field, Arr))
		{
			return;
		}
		for (const TSharedPtr<FJsonValue>& V : *Arr)
		{
			const TSharedPtr<FJsonObject> O = ObjectOf(V);
			FString Id;
			if (!O.IsValid() || !O->TryGetStringField(TEXT("id"), Id))
			{
				continue;
			}
			if (bFeatures)
			{
				FString Type;
				O->TryGetStringField(TEXT("type"), Type);
				Out.FeatureType.Add(Id, Type);
			}
			std::vector<simcore::MapPoint> Pts;
			if (!bFeatures)
			{
				FString Class;
				if (O->TryGetStringField(TEXT("class"), Class))
				{
					Out.TerrainClassOf.Add(Id, Class);
				}
			}
			if (Points(O, TEXT("polygon"), Pts))
			{
				Out.Cells.Add(Id, ToCells(simcore::polygonCells(Pts, GridCells), GridCells));
				TArray<FVector2f>& P = Out.Polygons.Add(Id);
				for (const simcore::MapPoint& Q : Pts)
				{
					P.Emplace(static_cast<float>(Q.x), static_cast<float>(Q.y));
				}
				continue;
			}
			Pts.clear();
			if (Points(O, TEXT("line"), Pts))
			{
				Out.Cells.Add(Id, ToCells(simcore::lineCells(Pts), GridCells));
				TArray<FVector2f>& L = Out.Lines.Add(Id);
				for (const simcore::MapPoint& P : Pts)
				{
					L.Emplace(static_cast<float>(P.x), static_cast<float>(P.y));
				}
				double Half = 0.0;
				if (O->TryGetNumberField(TEXT("half_width_cells"), Half))
				{
					Out.HalfWidthCells.Add(Id, static_cast<float>(Half));
				}
				if (Pts.size() >= 4 && Pts.front().x == Pts.back().x && Pts.front().y == Pts.back().y)
				{
					Out.Cells.Add(Id + TEXT("#inside"), ToCells(simcore::polygonCells(Pts, GridCells), GridCells));
				}
			}
		}
	};
	Read(TEXT("terrain"), false);
	Read(TEXT("features"), true);
	return true;
}

FScatter Scatter(const FPlan& Plan, const FMapLayout& Layout, const simcore::GameplayGrid& Grid,
	const std::vector<simcore::MapTree>* SimTrees)
{
	return FScatterer(Plan, Layout, Grid, SimTrees).Run();
}

TMap<FString, FString> WallAssets(const FPlan& Plan, const FMapLayout& Layout)
{
	TMap<FString, FString> Out;
	for (const TPair<FString, FString>& F : Layout.FeatureType)
	{
		if (F.Value != TEXT("wall"))
		{
			continue;
		}
		FString Asset = Plan.AssetClass.Contains(F.Key) ? F.Key : FString();
		for (const FArea& A : Plan.Areas)
		{
			if (!Asset.IsEmpty() || !A.FeatureIds.Contains(F.Key))
			{
				continue;
			}
			for (const FItem& I : A.Items)
			{
				// The area's wall asset that is not itself a wall's own (wall_churchyard is the churchyard's).
				if (I.Asset.StartsWith(TEXT("wall_")) && I.Asset != TEXT("wall_pier") && !Layout.FeatureType.Contains(I.Asset))
				{
					Asset = I.Asset;
				}
			}
		}
		Out.Add(F.Key, Asset.IsEmpty() ? FString(TEXT("wall_fieldstone")) : Asset);
	}
	return Out;
}
} // namespace ContentionDressing
