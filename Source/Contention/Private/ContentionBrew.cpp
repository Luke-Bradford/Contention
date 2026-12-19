#include "ContentionBrew.h"

#include <cmath>

namespace
{
// Python's x % 1. for x >= 0, in double as brew.py's floats.
double Frac(double X)
{
	return X - FMath::FloorToDouble(X);
}
} // namespace

namespace ContentionBrew
{
bool Event(float Seconds, float Phase, bool bBrewed, FBurst& Out)
{
	if (!FMath::IsFinite(Seconds) || Seconds < 0.f || !(Phase >= 0.f && Phase <= 1.f))
	{
		return false; // NaN fails the phase test too
	}
	if (!bBrewed || Seconds >= EndS)
	{
		Out = FBurst();
		return true;
	}
	// brew.event, in its order and in double: the speed and width from the phase alone, the frame easing out over EndS.
	const double P = Phase;
	const double Speed = 5.0 + 3.0 * Frac(P * 17.0);
	const double Frame = (Frames - 1) * std::log1p(Speed * (static_cast<double>(Seconds) / EndS)) / std::log1p(Speed);
	const double Width = 0.81 + 0.19 * Frac(P * 11.0);
	Out.Frame = static_cast<float>(Frame);
	Out.Angle = static_cast<float>(P * UE_DOUBLE_TWO_PI);
	Out.Scale = static_cast<float>(P < 0.5 ? -Width : Width);
	return true;
}

void Pack(const ContentionHullFire::FCue& C, const FBurst& E, TArray<float>& Out)
{
	ContentionHullFire::Pack(C, Out);
	const float Burst[EventFloats] = {E.Frame, E.Angle, E.Scale};
	Out.Append(Burst, EventFloats);
}
} // namespace ContentionBrew
