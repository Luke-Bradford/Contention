#include "ContentionStreetTrees.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.StreetTrees;Quit" -unattended
// -nullrhi -nosplash -log
// Which of the street's winter trees draws a dressing tree (#692): only a model within MinRatio..MaxRatio of the wanted
// height, never a 20 m tree squeezed to a fruit tree, and the same tree always the same choice.

using namespace ContentionStreetTrees;

namespace
{
// The models' own heights (metres), as street_tree_plan.py lists them.
float HeightOf(FName Model)
{
	const FString N = Model.ToString();
	if (N == TEXT("winter_poplar")) return 19.7f;
	if (N == TEXT("winter_poplar_young")) return 13.3f;
	if (N == TEXT("winter_maple")) return 14.2f;
	if (N == TEXT("winter_maple_young")) return 10.8f;
	if (N == TEXT("winter_pollard")) return 9.1f;
	if (N == TEXT("winter_snag")) return 9.3f;
	return 0.f;
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionStreetTreesTest, "Contention.StreetTrees.Choose",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionStreetTreesTest::RunTest(const FString&)
{
	const auto Pick = [](const TCHAR* Asset, float WantedM, uint32 Key, bool bJitter = false) {
		return Choose(Asset, WantedM, Key, bJitter, HeightOf);
	};
	// No model for a fruit tree or a pine: the dressing mesh stays rather than a 20 m tree scaled to 5 m.
	TestTrue(TEXT("tree_fruit has no street model"), ModelsFor(TEXT("tree_fruit")).IsEmpty());
	TestTrue(TEXT("tree_pine has no street model"), ModelsFor(TEXT("tree_pine")).IsEmpty());
	TestTrue(TEXT("a 5 m fruit tree keeps its mesh"), Pick(TEXT("tree_fruit"), 5.f, 1).Model.IsNone());
	// A model is used only within its size range: a 5 m "oak" fits none of the oak's models.
	TestTrue(TEXT("a 5 m oak fits no model"), Pick(TEXT("tree_oak"), 5.f, 7).Model.IsNone());
	TestTrue(TEXT("no wanted height, no model"), Pick(TEXT("tree_oak"), 0.f, 7).Model.IsNone());
	for (uint32 Key = 0; Key < 200; ++Key)
	{
		const float Wanted = 12.f + static_cast<float>(Key % 7);
		const FChoice C = Pick(TEXT("tree_lime_avenue"), Wanted, Key);
		TestFalse(TEXT("an avenue lime 12-18 m has a model"), C.Model.IsNone());
		const float Ratio = Wanted / HeightOf(C.Model);
		TestTrue(TEXT("the ratio stays in range"), Ratio >= MinRatio && Ratio <= MaxRatio);
		TestTrue(TEXT("a sim tree is drawn exactly as tall as the map says"), FMath::IsNearlyEqual(C.Scale * HeightOf(C.Model), Wanted, 0.01f));
		TestTrue(TEXT("the lean is a few degrees"), FMath::Abs(C.LeanPitchDeg) <= 3.6f && FMath::Abs(C.LeanRollDeg) <= 3.6f);
		TestTrue(TEXT("the same tree, the same pick"), Pick(TEXT("tree_lime_avenue"), Wanted, Key).Model == C.Model);
	}
	// Neighbours differ: over 200 keys both avenue models and a spread of leans are used.
	TSet<FName> Models;
	TSet<int32> Leans;
	for (uint32 Key = 0; Key < 200; ++Key)
	{
		const FChoice C = Pick(TEXT("tree_lime_avenue"), 15.f, Key);
		Models.Add(C.Model);
		Leans.Add(FMath::RoundToInt(C.LeanPitchDeg * 2.f));
	}
	TestEqual(TEXT("both poplar models are used"), Models.Num(), 2);
	TestTrue(TEXT("leans vary"), Leans.Num() > 5);
	// Size jitter is only for trees without a map height.
	const FChoice Free = Pick(TEXT("hedge_standard"), 14.f, 3, true);
	TestFalse(TEXT("a hedge standard has a model"), Free.Model.IsNone());
	TestTrue(TEXT("jitter stays within 8%"), FMath::Abs(Free.Scale * HeightOf(Free.Model) / 14.f - 1.f) <= 0.081f);
	// Paths and rotation.
	TestTrue(TEXT("model names are street models"), IsStreetModel(FName(TEXT("winter_maple"))) && !IsStreetModel(FName(TEXT("tree_oak_1"))));
	TestTrue(TEXT("mesh path"), MeshPath(FName(TEXT("winter_snag"))).EndsWith(TEXT("/winter_snag/winter_snag/StaticMeshes/SM_winter_snag.SM_winter_snag")));
	const FVector Up = LeanRotation(40.f, 0.f, 0.f).RotateVector(FVector::ZAxisVector);
	TestTrue(TEXT("no lean stands straight"), Up.Equals(FVector::ZAxisVector, 1e-4));
	const FVector Tilted = LeanRotation(0.f, 5.f, 0.f).RotateVector(FVector::ZAxisVector);
	TestTrue(TEXT("a 5 degree lean tips the top about 5 degrees"), FMath::Abs(FMath::RadiansToDegrees(FMath::Acos(Tilted.Z)) - 5.f) < 0.01f);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
