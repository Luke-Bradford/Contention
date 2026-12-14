#include "ContentionCameraSettings.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Camera;Quit" -unattended
// -nullrhi -nosplash -log

namespace
{
TArray<FContentionZoomBand> TestBands()
{
	return {{TEXT("close"), 10.f, -30.f}, {TEXT("tactical"), 100.f, -50.f}, {TEXT("operational"), 1000.f, -80.f}};
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCameraBandsTest, "Contention.Camera.Bands",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCameraBandsTest::RunTest(const FString&)
{
	const TArray<FContentionZoomBand> Bands = TestBands();
	using namespace ContentionCamera;

	// Pinned outside the range, exact at each band.
	TestEqual(TEXT("below first band"), PitchForHeight(Bands, 1.f), -30.f);
	TestEqual(TEXT("above last band"), PitchForHeight(Bands, 5000.f), -80.f);
	TestEqual(TEXT("at close"), PitchForHeight(Bands, 10.f), -30.f);
	TestEqual(TEXT("at tactical"), PitchForHeight(Bands, 100.f), -50.f);
	TestEqual(TEXT("at operational"), PitchForHeight(Bands, 1000.f), -80.f);
	// Halfway in log height between close and tactical (sqrt(10*100)) is halfway in pitch: smoothstep(0.5) = 0.5.
	TestEqual(TEXT("log midpoint"), PitchForHeight(Bands, FMath::Sqrt(1000.f)), -40.f, 1e-3f);
	// Smoothstep settles into each band: near a band the pitch barely moves.
	TestTrue(TEXT("flat near a band"), FMath::Abs(PitchForHeight(Bands, 105.f) - (-50.f)) < 0.2f);

	// Monotonic: looking further down the higher we go.
	float Prev = PitchForHeight(Bands, 10.f);
	for (float H = 11.f; H <= 1000.f; H *= 1.07f)
	{
		const float P = PitchForHeight(Bands, H);
		if (P > Prev + 1e-4f)
		{
			AddError(FString::Printf(TEXT("pitch rose from %f to %f at %f m"), Prev, P, H));
			break;
		}
		Prev = P;
	}

	TestEqual(TEXT("nearest close"), NearestBand(Bands, 12.f), 0);
	TestEqual(TEXT("nearest tactical"), NearestBand(Bands, 200.f), 1); // log-nearer 100 than 1000
	TestEqual(TEXT("nearest operational"), NearestBand(Bands, 400.f), 2);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCameraZoomTest, "Contention.Camera.Zoom",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCameraZoomTest::RunTest(const FString&)
{
	const TArray<FContentionZoomBand> Bands = TestBands();
	using namespace ContentionCamera;

	TestEqual(TEXT("one notch in"), ZoomHeight(Bands, 100.f, 1.f, 0.2f), 80.f, 1e-3f);
	TestEqual(TEXT("in then out returns"), ZoomHeight(Bands, ZoomHeight(Bands, 100.f, 3.f, 0.2f), -3.f, 0.2f), 100.f,
		1e-2f);
	TestEqual(TEXT("clamped at close"), ZoomHeight(Bands, 11.f, 10.f, 0.2f), 10.f);
	TestEqual(TEXT("clamped at operational"), ZoomHeight(Bands, 900.f, -10.f, 0.2f), 1000.f);
	TestEqual(TEXT("zero notches clamps only"), ZoomHeight(Bands, 5.f, 0.f, 0.2f), 10.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCameraConfigTest, "Contention.Camera.Config",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCameraConfigTest::RunTest(const FString&)
{
	// The shipped Config/DefaultGame.ini must be usable, or the game starts with a frozen camera.
	const FString Problem = GetDefault<UContentionCameraSettings>()->Validate();
	TestTrue(FString::Printf(TEXT("DefaultGame.ini camera settings valid (%s)"), *Problem), Problem.IsEmpty());
	TestTrue(TEXT("pan keys bound"), GetDefault<UContentionCameraSettings>()->PanForwardKeys.Num() > 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCameraValidateTest, "Contention.Camera.Validate",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCameraValidateTest::RunTest(const FString&)
{
	// Each rejection branch of Validate(), on a copy of the shipped settings (NewObject copies the class defaults,
	// which hold the ini values) with one thing broken.
	struct FCase
	{
		const TCHAR* Name;
		TFunction<void(UContentionCameraSettings&)> Break;
	};
	const FCase Cases[] = {
		{TEXT("one band"), [](UContentionCameraSettings& S) { S.Bands.SetNum(1); }},
		{TEXT("no bands"), [](UContentionCameraSettings& S) { S.Bands.Reset(); }},
		{TEXT("zero height"), [](UContentionCameraSettings& S) { S.Bands[0].HeightMetres = 0.f; }},
		{TEXT("not ascending"), [](UContentionCameraSettings& S) { S.Bands[1].HeightMetres = S.Bands[0].HeightMetres; }},
		{TEXT("pitch too shallow"), [](UContentionCameraSettings& S) { S.Bands[0].PitchDegrees = -5.f; }},
		{TEXT("pitch looking up"), [](UContentionCameraSettings& S) { S.Bands[0].PitchDegrees = 10.f; }},
		{TEXT("pitch straight down"), [](UContentionCameraSettings& S) { S.Bands.Last().PitchDegrees = -90.f; }},
		{TEXT("pitch just above -10"), [](UContentionCameraSettings& S) { S.Bands[0].PitchDegrees = -9.9f; }},
		{TEXT("pitch just below -89"), [](UContentionCameraSettings& S) { S.Bands.Last().PitchDegrees = -89.1f; }},
		{TEXT("zoom step 0"), [](UContentionCameraSettings& S) { S.ZoomStepFraction = 0.f; }},
		{TEXT("zoom step 1"), [](UContentionCameraSettings& S) { S.ZoomStepFraction = 1.f; }},
		{TEXT("zoom smoothing"), [](UContentionCameraSettings& S) { S.ZoomSmoothing = 0.f; }},
		{TEXT("pan speed"), [](UContentionCameraSettings& S) { S.PanSpeedPerHeight = -1.f; }},
		{TEXT("rotate speed"), [](UContentionCameraSettings& S) { S.RotateDegreesPerSecond = 0.f; }},
		{TEXT("ground smoothing"), [](UContentionCameraSettings& S) { S.GroundSmoothing = 0.f; }},
		{TEXT("follow smoothing"), [](UContentionCameraSettings& S) { S.FollowSmoothing = 0.f; }},
		{TEXT("bounds"), [](UContentionCameraSettings& S) { S.BoundsHalfExtentMetres = 0.f; }},
		{TEXT("fov 0"), [](UContentionCameraSettings& S) { S.FieldOfView = 0.f; }},
		{TEXT("fov 170"), [](UContentionCameraSettings& S) { S.FieldOfView = 170.f; }},
		{TEXT("edge pan negative"), [](UContentionCameraSettings& S) { S.EdgePanPixels = -1.f; }},
		{TEXT("clearance negative"), [](UContentionCameraSettings& S) { S.ClearanceMetres = -1.f; }},
		{TEXT("eye ground forget 0"), [](UContentionCameraSettings& S) { S.EyeGroundForgetMetres = 0.f; }},
	};
	for (const FCase& Case : Cases)
	{
		UContentionCameraSettings* S = NewObject<UContentionCameraSettings>();
		if (!TestTrue(FString::Printf(TEXT("copy starts valid (%s)"), Case.Name), S->Validate().IsEmpty()))
		{
			return false;
		}
		Case.Break(*S);
		TestFalse(FString::Printf(TEXT("rejects: %s"), Case.Name), S->Validate().IsEmpty());
	}

	// The pitch limits themselves are allowed.
	UContentionCameraSettings* Edge = NewObject<UContentionCameraSettings>();
	Edge->Bands[0].PitchDegrees = -10.f;
	Edge->Bands.Last().PitchDegrees = -89.f;
	TestTrue(TEXT("accepts pitch -10 and -89"), Edge->Validate().IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCameraEyeFloorTest, "Contention.Camera.EyeFloor",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCameraEyeFloorTest::RunTest(const FString&)
{
	using namespace ContentionCamera;
	// A strip of map along X (cm): a 200 m high hill on [0, 100 m), a hole on [100 m, 300 m) where the trace
	// misses, flat ground at 0 beyond. The focus ground is 0 throughout (the focus is down in the valley).
	auto Trace = [](float X, float& OutZ) {
		if (X < 10000.f)
		{
			OutZ = 20000.f;
			return true;
		}
		if (X < 30000.f)
		{
			return false;
		}
		OutZ = 0.f;
		return true;
	};
	const float Clearance = 300.f; // 3 m
	const float Forget = 5000.f;   // 50 m
	const float FocusGround = 0.f;
	FEyeGroundMemory Memory;
	auto Floor = [&](float X) {
		float Z = 0.f;
		const bool bHit = Trace(X, Z);
		return EyeFloorZ(Memory, FVector2D(X, 0.f), bHit, Z, FocusGround, Clearance, Forget);
	};

	TestFalse(TEXT("nothing known at start"), Memory.bKnown);
	TestEqual(TEXT("on the hill: hill + clearance"), Floor(9000.f), 20300.f);
	// Just past the edge, within the forget distance: the hill is still the best guess.
	TestEqual(TEXT("hole near the hill keeps the hill"), Floor(12000.f), 20300.f);
	TestEqual(TEXT("hole within forget distance"), Floor(13900.f), 20300.f);
	// Memory is where the ground was seen (9000), not where the eye last was: drifting on through the hole forgets.
	TestEqual(TEXT("hole past forget distance: focus ground"), Floor(14100.f), 300.f);
	TestFalse(TEXT("forgotten"), Memory.bKnown);
	TestEqual(TEXT("stays forgotten back near the hill"), Floor(12000.f), 300.f);

	// The bug in #87: a long jump (auto-follow) from the hill straight into the middle of the hole.
	Memory = FEyeGroundMemory();
	TestEqual(TEXT("on the hill again"), Floor(5000.f), 20300.f);
	TestEqual(TEXT("long jump into the hole: no stale hill"), Floor(25000.f), 300.f);
	TestEqual(TEXT("ground again past the hole"), Floor(35000.f), 300.f);
	TestTrue(TEXT("known again"), Memory.bKnown);

	// No ground ever seen and no focus ground: no floor.
	Memory = FEyeGroundMemory();
	TestTrue(TEXT("no floor before any ground"),
		EyeFloorZ(Memory, FVector2D::ZeroVector, false, 0.f, -UE_BIG_NUMBER, Clearance, Forget) < -1e30f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCameraEdgePanTest, "Contention.Camera.EdgePan",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCameraEdgePanTest::RunTest(const FString&)
{
	using namespace ContentionCamera;
	TestTrue(TEXT("a player at the mouse"), EdgePanAllowed(12.f, false, false, false));
	TestFalse(TEXT("no edge width"), EdgePanAllowed(0.f, false, false, false));
	TestFalse(TEXT("-ContentionFollow"), EdgePanAllowed(12.f, true, false, false));
	// #461: a capture run has no window, but its viewport still reports the desktop cursor.
	TestFalse(TEXT("-unattended"), EdgePanAllowed(12.f, false, true, false));
	TestFalse(TEXT("-RenderOffScreen"), EdgePanAllowed(12.f, false, false, true));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCameraDemoMoveTest, "Contention.Camera.DemoMove",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCameraDemoMoveTest::RunTest(const FString&)
{
	using namespace ContentionCamera;
	// Smoothstep over the duration: 0 at the start, 0.5 halfway, 1 at the end and after, 0 before.
	TestEqual(TEXT("start"), DemoMoveAlpha(0.f, 4.f), 0.f);
	TestEqual(TEXT("halfway"), DemoMoveAlpha(2.f, 4.f), 0.5f);
	TestEqual(TEXT("end"), DemoMoveAlpha(4.f, 4.f), 1.f);
	TestEqual(TEXT("after"), DemoMoveAlpha(9.f, 4.f), 1.f);
	TestEqual(TEXT("before"), DemoMoveAlpha(-1.f, 4.f), 0.f);
	// Eased: slower than linear near the ends, faster in the middle.
	TestTrue(TEXT("slow start"), DemoMoveAlpha(1.f, 10.f) < 0.1f);
	TestTrue(TEXT("fast middle"), DemoMoveAlpha(6.f, 10.f) > 0.6f);
	// A zero, negative or NaN duration is a jump.
	TestEqual(TEXT("zero duration"), DemoMoveAlpha(0.f, 0.f), 1.f);
	TestEqual(TEXT("negative duration"), DemoMoveAlpha(0.f, -2.f), 1.f);
	TestEqual(TEXT("NaN duration"), DemoMoveAlpha(0.f, NAN), 1.f);
	// Yaw turns the shorter way: 170 -> -170 passes through 180, not 0.
	TestEqual(TEXT("yaw halfway across the seam"), FMath::Abs(LerpYawDegrees(170.f, -170.f, 0.5f)), 180.f, 1e-3f);
	TestEqual(TEXT("yaw plain"), LerpYawDegrees(-90.f, -30.f, 0.5f), -60.f, 1e-3f);
	TestEqual(TEXT("yaw end"), LerpYawDegrees(170.f, -170.f, 1.f), -170.f, 1e-3f);
	TestEqual(TEXT("yaw start"), LerpYawDegrees(170.f, -170.f, 0.f), 170.f, 1e-3f);
	return true;
}

#endif
