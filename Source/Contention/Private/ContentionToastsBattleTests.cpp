#include "ContentionSimSubsystem.h"
#include "ContentionToasts.h"
#include "Misc/AutomationTest.h"
#include "UObject/StrongObjectPtr.h"
#include "simcore/command.h"
#include "simcore/world.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Toasts;Quit"
// -unattended -nullrhi -nosplash -log
// The feed's own news (#140, hud.md 9.2) from a real fight: the subsystem's FNewsTracker read against the sim it watched.

using namespace ContentionToasts;

namespace
{
bool Spawn(UContentionSimSubsystem& Subsystem, const char* UnitId, simcore::PlayerId Player, float X, float Y)
{
	const simcore::DataTables& Data = *Subsystem.GetData();
	simcore::Command Cmd;
	Cmd.type = simcore::CommandType::SpawnSquad;
	Cmd.player = Player;
	Cmd.unitType = simcore::kNoUnitType;
	for (uint32 U = 0; U < Data.units.size(); ++U)
	{
		Cmd.unitType = Data.units[U].id == UnitId ? U : Cmd.unitType;
	}
	Cmd.target = {X, Y};
	return Cmd.unitType != simcore::kNoUnitType && Subsystem.SubmitOrder(Cmd, 1) != 0;
}

bool AnyAlive(const simcore::World& World, uint32 Squad)
{
	for (uint32 M : World.squads()[Squad].members)
	{
		if (World.soldierAlive(M))
		{
			return true;
		}
	}
	return false;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionToastBattleTest, "Contention.Toasts.Battle",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// Two own squads (rifles, a tank) and two enemy ones (rifles, an APC) 150 m apart on the open plain, nobody ordered: they
// fire at will for 90 s. Every piece of news must keep the rules of hud.md 9.2 against the world it was found in.
bool FContentionToastBattleTest::RunTest(const FString&)
{
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	if (!TestTrue(TEXT("the open plain starts"),
			Subsystem->StartBattle(UContentionSimSubsystem::LookDevMap, UContentionSimSubsystem::DefaultScenario)))
	{
		return false;
	}
	const simcore::PlayerId Local = UContentionSimSubsystem::GetLocalPlayer();
	const simcore::PlayerId Enemy = Local == 0 ? 1 : 0;
	TestTrue(TEXT("spawned"), Spawn(*Subsystem, "adc_rifle_squad", Local, 0.f, 0.f)
			&& Spawn(*Subsystem, "adc_mbt", Local, 35.f, 0.f) && Spawn(*Subsystem, "edp_rifle_squad", Enemy, 0.f, 150.f)
			&& Spawn(*Subsystem, "edp_apc", Enemy, 40.f, 150.f));

	TArray<FNews> All;
	TMap<uint32, uint32> LastUnderFire; // squad -> tick
	TMap<uint32, uint32> LastSpotted;   // soldier -> tick of its last news
	TSet<uint32> Ended;                 // squads with a lost / destroyed line
	for (int32 Frame = 0; Frame < 180; ++Frame)
	{
		Subsystem->Tick(0.5f); // ten sim steps each: 90 s
		const simcore::World& World = *Subsystem->GetSim();
		for (const FNews& N : Subsystem->ConsumeToastNews())
		{
			All.Add(N);
			if (!TestTrue(TEXT("a real squad"), N.Squad < World.squads().size())
				|| !TestTrue(TEXT("a real soldier"), N.Soldier < World.soldierCount()))
			{
				return false;
			}
			const bool bOwn = World.squads()[N.Squad].owner == Local;
			switch (N.Kind)
			{
			case ENews::UnderFire:
				TestTrue(TEXT("under fire: own squads only"), bOwn);
				if (const uint32* Last = LastUnderFire.Find(N.Squad))
				{
					TestTrue(TEXT("under fire again only after 600 quiet steps"), N.Tick - *Last >= 601);
				}
				LastUnderFire.Add(N.Squad, N.Tick);
				break;
			case ENews::Broken:
			case ENews::Rallied:
				TestTrue(TEXT("broken / rallied: own squads only"), bOwn);
				break;
			case ENews::SquadLost:
			case ENews::EnemyDestroyed:
				TestEqual(TEXT("lost is own, destroyed is enemy"), bOwn, N.Kind == ENews::SquadLost);
				TestFalse(TEXT("... once per squad"), Ended.Contains(N.Squad));
				TestFalse(TEXT("... and nobody in it lives"), AnyAlive(World, N.Squad));
				Ended.Add(N.Squad);
				break;
			case ENews::EnemySpotted:
				TestFalse(TEXT("spotted: enemy only"), bOwn);
				TestTrue(TEXT("spotted: vehicles only"), World.soldierIsVehicle(N.Soldier));
				if (const uint32* Last = LastSpotted.Find(N.Soldier))
				{
					TestTrue(TEXT("spotted again only after 1,200 unspotted steps"), N.Tick - *Last >= 1201);
				}
				LastSpotted.Add(N.Soldier, N.Tick);
				break;
			case ENews::Shellfire:
			case ENews::Contact:
				TestTrue(TEXT("shellfire / contact: own squads only"), bOwn);
				break;
			}
		}
	}
	const simcore::World& World = *Subsystem->GetSim();
	// The fight happened: the own squads were shot at and the APC was seen.
	TestTrue(TEXT("some squad was under fire"), LastUnderFire.Num() > 0);
	TestTrue(TEXT("the enemy APC was spotted"), LastSpotted.Num() > 0);
	// Every own squad wiped out has its one line; no squad with a living man has one.
	for (uint32 Q = 0; Q < World.squads().size(); ++Q)
	{
		if (World.squads()[Q].owner == Local)
		{
			TestEqual(FString::Printf(TEXT("own squad %u: a lost line iff all dead"), Q), Ended.Contains(Q), !AnyAlive(World, Q));
		}
		else if (AnyAlive(World, Q))
		{
			TestFalse(FString::Printf(TEXT("enemy squad %u alive: no destroyed line"), Q), Ended.Contains(Q));
		}
	}
	AddInfo(FString::Printf(TEXT("%d news in 90 s: %d squads under fire, %d vehicles spotted, %d squads ended"), All.Num(),
		LastUnderFire.Num(), LastSpotted.Num(), Ended.Num()));
	return true;
}

#endif
