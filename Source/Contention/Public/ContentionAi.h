#pragma once

#include "CoreMinimal.h"
#include "simcore/commander.h"
#include "simcore/types.h"

// The opponent commander AI in the game (#209, docs/design/opponent-ai.md 2 and 9). The pure, testable part: which
// sides the AI plays, what the debug overlay's labels say. UContentionSimSubsystem owns the commanders and runs them
// before each World::step(); AContentionHUD draws the overlay (ContentionHUDOverlays.cpp) from Commander::intent().
namespace ContentionAi
{
// The command-line switches: -ContentionNoAI (sandbox: nobody is AI), -ContentionAI=0,1 (exactly those players, even
// both: spectate an AI-vs-AI match), -ContentionAILevel=NAME (a combat_rules.json ai.levels entry).
struct FSwitches
{
	bool bNoAI = false;
	bool bExplicit = false;            // -ContentionAI= was given
	TArray<simcore::PlayerId> Players; // ascending, each once; only meaningful when bExplicit
	FString Level;                     // empty: the default level
	FString Error;                     // set when -ContentionAI= has a token that is not a player id 0-255
};
CONTENTION_API FSwitches ParseSwitches(const FString& CommandLine);

// The players that get a commander, ascending. NoAI: none. Explicit list: that list. Otherwise only in a scenario
// with a victory block: each of its two sides other than the local player (both for a spectator whose id is neither).
CONTENTION_API TArray<simcore::PlayerId> ChoosePlayers(
	const FSwitches& Switches, bool bHasVictory, simcore::PlayerId SideA, simcore::PlayerId SideB, simcore::PlayerId Local);

// "GUARD", "ATTACK", ... as the design names the jobs (opponent-ai.md 9).
CONTENTION_API const TCHAR* JobName(simcore::AiJob Job);
// "GUARD Ridge", "ATTACK Village STAGE", "ATTACK Village ASSAULT", "SUPPORT"; a resting squad ends in " REST".
// PointName is empty for a job with no point.
CONTENTION_API FString SquadLabel(simcore::AiJob Job, const FString& PointName, simcore::AiPhase Phase, bool bResting);
// The plan's label at its stage point: "PLAN Village STAGE", then " BEHIND", " AHEAD" or " STALEMATE" while not even.
CONTENTION_API FString PlanLabel(const FString& PointName, simcore::AiPhase Phase, simcore::AiStanding Standing);
// A contact's cross label: the men it last had ("3"), "V" added for a vehicle.
CONTENTION_API FString ContactLabel(uint32 Men, bool bVehicle);
// Contact opacity from its age in ticks: 1 when fresh, falling linearly to MinAlpha at FadeTicks and after.
CONTENTION_API float ContactAlpha(simcore::Tick AgeTicks, simcore::Tick FadeTicks = 1200, float MinAlpha = 0.15f);
} // namespace ContentionAi
