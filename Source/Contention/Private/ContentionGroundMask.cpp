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

// The same, with the distance in metres.
float FalloffM(float DMetres, float ReachM) { return 1.f - FMath::SmoothStep(0.f, 1.f, FMath::Clamp(DMetres / ReachM, 0.f, 1.f)); }

// Distance from P to the segment A-B.
float SegmentDistance(FVector2f P, FVector2f A, FVector2f B)
{
	const FVector2f AB = B - A;
	const float L2 = AB.SizeSquared();
	const float T = L2 > 1e-6f ? FMath::Clamp(FVector2f::DotProduct(P - A, AB) / L2, 0.f, 1.f) : 0.f;
	return FVector2f::Distance(P, A + AB * T);
}

// Presentation-only lattice noise in [0, 1], smoothed: the broad wet and dry patches of the moisture map.
float Lattice(int32 X, int32 Y, uint32 Seed)
{
	uint32 H = static_cast<uint32>(X) * 0x8DA6B343u ^ static_cast<uint32>(Y) * 0xD8163841u ^ Seed * 0xCB1AB31Fu;
	H ^= H >> 13;
	H *= 0x5BD1E995u;
	H ^= H >> 15;
	return static_cast<float>(H & 0xFFFFFFu) / static_cast<float>(0xFFFFFFu);
}
float SmoothNoise(float X, float Y, uint32 Seed)
{
	const int32 X0 = FMath::FloorToInt32(X), Y0 = FMath::FloorToInt32(Y);
	const float U = FMath::SmoothStep(0.f, 1.f, X - X0), V = FMath::SmoothStep(0.f, 1.f, Y - Y0);
	return FMath::Lerp(FMath::Lerp(Lattice(X0, Y0, Seed), Lattice(X0 + 1, Y0, Seed), U),
		FMath::Lerp(Lattice(X0, Y0 + 1, Seed), Lattice(X0 + 1, Y0 + 1, Seed), U), V);
}

uint8 EncodeSigned(float DMetres)
{
	return ToByte(0.5f + 0.5f * FMath::Clamp(DMetres / DetailReachM, -1.f, 1.f));
}
} // namespace

bool PointInRing(const TArray<FVector2f>& Ring, FVector2f P)
{
	bool bInside = false; // even-odd
	for (int32 A = 0, B = Ring.Num() - 1; A < Ring.Num(); B = A++)
	{
		const FVector2f& Pa = Ring[A];
		const FVector2f& Pb = Ring[B];
		if ((Pa.Y > P.Y) != (Pb.Y > P.Y) && P.X < (Pb.X - Pa.X) * (P.Y - Pa.Y) / (Pb.Y - Pa.Y) + Pa.X)
		{
			bInside = !bInside;
		}
	}
	return bInside;
}

TArray<float> LineDistance(int32 N, float TexelM, const TArray<FPolyline>& Lines, float ReachM)
{
	TArray<float> D;
	D.Init(ReachM, N * N);
	for (const FPolyline& L : Lines)
	{
		const float Pad = ReachM + L.HalfWidthM + TexelM;
		for (int32 I = 0; I + 1 < L.Pts.Num(); ++I)
		{
			const FVector2f A = L.Pts[I], B = L.Pts[I + 1];
			const int32 X0 = FMath::Max(0, FMath::FloorToInt32((FMath::Min(A.X, B.X) - Pad) / TexelM));
			const int32 X1 = FMath::Min(N - 1, FMath::CeilToInt32((FMath::Max(A.X, B.X) + Pad) / TexelM));
			const int32 Y0 = FMath::Max(0, FMath::FloorToInt32((FMath::Min(A.Y, B.Y) - Pad) / TexelM));
			const int32 Y1 = FMath::Min(N - 1, FMath::CeilToInt32((FMath::Max(A.Y, B.Y) + Pad) / TexelM));
			for (int32 TY = Y0; TY <= Y1; ++TY)
			{
				for (int32 TX = X0; TX <= X1; ++TX)
				{
					const FVector2f P((TX + 0.5f) * TexelM, (TY + 0.5f) * TexelM);
					float& V = D[TY * N + TX];
					V = FMath::Min(V, SegmentDistance(P, A, B) - L.HalfWidthM);
				}
			}
		}
	}
	return D;
}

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

FMask Build(const simcore::GameplayGrid& Grid, const TArray<TArray<FVector2f>>& BuildingOutlines,
	const FVectorLayers* Vectors)
{
	const bool bVec = Vectors && !Vectors->IsEmpty();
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
				if (PointInRing(Ring, FVector2f((TX + 0.5f) * Out.TexelM, (TY + 0.5f) * Out.TexelM)))
				{
					Building[TY * N + TX] = 1;
				}
			}
		}
	}

	// Vector pass (#883): the same sets from the map's own shapes, exact to a texel instead of to a 2 m cell.
	TArray<float> DRoad, DTrack, DHedgeLine, DDesire, DRut;
	TArray<int32> FieldOf; // texel -> index into Vectors->FieldPolys, -1 off fields
	struct FFieldInfo
	{
		bool bAlongX;
		int32 Hash; // 0..126
	};
	TArray<FFieldInfo> FieldInfo;
	TArray<float> Mud; // 0..1 spill round track ends
	if (bVec)
	{
		DRoad = LineDistance(N, Out.TexelM, Vectors->Roads, DetailReachM);
		DTrack = LineDistance(N, Out.TexelM, Vectors->Tracks, DetailReachM);
		DHedgeLine = LineDistance(N, Out.TexelM, Vectors->Hedges, HedgeFootReachM + 0.5f);
		DDesire = LineDistance(N, Out.TexelM, Vectors->Desire, 2.f);
		TArray<FPolyline> Ruts;
		for (const FGate& G : Vectors->Gates)
		{
			const FVector2f Perp(-G.In.Y, G.In.X);
			for (const float Side : {-1.f, 1.f})
			{
				FPolyline R;
				R.HalfWidthM = RutHalfWidthM;
				R.Pts = {G.At - G.In * RutLengthOutM + Perp * (Side * RutOffsetM),
					G.At + G.In * RutLengthInM + Perp * (Side * RutOffsetM)};
				Ruts.Add(R);
			}
		}
		DRut = LineDistance(N, Out.TexelM, Ruts, 0.5f);
		Mud.Init(0.f, N * N);
		for (const FVector2f& P : Vectors->Mud)
		{
			const int32 X0 = FMath::Max(0, FMath::FloorToInt32((P.X - MudRadiusM) / Out.TexelM));
			const int32 X1 = FMath::Min(N - 1, FMath::CeilToInt32((P.X + MudRadiusM) / Out.TexelM));
			const int32 Y0 = FMath::Max(0, FMath::FloorToInt32((P.Y - MudRadiusM) / Out.TexelM));
			const int32 Y1 = FMath::Min(N - 1, FMath::CeilToInt32((P.Y + MudRadiusM) / Out.TexelM));
			for (int32 TY = Y0; TY <= Y1; ++TY)
			{
				for (int32 TX = X0; TX <= X1; ++TX)
				{
					const float D = FVector2f::Distance(P, FVector2f((TX + 0.5f) * Out.TexelM, (TY + 0.5f) * Out.TexelM));
					Mud[TY * N + TX] = FMath::Max(Mud[TY * N + TX], FalloffM(D, MudRadiusM));
				}
			}
		}
		FieldOf.Init(-1, N * N);
		for (int32 Index = 0; Index < Vectors->FieldPolys.Num(); ++Index)
		{
			const TArray<FVector2f>& Ring = Vectors->FieldPolys[Index];
			if (Ring.Num() < 3)
			{
				FieldInfo.Add({true, 0});
				continue;
			}
			FVector2f Lo = Ring[0], Hi = Ring[0];
			for (const FVector2f& P : Ring)
			{
				Lo = FVector2f(FMath::Min(Lo.X, P.X), FMath::Min(Lo.Y, P.Y));
				Hi = FVector2f(FMath::Max(Hi.X, P.X), FMath::Max(Hi.Y, P.Y));
			}
			FieldInfo.Add({(Hi.X - Lo.X) >= (Hi.Y - Lo.Y),
				CellHash7(FMath::FloorToInt32(Lo.X / CellM), FMath::FloorToInt32(Lo.Y / CellM)) % 127});
			for (int32 TY = FMath::Max(0, FMath::FloorToInt32(Lo.Y / Out.TexelM));
				 TY <= FMath::Min(N - 1, FMath::CeilToInt32(Hi.Y / Out.TexelM)); ++TY)
			{
				for (int32 TX = FMath::Max(0, FMath::FloorToInt32(Lo.X / Out.TexelM));
					 TX <= FMath::Min(N - 1, FMath::CeilToInt32(Hi.X / Out.TexelM)); ++TX)
				{
					if (PointInRing(Ring, FVector2f((TX + 0.5f) * Out.TexelM, (TY + 0.5f) * Out.TexelM)))
					{
						FieldOf[TY * N + TX] = Index;
					}
				}
			}
		}
		// A field texel is inside its polygon and not under a building, a track, the road or a hedge or wall cell.
		for (int32 TY = 0; TY < N; ++TY)
		{
			for (int32 TX = 0; TX < N; ++TX)
			{
				const int32 K = TY * N + TX;
				NotField[K] = (FieldOf[K] >= 0 && !Building[K] && !Hedge[K] && DRoad[K] > 0.f && DTrack[K] > 0.f) ? 0 : 1;
			}
		}
	}

	const float CapTexels = 12.f / Out.TexelM + 2.f;
	const TArray<float> DField = ChamferDistance(N, NotField, CapTexels);   // inside a field: texels from its edge
	const TArray<float> DTraffic = bVec ? TArray<float>() : ChamferDistance(N, Traffic, CapTexels);
	const TArray<float> DBuilding = ChamferDistance(N, Building, CapTexels);
	const TArray<float> DHedge = bVec ? TArray<float>() : ChamferDistance(N, Hedge, CapTexels);
	if (bVec)
	{
		Out.Detail.Init(FColor(0, 0, 0, 0), N * N);
	}
	for (int32 TY = 0; TY < N; ++TY)
	{
		for (int32 TX = 0; TX < N; ++TX)
		{
			const int32 K = TY * N + TX;
			const FIntPoint C = CellOf(TX, TY);
			float Wear;
			float HedgeFoot;
			if (bVec)
			{
				const float Traffic_m = FMath::Max(0.f, FMath::Min(DRoad[K], DTrack[K]));
				Wear = FMath::Max(FalloffM(Traffic_m, WearReachM), Falloff(DBuilding[K], Out.TexelM, BuildingWearReachM));
				Wear = FMath::Max(Wear, FalloffM(FMath::Max(0.f, DDesire[K]), DesireReachM) * 0.85f);
				Wear = FMath::Max(Wear, Mud[K] * 0.9f);
				HedgeFoot = FalloffM(FMath::Max(0.f, DHedgeLine[K]), HedgeFootReachM);
			}
			else
			{
				Wear = FMath::Max(Falloff(DTraffic[K], Out.TexelM, WearReachM),
					Falloff(DBuilding[K], Out.TexelM, BuildingWearReachM));
				HedgeFoot = Falloff(DHedge[K], Out.TexelM, HedgeFootReachM);
			}
			uint8 G = 0;
			uint8 B = 0;
			if (bVec)
			{
				if (!NotField[K] && FieldOf[K] >= 0)
				{
					const FFieldInfo& F = FieldInfo[FieldOf[K]];
					G = static_cast<uint8>((F.bAlongX ? 128 : 0) + 1 + F.Hash);
					B = ToByte(FMath::Min(DField[K] * Out.TexelM, FieldEdgeMaxM) / FieldEdgeMaxM);
				}
			}
			else if (!NotField[K] && Component[C.Y * W + C.X] >= 0)
			{
				const FField& F = Fields[Component[C.Y * W + C.X]];
				const bool bAlongX = (F.MaxX - F.MinX) >= (F.MaxY - F.MinY);
				G = static_cast<uint8>((bAlongX ? 128 : 0) + 1 + CellHash7(F.MinX, F.MinY) % 127); // never 0 on a field
				B = ToByte(FMath::Min(DField[K] * Out.TexelM, FieldEdgeMaxM) / FieldEdgeMaxM);
			}
			Out.Texels[K] = FColor(ToByte(Wear), G, B, ToByte(HedgeFoot));
			if (bVec)
			{
				// Mown lawn: a threshold of the paint's bilinear lawn share.
				uint8 Lawn = 0;
				if (Vectors->LawnCorners.Num() == (W + 1) * (H + 1))
				{
					const float U = FMath::Clamp((TX + 0.5f) * Out.TexelM / CellM, 0.f, W - 0.001f);
					const float V = FMath::Clamp((TY + 0.5f) * Out.TexelM / CellM, 0.f, H - 0.001f);
					const int32 I0 = FMath::FloorToInt32(U), J0 = FMath::FloorToInt32(V);
					const float FU = U - I0, FV = V - J0;
					auto Corner = [&](int32 I, int32 J) { return Vectors->LawnCorners[J * (W + 1) + I]; };
					const float Share = FMath::Lerp(FMath::Lerp(Corner(I0, J0), Corner(I0 + 1, J0), FU),
						FMath::Lerp(Corner(I0, J0 + 1), Corner(I0 + 1, J0 + 1), FU), FV);
					Lawn = ToByte(FMath::SmoothStep(0.4f, 0.6f, Share));
				}
				const float RutD = FMath::Max(0.f, DRut[K]);
				Out.Detail[K] = FColor(EncodeSigned(DRoad[K]), EncodeSigned(DTrack[K]), Lawn,
					ToByte(1.f - FMath::Clamp(RutD / 0.18f, 0.f, 1.f)));
			}
		}
	}
	if (bVec)
	{
		// Moisture: a rise is dry, a hollow wet (the height against its MoistureHollowM neighbourhood), and the ground
		// near water or marsh is wet.
		const int32 M = FMath::CeilToInt32(static_cast<float>(W) * CellM / MoistureTexelM);
		Out.MoistureSize = M;
		TArray<float> Height;
		TArray<uint8> Wet;
		Height.SetNumUninitialized(M * M);
		Wet.Init(0, M * M);
		for (int32 Y = 0; Y < M; ++Y)
		{
			for (int32 X = 0; X < M; ++X)
			{
				const int32 CX = FMath::Min(W - 1, FMath::FloorToInt32((X + 0.5f) * MoistureTexelM / CellM));
				const int32 CY = FMath::Min(H - 1, FMath::FloorToInt32((Y + 0.5f) * MoistureTexelM / CellM));
				Height[Y * M + X] = static_cast<float>(Grid.heightAt(CX, CY));
				const TerrainClass T = Terr(CX, CY);
				Wet[Y * M + X] = (T == TerrainClass::Water || T == TerrainClass::Marsh) ? 1 : 0;
			}
		}
		TArray<double> Integral; // (M+1)^2 summed-area table of Height
		Integral.Init(0.0, (M + 1) * (M + 1));
		for (int32 Y = 0; Y < M; ++Y)
		{
			for (int32 X = 0; X < M; ++X)
			{
				Integral[(Y + 1) * (M + 1) + X + 1] = Height[Y * M + X] + Integral[Y * (M + 1) + X + 1]
					+ Integral[(Y + 1) * (M + 1) + X] - Integral[Y * (M + 1) + X];
			}
		}
		const int32 R = FMath::Max(1, FMath::RoundToInt32(MoistureHollowM / MoistureTexelM));
		const float WaterCap = MoistureWaterReachM / MoistureTexelM + 2.f;
		const TArray<float> DWater = ChamferDistance(M, Wet, WaterCap);
		Out.Moisture.Init(FColor(0, 0, 0, 255), M * M);
		for (int32 Y = 0; Y < M; ++Y)
		{
			for (int32 X = 0; X < M; ++X)
			{
				const int32 X0 = FMath::Max(0, X - R), X1 = FMath::Min(M, X + R + 1);
				const int32 Y0 = FMath::Max(0, Y - R), Y1 = FMath::Min(M, Y + R + 1);
				const double Sum = Integral[Y1 * (M + 1) + X1] - Integral[Y0 * (M + 1) + X1] - Integral[Y1 * (M + 1) + X0]
					+ Integral[Y0 * (M + 1) + X0];
				const float Mean = static_cast<float>(Sum / ((X1 - X0) * (Y1 - Y0)));
				const float Rise = FMath::Clamp((Height[Y * M + X] - Mean) / 3.f, -1.f, 1.f); // 3 m above its surroundings
				const float Near = 1.f - FMath::Clamp(DWater[Y * M + X] * MoistureTexelM / MoistureWaterReachM, 0.f, 1.f);
				// Broad patches of wetter and drier ground at 60 m and 25 m (a flat map has few real hollows).
				const float Patchy = 0.65f * SmoothNoise(X * MoistureTexelM / 60.f, Y * MoistureTexelM / 60.f, 3u)
					+ 0.35f * SmoothNoise(X * MoistureTexelM / 25.f, Y * MoistureTexelM / 25.f, 7u) - 0.5f;
				Out.Moisture[Y * M + X].R =
					ToByte(FMath::Clamp(0.5f - 0.4f * Rise + 0.45f * Near * Near + MoisturePatchGain * Patchy, 0.f, 1.f));
			}
		}
	}
	return Out;
}
} // namespace ContentionGroundMask
