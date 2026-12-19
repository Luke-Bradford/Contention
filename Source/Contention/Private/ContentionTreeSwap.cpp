#include "ContentionTreeSwap.h"

#include "ContentionCoords.h"

namespace ContentionTrees
{
namespace
{
constexpr float CellM = 2.f;
// The sim's trunk: ceil(length / 2 m) cells; the least length a short trunk is drawn at.
constexpr float MinLengthM = 1.f;
} // namespace

float DirYawDeg(int32 Dir)
{
	return Dir >= 0 && Dir < 8 ? 45.f * static_cast<float>(Dir) : 0.f;
}

float CellsLengthM(int32 Dir, int32 Cells)
{
	const bool bDiagonal = Dir >= 0 && Dir < 8 && (Dir & 1) == 1;
	return static_cast<float>(FMath::Max(Cells, 0)) * CellM * (bDiagonal ? UE_SQRT_2 : 1.f);
}

TArray<FPiece> PiecesFor(int32 State, int32 Dir, int32 Cells, bool bCleared, float HeightM)
{
	TArray<FPiece> Out;
	FPiece P;
	P.HeightM = HeightM;
	switch (static_cast<EState>(State))
	{
	case EState::Stripped:
		P.Kind = EPiece::Snag;
		Out.Add(P);
		return Out;
	case EState::Snapped:
	case EState::Felled:
	{
		P.Kind = EPiece::Stump;
		Out.Add(P);
		if (bCleared)
		{
			return Out; // a crusher has cleared the trunk: only the stump stays
		}
		const float Whole = static_cast<float>(State == static_cast<int32>(EState::Snapped) ? HeightM * 0.5f : HeightM);
		P.Kind = EPiece::Lying;
		P.YawDeg = DirYawDeg(Dir);
		P.LengthM = FMath::Max(FMath::Min(Whole, CellsLengthM(Dir, FMath::Max(Cells, 1))), MinLengthM);
		Out.Add(P);
		return Out;
	}
	default:
		P.Kind = EPiece::Crown;
		Out.Add(P);
		return Out;
	}
}

FName MeshFor(EPiece Kind, FName TreeMesh, int32 Variant)
{
	switch (Kind)
	{
	case EPiece::Snag:
		return FName(*FString::Printf(TEXT("snag_%d"), FMath::Abs(Variant) % 2));
	case EPiece::Stump:
		return FName(*FString::Printf(TEXT("stump_%d"), FMath::Abs(Variant) % 2));
	default:
		return TreeMesh;
	}
}

FQuat StandingRotation(float YawDeg)
{
	return FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(-YawDeg));
}

FTransform LyingTransform(const FVector& Foot, float YawDeg, float HeightM, float MeshHeightCm, float LengthM, const FQuat& Tilt)
{
	using ContentionCoords::CmPerMetre;
	const float Across = HeightM * CmPerMetre / FMath::Max(MeshHeightCm, 1.f);
	const float Along = LengthM * CmPerMetre / FMath::Max(MeshHeightCm, 1.f);
	const FVector Lifted = Foot + Tilt.RotateVector(FVector::UpVector) * (HeightM * LyingLiftPerHeight * CmPerMetre);
	return FTransform(Tilt * LyingRotation(YawDeg), Lifted, FVector(Across, Across, Along));
}

FQuat LyingRotation(float YawDeg)
{
	// A turn of 90 degrees about the mesh's Y axis takes its +Z (the tree's top) to +X; the yaw then turns +X to the
	// fall direction. (The view's world yaw is the negative of the sim's.)
	return StandingRotation(YawDeg) * FQuat(FVector::YAxisVector, UE_HALF_PI);
}
} // namespace ContentionTrees
