#include "ContentionFireMission.h"
#include "ContentionSimSubsystem.h"
#include "ContentionVfx.h"
#include "ContentionWeather.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#include "UObject/StrongObjectPtr.h"
#include "simcore/data.h"
#include "simcore/map.h"
#include "simcore/weather.h"
#include "simcore/world.h"

#if WITH_DEV_AUTOMATION_TESTS

// The sim's weather on screen (#940, docs/design/weather.md 6-7, T-WX-U1's numeric half). Run:
// UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Weather;Quit" -unattended
// -nullrhi -nosplash -log

namespace
{
using namespace ContentionWeather;

simcore::WeatherValues Values(float SightMetres)
{
	simcore::WeatherValues V;
	V.k = SightMetres > 0.f ? 1.f / SightMetres : 0.f;
	return V;
}

simcore::WeatherConfig Schedule(const char* Start, float StartSight)
{
	simcore::WeatherConfig C;
	C.start = Start;
	C.startValues = Values(StartSight);
	return C;
}

void AddChange(simcore::WeatherConfig& C, float AtS, const char* To, float OverS, float Sight)
{
	simcore::WeatherChange Change;
	Change.at = static_cast<simcore::Tick>(AtS * simcore::kTicksPerSecond);
	Change.over = static_cast<simcore::Tick>(OverS * simcore::kTicksPerSecond);
	Change.to = To;
	Change.values = Values(Sight);
	C.changes.push_back(Change);
}

simcore::Tick Ticks(float Seconds)
{
	return static_cast<simcore::Tick>(Seconds * simcore::kTicksPerSecond);
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionWeatherReadoutTest, "Contention.Weather.Readout",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// weather.md 6: the top bar's words beside the clock.
bool FContentionWeatherReadoutTest::RunTest(const FString&)
{
	TestEqual(TEXT("no schedule: nothing"), Readout(nullptr, 0), FString());
	const simcore::WeatherConfig Fog = Schedule("fog", 300.f);
	TestEqual(TEXT("fog"), Readout(&Fog, 0), FString(TEXT("fog, sight 300 m")));
	const simcore::WeatherConfig Haze = Schedule("haze", 2000.f);
	TestEqual(TEXT("haze: thousands marked"), Readout(&Haze, 5000), FString(TEXT("haze, sight 2,000 m")));
	const simcore::WeatherConfig Thin = Schedule("haze", 1.0e12f);
	TestEqual(TEXT("a tiny k: capped, no int overflow"), Readout(&Thin, 0), FString(TEXT("haze, sight 1,000,000 m")));
	const simcore::WeatherConfig Rain = Schedule("heavy_rain", 600.f);
	TestEqual(TEXT("a key's underscore shown as a space"), Readout(&Rain, 0), FString(TEXT("heavy rain, sight 600 m")));
	const simcore::WeatherConfig Clear = Schedule("clear", 0.f);
	TestEqual(TEXT("clear, nothing coming: nothing"), Readout(&Clear, 0), FString());

	// weather.md 4.4's change: mist to fog over 120 s from 600 s. At 660 s k = 0.00217, sight 461.5 m, shown to 10 m.
	simcore::WeatherConfig MistToFog = Schedule("mist", 1000.f);
	AddChange(MistToFog, 600.f, "fog", 120.f, 300.f);
	TestEqual(TEXT("under way"), Readout(&MistToFog, Ticks(660.f)), FString(TEXT("mist \u2192 fog, sight 460 m")));
	TestEqual(TEXT("45 s before it starts"), Readout(&MistToFog, Ticks(555.f)),
		FString(TEXT("mist, sight 1,000 m, fog in 0:45")));
	TestEqual(TEXT("61 s before: not yet announced"), Readout(&MistToFog, Ticks(539.f)), FString(TEXT("mist, sight 1,000 m")));
	TestEqual(TEXT("the countdown rounds up"), Readout(&MistToFog, Ticks(555.f) + 1),
		FString(TEXT("mist, sight 1,000 m, fog in 0:45")));
	TestEqual(TEXT("done"), Readout(&MistToFog, Ticks(720.f)), FString(TEXT("fog, sight 300 m")));

	// From no sight limit: the countdown alone, then the change under way.
	simcore::WeatherConfig ClearToFog = Schedule("clear", 0.f);
	AddChange(ClearToFog, 100.f, "fog", 60.f, 300.f);
	TestEqual(TEXT("clear, fog coming"), Readout(&ClearToFog, Ticks(85.f)), FString(TEXT("fog in 0:15")));
	TestEqual(TEXT("clear to fog half way"), Readout(&ClearToFog, Ticks(130.f)),
		FString(TEXT("clear \u2192 fog, sight 600 m")));

	// The slice (#1066): fog to mist over 0:00-2:00, mist to haze over 2:00-6:00. At 1:30 k = 1/300 + (1/1000 - 1/300) x 0.75
	// = 0.001583, sight 632 m.
	simcore::WeatherConfig Slice = Schedule("fog", 300.f);
	AddChange(Slice, 0.f, "mist", 120.f, 1000.f);
	AddChange(Slice, 120.f, "haze", 240.f, 2000.f);
	TestEqual(TEXT("slice at 0:00"), Readout(&Slice, 0), FString(TEXT("fog \u2192 mist, sight 300 m")));
	TestEqual(TEXT("slice at 1:30: haze in 0:30"), Readout(&Slice, Ticks(90.f)),
		FString(TEXT("fog \u2192 mist, sight 630 m, haze in 0:30")));
	TestEqual(TEXT("slice at 6:00"), Readout(&Slice, Ticks(360.f)), FString(TEXT("haze, sight 2,000 m")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionWeatherRingTest, "Contention.Weather.SightRing",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// weather.md 6: the sight ring is eye x S / (eye + S) (4.4's moving man in the open); the fire mission preview's observed
// range is min(eye, S).
bool FContentionWeatherRingTest::RunTest(const FString&)
{
	TestEqual(TEXT("no weather: the eye"), SightRingM(400.f, 0.f), 400.f);
	TestEqual(TEXT("fog 300, eye 400 (4.4: 171)"), SightRingM(400.f, 300.f), 400.f * 300.f / 700.f, 1e-3f);
	TestEqual(TEXT("mist 1000, eye 400 (4.4: 286)"), SightRingM(400.f, 1000.f), 285.714f, 1e-2f);
	TestEqual(TEXT("dense fog 120 (4.4: 92)"), SightRingM(400.f, 120.f), 92.308f, 1e-2f);
	TestEqual(TEXT("air unit, eye 0"), SightRingM(0.f, 300.f), 0.f);
	TestEqual(TEXT("observed: the eye without weather"), ObservedRangeM(600.f, 0.f), 600.f);
	TestEqual(TEXT("observed in fog (4.4: the Pathfinders observe within 300 m)"), ObservedRangeM(600.f, 300.f), 300.f);
	TestEqual(TEXT("observed in haze: the eye"), ObservedRangeM(600.f, 2000.f), 600.f);
	simcore::WeatherNow None;
	TestEqual(TEXT("no sight limit"), SightM(None), 0.f);
	simcore::WeatherNow Fog;
	Fog.sightM = 300.f;
	TestEqual(TEXT("sight 300"), SightM(Fog), 300.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionWeatherFogUnitsTest, "Contention.Weather.FogUnits",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// The conversion to Unreal's height fog (ContentionWeather.h), against the engine's own sum: density FD is FD / 1000 per
// cm (SceneCore.cpp), the falloff F halves it every 1000 / F cm, and the light through a ray is exp2 of minus
// CalculateLineIntegralShared x length (HeightFogCommon.ush, UE 5.8), ported here line for line.
namespace
{
float EngineLineIntegral(float FalloffPerCm, float RayDirectionZCm, float RayOriginTerms)
{
	const float Falloff = FMath::Max(-127.f, FalloffPerCm * RayDirectionZCm);
	const float LineIntegral = (1.f - FMath::Pow(2.f, -Falloff)) / Falloff;
	const float LineIntegralTaylor = FMath::Loge(2.f) - (0.5f * FMath::Square(FMath::Loge(2.f))) * Falloff;
	return RayOriginTerms * (FMath::Abs(Falloff) > 1e-4f ? LineIntegral : LineIntegralTaylor);
}

// The light the engine lets through a ray from (0, Z0) to (L, Z1), metres, for a fog of component values FD and F based at
// height 0: the camera-side term is the density at the ray's start (FSceneRenderer::InitFogConstants).
float EngineTransmittance(float FD, float F, float Z0M, float Z1M, float LM)
{
	const float D = FD / 1000.f, FalloffPerCm = F / 1000.f;
	const float OriginTerms = D * FMath::Pow(2.f, -FalloffPerCm * Z0M * 100.f);
	return FMath::Pow(2.f, -EngineLineIntegral(FalloffPerCm, (Z1M - Z0M) * 100.f, OriginTerms) * LM * 100.f);
}
} // namespace

bool FContentionWeatherFogUnitsTest::RunTest(const FString&)
{
	const float Sigma = 1.f / 300.f;
	const float FD = UeDensity(Sigma);
	TestEqual(TEXT("round trip"), SigmaOf(FD), Sigma, 1e-7f);
	for (const float L : {50.f, 150.f, 300.f, 900.f})
	{
		const float Engine = EngineTransmittance(FD, UeFalloff(20.f), 0.f, 0.f, L); // a level ray at the fog's height
		TestEqual(FString::Printf(TEXT("engine light through %.0f m = e^(-sigma L)"), L), Engine, FMath::Exp(-Sigma * L), 1e-4f);
		// 7.1: the drawn light never falls below the sim's visibility 1 - k L.
		TestTrue(FString::Printf(TEXT("exp(-kL) >= 1 - kL at %.0f m"), L), FMath::Exp(-Sigma * L) >= 1.f - Sigma * L);
	}
	for (const float H : {20.f, 200.f, 300.f})
	{
		const float F = UeFalloff(H);
		TestEqual(FString::Printf(TEXT("1/e every %.0f m"), H), FMath::Pow(2.f, -(F / 1000.f) * H * 100.f), FMath::Exp(-1.f), 1e-5f);
		TestEqual(TEXT("and back"), FalloffHeightM(F), H, 1e-3f);
		TestEqual(TEXT("SigmaAt at H"), SigmaAt(Sigma, H, H), Sigma * FMath::Exp(-1.f), 1e-8f);
	}
	TestTrue(TEXT("fog's falloff inside the engine's clamp (0..2)"), UeFalloff(20.f) <= 2.f);
	TestTrue(TEXT("dense fog's density inside the engine's clamp (0..10)"), UeDensity(1.f / 120.f * FMath::Exp(2.f / 20.f)) <= 10.f);

	// The cap (7.1): the weather term is what the level's fog leaves of k at 2 m; never negative.
	TestEqual(TEXT("no level fog: all of k"), WeatherSigmaAt2M(Sigma, 0.f), Sigma, 1e-9f);
	TestEqual(TEXT("level fog takes its share"), WeatherSigmaAt2M(Sigma, 0.001f), Sigma - 0.001f, 1e-9f);
	TestEqual(TEXT("level fog alone past k: none"), WeatherSigmaAt2M(0.0005f, 0.001f), 0.f);
	TestEqual(TEXT("a volumetric fog twice as thick: half"), WeatherSigmaAt2M(Sigma, 0.f, 2.f), Sigma * 0.5f, 1e-9f);

	// One term for the level's own second term and the weather's (the street's height fog uses both of its terms).
	const FFogTerm LevelTerm{0.0004f, 500.f};
	const FFogTerm WeatherTerm{0.0037f, 20.f};
	const FFogTerm Alone = CombineTerms(LevelTerm, FFogTerm{0.f, 20.f});
	TestTrue(TEXT("no weather: the level's term unchanged"), Alone.SigmaBase == LevelTerm.SigmaBase && Alone.HeightM == LevelTerm.HeightM);
	const FFogTerm NoLevel = CombineTerms(FFogTerm{0.f, 300.f}, WeatherTerm);
	TestTrue(TEXT("no level term: the weather's"), NoLevel.SigmaBase == WeatherTerm.SigmaBase && NoLevel.HeightM == WeatherTerm.HeightM);
	const FFogTerm Both = CombineTerms(LevelTerm, WeatherTerm);
	const float SumAt2 = SigmaAt(LevelTerm.SigmaBase, LevelTerm.HeightM, 2.f) + SigmaAt(WeatherTerm.SigmaBase, WeatherTerm.HeightM, 2.f);
	TestTrue(TEXT("together: never more than the sum at 2 m (the cap holds)"), SigmaAt(Both.SigmaBase, Both.HeightM, 2.f) <= SumAt2 * 1.000001f);
	TestEqual(TEXT("... and that sum there"), SigmaAt(Both.SigmaBase, Both.HeightM, 2.f), SumAt2, SumAt2 * 1e-3f);
	TestTrue(TEXT("the height between the two"), Both.HeightM > WeatherTerm.HeightM && Both.HeightM < LevelTerm.HeightM);

	// The slant integral against a numeric sum along the ray.
	const float H = 20.f, Height = 40.f, Slant = 70.f, Ground = 0.004f;
	double Sum = 0.0;
	constexpr int32 Steps = 20000;
	for (int32 I = 0; I < Steps; ++I)
	{
		const double Z = Height * (I + 0.5) / Steps;
		Sum += Ground * FMath::Exp(-Z / H) * Slant / Steps;
	}
	TestEqual(TEXT("slant transmittance = numeric"), SlantTransmittance(Ground, H, Height, Slant), static_cast<float>(FMath::Exp(-Sum)), 1e-5f);
	TestEqual(TEXT("slant transmittance = the engine's, camera above looking down"), SlantTransmittance(Ground, H, Height, Slant),
		EngineTransmittance(UeDensity(Ground), UeFalloff(H), Height, 0.f, Slant), 1e-4f);
	TestEqual(TEXT("no fog: all the light"), SlantTransmittance(0.f, H, Height, Slant), 1.f);
	TestEqual(TEXT("rts150 slant"), SlantM(FixedViews[0]), 150.f / FMath::Sin(FMath::DegreesToRadians(48.f)), 1e-3f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionWeatherReadableTest, "Contention.Weather.FixedViewsReadable",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// T-WX-U1's rts150 half (weather.md 7.1): with the shipped data (combat_rules.json sight_m, vfx.json height_falloff_m), the
// weather fog at its cap leaves the focus point at least 0.6 of its light at rts150 and close40, in every preset. The fog
// is at its thickest on the lowest ground, so the views are measured from there.
bool FContentionWeatherReadableTest::RunTest(const FString&)
{
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	ContentionVfx::FConfig Config;
	if (!TestTrue(TEXT("data loads"), Data.ok() && Data.tables.combat.has_value())
		|| !TestTrue(TEXT("vfx.json loads"), ContentionVfx::LoadConfig(Config)))
	{
		return false;
	}
	const simcore::WeatherRules& Rules = Data.tables.combat->weather;
	TestEqual(TEXT("seven presets"), static_cast<int32>(Rules.presets.size()), 7);
	for (const simcore::WeatherPreset& P : Rules.presets)
	{
		const FString Name(UTF8_TO_TCHAR(P.name.c_str()));
		const ContentionVfx::FWeatherLook* Look = Config.Weather.Find(Name);
		TestNotNull(*FString::Printf(TEXT("vfx.json weather.presets.%s"), *Name), Look);
		const float H = Look ? Look->HeightFalloffM : Config.WeatherDefault.HeightFalloffM;
		const float K = static_cast<float>(simcore::weatherPresetValues(P).k);
		const float Ground = K * FMath::Exp(2.f / H); // k at 2 m, so this at the ground
		for (const FFixedView& V : FixedViews)
		{
			const float T = SlantTransmittance(Ground, H, V.HeightM, SlantM(V));
			AddInfo(FString::Printf(TEXT("%s at %s: %.3f"), *Name, V.Name, T));
			TestTrue(FString::Printf(TEXT("%s at %s: %.3f >= 0.6"), *Name, V.Name, T), T >= MinFocusTransmittance);
		}
	}
	TestTrue(TEXT("heavy rain rains fully"), Config.Weather.Contains(TEXT("heavy_rain")) && Config.Weather[TEXT("heavy_rain")].Rain == 1.f);
	TestTrue(TEXT("fog does not rain"), Config.Weather.Contains(TEXT("fog")) && Config.Weather[TEXT("fog")].Rain == 0.f);
	TestTrue(TEXT("rain drops"), Config.RainDrops > 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionWeatherConfigTest, "Contention.Weather.ConfigBlock",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// vfx.json's optional weather block (ContentionVfx.cpp ParseConfig): absent, every default; present with values out of
// range or past a float, each clamped or kept at its default where the file enters.
bool FContentionWeatherConfigTest::RunTest(const FString&)
{
	using ContentionVfx::FConfig;
	using ContentionVfx::FWeatherLook;
	FString Error;
	FConfig Bare;
	if (TestTrue(TEXT("no weather block parses"), ContentionVfx::ParseConfig(TEXT("{\"weapon_classes\": {}, \"weapons\": {}}"), Bare, Error)))
	{
		TestEqual(TEXT("no presets"), Bare.Weather.Num(), 0);
		TestEqual(TEXT("default rain drops"), Bare.RainDrops, FConfig().RainDrops);
		TestEqual(TEXT("default dust top"), Bare.Dust.TopM, FConfig().Dust.TopM);
	}
	FConfig Odd;
	const bool bParsed = ContentionVfx::ParseConfig(
		TEXT("{\"weapon_classes\": {}, \"weapons\": {}, \"weather\": {\"rain_drops\": 1e300, \"dust\": {\"top_m\": 1e300, "
			 "\"max_alpha\": 7}, \"presets\": {\"fog\": {\"height_falloff_m\": 1, \"sun_dim\": -2, \"rain\": 1e300}, "
			 "\"haze\": {\"height_falloff_m\": 1e300}, \"bad\": 3}}}"),
		Odd, Error);
	if (TestTrue(TEXT("a weather block parses"), bParsed))
	{
		TestEqual(TEXT("rain_drops past a float: default"), Odd.RainDrops, FConfig().RainDrops);
		TestEqual(TEXT("dust top past a float: default"), Odd.Dust.TopM, FConfig().Dust.TopM);
		TestEqual(TEXT("dust alpha clamped"), Odd.Dust.MaxAlpha, 1.f);
		const FWeatherLook* Fog = Odd.Weather.Find(TEXT("fog"));
		const FWeatherLook* Haze = Odd.Weather.Find(TEXT("haze"));
		if (TestNotNull(TEXT("fog read"), Fog) && TestNotNull(TEXT("haze read"), Haze))
		{
			TestEqual(TEXT("falloff floor"), Fog->HeightFalloffM, 8.f);
			TestEqual(TEXT("sun_dim not negative"), Fog->SunDim, 0.f);
			TestEqual(TEXT("rain past a float: default"), Fog->Rain, FWeatherLook().Rain);
			TestEqual(TEXT("falloff past a float: default"), Haze->HeightFalloffM, FWeatherLook().HeightFalloffM);
		}
		TestNull(TEXT("a preset that is not an object is skipped"), Odd.Weather.Find(TEXT("bad")));
	}
	FConfig Many;
	if (TestTrue(TEXT("a large rain_drops parses"),
			ContentionVfx::ParseConfig(TEXT("{\"weapon_classes\": {}, \"weapons\": {}, \"weather\": {\"rain_drops\": 1e9}}"), Many, Error)))
	{
		TestEqual(TEXT("rain_drops capped"), Many.RainDrops, 20000);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBlastDustLookTest, "Contention.Weather.BlastDustLook",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #1371: the blast dust cloud is drawn darker, greyer and thinner than vfx.json's weather.dust, but never invisible: the sim's
// cloud blocks sight, so the player has to see where it is. Its height is the table's.
bool FContentionBlastDustLookTest::RunTest(const FString&)
{
	ContentionVfx::FConfig Config;
	if (!TestTrue(TEXT("vfx.json loads"), ContentionVfx::LoadConfig(Config)))
	{
		return false;
	}
	const ContentionVfx::FSmokeLook& Table = Config.Dust;
	const ContentionVfx::FSmokeLook Drawn = ContentionVfx::BlastDustLook(Table);
	const auto Tan = [](const FLinearColor& C) { return (C.R - C.B) / FMath::Max(C.R, 1e-4f); };
	TestTrue(TEXT("darker"), Drawn.Colour.GetLuminance() < 0.6f * Table.Colour.GetLuminance());
	TestTrue(TEXT("greyer"), Tan(Drawn.Colour) < 0.5f * Tan(Table.Colour));
	TestTrue(TEXT("thinner"), Drawn.MaxAlpha < 0.5f * Table.MaxAlpha);
	TestTrue(TEXT("still drawn"), Drawn.MaxAlpha >= 0.3f);
	TestEqual(TEXT("height kept"), Drawn.TopM, Table.TopM);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionWeatherLookTest, "Contention.Weather.LookFollowsSchedule",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// The look values follow the sim's schedule rule (weather.md 3.2): done -> the preset's; under way -> blended; not started.
bool FContentionWeatherLookTest::RunTest(const FString&)
{
	TMap<FString, ContentionVfx::FWeatherLook> Looks;
	ContentionVfx::FWeatherLook Mist, Fog, Rain;
	Mist.SunDim = 0.25f;
	Mist.HeightFalloffM = 20.f;
	Fog.SunDim = 0.5f;
	Fog.HeightFalloffM = 20.f;
	Rain.SunDim = 0.5f;
	Rain.Rain = 1.f;
	Rain.HeightFalloffM = 200.f;
	Looks.Add(TEXT("mist"), Mist);
	Looks.Add(TEXT("fog"), Fog);
	Looks.Add(TEXT("heavy_rain"), Rain);
	simcore::WeatherConfig C = Schedule("mist", 1000.f);
	AddChange(C, 10.f, "fog", 10.f, 300.f);
	AddChange(C, 30.f, "heavy_rain", 20.f, 600.f);
	const ContentionVfx::FWeatherLook Default;
	TestEqual(TEXT("start"), LookAt(C, 0, Looks, Default).SunDim, 0.25f);
	TestEqual(TEXT("half way to fog"), LookAt(C, Ticks(15.f), Looks, Default).SunDim, 0.375f, 1e-6f);
	TestEqual(TEXT("fog done"), LookAt(C, Ticks(20.f), Looks, Default).SunDim, 0.5f);
	TestEqual(TEXT("before the rain"), LookAt(C, Ticks(29.f), Looks, Default).Rain, 0.f);
	TestEqual(TEXT("rain a quarter in"), LookAt(C, Ticks(35.f), Looks, Default).Rain, 0.25f, 1e-6f);
	TestEqual(TEXT("its falloff blended too"), LookAt(C, Ticks(35.f), Looks, Default).HeightFalloffM, 65.f, 1e-3f);
	TestEqual(TEXT("rain done"), LookAt(C, Ticks(60.f), Looks, Default).Rain, 1.f);
	simcore::WeatherConfig Unknown = Schedule("drizzle", 0.f);
	TestEqual(TEXT("a preset without a look: the default"), LookAt(Unknown, 0, Looks, Default).HeightFalloffM, Default.HeightFalloffM);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionWeatherSliceTest, "Contention.Weather.SliceSchedule",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #940 (from #1066): the game gives the World the scenario's schedule, as simcli --scenario slice does. k = 1/300 at tick 0
// (fog; the change to mist starts at tick 0), 1/1000 at 2,400, 1/2000 from 7,200 with no next change.
bool FContentionWeatherSliceTest::RunTest(const FString&)
{
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	if (!TestTrue(TEXT("map 01 slice starts"), Subsystem->StartBattle(UContentionSimSubsystem::DefaultMap, TEXT("slice"))))
	{
		return false;
	}
	const simcore::World* Sim = Subsystem->GetSim();
	const simcore::WeatherConfig* W = Subsystem->GetWeather();
	if (!TestNotNull(TEXT("sim"), Sim) || !TestNotNull(TEXT("the slice has a schedule"), W))
	{
		return false;
	}
	TestTrue(TEXT("the World has it"), Sim->weather().present);
	TestEqual(TEXT("k at tick 0: fog"), static_cast<float>(Sim->weather().k), 1.f / 300.f, 1e-7f);
	TestEqual(TEXT("the World's start"), FString(UTF8_TO_TCHAR(W->start.c_str())), FString(TEXT("fog")));
	TestEqual(TEXT("k at 2,400: mist"), static_cast<float>(simcore::weatherAt(*W, 2400).k), 1.f / 1000.f, 1e-7f);
	TestEqual(TEXT("k at 7,200: haze"), static_cast<float>(simcore::weatherAt(*W, 7200).k), 1.f / 2000.f, 1e-7f);
	TestNull(TEXT("no change after 7,200"), simcore::nextWeatherChange(*W, 7200));
	// The fire mission's observed preview reads it (weather.md 6): a point some own soldier's eye reaches but none within
	// fog's 300 m is not observed; one within 300 m of a soldier is. The forces spawn on the first step; k is then still
	// within 0.1 % of fog's (sight 300.2 m at tick 2), hence the half-metre margins below.
	Subsystem->Tick(0.1f);
	const simcore::World& World = *Subsystem->GetSim();
	if (!TestTrue(TEXT("the slice has soldiers"), World.soldierCount() > 0))
	{
		return false;
	}
	const simcore::PlayerId Side = World.soldierOwner(0);
	const auto Nearest = [&](simcore::Vec2 P, bool& bInSomeEye) {
		float Best = TNumericLimits<float>::Max();
		bInSomeEye = false;
		for (uint32 O = 0; O < static_cast<uint32>(World.soldierCount()); ++O)
		{
			if (World.soldierOwner(O) != Side || !World.soldierAlive(O) || World.soldierAboard(O) || World.soldierEye(O) <= 0)
			{
				continue;
			}
			const simcore::Vec2 D = World.soldierPosition(O) - P;
			const float Dist = FMath::Sqrt(static_cast<float>(D.x * D.x + D.y * D.y));
			Best = FMath::Min(Best, Dist);
			bInSomeEye = bInSomeEye || Dist <= static_cast<float>(World.soldierEye(O));
		}
		return Best;
	};
	TOptional<simcore::Vec2> Beyond, Within;
	for (uint32 O = 0; O < static_cast<uint32>(World.soldierCount()) && !(Beyond && Within); ++O)
	{
		if (World.soldierOwner(O) != Side || !World.soldierAlive(O))
		{
			continue;
		}
		for (int32 A = 0; A < 24 && !(Beyond && Within); ++A)
		{
			const float Rad = FMath::DegreesToRadians(15.f * A);
			for (const float D : {250.f, 350.f})
			{
				const simcore::Vec2 P = World.soldierPosition(O) + simcore::Vec2{D * FMath::Cos(Rad), D * FMath::Sin(Rad)};
				bool bInEye = false;
				const float Near = Nearest(P, bInEye);
				if (!Beyond && bInEye && Near > 300.5f)
				{
					Beyond = P;
				}
				if (!Within && Near < 299.5f)
				{
					Within = P;
				}
			}
		}
	}
	if (TestTrue(TEXT("a point an eye reaches beyond 300 m of every own soldier"), Beyond.IsSet()))
	{
		TestFalse(TEXT("in fog it is not observed"), ContentionFireMission::ObservedByRange(World, Side, *Beyond));
	}
	if (TestTrue(TEXT("a point within 300 m of an own soldier"), Within.IsSet()))
	{
		TestTrue(TEXT("in fog it is observed"), ContentionFireMission::ObservedByRange(World, Side, *Within));
	}
	// The plain look-dev world has none (no scenario, no -ContentionWeather).
	if (TestTrue(TEXT("look-dev starts"), Subsystem->StartBattle(UContentionSimSubsystem::LookDevMap, TEXT("demo"))))
	{
		TestNull(TEXT("look-dev: no schedule"), Subsystem->GetWeather());
		TestFalse(TEXT("look-dev: no weather in the World"), Subsystem->GetSim()->weather().present);
	}
	return true;
}

#endif
