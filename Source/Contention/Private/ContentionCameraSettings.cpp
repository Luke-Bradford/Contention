#include "ContentionCameraSettings.h"

FString UContentionCameraSettings::Validate() const
{
	if (Bands.Num() < 2)
	{
		return TEXT("need at least two zoom Bands");
	}
	for (int32 I = 0; I < Bands.Num(); ++I)
	{
		if (Bands[I].HeightMetres <= 0.f || (I > 0 && Bands[I].HeightMetres <= Bands[I - 1].HeightMetres))
		{
			return TEXT("Bands must have positive, strictly ascending HeightMetres");
		}
		// Eye distance is height / sin(-pitch): -10 keeps it within ~6x the height; -89 avoids looking straight down
		// (yaw would mean nothing).
		if (Bands[I].PitchDegrees > -10.f || Bands[I].PitchDegrees < -89.f)
		{
			return TEXT("Bands PitchDegrees must be in [-89, -10] (looking down)");
		}
	}
	if (ZoomStepFraction <= 0.f || ZoomStepFraction >= 1.f)
	{
		return TEXT("ZoomStepFraction must be in (0, 1)");
	}
	if (ZoomSmoothing <= 0.f || PanSpeedPerHeight <= 0.f || RotateDegreesPerSecond <= 0.f || GroundSmoothing <= 0.f
		|| FollowSmoothing <= 0.f || BoundsHalfExtentMetres <= 0.f || FieldOfView <= 0.f || FieldOfView >= 170.f)
	{
		return TEXT("ZoomSmoothing, PanSpeedPerHeight, RotateDegreesPerSecond, GroundSmoothing, FollowSmoothing, "
					"BoundsHalfExtentMetres and FieldOfView must be positive (FieldOfView < 170)");
	}
	if (EdgePanPixels < 0.f || ClearanceMetres < 0.f)
	{
		return TEXT("EdgePanPixels and ClearanceMetres must not be negative");
	}
	if (EyeGroundForgetMetres <= 0.f)
	{
		return TEXT("EyeGroundForgetMetres must be positive");
	}
	return FString();
}

namespace ContentionCamera
{
float PitchForHeight(TConstArrayView<FContentionZoomBand> Bands, float HeightMetres)
{
	check(Bands.Num() > 0);
	if (HeightMetres <= Bands[0].HeightMetres)
	{
		return Bands[0].PitchDegrees;
	}
	for (int32 I = 1; I < Bands.Num(); ++I)
	{
		const FContentionZoomBand& Lo = Bands[I - 1];
		const FContentionZoomBand& Hi = Bands[I];
		if (HeightMetres <= Hi.HeightMetres)
		{
			// Blend in log height: zoom is multiplicative, so a linear blend would rush through the low bands.
			const float T = FMath::Loge(HeightMetres / Lo.HeightMetres) / FMath::Loge(Hi.HeightMetres / Lo.HeightMetres);
			return FMath::Lerp(Lo.PitchDegrees, Hi.PitchDegrees, FMath::SmoothStep(0.f, 1.f, T));
		}
	}
	return Bands.Last().PitchDegrees;
}

int32 NearestBand(TConstArrayView<FContentionZoomBand> Bands, float HeightMetres)
{
	int32 Best = 0;
	float BestDist = TNumericLimits<float>::Max();
	const float LogH = FMath::Loge(FMath::Max(HeightMetres, UE_KINDA_SMALL_NUMBER));
	for (int32 I = 0; I < Bands.Num(); ++I)
	{
		const float D = FMath::Abs(LogH - FMath::Loge(Bands[I].HeightMetres));
		if (D < BestDist)
		{
			BestDist = D;
			Best = I;
		}
	}
	return Best;
}

float EyeFloorZ(FEyeGroundMemory& Memory, const FVector2D& EyeXY, bool bHit, float HitZ, float FocusGroundZ,
	float ClearanceCm, float ForgetCm)
{
	if (bHit)
	{
		Memory = {EyeXY, HitZ, true};
	}
	else if (Memory.bKnown && FVector2D::DistSquared(Memory.Where, EyeXY) > FMath::Square(ForgetCm))
	{
		Memory.bKnown = false; // seen too far from here: says nothing about this place
	}
	return (Memory.bKnown ? Memory.Z : FocusGroundZ) + ClearanceCm;
}

float ZoomHeight(TConstArrayView<FContentionZoomBand> Bands, float HeightMetres, float Notches, float StepFraction)
{
	check(Bands.Num() > 0);
	const float Next = HeightMetres * FMath::Pow(1.f - StepFraction, Notches);
	return FMath::Clamp(Next, Bands[0].HeightMetres, Bands.Last().HeightMetres);
}

bool EdgePanAllowed(float EdgePanPixels, bool bFollowSwitch, bool bUnattended, bool bOffScreen)
{
	return EdgePanPixels > 0.f && !bFollowSwitch && !bUnattended && !bOffScreen;
}

float DemoMoveAlpha(float ElapsedSeconds, float DurationSeconds)
{
	if (!(DurationSeconds > 0.f))
	{
		return 1.f;
	}
	const float T = FMath::Clamp(ElapsedSeconds / DurationSeconds, 0.f, 1.f);
	return T * T * (3.f - 2.f * T);
}

float LerpYawDegrees(float From, float To, float Alpha)
{
	return FRotator::NormalizeAxis(From + FRotator::NormalizeAxis(To - From) * Alpha);
}
} // namespace ContentionCamera
