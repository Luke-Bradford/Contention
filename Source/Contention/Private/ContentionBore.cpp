#include "ContentionBore.h"

#include "simcore/grid.h"

#include "ContentionBoreTable.inl"

#include <cmath>

namespace
{
namespace BoreTable = ContentionBoreTable;

// muzzle.py pose()'s own numbers (the golden cases in ContentionBoreTable.inl hold the C++ to them).
constexpr float BoreDriftPerMps = 0.31f;  // drift (m) = wind (m/s) x age (s) x this, within +-1 m
constexpr float BoreJetDriftX = 0.46f;    // the gas box is smaller: less room for crosswind
const FVector BoreLiftCentreM(3.f, 0.f, 0.f); // Z: the ground's low point + half the box - BoreGradeFloorM
constexpr float BoreGradeFloorM = 0.1875f;    // the field's lowest sample is empty: grade sits between the next two
const FVector BoreJetCentreM(4.5f, 0.f, 0.75f);

// Python's round(): halves to the even neighbour (muzzle.py rounds heights and profile bytes with it).
double BoreRoundHalfEven(double X)
{
	const double F = std::floor(X);
	const double D = X - F;
	if (D > 0.5)
	{
		return F + 1.0;
	}
	if (D < 0.5)
	{
		return F;
	}
	return std::fmod(F, 2.0) == 0.0 ? F : F + 1.0;
}

bool BoreAllFinite(TConstArrayView<float> V)
{
	for (const float X : V)
	{
		if (!FMath::IsFinite(X))
		{
			return false;
		}
	}
	return true;
}
} // namespace

float ContentionBore::LifeS(EPart Part)
{
	return Part == EPart::Lift ? BoreTable::LiftLifeS : BoreTable::JetLifeS;
}

TOptional<ContentionBore::FPigment> ContentionBore::Pigment(const FString& Name)
{
	for (const BoreTable::FPigmentRow& Row : BoreTable::Pigments)
	{
		if (Name == Row.Name)
		{
			return FPigment{FLinearColor(Row.R, Row.G, Row.B), Row.Amount};
		}
	}
	return {};
}

ContentionBore::FPigment ContentionBore::Gas()
{
	return FPigment{FLinearColor(BoreTable::Gas[0], BoreTable::Gas[1], BoreTable::Gas[2]),
		BoreTable::Gas[3]};
}

const TCHAR* ContentionBore::PigmentFor(simcore::TerrainClass Class)
{
	using simcore::TerrainClass;
	switch (Class)
	{
	case TerrainClass::Open:
		return TEXT("dry_grass");
	case TerrainClass::Track:
		return TEXT("track");
	case TerrainClass::Field:
	case TerrainClass::Forest:
		return TEXT("earth");
	case TerrainClass::Road:
	case TerrainClass::Urban:
		return TEXT("hard");
	case TerrainClass::Marsh:
		return TEXT("wet_mud");
	case TerrainClass::Water:
		return TEXT("water");
	}
	return TEXT("dry_grass");
}

FVector2f ContentionBore::SampleM(int32 Index)
{
	check(Index >= 0 && Index < 9);
	return FVector2f(BoreTable::SamplesM[Index][0], BoreTable::SamplesM[Index][1]);
}

FVector2f ContentionBore::ProfileSampleM(int32 I, int32 J)
{
	// The nine samples' square: X from the first to the last column, Y from the first to the last row.
	const FVector2f Lo(BoreTable::SamplesM[0][0], BoreTable::SamplesM[0][1]);
	const FVector2f Hi(BoreTable::SamplesM[8][0], BoreTable::SamplesM[8][1]);
	const float Step = 1.f / static_cast<float>(ProfileSide - 1);
	return FVector2f(FMath::Lerp(Lo.X, Hi.X, I * Step), FMath::Lerp(Lo.Y, Hi.Y, J * Step));
}

bool ContentionBore::PackNine(TConstArrayView<float> HeightsM, FGround& Out)
{
	if (HeightsM.Num() != 9 || !BoreAllFinite(HeightsM))
	{
		return false;
	}
	int32 Q[9];
	for (int32 I = 0; I < 9; ++I)
	{
		if (FMath::Abs(HeightsM[I]) > MaxGradeM)
		{
			return false;
		}
		Q[I] = static_cast<int32>(BoreRoundHalfEven(static_cast<double>(HeightsM[I]) / BoreTable::GradeStepM)) + 512;
	}
	int32 Lo = Q[0], Hi = Q[0];
	for (int32 I = 0; I < 9; ++I)
	{
		Lo = FMath::Min(Lo, Q[I]);
		Hi = FMath::Max(Hi, Q[I]);
	}
	for (int32 K = 0; K < 4; ++K)
	{
		Out.Floats[K] = static_cast<float>(Q[2 * K] + 1024 * Q[2 * K + 1]); // < 2^20: exact in a float
	}
	Out.Floats[4] = static_cast<float>(Q[8]);
	Out.LowM = static_cast<float>((Lo - 512) * static_cast<double>(BoreTable::GradeStepM));
	Out.HighM = static_cast<float>((Hi - 512) * static_cast<double>(BoreTable::GradeStepM));
	return true;
}

bool ContentionBore::PackNineClamped(TConstArrayView<float> HeightsM, FGround& Out)
{
	if (HeightsM.Num() != 9)
	{
		return false;
	}
	float Safe[9];
	for (int32 I = 0; I < 9; ++I)
	{
		Safe[I] = FMath::IsFinite(HeightsM[I]) ? FMath::Clamp(HeightsM[I], -MaxGradeM, MaxGradeM) : 0.f;
	}
	return PackNine(Safe, Out);
}

bool ContentionBore::PackProfile(TConstArrayView<float> HeightsM, int32 Slot, FGround& Out, TArray<uint8>& OutTile)
{
	if (HeightsM.Num() != ProfileSide * ProfileSide || Slot < 0 || Slot >= AtlasSlots || !BoreAllFinite(HeightsM))
	{
		return false;
	}
	double Low = HeightsM[0], High = HeightsM[0];
	for (const float H : HeightsM)
	{
		Low = FMath::Min(Low, static_cast<double>(H));
		High = FMath::Max(High, static_cast<double>(H));
	}
	const double Span = FMath::Max(0.01, High - Low);
	OutTile.SetNumUninitialized(HeightsM.Num());
	for (int32 I = 0; I < HeightsM.Num(); ++I)
	{
		const double Q = BoreRoundHalfEven((HeightsM[I] - Low) * 255.0 / Span);
		OutTile[I] = static_cast<uint8>(FMath::Clamp(Q, 0.0, 255.0));
	}
	Out.LowM = static_cast<float>(Low);
	Out.HighM = static_cast<float>(Low + Span);
	Out.Floats[0] = Out.LowM;
	Out.Floats[1] = Out.HighM;
	Out.Floats[2] = 0.f;
	Out.Floats[3] = 0.f;
	Out.Floats[4] = -1.f - static_cast<float>(Slot);
	return true;
}

float ContentionBore::NineHeightAt(TConstArrayView<float> Nine, FVector2f LocalM)
{
	check(Nine.Num() == 9);
	// muzzle_shader.py GRADE: q = the point's place across the square x 2; rows from -Y, columns from -X.
	const FVector2f Lo(BoreTable::SamplesM[0][0], BoreTable::SamplesM[0][1]);
	const FVector2f Hi(BoreTable::SamplesM[8][0], BoreTable::SamplesM[8][1]);
	const float QX = 2.f * FMath::Clamp((LocalM.X - Lo.X) / (Hi.X - Lo.X), 0.f, 1.f);
	const float QY = 2.f * FMath::Clamp((LocalM.Y - Lo.Y) / (Hi.Y - Lo.Y), 0.f, 1.f);
	float Row[3];
	for (int32 C = 0; C < 3; ++C)
	{
		const float A = FMath::Lerp(Nine[C], Nine[3 + C], FMath::Clamp(QY, 0.f, 1.f));
		Row[C] = FMath::Lerp(A, Nine[6 + C], FMath::Clamp(QY - 1.f, 0.f, 1.f));
	}
	const float A = FMath::Lerp(Row[0], Row[1], FMath::Clamp(QX, 0.f, 1.f));
	return FMath::Lerp(A, Row[2], FMath::Clamp(QX - 1.f, 0.f, 1.f));
}

float ContentionBore::NineMissM(TConstArrayView<float> Nine, TConstArrayView<float> Profile)
{
	check(Nine.Num() == 9 && Profile.Num() == ProfileSide * ProfileSide);
	float Miss = 0.f;
	for (int32 J = 0; J < ProfileSide; ++J)
	{
		for (int32 I = 0; I < ProfileSide; ++I)
		{
			Miss = FMath::Max(Miss, FMath::Abs(NineHeightAt(Nine, ProfileSampleM(I, J)) - Profile[J * ProfileSide + I]));
		}
	}
	return Miss;
}

bool ContentionBore::Pose(EPart Part, float AgeS, const FPigment& Pigment, uint32 Seed, const FGround* Ground, FVector2f WindMps,
	FVector2f Sun, float Light, FPose& Out)
{
	const bool bDust = Part == EPart::Lift;
	const float Life = LifeS(Part);
	if (!FMath::IsFinite(AgeS) || AgeS < 0.f || AgeS > Life || (bDust != (Ground != nullptr)) || !FMath::IsFinite(Light)
		|| Light < 0.f || !FMath::IsFinite(WindMps.X) || !FMath::IsFinite(WindMps.Y) || !FMath::IsFinite(Sun.X)
		|| !FMath::IsFinite(Sun.Y) || FMath::Abs(Sun.X) > 1.f || FMath::Abs(Sun.Y) > 1.f)
	{
		return false;
	}
	if (bDust && (!BoreAllFinite(TConstArrayView<float>(Ground->Floats, 5)) || !(Ground->LowM <= Ground->HighM)
		|| !FMath::IsFinite(Pigment.Amount) || Pigment.Amount < 0.f || Pigment.Amount > 1.f))
	{
		return false;
	}
	const float* Span = bDust ? BoreTable::LiftSpanM : BoreTable::JetSpanM;
	const FPigment Colour = bDust ? Pigment : Gas();
	Out.ScaleM = FVector(Span[0], Span[1], Span[2]);
	if (bDust)
	{
		Out.ScaleM.Z += Ground->HighM - Ground->LowM;
		Out.CentreM = FVector(BoreLiftCentreM.X, BoreLiftCentreM.Y, Ground->LowM + Out.ScaleM.Z * 0.5f - BoreGradeFloorM);
	}
	else
	{
		Out.CentreM = BoreJetCentreM;
	}
	FVector2f Drift(FMath::Clamp(WindMps.X * AgeS * BoreDriftPerMps, -1.f, 1.f), FMath::Clamp(WindMps.Y * AgeS * BoreDriftPerMps, -1.f, 1.f));
	if (!bDust)
	{
		Drift *= BoreJetDriftX;
	}
	float* D = Out.Data;
	D[0] = AgeS / Life;
	D[1] = Colour.Amount;
	D[2] = static_cast<float>(Seed & 1u);
	D[3] = static_cast<float>((Seed >> 1) % 256u) / 127.5f - 1.f;
	D[4] = Drift.X;
	D[5] = Drift.Y;
	D[6] = Colour.Colour.R;
	D[7] = Colour.Colour.G;
	D[8] = Colour.Colour.B;
	D[9] = Sun.X;
	D[10] = Sun.Y;
	D[11] = Light;
	Out.NumData = bDust ? LiftFloats : JetFloats;
	for (int32 I = JetFloats; I < LiftFloats; ++I)
	{
		D[I] = bDust ? Ground->Floats[I - JetFloats] : 0.f;
	}
	return true;
}

bool ContentionBore::Barrel(const FString& Unit, bool bDamaged, float PitchDeg, FVector& OutPivotM, FVector& OutLipM)
{
	const BoreTable::FBarrelRow* Row = nullptr;
	for (const BoreTable::FBarrelRow& R : BoreTable::Barrels)
	{
		if (Unit == R.Unit)
		{
			Row = &R;
		}
	}
	if (!Row || !FMath::IsFinite(PitchDeg))
	{
		return false;
	}
	const float* P = bDamaged ? Row->PivotM : BoreTable::LevelPivotM;
	const float* L = bDamaged ? Row->LipM : BoreTable::LevelLipM;
	const double A = FMath::DegreesToRadians(static_cast<double>(PitchDeg));
	const double X = L[0] - P[0];
	const double Z = L[2] - P[2];
	OutPivotM = FVector(P[0], P[1], P[2]);
	OutLipM = FVector(P[0] + X * std::cos(A) - Z * std::sin(A), L[1], P[2] + X * std::sin(A) + Z * std::cos(A));
	return true;
}

int32 ContentionBore::TakeSlot(uint64& Used)
{
	for (int32 S = 0; S < AtlasSlots; ++S)
	{
		const uint64 Bit = uint64(1) << S;
		if (!(Used & Bit))
		{
			Used |= Bit;
			return S;
		}
	}
	return INDEX_NONE;
}

void ContentionBore::FreeSlot(uint64& Used, int32 Slot)
{
	if (Slot >= 0 && Slot < AtlasSlots)
	{
		Used &= ~(uint64(1) << Slot);
	}
}
