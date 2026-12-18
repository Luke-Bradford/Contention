#pragma once

#include "CoreMinimal.h"
#include "ContentionVfx.h"
#include "simcore/weather.h"

// How the sim's weather is drawn and shown (#940, docs/design/weather.md 6-7). Pure functions, no engine state, so the
// automation tests can check every number. The sim decides (World::weather(): k = 1 / sight_m, the preset, the next
// change); this file only turns those into the HUD's words and the height fog's numbers (golden rule 3).
namespace ContentionWeather
{
// --- The HUD (weather.md 6) ---

// The top bar's readout beside the clock: "fog, sight 300 m"; while a change is under way "mist -> fog, sight 460 m";
// a change starting in the next 60 s adds "fog in 0:45" (alone when the weather now has no sight limit). Sight is
// 1 / k rounded to 10 m; a preset key's underscores show as spaces ("heavy rain"). Empty without a schedule, or with no
// sight limit and no change coming.
CONTENTION_API FString Readout(const simcore::WeatherConfig* Config, simcore::Tick Tick);

// The sight ring's radius (weather.md 6, 4.4): eye x S / (eye + S), the range at which a moving man in the open is seen
// under the weather alone; the eye itself when SightM <= 0 (no weather, or a preset without sight_m).
CONTENTION_API float SightRingM(float EyeM, float SightM);

// The fire mission's "observed" range (weather.md 6): min(eye, sight_m); the eye when SightM <= 0.
CONTENTION_API float ObservedRangeM(float EyeM, float SightM);

// sight_m of a WeatherNow, 0 for none.
CONTENTION_API float SightM(const simcore::WeatherNow& Now);

// --- The look at a tick (weather.md 3.2's rule applied to vfx.json's look values) ---

// The look values at tick t: the start preset's, then each change in order (done: its preset's; under way: a linear
// blend from the value before, by (t - T_i) / D_i, and stop; not started: stop). A preset not in Looks draws as Default.
CONTENTION_API ContentionVfx::FWeatherLook LookAt(const simcore::WeatherConfig& Config, simcore::Tick Tick,
	const TMap<FString, ContentionVfx::FWeatherLook>& Looks, const ContentionVfx::FWeatherLook& Default);

// --- The height fog (weather.md 7.1) ---
// Unreal's exponential height fog (FogRendering.cpp, HeightFogCommon.ush in UE 5.8): the component's density FD and
// falloff F become D = FD / 1000 per cm at the fog's height and D x 2^(-(F / 1000) x dz_cm) above it. The shader's line
// integral (CalculateLineIntegralShared) is (1 - 2^-x) / x, ln 2 times the true integral of that base-2 density, and the
// light through a ray is 2^(-that): e^(-(ln 2)^2 x integral of D). In metres and base e: extinction
// sigma = (ln 2)^2 x 0.1 x FD per metre, falling to 1/e every H = 10 / (F ln 2) metres. (The volumetric fog's
// MatchHeightFogFactor of 0.5 stands for the same (ln 2)^2 = 0.48.)
constexpr float HeightFogFactor = 0.69314718f * 0.69314718f;

// The component density giving extinction SigmaPerM (base e, per metre) at the fog's own height.
CONTENTION_API float UeDensity(float SigmaPerM);
// The extinction per metre (base e) of a component density.
CONTENTION_API float SigmaOf(float UeDensity);
// The component falloff for a 1/e height of HeightM metres, and back.
CONTENTION_API float UeFalloff(float HeightM);
CONTENTION_API float FalloffHeightM(float UeFalloff);

// Extinction at DzM metres above the fog's own height, for a fog of SigmaPerM at that height and 1/e height HeightM.
CONTENTION_API float SigmaAt(float SigmaPerM, float HeightM, float DzM);

// The cap (7.1): the drawn fog's extinction at 2 m above the ground is at most k. With the fog based at the lowest ground
// the extinction there is the ground's; anywhere higher it is less. The level's own fog takes LevelSigmaAt2M of it; the
// weather term gets the rest (none when the level's fog alone already reaches k). VolumetricScale >= 1 divides it again
// for a volumetric fog that turns the same density into more extinction than the height fog does.
CONTENTION_API float WeatherSigmaAt2M(float K, float LevelSigmaAt2M, float VolumetricScale = 1.f);

// One exponential fog term: extinction at its base height (base e, per metre) and its 1/e height.
struct FFogTerm
{
	float SigmaBase = 0.f;
	float HeightM = 20.f;
};
// The level's own term and the weather's as one term (Unreal's height fog has two terms, and a level may use both): the
// height is the two columns' (sigma x H) weighted mean, and the extinction is scaled so it is no more than the two terms'
// sum at 2 m above the base (a single exponential with the mean height would be a little thicker there). Either term at
// 0 gives the other unchanged.
CONTENTION_API FFogTerm CombineTerms(const FFogTerm& Level, const FFogTerm& Weather);

// The light that reaches a camera HeightM above the ground from a point on it, SlantM metres away (the ray's length), through
// a fog of extinction SigmaGround at the ground and 1/e height FalloffM: exp(-(L / h) x sigma0 x H x (1 - e^(-h / H))).
CONTENTION_API float SlantTransmittance(float SigmaGround, float FalloffM, float HeightM, float SlantM);

// The two fixed views the readability rule names (7.1): rts150 (150 m up, pitch -48) and close40 (40 m up, pitch -35).
struct FFixedView
{
	const TCHAR* Name;
	float HeightM;
	float PitchDeg;
};
inline constexpr FFixedView FixedViews[] = {{TEXT("rts150"), 150.f, -48.f}, {TEXT("close40"), 40.f, -35.f}};
// The slant distance from a fixed view's eye to its focus on the ground.
CONTENTION_API float SlantM(const FFixedView& View);

// The readability floor of 7.1: the focus point's transmittance at both fixed views.
inline constexpr float MinFocusTransmittance = 0.6f;
} // namespace ContentionWeather
