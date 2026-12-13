#include "ContentionCrownFade.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.CrownFade;Quit" -unattended
// -nullrhi -nosplash -log
// Crown fade (#309, map01-dressing.md 2.7): which crowns hide a unit from the camera, the search window, the fade's pace, and
// the see-through material the view swaps in.

using namespace ContentionCrownFade;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCrownFadeGeometryTest, "Contention.CrownFade.Geometry",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCrownFadeGeometryTest::RunTest(const FString&)
{
	const FRules R;
	// A mesh 4 m by 6 m across and 10 m tall standing on z = 0, drawn 1.5 times its size: 15 m tall, crown radius
	// 0.5 x 9 m x CrownWidth.
	{
		const FBox Mesh(FVector(-200.f, -300.f, 0.f), FVector(200.f, 300.f, 1000.f));
		const FCrown C = CrownOf(Mesh, FTransform(FQuat(FVector::UpVector, 0.7f), FVector(100.f, 200.f, 50.f), FVector(1.5f)), R);
		TestEqual(TEXT("height from the mesh's top and the scale"), C.HeightCm, 1500.f, 0.01f);
		TestEqual(TEXT("radius from the wider side"), C.RadiusCm, 0.5f * 900.f * R.CrownWidth, 0.01f);
		TestTrue(TEXT("foot at the instance"), C.Foot.Equals(FVector(100.f, 200.f, 50.f)));
		TestEqual(TEXT("an empty box has no crown"), CrownOf(FBox(ForceInit), FTransform::Identity, R).HeightCm, 0.f);
	}

	// A 15 m tree with a 4 m crown at the origin; the camera 100 m back along -X and 100 m up (the ref100 preset's 45 degrees).
	FCrown Tree;
	Tree.Foot = FVector::ZeroVector;
	Tree.HeightCm = 1500.f;
	Tree.RadiusCm = 400.f;
	const FVector Camera(-10000.f, 0.f, 10000.f);
	const FVector Behind(1000.f, 0.f, 120.f);    // 10 m behind the tree, seen from the camera
	const FVector InFront(-1000.f, 0.f, 120.f);  // 10 m in front of it
	const FVector Beside(1000.f, 2000.f, 120.f); // 10 m behind, 20 m to the side
	const FVector Under(100.f, 0.f, 120.f);      // under the crown
	const FVector FarBehind(4000.f, 0.f, 120.f); // 40 m behind: the line has climbed over the top
	TestTrue(TEXT("a man behind the crown is hidden"), Hides(Camera, Behind, Tree, R));
	TestFalse(TEXT("a man in front of the tree is not"), Hides(Camera, InFront, Tree, R));
	TestFalse(TEXT("a man well to the side is not"), Hides(Camera, Beside, Tree, R));
	TestTrue(TEXT("a man under the crown is hidden"), Hides(Camera, Under, Tree, R));
	TestFalse(TEXT("a man far behind is seen over the top"), Hides(Camera, FarBehind, Tree, R));
	TestTrue(TEXT("a camera straight overhead: a man under the crown"), Hides(FVector(100.f, 0.f, 15000.f), Under, Tree, R));
	TestFalse(TEXT("a camera straight overhead: a man beside the crown"), Hides(FVector(1000.f, 0.f, 15000.f), Behind, Tree, R));
	// The trunk does not count: the line toward a camera at the man's own height passes under the crown.
	TestFalse(TEXT("level with the man, under the crown's base"), Hides(FVector(-10000.f, 0.f, 120.f), Behind, Tree, R));
	TestTrue(TEXT("level with the man, inside the crown's height"), Hides(FVector(-10000.f, 0.f, 800.f), FVector(1000.f, 0.f, 800.f), Tree, R));
	// The margin: a man 1 m outside the crown's edge, the line passing beside the axis, is still hidden; 3 m outside is not.
	TestTrue(TEXT("within the margin"), Hides(Camera, FVector(1000.f, Tree.RadiusCm + 100.f, 120.f), Tree, R));
	TestFalse(TEXT("outside the margin"), Hides(Camera, FVector(1000.f, Tree.RadiusCm + 300.f, 120.f), Tree, R));
	FCrown NoCrown = Tree;
	NoCrown.RadiusCm = 0.f;
	TestFalse(TEXT("a tree with no crown hides nothing"), Hides(Camera, Behind, NoCrown, R));

	// The window toward the camera holds every crown that can hide the man, and not the ones behind him.
	{
		const FBox2D W = Window(Camera, Behind, Tree.RadiusCm, R);
		TestTrue(TEXT("window: the hiding tree"), W.IsInside(FVector2D(0.f, 0.f)));
		TestTrue(TEXT("window: the man's own spot"), W.IsInside(FVector2D(Behind.X, Behind.Y)));
		TestFalse(TEXT("window: not 20 m behind the man"), W.IsInside(FVector2D(Behind.X + 2000.f, 0.f)));
		// The line climbs MaxRiseCm, then stops: that far along it toward the camera, then the pad.
		const double Along = R.MaxRiseCm / (Camera.Z - Behind.Z);
		TestEqual(TEXT("window: reaches MaxRiseCm toward the camera"), W.Min.X,
			Behind.X + Along * (Camera.X - Behind.X) - Tree.RadiusCm - R.MarginCm, 1.0);
		const FBox2D Low = Window(FVector(-10000.f, 0.f, 500.f), Behind, Tree.RadiusCm, R);
		TestEqual(TEXT("window: a low camera, all the way to it"), Low.Min.X, -10000.0 - Tree.RadiusCm - R.MarginCm, 1.0);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCrownFadeOpacityTest, "Contention.CrownFade.Opacity",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCrownFadeOpacityTest::RunTest(const FString&)
{
	const FRules R;
	const float Half = R.FadeSeconds * 0.5f;
	TestEqual(TEXT("half the fade time: half way down"), StepOpacity(1.f, true, Half, R), 1.f - 0.5f * (1.f - R.FadedOpacity), 1e-4f);
	TestEqual(TEXT("never below the faded opacity"), StepOpacity(1.f, true, 10.f, R), R.FadedOpacity, 1e-6f);
	TestEqual(TEXT("back up when nobody is behind it"), StepOpacity(R.FadedOpacity, false, Half, R), R.FadedOpacity + 0.5f * (1.f - R.FadedOpacity), 1e-4f);
	TestEqual(TEXT("never above solid"), StepOpacity(0.9f, false, 10.f, R), 1.f, 1e-6f);
	TestEqual(TEXT("no time, no change"), StepOpacity(0.5f, true, 0.f, R), 0.5f, 1e-6f);
	FRules Instant = R;
	Instant.FadeSeconds = 0.f;
	TestEqual(TEXT("no fade time: at once"), StepOpacity(1.f, true, 0.016f, Instant), R.FadedOpacity, 1e-6f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCrownFadeMaterialTest, "Contention.CrownFade.Material",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCrownFadeMaterialTest::RunTest(const FString&)
{
	// The see-through copy's material (tools/unreal/setup_crown_fade.py): masked, so the crown can dither, and usable on the
	// instanced Nanite tree meshes the view swaps it onto. Without it the view logs once and every crown stays solid.
	UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Environment/Dressing/M_CrownFade.M_CrownFade"));
	if (!TestNotNull(TEXT("M_CrownFade (run tools/unreal/setup_crown_fade.py)"), M))
	{
		return false;
	}
	const UMaterial* Base = M->GetMaterial();
	TestEqual(TEXT("masked"), Base->BlendMode.GetValue(), BLEND_Masked);
	TestTrue(TEXT("two-sided (twigs and cards are seen from both sides)"), Base->IsTwoSided());
	TestTrue(TEXT("used with instanced static meshes"), Base->GetUsageByFlag(MATUSAGE_InstancedStaticMeshes));
	TestTrue(TEXT("used with Nanite (the tree meshes are Nanite)"), Base->GetUsageByFlag(MATUSAGE_Nanite));
	return true;
}

#endif
