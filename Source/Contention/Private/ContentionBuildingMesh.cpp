#include "ContentionBuildingMesh.h"

#include "ContentionCoords.h"
#include "ContentionMapMesh.h"

namespace ContentionBuildingMesh
{
namespace
{
using ContentionCoords::CmPerMetre;

FVector WorldPoint(const FVector& Sim)
{
	return ContentionCoords::ToWorld(static_cast<float>(Sim.X), static_cast<float>(Sim.Y),
		Sim.Z * CmPerMetre + ContentionMapMesh::GroundLiftCm);
}

FVector WorldDir(const FVector& Sim)
{
	return FVector(Sim.X, -Sim.Y, Sim.Z).GetSafeNormal();
}

void PushTriangle(FSurfaceMesh& M, FVector A, FVector B, FVector C, FVector2D UA, FVector2D UB, FVector2D UC, float SA,
	float SB, float SC, const FVector& FacingSim)
{
	const FVector WA = WorldPoint(A);
	FVector WB = WorldPoint(B);
	FVector WC = WorldPoint(C);
	const FVector N = WorldDir(FacingSim);
	// Unreal's front face normal is (C - A) x (B - A).
	if (FVector::DotProduct(FVector::CrossProduct(WC - WA, WB - WA), N) < 0.0)
	{
		Swap(WB, WC);
		Swap(UB, UC);
		Swap(SB, SC);
	}
	const int32 Base = M.Vertices.Num();
	for (const auto& [P, Uv, S] : {TTuple<FVector, FVector2D, float>(WA, UA, SA), TTuple<FVector, FVector2D, float>(WB, UB, SB),
			 TTuple<FVector, FVector2D, float>(WC, UC, SC)})
	{
		M.Vertices.Add(P);
		M.Normals.Add(N);
		M.Uvs.Add(Uv);
		M.Colours.Add(FLinearColor(S, S, S, 1.f));
	}
	M.Triangles.Append({Base, Base + 1, Base + 2});
}

FVector At(const FVector2f& P, float Z)
{
	return FVector(P.X, P.Y, Z);
}

FVector2f Perp(const FVector2f& U) // outward for a counter-clockwise polygon edge along U
{
	return FVector2f(U.Y, -U.X);
}

// An oriented box: centre (sim m), horizontal axis U (unit, sim), half sizes along U, across (U rotated +90 deg) and
// up. All six faces except the bottom; metric UVs; Shade at its lower face edges.
void OrientedBox(FSurfaces& Out, FName Name, const FVector& Centre, const FVector2f& U, float HalfU, float HalfV,
	float HalfZ, float LowShade = 1.f)
{
	FSurfaceMesh& M = Out.FindOrAdd(Name);
	const FVector Ua(U.X, U.Y, 0.f);
	const FVector Va(-U.Y, U.X, 0.f);
	auto P = [&](float Su, float Sv, float Sz) { return Centre + Ua * (Su * HalfU) + Va * (Sv * HalfV) + FVector(0, 0, Sz * HalfZ); };
	const float Lo = static_cast<float>(Centre.Z - HalfZ);
	const float Hi = static_cast<float>(Centre.Z + HalfZ);
	const float Sh[4] = {LowShade, LowShade, 1.f, 1.f};
	// Sides: +U, -U (across V), +V, -V (along U).
	{
		const FVector Q[4] = {P(1, -1, -1), P(1, 1, -1), P(1, 1, 1), P(1, -1, 1)};
		const FVector2D Uv[4] = {{0, -Lo}, {2 * HalfV, -Lo}, {2 * HalfV, -Hi}, {0, -Hi}};
		M.AddQuad(Q, Uv, Ua, Sh);
	}
	{
		const FVector Q[4] = {P(-1, 1, -1), P(-1, -1, -1), P(-1, -1, 1), P(-1, 1, 1)};
		const FVector2D Uv[4] = {{0, -Lo}, {2 * HalfV, -Lo}, {2 * HalfV, -Hi}, {0, -Hi}};
		M.AddQuad(Q, Uv, -Ua, Sh);
	}
	{
		const FVector Q[4] = {P(-1, 1, -1), P(1, 1, -1), P(1, 1, 1), P(-1, 1, 1)};
		const FVector2D Uv[4] = {{0, -Lo}, {2 * HalfU, -Lo}, {2 * HalfU, -Hi}, {0, -Hi}};
		M.AddQuad(Q, Uv, Va, Sh);
	}
	{
		const FVector Q[4] = {P(1, -1, -1), P(-1, -1, -1), P(-1, -1, 1), P(1, -1, 1)};
		const FVector2D Uv[4] = {{0, -Lo}, {2 * HalfU, -Lo}, {2 * HalfU, -Hi}, {0, -Hi}};
		M.AddQuad(Q, Uv, -Va, Sh);
	}
	{
		const FVector Q[4] = {P(-1, -1, 1), P(1, -1, 1), P(1, 1, 1), P(-1, 1, 1)};
		const FVector2D Uv[4] = {{0, 0}, {2 * HalfU, 0}, {2 * HalfU, 2 * HalfV}, {0, 2 * HalfV}};
		const float Top[4] = {1.f, 1.f, 1.f, 1.f};
		M.AddQuad(Q, Uv, FVector(0, 0, 1), Top);
	}
}

uint32 Mix(uint32 A, uint32 B)
{
	return HashCombineFast(A * 2654435761u, B + 0x9e3779b9u);
}

// Look parameters (map01-dressing.md 6, dressing.json looks). Presentation constants, not balance.
struct FLook
{
	FName Wall;
	FName Upper;            // wall above UpperFromM (barn boarding); none = Wall all the way
	float UpperFromM = 0.f;
	FName Plinth;           // 0.6 m band at the foot; none = no plinth
	FName Roof;
	float PitchDeg = 40.f;
	int32 Chimneys = 0;
	bool bChurch = false;
	bool bRollerDoor = false;
	FLinearColor Tint = FLinearColor::White;
};

// Faded render colours for houses (look bible: cream, ochre, pale green, grey, dusty pink), as multipliers.
const FLinearColor HouseColours[] = {
	{1.00f, 0.92f, 0.76f}, {0.95f, 0.76f, 0.48f}, {0.80f, 0.88f, 0.74f}, {0.80f, 0.80f, 0.78f}, {0.96f, 0.80f, 0.78f}};

FLook LookFor(const FBuildingSpec& Spec)
{
	FLook L;
	const uint32 H = Mix(Spec.Seed, 17);
	if (Spec.Look == TEXT("church"))
	{
		L = {Surface::Whitewash, NAME_None, 0.f, Surface::BrickRed, Surface::ChurchRoof, 50.f, 0, true};
	}
	else if (Spec.Look == TEXT("barn_farm"))
	{
		L = {Surface::BrickRed, Surface::Boards, 2.5f, NAME_None, Surface::RoofRust, 30.f, 0};
	}
	else if (Spec.Look == TEXT("workshop"))
	{
		L = {Surface::Concrete, NAME_None, 0.f, NAME_None, Surface::RoofSheet, 12.f, 0};
		L.bRollerDoor = true;
	}
	else if (Spec.Look == TEXT("shed"))
	{
		L = {Surface::Boards, NAME_None, 0.f, Surface::Concrete, Surface::RoofSheet, 15.f, 0};
	}
	else if (Spec.Look == TEXT("shop"))
	{
		L = {Surface::Plaster, NAME_None, 0.f, Surface::Concrete, Surface::RoofSheet, 35.f, 1};
		L.Tint = FLinearColor(0.78f, 0.78f, 0.76f);
	}
	else // house_rendered and anything unknown
	{
		// Half tile, half corrugated fibre-cement; one or two chimneys; about one in three more weathered.
		L = {H % 3 == 0 ? Surface::PlasterOld : Surface::Plaster, NAME_None, 0.f, Surface::Concrete,
			Spec.Variant % 2 == 0 ? Surface::RoofTiles : Surface::RoofSheet, 40.f, 1 + static_cast<int32>((H >> 4) & 1)};
		L.Tint = HouseColours[Spec.Variant % UE_ARRAY_COUNT(HouseColours)];
	}
	return L;
}

// One straight facade of the building.
struct FEdge
{
	FVector2f A, B;
	FVector2f U; // along, unit
	FVector2f N; // outward, unit
	float Length = 0.f;
	float PerimeterAt = 0.f; // UV offset so textures run on round corners
};

// Builds openings, doors and frames on a facade, in a frame (s along the edge from A, z up from the base, out = n).
class FFacadeWriter
{
public:
	FFacadeWriter(FSurfaces& InOut, const FEdge& InEdge, float InBase) : Out(InOut), E(InEdge), Base(InBase) {}

	FVector P(float S, float Z, float Out_ = 0.f) const
	{
		const FVector2f Q = E.A + E.U * S + E.N * Out_;
		return FVector(Q.X, Q.Y, Base + Z);
	}

	// A flat panel (pane, door leaf) on the wall plane, slightly proud of it.
	void Panel(FName Name, float S, float Z0, float W, float H, float Proud = 0.012f, float Shade = 1.f)
	{
		const FVector Q[4] = {P(S - W / 2, Z0, Proud), P(S + W / 2, Z0, Proud), P(S + W / 2, Z0 + H, Proud),
			P(S - W / 2, Z0 + H, Proud)};
		const FVector2D Uv[4] = {{0, 0}, {W, 0}, {W, -H}, {0, -H}};
		const float Sh[4] = {Shade, Shade, Shade, Shade};
		Out.FindOrAdd(Name).AddQuad(Q, Uv, FVector(E.N.X, E.N.Y, 0.f), Sh);
	}

	// A box in the facade frame: centred at (S, Z) along/up, Out from the wall.
	void Box(FName Name, float S, float Z, float Outward, float HalfS, float HalfOut, float HalfZ)
	{
		OrientedBox(Out, Name, P(S, Z, Outward), E.U, HalfS, HalfOut, HalfZ);
	}

	// Window or door surround: sill, head, jambs (Frame surface).
	void Surround(float S, float Z0, float W, float H, bool bSill)
	{
		constexpr float T = 0.07f;
		if (bSill)
		{
			Box(Surface::Frame, S, Z0 - 0.04f, 0.05f, W / 2 + 0.08f, 0.08f, 0.04f);
		}
		Box(Surface::Frame, S, Z0 + H + T / 2, 0.03f, W / 2 + T, 0.04f, T / 2);
		Box(Surface::Frame, S - W / 2 - T / 2, Z0 + H / 2, 0.03f, T / 2, 0.04f, H / 2);
		Box(Surface::Frame, S + W / 2 + T / 2, Z0 + H / 2, 0.03f, T / 2, 0.04f, H / 2);
	}

	void Window(float S, float Sill, float W, float H, bool bBroken, bool bMullion = true)
	{
		Panel(bBroken ? Surface::Opening : Surface::Glass, S, Sill, W, H);
		Surround(S, Sill, W, H, true);
		if (bMullion && !bBroken)
		{
			Box(Surface::Frame, S, Sill + H / 2, 0.02f, 0.03f, 0.03f, H / 2);
		}
	}

	FSurfaces& Out;
	const FEdge& E;
	float Base;
};

float EntranceWidth(FName Kind, const FEdge& E)
{
	if (Kind == TEXT("big_door"))
	{
		return FMath::Min(3.2f, E.Length - 1.2f);
	}
	if (Kind == TEXT("shopfront"))
	{
		return FMath::Min(3.6f, E.Length - 1.2f);
	}
	if (Kind == TEXT("entry_window"))
	{
		return 1.2f;
	}
	return 1.0f; // door
}
} // namespace

void FSurfaceMesh::AddTriangle(const FVector (&P)[3], const FVector2D (&Uv)[3], const FVector& Facing, float Shade)
{
	PushTriangle(*this, P[0], P[1], P[2], Uv[0], Uv[1], Uv[2], Shade, Shade, Shade, Facing);
}

void FSurfaceMesh::AddQuad(const FVector (&P)[4], const FVector2D (&Uv)[4], const FVector& Facing, const float (&Shade)[4])
{
	PushTriangle(*this, P[0], P[1], P[2], Uv[0], Uv[1], Uv[2], Shade[0], Shade[1], Shade[2], Facing);
	PushTriangle(*this, P[0], P[2], P[3], Uv[0], Uv[2], Uv[3], Shade[0], Shade[2], Shade[3], Facing);
}

void AddBox(FSurfaces& Out, FName SurfaceName, const FVector& BaseCentre, float YawRad, float Length, float Width,
	float Height, float FootShade)
{
	const float Bottom = static_cast<float>(BaseCentre.Z) - SinkM;
	const float Top = static_cast<float>(BaseCentre.Z) + Height;
	OrientedBox(Out, SurfaceName, FVector(BaseCentre.X, BaseCentre.Y, (Bottom + Top) / 2), FVector2f(FMath::Cos(YawRad), FMath::Sin(YawRad)),
		Length / 2, Width / 2, (Top - Bottom) / 2, FootShade);
}

bool ParseSide(const FString& Text, ESide& Out)
{
	static const TCHAR* const Names[] = {TEXT("N"), TEXT("E"), TEXT("S"), TEXT("W")};
	for (int32 I = 0; I < 4; ++I)
	{
		if (Text == Names[I])
		{
			Out = static_cast<ESide>(I);
			return true;
		}
	}
	return false;
}

FVector2f SideNormal(ESide Side)
{
	switch (Side)
	{
	case ESide::N: return FVector2f(0, 1);
	case ESide::E: return FVector2f(1, 0);
	case ESide::S: return FVector2f(0, -1);
	default: return FVector2f(-1, 0);
	}
}

bool BuildBuilding(const FBuildingSpec& Spec, FBuildingResult& Out)
{
	Out = FBuildingResult();
	TArray<FVector2f> Poly = Spec.Polygon;
	if (Poly.Num() < 3)
	{
		return false;
	}
	double Area2 = 0.0;
	for (int32 I = 0; I < Poly.Num(); ++I)
	{
		const FVector2f& A = Poly[I];
		const FVector2f& B = Poly[(I + 1) % Poly.Num()];
		Area2 += static_cast<double>(A.X) * B.Y - static_cast<double>(B.X) * A.Y;
	}
	if (FMath::Abs(Area2) < 1e-3)
	{
		return false;
	}
	if (Area2 < 0.0)
	{
		Algo::Reverse(Poly); // counter-clockwise (x east, y north): edge normals (U.y, -U.x) point out
	}
	const FLook L = LookFor(Spec);
	Out.WallSurface = L.Wall;
	Out.WallTint = L.Tint;
	const float Base = Spec.BaseM;
	const float H = FMath::Max(Spec.HeightM, 2.5f);
	FSurfaces& S = Out.Surfaces;

	TArray<FEdge> Edges;
	float Perimeter = 0.f;
	for (int32 I = 0; I < Poly.Num(); ++I)
	{
		FEdge E;
		E.A = Poly[I];
		E.B = Poly[(I + 1) % Poly.Num()];
		E.Length = FVector2f::Distance(E.A, E.B);
		if (E.Length < 1e-3f)
		{
			continue;
		}
		E.U = (E.B - E.A) / E.Length;
		E.N = Perp(E.U);
		E.PerimeterAt = Perimeter;
		Perimeter += E.Length;
		Edges.Add(E);
	}

	// Walls (and the barn's boarding above its brick), the plinth band.
	auto ShadeAt = [](float Z) { return FMath::Lerp(0.72f, 1.f, FMath::Clamp(Z / 2.f, 0.f, 1.f)); };
	auto WallBand = [&](const FEdge& E, FName Name, float Z0, float Z1, float Outward) {
		const FVector Q[4] = {At(E.A + E.N * Outward, Base + Z0), At(E.B + E.N * Outward, Base + Z0),
			At(E.B + E.N * Outward, Base + Z1), At(E.A + E.N * Outward, Base + Z1)};
		const FVector2D Uv[4] = {{E.PerimeterAt, -Z0}, {E.PerimeterAt + E.Length, -Z0},
			{E.PerimeterAt + E.Length, -Z1}, {E.PerimeterAt, -Z1}};
		const float Sh[4] = {ShadeAt(Z0), ShadeAt(Z0), ShadeAt(Z1), ShadeAt(Z1)};
		S.FindOrAdd(Name).AddQuad(Q, Uv, FVector(E.N.X, E.N.Y, 0.f), Sh);
	};
	for (const FEdge& E : Edges)
	{
		if (L.Upper.IsNone())
		{
			WallBand(E, L.Wall, -SinkM, H, 0.f);
		}
		else
		{
			WallBand(E, L.Wall, -SinkM, L.UpperFromM, 0.f);
			WallBand(E, L.Upper, L.UpperFromM, H, 0.f);
		}
		if (!L.Plinth.IsNone())
		{
			WallBand(E, L.Plinth, -SinkM, 0.6f, 0.03f);
		}
	}

	// Entrances: each on the facade facing its side most directly.
	TArray<TArray<TPair<float, FName>>> EntrancesOn;
	EntrancesOn.SetNum(Edges.Num());
	for (const FEntrance& En : Spec.Entrances)
	{
		int32 Best = INDEX_NONE;
		float BestDot = -2.f;
		for (int32 I = 0; I < Edges.Num(); ++I)
		{
			const float Dot = FVector2f::DotProduct(Edges[I].N, SideNormal(En.Side));
			if (Dot > BestDot)
			{
				BestDot = Dot;
				Best = I;
			}
		}
		if (Best == INDEX_NONE)
		{
			continue;
		}
		const FEdge& E = Edges[Best];
		const FVector2f Centre(2.f * En.Cell.X + 1.f, 2.f * En.Cell.Y + 1.f); // the door cell's centre (m)
		const float W = EntranceWidth(En.Kind, E);
		const float Along = FMath::Clamp(FVector2f::DotProduct(Centre - E.A, E.U), W / 2 + 0.4f, E.Length - W / 2 - 0.4f);
		EntrancesOn[Best].Emplace(Along, En.Kind);
	}

	// Windows on every facade and storey, about every WindowSpacingM; entrances replace ground-floor windows.
	for (int32 I = 0; I < Edges.Num(); ++I)
	{
		const FEdge& E = Edges[I];
		FFacadeWriter F(S, E, Base);
		const int32 Slots = FMath::Max(1, FMath::RoundToInt(E.Length / WindowSpacingM));
		struct FTier
		{
			float Sill, Height, Width;
		};
		TArray<FTier> Tiers;
		if (L.bChurch)
		{
			Tiers = {{3.2f, 3.0f, 1.6f}, {7.2f, 1.4f, 1.6f}}; // tall lower tier, round upper tier (map01-dressing.md 6)
		}
		else
		{
			for (int32 Floor = 0; Floor < Spec.Floors; ++Floor)
			{
				const float Sill = Floor * Spec.StoreyM + 0.9f;
				if (Sill + 1.4f <= H - 0.25f)
				{
					Tiers.Add({Sill, 1.4f, 1.2f});
				}
			}
		}
		for (int32 T = 0; T < Tiers.Num(); ++T)
		{
			const FTier& Tier = Tiers[T];
			if (E.Length < Tier.Width + 1.f)
			{
				continue;
			}
			for (int32 Slot = 0; Slot < Slots; ++Slot)
			{
				const float Along = (Slot + 0.5f) * E.Length / Slots;
				bool bBlocked = false;
				for (const TPair<float, FName>& En : EntrancesOn[I])
				{
					const float Reach = EntranceWidth(En.Value, E) / 2 + Tier.Width / 2 + 0.5f;
					bBlocked |= Tier.Sill < 3.0f && FMath::Abs(Along - En.Key) < Reach;
				}
				if (bBlocked)
				{
					continue;
				}
				const bool bBroken = Mix(Spec.Seed, (I * 64 + T) * 64 + Slot) % 100 < 12;
				F.Window(Along, Tier.Sill, Tier.Width, Tier.Height, bBroken, !L.bChurch);
				++Out.Windows;
			}
		}
		for (const TPair<float, FName>& En : EntrancesOn[I])
		{
			const float Along = En.Key;
			const FName Kind = En.Value;
			const float W = EntranceWidth(Kind, E);
			if (Kind == TEXT("entry_window"))
			{
				// Glass out, shutters open flat against the wall (map01-dressing.md 2.5).
				F.Window(Along, 0.9f, W, 1.4f, true, false);
				F.Panel(Surface::Boards, Along - W / 2 - 0.37f, 0.9f, 0.6f, 1.4f, 0.04f);
				F.Panel(Surface::Boards, Along + W / 2 + 0.37f, 0.9f, 0.6f, 1.4f, 0.04f);
			}
			else if (Kind == TEXT("shopfront"))
			{
				F.Panel(Surface::Glass, Along, 0.5f, W, 2.1f);
				F.Surround(Along, 0.5f, W, 2.1f, true);
				F.Panel(Surface::Concrete, Along, 2.8f, W + 0.4f, 0.5f, 0.05f, 0.55f); // blank sign board
			}
			else
			{
				const bool bBig = Kind == TEXT("big_door");
				const float DoorH = bBig ? FMath::Min(3.4f, H - 0.6f) : 2.1f;
				F.Panel(bBig ? (L.bRollerDoor ? Surface::RoofSheet : Surface::Boards) : Surface::Door, Along, 0.02f, W,
					DoorH, 0.02f);
				F.Surround(Along, 0.02f, W, DoorH, false);
				if (!bBig)
				{
					F.Box(Surface::Concrete, Along, 0.07f, 0.15f, W / 2 + 0.2f, 0.15f, 0.08f); // step, 0.3 m deep
				}
			}
			++Out.Entrances;
		}
	}

	// Roof.
	float Ridge = H;
	const float Tan = FMath::Tan(FMath::DegreesToRadians(L.PitchDeg));
	// A gable needs a rectangle (every corner square): on any other quad the ridge and eaves would not meet the walls.
	bool bRectangle = Edges.Num() == 4;
	for (int32 I = 0; bRectangle && I < 4; ++I)
	{
		bRectangle = FMath::Abs(FVector2f::DotProduct(Edges[I].U, Edges[(I + 1) % 4].U)) < 0.02f; // within ~1 degree
	}
	if (bRectangle)
	{
		// Gable, ridge on the long axis: E0 and E2 are the eaves.
		int32 First = (Edges[0].Length + Edges[2].Length >= Edges[1].Length + Edges[3].Length) ? 0 : 1;
		const FEdge& E0 = Edges[First];
		const FEdge& E1 = Edges[(First + 1) % 4];
		const FEdge& E2 = Edges[(First + 2) % 4];
		const FEdge& E3 = Edges[(First + 3) % 4];
		const FVector2f M1 = (E1.A + E1.B) / 2; // ridge ends: middle of each gable wall
		const FVector2f M3 = (E3.A + E3.B) / 2;
		const float HalfSpan = (E1.Length + E3.Length) / 4;
		Ridge = H + HalfSpan * Tan;
		const FVector2f R = (M1 - M3).GetSafeNormal();
		constexpr float Gable = 0.3f; // verge overhang along the ridge
		const float Drop = EavesOverhangM * Tan;
		auto RoofPlane = [&](const FEdge& Eave, const FVector2f& RidgeLo, const FVector2f& RidgeHi, float Sign, float Lower,
							 FName Name, bool bUnder) {
			// Eave.A is at the RidgeLo end for E0 (Sign +1) and at the RidgeHi end for E2 (Sign -1).
			const FVector2f EA = Eave.A + Eave.N * EavesOverhangM - R * (Gable * Sign);
			const FVector2f EB = Eave.B + Eave.N * EavesOverhangM + R * (Gable * Sign);
			const FVector2f RA = (Sign > 0 ? RidgeLo : RidgeHi) - R * (Gable * Sign);
			const FVector2f RB = (Sign > 0 ? RidgeHi : RidgeLo) + R * (Gable * Sign);
			const float Ze = Base + H - Drop - Lower;
			const float Zr = Base + Ridge - Lower;
			const FVector Q[4] = {At(EA, Ze), At(EB, Ze), At(RB, Zr), At(RA, Zr)};
			const float Slope = FMath::Sqrt(FMath::Square(HalfSpan + EavesOverhangM) + FMath::Square(Zr - Ze));
			const float Len = FVector2f::Distance(EA, EB);
			const FVector2D Uv[4] = {{0, Slope}, {Len, Slope}, {Len, 0}, {0, 0}};
			const FVector Up = FVector(Eave.N.X * Tan, Eave.N.Y * Tan, 1.f).GetSafeNormal();
			const float Sh = bUnder ? 0.45f : 1.f;
			const float Shades[4] = {Sh, Sh, Sh, Sh};
			S.FindOrAdd(Name).AddQuad(Q, Uv, bUnder ? -Up : Up, Shades);
			if (!bUnder)
			{
				// Fascia board along the eave, between the roof and its underside.
				const FVector F[4] = {At(EA, Ze - 0.12f), At(EB, Ze - 0.12f), At(EB, Ze), At(EA, Ze)};
				const FVector2D Fu[4] = {{0, 0.12}, {Len, 0.12}, {Len, 0}, {0, 0}};
				const float Fs[4] = {0.7f, 0.7f, 0.7f, 0.7f};
				S.FindOrAdd(Surface::Boards).AddQuad(F, Fu, FVector(Eave.N.X, Eave.N.Y, 0.f), Fs);
			}
		};
		RoofPlane(E0, M3, M1, 1.f, 0.f, L.Roof, false);
		RoofPlane(E2, M3, M1, -1.f, 0.f, L.Roof, false);
		RoofPlane(E0, M3, M1, 1.f, 0.12f, Surface::Boards, true);
		RoofPlane(E2, M3, M1, -1.f, 0.12f, Surface::Boards, true);
		// Gable walls up to the ridge, with a small attic window on houses.
		for (const FEdge* G : {&E1, &E3})
		{
			const FVector2f Mid = (G->A + G->B) / 2;
			const FVector T[3] = {At(G->A, Base + H), At(G->B, Base + H), At(Mid, Base + Ridge)};
			const FVector2D Uv[3] = {{G->PerimeterAt, -H}, {G->PerimeterAt + G->Length, -H},
				{G->PerimeterAt + G->Length / 2, -Ridge}};
			S.FindOrAdd(L.Upper.IsNone() ? L.Wall : L.Upper).AddTriangle(T, Uv, FVector(G->N.X, G->N.Y, 0.f), 1.f);
			if (!L.bChurch && Ridge - H > 1.8f)
			{
				FFacadeWriter F(S, *G, Base);
				F.Window(G->Length / 2, H + 0.35f, 0.7f, 0.8f, false, false);
				++Out.Windows;
			}
		}
		// Chimneys through the roof near the ridge.
		for (int32 C = 0; C < L.Chimneys; ++C)
		{
			const float T = L.Chimneys == 1 ? 0.62f : (C == 0 ? 0.25f : 0.75f);
			const FVector2f At2 = FMath::Lerp(M3, M1, T) + E0.N * 0.5f;
			OrientedBox(S, Surface::BrickRed, FVector(At2.X, At2.Y, Base + (H + Ridge + 0.9f) / 2), R, 0.28f, 0.28f,
				(Ridge + 0.9f - H) / 2);
		}
		Ridge = FMath::Max(Ridge, Ridge + (L.Chimneys > 0 ? 0.9f : 0.f));
	}
	else
	{
		// Any other footprint: a flat roof at the eaves (fan from the centroid; map polygons are convex).
		FVector2f Centroid(0, 0);
		for (const FVector2f& P : Poly)
		{
			Centroid += P;
		}
		Centroid /= static_cast<float>(Poly.Num());
		for (const FEdge& E : Edges)
		{
			const FVector T[3] = {At(E.A, Base + H), At(E.B, Base + H), At(Centroid, Base + H)};
			const FVector2D Uv[3] = {{E.A.X, E.A.Y}, {E.B.X, E.B.Y}, {Centroid.X, Centroid.Y}};
			S.FindOrAdd(L.Roof).AddTriangle(T, Uv, FVector(0, 0, 1), 1.f);
		}
	}

	// Church: a square west tower inside the footprint to about 22 m with a pyramid spire (map01-dressing.md 6). Below
	// the nave's eaves its west face is the nave wall itself.
	if (L.bChurch && Edges.Num() >= 3)
	{
		int32 West = 0;
		for (int32 I = 1; I < Edges.Num(); ++I)
		{
			if (FVector2f::DotProduct(Edges[I].N, SideNormal(ESide::W)) > FVector2f::DotProduct(Edges[West].N, SideNormal(ESide::W)))
			{
				West = I;
			}
		}
		const FEdge& WE = Edges[West];
		const float Side = FMath::Min(7.f, WE.Length * 0.8f);
		const float Top = FMath::Max(22.f, Ridge + 4.f);
		const FVector2f C = (WE.A + WE.B) / 2 - WE.N * (Side / 2);
		const FVector2f U = WE.U;
		const FVector2f V = WE.N;
		const FVector2f Corner[4] = {C - U * (Side / 2) + V * (Side / 2), C + U * (Side / 2) + V * (Side / 2),
			C + U * (Side / 2) - V * (Side / 2), C - U * (Side / 2) - V * (Side / 2)};
		for (int32 I = 0; I < 4; ++I)
		{
			FEdge TE;
			TE.A = Corner[I];
			TE.B = Corner[(I + 1) % 4];
			TE.Length = Side;
			TE.U = (TE.B - TE.A) / Side;
			TE.N = -Perp(TE.U); // corners run clockwise here
			const float From = I == 0 ? H : 0.f; // I == 0 is the west face
			const FVector Q[4] = {At(TE.A, Base + From), At(TE.B, Base + From), At(TE.B, Base + Top), At(TE.A, Base + Top)};
			const FVector2D Uv[4] = {{0, -From}, {Side, -From}, {Side, -Top}, {0, -Top}};
			const float Sh[4] = {1.f, 1.f, 1.f, 1.f};
			S.FindOrAdd(L.Wall).AddQuad(Q, Uv, FVector(TE.N.X, TE.N.Y, 0.f), Sh);
			FFacadeWriter F(S, TE, Base);
			F.Window(Side / 2, Top - 4.5f, 1.0f, 2.0f, true, false); // belfry openings
			if (I == 0)
			{
				F.Window(Side / 2, H + 1.5f, 0.6f, 1.2f, false, false);
			}
			// Spire face.
			const FVector Tri[3] = {At(TE.A + TE.N * 0.2f - TE.U * 0.2f, Base + Top), At(TE.B + TE.N * 0.2f + TE.U * 0.2f, Base + Top),
				At(C, Base + Top + 8.f)};
			const FVector2D Tu[3] = {{0, 8}, {Side, 8}, {Side / 2, 0}};
			S.FindOrAdd(L.Roof).AddTriangle(Tri, Tu, FVector(TE.N.X, TE.N.Y, 0.9f), 1.f);
		}
		Ridge = FMath::Max(Ridge, Top + 8.f);
	}
	Out.RidgeM = Ridge;
	return true;
}

FWallStyle WallStyleFor(const FString& Asset)
{
	if (Asset == TEXT("wall_brick_garden"))
	{
		return {Surface::Plaster, Surface::BrickRed, 0.4f}; // rendered block with a brick coping
	}
	if (Asset == TEXT("wall_churchyard"))
	{
		return {Surface::Whitewash, Surface::RoofTiles, 0.6f};
	}
	return {Surface::Fieldstone, Surface::Concrete, 0.6f}; // dry stone, lime-mortar cap
}

FWallResult BuildWalls(const simcore::GameplayGrid& Grid, float HeightM, TFunctionRef<FWallStyle(FIntPoint)> StyleOf,
	TFunctionRef<float(float, float)> GroundM, const TSet<FIntPoint>& Gaps)
{
	FWallResult Out;
	const int32 W = static_cast<int32>(Grid.width());
	const int32 Hc = static_cast<int32>(Grid.height());
	auto IsWall = [&](int32 X, int32 Y) {
		return X >= 0 && Y >= 0 && X < W && Y < Hc
			&& Grid.featureAt(static_cast<uint32>(X), static_cast<uint32>(Y)) == simcore::Feature::Wall
			&& !Gaps.Contains(FIntPoint(X, Y));
	};
	constexpr float CapH = 0.07f;
	const float Cell = static_cast<float>(simcore::kCellSizeM);
	for (int32 Y = 0; Y < Hc; ++Y)
	{
		for (int32 X = 0; X < W; ++X)
		{
			if (!IsWall(X, Y))
			{
				continue;
			}
			++Out.Cells;
			const FWallStyle Style = StyleOf(FIntPoint(X, Y));
			const float T = Style.ThickM;
			const float Cx = (X + 0.5f) * Cell;
			const float Cy = (Y + 0.5f) * Cell;
			const float G = GroundM(Cx, Cy);
			const bool E = IsWall(X + 1, Y), Wn = IsWall(X - 1, Y), N = IsWall(X, Y + 1), S = IsWall(X, Y - 1);
			auto Segment = [&](float X0, float Y0, float X1, float Y1, float Lift) {
				const FVector2f From(X0, Y0), To(X1, Y1);
				const FVector2f Mid = (From + To) / 2;
				const float Len = FVector2f::Distance(From, To);
				const FVector2f Dir = (To - From) / FMath::Max(Len, 1e-3f);
				const float Yaw = FMath::Atan2(Dir.Y, Dir.X);
				AddBox(Out.Surfaces, Style.Body, FVector(Mid.X, Mid.Y, G), Yaw, Len, T, HeightM - CapH + Lift, 0.75f);
				OrientedBox(Out.Surfaces, Style.Cap, FVector(Mid.X, Mid.Y, G + HeightM - CapH / 2 + Lift), Dir,
					Len / 2 + 0.04f, T / 2 + 0.05f, CapH / 2);
			};
			const float Half = Cell / 2;
			if (E || Wn)
			{
				Segment(Wn ? Cx - Half : Cx - T / 2, Cy, E ? Cx + Half : Cx + T / 2, Cy, 0.f);
			}
			if (N || S)
			{
				// A hair higher than the east-west run so the two never share a top face (no z-fighting at corners).
				Segment(Cx, S ? Cy - Half : Cy - T / 2, Cx, N ? Cy + Half : Cy + T / 2, 0.004f);
			}
			if (!E && !Wn && !N && !S)
			{
				bool bAny = false;
				for (const FIntPoint D : {FIntPoint(1, 1), FIntPoint(1, -1), FIntPoint(-1, 1), FIntPoint(-1, -1)})
				{
					if (IsWall(X + D.X, Y + D.Y))
					{
						Segment(Cx, Cy, Cx + D.X * Half, Cy + D.Y * Half, 0.f);
						bAny = true;
					}
				}
				if (!bAny)
				{
					Segment(Cx - T / 2, Cy, Cx + T / 2, Cy, 0.f); // a lone post
				}
			}
			// A pier on each end of a run: the gap beside it reads as a way through (map01-dressing.md 2.2).
			if ((E ? 1 : 0) + (Wn ? 1 : 0) + (N ? 1 : 0) + (S ? 1 : 0) == 1)
			{
				AddBox(Out.Surfaces, Surface::BrickRed, FVector(Cx, Cy, G), 0.f, 0.75f, 0.75f, 1.42f, 0.75f);
				OrientedBox(Out.Surfaces, Surface::Concrete, FVector(Cx, Cy, G + 1.45f), FVector2f(1, 0), 0.43f, 0.43f, 0.03f);
				++Out.Piers;
			}
		}
	}
	return Out;
}
} // namespace ContentionBuildingMesh
