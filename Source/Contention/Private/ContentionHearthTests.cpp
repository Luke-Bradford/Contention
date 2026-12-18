#include "Algo/Reverse.h"
#include "ContentionBuildingMesh.h"
#include "ContentionHearth.h"
#include "ContentionRuinFire.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Hearth;Quit" -unattended
// -nullrhi -nosplash -log
// #1105: Codex's window fire and fallen-roof fire as bound (ContentionHearth: hearth.py's reference rules mirrored, the compiled
// hearth.json and gable.json), and the procedural windows' real frames they stand on (ContentionBuildingMesh::FWindowFrame).

using namespace ContentionHearth;

namespace
{
// A two-storey house, 22 x 12 m, 7 m to the eaves, a door on the south side and an entry window on the north.
ContentionBuildingMesh::FBuildingSpec House(int32 State)
{
	using namespace ContentionBuildingMesh;
	FBuildingSpec S;
	S.Id = TEXT("hearth_house");
	S.Look = TEXT("house_rendered");
	S.Polygon = {{476, 460}, {498, 460}, {498, 472}, {476, 472}};
	S.HeightM = 7.f;
	S.Floors = 2;
	S.StoreyM = 3.5f;
	S.Seed = 11;
	S.State = State;
	S.FloorsKept = 2;
	S.Entrances = {{ESide::S, TEXT("door"), FIntPoint(243, 229)}, {ESide::N, TEXT("entry_window"), FIntPoint(240, 236)}};
	return S;
}

// The pane's half width along its facade (hearth.py panel(): the window and min(side, 0.6) each side).
float PaneHalf(const ContentionBuildingMesh::FWindowFrame& F)
{
	return F.WidthM / 2 + FMath::Min(F.SideM, PaneSideMaxM);
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHearthTableTest, "Contention.Hearth.Table",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHearthTableTest::RunTest(const FString&)
{
	// The packs the table was written from (tools/unreal/hearth_table.py checks them against the release pins).
	TestEqual(TEXT("hearth.json"), FString(HearthSha256()), FString(TEXT("c244d81ce4e6f9b193855f7922d9aa89da233c725e45861e96a2fa370f49a349")));
	TestEqual(TEXT("gable.json"), FString(GableSha256()), FString(TEXT("26699ab37db9b90b7912260070e12fcbe7537347f8934a4d1816fe50d213858e")));
	TestEqual(TEXT("64 frames of window flux"), HearthFlux().Num(), 64);
	TestEqual(TEXT("64 frames of roof flux"), GableFlux().Num(), 64);
	TestEqual(TEXT("24 fps"), HearthFps(), 24.f);
	// FirstTile: the soot-mask tile of a piece's first opening, the openings in ruin_fire.json order, so tile first + i is opening i.
	TestEqual(TEXT("the first piece's first tile"), FirstTile(TEXT("r14_brick_breach_2m_a")), 1);
	TestEqual(TEXT("a two-opening piece"), FirstTile(TEXT("r14_brick_wall_1m_2f_crest_b")), 9);
	TestEqual(TEXT("the last piece"), FirstTile(TEXT("r14_stone_wall_4m_3f_stump_b")), 252);
	TestEqual(TEXT("a roof piece has none"), FirstTile(TEXT("r14_brick_roof_sagged")), 0);
	const ContentionRuinFire::FPiece* Two = ContentionRuinFire::FindPiece(TEXT("r14_brick_wall_1m_2f_crest_a"));
	if (TestNotNull(TEXT("the #1073 record of a two-opening piece"), Two))
	{
		TestEqual(TEXT("its next piece starts after its openings"), FirstTile(TEXT("r14_brick_wall_1m_2f_crest_b")),
			FirstTile(TEXT("r14_brick_wall_1m_2f_crest_a")) + Two->Openings.Num());
	}
	// The wall slot only: the dust skirt and anything else keep their material.
	TestEqual(TEXT("a kit wall slot"), StreakMaterialPath(TEXT("M_Ruin_brick")), FString(TEXT("/Game/Fx/Hearth/M_Streak_brick.M_Streak_brick")));
	TestTrue(TEXT("the dust skirt"), StreakMaterialPath(TEXT("M_Ruin_brick_Dust")).IsEmpty());
	TestTrue(TEXT("another material"), StreakMaterialPath(TEXT("M_Surface")).IsEmpty());
	TestTrue(TEXT("an unknown family"), StreakMaterialPath(TEXT("M_Ruin_glass")).IsEmpty());
	// The templates: regular single-bay kit openings, stable per window.
	TestTrue(TEXT("templates"), TemplateCount() > 0);
	const FTemplate& T = TemplateFor(12, 7);
	TestTrue(TEXT("a template's tile is a mask tile"), T.Tile >= 1 && T.Tile < 256);
	TestTrue(TEXT("its opening sits in a single bay"), T.XM >= 1.f && T.XM <= 3.15f && T.TopM < 6.f);
	TestEqual(TEXT("the same window, the same template"), TemplateFor(12, 7).Tile, T.Tile);
	// The fallen roofs: six pieces, tiles 0..5.
	TestEqual(TEXT("six roof contacts"), GableContactCount(), 6);
	const FGableContact* Sagged = FindContact(TEXT("r14_brick_roof_sagged"));
	if (TestNotNull(TEXT("the brick sagged roof"), Sagged))
	{
		TestEqual(TEXT("its tile"), Sagged->Tile, 1);
		TestTrue(TEXT("its volume centre"), Sagged->CentreM.Equals(FVector(-1.04, 0.0, 0.45), 1e-4));
		TestTrue(TEXT("its first fuel point"), Sagged->SourcesM[0][0].Equals(FVector(-0.91, -0.8096, 0.2273), 1e-4));
	}
	TestNull(TEXT("a wall is not a roof"), FindContact(TEXT("r14_brick_wall_1m_2f_crest_a")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHearthShapesTest, "Contention.Hearth.Shapes",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHearthShapesTest::RunTest(const FString&)
{
	// hearth.py bounds() of a measured opening (r14_brick_breach_2m_a's: 1.0125, 1.5375; 0.525 x 0.675 m).
	FCube Box;
	TestTrue(TEXT("an opening has a box"), Bounds({1.0125f, 1.5375f, 0.525f, 0.675f}, Box));
	TestTrue(TEXT("35 mm inside the wall, half its depth further"), Box.CentreM.Equals(FVector(1.0125, -0.035 - 0.5 * 0.33075, 1.5375), 1e-4));
	TestTrue(TEXT("its size"), Box.SizeM.Equals(FVector(1.536 * 0.525, 0.33075, 1.536 * 0.675 / 1.12), 1e-4));
	TestFalse(TEXT("no box for an empty span"), Bounds({1.f, 1.f, 0.f, 1.f}, Box));
	TestTrue(TEXT("a tall opening"), Bounds({0.f, 2.f, 2.f, 3.f}, Box));
	TestEqual(TEXT("the depth is capped at 0.68 m"), static_cast<float>(Box.SizeM.Y), 0.68f, 1e-5f);
	// The cube's transform: every corner of the local box lands where the piece's own transform puts it (rotation and a
	// non-uniform, mirrored scale included).
	const FTransform Piece(FRotator(0.f, -37.f, 4.f), FVector(1200.f, -800.f, 35.f), FVector(1.2f, -0.9f, 1.1f));
	Bounds({1.0125f, 1.5375f, 0.525f, 0.675f}, Box);
	const FTransform Cube = CubeToWorld(Box, Piece);
	for (const FVector Corner : {FVector(50, 50, 50), FVector(-50, 50, -50), FVector(50, -50, 50), FVector(-50, -50, -50)})
	{
		const FVector Local = Box.CentreM * 100.0 + Corner * Box.SizeM;
		TestTrue(TEXT("a corner through the piece"), Cube.TransformPosition(Corner).Equals(Piece.TransformPosition(Local), 0.01));
	}
	// hearth.py panel(1.2, 1.4, 0.5, 1.6).
	FPane P;
	TestTrue(TEXT("a pane"), Panel(1.2f, 1.4f, 0.5f, 1.6f, P));
	TestTrue(TEXT("its size: the window and its margins, at most 0.6 m and 2.2 m"), P.Cube.SizeM.Equals(FVector(2.2, 0.68, 3.0), 1e-4));
	TestTrue(TEXT("its face 24 mm out of the wall plane, its foot at the sill"), P.Cube.CentreM.Equals(FVector(0.0, 0.024 - 0.34, 1.5), 1e-4));
	TestEqual(TEXT("width ratio"), P.WidthRatio, 1.2f / 2.2f, 1e-5f);
	TestEqual(TEXT("height ratio"), P.HeightRatio, 1.4f / 3.0f, 1e-5f);
	TestFalse(TEXT("no pane with a negative margin"), Panel(1.2f, 1.4f, -0.1f, 1.f, P));
	TestTrue(TEXT("margins clamp"), Panel(1.f, 1.f, 5.f, 9.f, P) && P.Cube.SizeM.Equals(FVector(2.2, 0.49, 3.2), 1e-4));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHearthPayloadTest, "Contention.Hearth.Payload",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHearthPayloadTest::RunTest(const FString&)
{
	// The flux: frame values at their phases, linear between, wrapping.
	const TConstArrayView<float> Flux = HearthFlux();
	TestEqual(TEXT("phase 0"), Sample(Flux, 0.f), Flux[0], 1e-6f);
	TestEqual(TEXT("halfway to frame 1"), Sample(Flux, 0.5f / 64.f), 0.5f * (Flux[0] + Flux[1]), 1e-5f);
	TestEqual(TEXT("past the last frame wraps to the first"), Sample(Flux, 63.5f / 64.f), 0.5f * (Flux[63] + Flux[0]), 1e-5f);
	TestEqual(TEXT("a negative phase"), Sample(Flux, -0.25f), Sample(Flux, 0.75f), 1e-5f);
	// hearth.py payload(index, 20, 2, [None, (0.25, 1, 6)]).
	float Out[WallFloats];
	TArray<FFlame> Flames;
	TArray<TOptional<FSource>> Sources;
	Sources.SetNum(2);
	Sources[1] = TOptional<FSource>(FSource{0.25f, 1.f, 6.f});
	TestTrue(TEXT("a burning group"), Payload(20.f, 2, Sources, Out, Flames));
	TestEqual(TEXT("an absent bay has no coat"), Out[0], 0.f);
	TestEqual(TEXT("coat: the smoke's 0.18 and half the flame's 0.82, shaded by the offset"), Out[1], (0.18f + 0.82f * 0.5f) * (0.86f + 0.14f * 0.25f), 1e-5f);
	TestEqual(TEXT("heat: the level times the flux at the phase (0.25 + 20 x 24 / 64) % 1"), Out[Slots + 1], Flux[48], 1e-5f);
	if (TestEqual(TEXT("one flame"), Flames.Num(), 1))
	{
		TestEqual(TEXT("in slot 1"), Flames[0].Slot, 1);
		TestEqual(TEXT("its cycle"), Flames[0].Cycle, 0.75f, 1e-5f);
		TestEqual(TEXT("not mirrored (offset under 0.5)"), Flames[0].Mirror, 0.f);
	}
	// Stage 3: flames, no deposit or edge light; stages 0 and 4 clear without reading anything; refusals as hearth.py raises.
	TestTrue(TEXT("stage 3"), Payload(20.f, 3, Sources, Out, Flames));
	TestTrue(TEXT("stage 3 lays no soot"), Out[1] == 0.f && Out[Slots + 1] == 0.f && Flames.Num() == 1);
	TArray<TOptional<FSource>> Bad;
	Bad.Emplace(FSource{0.f, 1.f, 30.f});
	TestTrue(TEXT("stage 4 clears whatever the slots say"), Payload(-1.f, 4, Bad, Out, Flames) && Out[0] == 0.f && Flames.IsEmpty());
	TestFalse(TEXT("a window alight before ignition"), Payload(20.f, 2, Bad, Out, Flames));
	Bad[0] = TOptional<FSource>(FSource{0.f, 1.f, 20.0005f});
	TestTrue(TEXT("within the clock's rounding"), Payload(20.f, 2, Bad, Out, Flames));
	Bad[0] = TOptional<FSource>(FSource{0.f, 1.5f, 1.f});
	TestFalse(TEXT("a level over 1"), Payload(20.f, 2, Bad, Out, Flames));
	TestFalse(TEXT("a stage out of range"), Payload(20.f, 5, Sources, Out, Flames));
	Bad.Init(TOptional<FSource>(FSource{}), Slots + 1);
	TestFalse(TEXT("more openings than slots"), Payload(20.f, 1, Bad, Out, Flames));
	// A smoking, unlit window: the faint stage 1 deposit only.
	Sources.Reset();
	Sources.Emplace(FSource{0.f, 0.f, 0.f});
	TestTrue(TEXT("a smoking window"), Payload(8.f, 1, Sources, Out, Flames));
	TestEqual(TEXT("its faint deposit"), Out[0], 0.18f * 0.5f * 0.86f, 1e-5f);
	TestTrue(TEXT("no heat, no flame"), Out[Slots] == 0.f && Flames.IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHearthClockTest, "Contention.Hearth.Clock",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHearthClockTest::RunTest(const FString&)
{
	// When a window lit agrees with WindowAlight's order over LevelsAt's flame share: alight just after, not just before.
	const ContentionBuildingFire::FLook Look;
	constexpr float Untenable = 30.f;
	constexpr uint32 Seed = 0xF1BE1234u;
	int32 Early = 0;
	for (int32 W = 0; W < 64; ++W)
	{
		const float At = LitAtS(Seed, W, Look, Untenable);
		TestTrue(TEXT("lit within stage 1, or at stage 2"), At >= 0.f && At <= Untenable);
		if (At < Untenable)
		{
			++Early;
			auto Share = [&](float AgeS) {
				return ContentionBuildingFire::LevelsAt(ContentionBuildingFire::StageBurning, AgeS, Look).FlameShare;
			};
			TestTrue(TEXT("alight just after"), ContentionBuildingFire::WindowAlight(Seed, W, Share(At + 0.01f)));
			TestFalse(TEXT("dark just before"), At > 0.01f && ContentionBuildingFire::WindowAlight(Seed, W, Share(At - 0.01f)));
		}
		// Its source: elapsed from then; an unlit window smokes with level and elapsed 0; never alight longer than the fire.
		const FSource Lit = SourceAt(Seed, W, At + 5.f, true, 0.7f, Look, Untenable);
		TestEqual(TEXT("seconds alight"), Lit.ElapsedS, 5.f, 1e-4f);
		TestEqual(TEXT("its level"), Lit.Level, 0.7f);
		TestTrue(TEXT("its phase offset"), Lit.Offset >= 0.f && Lit.Offset < 1.f && Lit.Offset == PhaseOffset(Seed, W));
		const FSource Dark = SourceAt(Seed, W, At + 5.f, false, 0.7f, Look, Untenable);
		TestTrue(TEXT("unlit"), Dark.Level == 0.f && Dark.ElapsedS == 0.f);
		TestTrue(TEXT("never before ignition"), SourceAt(Seed, W, 0.5f, true, 1.f, Look, Untenable).ElapsedS <= 0.5f);
	}
	TestTrue(TEXT("about a third light in stage 1 (FirstFlameShare 0.3)"), Early > 8 && Early < 32);
	// The gable's phase: game seconds x 24 / 64 plus a stable offset, so a second later it has moved 0.375.
	const float A = GableCycle(100.f, Seed, 1), B = GableCycle(101.f, Seed, 1);
	TestTrue(TEXT("in [0, 1)"), A >= 0.f && A < 1.f);
	TestEqual(TEXT("24 frames of 64 a second"), FMath::Fmod(B - A + 1.f, 1.f), 0.375f, 1e-3f);
	TestEqual(TEXT("stable"), GableCycle(100.f, Seed, 1), A);
	TestTrue(TEXT("bays differ"), GableCycle(100.f, Seed, 0) != A || GableMirror(Seed, 0) != GableMirror(Seed, 1));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHearthBaysTest, "Contention.Hearth.Bays",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHearthBaysTest::RunTest(const FString&)
{
	// One to three separated bays inside the standing footprint, in drawn order.
	const TArray<FVector2f> Poly = {{0, 0}, {10, 0}, {10, 6}, {0, 6}};
	TestTrue(TEXT("inside"), Inside(Poly, {5, 3}));
	TestFalse(TEXT("outside"), Inside(Poly, {11, 3}));
	TArray<FVector2f> Reversed = Poly;
	Algo::Reverse(Reversed);
	TestTrue(TEXT("either winding"), Inside(Reversed, {5, 3}));
	const TArray<FVector2f> Centres = {{2, 3}, {2.3f, 3.2f}, {12, 3}, {5, 3}, {7, 3}, {9, 3}};
	const TArray<int32> Kept = KeepBays(Poly, Centres);
	TestTrue(TEXT("a duplicate and an outside bay skipped, three kept"), Kept == TArray<int32>({0, 3, 4}));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHearthFramesTest, "Contention.Hearth.Frames",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHearthFramesTest::RunTest(const FString&)
{
	using namespace ContentionBuildingMesh;
	// Every window the procedural mesh draws is a frame (the entry window too), on its own facade; its pane never reaches a door, a
	// facade's end or a neighbouring window's pane, nor over the next tier's sill or the eaves.
	for (const int32 State : {StateIntact, StateLight})
	{
		const FBuildingSpec Spec = House(State);
		FBuildingResult Out;
		if (!TestTrue(TEXT("built"), BuildBuilding(Spec, Out)))
		{
			return false;
		}
		int32 Entry = 0;
		for (const FWindowFrame& F : Out.Frames)
		{
			Entry += F.bEntry ? 1 : 0;
		}
		TestEqual(TEXT("one entry window"), Entry, 1);
		TestEqual(TEXT("a frame per window drawn"), Out.Frames.Num(), Out.Windows + Entry);
		for (int32 I = 0; I < Out.Frames.Num(); ++I)
		{
			const FWindowFrame& F = Out.Frames[I];
			TestTrue(TEXT("on a corner of the footprint"), Spec.Polygon.ContainsByPredicate([&](const FVector2f& P) { return FVector2f::Distance(P, F.A) < 1e-3f; }));
			const float Length = [&] {
				for (int32 K = 0; K < Spec.Polygon.Num(); ++K)
				{
					const FVector2f B = Spec.Polygon[K];
					if (FVector2f::Distance(B, F.A) > 1e-3f && FMath::Abs(FVector2f::DotProduct(B - F.A, F.U) - FVector2f::Distance(B, F.A)) < 1e-3f)
					{
						return FVector2f::Distance(B, F.A); // the facade's other end, straight along U
					}
				}
				return 0.f;
			}();
			TestTrue(TEXT("its pane stays on its facade"), F.AlongM - PaneHalf(F) >= -1e-3f && F.AlongM + PaneHalf(F) <= Length + 1e-3f);
			TestTrue(TEXT("never a negative margin"), F.SideM >= 0.f && F.AboveM >= 0.f);
			if (F.SillM + F.HeightM <= Spec.HeightM) // not an attic window in the gable
			{
				TestTrue(TEXT("its pane stops under the eaves"), F.SillM + F.HeightM + FMath::Min(F.AboveM, PaneAboveMaxM) <= Spec.HeightM - 0.15f + 1e-3f);
			}
			// The door on the south facade (cell 243: its centre 487 m east, 1 m wide).
			if (FMath::IsNearlyEqual(F.N.Y, -1.f, 1e-3f) && F.SillM < 2.1f)
			{
				const float DoorAlong = FVector2f::DotProduct(FVector2f(487.f, 460.f) - F.A, F.U);
				TestTrue(TEXT("no pane over the door"), FMath::Abs(F.AlongM - DoorAlong) >= PaneHalf(F) + 0.5f - 1e-3f);
			}
			for (int32 K = 0; K < Out.Frames.Num(); ++K)
			{
				const FWindowFrame& G = Out.Frames[K];
				if (K == I || FVector2f::Distance(G.A, F.A) > 1e-3f)
				{
					continue;
				}
				const bool bSameTier = G.SillM < F.SillM + F.HeightM && F.SillM < G.SillM + G.HeightM;
				if (bSameTier)
				{
					TestTrue(TEXT("neighbouring panes do not overlap"), FMath::Abs(F.AlongM - G.AlongM) >= PaneHalf(F) + PaneHalf(G) - 1e-3f);
				}
				else if (G.SillM > F.SillM && FMath::Abs(F.AlongM - G.AlongM) < (F.WidthM + G.WidthM) / 2)
				{
					TestTrue(TEXT("a pane stops under the sill above"), F.SillM + F.HeightM + FMath::Min(F.AboveM, PaneAboveMaxM) <= G.SillM - 0.08f + 1e-3f);
				}
			}
		}
	}
	// A gable's attic window on a narrow house (6 m gable ends: house_rendered's pitch, 40 deg now, rises 3 tan 40 = 2.5 m over the
	// eaves): its pane's top corners stay 15 cm under both roof lines, with some wall left beside it.
	FBuildingSpec Narrow = House(StateIntact);
	Narrow.Polygon = {{476, 460}, {486, 460}, {486, 466}, {476, 466}};
	Narrow.Entrances = {};
	FBuildingResult NarrowOut;
	if (TestTrue(TEXT("the narrow house"), BuildBuilding(Narrow, NarrowOut)))
	{
		const float HalfGable = 3.f, Rise = HalfGable * FMath::Tan(FMath::DegreesToRadians(RoofPitchDeg(Narrow)));
		TestTrue(TEXT("a gable tall enough for an attic window"), Rise > 1.8f);
		int32 Attic = 0;
		for (const FWindowFrame& F : NarrowOut.Frames)
		{
			if (F.SillM < Narrow.HeightM)
			{
				continue;
			}
			++Attic;
			const float Top = F.SillM + F.HeightM + FMath::Min(F.AboveM, PaneAboveMaxM);
			for (const float Corner : {F.AlongM - PaneHalf(F), F.AlongM + PaneHalf(F)})
			{
				const float Roof = Narrow.HeightM + Rise * FMath::Min(Corner, 2.f * HalfGable - Corner) / HalfGable;
				TestTrue(TEXT("an attic pane stays under the roof lines"), Top <= Roof - 0.15f + 1e-3f);
			}
			TestTrue(TEXT("with wall beside it and over it"), F.SideM > 0.f && F.AboveM > 0.f);
		}
		TestEqual(TEXT("an attic window in each gable"), Attic, 2);
	}
	// The kit body under a kit and the procedural ruin draw their windows as frames too.
	FBuildingSpec Kit = House(StateStructural);
	Kit.bKitRuin = true;
	Kit.KitBodyM = 3.5f;
	FBuildingResult KitOut;
	TestTrue(TEXT("the kit body"), BuildBuilding(Kit, KitOut) && KitOut.Windows > 0 && KitOut.Frames.Num() == KitOut.Windows);
	FBuildingSpec Shell = House(StateStructural);
	Shell.FloorsKept = 1;
	FBuildingResult ShellOut;
	TestTrue(TEXT("the procedural ruin"), BuildBuilding(Shell, ShellOut) && ShellOut.Frames.Num() == ShellOut.Windows);
	// bNoSoot: no rectangular soot panel (the wall surface's quads shaded 0.12) over the light-damage windows.
	auto SootVerts = [](const FBuildingResult& R) {
		int32 N = 0;
		if (const FSurfaceMesh* Wall = R.Surfaces.Find(R.WallSurface))
		{
			for (const FLinearColor& C : Wall->Colours)
			{
				N += FMath::IsNearlyEqual(C.R, 0.12f, 1e-4f) ? 1 : 0;
			}
		}
		return N;
	};
	FBuildingResult Sooty, Clean;
	FBuildingSpec Light = House(StateLight);
	BuildBuilding(Light, Sooty);
	Light.bNoSoot = true;
	BuildBuilding(Light, Clean);
	TestTrue(TEXT("light damage draws soot panels"), SootVerts(Sooty) > 0);
	TestEqual(TEXT("a building burning with Codex's soot draws none"), SootVerts(Clean), 0);
	TestEqual(TEXT("and the same windows"), Clean.Frames.Num(), Sooty.Frames.Num());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHearthMaterialsTest, "Contention.Hearth.Materials",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHearthMaterialsTest::RunTest(const FString&)
{
	// The materials setup_hearth.py builds, when this project has them: each reads its floats as Codex's table orders them.
	const TCHAR* Paths[] = {HoleMaterialPath, PaneMaterialPath, GableMaterialPath, TEXT("/Game/Fx/Hearth/M_Streak_brick.M_Streak_brick")};
	for (const TCHAR* Path : Paths)
	{
		UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!M)
		{
			AddInfo(FString::Printf(TEXT("material checks skipped: no %s in this project (tools/unreal/setup_hearth.py not run here)"), Path));
			continue;
		}
		TArray<FMaterialParameterInfo> Infos;
		TArray<FGuid> Ids;
		M->GetAllScalarParameterInfo(Infos, Ids);
		TSet<FString> Names;
		for (const FMaterialParameterInfo& I : Infos)
		{
			Names.Add(I.Name.ToString());
		}
		const TArray<FString> Want = Path == HoleMaterialPath ? TArray<FString>{TEXT("Cycle"), TEXT("Fire"), TEXT("MirrorFire")}
			: Path == GableMaterialPath ? TArray<FString>{TEXT("Cycle"), TEXT("Fire"), TEXT("MirrorFire"), TEXT("RoofTile")}
			: Path == PaneMaterialPath ? TArray<FString>{TEXT("Cycle"), TEXT("Fire"), TEXT("MirrorFire"), TEXT("Coat"), TEXT("Heat"),
				TEXT("WidthRatio"), TEXT("HeightRatio"), TEXT("MarkTile"), TEXT("TemplateX"), TEXT("TemplateTop")}
										: TArray<FString>{FirstTileParameter, WindowCountParameter, TEXT("Coat0"), TEXT("Heat4")};
		for (const FString& Name : Want)
		{
			TestTrue(FString::Printf(TEXT("%s reads %s"), Path, *Name), Names.Contains(Name));
		}
	}
	return true;
}

#endif
