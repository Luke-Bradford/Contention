#include "ContentionRuinFire.h"
#include "ContentionRuinKit.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.RuinFire;Quit" -unattended
// -nullrhi -nosplash -log
// Codex's burnt ruin (#1073, tools/art/court/RUIN_FIRE.md): the compiled table, the burnt material for a kit slot, and the window
// fire's anchors in a piece's openings.

using namespace ContentionRuinFire;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionRuinFireTableTest, "Contention.RuinFire.Table",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionRuinFireTableTest::RunTest(const FString&)
{
	// The release pinned in tools/art/court/ruin_fire_release.json: 174 wall and breach pieces, 255 openings.
	TestEqual(TEXT("table from the pinned ruin_fire.json"), FString(IndexSha256()),
		FString(TEXT("10986c43b030b16b67e794b4896fcd1a46fabb2f7105182528284e5070fb7944")));
	TestEqual(TEXT("174 pieces"), PieceCount(), 174);
	TestEqual(TEXT("255 openings"), OpeningCount(), 255);
	const FPiece* Breach = FindPiece(TEXT("r14_brick_breach_2m_a"));
	if (TestNotNull(TEXT("brick 2 m breach a has a record"), Breach))
	{
		TestEqual(TEXT("its tile"), Breach->Tile, 1);
		if (TestEqual(TEXT("one opening"), Breach->Openings.Num(), 1))
		{
			TestEqual(TEXT("x"), Breach->Openings[0].XM, 1.0125f);
			TestEqual(TEXT("z"), Breach->Openings[0].ZM, 1.5375f);
			TestEqual(TEXT("width"), Breach->Openings[0].SpanWM, 0.525f);
			TestEqual(TEXT("height"), Breach->Openings[0].SpanHM, 0.675f);
		}
	}
	const FPiece* Solid = FindPiece(TEXT("r14_render_wall_4m_1f_crest_a"));
	if (TestNotNull(TEXT("a solid wall has a record"), Solid))
	{
		TestEqual(TEXT("its tile"), Solid->Tile, 99);
		TestEqual(TEXT("no openings"), Solid->Openings.Num(), 0);
	}
	// Beams, roof bays, rubble, corners: no record, tile 0.
	TestNull(TEXT("rubble has no record"), FindPiece(TEXT("r14_brick_rubble_skirt")));
	TestEqual(TEXT("no record: tile 0"), TileOf(TEXT("r14_brick_roof_burnt")), 0);
	TestEqual(TEXT("mesh name to piece id"), FString(PieceIdOfMesh(TEXT("SM_r14_brick_breach_2m_a"))), FString(TEXT("r14_brick_breach_2m_a")));
	TestEqual(TEXT("a bare id stays"), FString(PieceIdOfMesh(TEXT("r14_brick_breach_2m_a"))), FString(TEXT("r14_brick_breach_2m_a")));
	TestEqual(TEXT("tile from a mesh name"), TileOf(PieceIdOfMesh(TEXT("SM_r14_brick_breach_2m_b"))), 2);
	// The plan's ids are the table's: every wall and breach id the ruin kit can place in a 1-floor brick wall has a record.
	TestNotNull(TEXT("WallId is a table id"), FindPiece(ContentionRuinKit::WallId(ContentionRuinKit::EFamily::Brick, 4, 1, TEXT("crest"), 'a')));
	TestNotNull(TEXT("BreachId is a table id"), FindPiece(ContentionRuinKit::BreachId(ContentionRuinKit::EFamily::Stone, 4, 'b', false)));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionRuinFireMaterialTest, "Contention.RuinFire.Material",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionRuinFireMaterialTest::RunTest(const FString&)
{
	TestEqual(TEXT("render"), BurntMaterialPath(TEXT("M_Ruin_render")),
		FString(TEXT("/Game/Environment/Ruins/Burnt/M_BurntRuin_render.M_BurntRuin_render")));
	TestEqual(TEXT("brick residue keeps _Dust"), BurntMaterialPath(TEXT("M_Ruin_brick_Dust")),
		FString(TEXT("/Game/Environment/Ruins/Burnt/M_BurntRuin_brick_Dust.M_BurntRuin_brick_Dust")));
	TestEqual(TEXT("stone"), BurntMaterialPath(TEXT("M_Ruin_stone")),
		FString(TEXT("/Game/Environment/Ruins/Burnt/M_BurntRuin_stone.M_BurntRuin_stone")));
	// Anything else keeps the tint or flat fallback.
	for (const TCHAR* Other : {TEXT("M_Surface"), TEXT("M_Ruin_timber"), TEXT("M_Ruin_"), TEXT("M_Ruin_brick_Dirt"), TEXT("MI_Ruin_brick"),
			 TEXT("M_BurntRuin_brick"), TEXT("M_RuinDecal_soot_plume"), TEXT("")})
	{
		TestTrue(FString::Printf(TEXT("no burnt material for '%s'"), Other), BurntMaterialPath(Other).IsEmpty());
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionRuinFireAnchorTest, "Contention.RuinFire.Anchors",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionRuinFireAnchorTest::RunTest(const FString&)
{
	// RUIN_FIRE.md step 4: (100 x, -5, 100 z) cm, z +/- a quarter of the smaller span (smoke up, the flame's base down).
	const FOpening O{1.f, 1.5f, 0.6f, 1.2f};
	TestEqual(TEXT("smoke: a quarter of the width up, 5 cm in"), OpeningLocalCm(O, EEmit::Smoke), FVector(100.f, -5.f, 165.f));
	TestEqual(TEXT("flame: a quarter of the width down"), OpeningLocalCm(O, EEmit::Flame), FVector(100.f, -5.f, 135.f));
	const FOpening Low{0.5f, 1.f, 1.2f, 0.4f};
	TestEqual(TEXT("the smaller span is the height here"), OpeningLocalCm(Low, EEmit::Smoke).Z, 110.0);

	// Through the instance transform, scale applied once: a wall turned to face -X (its +Y exterior turned 90 degrees), scaled
	// 1.5 along the wall and 1.2 up, standing at (1000, 2000, 300).
	const FTransform Xf(FRotator(0.f, 90.f, 0.f), FVector(1000.f, 2000.f, 300.f), FVector(1.5f, 1.f, 1.2f));
	const FAnchor A = OpeningAnchor(O, Xf);
	// Local (100, -5, 165) scaled (150, -5, 198), yawed 90: x' = -y, y' = x.
	TestTrue(TEXT("smoke point"), A.SmokeAt.Equals(FVector(1005.f, 2150.f, 498.f), 0.01));
	TestTrue(TEXT("flame point"), A.FlameAt.Equals(FVector(1005.f, 2150.f, 462.f), 0.01));
	TestTrue(TEXT("out: the exterior +Y turned"), A.Out.Equals(FVector(-1.f, 0.f, 0.f), 1e-4));
	// Mirrored across the wall (Y scale -1): the exterior and the 5 cm recess flip with it; mirrored along it (X scale -1): not.
	const FAnchor AcrossWall = OpeningAnchor(O, FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector(1.f, -1.f, 1.f)));
	TestTrue(TEXT("mirrored across the wall: out flips"), AcrossWall.Out.Equals(FVector(0.f, -1.f, 0.f), 1e-4));
	TestTrue(TEXT("mirrored across the wall: still 5 cm inside"), AcrossWall.FlameAt.Equals(FVector(100.f, 5.f, 135.f), 0.01));
	const FAnchor AlongWall = OpeningAnchor(O, FTransform(FRotator::ZeroRotator, FVector::ZeroVector, FVector(-1.f, 1.f, 1.f)));
	TestTrue(TEXT("mirrored along the wall: out stays"), AlongWall.Out.Equals(FVector(0.f, 1.f, 0.f), 1e-4));
	// The lookup by view is case-insensitive like the map's keys, and needs no exact-length match from the caller's buffer.
	TestNotNull(TEXT("lookup from a sub-view"), FindPiece(FStringView(TEXT("r14_brick_breach_2m_a_extra")).LeftChop(6)));

	// A building's kit groups: openings in group, instance and opening order; a solid wall counts as kit walls but adds none;
	// rubble and roofs are not walls.
	TArray<FKitGroup> Groups;
	Groups.Add({TEXT("r14_brick_rubble_skirt"), {FTransform::Identity}});
	TArray<FAnchor> Out;
	TestFalse(TEXT("rubble alone: not kit walls"), KitAnchors(Groups, Out));
	TestEqual(TEXT("rubble alone: no anchors"), Out.Num(), 0);
	Groups.Add({TEXT("r14_render_wall_4m_1f_crest_a"), {FTransform::Identity, FTransform(FVector(400.f, 0.f, 0.f))}});
	TestTrue(TEXT("a solid wall: kit walls"), KitAnchors(Groups, Out));
	TestEqual(TEXT("a solid wall: no guessed window"), Out.Num(), 0);
	Groups.Add({TEXT("r14_brick_breach_2m_a"), {FTransform(FVector(0.f, 0.f, 0.f)), FTransform(FVector(1000.f, 0.f, 0.f))}});
	TestTrue(TEXT("with a breach: kit walls"), KitAnchors(Groups, Out));
	if (TestEqual(TEXT("one opening per breach instance"), Out.Num(), 2))
	{
		TestTrue(TEXT("instance order"), Out[0].FlameAt.X < Out[1].FlameAt.X);
		TestEqual(TEXT("1.0125 m along"), Out[0].FlameAt.X, 101.25, 0.01);
	}
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
