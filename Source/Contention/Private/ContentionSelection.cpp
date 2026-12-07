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
} // namespace ContentionSelection
