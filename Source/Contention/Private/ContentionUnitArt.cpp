#include "ContentionUnitArt.h"
#include "simcore/data.h"

#include "ContentionCoords.h"

namespace
{
const TCHAR* const Root = TEXT("/Game/Units");

FString ObjectPath(const FString& Folder, const FString& Name)
{
	return FString::Printf(TEXT("%s/%s.%s"), *Folder, *Name, *Name);
}
} // namespace

FString ContentionUnitArt::AssetId(const FString& Id)
{
	FString Out;
	Out.Reserve(Id.Len());
	for (const TCHAR C : Id)
	{
		const TCHAR L = FChar::ToLower(C);
		if ((L >= TEXT('a') && L <= TEXT('z')) || (L >= TEXT('0') && L <= TEXT('9')) || L == TEXT('_'))
		{
			Out.AppendChar(L);
		}
	}
	return Out;
}

FString ContentionUnitArt::SoldierMeshPath(const FString& Faction, int32 Variant)
{
	const FString F = AssetId(Faction);
	if (F.IsEmpty() || Variant < 0)
	{
		return FString();
	}
	return ObjectPath(FString::Printf(TEXT("%s/Soldiers"), Root), FString::Printf(TEXT("SK_Soldier_%s_%d"), *F, Variant));
}

FString ContentionUnitArt::SoldierAnimPath(const FString& Faction, int32 Variant, const FString& Anim)
{
	const FString F = AssetId(Faction);
	bool bAnim = !Anim.IsEmpty();
	for (const TCHAR C : Anim)
	{
		bAnim &= FChar::IsAlnum(C) && C < 128; // the names setup_units.py gives: Idle, Walk, Death0..
	}
	if (F.IsEmpty() || Variant < 0 || !bAnim)
	{
		return FString();
	}
	return ObjectPath(FString::Printf(TEXT("%s/Soldiers/Anims_%s_%d"), Root, *F, Variant), TEXT("A_") + Anim);
}

FString ContentionUnitArt::RiflePath(const FString& Faction)
{
	const FString F = AssetId(Faction);
	return F.IsEmpty() ? FString() : ObjectPath(FString::Printf(TEXT("%s/Weapons"), Root), TEXT("SM_Rifle_") + F);
}

FString ContentionUnitArt::LmgPath(const FString& Faction)
{
	const FString F = AssetId(Faction);
	return F.IsEmpty() ? FString() : ObjectPath(FString::Printf(TEXT("%s/Weapons"), Root), TEXT("SM_Lmg_") + F);
}

ContentionUnitArt::ESoldierRole ContentionUnitArt::ChooseSoldierRole(bool bSquadLeader, bool bMachineGun, bool bLauncher)
{
	if (bSquadLeader)
	{
		return ESoldierRole::Leader;
	}
	if (bLauncher)
	{
		return ESoldierRole::AntiArmour;
	}
	return bMachineGun ? ESoldierRole::Gunner : ESoldierRole::Rifleman;
}

bool ContentionUnitArt::SoldierHoldsLmg(ESoldierRole Role)
{
	return Role == ESoldierRole::Gunner;
}

FString ContentionUnitArt::VehiclePartPath(const FString& UnitId, const TCHAR* Part)
{
	const FString U = AssetId(UnitId);
	return U.IsEmpty() ? FString()
					   : ObjectPath(FString::Printf(TEXT("%s/Vehicles"), Root), FString::Printf(TEXT("SM_%s_%s"), *U, Part));
}

ContentionUnitArt::EVehicleLook ContentionUnitArt::VehicleLook(bool bDead, bool bImmobilised)
{
	return bDead ? EVehicleLook::Wreck : bImmobilised ? EVehicleLook::Immobilised : EVehicleLook::Sound;
}

const TCHAR* ContentionUnitArt::VehicleLookPart(EVehicleLook Look, bool bTurret)
{
	switch (Look)
	{
	case EVehicleLook::Immobilised: return bTurret ? TEXT("Turret_Damaged") : TEXT("Hull_Damaged");
	case EVehicleLook::Wreck: return bTurret ? nullptr : TEXT("Hull_Wreck");
	default: return bTurret ? TEXT("Turret") : TEXT("Hull");
	}
}

int32 ContentionUnitArt::TrackOffSide(int32 ContactSide, FVector2f HeadingSim, TOptional<FVector2f> ToShooterSim)
{
	if (ContactSide != 0)
	{
		return ContactSide > 0 ? 1 : -1;
	}
	if (!ToShooterSim || HeadingSim.IsNearlyZero() || ToShooterSim->IsNearlyZero())
	{
		return 0;
	}
	// The sim's frame is right-handed (x east, y north): a positive cross product is counter-clockwise from the heading, the left.
	const FVector2f H = HeadingSim.GetSafeNormal();
	const FVector2f D = ToShooterSim->GetSafeNormal();
	const float Cross = H.X * D.Y - H.Y * D.X;
	constexpr float DeadAhead = 0.01f; // sin of about half a degree either side of the centre line
	return Cross > DeadAhead ? 1 : Cross < -DeadAhead ? -1 : 0;
}

bool ContentionUnitArt::MirrorDamagedHull(int32 Side)
{
	return Side != 0 && (Side > 0) != (DamagedModelTrackSide > 0);
}

float ContentionUnitArt::TurretYaw(float Current, float HullYaw, TOptional<float> TargetYaw, float MaxDegrees)
{
	return FMath::FixedTurn(Current, TargetYaw.Get(HullYaw), FMath::Max(0.f, MaxDegrees));
}

float ContentionUnitArt::GunPitchToward(float Rise, float Range)
{
	if (Range <= 0.f)
	{
		return 0.f;
	}
	return FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(Rise, Range)), MinGunPitch, MaxGunPitch);
}

float ContentionUnitArt::GunPitch(float Current, TOptional<float> Target, float MaxDegrees)
{
	const float Want = FMath::Clamp(Target.Get(0.f), MinGunPitch, MaxGunPitch);
	const float Step = FMath::Max(0.f, MaxDegrees);
	return Current + FMath::Clamp(Want - Current, -Step, Step);
}

namespace
{
// A small integer hash of a seed and a salt to 0..1 (not FRandomStream: presentation should not share any random sequence).
// Each cosmetic pick of a wreck uses its own salts, so its pose, throw and scorch do not move together.
float SeedUnit(uint32 Seed, uint32 Salt)
{
	uint32 H = Seed * 0x9E3779B1u + Salt * 0x85EBCA77u;
	H ^= H >> 15;
	H *= 0x2C1B3C6Du;
	H ^= H >> 12;
	return static_cast<float>(H & 0xFFFF) / 65535.f;
}
} // namespace

ContentionUnitArt::FWreckPose ContentionUnitArt::WreckPose(uint32 Seed)
{
	// Four 0..1 values from the seed (SeedUnit).
	auto Unit = [Seed](uint32 Salt) { return SeedUnit(Seed, Salt); };
	FWreckPose P;
	P.Pitch = FMath::Lerp(-4.f, 7.f, Unit(1));
	P.Roll = FMath::Lerp(-9.f, 9.f, Unit(2));
	P.Yaw = FMath::Lerp(-35.f, 35.f, Unit(3));
	P.LiftCm = FMath::Lerp(4.f, 22.f, Unit(4));
	P.GunPitch = FMath::Lerp(MinGunPitch, -4.f, Unit(5));
	return P;
}

FString ContentionUnitArt::WreckKitPath(const FString& UnitId, EWreckPiece Piece)
{
	const FString U = AssetId(UnitId);
	const TCHAR* Suffix = Piece == EWreckPiece::TurretOff ? TEXT("turret_off") : Piece == EWreckPiece::Detached ? TEXT("detached") : TEXT("burnt");
	return U.IsEmpty() ? FString() : ObjectPath(TEXT("/Game/Bench/Court/Combat/Vehicles"), FString::Printf(TEXT("SM_%s_%s"), *U, Suffix));
}

FName ContentionUnitArt::WreckHatchSocket(int32 Index)
{
	return FName(*FString::Printf(TEXT("Hatch_%d"), Index));
}

TOptional<FVector> ContentionUnitArt::WreckTurretMount(const FString& UnitId)
{
	struct FMount
	{
		const TCHAR* Unit;
		FVector At;
	};
	static const FMount Mounts[] = {
#include "ContentionWreckMounts.inl"
	};
	const FString U = AssetId(UnitId);
	for (const FMount& M : Mounts)
	{
		if (U == M.Unit)
		{
			return M.At;
		}
	}
	return {};
}

TOptional<ContentionUnitArt::EWreckPiece> ContentionUnitArt::WreckBody(bool bBrewedUp, bool bHasBurnt, bool bHasTurretOff, bool bHasDetached)
{
	if (bBrewedUp && bHasTurretOff && bHasDetached)
	{
		return EWreckPiece::TurretOff;
	}
	return bHasBurnt ? TOptional<EWreckPiece>(EWreckPiece::Burnt) : TOptional<EWreckPiece>();
}

FString ContentionUnitArt::Wreck13Path(const FString& UnitId, EWreck13Part Part)
{
	static const TCHAR* const Suffix[] = {TEXT("burnt"), TEXT("seated"), TEXT("disabled"), TEXT("disabled_seated"),
		TEXT("turret_off"), TEXT("detached")};
	static_assert(UE_ARRAY_COUNT(Suffix) == static_cast<int32>(EWreck13Part::Count), "a suffix per part");
	const FString U = AssetId(UnitId);
	const int32 P = static_cast<int32>(Part);
	return U.IsEmpty() || P < 0 || P >= UE_ARRAY_COUNT(Suffix)
		? FString()
		: ObjectPath(TEXT("/Game/Units/Vehicles/Combat/Wreck13"), FString::Printf(TEXT("SM_%s_%s"), *U, Suffix[P]));
}

ContentionUnitArt::EWreck13Part ContentionUnitArt::Wreck13Body(EWreck13Pair Pair)
{
	return Pair == EWreck13Pair::Thrown ? EWreck13Part::TurretOff
		: Pair == EWreck13Pair::Disabled ? EWreck13Part::Disabled
										 : EWreck13Part::Burnt;
}

ContentionUnitArt::EWreck13Part ContentionUnitArt::Wreck13Top(EWreck13Pair Pair)
{
	return Pair == EWreck13Pair::Thrown ? EWreck13Part::Detached
		: Pair == EWreck13Pair::Disabled ? EWreck13Part::DisabledSeated
										 : EWreck13Part::Seated;
}

ContentionUnitArt::EWreckSet ContentionUnitArt::ChooseWreck(bool bBrewedUp, bool bImmobilised, uint8 Pairs13, TOptional<EWreckPiece> KitBody)
{
	auto Has = [Pairs13](EWreck13Pair P) { return (Pairs13 & Wreck13Bit(P)) != 0; };
	if (bBrewedUp && Has(EWreck13Pair::Thrown))
	{
		return EWreckSet::Thrown13;
	}
	if (bBrewedUp && KitBody.IsSet() && *KitBody == EWreckPiece::TurretOff)
	{
		return EWreckSet::KitThrown;
	}
	// No set can throw the turret (or a knock-out): a burnt body, the slumped one if the sim immobilised it first.
	if (!bBrewedUp && bImmobilised && Has(EWreck13Pair::Disabled))
	{
		return EWreckSet::Disabled13;
	}
	if (Has(EWreck13Pair::Burnt))
	{
		return EWreckSet::Burnt13;
	}
	return KitBody.IsSet() ? EWreckSet::KitBurnt : EWreckSet::Hull;
}

TOptional<ContentionUnitArt::EWreck13Pair> ContentionUnitArt::Wreck13PairOf(EWreckSet Set)
{
	switch (Set)
	{
	case EWreckSet::Burnt13: return EWreck13Pair::Burnt;
	case EWreckSet::Disabled13: return EWreck13Pair::Disabled;
	case EWreckSet::Thrown13: return EWreck13Pair::Thrown;
	default: return {};
	}
}

FQuat ContentionUnitArt::Wreck13TopRotation(float RelYawDeg)
{
	// FQuat A * B turns by B first.
	return FRotator(0.f, RelYawDeg, 0.f).Quaternion() * FRotator(0.f, WreckKitYawDeg, 0.f).Quaternion();
}

FVector ContentionUnitArt::Wreck13ThrowStart(const FVector& BodySocketHullCm, const FVector& DetachedSocketKitCm, const FQuat& Start)
{
	return BodySocketHullCm - Start.RotateVector(DetachedSocketKitCm);
}

ContentionUnitArt::FTurretThrow ContentionUnitArt::TurretThrow(uint32 Seed)
{
	// SeedUnit, with other salts than WreckPose.
	auto Unit = [Seed](uint32 Salt) { return SeedUnit(Seed, Salt); };
	FTurretThrow T;
	// Up 9-15 m/s (a 4-11 m high arc), out 1.5-5.5 m/s any way: it lands 4-17 m off, 2-3 s later.
	const float Heading = FMath::DegreesToRadians(360.f * Unit(11));
	const float Out = FMath::Lerp(150.f, 550.f, Unit(12));
	T.VelocityCmps = FVector(FMath::Cos(Heading) * Out, FMath::Sin(Heading) * Out, FMath::Lerp(900.f, 1500.f, Unit(13)));
	// It comes down on its side or its roof a quarter of the time, else roughly right way up.
	const bool bOver = Unit(14) < 0.25f;
	T.Rest = FRotator(FMath::Lerp(-12.f, 12.f, Unit(15)), FMath::Lerp(-180.f, 180.f, Unit(16)),
		(bOver ? 180.f : 0.f) + FMath::Lerp(-12.f, 12.f, Unit(17)));
	T.Turns = FMath::Clamp(static_cast<int32>(Unit(18) * 5.f), 0, 4) - 2; // -2..2
	return T;
}

float ContentionUnitArt::TurretFlightS(float UpCmps, float DropCm)
{
	// z(t) = Up t - g t^2 / 2 = -Drop: the later root.
	const float Drop = FMath::Max(0.f, DropCm);
	return (UpCmps + FMath::Sqrt(FMath::Max(0.f, UpCmps * UpCmps + 2.f * GravityCmps2 * Drop))) / GravityCmps2;
}

ContentionUnitArt::FThrownPose ContentionUnitArt::ThrownTurretPose(const FTurretThrow& Throw, float AgeS, float DropCm)
{
	FThrownPose P;
	if (!(AgeS > 0.f)) // NaN too: on the mount
	{
		return P;
	}
	const float Flight = TurretFlightS(Throw.VelocityCmps.Z, DropCm);
	const float T = FMath::Min(AgeS, Flight);
	P.bLanded = AgeS >= Flight;
	P.OffsetCm = FVector(Throw.VelocityCmps.X * T, Throw.VelocityCmps.Y * T,
		P.bLanded ? -FMath::Max(0.f, DropCm) : Throw.VelocityCmps.Z * T - 0.5f * GravityCmps2 * T * T);
	// Spins evenly from the mount's rotation to the resting one, which it reaches as it lands (no snap).
	const float F = Flight > 0.f ? T / Flight : 1.f;
	P.Rotation = FRotator(Throw.Rest.Pitch * F, (Throw.Rest.Yaw + 360.f * Throw.Turns) * F, Throw.Rest.Roll * F);
	return P;
}

ContentionUnitArt::FWreckScorch ContentionUnitArt::WreckScorch(const FVector& BodyOriginKitCm, const FVector& BodyExtentKitCm, uint32 Seed)
{
	auto Unit = [Seed](uint32 Salt) { return SeedUnit(Seed, Salt); };
	auto Half = [](double Cm) { return FMath::IsFinite(Cm) && Cm > 0.0 ? static_cast<float>(Cm) : 0.f; };
	// The kit faces +Y: its Y extent is the body's half length on the hull, its X extent the half width (KitToHull).
	const FVector Centre = KitToHull(BodyOriginKitCm);
	FWreckScorch S;
	S.CentreCm = FMath::IsFinite(Centre.X) && FMath::IsFinite(Centre.Y) ? FVector2D(Centre.X, Centre.Y) : FVector2D::ZeroVector;
	// The burn reaches the margin past the body, a little more or less each time; the decal is larger than the burn by the
	// texture's clear border.
	const float Scale = FMath::Lerp(0.9f, 1.15f, Unit(21));
	S.HalfLongCm = (Half(BodyExtentKitCm.Y) + WreckScorchMarginCm) * Scale / WreckScorchCoverLong;
	S.HalfWideCm = (Half(BodyExtentKitCm.X) + WreckScorchMarginCm) * Scale / WreckScorchCoverWide;
	// Along the hull, give or take 12 degrees, the texture's head at the nose or the tail.
	S.YawDeg = FMath::Lerp(-12.f, 12.f, Unit(22)) + (Unit(23) < 0.5f ? 0.f : 180.f);
	return S;
}

ContentionUnitArt::FWreckScorchDecal ContentionUnitArt::WreckScorchDecal(const FWreckScorch& Scorch)
{
	FWreckScorchDecal D;
	D.Size = FVector((WreckScorchDepthBelowCm + WreckScorchDepthAboveCm) * 0.5f, Scorch.HalfLongCm, Scorch.HalfWideCm);
	D.Rotation = FRotator(-90.f, Scorch.YawDeg + 90.f, 0.f);
	D.Location = FVector(Scorch.CentreCm.X, Scorch.CentreCm.Y, (WreckScorchDepthAboveCm - WreckScorchDepthBelowCm) * 0.5f);
	return D;
}

namespace
{
using ContentionUnitArt::ESoldierAnim;

// The speed each moving clip was made for (its feet stay planted at this speed): the template walk and jog measured from
// their root motion by tools/unreal/soldier_anims.py (2.98 and 6.09 m/s); the crawl by eye.
constexpr float WalkClipMps = 2.98f;
constexpr float RunClipMps = 6.09f;
constexpr float CrawlClipMps = 0.3f;
// The crouch-walk keeps the walk's step timing on a stride 0.6 as long (soldier_anims.py CROUCH_STRIDE).
constexpr float CrouchClipMps = WalkClipMps * 0.6f;

// 0 standing, 1 kneeling, 2 on the ground.
int32 StanceOf(ESoldierAnim A)
{
	switch (A)
	{
	case ESoldierAnim::Kneel:
	case ESoldierAnim::KneelFire:
	case ESoldierAnim::KneelHit: return 1;
	case ESoldierAnim::Prone:
	case ESoldierAnim::ProneFire:
	case ESoldierAnim::ProneHit:
	case ESoldierAnim::Crawl:
	case ESoldierAnim::Dive: return 2; // drawn low at once: he is going down
	default: return 0;
	}
}
} // namespace

const TCHAR* ContentionUnitArt::SoldierAnimName(ESoldierAnim Anim)
{
	switch (Anim)
	{
	case ESoldierAnim::Idle: return TEXT("Idle");
	case ESoldierAnim::Walk: return TEXT("Walk");
	case ESoldierAnim::Run: return TEXT("Run");
	case ESoldierAnim::Fire: return TEXT("Fire");
	case ESoldierAnim::Hit: return TEXT("Hit");
	case ESoldierAnim::Kneel: return TEXT("Kneel");
	case ESoldierAnim::KneelFire: return TEXT("KneelFire");
	case ESoldierAnim::KneelHit: return TEXT("KneelHit");
	case ESoldierAnim::Prone: return TEXT("Prone");
	case ESoldierAnim::ProneFire: return TEXT("ProneFire");
	case ESoldierAnim::ProneHit: return TEXT("ProneHit");
	case ESoldierAnim::Crawl: return TEXT("Crawl");
	case ESoldierAnim::PushThrough: return TEXT("PushThrough");
	case ESoldierAnim::CrouchWalk: return TEXT("CrouchWalk");
	case ESoldierAnim::Dive: return TEXT("Dive");
	case ESoldierAnim::TurnLeft: return TEXT("TurnLeft");
	case ESoldierAnim::TurnRight: return TEXT("TurnRight");
	default: return TEXT("");
	}
}

ESoldierAnim ContentionUnitArt::SoldierAnimFallback(ESoldierAnim Anim)
{
	switch (Anim)
	{
	case ESoldierAnim::PushThrough: return ESoldierAnim::CrouchWalk;
	case ESoldierAnim::Run:
	case ESoldierAnim::CrouchWalk: return ESoldierAnim::Walk;
	case ESoldierAnim::Dive: return ESoldierAnim::Prone; // no drop: the long blend down, as before #818
	case ESoldierAnim::KneelFire:
	case ESoldierAnim::KneelHit:
	case ESoldierAnim::Prone: return ESoldierAnim::Kneel;
	case ESoldierAnim::ProneFire:
	case ESoldierAnim::ProneHit:
	case ESoldierAnim::Crawl: return ESoldierAnim::Prone;
	default: return ESoldierAnim::Idle; // Fire, Hit, Kneel, turns; Idle and Walk have no fallback (every skeleton has them)
	}
}

ESoldierAnim ContentionUnitArt::ChooseSoldierAnim(const FSoldierAnimInput& In)
{
	const bool bMoving = In.SpeedMps > MovingMps;
	if (In.Was == ESoldierAnim::Dive && !In.bWasDone)
	{
		return ESoldierAnim::Dive; // a drop under way ends on the ground, whatever changed meanwhile
	}
	const bool bStanding = In.Was != ESoldierAnim::Count && StanceOf(In.Was) == 0;
	if (In.bWounded)
	{
		// drills.md 10: no ragdoll for the wounded; he goes down, then lies, crawling while he moves on his own.
		if (bStanding)
		{
			return ESoldierAnim::Dive;
		}
		return In.SpeedMps > WoundedMovingMps && !In.bHauled ? ESoldierAnim::Crawl : ESoldierAnim::Prone;
	}
	if (bMoving && In.bPushThrough && !In.bPinned && !In.bHauling && !In.bReacting)
	{
		return ESoldierAnim::PushThrough;
	}
	if (In.bHauling && bMoving)
	{
		return ESoldierAnim::CrouchWalk; // walking backwards, bent low, the wounded man in tow
	}
	if (In.bRushing && bMoving)
	{
		return ESoldierAnim::Run; // a rush runs, even where the squad's pace is normal (drills.md 4)
	}
	if (bMoving && In.bWalkingToCover && (In.bPinned || In.bSuppressed || In.bReacting))
	{
		return ESoldierAnim::Run; // the scramble to cover under fire (#824); on arrival the dive drops him
	}
	if ((In.bReacting || In.bBlastDown) && !bMoving)
	{
		// A blast near him (#1345) puts him down the same way. ContactReact (drills.md 3, 10): every man not running to cover goes to ground at once and fires from there.
		if (bStanding)
		{
			return ESoldierAnim::Dive;
		}
		return In.bHit ? ESoldierAnim::ProneHit : In.bFiring ? ESoldierAnim::ProneFire : ESoldierAnim::Prone;
	}
	if (In.bPinned)
	{
		if (In.Was != ESoldierAnim::Count && StanceOf(In.Was) == 0)
		{
			return ESoldierAnim::Dive; // pinned on his feet: he drops (#818)
		}
		if (bMoving)
		{
			return ESoldierAnim::Crawl;
		}
		return In.bHit ? ESoldierAnim::ProneHit : In.bFiring ? ESoldierAnim::ProneFire : ESoldierAnim::Prone;
	}
	if (bMoving)
	{
		if (In.Pace == ESoldierPace::Fast)
		{
			return ESoldierAnim::Run;
		}
		if (In.Pace == ESoldierPace::Careful || In.bSuppressed)
		{
			return ESoldierAnim::CrouchWalk;
		}
		return In.SpeedMps > RunMps ? ESoldierAnim::Run : ESoldierAnim::Walk;
	}
	const bool bLiesDown = !In.bKeepsKneeling && In.CoverRank >= 1 && In.bSuppressed;
	if (bLiesDown)
	{
		// Suppressed behind any cover he lies flat against it (#908). Not suppressed he kneels over it (#1006): a man lying
		// behind a waist-high wall cannot see or fire over it. The sim's cover record (CoverClass light / heavy / hidden) has
		// no height, so "low cover only a prone man uses" (kerb, ditch, rubble lip) cannot be told apart: he kneels there
		// too. The squad leader and a machine gunner stay kneeling to direct and to fire.
		if (bStanding)
		{
			return ESoldierAnim::Dive;
		}
		return In.bHit ? ESoldierAnim::ProneHit : In.bFiring ? ESoldierAnim::ProneFire : ESoldierAnim::Prone;
	}
	if (In.SetUp != ECrewSetUp::None && !In.bWalkingToCover)
	{
		// A crew weapon going into action (arcs.md 5.2, #1030): from the halt the team goes down at once (no standing moment),
		// so the set-up reads as something happening. In the open the gunner lies behind his gun, which rests on its bipod;
		// behind cover he kneels over it like any gunner (#1006). Packing up, he is back on one knee, ready to move off. A man
		// the halt sends on to a cover cell (formations.md 11) goes down only when he gets there: dropping first would have
		// him dive, stand up and walk, and dive again.
		if (In.bCrewGunner && In.SetUp != ECrewSetUp::Packing && In.CoverRank == 0)
		{
			if (bStanding)
			{
				return ESoldierAnim::Dive;
			}
			return In.bHit ? ESoldierAnim::ProneHit : In.bFiring ? ESoldierAnim::ProneFire : ESoldierAnim::Prone;
		}
		return In.bHit ? ESoldierAnim::KneelHit : In.bFiring ? ESoldierAnim::KneelFire : ESoldierAnim::Kneel;
	}
	if (In.StillSeconds < KneelAfterSeconds && !In.bSuppressed && !In.bBoundDown && In.CoverRank == 0)
	{
		if (In.bHit || In.bFiring)
		{
			return In.bHit ? ESoldierAnim::Hit : ESoldierAnim::Fire;
		}
		if (FMath::Abs(In.TurnDegPerSec) > TurnInPlaceDegPerSec)
		{
			return In.TurnDegPerSec > 0.f ? ESoldierAnim::TurnRight : ESoldierAnim::TurnLeft;
		}
		return ESoldierAnim::Idle;
	}
	return In.bHit ? ESoldierAnim::KneelHit : In.bFiring ? ESoldierAnim::KneelFire : ESoldierAnim::Kneel;
}

bool ContentionUnitArt::IsHauling(FVector2f Dragger, FVector2f Wounded)
{
	return FVector2f::DistSquared(Dragger, Wounded) <= HaulTogetherMetres * HaulTogetherMetres;
}

FVector2f ContentionUnitArt::HaulOffset(FVector2f Step, FVector2f Previous)
{
	return Step.SizeSquared() > 1e-6f ? -Step.GetSafeNormal() * HaulBehindMetres : Previous;
}

ContentionUnitArt::FBailPose ContentionUnitArt::BailOutPose(float ElapsedS, const FVector& Hatch, const FVector& Edge,
	const FVector& Land)
{
	FBailPose Out;
	if (FMath::IsNaN(ElapsedS))
	{
		return Out; // Done
	}
	if (ElapsedS < 0.f)
	{
		Out.Phase = EBailPhase::Inside;
		Out.At = Hatch - FVector(0.f, 0.f, BailBelowHatchCm);
		Out.Catch = 0.f;
		return Out;
	}
	float T = ElapsedS;
	if (T < BailClimbSeconds)
	{
		Out.Phase = EBailPhase::Climb;
		Out.At = Hatch - FVector(0.f, 0.f, BailBelowHatchCm * (1.f - FMath::SmoothStep(0.f, 1.f, T / BailClimbSeconds)));
		Out.Catch = 0.f;
		return Out;
	}
	T -= BailClimbSeconds;
	if (T < BailCrossSeconds)
	{
		Out.Phase = EBailPhase::Cross;
		Out.At = FMath::Lerp(Hatch, Edge, T / BailCrossSeconds);
		Out.Catch = 0.f;
		return Out;
	}
	T -= BailCrossSeconds;
	if (T < BailDropSeconds)
	{
		// Off the edge: across at a steady pace, down under gravity (slow at first, fast at the end), a little hop over the line.
		const float U = T / BailDropSeconds;
		Out.Phase = EBailPhase::Drop;
		Out.At = FMath::Lerp(Edge, Land, U);
		Out.At.Z = Edge.Z + (Land.Z - Edge.Z) * U * U + 4.f * BailHopCm * U * (1.f - U);
		Out.Catch = 0.f;
		return Out;
	}
	T -= BailDropSeconds;
	if (T < BailCatchSeconds)
	{
		Out.Phase = EBailPhase::Catch;
		Out.At = Land;
		Out.Catch = FMath::SmoothStep(0.f, 1.f, T / BailCatchSeconds);
		return Out;
	}
	Out.At = Land;
	return Out; // Done
}

void ContentionUnitArt::BailEdgeLocal(const FBox& Hull, const FVector& HatchLocal, FVector& OutEdge, FVector& OutLand, int32 Round)
{
	// The nearer side; a hatch on the centre line goes out to the left (-Y), the commander's usual side.
	const double SideY = HatchLocal.Y > 0.0 ? Hull.Max.Y : Hull.Min.Y;
	const double Out = HatchLocal.Y > 0.0 ? BailOutsideCm : -BailOutsideCm;
	// Round 0, 1, 2, 3, 4... steps 0, +1, -1, +2, -2... spreads along the hull.
	const int32 R = FMath::Max(0, Round);
	const double Step = static_cast<double>((R + 1) / 2) * (R % 2 == 1 ? 1.0 : -1.0);
	const double X = Hull.IsValid ? FMath::Clamp(HatchLocal.X + Step * BailSpreadCm, Hull.Min.X, Hull.Max.X) : HatchLocal.X;
	OutEdge = FVector(X, SideY, HatchLocal.Z);
	OutLand = FVector(X, SideY + Out, Hull.Min.Z);
}

float ContentionUnitArt::SoldierWantYaw(float CurrentYaw, TOptional<float> TargetYaw, bool bMoving, FVector2f Step,
	FVector2f Pos, TOptional<FVector2f> Threat)
{
	if (TargetYaw.IsSet())
	{
		return *TargetYaw;
	}
	if (bMoving)
	{
		return ContentionCoords::YawOf(Step.X, Step.Y);
	}
	if (Threat.IsSet())
	{
		const FVector2f To = *Threat - Pos;
		if (To.SizeSquared() > 0.01f)
		{
			return ContentionCoords::YawOf(To.X, To.Y);
		}
	}
	return CurrentYaw;
}

namespace
{
constexpr float TurnRateSlack = 1.01f; // float rounding: a turn at exactly the drawn rate still counts
} // namespace

float ContentionUnitArt::SoldierTurnDegPerSec(float YawBefore, float YawNow, float DeltaSeconds, float MaxDegPerSec)
{
	const float Turned = FMath::FindDeltaAngleDegrees(YawBefore, YawNow);
	if (DeltaSeconds <= 0.f || FMath::Abs(Turned) > MaxDegPerSec * DeltaSeconds * TurnRateSlack)
	{
		return 0.f;
	}
	return Turned / DeltaSeconds;
}

ContentionUnitArt::FCrossing ContentionUnitArt::CrossingAt(const simcore::GameplayGrid& Grid,
	const FVector2f& Point, const FVector2f& Step, const simcore::DataTables* Data)
{
	constexpr float Size = simcore::kCellSizeM;
	const int32 X = FMath::FloorToInt(Point.X / Size);
	const int32 Y = FMath::FloorToInt(Point.Y / Size);
	// A damaged feature has a data-assigned slot. Only line rows qualify. A burnt
	// vehicle, for example, must never trigger the vault just because it has a height.
	const auto At = [&Grid, Data](int32 I, int32 J, float* Height = nullptr) {
		using namespace simcore;
		const Feature Value = Grid.inBounds(I, J) ? Grid.featureAt(I, J) : Feature::None;
		if (static_cast<size_t>(Value) < kFeatureCount || !Data || !Data->combat) return Value;
		for (const auto Class : {DestructionClass::Hedge, DestructionClass::Wall, DestructionClass::Fence})
		{
			for (const DestructionState& State : Data->combat->destruction.cls(Class).states)
			{
				if (State.slot < 0 || destructionFeature(State.slot) != Value || !State.row || State.gone) continue;
				if (Height) *Height = State.row->heightM;
				if (Class == DestructionClass::Hedge) return Feature::Hedge;
				return Class == DestructionClass::Wall ? Feature::Wall : Feature::Fence;
			}
		}
		return Feature::None;
	};
	float Height = -1.f;
	const simcore::Feature F = At(X, Y, &Height);
	if ((F != simcore::Feature::Hedge && F != simcore::Feature::Wall && F != simcore::Feature::Fence)
		|| Step.IsNearlyZero())
	{
		return {};
	}
	// A run along X is crossed along Y. At a pier or isolated panel the step selects the axis.
	const bool bRow = At(X - 1, Y) == F || At(X + 1, Y) == F;
	const bool bColumn = At(X, Y - 1) == F || At(X, Y + 1) == F;
	const bool bAcrossY = bRow == bColumn ? FMath::Abs(Step.Y) >= FMath::Abs(Step.X) : bRow;
	const float Across = bAcrossY ? Step.Y : Step.X;
	if (FMath::Abs(Across) < 0.35f * Step.Size())
	{
		return {};
	}
	const float Full = Data ? Data->featureHeightM[static_cast<size_t>(simcore::Feature::Wall)] : 0.f;
	if (F == simcore::Feature::Hedge && (Height < 0.f || Height > Full))
	{
		return {true, -1.f};
	}
	// The phase follows distance normal to the obstacle. A diagonal step close to the end of
	// a wall therefore reaches the same apex as a perpendicular step through its centre.
	const float Fraction = bAcrossY ? Point.Y / Size - Y : Point.X / Size - X;
	const float Scale = Height >= 0.f && Full > 0.f ? FMath::Clamp(Height / Full, 0.f, 1.f) : 1.f;
	return {false, Across > 0.f ? Fraction : 1.f - Fraction, Scale};
}

ContentionUnitArt::FWallPose ContentionUnitArt::WallPose(float Phase, float OffsetCm, float HeightCm, uint32 Soldier)
{
	if (Phase < 0.f || Phase > 1.f || HeightCm <= 0.f) return {};
	const auto Ease = [Phase](float A, float B) { return FMath::SmoothStep(A, B, Phase); };
	// The clock, bearing and landing belong to the sim. Vary how early a man
	// hooks his leg and how far he turns his load, without changing those.
	const float Bias = static_cast<float>((Soldier * 2654435761u) >> 24) / 255.f - 0.5f;
	const float Plant = Ease(0.f, 0.14f);
	const float Up = Ease(0.18f, 0.42f);
	const float Drop = Ease(0.61f, 0.86f);
	const float Recover = Ease(0.86f, 1.f);
	FWallPose Out{Phase, OffsetCm, HeightCm};
	// Receive the load on the palm before the push. Settle one hip on
	// the cap as the leading leg goes down the far side.
	Out.LiftCm = -11.f * (Plant - Up) + 0.43f * HeightCm * (Up - Drop)
		- 6.f * (Ease(0.42f, 0.54f) - Ease(0.61f, 0.72f)) - 30.f * (Drop - Recover);
	Out.Support = Ease(0.f, 0.16f) - Ease(0.55f, 0.77f);
	Out.Turn = (1.14f + 0.38f * Bias) * (Ease(0.13f, 0.46f) - Ease(0.57f, 0.84f));
	// Offsets in cm from the wall centre, heights from the ground. Keep
	// the push foot down as the other knee rises. Only one boot passes
	// over the centre at a time. The front foot reaches down first.
	const float Early = Bias * 0.055f;
	const float High = HeightCm + 18.f;
	Out.Lead = FVector2f(-82.f + 72.f * Ease(0.28f, 0.42f) + 94.f * Ease(0.42f + Early, 0.64f),
		10.f + (High - 10.f) * (Ease(0.14f, 0.334f) - Ease(0.56f + Early, 0.82f)));
	Out.Rear = FVector2f(-83.f + 32.f * Ease(0.32f, 0.48f) + 145.f * Ease(0.51f, 0.715f),
		10.f + (High - 10.f) * (Ease(0.24f, 0.48f) - Ease(0.69f, 0.885f)));
	return Out;
}

float ContentionUnitArt::VaultWeight(float Phase)
{
	return FMath::SmoothStep(0.f, 0.46f, Phase) * FMath::SmoothStep(0.f, 0.46f, 1.f - Phase);
}

float ContentionUnitArt::GaitStart(ESoldierAnim From, ESoldierAnim To, uint32 Soldier, float PreviousFraction)
{
	// The Vale loops carry two walking strides or three running strides. The amount
	// already travelled within a stride survives a change of pace or shoulder push.
	const auto Cycles = [](ESoldierAnim A) {
		if (A == ESoldierAnim::Run) return 3;
		if (A == ESoldierAnim::Walk || A == ESoldierAnim::PushThrough || A == ESoldierAnim::CrouchWalk) return 2;
		return 0;
	};
	const int32 Next = Cycles(To);
	if (!Next) return 0.f;
	const int32 Last = Cycles(From);
	const float Phase = Last ? FMath::Frac(PreviousFraction * Last)
		: static_cast<float>((Soldier * 0x9e3779b9u) >> 8) / 16777216.f;
	return Phase / Next;
}

float ContentionUnitArt::SoldierAnimRate(ESoldierAnim Anim, float SpeedMps)
{
	switch (Anim)
	{
	case ESoldierAnim::PushThrough: return FMath::Clamp(SpeedMps / WalkClipMps, 0.25f, 1.5f);
	case ESoldierAnim::Walk: return FMath::Clamp(SpeedMps / WalkClipMps, 0.6f, 1.2f);
	case ESoldierAnim::Run: return FMath::Clamp(SpeedMps / RunClipMps, 0.55f, 1.2f);
	case ESoldierAnim::Crawl: return FMath::Clamp(SpeedMps / CrawlClipMps, 0.6f, 1.5f);
	case ESoldierAnim::CrouchWalk: return FMath::Clamp(SpeedMps / CrouchClipMps, 0.4f, 1.3f);
	default: return 1.f;
	}
}

float ContentionUnitArt::SoldierAnimBlendSeconds(ESoldierAnim From, ESoldierAnim To)
{
	if (To == ESoldierAnim::Dive)
	{
		return 0.12f; // the drop starts from the pose he is in: quick
	}
	if (From == ESoldierAnim::Dive && StanceOf(To) == 2)
	{
		return 0.2f; // it ends in the prone pose already (getting up from it is the usual long blend)
	}
	const int32 A = StanceOf(From);
	const int32 B = StanceOf(To);
	if (A == B)
	{
		return 0.15f; // firing, a hit, walk to run: the same stance
	}
	return A == 2 || B == 2 ? 0.6f : 0.35f; // going down to (or getting up from) the ground takes longest
}

bool ContentionUnitArt::SoldierAnimLoops(ESoldierAnim Anim)
{
	return Anim != ESoldierAnim::Hit && Anim != ESoldierAnim::KneelHit && Anim != ESoldierAnim::ProneHit &&
		   Anim != ESoldierAnim::Dive;
}

bool ContentionUnitArt::SoldierDiesLying(ESoldierAnim Anim)
{
	return StanceOf(Anim) == 2;
}

// Hand heights logged by soldier_anims.py on the mannequin (kneeling ~98 cm, prone ~25 cm), rounded up to the muzzle.
float ContentionUnitArt::SoldierMuzzleCm(ESoldierAnim Anim)
{
	constexpr float Muzzle[3] = {145.f, 100.f, 25.f};
	return Muzzle[StanceOf(Anim)];
}

float ContentionUnitArt::SoldierChestCm(ESoldierAnim Anim)
{
	constexpr float Chest[3] = {110.f, 75.f, 20.f};
	return Chest[StanceOf(Anim)];
}

bool ContentionUnitArt::IsSolidFeature(simcore::Feature F)
{
	return F == simcore::Feature::Hedge || F == simcore::Feature::Wall || F == simcore::Feature::Fence ||
		   F == simcore::Feature::Building;
}

namespace
{
void IdFractions(uint32 SoldierId, float& A, float& B)
{
	uint32 H = SoldierId * 2654435761u + 0x9E3779B9u;
	H ^= H >> 15;
	H *= 2246822519u;
	H ^= H >> 13;
	A = static_cast<float>(H & 0xFFFFu) / 65536.f;
	B = static_cast<float>((H >> 16) & 0xFFFFu) / 65536.f;
}
} // namespace

float ContentionUnitArt::CoverYawSpreadDeg(uint32 SoldierId)
{
	float A, B;
	IdFractions(SoldierId * 7u + 3u, A, B);
	return (A < 0.5f ? -1.f : 1.f) * (10.f + B * 15.f);
}

float ContentionUnitArt::CoverFaceInsetMetres(simcore::Feature F)
{
	// The map view draws a wall, hedge or fence on the cell's centre line (BuildWalls: Cell / 2 from the edge), so its face is
	// the cell's half width less half its thickness inside the cell; a building's wall can be anywhere in its cell: the edge.
	constexpr float Half = static_cast<float>(simcore::kCellSizeM) * 0.5f;
	switch (F)
	{
	case simcore::Feature::Wall: return Half - WallThicknessM * 0.5f;
	case simcore::Feature::Hedge: return Half - HedgeThicknessM * 0.5f;
	case simcore::Feature::Fence: return Half - FenceThicknessM * 0.5f;
	default: return 0.f;
	}
}

float ContentionUnitArt::CoverStandOffFor(ESoldierAnim Anim)
{
	return StanceOf(Anim) == 2 ? CoverStandOffProneMetres : CoverStandOffKneelMetres;
}

float ContentionUnitArt::CoverDepthMetres(uint32 SoldierId)
{
	float A, B;
	IdFractions(SoldierId * 13u + 5u, A, B);
	return A * CoverDepthVarMetres;
}

FVector2f ContentionUnitArt::AgainstCoverOffset(uint32 SoldierId, FVector2f Pos, TOptional<FVector2f> Threat,
	TFunctionRef<float(int32, int32)> FaceInset, float StandOffMetres, bool* bOutAgainstFace)
{
	if (bOutAgainstFace)
	{
		*bOutAgainstFace = false;
	}
	const FVector2f Loose = LooseOffset(SoldierId, Pos, Threat);
	constexpr float Cell = static_cast<float>(simcore::kCellSizeM);
	const int32 Cx = FMath::FloorToInt(Pos.X / Cell);
	const int32 Cy = FMath::FloorToInt(Pos.Y / Cell);
	const FVector2f Toward = Threat && FVector2f::DistSquared(*Threat, Pos) >= 0.01f ? (*Threat - Pos).GetSafeNormal() : FVector2f(0.f, 1.f);
	static const int32 Dx[4] = {1, -1, 0, 0};
	static const int32 Dy[4] = {0, 0, 1, -1};
	// The nearest face among the solid cells that face Q within about 70 degrees, up to CoverFaceSearchCells away (the nearer
	// one wins whatever its direction; equal distances go to the one facing Q more). The sim stops a man where the cover is
	// within its reach (formations.md 11.1), not always beside it, and he was left 2 to 3 m short of it (#1006).
	int32 Best = -1;
	float BestToFace = 0.f;
	float BestDot = 0.f;
	for (int32 N = 0; N < 4; ++N)
	{
		const float Dot = Toward.X * Dx[N] + Toward.Y * Dy[N];
		if (Dot <= 0.35f)
		{
			continue;
		}
		for (int32 K = 1; K <= CoverFaceSearchCells; ++K)
		{
			const float Inset = FaceInset(Cx + Dx[N] * K, Cy + Dy[N] * K);
			if (Inset < 0.f)
			{
				continue;
			}
			// Distance from him to the near edge of that solid cell, then on to the face of what is drawn in it.
			const float Edge = Dx[N] != 0 ? (Dx[N] > 0 ? (Cx + K) * Cell - Pos.X : Pos.X - (Cx + 1 - K) * Cell)
										  : (Dy[N] > 0 ? (Cy + K) * Cell - Pos.Y : Pos.Y - (Cy + 1 - K) * Cell);
			const float ToFace = Edge + Inset;
			if (Best < 0 || ToFace < BestToFace - 1e-4f || (ToFace <= BestToFace + 1e-4f && Dot > BestDot))
			{
				Best = N;
				BestToFace = ToFace;
				BestDot = Dot;
			}
			break;
		}
	}
	if (Best < 0)
	{
		return Loose;
	}
	if (bOutAgainstFace)
	{
		*bOutAgainstFace = true;
	}
	const FVector2f Face(static_cast<float>(Dx[Best]), static_cast<float>(Dy[Best]));
	const FVector2f Along(-Face.Y, Face.X);
	// Sideways along the face (LooseOffset's own draw), forward until StandOffMetres (and his own depth) from the face.
	return Along * FVector2f::DotProduct(Loose, Along) + Face * FMath::Max(0.f, BestToFace - StandOffMetres - CoverDepthMetres(SoldierId));
}

FVector2f ContentionUnitArt::LooseOffset(uint32 SoldierId, FVector2f Pos, TOptional<FVector2f> Threat)
{
	// Two independent fractions in [0, 1) from his id (an integer hash, no random state).
	float A, B;
	IdFractions(SoldierId, A, B);
	FVector2f Toward(0.f, 1.f);
	if (Threat && FVector2f::DistSquared(*Threat, Pos) >= 0.01f)
	{
		Toward = (*Threat - Pos).GetSafeNormal();
	}
	const FVector2f Across(-Toward.Y, Toward.X);
	return Across * ((A * 2.f - 1.f) * LooseSideMetres) - Toward * (B * LooseBackMetres);
}

FVector2f ContentionUnitArt::OutOfSolidCell(FVector2f Pos, TOptional<FVector2f> Threat, TFunctionRef<bool(int32, int32)> Solid)
{
	constexpr float Cell = static_cast<float>(simcore::kCellSizeM);
	const int32 Cx = FMath::FloorToInt(Pos.X / Cell);
	const int32 Cy = FMath::FloorToInt(Pos.Y / Cell);
	if (!Solid(Cx, Cy))
	{
		return Pos;
	}
	const FVector2f Centre((Cx + 0.5f) * Cell, (Cy + 0.5f) * Cell);
	// Away from the threat; with none, away from the centre of the cell (so the nearest edge).
	FVector2f Away = Threat.IsSet() ? Centre - *Threat : Pos - Centre;
	Away = Away.GetSafeNormal();
	static const int32 Dx[4] = {1, -1, 0, 0};
	static const int32 Dy[4] = {0, 0, 1, -1};
	int32 Best = -1;
	float BestScore = -1e9f;
	for (int32 I = 0; I < 4; ++I)
	{
		if (Solid(Cx + Dx[I], Cy + Dy[I]))
		{
			continue;
		}
		const float Score = Away.X * Dx[I] + Away.Y * Dy[I];
		if (Score > BestScore)
		{
			BestScore = Score;
			Best = I;
		}
	}
	if (Best < 0)
	{
		return Pos;
	}
	FVector2f Out = Pos;
	const float Half = Cell * 0.5f;
	if (Dx[Best] != 0)
	{
		Out.X = Centre.X + Dx[Best] * (Half + CoverStandOffMetres);
	}
	else
	{
		Out.Y = Centre.Y + Dy[Best] * (Half + CoverStandOffMetres);
	}
	return Out;
}
