#include "ContentionValePlants.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe Contention.uproject -ExecCmds="Automation RunTests Contention.ValePlants;Quit" -unattended -nullrhi -log
using namespace ContentionValePlants;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionValePlantsTest, "Contention.ValePlants.Parse",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionValePlantsTest::RunTest(const FString&)
{
	TArray<FPlant> Plants;
	FString Error;
	TestTrue(TEXT("two records parse"),
		Parse(TEXT("{\"map_sha256\":\"x\",\"instances\":[{\"kind\":\"grass\",\"x\":5.5,\"y\":3.2,\"yaw\":1.0,\"radius\":0.6,\"height\":0.47},")
			  TEXT("{\"kind\":\"alder\",\"x\":9,\"y\":4,\"yaw\":0,\"radius\":2,\"height\":9}]}"), Plants, Error));
	if (Plants.Num() == 2)
	{
		TestTrue(TEXT("kind"), Plants[1].Kind == EKind::Alder);
		TestEqual(TEXT("x in map metres"), Plants[0].X, 5.5f);
		TestEqual(TEXT("height"), Plants[0].HeightM, 0.47f);
	}
	TestFalse(TEXT("unknown kind"), Parse(TEXT("{\"instances\":[{\"kind\":\"lupin\",\"x\":1,\"y\":1,\"yaw\":0,\"radius\":1,\"height\":1}]}"), Plants, Error));
	TestFalse(TEXT("missing field"), Parse(TEXT("{\"instances\":[{\"kind\":\"grass\",\"x\":1}]}"), Plants, Error));
	TestFalse(TEXT("zero height"), Parse(TEXT("{\"instances\":[{\"kind\":\"grass\",\"x\":1,\"y\":1,\"yaw\":0,\"radius\":1,\"height\":0}]}"), Plants, Error));
	TestFalse(TEXT("a finite double that is inf as a float"), Parse(TEXT("{\"instances\":[{\"kind\":\"grass\",\"x\":1,\"y\":1,\"yaw\":0,\"radius\":1,\"height\":1e39}]}"), Plants, Error));
	TestFalse(TEXT("not JSON"), Parse(TEXT("nope"), Plants, Error));
	TestFalse(TEXT("no instances"), Parse(TEXT("{}"), Plants, Error));

	for (int32 K = 0; K < static_cast<int32>(EKind::Count); ++K)
	{
		TestFalse(TEXT("every kind has a mesh"), MeshesFor(static_cast<EKind>(K)).IsEmpty());
		TestTrue(TEXT("every kind is culled"), CullEndM(static_cast<EKind>(K)) > 0.f);
	}

	// A budget keeps about that share, and a smaller budget draws a subset of a larger one.
	int32 Half = 0, Quarter = 0, QuarterNotInHalf = 0;
	const int32 N = 20000;
	for (int32 I = 0; I < N; ++I)
	{
		FPlant P;
		P.X = I * 0.37f;
		P.Y = (I % 977) * 1.13f;
		const bool bHalf = Keep(P, 0.5f), bQuarter = Keep(P, 0.25f);
		Half += bHalf;
		Quarter += bQuarter;
		QuarterNotInHalf += (bQuarter && !bHalf);
		TestTrue(TEXT("budget 1 keeps all"), Keep(P, 1.f));
		TestFalse(TEXT("budget 0 keeps none"), Keep(P, 0.f));
	}
	TestTrue(TEXT("half keeps about half"), FMath::Abs(Half - N / 2) < N / 50);
	TestTrue(TEXT("quarter keeps about a quarter"), FMath::Abs(Quarter - N / 4) < N / 50);
	TestEqual(TEXT("a smaller budget is a subset"), QuarterNotInHalf, 0);
	{
		// two plants in one centimetre are decided independently
		FPlant A, B;
		A.X = B.X = 5.f;
		A.Y = B.Y = 5.f;
		A.Index = 1;
		B.Index = 2;
		TestTrue(TEXT("the index salts the hash"), PlaceHash(A) != PlaceHash(B));
	}
	TestEqual(TEXT("quality 3"), BudgetForQuality(3), 1.f);
	TestEqual(TEXT("quality 0"), BudgetForQuality(0), 0.25f);
	return true;
}

#endif
