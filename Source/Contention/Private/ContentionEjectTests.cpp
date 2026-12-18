#include "ContentionCoords.h"
#include "ContentionEject.h"
#include "ContentionGroundDamage.h"
#include "ContentionVfx.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"
#include "simcore/data.h"
#include "simcore/grid.h"

#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Codex's surface impact bursts (#1116, tools/art/court/EJECT.md): which hits qualify, the plane fitted to the ground, the frame
// and the payload, and the installed assets. Run:
// UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Vfx.Eject;Quit" -unattended -nullrhi -log

namespace
{
// A 64 x 64 cell (128 m) grid of open ground.
simcore::GameplayGrid EjectOpenGrid()
{
	std::optional<simcore::GameplayGrid> G = simcore::GameplayGrid::create(64, 64);
	check(G.has_value());
	return *G;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionEjectWeaponTest, "Contention.Vfx.Eject.Weapon",
	EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FContentionEjectWeaponTest::RunTest(const FString&)
{
	using namespace ContentionEject;
	using ContentionVfx::EBlastSize;
	TestTrue(TEXT("81 mm mortar (column 8 m)"), WeaponQualifies(EBlastSize::Mortar, 8.f));
	TestTrue(TEXT("tank HE"), WeaponQualifies(EBlastSize::TankHe, 8.f));
	TestTrue(TEXT("howitzer (column 20 m)"), WeaponQualifies(EBlastSize::Heavy, 20.f));
	TestTrue(TEXT("the smallest column that qualifies"), WeaponQualifies(EBlastSize::Mortar, MinColumnM));
	TestFalse(TEXT("a column under MinColumnM"), WeaponQualifies(EBlastSize::Mortar, MinColumnM - 0.01f));
	TestFalse(TEXT("a grenade, whatever its column"), WeaponQualifies(EBlastSize::Grenade, 8.f));
	TestFalse(TEXT("a charge, whatever its column"), WeaponQualifies(EBlastSize::Charge, 8.f));
	TestFalse(TEXT("a non-finite column"), WeaponQualifies(EBlastSize::Mortar, std::numeric_limits<float>::quiet_NaN()));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionEjectSurfaceTest, "Contention.Vfx.Eject.Surface",
	EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FContentionEjectSurfaceTest::RunTest(const FString&)
{
	using namespace ContentionEject;
	using simcore::Feature;
	using simcore::TerrainClass;
	// CellsWithin: a 1 m radius from a cell's centre reaches its four edge neighbours (1 m away) but not the corners (1.41 m).
	TArray<FIntPoint> Cells;
	CellsWithin(FVector2f(11.f, 11.f), 1.f, Cells);
	TestEqual(TEXT("cells within 1 m of a cell centre"), Cells.Num(), 5);
	TestFalse(TEXT("no diagonal neighbour"), Cells.Contains(FIntPoint(4, 4)));
	TestTrue(TEXT("the edge neighbour"), Cells.Contains(FIntPoint(4, 5)));
	CellsWithin(FVector2f(11.f, 11.f), -1.f, Cells);
	TestEqual(TEXT("a negative radius: none"), Cells.Num(), 0);

	ECue Cue = ECue::Road;
	TestEqual(TEXT("no grid: the look-dev plain is open ground"), CheckSurface(nullptr, FVector2f(5.f, 5.f), Cue), EReject::None);
	TestEqual(TEXT("no grid: verge"), Cue, ECue::Verge);

	simcore::GameplayGrid G = EjectOpenGrid();
	TestEqual(TEXT("open ground mid-map"), CheckSurface(&G, FVector2f(64.f, 64.f), Cue), EReject::None);
	TestEqual(TEXT("open ground is verge"), Cue, ECue::Verge);
	for (const TerrainClass T : {TerrainClass::Field, TerrainClass::Track})
	{
		simcore::GameplayGrid F = EjectOpenGrid();
		F.setTerrain(32, 32, T);
		TestEqual(TEXT("field or track under the contact, open around it"), CheckSurface(&F, FVector2f(65.f, 65.f), Cue), EReject::None);
		TestEqual(TEXT("field and track are verge"), Cue, ECue::Verge);
	}
	for (const TerrainClass T : {TerrainClass::Forest, TerrainClass::Urban, TerrainClass::Marsh, TerrainClass::Water})
	{
		simcore::GameplayGrid F = EjectOpenGrid();
		F.setTerrain(32, 32, T);
		TestEqual(TEXT("wood, built-up, marsh or water under the contact"), CheckSurface(&F, FVector2f(65.f, 65.f), Cue), EReject::Surface);
	}
	{
		simcore::GameplayGrid F = EjectOpenGrid();
		F.setFeature(32, 32, Feature::Hedge);
		TestEqual(TEXT("a feature under the contact"), CheckSurface(&F, FVector2f(65.f, 65.f), Cue), EReject::Surface);
	}
	TestEqual(TEXT("off the map"), CheckSurface(&G, FVector2f(-3.f, 64.f), Cue), EReject::Surface);

	// A road three cells wide (x 60..66 m): its middle cell is road all round within 1 m; a contact 1 m from its edge is not.
	simcore::GameplayGrid R = EjectOpenGrid();
	for (uint32 Y = 0; Y < 64; ++Y)
	{
		for (uint32 X = 30; X <= 32; ++X)
		{
			R.setTerrain(X, Y, TerrainClass::Road);
		}
	}
	TestEqual(TEXT("mid-road"), CheckSurface(&R, FVector2f(63.f, 64.f), Cue), EReject::None);
	TestEqual(TEXT("asphalt is road"), Cue, ECue::Road);
	TestEqual(TEXT("1 m in from the road's edge: the verge cell is exactly ReceiverM off"),
		CheckSurface(&R, FVector2f(61.f, 64.f), Cue), EReject::Mixed);
	TestEqual(TEXT("1.5 m in from the edge"), CheckSurface(&R, FVector2f(61.5f, 64.f), Cue), EReject::None);
	TestEqual(TEXT("verge 0.5 m from the road"), CheckSurface(&R, FVector2f(59.5f, 64.f), Cue), EReject::Mixed);
	TestEqual(TEXT("verge 1.5 m from the road (the road verge may take asphalt chips)"), CheckSurface(&R, FVector2f(58.5f, 64.f), Cue),
		EReject::None);

	// The patch: anything blocking within PatchM, at its whole extent.
	for (const Feature F : {Feature::Hedge, Feature::Wall, Feature::Building, Feature::Fence, Feature::Pile})
	{
		simcore::GameplayGrid P = EjectOpenGrid();
		P.setFeature(35, 32, F); // x 70..72 m: its near edge 5 m from a contact at x 65 m
		TestEqual(TEXT("a feature 5 m off"), CheckSurface(&P, FVector2f(65.f, 65.f), Cue), EReject::Patch);
	}
	for (const TerrainClass T : {TerrainClass::Urban, TerrainClass::Forest, TerrainClass::Marsh, TerrainClass::Water})
	{
		simcore::GameplayGrid P = EjectOpenGrid();
		P.setTerrain(36, 32, T); // x 72..74 m: 7 m off
		TestEqual(TEXT("kerbs and paving, wood, marsh or water 7 m off"), CheckSurface(&P, FVector2f(65.f, 65.f), Cue), EReject::Patch);
	}
	{
		simcore::GameplayGrid P = EjectOpenGrid();
		P.setFeature(36, 32, Feature::Hedge); // its near edge 7 m off along x
		TestEqual(TEXT("a hedge at 7 m"), CheckSurface(&P, FVector2f(65.f, 65.f), Cue), EReject::Patch);
		P = EjectOpenGrid();
		P.setFeature(37, 32, Feature::Hedge); // x 74..76 m: 9 m off
		TestEqual(TEXT("a hedge at 9 m is outside the patch"), CheckSurface(&P, FVector2f(65.f, 65.f), Cue), EReject::None);
		P = EjectOpenGrid();
		P.setFeature(36, 36, Feature::Hedge); // corner (72, 72): 9.9 m off on the diagonal
		TestEqual(TEXT("a hedge cell whose nearest corner is 9.9 m off"), CheckSurface(&P, FVector2f(65.f, 65.f), Cue), EReject::None);
	}
	TestEqual(TEXT("a patch leaving the map"), CheckSurface(&G, FVector2f(5.f, 64.f), Cue), EReject::Patch);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionEjectPlaneTest, "Contention.Vfx.Eject.Plane",
	EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FContentionEjectPlaneTest::RunTest(const FString&)
{
	using namespace ContentionEject;
	// Rings: from +X counterclockwise.
	TestTrue(TEXT("ring sample 0 is east"), RingPointM(0, 8, 4.f).Equals(FVector2f(4.f, 0.f), 1e-5f));
	TestTrue(TEXT("ring sample 2 of 8 is north"), RingPointM(2, 8, 4.f).Equals(FVector2f(0.f, 4.f), 1e-5f));
	TestTrue(TEXT("ring sample 4 of 16 is north"), RingPointM(4, 16, 8.f).Equals(FVector2f(0.f, 8.f), 1e-5f));

	// Least squares recovers an exact plane.
	TArray<FVector2f> P = {FVector2f(1.f, 0.f), FVector2f(0.f, 2.f), FVector2f(-3.f, 1.f), FVector2f(2.f, -2.f)};
	TArray<float> H;
	for (const FVector2f& X : P)
	{
		H.Add(0.5f + 0.25f * X.X - 0.125f * X.Y);
	}
	FGroundPlane Plane;
	TestTrue(TEXT("fits four points"), FitPlane(P, H, Plane));
	TestEqual(TEXT("height at the contact"), Plane.HeightM, 0.5f, 1e-5f);
	TestEqual(TEXT("slope east"), Plane.SlopeX, 0.25f, 1e-5f);
	TestEqual(TEXT("slope north"), Plane.SlopeY, -0.125f, 1e-5f);
	TestFalse(TEXT("two points"), FitPlane(TArray<FVector2f>{FVector2f(1.f, 0.f), FVector2f(0.f, 1.f)}, TArray<float>{0.f, 0.f}, Plane));
	TestFalse(TEXT("three points on a line"),
		FitPlane(TArray<FVector2f>{FVector2f(0.f, 0.f), FVector2f(1.f, 1.f), FVector2f(2.f, 2.f)}, TArray<float>{0.f, 0.f, 0.f}, Plane));
	TestFalse(TEXT("a height for every point"), FitPlane(P, TArray<float>{0.f, 0.f}, Plane));
	TArray<float> Bad = H;
	Bad[1] = std::numeric_limits<float>::infinity();
	TestFalse(TEXT("a non-finite height"), FitPlane(P, Bad, Plane));

	// The normal in world axes (X east, Y south): ground rising east tilts it west; rising north tilts it south (+Y).
	const FVector East = NormalOf({0.f, 0.1f, 0.f});
	TestTrue(TEXT("rising east: the normal leans west"), East.X < -0.09 && FMath::Abs(East.Y) < 1e-6);
	const FVector North = NormalOf({0.f, 0.f, 0.1f});
	TestTrue(TEXT("rising north: the normal leans south (+Y)"), North.Y > 0.09 && FMath::Abs(North.X) < 1e-6);
	TestTrue(TEXT("unit length"), FMath::IsNearlyEqual(North.Size(), 1.0, 1e-6));

	// The frame: Z the normal, X the heading laid into the plane.
	const FQuat Flat = FrameOf(FVector::UpVector, 90.f);
	TestTrue(TEXT("flat ground, yaw 90: X is world +Y"), Flat.GetAxisX().Equals(FVector(0, 1, 0), 1e-5));
	TestTrue(TEXT("flat ground: Z is up"), Flat.GetAxisZ().Equals(FVector::UpVector, 1e-5));
	const FQuat Tilted = FrameOf(East, 0.f);
	TestTrue(TEXT("tilted: Z is the normal"), Tilted.GetAxisZ().Equals(East, 1e-5));
	TestTrue(TEXT("tilted: X lies in the plane"), FMath::Abs(FVector::DotProduct(Tilted.GetAxisX(), East)) < 1e-5);
	TestTrue(TEXT("tilted, yaw 0: X still points east"), Tilted.GetAxisX().X > 0.99);

	// Seeds: yaw in [0, 360), Seed in [0, 1), the two independent of each other.
	bool bInRange = true, bVaried = false;
	for (uint32 S = 0; S < 500; ++S)
	{
		const float Yaw = YawOf(S), Seed = Seed01Of(S);
		bInRange &= Yaw >= 0.f && Yaw < 360.f && Seed >= 0.f && Seed < 1.f;
		bVaried |= FMath::Abs(Yaw / 360.f - Seed) > 0.1f;
	}
	TestTrue(TEXT("yaw and seed in range"), bInRange);
	TestTrue(TEXT("yaw and seed are separate draws"), bVaried);
	TestEqual(TEXT("the same event seed, the same yaw"), YawOf(42u), YawOf(42u));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionEjectGroundTest, "Contention.Vfx.Eject.Ground",
	EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FContentionEjectGroundTest::RunTest(const FString&)
{
	using namespace ContentionEject;
	const FVector2f At(100.f, 100.f);
	FFit Fit;
	auto Flat = [](FVector2f) { return 1000.0; }; // ground heights (cm) as functions of a sim point (metres)
	for (const ECue Cue : {ECue::Road, ECue::Verge})
	{
		const FString Name = CueName(Cue);
		TestEqual(Name + TEXT(": flat ground"), CheckGround(Flat, At, Cue, 30.f, Fit), EReject::None);
		TestEqual(Name + TEXT(": flat, the plane is the ground"), Fit.Plane.HeightM, 10.f, 1e-4f);
		TestTrue(Name + TEXT(": flat, no misses"), Fit.InnerMissM < 1e-4f && Fit.OuterMissM < 1e-4f && Fit.PivotMissM < 1e-4f);

		// A steady slope (5 % east, 2 % north) fits exactly; the normal follows it.
		auto Slope = [&At](FVector2f M) { return 100.0 * (2.0 + 0.05 * (M.X - At.X) + 0.02 * (M.Y - At.Y)); };
		TestEqual(Name + TEXT(": a steady slope"), CheckGround(Slope, At, Cue, 200.f, Fit), EReject::None);
		TestTrue(Name + TEXT(": the slope's normal"), Fit.Normal.Equals(FVector(-0.05, 0.02, 1.0).GetSafeNormal(), 1e-4));

		// The hit's own crater (30 cm deep, within 2.5 m) is inside CraterClearM: it is not compared.
		auto Crater = [&At](FVector2f M) { return FVector2f::Distance(M, At) < 2.5f ? 970.0 : 1000.0; };
		TestEqual(Name + TEXT(": its own crater"), CheckGround(Crater, At, Cue, 0.f, Fit), EReject::None);

		// A 5 cm hump on the first inner sample: the plane misses it by more than 2 cm.
		auto Hump = [&At](FVector2f M) { return FVector2f::Distance(M, At + FVector2f(4.f, 0.f)) < 0.5f ? 1005.0 : 1000.0; };
		TestEqual(Name + TEXT(": a hump on the 4 m ring"), CheckGround(Hump, At, Cue, 0.f, Fit), EReject::InnerRing);
		TestTrue(Name + TEXT(": its miss is measured"), Fit.InnerMissM > InnerMissM);
		// The later tests are still measured: the hump tilts the plane 0.3125 cm/m east, 3.1 cm off at the 8 m ring.
		TestTrue(Name + TEXT(": a refused fit is still fitted"), Fit.bFitted);
		TestEqual(Name + TEXT(": the outer miss is measured too"), Fit.OuterMissM, 0.03125f, 1e-4f);

		// A 10 cm ditch on an outer sample only.
		auto Ditch = [&At](FVector2f M) { return FVector2f::Distance(M, At + FVector2f(0.f, -8.f)) < 0.5f ? 990.0 : 1000.0; };
		TestEqual(Name + TEXT(": a ditch on the 8 m ring"), CheckGround(Ditch, At, Cue, 0.f, Fit), EReject::OuterRing);
		auto Shallow = [&At](FVector2f M) { return FVector2f::Distance(M, At + FVector2f(0.f, -8.f)) < 0.5f ? 993.0 : 1000.0; };
		TestEqual(Name + TEXT(": a 7 cm dip on the 8 m ring passes"), CheckGround(Shallow, At, Cue, 0.f, Fit), EReject::None);

		// A 20 cm bank between the rings (5-7 m out) that neither ring samples: the fragments resting on it are compared.
		auto Bank = [&At](FVector2f M) {
			const float R = FVector2f::Distance(M, At);
			return R > 5.f && R < 7.f ? 1020.0 : 1000.0;
		};
		TestEqual(Name + TEXT(": a bank between the rings"), CheckGround(Bank, At, Cue, 0.f, Fit), EReject::Landing);
		TestTrue(Name + TEXT(": the landing miss is the bank"), FMath::IsNearlyEqual(Fit.PivotMissM, 0.2f, 1e-4f));
	}

	// Where the batches go: the cube 360 cm along the normal from the contact on the plane, 16 x 16 x 7.6; the fragments at contact.
	auto Slope = [&At](FVector2f M) { return 100.0 * (2.0 + 0.1 * (M.X - At.X)); };
	TestEqual(TEXT("a 10 % slope"), CheckGround(Slope, At, ECue::Verge, 0.f, Fit), EReject::None);
	const FVector Contact = ContactCm(At, Fit);
	TestTrue(TEXT("contact on the plane"), Contact.Equals(ContentionCoords::ToWorld(At, 200.0), 0.01));
	const FTransform Cube = CubeTransform(At, Fit);
	TestTrue(TEXT("cube centre"), Cube.GetLocation().Equals(Contact + Fit.Normal * 360.0, 0.01));
	TestTrue(TEXT("cube scale"), Cube.GetScale3D().Equals(FVector(16.0, 16.0, 7.6), 1e-4));
	TestTrue(TEXT("cube local Z is the normal"), Cube.GetRotation().GetAxisZ().Equals(Fit.Normal, 1e-5));
	const FTransform Chips = ChipsTransform(At, Fit);
	TestTrue(TEXT("fragments seated at contact, unit scale, same rotation"),
		Chips.GetLocation().Equals(Contact, 0.01) && Chips.GetScale3D().Equals(FVector::OneVector)
			&& Chips.GetRotation().Equals(Cube.GetRotation(), 1e-6));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionEjectOwnCraterTest, "Contention.Vfx.Eject.OwnCrater",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionEjectOwnCraterTest::RunTest(const FString&)
{
	using namespace ContentionEject;
	// The splash a weapon's impact gives the ground: listed, clamped, or 0.
	simcore::DestructionRules Rules;
	Rules.splash = {{"mortar_81", 0}, {"mortar_120", 1}, {"howitzer_152", 9}};
	TestEqual(TEXT("mortar_120 splashes one cell"), SplashCellsOf(Rules, TEXT("mortar_120")), 1);
	TestEqual(TEXT("mortar_81 its own cell only"), SplashCellsOf(Rules, TEXT("mortar_81")), 0);
	TestEqual(TEXT("clamped to MaxSplashCells"), SplashCellsOf(Rules, TEXT("howitzer_152")), MaxSplashCells);
	TestEqual(TEXT("an unlisted weapon"), SplashCellsOf(Rules, TEXT("mortar_120x")), 0);
	TestEqual(TEXT("cell of a point"), CellOfM(FVector2f(3.9f, 4.1f)), FIntPoint(1, 2));
	TestEqual(TEXT("cell of a point west of the map"), CellOfM(FVector2f(-0.1f, 0.f)), FIntPoint(-1, 0));
	TestTrue(TEXT("a corner cell of a 1-cell splash"), InOwnCrater(FIntPoint(5, 5), 1, 6, 6));
	TestFalse(TEXT("two cells out"), InOwnCrater(FIntPoint(5, 5), 1, 7, 5));

	// A mortar_120 hit as the sim leaves it before the presentation sees the impact: its 3 x 3 cells 30 cm down (crater_cm) on flat
	// ground. Sampled as drawn, the hit's own crater bends the 4 m ring and the burst is refused; with its cells left out the ground
	// is the plane it was thrown from.
	const FVector2f At(100.5f, 100.5f);
	const FIntPoint Hit = CellOfM(At);
	ContentionGroundDamage::FOffsets Field;
	Field.Reset(64, 64);
	for (int32 Y = Hit.Y - 1; Y <= Hit.Y + 1; ++Y)
	{
		for (int32 X = Hit.X - 1; X <= Hit.X + 1; ++X)
		{
			Field.Set(X, Y, -30);
		}
	}
	auto Drawn = [&Field](FVector2f M) { return 1000.0 + 100.0 * Field.OffsetM(M.X, M.Y); };
	auto Without = [&Field, Hit](FVector2f M) {
		return 1000.0 + 100.0 * ContentionGroundDamage::BlendOffsetM(M.X, M.Y, [&Field, Hit](int32 X, int32 Y) {
			return InOwnCrater(Hit, 1, X, Y) ? 0 : Field.Get(X, Y);
		});
	};
	FFit Fit;
	TestNotEqual(TEXT("its own crater as drawn refuses the burst"), CheckGround(Drawn, At, ECue::Verge, 0.f, Fit), EReject::None);
	TestEqual(TEXT("its own crater left out"), CheckGround(Without, At, ECue::Verge, 0.f, Fit), EReject::None);
	TestEqual(TEXT("the plane is the ground before the hit"), Fit.Plane.HeightM, 10.f, 1e-4f);
	// FOffsets::OffsetM is BlendOffsetM over its own cells.
	for (const FVector2f P : {FVector2f(99.f, 101.f), FVector2f(103.3f, 98.2f), FVector2f(104.9f, 100.5f)})
	{
		TestEqual(TEXT("one blend"), ContentionGroundDamage::BlendOffsetM(P.X, P.Y, [&Field](int32 X, int32 Y) { return Field.Get(X, Y); }),
			Field.OffsetM(P.X, P.Y));
	}
	// An earlier mortar_120 crater three cells east (3 x 3 cells round Hit.X + 3, not this hit's) still counts: 25 cm down at the
	// east inner sample.
	for (int32 Y = Hit.Y - 1; Y <= Hit.Y + 1; ++Y)
	{
		for (int32 X = Hit.X + 2; X <= Hit.X + 4; ++X)
		{
			Field.Set(X, Y, -30);
		}
	}
	TestNotEqual(TEXT("another hit's crater in the patch refuses"), CheckGround(Without, At, ECue::Verge, 0.f, Fit), EReject::None);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionEjectPayloadTest, "Contention.Vfx.Eject.Payload",
	EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FContentionEjectPayloadTest::RunTest(const FString&)
{
	using namespace ContentionEject;
	// Age: held at the settled state, 0 before the hit (hidden), and 2.625 s is the bake's 63 frames at 24 Hz.
	TestEqual(TEXT("settle"), SettleS, 2.625f);
	TestEqual(TEXT("before the hit"), AgeOf(-1.f), 0.f);
	TestEqual(TEXT("in flight"), AgeOf(1.f), 1.f);
	TestEqual(TEXT("held"), AgeOf(90.f), SettleS);
	TestEqual(TEXT("not finite"), AgeOf(std::numeric_limits<float>::quiet_NaN()), 0.f);

	// The deposit fades with the scorch decal over the last 20 % of decal_s.
	TestEqual(TEXT("bed early"), BedOf(10.f, 120.f), 1.f);
	TestEqual(TEXT("bed at the decal's fade start"), BedOf(96.f, 120.f), 1.f);
	TestEqual(TEXT("bed halfway through the fade"), BedOf(108.f, 120.f), 0.5f, 1e-5f);
	TestEqual(TEXT("bed at the end"), BedOf(120.f, 120.f), 0.f);

	// Drift: wind times DriftPerWindS, at most 2 m.
	TestTrue(TEXT("light wind"), DriftOf(FVector2f(1.f, 0.5f)).Equals(FVector2f(1.f, 0.5f) * DriftPerWindS, 1e-6f));
	TestEqual(TEXT("strong wind clamped"), DriftOf(FVector2f(30.f, 40.f)).Size(), MaxDriftM, 1e-4f);
	TestTrue(TEXT("bad wind"), DriftOf(FVector2f(std::numeric_limits<float>::infinity(), 0.f)).IsZero());

	// Busy: two shots in the air nearby and a close camera.
	TestTrue(TEXT("busy"), BusyOf(BusyOverlap, BusyNearM - 1.f));
	TestFalse(TEXT("one other shot"), BusyOf(BusyOverlap - 1, 10.f));
	TestFalse(TEXT("a far camera"), BusyOf(10, BusyNearM));

	// The floats in EJECT.md's order.
	FInputs In;
	In.AgeS = 1.25f;
	In.Seed = 0.5f;
	In.Amount = 0.75f;
	In.Bed = 0.25f;
	In.Light = 2.f;
	In.Sun = FVector2f(0.6f, -0.8f);
	In.Drift = FVector2f(1.f, -1.f);
	In.bBusy = true;
	float V[Floats];
	TestTrue(TEXT("valid inputs"), Payload(In, V));
	const float Want[] = {1.25f, 0.5f, 0.75f, 0.25f, 2.f, 0.6f, -0.8f, 1.f, -1.f, 1.f};
	static_assert(UE_ARRAY_COUNT(Want) == Floats, "ten floats");
	for (int32 I = 0; I < Floats; ++I)
	{
		TestEqual(FString::Printf(TEXT("float %d (%s)"), I, FloatNames[I]), V[I], Want[I]);
	}
	auto Refused = [&](TFunctionRef<void(FInputs&)> Edit) {
		FInputs Bad = In;
		Edit(Bad);
		return !Payload(Bad, V);
	};
	TestTrue(TEXT("seed 1 refused"), Refused([](FInputs& X) { X.Seed = 1.f; }));
	TestTrue(TEXT("negative seed refused"), Refused([](FInputs& X) { X.Seed = -0.1f; }));
	TestTrue(TEXT("amount over 1 refused"), Refused([](FInputs& X) { X.Amount = 1.5f; }));
	TestTrue(TEXT("negative bed refused"), Refused([](FInputs& X) { X.Bed = -0.5f; }));
	TestTrue(TEXT("negative light refused"), Refused([](FInputs& X) { X.Light = -1.f; }));
	TestTrue(TEXT("a sun vector longer than 1 refused"), Refused([](FInputs& X) { X.Sun = FVector2f(1.f, 1.f); }));
	TestTrue(TEXT("a drift longer than 2 m refused"), Refused([](FInputs& X) { X.Drift = FVector2f(2.f, 1.f); }));
	TestTrue(TEXT("a non-finite age refused"), Refused([](FInputs& X) { X.AgeS = std::numeric_limits<float>::quiet_NaN(); }));
	TestFalse(TEXT("a clamped strong-wind drift is accepted"), Refused([](FInputs& X) { X.Drift = DriftOf(FVector2f(3.f, 4.f)); }));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionEjectTableTest, "Contention.Vfx.Eject.Table",
	EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FContentionEjectTableTest::RunTest(const FString&)
{
	using namespace ContentionEject;
	// ContentionEjectTable.inl (eject_table.py): 160 pivots per cue inside the 16 m patch, and some on each side of CraterClearM.
	for (const ECue Cue : {ECue::Road, ECue::Verge})
	{
		const TConstArrayView<FVector2f> P = PivotsCm(Cue);
		TestEqual(FString::Printf(TEXT("%s: pivots"), CueName(Cue)), P.Num(), Pivots);
		int32 Inside = 0, Beyond = 0;
		bool bInPatch = true;
		for (const FVector2f& X : P)
		{
			bInPatch &= FMath::Max(FMath::Abs(X.X), FMath::Abs(X.Y)) <= BoxXYM * 50.f;
			(X.Size() < CraterClearM * 100.f ? Inside : Beyond)++;
		}
		TestTrue(FString::Printf(TEXT("%s: every pivot inside the patch"), CueName(Cue)), bInPatch);
		TestTrue(FString::Printf(TEXT("%s: pivots compared and pivots skipped"), CueName(Cue)), Inside > 0 && Beyond > 0);
		TestEqual(FString::Printf(TEXT("%s: the bake's sha256"), CueName(Cue)), BakeSha256(Cue).Len(), 64);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionEjectAssetsTest, "Contention.Vfx.Eject.Assets",
	EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter)

bool FContentionEjectAssetsTest::RunTest(const FString&)
{
	using namespace ContentionEject;
	// tools/unreal/setup_eject.py's two volume materials (one scalar per instance float) and two fragment meshes (their own chip
	// material, 2,880 triangles), and the 100 cm cube the volumes are drawn on.
	for (const TCHAR* Path : {RoadMaterialPath, VergeMaterialPath})
	{
		UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!TestNotNull(FString::Printf(TEXT("%s (run tools/unreal/setup_eject.py)"), Path), M))
		{
			continue;
		}
		TArray<FMaterialParameterInfo> Infos;
		TArray<FGuid> Ids;
		M->GetAllScalarParameterInfo(Infos, Ids);
		TestEqual(FString::Printf(TEXT("%s: one scalar per instance float"), Path), Infos.Num(), Floats);
		for (int32 I = 0; I < Floats; ++I)
		{
			TestTrue(FString::Printf(TEXT("%s: %s"), Path, FloatNames[I]),
				Infos.ContainsByPredicate([I](const FMaterialParameterInfo& Info) { return Info.Name == FloatNames[I]; }));
		}
	}
	const TCHAR* const Meshes[] = {RoadChipsPath, VergeChipsPath};
	const TCHAR* const Chips[] = {RoadChipMaterialPath, VergeChipMaterialPath};
	for (int32 C = 0; C < 2; ++C)
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, Meshes[C], nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!TestNotNull(FString::Printf(TEXT("%s (run tools/unreal/setup_eject.py)"), Meshes[C]), Mesh))
		{
			continue;
		}
		const UMaterialInterface* Chip = LoadObject<UMaterialInterface>(nullptr, Chips[C], nullptr, LOAD_NoWarn | LOAD_Quiet);
		TestTrue(FString::Printf(TEXT("%s wears %s"), Meshes[C], Chips[C]), Chip && Mesh->GetMaterial(0) == Chip);
		TestEqual(FString::Printf(TEXT("%s: triangles"), Meshes[C]), Mesh->GetNumTriangles(0), ChipTriangles);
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
