#include "ContentionPlates.h"

#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"
#include "simcore/grid.h"

#include <limits>
#include <optional>

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Units.PlateMarks;Quit"
// -unattended -nullrhi -nosplash -log
// The loose plates' ground marks (#1229; tools/art/court/SKID.md, plate_scuff.h): a torn Spur sheet falling on a slope marks it (at
// most three, on the drawn ground, faces up); an original plate, a sheet from a vehicle the player cannot see, water and missing
// ground make none; the marks go with their sheet; where they fall and how long they stay does not depend on how the frames split
// the time (the camera's height changes the frame rate, nothing else reaches them); the batch section, the squares and the ground
// classes.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPlateMarksTest, "Contention.Units.PlateMarks",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace
{
using namespace ContentionPlates;

// The hull: level, 10 m east and 20 m north of the origin, its foot on the ground there.
const FTransform Hull(FRotator::ZeroRotator, FVector(1000.0, 2000.0, 0.0));
// A slope falling to +X, 15 % (8.5 degrees): the ground under the hull's centre at height 0.
double Slope(double X, double)
{
	return -0.15 * (X - 1000.0);
}

// Tears seat 4 off the hull's left (a penetration with a loss, as the battle's own path) into Pool; true if it came off.
bool TearOff(FTank& Tank, FLoose& Pool)
{
	const double X = -300.0 + 97.0 * 4.0; // ardent_sides.h mount: seat 4's centre
	const FHit H = Tank.Record(Hull, Hull.TransformPosition(FVector(X, -3000.0, 130.0)), Hull.TransformPosition(FVector(X, -150.0, 130.0)),
		FVector(0.0, -1.0, 0.0), true, &Pool);
	return H.bReleased;
}

struct FWorld
{
	EGround Ground = EGround::Soil;
	double Wet = 0.0;
	bool bSeen = true;
	bool bHeight = true;
};

// Falls every piece of Pool for Seconds in frames of Frame seconds, marks from World.
void Fall(FLoose& Pool, const FWorld& World, double Seconds, double Frame)
{
	const auto Surface = [&World](double, double) { return FMarkGround{World.Ground, World.Wet}; };
	const auto Height = [&World](double X, double Y) { return World.bHeight ? Slope(X, Y) : std::numeric_limits<double>::quiet_NaN(); };
	const auto Seen = [&World](uint64) { return World.bSeen; };
	const FMarkInput Marks{Surface, Height, Seen};
	for (double T = 0.0; T < Seconds; T += Frame)
	{
		Pool.Tick(Frame, Slope, nullptr, &Marks);
	}
}
} // namespace

bool FContentionPlateMarksTest::RunTest(const FString&)
{
	TestEqual(TEXT("every sheet that can exist keeps its three"), MarkCap, (LoosePool + RestingCap) * MarksPerPiece);

	// A Spur sheet torn off, seen, falling on a soil slope: it marks the ground where it strikes.
	{
		FTank Tank(ESet::Spur);
		FLoose Pool;
		if (!TestTrue(TEXT("the sheet comes off"), TearOff(Tank, Pool)))
		{
			return false;
		}
		const uint64 Before = Pool.MarkSerial();
		Fall(Pool, FWorld(), 10.0, 1.0 / 60.0);
		TestTrue(TEXT("it comes to rest"), Pool.Moving() == 0 && Pool.Resting() == 1);
		const FMarkStats& S = Pool.MarkStats();
		const TConstArrayView<FMark> Marks = Pool.Marks();
		TestTrue(TEXT("one to three marks"), Marks.Num() >= 1 && Marks.Num() <= MarksPerPiece);
		TestEqual(TEXT("each counted"), S.Made, Marks.Num());
		TestTrue(TEXT("strikes offered"), S.Offered >= S.Made && S.Hidden == 0 && S.NoGround == 0);
		TestNotEqual(TEXT("the serial moved"), Pool.MarkSerial(), Before);
		AddInfo(FString::Printf(TEXT("soil slope: %d strikes offered, %d marks, %lld height queries, %.3f ms in the trail (%.1f us a "
			"strike), %.1f KiB"), S.Offered, S.Made, S.HeightQueries, S.RecordSeconds * 1000.0,
			S.Offered > 0 ? S.RecordSeconds * 1e6 / S.Offered : 0.0, Pool.MarkBytes() / 1024.0));
		uint64 LastId = 0;
		bool bOnGround = true, bWound = true, bDry = false;
		for (const FMark& M : Marks)
		{
			TestTrue(TEXT("ids rise"), M.Id > LastId);
			LastId = M.Id;
			TestEqual(TEXT("its vehicle"), M.Lifetime, Tank.Lifetime());
			TestTrue(TEXT("up to Codex's 96 faces"), M.Colours.Num() > 0 && M.Colours.Num() <= MarkFaceCap);
			TestEqual(TEXT("three corners a face"), M.Corners.Num(), 3 * M.Colours.Num());
			TestTrue(TEXT("the strike is on the ground"), FMath::Abs(M.Origin.Z - Slope(M.Origin.X, M.Origin.Y)) < 5.0);
			for (const FVector3f& C : M.Corners)
			{
				const FVector P = M.Origin + FVector(C);
				// Codex's lifts: from 0.4 cm under the ground (a torn edge) to a clod's tip a few cm over it; within 2 m of the strike.
				bOnGround &= FMath::Abs(P.Z - Slope(P.X, P.Y)) < 12.0 && FVector2D(C.X, C.Y).Size() < 200.0;
			}
			for (const FColor& Colour : M.Colours)
			{
				bDry |= Colour.A == 240; // the dry cut's roughness, .94 (plate_scuff.h)
			}
			// Front faces up in Unreal's winding: (C - A) x (B - A) along +Z.
			FMarkSection Section;
			const FMark* One[] = {&M};
			BuildMarkSection(One, FVector::ZeroVector, Section);
			for (const FVector& N : Section.Normals)
			{
				bWound &= N.Z > 0.0;
			}
		}
		TestTrue(TEXT("every corner on the drawn ground near the strike"), bOnGround);
		TestTrue(TEXT("every face up"), bWound);
		TestTrue(TEXT("dry soil's roughness"), bDry);
		// The marks go with their sheet (its vehicle retired).
		const int32 Made = Marks.Num();
		Pool.Retire(Tank.Lifetime());
		TestEqual(TEXT("retired with the plate"), Pool.Marks().Num(), 0);
		TestEqual(TEXT("counted as dropped"), Pool.MarkStats().Dropped, Made);
	}

	// Wet soil: the same cut, glossier (roughness .94 - .31).
	{
		FTank Tank(ESet::Spur);
		FLoose Pool;
		TearOff(Tank, Pool);
		FWorld Wet;
		Wet.Wet = 1.0;
		Fall(Pool, Wet, 10.0, 1.0 / 60.0);
		bool bWet = false;
		for (const FMark& M : Pool.Marks())
		{
			for (const FColor& Colour : M.Colours)
			{
				bWet |= Colour.A == 161;
			}
		}
		TestTrue(TEXT("wet soil marked, glossier"), Pool.Marks().Num() > 0 && bWet);
		// A reset clears the marks, counts them as dropped and moves the serial.
		const int32 Held = Pool.Marks().Num();
		const uint64 Serial = Pool.MarkSerial();
		Pool.Reset();
		const FMarkStats& S = Pool.MarkStats();
		TestTrue(TEXT("reset: no marks, the serial moved"), Pool.Marks().Num() == 0 && Pool.MarkSerial() != Serial);
		TestTrue(TEXT("reset: made less dropped is the marks held"), S.Made == Held && S.Made - S.Dropped == Pool.Marks().Num());
	}

	// No mark: an original plate (the marks are the Spur sheets'), a vehicle the player cannot see, water, no ground under the mark.
	{
		FTank Tank(ESet::Original);
		FLoose Pool;
		TestTrue(TEXT("the original plate comes off"), TearOff(Tank, Pool));
		Fall(Pool, FWorld(), 10.0, 1.0 / 60.0);
		TestTrue(TEXT("an original plate makes none"), Pool.MarkStats().Offered == 0 && Pool.Marks().Num() == 0);
	}
	{
		FTank Tank(ESet::Spur);
		FLoose Pool;
		TearOff(Tank, Pool);
		FWorld Hidden;
		Hidden.bSeen = false;
		Fall(Pool, Hidden, 10.0, 1.0 / 60.0);
		const FMarkStats& S = Pool.MarkStats();
		TestTrue(TEXT("fog: offered, hidden, none made, no ground read"),
			S.Offered > 0 && S.Hidden == S.Offered && S.Made == 0 && S.SurfaceQueries == 0 && S.HeightQueries == 0);
	}
	{
		FTank Tank(ESet::Spur);
		FLoose Pool;
		TearOff(Tank, Pool);
		FWorld Water;
		Water.Ground = EGround::None;
		Fall(Pool, Water, 10.0, 1.0 / 60.0);
		const FMarkStats& S = Pool.MarkStats();
		TestTrue(TEXT("water: no mark, no height read"), S.Offered > 0 && S.NoGround == S.Offered && S.Made == 0 && S.HeightQueries == 0);
	}
	{
		FTank Tank(ESet::Spur);
		FLoose Pool;
		TearOff(Tank, Pool);
		FWorld Missing;
		Missing.bHeight = false;
		Fall(Pool, Missing, 10.0, 1.0 / 60.0);
		TestTrue(TEXT("no drawn ground under the mark: dropped whole"), Pool.MarkStats().Offered > 0 && Pool.Marks().Num() == 0);
		TestEqual(TEXT("and the sheet still rests"), Pool.Resting(), 1);
	}

	// The frame rate (which the camera's height changes) does not move a mark or end one: 30 fps and 144 fps frames give the same
	// strikes, and the marks stay through a minute more.
	{
		TArray<FVector> Origins[2];
		TArray<int32> Faces[2];
		const double Frames[2] = {1.0 / 30.0, 1.0 / 144.0};
		for (int32 R = 0; R < 2; ++R)
		{
			FTank Tank(ESet::Spur);
			FLoose Pool;
			TearOff(Tank, Pool);
			Fall(Pool, FWorld(), 10.0, Frames[R]);
			const int32 Made = Pool.Marks().Num();
			Fall(Pool, FWorld(), 60.0, Frames[R]);
			TestEqual(TEXT("no mark ends with time"), Pool.Marks().Num(), Made);
			for (const FMark& M : Pool.Marks())
			{
				Origins[R].Add(M.Origin);
				Faces[R].Add(M.Colours.Num());
			}
		}
		TestTrue(TEXT("marked at both frame rates"), Origins[0].Num() > 0);
		TestEqual(TEXT("as many marks at 30 and 144 fps"), Origins[0].Num(), Origins[1].Num());
		for (int32 I = 0; I < FMath::Min(Origins[0].Num(), Origins[1].Num()); ++I)
		{
			TestTrue(TEXT("at the same strike"), Origins[0][I].Equals(Origins[1][I], 1e-6));
			TestEqual(TEXT("with as many faces"), Faces[0][I], Faces[1][I]);
		}
	}

	// The batch section: three vertices a face, relative to the square's corner, each with its face's colour and normal.
	{
		FMark M;
		M.Origin = FVector(6500.0, -100.0, 250.0);
		M.Corners = {FVector3f(0, 0, 0), FVector3f(0, 10, 0), FVector3f(10, 0, 0)}; // a, c, b: (C - A) x (B - A) = +Z
		M.Colours = {FColor(22, 15, 8, 240)};
		const FIntPoint Tile = MarkTile(M.Origin);
		TestEqual(TEXT("the square east of the origin, south of it"), Tile, FIntPoint(1, -1));
		TestTrue(TEXT("its corner"), MarkTileOrigin(Tile).Equals(FVector(6400.0, -6400.0, 0.0)));
		FMarkSection Section;
		const FMark* One[] = {&M};
		BuildMarkSection(One, MarkTileOrigin(Tile), Section);
		TestEqual(TEXT("three vertices"), Section.Vertices.Num(), 3);
		TestEqual(TEXT("one triangle"), Section.Triangles, TArray<int32>{0, 1, 2});
		TestTrue(TEXT("relative to the square"), Section.Vertices.Num() == 3 && Section.Vertices[1].Equals(FVector(100.0, 6310.0, 250.0)));
		TestTrue(TEXT("the face's normal, up"), Section.Normals.Num() == 3 && Section.Normals[2].Equals(FVector::UpVector, 1e-9));
		TestTrue(TEXT("the face's colour, as packed"), Section.Colours.Num() == 3 && Section.Colours[0] == FColor(22, 15, 8, 240));
		TestEqual(TEXT("the square's edge belongs to the next"), MarkTile(FVector(6400.0, 6399.9, 0.0)), FIntPoint(1, 0));
	}

	// The ground classes on the sim's grid (2 m cells).
	{
		std::optional<simcore::GameplayGrid> Grid = simcore::GameplayGrid::create(64, 64); // whole chunks (kChunkCells)
		if (TestTrue(TEXT("grid"), Grid.has_value()))
		{
			Grid->setTerrain(1, 0, simcore::TerrainClass::Road);
			Grid->setTerrain(2, 0, simcore::TerrainClass::Urban);
			Grid->setTerrain(3, 0, simcore::TerrainClass::Water);
			Grid->setTerrain(4, 0, simcore::TerrainClass::Marsh);
			Grid->setTerrain(5, 0, simcore::TerrainClass::Field);
			Grid->setTerrain(6, 0, simcore::TerrainClass::Track);
			Grid->setFeature(7, 0, simcore::Feature::Hedge);
			const auto At = [&Grid](int32 X) { return static_cast<int32>(GroundUnder(&*Grid, FVector2f(2.f * X + 1.f, 1.f))); };
			TestEqual(TEXT("open ground: soil"), At(0), static_cast<int32>(EGround::Soil));
			TestEqual(TEXT("road: paving"), At(1), static_cast<int32>(EGround::Paving));
			TestEqual(TEXT("built-up: paving"), At(2), static_cast<int32>(EGround::Paving));
			TestEqual(TEXT("water: none"), At(3), static_cast<int32>(EGround::None));
			TestEqual(TEXT("marsh: none"), At(4), static_cast<int32>(EGround::None));
			TestEqual(TEXT("field: soil"), At(5), static_cast<int32>(EGround::Soil));
			TestEqual(TEXT("track: soil"), At(6), static_cast<int32>(EGround::Soil));
			TestEqual(TEXT("a hedge's cell: none"), At(7), static_cast<int32>(EGround::None));
			TestEqual(TEXT("off the map: none"), static_cast<int32>(GroundUnder(&*Grid, FVector2f(-1.f, 1.f))), static_cast<int32>(EGround::None));
			TestEqual(TEXT("past the far edge: none"), static_cast<int32>(GroundUnder(&*Grid, FVector2f(130.f, 1.f))),
				static_cast<int32>(EGround::None));
		}
		TestEqual(TEXT("the look-dev plain: soil"), static_cast<int32>(GroundUnder(nullptr, FVector2f(5.f, 5.f))),
			static_cast<int32>(EGround::Soil));
	}

	// The built material (tools/unreal/setup_plate_marks.py), when this project has it.
	const UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, MarkMaterialPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Material)
	{
		AddInfo(TEXT("SKIPPED the material check: M_PlateScuff is not in this project (CI has no Content)"));
		return true;
	}
	const UMaterial* Base = Material->GetMaterial();
	TestTrue(TEXT("opaque"), Base && Base->BlendMode == BLEND_Opaque);
	TestFalse(TEXT("one-sided"), Base && Base->IsTwoSided());
	return true;
}

#endif
