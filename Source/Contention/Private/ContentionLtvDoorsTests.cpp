#include "ContentionLtvDoors.h"

#include "ContentionUnitArt.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Materials/MaterialInstance.h"
#include "Misc/AutomationTest.h"

using namespace ContentionLtvDoors;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionLtvDoorsContactTest, "Contention.Units.LtvDoors.Contact",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #907 step 4: which door a side hit's line meets, from the compiled-in table (Codex's doors.json).
bool FContentionLtvDoorsContactTest::RunTest(const FString&)
{
	TestEqual(TEXT("table pinned to the doors.json DOORS.md names"), FString(TableSha256()),
		FString(TEXT("93e576b0f6e8138ab734a80a91458d58f1f271e0c4b691e0190581a2093eed2c")));
	TestTrue(TEXT("adc ltv has the kit (any case)"), HasKit(TEXT("ADC_LTV")));
	TestTrue(TEXT("edp ltv has the kit"), HasKit(TEXT("edp_ltv")));
	TestFalse(TEXT("an mbt has none"), HasKit(TEXT("adc_mbt")));
	TestFalse(TEXT("another faction's ltv has none"), HasKit(TEXT("psa_ltv")));

	// The intact pose's doors hang on their pins unturned; the damaged pose's rotation is the table's R (a door point p at
	// Pin + R p): its X column is (0.999940, -0.000583, -0.010984).
	FVector Pin;
	FQuat Rotation;
	TestTrue(TEXT("intact mount"), DoorMount(TEXT("adc_ltv"), EPose::Intact, EKey::PosFront, Pin, Rotation));
	TestTrue(TEXT("pos front pin: the vehicle's left, -Y"), Pin.Equals(FVector(72.8, -104.8, 126.0), 0.01));
	TestTrue(TEXT("intact: no turn"), Rotation.Equals(FQuat::Identity, 1e-5));
	TestTrue(TEXT("damaged mount"), DoorMount(TEXT("edp_ltv"), EPose::Damaged, EKey::NegRear, Pin, Rotation));
	TestTrue(TEXT("damaged neg rear pin"), Pin.Equals(FVector(-94.6082, 111.3833, 111.1182), 0.01));
	TestTrue(TEXT("damaged: R's X column"), Rotation.RotateVector(FVector::XAxisVector).Equals(FVector(0.999940, -0.000583, -0.010984), 1e-4));
	TestTrue(TEXT("damaged: R's Z column"), Rotation.RotateVector(FVector::ZAxisVector).Equals(FVector(0.011000, 0.052972, 0.998535), 1e-4));
	TestFalse(TEXT("no mount without the kit"), DoorMount(TEXT("adc_mbt"), EPose::Intact, EKey::PosFront, Pin, Rotation));

	const FDoors Whole;
	// A level broadside from the left (sim side +1, Unreal -Y) at the plate's height, travelling inward (+Y).
	const FVector LeftFrom(0, -900, 130), LeftTo(0, 0, 130);
	FContact C = Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, +1, LeftFrom, LeftTo);
	TestEqual(TEXT("left broadside: plate"), C.Surface, ESurface::Plate);
	TestEqual(TEXT("left broadside: pos front"), C.Key, EKey::PosFront);
	TestTrue(TEXT("on the skin, about 100 cm off the centreline"), FMath::IsNearlyEqual(C.Point.Y, -100.6, 1.5) && C.Point.X == 0.0);
	TestTrue(TEXT("along the line"), FMath::IsNearlyEqual(C.Along, static_cast<float>((900.0 + C.Point.Y) / 900.0), 1e-4f));
	TestEqual(TEXT("the sim's side decides: a right-side verdict meets nothing from the left"),
		Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, -1, LeftFrom, LeftTo).Surface, ESurface::None);
	TestEqual(TEXT("no side (front, rear, top): nothing"), Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, 0, LeftFrom, LeftTo).Surface,
		ESurface::None);
	TestEqual(TEXT("a line leaving the hull did not come from outside"),
		Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, +1, LeftTo, LeftFrom).Surface, ESurface::None);
	C = Resolve(TEXT("edp_ltv"), EPose::Intact, Whole, -1, FVector(0, 900, 130), FVector(0, 0, 130));
	TestEqual(TEXT("right broadside: neg front"), C.Key, EKey::NegFront);
	C = Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, +1, FVector(-170, -900, 130), FVector(-170, 0, 130));
	TestEqual(TEXT("further back: the rear door"), C.Key, EKey::PosRear);
	TestEqual(TEXT("the pillar between them: nothing"),
		Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, +1, FVector(-91, -900, 130), FVector(-91, 0, 130)).Surface, ESurface::None);
	TestEqual(TEXT("the bonnet ahead of the front door: nothing"),
		Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, +1, FVector(150, -900, 130), FVector(150, 0, 130)).Surface, ESurface::None);
	// The front pane stands about 178-211 cm up (pin 126 + 52..85).
	const FVector HighFrom(-60, -900, 195), HighTo(-60, 0, 195);
	C = Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, +1, HighFrom, HighTo);
	TestEqual(TEXT("high: the pane"), C.Surface, ESurface::Glass);
	TestEqual(TEXT("high: pos front"), C.Key, EKey::PosFront);
	FDoors Broken;
	Broken.Skin[static_cast<int32>(EKey::PosFront)] = ESkin::Broken;
	TestEqual(TEXT("a broken pane stops nothing: the line goes through the opening"),
		Resolve(TEXT("adc_ltv"), EPose::Intact, Broken, +1, HighFrom, HighTo).Surface, ESurface::None);
	TestEqual(TEXT("a broken door's plate still stops it"), Resolve(TEXT("adc_ltv"), EPose::Intact, Broken, +1, LeftFrom, LeftTo).Surface,
		ESurface::Plate);
	FDoors Gone;
	Gone.Skin[static_cast<int32>(EKey::PosFront)] = ESkin::Missing;
	TestEqual(TEXT("a missing door is met by nothing"), Resolve(TEXT("adc_ltv"), EPose::Intact, Gone, +1, LeftFrom, LeftTo).Surface,
		ESurface::None);
	TestTrue(TEXT("split once a door is not whole"), Gone.IsSplit() && Broken.IsSplit() && !Whole.IsSplit());
	// The damaged pose leans (its left side rides higher): the same line still meets its pos front plate.
	C = Resolve(TEXT("adc_ltv"), EPose::Damaged, Whole, +1, LeftFrom, LeftTo);
	TestEqual(TEXT("damaged pose: pos front plate"), C.Key, EKey::PosFront);
	TestEqual(TEXT("unknown unit: nothing"), Resolve(TEXT("adc_mbt"), EPose::Intact, Whole, +1, LeftFrom, LeftTo).Surface, ESurface::None);
	TestEqual(TEXT("NaN line: nothing"),
		Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, +1, FVector(NAN, -900, 130), LeftTo).Surface, ESurface::None);

	// Grazing lines: both pass the plate at x 0, z 130 (y -101 there), one at the limit and one past it. Along X: 3 cm per cm
	// inward meets the plate; 4 cm per cm does not. Along Z: 1 cm per cm meets it; 2 cm per cm does not.
	TestEqual(TEXT("raking at 3:1 along: still the plate"),
		Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, +1, FVector(-600, -300, 130), FVector(300, 0, 130)).Surface, ESurface::Plate);
	TestEqual(TEXT("raking at 4:1 along: nothing"),
		Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, +1, FVector(-800, -300, 130), FVector(400, 0, 130)).Surface, ESurface::None);
	TestEqual(TEXT("dropping 1:1: still the plate"),
		Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, +1, FVector(0, -150, 179), FVector(0, 0, 29)).Surface, ESurface::Plate);
	TestEqual(TEXT("plunging 2:1: nothing"),
		Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, +1, FVector(0, -150, 228), FVector(0, 0, -72)).Surface, ESurface::None);

	// The drawn aim point stops 180 cm out (short of the skin at about 101 cm): carried on through the hull it meets the plate.
	const FVector Muzzle(0, -4000, 145), Aim(0, -180, 120);
	TestEqual(TEXT("the aim point alone stops short"), Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, +1, Muzzle, Aim).Surface,
		ESurface::None);
	const FVector Through = ThroughHull(Muzzle, Aim);
	TestTrue(TEXT("carried ThroughHullCm on, same direction"),
		FMath::IsNearlyEqual(FVector::Dist(Aim, Through), ThroughHullCm, 1e-6)
			&& (Through - Aim).GetSafeNormal().Equals((Aim - Muzzle).GetSafeNormal(), 1e-9));
	C = Resolve(TEXT("adc_ltv"), EPose::Intact, Whole, +1, Muzzle, Through);
	TestEqual(TEXT("then the plate"), C.Surface, ESurface::Plate);
	TestEqual(TEXT("then pos front"), C.Key, EKey::PosFront);
	TestTrue(TEXT("on the skin, about 100 cm off the centreline"), FMath::IsNearlyEqual(C.Point.Y, -100.6, 1.5));
	TestTrue(TEXT("meeting points: To unchanged"), ThroughHull(Aim, Aim) == Aim);
	TestTrue(TEXT("not finite: To unchanged"), ThroughHull(FVector(NAN, 0, 0), Aim) == Aim);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionLtvDoorsRespondTest, "Contention.Units.LtvDoors.Respond",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #907 step 4: what a confirmed hit does to the door it meets; never back.
bool FContentionLtvDoorsRespondTest::RunTest(const FString&)
{
	TestEqual(TEXT("a bounce leaves the plate"), Respond(ESkin::Whole, ESurface::Plate, false, false), ESkin::Whole);
	TestEqual(TEXT("a bounce leaves the pane"), Respond(ESkin::Whole, ESurface::Glass, false, true), ESkin::Whole);
	TestEqual(TEXT("a penetration breaks the pane"), Respond(ESkin::Whole, ESurface::Glass, true, false), ESkin::Broken);
	TestEqual(TEXT("a penetration bends the plate"), Respond(ESkin::Whole, ESurface::Plate, true, false), ESkin::Bent);
	TestEqual(TEXT("and a broken door's"), Respond(ESkin::Broken, ESurface::Plate, true, false), ESkin::Bent);
	TestEqual(TEXT("a heavy round tears the door off"), Respond(ESkin::Whole, ESurface::Plate, true, true), ESkin::Missing);
	// A pane only ever loses its glass (DOOR_CONTACT.md 3: "glass can lose its pane. plate can bend or separate").
	TestEqual(TEXT("a heavy round through the pane only breaks it"), Respond(ESkin::Whole, ESurface::Glass, true, true), ESkin::Broken);
	TestEqual(TEXT("a heavy round tears a bent door off"), Respond(ESkin::Bent, ESurface::Plate, true, true), ESkin::Missing);
	TestEqual(TEXT("a bent door stays bent under a light round"), Respond(ESkin::Bent, ESurface::Plate, true, false), ESkin::Bent);
	TestEqual(TEXT("never back to a broken pane"), Respond(ESkin::Bent, ESurface::Glass, true, false), ESkin::Bent);
	TestEqual(TEXT("nothing met: as it was"), Respond(ESkin::Broken, ESurface::None, true, true), ESkin::Broken);
	TestEqual(TEXT("heavy is the anti-tank and cannon damage"), HeavyDamage, 7.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionLtvDoorsKitTest, "Contention.Units.LtvDoors.Kit",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #907 step 4: the asset names and the installed kit (tools/unreal/setup_ltv_doors.py) as the battle view binds it.
bool FContentionLtvDoorsKitTest::RunTest(const FString&)
{
	TestEqual(TEXT("driving carrier"), DrivingCarrierPath(TEXT("ADC_LTV"), EPose::Damaged),
		FString(TEXT("/Game/Units/Vehicles/Doors/SM_adc_ltv_damaged_carrier.SM_adc_ltv_damaged_carrier")));
	TestEqual(TEXT("driving panel"), DrivingPanelPath(TEXT("edp_ltv"), EKey::PosRear, ESkin::Bent),
		FString(TEXT("/Game/Units/Vehicles/Doors/SM_edp_ltv_pos_rear_bent.SM_edp_ltv_pos_rear_bent")));
	TestTrue(TEXT("a missing door has no mesh"), DrivingPanelPath(TEXT("edp_ltv"), EKey::PosRear, ESkin::Missing).IsEmpty());
	TestEqual(TEXT("wreck carrier"), WreckCarrierPath(TEXT("adc_ltv"), TEXT("turret_off")),
		FString(TEXT("/Game/Units/Vehicles/Combat/Wreck13/Doors/SM_adc_ltv_turret_off_carrier.SM_adc_ltv_turret_off_carrier")));
	TestEqual(TEXT("wreck panel"), WreckPanelPath(TEXT("adc_ltv"), TEXT("burnt"), EKey::NegFront, ESkin::Broken),
		FString(TEXT("/Game/Units/Vehicles/Combat/Wreck13/Doors/SM_adc_ltv_burnt_neg_front_broken.SM_adc_ltv_burnt_neg_front_broken")));
	TestTrue(TEXT("unusable unit: no path"), DrivingCarrierPath(TEXT("../.."), EPose::Intact).IsEmpty());
	TestEqual(TEXT("door socket"), DoorSocket(EKey::PosFront), FName(TEXT("Door_pos_front")));

	// The installed kit: every carrier seats the turret; every wreck carrier has its four door sockets; every panel loads.
	static const TCHAR* const Bodies[] = {TEXT("burnt"), TEXT("disabled"), TEXT("turret_off")};
	for (const TCHAR* Unit : {TEXT("adc_ltv"), TEXT("edp_ltv")})
	{
		for (int32 P = 0; P < static_cast<int32>(EPose::Count); ++P)
		{
			const UStaticMesh* Carrier = LoadObject<UStaticMesh>(nullptr, *DrivingCarrierPath(Unit, static_cast<EPose>(P)));
			TestTrue(FString::Printf(TEXT("%s driving carrier %d with its Turret socket"), Unit, P),
				Carrier && Carrier->FindSocket(ContentionUnitArt::TurretSocket));
		}
		for (const TCHAR* Body : Bodies)
		{
			const UStaticMesh* Carrier = LoadObject<UStaticMesh>(nullptr, *WreckCarrierPath(Unit, Body));
			TestTrue(FString::Printf(TEXT("%s %s wreck carrier with its Turret socket"), Unit, Body),
				Carrier && Carrier->FindSocket(ContentionUnitArt::TurretSocket));
			for (int32 K = 0; Carrier && K < KeyCount; ++K)
			{
				TestNotNull(*FString::Printf(TEXT("%s %s Door socket %d"), Unit, Body, K), Carrier->FindSocket(DoorSocket(static_cast<EKey>(K))));
			}
		}
		for (int32 K = 0; K < KeyCount; ++K)
		{
			for (int32 S = 0; S < ShapeCount; ++S)
			{
				const FString Driving = DrivingPanelPath(Unit, static_cast<EKey>(K), static_cast<ESkin>(S));
				TestNotNull(*Driving, LoadObject<UStaticMesh>(nullptr, *Driving));
				for (const TCHAR* Body : Bodies)
				{
					const FString Wreck = WreckPanelPath(Unit, Body, static_cast<EKey>(K), static_cast<ESkin>(S));
					TestNotNull(*Wreck, LoadObject<UStaticMesh>(nullptr, *Wreck));
				}
			}
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionLtvDoorsCreaseTest, "Contention.Units.LtvDoors.Crease",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// #1164: Codex's folded finish (tools/unreal/setup_ltv_crease.py, tools/art/court/CREASE.md) on slot 0 of every bent door, driving
// and wreck, and on nothing else: the whole and broken doors keep the kit's own material. The battle view sets no override material
// on a door panel (PlaceDoorPanels), so the mesh's slot 0 is what draws.
bool FContentionLtvDoorsCreaseTest::RunTest(const FString&)
{
	const FString Folder = TEXT("/Game/Units/Vehicles/Crease/"); // setup_ltv_crease.OUT
	static const TCHAR* const Bodies[] = {TEXT("burnt"), TEXT("disabled"), TEXT("turret_off")};
	int32 Folded = 0;
	for (const TCHAR* Unit : {TEXT("adc_ltv"), TEXT("edp_ltv")})
	{
		for (int32 K = 0; K < KeyCount; ++K)
		{
			for (int32 S = 0; S < ShapeCount; ++S)
			{
				TArray<FString> Paths = {DrivingPanelPath(Unit, static_cast<EKey>(K), static_cast<ESkin>(S))};
				for (const TCHAR* Body : Bodies)
				{
					Paths.Add(WreckPanelPath(Unit, Body, static_cast<EKey>(K), static_cast<ESkin>(S)));
				}
				for (const FString& Path : Paths)
				{
					const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path);
					const UMaterialInterface* Material = Mesh ? Mesh->GetMaterial(0) : nullptr;
					if (!TestNotNull(*FString::Printf(TEXT("%s slot 0"), *Path), Material))
					{
						continue;
					}
					if (static_cast<ESkin>(S) == ESkin::Bent)
					{
						// MI_<unit>_<body_><key>_bent for SM_<unit>_<body_><key>_bent; its parent M_Fold_<adc|edp|char> beside it.
						const FString Name = TEXT("MI_") + Mesh->GetName().RightChop(3);
						TestEqual(*FString::Printf(TEXT("%s wears its fold"), *Path), Material->GetPathName(), Folder + Name + TEXT(".") + Name);
						const UMaterialInstance* Instance = Cast<UMaterialInstance>(Material);
						TestTrue(*FString::Printf(TEXT("%s fold's parent is in %s"), *Path, *Folder),
							Instance && Instance->Parent && Instance->Parent->GetPathName().StartsWith(Folder + TEXT("M_Fold_")));
						++Folded;
					}
					else
					{
						TestFalse(*FString::Printf(TEXT("%s keeps the kit's material"), *Path), Material->GetPathName().StartsWith(Folder));
					}
				}
			}
		}
	}
	TestEqual(TEXT("bent doors with a fold (crease.bindings())"), Folded, 32);
	return true;
}
