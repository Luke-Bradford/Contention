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

#endif
