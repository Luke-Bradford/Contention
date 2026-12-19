#include "ContentionHullFire.h"

#include "ContentionVfx.h"

#include <initializer_list>

namespace
{
#include "ContentionHullFireLight.inl"

constexpr float CmPerM = 100.f;

bool Finite(std::initializer_list<float> Values)
{
	for (const float V : Values)
	{
		if (!FMath::IsFinite(V))
		{
			return false;
		}
	}
	return true;
}

bool Unit(float V)
{
	return V >= 0.f && V <= 1.f;
}

// Python's x % 1. for x >= 0, in double as hull_fire.py's floats.
double Frac(double X)
{
	return X - FMath::FloorToDouble(X);
}
} // namespace

namespace ContentionHullFire
{
static_assert(UE_ARRAY_COUNT(GHullLight) == Frames, "hull_light.json has one record per flame frame");

TConstArrayView<FPulse> LightTrack()
{
	return MakeArrayView(GHullLight);
}

FStringView LightSha256()
{
	return GHullLightSha256;
}

float RemainingOil(float FireFromS, float RiseMps, const ContentionVfx::FBrewUp& Look)
{
	if (!(FireFromS >= 0.f) || !(RiseMps > 0.f) || !FMath::IsFinite(RiseMps) || !(Look.BurnS > 0.f))
	{
		return 0.f;
	}
	// Midpoint samples of the fire over the transit before it goes out (never before ignition).
	const float TransitS = FMath::Min(HeightM / RiseMps, Look.BurnS);
	const float OutS = FireFromS + Look.BurnS;
	float Sum = 0.f;
	for (int32 K = 0; K < RemainingSamples; ++K)
	{
		Sum += ContentionVfx::WreckLevels(OutS - TransitS * (K + 0.5f) / RemainingSamples, FireFromS, Look).Fire;
	}
	return FMath::Clamp(Sum / RemainingSamples, 0.f, 1.f);
}

FLevels LevelsAt(float AgeS, float FireFromS, float RiseMps, const ContentionVfx::FBrewUp& Look)
{
	FLevels Out;
	if (!(FireFromS >= 0.f) || !(AgeS >= FireFromS) || !(RiseMps > 0.f) || !Finite({AgeS, RiseMps, Look.BurnS}))
	{
		return Out; // never catches, not alight yet, or bad numbers (NaN fails every comparison)
	}
	const float BurntS = AgeS - FireFromS;
	Out.TopM = FMath::Min(HeightM, BurntS * RiseMps);
	if (BurntS < Look.BurnS)
	{
		Out.Heat = FMath::Clamp(ContentionVfx::WreckLevels(AgeS, FireFromS, Look).Fire, 0.f, 1.f);
		Out.Oil = Out.Heat;
		return Out;
	}
	// Out: no flame; the smoke still in the column rises away, its floor following its top at the same speed.
	Out.Oil = RemainingOil(FireFromS, RiseMps, Look);
	Out.BottomM = FMath::Min(Out.TopM, (BurntS - Look.BurnS) * RiseMps);
	return Out;
}

FVector2f LeanFor(FVector2f WindMps, float RiseMps)
{
	if (!(RiseMps > 0.f) || !Finite({WindMps.X, WindMps.Y, RiseMps}))
	{
		return FVector2f::ZeroVector;
	}
	return WindMps / FMath::Max(RiseMps, WindMps.Size() / MaxLean);
}

bool Cue(const FVector& SocketCm, float Seconds, float Phase, const FLevels& L, FVector2f WindMps, float RiseMps, FVector2f SunXY,
	FCue& Out)
{
	const FVector Socket = SocketCm / CmPerM;
	if (!Finite({static_cast<float>(Socket.X), static_cast<float>(Socket.Y), static_cast<float>(Socket.Z), Seconds, Phase, L.Heat,
			WindMps.X, WindMps.Y, RiseMps, L.Oil, L.BottomM, L.TopM, SunXY.X, SunXY.Y})
		|| Seconds < 0.f || !(RiseMps > 0.f) || !(0.f <= L.BottomM && L.BottomM <= L.TopM && L.TopM <= HeightM)
		|| !Unit(Phase) || !Unit(L.Heat) || !Unit(L.Oil) || !Unit(Sky) || SunXY.Size() > 1.000001f)
	{
		return false;
	}
	const FVector2f Lean = LeanFor(WindMps, RiseMps);
	// placement(): the cube encloses the full sheared plume even while the tip is still rising.
	const float Rise = HeightM * 0.5f - DropM;
	FCue C;
	C.CentreCm = FVector(Socket.X + Lean.X * Rise, Socket.Y + Lean.Y * Rise, Socket.Z + Rise) * CmPerM;
	C.Scale = FVector(WidthM + HeightM * FMath::Abs(Lean.X), WidthM + HeightM * FMath::Abs(Lean.Y), HeightM);
	// Two periods prevent a short repeat across the flame and the column.
	const double P = Phase;
	const float Hot = static_cast<float>(Frac(P + Seconds * ((0.92 + 0.16 * P) / 2.5)));
	const float Drift = static_cast<float>(Frac(P + Seconds * ((1.05 - 0.10 * P) * 12.0 / 64.0)));
	const float Controls[Floats] = {Hot, L.Heat, Lean.X, Lean.Y, Sky, Drift, L.Oil, SunXY.X, SunXY.Y, L.BottomM, L.TopM};
	FMemory::Memcpy(C.Controls, Controls, sizeof(Controls));
	// The light track, blended across the same two frames as the gas.
	const float F = Hot * Frames;
	const int32 Frame = FMath::Clamp(FMath::FloorToInt32(F), 0, Frames - 1);
	const float T = F - Frame;
	const FPulse& A = GHullLight[Frame];
	const FPulse& B = GHullLight[(Frame + 1) % Frames];
	const float Gain = A.Gain + T * (B.Gain - A.Gain);
	const float Altitude = A.Rise + T * (B.Rise - A.Rise);
	const float Dz = FieldVoxelsZ * 0.085f * (0.42f + 0.58f * FMath::Sqrt(L.Heat)) * Altitude - DropM;
	C.LampCm = FVector(Socket.X + Lean.X * Dz, Socket.Y + Lean.Y * Dz, Socket.Z + Dz) * CmPerM;
	C.Power = Gain * L.Heat;
	Out = C;
	return true;
}

FTransform CubeTransform(const FCue& C)
{
	return FTransform(FQuat::Identity, C.CentreCm, C.Scale);
}

void Pack(const FCue& C, TArray<float>& Out)
{
	Out.Append(C.Controls, Floats);
}
} // namespace ContentionHullFire
