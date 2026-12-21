#include "ContentionAlloy.h"
#include "ContentionCoords.h"
#include "ContentionGroundDamage.h"
#include "Engine/Texture2D.h"
#include "TextureResource.h"

namespace ContentionAlloy
{

bool FLandform::Load(TArray<uint8>&& Raw, FString& Error)
{
	Nodes.Reset();
	TileList.Reset();
	TileSet.Reset();
	NonZero = FBox2f(ForceInit);
	NonZeroCount = 0;
	if (Raw.Num() != FileBytes)
	{
		Error = FString::Printf(TEXT("%d bytes, expected %d (%d x %d nodes of %d)"), Raw.Num(), FileBytes, NodesX, NodesY, BytesPerNode);
		return false;
	}
	Nodes = MoveTemp(Raw);
	for (int32 J = 0; J < NodesY; ++J)
	{
		for (int32 I = 0; I < NodesX; ++I)
		{
			if (NodeMm(I, J) != 0)
			{
				++NonZeroCount;
				NonZero += FVector2f(static_cast<float>(WestM) + static_cast<float>(I) / Rate, static_cast<float>(SouthM) + static_cast<float>(J) / Rate);
			}
		}
	}
	TilesTouched(*this, ContentionGroundDamage::TileCells, static_cast<float>(simcore::kCellSizeM), TileList);
	for (const FIntPoint& T : TileList)
	{
		TileSet.Add(T);
	}
	return true;
}

uint8 FLandform::NodeByte(int32 I, int32 J, int32 Channel) const
{
	if (!IsValid() || I < 0 || J < 0 || I >= NodesX || J >= NodesY || Channel < 0 || Channel >= BytesPerNode)
	{
		return Channel == 0 ? 128 : 0;
	}
	return Nodes[(J * NodesX + I) * BytesPerNode + Channel];
}

int32 FLandform::NodeMm(int32 I, int32 J) const
{
	return static_cast<int32>(NodeByte(I, J, 0)) - 128;
}

float FLandform::OffsetM(float XMetres, float YMetres) const
{
	// Lattice coordinates from the south-west node; off the lattice (and its last row and column, whose far neighbours are 0) is 0.
	const float GX = (XMetres - static_cast<float>(WestM)) * Rate;
	const float GY = (YMetres - static_cast<float>(SouthM)) * Rate;
	if (!IsValid() || !(GX >= 0.f && GY >= 0.f && GX <= static_cast<float>(NodesX - 1) && GY <= static_cast<float>(NodesY - 1)))
	{
		return 0.f;
	}
	const int32 I = FMath::FloorToInt32(GX);
	const int32 J = FMath::FloorToInt32(GY);
	const float U = GX - static_cast<float>(I);
	const float V = GY - static_cast<float>(J);
	// alloy_grade.Grade.height: the triangle (i, j), (i + 1, j + 1) and the far corner on the side of the diagonal the point is on.
	const float Far = static_cast<float>(U > V ? NodeMm(I + 1, J) : NodeMm(I, J + 1));
	const float Mm = (1.f - FMath::Max(U, V)) * static_cast<float>(NodeMm(I, J)) + FMath::Min(U, V) * static_cast<float>(NodeMm(I + 1, J + 1))
		+ FMath::Abs(U - V) * Far;
	return Mm * 0.001f;
}

void TilesTouched(const FLandform& Landform, int32 TileCells, float CellM, TArray<FIntPoint>& Out)
{
	Out.Reset();
	if (!Landform.IsValid() || TileCells <= 0 || CellM <= 0.f)
	{
		return;
	}
	const float TileM = static_cast<float>(TileCells) * CellM;
	TSet<FIntPoint> Seen;
	for (int32 J = 0; J < NodesY; ++J)
	{
		for (int32 I = 0; I < NodesX; ++I)
		{
			if (Landform.NodeMm(I, J) == 0)
			{
				continue;
			}
			// Every tile whose closed square holds the node: on a tile edge, both tiles; on a corner, all four.
			const double X = static_cast<double>(WestM) + static_cast<double>(I) / Rate;
			const double Y = static_cast<double>(SouthM) + static_cast<double>(J) / Rate;
			const int32 TX = FMath::FloorToInt32(X / TileM);
			const int32 TY = FMath::FloorToInt32(Y / TileM);
			const bool bEdgeX = FMath::IsNearlyEqual(X, static_cast<double>(TX) * TileM);
			const bool bEdgeY = FMath::IsNearlyEqual(Y, static_cast<double>(TY) * TileM);
			for (int32 DY = bEdgeY ? -1 : 0; DY <= 0; ++DY)
			{
				for (int32 DX = bEdgeX ? -1 : 0; DX <= 0; ++DX)
				{
					const FIntPoint T(TX + DX, TY + DY);
					if (T.X >= 0 && T.Y >= 0 && !Seen.Contains(T))
					{
						Seen.Add(T);
						Out.Add(T);
					}
				}
			}
		}
	}
	Out.Sort([](const FIntPoint& A, const FIntPoint& B) { return A.Y != B.Y ? A.Y < B.Y : A.X < B.X; });
}

TArray<FColor> FLandform::StripTexels() const
{
	TArray<FColor> Out;
	Out.SetNumZeroed(TextureX * TextureY);
	if (!IsValid())
	{
		return Out;
	}
	for (int32 J = 0; J < NodesY; ++J)
	{
		for (int32 I = 0; I < NodesX; ++I)
		{
			// FColor's members are named: R, G, B, A whatever the byte order in memory (BGRA).
			FColor& C = Out[J * TextureX + I];
			C.R = NodeByte(I, J, 1);
			C.G = NodeByte(I, J, 2);
			C.B = NodeByte(I, J, 3);
			C.A = NodeByte(I, J, 0);
		}
	}
	return Out;
}

TArray<TArray<FColor>> StripMips(const TArray<FColor>& Level0)
{
	TArray<TArray<FColor>> Mips;
	if (Level0.Num() != TextureX * TextureY)
	{
		return Mips;
	}
	Mips.Add(Level0);
	int32 W = TextureX;
	int32 H = TextureY;
	while (W > 1 || H > 1)
	{
		const int32 NW = FMath::Max(W / 2, 1);
		const int32 NH = FMath::Max(H / 2, 1);
		const TArray<FColor>& Src = Mips.Last();
		TArray<FColor> Dst;
		Dst.SetNumUninitialized(NW * NH);
		for (int32 Y = 0; Y < NH; ++Y)
		{
			for (int32 X = 0; X < NW; ++X)
			{
				const int32 X0 = FMath::Min(2 * X, W - 1), X1 = FMath::Min(2 * X + 1, W - 1);
				const int32 Y0 = FMath::Min(2 * Y, H - 1), Y1 = FMath::Min(2 * Y + 1, H - 1);
				const FColor Q[4] = {Src[Y0 * W + X0], Src[Y0 * W + X1], Src[Y1 * W + X0], Src[Y1 * W + X1]};
				auto Avg = [&Q](uint8 FColor::*Member) {
					return static_cast<uint8>((static_cast<int32>(Q[0].*Member) + Q[1].*Member + Q[2].*Member + Q[3].*Member + 2) / 4);
				};
				Dst[Y * NW + X] = FColor(Avg(&FColor::R), Avg(&FColor::G), Avg(&FColor::B), Avg(&FColor::A));
			}
		}
		Mips.Add(MoveTemp(Dst));
		W = NW;
		H = NH;
	}
	return Mips;
}

UTexture2D* MakeStripTexture(UObject* Outer, const TArray<TArray<FColor>>& Mips)
{
	if (Mips.Num() != TextureMips)
	{
		return nullptr;
	}
	UTexture2D* Tex = NewObject<UTexture2D>(Outer ? Outer : GetTransientPackage(), NAME_None, RF_Transient);
	FTexturePlatformData* Data = new FTexturePlatformData();
	Data->SizeX = TextureX;
	Data->SizeY = TextureY;
	Data->PixelFormat = PF_B8G8R8A8;
	for (int32 L = 0; L < Mips.Num(); ++L)
	{
		const int32 W = FMath::Max(TextureX >> L, 1);
		const int32 H = FMath::Max(TextureY >> L, 1);
		check(Mips[L].Num() == W * H);
		FTexture2DMipMap* Level = new FTexture2DMipMap(W, H, 1);
		Data->Mips.Add(Level);
		Level->BulkData.Lock(LOCK_READ_WRITE);
		void* Bytes = Level->BulkData.Realloc(static_cast<int64>(W) * H * sizeof(FColor));
		FMemory::Memcpy(Bytes, Mips[L].GetData(), static_cast<SIZE_T>(W) * H * sizeof(FColor));
		Level->BulkData.Unlock();
	}
	Tex->SetPlatformData(Data);
	Tex->SRGB = false; // the bytes are data, read as Codex's vertex colours were (unorm)
	Tex->Filter = TF_Trilinear;
	Tex->AddressX = TA_Clamp;
	Tex->AddressY = TA_Clamp;
	Tex->NeverStream = true;
	Tex->UpdateResource();
	return Tex;
}

FLinearColor StripArea()
{
	// Texel i's centre is node i: x = West + i / Rate, so texel 0's corner is half a node west and south of node 0.
	const float Half = 0.5f / Rate;
	return FLinearColor(static_cast<float>(WestM) - Half, static_cast<float>(SouthM) - Half, static_cast<float>(Rate) / TextureX,
		static_cast<float>(Rate) / TextureY);
}

float CameraDistanceM(const FBox2f& BoundsM, float GroundCm, const FVector& CameraWorld)
{
	if (!BoundsM.bIsValid)
	{
		return TNumericLimits<float>::Max();
	}
	const FVector2f At = ContentionCoords::ToSim(CameraWorld);
	const float Across = FMath::Sqrt(BoundsM.ComputeSquaredDistanceToPoint(At));
	const float Up = (static_cast<float>(CameraWorld.Z) - GroundCm) / ContentionCoords::CmPerMetre;
	return FMath::Sqrt(Across * Across + Up * Up);
}

bool WantFine(bool bFineNow, float DistanceM, float NearM)
{
	return DistanceM <= (bFineNow ? NearM + HysteresisM : NearM);
}
} // namespace ContentionAlloy
