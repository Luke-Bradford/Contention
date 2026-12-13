#include <doctest/doctest.h>

#include <cstdint>
#include <limits>
#include <optional>
#include <string>

#include "simcore/data.h"
#include "simcore/world.h"
#include "test_helpers.h"

using namespace simcore;

namespace {
Command spawn(Tick t, PlayerId p, Vec2 at, std::uint32_t count) {
    Command c;
    c.tick = t;
    c.player = p;
    c.type = CommandType::SpawnSquad;
    c.target = at;
    c.count = count;
    return c;
}
Command move(Tick t, PlayerId p, std::uint32_t squad, Vec2 to) {
    Command c;
    c.tick = t;
    c.player = p;
    c.type = CommandType::Move;
    c.squad = squad;
    c.target = to;
    return c;
}
} // namespace

TEST_CASE("world: spawn creates soldiers in a squad") {
    World w({.seed = 1, .formations = &testFormations()});
    w.submit(spawn(0, 0, {0, 0}, 8));
    w.step();
    CHECK(w.soldierCount() == 8);
    REQUIRE(w.squads().size() == 1);
    CHECK(w.squads()[0].members.size() == 8);
    CHECK(w.soldierOwner(0) == 0);
}

TEST_CASE("world: commands execute on their tick, not before") {
    World w({.seed = 1, .formations = &testFormations()});
    w.submit(spawn(5, 0, {0, 0}, 4));
    w.stepN(5);
    CHECK(w.soldierCount() == 0);
    w.step();
    CHECK(w.soldierCount() == 4);
}

TEST_CASE("world: squad moves to destination and stops") {
    World w({.seed = 3, .formations = &testFormations()});
    w.submit(spawn(0, 0, {0, 0}, 4));
    Command order = move(1, 0, 0, {100, 0});
    order.formation = Formation::Line; // halts abreast, everyone at x = 100
    w.submit(order);
    w.step();
    w.step();
    CHECK(w.squads()[0].moving);
    // 100 m at 1.6 m/s is about 63 s = 1250 ticks; give it margin.
    w.stepN(2000);
    CHECK_FALSE(w.squads()[0].moving);
    for (auto m : w.squads()[0].members) {
        CHECK(w.soldierPosition(m).x == doctest::Approx(100).epsilon(0.1));
    }
}

TEST_CASE("world: a player cannot order another player's squad") {
    World w({.seed = 3, .formations = &testFormations()});
    w.submit(spawn(0, 0, {0, 0}, 4));
    w.submit(move(1, /*player*/ 1, 0, {100, 0}));
    w.stepN(10);
    CHECK_FALSE(w.squads()[0].moving);
}

TEST_CASE("world: soldiers move no faster than their speed") {
    World w({.seed = 3, .formations = &testFormations()});
    w.submit(spawn(0, 0, {0, 0}, 1));
    w.submit(move(1, 0, 0, {1000, 0}));
    w.stepN(2);
    const Vec2 before = w.soldierPosition(0);
    w.step();
    const Vec2 after = w.soldierPosition(0);
    CHECK(length(after - before) <= 1.6f * kTickSeconds + 1e-4f);
}

// --- #96: spawn caps and refused configs ---

namespace {

// One hand-built unit row (no weapons, no combat rules needed) with the test mobility table's chassis; its
// mobility follows its class (tank tracked, truck wheeled, helicopter air, else foot).
DataTables oneUnit(UnitClass unitClass, std::int32_t size, Scalar speedOffroadKmh = 36) {
    DataLoadResult loaded;
    parseTestMobility(loaded);
    REQUIRE(loaded.ok());
    DataTables t;
    t.chassis = loaded.tables.chassis;
    t.formations = testFormations();
    UnitDef u;
    u.id = "probe";
    u.faction = "a";
    u.name = "Probe";
    u.unitClass = unitClass;
    u.size = size;
    u.hp = 1;
    u.speedRoadKmh = 60;
    u.speedOffroadKmh = speedOffroadKmh;
    u.mobility = unitClass == UnitClass::Mbt          ? std::optional(Mobility::Tracked)
                 : unitClass == UnitClass::Truck      ? std::optional(Mobility::Wheeled)
                 : unitClass == UnitClass::Helicopter ? std::nullopt
                                                      : std::optional(Mobility::Foot);
    t.units.push_back(u);
    return t;
}

Command spawnTyped(Tick t, Vec2 at, std::uint32_t unitType) {
    Command c = spawn(t, 0, at, 0);
    c.unitType = unitType;
    return c;
}

constexpr Scalar kNaN = std::numeric_limits<Scalar>::quiet_NaN();
constexpr Scalar kInf = std::numeric_limits<Scalar>::infinity();

} // namespace

TEST_CASE("world #96: a SpawnSquad for more than kMaxSquadSize soldiers is ignored whole, never clamped") {
    World w({.seed = 5, .formations = &testFormations()});
    w.submit(spawn(0, 0, {0, 0}, std::uint32_t(kMaxSquadSize)));      // exactly the cap: spawns
    w.submit(spawn(0, 0, {50, 0}, std::uint32_t(kMaxSquadSize) + 1)); // one more: ignored
    w.submit(spawn(1, 0, {90, 0}, std::numeric_limits<std::uint32_t>::max()));
    w.submit(spawn(2, 1, {0, 80}, 3)); // the next squad takes index 1: an ignored spawn uses no index
    w.stepN(10);
    CHECK(w.soldierCount() == std::size_t(kMaxSquadSize) + 3);
    REQUIRE(w.squads().size() == 2);
    CHECK(w.squads()[0].members.size() == std::size_t(kMaxSquadSize));
    CHECK(w.squads()[1].members.size() == 3);
    CHECK(w.squads()[1].owner == 1);

    // The ignored commands change nothing (no state, no RNG draw): the same run without them hashes the same.
    World control({.seed = 5, .formations = &testFormations()});
    control.submit(spawn(0, 0, {0, 0}, std::uint32_t(kMaxSquadSize)));
    control.submit(spawn(2, 1, {0, 80}, 3));
    control.stepN(10);
    CHECK(w.stateHash() == control.stateHash());
    // They stay in the replay, and the replay gives the same World again.
    CHECK(w.replay().commands.size() == 4);
    CHECK(World::fromReplay(w.replay(), 10, {.formations = &testFormations()}).stateHash() == w.stateHash());
}

TEST_CASE("world #96: a spawn that would pass kMaxSoldiers is ignored whole; one that just fits spawns") {
    World w({.seed = 6, .formations = &testFormations()});
    fillToSoldiers(w, kMaxSoldiers - 4);
    REQUIRE(w.soldierCount() == kMaxSoldiers - 4);
    const std::size_t squads = w.squads().size();
    w.submit(spawn(w.tick(), 0, {0, 0}, 5)); // would make cap + 1: nobody spawns, not even four of them
    w.step();
    CHECK(w.soldierCount() == kMaxSoldiers - 4);
    CHECK(w.squads().size() == squads);
    w.submit(spawn(w.tick(), 0, {0, 0}, 4)); // exactly the cap
    w.step();
    CHECK(w.soldierCount() == kMaxSoldiers);
    CHECK(w.squads().size() == squads + 1);
    w.submit(spawn(w.tick(), 1, {0, 0}, 1));
    w.step();
    CHECK(w.soldierCount() == kMaxSoldiers);
    CHECK(w.squads().size() == squads + 1);
    w.submit(spawn(w.tick(), 1, {0, 0}, 0)); // an empty squad adds no soldier: still allowed
    w.step();
    CHECK(w.squads().size() == squads + 2);
}

TEST_CASE("world #96: a typed spawn obeys kMaxSoldiers with the unit's size") {
    const DataTables t = oneUnit(UnitClass::Infantry, 5);
    World w({.seed = 6, .data = &t});
    fillToSoldiers(w, kMaxSoldiers - 4);
    const std::size_t squads = w.squads().size();
    w.submit(spawnTyped(w.tick(), {0, 0}, 0)); // five men, room for four
    w.step();
    CHECK(w.soldierCount() == kMaxSoldiers - 4);
    CHECK(w.squads().size() == squads);

    World room({.seed = 6, .data = &t});
    fillToSoldiers(room, kMaxSoldiers - 5);
    room.submit(spawnTyped(room.tick(), {0, 0}, 0));
    room.step();
    CHECK(room.soldierCount() == kMaxSoldiers);
}

TEST_CASE("world #96: a spawn past kMaxSquads is ignored, empty squads included") {
    World w({.seed = 7, .formations = &testFormations()});
    for (std::uint32_t k = 0; k < kMaxSquads - 1; ++k)
        w.submit(spawn(0, 0, {0, 0}, 0));
    w.step();
    REQUIRE(w.squads().size() == kMaxSquads - 1);
    w.submit(spawn(1, 0, {0, 0}, 2)); // the last squad index
    w.submit(spawn(1, 0, {0, 0}, 2)); // one too many
    w.submit(spawn(1, 0, {0, 0}, 0)); // and an empty one
    w.step();
    CHECK(w.squads().size() == kMaxSquads);
    CHECK(w.soldierCount() == 2);
}

TEST_CASE("world #96: worldConfigError names what it refuses, and accepts the edges") {
    CHECK(worldConfigError({.formations = &testFormations()}).empty());
    const auto refused = [](const WorldConfig& c, const char* needle) {
        const std::string why = worldConfigError(c);
        CAPTURE(why);
        CAPTURE(needle);
        CHECK(why.find(needle) != std::string::npos);
        // create() gives the same answer and text; the constructor gives the inert World.
        std::string viaCreate;
        CHECK_FALSE(World::create(c, &viaCreate).has_value());
        CHECK(viaCreate == why);
        CHECK_FALSE(World::create(c).has_value()); // no error wanted: still refused
        CHECK(World(c).configError() == why);
    };
    // #469: simcore has no formation numbers of its own: a table from WorldConfig::formations or the data.
    SUBCASE("no formation table") {
        refused({}, "no formation table");
        DataTables bare;
        refused({.data = &bare}, "no formation table");
        CHECK(worldConfigError({.data = &bare, .formations = &testFormations()}).empty());
        bare.formations = testFormations();
        CHECK(worldConfigError({.data = &bare}).empty());
    }
    // #97: the chassis is the unit's row of mobility.csv (DataTables::chassis).
    SUBCASE("a tracked unit's chassis") {
        DataTables t = oneUnit(UnitClass::Mbt, 1);
        ChassisParams& c = t.chassis[static_cast<std::size_t>(Mobility::Tracked)];
        SUBCASE("cannot steer") {
            c.turnRate = 0;
        }
        SUBCASE("accel 0") {
            c.accel = 0;
        }
        SUBCASE("decel negative") {
            c.decel = -1;
        }
        SUBCASE("accel NaN") {
            c.accel = kNaN;
        }
        SUBCASE("turn rate infinite") {
            c.turnRate = kInf;
        }
        SUBCASE("negative radius") {
            c.minTurnRadius = -1;
        }
        SUBCASE("pivot cosine NaN") {
            c.pivotCos = kNaN;
        }
        SUBCASE("no mobility table at all") {
            t.chassis = {};
        }
        refused({.data = &t}, "unit 'probe': its mobility has no usable chassis");
    }
    SUBCASE("a wheeled unit's chassis") {
        DataTables t = oneUnit(UnitClass::Truck, 1);
        ChassisParams& c = t.chassis[static_cast<std::size_t>(Mobility::Wheeled)];
        SUBCASE("no radius, no rate") {
            c.minTurnRadius = 0;
        }
        SUBCASE("decel 0") {
            c.decel = 0;
        }
        SUBCASE("accel infinite") {
            c.accel = kInf;
        }
        SUBCASE("radius NaN") {
            c.minTurnRadius = kNaN;
        }
        SUBCASE("negative turn rate") {
            c.turnRate = -1;
        }
        SUBCASE("negative lateral limit (#98)") {
            c.maxLateralAccel = -3;
        }
        SUBCASE("lateral limit NaN (#98)") {
            c.maxLateralAccel = kNaN;
        }
        SUBCASE("lateral limit infinite (#98)") {
            c.maxLateralAccel = kInf;
        }
        SUBCASE("negative manoeuvre speed (#162)") {
            c.manoeuvreSpeed = -2;
        }
        SUBCASE("manoeuvre speed NaN (#162)") {
            c.manoeuvreSpeed = kNaN;
        }
        refused({.data = &t}, "unit 'probe': its mobility has no usable chassis");
    }
    SUBCASE("a chassis row no unit drives is not judged") {
        DataTables tank = oneUnit(UnitClass::Mbt, 1);
        tank.chassis[static_cast<std::size_t>(Mobility::Wheeled)] = {}; // nobody is wheeled here
        tank.chassis[static_cast<std::size_t>(Mobility::Foot)].accel = kNaN;
        CHECK(worldConfigError({.data = &tank}).empty());
        for (const UnitClass cls : {UnitClass::Infantry, UnitClass::Helicopter}) { // foot and air: no chassis
            DataTables t = oneUnit(cls, 1);
            t.chassis = {};
            CHECK(worldConfigError({.data = &t}).empty());
        }
    }
    SUBCASE("vehicle arrive radius") {
        WorldConfig c;
        SUBCASE("zero") {
            c.vehicleArriveRadius = 0;
        }
        SUBCASE("negative") {
            c.vehicleArriveRadius = -1;
        }
        SUBCASE("NaN") {
            c.vehicleArriveRadius = kNaN;
        }
        SUBCASE("infinite") {
            c.vehicleArriveRadius = kInf;
        }
        refused(c, "vehicleArriveRadius");
    }
    SUBCASE("unit size") {
        for (const std::int32_t size : {-1, kMaxSquadSize + 1, std::numeric_limits<std::int32_t>::min()}) {
            const DataTables t = oneUnit(UnitClass::Infantry, size);
            refused({.data = &t}, "unit 'probe': size");
        }
        for (const std::int32_t size : {0, 1, kMaxSquadSize}) {
            const DataTables t = oneUnit(UnitClass::Infantry, size);
            CHECK(worldConfigError({.data = &t}).empty());
        }
    }
    SUBCASE("a driving unit's off-road speed") {
        for (const Scalar speed : {Scalar(-1), kNaN, kInf, -kInf})
            for (const UnitClass cls : {UnitClass::Mbt, UnitClass::Truck}) {
                const DataTables t = oneUnit(cls, 1, speed);
                refused({.data = &t}, "unit 'probe': speed_offroad_kmh");
            }
        const DataTables still = oneUnit(UnitClass::Mbt, 1, 0); // 0 km/h: a vehicle that never moves, valid
        CHECK(worldConfigError({.data = &still}).empty());
        // Units that do not drive never read it as a chassis speed.
        for (const UnitClass cls : {UnitClass::Infantry, UnitClass::Helicopter}) {
            const DataTables t = oneUnit(cls, 1, -1);
            CHECK(worldConfigError({.data = &t}).empty());
        }
    }
}

TEST_CASE("world #96: World::create builds a working World from a good config") {
    std::string why = "untouched";
    auto w = World::create({.seed = 3, .formations = &testFormations()}, &why);
    REQUIRE(w.has_value());
    CHECK(why == "untouched");
    CHECK(w->configError().empty());
    w->submit(spawn(0, 0, {0, 0}, 4));
    w->step();
    CHECK(w->soldierCount() == 4);
    CHECK(w->tick() == 1);
}

// Lead ruling on #96: an inert World takes 1,000 steps and every kind of command and ends exactly as it
// began.
TEST_CASE("world #96: an inert World ignores every command kind and 1,000 steps: same stateHash, tick 0") {
    DataTables t = oneUnit(UnitClass::Mbt, 1);
    const Scalar turnRate = t.chassis[static_cast<std::size_t>(Mobility::Tracked)].turnRate;
    t.chassis[static_cast<std::size_t>(Mobility::Tracked)].turnRate =
        0; // a tracked chassis that cannot steer
    const WorldConfig cfg{.seed = 11, .data = &t};
    World w(cfg);
    REQUIRE_FALSE(w.configError().empty());
    const std::uint64_t before = w.stateHash();
    const auto submitAll = [&] {
        for (std::uint8_t type = 0; type <= static_cast<std::uint8_t>(CommandType::Breach); ++type)
            for (const Tick at : {Tick(0), Tick(1), Tick(500)}) {
                Command c;
                c.tick = at;
                c.type = static_cast<CommandType>(type);
                c.target = {10, 20};
                c.count = 4;
                c.targetSquad = 0;
                w.submit(c);
                c.unitType = 0; // and a typed spawn (the tank)
                w.submit(c);
            }
    };
    submitAll();
    w.stepN(500);
    submitAll(); // also once it has "run" a while
    w.stepN(500);
    CHECK(w.stateHash() == before);
    CHECK(w.tick() == 0);
    CHECK(w.soldierCount() == 0);
    CHECK(w.squads().empty());
    CHECK(w.replay().commands.empty());
    CHECK(w.events().empty());
    // The same config without the fault does run the same commands (the check above is not vacuous).
    t.chassis[static_cast<std::size_t>(Mobility::Tracked)].turnRate = turnRate;
    World good(cfg);
    good.submit(spawnTyped(0, {0, 0}, 0));
    good.stepN(3);
    CHECK(good.tick() == 3);
    CHECK(good.soldierCount() == 1);
    CHECK(good.stateHash() != before);
}

TEST_CASE("world #96: fromReplay under a refused config returns the inert World instead of looping") {
    World recorded({.seed = 4, .formations = &testFormations()});
    recorded.submit(spawn(0, 0, {0, 0}, 4));
    recorded.stepN(20);
    WorldConfig bad;
    bad.vehicleArriveRadius = 0;
    const World w = World::fromReplay(recorded.replay(), 20, bad);
    CHECK_FALSE(w.configError().empty());
    CHECK(w.tick() == 0);
    CHECK(w.soldierCount() == 0);
}
