// Tests for ContentionFilm (#1321): the switches, the film.txt line, the camera script and the auto-director. The recorder itself
// (frames, the camera, the end hash) is checked by a film run (tools/unreal/run_film.ps1 -CheckHash).

#include "ContentionFilm.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

using namespace ContentionFilm;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionFilmSettingsTest, "Contention.Film.Settings",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionFilmSettingsTest::RunTest(const FString&)
{
	FSettings S;
	FString Error;
	TestTrue(TEXT("no -ContentionFilm: fine, no film"), ParseSettings(TEXT("-game -ContentionSeconds=30"), S, Error));
	TestTrue(TEXT("no film: Dir empty"), S.Dir.IsEmpty());

	TestTrue(TEXT("a film"), ParseSettings(TEXT("-ContentionFilm=D:/w/f -ContentionFilmFrom=60 -ContentionFilmTo=300"), S, Error));
	TestEqual(TEXT("dir"), S.Dir, FString(TEXT("D:/w/f")));
	TestEqual(TEXT("from"), S.FromSeconds, 60.0);
	TestEqual(TEXT("to"), S.ToSeconds, 300.0);
	TestEqual(TEXT("5 fps by default"), S.Fps, 5);
	TestTrue(TEXT("auto-director by default"), S.CameraFile.IsEmpty());
	TestFalse(TEXT("no HUD by default"), S.bHud);

	TestTrue(TEXT("fps, camera, HUD"), ParseSettings(TEXT("-ContentionFilm=x -ContentionFilmTo=10 -ContentionFilmFps=10 "
		"-ContentionFilmCamera=D:/c.json -ContentionFilmHud"), S, Error));
	TestEqual(TEXT("fps 10"), S.Fps, 10);
	TestEqual(TEXT("from defaults to 0"), S.FromSeconds, 0.0);
	TestEqual(TEXT("camera"), S.CameraFile, FString(TEXT("D:/c.json")));
	TestTrue(TEXT("HUD"), S.bHud);

	TestFalse(TEXT("3 fps does not divide 20 ticks"), ParseSettings(TEXT("-ContentionFilm=x -ContentionFilmTo=10 -ContentionFilmFps=3"), S, Error));
	TestTrue(TEXT("the error names the switch"), Error.Contains(TEXT("ContentionFilmFps")));
	TestFalse(TEXT("fps with a sign"), ParseSettings(TEXT("-ContentionFilm=x -ContentionFilmTo=10 -ContentionFilmFps=+5"), S, Error));
	TestFalse(TEXT("fps with trailing text"), ParseSettings(TEXT("-ContentionFilm=x -ContentionFilmTo=10 -ContentionFilmFps=5abc"), S, Error));
	TestFalse(TEXT("fps 0"), ParseSettings(TEXT("-ContentionFilm=x -ContentionFilmTo=10 -ContentionFilmFps=0"), S, Error));
	TestFalse(TEXT("To is needed"), ParseSettings(TEXT("-ContentionFilm=x"), S, Error));
	TestFalse(TEXT("To after From"), ParseSettings(TEXT("-ContentionFilm=x -ContentionFilmFrom=20 -ContentionFilmTo=20"), S, Error));
	TestFalse(TEXT("From not negative"), ParseSettings(TEXT("-ContentionFilm=x -ContentionFilmFrom=-1 -ContentionFilmTo=20"), S, Error));
	TestFalse(TEXT("From a number"), ParseSettings(TEXT("-ContentionFilm=x -ContentionFilmFrom=abc -ContentionFilmTo=20"), S, Error));

	TestEqual(TEXT("5 fps: every 4 ticks"), TicksPerFrame(5), 4u);
	TestEqual(TEXT("20 fps: every tick"), TicksPerFrame(20), 1u);
	TestEqual(TEXT("1 fps: every 20 ticks"), TicksPerFrame(1), 20u);
	TestEqual(TEXT("60 s is tick 1200"), TickAt(60.0), 1200u);
	TestEqual(TEXT("a time between ticks: the next"), TickAt(0.01), 1u);
	TestEqual(TEXT("0 s"), TickAt(0.0), 0u);
	TestEqual(TEXT("clock 61.2 s"), Clock(1224), FString(TEXT("1:01.2")));
	TestEqual(TEXT("clock 0"), Clock(0), FString(TEXT("0:00.0")));
	TestEqual(TEXT("clock 5 min"), Clock(6000), FString(TEXT("5:00.0")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionFilmEventsLineTest, "Contention.Film.EventsLine",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionFilmEventsLineTest::RunTest(const FString&)
{
	TestEqual(TEXT("nothing: a dash"), EventsLine(TArray<FFilmEvent>()), FString(TEXT("-")));
	auto Make = [](EKind K, const TCHAR* Text = TEXT("")) {
		FFilmEvent E;
		E.Kind = K;
		E.Text = Text;
		return E;
	};
	TArray<FFilmEvent> Events = {Make(EKind::Shot), Make(EKind::Kill, TEXT("sq 7 edp_rifle_squad by sq 2 adc_rifle_squad (adc_rifle)")),
		Make(EKind::Shot), Make(EKind::Hit), Make(EKind::BuildingDamaged, TEXT("house_1 (b3) state 2"))};
	TestEqual(TEXT("counts, then each listed event in step order"), EventsLine(Events),
		FString(TEXT("shots 2, hits 1 | kill: sq 7 edp_rifle_squad by sq 2 adc_rifle_squad (adc_rifle) | building damaged: house_1 (b3) state 2")));
	TestEqual(TEXT("only counted kinds"), EventsLine(TArray<FFilmEvent>{Make(EKind::RoundLaunched), Make(EKind::Blast), Make(EKind::RoundLaunched)}),
		FString(TEXT("rounds fired 2, blasts 1")));
	TArray<FFilmEvent> Many;
	for (int32 I = 0; I < 5; ++I)
	{
		Many.Add(Make(EKind::Smoke, TEXT("x")));
	}
	TestEqual(TEXT("past MaxDetail: +N more"), EventsLine(Many, 3), FString(TEXT("smoke: x | smoke: x | smoke: x | +2 more")));

	TestTrue(TEXT("a kill is notable"), IsNotable(EKind::Kill));
	TestTrue(TEXT("a breach is notable"), IsNotable(EKind::Breached));
	TestTrue(TEXT("a wounded man lost is notable"), IsNotable(EKind::WoundedLost));
	for (uint8 K = 0; K < static_cast<uint8>(EKind::Count); ++K)
	{
		TestNotEqual(FString::Printf(TEXT("kind %u has a name"), K), FString(KindName(static_cast<EKind>(K))), FString(TEXT("?")));
		TestFalse(FString::Printf(TEXT("kind %u is not both counted and one the director cuts to"), K),
			IsCounted(static_cast<EKind>(K)) && IsNotable(static_cast<EKind>(K)));
	}
	TestFalse(TEXT("a shot is not"), IsNotable(EKind::Shot));
	TestFalse(TEXT("a bounce is not (it hurt nothing)"), IsNotable(EKind::Bounce));
	TestTrue(TEXT("shots are counted"), IsCounted(EKind::Shot));
	TestFalse(TEXT("kills are listed"), IsCounted(EKind::Kill));
	TestTrue(TEXT("a building damaged outranks a kill in one tick"), Priority(EKind::BuildingDamaged) > Priority(EKind::Kill));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionFilmCameraScriptTest, "Contention.Film.CameraScript",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionFilmCameraScriptTest::RunTest(const FString&)
{
	TArray<FCameraKey> Keys;
	FString Error;
	const bool bOk = ParseCameraScript(TEXT(R"({"note": "the lane", "keys": [
		{"t": 0, "at": [514, 680], "height": 50, "pitch": -40, "yaw": -90},
		{"t": 30.5, "follow": 3, "offset": [0, -20], "move": "ease", "ease_s": 3},
		{"t": 60, "follow": 0, "pitch": "bands", "move": "ease"}]})"), Keys, Error);
	TestTrue(FString::Printf(TEXT("a good script (%s)"), *Error), bOk);
	if (!TestEqual(TEXT("three keys"), Keys.Num(), 3))
	{
		return false;
	}
	TestFalse(TEXT("key 0: a point"), Keys[0].bFollow);
	TestTrue(TEXT("key 0: at"), Keys[0].At == FVector2f(514.f, 680.f));
	TestEqual(TEXT("key 0: height"), Keys[0].Height, 50.f);
	TestFalse(TEXT("key 0: a pitch value"), Keys[0].bBandsPitch);
	TestEqual(TEXT("key 0: pitch"), Keys[0].Pitch, -40.f);
	TestTrue(TEXT("key 0: yaw"), Keys[0].Yaw.IsSet() && Keys[0].Yaw.GetValue() == -90.f);
	TestEqual(TEXT("key 0: a cut by default"), Keys[0].EaseSeconds, 0.f);
	TestTrue(TEXT("key 1: follows"), Keys[1].bFollow);
	TestEqual(TEXT("key 1: force 3"), Keys[1].Squad, 3);
	TestTrue(TEXT("key 1: the offset"), Keys[1].At == FVector2f(0.f, -20.f));
	TestEqual(TEXT("key 1: ease 3 s"), Keys[1].EaseSeconds, 3.f);
	TestEqual(TEXT("key 1: t"), Keys[1].T, 30.5);
	TestFalse(TEXT("key 1: yaw kept"), Keys[1].Yaw.IsSet());
	TestTrue(TEXT("key 1: the bands' pitch by default"), Keys[1].bBandsPitch);
	TestEqual(TEXT("key 2: default height 40"), Keys[2].Height, 40.f);
	TestEqual(TEXT("key 2: ease 2 s by default"), Keys[2].EaseSeconds, 2.f);
	TestTrue(TEXT("key 2: no offset"), Keys[2].At == FVector2f::ZeroVector);
	TestEqual(TEXT("described"), DescribeKey(Keys[1]), FString(TEXT("follow force 3 +0 -20 h40 pitch bands, ease 3.0 s")));

	struct FBad
	{
		const TCHAR* Json;
		const TCHAR* Says;
	};
	const FBad Bad[] = {
		{TEXT("[]"), TEXT("JSON object")},
		{TEXT(R"({"keys": []})"), TEXT("non-empty")},
		{TEXT(R"({"keys": [{"t": 0, "at": [1, 2]}], "extra": 1})"), TEXT("unknown field \"extra\"")},
		{TEXT(R"({"keys": [{"t": 0, "at": [1, 2], "hieght": 30}]})"), TEXT("keys[0]: unknown field \"hieght\"")},
		{TEXT(R"({"keys": [{"t": 0}]})"), TEXT("one of")},
		{TEXT(R"({"keys": [{"t": 0, "at": [1, 2], "follow": 1}]})"), TEXT("one of")},
		{TEXT(R"({"keys": [{"t": "0", "at": [1, 2]}]})"), TEXT("\"t\"")},
		{TEXT(R"({"keys": [{"t": 5, "at": [1, 2]}, {"t": 5, "at": [1, 2]}]})"), TEXT("keys[1]: \"t\": keys go forward")},
		{TEXT(R"({"keys": [{"t": 0, "at": [1]}]})"), TEXT("\"at\"")},
		{TEXT(R"({"keys": [{"t": 0, "follow": 1.5}]})"), TEXT("force index")},
		{TEXT(R"({"keys": [{"t": 0, "follow": -1}]})"), TEXT("force index")},
		{TEXT(R"({"keys": [{"t": 0, "at": [1, 2], "offset": [0, 0]}]})"), TEXT("\"offset\" goes with")},
		{TEXT(R"({"keys": [{"t": 0, "at": [1, 2], "height": 160}]})"), TEXT("20..150")},
		{TEXT(R"({"keys": [{"t": 0, "at": [1, 2], "height": 10}]})"), TEXT("20..150")},
		{TEXT(R"({"keys": [{"t": 0, "at": [1, 2], "pitch": 10}]})"), TEXT("\"pitch\"")},
		{TEXT(R"({"keys": [{"t": 0, "at": [1, 2], "pitch": "low"}]})"), TEXT("\"pitch\"")},
		{TEXT(R"({"keys": [{"t": 0, "at": [1, 2], "move": "slide"}]})"), TEXT("\"move\"")},
		{TEXT(R"({"keys": [{"t": 0, "at": [1, 2], "ease_s": 2}]})"), TEXT("\"ease_s\" goes with")},
		{TEXT(R"({"keys": [{"t": 0, "at": [1, 2], "move": "ease", "ease_s": 20}]})"), TEXT("0.2..10")},
	};
	for (const FBad& B : Bad)
	{
		TestFalse(FString::Printf(TEXT("refused: %s"), B.Json), ParseCameraScript(B.Json, Keys, Error));
		TestTrue(FString::Printf(TEXT("%s: the error says %s (it says: %s)"), B.Json, B.Says, *Error), Error.Contains(B.Says));
		TestEqual(TEXT("no keys kept from a bad script"), Keys.Num(), 0);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionFilmDirectorTest, "Contention.Film.Director",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionFilmDirectorTest::RunTest(const FString&)
{
	auto Make = [](EKind K, uint32 Tick, uint32 Seq, float X) {
		FFilmEvent E;
		E.Kind = K;
		E.Tick = Tick;
		E.Seq = Seq;
		E.bHasAt = true;
		E.At = FVector2f(X, 0.f);
		return E;
	};
	FDirector D;
	TestFalse(TEXT("no event: no move"), D.Update(100));
	D.Offer(Make(EKind::Shot, 101, 0, 1.f));
	TestFalse(TEXT("a shot is not offered"), D.Update(102));
	FFilmEvent NoAt = Make(EKind::Kill, 101, 1, 1.f);
	NoAt.bHasAt = false;
	D.Offer(NoAt);
	TestFalse(TEXT("an event with no place is not offered"), D.Update(102));

	D.Offer(Make(EKind::Kill, 110, 3, 10.f));
	TestTrue(TEXT("the first notable event: go there at once"), D.Update(111));
	TestEqual(TEXT("to the kill"), D.Current().At.X, 10.f);
	TestFalse(TEXT("nothing newer: stay"), D.Update(112));

	D.Offer(Make(EKind::Kill, 120, 0, 20.f));
	TestFalse(TEXT("a newer kill inside the hold: stay"), D.Update(111 + HoldTicks - 1));
	D.Offer(Make(EKind::Kill, 130, 0, 30.f));
	TestTrue(TEXT("the hold is over: the most recent"), D.Update(111 + HoldTicks));
	TestEqual(TEXT("the most recent of the two"), D.Current().At.X, 30.f);
	TestFalse(TEXT("the hold starts again"), D.Update(111 + HoldTicks + 1));

	const uint32 Later = 111 + 3 * HoldTicks;
	TestFalse(TEXT("hold over but nothing newer: stay"), D.Update(Later));
	D.Offer(Make(EKind::Kill, 300, 0, 40.f));
	D.Offer(Make(EKind::BuildingDamaged, 300, 1, 50.f));
	D.Offer(Make(EKind::Kill, 300, 2, 60.f));
	TestTrue(TEXT("one tick, several events"), D.Update(Later + 1));
	TestEqual(TEXT("in one tick the higher priority"), D.Current().At.X, 50.f);
	TestTrue(TEXT("kind"), D.Current().Kind == EKind::BuildingDamaged);

	TArray<FSquadAt> Squads;
	TestEqual(TEXT("no squads: none"), NearestToEnemy(Squads), INDEX_NONE);
	Squads.Add({0, true, FVector2f(0.f, 0.f)});
	Squads.Add({0, true, FVector2f(0.f, 300.f)});
	TestEqual(TEXT("one side only: none"), NearestToEnemy(Squads), INDEX_NONE);
	Squads.Add({1, true, FVector2f(0.f, 500.f)});
	Squads.Add({1, false, FVector2f(0.f, 310.f)});
	TestEqual(TEXT("the squad nearest a living enemy (side 0's forward one)"), NearestToEnemy(Squads), 1);
	Squads[0].At = FVector2f(0.f, 290.f); // 210 m from the enemy, squad 1 is 200 m
	TestEqual(TEXT("the one followed is kept while within KeepMetres of the nearest"), NearestToEnemy(Squads, 0), 0);
	Squads[0].At = FVector2f(0.f, 200.f); // 300 m
	TestEqual(TEXT("and dropped once it is further"), NearestToEnemy(Squads, 0), 1);
	Squads[0].At = FVector2f(0.f, 0.f);
	Squads[1].bAlive = false;
	TestEqual(TEXT("a dead squad is not followed: the enemy's, as near as side 0's rear one"), NearestToEnemy(Squads), 0);
	TestEqual(TEXT("a dead squad is not kept"), NearestToEnemy(Squads, 1), 0);

	TestEqual(TEXT("near: an ease"), MoveSeconds(FVector2f(0.f, 0.f), FVector2f(30.f, 0.f)), EaseSeconds);
	TestEqual(TEXT("far: a cut"), MoveSeconds(FVector2f(0.f, 0.f), FVector2f(0.f, CutMetres + 1.f)), 0.f);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
