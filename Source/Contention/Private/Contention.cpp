#include "Contention.h"

#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "Modules/ModuleManager.h"
#include "simcore/scenario.h"

DEFINE_LOG_CATEGORY(LogContention);

namespace
{
// Contention.SimSelfTest [seed squads size ticks]
// Runs simcore's reference scenario inside Unreal and logs the final state hash. It must equal
// `simcli --seed S --squads Q --size N --ticks T` from the CMake build (ADR-0003); the default
// arguments match the reference recorded in STATUS.md (expect 6c22d025bcad9a2d).
void RunSimSelfTest(const TArray<FString>& Args)
{
	simcore::ReferenceScenario Scenario{.seed = 1, .squads = 250, .size = 8, .ticks = 2400};
	if (Args.Num() >= 4)
	{
		Scenario.seed = FCString::Strtoui64(*Args[0], nullptr, 10);
		Scenario.squads = static_cast<uint32>(FCString::Atoi(*Args[1]));
		Scenario.size = static_cast<uint32>(FCString::Atoi(*Args[2]));
		Scenario.ticks = static_cast<uint32>(FCString::Atoi(*Args[3]));
	}

	const double Start = FPlatformTime::Seconds();
	const simcore::World World = simcore::runReferenceScenario(Scenario);
	const double Ms = (FPlatformTime::Seconds() - Start) * 1000.0;

	UE_LOG(LogContention, Display,
		TEXT("SimSelfTest seed %llu squads %u size %u ticks %u: soldiers %llu, final hash %016llx (%.1f ms)"),
		static_cast<unsigned long long>(Scenario.seed), Scenario.squads, Scenario.size, Scenario.ticks,
		static_cast<unsigned long long>(World.soldierCount()), static_cast<unsigned long long>(World.stateHash()), Ms);
}

FAutoConsoleCommand SimSelfTestCommand(
	TEXT("Contention.SimSelfTest"),
	TEXT("Run simcore's reference scenario and log the state hash. Args: [seed squads size ticks]"),
	FConsoleCommandWithArgsDelegate::CreateStatic(&RunSimSelfTest));
} // namespace

IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, Contention, "Contention");
