#include "ContentionCameraSettings.h"
#include "ContentionHudModel.h"
#include "ContentionHudSettings.h"
#include "ContentionOrderSettings.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#include "simcore/map.h"

#if WITH_DEV_AUTOMATION_TESTS

// docs/design/hud.md section 13 (T-HUD-1, 2, 3, 4, 10). Run:
// UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Hud;Quit" -unattended -nullrhi
// -nosplash -log

using namespace ContentionHud;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudNamesTest, "Contention.Hud.Names",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudNamesTest::RunTest(const FString&)
{
	// T-HUD-1 on the real data: map 01's demo forces, in file order (= squad order).
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	if (!TestTrue(TEXT("data loads"), Data.ok()))
	{
		return false;
	}
	const FString ScenarioFile = FPaths::Combine(DataDir, TEXT("maps"), TEXT("greybox_01"), TEXT("scenario_demo.json"));
	const simcore::ScenarioLoadResult Scenario = simcore::loadScenarioFile(TCHAR_TO_UTF8(*ScenarioFile), Data.tables);
	if (!TestTrue(TEXT("scenario loads"), Scenario.ok()))
	{
		return false;
	}
	TArray<FSquadKey> Keys;
	for (const simcore::ScenarioForce& Force : Scenario.scenario->forces)
	{
		Keys.Add({Force.player, Force.unitType});
	}
	const auto UnitName = [&Data](uint32 Type) { return FString(UTF8_TO_TCHAR(Data.tables.units[Type].name.c_str())); };
	const TArray<FSquadName> Names = DisplayNames(Keys, UnitName);
	const TCHAR* Expected[] = {TEXT("Rifle Squad 1"), TEXT("Rifle Squad 2"), TEXT("Rifle Squad 3"), TEXT("Rifle Squad 4"),
		TEXT("Weapons Team"), TEXT("Anti-Armour Team"), TEXT("Ardent")};
	for (int32 I = 0; I < UE_ARRAY_COUNT(Expected); ++I)
	{
		TestEqual(FString::Printf(TEXT("ADC squad %d"), I), Names[I].Name, FString(Expected[I]));
	}
	TestEqual(TEXT("short label is the ordinal"), Names[1].Short, FString(TEXT("2")));
	TestEqual(TEXT("no ordinal, no short label"), Names[4].Short, FString());
	TestEqual(TEXT("ordinals count per owner"), Names[7].Name, FString(TEXT("Motor Rifle Squad 1")));

	// A generic squad at index 5.
	TArray<FSquadKey> Mixed = {{0, 0}, {0, 0}, {1, 0}, {0, 1}, {0, 2}, {0, simcore::kNoUnitType}};
	const TArray<FSquadName> MixedNames = DisplayNames(Mixed, [](uint32 Type) { return FString::Printf(TEXT("T%u"), Type); });
	TestEqual(TEXT("generic squad"), MixedNames[5].Name, FString(TEXT("Squad 5")));
	TestEqual(TEXT("other owner's single squad has no number"), MixedNames[2].Name, FString(TEXT("T0")));
	TestEqual(TEXT("own pair numbered"), MixedNames[1].Name, FString(TEXT("T0 2")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudGlyphTest, "Contention.Hud.Glyphs",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudGlyphTest::RunTest(const FString&)
{
	using simcore::UnitClass;
	using simcore::UnitRole;
	TestTrue(TEXT("rifle"), GlyphFor(UnitClass::Infantry, UnitRole::Rifle).Kind == EGlyph::Infantry);
	TestTrue(TEXT("mg"), GlyphFor(UnitClass::Infantry, UnitRole::MachineGun).Kind == EGlyph::MachineGun);
	TestTrue(TEXT("at"), GlyphFor(UnitClass::Infantry, UnitRole::AntiTank).Kind == EGlyph::AntiTank);
	TestTrue(TEXT("role the table lacks draws the class glyph"),
		GlyphFor(UnitClass::Infantry, UnitRole::Logistics).Kind == EGlyph::Infantry);
	TestTrue(TEXT("engineer"), GlyphFor(UnitClass::Engineer, UnitRole::Engineer).Kind == EGlyph::Engineer);
	TestTrue(TEXT("mbt"), GlyphFor(UnitClass::Mbt, UnitRole::Mbt).Kind == EGlyph::Tracked);
	TestTrue(TEXT("ifv"), GlyphFor(UnitClass::Ifv, UnitRole::Ifv).Kind == EGlyph::Armoured);
	TestTrue(TEXT("apc"), GlyphFor(UnitClass::Apc, UnitRole::Apc).Kind == EGlyph::Armoured);
	const FGlyph Truck = GlyphFor(UnitClass::Truck, UnitRole::Logistics);
	TestTrue(TEXT("truck is a letter"), Truck.Kind == EGlyph::Letter && Truck.Letter == TEXT('T'));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudStateTest, "Contention.Hud.State",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudStateTest::RunTest(const FString&)
{
	// T-HUD-2: hud.md section 5.2's worked examples.
	TestTrue(TEXT("9 living, 5 pinned, 2 suppressed"), SquadState(false, {9, 5, 2}) == ESquadState::Pinned);
	TestTrue(TEXT("8 living, 3 pinned, 1 suppressed"), SquadState(false, {8, 3, 1}) == ESquadState::Suppressed);
	TestTrue(TEXT("MG team, 3 living, 1 pinned"), SquadState(false, {3, 1, 0}) == ESquadState::Ok);
	TestTrue(TEXT("MG team, 2 living, 1 pinned"), SquadState(false, {2, 1, 0}) == ESquadState::Pinned);
	TestTrue(TEXT("broken wins over everything"), SquadState(true, {9, 9, 0}) == ESquadState::Broken);
	TestTrue(TEXT("broken with nothing else"), SquadState(true, {9, 0, 0}) == ESquadState::Broken);
	TestTrue(TEXT("a vehicle squad is OK"), SquadState(false, {0, 0, 0}) == ESquadState::Ok);
	TestTrue(TEXT("nobody suppressed"), SquadState(false, {9, 0, 0}) == ESquadState::Ok);
	// "An all-dead squad is not drawn": the HUD skips squads with no living member (leader == kNoSoldier), checked in
	// game; the controller already drops them from the selection (#94).
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudOrderLabelTest, "Contention.Hud.OrderLabel",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudOrderLabelTest::RunTest(const FString&)
{
	// T-HUD-3: each rule of hud.md section 5.3 in precedence order.
	constexpr uint32 Window = 100;
	FOrderInputs In;
	In.bBroken = true;
	In.bMoving = true;
	In.bFallingBack = true;
	In.Pace = EPace::Fast;
	In.TicksSinceContactHalt = 0;
	TestEqual(TEXT("broken and moving"), OrderLabel(In, Window), FString(TEXT("Broken: running")));
	TestEqual(TEXT("broken word"), OrderWord(In, Window), FString(TEXT("Broken")));
	In.bMoving = false;
	TestEqual(TEXT("broken, still"), OrderLabel(In, Window), FString(TEXT("Broken")));
	In.bBroken = false;
	In.bMoving = true;
	TestEqual(TEXT("falling back beats moving"), OrderLabel(In, Window), FString(TEXT("Falling back")));
	TestEqual(TEXT("falling back word"), OrderWord(In, Window), FString(TEXT("Back")));
	In.bFallingBack = false;
	TestEqual(TEXT("moving fast"), OrderLabel(In, Window), FString(TEXT("Moving fast")));
	In.Pace = EPace::Careful;
	TestEqual(TEXT("moving careful"), OrderLabel(In, Window), FString(TEXT("Moving careful")));
	TestEqual(TEXT("careful word"), OrderWord(In, Window), FString(TEXT("Careful")));
	In.Pace = EPace::Normal;
	TestEqual(TEXT("moving"), OrderLabel(In, Window), FString(TEXT("Moving")));
	In.bMoving = false;
	TestEqual(TEXT("contact halt just now"), OrderLabel(In, Window), FString(TEXT("Halted: contact")));
	In.TicksSinceContactHalt = 100;
	TestEqual(TEXT("contact halt 100 steps ago"), OrderLabel(In, Window), FString(TEXT("Halted: contact")));
	TestEqual(TEXT("halt word"), OrderWord(In, Window), FString(TEXT("Halt")));
	In.TicksSinceContactHalt = 101;
	TestEqual(TEXT("gone 101 steps after"), OrderLabel(In, Window), FString(TEXT("Holding")));
	// Taking cover (formations.md 11.7): after a contact halt, before holding.
	In.bTakingCover = true;
	In.TicksSinceContactHalt = 0;
	TestEqual(TEXT("contact halt beats taking cover"), OrderLabel(In, Window), FString(TEXT("Halted: contact")));
	In.TicksSinceContactHalt = NoContactHalt;
	TestEqual(TEXT("taking cover"), OrderLabel(In, Window), FString(TEXT("Taking cover")));
	TestEqual(TEXT("cover word"), OrderWord(In, Window), FString(TEXT("Cover")));
	In.bMoving = true;
	TestEqual(TEXT("moving beats taking cover"), OrderLabel(In, Window), FString(TEXT("Moving")));
	In.bMoving = false;
	In.bTakingCover = false;
	TestEqual(TEXT("holding"), OrderLabel(In, Window), FString(TEXT("Holding")));
	TestEqual(TEXT("hold word"), OrderWord(In, Window), FString(TEXT("Hold")));

	// Drills (drills.md 10 H-2, #840): after falling back, before the garrison and move labels.
	FOrderInputs Drill;
	Drill.bMoving = true;
	Drill.bReacting = true;
	Drill.bDragging = true;
	Drill.Garrison = EGarrison::Entering;
	Drill.TicksSinceContactHalt = 0;
	Drill.bTakingCover = true;
	Drill.bFallingBack = true;
	TestEqual(TEXT("falling back beats contact"), OrderLabel(Drill, Window), FString(TEXT("Falling back")));
	Drill.bFallingBack = false;
	Drill.bBroken = true;
	TestEqual(TEXT("broken beats contact"), OrderLabel(Drill, Window), FString(TEXT("Broken: running")));
	Drill.bBroken = false;
	TestEqual(TEXT("contact beats the garrison and moving"), OrderLabel(Drill, Window), FString(TEXT("Contact!")));
	TestEqual(TEXT("contact word"), OrderWord(Drill, Window), FString(TEXT("Contact")));
	Drill.bReacting = false;
	Drill.BoundPhase = 1;
	TestEqual(TEXT("bounding, team A up: beats the garrison, the drag and moving"), OrderLabel(Drill, Window), FString(TEXT("Bounding: team A up")));
	TestEqual(TEXT("bound word"), OrderWord(Drill, Window), FString(TEXT("Bound")));
	Drill.BoundPhase = 2;
	TestEqual(TEXT("bounding, team B up"), OrderLabel(Drill, Window), FString(TEXT("Bounding: team B up")));
	Drill.bReacting = true;
	TestEqual(TEXT("contact beats bounding"), OrderLabel(Drill, Window), FString(TEXT("Contact!")));
	Drill.bFallingBack = true;
	TestEqual(TEXT("falling back beats bounding"), OrderLabel(Drill, Window), FString(TEXT("Falling back")));
	Drill.bFallingBack = false;
	Drill.bReacting = false;
	Drill.BoundPhase = 0;
	TestEqual(TEXT("a drag needs the squad halted"), OrderLabel(Drill, Window), FString(TEXT("Entering 0/0")));
	Drill.bMoving = false;
	TestEqual(TEXT("dragging beats the garrison"), OrderLabel(Drill, Window), FString(TEXT("Dragging wounded")));
	TestEqual(TEXT("drag word"), OrderWord(Drill, Window), FString(TEXT("Drag")));
	Drill.Garrison = EGarrison::None;
	TestEqual(TEXT("dragging beats a contact halt and taking cover"), OrderLabel(Drill, Window), FString(TEXT("Dragging wounded")));
	Drill.bDragging = false;
	TestEqual(TEXT("then the halt as before"), OrderLabel(Drill, Window), FString(TEXT("Halted: contact")));

	// Move-line colours (hud.md 7.2).
	FOrderInputs Line;
	Line.bMoving = true;
	TestTrue(TEXT("normal line"), MoveLineFor(Line) == EMoveLine::Normal);
	Line.Pace = EPace::Fast;
	TestTrue(TEXT("fast line"), MoveLineFor(Line) == EMoveLine::Fast && !IsDashed(EMoveLine::Fast));
	Line.Pace = EPace::Careful;
	TestTrue(TEXT("careful line dashed"), MoveLineFor(Line) == EMoveLine::Careful && IsDashed(EMoveLine::Careful));
	Line.bBroken = true;
	TestTrue(TEXT("broken run is a fall-back line"), MoveLineFor(Line) == EMoveLine::FallBack);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudCoverPipTest, "Contention.Hud.CoverPip",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudCoverPipTest::RunTest(const FString&)
{
	// formations.md 11.7 / #175: nine seekers, thresholds at "half or more".
	TestTrue(TEXT("5 at rank 2: filled"), CoverPip(false, true, {9, 5, 0}) == ECoverPip::Filled);
	TestTrue(TEXT("4 at 2 + 1 at 1: outlined"), CoverPip(false, true, {9, 4, 1}) == ECoverPip::Outlined);
	TestTrue(TEXT("4 at 2 + 0: none"), CoverPip(false, true, {9, 4, 0}) == ECoverPip::None);
	TestTrue(TEXT("all at rank 1: outlined"), CoverPip(false, true, {9, 0, 9}) == ECoverPip::Outlined);
	TestTrue(TEXT("team of 2, one at rank 2: filled"), CoverPip(false, true, {2, 1, 0}) == ECoverPip::Filled);
	TestTrue(TEXT("moving squad: none"), CoverPip(true, true, {9, 9, 0}) == ECoverPip::None);
	TestTrue(TEXT("no cover threat yet: none"), CoverPip(false, false, {9, 9, 0}) == ECoverPip::None);
	TestTrue(TEXT("no seekers (a vehicle): none"), CoverPip(false, true, {0, 0, 0}) == ECoverPip::None);

	// Who is still walking to cover (the "Taking cover" label).
	const FVector2f Centre(101.f, 117.f);
	TestTrue(TEXT("sent to the cell, 6 m off: walking"), IsWalkingToCover({101.f, 111.f}, Centre, Centre, 0.25f));
	TestFalse(TEXT("sent to the cell, arrived: not walking"), IsWalkingToCover({101.f, 116.8f}, Centre, Centre, 0.25f));
	TestTrue(TEXT("goal a hair off the centre (float noise) still counts"),
		IsWalkingToCover({101.f, 111.f}, Centre + FVector2f(0.f, 1e-4f), Centre, 0.25f));
	TestFalse(TEXT("stayed: goal elsewhere in or out of the cell, never taking cover"),
		IsWalkingToCover({100.4f, 116.5f}, {100.4f, 116.5f}, Centre, 0.25f));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudDeclutterTest, "Contention.Hud.Declutter",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudDeclutterTest::RunTest(const FString&)
{
	// T-HUD-4: own icons 28 x 18 px, gap 2 px, at most 3 moves.
	const FVector2D Size(28, 18);
	const FVector2D Anchor(400, 300);
	TArray<FIconBox> Icons;
	for (uint32 Q = 0; Q < 4; ++Q)
	{
		Icons.Add({Anchor, Size, false, Q});
	}
	TArray<FVector2D> At = Declutter(Icons, 2.f, 3);
	TestEqual(TEXT("first stays"), At[0].Y, 300.0);
	TestEqual(TEXT("second up one"), At[1].Y, 280.0);
	TestEqual(TEXT("third up two"), At[2].Y, 260.0);
	TestEqual(TEXT("fourth up three"), At[3].Y, 240.0);
	TestEqual(TEXT("x untouched"), At[3].X, 400.0);

	Icons.Add({Anchor, Size, false, 4});
	At = Declutter(Icons, 2.f, 3);
	TestEqual(TEXT("fifth: three moves, then placed anyway"), At[4].Y, 240.0);
	Icons.Pop();

	Icons[3].bSelected = true;
	At = Declutter(Icons, 2.f, 3);
	TestEqual(TEXT("selected placed first"), At[3].Y, 300.0);
	TestEqual(TEXT("then squad 0"), At[0].Y, 280.0);
	TestEqual(TEXT("then squad 1"), At[1].Y, 260.0);
	TestEqual(TEXT("then squad 2"), At[2].Y, 240.0);

	// Nearest the camera (largest y) first; a selected icon only moves for another selected icon.
	TArray<FIconBox> Two = {{FVector2D(400, 300), Size, false, 0}, {FVector2D(400, 305), Size, false, 1}};
	At = Declutter(Two, 2.f, 3);
	TestEqual(TEXT("lower on screen placed first"), At[1].Y, 305.0);
	TestEqual(TEXT("the other moves up from its own anchor"), At[0].Y, 280.0);
	TArray<FIconBox> Apart = {{FVector2D(100, 300), Size, false, 0}, {FVector2D(200, 300), Size, false, 1}};
	At = Declutter(Apart, 2.f, 3);
	TestEqual(TEXT("no overlap, no move"), At[1].Y, 300.0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudClipTest, "Contention.Hud.Clip",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudClipTest::RunTest(const FString&)
{
	// Dashed move lines are clipped to the canvas first (a far projection must not become millions of dashes).
	const FBox2D Screen(FVector2D(0, 0), FVector2D(1600, 900));
	double Enter = -1.0;
	double Leave = -1.0;
	TestTrue(TEXT("inside: whole segment"), ClipSegment({100, 100}, {200, 200}, Screen, Enter, Leave));
	TestEqual(TEXT("inside enter"), Enter, 0.0);
	TestEqual(TEXT("inside leave"), Leave, 1.0);
	TestTrue(TEXT("far end off screen"), ClipSegment({800, 450}, {800, 1.0e9}, Screen, Enter, Leave));
	TestTrue(TEXT("leaves at the bottom edge"), FMath::IsNearlyEqual(Leave * 1.0e9, 450.0, 1.0));
	TestTrue(TEXT("both ends off, crossing"), ClipSegment({-100, 450}, {1700, 450}, Screen, Enter, Leave));
	TestTrue(TEXT("crossing enter"), FMath::IsNearlyEqual(Enter, 100.0 / 1800.0, 1e-9));
	TestTrue(TEXT("crossing leave"), FMath::IsNearlyEqual(Leave, 1700.0 / 1800.0, 1e-9));
	TestFalse(TEXT("all off screen"), ClipSegment({-100, -100}, {-50, 2000}, Screen, Enter, Leave));
	TestFalse(TEXT("parallel outside"), ClipSegment({-10, 0}, {-10, 900}, Screen, Enter, Leave));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudButtonsTest, "Contention.Hud.Buttons",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudButtonsTest::RunTest(const FString&)
{
	// Orders the Unreal side sends today: Move, the paces, Stop and the fire modes (#122). Face and Fall back (#123) too.
	TestTrue(TEXT("move"), IsButtonAvailable(EOrderButton::Move));
	TestTrue(TEXT("stop"), IsButtonAvailable(EOrderButton::Stop));
	TestTrue(TEXT("fast"), IsButtonAvailable(EOrderButton::Fast));
	TestTrue(TEXT("careful"), IsButtonAvailable(EOrderButton::Careful));
	TestTrue(TEXT("fire at will"), IsButtonAvailable(EOrderButton::FireAtWill));
	TestTrue(TEXT("return fire"), IsButtonAvailable(EOrderButton::ReturnFire));
	TestTrue(TEXT("hold fire"), IsButtonAvailable(EOrderButton::HoldFire));
	TestTrue(TEXT("face"), IsButtonAvailable(EOrderButton::Face));
	TestTrue(TEXT("fall back"), IsButtonAvailable(EOrderButton::FallBack));
	TestTrue(TEXT("fire mission"), IsButtonAvailable(EOrderButton::FireMission));
	TestEqual(TEXT("fall back is in the first row (0)"), ButtonRow(EOrderButton::FallBack), 0);
	TestEqual(TEXT("fire modes are in the second row (1)"), ButtonRow(EOrderButton::FireAtWill), 1);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudGroundClickPaceTest, "Contention.Hud.GroundClickPace",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudGroundClickPaceTest::RunTest(const FString&)
{
	// orders.md 2: a plain click is normal, the second of a double click fast, Ctrl careful, Shift a plain move.
	TestEqual(TEXT("plain"), GroundClickPace({}, false, false, false), EPace::Normal);
	TestEqual(TEXT("second click: fast"), GroundClickPace({}, false, false, true), EPace::Fast);
	TestEqual(TEXT("Ctrl: careful"), GroundClickPace({}, true, false, false), EPace::Careful);
	TestEqual(TEXT("Ctrl on a second click: careful"), GroundClickPace({}, true, false, true), EPace::Careful);
	TestEqual(TEXT("Shift on a second click: a plain move"), GroundClickPace({}, false, true, true), EPace::Normal);
	TestEqual(TEXT("Ctrl + Shift: careful"), GroundClickPace({}, true, true, false), EPace::Careful);
	TestEqual(TEXT("armed fast on a first click"), GroundClickPace(EPace::Fast, false, false, false), EPace::Fast);
	TestEqual(TEXT("armed careful wins over a double click"), GroundClickPace(EPace::Careful, false, false, true), EPace::Careful);
	TestEqual(TEXT("armed normal wins over a double click"), GroundClickPace(EPace::Normal, false, false, true), EPace::Normal);

	// The HUD's names and the sim's agree both ways.
	for (const simcore::MovePace Pace : {simcore::MovePace::Normal, simcore::MovePace::Fast, simcore::MovePace::Careful})
	{
		TestTrue(TEXT("pace round trip"), ToSim(PaceOf(Pace)) == Pace);
	}
	for (const simcore::FireMode Mode : {simcore::FireMode::FireAtWill, simcore::FireMode::ReturnFire, simcore::FireMode::HoldFire})
	{
		TestTrue(TEXT("fire mode round trip"), ToSim(FireModeOf(Mode)) == Mode);
	}
	TestEqual(TEXT("hold fire is the HUD's hold fire"), FireModeOf(simcore::FireMode::HoldFire), EFireMode::HoldFire);
	TestEqual(TEXT("the sim's fast pace is the HUD's fast"), PaceOf(simcore::MovePace::Fast), EPace::Fast);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudGarrisonLabelTest, "Contention.Hud.GarrisonLabel",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudGarrisonLabelTest::RunTest(const FString&)
{
	// buildings.md 13: after falling back (rule 2), before moving.
	FOrderInputs In;
	In.bMoving = true;
	In.GarrisonInside = 3;
	In.GarrisonLiving = 9;
	In.GarrisonKind = TEXT("house");
	In.Garrison = EGarrison::Entering;
	TestEqual(TEXT("entering"), OrderLabel(In, 10), FString(TEXT("Entering 3/9")));
	TestEqual(TEXT("entering, small"), OrderWord(In, 10), FString(TEXT("Enter")));
	In.Garrison = EGarrison::Garrisoned;
	In.bMoving = false;
	In.GarrisonInside = 9;
	TestEqual(TEXT("garrisoned, big card"), OrderLabel(In, 10), FString(TEXT("Garrisoned · house")));
	TestEqual(TEXT("garrisoned, small"), OrderWord(In, 10), FString(TEXT("Garr.")));
	In.GarrisonKind.Reset();
	TestEqual(TEXT("garrisoned, no kind known"), OrderLabel(In, 10), FString(TEXT("Garrisoned")));
	In.Garrison = EGarrison::Exiting;
	In.GarrisonInside = 5;
	In.bMoving = true;
	TestEqual(TEXT("exiting"), OrderLabel(In, 10), FString(TEXT("Exiting 5 inside")));
	TestEqual(TEXT("exiting, small"), OrderWord(In, 10), FString(TEXT("Exit")));
	In.bFallingBack = true;
	TestEqual(TEXT("falling back wins"), OrderLabel(In, 10), FString(TEXT("Falling back")));
	In.bFallingBack = false;
	In.bBroken = true;
	TestEqual(TEXT("broken wins"), OrderLabel(In, 10), FString(TEXT("Broken: running")));
	In = FOrderInputs();
	In.bMoving = true;
	TestEqual(TEXT("no garrison: moving"), OrderLabel(In, 10), FString(TEXT("Moving")));
	TestEqual(TEXT("entered toast"), GarrisonEnteredText(TEXT("Rifle Squad 2"), TEXT("church")),
		FString(TEXT("Rifle Squad 2 entered the church")));
	TestEqual(TEXT("left toast"), GarrisonLeftText(TEXT("Rifle Squad 2"), TEXT("church")),
		FString(TEXT("Rifle Squad 2 left the church")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudTransportTest, "Contention.Hud.Transport",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudTransportTest::RunTest(const FString&)
{
	// transport.md 13: card labels, the seats badge and the FULL hint.
	TestEqual(TEXT("no mount state: no label"), MountLabel(EMount::None, 0, 9, TEXT("Bulwark"), false), FString());
	TestEqual(TEXT("aboard"), MountLabel(EMount::Aboard, 9, 9, TEXT("Bulwark"), false), FString(TEXT("Aboard Bulwark")));
	TestEqual(TEXT("aboard, small"), MountLabel(EMount::Aboard, 9, 9, TEXT("Bulwark"), true), FString(TEXT("Abrd")));
	TestEqual(TEXT("mounting"), MountLabel(EMount::Mounting, 3, 9, TEXT("Bulwark"), false), FString(TEXT("Mounting 3/9")));
	TestEqual(TEXT("mounting, small"), MountLabel(EMount::Mounting, 3, 9, TEXT("Bulwark"), true), FString(TEXT("Mount")));
	TestEqual(TEXT("dismounting"), MountLabel(EMount::Dismounting, 5, 9, TEXT("Bulwark"), false),
		FString(TEXT("Dismounting 5 aboard")));
	TestEqual(TEXT("dismounting, small"), MountLabel(EMount::Dismounting, 5, 9, TEXT("Bulwark"), true), FString(TEXT("Dism")));
	TestEqual(TEXT("seats badge"), SeatsBadge(3, 9), FString(TEXT("3/9")));
	TestFalse(TEXT("9 men into an empty 9-seat carrier fit"), MountFull(9, 0, 9));
	TestTrue(TEXT("9 men into a carrier with 3 aboard do not"), MountFull(9, 3, 9));
	TestFalse(TEXT("an MG team (3) and an AT team (3) fit beside 3"), MountFull(6, 3, 9));
	TestTrue(TEXT("anyone into a full carrier"), MountFull(1, 9, 9));
	TestFalse(TEXT("nobody never overflows"), MountFull(0, 9, 9));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudKeysTest, "Contention.Hud.Keys",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudKeysTest::RunTest(const FString&)
{
	// T-HUD-10: the shipped ini passes; Space on a camera action or Alt on an order fails.
	const UContentionOrderSettings* Shipped = GetDefault<UContentionOrderSettings>();
	const UContentionCameraSettings* Camera = GetDefault<UContentionCameraSettings>();
	TestEqual(TEXT("shipped order settings"), Shipped->Validate(Camera), FString());
	TestEqual(TEXT("shipped HUD settings"), GetDefault<UContentionHudSettings>()->Validate(), FString());

	UContentionCameraSettings* BadCamera = DuplicateObject(Camera, GetTransientPackage());
	BadCamera->ToggleFollowKeys.Add(EKeys::SpaceBar);
	TestTrue(TEXT("Space on a camera action"), !Shipped->Validate(BadCamera).IsEmpty());

	UContentionOrderSettings* BadOrders = DuplicateObject(Shipped, GetTransientPackage());
	BadOrders->StopKeys.Add(EKeys::LeftAlt);
	TestTrue(TEXT("Alt on an order"), !BadOrders->Validate(Camera).IsEmpty());

	UContentionOrderSettings* NoCancel = DuplicateObject(Shipped, GetTransientPackage());
	NoCancel->CancelKeys.Reset();
	TestTrue(TEXT("Esc (cancel) needs a key"), !NoCancel->Validate(Camera).IsEmpty());

	const UContentionHudSettings* ShippedHud = GetDefault<UContentionHudSettings>();
	for (const float Dim : {0.f, 1.f, -0.2f})
	{
		UContentionHudSettings* BadDim = DuplicateObject(ShippedHud, GetTransientPackage());
		BadDim->AboardCardDim = Dim;
		TestTrue(FString::Printf(TEXT("AboardCardDim %.1f is outside (0, 1)"), Dim), !BadDim->Validate().IsEmpty());
	}

	UContentionOrderSettings* NoDismount = DuplicateObject(Shipped, GetTransientPackage());
	NoDismount->DismountKeys.Reset();
	TestTrue(TEXT("U (dismount) needs a key"), !NoDismount->Validate(Camera).IsEmpty());

	UContentionOrderSettings* DismountOnStop = DuplicateObject(Shipped, GetTransientPackage());
	DismountOnStop->DismountKeys = {EKeys::X};
	TestTrue(TEXT("dismount on the stop key"), !DismountOnStop->Validate(Camera).IsEmpty());

	UContentionOrderSettings* NoBreach = DuplicateObject(Shipped, GetTransientPackage());
	NoBreach->BreachKeys.Reset();
	TestTrue(TEXT("N (breach) needs a key"), !NoBreach->Validate(Camera).IsEmpty());

	UContentionOrderSettings* BreachOnStop = DuplicateObject(Shipped, GetTransientPackage());
	BreachOnStop->BreachKeys = {EKeys::X};
	TestTrue(TEXT("breach on the stop key"), !BreachOnStop->Validate(Camera).IsEmpty());

	UContentionOrderSettings* BreachOnCamera = DuplicateObject(Shipped, GetTransientPackage());
	BreachOnCamera->BreachKeys = {EKeys::W};
	TestTrue(TEXT("breach on a camera key"), !BreachOnCamera->Validate(Camera).IsEmpty());

	// #188: T (fire mission) is required, and may not clash with an order, the camera or another list.
	UContentionOrderSettings* NoFireMission = DuplicateObject(Shipped, GetTransientPackage());
	NoFireMission->FireMissionKeys.Reset();
	TestTrue(TEXT("T (fire mission) needs a key"), !NoFireMission->Validate(Camera).IsEmpty());
	TestTrue(TEXT("T is the shipped fire mission key"), Shipped->FireMissionKeys.Contains(EKeys::T));

	UContentionOrderSettings* FireMissionOnStop = DuplicateObject(Shipped, GetTransientPackage());
	FireMissionOnStop->FireMissionKeys = {EKeys::X};
	TestTrue(TEXT("fire mission on the stop key"), !FireMissionOnStop->Validate(Camera).IsEmpty());

	UContentionOrderSettings* FireMissionOnSmoke = DuplicateObject(Shipped, GetTransientPackage());
	FireMissionOnSmoke->FireMissionKeys = Shipped->SmokeKeys;
	TestTrue(TEXT("fire mission on the smoke key"), !FireMissionOnSmoke->Validate(Camera).IsEmpty());

	UContentionOrderSettings* FireMissionOnCamera = DuplicateObject(Shipped, GetTransientPackage());
	FireMissionOnCamera->FireMissionKeys = {EKeys::W};
	TestTrue(TEXT("fire mission on a camera key"), !FireMissionOnCamera->Validate(Camera).IsEmpty());

	// #197: B (smoke) is required, and may not clash with an order, the camera or another list.
	UContentionOrderSettings* NoSmoke = DuplicateObject(Shipped, GetTransientPackage());
	NoSmoke->SmokeKeys.Reset();
	TestTrue(TEXT("B (smoke) needs a key"), !NoSmoke->Validate(Camera).IsEmpty());
	TestTrue(TEXT("B is the shipped smoke key"), Shipped->SmokeKeys.Contains(EKeys::B));

	UContentionOrderSettings* SmokeOnStop = DuplicateObject(Shipped, GetTransientPackage());
	SmokeOnStop->SmokeKeys = {EKeys::X};
	TestTrue(TEXT("smoke on the stop key"), !SmokeOnStop->Validate(Camera).IsEmpty());

	UContentionOrderSettings* SmokeOnBreach = DuplicateObject(Shipped, GetTransientPackage());
	SmokeOnBreach->SmokeKeys = Shipped->BreachKeys;
	TestTrue(TEXT("smoke on the breach key"), !SmokeOnBreach->Validate(Camera).IsEmpty());

	UContentionOrderSettings* SmokeOnCamera = DuplicateObject(Shipped, GetTransientPackage());
	SmokeOnCamera->SmokeKeys = {EKeys::W};
	TestTrue(TEXT("smoke on a camera key"), !SmokeOnCamera->Validate(Camera).IsEmpty());

	// #1257 (crossing.md 5.2): J (CARRY) is required and may not clash with an order, the camera or another list.
	UContentionOrderSettings* NoCarry = DuplicateObject(Shipped, GetTransientPackage());
	NoCarry->CarryKeys.Reset();
	TestTrue(TEXT("J (carry) needs a key"), !NoCarry->Validate(Camera).IsEmpty());
	TestTrue(TEXT("J is the shipped carry key"), Shipped->CarryKeys.Contains(EKeys::J));
	for (const FKey& Taken : {EKeys::K, EKeys::X, EKeys::B, EKeys::T, EKeys::Z, EKeys::V, EKeys::R, EKeys::U, EKeys::N, EKeys::W, EKeys::F,
			 EKeys::Q, EKeys::SpaceBar, EKeys::Escape, EKeys::Enter, EKeys::LeftAlt, EKeys::LeftControl, EKeys::LeftShift})
	{
		UContentionOrderSettings* Clash = DuplicateObject(Shipped, GetTransientPackage());
		Clash->CarryKeys = {Taken};
		TestTrue(*FString::Printf(TEXT("carry on %s is a clash"), *Taken.ToString()), !Clash->Validate(Camera).IsEmpty());
	}

	// #840 (drills.md 10 H-7): K (SCREEN) is required and may not clash with an order, the camera or another list.
	UContentionOrderSettings* NoScreen = DuplicateObject(Shipped, GetTransientPackage());
	NoScreen->ScreenKeys.Reset();
	TestTrue(TEXT("K (screen) needs a key"), !NoScreen->Validate(Camera).IsEmpty());
	TestTrue(TEXT("K is the shipped screen key"), Shipped->ScreenKeys.Contains(EKeys::K));
	for (const FKey& Taken : {EKeys::X, EKeys::B, EKeys::T, EKeys::Z, EKeys::V, EKeys::R, EKeys::U, EKeys::N, EKeys::W, EKeys::F,
			 EKeys::Q, EKeys::SpaceBar, EKeys::Escape, EKeys::Enter, EKeys::LeftAlt, EKeys::LeftControl, EKeys::LeftShift})
	{
		UContentionOrderSettings* Clash = DuplicateObject(Shipped, GetTransientPackage());
		Clash->ScreenKeys = {Taken};
		TestTrue(*FString::Printf(TEXT("screen on %s is a clash"), *Taken.ToString()), !Clash->Validate(Camera).IsEmpty());
	}

	// Another list taking B: the clash is found whichever list holds it.
	UContentionOrderSettings* BreachOnB = DuplicateObject(Shipped, GetTransientPackage());
	BreachOnB->BreachKeys = {EKeys::B};
	TestTrue(TEXT("breach on the smoke key"), !BreachOnB->Validate(Camera).IsEmpty());

	// #122, #123: Z, C, G, V, R and the careful key (Ctrl) are required, and may not clash with each other, an order or the camera.
	TArray<FKey> UContentionOrderSettings::* const NewLists[] = {&UContentionOrderSettings::FireAtWillKeys,
		&UContentionOrderSettings::ReturnFireKeys, &UContentionOrderSettings::HoldFireKeys,
		&UContentionOrderSettings::CarefulKeys, &UContentionOrderSettings::FaceKeys, &UContentionOrderSettings::FallBackKeys};
	for (TArray<FKey> UContentionOrderSettings::* const List : NewLists)
	{
		UContentionOrderSettings* Empty = DuplicateObject(Shipped, GetTransientPackage());
		(Empty->*List).Reset();
		TestTrue(TEXT("a fire control or careful key list needs a key"), !Empty->Validate(Camera).IsEmpty());

		UContentionOrderSettings* OnStop = DuplicateObject(Shipped, GetTransientPackage());
		(OnStop->*List) = {EKeys::X};
		TestTrue(TEXT("a fire control or careful key on the stop key"), !OnStop->Validate(Camera).IsEmpty());

		UContentionOrderSettings* OnCamera = DuplicateObject(Shipped, GetTransientPackage());
		(OnCamera->*List) = {EKeys::W};
		TestTrue(TEXT("a fire control or careful key on a camera key"), !OnCamera->Validate(Camera).IsEmpty());
	}
	UContentionOrderSettings* HoldOnReturn = DuplicateObject(Shipped, GetTransientPackage());
	HoldOnReturn->HoldFireKeys = HoldOnReturn->ReturnFireKeys;
	TestTrue(TEXT("hold fire on the return fire key"), !HoldOnReturn->Validate(Camera).IsEmpty());

	UContentionOrderSettings* FaceOnFallBack = DuplicateObject(Shipped, GetTransientPackage());
	FaceOnFallBack->FaceKeys = FaceOnFallBack->FallBackKeys;
	TestTrue(TEXT("face on the fall back key"), !FaceOnFallBack->Validate(Camera).IsEmpty());

	UContentionHudSettings* NoDropFlash = DuplicateObject(GetDefault<UContentionHudSettings>(), GetTransientPackage());
	NoDropFlash->OrderDroppedFlashTicks = 0;
	TestTrue(TEXT("a refused-order flash needs a length"), !NoDropFlash->Validate().IsEmpty());

	UContentionOrderSettings* NoRestart = DuplicateObject(Shipped, GetTransientPackage());
	NoRestart->RestartKeys.Reset();
	TestTrue(TEXT("Enter (restart) needs a key"), !NoRestart->Validate(Camera).IsEmpty());

	UContentionOrderSettings* NoDelay = DuplicateObject(Shipped, GetTransientPackage());
	NoDelay->EndOfMatchKeyDelaySeconds = -1.f;
	TestTrue(TEXT("end-of-match key delay must be set"), !NoDelay->Validate(Camera).IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudClockTest, "Contention.Hud.Clock",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudClockTest::RunTest(const FString&)
{
	// T-HUD-9: remaining time rounds up, elapsed rounds down; red below 2,400 ticks.
	TestEqual(TEXT("36,000"), ClockText(36000), FString(TEXT("30:00")));
	TestEqual(TEXT("35,999 rounds up"), ClockText(35999), FString(TEXT("30:00")));
	TestEqual(TEXT("35,980"), ClockText(35980), FString(TEXT("29:59")));
	TestEqual(TEXT("2,400"), ClockText(2400), FString(TEXT("2:00")));
	TestFalse(TEXT("2,400 is white"), IsClockRed(2400, 2400));
	TestEqual(TEXT("2,399"), ClockText(2399), FString(TEXT("2:00")));
	TestTrue(TEXT("2,399 is red"), IsClockRed(2399, 2400));
	TestEqual(TEXT("1"), ClockText(1), FString(TEXT("0:01")));
	TestEqual(TEXT("0"), ClockText(0), FString(TEXT("0:00")));
	TestEqual(TEXT("no victory: tick 1,250 counts up"), ElapsedText(1250), FString(TEXT("1:02")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudPointsTest, "Contention.Hud.Points",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudPointsTest::RunTest(const FString&)
{
	// Meter ring (scenarios.md 7): |m| / C toward the side it leans to.
	TestTrue(TEXT("m > 0 leans A"), MeterLean(300) == ELean::A);
	TestTrue(TEXT("m < 0 leans B"), MeterLean(-1) == ELean::B);
	TestTrue(TEXT("m = 0 leans nowhere"), MeterLean(0) == ELean::None);
	TestEqual(TEXT("half"), MeterFill(300, 600), 0.5f);
	TestEqual(TEXT("full, B"), MeterFill(-600, 600), 1.f);
	TestEqual(TEXT("empty"), MeterFill(0, 600), 0.f);
	TestTrue(TEXT("contested needs both"), IsContested(1, 4) && !IsContested(0, 4) && !IsContested(3, 0));

	// Bleed (scenarios.md 4): only the side holding fewer points, by the difference.
	TestEqual(TEXT("1-1: nobody"), BleedFor(1, 1).Side, INDEX_NONE);
	TestEqual(TEXT("2-1: B bleeds"), BleedFor(2, 1).Side, 1);
	TestEqual(TEXT("2-1: by 1"), BleedFor(2, 1).Rate, 1u);
	TestEqual(TEXT("0-3: A bleeds"), BleedFor(0, 3).Side, 0);
	TestEqual(TEXT("0-3: by 3"), BleedFor(0, 3).Rate, 3u);
	TestEqual(TEXT("bleed text"), BleedText(1, 40), FString(TEXT("▼-1/2s")));

	// Toasts (hud.md 9.2).
	TestEqual(TEXT("we capture"), CapturedToast(TEXT("Village"), true).Text, FString(TEXT("Village captured")));
	TestTrue(TEXT("we capture: own colour"), CapturedToast(TEXT("Village"), true).bGoodForUs);
	TestEqual(TEXT("they capture"), CapturedToast(TEXT("Village"), false).Text, FString(TEXT("Enemy captured Village")));
	TestEqual(TEXT("ours neutralised"), NeutralisedToast(TEXT("Farm"), true).Text, FString(TEXT("Farm lost")));
	TestFalse(TEXT("ours neutralised: enemy colour"), NeutralisedToast(TEXT("Farm"), true).bGoodForUs);
	TestEqual(TEXT("theirs neutralised"), NeutralisedToast(TEXT("Ridge"), false).Text, FString(TEXT("Ridge neutralised")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudVehicleDamageTest, "Contention.Hud.VehicleDamage",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudVehicleDamageTest::RunTest(const FString&)
{
	using simcore::VehicleOutcome;
	// #151: the sim's rule is "shaken while tick < shakenUntil"; 0 means never shaken.
	TestEqual(TEXT("never shaken"), ShakenTicksLeft(500, 0), 0);
	TestEqual(TEXT("shaken for 200 steps from the event"), ShakenTicksLeft(1000, 1200), 200);
	TestEqual(TEXT("last shaken step"), ShakenTicksLeft(1199, 1200), 1);
	TestEqual(TEXT("over at shakenUntil"), ShakenTicksLeft(1200, 1200), 0);
	TestEqual(TEXT("long over"), ShakenTicksLeft(5000, 1200), 0);

	// The card's state line: fixed order, seconds rounded up, nothing for a sound vehicle.
	TestEqual(TEXT("sound"), VehicleMarksText({}), FString());
	TestFalse(TEXT("sound: no marks"), FVehicleMarks{}.Any());
	TestEqual(TEXT("immobilised"), VehicleMarksText({true, false, 0}), FString(TEXT("Immobilised")));
	TestEqual(TEXT("gun out"), VehicleMarksText({false, true, 0}), FString(TEXT("Gun out")));
	TestEqual(TEXT("shaken, 200 steps"), VehicleMarksText({false, false, 200}), FString(TEXT("Shaken 10 s")));
	TestEqual(TEXT("shaken, 1 step left rounds up"), VehicleMarksText({false, false, 1}), FString(TEXT("Shaken 1 s")));
	TestEqual(TEXT("shaken, 21 steps rounds up"), VehicleMarksText({false, false, 21}), FString(TEXT("Shaken 2 s")));
	TestEqual(TEXT("all three, in order"), VehicleMarksText({true, true, 140}),
		FString(TEXT("Immobilised · Gun out · Shaken 7 s")));
	TestTrue(TEXT("shaken alone is a mark"), FVehicleMarks{false, false, 5}.Any());
	// #388: the launch warning, first in the line, seconds rounded up; a mark of its own.
	TestEqual(TEXT("missile warning, 80 steps"), VehicleMarksText({false, false, 0, 80}), FString(TEXT("Missile 4 s")));
	TestEqual(TEXT("missile warning, 1 step rounds up"), VehicleMarksText({false, false, 0, 1}), FString(TEXT("Missile 1 s")));
	TestEqual(TEXT("missile warning leads the line"), VehicleMarksText({true, false, 0, 21}),
		FString(TEXT("Missile 2 s · Immobilised")));
	TestTrue(TEXT("a missile warning alone is a mark"), FVehicleMarks{false, false, 0, 5}.Any());
	TestFalse(TEXT("no warning left is no mark"), FVehicleMarks{false, false, 0, 0}.Any());
	// The sign flashes like a broken squad's: lit for the first half of each period.
	TestTrue(TEXT("lit at the start of a period"), WarningLit(0.f, 2.f));
	TestFalse(TEXT("dark in the second half"), WarningLit(0.3f, 2.f));
	TestTrue(TEXT("lit again next period"), WarningLit(0.5f, 2.f));
	TestFalse(TEXT("a zero rate never lights"), WarningLit(0.f, 0.f));

	// Feed lines (the issue's wording), one per outcome; none for no_effect.
	TestEqual(TEXT("mobility"), VehicleDamageLine(VehicleOutcome::Mobility), FString(TEXT("Tracks hit")));
	TestEqual(TEXT("firepower"), VehicleDamageLine(VehicleOutcome::Firepower), FString(TEXT("Main gun knocked out")));
	TestEqual(TEXT("shaken"), VehicleDamageLine(VehicleOutcome::Shaken), FString(TEXT("Crew shaken")));
	TestEqual(TEXT("knocked out"), VehicleDamageLine(VehicleOutcome::KnockedOut), FString(TEXT("Knocked out")));
	TestEqual(TEXT("brewed up"), VehicleDamageLine(VehicleOutcome::BrewedUp), FString(TEXT("Brewed up")));
	TestEqual(TEXT("no effect: no line"), VehicleDamageLine(VehicleOutcome::NoEffect), FString());
	TestEqual(TEXT("outside the enum: no line"), VehicleDamageLine(static_cast<VehicleOutcome>(200)), FString());

	// Whose it is decides the colour: damage to ours is bad for us, to theirs good.
	const TOptional<FPointToast> Ours = VehicleDamageToast(TEXT("Ardent"), VehicleOutcome::Mobility, true);
	TestTrue(TEXT("own vehicle: a line"), Ours.IsSet());
	TestEqual(TEXT("own vehicle: named"), Ours->Text, FString(TEXT("Ardent: Tracks hit")));
	TestFalse(TEXT("own vehicle: enemy colour"), Ours->bGoodForUs);
	const TOptional<FPointToast> Theirs = VehicleDamageToast(TEXT("Enemy tank"), VehicleOutcome::BrewedUp, false);
	TestEqual(TEXT("enemy vehicle"), Theirs->Text, FString(TEXT("Enemy tank: Brewed up")));
	TestTrue(TEXT("enemy vehicle: own colour"), Theirs->bGoodForUs);
	TestFalse(TEXT("no effect: no toast"), VehicleDamageToast(TEXT("Ardent"), VehicleOutcome::NoEffect, true).IsSet());

	// Crew lost only when CrewBailed reports no survivor.
	TestFalse(TEXT("two got out: no line"), CrewLostToast(TEXT("Ardent"), 2, true).IsSet());
	const TOptional<FPointToast> Lost = CrewLostToast(TEXT("Ardent"), 0, true);
	TestTrue(TEXT("none got out: a line"), Lost.IsSet());
	TestEqual(TEXT("crew lost text"), Lost->Text, FString(TEXT("Ardent: Crew lost")));
	TestFalse(TEXT("our crew lost: enemy colour"), Lost->bGoodForUs);
	TestTrue(TEXT("their crew lost: own colour"), CrewLostToast(TEXT("Enemy IFV"), 0, false)->bGoodForUs);

	// The feed: newest on top, at most MaxLines, and a repeated text is one line with a fresh timer (more in
	// Contention.Toasts.Feed, T-HUD-8).
	FToastFeed Feed;
	auto Line = [](const TCHAR* Text, float Born) {
		FFeedLine L;
		L.Text = Text;
		L.BornSeconds = Born;
		return L;
	};
	Feed.Push(Line(TEXT("Ardent 2: Crew shaken"), 1.f), 4, 10.f);
	Feed.Push(Line(TEXT("Enemy tank: Knocked out"), 2.f), 4, 10.f);
	TestEqual(TEXT("two lines"), Feed.Lines().Num(), 2);
	TestEqual(TEXT("newest on top"), Feed.Lines()[0].Text, FString(TEXT("Enemy tank: Knocked out")));
	Feed.Push(Line(TEXT("Ardent 2: Crew shaken"), 7.f), 4, 10.f);
	TestEqual(TEXT("the same text again: still two lines"), Feed.Lines().Num(), 2);
	TestEqual(TEXT("... moved to the top"), Feed.Lines()[0].Text, FString(TEXT("Ardent 2: Crew shaken")));
	TestEqual(TEXT("... with the new time"), Feed.Lines()[0].BornSeconds, 7.f);
	for (int32 I = 0; I < 5; ++I)
	{
		Feed.Push(Line(*FString::Printf(TEXT("line %d"), I), 8.f + I), 4, 10.f);
	}
	TestEqual(TEXT("a fifth pushes the oldest out"), Feed.Lines().Num(), 4);
	TestEqual(TEXT("newest kept"), Feed.Lines()[0].Text, FString(TEXT("line 4")));
	TestEqual(TEXT("oldest kept is line 1"), Feed.Lines()[3].Text, FString(TEXT("line 1")));
	Feed.Push(Feed.Lines()[3], 4, 10.f); // pushing a line of the list itself is safe
	TestEqual(TEXT("re-pushed from the list: on top"), Feed.Lines()[0].Text, FString(TEXT("line 1")));
	TestEqual(TEXT("re-pushed from the list: still four"), Feed.Lines().Num(), 4);
	Feed.Push(Line(TEXT("last"), 20.f), 0, 10.f);
	TestEqual(TEXT("a limit below 1 keeps one line"), Feed.Lines().Num(), 1);

	// Enemy vehicles are called by class, never by name (hud.md 9.2).
	TestEqual(TEXT("mbt"), EnemyVehicleWord(simcore::UnitClass::Mbt), FString(TEXT("Enemy tank")));
	TestEqual(TEXT("ifv"), EnemyVehicleWord(simcore::UnitClass::Ifv), FString(TEXT("Enemy IFV")));
	TestEqual(TEXT("apc"), EnemyVehicleWord(simcore::UnitClass::Apc), FString(TEXT("Enemy APC")));
	TestEqual(TEXT("other"), EnemyVehicleWord(simcore::UnitClass::Truck), FString(TEXT("Enemy vehicle")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudBannerTest, "Contention.Hud.Banner",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudBannerTest::RunTest(const FString&)
{
	// hud.md 9.3: Victory / Defeat / Draw from the local player's view, with the reason.
	using simcore::MatchEndReason;
	using simcore::MatchOutcome;
	using simcore::MatchState;
	TestFalse(TEXT("running: no banner"), BannerFor(MatchOutcome{}, 0).IsSet());

	const MatchOutcome AdcByTickets{MatchState::Won, 0, MatchEndReason::Tickets, 16760};
	const TOptional<FBanner> Won = BannerFor(AdcByTickets, 0);
	TestTrue(TEXT("winner sees Victory"), Won.IsSet() && Won->Result == EBannerResult::Victory);
	TestEqual(TEXT("victory title"), Won->Title, FString(TEXT("Victory")));
	TestEqual(TEXT("tickets: held more ground"), Won->Reason, FString(TEXT("Held more ground")));
	const TOptional<FBanner> Lost = BannerFor(AdcByTickets, 1);
	TestTrue(TEXT("loser sees Defeat"), Lost.IsSet() && Lost->Result == EBannerResult::Defeat);
	TestEqual(TEXT("defeat title"), Lost->Title, FString(TEXT("Defeat")));

	const MatchOutcome Annihilation{MatchState::Won, 0, MatchEndReason::Annihilation, 6176};
	TestEqual(TEXT("annihilation: enemy destroyed"), BannerFor(Annihilation, 0)->Reason, FString(TEXT("Enemy destroyed")));
	const MatchOutcome Time{MatchState::Won, 1, MatchEndReason::Time, 36000};
	TestEqual(TEXT("time"), BannerFor(Time, 1)->Reason, FString(TEXT("Time")));
	const MatchOutcome Even{MatchState::Draw, 0, MatchEndReason::Time, 36000};
	const TOptional<FBanner> Draw = BannerFor(Even, 0);
	TestTrue(TEXT("draw"), Draw.IsSet() && Draw->Result == EBannerResult::Draw && Draw->Title == TEXT("Draw"));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudStrategicTest, "Contention.Hud.Strategic",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudStrategicTest::RunTest(const FString&)
{
	// #330: the strategic zoom is a threshold on the camera height.
	TestFalse(TEXT("tactical band (90 m) is not strategic"), IsStrategicZoom(90.f, 200.f));
	TestTrue(TEXT("at the threshold"), IsStrategicZoom(200.f, 200.f));
	TestTrue(TEXT("operational band"), IsStrategicZoom(1500.f, 200.f));

	// Every unit type the slice fields (slice.md 2: ten roles, two sides) gets a symbol glyph that is never a letter or a
	// missing role; the roles of the table that GlyphFor folds into the rifle cross keep their own symbol.
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	if (!TestTrue(TEXT("data loads"), Data.ok()))
	{
		return false;
	}
	const char* SliceTypes[] = {"adc_rifle_squad", "adc_mg_team", "adc_at_team", "adc_recon_team", "adc_guided_mortar",
		"adc_combat_engineers", "adc_ltv", "adc_apc", "adc_ifv", "adc_mbt", "edp_rifle_squad", "edp_mg_team", "edp_at_team",
		"edp_recon_team", "edp_mortar_team", "edp_engineers", "edp_ltv", "edp_apc", "edp_ifv", "edp_mbt"};
	TMap<simcore::UnitRole, EGlyph> ByRole;
	int32 Found = 0;
	for (const char* Id : SliceTypes)
	{
		const simcore::UnitDef* Unit = nullptr;
		for (const simcore::UnitDef& U : Data.tables.units)
		{
			if (U.id == Id)
			{
				Unit = &U;
			}
		}
		if (!TestNotNull(UTF8_TO_TCHAR(Id), Unit))
		{
			continue;
		}
		++Found;
		const FGlyph G = StrategicGlyphFor(Unit->unitClass, Unit->role);
		TestTrue(*FString::Printf(TEXT("%s has a drawn symbol, not a letter"), UTF8_TO_TCHAR(Id)), G.Kind != EGlyph::Letter);
		if (const EGlyph* Seen = ByRole.Find(Unit->role))
		{
			TestTrue(*FString::Printf(TEXT("%s: both sides share one glyph per role"), UTF8_TO_TCHAR(Id)), *Seen == G.Kind);
		}
		ByRole.Add(Unit->role, G.Kind);
	}
	TestEqual(TEXT("all twenty slice types found"), Found, 20);
	TSet<EGlyph> Distinct;
	for (const TPair<simcore::UnitRole, EGlyph>& P : ByRole)
	{
		Distinct.Add(P.Value);
	}
	// Ten roles, nine symbols: the IFV and the APC share the mechanised oval (hud.md 4).
	TestEqual(TEXT("ten roles"), ByRole.Num(), 10);
	TestEqual(TEXT("nine distinct symbols"), Distinct.Num(), 9);
	TestTrue(TEXT("GlyphFor is unchanged for recon"), GlyphFor(simcore::UnitClass::Infantry, simcore::UnitRole::Recon).Kind == EGlyph::Infantry);

	// Each strategic setting is checked on its own: zeroing any one makes the settings unusable.
	{
		const UContentionHudSettings* Shipped = GetDefault<UContentionHudSettings>();
		TestEqual(TEXT("the shipped settings are valid"), Shipped->Validate(), FString());
		const TPair<const TCHAR*, TFunction<void(UContentionHudSettings&)>> Breaks[] = {
			{TEXT("StrategicHeightMetres"), [](UContentionHudSettings& S) { S.StrategicHeightMetres = 0.f; }},
			{TEXT("SymbolPixels"), [](UContentionHudSettings& S) { S.SymbolPixels = FVector2D::ZeroVector; }},
			{TEXT("SymbolEnemyPixels"), [](UContentionHudSettings& S) { S.SymbolEnemyPixels = FVector2D::ZeroVector; }},
			{TEXT("SymbolMergePixels"), [](UContentionHudSettings& S) { S.SymbolMergePixels = 0.f; }},
			{TEXT("SymbolDashPixels"), [](UContentionHudSettings& S) { S.SymbolDashPixels = 0.f; }},
		};
		for (const auto& Break : Breaks)
		{
			UContentionHudSettings* Bad = DuplicateObject(Shipped, GetTransientPackage());
			Break.Value(*Bad);
			TestFalse(*FString::Printf(TEXT("%s of zero is refused"), Break.Key), Bad->Validate().IsEmpty());
		}
	}

	// Merge: same owner, type and selected state, closer than 24 px to the group's first symbol.
	TArray<FSymbolItem> Items;
	Items.Add({FVector2D(100, 100), 0, 1, false}); // 0
	Items.Add({FVector2D(110, 100), 0, 1, false}); // 1: 10 px from 0, merges
	Items.Add({FVector2D(100, 120), 0, 2, false}); // 2: another type
	Items.Add({FVector2D(105, 100), 1, 1, false}); // 3: another owner
	Items.Add({FVector2D(120, 100), 0, 1, true});  // 4: selected, stays apart
	Items.Add({FVector2D(124, 100), 0, 1, false}); // 5: exactly 24 px from 0: not closer, so apart
	Items.Add({FVector2D(100, 123), 0, 1, false}); // 6: 23 px: merges
	const TArray<TArray<int32>> Groups = MergeSymbols(Items, 24.f);
	TestEqual(TEXT("group count"), Groups.Num(), 5);
	TestTrue(TEXT("0, 1 and 6 merge"), Groups[0] == TArray<int32>({0, 1, 6}));
	TestTrue(TEXT("other type alone"), Groups[1] == TArray<int32>({2}));
	TestTrue(TEXT("other owner alone"), Groups[2] == TArray<int32>({3}));
	TestTrue(TEXT("selected alone"), Groups[3] == TArray<int32>({4}));
	TestTrue(TEXT("24 px apart is not merged"), Groups[4] == TArray<int32>({5}));
	int32 Total = 0;
	for (const TArray<int32>& G : Groups)
	{
		Total += G.Num();
	}
	TestEqual(TEXT("every symbol in one group"), Total, Items.Num());
	return true;
}

namespace
{
// Text width in reference px as the HUD measures it: UCanvas::TextSize on the small font scaled to the text height
// (AContentionHUD::TextSizePx), at scale 1.
float RefTextWidth(const FString& Text, float PxRef)
{
	UFont* Font = GEngine->GetSmallFont();
	UCanvas* Canvas = NewObject<UCanvas>(GetTransientPackage());
	const float TextScale = PxRef / FMath::Max(1.f, Font->GetMaxCharHeight());
	float W = 0.f;
	float H = 0.f;
	Canvas->TextSize(Font, Text, W, H, TextScale, TextScale);
	return W;
}

TArray<FOrderButtonRect> ShippedOrderBar(const UContentionHudSettings& S, float ScreenWidth, bool bSmokeShown = true, bool bFireMissionShown = true,
	bool bScreenShown = true, bool bCarryShown = true)
{
	const UContentionOrderSettings* Orders = GetDefault<UContentionOrderSettings>();
	FOrderBarMetrics M;
	M.ButtonHeight = S.ButtonHeightPixels;
	M.Padding = S.ButtonPaddingPixels;
	M.Gap = S.ButtonGapPixels;
	M.KeyGap = OrderKeyGapPixels;
	M.LabelPx = S.TextPixels;
	M.KeyPx = S.TextPixels * 0.85f;
	M.Margin = S.MarginPixels;
	return LayoutOrderBar(ScreenWidth, S.ReferenceHeightPixels, M, RefTextWidth,
		[Orders](EOrderButton B) { return OrderButtonKey(*Orders, B); }, bSmokeShown, bFireMissionShown, bScreenShown, bCarryShown);
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudPanelLayoutTest, "Contention.Hud.PanelLayout",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudPanelLayoutTest::RunTest(const FString&)
{
	// T-HUD-11 (hud.md 5.4, #178), with the shipped ini values.
	const UContentionHudSettings* S = GetDefault<UContentionHudSettings>();
	FString Why = S->Validate();
	if (!TestTrue(TEXT("shipped HUD settings validate"), Why.IsEmpty()))
	{
		return false;
	}
	const auto CardAt = [S](int32 I, int32 N) {
		return SmallCardTopLeft(I, N, S->SmallCardsPerRow, S->SmallCardPixels, S->SmallCardGapPixels, S->MarginPixels,
			S->ReferenceHeightPixels);
	};
	const FVector2D Five[] = {{16, 752}, {116, 752}, {216, 752}, {316, 752}, {16, 820}};
	for (int32 I = 0; I < 5; ++I)
	{
		TestEqual(*FString::Printf(TEXT("5 cards: card %d x"), I), CardAt(I, 5).X, Five[I].X);
		TestEqual(*FString::Printf(TEXT("5 cards: card %d y"), I), CardAt(I, 5).Y, Five[I].Y);
	}
	for (int32 I = 0; I < 4; ++I)
	{
		TestEqual(*FString::Printf(TEXT("4 cards: card %d is on row y = 820"), I), CardAt(I, 4).Y, 820.0);
	}
	for (int32 I = 0; I < 8; ++I)
	{
		TestEqual(*FString::Printf(TEXT("8 cards: card %d row"), I), CardAt(I, 8).Y, I < 4 ? 752.0 : 820.0);
	}

	// Panel right edge: the last card of a full row.
	const double PanelRight = CardAt(3, 8).X + S->SmallCardPixels.X;
	TestEqual(TEXT("panel right edge"), PanelRight, 412.0);

	// Order bar: each row at most 560 px wide, and 16 px right of the panel at 1,440 x 900 (16:10), 1,600 x 900 and
	// 1,920 x 1,080 (everything x 1.2: the layout runs in reference px, so the screen width is 1,920 / 1.2).
	constexpr float BudgetPixels = 560.f;
	const float Widths[] = {1440.f, 1600.f, 1920.f / 1.2f};
	for (float W : Widths)
	{
		const TArray<FOrderButtonRect> Bar = ShippedOrderBar(*S, W);
		TestEqual(TEXT("every button is placed"), Bar.Num(), static_cast<int32>(EOrderButton::Count));
		for (int32 Row = 0; Row < 2; ++Row)
		{
			FBox2D RowBox(ForceInit);
			for (const FOrderButtonRect& B : Bar)
			{
				if (ButtonRow(B.Button) == Row)
				{
					RowBox += B.Rect;
				}
			}
			const double RowWidth = RowBox.Max.X - RowBox.Min.X;
			AddInfo(FString::Printf(TEXT("screen %.0f: row %d is %.1f px wide, left edge %.1f"), W, Row, RowWidth, RowBox.Min.X));
			TestTrue(*FString::Printf(TEXT("screen %.0f: row %d is %.1f px, at most %.0f"), W, Row, RowWidth, BudgetPixels),
				RowWidth <= BudgetPixels);
			TestTrue(*FString::Printf(TEXT("screen %.0f: row %d starts at %.1f, at least 16 px right of the panel (%.0f)"), W,
						 Row, RowBox.Min.X, PanelRight),
				RowBox.Min.X >= PanelRight + 16.0);
		}
		// #197: SMOKE is the last button of row 2, and is left out (nothing else moves position by its absence beyond the
		// centring) while no selected squad has smoke.
		const FOrderButtonRect* Smoke = Bar.FindByPredicate([](const FOrderButtonRect& B) { return B.Button == EOrderButton::Smoke; });
		TestTrue(TEXT("SMOKE is placed"), Smoke != nullptr);
		if (Smoke)
		{
			TestEqual(TEXT("SMOKE is on row 2"), ButtonRow(EOrderButton::Smoke), 1);
			const FOrderButtonRect* Hold = Bar.FindByPredicate([](const FOrderButtonRect& B) { return B.Button == EOrderButton::HoldFire; });
			TestTrue(TEXT("SMOKE is right of HOLD FIRE"), Hold && Smoke->Rect.Min.X >= Hold->Rect.Max.X);
			TestEqual(TEXT("on the same line"), Smoke->Rect.Min.Y, Hold ? Hold->Rect.Min.Y : -1.0);
			TestEqual(TEXT("SMOKE's key is B"), OrderButtonKey(*GetDefault<UContentionOrderSettings>(), EOrderButton::Smoke), FString(TEXT("B")));
		}
		// #188: FIRE MISSION (T) is the last button of row 1, left out while no selected squad is an indirect squad.
		const FOrderButtonRect* Fire = Bar.FindByPredicate([](const FOrderButtonRect& B) { return B.Button == EOrderButton::FireMission; });
		TestTrue(TEXT("FIRE MISSION is placed"), Fire != nullptr);
		if (Fire)
		{
			TestEqual(TEXT("FIRE MISSION is on row 1"), ButtonRow(EOrderButton::FireMission), 0);
			const FOrderButtonRect* Back = Bar.FindByPredicate([](const FOrderButtonRect& B) { return B.Button == EOrderButton::FallBack; });
			TestTrue(TEXT("FIRE MISSION is right of FALL BACK"), Back && Fire->Rect.Min.X >= Back->Rect.Max.X);
			TestEqual(TEXT("on the same line"), Fire->Rect.Min.Y, Back ? Back->Rect.Min.Y : -1.0);
			TestEqual(TEXT("its key is T"), OrderButtonKey(*GetDefault<UContentionOrderSettings>(), EOrderButton::FireMission), FString(TEXT("T")));
			TestEqual(TEXT("its label"), FString(ButtonLabel(EOrderButton::FireMission)), FString(TEXT("FIRE MISSION")));
		}
		const TArray<FOrderButtonRect> NoFireBar = ShippedOrderBar(*S, W, true, false);
		TestEqual(TEXT("without an indirect squad, one button fewer"), NoFireBar.Num(), static_cast<int32>(EOrderButton::Count) - 1);
		TestFalse(TEXT("and it is not FIRE MISSION"), NoFireBar.ContainsByPredicate([](const FOrderButtonRect& B) { return B.Button == EOrderButton::FireMission; }));
		// #840: SCREEN (K) is the last button of row 2, after SMOKE, left out while no selected squad carries grenades.
		const FOrderButtonRect* Screen = Bar.FindByPredicate([](const FOrderButtonRect& B) { return B.Button == EOrderButton::Screen; });
		if (TestTrue(TEXT("SCREEN is placed"), Screen != nullptr && Smoke != nullptr))
		{
			TestEqual(TEXT("SCREEN is on row 2"), ButtonRow(EOrderButton::Screen), 1);
			TestTrue(TEXT("SCREEN is right of SMOKE"), Screen->Rect.Min.X >= Smoke->Rect.Max.X);
			TestEqual(TEXT("its key is K"), OrderButtonKey(*GetDefault<UContentionOrderSettings>(), EOrderButton::Screen), FString(TEXT("K")));
			TestEqual(TEXT("its label"), FString(ButtonLabel(EOrderButton::Screen)), FString(TEXT("SCREEN")));
			TestTrue(TEXT("SCREEN is in the sim"), IsButtonAvailable(EOrderButton::Screen));
		}
		const TArray<FOrderButtonRect> NoScreenBar = ShippedOrderBar(*S, W, true, true, false);
		TestEqual(TEXT("without grenades, one button fewer"), NoScreenBar.Num(), static_cast<int32>(EOrderButton::Count) - 1);
		TestFalse(TEXT("and it is not SCREEN"), NoScreenBar.ContainsByPredicate([](const FOrderButtonRect& B) { return B.Button == EOrderButton::Screen; }));
		// #1257: CARRY (J) is the last button of row 2, after SCREEN, left out while no selected squad has wounded to carry.
		const FOrderButtonRect* Carry = Bar.FindByPredicate([](const FOrderButtonRect& B) { return B.Button == EOrderButton::Carry; });
		if (TestTrue(TEXT("CARRY is placed"), Carry != nullptr && Screen != nullptr))
		{
			TestEqual(TEXT("CARRY is on row 2"), ButtonRow(EOrderButton::Carry), 1);
			TestTrue(TEXT("CARRY is right of SCREEN"), Carry->Rect.Min.X >= Screen->Rect.Max.X);
			TestEqual(TEXT("on the same line as SCREEN"), Carry->Rect.Min.Y, Screen->Rect.Min.Y);
			TestEqual(TEXT("its key is J"), OrderButtonKey(*GetDefault<UContentionOrderSettings>(), EOrderButton::Carry), FString(TEXT("J")));
			TestEqual(TEXT("its label"), FString(ButtonLabel(EOrderButton::Carry)), FString(TEXT("CARRY")));
			TestTrue(TEXT("CARRY is in the sim"), IsButtonAvailable(EOrderButton::Carry));
		}
		const TArray<FOrderButtonRect> NoCarryBar = ShippedOrderBar(*S, W, true, true, true, false);
		TestEqual(TEXT("without wounded, one button fewer"), NoCarryBar.Num(), static_cast<int32>(EOrderButton::Count) - 1);
		TestFalse(TEXT("and it is not CARRY"), NoCarryBar.ContainsByPredicate([](const FOrderButtonRect& B) { return B.Button == EOrderButton::Carry; }));
		const TArray<FOrderButtonRect> NoSmokeBar = ShippedOrderBar(*S, W, false);
		TestEqual(TEXT("without smoke, one button fewer"), NoSmokeBar.Num(), static_cast<int32>(EOrderButton::Count) - 1);
		TestFalse(TEXT("and it is not SMOKE"), NoSmokeBar.ContainsByPredicate([](const FOrderButtonRect& B) { return B.Button == EOrderButton::Smoke; }));
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHudSummaryCutTest, "Contention.Hud.SummaryCut",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHudSummaryCutTest::RunTest(const FString&)
{
	// hud.md 5.4: text longer than the room ends in an ellipsis and fits; text that fits is untouched.
	const auto Width = [](const FString& T, float) { return static_cast<float>(T.Len()) * 10.f; }; // 10 px a character
	TestEqual(TEXT("fits"), CutWithEllipsis(TEXT("9/9  1 pinned"), 12.f, 130.f, Width), FString(TEXT("9/9  1 pinned")));
	const FString Cut = CutWithEllipsis(TEXT("9/9  1 pinned"), 12.f, 100.f, Width);
	TestEqual(TEXT("cut from the right, ellipsis last"), Cut, FString(TEXT("9/9  1 pi\u2026")));
	TestTrue(TEXT("the cut fits"), Width(Cut, 12.f) <= 100.f);
	TestEqual(TEXT("a space before the cut is dropped"), CutWithEllipsis(TEXT("ab cd"), 12.f, 30.f, Width), FString(TEXT("ab\u2026")));
	TestTrue(TEXT("no room for even the ellipsis: empty"), CutWithEllipsis(TEXT("abc"), 12.f, 5.f, Width).IsEmpty());

	// The shipped summary panel is 396 px (hud.md 5.4), and the widest line the roster can make (a long type name and
	// three states) is cut inside it.
	const UContentionHudSettings* S = GetDefault<UContentionHudSettings>();
	TestEqual(TEXT("summary panel width"), S->SummaryMaxWidthPixels, 396.f);
	const FString Long = TEXT("12/12  4 suppressed · 4 pinned · 4 broken · 4 suppressed · 4 pinned · 4 broken");
	const float Room = S->SummaryMaxWidthPixels - 2.f * 6.f - S->SummaryLinePixels * 0.8f - 120.f;
	const FString Fit = CutWithEllipsis(Long, S->TextPixels, Room, RefTextWidth);
	TestTrue(TEXT("long counts are cut to the room"), RefTextWidth(Fit, S->TextPixels) <= Room);
	TestTrue(TEXT("and end in an ellipsis"), Fit.EndsWith(TEXT("\u2026")));
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
