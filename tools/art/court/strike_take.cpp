// Replay the orders of the first west-lane pass in run_tread_shots.ps1.
// PlateHit and camera commands do not reach World. Do not reproduce them.
#include "simcore/data.h"
#include "simcore/map.h"
#include "simcore/scenario.h"
#include "simcore/world.h"

#include "ride_contact.h"
#include "tread_field.h"

#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <locale>
#include <vector>

int main(int argc, char** argv) {
    if (argc != 2 || std::filesystem::exists(argv[1])) return 1;
    using namespace simcore;
    auto data = loadDataDirectory("data");
    if (!data.ok()) return 1;
    auto& db = data.tables;
    auto map = loadMapFile("data/maps/brodek_vale/map.json", db.terrain);
    auto scenario = loadScenarioFile("data/maps/brodek_vale/scenario_valley.json", db);
    auto adc = db.unitIndex("adc_mbt");
    if (!adc || !map.ok() || !scenario.ok()) return 2;
    auto& valley = *scenario.scenario;
    auto& field = *map.map;
    World w(WorldConfig{.seed = 1,
                        .data = &db,
                        .grid = &field.grid,
                        .victory = valley.victory ? &*valley.victory : nullptr,
                        .weather = valley.weather ? &*valley.weather : nullptr,
                        .sides = &valley.sides,
                        .buildings = &field.buildings,
                        .props = &field.props,
                        .trees = &field.trees});
    submitScenario(w, valley);
    std::cout.imbue(std::locale::classic());
    std::cout << std::setprecision(12);
    // The staged pre-traffic terrain, with the farm lane already cut into it.
    // Sample the SW-NE triangles under each shoe, including the bank crossing.
    constexpr int extent = 64 * 8 + 1;
    std::vector<double> surface(extent * extent);
    std::cin.imbue(std::locale::classic());
    for (auto& z : surface)
        if (!(std::cin >> z) || !(std::abs(z) < 1.e4)) return 5;
    std::cin >> std::ws;
    if (!std::cin.eof()) return 5;
    auto height = [&](double x, double y) {
        const double i = (x - 336) * 8, j = (y - 752) * 8;
        if (!(i >= 0 && i < extent - 1 && j >= 0 && j < extent - 1))
            return std::numeric_limits<double>::quiet_NaN();
        const double u = i - int(i), v = j - int(j);
        const int k = int(i) + int(j) * extent;
        return surface[k] * (1 - std::max(u, v)) + surface[k + extent + 1] * std::min(u, v)
               + surface[k + (u > v ? 1 : extent)] * std::abs(u - v);
    };
    constexpr int side = 64 * CourtTread::density;
    std::vector<std::uint8_t> coverage(side * side);
    CourtRide::Travel travel;
    CourtTread::Pose last{};
    CourtTread::Field<24> tracks;
    CourtTread::Trail trail;
    auto sample = [&](double x, double y) {
        using namespace CourtTread;
        const auto cell = cellOf({Scalar(x), Scalar(y)});
        const auto* grid = w.grid();
        if (!grid->inBounds(cell.x, cell.y) || featureOfCell(grid, cell) != Feature::None) return Bed{};
        // This west-lane pass crosses fallow and turf. No ploughed parcels.
        switch (grid->terrainAt(cell.x, cell.y)) {
        case TerrainClass::Field:
        case TerrainClass::Open: return Bed{Ground::turf, .22};
        case TerrainClass::Forest:
        case TerrainClass::Track: return Bed{Ground::soil, .47};
        case TerrainClass::Urban:
        case TerrainClass::Road: return Bed{Ground::paving, 0.};
        default: return Bed{};
        }
    };
    constexpr unsigned tank = 120;
    for (Tick i = 0; i <= 1320; ++i) {
        if (w.tick() != i) return 3;
        if (i == 600) w.submit({.tick = i, .type = CommandType::SpawnSquad, .target = {352, 775}, .unitType = *adc});
        if (i == 642) w.submit({.tick = i, .type = CommandType::Face, .squad = 28, .target = {352, 725}});
        if (i == 742 || i == 882) w.submit({.tick = i, .type = CommandType::Move, .squad = 28, .target = {381, 790}});
        if (i == 842) w.submit({.tick = i, .type = CommandType::Stop, .squad = 28});
        if (i == 1200) std::cout << "hash " << i << ' ' << std::hex << w.stateHash() << std::dec << '\n';
        w.step();
        if (i < 600) continue;
        if (w.soldierCount() <= tank || w.soldierUnitType(tank) != *adc) return 4;
        auto xy = w.soldierPosition(tank), h = w.soldierHeading(tank);
        if (i <= 1200) {
            const CourtTread::Pose p{xy.x, xy.y, std::atan2(double(h.y), double(h.x))};
            trail.advance(i, p, w.soldierAlive(tank), sample, tracks);
            if (i == 600 || last.x != p.x || last.y != p.y || last.yaw != p.yaw) {
                if (i != 600) travel.step(last, p);
                CourtRide::Rig rig;
                if (!CourtRide::solve(p, travel, height, rig)) return 7;
                CourtRide::contacts(p, rig, height, [&](int u, int v, std::uint8_t pressure) {
                    const int x = u - 336 * CourtTread::density, y = v - 752 * CourtTread::density;
                    if (x >= 0 && x < side && y >= 0 && y < side) {
                        auto& pixel = coverage[x + side * y];
                        pixel = std::max(pixel, pressure);
                    }
                });
                last = p;
            }
        }
        auto gun = w.soldierGunYaw(tank);
        auto yaw = [](Vec2 v) { return -std::atan2(double(v.y), double(v.x)) * 57.29577951308232; };
        std::cout << "pose " << i << ' ' << xy.x << ' ' << xy.y << ' ' << yaw(h) << ' '
                  << (gun ? yaw(*gun) : 0.) << ' ' << w.soldierAlive(tank) << ' ' << w.soldierDisarmed(tank) << '\n';
        for (const auto& e : w.events()) {
            if (e.target != tank) continue;
            if (e.type == CombatEventType::Shot) {
                for (const auto& m : w.missiles()) {
                    if (m.shooter != e.shooter || m.target != tank || m.weapon != e.weapon) continue;
                    std::cout << "launch " << i << ' ' << m.shooter << ' ' << m.weapon << ' ' << m.launch.x
                              << ' ' << m.launch.y << ' ' << m.impactTick << '\n';
                }
            }
            if (e.type == CombatEventType::VehicleDamaged) std::cout << "damage " << i << ' ' << int(e.outcome) << '\n';
            if (e.type == CombatEventType::Penetration || e.type == CombatEventType::Bounce)
                std::cout << (e.type == CombatEventType::Penetration ? "pierce " : "bounce ") << i << ' '
                          << e.shooter << ' ' << e.weapon << ' ' << e.contact.hit << ' ' << int(e.contact.facing)
                          << ' ' << int(e.contact.side) << '\n';
        }
    }
    std::vector<std::uint8_t> rgba(side * side * 4);
    if (!tracks.count() || !tracks.pack(336 * CourtTread::density, 752 * CourtTread::density, side, rgba)) return 5;
    for (int k = 0; k < side * side; ++k) {
        auto scale = [&](int value) { return (value * coverage[k] + 127) / 255; };
        rgba[4*k] = std::uint8_t(255 - scale(255 - rgba[4*k]));
        rgba[4*k+1] = std::uint8_t(scale(rgba[4*k+1]));
        rgba[4*k+2] = std::uint8_t(scale(rgba[4*k+2]));
    }
    std::ofstream mask(argv[1], std::ios::binary);
    mask.write(reinterpret_cast<const char*>(rgba.data()), std::streamsize(rgba.size()));
    mask.close();
    return mask && std::cout.flush() ? 0 : 6;
}
