#include "orders_file.h"

#include <algorithm>
#include <charconv>
#include <cstdio>
#include <iterator>
#include <string>
#include <system_error>
#include <utility>

#include "simcore/json.h"
#include "simcore/victory.h"
#include "simcore/world.h"

namespace simcli {

using namespace simcore;

namespace {

struct NameRow {
    const char* name;
    OrderName order;
};
constexpr NameRow kNames[] = {
    {"move", OrderName::Move},
    {"stop", OrderName::Stop},
    {"face", OrderName::Face},
    {"fall_back", OrderName::FallBack},
    {"fire_at_will", OrderName::FireAtWill},
    {"return_fire", OrderName::ReturnFire},
    {"hold_fire", OrderName::HoldFire},
    {"smoke", OrderName::Smoke},
    {"screen", OrderName::Screen},
    {"carry", OrderName::Carry},
    {"mount", OrderName::Mount},
    {"dismount", OrderName::Dismount},
    {"engage", OrderName::Engage},
    {"garrison", OrderName::Garrison},
    {"breach", OrderName::Breach},
    {"fire_mission", OrderName::FireMission},
};

// The argument keys each order takes besides tick, squad and order.
std::vector<std::string_view> argKeys(OrderName o) {
    switch (o) {
    case OrderName::Move:
        return {"to", "route", "pace"};
    case OrderName::Face:
    case OrderName::Smoke:
        return {"at"};
    case OrderName::Garrison:
    case OrderName::Breach:
        return {"at", "pace"};
    case OrderName::FireMission:
        return {"at", "shell"};
    case OrderName::Screen:
    case OrderName::Carry:
        return {"on"};
    case OrderName::Mount:
        return {"carrier", "pace"};
    case OrderName::Engage:
        return {"target"};
    default:
        return {};
    }
}

// Orders that replace a squad's movement, so they end its route (see the header).
bool endsRoute(OrderName o) {
    switch (o) {
    case OrderName::Move:
    case OrderName::Stop:
    case OrderName::Face:
    case OrderName::FallBack:
    case OrderName::Mount:
    case OrderName::Dismount:
    case OrderName::Garrison:
    case OrderName::Breach:
        return true;
    default:
        return false;
    }
}

class Reader {
  public:
    Reader(const OrdersScope& scope, std::string& error) : scope_(scope), error_(error) {}

    bool fail(const std::string& at, const std::string& what) {
        error_ = at + ": " + what;
        return false;
    }

    // A whole number written as an integer literal, in [lo, hi].
    std::optional<std::int64_t> integer(const JsonValue& v, const std::string& at, std::int64_t lo,
                                        std::int64_t hi, const std::string& range) {
        std::int64_t out = 0;
        if (v.kind != JsonValue::Kind::Number) {
            fail(at, "must be a whole number");
            return std::nullopt;
        }
        const auto [p, ec] = std::from_chars(v.text.data(), v.text.data() + v.text.size(), out);
        if (ec != std::errc{} || p != v.text.data() + v.text.size()) {
            fail(at, "must be a whole number");
            return std::nullopt;
        }
        if (out < lo || out > hi) {
            fail(at, range);
            return std::nullopt;
        }
        return out;
    }

    // [x, y] in whole metres on the map: 0 <= x, y < mapSizeM.
    std::optional<Vec2> point(const JsonValue& v, const std::string& at) {
        if (v.kind != JsonValue::Kind::Array || v.items.size() != 2) {
            fail(at, "must be an [x, y] point in whole metres");
            return std::nullopt;
        }
        std::int64_t xy[2] = {0, 0};
        for (std::size_t k = 0; k < 2; ++k) {
            const JsonValue& c = v.items[k];
            bool ok = c.kind == JsonValue::Kind::Number;
            if (ok) {
                const auto [p, ec] = std::from_chars(c.text.data(), c.text.data() + c.text.size(), xy[k]);
                ok = ec == std::errc{} && p == c.text.data() + c.text.size();
            }
            if (!ok) {
                fail(at, "must be an [x, y] point in whole metres");
                return std::nullopt;
            }
        }
        const std::int64_t edge = scope_.mapSizeM;
        if (xy[0] < 0 || xy[1] < 0 || xy[0] >= edge || xy[1] >= edge) {
            fail(at, "[" + std::to_string(xy[0]) + ", " + std::to_string(xy[1]) + "] is off the map (0 to " +
                         std::to_string(edge - 1) + " m)");
            return std::nullopt;
        }
        return Vec2{Scalar(xy[0]), Scalar(xy[1])};
    }

    // A squad index: one of the scenario's forces.
    std::optional<std::uint32_t> squad(const JsonValue& v, const std::string& at) {
        const std::size_t n = scope_.forcePlayers.size();
        const auto s = integer(v, at, 0, std::int64_t(n) - 1,
                               "no force " + v.text + " in the scenario (it has " + std::to_string(n) + ")");
        if (!s) return std::nullopt;
        return std::uint32_t(*s);
    }

    std::optional<OrderEntry> entry(const JsonValue& e, const std::string& at) {
        if (e.kind != JsonValue::Kind::Object) {
            fail(at, "must be an object {\"tick\": T, \"squad\": S, \"order\": NAME, ...}");
            return std::nullopt;
        }
        for (const char* key : {"tick", "squad", "order"})
            if (!e.find(key)) {
                fail(at, std::string("needs \"") + key + "\"");
                return std::nullopt;
            }
        OrderEntry out;
        const JsonValue& name = *e.find("order");
        const NameRow* row = nullptr;
        if (name.kind == JsonValue::Kind::String)
            for (const NameRow& r : kNames)
                if (name.text == r.name) row = &r;
        if (!row) {
            fail(at + ".order",
                 "unknown order " + (name.kind == JsonValue::Kind::String ? "'" + name.text + "'"
                                                                          : std::string("(not a string)")));
            return std::nullopt;
        }
        out.order = row->order;
        const std::vector<std::string_view> args = argKeys(out.order);
        for (const auto& [key, value] : e.members) {
            (void)value;
            if (key == "tick" || key == "squad" || key == "order") continue;
            if (std::find(args.begin(), args.end(), key) == args.end()) {
                fail(at, "unknown key '" + key + "' for " + row->name);
                return std::nullopt;
            }
        }
        const Tick last = scope_.ticks == 0 ? 0 : scope_.ticks - 1;
        const auto tick =
            integer(*e.find("tick"), at + ".tick", 0, scope_.ticks == 0 ? -1 : std::int64_t(last),
                    "tick " + e.find("tick")->text + " is outside the run (0 to " + std::to_string(last) +
                        ", --ticks " + std::to_string(scope_.ticks) + ")");
        if (!tick) return std::nullopt;
        out.tick = Tick(*tick);
        const auto s = squad(*e.find("squad"), at + ".squad");
        if (!s) return std::nullopt;
        out.squad = *s;
        const PlayerId owner = scope_.forcePlayers[out.squad];

        if (const JsonValue* p = e.find("pace")) {
            if (p->kind == JsonValue::Kind::String && p->text == "normal")
                out.pace = MovePace::Normal;
            else if (p->kind == JsonValue::Kind::String && p->text == "fast")
                out.pace = MovePace::Fast;
            else if (p->kind == JsonValue::Kind::String && p->text == "careful")
                out.pace = MovePace::Careful;
            else {
                fail(at + ".pace", "must be \"normal\", \"fast\" or \"careful\"");
                return std::nullopt;
            }
        }
        switch (out.order) {
        case OrderName::Move: {
            const JsonValue* to = e.find("to");
            const JsonValue* route = e.find("route");
            if (!to == !route) {
                fail(at, "move needs one of \"to\" or \"route\"");
                return std::nullopt;
            }
            if (to) {
                const auto p = point(*to, at + ".to");
                if (!p) return std::nullopt;
                out.points.push_back(*p);
            } else {
                if (route->kind != JsonValue::Kind::Array || route->items.empty()) {
                    fail(at + ".route", "must be a list of one or more [x, y] points");
                    return std::nullopt;
                }
                for (std::size_t k = 0; k < route->items.size(); ++k) {
                    const auto p = point(route->items[k], at + ".route[" + std::to_string(k) + "]");
                    if (!p) return std::nullopt;
                    out.points.push_back(*p);
                }
            }
            break;
        }
        case OrderName::Face:
        case OrderName::Smoke:
        case OrderName::Garrison:
        case OrderName::Breach:
        case OrderName::FireMission: {
            const JsonValue* a = e.find("at");
            if (!a) {
                fail(at, std::string("needs \"at\" for ") + row->name);
                return std::nullopt;
            }
            const auto p = point(*a, at + ".at");
            if (!p) return std::nullopt;
            out.points.push_back(*p);
            if (const JsonValue* sh = e.find("shell")) {
                if (sh->kind == JsonValue::Kind::String && sh->text == "he")
                    out.shell = Shell::HE;
                else if (sh->kind == JsonValue::Kind::String && sh->text == "smoke")
                    out.shell = Shell::Smoke;
                else {
                    fail(at + ".shell", "must be \"he\" or \"smoke\"");
                    return std::nullopt;
                }
            }
            break;
        }
        case OrderName::Screen:
        case OrderName::Carry: {
            const JsonValue* on = e.find("on");
            if (!on || on->kind != JsonValue::Kind::Bool) {
                fail(at + ".on", std::string("needs true or false for ") + row->name);
                return std::nullopt;
            }
            out.on = on->boolean;
            break;
        }
        case OrderName::Mount: {
            const JsonValue* c = e.find("carrier");
            if (!c) {
                fail(at, "needs \"carrier\" for mount");
                return std::nullopt;
            }
            const auto k = squad(*c, at + ".carrier");
            if (!k) return std::nullopt;
            if (*k == out.squad || scope_.forcePlayers[*k] != owner) {
                fail(at + ".carrier", "force " + std::to_string(*k) + " is not another squad of player " +
                                          std::to_string(unsigned(owner)));
                return std::nullopt;
            }
            out.other = *k;
            break;
        }
        case OrderName::Engage: {
            const JsonValue* t = e.find("target");
            if (!t) {
                fail(at, "needs \"target\" for engage");
                return std::nullopt;
            }
            const auto k = squad(*t, at + ".target");
            if (!k) return std::nullopt;
            if (scope_.forcePlayers[*k] == owner) {
                fail(at + ".target", "force " + std::to_string(*k) + " is not an enemy of player " +
                                         std::to_string(unsigned(owner)));
                return std::nullopt;
            }
            out.other = *k;
            break;
        }
        default:
            break;
        }
        return out;
    }

  private:
    const OrdersScope& scope_;
    std::string& error_;
};

} // namespace

std::optional<std::vector<OrderEntry>> parseOrders(std::string_view text, const OrdersScope& scope,
                                                   std::string& error) {
    std::string jsonError;
    const auto doc = parseJson(text, jsonError);
    if (!doc) {
        error = jsonError;
        return std::nullopt;
    }
    const JsonValue* list = &*doc;
    if (doc->kind == JsonValue::Kind::Object) {
        for (const auto& [key, value] : doc->members) {
            if (key == "orders") continue;
            if ((key == "doc" || key == "expect") && value.kind == JsonValue::Kind::String) continue;
            error = key == "doc" || key == "expect" ? key + ": must be a string"
                                                    : "unknown key '" + key + "' (doc, expect, orders)";
            return std::nullopt;
        }
        list = doc->find("orders");
        if (!list) {
            error = "needs \"orders\": a list of entries";
            return std::nullopt;
        }
    }
    if (list->kind != JsonValue::Kind::Array) {
        error = "orders: must be a list of entries";
        return std::nullopt;
    }
    Reader reader(scope, error);
    std::vector<OrderEntry> out;
    for (std::size_t i = 0; i < list->items.size(); ++i) {
        auto e = reader.entry(list->items[i], "orders[" + std::to_string(i) + "]");
        if (!e) return std::nullopt;
        out.push_back(std::move(*e));
    }
    std::stable_sort(out.begin(), out.end(),
                     [](const OrderEntry& a, const OrderEntry& b) { return a.tick < b.tick; });
    return out;
}

OrderPlayer::OrderPlayer(std::vector<OrderEntry> entries, std::vector<PlayerId> forcePlayers)
    : entries_(std::move(entries)), players_(std::move(forcePlayers)), routes_(players_.size()) {}

void OrderPlayer::submit(World& w, Command c) {
    c.tick = w.tick();
    w.submit(c);
    issued_.push_back(c);
}

void OrderPlayer::beforeStep(World& w) {
    const Tick now = w.tick();
    // The file's entries for this tick, in file order.
    for (; next_ < entries_.size() && entries_[next_].tick <= now; ++next_) {
        const OrderEntry& e = entries_[next_];
        if (e.squad >= players_.size()) continue; // parseOrders checked it against the same forces
        Command c{.player = players_[e.squad], .squad = e.squad};
        const Vec2 at = e.points.empty() ? Vec2{} : e.points.front();
        if (endsRoute(e.order)) routes_[e.squad].left.clear();
        switch (e.order) {
        case OrderName::Move:
            c.type = CommandType::Move;
            c.target = at;
            c.pace = e.pace;
            routes_[e.squad] = {
                .left = {e.points.begin() + 1, e.points.end()}, .pace = e.pace, .lastLeg = now};
            break;
        case OrderName::Stop:
            c.type = CommandType::Stop;
            break;
        case OrderName::Face:
            c.type = CommandType::Face;
            c.target = at;
            break;
        case OrderName::FallBack:
            c.type = CommandType::FallBack;
            break;
        case OrderName::FireAtWill:
        case OrderName::ReturnFire:
        case OrderName::HoldFire:
            c.type = CommandType::SetFireMode;
            c.fireMode = e.order == OrderName::FireAtWill   ? FireMode::FireAtWill
                         : e.order == OrderName::ReturnFire ? FireMode::ReturnFire
                                                            : FireMode::HoldFire;
            break;
        case OrderName::Smoke:
            c.type = CommandType::Smoke;
            c.target = at;
            break;
        case OrderName::Screen:
            c.type = CommandType::SetScreen;
            c.on = e.on;
            break;
        case OrderName::Carry:
            c.type = CommandType::SetCarry;
            c.on = e.on;
            break;
        case OrderName::Mount:
            c.type = CommandType::Mount;
            c.targetSquad = e.other;
            c.pace = e.pace;
            break;
        case OrderName::Dismount:
            c.type = CommandType::Dismount;
            break;
        case OrderName::Engage:
            c.type = CommandType::Engage;
            c.targetSquad = e.other;
            break;
        case OrderName::Garrison:
            c.type = CommandType::Garrison;
            c.target = at;
            c.pace = e.pace;
            break;
        case OrderName::Breach:
            c.type = CommandType::Breach;
            c.target = at;
            c.pace = e.pace;
            break;
        case OrderName::FireMission:
            c.type = CommandType::FireMission;
            c.target = at;
            c.shell = e.shell;
            break;
        }
        submit(w, c);
    }
    // Routes: the next leg once the squad has stopped moving (squad index order).
    for (std::uint32_t s = 0; s < routes_.size() && s < w.squads().size(); ++s) {
        Route& r = routes_[s];
        if (r.left.empty() || now <= r.lastLeg || w.squads()[s].moving) continue;
        submit(w, {.player = players_[s],
                   .type = CommandType::Move,
                   .squad = s,
                   .target = r.left.front(),
                   .pace = r.pace});
        r.left.erase(r.left.begin());
        r.lastLeg = now;
    }
}

const char* commandName(CommandType t) {
    static constexpr const char* kNames[] = {"spawn_squad", "move",       "stop",      "set_fire_mode",
                                             "engage",      "face",       "fall_back", "fire_mission",
                                             "smoke",       "garrison",   "mount",     "dismount",
                                             "breach",      "set_screen", "ram",       "set_carry"};
    const auto k = std::size_t(t);
    return k < std::size(kNames) ? kNames[k] : "?";
}

std::string crossingLine(const World& w, const CrossingConfig& crossing) {
    static constexpr const char* kState[] = {"running", "won", "draw"};
    static constexpr const char* kReason[] = {"none",    "annihilation", "tickets",     "time",
                                              "crossed", "vehicle_lost", "wounded_lost"};
    const MatchOutcome& o = w.matchOutcome();
    std::string out = std::string("crossing ") + kState[std::size_t(o.state)];
    if (o.state == MatchState::Won)
        out += " player " + std::to_string(unsigned(o.winner)) + " reason " + kReason[std::size_t(o.reason)] +
               " tick " + std::to_string(o.endTick);
    out += " wounded";
    for (std::size_t i = 0; i < w.crossingWounded().size(); ++i) {
        const CrossingWoundedStatus& st = w.crossingWounded()[i];
        out += " W" + std::to_string(i + 1);
        if (st.state == CrossingWoundedState::Pending)
            out += ":pending";
        else
            out += std::string(st.state == CrossingWoundedState::Treated ? ":treated@" : ":lost@") +
                   std::to_string(st.tick);
    }
    out += " vehicles";
    for (std::uint32_t k = 0; k < crossing.vehicles.size(); ++k) {
        const World::CrossingVehicle v = w.crossingVehicleState(k);
        out += " " + std::to_string(crossing.vehicles[k]) + ":" +
               (v == World::CrossingVehicle::Across ? "across"
                : v == World::CrossingVehicle::Lost ? "lost"
                                                    : "enroute");
    }
    return out;
}

std::string traceLines(const World& w) {
    std::vector<PlayerId> players;
    for (const Squad& q : w.squads())
        if (std::find(players.begin(), players.end(), q.owner) == players.end()) players.push_back(q.owner);
    std::sort(players.begin(), players.end());
    std::string out;
    char buf[160];
    for (const PlayerId p : players)
        for (std::uint32_t s = 0; s < w.squads().size(); ++s) {
            const Squad& q = w.squads()[s];
            if (q.owner != p) continue;
            Vec2 sum{0, 0};
            double supp = 0;
            std::uint32_t alive = 0, wounded = 0, carried = 0, aboard = 0;
            for (const std::uint32_t m : q.members) {
                if (w.soldierAlive(m)) {
                    sum = sum + w.soldierPosition(m);
                    supp += double(w.soldierSuppression(m));
                    ++alive;
                }
                if (!w.soldierWounded(m)) continue;
                ++wounded;
                const std::uint32_t bearer = w.soldierCarriedBy(m);
                carried += bearer != kNoSoldier && w.soldierCarryPhase(bearer) == CarryPhase::Carrying;
                aboard += w.soldierAboard(m).has_value();
            }
            std::snprintf(buf, sizeof buf, "trace %u p%u s%u at ", w.tick(), unsigned(p), s);
            out += buf;
            if (alive) {
                const Vec2 c = sum * (Scalar(1) / Scalar(alive));
                std::snprintf(buf, sizeof buf, "%.1f,%.1f", double(c.x), double(c.y));
                out += buf;
            } else {
                out += "-";
            }
            std::snprintf(buf, sizeof buf, " alive %u/%zu supp %.0f wounded %u carried %u aboard %u", alive,
                          q.members.size(), alive ? supp / alive : 0.0, wounded, carried, aboard);
            out += buf;
            if (w.carrierSeats(s) > 0) {
                std::uint32_t riders = 0, riderWounded = 0;
                for (std::uint32_t i = 0; i < w.soldierCount(); ++i)
                    if (w.soldierAboard(i) == s) {
                        ++riders;
                        riderWounded += w.soldierWounded(i);
                    }
                std::snprintf(buf, sizeof buf, " passengers %u (wounded %u)", riders, riderWounded);
                out += buf;
            }
            out += "\n";
        }
    return out;
}

} // namespace simcli
