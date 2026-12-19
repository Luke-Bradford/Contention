#include "ContentionLtvPaint.h"

#include "ContentionUnitArt.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Materials/MaterialInstance.h"
#include "Misc/AutomationTest.h"

#include <limits>

using namespace ContentionLtvPaint;
using ContentionLtvDoors::EPose;
using ContentionLtvDoors::ESurface;

namespace
{
// Every sample point of a sheet maps back onto itself (Codex's checkSheet): both faces and the fold.
bool SheetRoundTrips(const FQuad& Q, EKey Key)
{
	for (int32 I = 0; I <= 20; ++I)
	{
		for (int32 J = 0; J <= 20; ++J)
		{
			const FVector P = Q.At(I * 0.05, J * 0.05);
			const FSlot M = Project(Q, Key, P, FVector(1, 2, 3), EFinish::Penetration, 5.0);
			if (M.Radius != 5.f || (Q.At(M.U, M.V) - P).SizeSquared() >= 1e-6)
			{
				return false;
			}
		}
	}
	return true;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionLtvPaintMarksTest, "Contention.Units.LtvPaint.Marks",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #1174: Codex's paint history (plate_scars.h, tested by his test_plate_scars.cpp `synthetic`), ported case by case on his own
// synthetic sheet.
bool FContentionLtvPaintMarksTest::RunTest(const FString&)
{
	TestEqual(TEXT("front doors are 160 cm"), Width(EKey::NegFront), 160.f);
	TestEqual(TEXT("rear doors are 138 cm"), Width(EKey::PosRear), 138.f);
	const EKey Key = EKey::NegFront;
	const FQuad Q{FVector(0, 0, 0), FVector(160, 0, 0), FVector(160, 0, 52), FVector(4, 18, 40)};
	TestTrue(TEXT("both faces and the fold round-trip"), SheetRoundTrips(Q, Key));
	for (const double X : {0.9999, 1.0, 1.0001})
	{
		// Both cross products have length X (cm^2): valid only above 1.
		const FQuad Tiny{FVector(0, 0, 0), FVector(X, 0, 0), FVector(X, 0, 1), FVector(0, 0, 1)};
		TestEqual(*FString::Printf(TEXT("minimum area at %g"), X), Tiny.IsValid(), X > 1.0);
		for (const double U : {0.25, 0.75})
		{
			const FSlot M = Project(Tiny, Key, Tiny.At(U, 0.5), FVector(0, 1, 0), EFinish::Penetration, 1.0);
			TestEqual(*FString::Printf(TEXT("either face at %g, u %g"), X, U), M.Radius > 0.f, X > 1.0);
		}
	}

	FHistory H;
	FSlot Hit;
	const FVector Local(115, 0, 12), Travel(-1, -2, 1);
	auto Apply = [&](ESkin Current, ESurface Surface, EKey K, ESkin Observed, const FVector& P, const FVector& In, EFinish F, double R) {
		return H.RecordLocal(&Q, Current, Surface, K, Observed, P, In, F, R, &Hit);
	};
	TestFalse(TEXT("no marks at first"), H.Any());
	TestTrue(TEXT("a bounce on a whole door scrapes it"), Apply(ESkin::Whole, ESurface::Plate, Key, ESkin::Whole, Local, Travel, EFinish::Scrape, 3.0));
	TestTrue(TEXT("and splits the vehicle"), H.Any());
	TestEqual(TEXT("a scrape's radius is negative"), Hit.Radius, -3.f);
	const FPaintData Old = H.Pack(&Q, Key);
	TestFalse(TEXT("the same mark twice is one mark"), Apply(ESkin::Whole, ESurface::Plate, Key, ESkin::Whole, Local, Travel, EFinish::Scrape, 3.0));
	TestTrue(TEXT("a refused mark reports none"), Hit == FSlot());
	TestTrue(TEXT("and leaves the paint"), H.Pack(&Q, Key) == Old);
	for (const ESurface S : {ESurface::None, ESurface::Glass})
	{
		TestFalse(TEXT("a pane or nothing takes no paint"), Apply(ESkin::Whole, S, Key, ESkin::Whole, FVector(120, 0, 8), Travel, EFinish::Scrape, 3.0));
	}
	TestFalse(TEXT("an invalid key"), Apply(ESkin::Whole, ESurface::Plate, EKey::Count, ESkin::Whole, FVector(120, 0, 8), Travel, EFinish::Scrape, 3.0));
	TestFalse(TEXT("a stale contact (bent now, whole when resolved)"),
		Apply(ESkin::Bent, ESurface::Plate, Key, ESkin::Whole, FVector(120, 0, 8), FVector(1, 2, 3), EFinish::Scrape, 3.0));
	TestFalse(TEXT("no sheet"), H.RecordLocal(nullptr, ESkin::Whole, ESurface::Plate, Key, ESkin::Whole, Local, Travel, EFinish::Scrape, 3.0));

	// A second hit on folded steel keeps both traces (Codex: "second hit on folded steel", "both traces").
	FQuad Bent = Q;
	Bent.D.Y = 23.0;
	FHistory Two;
	TestTrue(TEXT("the first scrape"), Two.RecordLocal(&Q, ESkin::Whole, ESurface::Plate, Key, ESkin::Whole, Local, Travel, EFinish::Scrape, 3.0));
	TestTrue(TEXT("a pit on the folded door"), Two.RecordLocal(&Bent, ESkin::Bent, ESurface::Plate, Key, ESkin::Bent, Bent.At(0.28, 0.76),
		FVector(1, 2, 3), EFinish::Penetration, 7.0));
	const FPaintData Repeated = Two.Pack(&Bent, Key);
	TestTrue(TEXT("both traces"), Repeated.Values[19] == -3.f && Repeated.Values[23] == 7.f && FMath::IsNearlyEqual(Repeated.Values[20], 0.28f, 1e-5f)
		&& FMath::IsNearlyEqual(Repeated.Values[21], 0.76f, 1e-5f));
	TestTrue(TEXT("a reset vehicle has none"), !FHistory().Any() && FHistory().Pack(&Bent, Key) == FPaintData());

	// The pack: the drawn sheet's corners, the width at 3, the marks from 16; the travel's angle on the sheet.
	TestEqual(TEXT("width in the first W"), Old.Values[3], 160.f);
	TestEqual(TEXT("first mark's radius at 19"), Old.Values[19], -3.f);
	TestTrue(TEXT("travel direction (atan2(1, -1))"), FMath::IsNearlyEqual(Old.Values[18], static_cast<float>(FMath::Atan2(1.0, -1.0)), 1e-5f));
	TestTrue(TEXT("corners"), Old.Values[4] == 160.f && Old.Values[12] == 4.f && Old.Values[13] == 18.f && Old.Values[14] == 40.f);
	const FPaintData OnBent = H.Pack(&Bent, Key);
	TestTrue(TEXT("follows the bend: the corner moves, the mark stays"), Old.Values[13] != OnBent.Values[13] && Old.Values[16] == OnBent.Values[16]
		&& Old.Values[17] == OnBent.Values[17]);
	TestTrue(TEXT("a missing door packs nothing"), H.Pack(nullptr, Key) == FPaintData());
	TestTrue(TEXT("another door packs nothing"), H.Pack(&Q, EKey::PosFront) == FPaintData() && !H.Pack(&Q, EKey::PosFront).IsMarked());
	FHistory Sparse;
	Sparse.Doors[0].Slots[3] = H.Doors[0].Slots[0];
	const FPaintData Last = Sparse.Pack(&Q, Key);
	TestTrue(TEXT("only the last slot set"), Last.Values[3] == 160.f && Last.Values[19] == 0.f && Last.Values[31] == -3.f);
	for (const bool bFirst : {true, false})
	{
		FQuad Degenerate = Q;
		(bFirst ? Degenerate.B : Degenerate.D) = Q.C;
		TestTrue(TEXT("a degenerate sheet packs nothing"), H.Pack(&Degenerate, Key) == FPaintData());
		FHistory Empty;
		TestFalse(TEXT("and takes no mark"), Empty.RecordLocal(&Degenerate, ESkin::Whole, ESurface::Plate, Key, ESkin::Whole, Local, Travel,
			EFinish::Penetration, 4.0) || Empty.Any());
	}
	const FVector Heading(-1, -2, 1);
	for (const double Off : {0.05, 0.0999, 0.10, 0.1001})
	{
		const FSlot M = Project(Q, Key, Local + FVector(0, Off, 0), Heading, EFinish::Penetration, 3.0);
		TestEqual(*FString::Printf(TEXT("1 mm off the plane at %g"), Off), M.Radius > 0.f, Off < 0.10);
	}
	const double NaN = std::numeric_limits<double>::quiet_NaN();
	for (const FVector& In : {FVector::ZeroVector, FVector(NaN, 1, 2), FVector(0, -1, 0)})
	{
		TestEqual(TEXT("a scrape needs travel along the metal"), Project(Q, Key, Local, In, EFinish::Scrape, 3.0).Radius, 0.f);
	}
	for (const double R : {NaN, 0.0, -1.0, 100.0, 0.2, 14.1})
	{
		TestEqual(*FString::Printf(TEXT("radius %g is outside 0.25..14"), R), Project(Q, Key, Local, Heading, EFinish::Penetration, R).Radius, 0.f);
	}
	for (const FVector& P : {FVector(NaN, 0, 0), FVector(300, 0, 1), FVector(110, 2, 10)})
	{
		TestEqual(TEXT("off the plate"), Project(Q, Key, P, Heading, EFinish::Penetration, 3.0).Radius, 0.f);
	}
	TestEqual(TEXT("no verdict, no mark"), Project(Q, Key, Local, Heading, EFinish::None, 3.0).Radius, 0.f);

	// Four slots: a scrape gives way first, four pits never give way to a scrape, the oldest pit to a new one.
	FMarks M;
	for (const float R : {1.f, -2.f, 3.f, 4.f, 5.f})
	{
		TestTrue(*FString::Printf(TEXT("insert %g"), R), M.Add({0.2f, 0.4f, 0.f, R}));
	}
	TestTrue(TEXT("the scrape went first"), M.Slots[0].Radius == 1.f && M.Slots[1].Radius == 3.f && M.Slots[3].Radius == 5.f);
	TestFalse(TEXT("four pits keep their place against a scrape"), M.Add({0.4f, 0.f, 0.f, -1.f}));
	TestTrue(TEXT("the oldest pit gives way to a new one"), M.Add({0.f, 0.f, 0.f, 6.f}) && M.Slots[0].Radius == 3.f && M.Slots[3].Radius == 6.f);
	TestFalse(TEXT("no mark is no mark"), M.Add(FSlot()));

	TestEqual(TEXT("light scrape"), MarkRadiusCm(EFinish::Scrape, false), 4.0);
	TestEqual(TEXT("heavy pit (Codex's 9 cm)"), MarkRadiusCm(EFinish::Penetration, true), 9.0);
	TestEqual(TEXT("no finish"), MarkRadiusCm(EFinish::None, true), 0.0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionLtvPaintSheetsTest, "Contention.Units.LtvPaint.Sheets",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #1174: the compiled-in sheets (Codex's plates.json) and the battle's own path to them: a line from outside to a point on each
// door's plate resolves to that door (ContentionLtvDoors::Resolve, the same faces) and leaves its mark there (RecordHit, the same
// call ApplyDoorHit makes), in both driving poses; the mark packs for every wreck body unchanged (Codex's `fitted`).
bool FContentionLtvPaintSheetsTest::RunTest(const FString&)
{
	TestEqual(TEXT("table pinned to PLATE_SCARS.md's plates.json"), FString(TableSha256()),
		FString(TEXT("c974e16f6beec1cdd56bf8a1f95c6daf9bbdea2c38374c404b078f2959182c91")));
	TestNull(TEXT("a missing door has no sheet"), Sheet(TEXT("adc_ltv"), EBody::Driving, EKey::NegFront, ESkin::Missing));
	TestNull(TEXT("an mbt has none"), Sheet(TEXT("adc_mbt"), EBody::Driving, EKey::NegFront, ESkin::Whole));
	TestNotNull(TEXT("any case"), Sheet(TEXT("EDP_LTV"), EBody::TurretOff, EKey::PosRear, ESkin::Bent));
	TestEqual(TEXT("driving plate material"), PlateMaterialPath(TEXT("edp_ltv"), EBody::Driving),
		FString(TEXT("/Game/Units/Vehicles/Plate13/M_Plate13_edp.M_Plate13_edp")));
	TestEqual(TEXT("wreck plate material: the char"), PlateMaterialPath(TEXT("adc_ltv"), EBody::Disabled),
		FString(TEXT("/Game/Units/Vehicles/Plate13/M_Plate13_char.M_Plate13_char")));
	TestEqual(TEXT("dent instance: MI_ + the mesh name without SM_"), DentInstancePath(TEXT("adc_ltv"), EBody::TurretOff, EKey::NegRear),
		FString(TEXT("/Game/Units/Vehicles/Dent/MI_adc_ltv_turret_off_neg_rear_bent.MI_adc_ltv_turret_off_neg_rear_bent")));
	TestEqual(TEXT("driving dent instance"), DentInstancePath(TEXT("edp_ltv"), EBody::Driving, EKey::PosFront),
		FString(TEXT("/Game/Units/Vehicles/Dent/MI_edp_ltv_pos_front_bent.MI_edp_ltv_pos_front_bent")));
	TestTrue(TEXT("no path without the kit"), PlateMaterialPath(TEXT("adc_mbt"), EBody::Driving).IsEmpty()
		&& DentInstancePath(TEXT("adc_mbt"), EBody::Driving, EKey::NegFront).IsEmpty());

	int32 Sheets = 0, Marked = 0;
	for (const TCHAR* Unit : {TEXT("adc_ltv"), TEXT("edp_ltv")})
	{
		for (int32 K = 0; K < ContentionLtvDoors::KeyCount; ++K)
		{
			const EKey Key = static_cast<EKey>(K);
			const bool bLeft = Key == EKey::PosFront || Key == EKey::PosRear;
			for (int32 S = 0; S < ContentionLtvDoors::ShapeCount; ++S)
			{
				const ESkin Shape = static_cast<ESkin>(S);
				for (int32 B = 0; B < static_cast<int32>(EBody::Count); ++B)
				{
					const FQuad* Q = Sheet(Unit, static_cast<EBody>(B), Key, Shape);
					if (TestNotNull(*FString::Printf(TEXT("%s body %d %s shape %d"), Unit, B, ContentionLtvDoors::KeyName(Key), S), Q))
					{
						TestTrue(*FString::Printf(TEXT("%s body %d %s shape %d round-trips"), Unit, B, ContentionLtvDoors::KeyName(Key), S),
							Q->IsValid() && SheetRoundTrips(*Q, Key));
						++Sheets;
					}
				}
				const FQuad* Driving = Sheet(Unit, EBody::Driving, Key, Shape);
				if (!Driving)
				{
					continue;
				}
				for (int32 P = 0; P < static_cast<int32>(EPose::Count); ++P)
				{
					const EPose Pose = static_cast<EPose>(P);
					FVector Pin;
					FQuat Rotation;
					TestTrue(TEXT("mount"), ContentionLtvDoors::DoorMount(Unit, Pose, Key, Pin, Rotation));
					ContentionLtvDoors::FDoors Doors;
					Doors.Skin[K] = Shape;
					FHistory H;
					for (const double U : {0.24, 0.72})
					{
						// From 3 m outside that side, travelling inward and a little forward and down (Codex's arrow, .5 / 1 / -.2).
						const FVector Point = Pin + Rotation.RotateVector(Driving->At(U, 0.42));
						const FVector Travel(0.5, bLeft ? 1.0 : -1.0, -0.2);
						const FVector From = Point - Travel * 300.0, To = ContentionLtvDoors::ThroughHull(From, Point);
						const ContentionLtvDoors::FContact C = ContentionLtvDoors::Resolve(Unit, Pose, Doors, bLeft ? 1 : -1, From, To);
						const FString What = FString::Printf(TEXT("%s %s %s pose %d u %g"), Unit, ContentionLtvDoors::KeyName(Key),
							S == 0 ? TEXT("whole") : S == 1 ? TEXT("broken") : TEXT("bent"), P, U);
						TestTrue(*(What + TEXT(" meets that door's plate")), C.Surface == ESurface::Plate && C.Key == Key);
						FSlot Mark;
						const bool bMarked = RecordHit(H, Unit, Pose, C, Shape, From, To, true, false, &Mark);
						TestTrue(*(What + TEXT(" leaves its mark where it struck")), bMarked && FMath::IsNearlyEqual(Mark.U, static_cast<float>(U), 1e-3f)
							&& FMath::IsNearlyEqual(Mark.V, 0.42f, 1e-3f) && Mark.Radius == static_cast<float>(MarkRadiusCm(EFinish::Penetration, false)));
						Marked += bMarked ? 1 : 0;
					}
					// The same marks on every body's mesh (knockout keeps them), the drawn sheet's corners with them.
					for (int32 B = 0; B < static_cast<int32>(EBody::Count); ++B)
					{
						const FQuad* Drawn = Sheet(Unit, static_cast<EBody>(B), Key, Shape);
						const FPaintData Data = H.Pack(Drawn, Key);
						TestTrue(TEXT("packed on the body's sheet"), Data.IsMarked() && Data.Values[0] == static_cast<float>(Drawn->A.X)
							&& Data.Values[3] == Width(Key) && Data.Values[19] > 0.f && Data.Values[23] > 0.f && Data.Values[16] < 0.25f
							&& Data.Values[20] > 0.7f);
					}
				}
			}
		}
	}
	TestEqual(TEXT("96 sheets"), Sheets, 96);
	TestEqual(TEXT("every plate takes its two marks in both poses"), Marked, 2 * 4 * 3 * 2 * 2);
	// A pane takes no paint: a whole door's window, from outside at its middle.
	{
		FVector Pin;
		FQuat Rotation;
		ContentionLtvDoors::DoorMount(TEXT("adc_ltv"), EPose::Intact, EKey::NegFront, Pin, Rotation);
		const FVector Pane = Pin + FVector(-75, 0, 80); // above the 52 cm plate, inside the pane's frame
		const FVector From = Pane + FVector(0, 300, 0), To = ContentionLtvDoors::ThroughHull(From, Pane);
		const ContentionLtvDoors::FContact C = ContentionLtvDoors::Resolve(TEXT("adc_ltv"), EPose::Intact, ContentionLtvDoors::FDoors(), -1, From, To);
		FHistory H;
		TestFalse(TEXT("a pane takes no paint"), C.Surface == ESurface::Plate || RecordHit(H, TEXT("adc_ltv"), EPose::Intact, C, ESkin::Whole, From, To,
			false, false));
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionLtvPaintAssetsTest, "Contention.Units.LtvPaint.Assets",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #1174 (tools/unreal/setup_ltv_marks.py): the marks' materials and Codex's closed hulls are installed as the battle view binds
// them. Plate13 for each faction and the char; a Dent instance per bent mesh with its M_Scored parent beside it; the closed hulls
// with three LODs at the hulls' screen sizes and the run-13 hull's Turret socket; each driving door's LODs scaled by its radius
// against its unit's damaged carrier (CLOSED_HULLS.md 3, door_lods.screen_sizes).
bool FContentionLtvPaintAssetsTest::RunTest(const FString&)
{
	static const TCHAR* const Bodies[] = {TEXT("driving"), TEXT("burnt"), TEXT("disabled"), TEXT("turret_off")};
	for (const TCHAR* Unit : {TEXT("adc_ltv"), TEXT("edp_ltv")})
	{
		for (int32 B = 0; B < static_cast<int32>(EBody::Count); ++B)
		{
			const FString PlatePath = PlateMaterialPath(Unit, static_cast<EBody>(B));
			TestNotNull(*FString::Printf(TEXT("%s"), *PlatePath), LoadObject<UMaterialInterface>(nullptr, *PlatePath));
			for (int32 K = 0; K < ContentionLtvDoors::KeyCount; ++K)
			{
				const FString Path = DentInstancePath(Unit, static_cast<EBody>(B), static_cast<EKey>(K));
				const UMaterialInstance* Dent = LoadObject<UMaterialInstance>(nullptr, *Path);
				const FString Side = B == 0 ? FString(Unit).Left(3) : FString(TEXT("char"));
				TestTrue(*FString::Printf(TEXT("%s (%s) has its M_Scored_%s parent"), *Path, Bodies[B], *Side), Dent && Dent->Parent
					&& Dent->Parent->GetPathName() == FString::Printf(TEXT("/Game/Units/Vehicles/Dent/M_Scored_%s.M_Scored_%s"), *Side, *Side));
			}
		}
		const UStaticMesh* Carrier = LoadObject<UStaticMesh>(nullptr, *ContentionLtvDoors::DrivingCarrierPath(Unit, EPose::Damaged));
		for (int32 P = 0; P < static_cast<int32>(EPose::Count); ++P)
		{
			const FString Path = ContentionLtvDoors::ClosedHullPath(Unit, static_cast<EPose>(P));
			const UStaticMesh* Hull = LoadObject<UStaticMesh>(nullptr, *Path);
			if (!TestNotNull(*Path, Hull))
			{
				continue;
			}
			TestEqual(*FString::Printf(TEXT("%s LODs"), *Path), Hull->GetNumSourceModels(), 3);
			static const float Hulls[] = {1.f, 0.3f, 0.12f};
			for (int32 L = 0; L < FMath::Min(3, Hull->GetNumSourceModels()); ++L)
			{
				TestTrue(*FString::Printf(TEXT("%s LOD%d screen size"), *Path, L),
					FMath::IsNearlyEqual(Hull->GetSourceModel(L).ScreenSize.Default, Hulls[L], 1e-4f));
			}
			const FString Run13 = ContentionUnitArt::VehiclePartPath(Unit, P == 0 ? TEXT("Hull") : TEXT("Hull_Damaged"));
			const UStaticMesh* Old = LoadObject<UStaticMesh>(nullptr, *Run13);
			const UStaticMeshSocket* Want = Old ? Old->FindSocket(ContentionUnitArt::TurretSocket) : nullptr;
			const UStaticMeshSocket* Got = Hull->FindSocket(ContentionUnitArt::TurretSocket);
			TestTrue(*FString::Printf(TEXT("%s has %s's Turret socket"), *Path, *Run13), Want && Got && Got->RelativeLocation.Equals(Want->RelativeLocation, 0.01));
		}
		if (!TestNotNull(TEXT("damaged carrier"), Carrier))
		{
			continue;
		}
		const double CarrierRadius = Carrier->GetBounds().SphereRadius;
		for (int32 K = 0; K < ContentionLtvDoors::KeyCount; ++K)
		{
			for (int32 S = 0; S < ContentionLtvDoors::ShapeCount; ++S)
			{
				const FString Path = ContentionLtvDoors::DrivingPanelPath(Unit, static_cast<EKey>(K), static_cast<ESkin>(S));
				const UStaticMesh* Panel = LoadObject<UStaticMesh>(nullptr, *Path);
				if (!TestNotNull(*Path, Panel) || !TestEqual(*FString::Printf(TEXT("%s LODs"), *Path), Panel->GetNumSourceModels(), 3))
				{
					continue;
				}
				const double Ratio = Panel->GetBounds().SphereRadius / CarrierRadius;
				const float Want[] = {1.f, static_cast<float>(0.3 * Ratio), static_cast<float>(0.12 * Ratio)};
				for (int32 L = 0; L < 3; ++L)
				{
					TestTrue(*FString::Printf(TEXT("%s LOD%d screen size %g, want %g"), *Path, L, Panel->GetSourceModel(L).ScreenSize.Default, Want[L]),
						FMath::IsNearlyEqual(Panel->GetSourceModel(L).ScreenSize.Default, Want[L], 1e-4f));
				}
			}
		}
	}
	return true;
}
