#include "ContentionBattleView.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/world.h"

#if WITH_DEV_AUTOMATION_TESTS

// Where a CoverHit's impact is drawn (#125, combat.md 3.3). Run:
// UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.Impacts;Quit" -unattended -nullrhi
// -nosplash -log

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCoverImpactTest, "Contention.Impacts.CoverHit",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCoverImpactTest::RunTest(const FString&)
{
	// The shipped combat rules: wall heavy, hedge light, cover_reach_cells 2.
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	if (!TestTrue(TEXT("data loads"), Data.ok()) || !TestTrue(TEXT("combat rules"), Data.tables.combat.has_value()))
	{
		return false;
	}
	const simcore::CombatRules& Rules = *Data.tables.combat;
	std::optional<simcore::GameplayGrid> Grid = simcore::GameplayGrid::create(128, 128);
	if (!TestTrue(TEXT("grid"), Grid.has_value()))
	{
		return false;
	}
	// formations.md 11.9's map: a man behind the wall row y = 60 (cell (50, 58)), shot at from the north.
	for (uint32 X = 40; X <= 60; ++X)
	{
		Grid->setFeature(X, 60, simcore::Feature::Wall);
	}
	const FVector2f Target(101.f, 117.f);
	const FVector2f North(101.f, 201.f);
	const FVector2f AtWall = ContentionImpacts::CoverImpactPoint(&*Grid, Rules, North, Target);
	TestTrue(TEXT("on the wall's north face (y = 122)"), AtWall.Equals(FVector2f(101.f, 122.f), 1e-3f));

	// A hedge nearer the man is light cover: the heavy wall stopped the round, so the impact is still on the wall.
	Grid->setFeature(50, 59, simcore::Feature::Hedge);
	TestTrue(TEXT("the feature that gave the stopping cover"),
		ContentionImpacts::CoverImpactPoint(&*Grid, Rules, North, Target).Equals(FVector2f(101.f, 122.f), 1e-3f));

	// From the south the wall is behind him: no feature gives the cover, so just short of the target.
	const FVector2f South(101.f, 17.f);
	TestTrue(TEXT("no feature: just short of the target"),
		ContentionImpacts::CoverImpactPoint(&*Grid, Rules, South, Target)
			.Equals(FVector2f(101.f, 117.f - ContentionImpacts::ShortOfTargetMetres), 1e-3f));

	// A diagonal shot from the north-east: on the line, between the men, on the wall row (y 120..122).
	const FVector2f NorthEast(141.f, 157.f);
	const FVector2f Diagonal = ContentionImpacts::CoverImpactPoint(&*Grid, Rules, NorthEast, Target);
	const FVector2f Dir = (NorthEast - Target).GetSafeNormal();
	TestTrue(TEXT("on the shot's line"), FMath::Abs(Dir.X * (Diagonal.Y - Target.Y) - Dir.Y * (Diagonal.X - Target.X)) < 1e-3f);
	TestTrue(TEXT("toward the shooter, within reach"),
		FVector2f::DotProduct(Diagonal - Target, Dir) > 0.f && FVector2f::Distance(Diagonal, Target) <= 6.f);
	TestTrue(TEXT("on the wall row"), Diagonal.Y >= 120.f - 1e-3f && Diagonal.Y <= 122.f + 1e-3f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionStoppedShotsTest, "Contention.Impacts.StoppedShots",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionStoppedShotsTest::RunTest(const FString&)
{
	using simcore::CombatEventType;
	auto Ev = [](CombatEventType Type, uint32 Shooter, uint32 Target) {
		simcore::CombatEvent E;
		E.type = Type;
		E.shooter = Shooter;
		E.target = Target;
		return E;
	};
	// Two steps in one batch: 5 fires at 9 twice (the first stopped by cover, the second a hit), 6 fires at 9 with a
	// suppression event between its Shot and its CoverHit, and 5 fires at 9 a third time, stopped.
	const TArray<simcore::CombatEvent> Events = {
		Ev(CombatEventType::Shot, 5, 9),         // 0
		Ev(CombatEventType::CoverHit, 5, 9),     // 1 -> 0
		Ev(CombatEventType::Shot, 6, 9),         // 2
		Ev(CombatEventType::StateChanged, 0, 9), // 3
		Ev(CombatEventType::CoverHit, 6, 9),     // 4 -> 2
		Ev(CombatEventType::Shot, 5, 9),         // 5
		Ev(CombatEventType::Hit, 5, 9),          // 6
		Ev(CombatEventType::Shot, 5, 9),         // 7
		Ev(CombatEventType::CoverHit, 5, 9),     // 8 -> 7
	};
	const TSet<int32> Stopped = ContentionImpacts::StoppedShots(Events);
	TestEqual(TEXT("three stopped shots"), Stopped.Num(), 3);
	TestTrue(TEXT("first shot stopped"), Stopped.Contains(0));
	TestTrue(TEXT("other shooter's shot stopped across a suppression event"), Stopped.Contains(2));
	TestFalse(TEXT("the hit is not stopped"), Stopped.Contains(5));
	TestTrue(TEXT("the third shot stopped"), Stopped.Contains(7));

	// A CoverHit never claims a Shot another CoverHit took (defensive: simcore sends one per Shot).
	const TArray<simcore::CombatEvent> Doubled = {Ev(CombatEventType::Shot, 5, 9), Ev(CombatEventType::Shot, 5, 9),
		Ev(CombatEventType::CoverHit, 5, 9), Ev(CombatEventType::CoverHit, 5, 9)};
	const TSet<int32> Both = ContentionImpacts::StoppedShots(Doubled);
	TestTrue(TEXT("each CoverHit its own Shot"), Both.Num() == 2 && Both.Contains(0) && Both.Contains(1));
	return true;
}

#endif
