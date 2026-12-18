#include "ContentionBore.h"
#include "ContentionBoreTable.inl"
#include "ContentionVfxComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"
#include "simcore/grid.h"

#include <cmath>
#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Codex's tank gun dust and gas (#1081): the C++ rules against muzzle.py's own answers (the golden cases bore_table.py writes into
// ContentionBoreTable.inl), and the installed materials. Run:
// UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Vfx.Bore;Quit" -unattended -nullrhi -log

namespace
{
// bore_table.py profile_values(): a bank across X, a ditch along Y and a ripple, X fastest.
TArray<float> BoreProfileValues()
{
	TArray<float> Out;
	for (int32 J = 0; J < ContentionBore::ProfileSide; ++J)
	{
		for (int32 I = 0; I < ContentionBore::ProfileSide; ++I)
		{
			const double X = I / 31.0, Y = J / 31.0;
			Out.Add(static_cast<float>(1.6 * X - 0.9 * std::exp(-FMath::Square((Y - 0.4) / 0.12)) + 0.05 * std::sin(I * 0.7 + J * 0.3)));
		}
	}
	return Out;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBoreRulesTest, "Contention.Vfx.Bore.Rules",
	EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FContentionBoreRulesTest::RunTest(const FString&)
{
	using namespace ContentionBore;
	namespace T = ContentionBoreTable;
	// pose(): every golden case, floats in custom data order.
	for (int32 C = 0; C < UE_ARRAY_COUNT(T::PoseCases); ++C)
	{
		const T::FPoseCase& K = T::PoseCases[C];
		const FString Case = FString::Printf(TEXT("pose case %d"), C);
		FPigment Pig = Gas();
		FGround Ground;
		if (K.bLift)
		{
			Pig = Pigment(K.Pigment).Get(FPigment());
			if (K.bBed)
			{
				TArray<float> Flat;
				Flat.Init(K.Bed[0], ProfileSide * ProfileSide);
				Flat[1] = K.Bed[1];
				TArray<uint8> Tile;
				TestTrue(Case + TEXT(": profile packs"), PackProfile(Flat, K.Slot, Ground, Tile));
			}
			else
			{
				TestTrue(Case + TEXT(": nine pack"), PackNine(TConstArrayView<float>(K.Heights, K.NumHeights), Ground));
			}
		}
		FPose P;
		if (!TestTrue(Case + TEXT(": accepted"), Pose(K.bLift ? EPart::Lift : EPart::Jet, K.Age, Pig, K.Seed, K.bLift ? &Ground : nullptr,
				FVector2f(K.Wind[0], K.Wind[1]), FVector2f(K.Sun[0], K.Sun[1]), K.Light, P)))
		{
			continue;
		}
		TestEqual(Case + TEXT(": float count"), P.NumData, K.NumData);
		for (int32 A = 0; A < 3; ++A)
		{
			TestNearlyEqual(Case + FString::Printf(TEXT(": centre %d"), A), static_cast<float>(P.CentreM[A]), K.Centre[A], 1e-4f);
			TestNearlyEqual(Case + FString::Printf(TEXT(": scale %d"), A), static_cast<float>(P.ScaleM[A]), K.Scale[A], 1e-4f);
		}
		for (int32 I = 0; I < K.NumData; ++I)
		{
			// The packed heights are integers below 2^20: exact.
			TestNearlyEqual(Case + FString::Printf(TEXT(": float %d (%s)"), I, T::FloatNames[I]), P.Data[I], K.Data[I], I >= 12 ? 0.f : 1e-5f);
		}
	}
	// terrain(): the packing and the box's low and high ground.
	FGround G;
	TestTrue(TEXT("nine heights pack"), PackNine(T::TerrainCaseIn, G));
	for (int32 I = 0; I < 5; ++I)
	{
		TestEqual(FString::Printf(TEXT("packed float %d"), I), G.Floats[I], T::TerrainCaseOut[I]);
	}
	TestNearlyEqual(TEXT("low"), G.LowM, T::TerrainCaseLowHigh[0], 1e-5f);
	TestNearlyEqual(TEXT("high"), G.HighM, T::TerrainCaseLowHigh[1], 1e-5f);
	// profile(): header and bytes (a byte may round the other way where float and double differ at a half).
	TArray<uint8> Tile;
	TestTrue(TEXT("profile packs"), PackProfile(BoreProfileValues(), 9, G, Tile));
	TestNearlyEqual(TEXT("profile low"), G.LowM, T::ProfileCaseLowHigh[0], 1e-5f);
	TestNearlyEqual(TEXT("profile high"), G.HighM, T::ProfileCaseLowHigh[1], 1e-5f);
	TestEqual(TEXT("profile slot float"), G.Floats[4], -10.f);
	uint32 Sum = 0;
	for (const uint8 B : Tile)
	{
		Sum += B;
	}
	TestTrue(FString::Printf(TEXT("profile byte sum %u vs %u"), Sum, T::ProfileCaseByteSum), FMath::Abs(int64(Sum) - int64(T::ProfileCaseByteSum)) <= 4);
	for (int32 I = 0; I < UE_ARRAY_COUNT(T::ProfileCasePicks); ++I)
	{
		TestTrue(FString::Printf(TEXT("profile byte %d"), T::ProfileCasePicks[I]),
			FMath::Abs(int32(Tile[T::ProfileCasePicks[I]]) - int32(T::ProfileCaseBytes[I])) <= 1);
	}
	// barrel(): the four golden contacts.
	for (const T::FBarrelCase& K : T::BarrelCases)
	{
		FVector Pivot, Lip;
		const FString Case = FString::Printf(TEXT("barrel %s damaged %d pitch %.1f"), K.Unit, K.bDamaged ? 1 : 0, K.PitchDeg);
		if (TestTrue(Case, Barrel(K.Unit, K.bDamaged, K.PitchDeg, Pivot, Lip)))
		{
			TestTrue(Case + TEXT(": pivot"), Pivot.Equals(FVector(K.PivotM[0], K.PivotM[1], K.PivotM[2]), 1e-5));
			TestTrue(Case + TEXT(": lip"), Lip.Equals(FVector(K.LipM[0], K.LipM[1], K.LipM[2]), 1e-5));
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBoreGroundTest, "Contention.Vfx.Bore.Ground",
	EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FContentionBoreGroundTest::RunTest(const FString&)
{
	using namespace ContentionBore;
	// The nine samples and the profile cover the same 24 x 24 m square, -9..15 m along the bearing, -12..12 m across.
	TestEqual(TEXT("first sample"), SampleM(0), FVector2f(-9.f, -12.f));
	TestEqual(TEXT("centre sample"), SampleM(4), FVector2f(3.f, 0.f));
	TestEqual(TEXT("last sample"), SampleM(8), FVector2f(15.f, 12.f));
	TestEqual(TEXT("profile corner"), ProfileSampleM(0, 0), SampleM(0));
	TestEqual(TEXT("profile far corner"), ProfileSampleM(31, 31), SampleM(8));
	// The shader's ground passes through the nine heights and is bilinear between them.
	const float Nine[9] = {0.f, 1.f, 2.f, 0.f, 1.f, 2.f, 3.f, 4.f, 5.f};
	for (int32 I = 0; I < 9; ++I)
	{
		TestNearlyEqual(FString::Printf(TEXT("through sample %d"), I), NineHeightAt(Nine, SampleM(I)), Nine[I], 1e-5f);
	}
	TestNearlyEqual(TEXT("between columns"), NineHeightAt(Nine, FVector2f(-3.f, -12.f)), 0.5f, 1e-5f);
	TestNearlyEqual(TEXT("between rows"), NineHeightAt(Nine, FVector2f(3.f, 6.f)), 2.5f, 1e-5f);
	TestNearlyEqual(TEXT("outside: clamped"), NineHeightAt(Nine, FVector2f(40.f, 40.f)), 5.f, 1e-5f);
	// Even ground (a plane) is drawn exactly by the nine heights; a ditch is not.
	TArray<float> Plane, Ditch;
	float PlaneNine[9];
	for (int32 I = 0; I < 9; ++I)
	{
		PlaneNine[I] = 0.05f * SampleM(I).X - 0.02f * SampleM(I).Y;
	}
	for (int32 J = 0; J < ProfileSide; ++J)
	{
		for (int32 I = 0; I < ProfileSide; ++I)
		{
			const FVector2f P = ProfileSampleM(I, J);
			Plane.Add(0.05f * P.X - 0.02f * P.Y);
			Ditch.Add(FMath::Abs(P.Y - 4.f) < 1.5f ? -1.f : 0.f);
		}
	}
	TestTrue(TEXT("a plane is even ground"), NineMissM(PlaneNine, Plane) < 1e-4f);
	const float Flat[9] = {};
	TestTrue(TEXT("a ditch between the rows is rough ground"), NineMissM(Flat, Ditch) > RoughMissM);
	// Out of range and malformed inputs are refused, as muzzle.py refuses them.
	FGround G;
	float Far[9] = {};
	Far[3] = 10.5f;
	TestFalse(TEXT("a height past 10.22 m"), PackNine(Far, G));
	TestFalse(TEXT("eight heights"), PackNine(TConstArrayView<float>(Flat, 8), G));
	// The fallback: a height past the range packs at its edge (q 1023, 10.22 m) and a NaN as the ground under the lip (q 512).
	float Wild[9] = {};
	Wild[3] = 15.f;
	Wild[0] = std::numeric_limits<float>::quiet_NaN();
	FGround Clamped;
	TestTrue(TEXT("clamped heights pack"), PackNineClamped(Wild, Clamped));
	TestEqual(TEXT("clamped NaN and its neighbour"), Clamped.Floats[0], 512.f + 1024.f * 512.f);
	TestEqual(TEXT("clamped 15 m"), Clamped.Floats[1], 512.f + 1024.f * 1023.f);
	TestNearlyEqual(TEXT("clamped high"), Clamped.HighM, MaxGradeM, 1e-4f);
	TestFalse(TEXT("clamped eight heights"), PackNineClamped(TConstArrayView<float>(Flat, 8), Clamped));
	TArray<uint8> Tile;
	TestFalse(TEXT("slot 64"), PackProfile(Plane, AtlasSlots, G, Tile));
	TestFalse(TEXT("short profile"), PackProfile(TConstArrayView<float>(Plane.GetData(), 100), 0, G, Tile));
	// A flat profile still gets a 1 cm range.
	TArray<float> Level;
	Level.Init(0.3f, ProfileSide * ProfileSide);
	TestTrue(TEXT("level profile packs"), PackProfile(Level, 0, G, Tile));
	TestNearlyEqual(TEXT("level profile range"), G.HighM - G.LowM, 0.01f, 1e-6f);
	FPose P;
	const FPigment Dirt = Pigment(TEXT("earth")).Get(FPigment());
	TestTrue(TEXT("dust needs its ground"), !Pose(EPart::Lift, 1.f, Dirt, 1, nullptr, FVector2f::ZeroVector, FVector2f::ZeroVector, 1.f, P));
	TestTrue(TEXT("gas takes no ground"), !Pose(EPart::Jet, 1.f, Dirt, 1, &G, FVector2f::ZeroVector, FVector2f::ZeroVector, 1.f, P));
	TestTrue(TEXT("past the clip"), !Pose(EPart::Jet, 1.6f, Dirt, 1, nullptr, FVector2f::ZeroVector, FVector2f::ZeroVector, 1.f, P));
	TestTrue(TEXT("sun out of range"), !Pose(EPart::Jet, 1.f, Dirt, 1, nullptr, FVector2f::ZeroVector, FVector2f(1.2f, 0.f), 1.f, P));
	// The atlas's 64 slots: taken in order, given back, none past the last.
	uint64 Used = 0;
	for (int32 S = 0; S < AtlasSlots; ++S)
	{
		TestEqual(FString::Printf(TEXT("slot %d"), S), TakeSlot(Used), S);
	}
	TestEqual(TEXT("all taken"), TakeSlot(Used), int32(INDEX_NONE));
	FreeSlot(Used, 17);
	TestEqual(TEXT("a freed slot is reused"), TakeSlot(Used), 17);
	FreeSlot(Used, INDEX_NONE); // no slot: nothing to give back
	TestEqual(TEXT("still all taken"), TakeSlot(Used), int32(INDEX_NONE));
	// The pigment of each terrain class; water lifts none; the gas is never tinted.
	using simcore::TerrainClass;
	TestEqual(TEXT("open ground: grass"), FString(PigmentFor(TerrainClass::Open)), FString(TEXT("dry_grass")));
	TestEqual(TEXT("a track"), FString(PigmentFor(TerrainClass::Track)), FString(TEXT("track")));
	TestEqual(TEXT("a field"), FString(PigmentFor(TerrainClass::Field)), FString(TEXT("earth")));
	TestEqual(TEXT("a road"), FString(PigmentFor(TerrainClass::Road)), FString(TEXT("hard")));
	TestEqual(TEXT("marsh"), FString(PigmentFor(TerrainClass::Marsh)), FString(TEXT("wet_mud")));
	TestEqual(TEXT("water lifts no dust"), Pigment(PigmentFor(TerrainClass::Water)).Get(FPigment{FLinearColor::White, 1.f}).Amount, 0.f);
	for (int32 C = 0; C < static_cast<int32>(simcore::kTerrainClassCount); ++C)
	{
		TestTrue(FString::Printf(TEXT("class %d has a pigment"), C), Pigment(PigmentFor(static_cast<TerrainClass>(C))).IsSet());
	}
	TestFalse(TEXT("no pigment named mud"), Pigment(TEXT("mud")).IsSet());
	TestFalse(TEXT("no barrel for another MBT"), Barrel(TEXT("psa_mbt"), false, 0.f, P.CentreM, P.ScaleM));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionBoreAssetsTest, "Contention.Vfx.Bore.Assets",
	EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FContentionBoreAssetsTest::RunTest(const FString&)
{
	using namespace ContentionBore;
	// tools/unreal/setup_bore.py's two materials, and the 100 cm cube the battle view draws them on.
	for (const TCHAR* Path : {LiftMaterialPath, JetMaterialPath})
	{
		UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!TestNotNull(FString::Printf(TEXT("%s (run tools/unreal/setup_bore.py)"), Path), M))
		{
			continue;
		}
		TArray<FMaterialParameterInfo> Infos;
		TArray<FGuid> Ids;
		M->GetAllScalarParameterInfo(Infos, Ids);
		const int32 Want = Path == LiftMaterialPath ? LiftFloats : JetFloats;
		TestEqual(FString::Printf(TEXT("%s: one scalar per instance float"), Path), Infos.Num(), Want);
		for (int32 I = 0; I < Want; ++I)
		{
			TestTrue(FString::Printf(TEXT("%s: %s"), Path, ContentionBoreTable::FloatNames[I]),
				Infos.ContainsByPredicate([I](const FMaterialParameterInfo& P) { return P.Name == ContentionBoreTable::FloatNames[I]; }));
		}
	}
	UMaterialInterface* Lift = LoadObject<UMaterialInterface>(nullptr, LiftMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (Lift)
	{
		UTexture* Atlas = nullptr;
		TestTrue(TEXT("the dust reads the ground atlas parameter"), Lift->GetTextureParameterValue(FName(GroundAtlasParameter), Atlas));
	}
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (TestNotNull(TEXT("engine cube"), Cube))
	{
		TestTrue(TEXT("the cube is 100 cm about its origin"), Cube->GetBounds().BoxExtent.Equals(FVector(50.0), 0.5)
			&& Cube->GetBounds().Origin.Equals(FVector::ZeroVector, 0.5));
	}
	return true;
}

#endif
