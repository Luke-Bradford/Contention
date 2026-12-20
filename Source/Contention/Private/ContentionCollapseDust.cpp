#include "ContentionCollapseDust.h"

#include "ContentionBuildingModel.h"
#include "ContentionCoords.h"

namespace ContentionCollapseDust
{
int32 FaceCount(TConstArrayView<FVector2f> Polygon)
{
	int32 N = Polygon.Num();
	if (N > 1 && Polygon[0] == Polygon[N - 1])
	{
		--N;
	}
	return N < 2 ? 0 : N;
}

namespace
{
// The outward normal of edge A -> B as the sim's buildFaces makes it: the sign of the polygon's area says which side is outside.
FVector2f OutwardNormal(FVector2f A, FVector2f B, bool bCounterClockwise)
{
	const FVector2f Dir = (B - A).GetSafeNormal();
	return bCounterClockwise ? FVector2f(Dir.Y, -Dir.X) : FVector2f(-Dir.Y, Dir.X);
}

void AddSpan(FVector2f A, FVector2f B, FVector2f Normal, int32 Face, TArray<FSpan>& Out)
{
	if (FVector2f::Distance(A, B) >= MinSpanM)
	{
		Out.Add({A, B, Normal, Face});
	}
}
} // namespace

void FailedSpans(TConstArrayView<FVector2f> Polygon, int32 State, uint8 FallenHalf, TConstArrayView<uint8> Holed,
	TConstArrayView<int32> Points, TArray<FSpan>& Out)
{
	Out.Reset();
	const int32 N = FaceCount(Polygon);
	if (N == 0 || State <= 0)
	{
		return;
	}
	double TwiceArea = 0.0;
	FBox2f Box(ForceInit);
	for (int32 F = 0; F < N; ++F)
	{
		const FVector2f& A = Polygon[F];
		const FVector2f& B = Polygon[(F + 1) % N];
		TwiceArea += static_cast<double>(A.X) * B.Y - static_cast<double>(B.X) * A.Y;
		Box += A;
	}
	const bool bCcw = TwiceArea >= 0.0;
	auto Face = [&](int32 F, FVector2f& A, FVector2f& B) {
		A = Polygon[F];
		B = Polygon[(F + 1) % N];
	};
	if (State >= 4)
	{
		for (int32 F = 0; F < N; ++F)
		{
			FVector2f A, B;
			Face(F, A, B);
			AddSpan(A, B, OutwardNormal(A, B, bCcw), F, Out);
		}
		return;
	}
	if (State == 3)
	{
		// destruction.md 8.3 (ContentionBuildingModel::HalfAt): the box split across its long side; the fallen half is the side of
		// smaller (low) or larger (high) y when the box is at least as wide as it is tall, else x.
		const FVector2f Size = Box.GetSize();
		const bool bSplitY = Size.X >= Size.Y;
		const float Mid = bSplitY ? (Box.Min.Y + Box.Max.Y) * 0.5f : (Box.Min.X + Box.Max.X) * 0.5f;
		const float Sign = FallenHalf == ContentionBuildingModel::HalfHigh ? 1.f : -1.f; // inside where Sign * (v - Mid) > 0
		for (int32 F = 0; F < N; ++F)
		{
			FVector2f A, B;
			Face(F, A, B);
			const float Ta = Sign * ((bSplitY ? A.Y : A.X) - Mid);
			const float Tb = Sign * ((bSplitY ? B.Y : B.X) - Mid);
			if (Ta <= 0.f && Tb <= 0.f)
			{
				continue; // on the standing half (or on the line): this wall stands
			}
			const FVector2f Normal = OutwardNormal(A, B, bCcw);
			if (Ta >= 0.f && Tb >= 0.f)
			{
				AddSpan(A, B, Normal, F, Out);
				continue;
			}
			const FVector2f Cut = A + (B - A) * (Ta / (Ta - Tb)); // the face crosses the line: keep its fallen part
			AddSpan(Ta > 0.f ? A : Cut, Ta > 0.f ? Cut : B, Normal, F, Out);
		}
		return;
	}
	// States 1 and 2: the holed faces, else the face that took the most.
	const bool bHoled = Holed.Num() == N;
	const bool bPoints = Points.Num() == N;
	for (int32 F = 0; F < N && bHoled; ++F)
	{
		if (Holed[F] != 0)
		{
			FVector2f A, B;
			Face(F, A, B);
			AddSpan(A, B, OutwardNormal(A, B, bCcw), F, Out);
		}
	}
	if (!Out.IsEmpty() || !bPoints)
	{
		return;
	}
	int32 Most = INDEX_NONE;
	for (int32 F = 0; F < N; ++F)
	{
		if (Points[F] > 0 && (Most == INDEX_NONE || Points[F] > Points[Most]))
		{
			Most = F;
		}
	}
	if (Most != INDEX_NONE)
	{
		FVector2f A, B;
		Face(Most, A, B);
		AddSpan(A, B, OutwardNormal(A, B, bCcw), Most, Out);
	}
}

FRoll MakeRoll(const FRollSite& Site, float StepM, float GroundM)
{
	FRoll Roll;
	Roll.Foot = ContentionCoords::ToWorld(Site.AtM, GroundM * ContentionCoords::CmPerMetre);
	Roll.Out = ContentionCoords::ToWorld(Site.Normal).GetSafeNormal();
	Roll.StepCm = StepM * ContentionCoords::CmPerMetre;
	return Roll;
}

float RollSizeM(float StepM, int32 State)
{
	const float Max = MaxRollByStateM[FMath::Clamp(State, 1, 4)];
	return FMath::Clamp(StepM * RollStepsAcross, FMath::Min(MinRollM, Max), Max);
}

float LayRolls(TConstArrayView<FSpan> Spans, float InSpacingM, int32 MaxSites, TArray<FRollSite>& Out)
{
	Out.Reset();
	double Total = 0.0;
	for (const FSpan& S : Spans)
	{
		Total += S.LengthM();
	}
	if (Spans.IsEmpty() || Total <= 0.0 || MaxSites <= 0 || InSpacingM <= 0.f)
	{
		return 0.f;
	}
	const int32 Want = FMath::Max(Spans.Num(), FMath::CeilToInt32(static_cast<float>(Total / InSpacingM)));
	const int32 Sites = FMath::Min(Want, MaxSites);
	const double Step = Total / Sites;
	// Walk the spans in order: the K-th roll stands at (K + 0.5) steps along their joined length.
	int32 Span = 0;
	double SpanStart = 0.0;
	for (int32 K = 0; K < Sites; ++K)
	{
		const double At = (K + 0.5) * Step;
		while (Span + 1 < Spans.Num() && At > SpanStart + Spans[Span].LengthM())
		{
			SpanStart += Spans[Span].LengthM();
			++Span;
		}
		const FSpan& S = Spans[Span];
		const float Len = S.LengthM();
		const float T = Len > 0.f ? FMath::Clamp(static_cast<float>((At - SpanStart) / Len), 0.f, 1.f) : 0.5f;
		Out.Add({FMath::Lerp(S.A, S.B, T) + S.Normal * RollOffsetM, S.Normal, S.Face});
	}
	return static_cast<float>(Step);
}
} // namespace ContentionCollapseDust
