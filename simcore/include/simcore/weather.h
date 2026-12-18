#pragma once
// Weather (#938, S-WX1; docs/design/weather.md 2.1, 2.3, 3, 4). A scenario's optional `weather` block (map.h
// loads it against combat_rules.json -> weather.presets; simcli --weather builds one from a preset name;
// tests build one directly) becomes a WeatherConfig. The World reads it through WorldConfig::weather: the
// weather's opacity per metre k(t) joins every sight check (World::sightOpacity), and smoke clouds made at
// tick t live ms(t) times as long. k, ms and md are a pure function of the schedule and the tick: derived,
// not stored, not hashed. The config itself is hashed once at construction, only when present.

#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "simcore/types.h"

namespace simcore {

struct WeatherRules; // data.h: combat_rules.json -> weather

// The three numbers of a preset (weather.md 3.2): k = 1 / sight_m (0 for a preset without sight_m),
// ms = smoke_life_mult, md = dust_life_mult.
struct WeatherValues {
    Scalar k = 0;
    Scalar ms = 1;
    Scalar md = 1;

    friend bool operator==(const WeatherValues&, const WeatherValues&) = default;
};

// One timed change (weather.md 2.3, 3.1): under way for at <= t < at + over, done from at + over on.
struct WeatherChange {
    Tick at = 0;            // T_i = round(at_s x 20)
    Tick over = 0;          // D_i = round(over_s x 20); 0 = at once
    std::string to;         // the preset it changes to (read API only; not hashed)
    WeatherValues values{}; // that preset's numbers
};

// A schedule. Built by the scenario loader (checked there: the presets exist, at most kMaxWeatherChanges
// changes, each starts after the one before has finished, in seconds and in ticks) or by
// weatherFromPreset(). worldConfigError() refuses a config whose numbers are not finite, k < 0 or a
// multiplier <= 0, with too many changes, or with a change starting before the one before has finished
// (at[i-1] + over[i-1] > at[i]).
struct WeatherConfig {
    std::string start; // the preset at tick 0 (read API only; not hashed)
    WeatherValues startValues{};
    std::vector<WeatherChange> changes; // in time order

    // Everything a rule reads: the start's numbers and each change's tick, duration and numbers; not the
    // preset names. The World hashes it once at construction (like VictoryConfig).
    std::uint64_t contentHash() const;
};

inline constexpr std::size_t kMaxWeatherChanges = 16; // weather.md 2.3

// k, ms and md at tick t (weather.md 3.2): the start's numbers, then each change in order: done -> its
// numbers; under way -> x + (x(to) - x) x (t - T_i) / D_i, and stop; not started -> stop.
WeatherValues weatherAt(const WeatherConfig& config, Tick t);

// The next change: the first one with T_i > t (one that has started is not "next"); null when none.
const WeatherChange* nextWeatherChange(const WeatherConfig& config, Tick t);

// The preset now (weather.md 3.3): the `to` of the last change started (T_i <= t), else the start.
std::string_view weatherPresetAt(const WeatherConfig& config, Tick t);

// The schedule {"start": name} (simcli --weather, weather.md 3.3). nullopt when `name` is not a preset.
std::optional<WeatherConfig> weatherFromPreset(const WeatherRules& rules, std::string_view name);

// A preset's three numbers (3.2): k = 1 / sight_m, or 0 when it has no sight_m.
struct WeatherPreset; // data.h
WeatherValues weatherPresetValues(const WeatherPreset& preset);

// The read API (World::weather(), weather.md 3.3), for the HUD. Without a schedule: present false, k 0, both
// multipliers 1, no sight, no preset, no next change.
struct WeatherNext {
    std::string_view to;
    Tick at = 0;
    Tick over = 0;
};
struct WeatherNow {
    bool present = false;
    Scalar k = 0;
    Scalar ms = 1;
    Scalar md = 1;
    std::optional<Scalar> sightM; // 1 / k; none when k == 0
    std::string_view preset;      // views WorldConfig::weather's strings
    std::optional<WeatherNext> next;
};

} // namespace simcore
