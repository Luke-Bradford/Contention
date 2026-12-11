#include "ContentionGroundMask.h"

namespace ContentionGroundMask
{
namespace
{
using simcore::Feature;
using simcore::TerrainClass;

// Presentation-only hash of a field's first cell, 0..127.
int32 CellHash7(int32 X, int32 Y)
{
	uint32 H = static_cast<uint32>(X) * 0x9E3779B1u ^ static_cast<uint32>(Y) * 0x85EBCA77u;
	H ^= H >> 15;
	H *= 0xC2B2AE3Du;
	H ^= H >> 13;
	return static_cast<int32>(H & 127u);
}

uint8 ToByte(float V01) { return static_cast<uint8>(FMath::Clamp(FMath::RoundToInt(V01 * 255.f), 0, 255)); }

// 1 on the source, falling linearly to 0 at ReachM (smoothstepped); D is in texels.
float Falloff(float DTexels, float TexelM, float ReachM)
{
	return 1.f - FMath::SmoothStep(0.f, 1.f, FMath::Clamp(DTexels * TexelM / ReachM, 0.f, 1.f));
}
} // namespace

TArray<float> ChamferDistance(int32 N, const TArray<uint8>& Source, float Cap)
{
	TArray<float> D;
	D.SetNumUninitialized(N * N);
	for (int32 K = 0; K < N * N; ++K)
	{
		D[K] = Source[K] ? 0.f : Cap;
	}
	constexpr float Diag = 1.4142f;
	for (int32 Y = 0; Y < N; ++Y) // forward pass
	{
		for (int32 X = 0; X < N; ++X)
		{
			float& V = D[Y * N + X];
			if (X > 0) V = FMath::Min(V, D[Y * N + X - 1] + 1.f);
			if (Y > 0)
			{
				V = FMath::Min(V, D[(Y - 1) * N + X] + 1.f);
				if (X > 0) V = FMath::Min(V, D[(Y - 1) * N + X - 1] + Diag);
				if (X + 1 < N) V = FMath::Min(V, D[(Y - 1) * N + X + 1] + Diag);
			}
		}
	}
	for (int32 Y = N - 1; Y >= 0; --Y) // backward pass
	{
		for (int32 X = N - 1; X >= 0; --X)
		{
			float& V = D[Y * N + X];
			if (X + 1 < N) V = FMath::Min(V, D[Y * N + X + 1] + 1.f);
			if (Y + 1 < N)
			{
				V = FMath::Min(V, D[(Y + 1) * N + X] + 1.f);
				if (X + 1 < N) V = FMath::Min(V, D[(Y + 1) * N + X + 1] + Diag);
				if (X > 0) V = FMath::Min(V, D[(Y + 1) * N + X - 1] + Diag);
			}
			V = FMath::Min(V, Cap);
		}
	}
	return D;
}

FMask Build(const simcore::GameplayGrid& Grid, const TArray<TArray<FVector2f>>& BuildingOutlines)
{
	FMask Out;
	const int32 W = static_cast<int32>(Grid.width());
	const int32 H = static_cast<int32>(Grid.height());
	if (W == 0 || W != H)
	{
		return Out; // square maps only (the map is 1 km square); no mask, the material falls back to the mesh paint
	}
	const int32 N = W * TexelsPerCell;
	const float CellM = static_cast<float>(simcore::kCellSizeM);
	Out.Size = N;
	Out.TexelM = CellM / TexelsPerCell;
	Out.Texels.Init(FColor(0, 0, 0, 0), N * N);
	auto CellOf = [&](int32 TX, int32 TY) { return FIntPoint(TX / TexelsPerCell, TY / TexelsPerCell); };

	// Fields: connected Field cells (hedges and walls run along their edges and count as part of them for the
	// component, not for the field's own ground). Rows run along the long side of the component's bounding box.
	TArray<int32> Component;
	Component.Init(-1, W * H);
	struct FField
	{
		int32 MinX, MinY, MaxX, MaxY;
	};
	TArray<FField> Fields;
	auto Terr = [&](int32 X, int32 Y) { return Grid.terrainAt(static_cast<uint32>(X), static_cast<uint32>(Y)); };
	auto Feat = [&](int32 X, int32 Y) { return Grid.featureAt(static_cast<uint32>(X), static_cast<uint32>(Y)); };
	for (int32 Y0 = 0; Y0 < H; ++Y0)
	{
		for (int32 X0 = 0; X0 < W; ++X0)
		{
			if (Component[Y0 * W + X0] >= 0 || Terr(X0, Y0) != TerrainClass::Field)
			{
				continue;
			}
			const int32 Id = Fields.Num();
			FField F{X0, Y0, X0, Y0};
			TArray<FIntPoint> Stack = {FIntPoint(X0, Y0)};
			Component[Y0 * W + X0] = Id;
			while (!Stack.IsEmpty())
			{
				const FIntPoint P = Stack.Pop();
				F.MinX = FMath::Min(F.MinX, P.X);
				F.MaxX = FMath::Max(F.MaxX, P.X);
				F.MinY = FMath::Min(F.MinY, P.Y);
				F.MaxY = FMath::Max(F.MaxY, P.Y);
				static const FIntPoint Dirs[4] = {FIntPoint(1, 0), FIntPoint(-1, 0), FIntPoint(0, 1), FIntPoint(0, -1)};
				for (const FIntPoint& D : Dirs)
				{
					const int32 NX = P.X + D.X, NY = P.Y + D.Y;
					if (NX >= 0 && NY >= 0 && NX < W && NY < H && Component[NY * W + NX] < 0
						&& Terr(NX, NY) == TerrainClass::Field)
					{
						Component[NY * W + NX] = Id;
						Stack.Add(FIntPoint(NX, NY));
					}
				}
			}
			Fields.Add(F);
		}
	}

	// Per-texel source sets.
	TArray<uint8> NotField, Traffic, Building, Hedge;
	NotField.Init(1, N * N);
	Traffic.Init(0, N * N);
	Building.Init(0, N * N);
	Hedge.Init(0, N * N);
	for (int32 TY = 0; TY < N; ++TY)
	{
		for (int32 TX = 0; TX < N; ++TX)
		{
			const FIntPoint C = CellOf(TX, TY);
			const int32 K = TY * N + TX;
			const TerrainClass T = Terr(C.X, C.Y);
			const Feature F = Feat(C.X, C.Y);
			const bool bHedgeLike = F == Feature::Hedge || F == Feature::Wall;
			if (T == TerrainClass::Field && !bHedgeLike && F != Feature::Building)
			{
				NotField[K] = 0;
			}
			if (T == TerrainClass::Road || T == TerrainClass::Track)
			{
				Traffic[K] = 1;
			}
			if (bHedgeLike)
			{
				Hedge[K] = 1;
			}
		}
	}
	for (const TArray<FVector2f>& Ring : BuildingOutlines)
	{
		if (Ring.Num() < 3)
		{
			continue;
		}
		FVector2f Lo = Ring[0], Hi = Ring[0];
		for (const FVector2f& P : Ring)
		{
			Lo = FVector2f(FMath::Min(Lo.X, P.X), FMath::Min(Lo.Y, P.Y));
			Hi = FVector2f(FMath::Max(Hi.X, P.X), FMath::Max(Hi.Y, P.Y));
		}
		const int32 X0 = FMath::Max(0, FMath::FloorToInt32(Lo.X / Out.TexelM));
		const int32 X1 = FMath::Min(N - 1, FMath::CeilToInt32(Hi.X / Out.TexelM));
		const int32 Y0 = FMath::Max(0, FMath::FloorToInt32(Lo.Y / Out.TexelM));
		const int32 Y1 = FMath::Min(N - 1, FMath::CeilToInt32(Hi.Y / Out.TexelM));
		for (int32 TY = Y0; TY <= Y1; ++TY)
		{
			for (int32 TX = X0; TX <= X1; ++TX)
			{
				const float PX = (TX + 0.5f) * Out.TexelM, PY = (TY + 0.5f) * Out.TexelM;
				bool bInside = false; // even-odd
				for (int32 A = 0, B = Ring.Num() - 1; A < Ring.Num(); B = A++)
				{
					const FVector2f& P = Ring[A];
					const FVector2f& Q = Ring[B];
					if ((P.Y > PY) != (Q.Y > PY) && PX < (Q.X - P.X) * (PY - P.Y) / (Q.Y - P.Y) + P.X)
					{
						bInside = !bInside;
					}
				}
				if (bInside)
				{
					Building[TY * N + TX] = 1;
				}
			}
		}
	}

	const float CapTexels = 12.f / Out.TexelM + 2.f;
	const TArray<float> DField = ChamferDistance(N, NotField, CapTexels);   // inside a field: texels from its edge
	const TArray<float> DTraffic = ChamferDistance(N, Traffic, CapTexels);
	const TArray<float> DBuilding = ChamferDistance(N, Building, CapTexels);
	const TArray<float> DHedge = ChamferDistance(N, Hedge, CapTexels);
	for (int32 TY = 0; TY < N; ++TY)
	{
		for (int32 TX = 0; TX < N; ++TX)
		{
			const int32 K = TY * N + TX;
			const FIntPoint C = CellOf(TX, TY);
			const float Wear = FMath::Max(Falloff(DTraffic[K], Out.TexelM, WearReachM),
				Falloff(DBuilding[K], Out.TexelM, BuildingWearReachM));
			uint8 G = 0;
			uint8 B = 0;
			if (!NotField[K] && Component[C.Y * W + C.X] >= 0)
			{
				const FField& F = Fields[Component[C.Y * W + C.X]];
				const bool bAlongX = (F.MaxX - F.MinX) >= (F.MaxY - F.MinY);
				G = static_cast<uint8>((bAlongX ? 128 : 0) + 1 + CellHash7(F.MinX, F.MinY) % 127); // never 0 on a field
				B = ToByte(FMath::Min(DField[K] * Out.TexelM, FieldEdgeMaxM) / FieldEdgeMaxM);
			}
			Out.Texels[K] = FColor(ToByte(Wear), G, B, ToByte(Falloff(DHedge[K], Out.TexelM, HedgeFootReachM)));
		}
	}
	return Out;
}
} // namespace ContentionGroundMask
