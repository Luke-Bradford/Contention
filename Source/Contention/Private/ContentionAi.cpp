#include "ContentionAi.h"

#include "Misc/Parse.h"

namespace ContentionAi
{
FSwitches ParseSwitches(const FString& CommandLine)
{
	FSwitches Out;
	Out.bNoAI = FParse::Param(*CommandLine, TEXT("ContentionNoAI"));
	FParse::Value(*CommandLine, TEXT("ContentionAILevel="), Out.Level);
	FString List;
	if (FParse::Value(*CommandLine, TEXT("ContentionAI="), List, false)) // false: keep the comma
	{
		Out.bExplicit = true;
		TArray<FString> Tokens;
		List.ParseIntoArray(Tokens, TEXT(","), true);
		for (const FString& Token : Tokens)
		{
			const FString T = Token.TrimStartAndEnd();
			if (T.IsEmpty() || !T.IsNumeric() || T.Contains(TEXT(".")) || T.Contains(TEXT("-")) || T.Contains(TEXT("+")))
			{
				Out.Error = FString::Printf(TEXT("'%s' is not a player id"), *Token);
				continue;
			}
			const int32 Id = FCString::Atoi(*T);
			if (Id < 0 || Id > 255)
			{
				Out.Error = FString::Printf(TEXT("'%s' is not a player id (0-255)"), *Token);
				continue;
			}
			Out.Players.AddUnique(static_cast<simcore::PlayerId>(Id));
		}
		Out.Players.Sort();
	}
	return Out;
}

TArray<simcore::PlayerId> ChoosePlayers(
	const FSwitches& Switches, bool bHasVictory, simcore::PlayerId SideA, simcore::PlayerId SideB, simcore::PlayerId Local)
{
	TArray<simcore::PlayerId> Out;
	if (Switches.bNoAI)
	{
		return Out;
	}
	if (Switches.bExplicit)
	{
		return Switches.Players;
	}
	if (bHasVictory)
	{
		for (simcore::PlayerId P : {SideA, SideB})
		{
			if (P != Local)
			{
				Out.AddUnique(P);
			}
		}
		Out.Sort();
	}
	return Out;
}

const TCHAR* JobName(simcore::AiJob Job)
{
	switch (Job)
	{
	case simcore::AiJob::Guard: return TEXT("GUARD");
	case simcore::AiJob::Hold: return TEXT("HOLD");
	case simcore::AiJob::Reinforce: return TEXT("REINFORCE");
	case simcore::AiJob::Spent: return TEXT("SPENT");
	case simcore::AiJob::Attack: return TEXT("ATTACK");
	case simcore::AiJob::Support: return TEXT("SUPPORT");
	case simcore::AiJob::Vehicle: return TEXT("VEHICLE");
	case simcore::AiJob::Mortar: return TEXT("MORTAR");
	case simcore::AiJob::Idle: return TEXT("IDLE");
	default: return TEXT("-");
	}
}

namespace
{
const TCHAR* PhaseName(simcore::AiPhase Phase)
{
	switch (Phase)
	{
	case simcore::AiPhase::Stage: return TEXT("STAGE");
	case simcore::AiPhase::Assault: return TEXT("ASSAULT");
	default: return TEXT("");
	}
}
} // namespace

FString SquadLabel(simcore::AiJob Job, const FString& PointName, simcore::AiPhase Phase, bool bResting)
{
	FString Out = JobName(Job);
	if (!PointName.IsEmpty())
	{
		Out += TEXT(" ") + PointName;
	}
	if (Job == simcore::AiJob::Attack && Phase != simcore::AiPhase::None)
	{
		Out += FString(TEXT(" ")) + PhaseName(Phase);
	}
	if (bResting)
	{
		Out += TEXT(" REST");
	}
	return Out;
}

FString PlanLabel(const FString& PointName, simcore::AiPhase Phase, simcore::AiStanding Standing)
{
	FString Out = TEXT("PLAN");
	if (!PointName.IsEmpty())
	{
		Out += TEXT(" ") + PointName;
	}
	if (Phase != simcore::AiPhase::None)
	{
		Out += FString(TEXT(" ")) + PhaseName(Phase);
	}
	switch (Standing)
	{
	case simcore::AiStanding::Behind: Out += TEXT(" BEHIND"); break;
	case simcore::AiStanding::Ahead: Out += TEXT(" AHEAD"); break;
	case simcore::AiStanding::Stalemate: Out += TEXT(" STALEMATE"); break;
	default: break;
	}
	return Out;
}

FString ContactLabel(uint32 Men, bool bVehicle)
{
	return bVehicle ? FString::Printf(TEXT("%uV"), Men) : FString::Printf(TEXT("%u"), Men);
}

float ContactAlpha(simcore::Tick AgeTicks, simcore::Tick FadeTicks, float MinAlpha)
{
	if (FadeTicks == 0 || AgeTicks >= FadeTicks)
	{
		return MinAlpha;
	}
	return FMath::Lerp(1.f, MinAlpha, static_cast<float>(AgeTicks) / static_cast<float>(FadeTicks));
}
} // namespace ContentionAi
