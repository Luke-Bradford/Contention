#include "ContentionRoofColumn.h"

namespace
{
#include "ContentionRoofColumnTable.inl"

constexpr float CmPerM = 100.f;
} // namespace

namespace ContentionRoofColumn
{
TConstArrayView<FRoot> Roots()
{
	return MakeArrayView(GRoofColumnRoots);
}

FStringView RootsSha256()
{
	return GRoofColumnRootsSha256;
}

const FRoot* RootOf(FStringView MeshName)
{
	static constexpr FStringView Prefix = TEXTVIEW("SM_");
	if (!MeshName.StartsWith(Prefix, ESearchCase::CaseSensitive))
	{
		return nullptr;
	}
	const FStringView Model = MeshName.RightChop(Prefix.Len());
	for (const FRoot& Root : GRoofColumnRoots)
	{
		if (Model.Equals(FStringView(Root.Model), ESearchCase::CaseSensitive))
		{
			return &Root;
		}
	}
	return nullptr; // an unknown model, or a damage state's SM_<model>_s<N>
}

bool FitsFootprint(const FRoot& Root, FVector2f CellCentreM, FVector2f CentroidM)
{
	const FVector2f Offset = CellCentreM + FVector2f(Root.EastM, 0.f) - CentroidM;
	// Written so a NaN anywhere fails the check.
	return FMath::Abs(Offset.X - Root.LocalEastM) <= FootprintCheckM && FMath::Abs(Offset.Y - Root.LocalNorthM) <= FootprintCheckM;
}

FHeading HeadingFor(const FVector& WindCmps, float RiseMps)
{
	FHeading H;
	const double Len = FVector2D(WindCmps.X, WindCmps.Y).Size();
	const double Mps = Len / CmPerM;
	if (!FMath::IsFinite(Mps) || !(Mps >= CalmMps))
	{
		return H; // calm or a bad wind: a fixed heading, no lean
	}
	H.CosYaw = static_cast<float>(WindCmps.X / Len);
	H.SinYaw = static_cast<float>(WindCmps.Y / Len);
	H.Lean = RiseMps > 0.f && FMath::IsFinite(RiseMps) ? FMath::Clamp(static_cast<float>(Mps) / RiseMps, 0.f, MaxLean) : 0.f;
	return H;
}

FTransform CubeTransform(const FVector& RootCm, const FHeading& H)
{
	const float S = H.Lean;
	const FRotator Yaw(0.f, FMath::RadiansToDegrees(FMath::Atan2(H.SinYaw, H.CosYaw)), 0.f);
	const FVector Centre = RootCm + FVector(S * H.CosYaw, S * H.SinYaw, 1.f) * (TallM * 0.5f * CmPerM);
	return FTransform(Yaw, Centre, FVector(WidthM + TallM * S, WidthM, TallM));
}

FVector2f SunAxes(const FVector& ToSun, const FHeading& H)
{
	return FVector2f(static_cast<float>(ToSun.X * H.CosYaw + ToSun.Y * H.SinYaw), static_cast<float>(-ToSun.X * H.SinYaw + ToSun.Y * H.CosYaw));
}

FSpan SpanAt(float AgeS, float OutAgeS, float RiseMps)
{
	FSpan S;
	if (!FMath::IsFinite(AgeS) || AgeS < 0.f || !FMath::IsFinite(RiseMps) || !(RiseMps > 0.f))
	{
		return S;
	}
	S.EndM = FMath::Min(TallM, AgeS * RiseMps);
	if (FMath::IsFinite(OutAgeS) && OutAgeS >= 0.f)
	{
		S.StartM = FMath::Min(TallM, OutAgeS * RiseMps);
	}
	return S;
}

float AxisDistanceM(const FVector& EyeCm, const FVector& RootCm, const FHeading& H, const FSpan& Span)
{
	if (Span.IsEmpty())
	{
		return static_cast<float>(FVector::Dist(EyeCm, RootCm) / CmPerM);
	}
	const FVector PerM = FVector(H.Lean * H.CosYaw, H.Lean * H.SinYaw, 1.f) * CmPerM; // the axis per metre of rise
	const FVector A = RootCm + PerM * Span.StartM;
	const FVector B = RootCm + PerM * Span.EndM;
	return static_cast<float>(FMath::PointDistToSegment(EyeCm, A, B) / CmPerM);
}

float NearFade(float DistanceM)
{
	if (!FMath::IsFinite(DistanceM))
	{
		return NearFadeFloor;
	}
	const float T = FMath::Clamp((DistanceM - NearFadeFromM) / (NearFadeToM - NearFadeFromM), 0.f, 1.f);
	return FMath::Lerp(NearFadeFloor, 1.f, T * T * (3.f - 2.f * T));
}

float Load(int32 Stage, float ColumnLevel, const float* Density)
{
	constexpr int32 StageOut = 4; // ContentionBuildingFire::StageOut
	const float Level = Stage == StageOut ? 1.f : ColumnLevel;
	const float Cloud = Density && FMath::IsFinite(*Density) ? FMath::Max(0.25f, *Density) : 0.25f;
	const float L = Level * Cloud;
	return FMath::IsFinite(L) ? FMath::Clamp(L, 0.f, 1.f) : 0.f;
}

float Cycle(float GameS, uint32 Seed)
{
	const double Phase = static_cast<double>(Seed & 0xFFFFu) / 65536.0;
	const double T = FMath::IsFinite(GameS) ? static_cast<double>(GameS) / LoopS : 0.0;
	return static_cast<float>(FMath::Frac(T + Phase));
}

void Pack(const FPayload& P, TArray<float>& Out)
{
	const float V[] = {P.Cycle, P.Load01, P.Heading.CosYaw, P.Heading.SinYaw, P.Heading.Lean, P.Sun.X, P.Sun.Y, P.Skylight, P.Ember,
		P.Span.StartM, P.Span.EndM};
	static_assert(UE_ARRAY_COUNT(V) == Floats, "ROOF_SMOKE.md's eleven floats");
	Out.Append(V, Floats);
}
} // namespace ContentionRoofColumn
