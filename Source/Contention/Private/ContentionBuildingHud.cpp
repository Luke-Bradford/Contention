#include "ContentionBuildingHud.h"

namespace ContentionBuildingHud
{
int32 PipCount(int32 State)
{
	return State >= 1 && State < RuinState ? FMath::Min(State, MaxPips) : 0;
}

bool ShowsBadge(int32 State)
{
	return State < RuinState;
}

FString CountText(int32 Occupants, int32 Capacity)
{
	return FString::Printf(TEXT("%d/%d"), Occupants, Capacity);
}

bool IsOverCapacity(int32 Occupants, int32 Capacity)
{
	return Occupants > Capacity;
}

bool HasBadge(int32 State, int32 Occupants, int32 HoledFaces)
{
	return ShowsBadge(State) && (PipCount(State) > 0 || Occupants > 0 || HoledFaces > 0);
}

int32 FreeRoom(int32 Capacity, int32 OwnOccupants)
{
	return FMath::Max(0, Capacity - OwnOccupants);
}

TOptional<FEnterCursor> EnterCursor(int32 State, int32 Capacity, int32 OwnOccupants, int32 SelectedLiving)
{
	if (!ShowsBadge(State))
	{
		return {};
	}
	const int32 Room = FreeRoom(Capacity, OwnOccupants);
	FEnterCursor Out;
	Out.bFull = SelectedLiving > Room;
	Out.Text = FString::Printf(TEXT("%d room%s"), Room, Out.bFull ? TEXT(" FULL") : TEXT(""));
	return Out;
}

FString CollapsedText(const FString& Building)
{
	return Building + TEXT(" collapsed");
}

FString CollapseLossText(const FString& Squad, int32 Lost)
{
	return FString::Printf(TEXT("%s lost %d %s in the collapse"), *Squad, Lost, Lost == 1 ? TEXT("man") : TEXT("men"));
}

void AddLoss(FCollapseNews& News, uint32 Squad)
{
	for (int32 I = 0; I < News.Lost.Num(); ++I)
	{
		if (News.Lost[I].Key == Squad)
		{
			++News.Lost[I].Value;
			return;
		}
		if (News.Lost[I].Key > Squad)
		{
			News.Lost.Insert({Squad, 1}, I);
			return;
		}
	}
	News.Lost.Add({Squad, 1});
}

TArray<FCollapseNews> CollapseNewsOfStep(TConstArrayView<FStepEvent> Events, TConstArrayView<uint8> OwnGarrisonBefore,
	TFunctionRef<bool(uint32 Target, uint32& OutSquad, uint32& OutBuilding)> OwnManStoodIn)
{
	TArray<FCollapseNews> Out;
	TSet<uint32> Shot; // the men a round hit in this step
	for (const FStepEvent& H : Events)
	{
		if (H.Type == EStepEvent::Hit)
		{
			Shot.Add(H.Target);
		}
	}
	for (const FStepEvent& E : Events)
	{
		if (E.Type != EStepEvent::BuildingDamaged || E.State < FirstCollapseState
			|| !OwnGarrisonBefore.IsValidIndex(static_cast<int32>(E.Building)) || !OwnGarrisonBefore[static_cast<int32>(E.Building)])
		{
			continue;
		}
		FCollapseNews News;
		News.Building = E.Building;
		News.State = E.State;
		for (const FStepEvent& K : Events)
		{
			if (K.Type != EStepEvent::Kill)
			{
				continue;
			}
			uint32 Squad = 0;
			uint32 In = 0;
			if (!Shot.Contains(K.Target) && OwnManStoodIn(K.Target, Squad, In) && In == E.Building)
			{
				AddLoss(News, Squad);
			}
		}
		Out.Add(MoveTemp(News));
	}
	return Out;
}

FString DebugLine(uint32 Building, const FString& Kind, int32 Damage, int32 Structure, int32 State)
{
	return FString::Printf(TEXT("b%u %s D %d SP %d S%d"), Building, *Kind, Damage, Structure, State);
}
} // namespace ContentionBuildingHud
