#include "ContentionBuildingParts.h"

namespace ContentionBuildingParts
{
namespace
{
// A part's own frame: U along its first edge, V at right angles, and its box in that frame (a near-rectangle's box is its own).
struct FFrame
{
	FVector2f U = FVector2f(1.f, 0.f);
	FVector2f V = FVector2f(0.f, 1.f);
	float MinU = 0.f, MaxU = 0.f, MinV = 0.f, MaxV = 0.f;
	FVector2f Centre() const { return U * ((MinU + MaxU) * 0.5f) + V * ((MinV + MaxV) * 0.5f); }
};

bool FrameOf(const FPart& Part, FFrame& Out)
{
	if (Part.Polygon.Num() < 3)
	{
		return false;
	}
	const FVector2f Edge = Part.Polygon[1] - Part.Polygon[0];
	if (Edge.SizeSquared() < 1e-6f)
	{
		return false;
	}
	Out.U = Edge.GetSafeNormal();
	Out.V = FVector2f(-Out.U.Y, Out.U.X);
	Out.MinU = Out.MinV = TNumericLimits<float>::Max();
	Out.MaxU = Out.MaxV = TNumericLimits<float>::Lowest();
	for (const FVector2f& P : Part.Polygon)
	{
		const float Pu = FVector2f::DotProduct(P, Out.U), Pv = FVector2f::DotProduct(P, Out.V);
		Out.MinU = FMath::Min(Out.MinU, Pu);
		Out.MaxU = FMath::Max(Out.MaxU, Pu);
		Out.MinV = FMath::Min(Out.MinV, Pv);
		Out.MaxV = FMath::Max(Out.MaxV, Pv);
	}
	return Out.MaxU - Out.MinU > 1e-3f && Out.MaxV - Out.MinV > 1e-3f;
}

// The roof of one part at (u, v) in its frame. HighDir is the outward direction of a mono roof's high wall (sim).
float HeightIn(const FPart& Part, const FFrame& F, float Pu, float Pv, FVector2f HighDir)
{
	const float HalfU = (F.MaxU - F.MinU) * 0.5f, HalfV = (F.MaxV - F.MinV) * 0.5f;
	const float ToEndsU = FMath::Max(0.f, HalfU - FMath::Abs(Pu - (F.MinU + HalfU))); // to the nearer wall across U
	const float ToSidesV = FMath::Max(0.f, HalfV - FMath::Abs(Pv - (F.MinV + HalfV)));
	const float Rise = FMath::Max(0.f, Part.RidgeM - Part.EavesM);
	const bool bLongU = HalfU >= HalfV;
	const float ShortHalf = bLongU ? HalfV : HalfU;
	const float Pitch = Rise / ShortHalf; // rise per metre in from an eaves wall
	switch (Part.Roof)
	{
	case ERoof::Gable:
		return Part.EavesM + Pitch * FMath::Min(bLongU ? ToSidesV : ToEndsU, ShortHalf);
	case ERoof::Hip:
		return FMath::Min(Part.RidgeM, Part.EavesM + Pitch * FMath::Min(ToEndsU, ToSidesV));
	case ERoof::Spire:
		return Part.EavesM + Rise * FMath::Min(ToEndsU / HalfU, ToSidesV / HalfV);
	case ERoof::Flat:
		return Part.EavesM;
	case ERoof::Mono:
	{
		// The wall whose outward side faces HighDir best is the high one; the roof falls from it across the part.
		const float DotU = FVector2f::DotProduct(HighDir, F.U), DotV = FVector2f::DotProduct(HighDir, F.V);
		float FromHigh = 0.f, Across = 1.f;
		if (FMath::Abs(DotU) >= FMath::Abs(DotV))
		{
			FromHigh = DotU >= 0.f ? F.MaxU - Pu : Pu - F.MinU;
			Across = 2.f * HalfU;
		}
		else
		{
			FromHigh = DotV >= 0.f ? F.MaxV - Pv : Pv - F.MinV;
			Across = 2.f * HalfV;
		}
		return Part.RidgeM - Rise * FMath::Clamp(FromHigh / Across, 0.f, 1.f);
	}
	}
	return Part.EavesM;
}
} // namespace

bool ParseRoof(const FString& Text, ERoof& Out)
{
	static const TPair<const TCHAR*, ERoof> Names[] = {{TEXT("gable"), ERoof::Gable}, {TEXT("hip"), ERoof::Hip}, {TEXT("mono"), ERoof::Mono},
		{TEXT("flat"), ERoof::Flat}, {TEXT("spire"), ERoof::Spire}};
	for (const TPair<const TCHAR*, ERoof>& N : Names)
	{
		if (Text == N.Key)
		{
			Out = N.Value;
			return true;
		}
	}
	return false;
}

bool RoofAt(const FMassing& Massing, FVector2f AtM, float SlackM, float& OutHeightM, FVector2f& OutSlope)
{
	FFrame Main;
	const bool bMain = !Massing.Parts.IsEmpty() && FrameOf(Massing.Parts[0], Main);
	bool bFound = false;
	for (int32 I = 0; I < Massing.Parts.Num(); ++I)
	{
		const FPart& Part = Massing.Parts[I];
		FFrame F;
		if (!FrameOf(Part, F))
		{
			continue;
		}
		const float Pu = FVector2f::DotProduct(AtM, F.U), Pv = FVector2f::DotProduct(AtM, F.V);
		if (Pu < F.MinU - SlackM || Pu > F.MaxU + SlackM || Pv < F.MinV - SlackM || Pv > F.MaxV + SlackM)
		{
			continue;
		}
		// A mono roof on parts[0] falls from the front toward the back; on any other part, away from parts[0].
		const FVector2f HighDir = I == 0 || !bMain ? ContentionBuildingMesh::SideNormal(Massing.Front) : (Main.Centre() - F.Centre()).GetSafeNormal();
		const float H = HeightIn(Part, F, Pu, Pv, HighDir);
		if (bFound && H <= OutHeightM)
		{
			continue;
		}
		// The slope by a central difference in the part's own frame (the roof is linear on each face; a ridge reads level).
		constexpr float StepM = 0.05f;
		const float DhDu = (HeightIn(Part, F, Pu + StepM, Pv, HighDir) - HeightIn(Part, F, Pu - StepM, Pv, HighDir)) / (2.f * StepM);
		const float DhDv = (HeightIn(Part, F, Pu, Pv + StepM, HighDir) - HeightIn(Part, F, Pu, Pv - StepM, HighDir)) / (2.f * StepM);
		OutHeightM = H;
		OutSlope = F.U * DhDu + F.V * DhDv;
		bFound = true;
	}
	return bFound;
}
} // namespace ContentionBuildingParts
