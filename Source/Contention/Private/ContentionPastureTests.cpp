#include "Algo/Reverse.h"
#include "ContentionCoords.h"
#include "ContentionDressing.h"
#include "ContentionGroundMask.h"
#include "ContentionPasture.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "simcore/data.h"
#include "simcore/map.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>/Contention.uproject -ExecCmds="Automation RunTests Contention.Pasture;Quit" -unattended
// -nullrhi -nosplash -log
// Field entrances and cut pasture (#1188): turnouts from a field's edge, their wheel paths, the traffic mask, the plant pass's
// rules, spacing across bucket and axis edges, the lean, the wetness grid, and Brodek Vale's own turnouts.

using namespace ContentionPasture;

namespace
{
TArray<FVector2f> Square(float X0, float Y0, float X1, float Y1) { return {{X0, Y0}, {X1, Y0}, {X1, Y1}, {X0, Y1}}; }

FPolyline Line(std::initializer_list<FVector2f> Pts, float Half)
{
	FPolyline L;
	L.Pts = Pts;
	L.HalfWidthM = Half;
	return L;
}

// A 100 m square field (0..100) with a lane along its south side (centre y = -3, 1 m half width) and a hedge on that side with a
// GapM gap centred on x = 50; the other three sides hedged.
struct FGatedField
{
	TArray<TArray<FVector2f>> Fields;
	TArray<FPolyline> Ways, Hedges;
	explicit FGatedField(float GapM, float Shift = 0.f)
	{
		Fields.Add(Square(Shift, Shift, Shift + 100.f, Shift + 100.f));
		Ways.Add(Line({{Shift - 30.f, Shift - 3.f}, {Shift + 130.f, Shift - 3.f}}, 1.f));
		const float H = 1.f;
		Hedges.Add(Line({{Shift, Shift}, {Shift + 50.f - GapM * 0.5f - H, Shift}}, H));
		Hedges.Add(Line({{Shift + 50.f + GapM * 0.5f + H, Shift}, {Shift + 100.f, Shift}}, H));
		Hedges.Add(Line({{Shift + 100.f, Shift}, {Shift + 100.f, Shift + 100.f}, {Shift, Shift + 100.f}, {Shift, Shift}}, H));
	}
};

FSite Flat(ELand Land, float Moisture = 0.05f)
{
	FSite S;
	S.Land = Land;
	S.Moisture = Moisture;
	return S;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPastureTurnoutsTest, "Contention.Pasture.Turnouts",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPastureTurnoutsTest::RunTest(const FString&)
{
	// A 14 m gap in the hedge beside the lane is one gateway, in its middle, facing into the field, reached from the lane.
	for (const float Shift : {0.f, -50.f}) // also across x = 0 and y = 0
	{
		const FGatedField G(14.f, Shift);
		const TArray<FTurnout> T = FindTurnouts(G.Fields, G.Ways, G.Hedges);
		if (!TestEqual(*FString::Printf(TEXT("one gateway (shift %.0f)"), Shift), T.Num(), 1))
		{
			continue;
		}
		TestTrue(TEXT("in the gap's middle"), FVector2f::Distance(T[0].At, FVector2f(Shift + 50.f, Shift)) < 1.f);
		TestTrue(TEXT("facing into the field (north)"), T[0].In.Equals(FVector2f(0.f, 1.f), 1e-4f));
		TestTrue(TEXT("its lane point is on the lane"), FMath::IsNearlyEqual(T[0].LaneAt.Y, Shift - 3.f, 1e-3f));
		TestTrue(TEXT("the lane runs east-west there"), FMath::IsNearlyEqual(FMath::Abs(T[0].Along.X), 1.f, 1e-4f));
		// The gap is 14 m between the hedge ends' edges; the open run is the part more than HedgeClearM from either: 10 m.
		TestTrue(TEXT("width: the open run"), FMath::IsNearlyEqual(T[0].WidthM, 14.f - 2.f * HedgeClearM, 1e-3f));
		TestEqual(TEXT("field 0, way 0"), T[0].Field * 10 + T[0].Way, 0);
	}
	// Too narrow a gap (open run under MinOpenM), a field hedged all round, and a garden-sized field: none.
	{
		const FGatedField Narrow(MinOpenM + 2.f * HedgeClearM - 1.f);
		TestEqual(TEXT("an open run 1 m under MinOpenM is no gateway"), FindTurnouts(Narrow.Fields, Narrow.Ways, Narrow.Hedges).Num(), 0);
	}
	{
		FGatedField Closed(14.f);
		Closed.Hedges.Add(Line({{30.f, 0.f}, {70.f, 0.f}}, 1.f));
		TestEqual(TEXT("hedged all round"), FindTurnouts(Closed.Fields, Closed.Ways, Closed.Hedges).Num(), 0);
	}
	{
		const TArray<TArray<FVector2f>> Bed = {Square(0.f, 0.f, 50.f, 50.f)}; // 2500 m2
		TestEqual(TEXT("a garden bed"), FindTurnouts(Bed, {Line({{-10.f, -3.f}, {60.f, -3.f}}, 1.f)}, {}).Num(), 0);
	}
	// A concave field whose gateway is on a 0.3 m sliver (a tongue joined to the field by a neck at its west end): a point 0.5 m
	// inside the edge is outside the field, so the inward direction must come from the ring's winding. Either winding.
	for (const bool bReversed : {false, true})
	{
		TArray<FVector2f> Tongue = {{40.f, 0.f}, {60.f, 0.f}, {60.f, 0.3f}, {41.f, 0.3f}, {41.f, 10.f}, {100.f, 10.f}, {100.f, 100.f},
			{0.f, 100.f}, {0.f, 10.f}, {40.f, 10.f}};
		if (bReversed)
		{
			Algo::Reverse(Tongue);
		}
		const TArray<TArray<FVector2f>> Fields = {Tongue};
		const TArray<FTurnout> T = FindTurnouts(Fields, {Line({{-30.f, -3.f}, {130.f, -3.f}}, 1.f)}, {});
		if (!TestTrue(TEXT("the sliver's edge is a gateway"), T.Num() >= 1))
		{
			continue;
		}
		const bool bOnSliver = T[0].At.Y < 0.31f && T[0].At.X > 41.5f;
		TestTrue(TEXT("the gateway is on the sliver, east of the neck"), bOnSliver);
		TestTrue(*FString::Printf(TEXT("its inward direction is into the field (%s ring)"), bReversed ? TEXT("clockwise") : TEXT("anticlockwise")),
			ContentionGroundMask::PointInRing(Tongue, T[0].At + T[0].In * 0.1f));
	}
	// No hedge at all: the lane reaches the whole south edge, one run, one gateway MouthMaxM wide; no way near the other sides.
	{
		const FGatedField Open(14.f);
		const TArray<FTurnout> T = FindTurnouts(Open.Fields, Open.Ways, {});
		if (TestEqual(TEXT("an unhedged roadside: one gateway"), T.Num(), 1))
		{
			TestEqual(TEXT("capped width"), T[0].WidthM, MouthMaxM);
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPasturePathsTest, "Contention.Pasture.Paths",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPasturePathsTest::RunTest(const FString&)
{
	const FGatedField G(14.f);
	const TArray<FTurnout> T = FindTurnouts(G.Fields, G.Ways, G.Hedges);
	if (!TestEqual(TEXT("one gateway"), T.Num(), 1))
	{
		return false;
	}
	const TArray<FPath> C = CentrePaths(T[0], 7u);
	if (!TestEqual(TEXT("two turns and the run"), C.Num(), 3) || !TestTrue(TEXT("turns first"), C[0].bTurn && C[1].bTurn && !C[2].bTurn))
	{
		return false;
	}
	int32 Main = 0;
	for (int32 I = 0; I < 2; ++I)
	{
		const FPath& Turn = C[I];
		TestEqual(TEXT("a wear per point"), Turn.Wear.Num(), Turn.Pts.Num());
		// Leaves the lane on its centre line, TurnLeadM from the gateway, tangent to it, and ends at the gateway.
		TestTrue(TEXT("starts on the lane"), FMath::IsNearlyEqual(Turn.Pts[0].Y, -3.f, 1e-3f));
		TestTrue(TEXT("TurnLeadM along it"), FMath::IsNearlyEqual(FMath::Abs(Turn.Pts[0].X - T[0].LaneAt.X), TurnLeadM, 1e-3f));
		const FVector2f First = (Turn.Pts[1] - Turn.Pts[0]).GetSafeNormal();
		TestTrue(TEXT("tangent to the lane"), FMath::Abs(First.Y) < 0.05f);
		TestTrue(TEXT("ends at the gateway"), Turn.Pts.Last().Equals(T[0].At, 1e-3f));
		const FVector2f Last = (Turn.Pts.Last() - Turn.Pts[Turn.Pts.Num() - 2]).GetSafeNormal();
		TestTrue(TEXT("square to the edge at the gateway"), FVector2f::DotProduct(Last, T[0].In) > 0.98f);
		Main += Turn.Wear.Last() > 0.99f ? 1 : 0;
		TestTrue(TEXT("full or side wear at the gateway"),
			FMath::IsNearlyEqual(Turn.Wear.Last(), 1.f) || FMath::IsNearlyEqual(Turn.Wear.Last(), SideTurnWear));
		TestTrue(TEXT("fainter where it leaves the lane"), Turn.Wear[0] < Turn.Wear.Last());
	}
	TestEqual(TEXT("one main turn"), Main, 1);
	TestTrue(TEXT("the run starts at the gateway, worn"), C[2].Pts[0].Equals(T[0].At, 1e-3f) && FMath::IsNearlyEqual(C[2].Wear[0], 1.f));
	TestTrue(TEXT("and fades out FieldRunM in"), FMath::IsNearlyEqual(C[2].Wear.Last(), 0.f, 1e-4f)
		&& FMath::IsNearlyEqual(C[2].Pts.Last().Y - T[0].At.Y, FieldRunM, 0.01f));
	TestTrue(TEXT("it wanders no more than WanderM"), FMath::Abs(C[2].Pts.Last().X - T[0].At.X) <= WanderM + 1e-3f);
	// Two wheels GaugeM apart, one each side of the centre.
	for (const FPath& Centre : C)
	{
		const TArray<FPath> W = WheelPaths(Centre);
		if (!TestEqual(TEXT("two wheels"), W.Num(), 2))
		{
			continue;
		}
		for (int32 I = 0; I < Centre.Pts.Num(); I += 7)
		{
			TestTrue(TEXT("gauge apart"), FMath::IsNearlyEqual(FVector2f::Distance(W[0].Pts[I], W[1].Pts[I]), GaugeM, 1e-3f));
			TestTrue(TEXT("either side of the centre"), (W[0].Pts[I] + W[1].Pts[I]).Equals(Centre.Pts[I] * 2.f, 1e-3f));
		}
		TestEqual(TEXT("wear carried"), W[0].Wear, Centre.Wear);
	}
	// The same seed, the same paths; the other seed may pick the other main turn but keeps the geometry.
	const TArray<FPath> Again = CentrePaths(T[0], 7u);
	TestTrue(TEXT("deterministic"), Again[0].Pts == C[0].Pts && Again[0].Wear == C[0].Wear);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPastureTrafficTest, "Contention.Pasture.Traffic",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPastureTrafficTest::RunTest(const FString&)
{
	const FGatedField G(14.f, 10.f); // field 10..110, gateway near (60, 10), lane at y = 7
	FTraffic Traffic;
	Traffic.Build(G.Fields, G.Ways, G.Hedges, 3u);
	if (!TestEqual(TEXT("one gateway"), Traffic.Turnouts().Num(), 1) || !TestEqual(TEXT("six wheel paths"), Traffic.Wheels().Num(), 6))
	{
		return false;
	}
	const FPath& Run = Traffic.Centres()[2];
	const FPath& RunWheel = Traffic.Wheels()[4]; // the run's first wheel
	const FVector2f OnWheel = RunWheel.Pts[4];
	TestTrue(TEXT("on a wheel path the edge is RutHalfM away inside it"), FMath::IsNearlyEqual(Traffic.ClearM(OnWheel), -RutHalfM, 1e-3f));
	const FVector2f Crown = Run.Pts[16]; // 8 m into the field, between the wheels
	TestTrue(TEXT("the crown between the wheels is clear of both ruts"),
		FMath::IsNearlyEqual(Traffic.ClearM(Crown), GaugeM * 0.5f - RutHalfM, 0.02f));
	TestTrue(TEXT("on the lane"), Traffic.ClearM(FVector2f(0.f, 7.f)) < 0.f);
	TestEqual(TEXT("far from traffic: capped"), Traffic.ClearM(FVector2f(60.f, 80.f)), 3.f);
	// Broken turf: just outside a turn's outer wheel, not on the far field.
	const FPath& Turn = Traffic.Centres()[0];
	const FVector2f Mid = Turn.Pts[Turn.Pts.Num() / 2];
	const FVector2f Dir = (Turn.Pts[Turn.Pts.Num() / 2 + 1] - Turn.Pts[Turn.Pts.Num() / 2 - 1]).GetSafeNormal();
	const FVector2f Outside = Mid + FVector2f(-Dir.Y, Dir.X) * (GaugeM * 0.5f + RutHalfM + 0.1f);
	TestTrue(TEXT("broken turf outside a turn"), Traffic.ApronAt(Outside) > 0.4f);
	TestEqual(TEXT("none far out"), Traffic.ApronAt(FVector2f(60.f, 80.f)), 0.f);
	TestTrue(TEXT("apron by distance: crown trace, wheel full, gone past ApronM"),
		FMath::IsNearlyEqual(ApronFromCentre(0.f, 1.f), 0.3f) && FMath::IsNearlyEqual(ApronFromCentre(GaugeM * 0.5f, 1.f), 1.f)
			&& ApronFromCentre(GaugeM * 0.5f + RutHalfM + ApronM, 1.f) == 0.f);
	// The mask: a texel per MaskTexelM; a wheel's texel is near 0 in R with its wear in G; a far one 255, 0, 0.
	int32 Size = 0;
	const TArray<FColor> Mask = Traffic.Rasterise(128.f, Size);
	if (!TestEqual(TEXT("mask side"), Size, 256) || !TestEqual(TEXT("mask texels"), Mask.Num(), 256 * 256))
	{
		return false;
	}
	const auto At = [&](FVector2f P) { return Mask[FMath::FloorToInt32(P.Y / MaskTexelM) * Size + FMath::FloorToInt32(P.X / MaskTexelM)]; };
	const FColor Wheel = At(RunWheel.Pts[2]);
	TestTrue(TEXT("R: within a texel of the wheel's centre"), Wheel.R <= FMath::CeilToInt32(MaskTexelM * 0.75f / MaskReachM * 255.f));
	TestTrue(TEXT("G: worn near the gateway"), Wheel.G > 240);
	const FColor Far = At(FVector2f(60.f, 100.f));
	TestTrue(TEXT("far: R 255, G 0, B 0"), Far.R == 255 && Far.G == 0 && Far.B == 0 && Far.A == 0);
	TestTrue(TEXT("B: broken turf outside the turn"), At(Outside).B > 100);
	TestTrue(TEXT("faded at the run's end"), At(RunWheel.Pts.Last()).G < 5);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPastureShapeTest, "Contention.Pasture.Shape",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPastureShapeTest::RunTest(const FString&)
{
	// Roots off traffic and off the sim's trees, per layer, with the reason.
	for (int32 L = 0; L < 3; ++L)
	{
		const ELayer Layer = static_cast<ELayer>(L);
		FSite S = Flat(ELand::Open);
		S.ClearM = RootClearM[L] - 0.01f;
		const FShape OnTraffic = Shape(Layer, S, 0u);
		TestTrue(TEXT("root on traffic: dropped"), !OnTraffic.bKeep && OnTraffic.Drop == EDrop::Traffic);
		S.ClearM = RootClearM[L] + 0.01f;
		TestTrue(TEXT("root just clear: kept"), Shape(Layer, S, 0x8000u).bKeep);
		S.TreeM = TreeClearM[L] - 0.01f;
		const FShape OnTree = Shape(Layer, S, 0x8000u);
		TestTrue(TEXT("root on a sim tree: dropped"), !OnTree.bKeep && OnTree.Drop == EDrop::Tree);
	}
	// Grass height by land use on flat, dry ground away from traffic and hedges: cut pasture, rough open ground, marsh.
	const uint32 Top = 0xffff0000u; // H1 = 1: the full jitter (0.92 + 0.08)
	TestTrue(TEXT("field grass is cut"), FMath::IsNearlyEqual(Shape(ELayer::Grass, Flat(ELand::Field), Top).HeightScale, GrassFieldHeight, 1e-3f));
	TestTrue(TEXT("open grass is rough"), FMath::IsNearlyEqual(Shape(ELayer::Grass, Flat(ELand::Open), Top).HeightScale, GrassOpenHeight, 1e-3f));
	TestTrue(TEXT("marsh grass is long"), FMath::IsNearlyEqual(Shape(ELayer::Grass, Flat(ELand::Wet), Top).HeightScale, 1.f, 1e-3f));
	TestTrue(TEXT("wet field ground grows long"), FMath::IsNearlyEqual(Shape(ELayer::Grass, Flat(ELand::Field, WetFull), Top).HeightScale, 1.f, 1e-3f));
	// A bank: long and leaning downhill, never past MaxLeanDeg.
	FSite Bank = Flat(ELand::Field);
	Bank.SlopeDeg = 20.f;
	Bank.Downhill = FVector2f(0.f, -1.f);
	const FShape OnBank = Shape(ELayer::Grass, Bank, Top);
	TestTrue(TEXT("bank grass is long"), FMath::IsNearlyEqual(OnBank.HeightScale, 1.f, 1e-3f));
	TestTrue(TEXT("leans downhill"), OnBank.LeanTo.Equals(FVector2f(0.f, -1.f), 1e-4f) && OnBank.LeanDeg == MaxLeanDeg);
	// Beside traffic it is short again, even on wet ground (so a rut and what lies in it stay in view).
	FSite Beside = Flat(ELand::Field, WetFull);
	Beside.ClearM = RootClearM[0] + 0.01f;
	TestTrue(TEXT("short beside a rut"), Shape(ELayer::Grass, Beside, Top).HeightScale < GrassFieldHeight + 0.02f);
	// Never taller than its own height, anywhere.
	for (const float Moist : {0.f, 0.5f, 1.f})
	{
		for (const float Slope : {0.f, 10.f, 40.f})
		{
			FSite S = Flat(ELand::Wet, Moist);
			S.SlopeDeg = Slope;
			S.HedgeM = 0.f;
			for (const uint32 H : {0u, 0x7fff7fffu, 0xffffffffu})
			{
				TestTrue(TEXT("no taller than before"), Shape(ELayer::Grass, S, H).HeightScale <= 1.f && Shape(ELayer::Shrub, S, H).HeightScale <= 1.f);
			}
		}
	}
	// Broken turf drops grass by its share; none where there is none.
	FSite Turf = Flat(ELand::Field);
	Turf.Apron = 1.f;
	const FShape Broken = Shape(ELayer::Grass, Turf, 0x0000u);
	TestTrue(TEXT("broken turf: dropped"), !Broken.bKeep && Broken.Drop == EDrop::Turf);
	TestTrue(TEXT("broken turf keeps a few"), Shape(ELayer::Grass, Turf, 0xfff0u).bKeep);
	// Regrowth: thinned on dry, flat field ground (a ShrubDryKeep share kept), kept on wet ground, banks, hedge feet, open ground.
	TestTrue(TEXT("dry field shrub, low hash: kept"), Shape(ELayer::Shrub, Flat(ELand::Field), 0x1000u).bKeep);
	const FShape Dry = Shape(ELayer::Shrub, Flat(ELand::Field), 0xf000u);
	TestTrue(TEXT("dry field shrub, high hash: dropped"), !Dry.bKeep && Dry.Drop == EDrop::Dry);
	TestTrue(TEXT("wet field shrub: kept, full height"), Shape(ELayer::Shrub, Flat(ELand::Field, WetFull), 0xf000u).bKeep
		&& FMath::IsNearlyEqual(Shape(ELayer::Shrub, Flat(ELand::Field, WetFull), 0xf000u).HeightScale, 1.f));
	FSite Foot = Flat(ELand::Field);
	Foot.HedgeM = 2.f;
	TestTrue(TEXT("shrub at a hedge foot: kept"), Shape(ELayer::Shrub, Foot, 0xf000u).bKeep);
	TestTrue(TEXT("shrub on open ground: kept, dry height"), Shape(ELayer::Shrub, Flat(ELand::Open), 0xf000u).bKeep
		&& FMath::IsNearlyEqual(Shape(ELayer::Shrub, Flat(ELand::Open), 0xf000u).HeightScale, ShrubDryHeight));
	// Trees of the planting keep their look.
	const FShape Tree = Shape(ELayer::Tree, Flat(ELand::Field), 0xffffu);
	TestTrue(TEXT("a planting tree is untouched"), Tree.bKeep && Tree.HeightScale == 1.f && Tree.LeanDeg == 0.f);
	// The cover's roles.
	TestTrue(TEXT("shaped cover"), CoverRole(TEXT("grass_rough")) == ERole::Shape && CoverRole(TEXT("grass_verge")) == ERole::Shape
		&& CoverRole(TEXT("field_fallow")) == ERole::Shape && CoverRole(TEXT("hedge_weeds")) == ERole::Shape);
	TestTrue(TEXT("cleared only"), CoverRole(TEXT("field_stubble")) == ERole::ClearOnly && CoverRole(TEXT("bracken_dead")) == ERole::ClearOnly
		&& CoverRole(TEXT("reeds_low")) == ERole::ClearOnly && CoverRole(TEXT("sedge_tussock")) == ERole::ClearOnly);
	TestTrue(TEXT("left alone"), CoverRole(TEXT("log_fallen")) == ERole::Untouched && CoverRole(TEXT("stump")) == ERole::Untouched
		&& CoverRole(TEXT("")) == ERole::Untouched);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPastureSpacingTest, "Contention.Pasture.Spacing",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPastureSpacingTest::RunTest(const FString&)
{
	// Neighbours across a bucket edge and across x = 0 and y = 0 (negative coordinates floor) are found.
	for (const FVector2f Edge : {FVector2f(0.f, 0.f), FVector2f(LayerSpacingM[0] * 3.f, 5.f), FVector2f(-7.f * LayerSpacingM[0], 2.f)})
	{
		FSpacing S(LayerSpacingM[0]);
		TestTrue(TEXT("first kept"), S.TryAdd(Edge + FVector2f(-0.1f, -0.1f)));
		TestFalse(TEXT("0.2 m across the edge: refused"), S.TryAdd(Edge + FVector2f(0.04f, -0.0f)));
		TestFalse(TEXT("diagonally across: refused"), S.TryAdd(Edge + FVector2f(0.05f, 0.05f)));
		TestTrue(TEXT("a spacing away: kept"), S.TryAdd(Edge + FVector2f(-0.1f + LayerSpacingM[0] + 0.01f, -0.1f)));
		TestEqual(TEXT("two kept"), S.Num(), 2);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPastureLeanTest, "Contention.Pasture.Lean",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPastureLeanTest::RunTest(const FString&)
{
	// The up axis tilts towards the lean, in world terms: sim east is world +X, sim north world -Y (ContentionCoords).
	const FVector East = LeanQuat(FVector2f(1.f, 0.f), 10.f).RotateVector(FVector::UpVector);
	TestTrue(TEXT("east lean: up tips to +X by 10 deg"), East.X > 0.f && FMath::IsNearlyEqual(East.Z, FMath::Cos(FMath::DegreesToRadians(10.f)), 1e-4f)
		&& FMath::Abs(East.Y) < 1e-4f);
	const FVector North = LeanQuat(FVector2f(0.f, 1.f), 10.f).RotateVector(FVector::UpVector);
	const FVector NorthWorld = ContentionCoords::ToWorld(FVector2f(0.f, 1.f), 0.0);
	TestTrue(TEXT("north lean: up tips the way sim north is drawn"), FVector::DotProduct(North, NorthWorld) > 0.f && FMath::Abs(North.X) < 1e-4f);
	TestTrue(TEXT("no lean: identity"), LeanQuat(FVector2f::ZeroVector, 10.f).Equals(FQuat::Identity) && LeanQuat(FVector2f(1.f, 0.f), 0.f).Equals(FQuat::Identity));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPastureMoistureTest, "Contention.Pasture.Moisture",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPastureMoistureTest::RunTest(const FString&)
{
	FMoisture M;
	TestEqual(TEXT("empty: dry"), M.At(FVector2f(3.f, 3.f)), 0.f);
	TArray<uint8> Odd;
	Odd.Init(0, 15);
	TestFalse(TEXT("not square: refused"), M.Set(MoveTemp(Odd), 4.f));
	TArray<uint8> Bytes = {0, 255, 255, 255}; // 2 x 2 cells of 2 m over a 4 m map; row 0 is sim y 0..2
	if (!TestTrue(TEXT("square: set"), M.Set(MoveTemp(Bytes), 4.f)))
	{
		return false;
	}
	TestTrue(TEXT("cell centre value"), FMath::IsNearlyEqual(M.At(FVector2f(1.f, 1.f)), 0.f) && FMath::IsNearlyEqual(M.At(FVector2f(3.f, 1.f)), 1.f));
	TestTrue(TEXT("bilinear between centres"), FMath::IsNearlyEqual(M.At(FVector2f(2.f, 1.f)), 0.5f, 1e-4f));
	TestTrue(TEXT("clamped past the edge"), FMath::IsNearlyEqual(M.At(FVector2f(-5.f, -5.f)), 0.f) && FMath::IsNearlyEqual(M.At(FVector2f(9.f, 9.f)), 1.f));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPastureMaterialTableTest, "Contention.Pasture.MaterialTable",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPastureMaterialTableTest::RunTest(const FString&)
{
	// The Vale ground material decodes the mask's R with tools/unreal/import_vale_ground.py's TRAFFIC_REACH_M: it must be MaskReachM.
	FString Script;
	const FString Path = FPaths::Combine(FPaths::ProjectDir(), TEXT("tools/unreal/import_vale_ground.py"));
	if (!TestTrue(TEXT("script read"), FFileHelper::LoadFileToString(Script, *Path)))
	{
		return false;
	}
	const FString Key = TEXT("\nTRAFFIC_REACH_M = ");
	const int32 At = Script.Find(Key);
	if (!TestTrue(TEXT("TRAFFIC_REACH_M is there"), At != INDEX_NONE))
	{
		return false;
	}
	const FString Rest = Script.Mid(At + Key.Len());
	FString Value;
	if (!Rest.Split(TEXT("\n"), &Value, nullptr))
	{
		Value = Rest;
	}
	// Compared as text, so no locale's decimal mark can change the reading: the script writes it as SanitizeFloat does ("2.0").
	TestEqual(TEXT("TRAFFIC_REACH_M == MaskReachM"), Value.TrimStartAndEnd(), FString::SanitizeFloat(MaskReachM));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPastureGroundVariantTest, "Contention.Pasture.GroundVariant",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPastureGroundVariantTest::RunTest(const FString&)
{
	// #1234: the trial maps' names, as tools/unreal/vale_ground_rules.py's variant_names gives them to the import.
	FString A, S;
	TestTrue(TEXT("no tag"), GroundVariantNames(FString(), A, S) && A == TEXT("T_ValeGround_Albedo") && S == TEXT("T_ValeGround_Substrate"));
	TestTrue(TEXT("Furrow"), GroundVariantNames(TEXT("Furrow"), A, S) && A == TEXT("T_ValeGround_Albedo_Furrow")
		&& S == TEXT("T_ValeGround_Substrate_Furrow"));
	TestTrue(TEXT("letters and digits"), GroundVariantNames(TEXT("Organic2"), A, S) && A == TEXT("T_ValeGround_Albedo_Organic2"));
	for (const TCHAR* Bad : {TEXT("Fur row"), TEXT("../x"), TEXT("a/b"), TEXT("x_y"), TEXT("x.y"), TEXT("Furrow\n"), TEXT("\u00e9t\u00e9")})
	{
		TestFalse(FString::Printf(TEXT("refuses '%s'"), Bad), GroundVariantNames(Bad, A, S));
	}
	TestTrue(TEXT("24 is the longest"), GroundVariantNames(FString::ChrN(GroundVariantMax, TEXT('x')), A, S));
	TestFalse(TEXT("25 is too long"), GroundVariantNames(FString::ChrN(GroundVariantMax + 1, TEXT('x')), A, S));
	// The Python refuses the same lengths: VARIANT_MAX there is GroundVariantMax here (compared as text, as MaterialTable does).
	FString Script;
	if (!TestTrue(TEXT("rules read"), FFileHelper::LoadFileToString(Script, *FPaths::Combine(FPaths::ProjectDir(), TEXT("tools/unreal/vale_ground_rules.py")))))
	{
		return false;
	}
	const FString Key = TEXT("\nVARIANT_MAX = ");
	const int32 At = Script.Find(Key);
	if (!TestTrue(TEXT("VARIANT_MAX is there"), At != INDEX_NONE))
	{
		return false;
	}
	const FString Rest = Script.Mid(At + Key.Len());
	FString Value;
	if (!Rest.Split(TEXT("\n"), &Value, nullptr))
	{
		Value = Rest;
	}
	TestEqual(TEXT("VARIANT_MAX == GroundVariantMax"), Value.TrimStartAndEnd(), FString::FromInt(GroundVariantMax));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPastureValeTest, "Contention.Pasture.ValeTurnouts",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionPastureValeTest::RunTest(const FString&)
{
	// Brodek Vale's own shapes: its gateways, each reached from a way and clear of hedges, the strip_11 opening onto the west lane
	// among them, and the same result twice.
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const FString MapDir = FPaths::Combine(DataDir, TEXT("maps"), TEXT("brodek_vale"));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	const simcore::MapLoadResult Map =
		simcore::loadMapFile(TCHAR_TO_UTF8(*FPaths::Combine(MapDir, TEXT("map.json"))), Data.tables.terrain);
	FString PlanText, MapText, Error;
	if (!TestTrue(TEXT("data and map load"), Data.ok() && Map.ok())
		|| !TestTrue(TEXT("files read"), FFileHelper::LoadFileToString(PlanText, *FPaths::Combine(MapDir, TEXT("dressing.json")))
				&& FFileHelper::LoadFileToString(MapText, *FPaths::Combine(MapDir, TEXT("map.json")))))
	{
		return false;
	}
	ContentionDressing::FPlan Plan;
	ContentionDressing::FMapLayout Layout;
	const simcore::GameplayGrid& Grid = Map.map->grid;
	if (!TestTrue(TEXT("plan parses"), ContentionDressing::ParsePlan(PlanText, Plan, Error))
		|| !TestTrue(TEXT("layout parses"), ContentionDressing::ParseMapLayout(MapText, Grid.width(), Layout, Error)))
	{
		return false;
	}
	const ContentionTerrain::FPaint Paint = ContentionDressing::PaintGround(Plan, Layout, Grid);
	const ContentionGroundMask::FVectorLayers V = ContentionDressing::GroundVectors(Plan, Layout, Grid, Paint);
	TArray<FPolyline> Ways = V.Roads;
	Ways.Append(V.Tracks);
	FTraffic Traffic;
	Traffic.Build(V.FieldPolys, Ways, V.Hedges, static_cast<uint32>(Plan.Seed));
	const TArray<FTurnout>& T = Traffic.Turnouts();
	// Pinned to data/maps/brodek_vale as of #1188 (7 in the "Vale turnout" log lines); a map edit that moves a field edge, hedge
	// or way may change it: check the new list in the log, then update the count and strip_11's place below.
	TestEqual(TEXT("Vale's gateways (the map's open field edges beside a way)"), T.Num(), 7);
	FSegmentIndex Hedges(8.f, 5.f);
	for (const FPolyline& H : V.Hedges)
	{
		Hedges.AddLine(H);
	}
	bool bStrip11 = false;
	for (const FTurnout& G : T)
	{
		TestTrue(TEXT("clear of hedges"), Hedges.EdgeDistance(G.At) > HedgeClearM);
		TestTrue(TEXT("reached from its way"), FVector2f::Distance(G.At, G.LaneAt) - Ways[G.Way].HalfWidthM <= TrackReachM + 0.01f);
		TestTrue(TEXT("faces into its field"), ContentionGroundMask::PointInRing(V.FieldPolys[G.Field], G.At + G.In * 2.f));
		bStrip11 |= FVector2f::Distance(G.At, FVector2f(381.f, 786.f)) < 8.f;
	}
	TestTrue(TEXT("strip_11's opening onto the west lane is one"), bStrip11);
	FTraffic Again;
	Again.Build(V.FieldPolys, Ways, V.Hedges, static_cast<uint32>(Plan.Seed));
	bool bSame = Again.Wheels().Num() == Traffic.Wheels().Num();
	for (int32 I = 0; bSame && I < Traffic.Wheels().Num(); ++I)
	{
		bSame = Again.Wheels()[I].Pts == Traffic.Wheels()[I].Pts && Again.Wheels()[I].Wear == Traffic.Wheels()[I].Wear;
	}
	TestTrue(TEXT("the same paths again"), bSame);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
