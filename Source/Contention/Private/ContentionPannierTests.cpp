#include "ContentionPlates.h"

#include "ContentionFittings.h"
#include "ContentionUnitArt.h"
#include "Engine/StaticMesh.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"
#include "StaticMeshResources.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Units.Pannier;Quit"
// -unattended -nullrhi -nosplash -log
// Codex's turret stowage (#1250; tools/art/court/PANNIER.md, pannier_contact.h): the meshes it swaps in; and, when this project has
// the traced tables (tools/unreal/setup_pannier.py), the cases pannier_check.cpp checks, through the battle's own call on the
// ADC tank's real hull and turret steel: a line from above and behind through the load to the turret deck tears it, a bounce
// scuffs it and a later penetration replaces the scuff, later shots keep the tear, a line that meets the hull first or the turret
// front never marks it, a new vehicle starts clean, a scaled pose and the fixed set mark nothing; and the built meshes.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPannierTest, "Contention.Units.Pannier",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace
{
using namespace ContentionPlates;

// The hull mesh at the origin and the live intact turret on its ring (ContentionFittings: the turret mesh sits on the ring, intact
// pose), turned Yaw degrees.
FTransform TurretAt(double YawDeg)
{
	return FTransform(FRotator(0.0, YawDeg, 0.0), ContentionFittings::AdcMbtRingCm);
}

// pannier_check.cpp's line: from Height cm above the ring, 0.45 cm back per cm of drop, to (X, Y, 72) on the turret's rear deck (the
// measured 72 cm deck), in the ring frame; world cm through Turret.
struct FLine
{
	FVector From, Wear;
};
FLine Deck(const FTransform& Turret, double Y, double X = -150.0, double Height = 360.0)
{
	return {Turret.TransformPosition(FVector(X - 0.45 * (Height - 72.0), Y, Height)), Turret.TransformPosition(FVector(X, Y, 72.0))};
}

FCargoHit Shoot(FTank& Tank, const FTransform& Turret, const FLine& L, bool bPen, const FTransform& HullMesh = FTransform::Identity)
{
	return Tank.RecordCargo(HullMesh, Turret, L.From, L.Wear, bPen);
}
} // namespace

bool FContentionPannierTest::RunTest(const FString&)
{
	TestEqual(TEXT("carrier path"), MeshPath(EMesh::Carrier),
		FString(TEXT("/Game/Units/Vehicles/Combat/Plates/SM_Pannier_Carrier.SM_Pannier_Carrier")));
	TestEqual(TEXT("cage path"), MeshPath(EMesh::Cage), FString(TEXT("/Game/Units/Vehicles/Combat/Plates/SM_Pannier_Cage.SM_Pannier_Cage")));
	TestEqual(TEXT("load path"), MeshPath(EMesh::Load), FString(TEXT("/Game/Units/Vehicles/Combat/Plates/SM_Pannier_Load.SM_Pannier_Load")));
	TestTrue(TEXT("the stowage meshes"), IsPannier(EMesh::Carrier) && IsPannier(EMesh::Cage) && IsPannier(EMesh::Load)
		&& !IsPannier(EMesh::Rail) && !IsPannier(EMesh::Rack) && !IsPannier(EMesh::Fold) && !IsPannier(EMesh::Count));
	TestEqual(TEXT("the plate kit is the first six"), PlateKitMeshes, 6);
	// Never both racks: the carrier and cage stand in for the rail and rack; nothing else changes.
	TestTrue(TEXT("rail -> carrier"), Stowed(EMesh::Rail, true) == EMesh::Carrier);
	TestTrue(TEXT("rack -> cage"), Stowed(EMesh::Rack, true) == EMesh::Cage);
	TestTrue(TEXT("a plate stays"), Stowed(EMesh::Deep, true) == EMesh::Deep);
	TestTrue(TEXT("off: the rail"), Stowed(EMesh::Rail, false) == EMesh::Rail);
	TestTrue(TEXT("off: the rack"), Stowed(EMesh::Rack, false) == EMesh::Rack);

	// A fresh tank's load is clean, with the cage's seed and the heat given.
	{
		FTank Tank(ESet::Spur);
		float Data[CustomFloats];
		Tank.CargoData(0.4f, Data);
		TestTrue(TEXT("clean load data"), Data[0] == CargoSeed && Data[1] == 0.f && Data[2] == 0.f && Data[3] == 0.f && Data[4] == 0.4f
			&& Data[5] == 0.f);
		TestEqual(TEXT("clean"), Tank.CargoMark(), 0);
	}

	if (!PannierTablesReady())
	{
		AddInfo(TEXT("SKIPPED the traced cases: the stowage tables are not in this project's Content (tools/unreal/setup_pannier.py; CI "
					 "has no Content)"));
		return true;
	}
	const FTransform Turret = TurretAt(0.0);

	// pannier_check.cpp's penetration at y 20: the turret steel first, the load torn where the line enters it.
	{
		FTank Tank(ESet::Spur);
		const FCargoHit H = Shoot(Tank, Turret, Deck(Turret, 20.0), true);
		TestTrue(TEXT("the deck line meets the turret first"), H.Part == FCargoHit::EPart::Turret);
		TestTrue(TEXT("and tears the load"), H.bChanged && H.Mark == 2 && Tank.CargoMark() == 2);
		float Data[CustomFloats];
		Tank.CargoData(0.f, Data);
		AddInfo(FString::Printf(TEXT("tear at ring (%.1f, %.1f, %.1f), turret face (%.1f, %.1f, %.1f)"), Data[2], Data[5], Data[3],
			Turret.InverseTransformPosition(H.Face).X, Turret.InverseTransformPosition(H.Face).Y, Turret.InverseTransformPosition(H.Face).Z));
		// pannier_check.cpp: "mark[3]<100 || mark[3]>130" fails, and the tear lies on the line.
		TestTrue(TEXT("tear lateral 20"), FMath::IsNearlyEqual(Data[5], 20.f, 0.01f));
		TestTrue(TEXT("tear height 100..130"), Data[3] >= 100.f && Data[3] <= 130.f);
		TestTrue(TEXT("tear on the line"), FMath::IsNearlyEqual(Data[2], -150.f - 0.45f * (Data[3] - 72.f), 0.05f));
		TestTrue(TEXT("tear inside the load's x (-231 .. -130)"), Data[2] > -231.f && Data[2] < -130.f);
		// Later shots keep the tear (PANNIER.md: "Subsequent shots keep that tear").
		TestFalse(TEXT("a second penetration keeps it"), Shoot(Tank, Turret, Deck(Turret, -62.0), true).bChanged);
		TestFalse(TEXT("a bounce keeps it"), Shoot(Tank, Turret, Deck(Turret, -62.0), false).bChanged);
		float After[CustomFloats];
		Tank.CargoData(0.f, After);
		TestTrue(TEXT("the same tear"), FMemory::Memcmp(Data, After, sizeof(Data)) == 0);
	}
	// A bounce scuffs; a later penetration replaces the scuff (PANNIER.md: "A first penetration supersedes a scuff").
	{
		FTank Tank(ESet::Spur);
		TestTrue(TEXT("a bounce scuffs"), Shoot(Tank, Turret, Deck(Turret, -62.0), false).bChanged && Tank.CargoMark() == 1);
		TestFalse(TEXT("a second bounce keeps the scuff"), Shoot(Tank, Turret, Deck(Turret, 20.0), false).bChanged);
		TestTrue(TEXT("a penetration tears it"), Shoot(Tank, Turret, Deck(Turret, 20.0), true).bChanged && Tank.CargoMark() == 2);
	}
	// A new vehicle starts clean (its own lifetime).
	{
		FTank Tank(ESet::Spur);
		TestEqual(TEXT("a new vehicle's load is clean"), Tank.CargoMark(), 0);
	}
	// The turret traversed: the load goes round with it, and the same ring-frame line tears it.
	{
		FTank Tank(ESet::Original);
		const FTransform Turned = TurretAt(73.0);
		const FCargoHit H = Shoot(Tank, Turned, Deck(Turned, 20.0), true);
		TestTrue(TEXT("a traversed turret's load tears"), H.Part == FCargoHit::EPart::Turret && H.Mark == 2);
		float Data[CustomFloats];
		Tank.CargoData(0.f, Data);
		TestTrue(TEXT("in the ring frame"), FMath::IsNearlyEqual(Data[5], 20.f, 0.05f));
	}
	// The hull first: a level line into the hull's front at 100 cm; the turret first but no load on the way: a level line into the
	// turret's front. Neither marks.
	{
		FTank Tank(ESet::Spur);
		const FCargoHit Front = Tank.RecordCargo(FTransform::Identity, Turret, FVector(3000.0, 0.0, 100.0), FVector(380.0, 0.0, 100.0), true);
		TestTrue(TEXT("a level front hit meets the hull"), Front.Part == FCargoHit::EPart::Hull);
		TestTrue(TEXT("the hull's front"), Front.Face.X > 300.0 && Front.Face.X < 381.0);
		const FVector TurretFront = Turret.TransformPosition(FVector(150.0, 0.0, 40.0));
		const FCargoHit Face = Tank.RecordCargo(FTransform::Identity, Turret, TurretFront + FVector(3000.0, 0.0, 0.0), TurretFront, true);
		TestTrue(TEXT("a level turret hit meets the turret"), Face.Part == FCargoHit::EPart::Turret);
		TestEqual(TEXT("no load before the turret's front"), Tank.CargoMark(), 0);
	}
	// The live caller's shape (UContentionVfxComponent::HullHit): a contact on the hull box's rear face at the 120 cm aim height, from
	// a gun 2.5 m up behind the tank. The rear hull is met first: the load is above that line.
	{
		FTank Tank(ESet::Spur);
		const FCargoHit Rear = Tank.RecordCargo(FTransform::Identity, Turret, FVector(-3000.0, 0.0, 250.0), FVector(-380.0, 0.0, 120.0), true);
		TestTrue(TEXT("a live rear hit meets the hull"), Rear.Part == FCargoHit::EPart::Hull);
		TestEqual(TEXT("and leaves the load clean"), Tank.CargoMark(), 0);
	}
	// What refuses: the fixed set, a scaled pose, a line of no length.
	{
		FTank Fixed(ESet::Fixed);
		TestTrue(TEXT("fixed fittings: nothing"), Shoot(Fixed, Turret, Deck(Turret, 20.0), true).Part == FCargoHit::EPart::None);
		FTank Tank(ESet::Spur);
		FTransform Scaled = Turret;
		Scaled.SetScale3D(FVector(1.0, -1.0, 1.0));
		TestTrue(TEXT("a mirrored turret: nothing"), Shoot(Tank, Scaled, Deck(Turret, 20.0), true).Part == FCargoHit::EPart::None);
		TestTrue(TEXT("a mirrored hull: nothing"), Shoot(Tank, Turret, Deck(Turret, 20.0), true, Scaled).Part == FCargoHit::EPart::None);
		const FVector P = Turret.GetLocation();
		TestTrue(TEXT("no line: nothing"), Tank.RecordCargo(FTransform::Identity, Turret, P, P, true).Part == FCargoHit::EPart::None);
		TestEqual(TEXT("still clean"), Tank.CargoMark(), 0);
	}

	// The built stowage (tools/unreal/setup_pannier.py), when this project has it.
	if (!LoadObject<UStaticMesh>(nullptr, *MeshPath(EMesh::Load), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		AddInfo(TEXT("SKIPPED the built-mesh checks: SM_Pannier_Load is not in this project"));
		return true;
	}
	const int32 Triangles[] = {8032, 7720, 6960}; // pannier_release.json: carrier, cage, load
	for (int32 I = 0; I < 3; ++I)
	{
		const EMesh M = static_cast<EMesh>(static_cast<int32>(EMesh::Carrier) + I);
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *MeshPath(M), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!TestNotNull(*FString::Printf(TEXT("%s built"), MeshName(M)), Mesh))
		{
			continue;
		}
		const FStaticMeshRenderData* Render = Mesh->GetRenderData();
		TestTrue(*FString::Printf(TEXT("%s: %d triangles at LOD0"), MeshName(M), Triangles[I]),
			Render && Render->LODResources.Num() > 0 && Render->LODResources[0].GetNumTriangles() == Triangles[I]);
		const UMaterial* Base = Mesh->GetStaticMaterials().Num() == 1 && Mesh->GetMaterial(0) ? Mesh->GetMaterial(0)->GetMaterial() : nullptr;
		TestTrue(TEXT("one material, drawn in instanced batches"), Base && Base->GetUsageByFlag(MATUSAGE_InstancedStaticMeshes));
		TestFalse(TEXT("no Nanite"), Mesh->IsNaniteEnabled());
		if (M == EMesh::Load && Base)
		{
			TestTrue(TEXT("the load is masked (its tear)"), Base->GetBlendMode() == EBlendMode::BLEND_Masked);
		}
		AddInfo(FString::Printf(TEXT("%s: %d LOD(s), %.1f KiB"), MeshName(M), Render ? Render->LODResources.Num() : 0,
			Mesh->GetResourceSizeBytes(EResourceSizeMode::Exclusive) / 1024.0));
	}
	return true;
}

#endif
