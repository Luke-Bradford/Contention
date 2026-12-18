#include "ContentionRoofColumn.h"
#include "Engine/VolumeTexture.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"

#include <limits>

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.RoofColumn;Quit" -unattended
// -nullrhi -nosplash -log
// Codex's roof smoke column (#1106, tools/art/court/ROOF_SMOKE.md): the measured roots, the cube, the span, the near fade, the
// payload; and the built materials when this project has them.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionRoofColumnTest, "Contention.RoofColumn",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionRoofColumnTest::RunTest(const FString&)
{
	using namespace ContentionRoofColumn;
	const float NaN = std::numeric_limits<float>::quiet_NaN();

	// The roots (column_roots.json, generated table): by the drawn mesh's name.
	TestEqual(TEXT("roots: column_roots.json's 26 models"), Roots().Num(), 26);
	TestEqual(TEXT("roots: the json's sha256"), RootsSha256().Len(), 64);
	const FRoot* House2 = RootOf(TEXT("SM_village_house_2"));
	if (TestNotNull(TEXT("roots: village_house_2"), House2))
	{
		TestEqual(TEXT("roots: village_house_2 2 m east (the L's empty corner)"), House2->EastM, 2.f);
		TestEqual(TEXT("roots: village_house_2 root"), House2->RootM, 4.6f);
	}
	const FRoot* Barn = RootOf(TEXT("SM_village_barn"));
	if (TestNotNull(TEXT("roots: village_barn"), Barn))
	{
		TestEqual(TEXT("roots: the barn stays centred"), Barn->EastM, 0.f);
		TestEqual(TEXT("roots: the barn's root"), Barn->RootM, 3.98f);
	}
	TestNull(TEXT("roots: a damage state's model is a model change"), RootOf(TEXT("SM_village_house_2_s1")));
	TestNull(TEXT("roots: the name must carry SM_"), RootOf(TEXT("village_house_2")));
	TestNull(TEXT("roots: an unknown model"), RootOf(TEXT("SM_village_church")));
	TestNull(TEXT("roots: case matters"), RootOf(TEXT("SM_Village_House_2")));

	// The footprint cross-check: Vale's west_3 (and map 01's village_house_2): the cloud cell's centre is (-1.538, 2.154) m from
	// the footprint's area centroid; with the 2 m east that is local_en_m (0.462, 2.154).
	if (House2)
	{
		const FVector2f Cell(487.f, 495.f);
		const FVector2f Centroid = Cell - FVector2f(-1.538f, 2.154f);
		TestTrue(TEXT("footprint: the measured one"), FitsFootprint(*House2, Cell, Centroid));
		TestFalse(TEXT("footprint: moved 0.1 m east"), FitsFootprint(*House2, Cell, Centroid + FVector2f(0.1f, 0.f)));
		TestFalse(TEXT("footprint: moved 0.1 m north"), FitsFootprint(*House2, Cell, Centroid + FVector2f(0.f, 0.1f)));
		TestFalse(TEXT("footprint: NaN"), FitsFootprint(*House2, Cell, FVector2f(NaN, Centroid.Y)));
	}

	// The heading: along the wind (UE XY), lean = wind / rise, clamped; calm or bad: east, upright.
	{
		const FHeading H = HeadingFor(FVector(300.f, 0.f, 0.f), 4.5f);
		TestTrue(TEXT("heading: east wind"), H.CosYaw == 1.f && H.SinYaw == 0.f);
		TestEqual(TEXT("heading: 3 m/s over 4.5 m/s"), H.Lean, 3.f / 4.5f, 1e-5f);
		const FHeading N = HeadingFor(FVector(0.f, -200.f, 50.f), 4.5f);
		TestTrue(TEXT("heading: toward -Y, the vertical part ignored"), N.CosYaw == 0.f && N.SinYaw == -1.f);
		TestEqual(TEXT("heading: a gale clamps the lean"), HeadingFor(FVector(0.f, 1000.f, 0.f), 4.5f).Lean, MaxLean);
		for (const FVector& Calm : {FVector(5.f, 0.f, 0.f), FVector::ZeroVector, FVector(NaN, 0.f, 0.f)})
		{
			const FHeading C = HeadingFor(Calm, 4.5f);
			TestTrue(TEXT("heading: calm or bad: east, no lean"), C.CosYaw == 1.f && C.SinYaw == 0.f && C.Lean == 0.f);
		}
		TestEqual(TEXT("heading: no rise speed, no lean"), HeadingFor(FVector(300.f, 0.f, 0.f), 0.f).Lean, 0.f);
	}

	// The cube (ROOF_SMOKE.md): scale (18 + 32 s, 18, 32), centre root + 1600 (s cos, s sin, 1) cm, yawed to the heading.
	{
		FHeading H;
		H.Lean = 0.5f;
		const FTransform T = CubeTransform(FVector(100.f, 200.f, 300.f), H);
		TestEqual(TEXT("cube: scale"), T.GetScale3D(), FVector(34.f, 18.f, 32.f));
		TestEqual(TEXT("cube: centre"), T.GetLocation(), FVector(900.f, 200.f, 1900.f));
		TestEqual(TEXT("cube: yaw east"), T.Rotator().Yaw, 0.0, 1e-4);
		H.CosYaw = 0.f;
		H.SinYaw = 1.f;
		const FTransform U = CubeTransform(FVector::ZeroVector, H);
		TestEqual(TEXT("cube: yaw +Y"), U.Rotator().Yaw, 90.0, 1e-4);
		TestTrue(TEXT("cube: leans along +Y"), U.GetLocation().Equals(FVector(0.f, 800.f, 1600.f), 0.01));
		H.Lean = 0.f;
		TestEqual(TEXT("cube: upright"), CubeTransform(FVector::ZeroVector, H).GetScale3D(), FVector(18.f, 18.f, 32.f));
	}

	// The sun on the cube's axes, its horizontal length kept.
	{
		const FVector ToSun(0.6f, 0.3f, 0.74f);
		TestTrue(TEXT("sun: east heading"), SunAxes(ToSun, FHeading()).Equals(FVector2f(0.6f, 0.3f), 1e-6f));
		FHeading North;
		North.CosYaw = 0.f;
		North.SinYaw = 1.f;
		const FVector2f S = SunAxes(ToSun, North);
		TestTrue(TEXT("sun: +Y heading"), S.Equals(FVector2f(0.3f, -0.6f), 1e-6f));
		TestTrue(TEXT("sun: no sun"), SunAxes(FVector::ZeroVector, North).IsNearlyZero());
	}

	// The span: EndM rises from ignition, StartM once the fire is out.
	{
		const FSpan Young = SpanAt(2.f, -1.f, 4.5f);
		TestTrue(TEXT("span: 2 s old, 9 m"), Young.StartM == 0.f && FMath::IsNearlyEqual(Young.EndM, 9.f));
		TestEqual(TEXT("span: full at 32 m"), SpanAt(100.f, -1.f, 4.5f).EndM, TallM);
		const FSpan Out = SpanAt(500.f, 1.f, 4.5f);
		TestTrue(TEXT("span: out 1 s, the foot 4.5 m up"), FMath::IsNearlyEqual(Out.StartM, 4.5f) && Out.EndM == TallM);
		TestTrue(TEXT("span: risen away"), SpanAt(500.f, 10.f, 4.5f).IsEmpty());
		TestTrue(TEXT("span: at ignition, nothing"), SpanAt(0.f, -1.f, 4.5f).IsEmpty());
		TestTrue(TEXT("span: negative age"), SpanAt(-1.f, -1.f, 4.5f).IsEmpty());
		TestTrue(TEXT("span: NaN age"), SpanAt(NaN, -1.f, 4.5f).IsEmpty());
		TestTrue(TEXT("span: no rise"), SpanAt(10.f, -1.f, 0.f).IsEmpty());
		TestEqual(TEXT("span: a NaN out age is not out"), SpanAt(10.f, NaN, 4.5f).StartM, 0.f);
	}

	// The distance to the leaning axis between StartM and EndM, and the fade.
	{
		FHeading Up;
		const FSpan Full = SpanAt(100.f, -1.f, 4.5f);
		TestEqual(TEXT("axis: beside it"), AxisDistanceM(FVector(1000.f, 0.f, 1600.f), FVector::ZeroVector, Up, Full), 10.f, 1e-3f);
		TestEqual(TEXT("axis: over the top"), AxisDistanceM(FVector(0.f, 0.f, 5000.f), FVector::ZeroVector, Up, Full), 18.f, 1e-3f);
		FSpan High = Full;
		High.StartM = 20.f;
		TestEqual(TEXT("axis: under a risen foot"), AxisDistanceM(FVector::ZeroVector, FVector::ZeroVector, Up, High), 20.f, 1e-3f);
		FHeading Lean;
		Lean.Lean = 1.f; // the axis runs along (1, 0, 1)
		TestEqual(TEXT("axis: leaning, the nearest point"), AxisDistanceM(FVector(0.f, 0.f, 2000.f), FVector::ZeroVector, Lean, Full),
			20.f / UE_SQRT_2, 1e-3f);
		TestEqual(TEXT("axis: empty span, the root"), AxisDistanceM(FVector(300.f, 400.f, 0.f), FVector::ZeroVector, Up, FSpan()), 5.f, 1e-4f);
		TestEqual(TEXT("fade: at the eye"), NearFade(0.f), NearFadeFloor);
		TestEqual(TEXT("fade: 12 m"), NearFade(12.f), NearFadeFloor);
		TestEqual(TEXT("fade: halfway"), NearFade(20.f), 0.55f, 1e-5f);
		TestEqual(TEXT("fade: 28 m"), NearFade(28.f), 1.f);
		TestEqual(TEXT("fade: far"), NearFade(150.f), 1.f);
		TestEqual(TEXT("fade: NaN"), NearFade(NaN), NearFadeFloor);
		bool bRising = true;
		for (float D = 0.f; D < 40.f; D += 0.5f)
		{
			bRising &= NearFade(D + 0.5f) >= NearFade(D);
		}
		TestTrue(TEXT("fade: never falls with distance (no pop)"), bRising);
	}

	// The strength: the column level times the cloud's density (at least a quarter); out: full while it rises away.
	{
		const float Half = 0.5f, Dense = 2.f, Bad = NaN, Thick = 0.8f;
		TestEqual(TEXT("load: stage 1"), Load(1, 0.6f, &Half), 0.3f, 1e-6f);
		TestEqual(TEXT("load: no cloud yet"), Load(2, 1.f, nullptr), 0.25f);
		TestEqual(TEXT("load: out"), Load(4, 0.f, &Thick), 0.8f, 1e-6f);
		TestEqual(TEXT("load: clamped"), Load(3, 1.f, &Dense), 1.f);
		TestEqual(TEXT("load: a NaN density is no cloud"), Load(2, 1.f, &Bad), 0.25f);
		TestEqual(TEXT("load: a NaN level"), Load(2, NaN, &Half), 0.f);
	}

	// The loop's phase.
	TestEqual(TEXT("cycle: start"), Cycle(0.f, 0u), 0.f);
	TestEqual(TEXT("cycle: half a loop"), Cycle(LoopS * 0.5f, 0u), 0.5f, 1e-5f);
	TestEqual(TEXT("cycle: a seed offsets it"), Cycle(0.f, 0x8000u), 0.5f, 1e-6f);
	TestEqual(TEXT("cycle: wraps"), Cycle(LoopS * 3.25f, 0u), 0.25f, 1e-4f);
	TestEqual(TEXT("cycle: NaN time"), Cycle(NaN, 0u), 0.f);

	// The payload in ROOF_SMOKE.md's order.
	{
		FPayload P;
		P.Cycle = 0.1f;
		P.Load01 = 0.2f;
		P.Heading.CosYaw = 0.3f;
		P.Heading.SinYaw = 0.4f;
		P.Heading.Lean = 0.5f;
		P.Sun = FVector2f(0.6f, 0.7f);
		P.Skylight = 0.8f;
		P.Ember = 0.9f;
		P.Span.StartM = 1.f;
		P.Span.EndM = 2.f;
		TArray<float> Out = {-1.f};
		Pack(P, Out);
		TestEqual(TEXT("payload: appended, eleven"), Out.Num(), 1 + Floats);
		const TArray<float> Expected = {-1.f, 0.1f, 0.2f, 0.3f, 0.4f, 0.5f, 0.6f, 0.7f, 0.8f, 0.9f, 1.f, 2.f};
		TestTrue(TEXT("payload: order"), Out == Expected);
	}

	// The materials setup_roof_column.py builds, when this project has them.
	TestEqual(TEXT("the path setup_roof_column.py builds"), FString(PlumeMaterialPath), FString(TEXT("/Game/Fx/RoofSmoke/M_RoofPlume.M_RoofPlume")));
	const UVolumeTexture* Field =
		LoadObject<UVolumeTexture>(nullptr, TEXT("/Game/Fx/RoofSmoke/V_RoofSmoke.V_RoofSmoke"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	for (const TCHAR* Path : {PlumeMaterialPath, SmokeMaterialPath})
	{
		const UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Mat)
		{
			AddInfo(FString::Printf(TEXT("material checks skipped: no %s in this project (tools/unreal/setup_roof_column.py not run here)"), Path));
			continue;
		}
		const UMaterial* Base = Mat->GetMaterial_Concurrent();
		TestTrue(FString::Printf(TEXT("%s: translucent"), Path), Mat->GetBlendMode() == EBlendMode::BLEND_Translucent);
		TestTrue(FString::Printf(TEXT("%s: unlit"), Path), Mat->GetShadingModels().HasOnlyShadingModel(MSM_Unlit));
		TestTrue(FString::Printf(TEXT("%s: two-sided"), Path), Mat->IsTwoSided());
		TestTrue(FString::Printf(TEXT("%s: no depth test (it clips against scene depth)"), Path), Base->bDisableDepthTest != 0);
		TestTrue(FString::Printf(TEXT("%s: used with instanced meshes"), Path), Base->GetUsageByFlag(MATUSAGE_InstancedStaticMeshes));
		TestNotNull(FString::Printf(TEXT("%s: its volume is built"), Path), Field);
	}
	if (Field)
	{
		TestFalse(TEXT("volume: linear"), Field->SRGB);
		TestTrue(TEXT("volume: never streamed"), Field->NeverStream);
		TestTrue(TEXT("volume: masks"), Field->CompressionSettings == TC_Masks);
	}
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
