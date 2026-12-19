#include "ContentionFittings.h"

namespace
{
FString ObjectPath(const FString& Name)
{
	return FString::Printf(TEXT("%s/%s.%s"), ContentionFittings::Folder, *Name, *Name);
}

// The ADC tank's damaged run-13 state, from the generator that built its meshes (source/build.py in the run-13 hand-over that
// tools/unreal/setup_vehicles_r13.py imports; Blender axes: X forward, Y left, Z up, metres; wreck False, dmg True, not wheeled,
// faction "adc", the mbt's spec["ring"] is AdcMbtRingCm):
//     height_drop = (.23 if is_wheeled else .125) if wreck else (.102 if is_wheeled else .058) if dmg else 0.
//     roll = (.084 if is_wheeled else .055) if wreck else (.053 if is_wheeled else .043) if dmg else 0.
//     nod = .025 if wreck else .011 if dmg else 0.
//     m.part("hull", "root", (0, 0, 0), offset=(0, 0, -height_drop), rotation=rot("x", roll) @ rot("y", nod))
//     yaw = .0 if not dmg else -.17 if faction == "adc" else .29
//     m.part("turret_pose", "turret_pivot", spec["ring"], offset=offset,
//            rotation=rot("z", yaw) @ rot("x", tilt) @ rot("y", -.12 * wreck))
// (offset and tilt stay 0 when not wreck). Unreal's Y is Blender's -Y, so the roll and the turn change sign here; the nod does not.
constexpr double DamagedDropCm = 5.8;
constexpr double DamagedRollRad = -0.043;
constexpr double DamagedNodRad = 0.011;
constexpr double DamagedTurnRad = 0.17;
} // namespace

const TCHAR* ContentionFittings::PartName(EPart Part)
{
	return Part == EPart::Turret ? TEXT("Turret") : TEXT("Hull");
}

FString ContentionFittings::MeshPath(const FString& UnitId, EPart Part)
{
	const FString U = ContentionUnitArt::AssetId(UnitId);
	return U.IsEmpty() || Part == EPart::Count ? FString() : ObjectPath(FString::Printf(TEXT("SM_%s_Fitting_%s"), *U, PartName(Part)));
}

FString ContentionFittings::MaterialPath()
{
	return ObjectPath(TEXT("M_VehicleFittings"));
}

TOptional<FTransform> ContentionFittings::PoseDelta(const FString& UnitId, EPose Pose, EPart Part)
{
	if (Pose == EPose::Intact)
	{
		return FTransform::Identity;
	}
	if (ContentionUnitArt::AssetId(UnitId) != TEXT("adc_mbt") || Part == EPart::Count)
	{
		return {};
	}
	// The hull's turn: the roll after the nod (rot("x") @ rot("y") applies the nod first).
	const FQuat Hull = FQuat(FVector::XAxisVector, DamagedRollRad) * FQuat(FVector::YAxisVector, DamagedNodRad);
	const FVector Drop(0.0, 0.0, -DamagedDropCm);
	if (Part == EPart::Hull)
	{
		return FTransform(Hull, Drop);
	}
	// A turret point l off the ring goes to Hull * (Ring + Turn * l) + Drop; off the ring that is Hull * Turn * l plus where the
	// ring went.
	const FQuat Turret = Hull * FQuat(FVector::ZAxisVector, DamagedTurnRad);
	return FTransform(Turret, Hull.RotateVector(ContentionFittings::AdcMbtRingCm) + Drop - ContentionFittings::AdcMbtRingCm);
}

TOptional<FTransform> ContentionFittings::OnParent(const FString& UnitId, EPose Pose, EPart Part, bool bKitFrame, const FVector& SocketCm)
{
	const TOptional<FTransform> Delta = PoseDelta(UnitId, Pose, Part);
	if (!Delta.IsSet())
	{
		return {};
	}
	// FTransform products apply left to right: the fitting turned onto the hull's frame (the kit yaw), moved by the pose, then,
	// on a kit-frame parent, turned back into the parent's frame and set on its ring.
	const FTransform Kit(FRotator(0.f, LocalYawDeg, 0.f));
	const FTransform OnHull = Kit * *Delta;
	return bKitFrame ? OnHull * Kit.Inverse() * FTransform(SocketCm) : OnHull;
}

float ContentionFittings::MaxDrawCm(float HullRadiusCm, float FarScreenSize, float HorizontalFovDeg, float Aspect)
{
	if (!(HullRadiusCm > 0.f) || !(FarScreenSize > 0.f) || !(HorizontalFovDeg > 0.f && HorizontalFovDeg < 180.f) || !(Aspect > 0.f)
		|| !FMath::IsFinite(HullRadiusCm) || !FMath::IsFinite(FarScreenSize) || !FMath::IsFinite(Aspect))
	{
		return 0.f;
	}
	// The horizontal FOV is kept and the vertical follows the aspect: P[0][0] = 1 / tan(fov / 2), P[1][1] = P[0][0] * aspect.
	const double X = 1.0 / FMath::Tan(FMath::DegreesToRadians(static_cast<double>(HorizontalFovDeg)) * 0.5);
	const double Multiple = 0.5 * FMath::Max(X, X * Aspect);
	return static_cast<float>(2.0 * Multiple * HullRadiusCm / FarScreenSize);
}
