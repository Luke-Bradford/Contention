#include "ContentionStartZones.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"
#include "simcore/types.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.StartZones;Quit" -unattended
// -nullrhi -nosplash -log
// Start-zone outlines (#1137): shown for the opening only, on vfx.json start_zones' times, and held by a deployment phase (#286).

using namespace ContentionStartZones;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionStartZonesFadeTest, "Contention.StartZones.Fade",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionStartZonesFadeTest::RunTest(const FString&)
{
	// The shipped times: full to 60 s of battle, gone by 90 s.
	FFade Fade;
	Fade.FullUntilS = -1.f; // so a file that did not load cannot pass on the defaults
	if (!TestTrue(TEXT("data/vfx.json loads"), LoadFade(Fade)))
	{
		return false;
	}
	TestEqual(TEXT("full_until_s"), Fade.FullUntilS, 60.f);
	TestEqual(TEXT("gone_by_s"), Fade.GoneByS, 90.f);

	// The battle's clock run forward: full, full, partial, hidden.
	TestEqual(TEXT("0 s: full"), Opacity(Fade, 0.f, 0.f, false), 1.f);
	TestEqual(TEXT("60 s: full"), Opacity(Fade, 60.f, 0.f, false), 1.f);
	const float Mid = Opacity(Fade, 75.f, 0.f, false);
	TestTrue(TEXT("75 s: partial"), Mid > 0.f && Mid < 1.f);
	TestEqual(TEXT("75 s: half way"), Mid, 0.5f, 1e-4f);
	TestEqual(TEXT("90 s: hidden"), Opacity(Fade, 90.f, 0.f, false), 0.f);
	TestEqual(TEXT("later: hidden"), Opacity(Fade, 1800.f, 0.f, false), 0.f);
	float Last = 1.f;
	bool bFalls = true;
	constexpr int32 Hz = static_cast<int32>(simcore::kTicksPerSecond);
	for (int32 Step = 60 * Hz; Step <= 90 * Hz; ++Step) // every sim step from 60 s to 90 s, 90 s included
	{
		const float O = Opacity(Fade, static_cast<float>(Step) / static_cast<float>(Hz), 0.f, false);
		bFalls = bFalls && O <= Last && O >= 0.f;
		Last = O;
	}
	TestTrue(TEXT("never brighter again on the way out"), bFalls);

	// The deployment switch (#286): held, full whatever the time; released at 120 s, the same fade from there.
	TestEqual(TEXT("held at 90 s: full"), Opacity(Fade, 90.f, 0.f, true), 1.f);
	TestEqual(TEXT("held at 1000 s: full"), Opacity(Fade, 1000.f, 0.f, true), 1.f);
	TestEqual(TEXT("released at 120 s, at 180 s: full"), Opacity(Fade, 180.f, 120.f, false), 1.f);
	TestEqual(TEXT("released at 120 s, at 195 s: half"), Opacity(Fade, 195.f, 120.f, false), 0.5f, 1e-4f);
	TestEqual(TEXT("released at 120 s, at 210 s: hidden"), Opacity(Fade, 210.f, 120.f, false), 0.f);
	TestEqual(TEXT("a time before the release counts as the release"), Opacity(Fade, 100.f, 120.f, false), 1.f);

	// No fade (gone_by_s = full_until_s): a cut, never a divide by zero.
	const FFade Cut{30.f, 30.f};
	TestEqual(TEXT("cut: at the time, full"), Opacity(Cut, 30.f, 0.f, false), 1.f);
	TestEqual(TEXT("cut: just after, hidden"), Opacity(Cut, 30.01f, 0.f, false), 0.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionStartZonesParseTest, "Contention.StartZones.Parse",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionStartZonesParseTest::RunTest(const FString&)
{
	FString Error;
	{
		FFade F;
		TestTrue(TEXT("no block: fine"), ParseFade(TEXT("{\"version\": 1}"), F, Error));
		TestEqual(TEXT("no block: default full"), F.FullUntilS, 60.f);
		TestEqual(TEXT("no block: default gone"), F.GoneByS, 90.f);
	}
	{
		FFade F;
		TestTrue(TEXT("a block"), ParseFade(TEXT("{\"start_zones\": {\"full_until_s\": 20, \"gone_by_s\": 45}}"), F, Error));
		TestEqual(TEXT("its full"), F.FullUntilS, 20.f);
		TestEqual(TEXT("its gone"), F.GoneByS, 45.f);
	}
	{
		FFade F;
		TestTrue(TEXT("gone before full"), ParseFade(TEXT("{\"start_zones\": {\"full_until_s\": 50, \"gone_by_s\": 10}}"), F, Error));
		TestEqual(TEXT("gone raised to full: a cut"), F.GoneByS, 50.f);
	}
	{
		FFade F;
		TestTrue(TEXT("out of range"), ParseFade(TEXT("{\"start_zones\": {\"full_until_s\": -5, \"gone_by_s\": 1e300}}"), F, Error));
		TestEqual(TEXT("negative clamped to 0"), F.FullUntilS, 0.f);
		TestEqual(TEXT("past a float clamped to an hour"), F.GoneByS, 3600.f);
	}
	{
		FFade F;
		TestFalse(TEXT("a block that is not an object"), ParseFade(TEXT("{\"start_zones\": 5}"), F, Error));
		TestFalse(TEXT("not JSON"), ParseFade(TEXT("start_zones"), F, Error));
		TestEqual(TEXT("a failed parse keeps the defaults"), F.FullUntilS, 60.f);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionStartZonesMaterialTest, "Contention.StartZones.Material",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionStartZonesMaterialTest::RunTest(const FString&)
{
	// The outline's material (tools/unreal/setup_zone_line.py): masked so Opacity can dither it out, on the instanced kerb.
	// Without it the view logs once and the outlines stay solid until gone_by_s, then go.
	UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Vfx/M_ZoneLine.M_ZoneLine"));
	if (!TestNotNull(TEXT("M_ZoneLine (run tools/unreal/setup_zone_line.py)"), M))
	{
		return false;
	}
	const UMaterial* Base = M->GetMaterial();
	TestEqual(TEXT("masked"), Base->BlendMode.GetValue(), BLEND_Masked);
	TestTrue(TEXT("used with instanced static meshes"), Base->GetUsageByFlag(MATUSAGE_InstancedStaticMeshes));
	float Opacity = 0.f;
	TestTrue(TEXT("has an Opacity parameter"), M->GetScalarParameterValue(FName(TEXT("Opacity")), Opacity));
	TestEqual(TEXT("Opacity defaults to solid"), Opacity, 1.f);
	FLinearColor Colour;
	TestTrue(TEXT("has a Color parameter"), M->GetVectorParameterValue(FName(TEXT("Color")), Colour));
	return true;
}

#endif
