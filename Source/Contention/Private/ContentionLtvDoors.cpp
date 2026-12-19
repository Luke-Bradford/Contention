#include "ContentionLtvDoors.h"

#include "ContentionUnitArt.h"

namespace
{
struct FLtvPoseRow
{
	const TCHAR* Unit;
	int32 Pose;                                     // ContentionLtvDoors::EPose
	FVector Pins[ContentionLtvDoors::KeyCount];     // hull cm, EKey order
	FVector Rows[3];                                // door-to-hull rotation, row-major (a door point p sits at Pin + R p)
};
struct FLtvFaceRow
{
	const TCHAR* Unit;
	int32 Key;     // EKey
	int32 Shape;   // ESkin: Whole, Broken, Bent
	int32 Surface; // 0 plate, 1 glass
	FVector Corners[3]; // door cm
};
#include "ContentionLtvDoorsTable.inl"

const FLtvPoseRow* PoseRow(const FString& UnitId, ContentionLtvDoors::EPose Pose)
{
	const FString U = ContentionUnitArt::AssetId(UnitId);
	for (const FLtvPoseRow& R : GLtvPoses)
	{
		if (R.Pose == static_cast<int32>(Pose) && U == R.Unit)
		{
			return &R;
		}
	}
	return nullptr;
}

FVector DoorToHull(const FLtvPoseRow& R, int32 Key, const FVector& P)
{
	return R.Pins[Key] + FVector(FVector::DotProduct(R.Rows[0], P), FVector::DotProduct(R.Rows[1], P), FVector::DotProduct(R.Rows[2], P));
}

// Where along From -> To (0..1) the segment crosses triangle A B C, either winding; unset if it misses (Moller-Trumbore).
TOptional<float> SegmentTriangle(const FVector& From, const FVector& To, const FVector& A, const FVector& B, const FVector& C)
{
	const FVector D = To - From;
	const FVector E1 = B - A, E2 = C - A;
	const FVector P = FVector::CrossProduct(D, E2);
	const double Det = FVector::DotProduct(E1, P);
	if (FMath::Abs(Det) < 1e-9)
	{
		return {}; // parallel to the face
	}
	const double Inv = 1.0 / Det;
	const FVector S = From - A;
	const double U = FVector::DotProduct(S, P) * Inv;
	if (U < 0.0 || U > 1.0)
	{
		return {};
	}
	const FVector Q = FVector::CrossProduct(S, E1);
	const double V = FVector::DotProduct(D, Q) * Inv;
	if (V < 0.0 || U + V > 1.0)
	{
		return {};
	}
	const double T = FVector::DotProduct(E2, Q) * Inv;
	return T >= 0.0 && T <= 1.0 ? TOptional<float>(static_cast<float>(T)) : TOptional<float>();
}

const TCHAR* ShapeName(ContentionLtvDoors::ESkin Shape)
{
	using ContentionLtvDoors::ESkin;
	return Shape == ESkin::Whole ? TEXT("whole") : Shape == ESkin::Broken ? TEXT("broken") : Shape == ESkin::Bent ? TEXT("bent") : nullptr;
}

FString Path(const TCHAR* Folder, const FString& Name)
{
	return FString::Printf(TEXT("%s/%s.%s"), Folder, *Name, *Name);
}

const TCHAR* const DrivingFolder = TEXT("/Game/Units/Vehicles/Doors");
const TCHAR* const WreckFolder = TEXT("/Game/Units/Vehicles/Combat/Wreck13/Doors");
const TCHAR* const ClosedFolder = TEXT("/Game/Units/Vehicles/Closed");
} // namespace

bool ContentionLtvDoors::FDoors::IsSplit() const
{
	for (const ESkin S : Skin)
	{
		if (S != ESkin::Whole)
		{
			return true;
		}
	}
	return false;
}

const TCHAR* ContentionLtvDoors::TableSha256()
{
	return GLtvDoorsSha256;
}

bool ContentionLtvDoors::HasKit(const FString& UnitId)
{
	return PoseRow(UnitId, EPose::Intact) && PoseRow(UnitId, EPose::Damaged);
}

bool ContentionLtvDoors::DoorMount(const FString& UnitId, EPose Pose, EKey Key, FVector& OutPin, FQuat& OutRotation)
{
	const FLtvPoseRow* R = PoseRow(UnitId, Pose);
	const int32 K = static_cast<int32>(Key);
	if (!R || K < 0 || K >= KeyCount)
	{
		return false;
	}
	OutPin = R->Pins[K];
	// FMatrix maps row vectors (v * M): its rows are where the door's X, Y and Z go, the columns of the table's R.
	const FMatrix M(FVector(R->Rows[0].X, R->Rows[1].X, R->Rows[2].X), FVector(R->Rows[0].Y, R->Rows[1].Y, R->Rows[2].Y),
		FVector(R->Rows[0].Z, R->Rows[1].Z, R->Rows[2].Z), FVector::ZeroVector);
	OutRotation = FQuat(M);
	OutRotation.Normalize();
	return true;
}

ContentionLtvDoors::FContact ContentionLtvDoors::Resolve(const FString& UnitId, EPose Pose, const FDoors& Doors, int32 Side,
	const FVector& From, const FVector& To)
{
	FContact Best;
	const FLtvPoseRow* R = PoseRow(UnitId, Pose);
	// The struck side's doors (sim +1: its left, Unreal -Y, Codex's pos keys); a line that does not travel inward across it
	// (toward +Y on the left, -Y on the right) did not come from outside that side.
	const bool bLeft = Side > 0;
	const double Inward = (To - From).Y * (bLeft ? 1.0 : -1.0);
	if (!R || Side == 0 || !(Inward > 0.0) || From.ContainsNaN() || To.ContainsNaN())
	{
		return Best;
	}
	// A line raking along the side or plunging onto it picks no door (DOOR_CONTACT.md: "up to 3 cm longitudinal and 1 cm vertical
	// per cm of lateral travel").
	if (FMath::Abs((To - From).X) > MaxAlongPerInward * Inward || FMath::Abs((To - From).Z) > MaxRisePerInward * Inward)
	{
		return Best;
	}
	const FString U = ContentionUnitArt::AssetId(UnitId);
	float BestT = TNumericLimits<float>::Max();
	for (const FLtvFaceRow& F : GLtvFaces)
	{
		const bool bKeyLeft = F.Key == static_cast<int32>(EKey::PosFront) || F.Key == static_cast<int32>(EKey::PosRear);
		if (bKeyLeft != bLeft || F.Key < 0 || F.Key >= KeyCount || F.Shape != static_cast<int32>(Doors.Skin[F.Key]) || U != F.Unit)
		{
			continue; // the other side, another shape than the door's skin now (a missing door matches none), another unit
		}
		const TOptional<float> T = SegmentTriangle(From, To, DoorToHull(*R, F.Key, F.Corners[0]), DoorToHull(*R, F.Key, F.Corners[1]),
			DoorToHull(*R, F.Key, F.Corners[2]));
		if (T && *T < BestT)
		{
			BestT = *T;
			Best.Surface = F.Surface == 1 ? ESurface::Glass : ESurface::Plate;
			Best.Key = static_cast<EKey>(F.Key);
			Best.Point = FMath::Lerp(From, To, static_cast<double>(*T));
			Best.Along = *T;
		}
	}
	return Best;
}

FVector ContentionLtvDoors::ThroughHull(const FVector& From, const FVector& To)
{
	const FVector Dir = To - From;
	if (From.ContainsNaN() || To.ContainsNaN() || Dir.IsNearlyZero())
	{
		return To;
	}
	return To + Dir.GetUnsafeNormal() * ThroughHullCm;
}

ContentionLtvDoors::ESkin ContentionLtvDoors::Respond(ESkin Old, ESurface Surface, bool bPenetration, bool bHeavy)
{
	if (Surface == ESurface::None || !bPenetration)
	{
		return Old; // a bounce leaves the door (its scrape is paint, not a new shape)
	}
	const ESkin Hit = Surface == ESurface::Glass ? ESkin::Broken : bHeavy ? ESkin::Missing : ESkin::Bent;
	return static_cast<uint8>(Hit) > static_cast<uint8>(Old) ? Hit : Old;
}

const TCHAR* ContentionLtvDoors::KeyName(EKey Key)
{
	switch (Key)
	{
	case EKey::NegFront: return TEXT("neg_front");
	case EKey::NegRear: return TEXT("neg_rear");
	case EKey::PosFront: return TEXT("pos_front");
	case EKey::PosRear: return TEXT("pos_rear");
	default: return nullptr;
	}
}

FString ContentionLtvDoors::DrivingCarrierPath(const FString& UnitId, EPose Pose)
{
	const FString U = ContentionUnitArt::AssetId(UnitId);
	if (U.IsEmpty() || (Pose != EPose::Intact && Pose != EPose::Damaged))
	{
		return FString();
	}
	return Path(DrivingFolder, FString::Printf(TEXT("SM_%s_%s_carrier"), *U, Pose == EPose::Intact ? TEXT("intact") : TEXT("damaged")));
}

FString ContentionLtvDoors::ClosedHullPath(const FString& UnitId, EPose Pose)
{
	const FString U = ContentionUnitArt::AssetId(UnitId);
	if (U.IsEmpty() || (Pose != EPose::Intact && Pose != EPose::Damaged))
	{
		return FString();
	}
	return Path(ClosedFolder, FString::Printf(TEXT("SM_%s_closed_%s"), *U, Pose == EPose::Intact ? TEXT("intact") : TEXT("damaged")));
}

FString ContentionLtvDoors::DrivingPanelPath(const FString& UnitId, EKey Key, ESkin Shape)
{
	const FString U = ContentionUnitArt::AssetId(UnitId);
	const TCHAR* K = KeyName(Key);
	const TCHAR* S = ShapeName(Shape);
	return U.IsEmpty() || !K || !S ? FString() : Path(DrivingFolder, FString::Printf(TEXT("SM_%s_%s_%s"), *U, K, S));
}

FString ContentionLtvDoors::WreckCarrierPath(const FString& UnitId, const TCHAR* Body)
{
	const FString U = ContentionUnitArt::AssetId(UnitId);
	return U.IsEmpty() || !Body ? FString() : Path(WreckFolder, FString::Printf(TEXT("SM_%s_%s_carrier"), *U, Body));
}

FString ContentionLtvDoors::WreckPanelPath(const FString& UnitId, const TCHAR* Body, EKey Key, ESkin Shape)
{
	const FString U = ContentionUnitArt::AssetId(UnitId);
	const TCHAR* K = KeyName(Key);
	const TCHAR* S = ShapeName(Shape);
	return U.IsEmpty() || !Body || !K || !S ? FString() : Path(WreckFolder, FString::Printf(TEXT("SM_%s_%s_%s_%s"), *U, Body, K, S));
}

FName ContentionLtvDoors::DoorSocket(EKey Key)
{
	const TCHAR* K = KeyName(Key);
	return K ? FName(*FString::Printf(TEXT("Door_%s"), K)) : NAME_None;
}
