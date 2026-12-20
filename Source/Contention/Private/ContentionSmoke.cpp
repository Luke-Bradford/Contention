#include "ContentionSmoke.h"

#include "ContentionCoords.h"

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"

namespace ContentionSmoke
{
namespace
{
constexpr float CellM = static_cast<float>(simcore::kCellSizeM);

float Distance(simcore::Vec2 A, simcore::Vec2 B)
{
	const float Dx = A.x - B.x;
	const float Dy = A.y - B.y;
	return FMath::Sqrt(Dx * Dx + Dy * Dy);
}

// The squad's leader if alive, else its first living member, else kNoSoldier.
uint32 LivingLeader(const simcore::World& World, const simcore::Squad& S)
{
	if (S.leader != simcore::kNoSoldier && World.soldierAlive(S.leader))
	{
		return S.leader;
	}
	for (const uint32 M : S.members)
	{
		if (World.soldierAlive(M))
		{
			return M;
		}
	}
	return simcore::kNoSoldier;
}

// The tube's smoke round, if the squad is an indirect squad whose weapon has one (combat.md 6.5 rule 2b).
const simcore::SmokeShellRule* SmokeShellOf(const simcore::World& World, const simcore::Squad& S, uint32& OutWeapon)
{
	const uint32 Leader = LivingLeader(World, S);
	if (Leader == simcore::kNoSoldier)
	{
		return nullptr;
	}
	OutWeapon = World.soldierWeapon(Leader);
	const simcore::HeWeaponRule* He = World.heRule(OutWeapon);
	return He && He->delivery == simcore::HeDelivery::Indirect ? World.smokeShellRule(OutWeapon) : nullptr;
}

int32 CellsOfRadius(simcore::Scalar RadiusM)
{
	return FMath::Max(0, FMath::RoundToInt(static_cast<float>(RadiusM) / CellM));
}

simcore::Vec2 CentreOf(simcore::CellXY C)
{
	return simcore::GameplayGrid::cellCentre(static_cast<uint32>(FMath::Max(0, C.x)), static_cast<uint32>(FMath::Max(0, C.y)));
}

simcore::CellXY ClampCell(simcore::CellXY C, int32 CellsX, int32 CellsY)
{
	return {FMath::Clamp(C.x, 0, FMath::Max(0, CellsX - 1)), FMath::Clamp(C.y, 0, FMath::Max(0, CellsY - 1))};
}
} // namespace

float FootprintRadiusMetres(uint32 RadiusCells)
{
	return CellM * static_cast<float>(RadiusCells) + 1.f;
}

float CloudAlpha(float Density, float MaxAlpha)
{
	if (!(Density > 0.f) || !(MaxAlpha > 0.f))
	{
		return 0.f; // also NaN
	}
	return FMath::Min(Density, 1.f) * MaxAlpha;
}

float MaxSpriteOffsetMetres(float FootprintMetres, float HalfSpriteMetres)
{
	return FMath::Max(0.f, FootprintMetres - HalfSpriteMetres);
}

namespace
{
// The two ends of a puff's drift along the breeze, its foot's own lean at the top of the clip folded into the downwind end: the
// drawn shape is the clip's width swept along that segment, so these two points are its extremes.
float FarthestEnd(FVector2f Home, float SizeM, FVector2f Wind, float Lean, float DriftHalfM)
{
	const FVector2f Up = Home - Wind * DriftHalfM;
	const FVector2f Down = Home + Wind * (DriftHalfM + ScreenClipHeight * SizeM * Lean);
	return FMath::Max(Up.Size(), Down.Size());
}

float Smooth01(float X)
{
	const float T = FMath::Clamp(X, 0.f, 1.f);
	return T * T * (3.f - 2.f * T);
}
} // namespace

int32 ScreenPuffCount(float FullM, float TopM, float Overlap)
{
	if (!(FullM > 0.f) || !(TopM > 0.f) || !(Overlap > 0.f))
	{
		return 0;
	}
	// The mean puff is three quarters of the middle's height; count it as covering a disc of its half width.
	const float HalfWidth = ScreenClipHalfWidth * 0.75f * TopM / ScreenClipHeight;
	const float Puffs = Overlap * FullM * FullM / FMath::Max(0.25f, HalfWidth * HalfWidth);
	return FMath::Clamp(FMath::RoundToInt(Puffs), 6, ScreenMaxPuffs);
}

float ScreenMaxSizeM(FVector2f Home, float FootprintM, FVector2f Wind, float Lean, float DriftHalfM)
{
	const auto Fits = [&](float S) { return FarthestEnd(Home, S, Wind, Lean, DriftHalfM) + ScreenClipHalfWidth * S <= FootprintM; };
	if (!(FootprintM > 0.f) || !Fits(0.f))
	{
		return 0.f;
	}
	// The reach grows with the size, so the largest that fits is found by halving.
	float Lo = 0.f;
	float Hi = FootprintM / ScreenClipHalfWidth;
	for (int32 I = 0; I < 24; ++I)
	{
		const float Mid = 0.5f * (Lo + Hi);
		(Fits(Mid) ? Lo : Hi) = Mid;
	}
	return Lo;
}

float ScreenReachM(const FScreenPuff& Puff, FVector2f Wind, float Lean)
{
	const FVector2f Top = Puff.Foot + Wind * (ScreenClipHeight * Puff.SizeM * Lean);
	return FMath::Max(Puff.Foot.Size(), Top.Size()) + ScreenClipHalfWidth * Puff.SizeM;
}

void ScreenPuffs(const FScreenCloud& Cloud, TArray<FScreenPuff>& Out)
{
	Out.Reset();
	const float Alpha = CloudAlpha(Cloud.Density, Cloud.MaxAlpha);
	if (!(Alpha > 0.f) || !(Cloud.DrawnM > 0.f) || !(Cloud.FullM > 0.f) || !FMath::IsFinite(Cloud.NowS) || !FMath::IsFinite(Cloud.AgeS))
	{
		return;
	}
	const FVector2f Wind = Cloud.Wind.IsNearlyZero() ? FVector2f(0.f, 1.f) : Cloud.Wind.GetSafeNormal();
	const float Lean = FMath::Clamp(FMath::IsFinite(Cloud.Lean) ? Cloud.Lean : 0.f, 0.f, ScreenMaxLean);
	const int32 N = ScreenPuffCount(Cloud.FullM, Cloud.TopM, Cloud.Overlap);
	const float MinSize = FMath::Max(ScreenMinSizeM, ScreenMinShare * Cloud.TopM / ScreenClipHeight);
	// The wall rises as the cloud builds: half height at the start, full after ScreenBuildS; it fades in over its first second.
	const float Build = Smooth01(Cloud.AgeS / ScreenBuildS);
	const float FadeIn = Smooth01(Cloud.AgeS);
	FRandomStream R(static_cast<int32>(HashCombine(Cloud.Id, 0x5C7Eu)));
	const float Spin = R.FRandRange(0.f, UE_TWO_PI);
	for (int32 K = 0; K < N; ++K)
	{
		// A sunflower spiral over the disc (even cover, no rows or clumps), jittered; out to half a metre in from the drawn rim.
		const float U = (static_cast<float>(K) + R.FRandRange(0.2f, 0.8f)) / static_cast<float>(N);
		const float A = Spin + static_cast<float>(K) * 2.39996323f + R.FRandRange(-0.3f, 0.3f);
		const float Rad = FMath::Sqrt(U) * FMath::Max(0.f, Cloud.DrawnM - 0.5f);
		const FVector2f Home = FVector2f(FMath::Cos(A), FMath::Sin(A)) * Rad;
		// A dome: the tallest puffs in the middle, about half as tall at the rim.
		const float Edge = Rad / Cloud.DrawnM; // the homes scale with the drawn radius: the cloud grows from its centre
		const float Want = Cloud.TopM / ScreenClipHeight * (0.55f + 0.45f * (1.f - Edge * Edge)) * R.FRandRange(0.85f, 1.15f)
			* FMath::Lerp(0.5f, 1.f, Build);
		const float Phase = R.FRand();
		const float Cycle = R.FRandRange(0.8f, 1.25f) * ScreenCycleS;
		// The rim's puffs hardly drift: the room a drift takes is room a puff at the edge needs to reach the outer cells.
		const float DriftHalf = 0.5f * ScreenDriftM * (1.f - Smooth01((Edge - 0.5f) / 0.4f));
		const float Size = FMath::Min(Want, ScreenMaxSizeM(Home, Cloud.DrawnM, Wind, Lean, DriftHalf));
		if (Size < MinSize)
		{
			continue;
		}
		// The drift: once along the breeze per cycle, faded in over its first quarter and out over its last.
		const float T = FMath::Frac(Cloud.NowS / Cycle + Phase);
		const float Envelope = Smooth01(FMath::Min(T, 1.f - T) * 4.f);
		FScreenPuff& P = Out.AddDefaulted_GetRef();
		P.Home = Home;
		P.Foot = Home + Wind * (2.f * DriftHalf * (T - 0.5f));
		P.SizeM = Size;
		P.Alpha = Alpha * Envelope * FadeIn;
		P.Phase = Phase;
	}
}

float ScreenCoverage(TConstArrayView<FScreenPuff> Puffs, uint32 RadiusCells, float HalfWidth, int32* OutCells)
{
	const bool bAny = !Puffs.IsEmpty() && HalfWidth > 0.f;
	const int32 Rc = static_cast<int32>(RadiusCells);
	int32 Cells = 0;
	int32 Under = 0;
	for (int32 Y = -Rc; Y <= Rc; ++Y)
	{
		for (int32 X = -Rc; X <= Rc; ++X)
		{
			if (X * X + Y * Y > Rc * Rc)
			{
				continue;
			}
			++Cells;
			const FVector2f C(CellM * X, CellM * Y);
			for (int32 I = 0; bAny && I < Puffs.Num(); ++I)
			{
				const FScreenPuff& P = Puffs[I];
				const float Core = HalfWidth * P.SizeM;
				if (P.Alpha > 0.f && FVector2f::DistSquared(C, P.Foot) <= Core * Core)
				{
					++Under;
					break;
				}
			}
		}
	}
	if (OutCells)
	{
		*OutCells = Cells;
	}
	return Cells > 0 ? static_cast<float>(Under) / static_cast<float>(Cells) : 0.f;
}

FVector ScreenAxisWorld(FVector2f Wind, float Lean)
{
	const float L = FMath::Clamp(FMath::IsFinite(Lean) ? Lean : 0.f, 0.f, ScreenMaxLean);
	const FVector2f W = Wind.IsNearlyZero() ? FVector2f(0.f, 1.f) : Wind.GetSafeNormal(); // as ScreenPuffs reads it
	return (FVector::UpVector + ContentionCoords::ToWorld(W).GetSafeNormal2D() * L).GetSafeNormal();
}

FVerdict Judge(const FSquadSmoke& Squad, uint32 Tick)
{
	FVerdict Out;
	if (Squad.Kind == EKind::None)
	{
		Out.Reason = ERefusal::NoSmokeLeft;
		return Out;
	}
	if (Squad.Kind != EKind::Mortar)
	{
		if (Squad.Charges == 0)
		{
			Out.Reason = ERefusal::NoSmokeLeft;
			return Out;
		}
		if (Tick < Squad.ReadyTick)
		{
			Out.Reason = ERefusal::Reloading;
			Out.ReloadTicks = Squad.ReadyTick - Tick;
			return Out;
		}
	}
	// Written so that a NaN distance is out of range.
	bool bInRange = false;
	switch (Squad.Kind)
	{
	case EKind::Grenade:
		bInRange = Squad.DistanceM <= Squad.ThrowRangeM;
		break;
	case EKind::Discharger:
		bInRange = Squad.DistanceM >= MinDischargerClickM;
		break;
	case EKind::Mortar:
		bInRange = Squad.DistanceM >= Squad.MinRangeM && Squad.DistanceM <= Squad.MaxRangeM;
		break;
	case EKind::None:
		break;
	}
	if (!bInRange)
	{
		Out.Reason = ERefusal::OutOfRange;
		return Out;
	}
	Out.bAccept = true;
	return Out;
}

FCursor Combine(TConstArrayView<FVerdict> Verdicts)
{
	FCursor Out;
	Out.bAny = !Verdicts.IsEmpty();
	if (!Out.bAny)
	{
		return Out;
	}
	for (const FVerdict& V : Verdicts)
	{
		if (V.bAccept)
		{
			Out.bAccept = true;
			return Out;
		}
	}
	constexpr ERefusal Order[] = {ERefusal::NoSmokeLeft, ERefusal::Reloading, ERefusal::OutOfRange};
	for (const ERefusal Reason : Order)
	{
		if (Verdicts.ContainsByPredicate([Reason](const FVerdict& V) { return V.Reason == Reason; })
			&& !Verdicts.ContainsByPredicate([Reason](const FVerdict& V) { return V.Reason != Reason; }))
		{
			Out.Reason = Reason; // applies to all of them
			break;
		}
	}
	if (Out.Reason == ERefusal::None)
	{
		for (const ERefusal Reason : Order) // mixed refusals: the first reason any squad has
		{
			if (Verdicts.ContainsByPredicate([Reason](const FVerdict& V) { return V.Reason == Reason; }))
			{
				Out.Reason = Reason;
				break;
			}
		}
	}
	if (Out.Reason == ERefusal::Reloading)
	{
		Out.ReloadTicks = MAX_uint32;
		for (const FVerdict& V : Verdicts)
		{
			if (V.Reason == ERefusal::Reloading)
			{
				Out.ReloadTicks = FMath::Min(Out.ReloadTicks, V.ReloadTicks);
			}
		}
	}
	return Out;
}

FString CursorText(const FCursor& Cursor)
{
	if (!Cursor.bAny)
	{
		return FString();
	}
	if (Cursor.bAccept)
	{
		return TEXT("SMOKE");
	}
	switch (Cursor.Reason)
	{
	case ERefusal::NoSmokeLeft:
		return TEXT("NO SMOKE LEFT");
	case ERefusal::Reloading:
	{
		const uint32 Seconds = (Cursor.ReloadTicks + simcore::kTicksPerSecond - 1) / simcore::kTicksPerSecond;
		return FString::Printf(TEXT("RELOADING %u s"), Seconds);
	}
	case ERefusal::OutOfRange:
		return TEXT("OUT OF RANGE");
	case ERefusal::None:
		break;
	}
	return FString();
}

EKind KindOf(const simcore::World& World, uint32 Squad)
{
	if (Squad >= World.squads().size())
	{
		return EKind::None;
	}
	const simcore::Squad& S = World.squads()[Squad];
	if (S.broken)
	{
		return EKind::None;
	}
	uint32 Weapon = 0;
	if (SmokeShellOf(World, S, Weapon))
	{
		return EKind::Mortar;
	}
	switch (S.smokeSource)
	{
	case simcore::SmokeSource::Grenade:
		return EKind::Grenade;
	case simcore::SmokeSource::Discharger:
		return EKind::Discharger;
	case simcore::SmokeSource::None:
	case simcore::SmokeSource::Shell:
		break;
	}
	return EKind::None;
}

float FullFootprintMetres(const simcore::World& World, const simcore::DataTables& Data, const simcore::SmokeCloudView& Cloud)
{
	simcore::Scalar RadiusM = 0;
	if ((Cloud.source == simcore::SmokeSource::Grenade || Cloud.source == simcore::SmokeSource::Discharger) && Data.combat)
	{
		RadiusM = Data.combat->smoke.source(Cloud.source).radiusM;
	}
	else if (Cloud.source == simcore::SmokeSource::Shell)
	{
		if (const simcore::SmokeShellRule* Shell = World.smokeShellRule(Cloud.weapon))
		{
			RadiusM = Shell->radiusM;
		}
	}
	else if (Cloud.source == simcore::SmokeSource::Dust && Data.combat && Cloud.weapon < Data.weapons.size())
	{
		// blast_dust.weapons rows name their weapon by id (weather.md 2.2).
		for (const simcore::BlastDustWeapon& W : Data.combat->blastDust.weapons)
		{
			if (W.weapon == Data.weapons[Cloud.weapon].id)
			{
				RadiusM = W.radiusM;
			}
		}
	}
	const int32 Cells = CellsOfRadius(RadiusM);
	// Never smaller than the cloud is now: a rule missing or read differently still covers what the sim covers.
	return FootprintRadiusMetres(static_cast<uint32>(FMath::Max(Cells, static_cast<int32>(Cloud.radius))));
}

FSquadSmoke SquadSmokeAt(const simcore::World& World, const simcore::DataTables& Data, uint32 Squad, simcore::Vec2 P)
{
	FSquadSmoke Out;
	Out.Kind = KindOf(World, Squad);
	if (Out.Kind == EKind::None)
	{
		return Out;
	}
	const simcore::Squad& S = World.squads()[Squad];
	Out.Charges = S.smokeCharges;
	Out.ReadyTick = static_cast<uint32>(S.smokeReadyTick);
	const uint32 Leader = LivingLeader(World, S);
	switch (Out.Kind)
	{
	case EKind::Grenade:
	{
		Out.DistanceM = TNumericLimits<float>::Max();
		for (const uint32 M : S.members)
		{
			if (World.soldierAlive(M))
			{
				Out.DistanceM = FMath::Min(Out.DistanceM, Distance(World.soldierPosition(M), P));
			}
		}
		if (Data.combat)
		{
			Out.ThrowRangeM = static_cast<float>(Data.combat->smoke.source(simcore::SmokeSource::Grenade).throwRangeM);
		}
		break;
	}
	case EKind::Discharger:
		Out.DistanceM = Leader == simcore::kNoSoldier ? 0.f : Distance(World.soldierPosition(Leader), P);
		break;
	case EKind::Mortar:
	{
		Out.DistanceM = Leader == simcore::kNoSoldier ? 0.f : Distance(World.soldierPosition(Leader), P);
		if (Leader != simcore::kNoSoldier)
		{
			const uint32 Weapon = World.soldierWeapon(Leader);
			if (const simcore::HeWeaponRule* He = World.heRule(Weapon))
			{
				Out.MinRangeM = static_cast<float>(He->minRangeM);
			}
			if (Weapon < Data.weapons.size())
			{
				Out.MaxRangeM = static_cast<float>(Data.weapons[Weapon].rangeM);
			}
		}
		break;
	}
	case EKind::None:
		break;
	}
	return Out;
}

bool ShowsButton(const simcore::World& World, TConstArrayView<uint32> Selection)
{
	for (const uint32 Q : Selection)
	{
		if (Q >= World.squads().size())
		{
			continue;
		}
		const simcore::Squad& S = World.squads()[Q];
		uint32 Weapon = 0;
		if ((S.smokeSource != simcore::SmokeSource::None && S.smokeCharges > 0) || SmokeShellOf(World, S, Weapon))
		{
			return true;
		}
	}
	return false;
}

bool MakeOrder(const simcore::World& World, uint32 Squad, simcore::Vec2 P, simcore::Command& Out)
{
	const EKind Kind = KindOf(World, Squad);
	if (Kind == EKind::None)
	{
		return false;
	}
	Out.squad = Squad;
	Out.target = P;
	if (Kind == EKind::Mortar)
	{
		Out.type = simcore::CommandType::FireMission;
		Out.shell = simcore::Shell::Smoke;
	}
	else
	{
		Out.type = simcore::CommandType::Smoke;
	}
	return true;
}

FString CardLabel(simcore::SmokeSource Source, uint32 Charges, bool bSmall)
{
	if (Source != simcore::SmokeSource::Grenade && Source != simcore::SmokeSource::Discharger)
	{
		return FString();
	}
	return bSmall ? FString::Printf(TEXT("S%u"), Charges) : FString::Printf(TEXT("Smoke %u"), Charges);
}

FString MissionLabel(bool bActive, simcore::Shell Shell, bool bRanging, uint32 RangedCount, uint32 AdjustRounds, uint32 RoundsLeft)
{
	if (!bActive || Shell != simcore::Shell::Smoke)
	{
		return FString();
	}
	if (bRanging && RangedCount < AdjustRounds)
	{
		return FString::Printf(TEXT("Ranging smoke %u/%u"), RangedCount, AdjustRounds);
	}
	return FString::Printf(TEXT("Firing smoke %u left"), RoundsLeft);
}

TArray<simcore::CellXY> DischargerCells(simcore::Vec2 From, simcore::Vec2 P, TConstArrayView<simcore::Vec2> OffsetsM, int32 MapCellsX,
	int32 MapCellsY)
{
	TArray<simcore::CellXY> Out;
	const float Length = Distance(From, P);
	if (!(Length >= MinDischargerClickM))
	{
		return Out;
	}
	const float Ux = (P.x - From.x) / Length;
	const float Uy = (P.y - From.y) / Length;
	const float Vx = -Uy;
	const float Vy = Ux;
	const float MaxX = static_cast<float>(MapCellsX) * CellM - CellM * 0.5f;
	const float MaxY = static_cast<float>(MapCellsY) * CellM - CellM * 0.5f;
	for (const simcore::Vec2& O : OffsetsM)
	{
		// Clamped into the map like an impact point, as simcore/src/indirect.cpp World::clampToMap does: x and y each in
		// [kCellSizeM / 2, size * kCellSizeM - kCellSizeM / 2].
		const float X = FMath::Clamp(From.x + O.x * Ux + O.y * Vx, CellM * 0.5f, FMath::Max(CellM * 0.5f, MaxX));
		const float Y = FMath::Clamp(From.y + O.x * Uy + O.y * Vy, CellM * 0.5f, FMath::Max(CellM * 0.5f, MaxY));
		Out.Add(simcore::cellOf(simcore::Vec2{X, Y}));
	}
	return Out;
}

TArray<FDisc> PreviewDiscs(const simcore::World& World, const simcore::DataTables& Data, TConstArrayView<uint32> Squads, simcore::Vec2 P)
{
	TArray<FDisc> Out;
	const simcore::GameplayGrid* Grid = World.grid();
	const int32 CellsX = Grid ? static_cast<int32>(Grid->width()) : 0;
	const int32 CellsY = Grid ? static_cast<int32>(Grid->height()) : 0;
	for (const uint32 Q : Squads)
	{
		const EKind Kind = KindOf(World, Q);
		if (Kind == EKind::None || !Data.combat)
		{
			continue;
		}
		const simcore::Squad& S = World.squads()[Q];
		const uint32 Leader = LivingLeader(World, S);
		if (Kind == EKind::Grenade)
		{
			const simcore::SmokeSourceRule& R = Data.combat->smoke.source(simcore::SmokeSource::Grenade);
			simcore::CellXY C = simcore::cellOf(P);
			C = Grid ? ClampCell(C, CellsX, CellsY) : C;
			Out.Add({CentreOf(C), FootprintRadiusMetres(static_cast<uint32>(CellsOfRadius(R.radiusM))), 0.f});
		}
		else if (Kind == EKind::Discharger && Leader != simcore::kNoSoldier && Grid)
		{
			const simcore::SmokeSourceRule& R = Data.combat->smoke.source(simcore::SmokeSource::Discharger);
			const float Radius = FootprintRadiusMetres(static_cast<uint32>(CellsOfRadius(R.radiusM)));
			for (const simcore::CellXY C : DischargerCells(World.soldierPosition(Leader), P,
				 TConstArrayView<simcore::Vec2>(R.offsetsM.data(), static_cast<int32>(R.offsetsM.size())), CellsX, CellsY))
			{
				Out.Add({CentreOf(C), Radius, 0.f});
			}
		}
		else if (Kind == EKind::Mortar && Leader != simcore::kNoSoldier)
		{
			uint32 Weapon = 0;
			const simcore::SmokeShellRule* Shell = SmokeShellOf(World, S, Weapon);
			if (!Shell)
			{
				continue;
			}
			simcore::CellXY C = simcore::cellOf(P);
			C = Grid ? ClampCell(C, CellsX, CellsY) : C;
			// The scatter the next round would use: the running mission's (missionSpread), else the first round's.
			float Spread = static_cast<float>(World.missionSpread(Q));
			if (!(Spread > 0.f))
			{
				const simcore::HeWeaponRule* He = World.heRule(Weapon);
				Spread = He ? static_cast<float>(He->spreadFirstM) : 0.f;
			}
			Out.Add({CentreOf(C), FootprintRadiusMetres(static_cast<uint32>(CellsOfRadius(Shell->radiusM))), Spread});
		}
	}
	return Out;
}

FCursor CursorFor(const simcore::World& World, const simcore::DataTables& Data, TConstArrayView<uint32> Squads, simcore::Vec2 P)
{
	TArray<FVerdict> Verdicts;
	for (const uint32 Q : Squads)
	{
		if (KindOf(World, Q) != EKind::None)
		{
			Verdicts.Add(Judge(SquadSmokeAt(World, Data, Q, P), static_cast<uint32>(World.tick())));
		}
	}
	return Combine(Verdicts);
}
} // namespace ContentionSmoke
