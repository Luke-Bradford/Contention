#include "ContentionStreetTrees.h"

#include "ContentionTreeSwap.h"

namespace ContentionStreetTrees
{
namespace
{
const TCHAR* const AssetRoot = TEXT("/Game/Environment/Street");

struct FRow
{
	const TCHAR* Asset;
	TArray<const TCHAR*> Models;
};

const TArray<FRow>& Rows()
{
	static const TArray<FRow> R = {
		{TEXT("tree_lime_avenue"), {TEXT("winter_poplar"), TEXT("winter_poplar_young")}},
		{TEXT("tree_birch"), {TEXT("winter_poplar_young"), TEXT("winter_poplar")}},
		{TEXT("tree_alder"), {TEXT("winter_maple_young"), TEXT("winter_maple"), TEXT("winter_poplar_young")}},
		{TEXT("tree_hornbeam"), {TEXT("winter_maple_young"), TEXT("winter_maple"), TEXT("winter_poplar_young")}},
		{TEXT("tree_oak"), {TEXT("winter_maple"), TEXT("winter_maple_young")}},
		{TEXT("hedge_standard"), {TEXT("winter_maple"), TEXT("winter_maple_young")}},
		{TEXT("tree_yard"), {TEXT("winter_maple"), TEXT("winter_maple_young")}},
		{TEXT("tree_willow"), {TEXT("winter_pollard")}},
		{TEXT("snag_dead"), {TEXT("winter_snag")}},
	};
	return R;
}

// A stable 0..1 from a key and a salt (the trees' own stream: nothing else in the level moves when it changes).
float Unit(uint32 Key, uint32 Salt)
{
	uint32 H = Key * 2654435761u ^ (Salt * 2246822519u);
	H ^= H >> 15;
	H *= 2246822519u;
	H ^= H >> 13;
	H *= 3266489917u;
	H ^= H >> 16;
	return static_cast<float>(H & 0xFFFFFFu) / static_cast<float>(0x1000000u);
}
} // namespace

bool IsStreetModel(FName Mesh)
{
	return Mesh.ToString().StartsWith(TEXT("winter_"));
}

FString MeshPath(FName Model)
{
	const FString N = Model.ToString();
	return FString::Printf(TEXT("%s/Assets/%s/%s/StaticMeshes/SM_%s.SM_%s"), AssetRoot, *N, *N, *N, *N);
}

FString OverridePath(FName Model)
{
	const FString N = Model.ToString();
	return FString::Printf(TEXT("%s/M_StreetOverride_%s.M_StreetOverride_%s"), AssetRoot, *N, *N);
}

TArray<FName> ModelsFor(const FString& Asset)
{
	TArray<FName> Out;
	for (const FRow& R : Rows())
	{
		if (Asset == R.Asset)
		{
			for (const TCHAR* M : R.Models)
			{
				Out.Add(FName(M));
			}
		}
	}
	return Out;
}

FChoice Choose(const FString& Asset, float WantedHeightM, uint32 Key, bool bJitterScale, TFunctionRef<float(FName)> ModelHeightM)
{
	FChoice Out;
	if (WantedHeightM <= 0.f)
	{
		return Out;
	}
	TArray<FName> Fit;
	for (const FName& M : ModelsFor(Asset))
	{
		const float H = ModelHeightM(M);
		const float Ratio = H > 0.f ? WantedHeightM / H : 0.f;
		if (Ratio >= MinRatio && Ratio <= MaxRatio)
		{
			Fit.Add(M);
		}
	}
	if (Fit.IsEmpty())
	{
		return Out;
	}
	Out.Model = Fit[FMath::Min(static_cast<int32>(Unit(Key, 1) * Fit.Num()), Fit.Num() - 1)];
	const float Jitter = bJitterScale ? 0.92f + 0.16f * Unit(Key, 2) : 1.f;
	Out.Scale = WantedHeightM / ModelHeightM(Out.Model) * Jitter;
	// A few degrees of lean, more on the spreading trees' scale than the narrow: enough that neighbours do not line up.
	Out.LeanPitchDeg = (Unit(Key, 3) - 0.5f) * 7.f;
	Out.LeanRollDeg = (Unit(Key, 4) - 0.5f) * 7.f;
	return Out;
}

FQuat LeanRotation(float YawDeg, float LeanPitchDeg, float LeanRollDeg)
{
	return ContentionTrees::StandingRotation(YawDeg)
		* FQuat(FRotator(LeanPitchDeg, 0.f, LeanRollDeg).Quaternion());
}
} // namespace ContentionStreetTrees
