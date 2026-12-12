#include "ContentionLightRig.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.LightRig;Quit" -unattended -nullrhi -nosplash -log

// The #705 rigs as data: what makes an overcast and a low-sun preset, and how the tuning keys of Contention.LightRig change them.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionLightRigPresetsTest, "Contention.LightRig.Presets",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionLightRigPresetsTest::RunTest(const FString&)
{
	using namespace ContentionLightRig;
	const FRig& Over = Overcast();
	const FRig& Low = LowSun();
	TestEqual(TEXT("overcast name"), FString(Over.Name), FString(TEXT("overcast")));
	TestEqual(TEXT("low sun name"), FString(Low.Name), FString(TEXT("lowsun")));
	// Low sun: a low, real-sized, strong sun; overcast: a high, wide, weak one (the sun is a diffuse proxy).
	TestTrue(TEXT("low sun is under 20 degrees"), Low.SunPitch < 0.f && Low.SunPitch > -20.f);
	TestTrue(TEXT("overcast sun is higher than the low sun"), -Over.SunPitch > -Low.SunPitch);
	TestTrue(TEXT("overcast sun is a wide source, low sun a real one"), Over.SourceAngle > 5.f && Low.SourceAngle < 1.f);
	TestTrue(TEXT("low sun is much brighter than overcast"), Low.SunLux > 10.f * Over.SunLux);
	// Exposure is fixed (one EV100 per rig, never auto) and the two presets are within a few stops: a card reads about the same in each.
	TestTrue(TEXT("EV100 in the daylight band"), Over.FixedEv > 8.f && Over.FixedEv < 16.f && Low.FixedEv > 8.f && Low.FixedEv < 16.f);
	TestTrue(TEXT("both rigs have a sky"), Over.SkyIntensity > 0.f && Low.SkyIntensity > 0.f && Over.SkyLuminance > 0.f && Low.SkyLuminance > 0.f);
	// An overcast sky is grey: the tint cancels the captured sky's blue (red is the reference, blue the weakest).
	TestTrue(TEXT("overcast sky tint is warm against the blue capture"), Over.SkyTint.R >= Over.SkyTint.G && Over.SkyTint.G >= Over.SkyTint.B);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionLightRigOverridesTest, "Contention.LightRig.Overrides",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionLightRigOverridesTest::RunTest(const FString&)
{
	using namespace ContentionLightRig;
	const FRig Base = LowSun();
	const FRig Tuned = WithOverrides(Base, {TEXT("lowsun"), TEXT("sun=700"), TEXT("pitch=-8"), TEXT("yaw=90"), TEXT("ev=11.5"), TEXT("sky=4"),
		TEXT("skylum=2"), TEXT("tintg=0.5"), TEXT("tintb=0.25"), TEXT("angle=3"), TEXT("shadow=0.4"), TEXT("cloudshadow=0.9"), TEXT("fog=0.01"), TEXT("fogfalloff=0.05"), TEXT("aerial=2"), TEXT("fogr=1"), TEXT("fogg=0.9"), TEXT("fogb=0.8"), TEXT("fogmax=0.7"), TEXT("mie=6"), TEXT("mieabs=3"), TEXT("mieaniso=0.7"), TEXT("miedist=2")});
	TestEqual(TEXT("sun"), Tuned.SunLux, 700.f);
	TestEqual(TEXT("pitch"), Tuned.SunPitch, -8.f);
	TestEqual(TEXT("yaw"), Tuned.SunYaw, 90.f);
	TestEqual(TEXT("ev"), Tuned.FixedEv, 11.5f);
	TestEqual(TEXT("sky"), Tuned.SkyIntensity, 4.f);
	TestEqual(TEXT("skylum"), Tuned.SkyLuminance, 2.f);
	TestEqual(TEXT("tint g"), Tuned.SkyTint.G, 0.5f);
	TestEqual(TEXT("tint b"), Tuned.SkyTint.B, 0.25f);
	TestEqual(TEXT("angle"), Tuned.SourceAngle, 3.f);
	TestEqual(TEXT("shadow"), Tuned.SunShadowAmount, 0.4f);
	TestEqual(TEXT("cloud shadow"), Tuned.CloudShadow, 0.9f);
	TestEqual(TEXT("fog"), Tuned.FogDensity, 0.01f);
	TestEqual(TEXT("fog falloff"), Tuned.FogFalloff, 0.05f);
	TestEqual(TEXT("aerial perspective scale"), Tuned.AerialScale, 2.f);
	TestEqual(TEXT("fog inscatter r"), Tuned.FogInscatter.R, 1.f);
	TestEqual(TEXT("fog inscatter g"), Tuned.FogInscatter.G, 0.9f);
	TestEqual(TEXT("fog inscatter b"), Tuned.FogInscatter.B, 0.8f);
	TestEqual(TEXT("fog max opacity"), Tuned.FogMaxOpacity, 0.7f);
	TestEqual(TEXT("mie scale"), Tuned.MieScale, 6.f);
	TestEqual(TEXT("mie absorption scale"), Tuned.MieAbsorptionScale, 3.f);
	TestEqual(TEXT("mie anisotropy"), Tuned.MieAnisotropy, 0.7f);
	TestEqual(TEXT("mie distribution"), Tuned.MieDistKm, 2.f);
	TestTrue(TEXT("a preset leaves the aerosol to the level"), Base.MieScale < 0.f && Base.MieAbsorptionScale < 0.f && Base.MieAnisotropy < 0.f && Base.MieDistKm < 0.f);
	TestEqual(TEXT("untouched value stays"), Tuned.CloudBottomKm, Base.CloudBottomKm);
	TestTrue(TEXT("a preset leaves the fog colour and max opacity to the level"), Base.FogInscatter.R < 0.f && Base.FogInscatter.G < 0.f && Base.FogInscatter.B < 0.f && Base.FogMaxOpacity < 0.f);
	const FRig OneChannel = WithOverrides(Base, {TEXT("lowsun"), TEXT("fogr=0.5")});
	TestEqual(TEXT("fogr alone sets red"), OneChannel.FogInscatter.R, 0.5f);
	TestTrue(TEXT("fogr alone leaves green and blue to the level"), OneChannel.FogInscatter.G < 0.f && OneChannel.FogInscatter.B < 0.f);

	// A malformed argument or an unknown key changes nothing (each logs a warning, which the test expects).
	AddExpectedError(TEXT("ignoring"), EAutomationExpectedErrorFlags::Contains, 2);
	AddExpectedError(TEXT("unknown key"), EAutomationExpectedErrorFlags::Contains, 1);
	const FRig Same = WithOverrides(Base, {TEXT("lowsun"), TEXT("sun"), TEXT("sun=abc"), TEXT("wind=3")});
	TestEqual(TEXT("malformed sun leaves the preset's"), Same.SunLux, Base.SunLux);
	TestEqual(TEXT("unknown key changes nothing"), Same.SkyIntensity, Base.SkyIntensity);
	// The preset's name (argument 0) is never read as an override.
	TestEqual(TEXT("name kept"), FString(WithOverrides(Base, {TEXT("lowsun")}).Name), FString(TEXT("lowsun")));
	return true;
}

#endif
