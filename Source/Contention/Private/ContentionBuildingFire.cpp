#include "ContentionBuildingFire.h"

#include "ContentionCoords.h"
#include "ContentionHearth.h"

namespace ContentionBuildingFire
{
bool OnFire(int32 Stage)
{
	return Stage >= StageBurning && Stage <= StageFallen;
}

FLevels LevelsAt(int32 Stage, float StageAgeS, const FLook& Look)
{
	FLevels L;
	const float Age = FMath::Max(0.f, StageAgeS);
	switch (Stage)
	{
	case StageBurning:
	{
		// Smoke from the roof and the windows at once; the first flames grow in a few windows.
		const float Grown = Look.FirstFlamesS > 0.f ? FMath::Min(1.f, Age / Look.FirstFlamesS) : 1.f;
		L.WindowSmoke = 1.f;
		L.RoofSmoke = 1.f;
		L.WindowFlame = FMath::Lerp(0.4f, 1.f, Grown);
		L.FlameShare = Look.FirstFlameShare * Grown;
		L.Column = 0.6f;
		L.Light = 0.35f * Grown;
		break;
	}
	case StageUntenable:
		// Flames at every window; the smoke goes up through the roof and the column.
		L.WindowSmoke = 0.6f;
		L.RoofSmoke = 1.f;
		L.WindowFlame = 1.f;
		L.FlameShare = 1.f;
		L.Column = 1.f;
		L.Light = 0.7f;
		break;
	case StageFallen:
		// The roof is in: flames through it, the windows still burn.
		L.WindowSmoke = 0.3f;
		L.WindowFlame = 0.8f;
		L.FlameShare = 1.f;
		L.RoofFlame = 1.f;
		L.Column = 1.f;
		L.Light = 1.f;
		break;
	case StageOut:
		// Smouldering, no flame, dying away.
		L.Smoulder = Look.SmoulderS > 0.f ? FMath::Clamp(1.f - Age / Look.SmoulderS, 0.f, 1.f) : 0.f;
		break;
	default:
		break;
	}
	return L;
}

FFlameCover FlameCoverAt(int32 Stage, float AgeS, float UntenableS, float FallS, float BurnS, const FLook& Look)
{
	FFlameCover C;
	if (!FMath::IsFinite(AgeS) || !FMath::IsFinite(UntenableS) || !FMath::IsFinite(FallS) || !FMath::IsFinite(BurnS) || !(UntenableS >= 0.f)
		|| !(FallS > UntenableS) || !(BurnS > FallS))
	{
		return C;
	}
	switch (Stage)
	{
	case StageUntenable:
		// The fire vents through the standing roof, a point at a time.
		C.Heat = FMath::Clamp(Look.VentHeat, 0.f, 1.f);
		C.Share = FMath::Clamp(Look.VentShare, 0.f, 1.f) * FMath::Clamp((AgeS - UntenableS) / (FallS - UntenableS), 0.f, 1.f);
		break;
	case StageFallen:
	{
		// The roof is in: the whole footprint burns, then dies down before it goes out.
		const float DieS = FMath::Min(FMath::Max(0.f, Look.DieDownS), 0.5f * (BurnS - FallS));
		const float Left = DieS > 0.f ? FMath::Clamp((BurnS - AgeS) / DieS, 0.f, 1.f) : 1.f;
		C.Heat = Left;
		C.Share = FMath::Lerp(FMath::Clamp(Look.DieDownShare, 0.f, 1.f), 1.f, Left);
		break;
	}
	default:
		break; // 1: inside, 4: out (the smoulder), anything else: no fire
	}
	return C;
}

float PointHeat(const FFlameCover& Cover, int32 Rank, int32 Points)
{
	if (Cover.IsEmpty() || Points < 1 || Rank < 0 || Rank >= Points)
	{
		return 0.f;
	}
	return Cover.Heat * FMath::Clamp(Cover.Share * static_cast<float>(Points) - static_cast<float>(Rank), 0.f, 1.f);
}

float PointLitAtS(int32 Rank, int32 Points, float UntenableS, float FallS, const FLook& Look)
{
	// FlameCoverAt's stage 2 share x Points passes Rank at this share of the stage; past VentShare it waits for the fall.
	const float Vents = FMath::Clamp(Look.VentShare, 0.f, 1.f) * static_cast<float>(Points);
	if (Points < 1 || Rank < 0 || !(static_cast<float>(Rank) < Vents) || !(FallS > UntenableS))
	{
		return FallS;
	}
	return UntenableS + (FallS - UntenableS) * static_cast<float>(Rank) / Vents;
}

TArray<int32> FlamePoints(TConstArrayView<FVector2f> CellsM, float SpacingM, int32 MaxPoints)
{
	TArray<int32> Kept;
	const int32 N = CellsM.Num();
	if (N == 0 || MaxPoints < 1)
	{
		return Kept;
	}
	FVector2f Centroid = FVector2f::ZeroVector;
	for (const FVector2f& P : CellsM)
	{
		Centroid += P;
	}
	Centroid /= static_cast<float>(N);
	int32 First = 0;
	for (int32 I = 1; I < N; ++I)
	{
		if (FVector2f::DistSquared(CellsM[I], Centroid) < FVector2f::DistSquared(CellsM[First], Centroid))
		{
			First = I;
		}
	}
	Kept.Add(First);
	TArray<float> Nearest; // each cell's squared distance to the nearest point kept
	Nearest.SetNumUninitialized(N);
	for (int32 I = 0; I < N; ++I)
	{
		Nearest[I] = FVector2f::DistSquared(CellsM[I], CellsM[First]);
	}
	const float MinD2 = FMath::Square(FMath::Max(0.f, SpacingM));
	while (Kept.Num() < MaxPoints)
	{
		int32 Far = 0;
		for (int32 I = 1; I < N; ++I)
		{
			Far = Nearest[I] > Nearest[Far] ? I : Far; // strictly farther: the lowest index on a tie
		}
		if (!(Nearest[Far] > 0.f) || Nearest[Far] < MinD2)
		{
			break;
		}
		Kept.Add(Far);
		for (int32 I = 0; I < N; ++I)
		{
			Nearest[I] = FMath::Min(Nearest[I], FVector2f::DistSquared(CellsM[I], CellsM[Far]));
		}
	}
	return Kept;
}

FIntPoint DrawnLevel(const FFlameCover& Cover, int32 Points)
{
	int32 Alight = 0;
	for (int32 R = 0; R < Points; ++R)
	{
		Alight += PointHeat(Cover, R, Points) > 0.f ? 1 : 0;
	}
	return FIntPoint(Alight, Alight > 0 ? FMath::RoundToInt(Cover.Heat * 10.f) : 0);
}

float StageStartS(int32 Stage, int32 UntenableS, int32 FallS, int32 BurnS)
{
	switch (Stage)
	{
	case StageUntenable:
		return static_cast<float>(UntenableS);
	case StageFallen:
		return static_cast<float>(FallS);
	case StageOut:
		return static_cast<float>(BurnS);
	default:
		return 0.f;
	}
}

TArray<FWindow> WindowPoints(TConstArrayView<FVector2f> Polygon, float SpacingM, float OutsetM)
{
	TArray<FWindow> Out;
	const int32 N = Polygon.Num();
	if (N < 3 || !(SpacingM > 0.f))
	{
		return Out;
	}
	// Twice the signed area: positive for a counter-clockwise footprint (x east, y north), whose outside is to the right of
	// each edge.
	float Area2 = 0.f;
	for (int32 I = 0; I < N; ++I)
	{
		const FVector2f& A = Polygon[I];
		const FVector2f& B = Polygon[(I + 1) % N];
		Area2 += A.X * B.Y - B.X * A.Y;
	}
	const float Side = Area2 >= 0.f ? 1.f : -1.f;
	for (int32 I = 0; I < N; ++I)
	{
		const FVector2f A = Polygon[I];
		const FVector2f B = Polygon[(I + 1) % N];
		const FVector2f Edge = B - A;
		const float Length = Edge.Size();
		if (Length <= 0.f)
		{
			continue;
		}
		int32 Count = FMath::FloorToInt(Length / SpacingM);
		if (Count == 0 && Length >= SpacingM * 0.5f)
		{
			Count = 1;
		}
		const FVector2f Along = Edge / Length;
		const FVector2f Normal = FVector2f(Along.Y, -Along.X) * Side;
		for (int32 K = 0; K < Count; ++K)
		{
			FWindow W;
			W.AtM = A + Edge * ((static_cast<float>(K) + 0.5f) / static_cast<float>(Count)) + Normal * OutsetM;
			W.Normal = Normal;
			W.Face = I;
			Out.Add(W);
		}
	}
	return Out;
}

FGlassFire GlassFire(FVector2f AtM, float BottomCm, FVector2f OutM, float WidthM, float HeightM, float SideM, float AboveM,
	float OutsetM, float SmokeLiftCm)
{
	FGlassFire G;
	const FVector2f Normal = OutM.GetSafeNormal();
	G.Out = (ContentionCoords::ToWorld(AtM + Normal, 0.f) - ContentionCoords::ToWorld(AtM, 0.f)).GetSafeNormal();
	G.Foot = ContentionCoords::ToWorld(AtM + Normal * OutsetM, BottomCm + 0.25f * HeightM * ContentionCoords::CmPerMetre);
	G.Smoke = G.Foot + FVector(0.f, 0.f, SmokeLiftCm);
	ContentionHearth::FPane Pane;
	if (ContentionHearth::Panel(WidthM, HeightM, SideM, AboveM, Pane))
	{
		// Along from out and up, so the frame is a rotation whichever way the facade was walked (the church tower's run clockwise).
		const FVector Along = FVector::CrossProduct(G.Out, FVector::UpVector).GetSafeNormal();
		const FMatrix Basis(Along, G.Out, FVector::UpVector, ContentionCoords::ToWorld(AtM, BottomCm));
		G.Cube = ContentionHearth::CubeToWorld(Pane.Cube, FTransform(Basis));
		G.Ratio = FVector2f(Pane.WidthRatio, Pane.HeightRatio);
	}
	return G;
}

bool WindowAlight(uint32 Seed, int32 Window, float Share)
{
	if (Share <= 0.f)
	{
		return false;
	}
	if (Share >= 1.f)
	{
		return true;
	}
	// The windows burn in the order of their ranks as the share grows.
	return WindowRank(Seed, Window) < Share;
}

float WindowRank(uint32 Seed, int32 Window)
{
	const uint32 H = HashCombine(GetTypeHash(Seed), GetTypeHash(Window * 2654435761u));
	return static_cast<float>(H >> 8) / static_cast<float>(1u << 24);
}

FIntPoint CloudCentreCell(TConstArrayView<FVector2f> Polygon)
{
	if (Polygon.IsEmpty())
	{
		return FIntPoint::ZeroValue;
	}
	FVector2f Min = Polygon[0];
	FVector2f Max = Polygon[0];
	for (const FVector2f& P : Polygon)
	{
		Min = FVector2f::Min(Min, P);
		Max = FVector2f::Max(Max, P);
	}
	return FIntPoint(FMath::FloorToInt((Min.X + Max.X) / 4.f), FMath::FloorToInt((Min.Y + Max.Y) / 4.f));
}

bool RoofGone(int32 Stage)
{
	return Stage >= StageFallen;
}

bool ShowsFlame(int32 Stage)
{
	return OnFire(Stage);
}

int32 SecondsToUntenable(int64 Tick, int64 FireTick, int32 UntenableS, int32 TicksPerSecond)
{
	if (TicksPerSecond <= 0)
	{
		return 0;
	}
	const int64 Left = FireTick + static_cast<int64>(UntenableS) * TicksPerSecond - Tick;
	return Left <= 0 ? 0 : static_cast<int32>((Left + TicksPerSecond - 1) / TicksPerSecond);
}

bool ShowsCountdown(int32 Stage, int32 OwnInside)
{
	return Stage == StageBurning && OwnInside > 0;
}

FString CountdownText(int32 Seconds)
{
	return FString::Printf(TEXT("OUT IN %d s"), FMath::Max(0, Seconds));
}

FString OnFireCursorText()
{
	return TEXT("ON FIRE");
}

FString OnFireText(const FString& Building)
{
	return Building + TEXT(" is on fire");
}

FString DrivenOutText(const FString& Squad)
{
	return Squad + TEXT(" driven out by fire");
}

FString DebugText(int32 FirePoints, int32 IgnitePoints, int32 Stage)
{
	if (IgnitePoints <= 0)
	{
		return FString();
	}
	return FString::Printf(TEXT("F %d/%d fire %d"), FirePoints, IgnitePoints, Stage);
}

TArray<FFireNews> FireNewsOfStep(TConstArrayView<TPair<uint32, int32>> FireEvents, TConstArrayView<uint8> OwnGarrisonBefore,
	TConstArrayView<FHeld> HeldBefore, TFunctionRef<bool(uint32 Squad, uint32 Building)> HasLeft)
{
	TArray<FFireNews> Out;
	for (const TPair<uint32, int32>& E : FireEvents)
	{
		if (E.Value != StageBurning && E.Value != StageUntenable)
		{
			continue;
		}
		FFireNews News;
		News.Building = E.Key;
		News.Stage = E.Value;
		News.bOwnInside = OwnGarrisonBefore.IsValidIndex(static_cast<int32>(E.Key)) && OwnGarrisonBefore[E.Key] != 0;
		if (E.Value == StageUntenable)
		{
			for (const FHeld& H : HeldBefore)
			{
				if (H.Building == E.Key && HasLeft(H.Squad, H.Building))
				{
					News.DrivenOut.AddUnique(H.Squad);
				}
			}
			News.DrivenOut.Sort();
		}
		Out.Add(MoveTemp(News));
	}
	return Out;
}

bool DrivenOut(bool bStillHolds, bool bAlive)
{
	return !bStillHolds && bAlive;
}
} // namespace ContentionBuildingFire
