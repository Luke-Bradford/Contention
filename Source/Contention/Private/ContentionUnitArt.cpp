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
