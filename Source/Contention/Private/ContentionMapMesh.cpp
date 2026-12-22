#include "ContentionMapMesh.h"

#include "CompGeom/PolygonTriangulation.h"
#include "ContentionCoords.h"

namespace ContentionMapMesh
{
namespace
{
using ContentionCoords::CmPerMetre;
const float CellM = static_cast<float>(simcore::kCellSizeM);

// A sim-space normal (x east, y north, z up) in world space: the same flip as positions.
FVector WorldNormal(float X, float Y, float Z)
{
	return FVector(X, -Y, Z).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
}
} // namespace

void FSection::AddTriangle(const FVector& A, const FVector& B, const FVector& C, const FVector& NA, const FVector& NB,
	const FVector& NC, const FVector& Facing)
{
	const int32 Base = Vertices.Num();
	Vertices.Append({A, B, C});
	Normals.Append({NA, NB, NC});
	if (FVector::DotProduct(FVector::CrossProduct(C - A, B - A), Facing) >= 0.0)
	{
		Triangles.Append({Base, Base + 1, Base + 2});
	}
	else
	{
		Triangles.Append({Base, Base + 2, Base + 1});
	}
}

void FSection::AddQuad(const FVector (&P)[4], const FVector (&N)[4], const FVector& Facing)
{
	AddTriangle(P[0], P[1], P[2], N[0], N[1], N[2], Facing);
	AddTriangle(P[0], P[2], P[3], N[0], N[2], N[3], Facing);
}

float CornerHeightM(const simcore::GameplayGrid& Grid, uint32 I, uint32 J)
{
	float Sum = 0.f;
	int32 N = 0;
	for (int32 DY = -1; DY <= 0; ++DY)
	{
		for (int32 DX = -1; DX <= 0; ++DX)
		{
			const int64 X = static_cast<int64>(I) + DX;
			const int64 Y = static_cast<int64>(J) + DY;
			if (Grid.inBounds(X, Y))
			{
				Sum += static_cast<float>(Grid.heightAt(static_cast<uint32>(X), static_cast<uint32>(Y)));
				++N;
			}
		}
	}
	return N > 0 ? Sum / N : 0.f;
}

namespace
{
// A corner's height in whole millimetres: what the ground is drawn at and what flatness compares.
int32 CornerMmAt(const simcore::GameplayGrid& Grid, uint32 I, uint32 J)
{
	return FMath::RoundToInt32(CornerHeightM(Grid, I, J) * 1000.f);
}
} // namespace

float GroundHeightM(const simcore::GameplayGrid& Grid, float XMetres, float YMetres)
{
	if (Grid.width() == 0 || Grid.height() == 0)
	{
		return 0.f;
	}
	const float FX = FMath::Clamp(XMetres / CellM, 0.f, static_cast<float>(Grid.width()));
	const float FY = FMath::Clamp(YMetres / CellM, 0.f, static_cast<float>(Grid.height()));
	const uint32 I = FMath::Min(static_cast<uint32>(FX), Grid.width() - 1);
	const uint32 J = FMath::Min(static_cast<uint32>(FY), Grid.height() - 1);
	const float U = FX - I;
	const float V = FY - J;
	// The same whole-millimetre corners BuildGround draws, so what stands on the ground meets it exactly.
	auto Corner = [&](uint32 CI, uint32 CJ) { return CornerMmAt(Grid, CI, CJ) / 1000.f; };
	const float H00 = Corner(I, J);
	const float H10 = Corner(I + 1, J);
	const float H01 = Corner(I, J + 1);
	const float H11 = Corner(I + 1, J + 1);
	return FMath::Lerp(FMath::Lerp(H00, H10, U), FMath::Lerp(H01, H11, U), V);
}

FGround BuildGround(const simcore::GameplayGrid& Grid)
{
	FGround Out;
	const uint32 W = Grid.width();
	const uint32 H = Grid.height();
	if (W == 0 || H == 0)
	{
		return Out;
	}
	// Corner heights once: (W + 1) x (H + 1), quantised to whole millimetres. Flatness and merging compare these
	// integers, so they never hinge on float rounding, and a merged edge's vertices share the exact height of the
	// cells beside it (no cracks). Drawn heights come from the same integers.
	const uint32 CW = W + 1;
	TArray<int32> CornersMm;
	CornersMm.SetNumUninitialized(CW * (H + 1));
	for (uint32 J = 0; J <= H; ++J)
	{
		for (uint32 I = 0; I <= W; ++I)
		{
			CornersMm[J * CW + I] = CornerMmAt(Grid, I, J);
		}
	}
	auto CornerMm = [&](uint32 I, uint32 J) { return CornersMm[J * CW + I]; };
	auto Corner = [&](uint32 I, uint32 J) { return CornerMm(I, J) / 1000.f; };
	auto IsFlat = [&](uint32 X, uint32 Y) {
		const int32 A = CornerMm(X, Y);
		return CornerMm(X + 1, Y) == A && CornerMm(X, Y + 1) == A && CornerMm(X + 1, Y + 1) == A;
	};
	// Smooth shading on slopes: the normal at a corner from the height differences around it.
	auto CornerNormal = [&](uint32 I, uint32 J) {
		const uint32 I0 = I > 0 ? I - 1 : I;
		const uint32 I1 = I < W ? I + 1 : I;
		const uint32 J0 = J > 0 ? J - 1 : J;
		const uint32 J1 = J < H ? J + 1 : J;
		const float DX = (Corner(I1, J) - Corner(I0, J)) / ((I1 - I0) * CellM);
		const float DY = (Corner(I, J1) - Corner(I, J0)) / ((J1 - J0) * CellM);
		return WorldNormal(-DX, -DY, 1.f);
	};
	auto At = [&](uint32 I, uint32 J, float HeightM) {
		return ContentionCoords::ToWorld(I * CellM, J * CellM, HeightM * CmPerMetre + GroundLiftCm);
	};

	TBitArray<> Done(false, static_cast<int32>(W * H));
	auto Free = [&](uint32 X, uint32 Y) { return !Done[static_cast<int32>(Y * W + X)]; };
	for (uint32 Y = 0; Y < H; ++Y)
	{
		for (uint32 X = 0; X < W; ++X)
		{
			if (!Free(X, Y))
			{
				continue;
			}
			const simcore::TerrainClass Class = Grid.terrainAt(X, Y);
			FSection& Section = Out.Sections[static_cast<int32>(Class)];
			++Out.Quads;
			if (!IsFlat(X, Y))
			{
				Done[static_cast<int32>(Y * W + X)] = true;
				const FVector P[4] = {At(X, Y, Corner(X, Y)), At(X + 1, Y, Corner(X + 1, Y)),
					At(X + 1, Y + 1, Corner(X + 1, Y + 1)), At(X, Y + 1, Corner(X, Y + 1))};
				const FVector N[4] = {CornerNormal(X, Y), CornerNormal(X + 1, Y), CornerNormal(X + 1, Y + 1),
					CornerNormal(X, Y + 1)};
				Section.AddQuad(P, N, FVector::UpVector);
				continue;
			}
			const int32 HeightMm = CornerMm(X, Y);
			const float Height = Corner(X, Y);
			auto Joins = [&](uint32 CX, uint32 CY) {
				return Free(CX, CY) && Grid.terrainAt(CX, CY) == Class && IsFlat(CX, CY) && CornerMm(CX, CY) == HeightMm;
			};
			uint32 RunW = 1;
			while (X + RunW < W && Joins(X + RunW, Y))
			{
				++RunW;
			}
			uint32 RunH = 1;
			for (bool bGrow = true; bGrow && Y + RunH < H; )
			{
				for (uint32 K = 0; K < RunW && bGrow; ++K)
				{
					bGrow = Joins(X + K, Y + RunH);
				}
				RunH += bGrow ? 1 : 0;
			}
			for (uint32 DY = 0; DY < RunH; ++DY)
			{
				for (uint32 DX = 0; DX < RunW; ++DX)
				{
					Done[static_cast<int32>((Y + DY) * W + X + DX)] = true;
				}
			}
			const FVector P[4] = {At(X, Y, Height), At(X + RunW, Y, Height), At(X + RunW, Y + RunH, Height),
				At(X, Y + RunH, Height)};
			const FVector N[4] = {FVector::UpVector, FVector::UpVector, FVector::UpVector, FVector::UpVector};
			Section.AddQuad(P, N, FVector::UpVector);
		}
	}
	return Out;
}

bool AddPrism(FSection& Out, TConstArrayView<FVector2f> PolygonMetres, float BaseCm, float TopCm)
{
	const int32 Num = PolygonMetres.Num();
	if (Num < 3)
	{
		return false;
	}
	double Area2 = 0.0; // twice the signed area in sim space: > 0 is counter-clockwise (x east, y north)
	for (int32 I = 0; I < Num; ++I)
	{
		const FVector2f& A = PolygonMetres[I];
		const FVector2f& B = PolygonMetres[(I + 1) % Num];
		Area2 += static_cast<double>(A.X) * B.Y - static_cast<double>(B.X) * A.Y;
	}
	if (FMath::IsNearlyZero(Area2))
	{
		return false;
	}
	const float Outward = Area2 > 0.0 ? 1.f : -1.f;
	for (int32 I = 0; I < Num; ++I)
	{
		const FVector2f& A = PolygonMetres[I];
		const FVector2f& B = PolygonMetres[(I + 1) % Num];
		const FVector2f Edge = B - A;
		if (Edge.IsNearlyZero())
		{
			continue;
		}
		// Counter-clockwise: the outside is to the right of each edge, (dy, -dx).
		const FVector N = WorldNormal(Outward * Edge.Y, -Outward * Edge.X, 0.f);
		const FVector P[4] = {ContentionCoords::ToWorld(A, BaseCm), ContentionCoords::ToWorld(B, BaseCm),
			ContentionCoords::ToWorld(B, TopCm), ContentionCoords::ToWorld(A, TopCm)};
		const FVector Ns[4] = {N, N, N, N};
		Out.AddQuad(P, Ns, N);
	}
	TArray<UE::Math::TVector2<float>> Flat;
	Flat.Reserve(Num);
	for (const FVector2f& P : PolygonMetres)
	{
		Flat.Emplace(P.X, P.Y);
	}
	TArray<UE::Geometry::FIndex3i> Roof;
	PolygonTriangulation::TriangulateSimplePolygon<float>(Flat, Roof, false);
	for (const UE::Geometry::FIndex3i& T : Roof)
	{
		Out.AddTriangle(ContentionCoords::ToWorld(PolygonMetres[T.A], TopCm),
			ContentionCoords::ToWorld(PolygonMetres[T.B], TopCm), ContentionCoords::ToWorld(PolygonMetres[T.C], TopCm),
			FVector::UpVector, FVector::UpVector, FVector::UpVector, FVector::UpVector);
	}
	return true;
}

FLinearColor GroundColour(simcore::TerrainClass Value)
{
	using simcore::TerrainClass;
	switch (Value)
	{
	case TerrainClass::Open: return FLinearColor::FromSRGBColor(FColor(140, 180, 95));    // light green
	case TerrainClass::Road: return FLinearColor::FromSRGBColor(FColor(70, 70, 72));      // dark grey
	case TerrainClass::Track: return FLinearColor::FromSRGBColor(FColor(140, 105, 65));   // brown
	case TerrainClass::Field: return FLinearColor::FromSRGBColor(FColor(205, 185, 90));   // yellow
	case TerrainClass::Forest: return FLinearColor::FromSRGBColor(FColor(45, 90, 40));    // dark green
	case TerrainClass::Urban: return FLinearColor::FromSRGBColor(FColor(150, 150, 150));  // grey
	case TerrainClass::Marsh: return FLinearColor::FromSRGBColor(FColor(110, 130, 105));  // grey-green
	case TerrainClass::Water: return FLinearColor::FromSRGBColor(FColor(55, 100, 170));   // blue
	}
	return FLinearColor(1.f, 0.f, 1.f);
}

FLinearColor FeatureBlockColour(simcore::Feature Value)
{
	using simcore::Feature;
	switch (Value)
	{
	case Feature::Hedge: return FLinearColor::FromSRGBColor(FColor(35, 70, 30));     // dark green
	case Feature::Wall: return FLinearColor::FromSRGBColor(FColor(200, 200, 195));   // light grey
	case Feature::Building: return FLinearColor::FromSRGBColor(FColor(180, 120, 90));
	case Feature::Hulk: return FLinearColor::FromSRGBColor(FColor(40, 40, 40));
	case Feature::BurningHulk: return FLinearColor::FromSRGBColor(FColor(230, 80, 15));
	// Map props (props.md 8).
	case Feature::Vehicle: return FLinearColor::FromSRGBColor(FColor(110, 28, 24));  // dark red
	case Feature::Shed: return FLinearColor::FromSRGBColor(FColor(115, 75, 42));     // brown
	case Feature::Pile: return FLinearColor::FromSRGBColor(FColor(185, 155, 110));   // tan
	case Feature::Bales: return FLinearColor::FromSRGBColor(FColor(225, 200, 95));   // straw yellow
	case Feature::Fence: return FLinearColor::FromSRGBColor(FColor(165, 140, 105));  // weathered timber
	case Feature::Ruin: return FLinearColor::FromSRGBColor(FColor(95, 88, 80));      // rubble (#295)
	case Feature::None: break;
	}
	return FLinearColor(1.f, 0.f, 1.f);
}

FLinearColor BuildingColour(std::string_view Kind)
{
	if (Kind == "house") return FLinearColor::FromSRGBColor(FColor(215, 190, 150)); // tan
	if (Kind == "shop") return FLinearColor::FromSRGBColor(FColor(160, 175, 195));  // blue-grey
	if (Kind == "church") return FLinearColor::FromSRGBColor(FColor(235, 230, 215)); // pale stone
	if (Kind == "barn") return FLinearColor::FromSRGBColor(FColor(130, 60, 45));    // barn red
	if (Kind == "shed") return FLinearColor::FromSRGBColor(FColor(120, 110, 95));   // weathered grey-brown
	return FLinearColor(1.f, 0.f, 1.f);
}

bool ParseHexColour(const FString& Hex, FLinearColor& Out)
{
	if (Hex.Len() != 7 || Hex[0] != TEXT('#'))
	{
		return false;
	}
	for (int32 I = 1; I < 7; ++I)
	{
		if (!FChar::IsHexDigit(Hex[I]))
		{
			return false;
		}
	}
	Out = FLinearColor::FromSRGBColor(FColor::FromHex(Hex));
	return true;
}
} // namespace ContentionMapMesh
