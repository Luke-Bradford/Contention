#include "ContentionCrewKit.h"

namespace
{
const TCHAR* const CrewFolder = TEXT("/Game/Units/Crew");
const TCHAR* const SoldierFolder = TEXT("/Game/Units/Soldiers");
constexpr int32 EmptyBackVariant = static_cast<int32>(ContentionUnitArt::ESoldierRole::AntiArmour); // crew_kit.EMPTY_BACK_VARIANT

FString ObjectPath(const TCHAR* Folder, const FString& Name)
{
	return FString::Printf(TEXT("%s/%s.%s"), Folder, *Name, *Name);
}
} // namespace

TOptional<ContentionCrewKit::EFamily> ContentionCrewKit::FamilyOfWeapon(const FString& WeaponId)
{
	if (WeaponId == TEXT("gpmg_762"))
	{
		return EFamily::Gpmg;
	}
	if (WeaponId == TEXT("atgm_command"))
	{
		return EFamily::AtgmCommand;
	}
	if (WeaponId == TEXT("atgm_light"))
	{
		return EFamily::AtgmLight;
	}
	return {};
}

const TCHAR* ContentionCrewKit::FamilyName(EFamily Family)
{
	switch (Family)
	{
	case EFamily::Gpmg: return TEXT("gpmg");
	case EFamily::AtgmCommand: return TEXT("atgm_command");
	case EFamily::AtgmLight: return TEXT("atgm_light");
	default: return TEXT("");
	}
}

FString ContentionCrewKit::PropPath(const FString& Faction, EFamily Family, bool bDeployed)
{
	const FString F = ContentionUnitArt::AssetId(Faction);
	const TCHAR* Name = FamilyName(Family);
	if (F.IsEmpty() || !*Name)
	{
		return FString();
	}
	return ObjectPath(CrewFolder, FString::Printf(TEXT("SM_Crew_%s_%s_%s"), *F, Name, bDeployed ? TEXT("deployed") : TEXT("carried")));
}

FString ContentionCrewKit::EmptyBackPath(const FString& Faction)
{
	const FString F = ContentionUnitArt::AssetId(Faction);
	return F.IsEmpty() ? FString() : ObjectPath(SoldierFolder, FString::Printf(TEXT("SK_SoldierEmpty_%s_%d"), *F, EmptyBackVariant));
}

ContentionCrewKit::FLook ContentionCrewKit::ChooseLook(EFamily Family, ContentionUnitArt::ECrewSetUp SetUp, bool bDown, const FHave& Have)
{
	using ContentionUnitArt::ECrewSetUp;
	FLook L;
	if (SetUp != ECrewSetUp::SettingUp && SetUp != ECrewSetUp::Ready)
	{
		return L; // moving, packing, or not a listed team: carried
	}
	switch (Family)
	{
	case EFamily::Gpmg:
		if (bDown && Have.bDeployed)
		{
			L.bDeployed = true;
			L.bHandsEmpty = true;
		}
		break;
	case EFamily::AtgmCommand:
		if (Have.bDeployed && Have.bEmptyBack)
		{
			L.bDeployed = true;
			L.bEmptyBack = true;
		}
		break;
	case EFamily::AtgmLight:
		if (Have.bCarried && Have.bEmptyBack)
		{
			L.bShoulder = true;
			L.bEmptyBack = true;
			L.bHandsEmpty = true;
		}
		break;
	default:
		break;
	}
	return L;
}

ContentionCrewKit::FLook ContentionCrewKit::LeftBehind(const FLook& Look)
{
	FLook L = Look;
	L.bShoulder = false;
	L.bHandsEmpty = Look.bDeployed;
	return L;
}

bool ContentionCrewKit::IsDown(ContentionUnitArt::ESoldierAnim Anim)
{
	using ContentionUnitArt::ESoldierAnim;
	return Anim == ESoldierAnim::Prone || Anim == ESoldierAnim::ProneFire || Anim == ESoldierAnim::ProneHit
		|| Anim == ESoldierAnim::Dive;
}

FVector2D ContentionCrewKit::DeployedOffsetCm(EFamily Family)
{
	switch (Family)
	{
	case EFamily::Gpmg: return FVector2D(45.0, 10.0);
	case EFamily::AtgmCommand: return FVector2D(85.0, 0.0);
	default: return FVector2D::ZeroVector;
	}
}

FRotator ContentionCrewKit::GroundRotation(float YawDeg, float FrontZ, float BackZ, float RightZ, float LeftZ, float HalfSpanCm)
{
	const FRotator Yaw(0.f, YawDeg, 0.f);
	if (HalfSpanCm <= 0.f)
	{
		return Yaw;
	}
	const double Span = 2.0 * HalfSpanCm;
	// The plane's two directions through the samples: along the prop (back to front) and across it (left to right).
	const FVector Along = Yaw.RotateVector(FVector(Span, 0.0, 0.0)) + FVector(0.0, 0.0, FrontZ - BackZ);
	const FVector Across = Yaw.RotateVector(FVector(0.0, Span, 0.0)) + FVector(0.0, 0.0, RightZ - LeftZ);
	// Unreal's X cross Y is Z: forward cross right points up.
	const FVector Normal = FVector::CrossProduct(Along, Across).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	return FRotationMatrix::MakeFromXZ(Along.GetSafeNormal(), Normal).Rotator();
}
