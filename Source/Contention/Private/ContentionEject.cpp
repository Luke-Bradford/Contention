#include "ContentionEject.h"

#include "ContentionCoords.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/los.h"

namespace ContentionEject
{
namespace
{
#include "ContentionEjectTable.inl"

static_assert(UE_ARRAY_COUNT(GEjectRoadPivots) == Pivots, "ContentionEjectTable.inl: 160 road pivots");
static_assert(UE_ARRAY_COUNT(GEjectVergePivots) == Pivots, "ContentionEjectTable.inl: 160 verge pivots");

using ContentionCoords::CmPerMetre;
using simcore::Feature;
using simcore::TerrainClass;

// Salts for the two draws from one event seed: the heading and the material's Seed are independent.
constexpr uint32 YawSalt = 0x45A7u;
constexpr uint32 SeedSalt = 0x9E37u;

TOptional<ECue> CueOf(TerrainClass Class)
{
	switch (Class)
	{
	case TerrainClass::Road: return ECue::Road;
	case TerrainClass::Open:
	case TerrainClass::Field:
	case TerrainClass::Track: return ECue::Verge;
	default: return {};
	}
}

bool BlocksPatch(TerrainClass Class, Feature F)
{
	if (F != Feature::None)
	{
		return true;
	}
	return Class == TerrainClass::Urban || Class == TerrainClass::Forest || Class == TerrainClass::Marsh || Class == TerrainClass::Water;
}

// The cells any part of which lies within RadiusM of the point (sim metres): each cell's nearest point to it is within RadiusM.
template <typename F> bool ForCellsWithin(FVector2f AtM, float RadiusM, F&& Visit)
{
	const float CellM = static_cast<float>(simcore::kCellSizeM);
	// One cell wider on the low side: a cell whose far edge is exactly RadiusM away starts a whole cell below the floor of
	// (At - RadiusM); the distance test below decides every candidate, so both sides treat "exactly RadiusM" the same.
	const int32 X0 = FMath::FloorToInt32((AtM.X - RadiusM) / CellM) - 1, X1 = FMath::FloorToInt32((AtM.X + RadiusM) / CellM);
	const int32 Y0 = FMath::FloorToInt32((AtM.Y - RadiusM) / CellM) - 1, Y1 = FMath::FloorToInt32((AtM.Y + RadiusM) / CellM);
	for (int32 Y = Y0; Y <= Y1; ++Y)
	{
		for (int32 X = X0; X <= X1; ++X)
		{
			const float Nx = FMath::Clamp(AtM.X, X * CellM, (X + 1) * CellM);
			const float Ny = FMath::Clamp(AtM.Y, Y * CellM, (Y + 1) * CellM);
			if (FVector2f(Nx - AtM.X, Ny - AtM.Y).SizeSquared() > RadiusM * RadiusM)
			{
				continue;
			}
			if (!Visit(X, Y))
			{
				return false;
			}
		}
	}
	return true;
}
} // namespace

const TCHAR* CueName(ECue Cue) { return Cue == ECue::Road ? TEXT("road") : TEXT("verge"); }

const TCHAR* RejectName(EReject Reason)
{
	static const TCHAR* const Names[] = {TEXT("none"), TEXT("weapon"), TEXT("surface"), TEXT("mixed"), TEXT("patch"), TEXT("armour"),
		TEXT("inner_ring"), TEXT("outer_ring"), TEXT("landing"), TEXT("full")};
	static_assert(UE_ARRAY_COUNT(Names) == static_cast<int32>(EReject::Count), "one name per EReject");
	const int32 I = static_cast<int32>(Reason);
	return I >= 0 && I < UE_ARRAY_COUNT(Names) ? Names[I] : TEXT("?");
}

void CellsWithin(FVector2f AtM, float RadiusM, TArray<FIntPoint>& Out)
{
	Out.Reset();
	if (!FMath::IsFinite(AtM.X) || !FMath::IsFinite(AtM.Y) || !FMath::IsFinite(RadiusM) || RadiusM < 0.f)
	{
		return;
	}
	ForCellsWithin(AtM, RadiusM, [&](int32 X, int32 Y) {
		Out.Emplace(X, Y);
		return true;
	});
}

bool WeaponQualifies(ContentionVfx::EBlastSize Size, float ColumnM)
{
	using ContentionVfx::EBlastSize;
	const bool bClass = Size == EBlastSize::Mortar || Size == EBlastSize::TankHe || Size == EBlastSize::Heavy;
	return bClass && FMath::IsFinite(ColumnM) && ColumnM >= MinColumnM;
}

int32 SplashCellsOf(const simcore::DestructionRules& Rules, const FString& WeaponId)
{
	const FTCHARToUTF8 Id(*WeaponId);
	for (const auto& [Weapon, Cells] : Rules.splash)
	{
		if (Weapon.size() == static_cast<size_t>(Id.Length()) && FCStringAnsi::Strncmp(Weapon.c_str(), Id.Get(), Id.Length()) == 0)
		{
			return FMath::Clamp(static_cast<int32>(Cells), 0, MaxSplashCells);
		}
	}
	return 0;
}

FIntPoint CellOfM(FVector2f AtM)
{
	const float CellM = static_cast<float>(simcore::kCellSizeM);
	return FIntPoint(FMath::FloorToInt32(AtM.X / CellM), FMath::FloorToInt32(AtM.Y / CellM));
}

bool InOwnCrater(FIntPoint HitCell, int32 SplashCells, int32 X, int32 Y)
{
	return FMath::Max(FMath::Abs(X - HitCell.X), FMath::Abs(Y - HitCell.Y)) <= SplashCells;
}

EReject CheckSurface(const simcore::GameplayGrid* Grid, FVector2f ContactM, ECue& OutCue)
{
	if (!Grid)
	{
		OutCue = ECue::Verge; // the look-dev plain: open ground everywhere (ContentionVfx SurfaceAt)
		return EReject::None;
	}
	if (!FMath::IsFinite(ContactM.X) || !FMath::IsFinite(ContactM.Y))
	{
		return EReject::Surface;
	}
	const simcore::CellXY C = simcore::cellOf({ContactM.X, ContactM.Y});
	if (!Grid->inBounds(C.x, C.y) || simcore::featureOfCell(Grid, C) != Feature::None)
	{
		return EReject::Surface;
	}
	const TOptional<ECue> Cue = CueOf(Grid->terrainAt(static_cast<uint32>(C.x), static_cast<uint32>(C.y)));
	if (!Cue)
	{
		return EReject::Surface;
	}
	const bool bSame = ForCellsWithin(ContactM, ReceiverM, [&](int32 X, int32 Y) {
		return Grid->inBounds(X, Y) && CueOf(Grid->terrainAt(static_cast<uint32>(X), static_cast<uint32>(Y))) == Cue;
	});
	if (!bSame)
	{
		return EReject::Mixed;
	}
	const bool bClear = ForCellsWithin(ContactM, PatchM, [&](int32 X, int32 Y) {
		return Grid->inBounds(X, Y)
			&& !BlocksPatch(Grid->terrainAt(static_cast<uint32>(X), static_cast<uint32>(Y)), simcore::featureOfCell(Grid, {X, Y}));
	});
	if (!bClear)
	{
		return EReject::Patch;
	}
	OutCue = *Cue;
	return EReject::None;
}

FVector2f RingPointM(int32 I, int32 N, float RadiusM)
{
	const float A = UE_TWO_PI * static_cast<float>(I) / static_cast<float>(FMath::Max(1, N));
	return FVector2f(FMath::Cos(A), FMath::Sin(A)) * RadiusM;
}

bool FitPlane(TConstArrayView<FVector2f> OffsetsM, TConstArrayView<float> HeightsM, FGroundPlane& Out)
{
	const int32 N = OffsetsM.Num();
	if (N < 3 || HeightsM.Num() != N)
	{
		return false;
	}
	// The normal equations of z = a + b x + c y, solved by Cramer's rule in doubles.
	double Sx = 0, Sy = 0, Sxx = 0, Syy = 0, Sxy = 0, Sz = 0, Sxz = 0, Syz = 0;
	for (int32 I = 0; I < N; ++I)
	{
		const double X = OffsetsM[I].X, Y = OffsetsM[I].Y, Z = HeightsM[I];
		if (!FMath::IsFinite(X) || !FMath::IsFinite(Y) || !FMath::IsFinite(Z))
		{
			return false;
		}
		Sx += X;
		Sy += Y;
		Sxx += X * X;
		Syy += Y * Y;
		Sxy += X * Y;
		Sz += Z;
		Sxz += X * Z;
		Syz += Y * Z;
	}
	auto Det3 = [](double A, double B, double C, double D, double E, double F, double G, double H, double K) {
		return A * (E * K - F * H) - B * (D * K - F * G) + C * (D * H - E * G);
	};
	const double D = Det3(N, Sx, Sy, Sx, Sxx, Sxy, Sy, Sxy, Syy);
	if (FMath::Abs(D) < 1e-9)
	{
		return false;
	}
	const double A = Det3(Sz, Sx, Sy, Sxz, Sxx, Sxy, Syz, Sxy, Syy) / D;
	const double B = Det3(N, Sz, Sy, Sx, Sxz, Sxy, Sy, Syz, Syy) / D;
	const double C = Det3(N, Sx, Sz, Sx, Sxx, Sxz, Sy, Sxy, Syz) / D;
	Out.HeightM = static_cast<float>(A);
	Out.SlopeX = static_cast<float>(B);
	Out.SlopeY = static_cast<float>(C);
	return FMath::IsFinite(Out.HeightM) && FMath::IsFinite(Out.SlopeX) && FMath::IsFinite(Out.SlopeY);
}

FVector NormalOf(const FGroundPlane& Plane)
{
	// World X is east and world Y is south (ContentionCoords): dz/dX = SlopeX, dz/dY = -SlopeY.
	return FVector(-Plane.SlopeX, Plane.SlopeY, 1.0).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
}

FQuat FrameOf(const FVector& Normal, float YawDeg)
{
	const FVector Up = Normal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const float Rad = FMath::DegreesToRadians(YawDeg);
	const FVector Heading(FMath::Cos(Rad), FMath::Sin(Rad), 0.0);
	return FRotationMatrix::MakeFromZX(Up, Heading).ToQuat();
}

float YawOf(uint32 EventSeed) { return static_cast<float>(HashCombine(EventSeed, YawSalt) % 3600u) * 0.1f; }

float Seed01Of(uint32 EventSeed)
{
	// 24 bits: exact in a float, so the largest is 1 - 2^-24 < 1.
	return static_cast<float>(HashCombine(EventSeed, SeedSalt) & 0xFFFFFFu) / 16777216.f;
}

TConstArrayView<FVector2f> PivotsCm(ECue Cue)
{
	return Cue == ECue::Road ? TConstArrayView<FVector2f>(GEjectRoadPivots) : TConstArrayView<FVector2f>(GEjectVergePivots);
}

FStringView BakeSha256(ECue Cue) { return Cue == ECue::Road ? FStringView(GEjectRoadSha256) : FStringView(GEjectVergeSha256); }

EReject CheckGround(TFunctionRef<double(FVector2f)> GroundCm, FVector2f ContactM, ECue Cue, float YawDeg, FFit& Out)
{
	auto HeightM = [&](FVector2f OffsetM) { return static_cast<float>(GroundCm(ContactM + OffsetM) / CmPerMetre); };
	TArray<FVector2f, TInlineAllocator<InnerSamples>> Inner;
	TArray<float, TInlineAllocator<InnerSamples>> InnerH;
	for (int32 I = 0; I < InnerSamples; ++I)
	{
		Inner.Add(RingPointM(I, InnerSamples, InnerRingM));
		InnerH.Add(HeightM(Inner.Last()));
	}
	Out = FFit();
	if (!FitPlane(Inner, InnerH, Out.Plane))
	{
		return EReject::InnerRing;
	}
	// Every test is measured once the plane is fitted (the log reports all three misses); the first that fails is the reason.
	Out.bFitted = true;
	Out.Normal = NormalOf(Out.Plane);
	Out.Frame = FrameOf(Out.Normal, YawDeg);
	for (int32 I = 0; I < InnerSamples; ++I)
	{
		Out.InnerMissM = FMath::Max(Out.InnerMissM, FMath::Abs(InnerH[I] - Out.Plane.At(Inner[I])));
	}
	for (int32 I = 0; I < OuterSamples; ++I)
	{
		const FVector2f P = RingPointM(I, OuterSamples, OuterRingM);
		Out.OuterMissM = FMath::Max(Out.OuterMissM, FMath::Abs(HeightM(P) - Out.Plane.At(P)));
	}
	// Each resting pivot lies in the plane (the shot's local XY): its world offset is the frame's rotation of it; the drawn ground
	// under that point is compared with the plane's height there.
	for (const FVector2f& Pivot : PivotsCm(Cue))
	{
		const FVector W = Out.Frame.RotateVector(FVector(Pivot.X, Pivot.Y, 0.0));
		const FVector2f OffsetM(static_cast<float>(W.X / CmPerMetre), static_cast<float>(-W.Y / CmPerMetre));
		if (OffsetM.Size() < CraterClearM)
		{
			continue;
		}
		const float PlaneM = Out.Plane.HeightM + static_cast<float>(W.Z / CmPerMetre);
		Out.PivotMissM = FMath::Max(Out.PivotMissM, FMath::Abs(HeightM(OffsetM) - PlaneM));
	}
	if (!(Out.InnerMissM <= InnerMissM))
	{
		return EReject::InnerRing;
	}
	if (!(Out.OuterMissM <= OuterMissM))
	{
		return EReject::OuterRing;
	}
	if (!(Out.PivotMissM <= PivotMissM))
	{
		return EReject::Landing;
	}
	return EReject::None;
}

FVector ContactCm(FVector2f ContactM, const FFit& Fit) { return ContentionCoords::ToWorld(ContactM, Fit.Plane.HeightM * CmPerMetre); }

FTransform CubeTransform(FVector2f ContactM, const FFit& Fit)
{
	// The 100 cm cube: scale in metres is its size in metres.
	return FTransform(Fit.Frame, ContactCm(ContactM, Fit) + Fit.Normal * (CentreM * CmPerMetre), FVector(BoxXYM, BoxXYM, BoxZM));
}

FTransform ChipsTransform(FVector2f ContactM, const FFit& Fit) { return FTransform(Fit.Frame, ContactCm(ContactM, Fit), FVector::OneVector); }

float AgeOf(float SinceS) { return FMath::IsFinite(SinceS) ? FMath::Clamp(SinceS, 0.f, SettleS) : 0.f; }

FVector2f DriftOf(FVector2f WindLocalMps)
{
	if (!FMath::IsFinite(WindLocalMps.X) || !FMath::IsFinite(WindLocalMps.Y))
	{
		return FVector2f::ZeroVector;
	}
	return (WindLocalMps * DriftPerWindS).GetClampedToMaxSize(MaxDriftM);
}

float BedOf(float SinceS, float DecalS)
{
	if (!FMath::IsFinite(SinceS) || !FMath::IsFinite(DecalS) || DecalS <= 0.f)
	{
		return 1.f;
	}
	// The decal fades over the last 20 % of decal_s (UContentionVfxComponent::UpdateDecals: SetFadeOut(0.8 L, 0.2 L)).
	return 1.f - FMath::Clamp((SinceS - 0.8f * DecalS) / (0.2f * DecalS), 0.f, 1.f);
}

bool BusyOf(int32 AirborneNear, float CameraM) { return AirborneNear >= BusyOverlap && CameraM < BusyNearM; }

bool Payload(const FInputs& In, float (&Out)[Floats])
{
	const float V[] = {In.AgeS, In.Seed, In.Amount, In.Bed, In.Light, In.Sun.X, In.Sun.Y, In.Drift.X, In.Drift.Y, In.bBusy ? 1.f : 0.f};
	static_assert(UE_ARRAY_COUNT(V) == Floats, "EJECT.md's ten floats");
	for (const float X : V)
	{
		if (!FMath::IsFinite(X))
		{
			return false;
		}
	}
	// eject.py data()'s refusals (its drift limit is a squared length of 4; DriftOf's clamp to MaxDriftM may round a hair over).
	if (In.Seed < 0.f || In.Seed >= 1.f || In.Amount < 0.f || In.Amount > 1.f || In.Bed < 0.f || In.Bed > 1.f || In.Light < 0.f
		|| In.Sun.SizeSquared() > 1.001f || In.Drift.SizeSquared() > MaxDriftM * MaxDriftM * 1.0001f)
	{
		return false;
	}
	FMemory::Memcpy(Out, V, sizeof(V));
	return true;
}
} // namespace ContentionEject
