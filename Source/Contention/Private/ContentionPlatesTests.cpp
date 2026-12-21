#include "ContentionPlates.h"

#include "Algo/AllOf.h"
#include "ContentionFittings.h"
#include "ContentionUnitArt.h"
#include "ContentionVfx.h"
#include "Engine/StaticMesh.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"
#include "StaticMeshResources.h"
#include "simcore/world.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Units.Plates;Quit"
// -unattended -nullrhi -nosplash -log
// Codex's moving Ardent plates (#1187): the compiled-in tables load; the seats each set draws; the kit frame round trip; the cases
// the issue lists, through Codex's history on the hull frame (a scrape kept, a hole kept and passed through, a loss with a free
// slot only, a second hit into the gap, a full loose pool, a low line under the shorter plates, a loose plate coming to rest on
// flat and sloping ground); the loss gate on the sim's events; and, when this project has them, the built meshes and the battle's
// own hull box (a side contact at plate height meets a plate).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionPlatesTest, "Contention.Units.Plates",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace
{
using namespace ContentionPlates;

// A horizontal line on the hull's left (Side +1, -Y) or right (-1, +Y) at X along the hull and Z up, from 30 m out to WearY inside.
struct FLine
{
	FVector From, Wear, Normal;
};
FLine Side(int32 SideSign, double X, double Z, double WearY = 150.0)
{
	const double Out = SideSign > 0 ? -1.0 : 1.0;
	return {FVector(X, Out * 3000.0, Z), FVector(X, Out * WearY, Z), FVector(0.0, Out, 0.0)};
}
// The x of seat I's centre (ardent_sides.h mount: -300 + 97 (I % 7)).
double SeatX(int32 I)
{
	return -300.0 + 97.0 * (I % 7);
}
FHit Hit(FTank& Tank, const FTransform& Hull, const FLine& L, bool bPen, FLoose* Pool = nullptr)
{
	return Tank.Record(Hull, Hull.TransformPosition(L.From), Hull.TransformPosition(L.Wear), Hull.TransformVectorNoScale(L.Normal), bPen,
		Pool);
}
} // namespace

bool FContentionPlatesTest::RunTest(const FString&)
{
	TestTrue(TEXT("the compiled-in contact tables load"), TablesReady());
	TestEqual(TEXT("rail path"), MeshPath(EMesh::Rail), FString(TEXT("/Game/Units/Vehicles/Combat/Plates/SM_Ardent_Rail.SM_Ardent_Rail")));
	TestEqual(TEXT("fold path"), MeshPath(EMesh::Fold), FString(TEXT("/Game/Units/Vehicles/Combat/Plates/SM_Spur_Fold.SM_Spur_Fold")));
	TestTrue(TEXT("no path past the meshes"), MeshPath(EMesh::Count).IsEmpty());
	TestTrue(TEXT("the kit is the ADC tank's"), HasKit(TEXT("ADC_MBT")) && !HasKit(TEXT("edp_mbt")));

	// The seats: every one a plate in Original; Codex's Spur::station (spur_shape.h: 1, 2, 0, 1, 2, 0, 0, 2, 1, 1, 0, 2, 1, 0 over
	// Deep, Lift, Fold) in Spur; none in Fixed or past the 14 seats.
	const int32 Station[Stations] = {1, 2, 0, 1, 2, 0, 0, 2, 1, 1, 0, 2, 1, 0};
	for (int32 I = 0; I < Stations; ++I)
	{
		TestEqual(TEXT("original seat"), static_cast<int32>(StationMesh(ESet::Original, I)), static_cast<int32>(EMesh::Plate));
		TestEqual(TEXT("spur seat"), static_cast<int32>(StationMesh(ESet::Spur, I)), static_cast<int32>(EMesh::Deep) + Station[I]);
		TestEqual(TEXT("fixed seat"), static_cast<int32>(StationMesh(ESet::Fixed, I)), MeshCount);
	}
	TestEqual(TEXT("no seat 14"), static_cast<int32>(StationMesh(ESet::Original, Stations)), MeshCount);

	// The kit frame: a mesh drawn at a physical pose is turned -90 in yaw (its +Y along the pose's +X), and the rail's own world
	// transform gives the pose back.
	const FTransform Hull(FRotator(3.0, 37.0, -2.0), FVector(1200.0, -450.0, 80.0));
	const FTransform Rail = RenderTransform(Hull.GetLocation(), Hull.GetUnitAxis(EAxis::X), Hull.GetUnitAxis(EAxis::Y), Hull.GetUnitAxis(EAxis::Z));
	TestTrue(TEXT("kit +Y is the hull's forward"), Rail.TransformVectorNoScale(FVector(0, 1, 0)).Equals(Hull.GetUnitAxis(EAxis::X), 1e-9));
	TestTrue(TEXT("kit +X is the hull's left"), Rail.TransformVectorNoScale(FVector(1, 0, 0)).Equals(-Hull.GetUnitAxis(EAxis::Y), 1e-9));
	TestTrue(TEXT("the rail gives the hull back"), HullFromRail(Rail).Equals(Hull, 1e-6));
	// #1175's rule for a fitting on the live intact hull is the same frame: its rail sits on the hull's own pose.
	if (const TOptional<FTransform> Fit = ContentionFittings::OnParent(TEXT("adc_mbt"), ContentionFittings::EPose::Intact,
			ContentionFittings::EPart::Hull, false, FVector::ZeroVector);
		TestTrue(TEXT("intact hull fitting"), Fit.IsSet()))
	{
		TestTrue(TEXT("the rail on the live hull is the hull frame"), HullFromRail(*Fit).Equals(FTransform::Identity, 1e-6));
	}

	if (!TablesReady())
	{
		return false;
	}
	// The cases, on a hull turned and lifted off the origin (the trace is in world space).
	{
		FTank Tank(ESet::Original);
		const FLine Mid = Side(1, SeatX(3), 130.0);
		const FHit Predicted = Tank.Predict(Hull, Hull.TransformPosition(Mid.From), Hull.TransformPosition(Mid.Wear),
			Hull.TransformVectorNoScale(Mid.Normal), false);
		TestEqual(TEXT("predict meets seat 3"), Predicted.Station, 3);
		TestEqual(TEXT("predict changes nothing"), Tank.Damage(3), 0);
		const FHit Scrape = Hit(Tank, Hull, Mid, false);
		TestEqual(TEXT("a bounce meets seat 3"), Scrape.Station, 3);
		TestEqual(TEXT("and scrapes it"), Tank.Damage(3), 1);
		TestFalse(TEXT("a bounce never tears a plate off"), Scrape.bReleased);
		TestTrue(TEXT("on the plate's outer face, outside the hull box"),
			Hull.InverseTransformPosition(Scrape.Point).Y < -180.0 && Hull.InverseTransformPosition(Scrape.Point).Y > -200.0);
		// A penetration without a loss: the hole is kept, the plate stays.
		FLoose Pool;
		const FHit Hole = Hit(Tank, Hull, Side(1, SeatX(3) + 20.0, 130.0), true);
		TestTrue(TEXT("a later penetration holes it"), Hole.Station == 3 && Tank.Damage(3) == 2 && !Hole.bReleased && Tank.Lost() == 0);
		// The same line again passes through the hole (the hull contact stands); beside it, the plate is met, its hole kept.
		TestEqual(TEXT("through the hole"), Hit(Tank, Hull, Side(1, SeatX(3) + 20.0, 130.0), false).Station, INDEX_NONE);
		TestEqual(TEXT("beside the hole"), Hit(Tank, Hull, Side(1, SeatX(3) - 25.0, 120.0), false).Station, 3);
		TestEqual(TEXT("a hole is never painted over"), Tank.Damage(3), 2);
		// A loss: the plate comes off into the pool; a second hit into the gap meets nothing.
		const FHit Loss = Hit(Tank, Hull, Side(1, SeatX(4), 130.0), true, &Pool);
		TestTrue(TEXT("a penetration with a free slot tears seat 4 off"), Loss.Station == 4 && Loss.bReleased && Tank.Lost() == 1);
		TestEqual(TEXT("one plate falling"), Pool.Moving(), 1);
		TestEqual(TEXT("into the gap"), Hit(Tank, Hull, Side(1, SeatX(4), 130.0), true, &Pool).Station, INDEX_NONE);
		int32 Drawn = 0;
		Tank.DrawPlates(Hull, 0.f, [&Drawn](const FInstance&) { ++Drawn; });
		TestEqual(TEXT("13 seats still drawn"), Drawn, Stations - 1);
		// It falls and rests on flat ground 80 cm below the hull's foot.
		const double Floor = Hull.GetLocation().Z - 80.0;
		for (int32 Tick = 0; Tick < 12 * 120 && Pool.Moving() > 0; ++Tick)
		{
			Pool.Tick(1.0 / 120.0, [Floor](double, double) { return Floor; });
		}
		TestTrue(TEXT("the loose plate comes to rest"), Pool.Moving() == 0 && Pool.Resting() == 1);
		int32 Lying = 0;
		Pool.Draw([&](const FInstance& I) {
			++Lying;
			TestTrue(TEXT("lying on the ground"), I.Transform.GetLocation().Z > Floor - 1.0 && I.Transform.GetLocation().Z < Floor + 60.0);
			TestEqual(TEXT("with its hole"), I.Data[1], 2.f);
		});
		TestEqual(TEXT("one piece drawn lying"), Lying, 1);
		Pool.Retire(Tank.Lifetime());
		TestEqual(TEXT("retired with its vehicle"), Pool.Resting(), 0);
	}
	{
		// A full pool: eight plates in the air, the ninth loss keeps its hole on the hull.
		FTank Tank(ESet::Original);
		FLoose Pool;
		for (int32 I = 0; I < LoosePool; ++I)
		{
			const FHit Loss = Hit(Tank, Hull, Side(I < 7 ? 1 : -1, SeatX(I), 130.0), true, &Pool);
			TestTrue(TEXT("a loss while the pool has room"), Loss.Station == I && Loss.bReleased);
		}
		const FHit Kept = Hit(Tank, Hull, Side(-1, SeatX(8), 130.0), true, &Pool);
		TestTrue(TEXT("the pool full: the ninth keeps its plate, holed"), Kept.Station == 8 && !Kept.bReleased && Tank.Damage(8) == 2);
		TestEqual(TEXT("eight falling"), Pool.Moving(), LoosePool);
		// On a 30% slope (falling to +X): they all come to rest and lie on it.
		TArray<ContentionPlates::FLoose::FLanding> Landed;
		for (int32 Tick = 0; Tick < 15 * 120 && Pool.Moving() > 0; ++Tick)
		{
			Pool.Tick(1.0 / 120.0, [](double X, double) { return -0.3 * X; }, &Landed);
		}
		TestTrue(TEXT("all eight rest on the slope"), Pool.Moving() == 0 && Pool.Resting() == LoosePool);
		TestEqual(TEXT("each landing reported once"), Landed.Num(), LoosePool);
		const double Tilt = FMath::RadiansToDegrees(FMath::Atan(0.3)); // 16.7 degrees
		TestTrue(TEXT("each landing reports the slope's tilt"),
			Algo::AllOf(Landed, [Tilt](const ContentionPlates::FLoose::FLanding& L) { return FMath::IsNearlyEqual(L.TiltDeg, Tilt, 0.1); }));
	}
	{
		// The low line: under the shorter Spur plate's lower edge (Lift on seat 3 ends 102 cm up), not the original's (75 cm).
		FTank Original(ESet::Original);
		FTank Spur(ESet::Spur);
		TestEqual(TEXT("original meets a low line"), Hit(Original, Hull, Side(1, SeatX(3), 95.0), false).Station, 3);
		TestEqual(TEXT("the shorter plate lets it pass"), Hit(Spur, Hull, Side(1, SeatX(3), 95.0), false).Station, INDEX_NONE);
		TestEqual(TEXT("both meet it higher"), Hit(Spur, Hull, Side(1, SeatX(3), 130.0), false).Station, 3);
		TestEqual(TEXT("no plates in the fixed set"), FTank(ESet::Fixed).Predict(Hull, Hull.TransformPosition(FVector(0, -3000, 130)),
			Hull.TransformPosition(FVector(0, -150, 130)), Hull.TransformVectorNoScale(FVector(0, -1, 0)), false).Station, INDEX_NONE);
	}

	// The loss gate: a penetration with a VehicleDamaged on the same target and contact; not a bounce, not another target or contact.
	{
		using simcore::CombatEvent;
		using simcore::CombatEventType;
		const simcore::HullContact Left{true, simcore::ArmourSide, 1};
		CombatEvent Pen;
		Pen.type = CombatEventType::Penetration;
		Pen.target = 7;
		Pen.contact = Left;
		CombatEvent Damaged;
		Damaged.type = CombatEventType::VehicleDamaged;
		Damaged.target = 7;
		Damaged.contact = Left;
		CombatEvent Bounce = Pen;
		Bounce.type = CombatEventType::Bounce;
		CombatEvent Other = Damaged;
		Other.target = 8;
		CombatEvent Elsewhere = Damaged;
		Elsewhere.contact = simcore::HullContact{true, simcore::ArmourFront, 0};
		TestTrue(TEXT("penetration and damage"), ContentionVfx::PlateLossAdmitted(TArray<CombatEvent>{Pen, Damaged}, 0));
		TestFalse(TEXT("penetration alone"), ContentionVfx::PlateLossAdmitted(TArray<CombatEvent>{Pen}, 0));
		TestFalse(TEXT("a bounce"), ContentionVfx::PlateLossAdmitted(TArray<CombatEvent>{Bounce, Damaged}, 0));
		TestFalse(TEXT("another vehicle's damage"), ContentionVfx::PlateLossAdmitted(TArray<CombatEvent>{Pen, Other}, 0));
		TestFalse(TEXT("damage from another contact"), ContentionVfx::PlateLossAdmitted(TArray<CombatEvent>{Pen, Elsewhere}, 0));
		TestFalse(TEXT("a bad index"), ContentionVfx::PlateLossAdmitted(TArray<CombatEvent>{Pen, Damaged}, 2));
		TestTrue(TEXT("left face normal"), ContentionVfx::HullFaceNormalLocal(simcore::ArmourSide, 1).Equals(FVector(0, -1, 0)));
		TestTrue(TEXT("right face normal"), ContentionVfx::HullFaceNormalLocal(simcore::ArmourSide, -1).Equals(FVector(0, 1, 0)));
		TestTrue(TEXT("no side, no normal"), ContentionVfx::HullFaceNormalLocal(simcore::ArmourSide, 0).IsZero());
		TestTrue(TEXT("front normal"), ContentionVfx::HullFaceNormalLocal(simcore::ArmourFront, 0).Equals(FVector(1, 0, 0)));
	}

	// The built kit (tools/unreal/setup_ardent_plates.py) and the battle's hull box, when this project has them.
	UStaticMesh* HullMesh = LoadObject<UStaticMesh>(nullptr, *ContentionUnitArt::VehiclePartPath(TEXT("adc_mbt"), TEXT("Hull")), nullptr,
		LOAD_NoWarn | LOAD_Quiet);
	UStaticMesh* Plate = LoadObject<UStaticMesh>(nullptr, *MeshPath(EMesh::Plate), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!HullMesh || !Plate)
	{
		AddInfo(TEXT("SKIPPED the built-kit checks: the adc_mbt hull or the plate meshes are not in this project (CI has no Content)"));
		return true;
	}
	const int32 Triangles[PlateKitMeshes] = {6008, 8216, 664, 532, 532, 532}; // parts.json of both packs (the stowage: Contention.Units.Pannier)
	for (int32 M = 0; M < PlateKitMeshes; ++M)
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *MeshPath(static_cast<EMesh>(M)), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!TestNotNull(*FString::Printf(TEXT("%s built"), MeshName(static_cast<EMesh>(M))), Mesh))
		{
			continue;
		}
		const FStaticMeshRenderData* Render = Mesh->GetRenderData();
		TestTrue(*FString::Printf(TEXT("%s: %d triangles at LOD0"), MeshName(static_cast<EMesh>(M)), Triangles[M]),
			Render && Render->LODResources.Num() > 0 && Render->LODResources[0].GetNumTriangles() == Triangles[M]);
		TestEqual(TEXT("one material slot"), Mesh->GetStaticMaterials().Num(), 1);
		const UMaterial* Base = Mesh->GetStaticMaterials().Num() == 1 && Mesh->GetMaterial(0) ? Mesh->GetMaterial(0)->GetMaterial() : nullptr;
		TestTrue(TEXT("its material draws in instanced batches"), Base && Base->GetUsageByFlag(MATUSAGE_InstancedStaticMeshes));
		TestFalse(TEXT("no Nanite"), Mesh->IsNaniteEnabled());
		// The memory the PR reports (#1187): each mesh's own render and CPU data.
		AddInfo(FString::Printf(TEXT("%s: %d LOD(s), %.1f KiB"), MeshName(static_cast<EMesh>(M)), Render ? Render->LODResources.Num() : 0,
			Mesh->GetResourceSizeBytes(EResourceSizeMode::Exclusive) / 1024.0));
	}
	// A side contact the battle draws on this hull's box (its left face, at the plates' height) meets a plate: the box face is not
	// outside the plates' outer face, so the line from the shooter reaches them.
	const FBox Box = HullMesh->GetBoundingBox();
	AddInfo(FString::Printf(TEXT("adc_mbt hull box: y %.1f .. %.1f, z %.1f .. %.1f"), Box.Min.Y, Box.Max.Y, Box.Min.Z, Box.Max.Z));
	for (const int32 S : {1, -1})
	{
		FTank Tank(ESet::Original);
		const FLine L = Side(S, SeatX(3), 125.0, FMath::Abs(S > 0 ? Box.Min.Y : Box.Max.Y));
		TestEqual(*FString::Printf(TEXT("a contact on the hull box's %s face meets a plate"), S > 0 ? TEXT("left") : TEXT("right")),
			Hit(Tank, FTransform::Identity, L, false).Station, S > 0 ? 3 : 10);
	}
	return true;
}

#endif
