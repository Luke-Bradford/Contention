#include "simcore/world.h"

#include <algorithm>
#include <cmath>
#include <span>

#include "simcore/hash.h"

namespace simcore {

namespace {

// Weapons that fire straight at a visible target. Indirect fire (mortars, howitzers, rockets: kind `he`)
// and surface-to-air missiles get their own systems later.
bool isDirectFire(WeaponKind k) {
    return k == WeaponKind::SmallArms || k == WeaponKind::MachineGun || k == WeaponKind::Cannon ||
           k == WeaponKind::Atgm;
}

// Air units are not valid targets for ground direct fire (they need SAMs or air defence guns, later).
bool isAir(UnitClass c) {
    return c == UnitClass::Drone || c == UnitClass::Helicopter;
}

// Ticks between shots for a rate of fire in rounds per minute; at least one tick.
std::uint32_t shotTicks(Scalar roundsPerMinute) {
    const Scalar ticks = Scalar(60 * kTicksPerSecond) / roundsPerMinute;
    return ticks < Scalar(1) ? 1u : static_cast<std::uint32_t>(ticks + Scalar(0.5));
}

} // namespace

World::World(const WorldConfig& config) : config_(config), rng_(config.seed) {
    replay_.seed = config.seed;
    replay_.dataHash = config.data ? config.data->contentHash() : 0;
}

void World::submit(const Command& cmd) {
    Command c = cmd;
    if (c.tick < tick_) c.tick = tick_;
    replay_.commands.push_back(c);
    // Keep pending commands in a fixed order: by tick, then submission order.
    // stable ordering is a determinism rule: no hash-map iteration, no pointers.
    auto it = std::upper_bound(pending_.begin(), pending_.end(), c,
                               [](const Command& a, const Command& b) { return a.tick < b.tick; });
    pending_.insert(it, c);
}

void World::step() {
    events_.clear();
    applyCommands();
    updateMovement();
    updateCombat();
    ++tick_;
}

void World::stepN(std::uint32_t ticks) {
    for (std::uint32_t i = 0; i < ticks; ++i)
        step();
}

void World::applyCommands() {
    std::size_t n = 0;
    while (n < pending_.size() && pending_[n].tick <= tick_) {
        apply(pending_[n]);
        ++n;
    }
    pending_.erase(pending_.begin(), pending_.begin() + static_cast<std::ptrdiff_t>(n));
}

void World::apply(const Command& cmd) {
    switch (cmd.type) {
    case CommandType::SpawnSquad:
        // A unit type the data does not have is ignored, like an order for another player's squad.
        if (cmd.unitType == kNoUnitType)
            spawnSquad(cmd.player, cmd.target, cmd.count, kNoUnitType);
        else if (config_.data && cmd.unitType < config_.data->units.size())
            spawnSquad(cmd.player, cmd.target, std::uint32_t(config_.data->units[cmd.unitType].size),
                       cmd.unitType);
        break;
    case CommandType::Move:
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player)
            orderMove(cmd.squad, cmd.target);
        break;
    case CommandType::Stop:
        if (cmd.squad < squads_.size() && squads_[cmd.squad].owner == cmd.player) {
            Squad& s = squads_[cmd.squad];
            s.moving = false;
            for (auto m : s.members) {
                goalX_[m] = posX_[m];
                goalY_[m] = posY_[m];
            }
        }
        break;
    }
}

// Typed squads take hp and weapons from the unit row. Everyone carries the first weapon; each further
// weapon goes to one of the last members (a 9-man squad with rifle;lmg is 8 rifles and 1 LMG). A
// one-crew vehicle uses only its first (main) weapon for now.
void World::spawnSquad(PlayerId player, Vec2 centre, std::uint32_t count, std::uint32_t unitType) {
    const UnitDef* def = unitType == kNoUnitType ? nullptr : &config_.data->units[unitType];
    const std::size_t nWeapons = def ? def->weapons.size() : 0;
    const std::uint32_t extras =
        nWeapons > 1 && count > 1 ? std::min<std::uint32_t>(std::uint32_t(nWeapons - 1), count - 1) : 0;
    Squad squad;
    squad.owner = player;
    squad.destination = centre;
    const auto squadIndex = static_cast<std::uint32_t>(squads_.size());
    for (std::uint32_t i = 0; i < count; ++i) {
        // Small seeded jitter so squads don't spawn on a perfect grid.
        const Scalar jx = (rng_.unit() - Scalar(0.5)) * Scalar(2.0);
        const Scalar jy = (rng_.unit() - Scalar(0.5)) * Scalar(2.0);
        const auto idx = static_cast<std::uint32_t>(posX_.size());
        squad.members.push_back(idx);
        const Vec2 slot =
            centre + Vec2{Scalar(i % 4) * config_.formationSpacing, Scalar(i / 4) * config_.formationSpacing};
        posX_.push_back(slot.x + jx);
        posY_.push_back(slot.y + jy);
        goalX_.push_back(slot.x + jx);
        goalY_.push_back(slot.y + jy);
        owner_.push_back(player);
        squadOf_.push_back(squadIndex);
        unitType_.push_back(unitType);
        hp_.push_back(def ? def->hp : Scalar(1));
        std::uint32_t weapon = kNoWeapon;
        if (nWeapons > 0)
            weapon = i + extras >= count ? def->weapons[1 + (i + extras - count)] : def->weapons[0];
        weapon_.push_back(weapon);
        cooldown_.push_back(0);
        target_.push_back(kNoTarget);
        pendingDamage_.push_back(0);
        lastHitBy_.push_back(kNoTarget);
    }
    squads_.push_back(std::move(squad));
}

// M0 formation: a simple line abreast behind the destination point. Real
// formations (wedge, column, terrain-adaptive, leader + slots) come in M1.
Vec2 World::formationSlot(const Squad& squad, std::size_t slot) const {
    const auto n = static_cast<Scalar>(squad.members.size());
    const Scalar offset = (static_cast<Scalar>(slot) - (n - 1) * Scalar(0.5)) * config_.formationSpacing;
    return squad.destination + Vec2{offset, 0};
}

void World::orderMove(std::uint32_t squadIndex, Vec2 target) {
    Squad& s = squads_[squadIndex];
    s.destination = target;
    s.moving = true;
    for (std::size_t i = 0; i < s.members.size(); ++i) {
        const Vec2 g = formationSlot(s, i);
        goalX_[s.members[i]] = g.x;
        goalY_[s.members[i]] = g.y;
    }
}

void World::updateMovement() {
    const Scalar step = config_.soldierSpeed * kTickSeconds;
    const Scalar arriveSq = config_.arriveRadius * config_.arriveRadius;
    const std::size_t n = posX_.size();
    for (std::size_t i = 0; i < n; ++i) {
        if (hp_[i] <= 0) continue; // the dead stay where they fell
        const Scalar dx = goalX_[i] - posX_[i];
        const Scalar dy = goalY_[i] - posY_[i];
        const Scalar distSq = dx * dx + dy * dy;
        if (distSq <= arriveSq) continue;
        const Scalar dist = std::sqrt(distSq);
        if (dist <= step) {
            posX_[i] = goalX_[i];
            posY_[i] = goalY_[i];
        } else {
            const Scalar k = step / dist;
            posX_[i] += dx * k;
            posY_[i] += dy * k;
        }
    }
    for (auto& s : squads_) {
        if (!s.moving) continue;
        bool arrived = true;
        for (auto m : s.members) {
            if (hp_[m] <= 0) continue;
            const Scalar dx = goalX_[m] - posX_[m];
            const Scalar dy = goalY_[m] - posY_[m];
            if (dx * dx + dy * dy > arriveSq) {
                arrived = false;
                break;
            }
        }
        if (arrived) s.moving = false;
    }
}

// Basic direct fire (#12). Two phases so the result does not depend on soldier index order: every armed
// soldier fires at the state as it was at the start of the phase, then all damage lands at once. Hit rolls
// use the world Rng in index order, which keeps it deterministic.
void World::updateCombat() {
    if (!config_.data) return;
    const auto& weapons = config_.data->weapons;
    const std::size_t n = posX_.size();
    for (std::uint32_t i = 0; i < n; ++i) {
        if (hp_[i] <= 0 || weapon_[i] == kNoWeapon) continue;
        if (cooldown_[i] > 0) {
            --cooldown_[i];
            continue;
        }
        const WeaponDef& w = weapons[weapon_[i]];
        if (!isDirectFire(w.kind)) continue;
        const Scalar range = Scalar(w.rangeM);
        const Scalar rangeSq = range * range;
        std::uint32_t t = target_[i];
        if (t != kNoTarget && (hp_[t] <= 0 || lengthSq(soldierPosition(t) - soldierPosition(i)) > rangeSq))
            t = kNoTarget;
        if (t == kNoTarget) t = findTarget(i, rangeSq);
        target_[i] = t;
        if (t == kNoTarget) continue;
        fire(i, t, length(soldierPosition(t) - soldierPosition(i)));
        cooldown_[i] = shotTicks(w.roundsPerMinute) - 1; // this tick counts as the first
    }
    for (std::uint32_t j = 0; j < n; ++j) {
        if (pendingDamage_[j] <= 0) continue;
        const bool wasAlive = hp_[j] > 0;
        hp_[j] -= pendingDamage_[j];
        pendingDamage_[j] = 0;
        if (wasAlive && hp_[j] <= 0) {
            hp_[j] = 0;
            target_[j] = kNoTarget;
            events_.push_back({CombatEventType::Kill, lastHitBy_[j], j, weapon_[lastHitBy_[j]]});
        }
        lastHitBy_[j] = kNoTarget;
    }
}

// Nearest living enemy ground unit within range; ties go to the lower index. O(soldiers) per call, so a
// full re-acquire is O(n^2): fine for M1 box battles, replaced by a spatial grid when numbers demand it.
std::uint32_t World::findTarget(std::uint32_t shooter, Scalar rangeSq) const {
    const auto& units = config_.data->units;
    std::uint32_t best = kNoTarget;
    Scalar bestSq = rangeSq;
    const Vec2 from = soldierPosition(shooter);
    for (std::uint32_t j = 0; j < posX_.size(); ++j) {
        if (owner_[j] == owner_[shooter] || hp_[j] <= 0) continue;
        if (unitType_[j] != kNoUnitType && isAir(units[unitType_[j]].unitClass)) continue;
        const Scalar dSq = lengthSq(soldierPosition(j) - from);
        if (dSq < bestSq || (dSq == bestSq && best == kNoTarget)) {
            bestSq = dSq;
            best = j;
        }
    }
    return best;
}

// One shot: hit chance falls linearly from acc_short at point blank to acc_long at maximum range. A hit
// damages the target only if the weapon's best penetration (kinetic or HE) reaches its armour. Facing is
// not modelled yet (no heading in the sim), so front armour is used.
void World::fire(std::uint32_t shooter, std::uint32_t target, Scalar distance) {
    const WeaponDef& w = config_.data->weapons[weapon_[shooter]];
    events_.push_back({CombatEventType::Shot, shooter, target, weapon_[shooter]});
    Scalar frac = distance / Scalar(w.rangeM);
    if (frac > Scalar(1)) frac = Scalar(1);
    const Scalar p = w.accuracyShort + (w.accuracyLong - w.accuracyShort) * frac;
    if (!rng_.chance(p)) return;
    events_.push_back({CombatEventType::Hit, shooter, target, weapon_[shooter]});
    const std::int32_t armour =
        unitType_[target] == kNoUnitType ? 0 : config_.data->units[unitType_[target]].armour[ArmourFront];
    if (std::max(w.kineticPen, w.hePen) < armour) return;
    pendingDamage_[target] += w.damage;
    lastHitBy_[target] = shooter;
}

std::uint64_t World::stateHash() const {
    StateHasher h;
    h.add(tick_);
    h.add(replay_.dataHash);
    for (auto w : std::span<const std::uint64_t, 4>(rng_.state(), 4))
        h.add(w);
    h.add(static_cast<std::uint64_t>(posX_.size()));
    for (std::size_t i = 0; i < posX_.size(); ++i) {
        h.add(posX_[i]);
        h.add(posY_[i]);
        h.add(goalX_[i]);
        h.add(goalY_[i]);
        h.add(owner_[i]);
        h.add(squadOf_[i]);
        h.add(unitType_[i]);
        h.add(hp_[i]);
        h.add(weapon_[i]);
        h.add(cooldown_[i]);
        h.add(target_[i]);
    }
    h.add(static_cast<std::uint64_t>(squads_.size()));
    for (const auto& s : squads_) {
        h.add(s.owner);
        h.add(s.destination.x);
        h.add(s.destination.y);
        h.add(static_cast<std::uint8_t>(s.moving));
    }
    return h.value();
}

World World::fromReplay(const Replay& replay, Tick untilTick, const WorldConfig& base) {
    WorldConfig cfg = base;
    cfg.seed = replay.seed;
    World w(cfg);
    for (const auto& c : replay.commands)
        w.submit(c);
    while (w.tick() < untilTick)
        w.step();
    return w;
}

} // namespace simcore
