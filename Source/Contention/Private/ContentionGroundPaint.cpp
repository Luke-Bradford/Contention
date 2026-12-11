#include "ContentionDressing.h"

// Ground paint (#293): which part of the built-up, field and open ground is lawn, paving, gravel, verge or which kind of
// field, per grid corner, for the terrain material. Rules in ContentionDressing.h (PaintGround). Presentation only.

namespace ContentionDressing
{
namespace
{
using simcore::Feature;
using simcore::TerrainClass;

// Field kinds in the order the material decodes them (UV1.y = index / 3).
const TCHAR* const FieldKinds[] = {TEXT("field_fallow"), TEXT("field_stubble"), TEXT("field_ploughed"),
	TEXT("field_winter_wheat")};

bool HasItem(const FArea& Area, const TCHAR* Asset)
{
	return Area.Items.ContainsByPredicate([&](const FItem& I) { return I.Asset == Asset; });
}

// Presentation-only lattice noise in [0, 1].
float Noise01(int32 X, int32 Y, uint32 Seed)
{
	uint32 H = static_cast<uint32>(X) * 0x27D4EB2Du ^ static_cast<uint32>(Y) * 0x165667B1u ^ Seed * 0x9E3779B9u;
	H ^= H >> 15;
	H *= 0x85EBCA6Bu;
	H ^= H >> 13;
	return static_cast<float>(H & 0xFFFFFFu) / static_cast<float>(0xFFFFFFu);
}

class FPainter
{
public:
	FPainter(const FPlan& InPlan, const FMapLayout& InLayout, const simcore::GameplayGrid& InGrid)
		: Plan(InPlan), Layout(InLayout), Grid(InGrid), W(static_cast<int32>(InGrid.width())),
		  H(static_cast<int32>(InGrid.height()))
	{
	}

	ContentionTerrain::FPaint Run()
	{
		ContentionTerrain::FPaint Out;
		Out.Width = static_cast<uint32>(W);
		Out.Height = static_cast<uint32>(H);
		const int32 Corners = (W + 1) * (H + 1);
		Out.FieldKind.Init(0.f, Corners);
		Out.Layers.Init(FVector4f::Zero(), Corners);
		if (W == 0 || H == 0)
		{
			return Out;
		}
		TArray<int8> Kind = FieldKindCells();
		TArray<uint8> Garden, Paving, Gravel, Verge, Paved;
		Garden.Init(0, W * H);
		Paving.Init(0, W * H);
		Gravel.Init(0, W * H);
		Verge.Init(0, W * H);
		Paved.Init(0, W * H); // inside an area with pavements: no road shoulder there
		PaintBuiltUp(Garden, Paving, Gravel, Paved);
		PaintVerges(Verge);
		for (int32 J = 0; J <= H; ++J)
		{
			for (int32 I = 0; I <= W; ++I)
			{
				const int32 K = J * (W + 1) + I;
				float Lawn = 0.f, Pave = 0.f, Grav = 0.f, Verg = 0.f;
				int32 N = 0, Road = 0, NonRoad = 0, PavedAround = 0;
				int8 FieldKind = -1;
				for (int32 DY = -1; DY <= 0; ++DY)
				{
					for (int32 DX = -1; DX <= 0; ++DX)
					{
						const int32 X = I + DX, Y = J + DY;
						if (!In(X, Y))
						{
							continue;
						}
						const int32 C = Y * W + X;
						++N;
						Lawn += Garden[C];
						Pave = FMath::Max(Pave, static_cast<float>(Paving[C])); // paths and pavements keep their width
						Grav = FMath::Max(Grav, static_cast<float>(Gravel[C]));
						Verg = FMath::Max(Verg, static_cast<float>(Verge[C]));
						FieldKind = FieldKind < 0 ? Kind[C] : FieldKind;
						PavedAround += Paved[C];
						(Terr(X, Y) == TerrainClass::Road ? Road : NonRoad)++;
					}
				}
				if (N == 0)
				{
					continue;
				}
				// Lawn and paving are shares of the built-up weight; gravel shares the paving slot's look with the shoulder.
				const float Shoulder = (Road > 0 && NonRoad > 0 && PavedAround == 0) ? 1.f : Grav;
				Out.FieldKind[K] = FieldKind < 0 ? 0.f : FieldKind / 3.f;
				Out.Layers[K] = FVector4f(Lawn / N, Pave, Verg, Shoulder);
			}
		}
		return Out;
	}

private:
	bool In(int32 X, int32 Y) const { return X >= 0 && Y >= 0 && X < W && Y < H; }
	Feature Feat(int32 X, int32 Y) const { return Grid.featureAt(static_cast<uint32>(X), static_cast<uint32>(Y)); }
	TerrainClass Terr(int32 X, int32 Y) const { return Grid.terrainAt(static_cast<uint32>(X), static_cast<uint32>(Y)); }

	TArray<FIntPoint> Cells(const FArea& Area) const
	{
		TArray<FIntPoint> Out;
		for (const TArray<FString>* Ids : {&Area.TerrainIds, &Area.FeatureIds})
		{
			for (const FString& Id : *Ids)
			{
				if (const TArray<FIntPoint>* C = Layout.Cells.Find(Id))
				{
					Out.Append(*C);
				}
			}
		}
		return Out;
	}

	// Each field cell's kind (index into FieldKinds), spread 2 cells outward so blend edges never change kind.
	TArray<int8> FieldKindCells() const
	{
		TArray<int8> Kind;
		Kind.Init(-1, W * H);
		for (const FArea& A : Plan.Areas)
		{
			for (int32 K = 0; K < UE_ARRAY_COUNT(FieldKinds); ++K)
			{
				// A plots area's garden_plot (#682, #692) is dug soil in beds: the ploughed kind's dark earth and furrows (index 2),
				// not the fallow the field cells fall back to.
				const bool bGardenSoil = K == 2 && HasItem(A, TEXT("garden_plot"));
				if (!HasItem(A, FieldKinds[K]) && !bGardenSoil)
				{
					continue;
				}
				for (const FIntPoint& C : Cells(A))
				{
					if (In(C.X, C.Y) && Terr(C.X, C.Y) == TerrainClass::Field)
					{
						Kind[C.Y * W + C.X] = static_cast<int8>(K);
					}
				}
			}
		}
		for (int32 Pass = 0; Pass < 2; ++Pass)
		{
			TArray<int8> Next = Kind;
			for (int32 Y = 0; Y < H; ++Y)
			{
				for (int32 X = 0; X < W; ++X)
				{
					for (int32 D = 0; D < 4 && Next[Y * W + X] < 0; ++D)
					{
						const int32 Nx = X + (D == 0) - (D == 1), Ny = Y + (D == 2) - (D == 3);
						if (In(Nx, Ny) && Kind[Ny * W + Nx] >= 0)
						{
							Next[Y * W + X] = Kind[Ny * W + Nx];
						}
					}
				}
			}
			Kind = MoveTemp(Next);
		}
		return Kind;
	}

	bool NextToRoad(int32 X, int32 Y) const
	{
		for (int32 DY = -1; DY <= 1; ++DY)
		{
			for (int32 DX = -1; DX <= 1; ++DX)
			{
				if (In(X + DX, Y + DY) && Terr(X + DX, Y + DY) == TerrainClass::Road)
				{
					return true;
				}
			}
		}
		return false;
	}

	// Built-up areas: pavements, paths, gravel yards and gardens.
	void PaintBuiltUp(TArray<uint8>& Garden, TArray<uint8>& Paving, TArray<uint8>& Gravel, TArray<uint8>& Paved) const
	{
		for (const FArea& A : Plan.Areas)
		{
			const bool bGardens = HasItem(A, TEXT("grass_rough"));
			const bool bPavement = HasItem(A, TEXT("pavement"));
			const bool bPaths = HasItem(A, TEXT("paving_path"));
			const bool bGravel = HasItem(A, TEXT("gravel"));
			if (!bGardens && !bPavement && !bPaths && !bGravel)
			{
				continue;
			}
			TSet<FIntPoint> Area;
			for (const FIntPoint& C : Cells(A))
			{
				if (In(C.X, C.Y))
				{
					Area.Add(C);
				}
			}
			auto Urban = [&](int32 X, int32 Y) {
				return In(X, Y) && Terr(X, Y) == TerrainClass::Urban && Feat(X, Y) == Feature::None
					&& Area.Contains(FIntPoint(X, Y));
			};
			// Buildings of this area, and which of them get a gravel yard.
			TArray<FIntPoint> Near1, Near2Gravel;
			for (const FString& Id : A.FeatureIds)
			{
				const FString* Type = Layout.FeatureType.Find(Id);
				const TArray<FIntPoint>* BC = Layout.Cells.Find(Id);
				if (!Type || *Type != TEXT("building") || !BC)
				{
					continue;
				}
				const FBuildingPlan* BP = Plan.Buildings.Find(Id);
				const bool bYard = bGravel && BP && (BP->Look == TEXT("shop") || BP->Look == TEXT("workshop"));
				for (const FIntPoint& C : *BC)
				{
					const int32 R = bYard ? 2 : 1;
					for (int32 DY = -R; DY <= R; ++DY)
					{
						for (int32 DX = -R; DX <= R; ++DX)
						{
							(bYard ? Near2Gravel : Near1).Add(FIntPoint(C.X + DX, C.Y + DY));
						}
					}
				}
				if (bPaths && BP)
				{
					LayPath(*BP, *BC, Urban, Paving);
				}
			}
			for (const FIntPoint& C : Area)
			{
				const int32 K = C.Y * W + C.X;
				Paved[K] = bPavement ? 1 : Paved[K];
				if (!Urban(C.X, C.Y))
				{
					continue;
				}
				if (bPavement && NextToRoad(C.X, C.Y))
				{
					Paving[K] = 1;
				}
			}
			for (const FIntPoint& C : Near2Gravel)
			{
				if (Urban(C.X, C.Y) && !Paving[C.Y * W + C.X])
				{
					Gravel[C.Y * W + C.X] = 1;
				}
			}
			if (!bGardens)
			{
				continue;
			}
			TSet<FIntPoint> Bare(Near1);
			for (const FIntPoint& C : Area)
			{
				const int32 K = C.Y * W + C.X;
				if (Urban(C.X, C.Y) && !Paving[K] && !Gravel[K] && !Bare.Contains(C))
				{
					Garden[K] = 1;
				}
			}
		}
	}

	// A path from the building's entrance nearest a road straight to that road (map01-dressing.md 5, paving_path).
	template <typename FUrban>
	void LayPath(const FBuildingPlan& Building, const TArray<FIntPoint>& BuildingCells, FUrban&& Urban, TArray<uint8>& Paving) const
	{
		int32 Best = MAX_int32;
		FIntPoint From(-1, -1), Step(0, 0);
		for (const ContentionBuildingMesh::FEntrance& E : Building.Entrances)
		{
			// Walk outward from the entrance cell, away from the building, until a road cell (at most 40 m).
			for (const FIntPoint D : {FIntPoint(1, 0), FIntPoint(-1, 0), FIntPoint(0, 1), FIntPoint(0, -1)})
			{
				if (BuildingCells.Contains(E.Cell + D))
				{
					continue; // into the building
				}
				for (int32 N = 1; N <= 20; ++N)
				{
					const FIntPoint C = E.Cell + D * N;
					if (!In(C.X, C.Y))
					{
						break;
					}
					if (Terr(C.X, C.Y) == TerrainClass::Road)
					{
						if (N < Best)
						{
							Best = N;
							From = E.Cell;
							Step = D;
						}
						break;
					}
					if (Feat(C.X, C.Y) != Feature::None)
					{
						break; // a wall or another building in the way
					}
				}
			}
		}
		for (int32 N = 0; N < Best && Best != MAX_int32; ++N)
		{
			const FIntPoint C = From + Step * N;
			if (Urban(C.X, C.Y) || N == 0)
			{
				Paving[C.Y * W + C.X] = 1;
			}
		}
	}

	// Uncut verge grass round the cells of each area with grass_verge, out to its band (with +-1 m of noise).
	void PaintVerges(TArray<uint8>& Verge) const
	{
		for (const FArea& A : Plan.Areas)
		{
			const FItem* Item = A.Items.FindByPredicate([](const FItem& I) { return I.Asset == TEXT("grass_verge"); });
			if (!Item)
			{
				continue;
			}
			const float ToM = Item->BandTo < 0.f ? 2.f : Item->BandTo;
			TArray<bool> Source;
			Source.Init(false, W * H);
			// An area with hedge or fence lines gets its strip from the lines alone: a plots area also lists its garden cells
			// (for the soil and the path), and a strip from every garden cell was the whole garden under verge grass (#692).
			const bool bLineSource = !A.FeatureIds.IsEmpty() && !A.TerrainIds.IsEmpty(); // only the plots area lists both (pinned in Contention.Dressing.Ground)
			for (const TArray<FString>* Ids : {&A.TerrainIds, &A.FeatureIds})
			{
				if (bLineSource && Ids == &A.TerrainIds)
				{
					continue;
				}
				for (const FString& Id : *Ids)
				{
					const TArray<FIntPoint>* Cs = Layout.Cells.Find(Id);
					for (const FIntPoint& C : Cs ? *Cs : TArray<FIntPoint>())
					{
						if (In(C.X, C.Y))
						{
							Source[C.Y * W + C.X] = true;
						}
					}
				}
			}
			const float CellM = static_cast<float>(simcore::kCellSizeM);
			const TArray<float> Dist = DistanceField(W, H, [&](int32 X, int32 Y) { return Source[Y * W + X]; },
				FMath::CeilToInt(ToM / CellM) + 2);
			const bool bLine = !A.FeatureIds.IsEmpty(); // hedges: the strip under and beside them
			for (int32 Y = 0; Y < H; ++Y)
			{
				for (int32 X = 0; X < W; ++X)
				{
					const TerrainClass T = Terr(X, Y);
					if (T == TerrainClass::Urban || T == TerrainClass::Road || T == TerrainClass::Track
						|| T == TerrainClass::Water || (Source[Y * W + X] && !bLine))
					{
						continue;
					}
					// Distance from the source cells' edge, not their centres.
					const float EdgeM = Dist[Y * W + X] - CellM / 2.f;
					const float Width = ToM + (Noise01(X / 4, Y / 4, 293u) - 0.5f) * 2.f;
					if (EdgeM <= FMath::Max(Width, 0.5f))
					{
						Verge[Y * W + X] = 1;
					}
				}
			}
		}
	}

	const FPlan& Plan;
	const FMapLayout& Layout;
	const simcore::GameplayGrid& Grid;
	const int32 W;
	const int32 H;
};
} // namespace

ContentionTerrain::FPaint PaintGround(const FPlan& Plan, const FMapLayout& Layout, const simcore::GameplayGrid& Grid)
{
	return FPainter(Plan, Layout, Grid).Run();
}
} // namespace ContentionDressing
