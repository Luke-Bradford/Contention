#include "ContentionDrillHud.h"

namespace ContentionDrillHud
{
TArray<FRing> MembersToRing(TConstArrayView<FRingMember> Members, TOptional<FVector2f> LeaderAt, bool bHovered, bool bSelected,
	float StragglerDistance)
{
	TArray<FRing> Out;
	if (!bHovered && !bSelected)
	{
		return Out;
	}
	const float Limit = StragglerDistance * StragglerDistance;
	for (const FRingMember& M : Members)
	{
		if (!M.bAlive || !M.bDrawn)
		{
			continue;
		}
		Out.Add({M.Soldier, LeaderAt.IsSet() && FVector2f::DistSquared(M.At, *LeaderAt) > Limit});
	}
	return Out;
}

FContactMark ContactMarkFor(FVector2f Leader, FVector2f ContactPoint, TConstArrayView<FSpottedEnemy> Spotted, float RadiusMetres)
{
	FContactMark Out;
	float Best = RadiusMetres * RadiusMetres;
	for (int32 I = 0; I < Spotted.Num(); ++I)
	{
		const float D = FVector2f::DistSquared(Spotted[I].At, ContactPoint);
		if (D <= Best && (Out.Enemy == INDEX_NONE || D < Best))
		{
			Best = D;
			Out.Enemy = I;
		}
	}
	const FVector2f Way = ContactPoint - Leader;
	Out.Bearing = Way.SizeSquared() > UE_SMALL_NUMBER ? Way.GetSafeNormal() : FVector2f::ZeroVector;
	return Out;
}

bool FContactClock::Update(uint32 Squad, TOptional<uint32> ContactTick, float Now, float ShowSeconds)
{
	if (static_cast<int32>(Squad) >= Seen.Num())
	{
		Seen.SetNum(static_cast<int32>(Squad) + 1);
	}
	FSeen& S = Seen[Squad];
	if (!ContactTick.IsSet())
	{
		S = FSeen();
		return false;
	}
	if (S.Tick != static_cast<int64>(*ContactTick))
	{
		S.Tick = *ContactTick;
		S.Since = Now;
	}
	return Now - S.Since < ShowSeconds;
}

TArray<EPip> PipList(int32 Total, int32 Living, int32 Wounded)
{
	Total = FMath::Max(0, Total);
	Living = FMath::Clamp(Living, 0, Total);
	Wounded = FMath::Clamp(Wounded, 0, Total - Living);
	TArray<EPip> Out;
	Out.Reserve(Total);
	for (int32 I = 0; I < Total; ++I)
	{
		Out.Add(I < Living ? EPip::Alive : I < Living + Wounded ? EPip::Wounded : EPip::Dead);
	}
	return Out;
}

FString WoundedSuffix(int32 Wounded)
{
	return Wounded > 0 ? FString::Printf(TEXT(" · %d wounded"), Wounded) : FString();
}

FScreenButton ScreenButtonFor(TConstArrayView<FScreenSquad> Selected)
{
	FScreenButton Out;
	Out.bLit = !Selected.IsEmpty();
	for (const FScreenSquad& S : Selected)
	{
		Out.bShown = Out.bShown || S.bGrenades;
		Out.bLit = Out.bLit && S.bOn;
	}
	Out.bLit = Out.bLit && Out.bShown; // a hidden button is never lit
	return Out;
}
} // namespace ContentionDrillHud
