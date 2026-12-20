#include "ContentionTreeSwap.h"
#include "ContentionValeBough.h"
#include "Engine/StaticMesh.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>/Contention.uproject -ExecCmds="Automation RunTests Contention.ValeBough;Quit" -unattended
// -nullrhi -nosplash -log
// Codex's Bough916Kit on Brodek Vale (#1176): which meshes the kit replaces, the folded piece of a lying tree, the height kept,
// the slope a lying tree follows, and (when the kit is imported) that a folded crown rests on flat ground where a rigid one is buried.

using namespace ContentionValeBough;

namespace
{
// The view's lying transform (ContentionMapViewTrees.cpp DrawTreeState calls the same function), the foot on ground at z = 0.
FTransform LyingAt(float YawDeg, float HeightM, float MeshHeightCm, float LengthM, const FQuat& Tilt)
{
	return ContentionTrees::LyingTransform(FVector(0.0, 0.0, -ContentionTrees::FootSinkCm), YawDeg, HeightM, MeshHeightCm, LengthM, Tilt);
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionValeBoughNamesTest, "Contention.ValeBough.Names",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionValeBoughNamesTest::RunTest(const FString&)
{
	// The kit replaces the dressing's birch, alder, oak, pine, shrubs and grass; nothing else.
	for (const TCHAR* N : {TEXT("tree_birch_0"), TEXT("tree_birch_2"), TEXT("tree_alder_0"), TEXT("tree_oak_1"), TEXT("tree_pine_2"),
			 TEXT("shrub_1"), TEXT("grass_0")})
	{
		TestEqual(*FString::Printf(TEXT("%s is the kit's"), N), KitName(N), FName(*(FString(TEXT("bough_")) + N)));
	}
	for (const TCHAR* N : {TEXT("tree_hornbeam_0"), TEXT("tree_lime_1"), TEXT("tree_fruit_0"), TEXT("tree_willow_0"), TEXT("snag_0"),
			 TEXT("stump_1"), TEXT("winter_maple"), TEXT("tree_oak_2"), TEXT("hedge_0"), TEXT("reeds_0"), TEXT("bough_tree_oak_0")})
	{
		TestTrue(*FString::Printf(TEXT("%s is not in the kit"), N), KitName(N).IsNone());
	}
	TestTrue(TEXT("a kit name"), IsKit(TEXT("bough_tree_oak_0")) && IsKit(TEXT("bough_tree_oak_0_down")));
	TestFalse(TEXT("a dressing name is not"), IsKit(TEXT("tree_oak_0")));
	TestEqual(TEXT("path"), MeshPath(TEXT("bough_tree_oak_0")), FString(TEXT("/Game/Environment/Vale/Bough/SM_tree_oak_0.SM_tree_oak_0")));
	TestEqual(TEXT("folded path"), MeshPath(TEXT("bough_tree_pine_1_down")),
		FString(TEXT("/Game/Environment/Vale/Bough/SM_tree_pine_1_down.SM_tree_pine_1_down")));
	TestTrue(TEXT("no path for a dressing name"), MeshPath(TEXT("tree_oak_0")).IsEmpty());
	// A kit tree lies folded; a shrub never lies; everything else keeps the original fallback (its own mesh).
	TestEqual(TEXT("kit tree lies folded"), LyingMesh(TEXT("bough_tree_birch_1")), FName(TEXT("bough_tree_birch_1_down")));
	TestEqual(TEXT("folded stays folded"), LyingMesh(TEXT("bough_tree_birch_1_down")), FName(TEXT("bough_tree_birch_1_down")));
	TestEqual(TEXT("kit shrub unchanged"), LyingMesh(TEXT("bough_shrub_0")), FName(TEXT("bough_shrub_0")));
	TestEqual(TEXT("street model unchanged"), LyingMesh(TEXT("winter_maple")), FName(TEXT("winter_maple")));
	TestEqual(TEXT("dressing tree unchanged"), LyingMesh(TEXT("tree_oak_0")), FName(TEXT("tree_oak_0")));
	// The height a kit mesh is drawn to is the dressing mesh's at the same scale.
	TestEqual(TEXT("keep height"), KeepHeight(1300.f, 1540.f), 1300.f / 1540.f);
	TestEqual(TEXT("unknown height: unchanged"), KeepHeight(0.f, 1540.f), 1.f);
	TestEqual(TEXT("unknown kit height: unchanged"), KeepHeight(1300.f, 0.f), 1.f);

	TestEqual(TEXT("tree base"), BaseRadiusCm(TEXT("bough_tree_pine_2")), 50.f);
	TestEqual(TEXT("shrub base"), BaseRadiusCm(TEXT("bough_shrub_1")), 30.f);
	TestEqual(TEXT("grass base"), BaseRadiusCm(TEXT("bough_grass_0")), 20.f);
	TestEqual(TEXT("folded piece: not standing"), BaseRadiusCm(TEXT("bough_tree_oak_0_down")), 0.f);
	TestEqual(TEXT("not the kit"), BaseRadiusCm(TEXT("tree_oak_0")), 0.f);

	// Seating on a slope: the ground falls 0.25 m per metre toward -x, so a 0.4 m ring's lowest point is 0.1 m below its centre.
	const auto Slope = [](float X, float) { return 10.f + 0.25f * X; };
	TestEqual(TEXT("slope: seated on the downhill side"), LowestOnRingM(FVector2f(4.f, 2.f), 0.4f, Slope), 10.9f, 1e-4f);
	TestEqual(TEXT("flat: seated at the centre"), LowestOnRingM(FVector2f(4.f, 2.f), 0.4f, [](float, float) { return 3.f; }), 3.f);
	TestEqual(TEXT("no radius: the centre"), LowestOnRingM(FVector2f(4.f, 2.f), 0.f, Slope), 11.f, 1e-4f);
	const auto Pit = [](float X, float Y) { return FMath::Abs(X) < 0.01f && FMath::Abs(Y - 2.4f) < 0.01f ? -1.f : 0.f; };
	TestEqual(TEXT("a dip on the ring's +y point"), LowestOnRingM(FVector2f(0.f, 2.f), 0.4f, Pit), -1.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionValeBoughTiltTest, "Contention.ValeBough.Tilt",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionValeBoughTiltTest::RunTest(const FString&)
{
	TestTrue(TEXT("flat ground: no tilt"), GroundTilt(30.f, 0.f, 10.f, 0.f, 6.f).Equals(FQuat::Identity, 1e-6));
	TestTrue(TEXT("no distance: no tilt"), GroundTilt(30.f, 1.f, 0.f, 1.f, 0.f).Equals(FQuat::Identity, 1e-6));
	for (int32 Dir = 0; Dir < 8; ++Dir)
	{
		const float Yaw = ContentionTrees::DirYawDeg(Dir);
		// Uphill along the fall (10 %): the trunk's top rises with the ground.
		const FQuat Up = GroundTilt(Yaw, 1.f, 10.f, 0.f, 6.f);
		const FVector Top = (Up * ContentionTrees::LyingRotation(Yaw)).RotateVector(FVector::UpVector);
		TestEqual(*FString::Printf(TEXT("dir %d: top rises 10 %%"), Dir), Top.Z / FVector2D(Top.X, Top.Y).Size(), 0.1, 1e-4);
		// The trunk still points the sim's way (world x east, world y south).
		const FVector2D Way(FMath::Cos(FMath::DegreesToRadians(Yaw)), -FMath::Sin(FMath::DegreesToRadians(Yaw)));
		TestEqual(*FString::Printf(TEXT("dir %d: same way"), Dir), FVector2D(Top.X, Top.Y).GetSafeNormal().Dot(Way), 1.0, 1e-4);
		// Rising to the left (5 %): the crown's ground side (local +X, turned down) leans with it; the trunk stays level.
		const FQuat Side = GroundTilt(Yaw, 0.f, 10.f, 0.6f, 12.f);
		const FVector Trunk = (Side * ContentionTrees::LyingRotation(Yaw)).RotateVector(FVector::UpVector);
		TestEqual(*FString::Printf(TEXT("dir %d: trunk level across"), Dir), Trunk.Z, 0.0, 1e-4);
		const FVector Normal = Side.RotateVector(FVector::UpVector);
		const FVector2D Left(-FMath::Sin(FMath::DegreesToRadians(Yaw)), -FMath::Cos(FMath::DegreesToRadians(Yaw)));
		TestEqual(*FString::Printf(TEXT("dir %d: ground rises to the left"), Dir), -FVector2D(Normal.X, Normal.Y).Dot(Left) / Normal.Z, 0.05,
			1e-4);
	}
	// A bank is not a plane: at most MaxTiltDeg.
	const FVector Steep = GroundTilt(0.f, 10.f, 10.f, 0.f, 6.f).RotateVector(FVector::UpVector);
	TestEqual(TEXT("tilt capped"), FMath::RadiansToDegrees(FMath::Acos(Steep.Z)), static_cast<double>(MaxTiltDeg), 1e-3);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionValeBoughContactTest, "Contention.ValeBough.Contact",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionValeBoughContactTest::RunTest(const FString&)
{
	// A folded crown's ground side is 0.05 of its height less 5 cm from its axis (bough_export.down): flat on the ground under the
	// view's transform, whichever way it lies. A rigid crown 4 m deep on that side is buried.
	const float H = 15.4f, MeshCm = H * 100.f;
	const FBox Folded(FVector(-560.0, -697.0, -9.0), FVector(0.05 * MeshCm - 5.0, 797.0, MeshCm));
	const FBox Rigid(FVector(-591.0, -630.0, -9.0), FVector(723.0, 797.0, MeshCm));
	const auto Flat = [](double, double) { return 0.f; };
	for (int32 Dir = 0; Dir < 8; ++Dir)
	{
		float Lo = 0.f, Hi = 0.f;
		LyingContactCm(Folded, LyingAt(ContentionTrees::DirYawDeg(Dir), H, MeshCm, H, FQuat::Identity), Flat, Lo, Hi);
		TestEqual(*FString::Printf(TEXT("dir %d: folded crown on flat ground (lowest)"), Dir), Lo, 0.f, 0.05f);
		TestEqual(*FString::Printf(TEXT("dir %d: folded crown on flat ground (highest)"), Dir), Hi, 0.f, 0.05f);
		LyingContactCm(Rigid, LyingAt(ContentionTrees::DirYawDeg(Dir), H, MeshCm, H, FQuat::Identity), Flat, Lo, Hi);
		TestTrue(*FString::Printf(TEXT("dir %d: a rigid crown is buried"), Dir), Lo < -600.f);
	}
	// On a 12 % slope down the fall, the untilted crown hangs over the ground by the end; tilted it rests on it.
	const float Yaw = ContentionTrees::DirYawDeg(2); // north: world -Y
	const auto Slope = [](double, double Y) { return static_cast<float>(0.12 * Y); }; // falls 12 cm a metre toward -Y (north)
	float Lo = 0.f, Hi = 0.f;
	LyingContactCm(Folded, LyingAt(Yaw, H, MeshCm, H, FQuat::Identity), Slope, Lo, Hi);
	TestTrue(TEXT("untilted on a slope: hangs"), Hi > 150.f);
	LyingContactCm(Folded, LyingAt(Yaw, H, MeshCm, H, GroundTilt(Yaw, -0.12f * 10.f, 10.f, 0.f, 6.f)), Slope, Lo, Hi);
	TestTrue(TEXT("tilted on a slope: rests"), Lo > -5.f && Hi < 5.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionValeBoughAssetsTest, "Contention.ValeBough.Assets",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionValeBoughAssetsTest::RunTest(const FString&)
{
	// The imported kit (tools/unreal/import_vale_bough.py): every folded piece is as tall as its standing tree, and lies on flat
	// ground at the view's transform at three tree heights. Skipped (with a note) where the kit is not imported.
	const TCHAR* Trees[] = {TEXT("tree_birch_0"), TEXT("tree_birch_1"), TEXT("tree_birch_2"), TEXT("tree_alder_0"), TEXT("tree_oak_0"),
		TEXT("tree_oak_1"), TEXT("tree_pine_0"), TEXT("tree_pine_1"), TEXT("tree_pine_2")};
	for (const TCHAR* T : Trees)
	{
		const FName Kit = KitName(T);
		const UStaticMesh* Standing = LoadObject<UStaticMesh>(nullptr, *MeshPath(Kit), nullptr, LOAD_NoWarn | LOAD_Quiet);
		const UStaticMesh* Down = LoadObject<UStaticMesh>(nullptr, *MeshPath(LyingMesh(Kit)), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Standing || !Down)
		{
			// A checkout with Vale's other assets must have the kit too; one without Vale's Content skips (CI has no Content/).
			if (FPaths::DirectoryExists(FPaths::ProjectContentDir() / TEXT("Environment/Vale")))
			{
				AddError(FString::Printf(TEXT("%s: Vale is imported but the Bough kit is not (tools/unreal/import_vale_bough.py)"), T));
				return false;
			}
			AddInfo(FString::Printf(TEXT("%s: no Vale content here; the Bough kit check is skipped"), T));
			return true;
		}
		const FBox SB = Standing->GetBoundingBox(), DB = Down->GetBoundingBox();
		const float MeshCm = static_cast<float>(SB.Max.Z);
		TestEqual(*FString::Printf(TEXT("%s: folded as tall"), T), DB.Max.Z, SB.Max.Z, 0.5);
		TestTrue(*FString::Printf(TEXT("%s: the ground side is the folded one"), T), DB.Max.X < SB.Max.X);
		for (const float HeightM : {MeshCm / 100.f * 0.8f, MeshCm / 100.f, MeshCm / 100.f * 1.3f})
		{
			float Lo = 0.f, Hi = 0.f;
			LyingContactCm(DB, LyingAt(45.f, HeightM, MeshCm, HeightM, FQuat::Identity), [](double, double) { return 0.f; }, Lo, Hi);
			// lowest = -5 cm + the scale times 5 cm: on the ground within a few cm at any height the map gives
			TestTrue(*FString::Printf(TEXT("%s at %.1f m: on the ground (%.1f..%.1f cm)"), T, HeightM, Lo, Hi), Lo > -6.f && Hi < 6.f);
		}
	}
	return true;
}

#endif
