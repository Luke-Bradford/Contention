#include "ContentionHullFire.h"
#include "ContentionVfx.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"

#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.HullFire;Quit" -unattended
// -nullrhi -nosplash -log
// Codex's hull fire (#907 step 6, tools/art/court/HULL_FIRE.md): the light track, the presenter's levels, hull_fire.cue against
// values computed by Codex's own Python, the payload; and the built material when this project has it.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHullFireTest, "Contention.HullFire",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHullFireTest::RunTest(const FString&)
{
	using namespace ContentionHullFire;
	const float NaN = std::numeric_limits<float>::quiet_NaN();
	const ContentionVfx::FBrewUp Look; // BurnS 150, FadeS 30, CatchS 6
	const float Rise = 6.f;

	// The light track (hull_light.json, generated table).
	TestEqual(TEXT("light: the json's sha256"), LightSha256().Len(), 64);
	if (TestEqual(TEXT("light: 64 frames"), LightTrack().Num(), 64))
	{
		TestEqual(TEXT("light: frame 0 gain"), LightTrack()[0].Gain, 0.994742f);
		TestEqual(TEXT("light: frame 0 rise"), LightTrack()[0].Rise, 0.281721f);
	}

	// Levels: a brew-up burns at once, its smoke top rising at the rise speed to the box's height.
	{
		const FLevels A = LevelsAt(0.f, 0.f, Rise, Look);
		TestTrue(TEXT("levels: alight at 0, flame and oil full, no smoke yet"), A.Heat == 1.f && A.Oil == 1.f && A.TopM == 0.f && A.BottomM == 0.f);
		TestFalse(TEXT("levels: a flame with no smoke yet is drawn"), A.IsEmpty());
		TestEqual(TEXT("levels: top at 1 s"), LevelsAt(1.f, 0.f, Rise, Look).TopM, 6.f);
		TestEqual(TEXT("levels: top clamped to the box"), LevelsAt(10.f, 0.f, Rise, Look).TopM, HeightM);
		const FLevels Fading = LevelsAt(135.f, 0.f, Rise, Look);
		TestEqual(TEXT("levels: half way through the fade"), Fading.Heat, 0.5f, 1e-5f);
		TestEqual(TEXT("levels: oil follows the fire"), Fading.Oil, Fading.Heat);
	}
	// Out: no flame; the smoke still in the column (the mean fire over the last 2.4 s, 1.2 / 30) lifts away.
	{
		TestEqual(TEXT("remaining: a 30 s fade leaves 0.04"), RemainingOil(0.f, Rise, Look), 0.04f, 1e-4f);
		ContentionVfx::FBrewUp Sudden = Look;
		Sudden.FadeS = 0.f;
		TestEqual(TEXT("remaining: a fire that stops at once leaves a full column"), RemainingOil(0.f, Rise, Sudden), 1.f, 1e-5f);
		const FLevels Out = LevelsAt(150.f, 0.f, Rise, Look);
		TestTrue(TEXT("levels: out, no flame"), Out.Heat == 0.f);
		TestEqual(TEXT("levels: out, the remaining smoke"), Out.Oil, 0.04f, 1e-4f);
		TestTrue(TEXT("levels: out, still drawn"), !Out.IsEmpty() && Out.BottomM == 0.f && Out.TopM == HeightM);
		TestEqual(TEXT("levels: the floor rises at the rise speed"), LevelsAt(151.f, 0.f, Rise, Look).BottomM, 6.f);
		TestTrue(TEXT("levels: gone once the floor meets the top"), LevelsAt(152.5f, 0.f, Rise, Look).IsEmpty());
		// A short fire whose column never reached the box's height: the floor stops at the top.
		ContentionVfx::FBrewUp Short = Sudden;
		Short.BurnS = 1.f;
		const FLevels S = LevelsAt(1.5f, 0.f, Rise, Short);
		TestTrue(TEXT("levels: short fire, top still rising, floor under it"), S.TopM == 9.f && S.BottomM == 3.f && S.Oil == 1.f);
	}
	// A knocked-out vehicle: nothing before it catches, then the fire grows (WreckLevels) and the smoke rises from its ignition.
	{
		TestTrue(TEXT("levels: never catches"), LevelsAt(50.f, -1.f, Rise, Look).IsEmpty());
		TestTrue(TEXT("levels: before it catches"), LevelsAt(19.f, 20.f, Rise, Look).IsEmpty());
		const FLevels C = LevelsAt(21.f, 20.f, Rise, Look);
		TestEqual(TEXT("levels: catching, WreckLevels' fire"), C.Heat, ContentionVfx::WreckLevels(21.f, 20.f, Look).Fire);
		TestTrue(TEXT("levels: catching, growing"), C.Heat > 0.f && C.Heat < 1.f);
		TestEqual(TEXT("levels: catching, top from ignition"), C.TopM, 6.f);
		TestTrue(TEXT("levels: NaN age"), LevelsAt(NaN, 0.f, Rise, Look).IsEmpty());
		TestTrue(TEXT("levels: no rise"), LevelsAt(5.f, 0.f, 0.f, Look).IsEmpty());
	}

	// hull_fire.cue, against Codex's Python with the same light track (tools/art/court/hull_fire.py).
	struct FCase
	{
		FVector SocketM;
		float Seconds, Phase;
		FLevels L;
		FVector2f Wind, Sun;
		float Rise;
		FVector Centre, Scale;
		float Controls[Floats];
		FVector Lamp;
		float Power;
	};
	const FCase Cases[] = {
		{FVector(12.5, -40.25, 3.1), 0.f, 0.24f, {1.f, 1.f, 0.f, 14.4f}, FVector2f(0.3f, 0.08f), FVector2f(0.6f, 0.5f), 6.f,
			FVector(12.851, -40.1564, 10.12), FVector(8.82, 8.292, 14.4),
			{0.24f, 1.f, 0.05f, 0.013333f, 1.f, 0.24f, 1.f, 0.6f, 0.5f, 0.f, 14.4f}, FVector(12.546806, -40.237518, 4.036123), 0.982971f},
		{FVector(-7., 3., 1.5), 37.3f, 0.61f, {0.48f, 0.48f, 0.f, 9.f}, FVector2f(-2.598f, 1.5f), FVector2f(0.f, 0.f), 6.f,
			FVector(-10.03966, 4.755, 8.52), FVector(14.3352, 11.7, 14.4),
			{0.792592f, 0.48f, -0.433f, 0.25f, 1.f, 0.526819f, 0.48f, 0.f, 0.f, 0.f, 9.f}, FVector(-7.150286, 3.08677, 1.847082), 0.414139f},
		{FVector(0., 0., 0.), 200.f, 0.999f, {0.f, 0.04f, 4.f, 14.4f}, FVector2f(9.f, -12.f), FVector2f(-0.3f, 0.2f), 3.f,
			FVector(3.3696, -4.4928, 7.02), FVector(15.012, 17.316, 14.4),
			{0.3862f, 0.f, 0.48f, -0.64f, 1.f, 0.62775f, 0.04f, -0.3f, 0.2f, 4.f, 14.4f}, FVector(0.143523, -0.191363, 0.299005), 0.f},
	};
	for (int32 I = 0; I < UE_ARRAY_COUNT(Cases); ++I)
	{
		const FCase& K = Cases[I];
		FCue C;
		if (!TestTrue(FString::Printf(TEXT("cue %d: accepted"), I), Cue(K.SocketM * 100.0, K.Seconds, K.Phase, K.L, K.Wind, K.Rise, K.Sun, C)))
		{
			continue;
		}
		TestTrue(FString::Printf(TEXT("cue %d: centre"), I), C.CentreCm.Equals(K.Centre * 100.0, 0.05));
		TestTrue(FString::Printf(TEXT("cue %d: scale"), I), C.Scale.Equals(K.Scale, 1e-4));
		for (int32 S = 0; S < Floats; ++S)
		{
			// Cycle and Drift come from minutes of game time in float: within 1e-4 of the Python's doubles.
			TestEqual(FString::Printf(TEXT("cue %d: slot %d"), I, S), C.Controls[S], K.Controls[S], 1e-4f);
		}
		TestTrue(FString::Printf(TEXT("cue %d: lamp"), I), C.LampCm.Equals(K.Lamp * 100.0, 0.05));
		TestEqual(FString::Printf(TEXT("cue %d: power"), I), C.Power, K.Power, 1e-4f);
		TestEqual(FString::Printf(TEXT("cue %d: the cube is unrotated"), I), CubeTransform(C).GetRotation(), FQuat::Identity);
	}
	// What cue refuses: Out untouched.
	{
		const FLevels Full{1.f, 1.f, 0.f, HeightM};
		FCue C;
		C.Power = -7.f;
		TestFalse(TEXT("cue: NaN socket"), Cue(FVector(NaN, 0, 0), 0.f, 0.f, Full, FVector2f::ZeroVector, Rise, FVector2f::ZeroVector, C));
		TestFalse(TEXT("cue: negative age"), Cue(FVector::ZeroVector, -1.f, 0.f, Full, FVector2f::ZeroVector, Rise, FVector2f::ZeroVector, C));
		TestFalse(TEXT("cue: phase over 1"), Cue(FVector::ZeroVector, 0.f, 1.5f, Full, FVector2f::ZeroVector, Rise, FVector2f::ZeroVector, C));
		TestFalse(TEXT("cue: no rise"), Cue(FVector::ZeroVector, 0.f, 0.f, Full, FVector2f::ZeroVector, 0.f, FVector2f::ZeroVector, C));
		TestFalse(TEXT("cue: top over the box"), Cue(FVector::ZeroVector, 0.f, 0.f, {1.f, 1.f, 0.f, 15.f}, FVector2f::ZeroVector, Rise,
			FVector2f::ZeroVector, C));
		TestFalse(TEXT("cue: floor over the top"), Cue(FVector::ZeroVector, 0.f, 0.f, {1.f, 1.f, 5.f, 4.f}, FVector2f::ZeroVector, Rise,
			FVector2f::ZeroVector, C));
		TestFalse(TEXT("cue: sun longer than 1"), Cue(FVector::ZeroVector, 0.f, 0.f, Full, FVector2f::ZeroVector, Rise, FVector2f(1.f, 1.f), C));
		TestEqual(TEXT("cue: refused leaves Out alone"), C.Power, -7.f);
		// The lean is capped at MaxLean however hard the wind blows.
		TestTrue(TEXT("cue: a gale"), Cue(FVector::ZeroVector, 0.f, 0.f, Full, FVector2f(40.f, 0.f), Rise, FVector2f::ZeroVector, C));
		TestEqual(TEXT("cue: lean capped"), C.Controls[2], MaxLean, 1e-6f);
	}
	// The payload: appended, in the slot order.
	{
		FCue C;
		for (int32 S = 0; S < Floats; ++S)
		{
			C.Controls[S] = 0.1f * (S + 1);
		}
		TArray<float> Out = {-1.f};
		Pack(C, Out);
		TestEqual(TEXT("payload: appended, eleven"), Out.Num(), 1 + Floats);
		TestEqual(TEXT("payload: Cycle first"), Out[1], 0.1f);
		TestEqual(TEXT("payload: Top last"), Out[Floats], 1.1f);
	}

	// The material setup_hull_fire.py builds, when this project has it.
	TestEqual(TEXT("the path setup_hull_fire.py builds"), FString(MaterialPath), FString(TEXT("/Game/Fx/HullFire/M_HullFire.M_HullFire")));
	if (const UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, MaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		const UMaterial* Base = Mat->GetMaterial_Concurrent();
		TestTrue(TEXT("material: translucent"), Mat->GetBlendMode() == EBlendMode::BLEND_Translucent);
		TestTrue(TEXT("material: unlit"), Mat->GetShadingModels().HasOnlyShadingModel(MSM_Unlit));
		TestTrue(TEXT("material: two-sided"), Mat->IsTwoSided());
		TestTrue(TEXT("material: no depth test (it clips against scene depth)"), Base->bDisableDepthTest != 0);
		TestTrue(TEXT("material: used with instanced meshes"), Base->GetUsageByFlag(MATUSAGE_InstancedStaticMeshes));
	}
	else
	{
		AddInfo(TEXT("material checks skipped: no M_HullFire in this project (tools/unreal/setup_hull_fire.py not run here)"));
	}
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
