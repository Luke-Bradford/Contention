#include "ContentionStreetShots.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.StreetShots;Quit" -unattended
// -nullrhi -nosplash -log

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionStreetShotEyeTest, "Contention.StreetShots.Eye",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// The eye stands Height above the focus and looks back at it down the shot's pitch and yaw: south of it (world +Y) for a
// north-looking (-90 degree) shot.
bool FContentionStreetShotEyeTest::RunTest(const FString&)
{
	using namespace ContentionStreetShots;
	TestEqual(TEXT("three shots, keys 1 to 3"), ShotCount, 3);
	for (const FShot& Shot : Shots)
	{
		const FVector Eye = EyeOffsetCm(Shot);
		TestEqual(FString::Printf(TEXT("%s: height"), Shot.Name), Eye.Z, static_cast<double>(Shot.HeightMetres) * 100.0, 0.5);
		const FRotator Look = (-Eye).Rotation(); // from the eye to the focus
		TestEqual(FString::Printf(TEXT("%s: pitch"), Shot.Name), static_cast<float>(Look.Pitch), Shot.PitchDegrees, 0.01f);
		TestEqual(FString::Printf(TEXT("%s: yaw"), Shot.Name), static_cast<float>(Look.Yaw), Shot.YawDegrees, 0.01f);
	}
	// The concept shot at 26 m and -11 degrees stands 26 / tan 11 = 133.8 m back on the ground.
	TestEqual(TEXT("concept: 133.8 m back"), EyeOffsetCm(Shots[0]).Y, 26.0 * 100.0 / FMath::Tan(FMath::DegreesToRadians(11.0)), 1.0);
	TestTrue(TEXT("concept: south of the focus"), EyeOffsetCm(Shots[0]).Y > 0.0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionStreetShotTableTest, "Contention.StreetShots.Table",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// The capture schedule (tools/unreal/run_street_shots.ps1) holds the same three views as console commands; this reads it
// and checks every focus, yaw, height and pitch of the table is in it. The rts150 height and pitch are the
// Contention.CameraPreset rts150 preset's, so only its name is looked for.
bool FContentionStreetShotTableTest::RunTest(const FString&)
{
	using namespace ContentionStreetShots;
	FString Schedule;
	const FString Path = FPaths::Combine(FPaths::ProjectDir(), TEXT("tools/unreal/run_street_shots.ps1"));
	if (!TestTrue(FString::Printf(TEXT("read %s"), *Path), FFileHelper::LoadFileToString(Schedule, *Path)))
	{
		return false;
	}
	auto Num = [](float V) { return FString::SanitizeFloat(V, 0); };
	for (const FShot& Shot : Shots)
	{
		const FString Look = FString::Printf(TEXT("Contention.CameraLook %s %s %s"), *Num(Shot.FocusXMetres), *Num(Shot.FocusYMetres),
			*Num(Shot.YawDegrees));
		TestTrue(FString::Printf(TEXT("%s: schedule has `%s`"), Shot.Name, *Look), Schedule.Contains(Look));
		if (FCString::Strcmp(Shot.Name, TEXT("rts150")) == 0)
		{
			TestTrue(TEXT("rts150: schedule uses the preset"), Schedule.Contains(TEXT("Contention.CameraPreset rts150")));
			TestEqual(TEXT("rts150: the preset's height"), Shot.HeightMetres, 150.f);
			TestEqual(TEXT("rts150: the preset's pitch"), Shot.PitchDegrees, -48.f);
			continue;
		}
		const FString Height = FString::Printf(TEXT("Contention.CameraHeight %s"), *Num(Shot.HeightMetres));
		const FString Pitch = FString::Printf(TEXT("Contention.CameraPitch %s"), *Num(Shot.PitchDegrees));
		TestTrue(FString::Printf(TEXT("%s: schedule has `%s`"), Shot.Name, *Height), Schedule.Contains(Height));
		TestTrue(FString::Printf(TEXT("%s: schedule has `%s`"), Shot.Name, *Pitch), Schedule.Contains(Pitch));
	}
	return true;
}

#endif
