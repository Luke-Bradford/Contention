#include "ContentionFittings.h"
#include "ContentionCameraSettings.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "Materials/MaterialInterface.h"
#include "StaticMeshResources.h"
#include "Misc/AutomationTest.h"

#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Units.Fittings;Quit"
// -unattended -nullrhi -nosplash -log
// Codex's Ardent916 fittings (#1175): the asset paths, the pose deltas against values worked by hand from the run-13 generator's
// numbers, the frames (the kit yaw on a live parent, none on a Wreck13 piece, the same place either way), the draw distance; and
// the built meshes when this project has them.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionFittingsTest, "Contention.Units.Fittings",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionFittingsTest::RunTest(const FString&)
{
	using namespace ContentionFittings;
	TestEqual(TEXT("hull mesh path"), MeshPath(TEXT("ADC_MBT"), EPart::Hull),
		FString(TEXT("/Game/Units/Vehicles/Combat/Fittings/SM_adc_mbt_Fitting_Hull.SM_adc_mbt_Fitting_Hull")));
	TestEqual(TEXT("turret mesh path"), MeshPath(TEXT("adc_mbt"), EPart::Turret),
		FString(TEXT("/Game/Units/Vehicles/Combat/Fittings/SM_adc_mbt_Fitting_Turret.SM_adc_mbt_Fitting_Turret")));
	TestTrue(TEXT("no path for an unusable id"), MeshPath(TEXT("!!"), EPart::Hull).IsEmpty());
	TestEqual(TEXT("material path"), MaterialPath(),
		FString(TEXT("/Game/Units/Vehicles/Combat/Fittings/M_VehicleFittings.M_VehicleFittings")));

	// Intact: no move, for any unit; damaged: known for the ADC tank only.
	for (const EPart Part : {EPart::Hull, EPart::Turret})
	{
		const TOptional<FTransform> Intact = PoseDelta(TEXT("edp_mbt"), EPose::Intact, Part);
		TestTrue(TEXT("intact is identity"), Intact.IsSet() && Intact->Equals(FTransform::Identity, 1e-6));
		TestFalse(TEXT("no damaged pose for another unit"), PoseDelta(TEXT("edp_mbt"), EPose::Damaged, Part).IsSet());
		TestFalse(TEXT("so nothing drawn on its damaged parent"), OnParent(TEXT("edp_mbt"), EPose::Damaged, Part, false, FVector::ZeroVector).IsSet());
	}
	// The damaged hull, by hand (sin 0.043 = 0.0429868, cos 0.9990756; sin 0.011 = 0.0109998, cos 0.9999395): its right side down,
	// its nose down, 5.8 cm lower.
	const TOptional<FTransform> Hull = PoseDelta(TEXT("adc_mbt"), EPose::Damaged, EPart::Hull);
	if (TestTrue(TEXT("damaged hull pose"), Hull.IsSet()))
	{
		TestTrue(TEXT("right goes down"), Hull->TransformVector(FVector(0, 100, 0)).Equals(FVector(0, 99.90756, -4.29868), 1e-3));
		TestTrue(TEXT("nose goes down"), Hull->TransformVector(FVector(100, 0, 0)).Equals(FVector(99.99395, -0.04729, -1.09896), 1e-3));
		TestTrue(TEXT("lowered 5.8 cm"), Hull->GetTranslation().Equals(FVector(0, 0, -5.8), 1e-6));
	}
	// The damaged turret about its ring: the ring (35, 0, 187) moved by the hull to (37.0548, 8.0215, 186.4313) - 5.8 cm, so
	// (2.0548, 8.0215, -6.3687) off; its front turned 0.17 rad to the right on top of the hull's turn.
	const TOptional<FTransform> Turret = PoseDelta(TEXT("adc_mbt"), EPose::Damaged, EPart::Turret);
	if (TestTrue(TEXT("damaged turret pose"), Turret.IsSet()))
	{
		TestTrue(TEXT("ring moved"), Turret->GetTranslation().Equals(FVector(2.0548, 8.0215, -6.3687), 1e-3));
		const FVector Front = Turret->TransformVector(FVector(100, 0, 0));
		TestEqual(TEXT("front turned right"), FMath::Atan2(Front.Y, Front.X), 0.17, 2e-3);
	}

	// On a live parent the fitting takes the kit yaw: its front (+Y) along the parent's +X.
	const TOptional<FTransform> Live = OnParent(TEXT("adc_mbt"), EPose::Intact, EPart::Turret, false, FVector::ZeroVector);
	if (TestTrue(TEXT("live parent"), Live.IsSet()))
	{
		TestTrue(TEXT("front along +X"), Live->TransformVector(FVector(0, 1, 0)).Equals(FVector(1, 0, 0), 1e-6));
		TestTrue(TEXT("at the parent's origin"), Live->GetTranslation().Equals(FVector::ZeroVector, 1e-6));
	}
	// On a Wreck13 top: its Turret socket, its own axes (BREW.md: "with no yaw correction").
	const FVector Socket(1.5, -183.6, -67.0); // SM_adc_mbt_detached's
	const TOptional<FTransform> Top = OnParent(TEXT("adc_mbt"), EPose::Intact, EPart::Turret, true, Socket);
	if (TestTrue(TEXT("kit parent"), Top.IsSet()))
	{
		TestTrue(TEXT("no turn"), Top->GetRotation().Equals(FQuat::Identity, 1e-6));
		TestTrue(TEXT("on the socket"), Top->GetTranslation().Equals(Socket, 1e-6));
	}
	// The same pose drawn on a live parent and on its kit-frame cut (turned by the kit yaw, as the battle view turns a kit body)
	// puts every fitting point in the same place.
	const FTransform KitParent(FRotator(0.f, ContentionUnitArt::WreckKitYawDeg, 0.f));
	for (const EPart Part : {EPart::Hull, EPart::Turret})
	{
		const TOptional<FTransform> A = OnParent(TEXT("adc_mbt"), EPose::Damaged, Part, false, FVector::ZeroVector);
		const TOptional<FTransform> B = OnParent(TEXT("adc_mbt"), EPose::Damaged, Part, true, FVector::ZeroVector);
		if (TestTrue(TEXT("both parents"), A.IsSet() && B.IsSet()))
		{
			for (const FVector& P : {FVector(150, -300, 90), FVector(-120, 200, 40), FVector(0, 0, 0)})
			{
				TestTrue(FString::Printf(TEXT("%s point %s"), PartName(Part), *P.ToString()),
					(*B * KitParent).TransformPosition(P).Equals(A->TransformPosition(P), 1e-3));
			}
		}
	}

	// The draw distance: R = 100 cm at screen size 1 with a 90 degree view is 100 cm square, twice that on a 2:1 screen.
	TestEqual(TEXT("square view"), MaxDrawCm(100.f, 1.f, 90.f, 1.f), 100.f, 1e-3f);
	TestEqual(TEXT("wide view"), MaxDrawCm(100.f, 1.f, 90.f, 2.f), 200.f, 1e-3f);
	TestEqual(TEXT("half the screen size, twice as far"), MaxDrawCm(100.f, 0.5f, 90.f, 1.f), 200.f, 1e-3f);
	const float NaN = std::numeric_limits<float>::quiet_NaN();
	for (const float Bad : {0.f, -1.f, NaN})
	{
		TestEqual(TEXT("no radius: no distance"), MaxDrawCm(Bad, 0.12f, 50.f, DrawAspect), 0.f);
		TestEqual(TEXT("no screen size: no distance"), MaxDrawCm(443.f, Bad, 50.f, DrawAspect), 0.f);
		TestEqual(TEXT("no view: no distance"), MaxDrawCm(443.f, 0.12f, Bad, DrawAspect), 0.f);
	}
	TestEqual(TEXT("a straight angle: no distance"), MaxDrawCm(443.f, 0.12f, 180.f, DrawAspect), 0.f);

	// The built assets, when this project has the run-13 ADC hull (shared Content/; CI has none): its Turret socket, on the intact
	// and the damaged hull, is the ring the damaged pose turns about; and tools/unreal/setup_ardent_fittings.py has built both
	// fittings, the pack's triangles on our material (a project with the hull and no fittings fails: run the setup).
	const UStaticMesh* LiveHull = LoadObject<UStaticMesh>(nullptr, *ContentionUnitArt::VehiclePartPath(TEXT("adc_mbt"), TEXT("Hull")),
		nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!LiveHull)
	{
		AddInfo(TEXT("No run-13 adc_mbt hull in this project (no shared Content/): sockets and built fittings not checked."));
		return true;
	}
	// The battle view draws fittings only to a worked-out distance: the hull has a last LOD to stop them at.
	const FStaticMeshRenderData* Render = LiveHull->GetRenderData();
	const int32 Lods = Render ? FMath::Min(Render->LODResources.Num(), MAX_STATIC_MESH_LODS) : 0;
	if (TestTrue(TEXT("hull has LODs"), Lods > 1))
	{
		TestTrue(TEXT("a draw distance for the fittings"), MaxDrawCm(static_cast<float>(LiveHull->GetBounds().SphereRadius),
			Render->ScreenSize[Lods - 1].GetValue(), GetDefault<UContentionCameraSettings>()->FieldOfView, DrawAspect) > 0.f);
	}
	for (const TCHAR* HullPart : {TEXT("Hull"), TEXT("Hull_Damaged")})
	{
		const UStaticMesh* HullMesh = LoadObject<UStaticMesh>(nullptr, *ContentionUnitArt::VehiclePartPath(TEXT("adc_mbt"), HullPart),
			nullptr, LOAD_NoWarn | LOAD_Quiet);
		const UStaticMeshSocket* Ring = HullMesh ? HullMesh->FindSocket(ContentionUnitArt::TurretSocket) : nullptr;
		if (TestNotNull(FString::Printf(TEXT("%s Turret socket"), HullPart), Ring))
		{
			TestTrue(FString::Printf(TEXT("%s ring at AdcMbtRingCm (%s)"), HullPart, *Ring->RelativeLocation.ToString()),
				Ring->RelativeLocation.Equals(AdcMbtRingCm, 0.05));
		}
	}
	const UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, *MaterialPath(), nullptr, LOAD_NoWarn | LOAD_Quiet);
	TestNotNull(TEXT("fitting material built (run tools/unreal/setup_ardent_fittings.py)"), Material);
	const int32 Triangles[PartCount] = {6336, 6324}; // the pack's fittings.json
	for (int32 P = 0; P < PartCount; ++P)
	{
		const UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *MeshPath(TEXT("adc_mbt"), static_cast<EPart>(P)), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (TestNotNull(FString::Printf(TEXT("%s fitting built (run tools/unreal/setup_ardent_fittings.py)"), PartName(static_cast<EPart>(P))), Mesh))
		{
			TestEqual(TEXT("triangles"), Mesh->GetNumTriangles(0), Triangles[P]);
			TestEqual(TEXT("one slot"), Mesh->GetStaticMaterials().Num(), 1);
			TestTrue(TEXT("our material"), Material && Mesh->GetStaticMaterials().Num() == 1 && Mesh->GetMaterial(0) == Material);
			TestFalse(TEXT("no Nanite"), Mesh->IsNaniteEnabled());
		}
	}
	return true;
}

#endif
