#include "ContentionStartZones.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"
#include "simcore/types.h"

#include <limits>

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
	// The outline's material (tools/unreal/setup_zone_line.py): translucent so Opacity fades it (#1309: a masked dither wrote the
	// mark's depth, which darkened the ground round it), on the instanced ribbon. Without it the view logs once and the outlines
	// stay solid until gone_by_s, then go.
	UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Vfx/M_ZoneLine.M_ZoneLine"));
	if (!TestNotNull(TEXT("M_ZoneLine (run tools/unreal/setup_zone_line.py)"), M))
	{
		return false;
	}
	const UMaterial* Base = M->GetMaterial();
	TestEqual(TEXT("translucent"), Base->BlendMode.GetValue(), BLEND_Translucent);
	TestTrue(TEXT("used with instanced static meshes"), Base->GetUsageByFlag(MATUSAGE_InstancedStaticMeshes));
	float Opacity = 0.f;
	TestTrue(TEXT("has an Opacity parameter"), M->GetScalarParameterValue(FName(TEXT("Opacity")), Opacity));
	TestEqual(TEXT("Opacity defaults to solid"), Opacity, 1.f);
	FLinearColor Colour;
	TestTrue(TEXT("has a Color parameter"), M->GetVectorParameterValue(FName(TEXT("Color")), Colour));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionStartZonesDrapeTest, "Contention.StartZones.Drape",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionStartZonesDrapeTest::RunTest(const FString&)
{
	// #1309: an edge is cut into pieces of at most StepM (2 m), each lying on the ground from one point to the next.
	TestEqual(TEXT("Brodek Vale's 1023 m edge: 512 pieces"), PieceCount(1023.f), 512);
	TestEqual(TEXT("a short edge is one piece"), PieceCount(0.5f), 1);
	TestEqual(TEXT("exactly one step: one piece"), PieceCount(2.f), 1);
	TestEqual(TEXT("no length: none"), PieceCount(0.f), 0);
	TestEqual(TEXT("negative: none"), PieceCount(-3.f), 0);
	TestEqual(TEXT("not finite: none"), PieceCount(std::numeric_limits<float>::quiet_NaN()), 0);
	TestEqual(TEXT("a bad step falls back to StepM"), PieceCount(8.f, 0.f), 4);
	TestEqual(TEXT("bounded"), PieceCount(1.0e9f), 100000);
	TestEqual(TEXT("bounded past the int range"), PieceCount(1.0e30f), 100000);
	TestEqual(TEXT("bounded at the largest float"), PieceCount(std::numeric_limits<float>::max()), 100000);

	const float W = 150.f;
	const float T = 2.f;
	const float Lift = 25.f;
	// Flat, along world X: over the line's middle, its underside Lift up, exactly the line's length (no overhang asked).
	const FTransform Flat = Piece(FVector(0.0, 0.0, 100.0), FVector(400.0, 0.0, 100.0), W, T, Lift);
	TestTrue(TEXT("flat: centre"), Flat.GetLocation().Equals(FVector(200.0, 0.0, 126.0), 0.01));
	TestTrue(TEXT("flat: size"), Flat.GetScale3D().Equals(FVector(4.0, 1.5, 0.02), 1e-4));
	TestTrue(TEXT("flat: no turn"), Flat.GetRotation().Equals(FQuat::Identity, 1e-5));

	// Up a 3 m rise over 4 m, heading world -Y: the piece's X axis runs along the line, no roll (its Y axis stays level), and its
	// two ends' centres sit straight above the two points, so the next piece (from To) meets it edge to edge.
	const FVector From(1000.0, 0.0, 0.0);
	const FVector To(1000.0, -400.0, 300.0);
	const FTransform Up = Piece(From, To, W, T, Lift);
	const FVector Along = (To - From).GetSafeNormal();
	TestTrue(TEXT("slope: X along the line"), Up.GetUnitAxis(EAxis::X).Equals(Along, 1e-4));
	TestEqual(TEXT("slope: Y level (no roll)"), Up.GetUnitAxis(EAxis::Y).Z, 0.0, 1e-4);
	TestTrue(TEXT("slope: length 5 m"), Up.GetScale3D().Equals(FVector(5.0, 1.5, 0.02), 1e-4));
	const FVector Lifted(0.0, 0.0, Lift + T * 0.5);
	TestTrue(TEXT("slope: start end over From"), Up.TransformPosition(FVector(-50.0, 0.0, 0.0)).Equals(From + Lifted, 0.01));
	TestTrue(TEXT("slope: far end over To"), Up.TransformPosition(FVector(50.0, 0.0, 0.0)).Equals(To + Lifted, 0.01));
	const FTransform Next = Piece(To, To + FVector(0.0, -400.0, 0.0), W, T, Lift);
	TestTrue(TEXT("slope: the next piece starts where this one ends"),
		Next.TransformPosition(FVector(-50.0, 0.0, 0.0)).Equals(Up.TransformPosition(FVector(50.0, 0.0, 0.0)), 0.01));

	// An edge's first piece reaches back past From by the overhang, its far end unmoved.
	const FTransform First = Piece(From, To, W, T, Lift, W * 0.5f);
	TestTrue(TEXT("overhang: longer by it"), First.GetScale3D().Equals(FVector(5.75, 1.5, 0.02), 1e-4));
	TestTrue(TEXT("overhang: start pushed back"),
		First.TransformPosition(FVector(-50.0, 0.0, 0.0)).Equals(From - Along * (W * 0.5) + Lifted, 0.01));
	TestTrue(TEXT("overhang: far end over To"), First.TransformPosition(FVector(50.0, 0.0, 0.0)).Equals(To + Lifted, 0.01));

	// No length: a W square standing on the point.
	const FTransform Dot = Piece(From, From, W, T, Lift);
	TestTrue(TEXT("no length: square"), Dot.GetScale3D().Equals(FVector(1.5, 1.5, 0.02), 1e-4));
	TestTrue(TEXT("no length: over the point"), Dot.GetLocation().Equals(From + Lifted, 0.01));
	return true;
}

#endif
