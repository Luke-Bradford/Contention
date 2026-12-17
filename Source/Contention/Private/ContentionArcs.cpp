#include "ContentionArcs.h"
#include "ContentionFireMission.h"

namespace ContentionArcs
{
namespace
{
constexpr float EdgeSlackDeg = 1e-3f;
}

FVector2f Turned(FVector2f V, float Degrees)
{
	const float R = FMath::DegreesToRadians(Degrees);
	const float C = FMath::Cos(R);
	const float S = FMath::Sin(R);
	return FVector2f(V.X * C - V.Y * S, V.X * S + V.Y * C);
}

TArray<FVector2f> ArcPoints(FVector2f Centre, FVector2f Bearing, float ArcDeg, float RadiusM, int32 Steps)
{
	TArray<FVector2f> Out;
	if (!(ArcDeg > 0.f && ArcDeg < 360.f) || !(RadiusM > 0.f) || Steps < 1 || !(Bearing.SizeSquared() > 1e-12f))
	{
		return Out;
	}
	const FVector2f B = Bearing.GetSafeNormal();
	for (int32 I = 0; I <= Steps; ++I)
	{
		const float Deg = -0.5f * ArcDeg + ArcDeg * static_cast<float>(I) / static_cast<float>(Steps);
		Out.Add(Centre + Turned(B, Deg) * RadiusM);
	}
	return Out;
}

bool InArc(FVector2f From, FVector2f To, FVector2f Bearing, float ArcDeg)
{
	if (ArcDeg >= 360.f)
	{
		return true;
	}
	const FVector2f D = To - From;
	if (!(D.SizeSquared() > 1e-12f) || !(Bearing.SizeSquared() > 1e-12f))
	{
		return true; // on the centre: no direction to be outside of
	}
	const float Cos = FMath::Clamp(FVector2f::DotProduct(D.GetSafeNormal(), Bearing.GetSafeNormal()), -1.f, 1.f);
	return FMath::RadiansToDegrees(FMath::Acos(Cos)) <= 0.5f * ArcDeg + EdgeSlackDeg;
}

float ShortestTurnDeg(float FromDeg, float ToDeg)
{
	return FMath::UnwindDegrees(ToDeg - FromDeg);
}

float LerpBearingDeg(float FromDeg, float ToDeg, float Alpha)
{
	return FromDeg + ShortestTurnDeg(FromDeg, ToDeg) * FMath::Clamp(Alpha, 0.f, 1.f);
}

TOptional<float> RingFill(simcore::SetUpState State, int32 TicksLeft, float SetUpSeconds, float TeardownSeconds)
{
	const float Left = static_cast<float>(FMath::Max(0, TicksLeft));
	const auto Ticks = [](float Seconds) { return Seconds * static_cast<float>(simcore::kTicksPerSecond); };
	switch (State)
	{
	case simcore::SetUpState::SettingUp:
		return SetUpSeconds > 0.f ? FMath::Clamp(1.f - Left / Ticks(SetUpSeconds), 0.f, 1.f) : 1.f;
	case simcore::SetUpState::Packing:
		return TeardownSeconds > 0.f ? FMath::Clamp(Left / Ticks(TeardownSeconds), 0.f, 1.f) : 0.f;
	case simcore::SetUpState::Ready:
		return 1.f;
	case simcore::SetUpState::None:
	case simcore::SetUpState::Moving:
		break;
	}
	return {};
}

FString StateLine(simcore::SetUpState State, int32 TicksLeft)
{
	switch (State)
	{
	case simcore::SetUpState::SettingUp:
	{
		const int32 PerSecond = static_cast<int32>(simcore::kTicksPerSecond);
		return FString::Printf(TEXT("SETTING UP %d s"), FMath::Max(1, (FMath::Max(0, TicksLeft) + PerSecond - 1) / PerSecond));
	}
	case simcore::SetUpState::Packing:
		return TEXT("PACKING");
	case simcore::SetUpState::Ready:
		return TEXT("READY");
	case simcore::SetUpState::None:
	case simcore::SetUpState::Moving:
		break;
	}
	return FString();
}

const TCHAR* SetUpStateName(simcore::SetUpState State)
{
	switch (State)
	{
	case simcore::SetUpState::Moving: return TEXT("moving");
	case simcore::SetUpState::Packing: return TEXT("packing");
	case simcore::SetUpState::SettingUp: return TEXT("setting up");
	case simcore::SetUpState::Ready: return TEXT("ready");
	case simcore::SetUpState::None: break;
	}
	return TEXT("none");
}

ContentionUnitArt::ECrewSetUp CrewSetUpOf(simcore::SetUpState State)
{
	switch (State)
	{
	case simcore::SetUpState::SettingUp: return ContentionUnitArt::ECrewSetUp::SettingUp;
	case simcore::SetUpState::Ready: return ContentionUnitArt::ECrewSetUp::Ready;
	case simcore::SetUpState::Packing: return ContentionUnitArt::ECrewSetUp::Packing;
	case simcore::SetUpState::None:
	case simcore::SetUpState::Moving: break;
	}
	return ContentionUnitArt::ECrewSetUp::None;
}

bool InLaySector(FVector2f Tube, FVector2f To, FVector2f Lay, float LayHalfDeg)
{
	return InArc(Tube, To, Lay, 2.f * LayHalfDeg);
}

FString RelayText(float Seconds)
{
	return FString::Printf(TEXT("RE-LAY %d s"), FMath::CeilToInt(Seconds));
}

FString FaceSetUpText(float Seconds)
{
	return FString::Printf(TEXT("SET UP %d s"), FMath::CeilToInt(Seconds));
}

TArray<float> BandRadii(float MinM, float MaxM, float Ratio, int32 MaxRings)
{
	TArray<float> Out;
	const float Lo = FMath::Max(MinM, 1.f);
	if (!FMath::IsFinite(MinM) || !FMath::IsFinite(MaxM) || !(MaxM > Lo) || !(Ratio > 1.f) || MaxRings < 1)
	{
		return Out;
	}
	// The ratio that reaches MaxM in exactly MaxRings rings; a larger one never needs more.
	const float Step = FMath::Max(Ratio, FMath::Pow(MaxM / Lo, 1.f / static_cast<float>(MaxRings)));
	Out.Add(Lo);
	for (float R = Lo * Step; Out.Num() < MaxRings && R < MaxM; R *= Step)
	{
		Out.Add(R);
	}
	Out.Add(MaxM);
	return Out;
}

bool ShowsRelay(bool bInRange, const TOptional<float>& RelaySeconds)
{
	return bInRange && RelaySeconds.IsSet();
}

TOptional<float> RelaySecondsAt(const simcore::World& World, TConstArrayView<uint32> Selection, simcore::Vec2 P)
{
	TOptional<float> Out;
	for (const uint32 Q : Selection)
	{
		const std::optional<simcore::SquadLay> Lay = World.squadLay(Q);
		const uint32 Tube = ContentionFireMission::TubeOf(World, Q);
		if (!Lay || Tube == simcore::kNoSoldier)
		{
			continue;
		}
		const simcore::Vec2 At = World.soldierPosition(Tube);
		if (!InLaySector(FVector2f(At.x, At.y), FVector2f(P.x, P.y), FVector2f(Lay->bearing.x, Lay->bearing.y),
				static_cast<float>(Lay->layHalfDeg)))
		{
			Out = FMath::Max(Out.Get(0.f), ContentionFireMission::SetUpSecondsOf(World, Q));
		}
	}
	return Out;
}

TOptional<float> FaceSetUpSecondsOf(const simcore::World& World, TConstArrayView<uint32> Selection)
{
	TOptional<float> Out;
	for (const uint32 Q : Selection)
	{
		if (Q >= World.squads().size() || World.squads()[Q].members.empty() || !World.squadArc(Q))
		{
			continue;
		}
		const simcore::UnitArc Arc = World.unitArc(World.soldierUnitType(World.squads()[Q].members[0]));
		if (Arc.kind == simcore::UnitArc::Kind::Team)
		{
			Out = FMath::Max(Out.Get(0.f), static_cast<float>(Arc.setupS));
		}
	}
	return Out;
}

float EdgeRangeMetres(const simcore::World& World, const simcore::DataTables& Data, uint32 Squad)
{
	if (Squad >= World.squads().size())
	{
		return 0.f;
	}
	float Range = 0.f;
	for (const uint32 M : World.squads()[Squad].members)
	{
		if (!World.soldierAlive(M))
		{
			continue;
		}
		const uint32 Weapon = World.soldierWeapon(M);
		if (Weapon < Data.weapons.size())
		{
			Range = FMath::Max(Range, static_cast<float>(Data.weapons[Weapon].rangeM));
		}
	}
	return Range;
}

bool CentroidOf(const simcore::World& World, uint32 Squad, FVector2f& Out)
{
	if (Squad >= World.squads().size())
	{
		return false;
	}
	FVector2f Sum = FVector2f::ZeroVector;
	int32 N = 0;
	for (const uint32 M : World.squads()[Squad].members)
	{
		if (World.soldierAlive(M))
		{
			const simcore::Vec2 P = World.soldierPosition(M);
			Sum += FVector2f(P.x, P.y);
			++N;
		}
	}
	if (N == 0)
	{
		return false;
	}
	Out = Sum / static_cast<float>(N);
	return true;
}
} // namespace ContentionArcs
