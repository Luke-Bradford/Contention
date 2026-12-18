#include "ContentionAudio.h"
#include "ContentionFog.h"
#include "ContentionVfx.h"
#include "Misc/AutomationTest.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundSubmix.h"

#if WITH_DEV_AUTOMATION_TESTS

// Combat audio rules (#353, docs/design/combat-audio.md 15: T-AUD-1..12), with the shipped data/audio.json and
// data/vfx.json. Run:
// UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Audio;Quit" -unattended
// -nullrhi -nosplash -log

namespace
{
using namespace ContentionAudio;

constexpr float Tol = 0.001f;
constexpr EAutomationTestFlags TestFlags = EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter;

bool LoadShipped(FAutomationTestBase& Test, FConfig& Out)
{
	return Test.TestTrue(TEXT("data/audio.json loads"), LoadConfig(Out));
}

void Near(FAutomationTestBase& Test, const FString& What, float Actual, float Expected, float Tolerance = Tol)
{
	Test.TestNearlyEqual(What, Actual, Expected, Tolerance);
}

const FLayered& Report(const FConfig& C, const TCHAR* Class)
{
	static const FLayered Empty;
	const FWeaponSound* W = C.ClassSound(Class);
	return W ? W->Report : Empty;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioHeardDistanceTest, "Contention.Audio.T01HeardDistanceAndDelay", TestFlags)
bool FAudioHeardDistanceTest::RunTest(const FString&)
{
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	const FPropagation& P = C.Prop;
	Near(*this, TEXT("d_h (300, 90)"), HeardDistance(300.f, 90.f, P), 300.135f);
	Near(*this, TEXT("delay (300, 90)"), Delay(HeardDistance(300.f, 90.f, P), P), 0.8750f);
	Near(*this, TEXT("d_h (0, 1500)"), HeardDistance(0.f, 1500.f, P), 150.f);
	Near(*this, TEXT("delay (0, 1500)"), Delay(150.f, P), 0.4373f);
	Near(*this, TEXT("delay capped (1500, 90)"), Delay(HeardDistance(1500.f, 90.f, P), P), 4.f);
	const float D2 = FVector2f::Distance(FVector2f(0.f, 0.f), FVector2f(1000.f, 30.f));
	Near(*this, TEXT("d2 30 m off"), D2, 1000.45f, 0.01f);
	Near(*this, TEXT("d_h 30 m off"), HeardDistance(D2, 90.f, P), 1000.490f);
	Near(*this, TEXT("delay 30 m off"), Delay(HeardDistance(D2, 90.f, P), P), 2.9169f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioLoudnessTest, "Contention.Audio.T02Loudness", TestFlags)
bool FAudioLoudnessTest::RunTest(const FString&)
{
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	const FPropagation& P = C.Prop;
	Near(*this, TEXT("rifle at 300.13"), 0.f + DistanceDb(300.13f, P), -23.64f, 0.005f);
	Near(*this, TEXT("tank gun at 1,200.03"), 12.f + DistanceDb(1200.03f, P), -21.27f, 0.005f);
	for (const float D : {0.f, 1.f, 5.f, 10.f})
	{
		Near(*this, FString::Printf(TEXT("no loss at %.0f m"), D), DistanceDb(D, P), 0.f);
	}
	TestFalse(TEXT("-40.01 dB not started"), Audible(100.f, 2500.f, -40.01f, P));
	TestTrue(TEXT("-39.99 dB started"), Audible(100.f, 2500.f, -39.99f, P));
	TestFalse(TEXT("beyond max_m not started"), Audible(2500.1f, 2500.f, 0.f, P));
	TestTrue(TEXT("at max_m started"), Audible(2500.f, 2500.f, 0.f, P));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioLayersTest, "Contention.Audio.T03Layers", TestFlags)
bool FAudioLayersTest::RunTest(const FString&)
{
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	const float W = C.Prop.XfadeFrac;
	const FLayered& Rifle = Report(C, TEXT("rifle"));
	const FLayered& Tank = Report(C, TEXT("tank_gun"));
	auto Check = [&](const TCHAR* What, const FLayerGains& G, float A, float B, float Cc, float D) {
		Near(*this, FString::Printf(TEXT("%s close"), What), G.Of(ELayer::Close), A);
		Near(*this, FString::Printf(TEXT("%s mid"), What), G.Of(ELayer::Mid), B);
		Near(*this, FString::Printf(TEXT("%s far"), What), G.Of(ELayer::Far), Cc);
		Near(*this, FString::Printf(TEXT("%s distant"), What), G.Of(ELayer::Distant), D);
	};
	Check(TEXT("rifle 300.13"), LayerGains(300.13f, Rifle.LayersM, W), 0.f, 0.7059f, 0.7084f, 0.f);
	Check(TEXT("rifle 9"), LayerGains(9.f, Rifle.LayersM, W), 1.f, 0.f, 0.f, 0.f);
	Check(TEXT("tank 1,200.03"), LayerGains(1200.03f, Tank.LayersM, W), 0.f, 0.f, 1.f, 0.f);
	Check(TEXT("rifle 3,000"), LayerGains(3000.f, Rifle.LayersM, W), 0.f, 0.f, 0.f, 1.f);
	int32 Bad = 0;
	for (int32 D = 0; D <= 5000; ++D)
	{
		const FLayerGains G = LayerGains(static_cast<float>(D), Rifle.LayersM, W);
		float Sum = 0.f;
		for (const float X : G.G)
		{
			Sum += X * X;
		}
		Bad += FMath::Abs(Sum - 1.f) > Tol ? 1 : 0;
	}
	TestEqual(TEXT("squares of the gains sum to 1 for d_h 0..5,000"), Bad, 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioLowpassTest, "Contention.Audio.T04Lowpass", TestFlags)
bool FAudioLowpassTest::RunTest(const FString&)
{
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	const FPropagation& P = C.Prop;
	Near(*this, TEXT("9 m"), LowpassHz(9.f, P), 20000.f);
	Near(*this, TEXT("300.13 m"), LowpassHz(300.13f, P), 9266.f, 1.f);
	Near(*this, TEXT("1,200.03 m"), LowpassHz(1200.03f, P), 3512.f, 1.f);
	Near(*this, TEXT("10,000 m"), LowpassHz(10000.f, P), 796.f, 1.f);
	Near(*this, TEXT("50,000 m"), LowpassHz(50000.f, P), 600.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioCrackTest, "Contention.Audio.T05Crack", TestFlags)
bool FAudioCrackTest::RunTest(const FString&)
{
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	const FPropagation& P = C.Prop;
	const FWeaponSound* Rifle = C.ClassSound(TEXT("rifle"));
	const FWeaponSound* Tank = C.ClassSound(TEXT("tank_gun"));
	const FWeaponSound* Mg = C.ClassSound(TEXT("mg"));
	const FWeaponSound* Agl = C.ClassSound(TEXT("agl"));
	if (!TestTrue(TEXT("classes"), Rifle && Tank && Mg && Agl && Rifle->Crack && Tank->Crack && Mg->Crack))
	{
		return false;
	}
	const FVector2f S(0.f, 0.f);
	const FVector2f E(300.f, 0.f);
	const float Tf = 0.3333f;
	const float R = Rifle->Crack->RadiusM;
	auto Heard = [&](const TCHAR* What, FVector2f F, float Expected) {
		const TOptional<float> T = CrackTime(S, E, F, Tf, R, P);
		if (TestTrue(FString::Printf(TEXT("%s heard"), What), T.IsSet()))
		{
			Near(*this, What, *T, Expected);
		}
	};
	auto None = [&](const TCHAR* What, FVector2f F) { TestFalse(What, CrackTime(S, E, F, Tf, R, P).IsSet()); };
	Heard(TEXT("focus (250, 10)"), FVector2f(250.f, 10.f), 0.3273f);
	None(TEXT("focus (-50, 5): behind"), FVector2f(-50.f, 5.f));
	None(TEXT("focus (5, 15): s_e < 0"), FVector2f(5.f, 15.f));
	Heard(TEXT("focus (310, 5)"), FVector2f(310.f, 5.f), 0.3692f);
	None(TEXT("focus (250, 25): r_c > 20"), FVector2f(250.f, 25.f));
	const TOptional<float> TankT = CrackTime(S, FVector2f(1200.f, 0.f), FVector2f(1000.f, 30.f), 0.7273f, Tank->Crack->RadiusM, P);
	if (TestTrue(TEXT("tank gun heard"), TankT.IsSet()))
	{
		Near(*this, TEXT("tank gun (1,000, 30)"), *TankT, 0.9413f);
	}
	const TOptional<float> MgT = CrackTime(S, FVector2f(600.f, 0.f), FVector2f(500.f, 12.f), 0.6f, Mg->Crack->RadiusM, P);
	if (TestTrue(TEXT("GPMG heard"), MgT.IsSet()))
	{
		Near(*this, TEXT("GPMG (500, 12)"), *MgT, 0.5691f);
	}
	TestFalse(TEXT("AGL has no crack"), Agl->Crack.IsSet());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioVolleyTest, "Contention.Audio.T06Volleys", TestFlags)
bool FAudioVolleyTest::RunTest(const FString&)
{
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	const FVolleyRules& V = C.Volley;
	const FWeaponSound* Rifle = C.ClassSound(TEXT("rifle"));
	if (!TestNotNull(TEXT("rifle"), Rifle))
	{
		return false;
	}
	// 400 m away, cells (10, 0) and (11, 0) of the 40 m grid.
	auto Shot = [](FVector2f At, uint32 Step, int32 Event, bool bUnseen = false) {
		FVolleyShot S;
		S.Class = TEXT("rifle");
		S.Source = At;
		S.Step = Step;
		S.EventIndex = Event;
		S.T0 = Step * 0.05f;
		S.bUnseen = bUnseen;
		return S;
	};
	TArray<FVolleyShot> Shots = {Shot({401.f, 5.f}, 30, 0), Shot({405.f, 10.f}, 30, 3), Shot({410.f, 20.f}, 31, 1),
		Shot({415.f, 30.f}, 32, 0), Shot({441.f, 5.f}, 31, 2), Shot({445.f, 15.f}, 32, 1)};
	TestTrue(TEXT("400 m joins a volley"), JoinsVolley(*Rifle, 400.f, V));
	TestEqual(TEXT("steps 30-32 are window 10"), VolleyWindow(30, V) == 10 && VolleyWindow(32, V) == 10, true);
	TArray<FVolleyVoice> Voices = GroupVolleys(Shots, V);
	if (TestEqual(TEXT("two voices"), Voices.Num(), 2))
	{
		Near(*this, TEXT("four: boost"), Voices[0].BoostDb, 3.010f);
		TestTrue(TEXT("four: volley files"), Voices[0].bVolleyFiles);
		TestEqual(TEXT("four: count"), Voices[0].Count, 4);
		Near(*this, TEXT("four: mean x"), Voices[0].Source.X, 407.75f);
		Near(*this, TEXT("four: first step time"), Voices[0].FirstT0, 30 * 0.05f);
		Near(*this, TEXT("two: boost"), Voices[1].BoostDb, 1.505f);
		TestFalse(TEXT("two: single files"), Voices[1].bVolleyFiles);
		// The voice starts at the first Shot's t0 + delay(mean point).
		const float Start = Voices[0].FirstT0 + Delay(HeardDistance(Voices[0].Source.Size(), 90.f, C.Prop), C.Prop);
		Near(*this, TEXT("four: start time"), Start, 1.5f + FVector2f(407.75f, 16.25f).Size() / 343.f + 0.0001f, 0.002f);
	}
	Shots.Add(Shot({402.f, 5.f}, 33, 0));
	TestEqual(TEXT("step 33 opens window 11"), VolleyWindow(33, V), static_cast<int64>(11));
	TestEqual(TEXT("a seventh Shot in step 33 is a third voice"), GroupVolleys(Shots, V).Num(), 3);
	TestFalse(TEXT("a Shot 50 m away plays its own voice"), JoinsVolley(*Rifle, 50.f, V));
	const TArray<FVolleyShot> Mixed = {Shot({401.f, 5.f}, 30, 0, true), Shot({405.f, 5.f}, 30, 1, false)};
	TestEqual(TEXT("a hidden and a shown shooter in one cell: two voices"), GroupVolleys(Mixed, V).Num(), 2);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioMixTest, "Contention.Audio.T07Mix", TestFlags)
bool FAudioMixTest::RunTest(const FString&)
{
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	Near(*this, TEXT("shots at 400"), MixDb(C, ECategory::Shots, 400.f), -3.181f);
	Near(*this, TEXT("impacts at 200"), MixDb(C, ECategory::Impacts, 200.f), -19.178f);
	Near(*this, TEXT("wind at 1,500"), MixDb(C, ECategory::Wind, 1500.f), -3.f);
	for (int32 I = 0; I < CategoryCount; ++I)
	{
		const ECategory Cat = static_cast<ECategory>(I);
		Near(*this, FString::Printf(TEXT("%s at 5 m"), CategoryName(Cat)), MixDb(C, Cat, 5.f), C.Mix[I][0]);
		Near(*this, FString::Printf(TEXT("%s at 3,000 m"), CategoryName(Cat)), MixDb(C, Cat, 3000.f), C.Mix[I][2]);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioEngineTest, "Contention.Audio.T08Engines", TestFlags)
bool FAudioEngineTest::RunTest(const FString&)
{
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	const FString Mbt = ChassisOf(C, TEXT("mbt"), true);
	TestEqual(TEXT("tracked mbt chassis"), Mbt, FString(TEXT("tracked_heavy")));
	const FChassis* Ch = C.Chassis.Find(Mbt);
	if (!TestNotNull(TEXT("tracked_heavy"), Ch))
	{
		return false;
	}
	const float VMax = 68.f / 3.6f; // adc_mbt road speed
	const FEngineMix Steady = EngineMix(*Ch, 8.33f, VMax, 8.33f, C.LoadMinDvMps);
	Near(*this, TEXT("s"), Steady.S, 0.441f);
	Near(*this, TEXT("pitch"), Steady.Pitch, 1.071f);
	Near(*this, TEXT("engine dB"), Steady.EngineDb, -1.59f, 0.002f);
	if (TestTrue(TEXT("tracks heard"), Steady.TracksDb.IsSet()))
	{
		Near(*this, TEXT("tracks dB"), *Steady.TracksDb, 0.f);
	}
	const FEngineMix Still = EngineMix(*Ch, 0.f, VMax, 0.f, C.LoadMinDvMps);
	Near(*this, TEXT("idle pitch"), Still.Pitch, 0.85f);
	Near(*this, TEXT("idle engine"), Still.EngineDb, -6.f);
	TestFalse(TEXT("tracks silent at rest"), Still.TracksDb.IsSet());
	const FEngineMix Accel = EngineMix(*Ch, 8.33f, VMax, 8.13f, C.LoadMinDvMps);
	Near(*this, TEXT("accelerating by 0.2 m/s: +3 dB"), Accel.EngineDb - Steady.EngineDb, 3.f);
	const FString Truck = ChassisOf(C, TEXT("truck"), false);
	TestEqual(TEXT("wheeled truck chassis"), Truck, FString(TEXT("wheeled_light")));
	const FChassis* TruckCh = C.Chassis.Find(Truck);
	if (TestNotNull(TEXT("wheeled_light"), TruckCh))
	{
		TestFalse(TEXT("no tracks voice"), EngineMix(*TruckCh, 5.f, 20.f, 5.f, C.LoadMinDvMps).TracksDb.IsSet());
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioBirdsTest, "Contention.Audio.T09Birds", TestFlags)
bool FAudioBirdsTest::RunTest(const FString&)
{
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	const FBirdRules& R = C.Birds;
	constexpr float Dt = 0.01f;
	// Steps from t = 0 (a disturbance then, and optionally at SecondAt) to t = Until, frame by frame.
	auto Run = [&](float Until, float SecondAt = -1.f) {
		FBirdState B;
		B.Disturb();
		const int32 Frames = FMath::RoundToInt32(Until / Dt);
		const int32 Second = SecondAt >= 0.f ? FMath::RoundToInt32(SecondAt / Dt) : -1;
		for (int32 F = 1; F <= Frames; ++F)
		{
			B.Step(Dt, R);
			if (F == Second)
			{
				B.Disturb();
			}
		}
		return B.M;
	};
	Near(*this, TEXT("m(0.5)"), Run(0.5f), 0.5f, 0.002f);
	Near(*this, TEXT("m(1)"), Run(1.f), 0.f, 0.002f);
	Near(*this, TEXT("m(19.9)"), Run(19.9f), 0.f);
	Near(*this, TEXT("m(35)"), Run(35.f), 0.5f, 0.002f);
	Near(*this, TEXT("m(50)"), Run(50.f), 1.f, 0.002f);
	TestTrue(TEXT("a second disturbance at 30 s: m falls again"), Run(30.5f, 30.f) < Run(30.f, 30.f));
	const FVector2f Focus(0.f, 0.f);
	TestFalse(TEXT("a Shot 260 m away (both points): no disturbance"),
		ShotDisturbs(FVector2f(260.f, 0.f), FVector2f(0.f, 260.f), Focus, R));
	TestTrue(TEXT("a Shot ending 200 m away disturbs"), ShotDisturbs(FVector2f(600.f, 0.f), FVector2f(200.f, 0.f), Focus, R));
	TestTrue(TEXT("an Impact 390 m away disturbs"), ImpactDisturbs(FVector2f(390.f, 0.f), Focus, R));
	// Battle bed (9): 12 Shots/s -> -9.23 dB; silent at 0.
	const TOptional<float> Bed = BattleBedDb(24, 0, C.BattleBed);
	if (TestTrue(TEXT("battle bed heard"), Bed.IsSet()))
	{
		Near(*this, TEXT("battle bed at 12 Shots/s"), *Bed, -9.23f, 0.005f);
	}
	TestFalse(TEXT("battle bed silent at 0"), BattleBedDb(0, 0, C.BattleBed).IsSet());
	// Beds (9): shares of the sampled surfaces.
	const TArray<FString> Cells = {TEXT("field"), TEXT("field"), TEXT("forest"), TEXT("building")};
	const TArray<float> Shares = BedShares(Cells, C);
	for (int32 B = 0; B < C.Beds.Num(); ++B)
	{
		const float Want = C.Beds[B].Name == TEXT("open") ? 0.5f : (C.Beds[B].Name == TEXT("water") ? 0.f : 0.25f);
		Near(*this, FString::Printf(TEXT("bed %s share"), *C.Beds[B].Name), Shares[B], Want);
	}
	TestFalse(TEXT("an empty bed is silent"), BedDb(-10.f, 0.f).IsSet());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioBudgetTest, "Contention.Audio.T10Budget", TestFlags)
bool FAudioBudgetTest::RunTest(const FString&)
{
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	const FBudget& B = C.Budget;
	const int32 ShotCap = B.Voices[static_cast<int32>(ECategory::Shots)];
	TestEqual(TEXT("shots cap"), ShotCap, 20);
	TArray<FVoiceKey> Playing;
	for (int32 I = 0; I < ShotCap; ++I)
	{
		Playing.Add({-30.f, static_cast<uint32>(I), 0, false, static_cast<float>(I)});
	}
	const int32 Rep = PickReplace(Playing, ShotCap, {-26.f, 100, 0, false, 0.f}, B);
	TestTrue(TEXT("-26 dB replaces the quietest"), Rep >= 0);
	TestEqual(TEXT("-28 dB is dropped"), PickReplace(Playing, ShotCap, {-28.f, 100, 0, false, 0.f}, B), DropNew);
	TestEqual(TEXT("room: starts free"), PickReplace(TArrayView<const FVoiceKey>(Playing.GetData(), 5), ShotCap,
		{-50.f, 100, 0, false, 0.f}, B), StartFree);
	TArray<FVoiceKey> Due;
	for (int32 I = 0; I < 17; ++I)
	{
		Due.Add({-10.f - I, 1, I, false, 0.f});
	}
	const TArray<int32> Starts = PickStarts(Due, B);
	TestEqual(TEXT("17 due: 16 start"), Starts.Num(), 16);
	TestFalse(TEXT("17 due: the quietest is dropped"), Starts.Contains(16));
	// A mortar_120 blast at -15 dB into a category full of -10 dB blasts.
	const int32 BlastCap = B.Voices[static_cast<int32>(ECategory::Blasts)];
	TArray<FVoiceKey> Blasts;
	for (int32 I = 0; I < BlastCap; ++I)
	{
		Blasts.Add({-10.f, static_cast<uint32>(I), 0, NeverDrops(ECategory::Blasts, false, -10.f, B), static_cast<float>(I)});
	}
	const FVoiceKey Mortar{-15.f, 200, 0, NeverDrops(ECategory::Blasts, false, -15.f, B), 0.f};
	TestTrue(TEXT("blast at -15 dB never drops"), Mortar.bNeverDrop);
	TestEqual(TEXT("blasts full of never-drop: the oldest is replaced"), PickReplace(Blasts, BlastCap, Mortar, B), 0);
	TestTrue(TEXT("incoming never drops"), NeverDrops(ECategory::Incoming, false, -59.f, B));
	TArray<FVoiceKey> Mixed = Due;
	Mixed.Add({-55.f, 2, 0, true, 0.f});
	TestTrue(TEXT("an incoming whistle always starts"), PickStarts(Mixed, B).Contains(17));
	int32 Sum = 0;
	for (int32 I = 0; I < CategoryCount; ++I)
	{
		Sum += B.Voices[I];
	}
	TestEqual(TEXT("per-category voices sum to real_voices"), Sum, B.RealVoices);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioFogTest, "Contention.Audio.T11Fog", TestFlags)
bool FAudioFogTest::RunTest(const FString&)
{
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	const FPropagation& P = C.Prop;
	const FLayered& Rifle = Report(C, TEXT("rifle"));
	// A hidden rifleman 600 m away fires at a target 30 m from the focus: heard from the streak start, as from 300 m.
	const FVector2f Focus(0.f, 0.f);
	const FVector2f Shooter(-630.f, 0.f);
	const FVector2f Target(-30.f, 0.f);
	const FVector2f From = ContentionFog::TracerStart(Shooter, Target, false, 40.f);
	Near(*this, TEXT("streak start"), From.X, -70.f);
	const float Dh = UnseenDistance(HeardDistance(FVector2f::Distance(From, Focus), 90.f, P), P);
	Near(*this, TEXT("heard as 300 m"), Dh, 300.f);
	Near(*this, TEXT("delay as 300 m"), Delay(Dh, P), 300.f / 343.f);
	Near(*this, TEXT("gain as 300 m"), DistanceDb(Dh, P), DistanceDb(300.f, P));
	const FLayerGains G = LayerGains(Dh, Rifle.LayersM, P.XfadeFrac);
	Near(*this, TEXT("layers as 300 m: mid"), G.Of(ELayer::Mid), 0.7071f);
	Near(*this, TEXT("layers as 300 m: far"), G.Of(ELayer::Far), 0.7071f);
	TestFalse(TEXT("a hidden enemy vehicle has no engine voice"), PlaysVehicle(false, true));
	TestTrue(TEXT("a shown vehicle has one"), PlaysVehicle(true, true));
	TestFalse(TEXT("a hidden enemy tube's launch is silent"), PlaysLaunch(false));
	TestTrue(TEXT("a blast is heard whatever the fog"), PlaysBlast(false));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioDataTest, "Contention.Audio.T12Data", TestFlags)
bool FAudioDataTest::RunTest(const FString&)
{
	FConfig C;
	ContentionVfx::FConfig Vfx;
	if (!LoadShipped(*this, C) || !TestTrue(TEXT("data/vfx.json loads"), ContentionVfx::LoadConfig(Vfx)))
	{
		return false;
	}
	for (const FString& Problem : CheckConfig(C, Vfx))
	{
		AddError(Problem);
	}
	TestTrue(TEXT("none is silent"), C.SilentClasses.Contains(TEXT("none")) && !C.ClassSound(TEXT("none")));
	// A missing set logs once and plays nothing.
	FMissingSets Missing;
	TestTrue(TEXT("first report logs"), Missing.Report(TEXT("shot_rifle")));
	TestFalse(TEXT("second report is quiet"), Missing.Report(TEXT("shot_rifle")));
	TestEqual(TEXT("one set reported"), Missing.Num(), 1);
	// Variation: never one of the last no_repeat files; with too few, what there is.
	FRandomStream R(7);
	const TArray<int32> Recent = {0, 1};
	for (int32 I = 0; I < 50; ++I)
	{
		TestEqual(TEXT("3 files, last two played: the third"), PickVariant(R, 3, Recent), 2);
	}
	const int32 Few = PickVariant(R, 2, Recent);
	TestTrue(TEXT("2 files, both recent: one of them"), Few == 0 || Few == 1);
	TestEqual(TEXT("no files: none"), PickVariant(R, 0, Recent), static_cast<int32>(INDEX_NONE));
	// A malformed file is refused with a reason.
	FConfig Bad;
	FString Error;
	TestFalse(TEXT("not JSON"), ParseConfig(TEXT("{"), Bad, Error));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAudioBurstAssetsTest, "Contention.Audio.BurstAssets", TestFlags)
bool FAudioBurstAssetsTest::RunTest(const FString&)
{
	// #1075: where each asset under /Game/Audio/<set> goes (UContentionAudioComponent::IndexFiles).
	auto Place = [](std::initializer_list<const TCHAR*> Folders, const TCHAR* Name) {
		TArray<FString> Parts;
		for (const TCHAR* F : Folders)
		{
			Parts.Add(F);
		}
		return PlaceAudioAsset(Parts, Name);
	};
	TestTrue(TEXT("the set's MetaSound"), Place({TEXT("shot_mg")}, TEXT("MS_shot_mg")).Kind == EAudioAsset::SetMetaSound);
	const FAudioAssetPlace Single = Place({TEXT("shot_mg"), TEXT("mid"), TEXT("single")}, TEXT("mg_mid_0"));
	TestTrue(TEXT("a layer's single file"), Single.Kind == EAudioAsset::File && Single.Layer == static_cast<int32>(ELayer::Mid)
		&& Single.Variant == 0);
	const FAudioAssetPlace Volley = Place({TEXT("shot_rifle"), TEXT("far"), TEXT("volley")}, TEXT("rifle_far_2"));
	TestTrue(TEXT("a layer's volley file"), Volley.Kind == EAudioAsset::File && Volley.Layer == static_cast<int32>(ELayer::Far)
		&& Volley.Variant == 1);
	const FAudioAssetPlace Plain = Place({TEXT("amb_birds")}, TEXT("birds_0"));
	TestTrue(TEXT("a file with no layer folder"), Plain.Kind == EAudioAsset::File && Plain.Layer == LayerCount);
	TestTrue(TEXT("a burst MetaSound"),
		Place({TEXT("shot_mg"), BurstFolder}, *BurstMetaSoundName(TEXT("shot_mg"), 2)).Kind == EAudioAsset::BurstMetaSound);
	TestEqual(TEXT("its name"), BurstMetaSoundName(TEXT("shot_mg"), 2), FString(TEXT("MS_shot_mg_burst_2")));
	TestTrue(TEXT("a burst wave is not a file of the set"),
		Place({TEXT("shot_mg"), BurstFolder, TEXT("close")}, TEXT("mg_close_0")).Kind == EAudioAsset::Skip);
	TestTrue(TEXT("another set's burst MetaSound in this folder is not this set's"),
		Place({TEXT("shot_mg"), BurstFolder}, TEXT("MS_shot_hmg_burst_0")).Kind == EAudioAsset::Skip);
	// The burst MetaSounds as setup_mg_burst.py saves them, read back in this fresh process: three, each through the limiter
	// submix as MS_shot_mg is.
	const FString Folder = FString::Printf(TEXT("/Game/Audio/shot_mg/%s/"), BurstFolder);
	auto Path = [&Folder](const FString& Name) { return Folder + Name + TEXT(".") + Name; };
	const USoundBase* First = LoadObject<USoundBase>(nullptr, *Path(BurstMetaSoundName(TEXT("shot_mg"), 0)), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!First)
	{
		AddInfo(TEXT("asset checks skipped: no /Game/Audio/shot_mg/burst in this project (tools/unreal/setup_mg_burst.py not run here)"));
		return true;
	}
	const USoundSubmixBase* Master =
		LoadObject<USoundSubmixBase>(nullptr, TEXT("/Game/Audio/SM_CombatMaster.SM_CombatMaster"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	for (int32 Edit = 0; Edit < 3; ++Edit)
	{
		const FString Name = BurstMetaSoundName(TEXT("shot_mg"), Edit);
		const USoundBase* Sound = LoadObject<USoundBase>(nullptr, *Path(Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (TestNotNull(*FString::Printf(TEXT("%s loads"), *Name), Sound))
		{
			TestTrue(*FString::Printf(TEXT("%s through SM_CombatMaster"), *Name), Master && Sound->SoundSubmixObject == Master);
		}
	}
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
