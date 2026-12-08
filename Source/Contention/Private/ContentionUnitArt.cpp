#include "ContentionUnitArt.h"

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

FString ContentionUnitArt::SoldierMaterialPath(const FString& Faction)
{
	const FString F = AssetId(Faction);
	return F.IsEmpty() ? FString() : ObjectPath(FString::Printf(TEXT("%s/Materials"), Root), TEXT("MI_Soldier_") + F);
}

FString ContentionUnitArt::VehiclePartPath(const FString& UnitId, const TCHAR* Part)
{
	const FString U = AssetId(UnitId);
	return U.IsEmpty() ? FString()
					   : ObjectPath(FString::Printf(TEXT("%s/Vehicles"), Root), FString::Printf(TEXT("SM_%s_%s"), *U, Part));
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

ContentionUnitArt::FWreckPose ContentionUnitArt::WreckPose(uint32 Seed)
{
	// A small integer hash (not FRandomStream: presentation should not share any random sequence) to four 0..1 values.
	auto Unit = [Seed](uint32 Salt)
	{
		uint32 H = Seed * 0x9E3779B1u + Salt * 0x85EBCA77u;
		H ^= H >> 15;
		H *= 0x2C1B3C6Du;
		H ^= H >> 12;
		return static_cast<float>(H & 0xFFFF) / 65535.f;
	};
	FWreckPose P;
	P.Pitch = FMath::Lerp(-4.f, 7.f, Unit(1));
	P.Roll = FMath::Lerp(-9.f, 9.f, Unit(2));
	P.Yaw = FMath::Lerp(-35.f, 35.f, Unit(3));
	P.LiftCm = FMath::Lerp(4.f, 22.f, Unit(4));
	P.GunPitch = FMath::Lerp(MinGunPitch, -4.f, Unit(5));
	return P;
}
