#include "ContentionRuinKit.h"

#include "Algo/Reverse.h"

using namespace ContentionBuildingMesh;

namespace ContentionRuinKit
{
namespace
{
// A stable value in [0, 1) from the seed and two integers: every piece choice below is one of these.
float Unit(uint32 Seed, int32 A, int32 B)
{
	uint32 H = HashCombineFast(HashCombineFast(Seed * 2654435761u + 0x9e3779b9u, static_cast<uint32>(A)), static_cast<uint32>(B));
	H ^= H >> 15;
	H *= 2246822519u;
	H ^= H >> 13;
	return static_cast<float>(H & 0xFFFFFFu) / 16777216.f;
}

FVector2f Left(const FVector2f& U) { return FVector2f(-U.Y, U.X); } // inward for a counter-clockwise polygon
FVector2f Right(const FVector2f& U) { return FVector2f(U.Y, -U.X); } // outward

struct FEdgeP
{
	FVector2f A, B, U;
	float Length = 0.f;
	int32 Src = 0; // index of this edge in Spec.Polygon (the polygon may have been reversed)
	float Yaw() const { return FMath::Atan2(U.Y, U.X); }
};

// Distance from P to the outline, positive inside.
float InsideDistance(TConstArrayView<FVector2f> Poly, const FVector2f& P)
{
	float Best = TNumericLimits<float>::Max();
	bool bInside = false;
	for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
	{
		const FVector2f& A = Poly[J];
		const FVector2f& B = Poly[I];
		if ((A.Y > P.Y) != (B.Y > P.Y) && P.X < (B.X - A.X) * (P.Y - A.Y) / (B.Y - A.Y) + A.X)
		{
			bInside = !bInside;
		}
		const FVector2f AB = B - A;
		const float T = FMath::Clamp(FVector2f::DotProduct(P - A, AB) / FMath::Max(AB.SizeSquared(), 1e-6f), 0.f, 1.f);
		Best = FMath::Min(Best, FVector2f::Distance(P, A + AB * T));
	}
	return bInside ? Best : -Best;
}

struct FHeight
{
	bool bNone = false;
	int32 Floors = 1;
	const TCHAR* Profile = TEXT("crest");
};

// How tall a wall segment is left (a column in `ColState`): see the header for the states. R and R2 are the column's hashes.
FHeight PickHeight(int32 ColState, int32 KeptFloors, float R, float R2, bool bKey, int32 KeyFloors)
{
	FHeight H;
	switch (ColState)
	{
	case StateRuined:
		if (bKey)
		{
			H.Floors = KeyFloors;
			return H;
		}
		H.Floors = 1;
		if (R2 < 0.2f)
		{
			H.bNone = true;
		}
		else
		{
			H.Profile = R < 0.7f ? TEXT("stump") : (R < 0.9f ? TEXT("shelf") : TEXT("crest"));
		}
		return H;
	case StatePartial:
		H.Floors = 1;
		H.Profile = R < 0.3f ? TEXT("shelf") : TEXT("crest");
		return H;
	default: // structural, and an undamaged face of a damaged house
		H.Floors = FMath::Clamp(KeptFloors, 1, MaxKitFloors);
		if (ColState >= StateStructural && R2 < 0.05f)
		{
			H.Floors = 1;
			H.Profile = TEXT("stump");
		}
		else if (ColState >= StateStructural && R2 < 0.15f)
		{
			H.Floors = 1;
			H.Profile = TEXT("shelf");
		}
		else
		{
			H.Profile = (ColState >= StateStructural && R < 0.3f) ? TEXT("shelf") : TEXT("crest");
		}
		return H;
	}
}

struct FBuilder
{
	const FBuildingSpec& Spec;
	EFamily Family;
	const FRecordLook* Record;
	FPlan Out;
	uint32 Seed;
	float ScaleZ;

	FBuilder(const FBuildingSpec& InSpec, EFamily InFamily, const FRecordLook* InRecord)
		: Spec(InSpec), Family(InFamily), Record(InRecord), Seed(InSpec.Seed * 31u + static_cast<uint32>(InSpec.State) * 7919u + 17u),
		  ScaleZ(InSpec.StoreyM / StoreyPitchM)
	{
	}

	// A heap (rubble_<shape>): with a record, of one material of its mix by share (U, a stable hash of the heap), in that material's
	// family (#713, construction.md 7.3); without, the wall family's as before.
	FPiece& AddHeap(const TCHAR* Name, const FVector2f& At, float ZM, float Yaw, const FVector& Scale, float U)
	{
		if (!Record || Record->Mix.IsEmpty())
		{
			return Add(NamedId(Family, Name), At, ZM, Yaw, Scale);
		}
		const FMound* Pick = &Record->Mix.Last();
		float Sum = 0.f;
		for (const FMound& M : Record->Mix)
		{
			Sum += M.Share;
			if (U < Sum)
			{
				Pick = &M;
				break;
			}
		}
		FPiece& P = Add(NamedId(Pick->Family, Name), At, ZM, Yaw, Scale);
		P.Material = Pick->Material;
		return P;
	}

	FPiece& Add(const FString& Id, const FVector2f& At, float ZM, float Yaw, FVector Scale = FVector::OneVector)
	{
		FPiece& P = Out.Pieces.AddDefaulted_GetRef();
		P.Id = Id;
		P.AtM = At;
		P.ZM = ZM;
		P.YawRad = Yaw;
		P.Scale = Scale;
		return P;
	}

	void AddDecal(FName Id, const FVector2f& At, float ZM, float Yaw, float Scale, float Opacity, bool bWall)
	{
		FDecal& D = Out.Decals.AddDefaulted_GetRef();
		D.Id = Id;
		D.AtM = At;
		D.ZM = ZM;
		D.YawRad = Yaw;
		D.Scale = Scale;
		D.Opacity = Opacity;
		D.bWall = bWall;
	}
};

} // namespace

EFamily FamilyFor(FName WallSurface)
{
	if (WallSurface == Surface::Fieldstone)
	{
		return EFamily::Stone;
	}
	if (WallSurface == Surface::BrickRed)
	{
		return EFamily::Brick;
	}
	return EFamily::Render;
}

const TCHAR* FamilyName(EFamily Family)
{
	switch (Family)
	{
	case EFamily::Brick:
		return TEXT("brick");
	case EFamily::Stone:
		return TEXT("stone");
	default:
		return TEXT("render");
	}
}

FString WallId(EFamily Family, int32 WidthM, int32 Floors, const TCHAR* Profile, TCHAR Variant)
{
	return FString::Printf(TEXT("r14_%s_wall_%dm_%df_%s_%c"), FamilyName(Family), WidthM, Floors, Profile, Variant);
}

FString CornerId(EFamily Family, int32 Floors, const TCHAR* Profile, TCHAR Variant)
{
	return FString::Printf(TEXT("r14_%s_corner_%df_%s_%c"), FamilyName(Family), Floors, Profile, Variant);
}

FString BreachId(EFamily Family, int32 WidthM, TCHAR Variant, bool bFan)
{
	return FString::Printf(TEXT("r14_%s_breach%s_%dm_%c"), FamilyName(Family), bFan ? TEXT("_fan") : TEXT(""), WidthM, Variant);
}

FString NamedId(EFamily Family, const TCHAR* Name)
{
	return FString::Printf(TEXT("r14_%s_%s"), FamilyName(Family), Name);
}

FPlan PlanRuin(const FBuildingSpec& Spec, EFamily Family, const FRecordLook* Record)
{
	FBuilder B(Spec, Family, Record);
	const int32 State = FMath::Clamp(Spec.State, StateIntact, StateRuined);
	TArray<FVector2f> Poly = Spec.Polygon;
	if (State < StateLight || Poly.Num() < 3)
	{
		return B.Out;
	}
	double Area2 = 0.0;
	for (int32 I = 0; I < Poly.Num(); ++I)
	{
		const FVector2f& A = Poly[I];
		const FVector2f& C = Poly[(I + 1) % Poly.Num()];
		Area2 += static_cast<double>(A.X) * C.Y - static_cast<double>(C.X) * A.Y;
	}
	if (FMath::Abs(Area2) < 1e-3)
	{
		return B.Out;
	}
	const bool bReversed = Area2 < 0.0;
	if (bReversed)
	{
		Algo::Reverse(Poly);
	}
	const int32 N = Poly.Num();
	const float Area = static_cast<float>(FMath::Abs(Area2) * 0.5);

	TArray<FEdgeP> Edges;
	FVector2f Centre(0.f), Min(TNumericLimits<float>::Max()), Max(-TNumericLimits<float>::Max());
	for (const FVector2f& P : Poly)
	{
		Centre += P;
		Min = FVector2f(FMath::Min(Min.X, P.X), FMath::Min(Min.Y, P.Y));
		Max = FVector2f(FMath::Max(Max.X, P.X), FMath::Max(Max.Y, P.Y));
	}
	Centre /= static_cast<float>(N);
	for (int32 I = 0; I < N; ++I)
	{
		FEdgeP E;
		E.A = Poly[I];
		E.B = Poly[(I + 1) % N];
		E.Length = FVector2f::Distance(E.A, E.B);
		E.U = E.Length > 1e-3f ? (E.B - E.A) / E.Length : FVector2f(1.f, 0.f);
		E.Src = bReversed ? (2 * N - 2 - I) % N : I; // as BuildBuilding: edge I of the reversed polygon is this edge of Spec.Polygon
		Edges.Add(E);
	}
	int32 Longest = 0;
	for (int32 I = 1; I < N; ++I)
	{
		if (Edges[I].Length > Edges[Longest].Length)
		{
			Longest = I;
		}
	}
	const FVector2f Long = Edges[Longest].U;
	const float FallenSign = FallenSignFor(Spec.Seed);
	auto ColState = [&](const FEdgeP& E, const FVector2f& P) { return ColumnState(Spec, E.Src, P, Centre, Long, FallenSign); };

	const int32 Kept = FMath::Max(1, Spec.FloorsKept);
	const int32 KitFloors = FMath::Min(Kept, MaxKitFloors);
	B.Out.BodyM = (State == StateStructural && Kept > MaxKitFloors) ? (Kept - MaxKitFloors) * Spec.StoreyM : 0.f;
	const float Body = B.Out.BodyM;
	const float Storey = Spec.StoreyM;
	const int32 KeyFloors = FMath::Min(Spec.Floors, 2);
	const int32 KeyEdge = static_cast<int32>(Unit(B.Seed, 3, 5) * N) % N;
	const int32 MaxBreaches = State == StateStructural ? 1 : (State == StatePartial ? 2 : 0);

	if (State >= StateStructural)
	{
		// Corners: a convex vertex near a right angle gets an L piece; the walls on both sides give up 1 m to it.
		TArray<bool> Corner;
		Corner.Init(false, N);
		for (int32 I = 0; I < N; ++I)
		{
			const FEdgeP& In = Edges[(I + N - 1) % N];
			const FEdgeP& OutE = Edges[I];
			const float Cross = In.U.X * OutE.U.Y - In.U.Y * OutE.U.X;
			Corner[I] = Cross > 0.9f && In.Length >= 2.f && OutE.Length >= 2.f; // a left turn of 64 to 116 degrees
		}
		for (int32 I = 0; I < N; ++I)
		{
			if (!Corner[I])
			{
				continue;
			}
			const FEdgeP& E = Edges[I];
			const FHeight H = PickHeight(ColState(E, E.A + E.U * 0.5f), KitFloors, Unit(B.Seed, 100 + I, 1), 1.f, State == StateRuined && I == KeyEdge, KeyFloors);
			const TCHAR Variant = Unit(B.Seed, 100 + I, 2) < 0.5f ? 'a' : 'b';
			B.Add(CornerId(Family, H.Floors, H.Profile, Variant), E.A, Body, E.Yaw(), FVector(1.f, 1.f, B.ScaleZ));
			++B.Out.Walls;
		}
		int32 Breaches = 0;
		int32 KeyRun = 0; // state 4 keeps one run of the key edge at full height
		for (int32 I = 0; I < N; ++I)
		{
			const FEdgeP& E = Edges[I];
			const float S0 = Corner[I] ? 1.f : 0.f;
			const float S1 = E.Length - (Corner[(I + 1) % N] ? 1.f : 0.f);
			const float Run = S1 - S0;
			if (Run < 0.25f)
			{
				continue;
			}
			const int32 Units = FMath::Max(1, FMath::RoundToInt(Run));
			const float Sx = Run / Units;
			int32 Pos = 0, Index = 0;
			while (Pos < Units)
			{
				const int32 Rem = Units - Pos;
				const float W = Unit(B.Seed, 200 + I, Index);
				const int32 Width = (Rem >= 4 && W < 0.6f) ? 4 : ((Rem >= 2 && W < 0.85f) ? 2 : 1);
				const float Start = S0 + Pos * Sx;
				const float WidthM = Width * Sx;
				const FVector2f Mid = E.A + E.U * (Start + WidthM * 0.5f);
				const int32 CS = ColState(E, Mid);
				const bool bKey = State == StateRuined && I == KeyEdge && KeyRun == 0 && Width >= 2;
				FHeight H = PickHeight(CS, KitFloors, Unit(B.Seed, 300 + I, Index), Unit(B.Seed, 400 + I, Index), bKey, KeyFloors);
				KeyRun += bKey ? 1 : 0;
				const FVector2f At = E.A + E.U * Start;
				const TCHAR Variant = Unit(B.Seed, 500 + I, Index) < 0.5f ? 'a' : 'b';
				if (!H.bNone)
				{
					const bool bBreach = Breaches < MaxBreaches && Width >= 2 && H.Floors == 1 && CS >= StateStructural
						&& Unit(B.Seed, 600 + I, Index) < 0.45f;
					if (bBreach)
					{
						const int32 BreachW = Width >= 4 ? 4 : 2;
						// A 2 or 4 m panel; a wider run (a 4 m slot) is a 4 m panel, the run's other metres stay as they are.
						const TCHAR BV = Unit(B.Seed, 700 + I, Index) < 0.5f ? 'a' : 'b';
						B.Add(BreachId(Family, BreachW, BV, false), At, 0.f, E.Yaw(), FVector(Sx, 1.f, B.ScaleZ));
						// The fan's pivot is on the wall line at the manifest's fan_anchor_m (x along the wall): 1.02 / 0.9 for 2 m,
						// 2.04 / 1.8 for 4 m panels, variant a / b.
						const float Anchor = BreachW == 4 ? (BV == 'a' ? 2.04f : 1.8f) : (BV == 'a' ? 1.02f : 0.9f);
						B.Add(BreachId(Family, BreachW, BV, true), At + E.U * (Anchor * Sx), 0.f, E.Yaw(), FVector(Sx, 1.f, 1.f));
						++Breaches;
						++B.Out.Breaches;
						++B.Out.Walls;
						Pos += Width;
						++Index;
						continue;
					}
					B.Add(WallId(Family, Width, H.Floors, H.Profile, Variant), At, Body, E.Yaw(), FVector(Sx, 1.f, B.ScaleZ));
					++B.Out.Walls;
				}
				// The wall's foot: a skirt of debris under a 4 m segment on the outside, with dust beyond it.
				const float SkirtOdds = State == StateStructural ? 0.4f : (State == StatePartial ? 0.6f : 0.8f);
				if (Width >= 4 && Unit(B.Seed, 800 + I, Index) < SkirtOdds)
				{
					B.AddHeap(TEXT("rubble_skirt"), Mid, 0.f, E.Yaw(), FVector(Sx, 1.15f, 1.f), Unit(B.Seed, 820 + I, Index));
					B.AddDecal(TEXT("dust_layer"), Mid + Right(E.U) * 0.65f, 0.01f, E.Yaw(), 1.1f, 0.7f, false);
					++B.Out.Mounds;
				}
				Pos += Width;
				++Index;
			}
		}
	}

	// Mounds inside (and a little over the edge): a jittered grid, thinned by state and by which half fell.
	struct FCandidate
	{
		float Key;
		FVector2f P;
	};
	TArray<FCandidate> Candidates;
	const float Step = 1.4f;
	int32 Cell = 0;
	for (float Y = Min.Y + Step * 0.5f; Y < Max.Y; Y += Step)
	{
		for (float X = Min.X + Step * 0.5f; X < Max.X; X += Step, ++Cell)
		{
			const FVector2f P(X + (Unit(B.Seed, 900, Cell) - 0.5f) * 1.2f, Y + (Unit(B.Seed, 901, Cell) - 0.5f) * 1.2f);
			Candidates.Add({Unit(B.Seed, 902, Cell), P});
		}
	}
	Candidates.Sort([](const FCandidate& A, const FCandidate& C) { return A.Key < C.Key; });
	struct FPlaced
	{
		FVector2f P;
		float R;
	};
	TArray<FPlaced> Placed;
	static const TCHAR* const Small[] = {TEXT("rubble_spill"), TEXT("rubble_bank")};
	static const TCHAR* const MidNames[] = {TEXT("rubble_tongue"), TEXT("rubble_twin")};
	static const TCHAR* const Large[] = {TEXT("rubble_fan"), TEXT("rubble_slumped")};
	int32 Tick = 0;
	for (const FCandidate& C : Candidates)
	{
		++Tick;
		const float Depth = InsideDistance(Poly, C.P);
		if (Depth < 0.4f)
		{
			continue;
		}
		int32 Nearest = 0;
		float NearestD = TNumericLimits<float>::Max();
		for (int32 I = 0; I < N; ++I)
		{
			const FVector2f AB = Edges[I].B - Edges[I].A;
			const float T = FMath::Clamp(FVector2f::DotProduct(C.P - Edges[I].A, AB) / FMath::Max(AB.SizeSquared(), 1e-6f), 0.f, 1.f);
			const float D = FVector2f::Distance(C.P, Edges[I].A + AB * T);
			if (D < NearestD)
			{
				NearestD = D;
				Nearest = I;
			}
		}
		const bool bFallen = ColState(Edges[Nearest], C.P) >= StateRuined;
		const float Odds = State == StateLight ? 0.f : (State == StateStructural ? 0.5f : (State == StatePartial ? (bFallen ? 0.95f : 0.5f) : 1.0f));
		if (Unit(B.Seed, 910, Tick) > Odds)
		{
			continue;
		}
		const float R = Unit(B.Seed, 911, Tick);
		const TCHAR* Name;
		float Radius;
		if (Depth >= 1.8f && State >= StatePartial && R < (State == StateRuined ? 0.4f : 0.3f))
		{
			Name = Large[Unit(B.Seed, 912, Tick) < 0.5f ? 0 : 1];
			Radius = 3.4f;
		}
		else if (Depth >= 1.2f && R < 0.65f)
		{
			Name = MidNames[Unit(B.Seed, 912, Tick) < 0.5f ? 0 : 1];
			Radius = 1.9f;
		}
		else
		{
			Name = Small[Unit(B.Seed, 912, Tick) < 0.5f ? 0 : 1];
			Radius = 1.0f;
		}
		bool bClear = true;
		for (const FPlaced& O : Placed)
		{
			if (FVector2f::Distance(O.P, C.P) < (O.R + Radius) * 0.55f)
			{
				bClear = false;
				break;
			}
		}
		if (!bClear)
		{
			continue;
		}
		Placed.Add({C.P, Radius});
		B.AddHeap(Name, C.P, 0.01f, Unit(B.Seed, 913, Tick) * UE_TWO_PI,
			FVector(0.85f + 0.35f * Unit(B.Seed, 914, Tick), 0.85f + 0.35f * Unit(B.Seed, 915, Tick), 0.8f + 0.4f * Unit(B.Seed, 916, Tick)),
			Unit(B.Seed, 917, Tick));
		++B.Out.Mounds;
	}

	// Roof bays that came down, and what hangs where floors and gutters tore (states 2 to 4).
	if (State >= StateStructural)
	{
		FVector2f Standing = Centre;
		float LongMin = TNumericLimits<float>::Max(), LongMax = -TNumericLimits<float>::Max();
		for (const FVector2f& P : Poly)
		{
			const float D = FVector2f::DotProduct(P - Centre, Long);
			LongMin = FMath::Min(LongMin, D);
			LongMax = FMath::Max(LongMax, D);
		}
		if (State == StatePartial)
		{
			Standing = Centre - Long * (FallenSign * 0.25f * (LongMax - LongMin)); // the half that does not fall
		}
		const int32 Bays = FMath::Clamp(FMath::RoundToInt(Area / 70.f), 1, 3);
		for (int32 K = 0; K < Bays; ++K)
		{
			FVector2f At = Standing + Long * ((K - (Bays - 1) * 0.5f) * 4.6f) + FVector2f(Unit(B.Seed, 950, K) - 0.5f, Unit(B.Seed, 951, K) - 0.5f) * 1.4f;
			if (InsideDistance(Poly, At) < 1.0f)
			{
				At = Standing;
			}
			// Without a record the state-4 bays are burnt, as before #713; with one, they are burnt when its timbers burnt (8.2).
			const bool bBurnt = Record ? Record->bCharred : State == StateRuined;
			const float Z = State == StatePartial ? Storey * 0.94f : (bBurnt ? 0.86f : 0.9f);
			B.Add(NamedId(Family, bBurnt ? TEXT("roof_burnt") : TEXT("roof_sagged")), At, Z, Unit(B.Seed, 952, K) * UE_TWO_PI,
				FVector(0.9f + 0.3f * Unit(B.Seed, 953, K), 0.9f + 0.3f * Unit(B.Seed, 954, K), 0.8f + 0.2f * Unit(B.Seed, 955, K)));
			++B.Out.Roofs;
		}
		// Floor edge and joists on the inside of a wall that kept a floor (the house had one to lose).
		const FEdgeP& Wall = Edges[(Longest + (Unit(B.Seed, 960, 0) < 0.5f ? 0 : N / 2)) % N];
		const float Along = FMath::Clamp(Wall.Length * (0.3f + 0.4f * Unit(B.Seed, 961, 0)), 1.5f, FMath::Max(1.5f, Wall.Length - 1.5f));
		const FVector2f Inner = Wall.A + Wall.U * Along + Left(Wall.U) * 0.1f;
		const float FloorZ = Body + (State == StateStructural ? KitFloors * Storey : Storey) - 0.15f;
		if (Spec.Floors >= 2)
		{
			if (State == StatePartial)
			{
				B.Add(NamedId(Family, TEXT("torn_floor")), Inner, Storey * 1.0f, Wall.Yaw());
			}
			B.Add(NamedId(Family, TEXT("snapped_joists")), Inner + Wall.U * 2.2f, FloorZ - 0.1f, Wall.Yaw(),
				FVector(1.f, 1.f, 1.f));
		}
		if (State == StateStructural)
		{
			B.Add(NamedId(Family, TEXT("dangling_gutter")), Wall.A + Wall.U * (Along - 1.5f) + Right(Wall.U) * 0.15f,
				Body + KitFloors * Storey - 0.3f, Wall.Yaw());
		}
		if (State >= StatePartial)
		{
			FVector2f At = Centre + FVector2f(Unit(B.Seed, 970, 0) - 0.5f, Unit(B.Seed, 971, 0) - 0.5f) * 2.f;
			if (InsideDistance(Poly, At) < 0.8f)
			{
				At = Centre;
			}
			B.Add(NamedId(Family, TEXT("fallen_chimney")), At, 0.01f, Unit(B.Seed, 972, 0) * UE_TWO_PI);
		}
	}

	// Decals: soot above the windows and shell pocks on the walls, scorch on the ground.
	auto WallDecals = [&](FName Id, int32 Count, float ZM, float Scale, float Opacity, int32 Salt) {
		for (int32 K = 0; K < Count; ++K)
		{
			const FEdgeP& E = Edges[(Longest + 2 * static_cast<int32>(Unit(B.Seed, 1000 + Salt, K) * 2.f)) % N]; // a long side (the longest or the one opposite)
			const float Along = FMath::Lerp(1.2f, FMath::Max(1.2f, E.Length - 1.2f), Unit(B.Seed, 1010 + Salt, K));
			B.AddDecal(Id, E.A + E.U * Along + Right(E.U) * 0.02f, ZM, E.Yaw(), Scale, Opacity, true);
		}
	};
	const int32 Soot[] = {0, 4, 2, 1, 0};
	const int32 Pock[] = {0, 5, 2, 1, 0};
	const int32 Blast[] = {0, 2, 2, 0, 0};
	WallDecals(TEXT("soot_plume"), Spec.bNoSoot ? 0 : Soot[State], 2.8f, 1.3f, 1.f, 1); // #1105: a burning building's soot is Codex's
	WallDecals(TEXT("shell_pocks_small"), Pock[State], 0.52f, 1.5f, 0.9f, 2);
	WallDecals(TEXT("shell_pocks_blast"), Blast[State], 1.66f, 1.4f, 0.95f, 3);
	if (State >= StateStructural)
	{
		const int32 Scorches = (State == StateRuined ? 2 : 1) + (Record && Record->bCharred ? 2 : 0); // a burnt ruin: soot on the ground
		for (int32 K = 0; K < Scorches; ++K)
		{
			FVector2f At = Centre + FVector2f(Unit(B.Seed, 1100, K) - 0.5f, Unit(B.Seed, 1101, K) - 0.5f) * 3.f;
			if (InsideDistance(Poly, At) < 0.5f)
			{
				At = Centre;
			}
			B.AddDecal(TEXT("scorch_ground"), At, 0.015f, Unit(B.Seed, 1102, K) * UE_TWO_PI, 1.0f, 0.8f, false);
		}
	}
	else
	{
		// Light damage: a little debris at the foot of a wall and dust over it.
		for (int32 K = 0; K < 4; ++K)
		{
			const FEdgeP& E = Edges[(Longest + K) % N];
			const FVector2f At = E.A + E.U * (E.Length * (0.25f + 0.5f * Unit(B.Seed, 1200, K))) + Right(E.U) * 0.9f;
			B.AddHeap(Unit(B.Seed, 1201, K) < 0.5f ? TEXT("rubble_spill") : TEXT("rubble_bank"), At, 0.01f,
				Unit(B.Seed, 1202, K) * UE_TWO_PI, FVector(0.8f, 0.8f, 0.7f), Unit(B.Seed, 1203, K));
			B.AddDecal(TEXT("dust_layer"), At + Right(E.U) * 0.4f, 0.01f, E.Yaw(), 0.8f, 0.55f, false);
			++B.Out.Mounds;
		}
	}
	return B.Out;
}
} // namespace ContentionRuinKit
