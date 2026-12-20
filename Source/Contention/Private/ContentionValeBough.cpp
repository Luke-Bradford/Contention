#include "ContentionValeBough.h"

namespace ContentionValeBough
{
namespace
{
// The kit's standing pieces (tools/art/court/bough_release.json without the `_down` ones; tools/unreal/test_vale_bough.py checks
// this list against the release). The trees also have a folded `_down` piece; shrubs and grass never lie.
const TCHAR* const Standing[] = {
	TEXT("grass_0"), TEXT("grass_1"), TEXT("grass_2"),
	TEXT("shrub_0"), TEXT("shrub_1"), TEXT("shrub_2"),
	TEXT("tree_alder_0"),
	TEXT("tree_birch_0"), TEXT("tree_birch_1"), TEXT("tree_birch_2"),
	TEXT("tree_oak_0"), TEXT("tree_oak_1"),
	TEXT("tree_pine_0"), TEXT("tree_pine_1"), TEXT("tree_pine_2"),
};

bool InKit(const FString& Name)
{
	for (const TCHAR* S : Standing)
	{
		if (Name == S)
		{
			return true;
		}
	}
	return false;
}
} // namespace

FName KitName(FName DressingMesh)
{
	const FString N = DressingMesh.ToString();
	return InKit(N) ? FName(*(FString(Prefix) + N)) : NAME_None;
}

bool IsKit(FName Name)
{
	return Name.ToString().StartsWith(Prefix, ESearchCase::CaseSensitive);
}

FString MeshPath(FName KitName)
{
	if (!IsKit(KitName))
	{
		return FString();
	}
	const FString N = KitName.ToString().RightChop(FCString::Strlen(Prefix));
	return FString::Printf(TEXT("%s/SM_%s.SM_%s"), Folder, *N, *N);
}

FName LyingMesh(FName TreeMesh)
{
	if (!IsKit(TreeMesh))
	{
		return TreeMesh;
	}
	const FString N = TreeMesh.ToString();
	if (N.EndsWith(DownSuffix, ESearchCase::CaseSensitive) || !N.Contains(TEXT("tree_"), ESearchCase::CaseSensitive))
	{
		return TreeMesh; // already folded, or a shrub or grass clump (none of them lie)
	}
	return FName(*(N + DownSuffix));
}

float KeepHeight(float OldHeightCm, float KitHeightCm)
{
	return OldHeightCm > 1.f && KitHeightCm > 1.f ? OldHeightCm / KitHeightCm : 1.f;
}

float BaseRadiusCm(FName KitName)
{
	if (!IsKit(KitName))
	{
		return 0.f;
	}
	const FString N = KitName.ToString().RightChop(FCString::Strlen(Prefix));
	if (N.EndsWith(DownSuffix))
	{
		return 0.f; // a folded piece lies; LyingContactCm measures it
	}
	return N.StartsWith(TEXT("tree_")) ? 50.f : N.StartsWith(TEXT("shrub_")) ? 30.f : N.StartsWith(TEXT("grass_")) ? 20.f : 0.f;
}

float LowestOnRingM(const FVector2f& AtM, float RadiusM, TFunctionRef<float(float, float)> GroundMAt)
{
	const float R = FMath::Max(RadiusM, 0.f);
	float Lowest = GroundMAt(AtM.X, AtM.Y);
	for (const FVector2f& D : {FVector2f(R, 0.f), FVector2f(-R, 0.f), FVector2f(0.f, R), FVector2f(0.f, -R)})
	{
		Lowest = FMath::Min(Lowest, GroundMAt(AtM.X + D.X, AtM.Y + D.Y));
	}
	return Lowest;
}

FQuat GroundTilt(float YawDeg, float AlongRiseM, float AlongM, float AcrossRiseM, float AcrossM)
{
	const float Along = AlongM > KINDA_SMALL_NUMBER ? AlongRiseM / AlongM : 0.f;
	const float Across = AcrossM > KINDA_SMALL_NUMBER ? AcrossRiseM / AcrossM : 0.f;
	const float Yaw = FMath::DegreesToRadians(YawDeg);
	// Sim directions in world space (ContentionCoords: sim x east = world +X, sim y north = world -Y): along the fall, and its left.
	const FVector2D Dir(FMath::Cos(Yaw), -FMath::Sin(Yaw));
	const FVector2D Left(-FMath::Sin(Yaw), -FMath::Cos(Yaw));
	FVector2D Gradient = Dir * Along + Left * Across; // world rise per world metre
	const double MaxSlope = FMath::Tan(FMath::DegreesToRadians(MaxTiltDeg));
	if (Gradient.Size() > MaxSlope)
	{
		Gradient *= MaxSlope / Gradient.Size();
	}
	const FVector Normal = FVector(-Gradient.X, -Gradient.Y, 1.0).GetSafeNormal();
	return FQuat::FindBetweenNormals(FVector::UpVector, Normal);
}

void LyingContactCm(const FBox& MeshBox, const FTransform& At, TFunctionRef<float(double, double)> GroundCmAt, float& OutMinCm,
	float& OutMaxCm)
{
	const FVector& Lo = MeshBox.Min;
	const FVector& Hi = MeshBox.Max;
	const FVector Face[] = {
		FVector(Hi.X, Lo.Y, Lo.Z), FVector(Hi.X, Hi.Y, Lo.Z), FVector(Hi.X, Lo.Y, Hi.Z), FVector(Hi.X, Hi.Y, Hi.Z),
		FVector(Hi.X, 0.5 * (Lo.Y + Hi.Y), 0.5 * (Lo.Z + Hi.Z)),
	};
	OutMinCm = TNumericLimits<float>::Max();
	OutMaxCm = TNumericLimits<float>::Lowest();
	for (const FVector& L : Face)
	{
		const FVector W = At.TransformPosition(L);
		const float Gap = static_cast<float>(W.Z) - GroundCmAt(W.X, W.Y);
		OutMinCm = FMath::Min(OutMinCm, Gap);
		OutMaxCm = FMath::Max(OutMaxCm, Gap);
	}
}

const TCHAR* EdgeName(EEdge Edge)
{
	switch (Edge)
	{
	case EEdge::Lone: return TEXT("lone");
	case EEdge::Hedge: return TEXT("hedge");
	case EEdge::WoodEdge: return TEXT("wood edge");
	case EEdge::Wood: return TEXT("wood");
	default: return TEXT("open");
	}
}
} // namespace ContentionValeBough
