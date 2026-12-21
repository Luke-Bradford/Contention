#include "ContentionTread.h"

#include "Misc/AutomationTest.h"

#include <cmath>
#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Tread;Quit"
// -unattended -nullrhi -nosplash -log
// Codex's Ardent track contact (#1235; tools/art/court/TREAD.md, RIDE.md) as the battle view uses it: the ride fit and the hull's
// rotation from it, the prints of an observed drive, a hidden stretch leaving no print, a belt span over a dip leaving none, a
// refused bed, the page pool's reuse (also of a page taken and needed again in one tick), the window's moves and mips, and a clear.

namespace
{
using namespace ContentionTread;

constexpr double Y0 = 500.0; // the drives run east along y = 500 (the belts at 498.51 and 501.49)
constexpr double BeltY = Y0 + 1.49;

double Flat(double, double)
{
	return 0.0;
}
EBed Turf(double, double)
{
	return EBed::Turf;
}

// Drives tank 1 east from X0 to X1 (metres) at Step a tick from tick T0; Visible decides each tick. Returns the next tick.
int64 Drive(FLayer& Layer, double X0, double X1, double Step, int64 T0, TFunctionRef<bool(double X)> Visible, FHeightFn Height = Flat,
	FBedFn Bed = Turf)
{
	int64 T = T0;
	for (double X = X0; X <= X1 + 1e-9; X += Step, ++T)
	{
		Layer.Observe(1, T, X, Y0, 0.0, Visible(X), Bed, Height);
		Layer.EndTick();
	}
	return T;
}

int32 Texel(double M)
{
	return static_cast<int32>(std::floor(M * TexelsPerM));
}

// The share of texels along the belt's centre line between X0 and X1 m that carry pressure.
double Inked(const FLayer& Layer, double X0, double X1, double Y = BeltY)
{
	int32 Hit = 0, All = 0;
	for (int32 I = Texel(X0); I < Texel(X1); ++I, ++All)
	{
		Hit += Layer.WindowTexel(I, Texel(Y)).R < 255 ? 1 : 0;
	}
	return All ? static_cast<double>(Hit) / All : 0.0;
}

const auto Always = [](double) { return true; };
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionTreadSeatTest, "Contention.Tread.Seat", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FContentionTreadSeatTest::RunTest(const FString&)
{
	// Level ground: the hull level at the ground's height, facing its yaw (Unreal -90 faces north, ContentionCoords::YawOf).
	FSeat S;
	TestTrue(TEXT("a fit on level ground"), Seat(500.0, 500.0, MapYaw(-90.f), Flat, S));
	TestTrue(TEXT("level: height 0, no pitch or roll"), FMath::Abs(S.HeightM) < 0.01 && FMath::Abs(S.PitchRad) < 1e-6 && FMath::Abs(S.RollRad) < 1e-6);
	TestTrue(TEXT("level rotation is the yaw alone"), SeatRotation(-90.f, 0.0, 0.0).Equals(FRotator(0.f, -90.f, 0.f).Quaternion(), 1e-5));
	TestTrue(TEXT("Unreal yaw -90 is map yaw +pi/2 (north)"), FMath::IsNearlyEqual(MapYaw(-90.f), UE_DOUBLE_HALF_PI, 1e-9));

	// Ground rising 10 % to the east (map +x). Facing east: nose up by atan 0.1, no roll.
	const auto East = [](double X, double) { return 0.1 * (X - 500.0); };
	TestTrue(TEXT("a fit on the slope facing east"), Seat(500.0, 500.0, 0.0, East, S));
	TestTrue(TEXT("facing uphill: pitch atan 0.1, nose up"), FMath::IsNearlyEqual(S.PitchRad, std::atan(0.1), 1e-3) && FMath::Abs(S.RollRad) < 1e-3);
	const FQuat Up = SeatRotation(0.f, S.PitchRad, S.RollRad);
	TestTrue(TEXT("the nose points up the slope"), Up.GetForwardVector().Z > 0.09);
	// Facing north on the same slope: the east side (the right) is higher, so the left is down: roll negative (ride.h: +y left).
	TestTrue(TEXT("a fit on the slope facing north"), Seat(500.0, 500.0, UE_DOUBLE_HALF_PI, East, S));
	TestTrue(TEXT("across the slope: no pitch, left side down"), FMath::Abs(S.PitchRad) < 1e-3 && FMath::IsNearlyEqual(S.RollRad, -std::atan(0.1), 1e-3));
	const FQuat Across = SeatRotation(-90.f, S.PitchRad, S.RollRad);
	// The hull's up is the slope's normal: map (-0.1, 0, 1), Unreal (-0.1, 0, 1) (y flips, it is 0).
	const FVector Normal = FVector(-0.1, 0.0, 1.0).GetSafeNormal();
	TestTrue(TEXT("the hull's up is the ground's normal"), FVector::DotProduct(Across.GetUpVector(), Normal) > 0.9999);
	TestTrue(TEXT("the hull still faces north (Unreal -Y)"), Across.GetForwardVector().Y < -0.99);
	// The left of the hull (Unreal local -Y) is lower than its right.
	TestTrue(TEXT("the left side is the low side"), Across.RotateVector(FVector(0.0, -100.0, 0.0)).Z < Across.RotateVector(FVector(0.0, 100.0, 0.0)).Z);

	// No ground under part of the footprint: the fit is refused (RIDE.md: NaN for unknown samples), so the last seat is kept.
	const auto Edge = [](double X, double) { return X > 501.0 ? std::numeric_limits<double>::quiet_NaN() : 0.0; };
	TestFalse(TEXT("no fit with ground missing"), Seat(500.0, 500.0, 0.0, Edge, S));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionTreadPrintTest, "Contention.Tread.Prints", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FContentionTreadPrintTest::RunTest(const FString&)
{
	// A drive seen all the way: both belts print behind the tank; the ground between them is untouched.
	{
		FLayer Layer(DefaultPageBudget);
		Drive(Layer, 470.0, 520.0, 0.5, 100, Always);
		TestTrue(TEXT("the left belt printed along the drive"), Inked(Layer, 475.0, 515.0) > 0.9);
		TestTrue(TEXT("and the right belt"), Inked(Layer, 475.0, 515.0, Y0 - 1.49) > 0.9);
		TestEqual(TEXT("nothing between the belts"), Inked(Layer, 475.0, 515.0, Y0), 0.0);
		TestTrue(TEXT("pressure at a root on the print"), Layer.Pressure(FVector2f(495.f, static_cast<float>(BeltY))) > BendFrom);
		TestEqual(TEXT("no pressure between the belts"), Layer.Pressure(FVector2f(495.f, static_cast<float>(Y0))), 0.f);
		const FStats& S = Layer.Stats();
		// The loose lip beyond a shoe's 0.282 m half-width is never under a sole (ride_contact.h), so it is not kept, even here.
		AddInfo(FString::Printf(TEXT("level drive: %lld of %lld ink texels kept, %lld fits, %lld failed; %lld ticks: %.3f ms (trail %.3f, support %.3f, retain %.3f, prune %.3f)"),
			S.KeptTexels, S.InkTexels, S.Fits, S.FitsFailed, S.Observed, S.ObserveSeconds * 1e3, S.TrailSeconds * 1e3, S.SupportSeconds * 1e3, S.RetainSeconds * 1e3,
			S.PruneSeconds * 1e3));
		TestTrue(TEXT("most ink supported on level ground"), S.KeptTexels > S.InkTexels / 2 && S.KeptTexels < S.InkTexels);
		TestEqual(TEXT("every fit on level ground"), S.FitsFailed, int64(0));
		TArray<FBox2f> Inked, Cleared;
		Layer.TakeChanges(Inked, Cleared);
		TestTrue(TEXT("the inked ground is reported, nothing cleared"), Inked.Num() > 0 && Cleared.IsEmpty());
		// Mips: a level-1 texel is the mean of the four under it ("rebuild mips before displaying").
		Layer.Upload();
		const int32 X = Texel(495.0) & ~1, Y = Texel(BeltY) & ~1;
		const int32 Mean = (Layer.WindowTexel(X, Y).R + Layer.WindowTexel(X + 1, Y).R + Layer.WindowTexel(X, Y + 1).R + Layer.WindowTexel(X + 1, Y + 1).R + 2) / 4;
		TestEqual(TEXT("mip 1 is the mean of mip 0"), static_cast<int32>(Layer.WindowTexel(X, Y, 1).R), Mean);
	}
	// Unseen for 10 m: no print joins the two seen stretches (TREAD.md 2: "never reconstruct unseen movement").
	{
		FLayer Layer(DefaultPageBudget);
		Drive(Layer, 470.0, 520.0, 0.5, 100, [](double X) { return X < 490.0 || X >= 500.0; });
		TestTrue(TEXT("seen before"), Inked(Layer, 475.0, 490.0) > 0.9);
		TestEqual(TEXT("nothing where it went unseen"), Inked(Layer, 493.5, 496.5), 0.0);
		TestTrue(TEXT("seen after"), Inked(Layer, 500.0, 515.0) > 0.9);
		TestTrue(TEXT("the hidden ticks are counted"), Layer.Stats().Hidden == 20);
	}
	// A tick that does not follow the last one starts a new stretch too (a seek, a skipped tick).
	{
		FLayer Layer(DefaultPageBudget);
		const int64 T = Drive(Layer, 470.0, 490.0, 0.5, 100, Always);
		Drive(Layer, 500.0, 520.0, 0.5, T + 20, Always);
		TestEqual(TEXT("no print across a gap in the ticks"), Inked(Layer, 493.5, 496.5), 0.0);
	}
	// A 2 m trench across the path, 0.6 m deep: the belt spans it, no shoe touches its floor, so it takes no print.
	{
		FLayer Layer(DefaultPageBudget);
		const auto Trench = [](double X, double) { return X > 494.0 && X < 496.0 ? -0.6 : 0.0; };
		Drive(Layer, 470.0, 520.0, 0.5, 100, Always, Trench);
		TestTrue(TEXT("printed before the trench"), Inked(Layer, 480.0, 490.0) > 0.9);
		TestEqual(TEXT("no print on the trench floor"), Inked(Layer, 494.5, 495.5), 0.0);
		TestTrue(TEXT("some ink was refused for want of support"), Layer.Stats().KeptTexels < Layer.Stats().InkTexels);
	}
	// Water to the north: the left belt crosses it and prints nothing there; the right belt prints.
	{
		FLayer Layer(DefaultPageBudget);
		Drive(Layer, 470.0, 520.0, 0.5, 100, Always, Flat, [](double, double Y) { return Y > Y0 ? EBed::None : EBed::Turf; });
		TestEqual(TEXT("no print on water"), Inked(Layer, 475.0, 515.0), 0.0);
		TestTrue(TEXT("the other belt prints"), Inked(Layer, 475.0, 515.0, Y0 - 1.49) > 0.9);
	}
	return true;
}

// #1285, Codex's Strike trial (strike_ground.bend, reed_contact.crush, tread_grade.scrub_contact, strike_ground.compression): the
// brush of one pose against values from his formulas, the load and shape, the soil depth only where a shoe was (a belt spanning a
// trench sinks nothing there, while the same belt still brushes a clump standing in the trench), and the ink boxes for the tiles.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionTreadStrikeTest, "Contention.Tread.Strike", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FContentionTreadStrikeTest::RunTest(const FString&)
{
	// Python (strike_ground.bend with crush's belly) for a clump of width 1 and a pose at the origin heading east:
	// on a belt 1.0; between the belts 0.52 (the belly); 0.5 m beyond a shoe's outer edge 0.265778; 3.3 m ahead on a belt 0.52; 6 m off 0.
	TestEqual(TEXT("on the belt"), StrikeBrush(FVector2f(0.f, 1.49f), 1.f, 0.0, 0.0, 0.0).Load, 1.f, 1e-5f);
	TestEqual(TEXT("between the belts: the belly"), StrikeBrush(FVector2f(0.f, 0.f), 1.f, 0.0, 0.0, 0.0).Load, 0.52f, 1e-5f);
	TestEqual(TEXT("beside a belt"), StrikeBrush(FVector2f(0.f, 2.272f), 1.f, 0.0, 0.0, 0.0).Load, 0.265778f, 1e-4f);
	TestEqual(TEXT("beside a belt, the other side"), StrikeBrush(FVector2f(0.f, -2.272f), 1.f, 0.0, 0.0, 0.0).Load, 0.265778f, 1e-4f);
	TestEqual(TEXT("ahead of the belt"), StrikeBrush(FVector2f(3.3f, 1.49f), 1.f, 0.0, 0.0, 0.0).Load, 0.52f, 1e-5f);
	TestEqual(TEXT("out of reach"), StrikeBrush(FVector2f(6.f, 0.f), 1.f, 0.0, 0.0, 0.0).Load, 0.f);
	const FBrush North = StrikeBrush(FVector2f(2.272f, 0.f), 1.f, 0.0, 0.0, UE_DOUBLE_PI / 2.0);
	TestEqual(TEXT("the frame turns with the heading"), North.Load, 0.265778f, 1e-4f);
	TestEqual(TEXT("and the brush carries it"), North.HeadingRad, UE_DOUBLE_PI / 2.0, 1e-9);
	TestEqual(TEXT("sod: 1.38 x the most"), StrikeLoad(0.5f, 0.6f), 0.828f, 1e-5f);
	TestEqual(TEXT("at most 1"), StrikeLoad(0.8f, 0.f), 1.f);
	TestTrue(TEXT("strike shape: length kept, narrower, 3% high"), StrikeScale(1.f).Equals(FVector(1.0, 0.69, 0.03), 1e-6));
	TestTrue(TEXT("unloaded: as planted"), StrikeScale(0.f).Equals(FVector::OneVector));

	// A 2 m trench across the drive, 0.6 m deep (as in Contention.Tread.Prints): no support on its floor.
	FLayer Layer(DefaultPageBudget);
	const auto Trench = [](double X, double) { return X > 494.0 && X < 496.0 ? -0.6 : 0.0; };
	Drive(Layer, 470.0, 520.0, 0.5, 100, Always, Trench);
	const auto P = [&Layer](FVector2f AtM) { return Layer.Pressure(AtM); };
	const float OnBelt = StrikeDepthM(P, FVector2f(485.f, static_cast<float>(BeltY)));
	TestTrue(TEXT("the ground sinks under a supported belt"), OnBelt > 0.f && OnBelt <= StrikeDepthMm / 1000.f + 1e-6f);
	TestEqual(TEXT("whole millimetres"), OnBelt * 1000.f, FMath::RoundToFloat(OnBelt * 1000.f), 1e-3f);
	TestEqual(TEXT("not on the trench floor (no shoe reached it)"), StrikeDepthM(P, FVector2f(495.f, static_cast<float>(BeltY))), 0.f);
	TestEqual(TEXT("not between the belts"), StrikeDepthM(P, FVector2f(485.f, static_cast<float>(Y0))), 0.f);
	const FVector2f Floor(495.f, static_cast<float>(BeltY));
	TestEqual(TEXT("no wheel load on the trench floor"), StrikeWheel(P, Floor, 1.f), 0.f);
	TestEqual(TEXT("but the belt over it brushes a clump there"), StrikeLoad(StrikeWheel(P, Floor, 1.f), StrikeBrush(Floor, 1.f, 495.0, Y0, 0.0).Load), 1.f);
	TestTrue(TEXT("the drive's pages are held"), Layer.HasPage(FVector2f(485.f, static_cast<float>(BeltY))));
	TestFalse(TEXT("ground it never reached is not"), Layer.HasPage(FVector2f(100.f, 100.f)));
	TestFalse(TEXT("nor off the map"), Layer.HasPage(FVector2f(-1.f, 485.f)));
	TArray<FBox2f> Inked, Cleared, Ink;
	Layer.TakeChanges(Inked, Cleared, &Ink);
	bool bInside = Ink.Num() > 0;
	bool bBelt = false;
	for (const FBox2f& B : Ink)
	{
		const FVector2f Page(FMath::FloorToFloat(B.Min.X / 16.f) * 16.f, FMath::FloorToFloat(B.Min.Y / 16.f) * 16.f);
		bInside &= B.Max.X <= Page.X + 16.f + 1e-4f && B.Max.Y <= Page.Y + 16.f + 1e-4f;
		bBelt |= B.IsInsideOrOn(FVector2f(485.f, static_cast<float>(BeltY)));
	}
	TestTrue(TEXT("the ink boxes lie within their pages"), bInside);
	TestTrue(TEXT("and cover the belt"), bBelt);
	Layer.TakeChanges(Inked, Cleared, &Ink);
	TestTrue(TEXT("taken once"), Ink.IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionTreadPagesTest, "Contention.Tread.Pages", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FContentionTreadPagesTest::RunTest(const FString&)
{
	// 24 pages, a 990 m drive along one row of pages (62 of them): the oldest pages are reused, their ground undisturbed again.
	FLayer Layer(24);
	TestEqual(TEXT("the pool asked for"), Layer.PageBudget(), 24);
	Layer.Recentre(FVector2f(60.f, static_cast<float>(Y0)));
	Drive(Layer, 10.0, 1000.0, 2.5, 100, Always);
	const FStats& S = Layer.Stats();
	TestEqual(TEXT("every page in use"), S.PagesUsed, 24);
	TestTrue(TEXT("older pages reused"), S.Evicted >= 30);
	TestEqual(TEXT("the first stretch's pressure is gone"), Layer.Pressure(FVector2f(30.f, static_cast<float>(BeltY))), 0.f);
	TestEqual(TEXT("and its window texels"), Inked(Layer, 20.0, 60.0), 0.0);
	TestTrue(TEXT("the last stretch is kept"), Layer.Pressure(FVector2f(980.f, static_cast<float>(BeltY))) > BendFrom);
	TArray<FBox2f> Inked, Cleared;
	Layer.TakeChanges(Inked, Cleared);
	TestTrue(TEXT("the reused pages are reported cleared"), Cleared.Num() == S.Evicted
		&& Cleared.ContainsByPredicate([](const FBox2f& B) { return B.IsInsideOrOn(FVector2f(30.f, static_cast<float>(BeltY))); }));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionTreadReuseTest, "Contention.Tread.Reuse", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FContentionTreadReuseTest::RunTest(const FString&)
{
	// A full pool whose least recently used pages lie under a drive that straddles two rows of pages: one tick's writes can take
	// a new page over an old one and then need that old page again. The window must still draw exactly what the pages hold.
	constexpr double RowEdge = 496.0; // 31 pages of 16 m: the belts at 494.51 (the row below) and 497.49 (the row above)
	for (const double Yaw : {0.0, UE_DOUBLE_PI})
	{
		FLayer Layer(24);
		Layer.Recentre(FVector2f(200.f, static_cast<float>(RowEdge)));
		// Tank 1 inks the row below from x 150 to 250 m (seven pages, the oldest in the pool).
		int64 T = 100;
		for (double X = 150.0; X <= 250.0 + 1e-9; X += 0.5, ++T)
		{
			Layer.Observe(1, T, X, RowEdge - 8.0, 0.0, true, Turf, Flat);
			Layer.EndTick();
		}
		// Tank 2 fills the rest of the pool far to the north, and stops as the pool fills.
		for (double X = 5.0; Layer.Stats().PagesUsed < Layer.PageBudget() && X < 1000.0; X += 0.5, ++T)
		{
			Layer.Observe(2, T, X, 900.0, 0.0, true, Turf, Flat);
			Layer.EndTick();
		}
		TestEqual(TEXT("the pool is full before the straddling drive"), Layer.Stats().PagesUsed, Layer.PageBudget());
		TestEqual(TEXT("and nothing reused yet"), Layer.Stats().Evicted, int64(0));
		// Tank 1 again, on the row edge (a new stretch after the gap), east or west through the old pages.
		T += 10;
		const double From = Yaw == 0.0 ? 152.0 : 248.0, Dir = Yaw == 0.0 ? 1.0 : -1.0;
		for (double D = 0.0; D <= 96.0 + 1e-9; D += 0.5, ++T)
		{
			Layer.Observe(1, T, From + Dir * D, RowEdge, Yaw, true, Turf, Flat);
			Layer.EndTick();
		}
		TestTrue(TEXT("pages were reused under the drive"), Layer.Stats().Evicted > 0);
		int32 Differ = 0, Ink = 0;
		for (int32 Y = Texel(RowEdge - 16.0); Y < Texel(RowEdge + 16.0); ++Y)
		{
			for (int32 X = Texel(140.0); X < Texel(260.0); ++X)
			{
				const FColor Page = Layer.PageTexel(X, Y);
				Differ += Layer.WindowTexel(X, Y) != Page ? 1 : 0;
				Ink += Page != Neutral ? 1 : 0;
			}
		}
		AddInfo(FString::Printf(TEXT("yaw %.2f: %lld pages reused, %d inked texels in the pages, %d window texels differ"), Yaw,
			Layer.Stats().Evicted, Ink, Differ));
		TestTrue(TEXT("the drive left ink in the pages"), Ink > 0);
		TestEqual(TEXT("every window texel is what the pages hold"), Differ, 0);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionTreadWindowTest, "Contention.Tread.Window", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FContentionTreadWindowTest::RunTest(const FString&)
{
	FLayer Layer(DefaultPageBudget);
	TestFalse(TEXT("a focus near the centre leaves the window"), Layer.Recentre(FVector2f(500.f, 500.f)));
	Drive(Layer, 470.0, 520.0, 0.5, 100, Always);
	TestTrue(TEXT("the prints are in the window"), Inked(Layer, 475.0, 515.0) > 0.9);
	// The camera goes away and comes back: the window moves by whole pages, the pages keep the ink, the window shows it again.
	TestTrue(TEXT("a far focus moves the window"), Layer.Recentre(FVector2f(250.f, 250.f)));
	const FIntPoint O = Layer.WindowOrigin();
	TestTrue(TEXT("by whole pages"), O.X % PageTexels == 0 && O.Y % PageTexels == 0);
	const FLinearColor Area = Layer.Area();
	TestTrue(TEXT("TreadArea: the window's south-west corner and 1 / width"), FMath::IsNearlyEqual(Area.R, O.X / 16.f)
		&& FMath::IsNearlyEqual(Area.G, O.Y / 16.f) && FMath::IsNearlyEqual(Area.B, 1.f / WindowM));
	TestTrue(TEXT("the focus is within a page of the centre"), FMath::Abs(250.f - (Area.R + WindowM / 2)) <= 8.f && FMath::Abs(250.f - (Area.G + WindowM / 2)) <= 8.f);
	TestEqual(TEXT("prints outside the window are not in it"), Inked(Layer, 475.0, 515.0), 0.0);
	// Only the pages that held ink are cleared and sent again on a move (#1235): no level may keep the old place's ink.
	Layer.Upload();
	int32 Stale = 0;
	for (int32 L = 0; L < WindowMips; L += 3)
	{
		for (int32 J = 0; J < (WindowTexels >> L); ++J)
		{
			for (int32 I = 0; I < (WindowTexels >> L); ++I)
			{
				Stale += Layer.WindowTexel(O.X + (I << L), O.Y + (J << L), L) != Neutral ? 1 : 0;
			}
		}
	}
	TestEqual(TEXT("nothing of the old place in any level"), Stale, 0);
	TestTrue(TEXT("but still in the pages"), Layer.Pressure(FVector2f(495.f, static_cast<float>(BeltY))) > BendFrom);
	TestTrue(TEXT("back again"), Layer.Recentre(FVector2f(500.f, 500.f)));
	TestTrue(TEXT("the prints are drawn again"), Inked(Layer, 475.0, 515.0) > 0.9);
	Layer.Upload();
	const int32 MX = Texel(495.0) & ~1, MY = Texel(BeltY) & ~1;
	const int32 Mean = (Layer.WindowTexel(MX, MY).R + Layer.WindowTexel(MX + 1, MY).R + Layer.WindowTexel(MX, MY + 1).R + Layer.WindowTexel(MX + 1, MY + 1).R + 2) / 4;
	TestEqual(TEXT("and their mips with them"), static_cast<int32>(Layer.WindowTexel(MX, MY, 1).R), Mean);
	TestFalse(TEXT("a focus off the map is ignored"), Layer.Recentre(FVector2f(NAN, 0.f)));
	// A clear (a new viewer, a rewind, a fresh battle): nothing left, every page reported.
	Layer.Reset();
	TestEqual(TEXT("no pressure after a clear"), Layer.Pressure(FVector2f(495.f, static_cast<float>(BeltY))), 0.f);
	TestEqual(TEXT("no window texel after a clear"), Inked(Layer, 475.0, 515.0), 0.0);
	TArray<FBox2f> Inked, Cleared;
	Layer.TakeChanges(Inked, Cleared);
	TestTrue(TEXT("its pages reported cleared"), Cleared.Num() > 0 && Inked.IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionTreadRulesTest, "Contention.Tread.Rules", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FContentionTreadRulesTest::RunTest(const FString&)
{
	// simcore::TerrainClass numbers: Open 0, Road 1, Track 2, Field 3, Forest 4, Urban 5, Water 6, Marsh 7.
	TestEqual(TEXT("open ground is turf"), BedFor(0, false, false), EBed::Turf);
	TestEqual(TEXT("a road is paving"), BedFor(1, false, false), EBed::Paving);
	TestEqual(TEXT("a track is soil"), BedFor(2, false, false), EBed::Soil);
	TestEqual(TEXT("a field is turf"), BedFor(3, false, false), EBed::Turf);
	TestEqual(TEXT("a ploughed field is soil"), BedFor(3, true, false), EBed::Soil);
	TestEqual(TEXT("built-up ground is paving"), BedFor(5, false, false), EBed::Paving);
	TestEqual(TEXT("water takes nothing"), BedFor(6, false, false), EBed::None);
	TestEqual(TEXT("marsh takes nothing"), BedFor(7, false, false), EBed::None);
	TestEqual(TEXT("a feature's cell takes nothing"), BedFor(0, false, true), EBed::None);
	TestTrue(TEXT("TREAD.md's trial wetness"), BedWet(EBed::Turf) == 0.22 && BedWet(EBed::Soil) == 0.47 && BedWet(EBed::Paving) == 0.0);
	TestTrue(TEXT("no bend below the threshold"), BendScale(BendFrom).Equals(FVector::OneVector));
	TestTrue(TEXT("full pressure: wider by 0.23, lower by 0.87"), BendScale(1.f).Equals(FVector(1.23, 1.23, 0.13), 1e-6));
	TestEqual(TEXT("the page key of a point"), PageKey(FVector2f(17.f, 33.f)), 1 + 4096 * 2);
	return true;
}

#endif
