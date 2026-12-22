#include "ContentionFog.h"
#include "ContentionMapMesh.h"
#include "ContentionVfx.h"
#include "ContentionVfxComponent.h"
#include "Engine/Texture2D.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/world.h"

#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Combat effects rules (#223, docs/design/combat-vfx.md 10: T-VFX-1..12). Run:
// UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Vfx;Quit" -unattended -nullrhi
// -nosplash -log

namespace
{
using simcore::CombatEvent;
using simcore::CombatEventType;
using namespace ContentionVfx;

CombatEvent Ev(CombatEventType Type, uint32 Shooter, uint32 Target, uint32 Weapon = 0, bool bIndirect = false)
{
	CombatEvent E;
	E.type = Type;
	E.shooter = Shooter;
	E.target = Target;
	E.weapon = Weapon;
	E.indirect = bIndirect;
	return E;
}

bool LoadShipped(FAutomationTestBase& Test, FConfig& Out)
{
	return Test.TestTrue(TEXT("data/vfx.json loads"), LoadConfig(Out));
}

const simcore::DataLoadResult& ShippedData()
{
	static const simcore::DataLoadResult Data = simcore::loadDataDirectory(
		TCHAR_TO_UTF8(*FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")))));
	return Data;
}

uint32 WeaponIndex(const char* Id)
{
	const auto& W = ShippedData().tables.weapons;
	for (uint32 I = 0; I < W.size(); ++I)
	{
		if (W[I].id == Id)
		{
			return I;
		}
	}
	return UINT32_MAX;
}

const simcore::UnitDef* Unit(const char* Id)
{
	for (const simcore::UnitDef& U : ShippedData().tables.units)
	{
		if (U.id == Id)
		{
			return &U;
		}
	}
	return nullptr;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxPairingTest, "Contention.Vfx.Pairing",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxPairingTest::RunTest(const FString&)
{
	// T-VFX-1
	{
		const CombatEvent L[] = {Ev(CombatEventType::Shot, 1, 2), Ev(CombatEventType::CoverHit, 1, 2)};
		TestEqual(TEXT("shot + cover hit -> cover"), PairStep(L).Outcome[0], EOutcome::Cover);
		TestEqual(TEXT("cover ends at the CoverHit"), PairStep(L).End[0], 1);
	}
	{
		const CombatEvent L[] = {Ev(CombatEventType::Shot, 1, 2), Ev(CombatEventType::Hit, 1, 2)};
		TestEqual(TEXT("shot + hit -> hit"), PairStep(L).Outcome[0], EOutcome::Hit);
	}
	{
		const CombatEvent L[] = {Ev(CombatEventType::Shot, 1, 2)};
		TestEqual(TEXT("lone shot -> miss"), PairStep(L).Outcome[0], EOutcome::Miss);
		TestEqual(TEXT("a miss ends nowhere"), PairStep(L).End[0], INDEX_NONE);
	}
	{
		const uint32 Cannon = 7;
		const CombatEvent L[] = {Ev(CombatEventType::Shot, 3, 4, Cannon), Ev(CombatEventType::Impact, 3, 0, Cannon, false),
			Ev(CombatEventType::Hit, 3, 5, Cannon), Ev(CombatEventType::Hit, 3, 4, Cannon)};
		const FStepPairing P = PairStep(L);
		TestEqual(TEXT("cannon shot + direct impact -> direct HE"), P.Outcome[0], EOutcome::DirectHe);
		TestTrue(TEXT("Hit(3->5) is a blast victim"), P.BlastVictim[2]);
		TestTrue(TEXT("Hit(3->4) is a blast victim, not the shot's end"), P.BlastVictim[3]);
	}
	{
		const uint32 Mortar = 9;
		const CombatEvent L[] = {Ev(CombatEventType::Hit, 7, 8, Mortar), Ev(CombatEventType::Impact, 7, 0, Mortar, true)};
		const FStepPairing P = PairStep(L);
		TestTrue(TEXT("indirect: the Hit before its Impact is a blast victim"), P.BlastVictim[0]);
		TestEqual(TEXT("no Shot outcome"), P.Outcome[0], EOutcome::NotAShot);
	}
	{
		// Two shooters at one target, one CoverHit: only the matching shooter's round stopped on cover.
		const CombatEvent L[] = {Ev(CombatEventType::Shot, 1, 9), Ev(CombatEventType::Shot, 2, 9),
			Ev(CombatEventType::CoverHit, 2, 9)};
		const FStepPairing P = PairStep(L);
		TestEqual(TEXT("shooter 1 misses"), P.Outcome[0], EOutcome::Miss);
		TestEqual(TEXT("shooter 2 on cover"), P.Outcome[1], EOutcome::Cover);
	}
	{
		// Two shots of the same pair in one step (two steps folded into one frame are never paired: one step each).
		const CombatEvent L[] = {Ev(CombatEventType::Shot, 1, 2), Ev(CombatEventType::Hit, 1, 2), Ev(CombatEventType::Shot, 1, 2)};
		const FStepPairing P = PairStep(L);
		TestEqual(TEXT("first shot hits"), P.Outcome[0], EOutcome::Hit);
		TestEqual(TEXT("each Hit ends one Shot"), P.Outcome[2], EOutcome::Miss);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxTracerTest, "Contention.Vfx.Tracers",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxTracerTest::RunTest(const FString&)
{
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	// T-VFX-2
	const FWeaponClass& Mg = C.ClassOf(TEXT("gpmg_762"));
	for (int32 N = 0; N <= 5; ++N)
	{
		TestEqual(FString::Printf(TEXT("mg shot %d"), N), DrawsTracer(Mg, N), N % 2 == 0);
	}
	// #1344: every burst opens with a tracer; inside a burst the counter runs on (one in tracer_every).
	TestEqual(TEXT("first Shot starts a burst"), BurstShotCounter(5, -1.f), 0);
	TestEqual(TEXT("a Shot after a pause starts a burst"), BurstShotCounter(5, BurstResetS + 0.1f), 0);
	TestEqual(TEXT("a Shot inside a burst keeps the count"), BurstShotCounter(5, 0.3f), 5);
	{
		// An MG firing 2-Shot bursts (0.3 s apart, 2 s between bursts): each burst draws a tracer, on its first Shot.
		int32 Counter = 0, Tracers = 0;
		float Last = -1.f;
		for (int32 Burst = 0; Burst < 4; ++Burst)
		{
			for (int32 K = 0; K < 2; ++K)
			{
				const float Now = Burst * 2.f + K * 0.3f;
				const int32 N = BurstShotCounter(Counter, Last < 0.f ? -1.f : Now - Last);
				Tracers += DrawsTracer(Mg, N) && K == 0 ? 1 : 0;
				TestFalse(FString::Printf(TEXT("burst %d: no tracer on its second Shot"), Burst), K == 1 && DrawsTracer(Mg, N));
				Counter = N + 1;
				Last = Now;
			}
		}
		TestEqual(TEXT("one tracer in each of 4 bursts"), Tracers, 4);
	}
	TestFalse(TEXT("rifle never"), DrawsTracer(C.ClassOf(TEXT("rifle_556")), 0));
	TestTrue(TEXT("tank gun always (1)"), DrawsTracer(C.ClassOf(TEXT("cannon_120")), 1));
	TestTrue(TEXT("tank gun always (4)"), DrawsTracer(C.ClassOf(TEXT("cannon_120")), 4));
	const FWeaponClass& Breach = C.ClassOf(TEXT("breach_charge"));
	TestFalse(TEXT("breach charge: no tracer"), DrawsTracer(Breach, 0));
	TestFalse(TEXT("breach charge: no muzzle"), Breach.Muzzle.IsSet());
	TestTrue(TEXT("an unknown weapon draws as none"), C.ClassOf(TEXT("no_such_gun")).IsNone());

	// T-VFX-3
	TestEqual(TEXT("gpmg 425 m"), ArrivalTime(Mg, 425.f), 0.5f, 1e-3f);
	TestEqual(TEXT("hmg 1200 m capped"), ArrivalTime(C.ClassOf(TEXT("hmg_127")), 1200.f), 1.0f, 1e-3f);
	TestEqual(TEXT("atgm 2000 m capped"), ArrivalTime(C.ClassOf(TEXT("atgm_heavy")), 2000.f), 2.0f, 1e-3f);
	TestEqual(TEXT("agl 300 m"), ArrivalTime(C.ClassOf(TEXT("agl_40")), 300.f), 1.25f, 1e-3f);
	TestEqual(TEXT("rifle 250 m"), ArrivalTime(C.ClassOf(TEXT("rifle_556")), 250.f), 0.2778f, 1e-3f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxMissTest, "Contention.Vfx.MissPoint",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxMissTest::RunTest(const FString&)
{
	// T-VFX-4: gpmg (impact_scale 1.2, range 900) at a man 450 m away.
	const FVector2f S(100.f, 100.f);
	const FVector2f T(100.f, 550.f);
	bool bAllIn = true;
	for (int32 Seed = 0; Seed < 1000; ++Seed)
	{
		FRandomStream R = CosmeticStream(static_cast<uint32>(Seed), Seed % 7);
		const FVector2f M = MissPoint(R, S, T, 1.2f, 900.f);
		const float Over = M.Y - T.Y;
		const float Side = M.X - T.X;
		bAllIn &= Over >= 2.f - 1e-3f && Over <= 14.8f + 1e-3f && FMath::Abs(Side) <= 1.75f + 1e-3f;
	}
	TestTrue(TEXT("over in [2, 14.8], |side| <= 1.75"), bAllIn);
	FRandomStream A = CosmeticStream(4210, 3);
	FRandomStream B = CosmeticStream(4210, 3);
	TestTrue(TEXT("same step and index, same M"), MissPoint(A, S, T, 1.2f, 900.f).Equals(MissPoint(B, S, T, 1.2f, 900.f)));

	// #1046: a miss at a vehicle starts past its hull. Same draws: only `over` moves, by exactly ClearM.
	bool bPast = true;
	for (int32 Seed = 0; Seed < 200; ++Seed)
	{
		FRandomStream R0 = CosmeticStream(static_cast<uint32>(Seed), 1);
		FRandomStream R1 = CosmeticStream(static_cast<uint32>(Seed), 1);
		const FVector2f M0 = MissPoint(R0, S, T, 6.f, 3000.f);
		const FVector2f M1 = MissPoint(R1, S, T, 6.f, 3000.f, VehicleMissClearM);
		bPast &= FMath::IsNearlyEqual(M1.Y - M0.Y, VehicleMissClearM, 1e-3f) && FMath::IsNearlyEqual(M1.X, M0.X, 1e-3f)
			&& M1.Y - T.Y >= VehicleMissClearM + 2.f - 1e-3f;
	}
	TestTrue(TEXT("vehicle miss: over moved by ClearM alone, at least ClearM + 2 m past"), bPast);
	FRandomStream Rn = CosmeticStream(7, 1);
	FRandomStream Rz = CosmeticStream(7, 1);
	TestTrue(TEXT("negative ClearM is 0"), MissPoint(Rn, S, T, 1.f, 900.f, -5.f).Equals(MissPoint(Rz, S, T, 1.f, 900.f)));
	const simcore::DataLoadResult& Data = ShippedData();
	if (TestTrue(TEXT("data loads"), Data.ok()))
	{
		TestEqual(TEXT("clear of a tank"), MissClearM(Unit("adc_mbt")), VehicleMissClearM);
		TestEqual(TEXT("clear of a light vehicle"), MissClearM(Unit("adc_ltv")), VehicleMissClearM);
		TestEqual(TEXT("a man: 2.2 unchanged"), MissClearM(Unit("adc_rifle_squad")), 0.f);
		TestEqual(TEXT("an engineer: 2.2 unchanged"), MissClearM(Unit("adc_combat_engineers")), 0.f);
		TestEqual(TEXT("no unit"), MissClearM(nullptr), 0.f);

		// #1344: near misses. S fires north (+y) at T, his cover 1 m short of him; Side is across the line of fire.
		const FVector2f CoverAt = T - FVector2f(0.f, 1.f);
		TestTrue(TEXT("NearMissPoint: moved across the line only"),
			NearMissPoint(CoverAt, S, T, 0.5f).Equals(CoverAt + FVector2f(-0.5f, 0.f), 1e-3f));
		TestTrue(TEXT("NearMissPoint: shooter on the target is finite"), NearMissPoint(T, T, T, 0.5f).Equals(T + FVector2f(0.f, 0.5f), 1e-3f));
		FConfig Near;
		Near.NearMissShare = 0.5f;
		Near.NearMissSideM = 0.6f;
		int32 NearCount = 0, TankNear = 0, NoneNear = 0;
		bool bNearIn = true, bPastSame = true, bTankSame = true, bSameDraws = true, bAgree = true;
		for (int32 Seed = 0; Seed < 1000; ++Seed)
		{
			const uint32 Step = static_cast<uint32>(Seed);
			auto Cover = [&] { return CoverAt; };
			FRandomStream Man = CosmeticStream(Step, 1), Audio = CosmeticStream(Step, 1), Tank = CosmeticStream(Step, 1);
			FRandomStream Plain = CosmeticStream(Step, 1), PlainTank = CosmeticStream(Step, 1), None = CosmeticStream(Step, 1);
			bool bNear = false, bTankNear = false, bNoneNear = false;
			const FVector2f M = MissEnd(Man, S, T, 1.2f, 900.f, Unit("adc_rifle_squad"), Near, Cover, &bNear);
			// The audio passes no OutNear: the same event ends at the same point.
			bAgree &= M.Equals(MissEnd(Audio, S, T, 1.2f, 900.f, Unit("adc_rifle_squad"), Near, Cover), 0.f);
			const FVector2f Past = MissPoint(Plain, S, T, 1.2f, 900.f);
			bNearIn &= !bNear || (FMath::Abs(M.X - CoverAt.X) <= 0.6f + 1e-3f && FMath::IsNearlyEqual(M.Y, CoverAt.Y, 1e-3f));
			bPastSame &= bNear || M.Equals(Past, 0.f);
			const FVector2f V = MissEnd(Tank, S, T, 1.2f, 900.f, Unit("adc_mbt"), Near, Cover, &bTankNear);
			bTankSame &= V.Equals(MissPoint(PlainTank, S, T, 1.2f, 900.f, VehicleMissClearM), 0.f);
			MissEnd(None, S, T, 1.2f, 900.f, nullptr, Near, Cover, &bNoneNear);
			NearCount += bNear ? 1 : 0;
			TankNear += bTankNear ? 1 : 0;
			NoneNear += bNoneNear ? 1 : 0;
			bSameDraws &= Man.GetCurrentSeed() == Tank.GetCurrentSeed(); // whatever the target, the stream moves on alike
		}
		TestTrue(TEXT("near misses: about half of 1000"), NearCount > 430 && NearCount < 570);
		TestTrue(TEXT("near misses: on his cover, within side_m of the line"), bNearIn);
		TestTrue(TEXT("the other misses at a man end at the miss point"), bPastSame);
		TestTrue(TEXT("a miss at a tank ends at its miss point"), bTankSame);
		TestEqual(TEXT("no near miss at a tank"), TankNear, 0);
		TestEqual(TEXT("no near miss with no unit"), NoneNear, 0);
		TestTrue(TEXT("effects and audio agree"), bAgree);
		TestTrue(TEXT("same draws for a man and a tank"), bSameDraws);
	}

	// T-VFX-5
	std::optional<simcore::GameplayGrid> Grid = simcore::GameplayGrid::create(64, 64);
	if (!TestTrue(TEXT("grid"), Grid.has_value()))
	{
		return false;
	}
	Grid->setFeature(10, 10, simcore::Feature::Wall);
	Grid->setTerrain(20, 20, simcore::TerrainClass::Field);
	TestEqual(TEXT("wall cell"), SurfaceAt(&*Grid, FVector2f(21.f, 21.f)), FString(TEXT("wall")));
	TestEqual(TEXT("field cell"), SurfaceAt(&*Grid, FVector2f(41.f, 41.f)), FString(TEXT("field")));
	TestTrue(TEXT("off the map: no impact"), SurfaceAt(&*Grid, FVector2f(-5.f, 41.f)).IsEmpty());
	TestTrue(TEXT("off the far edge: no impact"), SurfaceAt(&*Grid, FVector2f(200.f, 41.f)).IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxArmourTest, "Contention.Vfx.Armour",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxArmourTest::RunTest(const FString&)
{
	// T-VFX-6 against the shipped weapons.csv and units.csv.
	const simcore::DataLoadResult& Data = ShippedData();
	if (!TestTrue(TEXT("data loads"), Data.ok()))
	{
		return false;
	}
	struct FCase { const char* Weapon; const char* Unit; EHitLook Want; };
	const FCase Cases[] = {
		{"rifle_556", "adc_mbt", EHitLook::Bounce},
		{"autocannon_30", "edp_mbt", EHitLook::Bounce},
		{"cannon_120", "adc_ifv", EHitLook::Penetration},
		{"cannon_120", "adc_mbt", EHitLook::Penetration},
	};
	for (const FCase& Case : Cases)
	{
		const uint32 W = WeaponIndex(Case.Weapon);
		const simcore::UnitDef* U = Unit(Case.Unit);
		if (!TestTrue(FString::Printf(TEXT("%hs and %hs exist"), Case.Weapon, Case.Unit), W != UINT32_MAX && U))
		{
			continue;
		}
		TestEqual(FString::Printf(TEXT("%hs on %hs"), Case.Weapon, Case.Unit), HitLook(Data.tables.weapons[W], U), Case.Want);
	}
	TestEqual(TEXT("no unit: soft"), HitLook(Data.tables.weapons[0], nullptr), EHitLook::Soft);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxShakeTest, "Contention.Vfx.Shake",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxShakeTest::RunTest(const FString&)
{
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	// T-VFX-7: the worked examples of 5.2 and 9.
	TestEqual(TEXT("mortar_120, 150 m, 90 m up"), ShakeAmplitude(C.BlastOf(TEXT("mortar_120")), 150.f, 90.f, C), 0.1f, 1e-3f);
	TestEqual(TEXT("mortar_120, 150 m, 350 m up"), ShakeAmplitude(C.BlastOf(TEXT("mortar_120")), 150.f, 350.f, C), 0.05f, 1e-3f);
	TestEqual(TEXT("howitzer_155, 50 m, 90 m up"), ShakeAmplitude(C.BlastOf(TEXT("howitzer_155")), 50.f, 90.f, C), 0.567f, 1e-3f);
	TestEqual(TEXT("mortar_81, 150 m, 90 m up"), ShakeAmplitude(C.BlastOf(TEXT("mortar_81")), 150.f, 90.f, C), 0.015625f, 1e-3f);
	TestEqual(TEXT("beyond the radius"), ShakeAmplitude(C.BlastOf(TEXT("mortar_81")), 200.f, 90.f, C), 0.f, 1e-6f);
	TestEqual(TEXT("operational height"), ShakeAmplitude(C.BlastOf(TEXT("howitzer_155")), 10.f, 1500.f, C), 0.f, 1e-6f);
	TestEqual(TEXT("max, not sum"), FMath::Max(0.1f, 0.3f), 0.3f); // the renderer keeps the largest live shake
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxLadderTest, "Contention.Vfx.DropLadder",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxLadderTest::RunTest(const FString&)
{
	// T-VFX-8
	TArray<FLiveKey> Misses;
	Misses.Init(FLiveKey{ERung::MissPuff, true, 10.f}, 300);
	Misses[17].DistanceM = 400.f; // the farthest goes first
	TestEqual(TEXT("cover hit evicts the farthest miss puff"), PickVictim(Misses, FLiveKey{ERung::HitPuff, true, 5.f}), 17);
	TArray<FLiveKey> Covers;
	Covers.Init(FLiveKey{ERung::HitPuff, true, 10.f}, 300);
	TestEqual(TEXT("miss puff into a pool of cover puffs is dropped"), PickVictim(Covers, FLiveKey{ERung::MissPuff, true, 1.f}),
		INDEX_NONE);
	TestEqual(TEXT("a blast always spawns (evicts)"), PickVictim(Covers, FLiveKey{ERung::Never, true, 1.f}), 0);
	TArray<FLiveKey> Blasts;
	Blasts.Init(FLiveKey{ERung::Never, true, 10.f}, 4);
	TestEqual(TEXT("a blast always spawns (over the cap)"), PickVictim(Blasts, FLiveKey{ERung::Never, true, 1.f}), SpawnOverCap);
	Misses[40].bOnScreen = false;
	TestEqual(TEXT("off screen before on screen"), PickVictim(Misses, FLiveKey{ERung::HitPuff, true, 5.f}), 40);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxFogDataTest, "Contention.Vfx.FogAndData",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxFogDataTest::RunTest(const FString&)
{
	// T-VFX-9: an unseen shooter's round is drawn over the last 40 m only (ContentionFog::TracerStart).
	const FVector2f S(0.f, 0.f);
	const FVector2f T(0.f, 300.f);
	TestTrue(TEXT("hidden: last 40 m"), ContentionFog::TracerStart(S, T, false, 40.f).Equals(FVector2f(0.f, 260.f), 1e-3f));
	TestTrue(TEXT("shown: from the muzzle"), ContentionFog::TracerStart(S, T, true, 40.f).Equals(S, 1e-3f));

	// T-VFX-10: vfx.json loads and maps every weapon in weapons.csv.
	FConfig C;
	if (!LoadShipped(*this, C) || !TestTrue(TEXT("data loads"), ShippedData().ok()))
	{
		return false;
	}
	const TArray<FString> Unmapped = UnmappedWeapons(C, ShippedData().tables);
	TestEqual(FString::Printf(TEXT("unmapped weapons: %s"), *FString::Join(Unmapped, TEXT(", "))), Unmapped.Num(), 0);
	FConfig Bad;
	FString Error;
	TestFalse(TEXT("a weapon naming no class is refused"),
		ParseConfig(TEXT("{\"weapon_classes\": {\"rifle\": {}}, \"weapons\": {\"x\": \"laser\"}}"), Bad, Error));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxReadScaleTest, "Contention.Vfx.ReadScale",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxReadScaleTest::RunTest(const FString&)
{
	// T-VFX-11 (#341, #355): real size in the close band, growing with camera distance past it, capped at max_scale.
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	TestEqual(TEXT("shipped close_max_m"), C.CloseMaxM, 40.f);
	TestEqual(TEXT("shipped max_scale"), C.MaxReadScale, 5.f);
	const float Max = C.MaxReadScale;
	TestEqual(TEXT("inside the close band"), ReadScale(25.f, C.CloseMaxM, Max), 1.f);
	TestEqual(TEXT("at the band's edge"), ReadScale(40.f, C.CloseMaxM, Max), 1.f);
	TestEqual(TEXT("ref100 (141 m to the focus)"), ReadScale(141.f, C.CloseMaxM, Max), 3.525f, 1e-4f);
	TestEqual(TEXT("capped (rts150, far)"), ReadScale(600.f, C.CloseMaxM, Max), 5.f);
	TestEqual(TEXT("bad distance"), ReadScale(-5.f, C.CloseMaxM, Max), 1.f);
	TestEqual(TEXT("NaN distance"), ReadScale(std::numeric_limits<float>::quiet_NaN(), C.CloseMaxM, Max), 1.f);
	TestEqual(TEXT("no band"), ReadScale(100.f, 0.f, Max), 1.f);
	TestEqual(TEXT("cap below 1 never shrinks"), ReadScale(100.f, 40.f, 0.5f), 1.f);
	TestEqual(TEXT("weight 0: real size"), ReadSize(50.f, 3.f, 0.f), 50.f);
	TestEqual(TEXT("weight primary: full scale"), ReadSize(50.f, 3.f, C.ReadPrimary), 150.f, 1e-3f);
	TestEqual(TEXT("weight secondary: half way"), ReadSize(50.f, 3.f, C.ReadSecondary), 100.f, 1e-3f);
	TestEqual(TEXT("weight blast (0.3)"), ReadSize(50.f, 3.f, C.ReadBlast), 80.f, 1e-3f);
	TestEqual(TEXT("weight clamped"), ReadSize(50.f, 3.f, 2.f), 150.f);
	// The other readability keys load with their spec values (7.5).
	TestEqual(TEXT("tracer_min_width_px"), C.TracerMinWidthPx, 3.f);
	TestEqual(TEXT("unseen_streak.min_width_px"), C.UnseenMinWidthPx, 1.5f);
	TestEqual(TEXT("tracer_halo.width_x"), C.TracerHaloWidthX, 3.f);
	TestEqual(TEXT("tracer_afterglow.drain_s"), C.TracerDrainS, 0.15f, 1e-6f);
	TestEqual(TEXT("tracer_mask.length_m"), C.TracerMaskLengthM, 15.f);
	TestEqual(TEXT("tracer_mask.max_length_m"), C.TracerMaskMaxLengthM, 20.f);
	TestTrue(TEXT("tracer_mask: the cap holds the length"), C.TracerMaskLengthM <= C.TracerMaskMaxLengthM);
	TestEqual(TEXT("muzzle_haze.grow_x"), C.HazeGrowX, 1.8f, 1e-6f);
	TestEqual(TEXT("impact_linger.grow_x"), C.LingerGrowX, 2.2f, 1e-6f);
	// A file without the readability block keeps the defaults, which are the shipped values (the #341 look).
	FConfig Bare;
	FString Error;
	if (TestTrue(TEXT("a bare file parses"), ParseConfig(TEXT("{\"weapon_classes\": {}, \"weapons\": {}}"), Bare, Error)))
	{
		TestEqual(TEXT("default max_scale"), Bare.MaxReadScale, C.MaxReadScale);
		TestEqual(TEXT("default blast weight"), Bare.ReadBlast, C.ReadBlast);
		TestEqual(TEXT("default tracer floor"), Bare.TracerMinWidthPx, C.TracerMinWidthPx);
		TestEqual(TEXT("default unseen floor"), Bare.UnseenMinWidthPx, C.UnseenMinWidthPx);
		TestEqual(TEXT("default haze life"), Bare.HazeLifeS, C.HazeLifeS);
		TestEqual(TEXT("default linger life"), Bare.LingerLifeX, C.LingerLifeX);
		TestEqual(TEXT("default mask length"), Bare.TracerMaskLengthM, C.TracerMaskLengthM);
		TestEqual(TEXT("default mask glow"), Bare.TracerMaskGlow, C.TracerMaskGlow);
		TestTrue(TEXT("default pale dust"), Bare.PaleDust.Equals(C.PaleDust, 0.002f));
		// #1344's keys are optional: without them the defaults are the shipped values.
		TestEqual(TEXT("default muzzle puff life"), Bare.MuzzlePuffLifeS, C.MuzzlePuffLifeS);
		TestEqual(TEXT("default muzzle puff alpha"), Bare.MuzzlePuffAlpha, C.MuzzlePuffAlpha);
		TestEqual(TEXT("default muzzle puff growth"), Bare.MuzzlePuffGrowX, C.MuzzlePuffGrowX);
		TestEqual(TEXT("default near-miss share"), Bare.NearMissShare, C.NearMissShare);
		TestEqual(TEXT("default near-miss spread"), Bare.NearMissSideM, C.NearMissSideM);
		TestEqual(TEXT("default kick life"), Bare.ImpactKickLifeS, C.ImpactKickLifeS);
		TestEqual(TEXT("default kick alpha"), Bare.ImpactKickAlpha, C.ImpactKickAlpha);
		TestEqual(TEXT("default kick growth"), Bare.ImpactKickGrowX, C.ImpactKickGrowX);
		TestEqual(TEXT("default chip life"), Bare.ChipLifeS, C.ChipLifeS);
		TestEqual(TEXT("default chip floor"), Bare.ChipMinPx, C.ChipMinPx);
		TestEqual(TEXT("default flash floor"), Bare.FlashMinPx, C.FlashMinPx);
		TestEqual(TEXT("default muzzle afterglow"), Bare.MuzzleAfterglowS, C.MuzzleAfterglowS);
	}
	// #1344: the shipped values of the new keys, and a bad value keeps the default or is clamped.
	TestEqual(TEXT("muzzle_puff.life_s"), C.MuzzlePuffLifeS, 1.f);
	TestEqual(TEXT("near_miss.share"), C.NearMissShare, 0.5f);
	TestEqual(TEXT("impact_kick.life_s"), C.ImpactKickLifeS, 0.45f, 1e-6f);
	TestEqual(TEXT("cover_chip.min_px"), C.ChipMinPx, 3.f);
	FConfig Odd;
	if (TestTrue(TEXT("odd values parse"), ParseConfig(TEXT("{\"weapon_classes\": {}, \"weapons\": {}, \"readability\": {"
		"\"near_miss\": {\"share\": 2, \"side_m\": -1}, \"impact_kick\": {\"life_s\": 1e300}}}"), Odd, Error)))
	{
		TestEqual(TEXT("share clamped to 1"), Odd.NearMissShare, 1.f);
		TestEqual(TEXT("negative spread clamped to 0"), Odd.NearMissSideM, 0.f);
		TestEqual(TEXT("a kick life past a float keeps the default"), Odd.ImpactKickLifeS, Bare.ImpactKickLifeS);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxDustTest, "Contention.Vfx.DustColour",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxDustTest::RunTest(const FString&)
{
	// T-VFX-12: linear RGB, +- 0.002 per channel.
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	const auto Near = [this](const TCHAR* What, const FLinearColor& Got, const FLinearColor& Want)
	{
		TestTrue(FString::Printf(TEXT("%s: got (%.4f, %.4f, %.4f)"), What, Got.R, Got.G, Got.B),
			FMath::IsNearlyEqual(Got.R, Want.R, 0.002f) && FMath::IsNearlyEqual(Got.G, Want.G, 0.002f)
				&& FMath::IsNearlyEqual(Got.B, Want.B, 0.002f));
	};
	const FLinearColor Open = C.SurfaceOf(TEXT("open")).Colour;
	Near(TEXT("open #8A7458"), Open, FLinearColor(0.2542f, 0.1746f, 0.0976f));
	Near(TEXT("pale_dust #C4BCAD"), C.PaleDust, FLinearColor(0.5520f, 0.5029f, 0.4179f));
	Near(TEXT("open-ground puff, mix 0.5"), ImpactDust(Open, C), FLinearColor(0.4031f, 0.3388f, 0.2577f));
	Near(TEXT("its blast column, x 0.9"), ColumnSoil(Open, false, C), FLinearColor(0.3628f, 0.3049f, 0.2320f));
	const FLinearColor Building = C.SurfaceOf(TEXT("building")).Colour;
	Near(TEXT("building column, x 0.8"), ColumnSoil(Building, true, C), Building * 0.8f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxSimHitLookTest, "Contention.Vfx.SimHitLook",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxSimHitLookTest::RunTest(const FString&)
{
	// #151: an armour hit looks as the sim ruled (its Bounce or Penetration after the Hit), not as the armour guess.
	using T = CombatEventType;
	const TArray<CombatEvent> Bounced = {Ev(T::Shot, 1, 9, 4), Ev(T::Hit, 1, 9, 4), Ev(T::Bounce, 1, 9, 4)};
	TestEqual(TEXT("Hit then Bounce"), SimHitLook(Bounced, 1, EHitLook::Penetration), EHitLook::Bounce);
	const TArray<CombatEvent> Holed = {Ev(T::Shot, 1, 9, 4), Ev(T::Hit, 1, 9, 4), Ev(T::Penetration, 1, 9, 4)};
	TestEqual(TEXT("Hit then Penetration"), SimHitLook(Holed, 1, EHitLook::Bounce), EHitLook::Penetration);

	// No verdict (a soft target, or a sim without the rules): the fallback stands.
	const TArray<CombatEvent> Soft = {Ev(T::Shot, 1, 9, 4), Ev(T::Hit, 1, 9, 4), Ev(T::Kill, 1, 9, 4)};
	TestEqual(TEXT("no verdict: fallback"), SimHitLook(Soft, 1, EHitLook::Soft), EHitLook::Soft);
	TestEqual(TEXT("no verdict: the guess"), SimHitLook(Soft, 1, EHitLook::Bounce), EHitLook::Bounce);

	// Another shooter's, target's or weapon's verdict is not this Hit's.
	const TArray<CombatEvent> Others = {Ev(T::Hit, 1, 9, 4), Ev(T::Bounce, 2, 9, 4), Ev(T::Bounce, 1, 8, 4),
		Ev(T::Bounce, 1, 9, 5), Ev(T::Penetration, 1, 9, 4)};
	TestEqual(TEXT("skips other triples"), SimHitLook(Others, 0, EHitLook::Soft), EHitLook::Penetration);

	// Two rounds from one gun at one target in a step: each Hit takes the verdict before the next Hit.
	const TArray<CombatEvent> Two = {Ev(T::Hit, 1, 9, 4), Ev(T::Bounce, 1, 9, 4), Ev(T::Hit, 1, 9, 4),
		Ev(T::Penetration, 1, 9, 4)};
	TestEqual(TEXT("first round bounced"), SimHitLook(Two, 0, EHitLook::Soft), EHitLook::Bounce);
	TestEqual(TEXT("second round went in"), SimHitLook(Two, 2, EHitLook::Soft), EHitLook::Penetration);
	const TArray<CombatEvent> FirstBare = {Ev(T::Hit, 1, 9, 4), Ev(T::Hit, 1, 9, 4), Ev(T::Penetration, 1, 9, 4)};
	TestEqual(TEXT("a Hit never takes the next Hit's verdict"), SimHitLook(FirstBare, 0, EHitLook::Soft), EHitLook::Soft);

	// Not a Hit, or off the list: the fallback.
	TestEqual(TEXT("a Shot's index"), SimHitLook(Bounced, 0, EHitLook::Soft), EHitLook::Soft);
	TestEqual(TEXT("past the end"), SimHitLook(Bounced, 7, EHitLook::Soft), EHitLook::Soft);
	TestEqual(TEXT("INDEX_NONE"), SimHitLook(Bounced, INDEX_NONE, EHitLook::Soft), EHitLook::Soft);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxWreckTest, "Contention.Vfx.Wreck",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxWreckTest::RunTest(const FString&)
{
	// #907: a wreck's fire and smoke over its life.
	FBrewUp Look;
	Look.BurnS = 100.f;
	Look.FadeS = 20.f;
	Look.GreySpreadS = 10.f;
	Look.GreyHoldS = 60.f;
	Look.SmoulderS = 40.f;
	Look.CatchS = 5.f;

	// Brewed up (fire from 0): alight at once, no grey until the fire dies down, then a smoulder.
	TestEqual(TEXT("brew-up: fire at once"), WreckLevels(0.f, 0.f, Look).Fire, 1.f);
	TestEqual(TEXT("brew-up: no grey under full fire"), WreckLevels(50.f, 0.f, Look).Grey, 0.f);
	const FWreckLevels Dying = WreckLevels(90.f, 0.f, Look); // half way through the fade
	TestEqual(TEXT("brew-up: fire half down"), Dying.Fire, 0.5f, 1e-5f);
	TestEqual(TEXT("brew-up: grey half back"), Dying.Grey, 0.5f, 1e-5f);
	TestEqual(TEXT("brew-up: out at BurnS"), WreckLevels(100.f, 0.f, Look).Fire, 0.f);
	TestEqual(TEXT("brew-up: smoulder starts full"), WreckLevels(100.f, 0.f, Look).Grey, 1.f);
	TestEqual(TEXT("brew-up: smoulder half gone"), WreckLevels(120.f, 0.f, Look).Grey, 0.5f, 1e-5f);
	TestEqual(TEXT("brew-up: ends"), WreckEndS(0.f, Look), 140.f);
	TestEqual(TEXT("brew-up: nothing at the end"), WreckLevels(140.f, 0.f, Look).Grey, 0.f);

	// Knocked out, catching at 20 s: grey thickens, the fire grows over CatchS, the grey giving way to it.
	TestEqual(TEXT("ko: grey starts thin"), WreckLevels(0.f, 20.f, Look).Grey, 0.f);
	TestEqual(TEXT("ko: grey half spread"), WreckLevels(5.f, 20.f, Look).Grey, 0.5f, 1e-5f);
	TestEqual(TEXT("ko: no fire before it catches"), WreckLevels(19.f, 20.f, Look).Fire, 0.f);
	const FWreckLevels Catching = WreckLevels(22.5f, 20.f, Look);
	TestEqual(TEXT("ko: fire half grown"), Catching.Fire, 0.5f, 1e-5f);
	TestEqual(TEXT("ko: grey half gone"), Catching.Grey, 0.5f, 1e-5f);
	TestEqual(TEXT("ko: full fire"), WreckLevels(30.f, 20.f, Look).Fire, 1.f);
	TestEqual(TEXT("ko: ends after its fire and smoulder"), WreckEndS(20.f, Look), 160.f);

	// Knocked out, never catching: grey that hangs, then smoulders away.
	TestEqual(TEXT("smoke only: no fire ever"), WreckLevels(30.f, -1.f, Look).Fire, 0.f);
	TestEqual(TEXT("smoke only: full grey"), WreckLevels(30.f, -1.f, Look).Grey, 1.f);
	TestEqual(TEXT("smoke only: thinning"), WreckLevels(80.f, -1.f, Look).Grey, 0.5f, 1e-5f);
	TestEqual(TEXT("smoke only: ends"), WreckEndS(-1.f, Look), 100.f);
	TestEqual(TEXT("smoke only: nothing at the end"), WreckLevels(100.f, -1.f, Look).Grey, 0.f);

	// Bad input: nothing, and no division by zero.
	TestEqual(TEXT("NaN age"), WreckLevels(NAN, 0.f, Look).Grey + WreckLevels(NAN, 0.f, Look).Fire, 0.f);
	TestEqual(TEXT("NaN fire time"), WreckLevels(10.f, NAN, Look).Grey + WreckLevels(10.f, NAN, Look).Fire, 0.f);
	TestEqual(TEXT("before death"), WreckLevels(-1.f, 0.f, Look).Grey, 0.f);
	Look.SmoulderS = 0.f;
	Look.GreySpreadS = 0.f;
	Look.CatchS = 0.f;
	TestEqual(TEXT("no smoulder: gone with the fire"), WreckLevels(100.f, 0.f, Look).Grey, 0.f);
	TestEqual(TEXT("no spread time: grey at once"), WreckLevels(0.f, -1.f, Look).Grey, 1.f);
	TestEqual(TEXT("no catch time: full at once"), WreckLevels(20.f, 20.f, Look).Fire, 1.f);

	// Looping clips: the fraction through, offset by the phase, wrapped.
	TestEqual(TEXT("loop start"), LoopAge(0.f, 2.f, 0.f), 0.f);
	TestEqual(TEXT("loop half"), LoopAge(3.f, 2.f, 0.f), 0.5f, 1e-5f);
	TestEqual(TEXT("loop phase wraps"), LoopAge(1.f, 2.f, 0.75f), 0.25f, 1e-5f);
	TestEqual(TEXT("loop of no length"), LoopAge(1.f, 0.f, 0.f), 0.f);
	TestEqual(TEXT("loop NaN"), LoopAge(NAN, 2.f, 0.f), 0.f);

	// #904: a blast's clip runs fast at first: ends fixed, ahead of linear in between, clamped, NaN at the start.
	TestEqual(TEXT("fast start: begins at 0"), FastStartAge(0.f), 0.f);
	TestEqual(TEXT("fast start: ends at 1"), FastStartAge(1.f), 1.f);
	TestEqual(TEXT("fast start: three quarters through at half time"), FastStartAge(0.5f), 0.75f, 1e-6f);
	TestTrue(TEXT("fast start: ahead of linear early"), FastStartAge(0.1f) > 0.1f);
	TestEqual(TEXT("fast start: before birth"), FastStartAge(-1.f), 0.f);
	TestEqual(TEXT("fast start: past the end"), FastStartAge(2.f), 1.f);
	TestEqual(TEXT("fast start: NaN"), FastStartAge(NAN), 0.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxDustKickTest, "Contention.Vfx.DustKick",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxDustKickTest::RunTest(const FString&)
{
	// #1046: an MG round on open ground (puff 0.5 m x impact_scale 1.2) in the shipped 3 m/s breeze toward +X.
	const float PuffCm = 60.f;
	const FVector Wind(300.f, 0.f, 0.f);
	float MinTile = TNumericLimits<float>::Max(), MaxTile = 0.f, MinLife = TNumericLimits<float>::Max(), MaxLife = 0.f;
	int32 Mirrored = 0;
	bool bDownwind = true, bDrifts = true, bLeanSane = true, bShade = true;
	const int32 N = 300;
	for (int32 Seed = 0; Seed < N; ++Seed)
	{
		FRandomStream R = CosmeticStream(static_cast<uint32>(Seed), 2);
		const FDustKick K = DustKick(R, PuffCm, Wind);
		MinTile = FMath::Min(MinTile, K.TileCm);
		MaxTile = FMath::Max(MaxTile, K.TileCm);
		MinLife = FMath::Min(MinLife, K.LifeS);
		MaxLife = FMath::Max(MaxLife, K.LifeS);
		Mirrored += K.FlipX < 0.f ? 1 : 0;
		bDownwind &= K.Axis.X > 0.f && K.Axis.Z > 0.9f; // leaned off upright toward the wind, never more than ~25 degrees
		bLeanSane &= FMath::IsNearlyEqual(K.Axis.Size(), 1.f, 1e-4f) && FMath::Abs(FMath::Abs(K.FlipX) - 1.05f) <= 0.2f + 1e-4f;
		bDrifts &= K.Drift.X > 0.f && FMath::IsNearlyZero(K.Drift.Y) && FMath::IsNearlyZero(K.Drift.Z);
		bShade &= K.Shade >= 0.85f && K.Shade <= 1.1f;
	}
	TestTrue(TEXT("tile: 2.4 puffs x 0.75-1.3"), MinTile >= PuffCm * DustTileX * 0.75f - 1e-3f && MaxTile <= PuffCm * DustTileX * 1.3f + 1e-3f);
	TestTrue(TEXT("sizes vary between hits (largest / smallest > 1.5)"), MaxTile / MinTile > 1.5f);
	TestTrue(TEXT("thinned out within 1.2-1.6 s"), MinLife >= 1.2f - 1e-3f && MaxLife <= 1.6f + 1e-3f && MaxLife - MinLife > 0.2f);
	TestTrue(TEXT("some mirrored, some not"), Mirrored > N / 4 && Mirrored < 3 * N / 4);
	TestTrue(TEXT("leaned downwind"), bDownwind);
	TestTrue(TEXT("unit axis, width 0.85-1.25"), bLeanSane);
	TestTrue(TEXT("carried downwind"), bDrifts);
	TestTrue(TEXT("shade 0.85-1.1"), bShade);
	FRandomStream Calm = CosmeticStream(11, 2);
	const FDustKick Still = DustKick(Calm, PuffCm, FVector::ZeroVector);
	TestTrue(TEXT("no wind: near upright, no drift"), Still.Axis.Z > 0.99f && Still.Drift.IsZero());
	FRandomStream A = CosmeticStream(4210, 3);
	FRandomStream B = CosmeticStream(4210, 3);
	const FDustKick KA = DustKick(A, PuffCm, Wind);
	const FDustKick KB = DustKick(B, PuffCm, Wind);
	TestTrue(TEXT("same impact, same kick"), KA.TileCm == KB.TileCm && KA.FlipX == KB.FlipX && KA.Axis == KB.Axis);

	// The tint: every shipped surface a kick is drawn on (look soil, mud or dust) stays under 1 at the brightest shade, unclamped,
	// so the clamp changes nothing in the game; a white soil is clamped to 1; a darker shade gives a darker tint.
	FConfig C;
	if (!LoadShipped(*this, C))
	{
		return false;
	}
	int32 Ground = 0;
	for (const TPair<FString, FPuffLook>& Pair : C.Surfaces)
	{
		const FPuffLook& S = Pair.Value;
		if (S.Look != TEXT("soil") && S.Look != TEXT("mud") && S.Look != TEXT("dust"))
		{
			continue;
		}
		++Ground;
		const FLinearColor Raw = FMath::Lerp(S.Colour, C.PaleDust, C.PaleDustMix * DustPaleMixX) * 1.1f;
		const float Max = FMath::Max3(Raw.R / DustAtlasMean.R, Raw.G / DustAtlasMean.G, Raw.B / DustAtlasMean.B);
		TestTrue(FString::Printf(TEXT("%s: tint under 1 unclamped (%.3f)"), *Pair.Key, Max), Max < 1.f);
		TestTrue(FString::Printf(TEXT("%s: the clamp changes nothing"), *Pair.Key),
			DustKickTint(S.Colour, 1.1f, C).Equals(FLinearColor(Raw.R / DustAtlasMean.R, Raw.G / DustAtlasMean.G, Raw.B / DustAtlasMean.B), 1e-5f));
		const FLinearColor Dark = DustKickTint(S.Colour, 0.85f, C);
		const FLinearColor Light = DustKickTint(S.Colour, 1.1f, C);
		TestTrue(FString::Printf(TEXT("%s: shade 0.85 darker than 1.1"), *Pair.Key), Dark.R < Light.R && Dark.G < Light.G && Dark.B < Light.B);
	}
	TestTrue(TEXT("the shipped data has ground surfaces"), Ground >= 3);
	const FLinearColor White = DustKickTint(FLinearColor::White, 1.1f, C);
	TestTrue(TEXT("white soil: clamped to 1"), White.R == 1.f && White.G == 1.f && White.B == 1.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxFlipBooksTest, "Contention.Vfx.FlipBooks",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxFlipBooksTest::RunTest(const FString&)
{
	// #1046: the flipbooks are all or none (UContentionVfxComponent::Init), so a project that has Codex's flips but not the new
	// dust_burst book (build_vfx.py --flip-only --only dust_burst) would draw every muzzle flash and puff with the old quads.
	// Paths[0] (the rifle flash, one of the first books built) probes whether this project has flipbooks at all. A project with
	// the older books but not the new dust_burst does not skip: it fails the "loads" check below, which is the point.
	const TArray<FString> Paths = UContentionVfxComponent::FlipMaterialPaths();
	if (!TestTrue(TEXT("flip table is not empty"), Paths.Num() > 0))
	{
		return false;
	}
	if (!LoadObject<UMaterialInterface>(nullptr, *Paths[0], nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		AddInfo(TEXT("skipped: no /Game/Fx flipbooks in this project (tools/unreal/build_vfx.py not run here)"));
		return true;
	}
	for (const FString& Path : Paths)
	{
		TestNotNull(*FString::Printf(TEXT("%s loads"), *Path), LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet));
	}
	const UMaterialInterface* Dust =
		LoadObject<UMaterialInterface>(nullptr, *UContentionVfxComponent::DustKickMaterialPath(), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (TestNotNull(TEXT("dust kick book"), Dust))
	{
		TestTrue(TEXT("dust kick: two-sided (drawn mirrored)"), Dust->IsTwoSided());
		TestTrue(TEXT("dust kick: used with instanced meshes"), Dust->GetMaterial_Concurrent()->bUsedWithInstancedStaticMeshes);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxBrewUpTest, "Contention.Vfx.BrewUp",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxBrewUpTest::RunTest(const FString&)
{
	// #151: a brewed-up vehicle burns for BurnS and dies down over the last FadeS.
	FBrewUp Look;
	Look.BurnS = 60.f;
	Look.FadeS = 15.f;
	TestEqual(TEXT("not alight yet"), BrewUpLevel(-1.f, Look), 0.f);
	TestEqual(TEXT("at once"), BrewUpLevel(0.f, Look), 1.f);
	TestEqual(TEXT("full until the fade"), BrewUpLevel(45.f, Look), 1.f);
	TestEqual(TEXT("a third into the fade"), BrewUpLevel(50.f, Look), 10.f / 15.f, 1e-5f);
	TestEqual(TEXT("out at BurnS"), BrewUpLevel(60.f, Look), 0.f);
	TestEqual(TEXT("out after"), BrewUpLevel(300.f, Look), 0.f);
	TestEqual(TEXT("NaN age"), BrewUpLevel(NAN, Look), 0.f);
	Look.FadeS = 0.f; // no fade: full, then out, and no division by zero
	TestEqual(TEXT("no fade: full to the end"), BrewUpLevel(59.9f, Look), 1.f);
	TestEqual(TEXT("no fade: out at BurnS"), BrewUpLevel(60.f, Look), 0.f);

	// Emissions: one each time rate x age passes a whole number, whatever the frame length.
	TestEqual(TEXT("one second at 3 a second"), BrewUpDue(0.f, 1.f, 3.f, 1.f), 3);
	TestEqual(TEXT("a 60 fps frame: usually none"), BrewUpDue(0.1f, 0.1f + 1.f / 60.f, 3.f, 1.f), 0);
	int32 Sum = 0;
	for (int32 Frame = 0; Frame < 600; ++Frame)
	{
		Sum += BrewUpDue(Frame / 60.f, (Frame + 1) / 60.f, 3.f, 1.f);
	}
	TestEqual(TEXT("600 frames of 1/60 s give the same 30 as one 10 s frame"), Sum, BrewUpDue(0.f, 10.f, 3.f, 1.f));
	TestEqual(TEXT("... which is 30"), Sum, 30);
	TestEqual(TEXT("half level: half as many"), BrewUpDue(0.f, 10.f, 3.f, 0.5f), 15);
	TestEqual(TEXT("level 0: none"), BrewUpDue(0.f, 10.f, 3.f, 0.f), 0);
	TestEqual(TEXT("rate 0: none"), BrewUpDue(0.f, 10.f, 0.f, 1.f), 0);
	TestEqual(TEXT("time going backwards: none"), BrewUpDue(5.f, 4.f, 3.f, 1.f), 0);
	TestEqual(TEXT("before it is alight: none"), BrewUpDue(-2.f, 1.f, 3.f, 1.f), 0);

	// vfx.json hits.brew_up is optional; given, its numbers are clamped where they enter.
	FConfig Config;
	FString Error;
	TestTrue(TEXT("no brew_up block parses"),
		ParseConfig(TEXT("{\"weapon_classes\": {}, \"weapons\": {}, \"hits\": {}}"), Config, Error));
	TestEqual(TEXT("default burn"), Config.BrewUp.BurnS, FBrewUp().BurnS);
	TestTrue(TEXT("a brew_up block parses"),
		ParseConfig(TEXT("{\"weapon_classes\": {}, \"weapons\": {}, \"hits\": {\"brew_up\": {\"burn_s\": 40, \"fade_s\": 90, "
						 "\"smoke_per_s\": 1000, \"flames_per_s\": -3, \"smoke_life_s\": 0}}}"),
			Config, Error));
	TestEqual(TEXT("burn_s read"), Config.BrewUp.BurnS, 40.f);
	TestEqual(TEXT("fade_s clamped to burn_s"), Config.BrewUp.FadeS, 40.f);
	TestEqual(TEXT("smoke_per_s capped"), Config.BrewUp.SmokePerS, 30.f);
	TestEqual(TEXT("flames_per_s not negative"), Config.BrewUp.FlamesPerS, 0.f);
	TestTrue(TEXT("smoke_life_s kept positive"), Config.BrewUp.SmokeLifeS > 0.f);

	// #907's wreck keys: optional (the block above has none of them: defaults), read when given, and clamped where they
	// enter. 1e300 casts to an infinite float: times are capped at an hour, a heading that is not finite keeps its default.
	TestEqual(TEXT("no smoulder_s: default"), Config.BrewUp.SmoulderS, FBrewUp().SmoulderS);
	TestEqual(TEXT("no wind_to_deg: default"), Config.BrewUp.WindToDeg, FBrewUp().WindToDeg);
	TestTrue(TEXT("wreck keys parse"),
		ParseConfig(TEXT("{\"weapon_classes\": {}, \"weapons\": {}, \"hits\": {\"brew_up\": {\"burn_s\": 1e300, "
						 "\"smoulder_s\": 1e300, \"grey_hold_s\": -5, \"catch_s\": 4, \"ko_fire_chance\": 2, \"ko_fire_from_s\": 20, "
						 "\"ko_fire_to_s\": 10, \"jets_per_s\": 1000, \"jet_m\": 0, \"wind_mps\": 99, \"wind_to_deg\": 1e300}}}"),
			Config, Error));
	TestEqual(TEXT("burn_s capped at an hour"), Config.BrewUp.BurnS, 3600.f);
	TestEqual(TEXT("smoulder_s capped at an hour"), Config.BrewUp.SmoulderS, 3600.f);
	TestEqual(TEXT("grey_hold_s not negative"), Config.BrewUp.GreyHoldS, 0.f);
	TestEqual(TEXT("catch_s read"), Config.BrewUp.CatchS, 4.f);
	TestEqual(TEXT("ko_fire_chance at most 1"), Config.BrewUp.KoFireChance, 1.f);
	TestEqual(TEXT("ko_fire_to_s not before ko_fire_from_s"), Config.BrewUp.KoFireToS, 20.f);
	TestEqual(TEXT("jets_per_s capped"), Config.BrewUp.JetsPerS, 30.f);
	TestTrue(TEXT("jet_m kept positive"), Config.BrewUp.JetM > 0.f);
	TestEqual(TEXT("wind_mps capped"), Config.BrewUp.WindMps, 30.f);
	TestEqual(TEXT("wind_to_deg not finite: default"), Config.BrewUp.WindToDeg, FBrewUp().WindToDeg);
	TestTrue(TEXT("the wreck still ends"), FMath::IsFinite(WreckEndS(0.f, Config.BrewUp)));

	// #904: the grey smoke's colour, read like smoke_colour; one that is not a colour keeps the default.
	FLinearColor Hex;
	TestTrue(TEXT("the test colour parses"), ContentionMapMesh::ParseHexColour(TEXT("#606060"), Hex));
	TestTrue(TEXT("grey_smoke_colour parses"),
		ParseConfig(TEXT("{\"weapon_classes\": {}, \"weapons\": {}, \"hits\": {\"brew_up\": {\"grey_smoke_colour\": \"#606060\"}}}"),
			Config, Error));
	TestEqual(TEXT("grey_smoke_colour read"), Config.BrewUp.GreySmokeColour, Hex);
	TestTrue(TEXT("a bad grey_smoke_colour parses"),
		ParseConfig(TEXT("{\"weapon_classes\": {}, \"weapons\": {}, \"hits\": {\"brew_up\": {\"grey_smoke_colour\": \"grey\"}}}"),
			Config, Error));
	TestEqual(TEXT("a bad grey_smoke_colour keeps the default"), Config.BrewUp.GreySmokeColour, FBrewUp().GreySmokeColour);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxMissileTest, "Contention.Vfx.Missiles",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxMissileTest::RunTest(const FString&)
{
	// #388: a missile's Shot is its launch. The sim's Hit, CoverHit or MissileLost comes on a later tick, so the launch
	// claims nothing in its own step, and a Hit of that weapon with no Shot is nobody's end.
	const uint32 Missile = 5, Rifle = 1;
	const TFunction<bool(uint32)> IsMissile = [Missile](uint32 W) { return W == Missile; };
	{
		const CombatEvent L[] = {Ev(CombatEventType::Shot, 1, 2, Missile)};
		const FStepPairing P = PairStep(L, IsMissile);
		TestEqual(TEXT("a missile Shot is a launch"), P.Outcome[0], EOutcome::Missile);
		TestEqual(TEXT("a launch ends nowhere in its step"), P.End[0], INDEX_NONE);
		TestEqual(TEXT("without the predicate it is the old miss"), PairStep(L).Outcome[0], EOutcome::Miss);
	}
	{
		// The step of an earlier missile's arrival: its Hit must not be taken as the end of this step's new launch.
		const CombatEvent L[] = {Ev(CombatEventType::Hit, 1, 2, Missile), Ev(CombatEventType::Shot, 1, 2, Missile)};
		const FStepPairing P = PairStep(L, IsMissile);
		TestEqual(TEXT("the new launch is still a launch"), P.Outcome[1], EOutcome::Missile);
		TestEqual(TEXT("the arriving Hit is a Hit, not a Shot"), P.Outcome[0], EOutcome::NotAShot);
	}
	{
		// Other weapons in the same step pair as before.
		const CombatEvent L[] = {Ev(CombatEventType::Shot, 1, 2, Missile), Ev(CombatEventType::Shot, 3, 4, Rifle),
			Ev(CombatEventType::Hit, 3, 4, Rifle)};
		const FStepPairing P = PairStep(L, IsMissile);
		TestEqual(TEXT("the launch"), P.Outcome[0], EOutcome::Missile);
		TestEqual(TEXT("the rifle shot still hits"), P.Outcome[1], EOutcome::Hit);
	}

	// The flight takes the sim's time: launch tick to impact tick at 20 steps a second, never negative.
	TestEqual(TEXT("10 s flight"), MissileFlightSeconds(100, 300, 20), 10.f);
	TestEqual(TEXT("one step"), MissileFlightSeconds(100, 101, 20), 0.05f, 1e-6f);
	TestEqual(TEXT("impact before launch: none"), MissileFlightSeconds(300, 100, 20), 0.f);
	TestEqual(TEXT("a zero step rate does not divide by zero"), MissileFlightSeconds(0, 20, 0), 20.f);
	FConfig Config;
	if (LoadShipped(*this, Config))
	{
		// The class cap (2 s, T-VFX-3) is what the missile no longer uses: 2,000 m at 200 m/s is 10 s.
		const FWeaponClass& Class = Config.ClassOf(TEXT("atgm_command"));
		TestEqual(TEXT("atgm_command draws as the missile class"), Class.Name, FString(TEXT("missile")));
		TestEqual(TEXT("the capped tracer would arrive in 2 s"), ArrivalTime(Class, 2000.f), Class.MaxFlightS);
		TestTrue(TEXT("a real 2,000 m flight outlasts the cap"), MissileFlightSeconds(0, 200, 20) > Class.MaxFlightS);
	}

	// A lost or missed missile strikes the ground between the veer distances from its target, over a fixed time.
	for (int32 Seed = 0; Seed < 200; ++Seed)
	{
		FRandomStream R(Seed);
		const FVector2f Target(300.f, 200.f);
		const float D = FVector2f::Distance(MissileVeerPoint(R, Target), Target);
		if (D < MissileVeerMinM - 0.01f || D > MissileVeerMaxM + 0.01f)
		{
			AddError(FString::Printf(TEXT("seed %d: veer point %.2f m from its target"), Seed, D));
			break;
		}
	}
	FRandomStream A(7), B(7);
	TestEqual(TEXT("the same seed strikes the same place"), MissileVeerPoint(A, FVector2f(1.f, 2.f)),
		MissileVeerPoint(B, FVector2f(1.f, 2.f)));
	return true;
}

// #819: blasts with weight. Every HE weapon with a blast row has a size class; the classes grow in the right order; a
// rocket's or missile's streak keeps its puff count bounded on a long flight.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxBlastWeightTest, "Contention.Vfx.BlastWeight",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxBlastWeightTest::RunTest(const FString&)
{
	FConfig Config;
	if (!LoadShipped(*this, Config))
	{
		return false;
	}
	auto SizeOf = [&](const TCHAR* Id) { return BlastSizeOf(Id, Config.ClassOf(Id).Name); };
	TestEqual(TEXT("agl_40 is a grenade"), SizeOf(TEXT("agl_40")), EBlastSize::Grenade);
	TestEqual(TEXT("mortar_81 is a mortar"), SizeOf(TEXT("mortar_81")), EBlastSize::Mortar);
	TestEqual(TEXT("mortar_120 is a mortar"), SizeOf(TEXT("mortar_120")), EBlastSize::Mortar);
	TestEqual(TEXT("cannon_120 is tank HE"), SizeOf(TEXT("cannon_120")), EBlastSize::TankHe);
	TestEqual(TEXT("breach_charge is a charge"), SizeOf(TEXT("breach_charge")), EBlastSize::Charge);
	TestEqual(TEXT("howitzer_155 is heavy"), SizeOf(TEXT("howitzer_155")), EBlastSize::Heavy);
	TestEqual(TEXT("rocket_122 is heavy"), SizeOf(TEXT("rocket_122")), EBlastSize::Heavy);
	TestEqual(TEXT("an unknown HE weapon draws as a mortar"), BlastSizeOf(TEXT("he_unknown"), TEXT("none")), EBlastSize::Mortar);
	// Every blast row resolves to a class whose pieces are sane.
	for (const TPair<FString, FBlast>& Row : Config.Blasts)
	{
		const FBlastWeight W = BlastWeightOf(SizeOf(*Row.Key));
		TestTrue(FString::Printf(TEXT("%s: debris and lingering smoke"), *Row.Key), W.Debris > 0 && W.LingerPuffs > 0 && W.LingerS > 0.f);
		TestTrue(FString::Printf(TEXT("%s: a shock ring has a time"), *Row.Key), W.ShockRingM <= 0.f || W.ShockRingS > 0.f);
		TestTrue(FString::Printf(TEXT("%s: a fireball has a time"), *Row.Key), W.FireballM <= 0.f || W.FireballS > 0.f);
	}
	const FBlastWeight G = BlastWeightOf(EBlastSize::Grenade);
	const FBlastWeight M = BlastWeightOf(EBlastSize::Mortar);
	const FBlastWeight H = BlastWeightOf(EBlastSize::Heavy);
	const FBlastWeight C = BlastWeightOf(EBlastSize::Charge);
	TestEqual(TEXT("a grenade has no fireball"), G.FireballM, 0.f);
	TestTrue(TEXT("fireballs grow: mortar < heavy"), M.FireballM > 0.f && H.FireballM > M.FireballM);
	TestTrue(TEXT("a charge's fireball outgrows a mortar's"), C.FireballM > M.FireballM);
	TestTrue(TEXT("shock rings grow"), G.ShockRingM < M.ShockRingM && M.ShockRingM < H.ShockRingM);
	TestTrue(TEXT("smoke hangs longer for bigger blasts"), G.LingerS < M.LingerS && M.LingerS < H.LingerS);
	TestTrue(TEXT("debris flies faster for bigger blasts"), G.DebrisMps < M.DebrisMps && M.DebrisMps < H.DebrisMps);

	// #1345: jets grow with the blast; a chunk's flight; which building an Impact struck.
	TestTrue(TEXT("jets grow"), G.Jets > 0 && G.Jets < M.Jets && M.Jets < H.Jets);
	TestEqual(TEXT("up at 9.8 m/s from the ground: two seconds"), ChunkFlightS(0.f, 980.f, 0.f), 2.f, 1e-4f);
	TestEqual(TEXT("dropped 4.9 m: one second"), ChunkFlightS(490.f, 0.f, 0.f), 1.f, 1e-4f);
	TestEqual(TEXT("ground it never climbs to: none"), ChunkFlightS(0.f, 100.f, 500.f), 0.f);
	TestEqual(TEXT("NaN: none"), ChunkFlightS(std::numeric_limits<float>::quiet_NaN(), 100.f, 0.f), 0.f);
	{
		TArray<simcore::CombatEvent> Step;
		Step.SetNum(4);
		Step[0].type = simcore::CombatEventType::Impact;
		Step[0].weapon = 7;
		Step[0].at = {simcore::Scalar(100), simcore::Scalar(50)};
		Step[1] = Step[2] = Step[3] = Step[0];
		for (int32 I = 1; I < 4; ++I)
		{
			Step[I].type = simcore::CombatEventType::BuildingHit;
		}
		Step[1].at = {simcore::Scalar(102), simcore::Scalar(50)};
		Step[2].at = {simcore::Scalar(101), simcore::Scalar(50)};
		Step[3].weapon = 8; // another weapon's hit on the same spot
		TestEqual(TEXT("the nearest hit of its own weapon"), BuildingHitOf(Step, 0), 2);
		Step[1].at = Step[2].at = {simcore::Scalar(110), simcore::Scalar(50)};
		TestEqual(TEXT("none within reach"), BuildingHitOf(Step, 0), static_cast<int32>(INDEX_NONE));
		TestEqual(TEXT("no such event"), BuildingHitOf(Step, 9), static_cast<int32>(INDEX_NONE));
	}

	TestTrue(TEXT("rockets have a motor"), HasMotor(TEXT("rocket")));
	TestTrue(TEXT("missiles have a motor"), HasMotor(TEXT("missile")));
	TestFalse(TEXT("tank guns do not"), HasMotor(TEXT("tank_gun")));
	TestFalse(TEXT("mortars do not"), HasMotor(TEXT("mortar")));

	TestEqual(TEXT("a short streak: the minimum spacing"), StreakSpacingCm(1000.f), StreakSpacingMinCm);
	TestEqual(TEXT("zero length: the minimum"), StreakSpacingCm(0.f), StreakSpacingMinCm);
	TestEqual(TEXT("NaN: the minimum"), StreakSpacingCm(std::numeric_limits<float>::quiet_NaN()), StreakSpacingMinCm);
	// The puffs the loops lay: an unguided streak lays StreakIntervals + 1 (both ends); a guided one lays one per spacing
	// passed, floor(along / spacing), never more than that.
	for (const float Along : {0.f, 1.f, 400.f, 1000.f, 39999.f, 40000.f, 40001.f, 60000.f, 400000.f, 4000000.f})
	{
		const int32 Unguided = StreakIntervals(Along) + 1;
		TestTrue(FString::Printf(TEXT("unguided %.0f cm: %d puffs within %d..%d"), Along, Unguided, StreakMinIntervals + 1, StreakMaxPuffs),
			Unguided >= StreakMinIntervals + 1 && Unguided <= StreakMaxPuffs);
		const int32 Guided = FMath::FloorToInt(Along / StreakSpacingCm(Along) + 1e-3f);
		TestTrue(FString::Printf(TEXT("guided %.0f cm: %d puffs, at most %d"), Along, Guided, StreakMaxPuffs), Guided <= StreakMaxPuffs);
	}
	TestEqual(TEXT("NaN: the minimum intervals"), StreakIntervals(std::numeric_limits<float>::quiet_NaN()), StreakMinIntervals);
	TestEqual(TEXT("a 4 km streak lays exactly the cap"), StreakIntervals(400000.f) + 1, StreakMaxPuffs);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxWakeTest, "Contention.Vfx.Wake",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxWakeTest::RunTest(const FString&)
{
	// #1104 (WAKE.md's float 3): Alpha0 x min(1, age / 55 ms) x (1 - T) x Real / Size.
	const float NaN = std::numeric_limits<float>::quiet_NaN();
	TestEqual(TEXT("alpha: at birth, nothing"), WakeAlpha(0.4f, 0.f, 0.f, 70.f, 70.f), 0.f);
	TestEqual(TEXT("alpha: half the fade-in, half"), WakeAlpha(0.4f, WakeFadeInS * 0.5f, 0.f, 70.f, 70.f), 0.2f, 1e-6f);
	TestEqual(TEXT("alpha: faded in by 55 ms"), WakeAlpha(0.4f, WakeFadeInS, 0.f, 70.f, 70.f), 0.4f, 1e-6f);
	TestEqual(TEXT("alpha: thinning with life"), WakeAlpha(0.4f, 1.f, 0.75f, 70.f, 70.f), 0.1f, 1e-6f);
	TestEqual(TEXT("alpha: gone at the end of life"), WakeAlpha(0.4f, 10.f, 1.f, 70.f, 70.f), 0.f);
	TestEqual(TEXT("alpha: enlarged 3 x at distance, a third"), WakeAlpha(0.3f, 1.f, 0.f, 70.f, 210.f), 0.1f, 1e-6f);
	TestEqual(TEXT("alpha: never thickened by a smaller draw"), WakeAlpha(0.3f, 1.f, 0.f, 70.f, 35.f), 0.3f, 1e-6f);
	for (const float Bad : {NaN, -1.f})
	{
		TestEqual(TEXT("alpha: a bad age is nothing"), WakeAlpha(0.4f, Bad, 0.f, 70.f, 70.f), 0.f);
		TestEqual(TEXT("alpha: a bad T is nothing"), WakeAlpha(0.4f, 1.f, Bad, 70.f, 70.f), 0.f);
		TestEqual(TEXT("alpha: a bad width is nothing"), WakeAlpha(0.4f, 1.f, 0.f, Bad, 70.f), 0.f);
		TestEqual(TEXT("alpha: a bad draw width is nothing"), WakeAlpha(0.4f, 1.f, 0.f, 70.f, Bad), 0.f);
	}
	TestEqual(TEXT("alpha: T past 1 is nothing"), WakeAlpha(0.4f, 1.f, 1.5f, 70.f, 70.f), 0.f);

	// WAKE.md "Guided timing": clamp((A - At) x span, 0, step). A 1.2 s flight at 30 Hz (step 1/30 s).
	const float Step = 1.f / 30.f;
	TestEqual(TEXT("crossed: just now"), WakeCrossedAgo(0.5f, 0.5f, 1.2f, Step), 0.f);
	TestEqual(TEXT("crossed: 12 ms ago"), WakeCrossedAgo(0.51f, 0.5f, 1.2f, Step), 0.012f, 1e-5f);
	TestEqual(TEXT("crossed: never older than the step"), WakeCrossedAgo(0.9f, 0.5f, 1.2f, Step), Step);
	TestEqual(TEXT("crossed: a point ahead of the head is not yet crossed"), WakeCrossedAgo(0.4f, 0.5f, 1.2f, Step), 0.f);
	TestEqual(TEXT("crossed: paused (no step), now"), WakeCrossedAgo(0.6f, 0.5f, 1.2f, 0.f), 0.f);
	TestEqual(TEXT("crossed: NaN head"), WakeCrossedAgo(NaN, 0.5f, 1.2f, Step), 0.f);
	TestEqual(TEXT("crossed: NaN point"), WakeCrossedAgo(0.6f, NaN, 1.2f, Step), 0.f);
	TestEqual(TEXT("crossed: NaN span"), WakeCrossedAgo(0.6f, 0.5f, NaN, Step), 0.f);
	TestEqual(TEXT("crossed: NaN step"), WakeCrossedAgo(0.6f, 0.5f, 1.2f, NaN), 0.f);
	// The segments a 30 Hz frame lays: each born when the head passed its end, the newest youngest, none before the last frame.
	{
		const float Span = 1.2f, A = 0.53f, StepA = 0.0125f; // 120 segments of 1/120 of a 144 m flight, roughly
		float Prev = TNumericLimits<float>::Max();
		bool bOrdered = true, bBounded = true;
		for (float At = 0.5f; At <= A; At += StepA)
		{
			const float Ago = WakeCrossedAgo(A, At, Span, Step);
			bOrdered &= Ago <= Prev;
			bBounded &= Ago >= 0.f && Ago <= Step;
			Prev = Ago;
		}
		TestTrue(TEXT("crossed: later segments are younger"), bOrdered);
		TestTrue(TEXT("crossed: all within this frame"), bBounded);
	}

	// The material setup_wake.py builds (Codex's wake_import.py properties), when this project has it.
	TestEqual(TEXT("the path setup_wake.py builds"), FString(WakeMaterialPath), FString(TEXT("/Game/Fx/Wake/M_Wake.M_Wake")));
	TestEqual(TEXT("six floats, as the puffs"), WakeFloats, 6);
	const UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, WakeMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Mat)
	{
		AddInfo(TEXT("material checks skipped: no /Game/Fx/Wake/M_Wake in this project (tools/unreal/setup_wake.py not run here)"));
		return true;
	}
	const UMaterial* Base = Mat->GetMaterial_Concurrent();
	TestTrue(TEXT("translucent"), Mat->GetBlendMode() == EBlendMode::BLEND_Translucent);
	TestTrue(TEXT("lit"), Mat->GetShadingModels().HasOnlyShadingModel(MSM_DefaultLit));
	TestTrue(TEXT("two-sided"), Mat->IsTwoSided());
	TestTrue(TEXT("used with instanced meshes"), Base->GetUsageByFlag(MATUSAGE_InstancedStaticMeshes));
	TestTrue(TEXT("non-directional volumetric lighting, as M_VfxPuff"),
		Base->TranslucencyLightingMode == ETranslucencyLightingMode::TLM_VolumetricNonDirectional);
	const UTexture2D* Strip = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Fx/Wake/T_Wake.T_Wake"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (TestNotNull(TEXT("its atlas"), Strip))
	{
		TestFalse(TEXT("atlas: linear"), Strip->SRGB);
		TestTrue(TEXT("atlas: never streamed"), Strip->NeverStream);
		TestTrue(TEXT("atlas: BC7"), Strip->CompressionSettings == TC_BC7);
		// The imported size: GetSizeX() reads the platform data, which -nullrhi test runs do not build (0).
		TestEqual(TEXT("atlas: 512 x 512"), Strip->GetImportedSize(), FIntPoint(512, 512));
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxTrailTest, "Contention.Vfx.Trail",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxTrailTest::RunTest(const FString&)
{
	// #1062: the spacing and puff count over a flight (std::numeric_limits: <limits> is included at the top of this file).
	TestEqual(TEXT("a short trail: the minimum spacing"), TrailSpacingCm(1000.f), TrailSpacingMinCm);
	TestEqual(TEXT("zero length: the minimum"), TrailSpacingCm(0.f), TrailSpacingMinCm);
	TestEqual(TEXT("NaN: the minimum"), TrailSpacingCm(std::numeric_limits<float>::quiet_NaN()), TrailSpacingMinCm);
	TestEqual(TEXT("a 2 km flight: spaced to lay the cap"), TrailSpacingCm(200000.f), 200000.f / TrailMaxPuffs);
	for (const float Along : {0.f, 1.f, 250.f, 251.f, 1000.f, 24999.f, 25000.f, 25001.f, 60000.f, 400000.f, 4000000.f})
	{
		const int32 Unguided = TrailPuffCount(Along);
		TestTrue(FString::Printf(TEXT("unguided %.0f cm: %d puffs within 1..%d"), Along, Unguided, TrailMaxPuffs),
			Unguided >= 1 && Unguided <= TrailMaxPuffs);
		// Every stretch covered: the puffs' spacing over the path is never above the trail's spacing.
		TestTrue(FString::Printf(TEXT("unguided %.0f cm: no gap"), Along), Along <= 0.f || Along / Unguided <= TrailSpacingCm(Along) + 1e-2f);
		const int32 Guided = FMath::FloorToInt(Along / TrailSpacingCm(Along) + 1e-3f);
		TestTrue(FString::Printf(TEXT("guided %.0f cm: %d puffs, at most %d"), Along, Guided, TrailMaxPuffs), Guided <= TrailMaxPuffs);
	}
	TestEqual(TEXT("NaN: one puff"), TrailPuffCount(std::numeric_limits<float>::quiet_NaN()), 1);
	TestEqual(TEXT("a 4 km flight lays exactly the cap"), TrailPuffCount(400000.f), TrailMaxPuffs);

	// The puffs: in the shipped 3 m/s breeze toward +Y, a 100 m flight's spacing (the minimum).
	const FVector Wind(0.f, 300.f, 0.f);
	const float Spacing = TrailSpacingCm(10000.f);
	float MinW = TNumericLimits<float>::Max(), MaxW = 0.f, MinDrift = TNumericLimits<float>::Max(), MaxDrift = 0.f;
	float MinAlpha = 1.f, MaxAlpha = 0.f;
	bool bOverlap = true, bGrows = true, bThin = true, bDownwind = true, bRanges = true;
	const int32 N = 300;
	for (int32 Seed = 0; Seed < N; ++Seed)
	{
		FRandomStream R = CosmeticStream(static_cast<uint32>(Seed), 5);
		const FTrailPuff P = TrailPuff(R, Spacing, Wind);
		MinW = FMath::Min(MinW, P.Width0Cm);
		MaxW = FMath::Max(MaxW, P.Width0Cm);
		MinDrift = FMath::Min(MinDrift, static_cast<float>(P.Drift.Y));
		MaxDrift = FMath::Max(MaxDrift, static_cast<float>(P.Drift.Y));
		MinAlpha = FMath::Min(MinAlpha, P.Alpha);
		MaxAlpha = FMath::Max(MaxAlpha, P.Alpha);
		// Laid, each puff reaches past both neighbours' centres' midpoints with room: one unbroken line, not dots.
		bOverlap &= P.Width0Cm + P.ExtraCm >= Spacing * TrailOverlapX - 1e-3f;
		bGrows &= P.Width1Cm >= P.Width0Cm * TrailGrowX * 0.75f - 1e-3f && P.Width1Cm <= P.Width0Cm * TrailGrowX * 1.3f + 1e-3f;
		bThin &= P.Width0Cm <= TrailWidthCm * 1.25f + 1e-3f; // laid thin: under a metre, where the #819 streak laid 1.5 m
		bDownwind &= P.Drift.Y > 0.f && P.Drift.Z > 0.f;
		bRanges &= P.LifeS >= TrailLingerS * 0.8f - 1e-3f && P.LifeS <= TrailLingerS * 1.2f + 1e-3f && FMath::Abs(P.YawDeg) <= 6.f
			&& P.Shade >= 0.85f && P.Shade <= 1.1f && P.ExtraCm >= 0.f;
	}
	TestTrue(TEXT("neighbours overlap when laid"), bOverlap);
	TestTrue(TEXT("widens 5 x (0.75-1.3)"), bGrows);
	TestTrue(TEXT("laid thin"), bThin);
	TestTrue(TEXT("carried downwind, rising"), bDownwind);
	TestTrue(TEXT("life, yaw, shade in range"), bRanges);
	TestTrue(TEXT("widths vary"), MaxW / MinW > 1.3f);
	TestTrue(TEXT("the wind shears it: drift speeds differ by over a fifth of the wind"), MaxDrift - MinDrift > 60.f);
	TestTrue(TEXT("but no puff is left behind: each takes at least 0.7 of the wind, less its wander"), MinDrift >= 0.7f * 300.f - 10.f - 1e-3f);
	TestTrue(TEXT("density varies"), MaxAlpha - MinAlpha > 0.1f);
	FRandomStream Calm = CosmeticStream(11, 5);
	const FTrailPuff Still = TrailPuff(Calm, Spacing, FVector::ZeroVector);
	TestTrue(TEXT("no wind: only a small wander"), FMath::Abs(Still.Drift.X) <= 10.f && FMath::Abs(Still.Drift.Y) <= 10.f);
	FRandomStream A = CosmeticStream(4210, 6);
	FRandomStream B = CosmeticStream(4210, 6);
	const FTrailPuff PA = TrailPuff(A, Spacing, Wind);
	const FTrailPuff PB = TrailPuff(B, Spacing, Wind);
	TestTrue(TEXT("same flight, same puff"), PA.Width0Cm == PB.Width0Cm && PA.ExtraCm == PB.ExtraCm && PA.Drift == PB.Drift);
	FRandomStream Long = CosmeticStream(3, 5);
	const FTrailPuff Far = TrailPuff(Long, TrailSpacingCm(200000.f), Wind);
	TestTrue(TEXT("a long flight: fewer, longer puffs, still thin"), Far.Width0Cm + Far.ExtraCm >= TrailSpacingCm(200000.f) * TrailOverlapX - 1e-3f
		&& Far.Width0Cm <= TrailWidthCm * 1.25f + 1e-3f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxMgBurstTest, "Contention.Vfx.MgBurst",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxMgBurstTest::RunTest(const FString&)
{
	// #1075: Codex's MG burst atlas (tools/art/court/MG_BURST.md): cell = 12 take + (front ? 6 : 0) + floor(elapsed / 10 ms).
	TestEqual(TEXT("take 0 side, first exposure"), MgBurstCell(0, false, 0.f), 0);
	TestEqual(TEXT("take 0 side, 25 ms"), MgBurstCell(0, false, 0.025f), 2);
	TestEqual(TEXT("take 2 front, 45 ms"), MgBurstCell(2, true, 0.045f), 24 + 6 + 4);
	TestEqual(TEXT("take 4 front, last exposure"), MgBurstCell(4, true, 0.0595f), 59);
	TestEqual(TEXT("60 ms: over"), MgBurstCell(1, false, 0.06f), INDEX_NONE);
	TestEqual(TEXT("before the round"), MgBurstCell(1, false, -0.001f), INDEX_NONE);
	TestEqual(TEXT("NaN"), MgBurstCell(1, false, std::numeric_limits<float>::quiet_NaN()), INDEX_NONE);
	TestEqual(TEXT("take out of range"), MgBurstCell(MgBurstTakes, false, 0.f), INDEX_NONE);
	TestEqual(TEXT("negative take"), MgBurstCell(-1, false, 0.f), INDEX_NONE);
	bool bBelowStreaks = true;
	for (int32 Take = 0; Take < MgBurstTakes; ++Take)
	{
		for (const bool bFront : {false, true})
		{
			for (int32 E = 0; E < MgBurstExposures; ++E)
			{
				bBelowStreaks &= MgBurstCell(Take, bFront, (E + 0.5f) * MgBurstExposureS) < MgStreakCore;
			}
		}
	}
	TestTrue(TEXT("every flash cell lies before the streak masks"), bBelowStreaks);
	// The material's ramp: floor(pick x 63.99) is the cell again, for every cell.
	bool bRoundTrip = true;
	for (int32 Cell = 0; Cell < MgBurstCells; ++Cell)
	{
		bRoundTrip &= FMath::FloorToInt32(MgBurstPick(Cell) * 63.99f) == Cell;
	}
	TestTrue(TEXT("pick round-trips through the material's floor(pick x 63.99)"), bRoundTrip);
	// Takes: all five used, a replay picks the same, the three rounds of a Shot not all one take.
	TSet<int32> Seen;
	int32 AllSame = 0;
	for (uint32 Seed = 0; Seed < 200; ++Seed)
	{
		const int32 A = MgBurstTake(Seed, 0), B = MgBurstTake(Seed, 1), C = MgBurstTake(Seed, 2);
		Seen.Append({A, B, C});
		AllSame += A == B && B == C ? 1 : 0;
		TestEqual(TEXT("same seed and round, same take"), MgBurstTake(Seed, 1), B);
	}
	TestEqual(TEXT("every take is used"), Seen.Num(), MgBurstTakes);
	TestTrue(FString::Printf(TEXT("a Shot's rounds rarely repeat one take (%d of 200)"), AllSame), AllSame < 30);
	TestTrue(TEXT("end-on below 0.45"), MgEndOn(0.44f) && !MgEndOn(0.45f) && !MgEndOn(1.f));
	TestFalse(TEXT("NaN is not end-on"), MgEndOn(std::numeric_limits<float>::quiet_NaN()));
	// #1098: the mask streak is a fixed 15 m segment: floored to the pixel minimum, capped (the cap wins), never past the muzzle.
	TestEqual(TEXT("streak: its length"), MgMaskStreakCm(1500.f, 200.f, 2000.f, 9000.f), 1500.f);
	TestEqual(TEXT("streak: the pixel floor lengthens it"), MgMaskStreakCm(1500.f, 1800.f, 2000.f, 9000.f), 1800.f);
	TestEqual(TEXT("streak: the cap wins over the floor"), MgMaskStreakCm(1500.f, 5000.f, 2000.f, 9000.f), 2000.f);
	TestEqual(TEXT("streak: never past the muzzle"), MgMaskStreakCm(1500.f, 200.f, 2000.f, 400.f), 400.f);
	TestEqual(TEXT("streak: at launch, nothing"), MgMaskStreakCm(1500.f, 200.f, 2000.f, 0.f), 0.f);
	// #1098: over a rise the streak keeps the line's clearance (33 cm at the muzzle, 120 cm at the end, interpolated); above
	// the ground it is the line; both ends stay put; a negative clearance counts as none; Along is clamped.
	TestEqual(TEXT("over ground: a line above the ground is unchanged"), MgOverGroundZ(500.0, 100.0, 33.f, 120.f, 0.5f), 500.0);
	TestEqual(TEXT("over ground: under a rise, lifted by the interpolated clearance"), MgOverGroundZ(130.0, 148.0, 33.f, 120.f, 0.5f),
		148.0 + 76.5, 1e-3);
	TestEqual(TEXT("over ground: the muzzle end stays"), MgOverGroundZ(65.0, 32.0, 33.f, 120.f, 0.f), 65.0, 1e-3);
	TestEqual(TEXT("over ground: the far end stays"), MgOverGroundZ(920.0, 800.0, 33.f, 120.f, 1.f), 920.0, 1e-3);
	TestEqual(TEXT("over ground: a negative clearance is none"), MgOverGroundZ(100.0, 150.0, -20.f, -5.f, 0.5f), 150.0);
	TestEqual(TEXT("over ground: Along clamped"), MgOverGroundZ(0.0, 100.0, 10.f, 50.f, 3.f), 150.0, 1e-3);
	TestEqual(TEXT("the path setup_mg_burst.py builds"), FString(MgBurstMaterialPath), FString(TEXT("/Game/Fx/M_FxMgBurst.M_FxMgBurst")));
	const UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, MgBurstMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Mat)
	{
		AddInfo(TEXT("material checks skipped: no /Game/Fx/M_FxMgBurst in this project (tools/unreal/setup_mg_burst.py not run here)"));
		return true;
	}
	TestTrue(TEXT("additive"), Mat->GetBlendMode() == EBlendMode::BLEND_Additive);
	TestTrue(TEXT("unlit"), Mat->GetShadingModels().HasOnlyShadingModel(MSM_Unlit));
	TestTrue(TEXT("used with instanced meshes"), Mat->GetMaterial_Concurrent()->bUsedWithInstancedStaticMeshes);
	// The atlas as setup_mg_burst.py saves it, read back in this fresh process: linear, never streamed (a 60 ms flash cannot wait
	// for mips), box mips and trilinear filtering (the sampler's tile clamp assumes them), masks compression.
	const UTexture2D* Sheet = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Fx/Textures/T_FxMgBurst.T_FxMgBurst"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (TestNotNull(TEXT("its atlas"), Sheet))
	{
		TestFalse(TEXT("atlas linear"), Sheet->SRGB);
		TestTrue(TEXT("atlas never streamed"), Sheet->NeverStream);
		TestTrue(TEXT("atlas box mips"), Sheet->MipGenSettings == TMGS_SimpleAverage);
		TestTrue(TEXT("atlas trilinear"), Sheet->Filter == TF_Trilinear);
		TestTrue(TEXT("atlas masks compression"), Sheet->CompressionSettings == TC_Masks);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxHullContactTest, "Contention.Vfx.HullContact",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #907 step 5: an armour hit lands on the face of the drawn hull the sim's contact names (#1107), on the shot's line, on the plate.
bool FContentionVfxHullContactTest::RunTest(const FString&)
{
	// An MBT-sized hull box in the vehicle frame: 8 m long (+X forward), 3.6 m wide, from 40 to 240 cm up.
	const FBox Hull(FVector(-400.0, -180.0, 40.0), FVector(400.0, 180.0, 240.0));
	const float AimZ = 120.f;
	const double LowZ = 40.0 + 200.0 * HullFaceLowZ;
	auto On = [&](simcore::ArmourFacing Facing, int32 Side, const FVector& From) { return HullContactLocal(Hull, Facing, Side, From, AimZ); };

	// Front, straight ahead: the middle of the front plate at the aim height.
	const TOptional<FVector> Front = On(simcore::ArmourFront, 0, FVector(5000.0, 0.0, 150.0));
	TestTrue(TEXT("front: a point"), Front.IsSet());
	TestTrue(TEXT("front: on the front plate, on the line, at about aim height"),
		Front && Front->Equals(FVector(400.0, 0.0, 120.0 + 30.0 * 400.0 / 5000.0), 0.01));
	// Rear from behind and a little to the right.
	const TOptional<FVector> Rear = On(simcore::ArmourRear, 0, FVector(-3000.0, 500.0, 150.0));
	TestTrue(TEXT("rear: on the rear plate"), Rear && FMath::IsNearlyEqual(Rear->X, -400.0) && Rear->Y > 0.0 && Rear->Y < 180.0);
	// Side +1: the shooter is on the hull's left, UE local -Y; side -1 the right, +Y.
	const TOptional<FVector> Left = On(simcore::ArmourSide, 1, FVector(300.0, -4000.0, 150.0));
	const TOptional<FVector> Right = On(simcore::ArmourSide, -1, FVector(-300.0, 4000.0, 150.0));
	TestTrue(TEXT("side +1: the left face (-Y)"), Left && FMath::IsNearlyEqual(Left->Y, -180.0) && Left->X > 0.0);
	TestTrue(TEXT("side -1: the right face (+Y)"), Right && FMath::IsNearlyEqual(Right->Y, 180.0) && Right->X < 0.0);
	TestFalse(TEXT("a side hit with no side: none"), On(simcore::ArmourSide, 0, FVector(0.0, -4000.0, 150.0)).IsSet());
	// The face the sim named but the muzzle on the other side: no point (the line would reach it through the hull).
	TestFalse(TEXT("side +1 from the right: none"), On(simcore::ArmourSide, 1, FVector(0.0, 4000.0, 150.0)).IsSet());
	TestFalse(TEXT("front from behind: none"), On(simcore::ArmourFront, 0, FVector(-5000.0, 0.0, 150.0)).IsSet());
	TestFalse(TEXT("top from below the roof: none"), On(simcore::ArmourTop, 0, FVector(3000.0, 0.0, 150.0)).IsSet());
	// Top from high above: on the roof, inside its edges.
	const TOptional<FVector> Top = On(simcore::ArmourTop, 0, FVector(200.0, 100.0, 3000.0));
	TestTrue(TEXT("top: on the roof"), Top && FMath::IsNearlyEqual(Top->Z, 240.0) && FMath::Abs(Top->X) <= 400.0 * (1.0 - 2.0 * HullFaceInset)
		&& FMath::Abs(Top->Y) <= 180.0 * (1.0 - 2.0 * HullFaceInset) + 1e-6);
	// A grazing line along the side: kept on the plate, inset from the corner, above the running gear.
	const TOptional<FVector> Graze = On(simcore::ArmourSide, 1, FVector(20000.0, -200.0, -500.0));
	TestTrue(TEXT("grazing: inside the face's inset edges"), Graze && FMath::IsNearlyEqual(Graze->Y, -180.0)
		&& Graze->X <= 400.0 - 800.0 * HullFaceInset + 1e-6 && Graze->Z >= LowZ - 1e-6);
	// Bad input: no point.
	TestFalse(TEXT("an empty box: none"), HullContactLocal(FBox(ForceInit), simcore::ArmourFront, 0, FVector(5000.0, 0.0, 150.0), AimZ).IsSet());
	TestFalse(TEXT("a flat box: none"), HullContactLocal(FBox(FVector(-1.0, -1.0, 0.0), FVector(1.0, 1.0, 0.0)), simcore::ArmourFront, 0,
		FVector(5000.0, 0.0, 150.0), AimZ).IsSet());
	TestFalse(TEXT("NaN muzzle: none"), On(simcore::ArmourFront, 0, FVector(std::numeric_limits<double>::quiet_NaN(), 0.0, 0.0)).IsSet());
	TestFalse(TEXT("NaN aim height: none"), HullContactLocal(Hull, simcore::ArmourFront, 0, FVector(5000.0, 0.0, 150.0),
		std::numeric_limits<float>::quiet_NaN()).IsSet());

	// The vent's puffs: as #151's, the k-th at k/8 of smoke_s; never before the strike.
	TestEqual(TEXT("vent puff 0 at the strike"), VentPuffDueS(0, 3.f), 0.f);
	TestEqual(TEXT("vent puff 4 at half of smoke_s"), VentPuffDueS(4, 3.f), 1.5f);
	TestEqual(TEXT("the last puff before smoke_s"), VentPuffDueS(VentPuffs - 1, 3.f), 3.f * (VentPuffs - 1) / VentSpacing);
	TestEqual(TEXT("negative index or smoke: at the strike"), VentPuffDueS(-2, 3.f) + VentPuffDueS(3, -1.f), 0.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionVfxScreenBankTest, "Contention.Vfx.ScreenBank",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionVfxScreenBankTest::RunTest(const FString&)
{
	// #1249: Codex's low rolling screen clip: the grey clip's material takes all three sheets (a parameter it lacked would be set
	// silently and never drawn), and the sheets setup_screen_bank.py imports are the colour atlas in sRGB, the light maps linear.
	const UMaterialInterface* Grey =
		LoadObject<UMaterialInterface>(nullptr, *UContentionVfxComponent::ScreenSmokeMaterialPath(), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Grey)
	{
		AddInfo(TEXT("skipped: no grey clip material in this project (tools/unreal/build_vfx.py not run here)"));
		return true;
	}
	for (const TCHAR* Param : ContentionVfx::ScreenBankParams)
	{
		UTexture* Current = nullptr;
		TestTrue(*FString::Printf(TEXT("the grey clip's material takes %s"), Param),
			Grey->GetTextureParameterValue(FHashedMaterialParameterInfo(Param), Current));
	}
	TestTrue(TEXT("the grey clip's material takes SixWayShadow"), [&] {
		float Shadow = 0.f;
		return Grey->GetScalarParameterValue(FHashedMaterialParameterInfo(TEXT("SixWayShadow")), Shadow);
	}());
	if (!LoadObject<UTexture2D>(nullptr, ContentionVfx::ScreenBankTextures[0], nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		AddWarning(TEXT("sheet checks skipped: no /Game/FxScreen in this project (tools/unreal/setup_screen_bank.py not run here)"));
		return true;
	}
	for (int32 I = 0; I < UE_ARRAY_COUNT(ContentionVfx::ScreenBankTextures); ++I)
	{
		const UTexture2D* Sheet = LoadObject<UTexture2D>(nullptr, ContentionVfx::ScreenBankTextures[I], nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!TestNotNull(*FString::Printf(TEXT("%s loads (all three or none)"), ContentionVfx::ScreenBankTextures[I]), Sheet))
		{
			continue;
		}
		TestEqual(*FString::Printf(TEXT("%s: sRGB only for the colour atlas"), ContentionVfx::ScreenBankParams[I]), static_cast<bool>(Sheet->SRGB), I == 0);
		TestTrue(*FString::Printf(TEXT("%s: never streamed"), ContentionVfx::ScreenBankParams[I]), static_cast<bool>(Sheet->NeverStream));
		// The imported size: GetSizeX() reads the platform data, which -nullrhi test runs do not build (0).
		TestEqual(*FString::Printf(TEXT("%s: 2048 x 2048 (8 x 8 tiles of 256 px)"), ContentionVfx::ScreenBankParams[I]), Sheet->GetImportedSize(),
			FIntPoint(2048, 2048));
	}
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
