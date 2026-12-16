#include "ContentionSelection.h"

namespace ContentionSelection
{
int32 PickSquad(TConstArrayView<FScreenMark> Marks, FVector2D Cursor, float RadiusPixels)
{
	int32 Best = INDEX_NONE;
	double BestDistSq = static_cast<double>(RadiusPixels) * RadiusPixels;
	for (const FScreenMark& Mark : Marks)
	{
		const double DistSq = FVector2D::DistSquared(Mark.Pixel, Cursor);
		if (DistSq <= BestDistSq && (Best == INDEX_NONE || DistSq < BestDistSq))
		{
			Best = static_cast<int32>(Mark.Squad);
			BestDistSq = DistSq;
		}
	}
	return Best;
}

TArray<uint32> SquadsInBox(TConstArrayView<FScreenMark> Marks, FVector2D A, FVector2D B)
{
	const FVector2D Min(FMath::Min(A.X, B.X), FMath::Min(A.Y, B.Y));
	const FVector2D Max(FMath::Max(A.X, B.X), FMath::Max(A.Y, B.Y));
	TArray<uint32> Out;
	for (const FScreenMark& Mark : Marks)
	{
		if (Mark.Pixel.X >= Min.X && Mark.Pixel.X <= Max.X && Mark.Pixel.Y >= Min.Y && Mark.Pixel.Y <= Max.Y)
		{
			Out.AddUnique(Mark.Squad);
		}
	}
	Out.Sort();
	return Out;
}

TArray<uint32> Combine(TConstArrayView<uint32> Current, TConstArrayView<uint32> Picked, bool bAdd, bool bToggle)
{
	TArray<uint32> Out;
	if (!bAdd)
	{
		Out.Append(Picked.GetData(), Picked.Num());
	}
	else
	{
		Out.Append(Current.GetData(), Current.Num());
		for (uint32 Squad : Picked)
		{
			if (bToggle && Out.Contains(Squad))
			{
				Out.Remove(Squad);
			}
			else
			{
				Out.AddUnique(Squad);
			}
		}
	}
	Out.Sort();
	// Picked may repeat (callers should not, but the result must not).
	for (int32 I = Out.Num() - 1; I > 0; --I)
	{
		if (Out[I] == Out[I - 1])
		{
			Out.RemoveAt(I);
		}
	}
	return Out;
}

TArray<FVector2f> GroupMoveTargets(TConstArrayView<FVector2f> SquadCentres, FVector2f Target, float MaxRadius)
{
	TArray<FVector2f> Out;
	if (SquadCentres.IsEmpty())
	{
		return Out;
	}
	FVector2f Centre = FVector2f::ZeroVector;
	for (const FVector2f& C : SquadCentres)
	{
		Centre += C;
	}
	Centre /= static_cast<float>(SquadCentres.Num());
	float Spread = 0.f;
	for (const FVector2f& C : SquadCentres)
	{
		Spread = FMath::Max(Spread, FVector2f::Distance(C, Centre));
	}
	const float Scale = Spread > MaxRadius && Spread > 0.f ? MaxRadius / Spread : 1.f;
	for (const FVector2f& C : SquadCentres)
	{
		Out.Add(Target + (C - Centre) * Scale);
	}
	return Out;
}

bool DragIsOrder(FVector2f A, FVector2f B, float MinMetres)
{
	return FMath::IsFinite(A.X) && FMath::IsFinite(A.Y) && FMath::IsFinite(B.X) && FMath::IsFinite(B.Y)
		&& FVector2f::Distance(A, B) >= MinMetres && FVector2f::Distance(A, B) > UE_KINDA_SMALL_NUMBER;
}

TArray<FVector2f> LineTargets(TConstArrayView<FVector2f> SquadCentres, FVector2f A, FVector2f B)
{
	TArray<FVector2f> Out;
	const int32 N = SquadCentres.Num();
	if (N == 0)
	{
		return Out;
	}
	Out.Init(A, N);
	if (N == 1)
	{
		return Out;
	}
	const FVector2f Along = B - A;
	const float LengthSq = Along.SizeSquared();
	TArray<TPair<float, int32>> Order; // (position along the line, squad)
	for (int32 I = 0; I < N; ++I)
	{
		Order.Add({LengthSq > 0.f ? FVector2f::DotProduct(SquadCentres[I] - A, Along) / LengthSq : 0.f, I});
	}
	Order.Sort([](const TPair<float, int32>& L, const TPair<float, int32>& R) {
		return L.Key != R.Key ? L.Key < R.Key : L.Value < R.Value;
	});
	for (int32 K = 0; K < N; ++K)
	{
		Out[Order[K].Value] = A + Along * (static_cast<float>(K) / static_cast<float>(N - 1));
	}
	return Out;
}

FVector2f DragFacing(TConstArrayView<FVector2f> SquadCentres, FVector2f A, FVector2f B)
{
	FVector2f Along = B - A;
	if (!Along.Normalize(UE_KINDA_SMALL_NUMBER))
	{
		return FVector2f::ZeroVector;
	}
	if (SquadCentres.Num() < 2)
	{
		return Along;
	}
	FVector2f Normal(-Along.Y, Along.X); // the drag's left
	FVector2f Centre = FVector2f::ZeroVector;
	for (const FVector2f& C : SquadCentres)
	{
		Centre += C;
	}
	Centre /= static_cast<float>(SquadCentres.Num());
	if (FVector2f::DotProduct(Normal, (A + B) * 0.5f - Centre) < 0.f)
	{
		Normal = -Normal;
	}
	return Normal;
}

ECoverGhost CoverGhost(uint32 Rank, bool bHidden)
{
	if (Rank >= 2)
	{
		return bHidden ? ECoverGhost::Hidden : ECoverGhost::Heavy;
	}
	return Rank == 1 ? ECoverGhost::Light : ECoverGhost::None;
}
} // namespace ContentionSelection
