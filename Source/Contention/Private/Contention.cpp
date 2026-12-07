#include "Contention.h"

#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "Modules/ModuleManager.h"
#include "simcore/scenario.h"

DEFINE_LOG_CATEGORY(LogContention);

namespace
{
// Bounds for Contention.SimSelfTest arguments, so a typo cannot hang the editor or exhaust memory.
constexpr uint64 MaxSquads = 10000;
constexpr uint64 MaxSquadSize = 64;
constexpr uint64 MaxTicks = 200000; // ~3 h of game time at 20 Hz

// Strict parse of a console argument: decimal digits only (no sign, no trailing text), at most 18 of
// them so the value always fits, and within [Min, Max]. Returns false on anything else.
bool ParseBounded(const FString& Arg, uint64 Min, uint64 Max, uint64& Out)
{
	if (Arg.IsEmpty() || Arg.Len() > 18)
	{
		return false;
	}
	for (const TCHAR C : Arg)
	{
		if (!FChar::IsDigit(C))
		{
			return false;
		}
	}
	Out = FCString::Strtoui64(*Arg, nullptr, 10);
	return Out >= Min && Out <= Max;
}

// Contention.SimSelfTest [seed squads size ticks]
// Runs simcore's reference scenario inside Unreal and logs the final state hash. It must equal
// `simcli --seed S --squads Q --size N --ticks T` from the CMake build (ADR-0003); the default
// arguments match the reference recorded in STATUS.md (expect 6c22d025bcad9a2d).
void RunSimSelfTest(const TArray<FString>& Args)
{
	simcore::ReferenceScenario Scenario{.seed = 1, .squads = 250, .size = 8, .ticks = 2400};
	if (Args.Num() != 0 && Args.Num() != 4)
	{
		UE_LOG(LogContention, Warning, TEXT("Usage: Contention.SimSelfTest [seed squads size ticks] (got %d args)"), Args.Num());
		return;
	}
	if (Args.Num() == 4)
	{
		uint64 Seed = 0, Squads = 0, Size = 0, Ticks = 0;
		if (!ParseBounded(Args[0], 0, 999999999999999999ull, Seed) || !ParseBounded(Args[1], 1, MaxSquads, Squads)
			|| !ParseBounded(Args[2], 1, MaxSquadSize, Size) || !ParseBounded(Args[3], 1, MaxTicks, Ticks))
		{
			UE_LOG(LogContention, Warning, TEXT("SimSelfTest: whole numbers only; seed 0-999999999999999999, squads 1-%llu, size 1-%llu, ticks 1-%llu"),
				MaxSquads, MaxSquadSize, MaxTicks);
			return;
		}
		Scenario.seed = Seed;
		Scenario.squads = static_cast<uint32>(Squads);
		Scenario.size = static_cast<uint32>(Size);
		Scenario.ticks = static_cast<uint32>(Ticks);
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
