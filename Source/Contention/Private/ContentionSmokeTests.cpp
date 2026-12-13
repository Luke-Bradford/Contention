#include "Misc/AutomationTest.h"

#include "ContentionOverlay.h"
#include "ContentionSmoke.h"
#include "simcore/grid.h"
#include "simcore/los.h"
#include "simcore/types.h"

#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// T-HUD style tests for the smoke presentation (docs/design/combat.md 6.8, #197): the drawn footprint and opacity, the
// cursor's verdict and reason, the discharger discs, the card words, and the debug overlay's tint. All pure: no engine
// world, no sim run. The B-key clash lives with the other key checks (Contention.Hud.OrderSettings).

using namespace ContentionSmoke;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSmokeFootprintTest, "Contention.Smoke.Footprint",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSmokeFootprintTest::RunTest(const FString&)
{
	// 6.8: radius 2 r + 1 m. Grenade and discharger discs reach r = 4 (9 m), the 81 mm round r = 8, the 120 mm r = 10.
	TestEqual(TEXT("r 0: one cell, 1 m"), FootprintRadiusMetres(0), 1.f);
	TestEqual(TEXT("r 1"), FootprintRadiusMetres(1), 3.f);
	TestEqual(TEXT("r 4: a grenade's full disc is 9 m"), FootprintRadiusMetres(4), 9.f);
	TestEqual(TEXT("r 8: mortar_81"), FootprintRadiusMetres(8), 17.f);
	TestEqual(TEXT("r 10: mortar_120"), FootprintRadiusMetres(10), 21.f);
	// The outermost covered cell's centre is 2 r m from the centre of the centre cell, and its far edge 1 m past that: the
	// footprint reaches that edge and no further (a cell r + 1 cells out is not covered).
	for (uint32 R = 0; R <= 10; ++R)
	{
		TestEqual(*FString::Printf(TEXT("r %u: the far edge of the outermost covered cell"), R), FootprintRadiusMetres(R),
			static_cast<float>(simcore::kCellSizeM) * R + static_cast<float>(simcore::kCellSizeM) * 0.5f);
	}

	// Opacity is proportional to d, capped at the look's maximum.
	TestEqual(TEXT("d 1 gives the look's alpha"), CloudAlpha(1.f, 0.95f), 0.95f);
	TestEqual(TEXT("d 0.5 gives half"), CloudAlpha(0.5f, 0.95f), 0.475f);
	TestEqual(TEXT("d 1/300 (the last tick of a fade) is nearly clear"), CloudAlpha(1.f / 300.f, 0.9f), 0.003f);
	TestEqual(TEXT("d 0 is clear"), CloudAlpha(0.f, 0.95f), 0.f);
	TestEqual(TEXT("a negative density is clear"), CloudAlpha(-0.2f, 0.95f), 0.f);
	TestEqual(TEXT("a density above 1 is capped"), CloudAlpha(3.f, 0.95f), 0.95f);
	TestEqual(TEXT("NaN is clear"), CloudAlpha(std::numeric_limits<float>::quiet_NaN(), 0.95f), 0.f);
	TestTrue(TEXT("proportional: twice the density, twice the opacity"),
		FMath::IsNearlyEqual(CloudAlpha(0.8f, 0.9f), 2.f * CloudAlpha(0.4f, 0.9f), 1e-6f));

	// A sprite stays inside the footprint.
	TestEqual(TEXT("a 3 m sprite in a 9 m footprint may sit 7.5 m out"), MaxSpriteOffsetMetres(9.f, 1.5f), 7.5f);
	TestEqual(TEXT("a sprite as big as the footprint sits at the centre"), MaxSpriteOffsetMetres(1.f, 1.f), 0.f);
	TestEqual(TEXT("a bigger sprite is not pushed to a negative radius"), MaxSpriteOffsetMetres(1.f, 3.f), 0.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSmokeCursorTest, "Contention.Smoke.Cursor",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSmokeCursorTest::RunTest(const FString&)
{
	const uint32 Tick = 1000;
	FSquadSmoke Grenade;
	Grenade.Kind = EKind::Grenade;
	Grenade.Charges = 2;
	Grenade.ReadyTick = 0;
	Grenade.DistanceM = 20.f;
	Grenade.ThrowRangeM = 30.f;

	// combat.md 6.3: ready, in range: accepted.
	TestTrue(TEXT("a grenade in range is accepted"), Judge(Grenade, Tick).bAccept);
	FSquadSmoke Edge = Grenade;
	Edge.DistanceM = 30.f;
	TestTrue(TEXT("exactly the throw range is inside (inclusive)"), Judge(Edge, Tick).bAccept);
	Edge.DistanceM = 30.01f;
	TestEqual(TEXT("past it is out of range"), Judge(Edge, Tick).Reason, ERefusal::OutOfRange);
	Edge.DistanceM = std::numeric_limits<float>::quiet_NaN();
	TestEqual(TEXT("an unknown distance is out of range"), Judge(Edge, Tick).Reason, ERefusal::OutOfRange);

	FSquadSmoke Empty = Grenade;
	Empty.Charges = 0;
	Empty.ReadyTick = Tick + 100; // also reloading, and out of range below: no charges comes first
	Empty.DistanceM = 99.f;
	TestEqual(TEXT("no charges beats the cooldown and the range"), Judge(Empty, Tick).Reason, ERefusal::NoSmokeLeft);

	FSquadSmoke Reloading = Grenade;
	Reloading.ReadyTick = Tick + 41;
	Reloading.DistanceM = 99.f;
	const FVerdict Wait = Judge(Reloading, Tick);
	TestEqual(TEXT("the cooldown beats the range"), Wait.Reason, ERefusal::Reloading);
	TestEqual(TEXT("and says how long"), Wait.ReloadTicks, 41u);
	TestTrue(TEXT("ready on its ready tick"), Judge(FSquadSmoke{EKind::Grenade, 1, Tick, 5.f, 30.f}, Tick).bAccept);

	TestEqual(TEXT("a squad with no source says no smoke left"), Judge(FSquadSmoke(), Tick).Reason, ERefusal::NoSmokeLeft);

	// Dischargers need a direction, and nothing else about distance (6.4).
	FSquadSmoke Tank;
	Tank.Kind = EKind::Discharger;
	Tank.Charges = 2;
	Tank.DistanceM = 0.9f;
	TestEqual(TEXT("a click under a metre from the vehicle has no direction"), Judge(Tank, Tick).Reason, ERefusal::OutOfRange);
	Tank.DistanceM = 1.f;
	TestTrue(TEXT("a metre is enough"), Judge(Tank, Tick).bAccept);
	Tank.DistanceM = 900.f;
	TestTrue(TEXT("no upper limit"), Judge(Tank, Tick).bAccept);

	// Mortars: no charges, no cooldown; the tube's range window.
	FSquadSmoke Mortar;
	Mortar.Kind = EKind::Mortar;
	Mortar.MinRangeM = 80.f;
	Mortar.MaxRangeM = 5000.f;
	Mortar.DistanceM = 700.f;
	TestTrue(TEXT("a mortar inside its window is accepted with no charges"), Judge(Mortar, Tick).bAccept);
	Mortar.DistanceM = 79.f;
	TestEqual(TEXT("under the minimum range"), Judge(Mortar, Tick).Reason, ERefusal::OutOfRange);
	Mortar.DistanceM = 5001.f;
	TestEqual(TEXT("past the maximum range"), Judge(Mortar, Tick).Reason, ERefusal::OutOfRange);
	Mortar.ReadyTick = Tick + 500; // a mortar's grenades are not its smoke mission: no cooldown applies
	Mortar.DistanceM = 700.f;
	TestTrue(TEXT("a grenade cooldown does not stop a smoke mission"), Judge(Mortar, Tick).bAccept);

	// The combined cursor.
	const FVerdict Ok = Judge(Grenade, Tick);
	const FVerdict NoSmoke = Judge(Empty, Tick);
	const FVerdict Far = Judge(Edge, Tick);
	FCursor None = Combine(TConstArrayView<FVerdict>());
	TestFalse(TEXT("no squad would get an order: nothing is drawn"), None.bAny);
	TestTrue(TEXT("its text is empty"), CursorText(None).IsEmpty());

	const FVerdict Mixed[] = {NoSmoke, Ok};
	FCursor White = Combine(Mixed);
	TestTrue(TEXT("one accepting squad makes it white"), White.bAny && White.bAccept);
	TestEqual(TEXT("white says SMOKE"), CursorText(White), FString(TEXT("SMOKE")));

	const FVerdict AllEmpty[] = {NoSmoke, NoSmoke};
	TestEqual(TEXT("all out of smoke"), CursorText(Combine(AllEmpty)), FString(TEXT("NO SMOKE LEFT")));
	TestFalse(TEXT("red"), Combine(AllEmpty).bAccept);

	const FVerdict AllFar[] = {Far, Far};
	TestEqual(TEXT("all out of range"), CursorText(Combine(AllFar)), FString(TEXT("OUT OF RANGE")));

	// 140 ticks and 41 ticks (2.05 s, rounds up to 3 s): the shortest wait among the squads that reload.
	FSquadSmoke Slow = Grenade;
	Slow.ReadyTick = Tick + 140;
	const FVerdict Reloads[] = {Judge(Slow, Tick), Wait};
	TestEqual(TEXT("reloading shows the shortest wait, rounded up to a second"), CursorText(Combine(Reloads)),
		FString(TEXT("RELOADING 3 s")));
	FSquadSmoke Exact = Grenade;
	Exact.ReadyTick = Tick + 40;
	const FVerdict OneWait[] = {Judge(Exact, Tick)};
	TestEqual(TEXT("exactly two seconds is 2 s"), CursorText(Combine(OneWait)), FString(TEXT("RELOADING 2 s")));

	// "The first reason that applies to all of them": the reasons are different, so none does; the first any squad has.
	const FVerdict Different[] = {Far, Wait, NoSmoke};
	TestEqual(TEXT("mixed refusals show the first reason in the list"), CursorText(Combine(Different)), FString(TEXT("NO SMOKE LEFT")));
	const FVerdict FarAndWait[] = {Far, Wait};
	TestEqual(TEXT("reloading before range"), CursorText(Combine(FarAndWait)), FString(TEXT("RELOADING 3 s")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSmokeDischargerTest, "Contention.Smoke.Dischargers",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSmokeDischargerTest::RunTest(const FString&)
{
	// combat.md 6.9.3: an MBT at (200, 200) m fires toward (300, 200): clouds at (230, 200), (226, 215), (226, 185) m =
	// cells (115, 100), (113, 107), (113, 92) (and `data/combat_rules.json` smoke.sources.discharger.offsets_m).
	const simcore::Vec2 Offsets[] = {{30, 0}, {26, 15}, {26, -15}};
	const TArray<simcore::CellXY> Cells = DischargerCells({200, 200}, {300, 200}, Offsets, 512, 512);
	if (!TestEqual(TEXT("three clouds"), Cells.Num(), 3))
	{
		return false;
	}
	const simcore::CellXY Want[] = {{115, 100}, {113, 107}, {113, 92}};
	for (int32 I = 0; I < 3; ++I)
	{
		TestEqual(*FString::Printf(TEXT("cloud %d x"), I), Cells[I].x, Want[I].x);
		TestEqual(*FString::Printf(TEXT("cloud %d y"), I), Cells[I].y, Want[I].y);
	}
	// Turned round: toward -x, the screen is on the other side and v flips with u.
	const TArray<simcore::CellXY> West = DischargerCells({200, 200}, {100, 200}, Offsets, 512, 512);
	TestEqual(TEXT("west: the first cloud 30 m the other way"), West[0].x, 85);
	TestEqual(TEXT("west: the second is on the other side (+side along v = -y)"), West[1].y, 92);
	// No direction: nothing.
	TestTrue(TEXT("a click 0.5 m from the vehicle makes no discs"), DischargerCells({200, 200}, {200.5f, 200}, Offsets, 512, 512).IsEmpty());
	// Clamped into the map like an impact point.
	const TArray<simcore::CellXY> Edge = DischargerCells({10, 500}, {10, 600}, Offsets, 256, 256);
	TestEqual(TEXT("clamped in: every cell is on the map"), Edge.Num(), 3);
	for (const simcore::CellXY& C : Edge)
	{
		TestTrue(TEXT("x on the map"), C.x >= 0 && C.x < 256);
		TestTrue(TEXT("y on the map"), C.y >= 0 && C.y < 256);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSmokeLabelsTest, "Contention.Smoke.Labels",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSmokeLabelsTest::RunTest(const FString&)
{
	using simcore::Shell;
	using simcore::SmokeSource;
	TestEqual(TEXT("big card"), CardLabel(SmokeSource::Grenade, 2, false), FString(TEXT("Smoke 2")));
	TestEqual(TEXT("small card"), CardLabel(SmokeSource::Discharger, 2, true), FString(TEXT("S2")));
	TestEqual(TEXT("none left still shows"), CardLabel(SmokeSource::Grenade, 0, false), FString(TEXT("Smoke 0")));
	TestTrue(TEXT("a squad with no source shows nothing"), CardLabel(SmokeSource::None, 0, false).IsEmpty());
	TestTrue(TEXT("nor on the small card"), CardLabel(SmokeSource::None, 0, true).IsEmpty());

	TestEqual(TEXT("firing"), MissionLabel(true, Shell::Smoke, false, 2, 2, 2), FString(TEXT("Firing smoke 2 left")));
	TestEqual(TEXT("ranging"), MissionLabel(true, Shell::Smoke, true, 1, 2, 3), FString(TEXT("Ranging smoke 1/2")));
	TestEqual(TEXT("ranged enough: firing"), MissionLabel(true, Shell::Smoke, true, 2, 2, 3), FString(TEXT("Firing smoke 3 left")));
	TestTrue(TEXT("an HE mission has no smoke label"), MissionLabel(true, Shell::HE, true, 0, 2, 3).IsEmpty());
	TestTrue(TEXT("no mission, no label"), MissionLabel(false, Shell::Smoke, true, 0, 2, 3).IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionSmokeOverlayTest, "Contention.Smoke.Overlay",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionSmokeOverlayTest::RunTest(const FString&)
{
	// combat.md 6.8: the debug overlay's alpha is smoke(c); a cell with none is not tinted.
	TestEqual(TEXT("alpha is the density"), ContentionOverlay::SmokeCellColour(0.4f).A, 0.4f);
	TestEqual(TEXT("full"), ContentionOverlay::SmokeCellColour(1.f).A, 1.f);
	TestEqual(TEXT("no smoke: clear"), ContentionOverlay::SmokeCellColour(0.f).A, 0.f);
	TestEqual(TEXT("NaN: clear"), ContentionOverlay::SmokeCellColour(std::numeric_limits<float>::quiet_NaN()).A, 0.f);

	// `Contention.Overlay smoke` and `Contention.Debug Smoke 1` both name it.
	FString Error;
	const FString Tokens[] = {TEXT("+Smoke")};
	const TOptional<uint32> On = ContentionOverlay::ApplyTokens(Tokens, ContentionOverlay::None, Error);
	TestTrue(TEXT("the overlay is known"), On.IsSet() && (*On & ContentionOverlay::Smoke) != 0);
	TestTrue(TEXT("and part of `all`"), (ContentionOverlay::All & ContentionOverlay::Smoke) != 0);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
