#include "ContentionApproachCue.h"

#include "simcore/world.h"

namespace ContentionApproachCue
{
int64 CueVehicle(const simcore::World& World, uint32 Squad)
{
	if (Squad >= World.squads().size())
	{
		return INDEX_NONE;
	}
	// The only living member, and a vehicle. A squad with several living men has its leader picked by the sim's rule
	// (World::leaderFor, private), which the cue does not copy: no such squad drives (units.csv: vehicle rows are size 1).
	int64 Found = INDEX_NONE;
	for (const uint32 M : World.squads()[Squad].members)
	{
		if (!World.soldierAlive(M))
		{
			continue;
		}
		if (Found != INDEX_NONE || !World.soldierIsVehicle(M))
		{
			return INDEX_NONE;
		}
		Found = M;
	}
	return Found;
}

TArray<FVector2f> CueRoute(const simcore::World& World, uint32 Squad, FVector2f Target)
{
	TArray<FVector2f> Route;
	const int64 Vehicle = CueVehicle(World, Squad);
	if (Vehicle == INDEX_NONE)
	{
		return Route;
	}
	const std::vector<simcore::Vec2> Way = World.previewRoute(Squad, {Target.X, Target.Y});
	if (Way.empty())
	{
		return Route;
	}
	const simcore::Vec2 At = World.soldierPosition(static_cast<uint32>(Vehicle));
	Route.Reserve(static_cast<int32>(Way.size()) + 1);
	Route.Add(FVector2f(At.x, At.y));
	for (const simcore::Vec2& P : Way)
	{
		Route.Add(FVector2f(P.x, P.y));
	}
	return Route;
}

TArray<FVector2f> SampleRoute(const TArray<FVector2f>& Route, float StepMetres)
{
	TArray<FVector2f> Out;
	if (Route.IsEmpty())
	{
		return Out;
	}
	const float Step = FMath::Max(StepMetres, 0.1f);
	Out.Add(Route[0]);
	for (int32 I = 1; I < Route.Num(); ++I)
	{
		// Every StepMetres along each leg, then its end: the samples keep the route's corners, so the drawn line is the
		// route and no leg is cut short.
		const FVector2f A = Route[I - 1];
		const FVector2f B = Route[I];
		const float Len = FVector2f::Distance(A, B);
		for (float Along = Step; Along < Len - UE_KINDA_SMALL_NUMBER; Along += Step)
		{
			Out.Add(A + (B - A) * (Along / Len));
		}
		if (!Out.Last().Equals(B, UE_KINDA_SMALL_NUMBER))
		{
			Out.Add(B);
		}
	}
	return Out;
}

TArray<bool> SeenAt(const simcore::World& World, uint8 Side, uint32 Vehicle, const TArray<FVector2f>& Samples,
	ContentionHud::EPace Pace)
{
	TArray<bool> Seen;
	Seen.Reserve(Samples.Num());
	const simcore::MovePace SimPace = ContentionHud::ToSim(Pace);
	for (const FVector2f& P : Samples)
	{
		Seen.Add(World.knownEnemySees(static_cast<simcore::PlayerId>(Side), Vehicle, {P.X, P.Y}, SimPace));
	}
	return Seen;
}

TArray<FCueRun> Runs(const TArray<bool>& Seen)
{
	TArray<FCueRun> Out;
	for (int32 I = 0; I + 1 < Seen.Num(); ++I)
	{
		const bool bSeg = Seen[I] || Seen[I + 1];
		if (!Out.IsEmpty() && Out.Last().bSeen == bSeg)
		{
			Out.Last().Last = I + 1;
		}
		else
		{
			Out.Add({I, I + 1, bSeg});
		}
	}
	return Out;
}

float RouteMetres(const TArray<FVector2f>& Samples)
{
	float M = 0.f;
	for (int32 I = 1; I < Samples.Num(); ++I)
	{
		M += FVector2f::Distance(Samples[I - 1], Samples[I]);
	}
	return M;
}

float SeenMetres(const TArray<FVector2f>& Samples, const TArray<bool>& Seen)
{
	float M = 0.f;
	for (int32 I = 1; I < Samples.Num() && I < Seen.Num(); ++I)
	{
		if (Seen[I - 1] || Seen[I])
		{
			M += FVector2f::Distance(Samples[I - 1], Samples[I]);
		}
	}
	return M;
}

TArray<FString> SeenStretches(const TArray<FVector2f>& Samples, const TArray<bool>& Seen)
{
	TArray<FString> Out;
	if (Seen.Num() != Samples.Num())
	{
		return Out;
	}
	for (const FCueRun& R : Runs(Seen))
	{
		if (R.bSeen)
		{
			Out.Add(FString::Printf(TEXT("(%.0f, %.0f)-(%.0f, %.0f)"), Samples[R.First].X, Samples[R.First].Y, Samples[R.Last].X,
				Samples[R.Last].Y));
		}
	}
	return Out;
}

FString CueLine(uint32 Squad, FVector2f Target, ContentionHud::EPace Pace, const TArray<FVector2f>& Samples,
	const TArray<bool>& Seen)
{
	const TCHAR* PaceWord = Pace == ContentionHud::EPace::Fast ? TEXT("fast")
		: Pace == ContentionHud::EPace::Careful                ? TEXT("careful")
															   : TEXT("normal");
	FString Line = FString::Printf(TEXT("Cue: squad %u to (%.1f, %.1f) m at %s pace: "), Squad, Target.X, Target.Y, PaceWord);
	if (Samples.Num() < 2 || Seen.Num() != Samples.Num())
	{
		return Line + TEXT("no route");
	}
	const TArray<FString> Stretches = SeenStretches(Samples, Seen);
	Line += FString::Printf(TEXT("route %.0f m, seen %.0f m in %d stretch%s"), RouteMetres(Samples), SeenMetres(Samples, Seen),
		Stretches.Num(), Stretches.Num() == 1 ? TEXT("") : TEXT("es"));
	if (!Stretches.IsEmpty())
	{
		Line += TEXT(": ") + FString::Join(Stretches, TEXT(", "));
	}
	return Line;
}
} // namespace ContentionApproachCue
