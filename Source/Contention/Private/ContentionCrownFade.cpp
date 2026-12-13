#include "ContentionCrownFade.h"

#include "HAL/IConsoleManager.h"

namespace ContentionCrownFade
{
namespace
{
int32 GCrownFade = 1;
FAutoConsoleVariableRef CrownFadeVar(TEXT("Contention.CrownFade"), GCrownFade,
	TEXT("1 (default): a tree crown between the camera and a unit the player can see is drawn see-through (#309). 0: every crown solid."));
} // namespace

bool IsOn()
{
	return GCrownFade != 0;
}

FCrown CrownOf(const FBox& MeshBox, const FTransform& At, const FRules& Rules)
{
	FCrown Crown;
	Crown.Foot = At.GetLocation();
	if (!MeshBox.IsValid)
	{
		return Crown;
	}
	const FVector Scale = At.GetScale3D().GetAbs();
	const FVector Size = MeshBox.GetSize() * Scale;
	Crown.HeightCm = FMath::Max(MeshBox.Max.Z * Scale.Z, 0.f); // the mesh stands on z = 0: its top is the tree's height
	if (Crown.HeightCm <= 0.f)
	{
		Crown.HeightCm = Size.Z;
	}
	Crown.RadiusCm = 0.5f * FMath::Max(Size.X, Size.Y) * Rules.CrownWidth;
	return Crown;
}

bool Hides(const FVector& Camera, const FVector& Target, const FCrown& Crown, const FRules& Rules)
{
	if (Crown.HeightCm <= 0.f || Crown.RadiusCm <= 0.f)
	{
		return false;
	}
	const double Base = Crown.Foot.Z + Rules.CrownFrom * Crown.HeightCm;
	const double Top = Crown.Foot.Z + Crown.HeightCm;
	const FVector D = Camera - Target;
	// The part of the line (t = 0 at the target, 1 at the camera) that is between the crown's base and its top.
	double T0 = 0.0, T1 = 1.0;
	if (FMath::Abs(D.Z) < UE_KINDA_SMALL_NUMBER)
	{
		if (Target.Z < Base || Target.Z > Top)
		{
			return false;
		}
	}
	else
	{
		double A = (Base - Target.Z) / D.Z;
		double B = (Top - Target.Z) / D.Z;
		if (A > B)
		{
			Swap(A, B);
		}
		T0 = FMath::Max(T0, A);
		T1 = FMath::Min(T1, B);
		if (T0 > T1)
		{
			return false;
		}
	}
	// Nearest approach to the crown's axis on the ground plane within that part: the squared distance is a parabola in t.
	const FVector2D From(Target.X - Crown.Foot.X, Target.Y - Crown.Foot.Y);
	const FVector2D Dir(D.X, D.Y);
	const double Len2 = Dir.SizeSquared();
	const double TBest = Len2 > UE_KINDA_SMALL_NUMBER ? FMath::Clamp(-FVector2D::DotProduct(From, Dir) / Len2, T0, T1) : T0;
	const double Reach = Crown.RadiusCm + Rules.MarginCm;
	return (From + TBest * Dir).SizeSquared() <= Reach * Reach;
}

FBox2D Window(const FVector& Camera, const FVector& Target, float MaxRadiusCm, const FRules& Rules)
{
	const FVector D = Camera - Target;
	// Up to MaxRiseCm above the target (all the way to the camera when it is lower than that, or looks from below).
	const double TEnd = D.Z > Rules.MaxRiseCm ? Rules.MaxRiseCm / D.Z : 1.0;
	const FVector2D A(Target.X, Target.Y);
	const FVector2D B(Target.X + TEnd * D.X, Target.Y + TEnd * D.Y);
	const double Pad = MaxRadiusCm + Rules.MarginCm;
	FBox2D Box(FVector2D(FMath::Min(A.X, B.X), FMath::Min(A.Y, B.Y)), FVector2D(FMath::Max(A.X, B.X), FMath::Max(A.Y, B.Y)));
	return Box.ExpandBy(Pad);
}

float StepOpacity(float Opacity, bool bWanted, float DeltaSeconds, const FRules& Rules)
{
	const float Lo = FMath::Clamp(Rules.FadedOpacity, 0.f, 1.f);
	const float Rate = Rules.FadeSeconds > 0.f ? (1.f - Lo) / Rules.FadeSeconds : TNumericLimits<float>::Max();
	const float Step = Rate * FMath::Max(DeltaSeconds, 0.f);
	const float Next = bWanted ? Opacity - Step : Opacity + Step;
	return FMath::Clamp(Next, Lo, 1.f);
}
} // namespace ContentionCrownFade
