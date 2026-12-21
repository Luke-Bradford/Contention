// Weather (#938, S-WX1; docs/design/weather.md 3): the schedule's values at a tick, the config hash, the
// one-preset schedule of simcli --weather, and the World's read API and LOS term. Smoke life (4.3) is in
// smoke.cpp, where clouds are made; the scenario block is loaded in map.cpp.

#include "simcore/weather.h"

#include <cmath>

#include "simcore/data.h"
#include "simcore/grid.h"
#include "simcore/hash.h"
#include "simcore/los.h"
#include "simcore/world.h"

namespace simcore {

namespace {

WeatherValues valuesOf(const WeatherPreset& p) {
    // 3.2: k = 1 / sight_m, 0 without sight_m (sightM 0 means absent; the loader keeps it in [50, 20000]).
    return {
        .k = p.sightM > 0 ? Scalar(1) / p.sightM : Scalar(0), .ms = p.smokeLifeMult, .md = p.dustLifeMult};
}

void addValues(StateHasher& h, const WeatherValues& v) {
    h.add(v.k);
    h.add(v.ms);
    h.add(v.md);
}

} // namespace

std::uint64_t WeatherConfig::contentHash() const {
    StateHasher h;
    addValues(h, startValues);
    // Every change adds the same five fixed-size fields, so the byte stream's length already gives the count.
    for (const WeatherChange& c : changes) {
        h.add(c.at);
        h.add(c.over);
        addValues(h, c.values);
    }
    return h.value();
}

WeatherValues weatherAt(const WeatherConfig& config, Tick t) {
    WeatherValues x = config.startValues;
    for (const WeatherChange& c : config.changes) {
        // Done from T + D on (a change with D = 0 is done at T). 64-bit: T + D cannot wrap.
        if (std::uint64_t(t) >= std::uint64_t(c.at) + c.over) {
            x = c.values;
        } else if (t >= c.at) {
            // Under way (D > 0 here): x is the value before change i (the one before it is done, 2.3).
            const Scalar f = Scalar(t - c.at);
            const Scalar d = Scalar(c.over);
            x = {.k = x.k + (c.values.k - x.k) * f / d,
                 .ms = x.ms + (c.values.ms - x.ms) * f / d,
                 .md = x.md + (c.values.md - x.md) * f / d};
            break;
        } else {
            break;
        }
    }
    return x;
}

const WeatherChange* nextWeatherChange(const WeatherConfig& config, Tick t) {
    for (const WeatherChange& c : config.changes)
        if (c.at > t) return &c;
    return nullptr;
}

std::string_view weatherPresetAt(const WeatherConfig& config, Tick t) {
    std::string_view name = config.start;
    for (const WeatherChange& c : config.changes) {
        if (c.at > t) break;
        name = c.to;
    }
    return name;
}

std::optional<WeatherConfig> weatherFromPreset(const WeatherRules& rules, std::string_view name) {
    const WeatherPreset* p = rules.preset(name);
    if (!p) return std::nullopt;
    WeatherConfig c;
    c.start = p->name;
    c.startValues = valuesOf(*p);
    return c;
}

WeatherValues weatherPresetValues(const WeatherPreset& preset) {
    return valuesOf(preset);
}

// ---- World ---------------------------------------------------------------------------------------------

WeatherNow World::weather() const {
    WeatherNow out;
    if (!config_.weather) return out;
    const WeatherConfig& c = *config_.weather;
    const WeatherValues v = weatherAt(c, tick_);
    out.present = true;
    out.k = v.k;
    out.ms = v.ms;
    out.md = v.md;
    if (v.k > 0) out.sightM = Scalar(1) / v.k;
    out.preset = weatherPresetAt(c, tick_);
    if (const WeatherChange* n = nextWeatherChange(c, tick_))
        out.next = WeatherNext{.to = n->to, .at = n->at, .over = n->over};
    return out;
}

Scalar World::weatherSmokeMult() const {
    return config_.weather ? weatherAt(*config_.weather, tick_).ms : Scalar(1);
}

Scalar World::weatherDustMult() const { // 5.1 (#939)
    return config_.weather ? weatherAt(*config_.weather, tick_).md : Scalar(1);
}

// 4.1: the built opacity (terrain, features, smoke), then k(t) x L, L the distance between the two cell
// centres exactly as losOpacity() computes it. Nothing is added for A = B or k = 0, so a world without
// weather (or under a preset without sight_m) gets the built bits. Works with or without a grid.
// 5.2-5.3 (#939): gameplay's line of sight reads seen(c) = max(smoke(c), dust(c)); the observed check reads
// smoke(c) only (smokeSightOpacity). Without the blast_dust block there is no seen layer and both read
// smoke(c).
// height-sight.md 2.3 (#1323): with `heights`, a relief-blocked ray is exactly 1 before the weather term, so
// it reads 1 + k x L: still blocked.
Scalar World::sightOpacity(CellXY a, CellXY b, bool elevated, LosHeights heights) const {
    return sightOpacityOver(seenLayer_.empty() ? smokeLayer_ : seenLayer_, a, b, elevated, {}, heights);
}

Scalar World::smokeSightOpacity(CellXY a, CellXY b, bool elevated, LosExempt exempt,
                                LosHeights heights) const {
    return sightOpacityOver(smokeLayer_, a, b, elevated, exempt, heights);
}

Scalar World::sightOpacityOver(std::span<const Scalar> layer, CellXY a, CellXY b, bool elevated,
                               LosExempt exempt, LosHeights heights) const {
    const Scalar built = losOpacity(config_.grid, *rules_, a, b, layer, elevated, exempt, heights);
    if (!config_.weather || a == b) return built;
    const Scalar k = weatherAt(*config_.weather, tick_).k;
    if (k == 0) return built;
    const std::int64_t dx = std::int64_t(b.x) - a.x, dy = std::int64_t(b.y) - a.y;
    const Scalar distance = kCellSizeM * std::sqrt(static_cast<Scalar>(dx * dx + dy * dy));
    return built + k * distance;
}

} // namespace simcore
