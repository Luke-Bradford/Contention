#include "ContentionCollapseDust.h"

#include "Algo/Reverse.h"
#include "ContentionBuildingModel.h"
#include "ContentionCoords.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#include "simcore/building.h"
#include "simcore/data.h"
#include "simcore/map.h"
#include "simcore/world.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.CollapseDust;Quit" -unattended
// -nullrhi -nosplash -log
// #1227: a building's damage dust rolls out of the walls that failed (the sim's fallen half, every face of a ruin, the holed faces),
// never out of an intact wall.

using namespace ContentionCollapseDust;

namespace
{
// A 10 x 8 m house (wider east to west: the split runs east to west at y = 4, low = south), counter-clockwise: faces 0 south
// (y = 0), 1 east (x = 10), 2 north (y = 8), 3 west (x = 0).
TArray<FVector2f> House() { return {{0, 0}, {10, 0}, {10, 8}, {0, 8}}; }

float TotalLength(const TArray<FSpan>& Spans)
{
	float L = 0.f;
	for (const FSpan& S : Spans)
	{
		L += S.LengthM();
	}
	return L;
}

bool HasFace(const TArray<FSpan>& Spans, int32 Face)
{
	return Spans.ContainsByPredicate([Face](const FSpan& S) { return S.Face == Face; });
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCollapseDustSpansTest, "Contention.CollapseDust.Spans",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCollapseDustSpansTest::RunTest(const FString&)
{
	using namespace ContentionBuildingModel;
	const TArray<FVector2f> H = House();
	TArray<FSpan> S;
	TestEqual(TEXT("four faces"), FaceCount(H), 4);
	TArray<FVector2f> Closed = H;
	Closed.Add(H[0]);
	TestEqual(TEXT("a closing vertex adds no face (the sim's buildFaces)"), FaceCount(Closed), 4);

	// State 0: nothing failed.
	FailedSpans(H, 0, HalfNone, {}, {}, S);
	TestTrue(TEXT("state 0: no span"), S.IsEmpty());

	// State 4: every face, whole, each normal pointing away from the interior, either winding.
	for (const bool bReverse : {false, true})
	{
		TArray<FVector2f> P = H;
		if (bReverse)
		{
			Algo::Reverse(P);
		}
		FailedSpans(P, 4, HalfNone, {}, {}, S);
		TestEqual(TEXT("ruin: every face"), S.Num(), 4);
		TestTrue(TEXT("ruin: the whole perimeter"), FMath::IsNearlyEqual(TotalLength(S), 36.f, 1e-3f));
		for (const FSpan& Span : S)
		{
			const FVector2f Mid = (Span.A + Span.B) * 0.5f;
			const FVector2f Probe = Mid + Span.Normal * 0.5f;
			const bool bOutside = Probe.X < 0.f || Probe.X > 10.f || Probe.Y < 0.f || Probe.Y > 8.f;
			TestTrue(FString::Printf(TEXT("ruin (%s): face %d's normal points out"), bReverse ? TEXT("cw") : TEXT("ccw"), Span.Face), bOutside);
			TestTrue(TEXT("unit normal"), FMath::IsNearlyEqual(Span.Normal.Size(), 1.f, 1e-4f));
		}
	}

	// A concave L (lesson 154: the outside comes from the winding, not a probe), either winding: every face's normal points away
	// from the polygon (a point just past each face's middle along its normal is outside it, one just before is inside).
	auto Inside = [](const TArray<FVector2f>& Poly, FVector2f Pt) {
		bool bIn = false;
		for (int32 I = 0, J = Poly.Num() - 1; I < Poly.Num(); J = I++)
		{
			if ((Poly[I].Y > Pt.Y) != (Poly[J].Y > Pt.Y)
				&& Pt.X < (Poly[J].X - Poly[I].X) * (Pt.Y - Poly[I].Y) / (Poly[J].Y - Poly[I].Y) + Poly[I].X)
			{
				bIn = !bIn;
			}
		}
		return bIn;
	};
	for (const bool bReverse : {false, true})
	{
		TArray<FVector2f> L = {{0, 0}, {12, 0}, {12, 4}, {4, 4}, {4, 10}, {0, 10}};
		if (bReverse)
		{
			Algo::Reverse(L);
		}
		FailedSpans(L, 4, HalfNone, {}, {}, S);
		TestEqual(TEXT("L ruin: six faces"), S.Num(), 6);
		for (const FSpan& Span : S)
		{
			const FVector2f Mid = (Span.A + Span.B) * 0.5f;
			TestTrue(FString::Printf(TEXT("L (%s): face %d's normal points out"), bReverse ? TEXT("cw") : TEXT("ccw"), Span.Face),
				!Inside(L, Mid + Span.Normal * 0.25f) && Inside(L, Mid - Span.Normal * 0.25f));
		}
	}

	// State 3, low (south) half down: the south wall whole, the south half of the east and west walls, and nothing of the north wall.
	FailedSpans(H, 3, HalfLow, {}, {}, S);
	TestEqual(TEXT("low half: three spans"), S.Num(), 3);
	TestTrue(TEXT("low half: south wall"), HasFace(S, 0));
	TestFalse(TEXT("low half: the intact north (opposite) wall emits nothing"), HasFace(S, 2));
	TestTrue(TEXT("low half: 10 + 4 + 4 m"), FMath::IsNearlyEqual(TotalLength(S), 18.f, 1e-3f));
	for (const FSpan& Span : S)
	{
		TestTrue(TEXT("low half: every span south of the line"), Span.A.Y <= 4.f + 1e-4f && Span.B.Y <= 4.f + 1e-4f);
	}
	// High (north) half down: the mirror.
	FailedSpans(H, 3, HalfHigh, {}, {}, S);
	TestEqual(TEXT("high half: three spans"), S.Num(), 3);
	TestFalse(TEXT("high half: the intact south wall emits nothing"), HasFace(S, 0));
	TestTrue(TEXT("high half: north wall"), HasFace(S, 2));
	for (const FSpan& Span : S)
	{
		TestTrue(TEXT("high half: every span north of the line"), Span.A.Y >= 4.f - 1e-4f && Span.B.Y >= 4.f - 1e-4f);
	}
	// No half known (look-dev without one): the low half, the sim's tie.
	TArray<FSpan> Low;
	FailedSpans(H, 3, HalfLow, {}, {}, Low);
	FailedSpans(H, 3, HalfNone, {}, {}, S);
	TestEqual(TEXT("no half: as the low half"), S.Num(), Low.Num());
	// A taller-than-wide house splits on x: low = west.
	const TArray<FVector2f> Tall = {{0, 0}, {6, 0}, {6, 12}, {0, 12}};
	FailedSpans(Tall, 3, HalfLow, {}, {}, S);
	TestTrue(TEXT("tall: west wall whole"), HasFace(S, 3));
	TestFalse(TEXT("tall: east wall stands"), HasFace(S, 1));
	for (const FSpan& Span : S)
	{
		TestTrue(TEXT("tall: every span west of x = 3"), Span.A.X <= 3.f + 1e-4f && Span.B.X <= 3.f + 1e-4f);
	}

	// States 1 and 2: the holed faces only.
	const TArray<uint8> EastHoled = {0, 1, 0, 0};
	const TArray<int32> Points = {5, 25, 2, 30};
	FailedSpans(H, 2, HalfNone, EastHoled, Points, S);
	TestEqual(TEXT("holed: one span"), S.Num(), 1);
	TestTrue(TEXT("holed: the east wall"), HasFace(S, 1));
	TestFalse(TEXT("holed: the intact west (opposite) wall emits nothing, though it holds more points"), HasFace(S, 3));
	// None holed: the face hit most; a tie to the lower index; no points, nothing.
	const TArray<uint8> NoneHoled = {0, 0, 0, 0};
	FailedSpans(H, 1, HalfNone, NoneHoled, Points, S);
	TestTrue(TEXT("none holed: the face hit most (west)"), S.Num() == 1 && HasFace(S, 3));
	FailedSpans(H, 1, HalfNone, NoneHoled, TArray<int32>{4, 9, 9, 0}, S);
	TestTrue(TEXT("a tie: the lower face"), S.Num() == 1 && HasFace(S, 1));
	FailedSpans(H, 1, HalfNone, NoneHoled, TArray<int32>{0, 0, 0, 0}, S);
	TestTrue(TEXT("no face hit: no span"), S.IsEmpty());
	FailedSpans(H, 1, HalfNone, TArray<uint8>{1, 1}, TArray<int32>{3}, S);
	TestTrue(TEXT("face data of the wrong length counts as none"), S.IsEmpty());

	// Degenerate polygons.
	FailedSpans(TArray<FVector2f>(), 4, HalfNone, {}, {}, S);
	TestTrue(TEXT("no polygon: no span"), S.IsEmpty());
	FailedSpans(TArray<FVector2f>{FVector2f(1.f, 1.f)}, 4, HalfNone, {}, {}, S);
	TestTrue(TEXT("one point: no span"), S.IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCollapseDustRollsTest, "Contention.CollapseDust.Rolls",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCollapseDustRollsTest::RunTest(const FString&)
{
	using namespace ContentionBuildingModel;
	TArray<FSpan> S;
	TArray<FRollSite> Sites;
	// The low half of the 10 x 8 house: 18 m of wall at 1.6 m -> 12 sites 1.5 m apart, each on a span, 0.4 m out along its normal.
	FailedSpans(House(), 3, HalfLow, {}, {}, S);
	float Step = LayRolls(S, SpacingM, MaxSitesByState[3], Sites);
	TestEqual(TEXT("12 sites"), Sites.Num(), 12);
	TestTrue(TEXT("1.5 m apart"), FMath::IsNearlyEqual(Step, 1.5f, 1e-4f));
	for (const FRollSite& Site : Sites)
	{
		const FSpan* Span = S.FindByPredicate([&Site](const FSpan& X) { return X.Face == Site.Face; });
		if (!TestNotNull(TEXT("site on a failed span"), Span))
		{
			continue;
		}
		TestTrue(TEXT("rolls along its span's normal"), Site.Normal.Equals(Span->Normal, 1e-5f));
		const FVector2f OnWall = Site.AtM - Site.Normal * RollOffsetM;
		const float Off = FMath::Abs(FVector2f::CrossProduct(Span->B - Span->A, OnWall - Span->A)) / Span->LengthM();
		TestTrue(TEXT("on the wall line once its offset is taken back"), Off < 1e-3f);
		TestTrue(TEXT("outside the house"), Site.AtM.X < 0.f || Site.AtM.X > 10.f || Site.AtM.Y < 0.f);
		TestTrue(TEXT("on the fallen (south) half"), Site.AtM.Y <= 4.f + 1e-4f);
	}
	// A ruin of a big building: capped, the step grows to cover every wall.
	const TArray<FVector2f> Big = {{0, 0}, {40, 0}, {40, 30}, {0, 30}};
	FailedSpans(Big, 4, HalfNone, {}, {}, S);
	Step = LayRolls(S, SpacingM, MaxSitesByState[4], Sites);
	TestEqual(TEXT("big ruin: capped"), Sites.Num(), MaxSitesByState[4]);
	TestTrue(TEXT("big ruin: step = perimeter / sites"), FMath::IsNearlyEqual(Step, 140.f / MaxSitesByState[4], 1e-3f));
	int32 PerFace[4] = {0, 0, 0, 0};
	for (const FRollSite& Site : Sites)
	{
		++PerFace[Site.Face];
	}
	TestTrue(TEXT("big ruin: every wall rolls"), PerFace[0] > 0 && PerFace[1] > 0 && PerFace[2] > 0 && PerFace[3] > 0);
	// Nothing failed: nothing laid.
	FailedSpans(House(), 2, HalfNone, TArray<uint8>{0, 0, 0, 0}, TArray<int32>{0, 0, 0, 0}, S);
	Step = LayRolls(S, SpacingM, MaxSitesByState[2], Sites);
	TestTrue(TEXT("intact walls: no roll"), Sites.IsEmpty() && Step == 0.f);
	TestTrue(TEXT("no sites allowed: no roll"), LayRolls(TArray<FSpan>{FSpan{{0, 0}, {4, 0}, {0, -1}, 0}}, SpacingM, 0, Sites) == 0.f && Sites.IsEmpty());
	// Roll sizes: 2.6 steps, at least 2.5 m, at most the state's cap (a light hit on a long wall stays small).
	TestTrue(TEXT("size: 2.6 steps"), FMath::IsNearlyEqual(RollSizeM(1.5f, 3), 3.9f, 1e-4f));
	TestTrue(TEXT("size: at least 2.5 m"), FMath::IsNearlyEqual(RollSizeM(0.5f, 4), MinRollM, 1e-4f));
	TestTrue(TEXT("size: state 1 capped at 3 m"), FMath::IsNearlyEqual(RollSizeM(3.33f, 1), MaxRollByStateM[1], 1e-4f));
	TestTrue(TEXT("size: state 4 capped at 6 m"), FMath::IsNearlyEqual(RollSizeM(4.375f, 4), MaxRollByStateM[4], 1e-4f));
	TestTrue(TEXT("size: a state past 4 reads as 4"), FMath::IsNearlyEqual(RollSizeM(4.375f, 7), MaxRollByStateM[4], 1e-4f));
	// A holed 20 m wall at state 1 (the live fight's village_house_1, tick 957): 10 sites 2 m apart, each roll 3 m across.
	FailedSpans(TArray<FVector2f>{{0, 0}, {20, 0}, {20, 8}, {0, 8}}, 1, HalfNone, TArray<uint8>{1, 0, 0, 0}, TArray<int32>{25, 0, 0, 0}, S);
	Step = LayRolls(S, SpacingM, MaxSitesByState[1], Sites);
	TestTrue(TEXT("state 1: 10 sites 2 m apart, 3 m rolls"), Sites.Num() == 10 && FMath::IsNearlyEqual(Step, 2.f, 1e-4f)
		&& FMath::IsNearlyEqual(RollSizeM(Step, 1), 3.f, 1e-4f));
	// Drawn (lesson 163): every site of the 10 x 8 house's ruin, taken back from world space, stands where it was laid, at its
	// ground height, rolling along its wall's outward normal in sim space (the south wall rolls south, sim -y = world +Y).
	FailedSpans(House(), 4, HalfNone, {}, {}, S);
	Step = LayRolls(S, SpacingM, MaxSitesByState[4], Sites);
	bool bSouth = false;
	for (const FRollSite& Site : Sites)
	{
		const FRoll Roll = MakeRoll(Site, Step, 2.5f);
		TestTrue(TEXT("drawn foot back in sim space"), ContentionCoords::ToSim(Roll.Foot).Equals(Site.AtM, 1e-3f));
		TestTrue(TEXT("on its ground"), FMath::IsNearlyEqual(static_cast<float>(Roll.Foot.Z), 250.f, 1e-3f));
		TestTrue(TEXT("rolls along its normal in sim space"),
			(ContentionCoords::ToSim(Roll.Foot + Roll.Out * 100.f) - ContentionCoords::ToSim(Roll.Foot)).Equals(Site.Normal, 1e-4f));
		TestTrue(TEXT("flat and unit"), FMath::IsNearlyZero(Roll.Out.Z) && FMath::IsNearlyEqual(static_cast<float>(Roll.Out.Size()), 1.f, 1e-4f));
		TestTrue(TEXT("the step in cm"), FMath::IsNearlyEqual(Roll.StepCm, Step * 100.f, 1e-2f));
		if (Site.Face == 0)
		{
			bSouth = true;
			TestTrue(TEXT("the south wall rolls toward world +Y"), Roll.Out.Y > 0.99);
		}
	}
	TestTrue(TEXT("the south wall has rolls"), bSouth);
	// One short span still gets its roll.
	LayRolls(TArray<FSpan>{FSpan{{0, 0}, {0.5f, 0}, {0, -1}, 0}}, SpacingM, 6, Sites);
	TestEqual(TEXT("a short span: one roll"), Sites.Num(), 1);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionCollapseDustSimFacesTest, "Contention.CollapseDust.SimFaces",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionCollapseDustSimFacesTest::RunTest(const FString&)
{
	// FailedSpans mirrors two sim rules (simcore/src/building.cpp buildFaces): the outward normal of each face and the split into
	// halves. Every building of the slice map, against a World built from it: the faces are the sim's, each normal is the sim's
	// faceNormal, a face whose midpoint the sim puts in the fallen half has a span (its fallen part), and every span at state 3 lies
	// in the half that fell (ContentionBuildingModel::HalfAt, the drawn models' rule).
	using namespace ContentionBuildingModel;
	const FString DataDir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
	const simcore::DataLoadResult Data = simcore::loadDataDirectory(TCHAR_TO_UTF8(*DataDir));
	const simcore::MapLoadResult Map = simcore::loadMapFile(
		TCHAR_TO_UTF8(*FPaths::Combine(DataDir, TEXT("maps"), TEXT("greybox_01"), TEXT("map.json"))), Data.tables.terrain);
	if (!TestTrue(TEXT("data and map load"), Data.ok() && Map.ok()) || !TestTrue(TEXT("the map has buildings"), !Map.map->buildings.empty()))
	{
		return false;
	}
	simcore::WorldConfig Config;
	Config.seed = 1;
	Config.data = &Data.tables;
	Config.grid = &Map.map->grid;
	Config.buildings = &Map.map->buildings;
	const simcore::World World(Config);
	int32 Checked = 0;
	for (uint32 B = 0; B < World.buildingCount(); ++B)
	{
		TArray<FVector2f> Polygon;
		for (const simcore::MapPoint& P : Map.map->buildings[B].polygon)
		{
			Polygon.Emplace(static_cast<float>(P.x), static_cast<float>(P.y));
		}
		const simcore::BuildingInfo& Info = World.buildingInfo(B);
		const int32 Faces = static_cast<int32>(World.buildingFaceCount(B));
		if (!TestEqual(FString::Printf(TEXT("building %u: the sim's faces"), B), FaceCount(Polygon), Faces) || Faces == 0
			|| Info.faceNormal.size() != static_cast<size_t>(Faces) || Info.faceHalf.size() != static_cast<size_t>(Faces))
		{
			continue;
		}
		TArray<FSpan> S;
		FailedSpans(Polygon, 4, HalfNone, {}, {}, S);
		TestEqual(FString::Printf(TEXT("building %u: a ruin rolls from every face"), B), S.Num(), Faces);
		for (const FSpan& Span : S)
		{
			const simcore::Vec2 N = Info.faceNormal[Span.Face];
			TestTrue(FString::Printf(TEXT("building %u face %d: the sim's outward normal"), B, Span.Face),
				Span.Normal.Equals(FVector2f(static_cast<float>(N.x), static_cast<float>(N.y)), 1e-4f));
		}
		for (const uint8 Half : {HalfLow, HalfHigh})
		{
			FailedSpans(Polygon, 3, Half, {}, {}, S);
			TestTrue(FString::Printf(TEXT("building %u: some wall rolls when a half falls"), B), !S.IsEmpty());
			for (const FSpan& Span : S)
			{
				TestEqual(FString::Printf(TEXT("building %u face %d: the span is in the fallen half"), B, Span.Face),
					HalfAt(Polygon, (Span.A + Span.B) * 0.5f), Half);
			}
			for (int32 F = 0; F < Faces; ++F)
			{
				if (Info.faceHalf[F] != Half)
				{
					continue;
				}
				const FSpan* Span = S.FindByPredicate([F](const FSpan& X) { return X.Face == F; });
				const float Whole = FVector2f::Distance(Polygon[F], Polygon[(F + 1) % Faces]);
				TestTrue(FString::Printf(TEXT("building %u face %d: in the sim's fallen half, it rolls"), B, F),
					Span != nullptr && Span->LengthM() > 0.f && Span->LengthM() <= Whole + 1e-3f);
			}
		}
		++Checked;
	}
	TestTrue(TEXT("buildings checked"), Checked > 0);
	return true;
}

#endif
