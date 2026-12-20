// Art-only observer of ordinary sim combat. The two tanks are a test deployment,
// with no forced shots, hit locations, target overrides or requested outcomes.
#include "gun_mount.h"
#include "simcore/data.h"
#include "simcore/map.h"
#include "simcore/scenario.h"
#include "simcore/world.h"

#include <array>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <locale>
#include <optional>

int main() {
    using namespace simcore;
    std::cin.imbue(std::locale::classic());
    std::array<CourtGun::Axis, 2> bores{};
    for (auto& b : bores)
        if (!(std::cin >> b.x >> b.y >> b.z)) return 1;
    auto data = loadDataDirectory("data");
    if (!data.ok()) return 1;
    auto& db = data.tables;
    auto map = loadMapFile("data/maps/brodek_vale/map.json", db.terrain);
    auto scenario = loadScenarioFile("data/maps/brodek_vale/scenario_valley.json", db);
    auto adc = db.unitIndex("adc_mbt"), edp = db.unitIndex("edp_mbt");
    if (!adc || !edp || !map.ok() || !scenario.ok()) return 2;
    auto& valley = *scenario.scenario;
    auto& field = *map.map;
    std::cout.imbue(std::locale::classic());
    std::cout << std::setprecision(12);
    // Adjacent seeds with different surviving outcomes. Keep receiving
    // actual contacts, trigger pulls and target headings, never a film cue.
    for (const unsigned seed : std::array{4u, 5u}) {
        World w(WorldConfig{.seed = seed,
                            .data = &db,
                            .grid = &field.grid,
                            .victory = valley.victory ? &*valley.victory : nullptr,
                            .sides = &valley.sides,
                            .buildings = &field.buildings,
                            .props = &field.props,
                            .trees = &field.trees});
        w.submit({.tick = 0, .type = CommandType::SpawnSquad, .target = {370, 789},
                  .unitType = *adc, .heading = {0, 1}});
        w.submit({.tick = 0, .player = 1, .type = CommandType::SpawnSquad, .target = {428, 789},
                  .unitType = *edp, .heading = {-1, 0}});
        std::optional<Tick> lost, fired;
        for (int step = 0; step < 600; ++step) {
            w.step();
            if (w.soldierCount() < 2 || w.soldierUnitType(0) != *adc || w.soldierUnitType(1) != *edp) return 3;
            if (!w.soldierAlive(0)) {
                std::cerr << "seed " << seed << " subject died at tick " << w.tick() << '\n';
                break;
            }
            bool shot = false;
            for (const auto& e : w.events()) {
                if (e.type == CombatEventType::Shot && e.shooter == 0 && e.target == 1) shot = true;
            }
            if (shot) fired = w.tick();
            const double sinceShot = fired ? double(w.tick() - *fired) / 20 : -1.;
            const auto gun = w.soldierGunYaw(0);
            if (!gun) return 4;
            const auto p = w.soldierPosition(0), h = w.soldierHeading(0);
            // Re-read this tick. A mobility hit changes which mesh carries the gun.
            const bool stopped = w.soldierImmobilised(0);
            const bool disarmed = w.soldierDisarmed(0);
            if (disarmed && !lost) lost = w.tick();
            const double age = lost ? double(w.tick() - *lost) / 20 : 0.;
            const auto yaw = [](Vec2 v) { return -std::atan2(double(v.y), double(v.x)) * 57.29577951308232; };
            // Hold requested elevation at zero to isolate the baked yaw and droop.
            CourtGun::Pose mount{};
            if (!CourtGun::solve(bores[stopped], 0., disarmed, age, mount)) return 5;
            std::cout << seed << ' ' << w.tick() << ' ' << p.x << ' ' << p.y << ' ' << yaw(h) << ' '
                      << yaw(*gun) << ' ' << stopped << ' ' << disarmed << ' ' << age << ' ' << shot
                      << ' ' << w.soldierAlive(1) << ' ' << mount.yaw << ' ' << mount.pitch << ' ' << mount.jam
                      << ' ' << mount.local.x << ' ' << mount.local.y << ' ' << mount.local.z << ' '
                      << CourtGun::stroke(sinceShot, mount.jam) << '\n';
            if (sinceShot >= .8) break;
        }
    }
    return std::cout.flush() ? 0 : 6;
}
