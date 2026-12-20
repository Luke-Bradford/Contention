// Offline art study. Uses only existing valley commands and reads hull poses
// from an unmodified simcore. Run from the checkout root with a new output path.
#include "simcore/data.h"
#include "simcore/map.h"
#include "simcore/scenario.h"
#include "simcore/world.h"
#include "tread_field.h"

#include <chrono>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <string_view>
#include <vector>

int main(int argc, char** argv) {
    using namespace simcore;
    using namespace CourtTread;
    const bool fallow = argc > 2 && std::string_view(argv[2]) == "--fallow";
    const int last = fallow ? 3 : 2;
    const bool control = argc == last + 1 && std::string_view(argv[last]) == "--control";
    if ((argc != last && !control) || std::filesystem::exists(argv[1])) return 1;
    const Vec2 start = fallow ? Vec2{350, 762} : Vec2{352, 775};
    const Vec2 end = fallow ? Vec2{376, 780} : Vec2{381, 790};
    auto data = loadDataDirectory("data");
    if (!data.ok()) return 2;
    auto tank = data.tables.unitIndex("adc_mbt");
    auto map = loadMapFile("data/maps/brodek_vale/map.json", data.tables.terrain);
    auto scenario = loadScenarioFile("data/maps/brodek_vale/scenario_valley.json", data.tables);
    if (!tank || !map.ok() || !scenario.ok()) return 3;
    auto& slice = *scenario.scenario;
    auto& field = *map.map;
    World world(WorldConfig{.seed = 1,
                            .data = &data.tables,
                            .grid = &field.grid,
                            .victory = slice.victory ? &*slice.victory : nullptr,
                            .sides = &slice.sides,
                            .buildings = &field.buildings,
                            .props = &field.props,
                            .trees = &field.trees});
    // Keep the Vale terrain, factions and scenario rules. Use just our test
    // commands so the deployed northern force cannot kill the tank on spawn.
    const std::filesystem::path out = argv[1];
    if (!std::filesystem::create_directory(out)) return 4;
    std::ofstream poses(out / "poses.txt");
    poses << std::setprecision(15);
    Trail trail;
    CourtTread::Field<24> cache;
    std::uint32_t squad = 0;
    unsigned long long samples = 0;
    auto sample = [&](double x, double y) {
        ++samples;
        const auto cell = cellOf({Scalar(x), Scalar(y)});
        if (!world.grid()->inBounds(cell.x, cell.y)) return Bed{};
        switch (world.grid()->terrainAt(cell.x, cell.y)) {
        case TerrainClass::Open:
        case TerrainClass::Field:
            return Bed{Ground::turf, .22};
        case TerrainClass::Track:
            return Bed{Ground::soil, .47};
        case TerrainClass::Road:
            return Bed{Ground::paving, .0};
        default:
            return Bed{};
        }
    };
    using Clock = std::chrono::steady_clock;
    double micros = 0;
    for (Tick t = 0; t <= 600; ++t) {
        if (t == 100) {
            squad = static_cast<std::uint32_t>(world.squads().size());
            world.submit(Command{.tick = t,
                                 .type = CommandType::SpawnSquad,
                                 .target = start,
                                 .unitType = *tank,
                                 .heading = {1, 0}});
        }
        if (t == 140)
            world.submit(Command{.tick = t, .type = CommandType::Move, .squad = squad, .target = end});
        world.step();
        if (t < 100) continue;
        if (squad >= world.squads().size() || world.squads()[squad].members.empty()) return 5;
        const auto id = world.squads()[squad].members.front();
        if (!world.soldierIsVehicle(id) || !world.soldierAlive(id) || world.soldierUnitType(id) != *tank) {
            std::cerr << "Unexpected squad " << squad << " tick " << t << " id " << id << " class "
                      << world.soldierUnitType(id) << " wanted " << *tank << " drives "
                      << world.soldierIsVehicle(id) << " alive " << world.soldierAlive(id) << '\n';
            for (auto& e : world.events())
                if (e.target == id) std::cerr << "event " << int(e.type) << " shooter " << e.shooter << "\n";
            return 6;
        }
        const auto xy = world.soldierPosition(id), h = world.soldierHeading(id);
        Pose p{xy.x, xy.y, std::atan2(double(h.y), double(h.x))};
        const auto begin = Clock::now();
        if (!control) trail.advance(t, p, true, sample, cache);
        micros += std::chrono::duration<double, std::micro>(Clock::now() - begin).count();
        poses << t << ' ' << p.x << ' ' << p.y << ' ' << p.yaw << ' ' << cache.count() << '\n';
        if (t % 50 == 0)
            std::cout << t << " at " << p.x << ',' << p.y << " yaw " << p.yaw << " pages " << cache.count()
                      << '\n';
    }
    poses.close();
    std::cout << "hash " << std::hex << world.stateHash() << std::dec << ", " << samples << " samples, "
              << micros << " us\n";
    if (control) return (poses && !samples && !cache.count()) ? 0 : 7;
    constexpr int side = 64 * density;
    std::vector<std::uint8_t> rgba(side * side * 4);
    if (!cache.pack(336 * density, 752 * density, side, rgba)) return 8;
    std::ofstream mask(out / "mask.rgba", std::ios::binary);
    mask.write(reinterpret_cast<const char*>(rgba.data()), std::streamsize(rgba.size()));
    mask.close();
    return (poses && mask && cache.count()) ? 0 : 7;
}
