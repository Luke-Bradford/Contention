#include "ContentionHudModel.h"
#include "ContentionHudSettings.h"
#include "ContentionToasts.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Toasts;Quit"
// -unattended -nullrhi -nosplash -log
// The toast feed (#140, docs/design/hud.md 9.2): T-HUD-8 (hud.md 13) and the words of the feed's own news.

using namespace ContentionHud;
using namespace ContentionToasts;

namespace
{
FFeedLine MakeLine(const FString& Text, float Born, TOptional<FVector2f> Jump = {})
{
	FFeedLine L;
	L.Text = Text;
	L.BornSeconds = Born;
	L.Jump = Jump;
	return L;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionToastFeedTest, "Contention.Toasts.Feed",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionToastFeedTest::RunTest(const FString&)
{
	const UContentionHudSettings* S = GetDefault<UContentionHudSettings>(); // the shipped values
	TestEqual(TEXT("shipped: 4 lines"), S->MaxToasts, 4);
	TestEqual(TEXT("shipped: 6 s each"), S->ToastSeconds, 6.f);
	TestEqual(TEXT("shipped: fade over the last 1 s"), S->ToastFadeSeconds, 1.f);
	TestEqual(TEXT("shipped: merge within 10 s"), S->ToastMergeSeconds, 10.f);
	const int32 Max = S->MaxToasts;
	const float Merge = S->ToastMergeSeconds;

	// T-HUD-8: 5 toasts in a row keep the newest 4, newest on top.
	FToastFeed Feed;
	for (int32 I = 0; I < 5; ++I)
	{
		Feed.Push(MakeLine(FString::Printf(TEXT("toast %d"), I), 1.f + 0.1f * I), Max, Merge);
	}
	TestEqual(TEXT("five in a row: four lines"), Feed.Lines().Num(), 4);
	TestEqual(TEXT("newest on top"), Feed.Lines()[0].Text, FString(TEXT("toast 4")));
	TestEqual(TEXT("the oldest went"), Feed.Lines()[3].Text, FString(TEXT("toast 1")));

	// T-HUD-8: the same text twice within 10 s is one line, "x2", on top with a fresh timer.
	Feed.Reset();
	Feed.Push(MakeLine(TEXT("Rifle Squad 2 under fire"), 10.f), Max, Merge);
	Feed.Push(MakeLine(TEXT("Enemy tank spotted"), 11.f), Max, Merge);
	Feed.Push(MakeLine(TEXT("Rifle Squad 2 under fire"), 14.f), Max, Merge);
	TestEqual(TEXT("twice within 10 s: two lines, not three"), Feed.Lines().Num(), 2);
	TestEqual(TEXT("... the repeat on top"), Feed.Lines()[0].Text, FString(TEXT("Rifle Squad 2 under fire")));
	TestEqual(TEXT("... counted"), Feed.Lines()[0].Count, 2);
	TestEqual(TEXT("... drawn with x2"), FeedLineText(Feed.Lines()[0]), FString(TEXT("Rifle Squad 2 under fire ×2")));
	TestEqual(TEXT("... timer restarted"), Feed.Lines()[0].BornSeconds, 14.f);
	TestEqual(TEXT("a single line has no count"), FeedLineText(Feed.Lines()[1]), FString(TEXT("Enemy tank spotted")));
	Feed.Push(MakeLine(TEXT("Rifle Squad 2 under fire"), 15.f), Max, Merge);
	TestEqual(TEXT("a third time: x3"), FeedLineText(Feed.Lines()[0]), FString(TEXT("Rifle Squad 2 under fire ×3")));

	// The window runs from the last time the text came, and outlives the line on screen (6 s).
	Feed.Expire(22.f, S->ToastSeconds);
	TestEqual(TEXT("all faded by 22 s"), Feed.Lines().Num(), 0);
	Feed.Push(MakeLine(TEXT("Rifle Squad 2 under fire"), 24.5f), Max, Merge);
	TestEqual(TEXT("9.5 s after the last one, its line faded: still merged"), Feed.Lines()[0].Count, 4);
	Feed.Push(MakeLine(TEXT("Rifle Squad 2 under fire"), 34.5f), Max, Merge);
	TestEqual(TEXT("10 s after the last one: a new count"), Feed.Lines()[0].Count, 1);
	TestEqual(TEXT("... one line"), Feed.Lines().Num(), 1);

	// Lines last ToastSeconds from their (last) birth.
	Feed.Reset();
	Feed.Push(MakeLine(TEXT("a"), 0.f), Max, Merge);
	Feed.Push(MakeLine(TEXT("b"), 2.f), Max, Merge);
	Feed.Expire(5.99f, S->ToastSeconds);
	TestEqual(TEXT("before 6 s: both"), Feed.Lines().Num(), 2);
	Feed.Expire(6.f, S->ToastSeconds);
	TestEqual(TEXT("at 6 s: the first gone"), Feed.Lines().Num(), 1);
	TestEqual(TEXT("... the second stays"), Feed.Lines()[0].Text, FString(TEXT("b")));

	// Jump points (Space and a click): the newest line's; a merged line takes the newest one's (fixed when made).
	Feed.Reset();
	TestFalse(TEXT("no toast: nowhere to jump"), Feed.NewestJump().IsSet());
	Feed.Push(MakeLine(TEXT("Rifle Squad 2 lost"), 1.f, FVector2f(100.f, 200.f)), Max, Merge);
	Feed.Push(MakeLine(TEXT("wall"), 2.f), Max, Merge);
	TestFalse(TEXT("newest has no jump: unset"), Feed.NewestJump().IsSet());
	Feed.Push(MakeLine(TEXT("Enemy tank spotted"), 3.f, FVector2f(10.f, 20.f)), Max, Merge);
	TestTrue(TEXT("newest has a jump"), Feed.NewestJump().IsSet());
	TestTrue(TEXT("... the newest's"), (*Feed.NewestJump()) == FVector2f(10.f, 20.f));
	Feed.Push(MakeLine(TEXT("Enemy tank spotted"), 4.f, FVector2f(30.f, 40.f)), Max, Merge);
	TestTrue(TEXT("merged: the newest point"), (*Feed.NewestJump()) == FVector2f(30.f, 40.f));
	TestTrue(TEXT("an older line keeps its own"), (*Feed.Lines()[2].Jump) == FVector2f(100.f, 200.f));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionToastQuietGapTest, "Contention.Toasts.QuietGap",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionToastQuietGapTest::RunTest(const FString&)
{
	const UContentionHudSettings* S = GetDefault<UContentionHudSettings>();
	TestEqual(TEXT("shipped: under fire after 600 quiet steps"), S->UnderFireQuietTicks, 600);
	TestEqual(TEXT("shipped: enemy vehicle after 1,200 unspotted steps"), S->EnemyVehicleUnspottedTicks, 1200);
	const uint32 Quiet = static_cast<uint32>(S->UnderFireQuietTicks);

	// T-HUD-8: "under fire" fires once for continuous fire, and again only after 600 quiet steps.
	FQuietGapRule UnderFire;
	int32 News = 0;
	for (uint32 Tick = 100; Tick <= 1000; Tick += 7) // a shot every 7 steps: never quiet for long
	{
		News += UnderFire.Note(2, Tick, Quiet) ? 1 : 0;
	}
	TestEqual(TEXT("continuous fire: one toast"), News, 1);
	TestFalse(TEXT("a shot right after: not news"), UnderFire.Note(2, 1000, Quiet));
	TestFalse(TEXT("two shots in one step: not news"), UnderFire.Note(2, 1000, Quiet));
	TestFalse(TEXT("599 quiet steps (1,001-1,599): not news"), UnderFire.Note(2, 1600, Quiet));
	TestTrue(TEXT("600 quiet steps (1,601-2,200): news"), UnderFire.Note(2, 2201, Quiet));
	TestTrue(TEXT("another squad: its own first"), UnderFire.Note(0, 1500, Quiet));
	TestTrue(TEXT("a key far past the others: its own first"), UnderFire.Note(40, 1500, Quiet));
	UnderFire.Reset();
	TestTrue(TEXT("after Reset (a new battle): first again"), UnderFire.Note(2, 3000, Quiet));

	// Enemy vehicles: noted on every spotted step. News the first time, then only after 1,200 unspotted steps.
	const uint32 Gap = static_cast<uint32>(S->EnemyVehicleUnspottedTicks);
	FQuietGapRule Seen;
	TestTrue(TEXT("first sighting"), Seen.Note(7, 50, Gap));
	TestFalse(TEXT("still spotted next step"), Seen.Note(7, 51, Gap));
	TestFalse(TEXT("lost, seen again after 1,199 steps"), Seen.Note(7, 51 + 1200, Gap));
	TestTrue(TEXT("lost, seen again after 1,200 steps"), Seen.Note(7, 1251 + 1201, Gap));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionToastWordsTest, "Contention.Toasts.Words",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionToastWordsTest::RunTest(const FString&)
{
	using simcore::UnitClass;
	using simcore::UnitRole;
	// hud.md 9.2: enemy words from class and role, never the unit's name.
	TestEqual(TEXT("mbt"), EnemyWord(UnitClass::Mbt, UnitRole::Mbt), FString(TEXT("tank")));
	TestEqual(TEXT("ifv"), EnemyWord(UnitClass::Ifv, UnitRole::Ifv), FString(TEXT("IFV")));
	TestEqual(TEXT("ifv as fire support is still an IFV"), EnemyWord(UnitClass::Ifv, UnitRole::FireSupport), FString(TEXT("IFV")));
	TestEqual(TEXT("apc"), EnemyWord(UnitClass::Apc, UnitRole::Apc), FString(TEXT("APC")));
	TestEqual(TEXT("infantry at"), EnemyWord(UnitClass::Infantry, UnitRole::AntiTank), FString(TEXT("anti-tank team")));
	TestEqual(TEXT("infantry mg"), EnemyWord(UnitClass::Infantry, UnitRole::MachineGun), FString(TEXT("machine-gun team")));
	TestEqual(TEXT("infantry rifle"), EnemyWord(UnitClass::Infantry, UnitRole::Rifle), FString(TEXT("infantry squad")));
	TestEqual(TEXT("infantry crew"), EnemyWord(UnitClass::Infantry, UnitRole::Crew), FString(TEXT("infantry squad")));
	TestEqual(TEXT("engineers"), EnemyWord(UnitClass::Engineer, UnitRole::Engineer), FString(TEXT("infantry squad")));
	TestEqual(TEXT("truck: its class id"), EnemyWord(UnitClass::Truck, UnitRole::Ltv), FString(TEXT("truck")));
	TestEqual(TEXT("artillery: its class id"), EnemyWord(UnitClass::Artillery, UnitRole::Artillery), FString(TEXT("artillery")));
	TestEqual(TEXT("air defence: its class id"), EnemyWord(UnitClass::AirDefence, UnitRole::AirDefence), FString(TEXT("aa")));
	TestEqual(TEXT("drone: its class id"), EnemyWord(UnitClass::Drone, UnitRole::Uav), FString(TEXT("drone")));
	TestEqual(TEXT("helicopter: its class id"), EnemyWord(UnitClass::Helicopter, UnitRole::Recon), FString(TEXT("helicopter")));

	// The lines of hud.md 9.2's table.
	TestEqual(TEXT("under fire"), UnderFireText(TEXT("Rifle Squad 2")), FString(TEXT("Rifle Squad 2 under fire")));
	TestEqual(TEXT("broken"), BrokenText(TEXT("Rifle Squad 2")), FString(TEXT("Rifle Squad 2 broken: falling back")));
	TestEqual(TEXT("rallied"), RalliedText(TEXT("Rifle Squad 2")), FString(TEXT("Rifle Squad 2 rallied")));
	TestEqual(TEXT("lost"), LostText(TEXT("Rifle Squad 2")), FString(TEXT("Rifle Squad 2 lost")));
	TestEqual(TEXT("vehicle lost"), LostText(TEXT("Ardent")), FString(TEXT("Ardent lost")));
	TestEqual(TEXT("spotted"), EnemySpottedText(TEXT("tank")), FString(TEXT("Enemy tank spotted")));
	TestEqual(TEXT("destroyed"), EnemyDestroyedText(TEXT("anti-tank team")), FString(TEXT("Enemy anti-tank team destroyed")));
	return true;
}

#endif
