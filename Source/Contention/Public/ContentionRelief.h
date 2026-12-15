#pragma once

#include "CoreMinimal.h"

// Drawn-only landform for a map (#933): a float32 grid of target heights and mix weights from the art's grade study
// (tools/art/court/LANDFORM.md, vale_landform.py, grade.zip), laid over the ground the sim's heights give.
//
// Presentation only (CLAUDE.md rule 3): the sim's grid stays as it is; nothing here is read back by the sim.
// File layout (little-endian): one float32 pair (target_m, weight) per sample, `Side` x `Side` samples, `SpacingM` apart,
// first sample at the south-west corner, each row running east, rows moving north. The last row and column lie on the
// map's far boundary. grade.json beside it carries side, spacing, origin and both hashes (checked when staged,
// tools/unreal/stage_vale_grade.py).
namespace ContentionRelief
{
// Where the staged copy lives (shared Content, git-ignored) and the file names in it.
inline constexpr const TCHAR* StagedDir = TEXT("Environment/Vale");
inline constexpr const TCHAR* RawName = TEXT("grade.rg32f");
inline constexpr const TCHAR* InfoName = TEXT("grade.json");

struct FRelief
{
	int32 Side = 0;
	float SpacingM = 0.5f;
	TArray<float> Target; // metres, the final surface height, Side x Side
	TArray<float> Weight; // 0..1, how far the drawn surface moves from the sim ground to Target

	bool IsValid() const { return Side >= 2 && SpacingM > 0.f && Target.Num() == Side * Side && Weight.Num() == Target.Num(); }
	float ExtentM() const { return (Side - 1) * SpacingM; }

	// Target and weight at sim point (X, Y) metres: interpolated on the two triangles per sample square split from the
	// south-west to the north-east corner (the art's rule). Off the grid clamps to its edge.
	void Sample(float XMetres, float YMetres, float& OutTarget, float& OutWeight) const;
};

// Reads the raw bytes into Out. False, with Error set, if the size is not Side x Side pairs or a value is not finite, or a
// weight is outside 0..1. Out is untouched on failure.
bool Parse(TConstArrayView<uint8> Raw, int32 Side, float SpacingM, FRelief& Out, FString& Error);

// The drawn height: the sim ground moved toward Target by Weight.
inline float Blend(float GroundM, float TargetM, float Weight)
{
	return GroundM + Weight * (TargetM - GroundM);
}

// Side and spacing as grade.json gives them (doubles): true, and the casts, only for a whole side from 2 to 8193 and a spacing
// above 0 and up to 1000 m. Otherwise Error is set and the outputs are untouched.
bool CheckInfo(double Side, double SpacingM, int32& OutSide, float& OutSpacingM, FString& Error);

// Reads StagedDir/RawName and InfoName under the project's Content folder. False, with Error set, if either is missing or
// does not match (side, spacing, origin 0,0 and the raw file's size).
bool LoadStaged(FRelief& Out, FString& Error);
} // namespace ContentionRelief
