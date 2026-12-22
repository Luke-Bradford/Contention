#include "ContentionBattleView.h"
#include "ContentionSimSubsystem.h"
#include "ContentionVfx.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#include "UObject/StrongObjectPtr.h"
#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/world.h"

#include <memory>
#include <optional>
#include <vector>

#if WITH_DEV_AUTOMATION_TESTS

// Vehicle wrecks as the presentation reads them (#1337, docs/design/wrecks.md 9). Run: UnrealEditor-Cmd.exe
// <worktree>\Contention.uproject -ExecCmds="Automation RunTests Contention.Hulk;Quit" -unattended -nullrhi -nosplash -log

namespace
{
constexpr double VehicleM = 101.0; // the middle of cell (50, 50)

// A battle on 128 x 128 open cells with the shipped rules but for the fate: an unarmed tank at (101, 101) that a cannon 100 m north
// kills with outcome Fate. No crew gets out.
struct FHulkFight
{
	simcore::DataTables Data;
	std::optional<simcore::GameplayGrid> Map;
	std::unique_ptr<simcore::World> Sim;
	uint32 TankUnit = 0, GunUnit = 0, ManUnit = 0;

	bool Load(simcore::VehicleOutcome Fate)
	{
		const FString Dir = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), TEXT("data")));
		simcore::DataLoadResult Read = simcore::loadDataDirectory(TCHAR_TO_UTF8(*Dir));
		if (!Read.ok() || !Read.tables.combat)
		{
			return false;
		}
		Data = Read.tables;
		auto& Damage = Data.combat->vehicleDamage;
		Damage.bailSurviveKnockedOut = 0;
		Damage.bailSurviveBrewedUp = 0;
		for (auto& Row : Damage.outcomes)
		{
			Row.fill(0);
			Row[static_cast<size_t>(Fate)] = 100;
		}
		const auto Cannon = Data.weaponIndex("cannon_120");
		const auto Tank = Data.unitIndex("adc_mbt");
		const auto Rifle = Data.unitIndex("adc_rifle_squad");
		if (!Cannon || !Tank || !Rifle)
		{
			return false;
		}
		const auto Add = [this](uint32 From, const char* Id, std::vector<std::uint32_t> Weapons) {
			simcore::UnitDef U = Data.units[From];
			U.id = Id;
			U.size = 1;
			U.hp = 1000000; // the penetration's fate kills the tank, nothing else kills anyone
			U.weapons = std::move(Weapons);
			Data.units.push_back(U);
			return static_cast<uint32>(Data.units.size() - 1);
		};
		TankUnit = Add(*Tank, "t_tank", {});
		GunUnit = Add(*Rifle, "t_gun", {*Cannon});
		ManUnit = Add(*Rifle, "t_man", {});
		Map = simcore::GameplayGrid::create(128, 128);
		if (!Map)
		{
			return false;
		}
		Map->rebuildCosts(Data.terrain);
		simcore::WorldConfig Config;
		Config.seed = 7;
		Config.data = &Data;
		Config.grid = &*Map;
		Sim = std::make_unique<simcore::World>(Config);
		return true;
	}
	uint32 Spawn(simcore::PlayerId Player, simcore::Vec2 At, uint32 Unit)
	{
		const uint32 First = static_cast<uint32>(Sim->soldierCount());
		simcore::Command C;
		C.tick = Sim->tick();
		C.player = Player;
		C.type = simcore::CommandType::SpawnSquad;
		C.target = At;
		C.unitType = Unit;
		Sim->submit(C);
		Sim->step();
		return First;
	}
	// Fights until the tank lays its hulk; false if it never does.
	bool Kill()
	{
		Spawn(0, {static_cast<simcore::Scalar>(VehicleM), static_cast<simcore::Scalar>(VehicleM)}, TankUnit);
		Spawn(1, {static_cast<simcore::Scalar>(VehicleM), 201}, GunUnit);
		for (int32 T = 0; T < 3000 && Sim->hulks().empty(); ++T)
		{
			Sim->step();
		}
		return Sim->hulks().size() == 1 && !Sim->soldierAlive(Sim->hulks()[0].vehicle);
	}
	// The cell just behind the hulk from the gun: south of its southernmost cell in the vehicle's column.
	simcore::CellXY Behind() const
	{
		const simcore::Hulk& H = Sim->hulks()[0];
		simcore::CellXY C = simcore::cellOf(Sim->soldierPosition(H.vehicle));
		while (Sim->hulkAt(C) == H.vehicle)
		{
			--C.y;
		}
		return C;
	}
	simcore::Feature MapFeature(simcore::CellXY C) const { return simcore::featureOfCell(&*Map, C); }
};

FVector2f CentreOf(simcore::CellXY C)
{
	const simcore::Vec2 P = simcore::GameplayGrid::cellCentre(static_cast<uint32>(C.x), static_cast<uint32>(C.y));
	return FVector2f(P.x, P.y);
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHulkFireTest, "Contention.Hulk.Fire",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHulkFireTest::RunTest(const FString&)
{
	using namespace ContentionVfx;
	// The clock alone: lit at tick 1000, 3600 ticks of fire.
	simcore::Hulk Lit;
	Lit.stage = simcore::HulkStage::Burning;
	Lit.stageTick = 1000;
	TestEqual(TEXT("age 0 as the step that lit it is drawn"), HulkFireAt(Lit, 1001, 0.f, 3600, 0.f).AgeS, 0.f);
	TestEqual(TEXT("half a tick on"), HulkFireAt(Lit, 1001, 0.5f, 3600, 0.f).AgeS, 0.025f, 1e-6f);
	TestEqual(TEXT("burns the sim's time"), HulkFireAt(Lit, 1001, 0.f, 3600, 0.f).BurnS, 180.f);
	TestEqual(TEXT("not alight while the round is in flight"), HulkFireAt(Lit, 1001, 0.f, 3600, 0.4f).AgeS, -0.4f, 1e-6f);
	TestEqual(TEXT("a late start still ends when the hulk cools"), HulkFireAt(Lit, 1001, 0.f, 3600, 0.4f).BurnS, 179.6f, 1e-4f);
	simcore::Hulk Out;
	Out.stageTick = 4600;
	TestEqual(TEXT("cold: the burn time at once"), HulkFireAt(Out, 4601, 0.f, 3600, 0.4f).AgeS, 179.6f, 1e-4f);
	TestEqual(TEXT("cold: the smoulder's age goes on"), HulkFireAt(Out, 4621, 0.f, 3600, 0.f).AgeS, 181.f, 1e-4f);

	// A brew-up in the sim: flames while it burns, dying down over the cloud's fade, none from the tick it is cold.
	FHulkFight Fight;
	if (!TestTrue(TEXT("rules load"), Fight.Load(simcore::VehicleOutcome::BrewedUp)) || !TestTrue(TEXT("the tank brews up"), Fight.Kill()))
	{
		return false;
	}
	const simcore::World& Sim = *Fight.Sim;
	const int64 BurnTicks = static_cast<int64>(Sim.hulkBurnTicks());
	FBrewUp Look;
	Look.FadeS = static_cast<float>(Fight.Data.combat->hulks.smokeFadeS);
	const auto Flames = [&] {
		const FHulkFire F = HulkFireAt(Sim.hulks()[0], static_cast<int64>(Sim.tick()), 0.f, BurnTicks, 0.f);
		Look.BurnS = F.BurnS;
		return WreckLevels(F.AgeS, 0.f, Look).Fire;
	};
	const simcore::CellXY At = simcore::cellOf(Sim.soldierPosition(Sim.hulks()[0].vehicle));
	bool bFlamesAsStage = true, bNeverGrows = true, bCloudMatched = true;
	int32 CloudSteps = 0;
	float Last = 1.f, Halfway = -1.f;
	const int64 LitAt = static_cast<int64>(Sim.hulks()[0].stageTick);
	for (int64 T = 0; T <= BurnTicks + 5; ++T)
	{
		const simcore::Hulk& H = Sim.hulks()[0];
		const float Fire = Flames();
		bFlamesAsStage &= (Fire > 0.f) == (H.stage == simcore::HulkStage::Burning);
		bNeverGrows &= Fire <= Last;
		Last = Fire;
		if (static_cast<int64>(Sim.tick()) - 1 - LitAt == BurnTicks - static_cast<int64>(Look.FadeS * simcore::kTicksPerSecond / 2))
		{
			Halfway = Fire;
		}
		for (const simcore::SmokeCloudView& C : Sim.smokeClouds())
		{
			if (C.source == simcore::SmokeSource::Fire)
			{
				++CloudSteps;
				bCloudMatched &= IsHulkCloud(C, H, At.x, At.y, BurnTicks);
			}
		}
		Fight.Sim->step();
	}
	TestTrue(TEXT("the hulk cooled"), Sim.hulks()[0].stage == simcore::HulkStage::Cold);
	TestTrue(TEXT("flames on every tick it burns and on none it is cold"), bFlamesAsStage);
	TestTrue(TEXT("the fire only dies down"), bNeverGrows);
	TestEqual(TEXT("half down half way through the cloud's fade"), Halfway, 0.5f, 1e-4f);
	TestEqual(TEXT("its fire cloud was listed all through the burn"), CloudSteps, static_cast<int32>(BurnTicks));
	TestTrue(TEXT("its cloud is matched to it on every one of those ticks"), bCloudMatched);
	simcore::SmokeCloudView Building;
	Building.source = simcore::SmokeSource::Fire;
	Building.centre = At;
	Building.startTick = static_cast<simcore::Tick>(LitAt + 500);
	TestFalse(TEXT("a building's fire lit at another time on the same cell is not the hulk's"),
		IsHulkCloud(Building, Sim.hulks()[0], At.x, At.y, BurnTicks));
	Building.startTick = static_cast<simcore::Tick>(LitAt + 1);
	TestTrue(TEXT("(the same cloud at the hulk's time is)"), IsHulkCloud(Building, Sim.hulks()[0], At.x, At.y, BurnTicks));
	TestFalse(TEXT("nor one on another cell"), IsHulkCloud(Building, Sim.hulks()[0], At.x + 1, At.y, BurnTicks));
	Building.source = simcore::SmokeSource::Grenade;
	TestFalse(TEXT("nor a smoke grenade"), IsHulkCloud(Building, Sim.hulks()[0], At.x, At.y, BurnTicks));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHulkCoverTest, "Contention.Hulk.Cover",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHulkCoverTest::RunTest(const FString&)
{
	// hud.md's pip, count and dots read World::soldierCoverRank: behind a cold hulk a man is in cover (rank 2), by a burning one not.
	for (const simcore::VehicleOutcome Fate : {simcore::VehicleOutcome::KnockedOut, simcore::VehicleOutcome::BrewedUp})
	{
		const bool bBurns = Fate == simcore::VehicleOutcome::BrewedUp;
		const FString Name = bBurns ? TEXT("burning: ") : TEXT("cold: ");
		FHulkFight Fight;
		if (!TestTrue(Name + TEXT("rules load"), Fight.Load(Fate)) || !TestTrue(Name + TEXT("the tank is lost"), Fight.Kill()))
		{
			return false;
		}
		const simcore::World& Sim = *Fight.Sim;
		const simcore::CombatRules& Rules = *Fight.Data.combat;
		TestTrue(Name + TEXT("the fate's stage"), (Sim.hulks()[0].stage == simcore::HulkStage::Burning) == bBurns);
		const simcore::CellXY Hull = simcore::cellOf(Sim.soldierPosition(Sim.hulks()[0].vehicle));
		const simcore::CellXY Cell = Fight.Behind();
		const FVector2f Man = CentreOf(Cell);
		const FVector2f Gun(static_cast<float>(VehicleM), 201.f);

		// The live grid has the hulk, the map's has not; a round stopped by it lands on its hull, as steel.
		TestTrue(Name + TEXT("the map's grid has no hulk"), Fight.MapFeature(Hull) == simcore::Feature::None);
		TestEqual(Name + TEXT("the hull's surface"), ContentionVfx::SurfaceAt(Sim.grid(), CentreOf(Hull), &Rules), FString(ContentionVfx::HulkSurface));
		if (!bBurns)
		{
			const FVector2f Hit = ContentionImpacts::CoverImpactPoint(Sim.grid(), Rules, Gun, Man);
			// CoverImpactPoint is on the cell's face: a step in from it is on the hulk.
			const FVector2f Inside = Hit + (Man - Gun).GetSafeNormal() * 0.01f;
			TestTrue(Name + TEXT("a stopped round's impact is on the hulk"),
				Sim.hulkAt(simcore::cellOf({Inside.X, Inside.Y})) == Sim.hulks()[0].vehicle);
			TestTrue(Name + TEXT("on the map's grid it would be at the man"),
				FVector2f::Distance(ContentionImpacts::CoverImpactPoint(&*Fight.Map, Rules, Gun, Man), Man)
					<= ContentionImpacts::ShortOfTargetMetres + 1e-3f);
		}

		const uint32 Soldier = Fight.Spawn(0, {Man.X, Man.Y}, Fight.ManUnit);
		if (!TestTrue(Name + TEXT("he stands behind it"), Sim.soldierCount() > Soldier && simcore::cellOf(Sim.soldierPosition(Soldier)) == Cell))
		{
			return false;
		}
		TestEqual(Name + TEXT("his cell's rank against the gun"), static_cast<int32>(Sim.soldierCoverRankAgainst(Soldier, {Gun.X, Gun.Y})),
			bBurns ? 0 : 2);
		// The HUD's read needs his squad to know its threat: a halt's cover search sets it.
		simcore::Command Stop;
		Stop.tick = Sim.tick();
		Stop.player = 0;
		Stop.type = simcore::CommandType::Stop;
		Stop.squad = static_cast<std::uint32_t>(Sim.squads().size() - 1);
		Fight.Sim->submit(Stop);
		Fight.Sim->step();
		if (TestTrue(Name + TEXT("his squad has a threat"), Sim.squadCoverThreat(Stop.squad).has_value())
			&& TestTrue(Name + TEXT("still in that cell"), simcore::cellOf(Sim.soldierPosition(Soldier)) == Cell))
		{
			TestEqual(Name + TEXT("the HUD's cover rank"), static_cast<int32>(Sim.soldierCoverRank(Soldier)), bBurns ? 0 : 2);
		}
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FContentionHulkSurfaceTest, "Contention.Hulk.Surface",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FContentionHulkSurfaceTest::RunTest(const FString&)
{
	using ContentionVfx::SurfaceAt;
	using simcore::DestructionClass;
	TStrongObjectPtr<UContentionSimSubsystem> Subsystem(NewObject<UContentionSimSubsystem>());
	TestNull(TEXT("no battle: no live grid"), Subsystem->GetLiveGrid());
	if (!TestTrue(TEXT("map 01 starts"), Subsystem->StartBattle(UContentionSimSubsystem::DefaultMap, TEXT("slice"))))
	{
		return false;
	}
	TestTrue(TEXT("the live grid is the World's"), Subsystem->GetLiveGrid() == Subsystem->GetSim()->grid());
	TestTrue(TEXT("not the map's"), Subsystem->GetLiveGrid() != Subsystem->GetGrid());
	const simcore::CombatRules& Rules = *Subsystem->GetData()->combat;

	// Every feature only a World's own grid holds has the surface of what it was.
	std::optional<simcore::GameplayGrid> Grid = simcore::GameplayGrid::create(64, 64);
	if (!TestTrue(TEXT("grid"), Grid.has_value()))
	{
		return false;
	}
	const FVector2f At(21.f, 21.f); // cell (10, 10), open ground
	const auto On = [&](simcore::Feature F, const simcore::CombatRules* R) {
		Grid->setFeature(10, 10, F);
		return SurfaceAt(&*Grid, At, R);
	};
	TestEqual(TEXT("hulk"), On(simcore::Feature::Hulk, &Rules), FString(TEXT("hulk")));
	TestEqual(TEXT("burning hulk"), On(simcore::Feature::BurningHulk, &Rules), FString(TEXT("hulk")));
	TestEqual(TEXT("ruin"), On(simcore::Feature::Ruin, &Rules), FString(TEXT("building")));
	const TPair<DestructionClass, const TCHAR*> Classes[] = {{DestructionClass::Vehicle, TEXT("hulk")}, {DestructionClass::Shed, TEXT("building")},
		{DestructionClass::Pile, TEXT("wall")}, {DestructionClass::Bales, TEXT("field")}, {DestructionClass::Hedge, TEXT("hedge")},
		{DestructionClass::Wall, TEXT("wall")}, {DestructionClass::Tree, TEXT("open")}};
	int32 Slots = 0;
	for (const TPair<DestructionClass, const TCHAR*>& Class : Classes)
	{
		for (const simcore::DestructionState& State : Rules.destruction.cls(Class.Key).states)
		{
			if (State.slot < 0)
			{
				continue;
			}
			++Slots;
			const simcore::Feature F = simcore::destructionFeature(static_cast<size_t>(State.slot));
			TestEqual(FString::Printf(TEXT("damaged state %hs of class %d"), State.id.c_str(), static_cast<int32>(Class.Key)), On(F, &Rules),
				FString(Class.Value));
			TestEqual(TEXT("without rules: the ground"), On(F, nullptr), FString(TEXT("open")));
		}
	}
	TestTrue(TEXT("the shipped rules have damaged states"), Slots > 0);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
