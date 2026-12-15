#include "ContentionGroundDamage.h"

#include "ContentionCoords.h"
#include "ContentionMapMesh.h"

namespace ContentionGroundDamage
{
namespace
{
using ContentionCoords::CmPerMetre;
const float CellM = static_cast<float>(simcore::kCellSizeM);
using FWeights = TStaticArray<float, simcore::kTerrainClassCount>;

int32 TileOfCell(int32 Cell)
{
	return FMath::FloorToInt32(static_cast<float>(Cell) / static_cast<float>(TileCells));
}
} // namespace

void FOffsets::Reset(uint32 InWidth, uint32 InHeight)
{
	W = InWidth;
	H = InHeight;
	NonZero = 0;
	Cm.Init(0, static_cast<int32>(W * H));
}

int32 FOffsets::Get(int32 X, int32 Y) const
{
	if (X < 0 || Y < 0 || X >= static_cast<int32>(W) || Y >= static_cast<int32>(H))
	{
		return 0;
	}
	return Cm[Y * static_cast<int32>(W) + X];
}

bool FOffsets::Set(int32 X, int32 Y, int32 Value)
{
	if (X < 0 || Y < 0 || X >= static_cast<int32>(W) || Y >= static_cast<int32>(H))
	{
		return false;
	}
	int16& Slot = Cm[Y * static_cast<int32>(W) + X];
	const int16 New = static_cast<int16>(FMath::Clamp(Value, -32000, 32000));
	if (Slot == New)
	{
		return false;
	}
	NonZero += (New != 0) - (Slot != 0);
	Slot = New;
	return true;
}

float FOffsets::OffsetM(float XMetres, float YMetres) const
{
	if (NonZero == 0)
	{
		return 0.f; // the common case: no crater anywhere, every soldier asks every frame
	}
	// Cell centres sit half a cell in from the cell edges.
	const float U = XMetres / CellM - 0.5f;
	const float V = YMetres / CellM - 0.5f;
	const int32 I = FMath::FloorToInt32(U);
	const int32 J = FMath::FloorToInt32(V);
	const float FU = FMath::SmoothStep(0.f, 1.f, U - static_cast<float>(I));
	const float FV = FMath::SmoothStep(0.f, 1.f, V - static_cast<float>(J));
	const float Low = FMath::Lerp(static_cast<float>(Get(I, J)), static_cast<float>(Get(I + 1, J)), FU);
	const float High = FMath::Lerp(static_cast<float>(Get(I, J + 1)), static_cast<float>(Get(I + 1, J + 1)), FU);
	return FMath::Lerp(Low, High, FV) * 0.01f;
}

bool FOffsets::TileActive(int32 TileX, int32 TileY) const
{
	if (NonZero == 0)
	{
		return false;
	}
	const int32 X0 = TileX * TileCells - 1;
	const int32 Y0 = TileY * TileCells - 1;
	for (int32 Y = Y0; Y <= Y0 + TileCells + 1; ++Y)
	{
		for (int32 X = X0; X <= X0 + TileCells + 1; ++X)
		{
			if (Get(X, Y) != 0)
			{
				return true;
			}
		}
	}
	return false;
}

void FTileQueue::AddTile(int32 TileX, int32 TileY, int32 TilesX)
{
	const int32 Key = TileY * TilesX + TileX;
	bool bAlready = false;
	Queued.Add(Key, &bAlready);
	if (!bAlready)
	{
		Order.Add(Key);
	}
}

void FTileQueue::AddCell(const FOffsets& Field, int32 X, int32 Y)
{
	const int32 TX0 = FMath::Max(0, TileOfCell(X - 1));
	const int32 TX1 = FMath::Min(Field.TilesX() - 1, TileOfCell(X + 1));
	const int32 TY0 = FMath::Max(0, TileOfCell(Y - 1));
	const int32 TY1 = FMath::Min(Field.TilesY() - 1, TileOfCell(Y + 1));
	for (int32 TY = TY0; TY <= TY1; ++TY)
	{
		for (int32 TX = TX0; TX <= TX1; ++TX)
		{
			AddTile(TX, TY, Field.TilesX());
		}
	}
}

void FTileQueue::Pop(int32 Max, int32 TilesX, TArray<FIntPoint>& Out)
{
	const int32 N = FMath::Min(Max, Order.Num());
	for (int32 K = 0; K < N; ++K)
	{
		const int32 Key = Order[K];
		Queued.Remove(Key);
		Out.Emplace(Key % TilesX, Key / TilesX);
	}
	Order.RemoveAt(0, N, EAllowShrinking::No);
}

ContentionTerrain::FChunk BuildTile(const simcore::GameplayGrid& Grid, const ContentionTerrain::FSurfaceHeights& Surface,
	const ContentionTerrain::FPaint* Paint, const FOffsets& Field, int32 TileX, int32 TileY, int32 Steps)
{
	ContentionTerrain::FChunk Out;
	const int32 W = static_cast<int32>(Grid.width());
	const int32 H = static_cast<int32>(Grid.height());
	const int32 X0 = TileX * TileCells;
	const int32 Y0 = TileY * TileCells;
	if (Steps < 1 || TileX < 0 || TileY < 0 || X0 >= W || Y0 >= H)
	{
		return Out;
	}
	if (Paint && !Paint->Fits(Grid))
	{
		Paint = nullptr;
	}
	const int32 CellsX = FMath::Min(TileCells, W - X0);
	const int32 CellsY = FMath::Min(TileCells, H - Y0);
	const int32 NX = CellsX * Steps + 1;
	const int32 NY = CellsY * Steps + 1;
	const float StepM = CellM / static_cast<float>(Steps);
	// The (CellsX + 1) x (CellsY + 1) coarse corners the fine vertices blend between.
	const int32 CW = CellsX + 1;
	TArray<FWeights> Weights;
	Weights.SetNum(CW * (CellsY + 1));
	for (int32 J = 0; J <= CellsY; ++J)
	{
		for (int32 I = 0; I <= CellsX; ++I)
		{
			Weights[J * CW + I] = ContentionTerrain::CornerWeights(Grid, static_cast<uint32>(X0 + I), static_cast<uint32>(Y0 + J));
		}
	}
	auto HeightAt = [&](float XM, float YM) { return Surface.At(XM, YM) + Field.OffsetM(XM, YM); };
	const int32 Count = NX * NY;
	Out.Vertices.Reserve(Count);
	Out.Normals.Reserve(Count);
	Out.Colours.Reserve(Count);
	Out.Uv0.Reserve(Count);
	Out.Uv1.Reserve(Count);
	Out.Uv2.Reserve(Count);
	Out.Uv3.Reserve(Count);
	for (int32 J = 0; J < NY; ++J)
	{
		for (int32 I = 0; I < NX; ++I)
		{
			const float XM = static_cast<float>(X0) * CellM + static_cast<float>(I) * StepM;
			const float YM = static_cast<float>(Y0) * CellM + static_cast<float>(J) * StepM;
			Out.Vertices.Add(ContentionCoords::ToWorld(XM, YM, HeightAt(XM, YM) * CmPerMetre + ContentionMapMesh::GroundLiftCm));
			// Slope from the neighbours a step away, across the tile edge too, so shading has no seam.
			const float DX = (HeightAt(XM + StepM, YM) - HeightAt(XM - StepM, YM)) / (2.f * StepM);
			const float DY = (HeightAt(XM, YM + StepM) - HeightAt(XM, YM - StepM)) / (2.f * StepM);
			Out.Normals.Add(FVector(-DX, DY, 1.f).GetSafeNormal()); // sim y north is world -Y
			// The coarse cell this vertex is in, and where in it.
			const int32 CI = FMath::Min(I / Steps, CellsX - 1);
			const int32 CJ = FMath::Min(J / Steps, CellsY - 1);
			const float FU = static_cast<float>(I - CI * Steps) / static_cast<float>(Steps);
			const float FV = static_cast<float>(J - CJ * Steps) / static_cast<float>(Steps);
			const int32 K00 = CJ * CW + CI;
			const int32 K10 = K00 + 1;
			const int32 K01 = K00 + CW;
			const int32 K11 = K01 + 1;
			FWeights Mixed;
			for (int32 C = 0; C < Mixed.Num(); ++C)
			{
				Mixed[C] = FMath::Lerp(FMath::Lerp(Weights[K00][C], Weights[K10][C], FU), FMath::Lerp(Weights[K01][C], Weights[K11][C], FU), FV);
			}
			float FieldKind = 0.f;
			FVector4f Layers = FVector4f::Zero();
			if (Paint)
			{
				const int32 PW = W + 1;
				auto P = [&](int32 DI, int32 DJ) { return (Y0 + CJ + DJ) * PW + X0 + CI + DI; };
				FieldKind = Paint->FieldKind[P(FU >= 0.5f, FV >= 0.5f)]; // a kind is a label: the nearest corner's, never a blend
				const FVector4f Lo = FMath::Lerp(Paint->Layers[P(0, 0)], Paint->Layers[P(1, 0)], FU);
				const FVector4f Hi = FMath::Lerp(Paint->Layers[P(0, 1)], Paint->Layers[P(1, 1)], FU);
				Layers = FMath::Lerp(Lo, Hi, FV);
			}
			ContentionTerrain::PushWeights(Out, Mixed, FieldKind, Layers);
		}
	}
	Out.Triangles.Reserve((NX - 1) * (NY - 1) * 6);
	for (int32 J = 0; J + 1 < NY; ++J)
	{
		for (int32 I = 0; I + 1 < NX; ++I)
		{
			const int32 A = J * NX + I;
			Out.Triangles.Append({A, A + 1, A + 1 + NX, A, A + 1 + NX, A + NX}); // diagonal A-C, as the coarse mesh
		}
	}
	return Out;
}

TArray<int32> TrianglesWithHoles(const TArray<int32>& Triangles, int32 X0, int32 Y0, int32 CellsX, int32 CellsY,
	TFunctionRef<bool(int32, int32)> IsActive, int32 Steps)
{
	Steps = FMath::Max(Steps, 1);
	TArray<int32> Out;
	Out.Reserve(Triangles.Num());
	for (int32 J = 0; J < CellsY; ++J)
	{
		for (int32 I = 0; I < CellsX; ++I)
		{
			if (IsActive(TileOfCell(X0 + I / Steps), TileOfCell(Y0 + J / Steps)))
			{
				continue;
			}
			const int32 First = (J * CellsX + I) * 6;
			if (First + 6 <= Triangles.Num())
			{
				Out.Append(&Triangles[First], 6);
			}
		}
	}
	return Out;
}
} // namespace ContentionGroundDamage
