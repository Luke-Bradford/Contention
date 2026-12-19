#include "ContentionBrew.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"

#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Brew;Quit" -unattended
// -nullrhi -nosplash -log
// Codex's ammunition fire gas (#1173, tools/art/court/BREW.md): brew.event against values computed by Codex's own Python, what it
// refuses, the fourteen-float payload; and the built material when this project has it.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBrewTest, "Contention.Brew",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionBrewTest::RunTest(const FString&)
{
	using namespace ContentionBrew;
	const float NaN = std::numeric_limits<float>::quiet_NaN();
	const float Inf = std::numeric_limits<float>::infinity();
	TestEqual(TEXT("fourteen floats: Hull907's eleven and three"), Floats, 14);

	// brew.event(t, phase, brewed=True), printed by Python (python -c "import brew; print(brew.event(t, p, brewed=True))" in
	// tools/art/court): frame, angle, scale.
	struct FCase
	{
		float T, Phase, Frame, Angle, Scale;
	};
	const FCase Cases[] = {
		{0.f, 0.19f, 0.f, 1.193805f, -0.8271f},
		{0.5f, 0.19f, 20.211619f, 1.193805f, -0.8271f},
		{1.f, 0.72f, 31.202467f, 4.523893f, 0.9848f},
		{2.f, 0.814f, 44.735093f, 5.114513f, 0.99126f},
		{2.2499f, 0.3f, 46.999045f, 1.884956f, -0.867f},
		{0.4f, 0.5f, 17.915641f, 3.141593f, 0.905f},
		{0.4f, 0.f, 16.682748f, 0.f, -0.81f},
		{0.4f, 1.f, 16.682748f, 6.283185f, 0.81f},
	};
	for (const FCase& C : Cases)
	{
		const FString At = FString::Printf(TEXT("event(%g, %g)"), C.T, C.Phase);
		FBurst E;
		if (TestTrue(At + TEXT(": accepted"), Event(C.T, C.Phase, true, E)))
		{
			TestEqual(At + TEXT(": frame"), E.Frame, C.Frame, 1e-3f);
			TestEqual(At + TEXT(": angle"), E.Angle, C.Angle, 1e-5f);
			TestEqual(At + TEXT(": scale"), E.Scale, C.Scale, 1e-5f);
			TestTrue(At + TEXT(": on"), E.IsOn());
		}
	}
	// Through the burst the frame rises from 0 and stays under the last (empty) frame; angle and scale hold.
	{
		FBurst Prev;
		bool bRising = Event(0.f, 0.37f, true, Prev) && Prev.Frame == 0.f;
		for (int32 I = 1; I < 100 && bRising; ++I)
		{
			FBurst E;
			bRising = Event(I * EndS / 100.f, 0.37f, true, E) && E.Frame > Prev.Frame && E.Frame < Frames - 1
				&& E.Angle == Prev.Angle && E.Scale == Prev.Scale;
			Prev = E;
		}
		TestTrue(TEXT("event: frame rises from 0 below the last frame, angle and scale fixed"), bRising);
	}
	// Off: from EndS on, and for a wreck that did not brew up. Zeros, so a reused slot draws no burst.
	for (const float T : {EndS, EndS + 3.f, 600.f})
	{
		FBurst E{1.f, 1.f, 1.f};
		TestTrue(*FString::Printf(TEXT("event: over at %g s"), T), Event(T, 0.4f, true, E) && E.Frame == 0.f && E.Angle == 0.f
			&& E.Scale == 0.f && !E.IsOn());
	}
	{
		FBurst E{1.f, 1.f, 1.f};
		TestTrue(TEXT("event: not brewed up"), Event(0.05f, 0.4f, false, E) && !E.IsOn() && E.Frame == 0.f && E.Angle == 0.f);
	}
	// Refused as brew.event raises: Out untouched.
	for (const TPair<float, float>& Bad : {TPair<float, float>(-1.f, 0.f), TPair<float, float>(0.f, NaN), TPair<float, float>(2.f, 1.2f),
			 TPair<float, float>(Inf, 0.2f), TPair<float, float>(NaN, 0.2f), TPair<float, float>(0.1f, -0.01f)})
	{
		FBurst E{-7.f, -7.f, -7.f};
		TestFalse(*FString::Printf(TEXT("event: refuses (%g, %g)"), Bad.Key, Bad.Value), Event(Bad.Key, Bad.Value, true, E));
		TestEqual(*FString::Printf(TEXT("event: refused (%g, %g) leaves Out alone"), Bad.Key, Bad.Value), E.Frame, -7.f);
	}
	{
		FBurst E{-7.f, -7.f, -7.f};
		TestFalse(TEXT("event: refuses a bad age before asking whether it brewed"), Event(-1.f, 0.f, false, E));
	}

	// The payload: appended, the hull fire's eleven then BurstFrame, BurstAngle, BurstScale (brew.SLOTS).
	{
		ContentionHullFire::FCue C;
		for (int32 S = 0; S < ContentionHullFire::Floats; ++S)
		{
			C.Controls[S] = 0.1f * (S + 1);
		}
		TArray<float> Out = {-1.f};
		Pack(C, FBurst{20.f, 1.5f, -0.9f}, Out);
		if (TestEqual(TEXT("payload: appended, fourteen"), Out.Num(), 1 + Floats))
		{
			TestEqual(TEXT("payload: Cycle first"), Out[1], 0.1f);
			TestEqual(TEXT("payload: Top eleventh"), Out[ContentionHullFire::Floats], 1.1f);
			TestEqual(TEXT("payload: BurstFrame"), Out[12], 20.f);
			TestEqual(TEXT("payload: BurstAngle"), Out[13], 1.5f);
			TestEqual(TEXT("payload: BurstScale last"), Out[14], -0.9f);
		}
	}

	// The material setup_brew.py builds, when this project has it.
	TestEqual(TEXT("the path setup_brew.py builds"), FString(MaterialPath), FString(TEXT("/Game/Fx/Brew/M_Brew.M_Brew")));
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
		AddInfo(TEXT("material checks skipped: no M_Brew in this project (tools/unreal/setup_brew.py not run here)"));
	}
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
