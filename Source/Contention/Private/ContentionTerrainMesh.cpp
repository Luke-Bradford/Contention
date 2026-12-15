#include "ContentionTerrainMesh.h"

#include "ContentionCoords.h"
#include "ContentionMapMesh.h"
#include "ContentionRelief.h"

namespace ContentionTerrain
{
namespace
{
using ContentionCoords::CmPerMetre;
using simcore::TerrainClass;
const float CellM = static_cast<float>(simcore::kCellSizeM);
using FWeights = TStaticArray<float, simcore::kTerrainClassCount>;

// Integer lattice hash to [0, 1]: presentation-only noise, a pure function of position (no state, no Rng).
float Lattice(int32 X, int32 Y, uint32 Seed)
{
	uint32 H = static_cast<uint32>(X) * 0x8DA6B343u ^ static_cast<uint32>(Y) * 0xD8163841u ^ Seed * 0xCB1AB31Fu;
	H ^= H >> 13;
	H *= 0x5BD1E995u;
	H ^= H >> 15;
	return static_cast<float>(H & 0xFFFFFFu) / static_cast<float>(0xFFFFFFu);
}

// Smooth value noise in [0, 1] with features about WavelengthM across.
float ValueNoise(float X, float Y, float WavelengthM, uint32 Seed)
{
	const float FX = X / WavelengthM;
	const float FY = Y / WavelengthM;
	const int32 IX = FMath::FloorToInt32(FX);
	const int32 IY = FMath::FloorToInt32(FY);
	const float U = FMath::SmoothStep(0.f, 1.f, FX - IX);
	const float V = FMath::SmoothStep(0.f, 1.f, FY - IY);
	const float A = FMath::Lerp(Lattice(IX, IY, Seed), Lattice(IX + 1, IY, Seed), U);
	const float B = FMath::Lerp(Lattice(IX, IY + 1, Seed), Lattice(IX + 1, IY + 1, Seed), U);
	return FMath::Lerp(A, B, V);
}

// Low rolling hills far outside the map (m): nothing inside the playable area uses this.
float FarHillsM(float X, float Y)
{
	return 22.f * ValueNoise(X, Y, 1400.f, 3u) + 8.f * ValueNoise(X, Y, 450.f, 4u);
}

FVector At(float XMetres, float YMetres, float HeightM)
{
	return ContentionCoords::ToWorld(XMetres, YMetres, HeightM * CmPerMetre + ContentionMapMesh::GroundLiftCm);
}

// Two triangles per grid quad with corners A (i, j), B (i + 1, j), C (i + 1, j + 1), D (i, j + 1) in sim order, split
// on A-C. With world Y = -sim y these orders face up.
void PushQuad(FChunk& Out, int32 A, int32 B, int32 C, int32 D)
{
	Out.Triangles.Append({A, B, C, A, C, D});
}

// Smooth vertex normals from the triangles (area-weighted face normals).
void AccumulateNormals(FChunk& Out)
{
	Out.Normals.Init(FVector::ZeroVector, Out.Vertices.Num());
	for (int32 T = 0; T + 2 < Out.Triangles.Num(); T += 3)
	{
		const int32 IA = Out.Triangles[T];
		const int32 IB = Out.Triangles[T + 1];
		const int32 IC = Out.Triangles[T + 2];
		const FVector Face = FVector::CrossProduct(Out.Vertices[IC] - Out.Vertices[IA], Out.Vertices[IB] - Out.Vertices[IA]);
		Out.Normals[IA] += Face;
		Out.Normals[IB] += Face;
		Out.Normals[IC] += Face;
	}
	for (FVector& N : Out.Normals)
	{
		N = N.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	}
}
} // namespace

void PushWeights(FChunk& Out, const FWeights& W, float FieldKind, const FVector4f& Layers)
{
	auto Get = [&](TerrainClass C) { return W[static_cast<int32>(C)]; };
	Out.Colours.Emplace(Get(TerrainClass::Field), Get(TerrainClass::Forest), Get(TerrainClass::Marsh),
		Get(TerrainClass::Urban));
	Out.Uv0.Emplace(Get(TerrainClass::Road), Get(TerrainClass::Track));
	Out.Uv1.Emplace(Get(TerrainClass::Water), FieldKind);
	Out.Uv2.Emplace(Layers.X, Layers.Y);
	Out.Uv3.Emplace(Layers.Z, Layers.W);
}

FWeights CornerWeights(const simcore::GameplayGrid& Grid, uint32 I, uint32 J)
{
	FWeights W;
	for (float& V : W)
	{
		V = 0.f;
	}
	int32 N = 0;
	for (int32 DY = -1; DY <= 0; ++DY)
	{
		for (int32 DX = -1; DX <= 0; ++DX)
		{
			const int64 X = static_cast<int64>(I) + DX;
			const int64 Y = static_cast<int64>(J) + DY;
			if (Grid.inBounds(X, Y))
			{
				W[static_cast<int32>(Grid.terrainAt(static_cast<uint32>(X), static_cast<uint32>(Y)))] += 1.f;
				++N;
			}
		}
	}
	if (N == 0)
	{
		W[static_cast<int32>(TerrainClass::Open)] = 1.f;
		return W;
	}
	for (float& V : W)
	{
		V /= static_cast<float>(N);
	}
	return W;
}

float UndulationM(float XMetres, float YMetres)
{
	return 0.34f * ValueNoise(XMetres, YMetres, 45.f, 1u) + 0.16f * ValueNoise(XMetres, YMetres, 13.f, 2u);
}

float UndulationMask(const FWeights& Weights)
{
	const float Hard = Weights[static_cast<int32>(TerrainClass::Road)] + Weights[static_cast<int32>(TerrainClass::Urban)]
		+ Weights[static_cast<int32>(TerrainClass::Water)];
	return Hard > 0.f ? 0.f : 1.f;
}

float CornerSurfaceM(const simcore::GameplayGrid& Grid, uint32 I, uint32 J)
{
	return ContentionMapMesh::CornerHeightM(Grid, I, J)
		+ UndulationM(I * CellM, J * CellM) * UndulationMask(CornerWeights(Grid, I, J));
}

namespace
{
// Height on the drawn triangles of a Width x Height cell grid, given each corner's height. Points off the grid clamp.
template <typename FCorner>
float OnTriangles(uint32 Width, uint32 Height, float XMetres, float YMetres, FCorner&& Corner, float SpacingM = CellM)
{
	if (Width == 0 || Height == 0)
	{
		return 0.f;
	}
	const float FX = FMath::Clamp(XMetres / SpacingM, 0.f, static_cast<float>(Width));
	const float FY = FMath::Clamp(YMetres / SpacingM, 0.f, static_cast<float>(Height));
	const uint32 I = FMath::Min(static_cast<uint32>(FX), Width - 1);
	const uint32 J = FMath::Min(static_cast<uint32>(FY), Height - 1);
	const float U = FX - I;
	const float V = FY - J;
	const float H00 = Corner(I, J);
	const float H11 = Corner(I + 1, J + 1);
	if (U >= V) // triangle A (I, J), B (I + 1, J), C (I + 1, J + 1)
	{
		const float H10 = Corner(I + 1, J);
		return H00 + U * (H10 - H00) + V * (H11 - H10);
	}
	const float H01 = Corner(I, J + 1); // triangle A, C, D (I, J + 1)
	return H00 + V * (H01 - H00) + U * (H11 - H01);
}
} // namespace

float SurfaceHeightM(const simcore::GameplayGrid& Grid, float XMetres, float YMetres)
{
	return OnTriangles(Grid.width(), Grid.height(), XMetres, YMetres,
		[&](uint32 I, uint32 J) { return CornerSurfaceM(Grid, I, J); });
}

FSurfaceHeights FSurfaceHeights::Build(const simcore::GameplayGrid& Grid, const ContentionRelief::FRelief* Relief, uint32 Steps)
{
	FSurfaceHeights Out;
	Out.Width = Grid.width();
	Out.Height = Grid.height();
	Out.Steps = FMath::Clamp<uint32>(Steps, 1u, 8u);
	if (Out.Width == 0)
	{
		return Out;
	}
	const uint32 CW = Out.Width + 1;
	TArray<float> Coarse; // the sim's corners with their undulation: the ground a relief moves away from
	Coarse.Reserve(CW * (Out.Height + 1));
	for (uint32 J = 0; J <= Out.Height; ++J)
	{
		for (uint32 I = 0; I <= Out.Width; ++I)
		{
			Coarse.Add(CornerSurfaceM(Grid, I, J));
		}
	}
	if (Out.Steps == 1 && !(Relief && Relief->IsValid()))
	{
		Out.Corners = MoveTemp(Coarse);
		return Out;
	}
	const uint32 FW = Out.Width * Out.Steps + 1;
	const uint32 FH = Out.Height * Out.Steps + 1;
	const float Step = Out.StepM();
	Out.Corners.Reserve(FW * FH);
	for (uint32 J = 0; J < FH; ++J)
	{
		for (uint32 I = 0; I < FW; ++I)
		{
			const float X = I * Step;
			const float Y = J * Step;
			float Ground;
			if (I % Out.Steps == 0 && J % Out.Steps == 0)
			{
				Ground = Coarse[(J / Out.Steps) * CW + I / Out.Steps]; // exactly the sim corner
			}
			else
			{
				Ground = OnTriangles(Out.Width, Out.Height, X, Y, [&](uint32 CI, uint32 CJ) { return Coarse[CJ * CW + CI]; });
			}
			if (Relief && Relief->IsValid())
			{
				float Target = 0.f;
				float Weight = 0.f;
				Relief->Sample(X, Y, Target, Weight);
				Ground = ContentionRelief::Blend(Ground, Target, Weight);
			}
			Out.Corners.Add(Ground);
		}
	}
	return Out;
}

float FSurfaceHeights::StepM() const
{
	return CellM / static_cast<float>(FMath::Max(Steps, 1u));
}

bool FSurfaceHeights::Fits(const simcore::GameplayGrid& Grid) const
{
	return Width == Grid.width() && Height == Grid.height() && Steps >= 1
		&& Corners.Num() == static_cast<int32>((Width * Steps + 1) * (Height * Steps + 1));
}

float FSurfaceHeights::At(float XMetres, float YMetres) const
{
	if (Steps < 1 || Corners.Num() != static_cast<int32>((Width * Steps + 1) * (Height * Steps + 1)))
	{
		return 0.f; // not built
	}
	const uint32 FW = Width * Steps + 1;
	return OnTriangles(Width * Steps, Height * Steps, XMetres, YMetres,
		[&](uint32 I, uint32 J) { return Corners[static_cast<int32>(J * FW + I)]; }, StepM());
}

TArray<FChunk> BuildChunks(const simcore::GameplayGrid& Grid, uint32 ChunkCells, const FPaint* Paint, const FSurfaceHeights* Fine)
{
	if (Paint && !Paint->Fits(Grid))
	{
		Paint = nullptr; // made for another grid: draw unpainted rather than read past its arrays
	}
	if (Fine && !Fine->Fits(Grid))
	{
		Fine = nullptr;
	}
	TArray<FChunk> Out;
	const uint32 W = Grid.width();
	const uint32 H = Grid.height();
	if (W == 0 || H == 0 || ChunkCells == 0)
	{
		return Out;
	}
	const uint32 S = Fine ? Fine->Steps : 1u; // vertices per cell edge
	const float StepM = CellM / static_cast<float>(S);
	// Every sim corner once: (W + 1) x (H + 1) heights and weights, shared by the chunks on either side of an edge.
	const uint32 CW = W + 1;
	TArray<float> Heights;
	TArray<FWeights> Weights;
	Heights.SetNumUninitialized(CW * (H + 1));
	Weights.SetNum(CW * (H + 1));
	for (uint32 J = 0; J <= H; ++J)
	{
		for (uint32 I = 0; I <= W; ++I)
		{
			const FWeights Wt = CornerWeights(Grid, I, J);
			Weights[J * CW + I] = Wt;
			Heights[J * CW + I] =
				ContentionMapMesh::CornerHeightM(Grid, I, J) + UndulationM(I * CellM, J * CellM) * UndulationMask(Wt);
		}
	}
	// The drawn surface at fine vertex (I, J): the caller's heights when given (relief, steps), else the sim corners.
	const int64 FW = static_cast<int64>(W) * S;
	const int64 FH = static_cast<int64>(H) * S;
	auto Height = [&](int64 I, int64 J) {
		I = FMath::Clamp<int64>(I, 0, FW);
		J = FMath::Clamp<int64>(J, 0, FH);
		return Fine ? Fine->Corners[J * (FW + 1) + I] : Heights[J * CW + I];
	};
	for (uint32 Y0 = 0; Y0 < H; Y0 += ChunkCells)
	{
		for (uint32 X0 = 0; X0 < W; X0 += ChunkCells)
		{
			const uint32 X1 = FMath::Min(X0 + ChunkCells, W);
			const uint32 Y1 = FMath::Min(Y0 + ChunkCells, H);
			const int32 RowVerts = static_cast<int32>((X1 - X0) * S + 1);
			FChunk& C = Out.AddDefaulted_GetRef();
			for (uint32 J = Y0 * S; J <= Y1 * S; ++J)
			{
				for (uint32 I = X0 * S; I <= X1 * S; ++I)
				{
					C.Vertices.Add(At(I * StepM, J * StepM, Height(I, J)));
					// Normal from the surrounding vertices, across chunk edges too, so shading has no seams.
					const float DX = (Height(int64(I) + 1, J) - Height(int64(I) - 1, J)) / (2.f * StepM);
					const float DY = (Height(I, int64(J) + 1) - Height(I, int64(J) - 1)) / (2.f * StepM);
					C.Normals.Add(FVector(-DX, DY, 1.f).GetSafeNormal()); // sim y north is world -Y
					// The sim cell this vertex is in and where in it (the far edge belongs to the last cell, at 1).
					const uint32 CI = FMath::Min(I / S, W - 1);
					const uint32 CJ = FMath::Min(J / S, H - 1);
					const float FU = static_cast<float>(I - CI * S) / static_cast<float>(S);
					const float FV = static_cast<float>(J - CJ * S) / static_cast<float>(S);
					const int32 K00 = static_cast<int32>(CJ * CW + CI);
					const int32 K10 = K00 + 1;
					const int32 K01 = K00 + static_cast<int32>(CW);
					const int32 K11 = K01 + 1;
					if (S == 1)
					{
						const int32 K = static_cast<int32>(J * CW + I);
						if (Paint)
						{
							PushWeights(C, Weights[K], Paint->FieldKind[K], Paint->Layers[K]);
						}
						else
						{
							PushWeights(C, Weights[K]);
						}
						continue;
					}
					FWeights Mixed;
					for (int32 K = 0; K < Mixed.Num(); ++K)
					{
						Mixed[K] = FMath::Lerp(FMath::Lerp(Weights[K00][K], Weights[K10][K], FU),
							FMath::Lerp(Weights[K01][K], Weights[K11][K], FU), FV);
					}
					float FieldKind = 0.f;
					FVector4f Layers = FVector4f::Zero();
					if (Paint)
					{
						const int32 Nearest = (FV >= 0.5f ? K01 : K00) + (FU >= 0.5f ? 1 : 0);
						FieldKind = Paint->FieldKind[Nearest]; // a kind is a label: the nearest corner's, never a blend
						const FVector4f Lo = FMath::Lerp(Paint->Layers[K00], Paint->Layers[K10], FU);
						const FVector4f Hi = FMath::Lerp(Paint->Layers[K01], Paint->Layers[K11], FU);
						Layers = FMath::Lerp(Lo, Hi, FV);
					}
					PushWeights(C, Mixed, FieldKind, Layers);
				}
			}
			for (uint32 J = 0; J < (Y1 - Y0) * S; ++J)
			{
				for (uint32 I = 0; I < (X1 - X0) * S; ++I)
				{
					const int32 A = static_cast<int32>(J) * RowVerts + static_cast<int32>(I);
					PushQuad(C, A, A + 1, A + 1 + RowVerts, A + RowVerts);
				}
			}
		}
	}
	return Out;
}

FChunk BuildSkirt(const simcore::GameplayGrid& Grid, const FPaint* Paint)
{
	FChunk Out;
	if (Paint && !Paint->Fits(Grid))
	{
		Paint = nullptr;
	}
	const uint32 W = Grid.width();
	const uint32 H = Grid.height();
	if (W == 0 || H == 0)
	{
		return Out;
	}
	// Distances out from an edge: fine near the map (where the camera usually is), coarse far out.
	TArray<float> Offsets = {2.f, 4.f, 8.f, 16.f, 32.f, 64.f, 128.f};
	for (float D = 250.f; D <= SkirtReachM; D += 250.f)
	{
		Offsets.Add(D);
	}
	// Lines along each axis: out past the low edge, every map corner, out past the high edge.
	auto Lines = [&](uint32 Cells) {
		TArray<float> L;
		for (int32 K = Offsets.Num() - 1; K >= 0; --K)
		{
			L.Add(-Offsets[K]);
		}
		for (uint32 I = 0; I <= Cells; ++I)
		{
			L.Add(I * CellM);
		}
		for (const float D : Offsets)
		{
			L.Add(Cells * CellM + D);
		}
		return L;
	};
	const TArray<float> Xs = Lines(W);
	const TArray<float> Ys = Lines(H);
	const float MapW = W * CellM;
	const float MapH = H * CellM;
	const int32 First = Offsets.Num(); // index of line 0 m
	const int32 LastX = First + static_cast<int32>(W); // index of line MapW
	const int32 LastY = First + static_cast<int32>(H);
	// Quad (I, J) spans lines I..I+1 and J..J+1; the ones inside the map are BuildChunks' job.
	auto QuadOutside = [&](int32 I, int32 J) {
		return I >= 0 && J >= 0 && I + 1 < Xs.Num() && J + 1 < Ys.Num()
			&& !(I >= First && I < LastX && J >= First && J < LastY);
	};
	TArray<int32> Index;
	Index.Init(INDEX_NONE, Xs.Num() * Ys.Num());
	for (int32 J = 0; J < Ys.Num(); ++J)
	{
		for (int32 I = 0; I < Xs.Num(); ++I)
		{
			if (!QuadOutside(I, J) && !QuadOutside(I - 1, J) && !QuadOutside(I, J - 1) && !QuadOutside(I - 1, J - 1))
			{
				continue; // only inside the map
			}
			Index[J * Xs.Num() + I] = Out.Vertices.Num();
			const float X = Xs[I];
			const float Y = Ys[J];
			// The nearest map corner: on the map edge this is the vertex itself, so the skirt meets the map exactly.
			const uint32 CI = static_cast<uint32>(FMath::Clamp(I - First, 0, static_cast<int32>(W)));
			const uint32 CJ = static_cast<uint32>(FMath::Clamp(J - First, 0, static_cast<int32>(H)));
			const float OutsideSq = FMath::Square(FMath::Max(0.f, FMath::Max(-X, X - MapW)))
				+ FMath::Square(FMath::Max(0.f, FMath::Max(-Y, Y - MapH)));
			const float Dist = FMath::Sqrt(OutsideSq); // metres outside the map, 0 on its edge
			FWeights Wt = CornerWeights(Grid, CI, CJ);
			const int32 PK = static_cast<int32>(CJ * (W + 1) + CI);
			float FieldKind = Paint ? Paint->FieldKind[PK] : 0.f;
			FVector4f Layers = Paint ? Paint->Layers[PK] : FVector4f::Zero();
			float Height;
			if (Dist <= 0.f)
			{
				Height = CornerSurfaceM(Grid, CI, CJ);
			}
			else
			{
				const float Hills = FMath::SmoothStep(150.f, 1500.f, Dist) * FarHillsM(X, Y);
				Height = ContentionMapMesh::CornerHeightM(Grid, CI, CJ) + UndulationM(X, Y) * UndulationMask(Wt) + Hills;
				// Roads and tracks run on out of the map; everything else becomes open country within ~40 m.
				const float Keep = 1.f - FMath::SmoothStep(0.f, 40.f, Dist);
				float Open = 1.f;
				for (int32 K = 0; K < Wt.Num(); ++K)
				{
					const TerrainClass Class = static_cast<TerrainClass>(K);
					if (Class == TerrainClass::Open)
					{
						continue;
					}
					if (Class != TerrainClass::Road && Class != TerrainClass::Track)
					{
						Wt[K] *= Keep;
					}
					Open -= Wt[K];
				}
				Wt[static_cast<int32>(TerrainClass::Open)] = FMath::Max(0.f, Open);
				Layers.X *= Keep; // gardens and paving belong to the built-up share, which fades out
				Layers.Y *= Keep;
			}
			Out.Vertices.Add(At(X, Y, Height));
			PushWeights(Out, Wt, FieldKind, Layers);
		}
	}
	const int32 Row = Xs.Num();
	for (int32 J = 0; J + 1 < Ys.Num(); ++J)
	{
		for (int32 I = 0; I + 1 < Xs.Num(); ++I)
		{
			if (QuadOutside(I, J))
			{
				const int32 A = J * Row + I;
				PushQuad(Out, Index[A], Index[A + 1], Index[A + 1 + Row], Index[A + Row]);
			}
		}
	}
	AccumulateNormals(Out);
	return Out;
}
} // namespace ContentionTerrain
