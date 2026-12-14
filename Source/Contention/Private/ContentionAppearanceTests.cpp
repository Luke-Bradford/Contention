#include "ContentionAppearance.h"
#include "ContentionSimSubsystem.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Misc/AutomationTest.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "UObject/StrongObjectPtr.h"
#include "simcore/map.h"
#include "simcore/world.h"
#include "Algo/Reverse.h"

#if WITH_DEV_AUTOMATION_TESTS

// Run: UnrealEditor-Cmd.exe <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Appearance;Quit"
// -unattended -nullrhi -nosplash -log

using namespace ContentionAppearance;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionAppearanceDrawsTest, "Contention.Appearance.Draws",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// The draws equal the art side's (#862): values printed by Codex's tools/art/court variation.py seed() and
// march_cast.py appearance() / assign() (python, 2026-12-14), so an art preview and the game dress a man alike.
bool FContentionAppearanceDrawsTest::RunTest(const FString&)
{
	TestEqual(TEXT("seed adc/0/14 bolt/offset"), Seed(TEXT("adc/0/14"), TEXT("bolt/offset")), 2918105769u);
	TestEqual(TEXT("seed of nothing"), Seed(TEXT(""), TEXT("")), 154156692u);
	TestEqual(TEXT("seed map_01/prop_7 finish/hue"), Seed(TEXT("map_01/prop_7"), TEXT("finish/hue")), 2330884065u);
	// A message longer than one 64-byte block (the counter and last-block flag across blocks).
	TestNotEqual(TEXT("long addresses differ by their tail"), Seed(FString::ChrN(70, TEXT('a')), TEXT("x")),
		Seed(FString::ChrN(70, TEXT('a')), TEXT("y")));

	struct FCase
	{
		const TCHAR* Team;
		const TCHAR* Key;
		const TCHAR* Kit;
		FVector3d Cut;
		FVector3d Weather;
	};
	const FCase Cases[] = {
		{TEXT("adc"), TEXT("14"), TEXT("bedroll"), FVector3d(51.4832, 0.4551, 0.1591), FVector3d(0.4868, 0.6198, 0.9193)},
		{TEXT("edp"), TEXT("36"), TEXT("plain"), FVector3d(32.281, 0.8484, 0.7272), FVector3d(0.5139, 0.4657, 1.0134)},
		{TEXT("adc"), TEXT("0"), TEXT("drybag"), FVector3d(65.5542, 0.0954, 0.0565), FVector3d(0.1662, 0.1755, 1.0196)},
	};
	for (const FCase& C : Cases)
	{
		const FSoldierLook L = SoldierLook(C.Team, 0, C.Key, C.Kit);
		TestEqual(*FString::Printf(TEXT("%s id"), C.Key), L.Id, FString::Printf(TEXT("%s/0/%s"), C.Team, C.Key));
		TestTrue(*FString::Printf(TEXT("%s cut"), C.Key), L.Cut.Equals(C.Cut, 1e-9));
		TestTrue(*FString::Printf(TEXT("%s weather"), C.Key), L.Weather.Equals(C.Weather, 1e-9));
	}
	TestEqual(TEXT("bedroll model"), SoldierLook(TEXT("adc"), 0, TEXT("14"), TEXT("bedroll")).Model(), FString(TEXT("SM_adc_bedroll")));
	TestEqual(TEXT("plain has no model"), SoldierLook(TEXT("edp"), 0, TEXT("36"), TEXT("plain")).Model(), FString());
	TestEqual(TEXT("kit path"), KitModelPath(SoldierLook(TEXT("adc"), 0, TEXT("14"), TEXT("bedroll"))),
		FString(TEXT("/Game/Units/Kits/SM_adc_bedroll.SM_adc_bedroll")));
	TestEqual(TEXT("round half to even"), Round4(0.00005), 0.0);
	TestEqual(TEXT("role is part of the address"), SoldierLook(TEXT("adc"), 2, TEXT("14"), TEXT("plain")).Id, FString(TEXT("adc/2/14")));
	TestFalse(TEXT("roles look different"), SoldierLook(TEXT("adc"), 2, TEXT("14"), TEXT("plain")).Cut.Equals(
		SoldierLook(TEXT("adc"), 0, TEXT("14"), TEXT("plain")).Cut, 1e-9));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionAppearanceAssignTest, "Contention.Appearance.Assign",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// Kits as march_cast.py assign gives them (same python run), kept through reordering, partial rosters and new arrivals.
bool FContentionAppearanceAssignTest::RunTest(const FString&)
{
	auto People = [](TConstArrayView<int32> Keys, bool bReverse) {
		TArray<FSoldierLookBook::FPerson> Out;
		for (const int32 K : Keys)
		{
			Out.Add({FString::FromInt(K), 0});
		}
		if (bReverse)
		{
			Algo::Reverse(Out);
		}
		return Out;
	};
	TArray<int32> Twelve;
	for (int32 I = 0; I < 12; ++I)
	{
		Twelve.Add(I);
	}
	const TMap<FString, FString> Expected = {{TEXT("0"), TEXT("plain")}, {TEXT("1"), TEXT("drybag")}, {TEXT("10"), TEXT("bedroll")},
		{TEXT("11"), TEXT("drybag")}, {TEXT("2"), TEXT("plain")}, {TEXT("3"), TEXT("bedroll")}, {TEXT("4"), TEXT("plain")},
		{TEXT("5"), TEXT("drybag")}, {TEXT("6"), TEXT("bedroll")}, {TEXT("7"), TEXT("plain")}, {TEXT("8"), TEXT("drybag")},
		{TEXT("9"), TEXT("bedroll")}};
	FSoldierLookBook Book;
	TestEqual(TEXT("all added"), Book.Assign(TEXT("adc"), People(Twelve, false)), 12);
	for (const TPair<FString, FString>& E : Expected)
	{
		const FSoldierLook* L = Book.Find(TEXT("adc"), E.Key);
		TestTrue(*FString::Printf(TEXT("kit of %s"), *E.Key), L && L->Kit == E.Value);
	}
	FSoldierLookBook Reversed;
	Reversed.Assign(TEXT("adc"), People(Twelve, true));
	TestEqual(TEXT("order does not matter"), Reversed.Fingerprint(), Book.Fingerprint());
	TestEqual(TEXT("again adds nothing"), Book.Assign(TEXT("adc"), People(Twelve, false)), 0);

	// assign(team, people + ["12", "13"], previous = every third record from 1): the python run's kits.
	// The previous records of 1, 4, 7 and 10 come from the full roster, as in the python run: loaded from the full book.
	FSoldierLookBook Partial;
	TSharedRef<FJsonObject> Full = Book.ToJson();
	TSharedRef<FJsonObject> Some = MakeShared<FJsonObject>();
	TSharedRef<FJsonObject> SomeAdc = MakeShared<FJsonObject>();
	for (int32 I = 1; I < 12; I += 3)
	{
		SomeAdc->SetField(FString::FromInt(I), Full->GetObjectField(TEXT("adc"))->TryGetField(FString::FromInt(I)));
	}
	Some->SetObjectField(TEXT("adc"), SomeAdc);
	TestEqual(TEXT("four kept"), Partial.FromJson(*Some), 4);
	TArray<int32> Fourteen = Twelve;
	Fourteen.Append({12, 13});
	Partial.Assign(TEXT("adc"), People(Fourteen, false));
	const TMap<FString, FString> ExpectedLater = {{TEXT("0"), TEXT("bedroll")}, {TEXT("1"), TEXT("drybag")}, {TEXT("10"), TEXT("bedroll")},
		{TEXT("11"), TEXT("drybag")}, {TEXT("12"), TEXT("plain")}, {TEXT("13"), TEXT("drybag")}, {TEXT("2"), TEXT("bedroll")},
		{TEXT("3"), TEXT("drybag")}, {TEXT("4"), TEXT("plain")}, {TEXT("5"), TEXT("bedroll")}, {TEXT("6"), TEXT("drybag")},
		{TEXT("7"), TEXT("plain")}, {TEXT("8"), TEXT("bedroll")}, {TEXT("9"), TEXT("plain")}};
	for (const TPair<FString, FString>& E : ExpectedLater)
	{
		const FSoldierLook* L = Partial.Find(TEXT("adc"), E.Key);
		TestTrue(*FString::Printf(TEXT("later kit of %s"), *E.Key), L && L->Kit == E.Value);
	}

	// Kits stay even (within one) and finishes differ across a large team (Codex's 4,096-id check).
	FSoldierLookBook Large;
	TArray<int32> Many;
	for (int32 I = 0; I < 4096; ++I)
	{
		Many.Add(I);
	}
	Large.Assign(TEXT("edp"), People(Many, false));
	const TMap<FString, int32> Counts = Large.KitCounts().FindChecked(TEXT("edp"));
	int32 Low = MAX_int32, High = 0;
	for (const TPair<FString, int32>& C : Counts)
	{
		Low = FMath::Min(Low, C.Value);
		High = FMath::Max(High, C.Value);
	}
	TestEqual(TEXT("three kits"), Counts.Num(), 3);
	TestTrue(TEXT("kits even within one"), High - Low <= 1);
	TSet<FString> Finishes;
	for (const int32 I : Many)
	{
		const FSoldierLook* L = Large.Find(TEXT("edp"), FString::FromInt(I));
		Finishes.Add(FString::Printf(TEXT("%.4f %.4f %.4f %.4f"), L->Cut.X, L->Cut.Y, L->Weather.X, L->Weather.Y));
	}
	TestTrue(TEXT("finishes vary"), Finishes.Num() > 0.99 * 4096);

	// Bad keys are skipped, and a look once given is kept even if he is later listed with another role.
	FSoldierLookBook Odd;
	const TArray<FSoldierLookBook::FPerson> Bad = {{TEXT(""), 0}, {TEXT("a/b"), 0}, {TEXT(" 1"), 0}, {TEXT("7"), 0}, {TEXT("7"), 1}};
	TestEqual(TEXT("only the good key, once"), Odd.Assign(TEXT("adc"), Bad), 1);
	TestEqual(TEXT("first role kept"), Odd.Resolve(TEXT("adc"), TEXT("7"), 2).Role, 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionAppearanceSaveTest, "Contention.Appearance.SaveLoad",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// A man looks the same after a save and load (#862): the look book survives a JSON round trip, a corrupt or older record
// is dropped, and the slice battle's sim, saved and loaded (World::saveSnapshot), gives every man the same roster key,
// faction and role, so the same look, and its hashes do not move (the looks never touch the sim).
bool FContentionAppearanceSaveTest::RunTest(const FString&)
{
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	if (!TestTrue(TEXT("map 01 starts"), Subsystem->StartBattle(UContentionSimSubsystem::DefaultMap, TEXT("slice"))))
	{
		return false;
	}
	// The battle's world as the subsystem builds it, stepped so the scenario's squads are on the ground (the subsystem's
	// own World is const to presentation).
	const simcore::DataTables* Data = Subsystem->GetData();
	const simcore::LoadedMap* Map = Subsystem->GetMap();
	const simcore::LoadedScenario* Scenario = Subsystem->GetScenario();
	if (!TestNotNull(TEXT("data"), Data) || !TestNotNull(TEXT("map"), Map) || !TestNotNull(TEXT("scenario"), Scenario))
	{
		return false;
	}
	const simcore::WorldConfig Config{.seed = 1,
		.data = Data,
		.grid = &Map->grid,
		.victory = Scenario->victory ? &*Scenario->victory : nullptr,
		.sides = &Scenario->sides,
		.buildings = &Map->buildings,
		.props = &Map->props,
		.trees = &Map->trees};
	simcore::World World(Config);
	simcore::submitScenario(World, *Scenario);
	for (int32 T = 0; T < 40; ++T)
	{
		World.step();
	}
	const simcore::World* Sim = &World;
	TestTrue(TEXT("soldiers on the ground"), Sim->soldierCount() > 0);
	const uint64 HashBefore = Sim->stateHash();
	FSoldierLookBook Book;
	const int32 Added = AssignBattle(Book, *Sim, *Data);
	TestTrue(TEXT("men on foot get looks"), Added > 0);
	TestEqual(TEXT("sim hash unchanged by looks"), Sim->stateHash(), HashBefore);
	TestEqual(TEXT("the subsystem's book starts empty"), Subsystem->GetLooks().Num(), 0);

	// Save the book as text and load it into a new one: every record kept.
	FString Text;
	TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&Text);
	TestTrue(TEXT("written"), FJsonSerializer::Serialize(Book.ToJson(), Writer));
	TSharedPtr<FJsonObject> Read;
	TestTrue(TEXT("read"), FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Read) && Read.IsValid());
	FSoldierLookBook Loaded;
	TestEqual(TEXT("all kept"), Loaded.FromJson(*Read), Book.Num());
	TestEqual(TEXT("same looks after load"), Loaded.Fingerprint(), Book.Fingerprint());

	// The sim saved and loaded: the loaded book needs nothing new, and a fresh book on the loaded world is the same.
	const std::vector<std::uint8_t> Blob = Sim->saveSnapshot();
	std::optional<simcore::World> Again = simcore::World::loadSnapshot(Blob, Config);
	if (!TestTrue(TEXT("snapshot loads"), Again.has_value()))
	{
		return false;
	}
	TestEqual(TEXT("loaded sim hash"), Again->stateHash(), HashBefore);
	TestEqual(TEXT("nobody new after load"), AssignBattle(Loaded, *Again, *Data), 0);
	FSoldierLookBook Fresh;
	AssignBattle(Fresh, *Again, *Data);
	TestEqual(TEXT("same men, same looks"), Fresh.Fingerprint(), Book.Fingerprint());

	// A tampered record and an older version are dropped; the rest are kept.
	TSharedPtr<FJsonObject> Team;
	FString TeamName;
	for (const TPair<FString, TSharedPtr<FJsonValue>>& T : Read->Values)
	{
		TeamName = T.Key;
		Team = T.Value->AsObject();
		break;
	}
	if (TestTrue(TEXT("a team saved"), Team.IsValid() && Team->Values.Num() >= 2))
	{
		auto It = Team->Values.CreateIterator();
		It->Value->AsObject()->SetStringField(TEXT("kit"), TEXT("no_such_kit"));
		++It;
		It->Value->AsObject()->SetNumberField(TEXT("version"), Version + 1);
		FSoldierLookBook Tampered;
		AddExpectedMessage(TEXT("saved look"), ELogVerbosity::Warning, EAutomationExpectedMessageFlags::Contains, 1);
		TestEqual(TEXT("two dropped"), Tampered.FromJson(*Read), Book.Num() - 2);
	}

	// Placements: the same id gives the same look, another id another, and the three draws are apart.
	const FPlacementLook A = PlacementLook(TEXT("greybox_01"), TEXT("prop_7"));
	const FPlacementLook B = PlacementLook(TEXT("greybox_01"), TEXT("prop_7"));
	const FPlacementLook C = PlacementLook(TEXT("greybox_01"), TEXT("prop_8"));
	TestTrue(TEXT("placement stable"), A.Finish == B.Finish && A.Wear == B.Wear && A.Fittings == B.Fittings);
	TestFalse(TEXT("placements differ"), A.Finish == C.Finish);
	TestFalse(TEXT("finish and wear apart"), A.Finish == A.Wear);
	float Floats[PlacementDataFloats];
	// The largest fittings draw still writes below 1 (a plain float cast would give 1.0f).
	FPlacementLook Top;
	Top.Fittings = MAX_uint32;
	PlacementData(Top, Floats);
	TestTrue(TEXT("top fittings draw below 1"), Floats[6] < 1.f);
	PlacementData(A, Floats);
	for (const float F : Floats)
	{
		TestTrue(TEXT("placement data in [0, 1)"), F >= 0.f && F < 1.f);
	}
	return true;
}

#endif
