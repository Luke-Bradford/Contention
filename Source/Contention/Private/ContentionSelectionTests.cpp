#include "ContentionCameraSettings.h"
#include "ContentionOrderSettings.h"
#include "ContentionSelection.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Selection;Quit" -unattended
// -nullrhi -nosplash -log

using namespace ContentionSelection;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSelectionPickTest, "Contention.Selection.Pick",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSelectionPickTest::RunTest(const FString&)
{
	const TArray<FScreenMark> Marks = {{{100, 100}, 3}, {{110, 100}, 3}, {{200, 100}, 5}, {{205, 100}, 7}};
	TestEqual(TEXT("nearest mark's squad"), PickSquad(Marks, {108, 101}, 20.f), 3);
	TestEqual(TEXT("closer of two squads"), PickSquad(Marks, {204, 100}, 20.f), 7);
	TestEqual(TEXT("tie goes to the earlier mark"), PickSquad(Marks, {202.5, 100}, 20.f), 5);
	TestEqual(TEXT("nothing within the radius"), PickSquad(Marks, {150, 100}, 20.f), INDEX_NONE);
	TestEqual(TEXT("radius is inclusive"), PickSquad(Marks, {100, 120}, 20.f), 3);
	TestEqual(TEXT("no marks"), PickSquad({}, {0, 0}, 20.f), INDEX_NONE);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSelectionBoxTest, "Contention.Selection.Box",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSelectionBoxTest::RunTest(const FString&)
{
	const TArray<FScreenMark> Marks = {{{10, 10}, 9}, {{50, 50}, 2}, {{60, 55}, 2}, {{300, 300}, 4}, {{55, 52}, 1}};
	const TArray<uint32> Expected = {1, 2, 9};
	TestEqual(TEXT("ascending, no repeats"), SquadsInBox(Marks, {0, 0}, {100, 100}), Expected);
	TestEqual(TEXT("any two opposite corners"), SquadsInBox(Marks, {100, 0}, {0, 100}), Expected);
	TestEqual(TEXT("one member inside is enough"), SquadsInBox(Marks, {58, 54}, {70, 70}), TArray<uint32>{2});
	TestTrue(TEXT("empty box"), SquadsInBox(Marks, {100, 100}, {200, 200}).IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSelectionCombineTest, "Contention.Selection.Combine",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSelectionCombineTest::RunTest(const FString&)
{
	const TArray<uint32> Current = {2, 5};
	TestEqual(TEXT("replace"), Combine(Current, {7, 1}, false, false), TArray<uint32>{1, 7});
	TestTrue(TEXT("replace with nothing clears"), Combine(Current, {}, false, true).IsEmpty());
	TestEqual(TEXT("add a box"), Combine(Current, {5, 9}, true, false), TArray<uint32>{2, 5, 9});
	TestEqual(TEXT("add-click toggles off"), Combine(Current, {5}, true, true), TArray<uint32>{2});
	TestEqual(TEXT("add-click toggles on"), Combine(Current, {3}, true, true), TArray<uint32>{2, 3, 5});
	TestEqual(TEXT("add nothing keeps"), Combine(Current, {}, true, true), Current);
	TestEqual(TEXT("repeats collapse"), Combine({}, {4, 4, 1}, false, false), TArray<uint32>{1, 4});
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSelectionGroupMoveTest, "Contention.Selection.GroupMove",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSelectionGroupMoveTest::RunTest(const FString&)
{
	const FVector2f Target(100.f, 200.f);
	TestTrue(TEXT("no squads"), GroupMoveTargets({}, Target, 60.f).IsEmpty());

	const TArray<FVector2f> One = GroupMoveTargets({FVector2f(-500.f, 3.f)}, Target, 60.f);
	TestTrue(TEXT("one squad goes exactly to the target"), One.Num() == 1 && One[0].Equals(Target));

	// Small layout: kept as is around the target.
	const TArray<FVector2f> Near = GroupMoveTargets({FVector2f(-10.f, 0.f), FVector2f(10.f, 0.f)}, Target, 60.f);
	TestTrue(TEXT("layout kept"), Near[0].Equals(FVector2f(90.f, 200.f)) && Near[1].Equals(FVector2f(110.f, 200.f)));

	// Wide layout: shape kept, squeezed so the furthest squad is MaxRadius from the target.
	const TArray<FVector2f> Far =
		GroupMoveTargets({FVector2f(0.f, 0.f), FVector2f(400.f, 0.f), FVector2f(200.f, 300.f)}, Target, 60.f);
	float Furthest = 0.f;
	for (const FVector2f& P : Far)
	{
		Furthest = FMath::Max(Furthest, FVector2f::Distance(P, Target));
	}
	TestEqual(TEXT("squeezed to the radius"), Furthest, 60.f, 1e-3f);
	TestTrue(TEXT("order kept left to right"), Far[0].X < Far[2].X && Far[2].X < Far[1].X);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionOrderSettingsTest, "Contention.Selection.Settings",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionOrderSettingsTest::RunTest(const FString&)
{
	// The shipped config is usable and does not clash with the camera's keys (WASD pans; Stop is X).
	const UContentionOrderSettings* Shipped = GetDefault<UContentionOrderSettings>();
	TestEqual(TEXT("shipped settings"), Shipped->Validate(GetDefault<UContentionCameraSettings>()), FString());

	UContentionOrderSettings* Bad = NewObject<UContentionOrderSettings>();
	Bad->LocalPlayer = Shipped->LocalPlayer;
	Bad->OrderDelayTicks = Shipped->OrderDelayTicks;
	Bad->GroupRadiusMetres = Shipped->GroupRadiusMetres;
	Bad->ClickRadiusPixels = Shipped->ClickRadiusPixels;
	Bad->DragThresholdPixels = Shipped->DragThresholdPixels;
	Bad->PickHeightMetres = Shipped->PickHeightMetres;
	Bad->SelectKeys = Shipped->SelectKeys;
	Bad->MoveKeys = Shipped->MoveKeys;
	Bad->StopKeys = {EKeys::S}; // the old S-to-stop: pans the camera back as well
	UContentionCameraSettings* Camera = NewObject<UContentionCameraSettings>();
	Camera->PanBackKeys = {EKeys::S};
	TestTrue(TEXT("stop key clashing with a camera key is rejected"), Bad->Validate(Camera).Contains(TEXT("S")));
	TestEqual(TEXT("no clash without the camera"), Bad->Validate(nullptr), FString());
	Bad->MoveKeys = {EKeys::LeftMouseButton}; // same as SelectKeys
	TestFalse(TEXT("clash between order keys"), Bad->Validate(nullptr).IsEmpty());
	Bad->MoveKeys = Shipped->MoveKeys;
	Bad->OrderDelayTicks = 0;
	TestFalse(TEXT("orders must land on a future tick"), Bad->Validate(nullptr).IsEmpty());
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
