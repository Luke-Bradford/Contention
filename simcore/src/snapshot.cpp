// Save games (#265): the snapshot encoding (snapshot.h) and the save / load of World, PathQueue, Commander
// and Delegation. One place for every field list, so a reviewer can hold it against the classes and against
// World::stateHash() / Commander::stateHash().

#include "simcore/snapshot.h"

#include <algorithm>
#include <cmath>

#include "simcore/commander.h"
#include "simcore/delegation.h"
#include "simcore/hash.h"
#include "simcore/path.h"
#include "simcore/world.h"

namespace simcore {

namespace {
// A direction a save may hold: its length within 1% of 1.
bool nearUnit(float x, float y) {
    const float l = x * x + y * y;
    return l > 0.98f && l < 1.02f;
}
} // namespace

// ---- Encoding ------------------------------------------------------------------------------------------

void SnapshotWriter::array(const std::vector<std::uint8_t>& v) {
    count(v.size());
    out_.insert(out_.end(), v.begin(), v.end());
}
void SnapshotWriter::array(const std::vector<std::uint32_t>& v) {
    count(v.size());
    for (const auto x : v)
        u32(x);
}
void SnapshotWriter::array(const std::vector<std::int32_t>& v) {
    count(v.size());
    for (const auto x : v)
        i32(x);
}
void SnapshotWriter::array(const std::vector<std::uint64_t>& v) {
    count(v.size());
    for (const auto x : v)
        u64(x);
}
void SnapshotWriter::array(const std::vector<float>& v) {
    count(v.size());
    for (const auto x : v)
        f32(x);
}
void SnapshotWriter::array(const std::vector<Vec2>& v) {
    count(v.size());
    for (const auto x : v)
        vec2(x);
}

bool SnapshotReader::need(std::size_t n) {
    if (!ok_ || in_.size() - pos_ < n) {
        ok_ = false;
        return false;
    }
    return true;
}

std::uint8_t SnapshotReader::u8() {
    if (!need(1)) return 0;
    return in_[pos_++];
}

bool SnapshotReader::boolean() {
    const std::uint8_t v = u8();
    require(v <= 1);
    return v == 1;
}

std::uint32_t SnapshotReader::u32() {
    if (!need(4)) return 0;
    std::uint32_t v = 0;
    for (int k = 0; k < 4; ++k)
        v |= std::uint32_t(in_[pos_++]) << (8 * k);
    return v;
}

std::uint64_t SnapshotReader::u64() {
    if (!need(8)) return 0;
    std::uint64_t v = 0;
    for (int k = 0; k < 8; ++k)
        v |= std::uint64_t(in_[pos_++]) << (8 * k);
    return v;
}

std::size_t SnapshotReader::count(std::size_t minBytes) {
    const std::uint64_t n = u64();
    if (!ok_) return 0;
    const std::size_t left = in_.size() - pos_;
    if (minBytes > 0 ? n > left / minBytes : n > left) {
        ok_ = false;
        return 0;
    }
    return static_cast<std::size_t>(n);
}

void SnapshotReader::array(std::vector<std::uint8_t>& v) {
    const std::size_t n = count(1);
    v.assign(n, 0);
    for (auto& x : v)
        x = u8();
}
void SnapshotReader::array(std::vector<std::uint32_t>& v) {
    const std::size_t n = count(4);
    v.assign(n, 0);
    for (auto& x : v)
        x = u32();
}
void SnapshotReader::array(std::vector<std::int32_t>& v) {
    const std::size_t n = count(4);
    v.assign(n, 0);
    for (auto& x : v)
        x = i32();
}
void SnapshotReader::array(std::vector<std::uint64_t>& v) {
    const std::size_t n = count(8);
    v.assign(n, 0);
    for (auto& x : v)
        x = u64();
}
void SnapshotReader::array(std::vector<float>& v) {
    const std::size_t n = count(4);
    v.assign(n, 0);
    for (auto& x : v)
        x = f32();
}
void SnapshotReader::array(std::vector<Vec2>& v) {
    const std::size_t n = count(8);
    v.assign(n, Vec2{});
    for (auto& x : v)
        x = vec2();
}

void SnapshotReader::header(std::uint32_t magic) {
    require(u32() == magic);
    require(u32() == kSnapshotVersion);
}

namespace {

// ---- Shared pieces -------------------------------------------------------------------------------------

void writeCommand(SnapshotWriter& out, const Command& c) {
    out.u32(c.tick);
    out.u8(c.player);
    out.u8(static_cast<std::uint8_t>(c.type));
    out.u32(c.squad);
    out.vec2(c.target);
    out.u32(c.count);
    out.u32(c.unitType);
    out.vec2(c.heading); // #386 (snapshot version 4)
    out.u8(static_cast<std::uint8_t>(c.formation));
    out.u8(static_cast<std::uint8_t>(c.pace));
    out.u8(static_cast<std::uint8_t>(c.fireMode));
    out.u32(c.targetSquad);
    out.u8(static_cast<std::uint8_t>(c.shell));
    out.boolean(c.on);        // #838 (version 20)
    out.vec2(c.finalHeading); // #910 (version 27)
    out.u32(c.wounded);       // #1256 (version 34)
}

// Commands are stored as given: an out-of-range enum is a valid command that the World ignores (orders.md 7),
// so it must round-trip, and the enums are read as raw bytes.
Command readCommand(SnapshotReader& in) {
    Command c;
    c.tick = in.u32();
    c.player = in.u8();
    c.type = static_cast<CommandType>(in.u8());
    c.squad = in.u32();
    c.target = in.vec2();
    c.count = in.u32();
    c.unitType = in.u32();
    c.heading = in.vec2();
    c.formation = static_cast<Formation>(in.u8());
    c.pace = static_cast<MovePace>(in.u8());
    c.fireMode = static_cast<FireMode>(in.u8());
    c.targetSquad = in.u32();
    c.shell = static_cast<Shell>(in.u8());
    c.on = in.boolean();
    c.finalHeading = in.vec2();
    c.wounded = in.u32();
    return c;
}
constexpr std::size_t kCommandBytes = 4 + 1 + 1 + 4 + 8 + 4 + 4 + 8 + 1 + 1 + 1 + 4 + 1 + 1 + 8 + 4;

void writeCommands(SnapshotWriter& out, const std::vector<Command>& v) {
    out.count(v.size());
    for (const Command& c : v)
        writeCommand(out, c);
}
void readCommands(SnapshotReader& in, std::vector<Command>& v) {
    const std::size_t n = in.count(kCommandBytes);
    v.clear();
    v.reserve(n);
    for (std::size_t k = 0; k < n && in.ok(); ++k)
        v.push_back(readCommand(in));
}

void writeCell(SnapshotWriter& out, CellXY c) {
    out.i32(c.x);
    out.i32(c.y);
}
CellXY readCell(SnapshotReader& in) {
    const std::int32_t x = in.i32();
    return {x, in.i32()};
}

void writeRequest(SnapshotWriter& out, const PathRequest& r) {
    out.u32(r.start.x);
    out.u32(r.start.y);
    out.u32(r.goal.x);
    out.u32(r.goal.y);
    out.u8(static_cast<std::uint8_t>(r.mobility));
    out.u32(r.maxExpansions);
    out.boolean(r.covered);
}
PathRequest readRequest(SnapshotReader& in) {
    PathRequest r;
    r.start.x = in.u32();
    r.start.y = in.u32();
    r.goal.x = in.u32();
    r.goal.y = in.u32();
    r.mobility = in.enumU8<Mobility>(static_cast<std::uint8_t>(kMobilityCount - 1));
    r.maxExpansions = in.u32();
    r.covered = in.boolean();
    in.require(!r.covered || r.mobility == Mobility::Foot); // formations.md 14.2 (#1364): only on foot
    return r;
}
constexpr std::size_t kRequestBytes = 4 * 4 + 1 + 4 + 1;
// One MissileInFlight as saved: shooter, target, weapon, launch, elevated, hit chance, impact tick.
constexpr std::size_t kMissileBytes = 4 + 4 + 4 + 8 + 1 + 4 + 4;
// One SmokeReflex as saved: squad, toward, tick.
constexpr std::size_t kReflexBytes = 4 + 8 + 4;

void writeResult(SnapshotWriter& out, const PathResult& r) {
    out.u8(static_cast<std::uint8_t>(r.status));
    out.count(r.cells.size());
    for (const GridCell& c : r.cells) {
        out.u32(c.x);
        out.u32(c.y);
    }
    out.u64(r.cost);
    out.u32(r.expansions);
}
PathResult readResult(SnapshotReader& in) {
    PathResult r;
    r.status = in.enumU8<PathStatus>(static_cast<std::uint8_t>(PathStatus::ExpansionLimit));
    const std::size_t n = in.count(8);
    r.cells.resize(n);
    for (GridCell& c : r.cells) {
        c.x = in.u32();
        c.y = in.u32();
    }
    r.cost = in.u64();
    r.expansions = in.u32();
    return r;
}

// Every WorldConfig tunable that changes a step (not the pointers: those are checked through their own
// content hashes). A snapshot loads only under the same numbers.
std::uint64_t configFingerprint(const WorldConfig& c) {
    StateHasher h;
    for (const Scalar x : {c.soldierSpeed, c.arriveRadius, c.vehicleArriveRadius, c.vehicleLookaheadMinM,
                           c.vehicleLookaheadS, c.backoffM, c.cornerWindowM, c.standingSpeed})
        h.add(x);
    // #469: a replacement formation table (WorldConfig::formations) is not covered by the data's content
    // hash.
    h.add(c.formations != nullptr);
    if (c.formations)
        for (const FormationRow& r : c.formations->rows) {
            for (const Scalar x : {r.sideSpacingM, r.backSpacingM, r.leadS, r.paceBandM, r.hurryFactor,
                                   r.easeFactor, r.turnRateDegS, r.reslotDeg, r.jitterM})
                h.add(x);
            h.add(r.wideRanks);
        }
    h.add(c.maxBackoffs);
    h.add(c.kturnMaxLegs);
    h.add(c.pathExpansionsPerTick);
    h.add(c.pathMaxExpansions);
    h.add(c.goalSnapCells);
    // #938: the weather schedule, only when there is one (a snapshot of a world without weather keeps its
    // fingerprint).
    if (c.weather) h.add(c.weather->contentHash());
    // #1255: the crossing objective, only when there is one (worlds without keep their fingerprint).
    if (c.crossing) {
        h.add(std::uint8_t(0xC5));
        h.add(c.crossing->contentHash());
    }
    // #1256: the casevac numbers are not in the data's content hash (data.h CasevacRules), so a snapshot
    // loads only under the same ones.
    if (c.data && c.data->combat && c.data->combat->casevac.enabled) {
        const CasevacRules& k = c.data->combat->casevac;
        h.add(std::uint8_t(0xCA));
        h.add(k.carryMps);
        h.add(k.pickupS);
        h.add(k.reachM);
    }
    return h.value();
}

// Every AiLevel number (the same list Commander::stateHash() covers).
std::uint64_t levelFingerprint(const AiLevel& l) {
    StateHasher h;
    for (const Scalar x : {l.thinkS,
                           l.reactionS,
                           l.aggression,
                           l.contactMemoryS,
                           l.freshS,
                           l.threatRadiusM,
                           l.retakeBonusM,
                           l.switchMarginM,
                           l.stageM,
                           l.flank,
                           l.frontageM,
                           l.slotSpacingM,
                           l.regroupS,
                           l.maxWaitS,
                           l.carefulWithinM,
                           l.vehicleStandoffM,
                           l.spentFrac,
                           l.restS,
                           l.smokeThrowM,
                           l.faceMinCos,
                           l.reissueM,
                           l.dischargerAtM,
                           l.dischargerBackM,
                           l.assaultRatioCurve[0],
                           l.assaultRatioCurve[1],
                           l.threatCostCurve[0],
                           l.threatCostCurve[1],
                           l.stalemateAfterS,
                           l.rideMaxM,
                           l.rideMinM,
                           l.rideWaitS,
                           l.breachMaxM})
        h.add(x);
    for (const std::int32_t x :
         {l.homeGuardSquads, l.holdersPerPoint, l.reinforceSquads, l.minSquadsEnemyPoint,
          l.secondWaveMinSquads, l.pressSpentMinMen, l.garrisonInCirclePct, l.garrisonLeaveState})
        h.add(x);
    h.add(static_cast<std::uint64_t>(l.garrisonRoles.size())); // opponent-ai.md 5.7 (#1061)
    for (const UnitRole r : l.garrisonRoles)
        h.add(static_cast<std::uint8_t>(r));
    if (!l.supportCareful) h.add(std::uint8_t(0xC5)); // #1015: as Commander::stateHash()
    return h.value();
}

void writeRng(SnapshotWriter& out, const Rng& r) {
    for (int k = 0; k < 4; ++k)
        out.u64(r.state()[k]);
}
void readRng(SnapshotReader& in, Rng& r) {
    std::uint64_t s[4];
    for (auto& w : s)
        w = in.u64();
    r.setState(s);
}

} // namespace

// ---- Path search ---------------------------------------------------------------------------------------

void Pathfinder::save(SnapshotWriter& out) const {
    out.boolean(active_);
    if (!active_) return;
    writeRequest(out, req_);
    writeResult(out, result_);
    for (const Cost c : minCost_)
        out.u8(c);
    out.count(open_.size());
    for (const OpenEntry& e : open_) {
        out.u64(e.f);
        out.u64(e.h);
        out.u32(e.id);
    }
    // The cells this search has seen, ascending id: g, parent and whether closed.
    std::size_t seen = 0;
    for (const auto s : seen_)
        seen += s == gen_;
    out.count(seen);
    for (std::uint32_t id = 0; id < seen_.size(); ++id) {
        if (seen_[id] != gen_) continue;
        out.u32(id);
        out.u64(g_[id]);
        out.u32(parent_[id]);
        out.boolean(closed_[id] == gen_);
    }
}

bool Pathfinder::load(SnapshotReader& in) {
    open_.clear();
    result_ = PathResult{};
    active_ = false;
    if (!in.boolean()) return in.ok();
    if (syncDimensions()) scanCosts();
    req_ = readRequest(in);
    result_ = readResult(in);
    for (Cost& c : minCost_)
        c = in.u8();
    const std::size_t cells = g_.size();
    const std::size_t nOpen = in.count(20);
    open_.resize(nOpen);
    for (OpenEntry& e : open_) {
        e.f = in.u64();
        e.h = in.u64();
        e.id = in.u32();
        in.require(e.id < cells);
    }
    newGeneration();
    const std::size_t nSeen = in.count(17);
    for (std::size_t k = 0; k < nSeen && in.ok(); ++k) {
        const std::uint32_t id = in.u32();
        const std::uint64_t g = in.u64();
        const std::uint32_t parent = in.u32();
        const bool closed = in.boolean();
        if (!in.require(id < cells && (parent < cells || parent == UINT32_MAX))) break;
        seen_[id] = gen_;
        g_[id] = g;
        parent_[id] = parent;
        if (closed) closed_[id] = gen_;
    }
    in.require(result_.status == PathStatus::Pending && grid_->inBounds(req_.goal.x, req_.goal.y));
    if (!in.ok()) {
        open_.clear();
        result_ = PathResult{};
        newGeneration(); // forget the half-read stamps
        return false;
    }
    active_ = true;
    return true;
}

void PathQueue::save(SnapshotWriter& out) const {
    out.u32(nextTicket_);
    out.count(pending_.size());
    for (const auto& [ticket, request] : pending_) {
        out.u32(ticket);
        writeRequest(out, request);
    }
    out.u32(activeTicket_);
    finder_.save(out);
    out.count(completed_.size());
    for (const Completed& c : completed_) {
        out.u32(c.ticket);
        writeResult(out, c.result);
    }
}

bool PathQueue::load(SnapshotReader& in) {
    nextTicket_ = in.u32();
    pending_.clear();
    const std::size_t n = in.count(4 + kRequestBytes);
    for (std::size_t k = 0; k < n && in.ok(); ++k) {
        const std::uint32_t ticket = in.u32();
        pending_.emplace_back(ticket, readRequest(in));
    }
    activeTicket_ = in.u32();
    finder_.load(in);
    completed_.clear();
    const std::size_t nDone = in.count(4 + 1 + 8 + 8 + 4);
    for (std::size_t k = 0; k < nDone && in.ok(); ++k) {
        const std::uint32_t ticket = in.u32();
        completed_.push_back({ticket, readResult(in)});
    }
    return in.ok();
}

// ---- World ---------------------------------------------------------------------------------------------

std::vector<std::uint8_t> World::saveSnapshot() const {
    SnapshotWriter out;
    out.u32(kSnapshotMagicWorld);
    out.u32(kSnapshotVersion);
    out.u64(replay_.seed); // first: loadSnapshot() builds the World with it
    // Fingerprints of the static input: loadSnapshot() must be given the same.
    out.u64(replay_.dataHash);
    out.boolean(config_.grid != nullptr);
    out.u64(gridHash_);
    out.boolean(config_.victory != nullptr);
    out.u64(victoryHash_);
    out.boolean(hasZones_);
    out.u64(zonesHash_);
    out.u32(buildings_.count());
    out.u64(configFingerprint(config_));

    out.u32(tick_);
    writeRng(out, rng_);

    // Soldiers: every per-soldier array, in declaration order.
    const std::size_t n = posX_.size();
    out.count(n);
    for (const auto* v : {&posX_, &posY_, &goalX_, &goalY_, &headX_, &headY_, &speed_, &faceX_, &faceY_})
        out.array(*v);
    out.array(facing_);
    out.array(drives_);
    out.array(side_);        // #106
    out.array(immobilised_); // #149
    out.array(disarmed_);
    out.array(shakenUntil_);
    out.array(owner_);
    out.array(squadOf_);
    out.array(unitType_);
    out.array(hp_);
    out.array(weapon_);
    out.array(cooldown_);
    out.array(target_);
    out.array(lastShotTick_);
    out.array(lastShotSquad_);
    out.array(moved_);
    out.count(spottedUntil_.size());
    for (const auto& row : spottedUntil_)
        out.array(row);
    out.array(supp_);
    out.array(suppState_);
    out.array(lastSuppressedTick_);
    out.array(threatX_);
    out.array(threatY_);
    out.array(hasThreat_);
    out.array(coverX_);
    out.array(coverY_);
    out.array(hasCover_);
    out.array(slotBuilding_);
    out.array(slotX_);
    out.array(slotY_);
    out.array(slotFloor_);
    out.array(aboard_); // #400 (version 6)
    // Scratch that is zero / empty between steps today; carried anyway, so a step that starts to read one
    // across ticks cannot break a loaded game silently.
    out.array(halted_);
    out.array(reserved_);
    out.array(pendingDamage_);
    out.array(lastHitBy_);
    out.array(lastHitWeapon_); // #448 (version 8)
    out.array(vdMarks_);
    out.array(pendingSupp_);
    out.array(pendingHasThreat_);
    out.array(pendingThreatX_);
    out.array(pendingThreatY_);
    out.array(deaths_);
    out.array(shooters_);
    out.array(speedFactor_);
    out.array(blocked_);
    out.array(spotSignature_);
    out.array(wounded_); // #839 (version 21)
    out.array(dragging_);
    out.array(bearing_); // #1256 (version 34)
    out.array(carryPhase_);
    out.array(carryTick_);
    for (const auto* v : {&gunX_, &gunY_, &guardX_, &guardY_}) // #928 (version 28)
        out.array(*v);
    out.array(guardMode_);
    for (const auto& climb : climbs_) {
        out.u8(climb.direction);
        if (!climb.active()) continue;
        out.u32(climb.elapsed);
        out.u32(climb.duration);
        out.f32(climb.start);
    }

    out.count(squads_.size());
    for (const Squad& s : squads_) {
        out.u8(s.owner);
        out.array(s.members);
        out.vec2(s.destination);
        out.boolean(s.moving);
        out.u32(s.leader);
        out.vec2(s.heading);
        out.u8(static_cast<std::uint8_t>(s.formation));
        out.array(s.slotOrder); // #420 (version 5)
        out.boolean(s.broken);
        out.boolean(s.hasRunFrom);
        out.vec2(s.runFrom);
        out.array(s.path);
        out.u32(s.pathNext);
        out.u32(s.pathTicket);
        out.u8(static_cast<std::uint8_t>(s.manoeuvre)); // #547, #162 (version 12)
        out.boolean(s.manoeuvreDir > 0);
        out.boolean(s.manoeuvreSide > 0);
        out.f32(s.manoeuvreLeft);
        out.u8(s.manoeuvreLegs);
        out.u8(s.backoffs);
        out.u8(static_cast<std::uint8_t>(s.pace));
        out.u8(static_cast<std::uint8_t>(s.fireMode));
        out.u32(s.focusSquad);
        out.boolean(s.fallingBack);
        out.boolean(s.hasCoverThreat);
        out.vec2(s.coverThreat);
        out.boolean(s.hasFinalHeading); // #910 (version 27)
        out.vec2(s.finalHeading);
        out.u32(s.coverRetryTick); // #823 (version 18)
        out.u32(s.lastShotAt);     // #836 (version 19)
        out.u32(s.reactUntil);
        out.vec2(s.contactPoint);
        out.u32(s.contactTick);
        out.boolean(s.hasContact);
        out.boolean(s.screenMoves); // #838 (version 20)
        out.boolean(s.carry);       // #1256 (version 34)
        out.u8(s.boundPhase);       // #837 (version 22)
        out.u32(s.boundTick);
        out.vec2(s.boundFrom);
        out.boolean(s.missionActive);
        out.vec2(s.missionPoint);
        out.u32(s.roundsLeft);
        out.u8(static_cast<std::uint8_t>(s.missionShell));
        out.boolean(s.hasRanging);
        out.vec2(s.rangingPoint);
        out.u32(s.rangedCount);
        out.u32(s.setUpTick);
        out.u32(s.packUntil); // #929 (version 29)
        out.boolean(s.hasLay);
        out.vec2(s.lay);
        out.u8(static_cast<std::uint8_t>(s.smokeSource));
        out.u32(s.smokeCharges);
        out.u32(s.smokeReadyTick);
        out.u8(static_cast<std::uint8_t>(s.garrisonState));
        out.u32(s.garrisonBuilding);
        writeCell(out, s.door);
        out.u32(s.nextDoorTick);
        out.u32(s.garrisonStartTick);
        out.u8(static_cast<std::uint8_t>(s.exitOrder));
        out.vec2(s.exitTarget);
        out.u8(static_cast<std::uint8_t>(s.exitPace));
        out.u8(static_cast<std::uint8_t>(s.exitFormation));
        out.boolean(s.exitStarted);
        out.u32(s.exitCarrier); // #400 (version 6)
        out.u8(static_cast<std::uint8_t>(s.mountState));
        out.u32(s.mountCarrier);
        out.u8(static_cast<std::uint8_t>(s.mountOrder));
        out.vec2(s.mountTarget);
        out.u8(static_cast<std::uint8_t>(s.mountPace));
        out.u8(static_cast<std::uint8_t>(s.mountFormation));
        out.u32(s.mountNextCarrier);
        out.boolean(s.mountStarted);
        out.u32(s.nextRampTick);
        out.u32(s.breachCharges); // #448 (version 8)
        out.u8(static_cast<std::uint8_t>(s.breachState));
        writeCell(out, s.breachA);
        writeCell(out, s.breachP);
        out.vec2(s.breachS);
        out.u32(s.placeStart);
        out.u32(s.breachProgress);
        out.u32(s.breachPlacer);
    }

    writeCommands(out, pending_);
    writeCommands(out, replay_.commands);

    // Buildings before paths: loading a ruin refreshes the path finder's costs.
    out.array(bldDamage_);
    out.array(bldState_);
    out.array(lastFirer_);
    out.array(lastWeapon_);
    // Faces (#614, version 15): present only with the destruction rules and damageable buildings (the config
    // decides, as for props); the holed flags are rebuilt from the points.
    out.boolean(facesOn_);
    if (facesOn_)
        for (std::size_t b = 0; b < bldFace_.size(); ++b) {
            out.count(bldFace_[b].size());
            for (const std::int32_t p : bldFace_[b])
                out.i32(p);
            out.u8(bldFallen_[b]);
        }
    // Destruction v2 (#848, version 23): present only with the destruction_v2 block and damageable buildings
    // (the config decides); sections, roof cells, storey points, standing storeys and the revision.
    out.boolean(sectionsOn_);
    if (sectionsOn_)
        for (std::size_t b = 0; b < sections_.size(); ++b) {
            out.count(sections_[b].size());
            for (const SectionState& s : sections_[b]) {
                out.i32(s.points);
                out.u8(s.state);
                out.u8(s.u);
            }
            out.count(roofs_[b].size());
            for (const RoofCell& r : roofs_[b]) {
                out.i32(r.points);
                out.u8(r.state);
            }
            out.array(floorPts_[b]);
            out.i32(standing_[b]);
            out.u32(bldRevision_[b]);
        }
    if (sectionsOn_) out.u32(groundRev_); // #851 (version 25)
    // Ram (#849, version 24): every squad's ram state, with the sections.
    if (sectionsOn_)
        for (const Squad& s : squads_) {
            out.u8(static_cast<std::uint8_t>(s.ramState));
            out.u32(s.ramBuilding);
            writeCell(out, s.ramBay);
            writeCell(out, s.ramApproach);
        }
    // Hand grenades (#850, version 26): each squad's grenades left, each soldier's ready tick and the
    // grenades in the air, with the sections.
    if (sectionsOn_) {
        for (const Squad& s : squads_)
            out.u32(s.grenades);
        out.array(grenadeReady_);
        out.count(grenadesAir_.size());
        for (const GrenadeInFlight& g : grenadesAir_) {
            out.u32(g.thrower);
            out.u32(g.building);
            out.vec2(g.at);
            out.i32(g.storey);
            out.boolean(g.in);
            out.u32(g.landTick);
        }
    }
    // Building fire (#1036, version 31): F, t_i and the cause per building, only when fire is on (the config
    // decides). Class, cloud and neighbours are derived from the config again.
    out.boolean(fireOn_);
    if (fireOn_) {
        out.array(fireF_);
        out.array(fireT_);
        out.array(fireCause_);
    }
    // Breaching (#448, version 8), also before paths: loading a gap refreshes the path finder's costs.
    out.count(charges_.size());
    for (const PlacedCharge& c : charges_) {
        writeCell(out, c.aim);
        out.u32(c.building);
        out.u8(c.owner);
        out.u32(c.firer);
        out.u32(c.squad);
        out.u32(c.blastTick);
    }
    out.count(breaches_.size());
    for (const BreachGap& g : breaches_) {
        writeCell(out, g.aim);
        out.count(g.cells.size());
        for (const CellXY c : g.cells)
            writeCell(out, c);
    }
    // Props (#612, version 13), also before paths: loading a damaged prop refreshes the path finder's costs.
    // Present only with props (the same config on both sides decides); the flip marks are transient.
    out.boolean(propsOn()); // the config decides; a save and a load under different props are refused
    if (propsOn()) {
        out.count(props_.size());
        for (const PropState& p : props_) {
            out.i32(p.points);
            out.i32(p.state);
            out.u32(p.stateTick);
        }
    }
    // Destruction cells (#613, version 14), before paths for the same reason: the cell damage table, present
    // only with the cell rules (the same config on both sides decides, as for props).
    out.boolean(cellsOn_);
    if (cellsOn_) {
        out.count(cellDamage_.size());
        for (const CellDamage& e : cellDamage_) {
            out.u32(e.cell);
            out.u8(static_cast<std::uint8_t>(e.cls));
            out.i32(e.state);
            out.i32(e.points);
        }
    }
    // Lone trees (#617, version 16), before paths for the same reason: the points, state, fall direction,
    // cleared flag and trunk cells of each tree, present only with trees (the config decides, as for props).
    out.boolean(treesOn());
    if (treesOn()) {
        out.count(trees_.size());
        for (const TreeState& t : trees_) {
            out.i32(t.points);
            out.i32(t.state);
            out.i32(t.dir);
            out.boolean(t.cleared);
            out.count(t.trunk.size());
            for (const CellXY c : t.trunk)
                writeCell(out, c);
        }
    }
    // Vehicle wrecks (#1335, version 36, wrecks.md 8.2), after the other grid layers and before paths for the
    // same reason: always written, its count first (0 included), so a save needs no presence flag.
    static_assert(sizeof(Tick) == sizeof(std::uint32_t), "Hulk::stageTick is saved as 32 bits");
    out.count(hulks_.size());
    for (const Hulk& k : hulks_) {
        out.u32(k.vehicle);
        out.u8(static_cast<std::uint8_t>(k.stage));
        out.u32(k.stageTick);
        out.count(k.cells.size());
        for (const CellXY c : k.cells)
            writeCell(out, c);
    }
    out.boolean(paths_.has_value());
    if (paths_) paths_->save(out);

    out.count(points_.size());
    for (const PointStatus& p : points_) {
        out.i32(p.meter);
        out.u8(static_cast<std::uint8_t>(p.owner));
        out.u32(p.presentA);
        out.u32(p.presentB);
    }
    out.u32(tickets_[0]);
    out.u32(tickets_[1]);
    out.u8(static_cast<std::uint8_t>(outcome_.state));
    out.u8(outcome_.winner);
    out.u8(static_cast<std::uint8_t>(outcome_.reason));
    out.u32(outcome_.endTick);
    out.count(crossingWounded_.size()); // #1255 (version 35)
    for (const CrossingWoundedStatus& w : crossingWounded_) {
        out.u8(static_cast<std::uint8_t>(w.state));
        out.u32(w.tick);
    }

    out.u32(nextRoundId_);
    out.count(rounds_.size());
    for (const RoundInFlight& r : rounds_) {
        out.u32(r.id);
        out.u8(r.owner);
        out.u32(r.squad);
        out.u32(r.firer);
        out.u32(r.weapon);
        out.vec2(r.impact);
        out.u32(r.landTick);
        out.vec2(r.rangingPoint);
        out.u8(static_cast<std::uint8_t>(r.shell));
    }
    // Missiles in flight (#384, version 10), in launch order.
    out.count(missiles_.size());
    for (const MissileInFlight& m : missiles_) {
        out.u32(m.shooter);
        out.u32(m.target);
        out.u32(m.weapon);
        out.vec2(m.launch);
        out.boolean(m.elevated);
        out.f32(m.hitChance);
        out.u32(m.impactTick);
    }
    // Smoke reflexes (#385, version 11), in the order scheduled.
    out.count(reflexes_.size());
    for (const SmokeReflex& r : reflexes_) {
        out.u32(r.squad);
        out.vec2(r.toward);
        out.u32(r.tick);
    }
    out.u32(nextCloudId_);
    out.count(clouds_.size());
    for (const SmokeCloud& c : clouds_) {
        out.u32(c.id);
        out.u8(static_cast<std::uint8_t>(c.source));
        out.u32(c.weapon);
        writeCell(out, c.centre);
        out.u32(c.startTick);
        out.u32(c.rc);
        out.u32(c.buildTicks);
        out.u32(c.lifeTicks);
        out.u32(c.fadeTicks);
    }
    // The smoke layer is rebuilt from the clouds at the next step; carried (its set cells only) so the
    // presentation's smokeDensity() reads the same right after a load.
    out.array(smokeSet_);
    for (const auto c : smokeSet_)
        out.f32(smokeLayer_[c]);
    // Blast dust (#939, version 33): dust(c) of the same cells, only when the World has the dust layer (the
    // blast_dust block and a grid, both fixed by the config); seen(c) is their max, rebuilt on load.
    if (!dustLayer_.empty())
        for (const auto c : smokeSet_)
            out.f32(dustLayer_[c]);
    return out.take();
}

std::optional<World> World::loadSnapshot(std::span<const std::uint8_t> bytes, const WorldConfig& config) {
    SnapshotReader in(bytes);
    in.header(kSnapshotMagicWorld);
    // The seed comes first so the World is built with it (replay().seed); its rng state is overwritten.
    WorldConfig cfg = config;
    cfg.seed = in.u64();
    if (!in.ok()) return std::nullopt;
    std::optional<World> w(std::in_place, cfg);
    if (!w->configError().empty()) return std::nullopt; // #96: no state belongs to an inert World
    if (!w->readSnapshot(in) || !in.ok() || !in.atEnd()) return std::nullopt;
    return w;
}

bool World::readSnapshot(SnapshotReader& in) {
    in.require(in.u64() == replay_.dataHash);
    in.require(in.boolean() == (config_.grid != nullptr));
    in.require(in.u64() == gridHash_);
    in.require(in.boolean() == (config_.victory != nullptr));
    in.require(in.u64() == victoryHash_);
    in.require(in.boolean() == hasZones_);
    in.require(in.u64() == zonesHash_);
    in.require(in.u32() == buildings_.count());
    in.require(in.u64() == configFingerprint(config_));
    tick_ = in.u32();
    readRng(in, rng_);
    if (!in.ok()) return false;

    const std::size_t n = in.count(1);
    if (!in.require(n <= kMaxSoldiers)) return false; // #96: world.h's invariant, before anything is sized
    for (auto* v : {&posX_, &posY_, &goalX_, &goalY_, &headX_, &headY_, &speed_, &faceX_, &faceY_})
        in.arrayOf(*v, n);
    in.arrayOf(facing_, n);
    in.arrayOf(drives_, n);
    in.arrayOf(side_, n);        // #106
    in.arrayOf(immobilised_, n); // #149
    in.arrayOf(disarmed_, n);
    in.arrayOf(shakenUntil_, n);
    in.arrayOf(owner_, n);
    in.arrayOf(squadOf_, n);
    in.arrayOf(unitType_, n);
    in.arrayOf(hp_, n);
    in.arrayOf(weapon_, n);
    in.arrayOf(cooldown_, n);
    in.arrayOf(target_, n);
    in.arrayOf(lastShotTick_, n);
    in.arrayOf(lastShotSquad_, n);
    in.arrayOf(moved_, n);
    const std::size_t sides = in.count(8);
    spottedUntil_.assign(sides, {});
    for (auto& row : spottedUntil_)
        in.arrayOf(row, n);
    in.arrayOf(supp_, n);
    in.arrayOf(suppState_, n);
    in.arrayOf(lastSuppressedTick_, n);
    in.arrayOf(threatX_, n);
    in.arrayOf(threatY_, n);
    in.arrayOf(hasThreat_, n);
    in.arrayOf(coverX_, n);
    in.arrayOf(coverY_, n);
    in.arrayOf(hasCover_, n);
    in.arrayOf(slotBuilding_, n);
    in.arrayOf(slotX_, n);
    in.arrayOf(slotY_, n);
    in.arrayOf(slotFloor_, n);
    in.arrayOf(aboard_, n);
    in.array(halted_);
    in.array(reserved_);
    in.arrayOf(pendingDamage_, n);
    in.arrayOf(lastHitBy_, n);
    in.arrayOf(lastHitWeapon_, n);
    in.arrayOf(vdMarks_, n);
    // #1107: output-only scratch, empty between steps (world.h), so not in the file: only sized here.
    vdMarkContact_.assign(n, {});
    vdPenContact_.assign(n, {});
    in.arrayOf(pendingSupp_, n);
    in.arrayOf(pendingHasThreat_, n);
    in.arrayOf(pendingThreatX_, n);
    in.arrayOf(pendingThreatY_, n);
    in.array(deaths_);
    in.array(shooters_);
    in.arrayOf(speedFactor_, n);
    in.arrayOf(blocked_, n);
    in.arrayOf(spotSignature_, n);
    in.arrayOf(wounded_, n);
    in.arrayOf(dragging_, n);
    in.arrayOf(bearing_, n); // #1256
    in.arrayOf(carryPhase_, n);
    in.arrayOf(carryTick_, n);
    for (auto* v : {&gunX_, &gunY_, &guardX_, &guardY_}) // #928 (version 28)
        in.arrayOf(*v, n);
    in.arrayOf(guardMode_, n);
    if (!in.ok()) return false;
    climbs_.assign(n, WallClimb{});
    for (auto& climb : climbs_) {
        climb.direction = in.u8();
        if (!climb.active()) continue;
        climb.elapsed = in.u32();
        climb.duration = in.u32();
        climb.start = in.f32();
        if (!in.require(climb.direction <= 4 && climb.elapsed > 0 && climb.elapsed <= climb.duration &&
                        climb.duration <= 65535 && climb.start >= -kCellSizeM / 2 && climb.start < 0))
            return false;
    }
    if (!in.ok()) return false;

    const std::size_t nSquads = in.count(64);
    if (!in.require(nSquads <= kMaxSquads)) return false; // #96
    squads_.assign(nSquads, Squad{});
    for (Squad& s : squads_) {
        s.owner = in.u8();
        in.array(s.members);
        s.destination = in.vec2();
        s.moving = in.boolean();
        s.leader = in.u32();
        s.heading = in.vec2();
        s.formation = in.enumU8<Formation>(static_cast<std::uint8_t>(Formation::Column));
        in.array(s.slotOrder);
        s.broken = in.boolean();
        s.hasRunFrom = in.boolean();
        s.runFrom = in.vec2();
        in.array(s.path);
        s.pathNext = in.u32();
        s.pathTicket = in.u32();
        s.manoeuvre = in.enumU8<VehicleManoeuvre>(static_cast<std::uint8_t>(kVehicleManoeuvreCount - 1));
        s.manoeuvreDir = in.boolean() ? 1 : -1;
        s.manoeuvreSide = in.boolean() ? 1 : -1;
        s.manoeuvreLeft = in.f32();
        s.manoeuvreLegs = in.u8();
        s.backoffs = in.u8();
        s.pace = in.enumU8<MovePace>(static_cast<std::uint8_t>(kMovePaceCount - 1));
        s.fireMode = in.enumU8<FireMode>(static_cast<std::uint8_t>(kFireModeCount - 1));
        s.focusSquad = in.u32();
        s.fallingBack = in.boolean();
        s.hasCoverThreat = in.boolean();
        s.coverThreat = in.vec2();
        s.hasFinalHeading = in.boolean();
        s.finalHeading = in.vec2();
        s.coverRetryTick = in.u32();
        s.lastShotAt = in.u32();
        s.reactUntil = in.u32();
        s.contactPoint = in.vec2();
        s.contactTick = in.u32();
        s.hasContact = in.boolean();
        s.screenMoves = in.boolean();
        s.carry = in.boolean(); // #1256
        s.boundPhase = in.u8();
        s.boundTick = in.u32();
        s.boundFrom = in.vec2();
        s.missionActive = in.boolean();
        s.missionPoint = in.vec2();
        s.roundsLeft = in.u32();
        s.missionShell = in.enumU8<Shell>(static_cast<std::uint8_t>(kShellCount - 1));
        s.hasRanging = in.boolean();
        s.rangingPoint = in.vec2();
        s.rangedCount = in.u32();
        s.setUpTick = in.u32();
        s.packUntil = in.u32(); // #929 (version 29)
        s.hasLay = in.boolean();
        s.lay = in.vec2();
        s.smokeSource = in.enumU8<SmokeSource>(static_cast<std::uint8_t>(SmokeSource::Shell));
        s.smokeCharges = in.u32();
        s.smokeReadyTick = in.u32();
        s.garrisonState = in.enumU8<GarrisonState>(static_cast<std::uint8_t>(GarrisonState::Exiting));
        s.garrisonBuilding = in.u32();
        s.door = readCell(in);
        s.nextDoorTick = in.u32();
        s.garrisonStartTick = in.u32();
        s.exitOrder = in.enumU8<ExitOrder>(static_cast<std::uint8_t>(ExitOrder::Mount));
        s.exitTarget = in.vec2();
        s.exitPace = in.enumU8<MovePace>(static_cast<std::uint8_t>(kMovePaceCount - 1));
        s.exitFormation = in.enumU8<Formation>(static_cast<std::uint8_t>(Formation::Column));
        s.exitStarted = in.boolean();
        s.exitCarrier = in.u32();
        s.mountState = in.enumU8<MountState>(static_cast<std::uint8_t>(MountState::Dismounting));
        s.mountCarrier = in.u32();
        s.mountOrder = in.enumU8<ExitOrder>(static_cast<std::uint8_t>(ExitOrder::Mount));
        s.mountTarget = in.vec2();
        s.mountPace = in.enumU8<MovePace>(static_cast<std::uint8_t>(kMovePaceCount - 1));
        s.mountFormation = in.enumU8<Formation>(static_cast<std::uint8_t>(Formation::Column));
        s.mountNextCarrier = in.u32();
        s.mountStarted = in.boolean();
        s.nextRampTick = in.u32();
        s.breachCharges = in.u32();
        s.breachState = in.enumU8<BreachState>(static_cast<std::uint8_t>(BreachState::Placing));
        s.breachA = readCell(in);
        s.breachP = readCell(in);
        s.breachS = in.vec2();
        s.placeStart = in.u32();
        s.breachProgress = in.u32();
        s.breachPlacer = in.u32();
        if (!in.ok()) return false;
        // Indices the step follows without checks.
        for (const auto m : s.members)
            in.require(m < n);
        // slotOrder: empty or a permutation of members (updateFormations walks it unchecked). Each entry is a
        // valid soldier index on its own, and the sorted copies must match element for element (the same
        // multiset), so the check holds whatever `members` holds; `members` must also be strictly ascending
        // (as every spawn makes it), so neither list can repeat a soldier.
        for (std::size_t k = 1; k < s.members.size(); ++k)
            in.require(s.members[k - 1] < s.members[k]);
        if (!s.slotOrder.empty()) {
            for (const auto m : s.slotOrder)
                in.require(m < n);
            std::vector<std::uint32_t> sorted = s.slotOrder;
            std::sort(sorted.begin(), sorted.end());
            in.require(sorted == s.members);
        }
        in.require(s.leader < n || s.leader == kNoSoldier);
        in.require(s.pathNext <= s.path.size());
        // #547: a back-off exists only on a path (so only with a grid), and its count stops at the block
        // that fails the move.
        in.require(std::isfinite(s.manoeuvreLeft));
        in.require(std::isfinite(s.contactPoint.x) && std::isfinite(s.contactPoint.y)); // #836
        // #836: a reaction runs at most pause_s (schema maximum 10 s), or a group dash's own pause capped at
        // the same (#1365), from a tick already played, so a blob cannot freeze a squad until a far-off tick;
        // the shot and contact ticks lie in the past.
        in.require(s.reactUntil <= tick_ + kMaxReactTicks);
        in.require(s.lastShotAt == kNeverTick || s.lastShotAt <= tick_);
        in.require(s.contactTick <= tick_);
        // #929: packing up runs at most teardown_s (schema maximum 60 s = 1,200 ticks) from a tick already
        // played; a laid bearing is a unit vector, and only a squad whose first weapon is a listed indirect
        // one has a lay (mortarOfSquad() reads hasLay itself, so the second test is the whole check; it
        // bounds every index it reads, as this blob is not yet checked past this squad).
        in.require(s.packUntil <= tick_ + 60 * 20);
        in.require(!s.hasLay || (nearUnit(s.lay.x, s.lay.y) && mortarOfSquad(s) != nullptr));
        in.require(s.boundPhase <= 2 && std::isfinite(s.boundFrom.x) && std::isfinite(s.boundFrom.y)); // #837
        in.require(s.manoeuvre == VehicleManoeuvre::None ||
                   (s.moving && !s.path.empty() && s.pathTicket == 0));
        in.require(s.backoffs == 0 || !s.path.empty());
        in.require(s.backoffs <= config_.maxBackoffs);
        in.require(s.manoeuvreLegs <= std::max<std::uint8_t>(config_.kturnMaxLegs, 1));
        in.require(s.garrisonBuilding < buildings_.count() || s.garrisonBuilding == kNoBuilding);
        // Breaching (#448): the step follows the placer's index unchecked while Placing, and reads P's cell
        // centre (so P is a grid cell); a breach state exists only with breaching on (and so a grid).
        in.require(s.breachState == BreachState::None ||
                   (breachOn() && config_.grid && config_.grid->inBounds(s.breachP.x, s.breachP.y) &&
                    config_.grid->inBounds(s.breachA.x, s.breachA.y)));
        in.require(s.breachState == BreachState::Placing
                       ? s.breachPlacer < n &&
                             std::binary_search(s.members.begin(), s.members.end(), s.breachPlacer)
                       : s.breachPlacer == kNoSoldier);
    }
    for (const Squad& s : squads_) {
        in.require(s.focusSquad < nSquads || s.focusSquad == kNoSquad);
        // Transport (#400): every carrier index the step follows without checks names a one-soldier squad.
        for (const std::uint32_t c : {s.exitCarrier, s.mountCarrier, s.mountNextCarrier})
            in.require(c == kNoSquad || (c < nSquads && squads_[c].members.size() == 1));
        in.require((s.mountState == MountState::None) == (s.mountCarrier == kNoSquad));
    }
    in.require(halted_.size() == nSquads);
    const std::size_t nUnits = config_.data ? config_.data->units.size() : 0;
    const std::size_t nWeapons = config_.data ? config_.data->weapons.size() : 0;
    for (std::size_t i = 0; i < n && in.ok(); ++i) {
        in.require(squadOf_[i] < nSquads);
        in.require(unitType_[i] < nUnits || unitType_[i] == kNoUnitType);
        // #97: the "drives" flag is the unit's mobility, cached. chassisFor() and mobilityOf() read the unit
        // row of every soldier that has it set, so a save where the two disagree (a generic soldier or a
        // rifleman flagged as a vehicle) is refused here and never reaches them.
        const bool drives = unitType_[i] < nUnits && config_.data->units[unitType_[i]].drives();
        in.require(drives_[i] == (drives ? 1 : 0));
        in.require(side_[i] <= 1);
        // #928: the guard mode is 0 or 1, the gun and guard values are finite, and a guard exists only on a
        // soldier whose unit has a gun (nothing would ever read it). A gun yaw and a set guard are unit
        // vectors (turnToward() assumes it), to a tolerance well above float noise.
        in.require(guardMode_[i] <= 1 && std::isfinite(gunX_[i]) && std::isfinite(gunY_[i]) &&
                   std::isfinite(guardX_[i]) && std::isfinite(guardY_[i]));
        in.require(guardMode_[i] == 0 || isTurret(i));
        in.require(
            nearUnit(gunX_[i], gunY_[i])); // every soldier's gun is its spawn heading until a gun turns
        if (guardMode_[i] != 0) in.require(nearUnit(guardX_[i], guardY_[i]));
        in.require(wounded_[i] <= 1 &&
                   (wounded_[i] == 0 || hp_[i] <= 0)); // #839: a wounded man is a casualty
        // #839: a drag links a living man to a wounded one of his own squad, and no wounded man is dragged by
        // two (draggedBy_ is rebuilt from the links below).
        in.require(dragging_[i] == kNoSoldier || (dragging_[i] < n && hp_[i] > 0 && wounded_[dragging_[i]] &&
                                                  squadOf_[dragging_[i]] == squadOf_[i]));
        in.require(weapon_[i] < nWeapons || weapon_[i] == kNoWeapon);
        in.require(target_[i] < n || target_[i] == kNoTarget);
        in.require(suppState_[i] <= static_cast<std::uint8_t>(SuppressionState::Pinned));
        in.require(slotBuilding_[i] < buildings_.count() || slotBuilding_[i] == kNoBuilding);
        in.require(lastShotSquad_[i] < nSquads || lastShotSquad_[i] == kNoSquad);
        in.require(lastHitBy_[i] < n || lastHitBy_[i] == kNoTarget);
        in.require(lastHitWeapon_[i] < nWeapons || lastHitWeapon_[i] == kNoWeapon);
        // #1256 (crossing.md 5.5): a wounded man stays aboard after his squad dismounts, so his seat need not
        // be his squad's mount carrier.
        in.require(aboard_[i] == kNoSquad ||
                   (aboard_[i] < nSquads && squadOf_[i] < nSquads &&
                    squads_[aboard_[i]].members.size() == 1 &&
                    (wounded_[i] != 0 || squads_[squadOf_[i]].mountCarrier == aboard_[i])));
        // #1256: a carry links a living man who drags nobody to a wounded man of his own squad on foot, with
        // a phase (none exactly when there is no link) and a lift tick not in the future (0 unless lifting or
        // carrying).
        const auto phase = static_cast<CarryPhase>(carryPhase_[i]);
        in.require(carryPhase_[i] <= static_cast<std::uint8_t>(CarryPhase::Carrying) &&
                   (bearing_[i] == kNoSoldier) == (phase == CarryPhase::None) && carryTick_[i] <= tick_ &&
                   (carryTick_[i] == 0 || phase == CarryPhase::Lifting || phase == CarryPhase::Carrying));
        in.require(bearing_[i] == kNoSoldier ||
                   (bearing_[i] < n && hp_[i] > 0 && dragging_[i] == kNoSoldier && wounded_[bearing_[i]] &&
                    squadOf_[bearing_[i]] == squadOf_[i] && aboard_[bearing_[i]] == kNoSquad));
    }
    for (const auto* v : {&deaths_, &shooters_})
        for (const auto i : *v)
            in.require(i < n);
    in.require(spottedUntil_.size() <= 256); // one row per PlayerId at most
    // #839: the reverse drag link, rebuilt. Drags need a drills block and a grid, and no man is dragged
    // twice.
    draggedBy_.assign(n, kNoSoldier);
    for (std::uint32_t i = 0; i < n && in.ok(); ++i) {
        if (dragging_[i] == kNoSoldier) continue;
        in.require(rules_ && rules_->drills.enabled && config_.grid &&
                   draggedBy_[dragging_[i]] == kNoSoldier);
        if (in.ok()) draggedBy_[dragging_[i]] = i;
    }
    // #1256: the reverse carry link, rebuilt. Carries need a casevac block, and no man is carried twice or
    // carried and dragged at once.
    carriedBy_.assign(n, kNoSoldier);
    for (std::uint32_t i = 0; i < n && in.ok(); ++i) {
        if (bearing_[i] == kNoSoldier) continue;
        in.require(rules_ && rules_->casevac.enabled && carriedBy_[bearing_[i]] == kNoSoldier &&
                   draggedBy_[bearing_[i]] == kNoSoldier);
        if (in.ok()) carriedBy_[bearing_[i]] = i;
    }
    if (!in.ok()) return false;

    readCommands(in, pending_);
    readCommands(in, replay_.commands);

    // Building damage: the states rebuild floors, capacity and ruin cells (19.4, 19.6). The World was built
    // from the same config, so a saved state is never below the constructed one.
    std::vector<std::int32_t> damage, state;
    in.arrayOf(damage, bldDamage_.size());
    in.arrayOf(state, bldState_.size());
    in.arrayOf(lastFirer_, bldDamage_.size());
    in.arrayOf(lastWeapon_, bldDamage_.size());
    for (std::size_t b = 0; b < lastFirer_.size(); ++b)
        in.require((lastFirer_[b] < n || lastFirer_[b] == kNoSoldier) &&
                   (lastWeapon_[b] < nWeapons || lastWeapon_[b] == kNoWeapon));
    if (!in.ok()) return false;
    for (std::size_t b = 0; b < state.size(); ++b) {
        if (state[b] == bldState_[b]) continue;
        if (!in.require(damageOn() && state[b] > bldState_[b] &&
                        state[b] <= static_cast<std::int32_t>(BuildingDamageState::Ruined)))
            return false;
        setBuildingState(static_cast<std::uint32_t>(b), state[b]);
    }
    bldDamage_ = std::move(damage);

    // Faces: the flag must match the config; each building's face count is the polygon's, its points within
    // the cap, fallenHalf a half that exists and set exactly from state 3 on (a building in state 3 has had a
    // half fall; state 4 may have come from state 2 with none). The holed flags follow from the points.
    if (!in.require(in.boolean() == facesOn_)) return false;
    if (facesOn_)
        for (std::size_t b = 0; b < bldFace_.size(); ++b) {
            const std::size_t nFaces = in.count(4);
            if (!in.require(nFaces == bldFace_[b].size())) return false;
            for (std::size_t f = 0; f < nFaces; ++f) {
                const std::int32_t points = in.i32();
                if (!in.require(points >= 0 && points <= rules_->destruction.maxPoints)) return false;
                bldFace_[b][f] = points;
                bldFaceHoled_[b][f] =
                    points >= rules_->destruction.faceHoledPoints && rules_->destruction.faceHoledPoints > 0;
            }
            bldFallen_[b] = in.u8();
            if (!in.require(bldFallen_[b] <= kHalfHigh && (bldFallen_[b] == 0 || bldState_[b] >= 3) &&
                            (bldState_[b] != 3 || bldFallen_[b] != 0)))
                return false;
        }

    // Destruction v2 (#848): the flag must match the config. Each building's counts are the static ones
    // (facade cells x floors sections, one roof cell per cell, one storey point per floor), every point
    // within the cap, a state no higher than its points reach (a ruin's stay frozen below), u within the bay
    // (20 decimetres), standing between 1 and the static floors. Each value is checked before it is stored;
    // the floors and capacity then follow from the state and the storeys standing.
    if (!in.require(in.boolean() == sectionsOn_)) return false;
    if (sectionsOn_) {
        const DestructionV2Rules& v = rules_->destructionV2;
        const std::int32_t maxP = rules_->destruction.maxPoints;
        for (std::size_t b = 0; b < sections_.size(); ++b) {
            const BuildingInfo& info = buildings_[std::uint32_t(b)];
            const bool ruin = bldState_[b] == static_cast<std::int32_t>(BuildingDamageState::Ruined);
            if (!in.require(in.count(6) == sections_[b].size())) return false;
            for (SectionState& s : sections_[b]) {
                const std::int32_t points = in.i32();
                const std::uint8_t st = in.u8(), u = in.u8();
                const std::uint8_t reach =
                    points >= v.sectionBreachedPoints ? 2 : (points >= v.sectionHoledPoints ? 1 : 0);
                // The destruction step raises every state to what its points reach, so between steps a
                // building that is not a ruin has state == reach; a ruin keeps the states it had (4).
                if (!in.require(points >= 0 && points <= maxP && (ruin ? st <= reach : st == reach) &&
                                u <= 20))
                    return false;
                s.points = points;
                s.state = st;
                s.u = u;
            }
            if (!in.require(in.count(5) == roofs_[b].size())) return false;
            for (RoofCell& r : roofs_[b]) {
                const std::int32_t points = in.i32();
                const std::uint8_t st = in.u8();
                const std::uint8_t reach =
                    points >= v.roofOpenPoints ? 2 : (points >= v.roofHoledPoints ? 1 : 0);
                if (!in.require(points >= 0 && points <= maxP && (ruin ? st <= reach : st == reach)))
                    return false;
                r.points = points;
                r.state = st;
            }
            std::vector<std::int32_t> fp;
            in.arrayOf(fp, floorPts_[b].size());
            if (!in.ok()) return false;
            for (const std::int32_t p : fp)
                if (!in.require(p >= 0 && p <= maxP)) return false;
            floorPts_[b] = std::move(fp);
            const std::int32_t standing = in.i32();
            const std::uint32_t revision = in.u32();
            if (!in.require(standing >= 1 && standing <= info.floors)) return false;
            standing_[b] = standing;
            bldRevision_[b] = revision;
            if (standing != info.floors &&
                bldState_[b] != static_cast<std::int32_t>(BuildingDamageState::Ruined))
                applyFloors(std::uint32_t(b));
        }
        // Ground (#851, version 25): groundRevision rises at most once per tick, so it cannot exceed the
        // saved tick. The rubble spill is derived from the states and fallen halves loaded above.
        // `this` is a World just built from the same config, so its grid holds no spill yet (the saved
        // building states and fallen halves above are what applySpill reads); the crater layers come with the
        // cell table below, each cell settled once more then.
        groundRev_ = in.u32();
        if (!in.require(groundRev_ <= tick_)) return false;
        for (std::uint32_t b = 0; b < sections_.size(); ++b)
            applySpill(b);
        // Ram (#849): a ram is one vehicle's, on a building of the map whose bay c_t is a facade cell and
        // whose approach cell A is one of its door cells (the step follows both unchecked); a squad with no
        // ram has the empty values.
        for (Squad& s : squads_) {
            const auto ramSt = in.enumU8<RamState>(static_cast<std::uint8_t>(RamState::Landing));
            const std::uint32_t building = in.u32();
            const CellXY bay = readCell(in), approach = readCell(in);
            if (!in.ok()) return false;
            if (ramSt == RamState::None) {
                if (!in.require(building == kNoBuilding && bay == CellXY{} && approach == CellXY{}))
                    return false;
            } else {
                if (!in.require(s.members.size() == 1 && building < buildings_.count())) return false;
                const BuildingInfo& info = buildings_[building];
                const std::uint32_t face = faceOfFacadeCell(info, bay);
                if (!in.require(facadeRank(info, bay) != kNoFace && face != kNoFace &&
                                face < info.faceBays.size() && face < info.faceNormal.size() &&
                                std::find(info.doors.begin(), info.doors.end(), approach) !=
                                    info.doors.end()))
                    return false;
            }
            s.ramState = ramSt;
            s.ramBuilding = building;
            s.ramBay = bay;
            s.ramApproach = approach;
        }
        // Hand grenades (#850): a squad has at most per_squad left; a ready tick is at most one cooldown past
        // the saved tick; a grenade in the air is one soldier's (at most one each), on a building of the map,
        // on a storey it can be thrown at, landing between the saved tick and one delay after it, at a finite
        // point on the map (the centre of a cell of the building if it went in).
        const DestructionV2Rules::Grenade& gr = rules_->destructionV2.grenade;
        for (Squad& s : squads_) {
            s.grenades = in.u32();
            if (!in.require(s.grenades <= std::uint32_t(gr.perSquad))) return false;
        }
        in.arrayOf(grenadeReady_, n);
        if (!in.ok()) return false;
        const Tick cooldownTicks =
            Tick(std::max<long>(1, std::lround(gr.cooldownS * Scalar(kTicksPerSecond))));
        const Tick delayTicks = Tick(std::max<long>(1, std::lround(gr.delayS * Scalar(kTicksPerSecond))));
        for (const Tick t : grenadeReady_)
            if (!in.require(t <= tick_ + cooldownTicks)) return false;
        const std::size_t nAir = in.count(4 + 4 + 8 + 4 + 1 + 4);
        if (!in.require(nAir <= n)) return false;
        grenadesAir_.assign(nAir, GrenadeInFlight{});
        std::vector<std::uint8_t> thrown(n, 0);
        for (GrenadeInFlight& g : grenadesAir_) {
            g.thrower = in.u32();
            g.building = in.u32();
            g.at = in.vec2();
            g.storey = in.i32();
            g.in = in.boolean();
            g.landTick = in.u32();
            if (!in.ok()) return false;
            if (!in.require(grenadeOn() && g.thrower < n && thrown[g.thrower] == 0 &&
                            g.building < buildings_.count() && g.storey >= 0 && g.storey <= gr.maxFloor &&
                            g.storey < buildings_[g.building].floors && g.landTick >= tick_ &&
                            g.landTick <= tick_ + delayTicks && std::isfinite(g.at.x) &&
                            std::isfinite(g.at.y) && onMap(g.at)))
                return false;
            thrown[g.thrower] = 1;
            if (g.in && !in.require(buildingAt(cellOf(g.at)) == std::optional<std::uint32_t>(g.building)))
                return false;
        }
    }

    // Building fire (#1036): the flag must match the config. Per building F within 0..max_points, and below
    // ignite_points while a building that burns is not lit (the fire step lights it on the tick F gets
    // there); t_i -1 or a tick before the saved one, -1 for a class that never burns; the cause -1, or (lit
    // by spread) another building that was lit before it, and -1 while not ignited.
    if (!in.require(in.boolean() == fireOn_)) return false;
    if (fireOn_) {
        const std::size_t nb = fireF_.size();
        std::vector<std::int32_t> f, t, cause;
        in.arrayOf(f, nb);
        in.arrayOf(t, nb);
        in.arrayOf(cause, nb);
        if (!in.ok()) return false;
        for (std::size_t b = 0; b < nb; ++b) {
            const bool lit = t[b] >= 0;
            if (!in.require(f[b] >= 0 && f[b] <= rules_->destruction.maxPoints && t[b] >= -1 &&
                            std::int64_t(t[b]) < std::int64_t(tick_) &&
                            (!lit || fireClass_[b] != FireClass::None) &&
                            (lit || fireClass_[b] == FireClass::None ||
                             f[b] < rules_->buildingFire.cls(fireClass_[b]).ignitePoints) &&
                            cause[b] >= -1 && cause[b] < std::int32_t(nb) && (lit || cause[b] == -1) &&
                            (cause[b] == -1 || (std::size_t(cause[b]) != b && t[std::size_t(cause[b])] >= 0 &&
                                                t[std::size_t(cause[b])] < t[b]))))
                return false;
        }
        fireF_ = std::move(f);
        fireT_ = std::move(t);
        fireCause_ = std::move(cause);
    }

    // Breaching (#448, engineers.md 12): the charge list, then the breach list, whose gaps are re-applied to
    // the World's own grid (each gap cell: no feature, costs from its terrain; one cost refresh) before the
    // path queue or anything else reads it. A gap cell must still be a wall or a hedge of the map as built:
    // no two gaps share a cell, and a ruin's cells are never one.
    const std::size_t nCharges = in.count(8 + 4 + 1 + 4 + 4 + 4);
    if (!in.require(nCharges == 0 || breachOn())) return false;
    charges_.assign(nCharges, PlacedCharge{});
    for (PlacedCharge& c : charges_) {
        c.aim = readCell(in);
        c.building = in.u32();
        c.owner = in.u8();
        c.firer = in.u32();
        c.squad = in.u32();
        c.blastTick = in.u32();
        in.require(c.firer < n && c.squad < nSquads &&
                   (c.building < buildings_.count() || c.building == kNoBuilding) && config_.grid &&
                   config_.grid->inBounds(c.aim.x, c.aim.y));
    }
    const std::size_t nGaps = in.count(8 + 8);
    if (!in.require(nGaps == 0 || (breachOn() && ownGrid_))) return false;
    breaches_.assign(nGaps, BreachGap{});
    for (BreachGap& g : breaches_) {
        g.aim = readCell(in);
        const std::size_t nCells = in.count(8);
        g.cells.assign(nCells, CellXY{});
        for (CellXY& c : g.cells)
            c = readCell(in);
        if (!in.require(nCells > 0)) return false;
        for (const CellXY c : g.cells) {
            const Feature f = ownGrid_->inBounds(c.x, c.y)
                                  ? ownGrid_->featureAt(std::uint32_t(c.x), std::uint32_t(c.y))
                                  : Feature::None;
            if (!in.require(f == Feature::Wall || f == Feature::Hedge)) return false;
            clearGapCell(c);
        }
    }
    if (nGaps > 0) paths_->finder().refreshCosts();

    // Props: the points and states, whose rows are re-applied to the World's own grid (a state never drops
    // below the one the map started the prop in).
    if (!in.require(in.boolean() == propsOn())) return false;
    if (propsOn()) {
        const std::size_t nProps = in.count(12);
        if (!in.require(nProps == props_.size())) return false;
        bool any = false;
        for (std::uint32_t p = 0; p < nProps; ++p) {
            const std::int32_t points = in.i32(), savedState = in.i32();
            const Tick stateTick = in.u32();
            const auto& states = rules_->destruction.cls(propInfo_[p].cls).states;
            if (!in.require(points >= 0 && points <= rules_->destruction.maxPoints &&
                            savedState >= props_[p].state && savedState < std::int32_t(states.size()) &&
                            stateTick <= tick_))
                return false;
            props_[p].points = points;
            if (savedState != props_[p].state) {
                setPropState(p, savedState);
                any = true;
            }
            props_[p].stateTick = stateTick;
        }
        if (any) paths_->finder().refreshCosts();
    }

    // Destruction cells: the table, each entry checked against the cell it names (a line entry on a cell the
    // map made a line of that class, a forest entry on forest terrain, no duplicates, sorted, no state past
    // the class's last or its gone state), then its rows re-applied to the World's own grid. This table
    // replaces whatever the gap cells loaded above entered (clearGapCell makes the same gone entries, and the
    // saved table holds them).
    if (!in.require(in.boolean() == cellsOn_)) return false;
    if (cellsOn_) {
        const std::size_t nEntries = in.count(13);
        const DestructionRules& d = rules_->destruction;
        const std::size_t cells = std::size_t(config_.grid->width()) * config_.grid->height();
        if (!in.require(nEntries <= cells * kDestructionClassCount)) return false; // a gap may pass the cap
        std::vector<CellDamage> table;
        table.reserve(nEntries);
        for (std::size_t k = 0; k < nEntries; ++k) {
            CellDamage e;
            e.cell = in.u32();
            const std::uint8_t cls = in.u8();
            e.state = in.i32();
            e.points = in.i32();
            if (!in.require(e.cell < cells && cls >= std::uint8_t(DestructionClass::Fence) &&
                            cls <= std::uint8_t(DestructionClass::Ground)))
                return false;
            e.cls = static_cast<DestructionClass>(cls);
            const bool line = e.cls == DestructionClass::Fence || e.cls == DestructionClass::Hedge ||
                              e.cls == DestructionClass::Wall;
            const std::int32_t top =
                line ? std::max(std::int32_t(d.cls(e.cls).states.size()) - 1, goneState(e.cls))
                     : std::int32_t(d.cls(e.cls).states.size()) - 1;
            const bool placed =
                line ? cellLine_[e.cell] == cls
                     : (e.cls == DestructionClass::Ground ||
                        ownGrid_->terrainAt(e.cell % ownGrid_->width(), e.cell / ownGrid_->width()) ==
                            TerrainClass::Forest);
            if (!in.require(placed && e.state >= 0 && e.state <= top && e.points >= 0 &&
                            e.points <= d.maxPoints &&
                            (table.empty() || table.back().cell < e.cell ||
                             (table.back().cell == e.cell && table.back().cls < e.cls))))
                return false;
            table.push_back(e);
        }
        cellDamage_ = std::move(table);
        for (std::size_t k = 0; k < cellDamage_.size(); ++k)
            if (k == 0 || cellDamage_[k].cell != cellDamage_[k - 1].cell) {
                const std::uint32_t w = ownGrid_->width(), cell = cellDamage_[k].cell;
                settleCell({std::int32_t(cell % w), std::int32_t(cell / w)});
            }
        if (nEntries > 0) paths_->finder().refreshCosts();
    }

    // Lone trees: each tree checked against the rules (a fall direction exactly from the snapped state on, a
    // trunk that is the walk's prefix along it from the tree's own cell, no longer than its height allows, on
    // cells free of other features and of other trunks), then its trunk laid on the World's own grid.
    if (!in.require(in.boolean() == treesOn())) return false;
    if (treesOn()) {
        const std::size_t nTrees = in.count(13);
        if (!in.require(nTrees == trees_.size())) return false;
        const DestructionRules& d = rules_->destruction;
        const auto& states = d.cls(DestructionClass::Tree).states;
        bool any = false;
        for (std::uint32_t t = 0; t < nTrees; ++t) {
            TreeState ts;
            ts.points = in.i32();
            ts.state = in.i32();
            ts.dir = in.i32();
            ts.cleared = in.boolean();
            const std::size_t nTrunk = in.count(8);
            const bool fallen = ts.state >= d.treeSnapped;
            const auto maxCells = std::size_t(
                std::max<std::int32_t>(1, std::int32_t(std::ceil(treeInfo_[t].heightM / kCellSizeM))));
            if (!in.require(ts.points >= 0 && ts.points <= d.maxPoints && ts.state >= 0 &&
                            ts.state < std::int32_t(states.size()) && (ts.dir >= 0) == fallen &&
                            ts.dir <= 7 && nTrunk <= maxCells && (!ts.cleared || (fallen && nTrunk == 0)) &&
                            (fallen || nTrunk == 0)))
                return false;
            for (std::size_t k = 0; k < nTrunk; ++k) {
                const CellXY c = readCell(in);
                const CellXY want{treeInfo_[t].cell.x + fallStep(ts.dir).x * std::int32_t(k),
                                  treeInfo_[t].cell.y + fallStep(ts.dir).y * std::int32_t(k)};
                const std::size_t at = std::size_t(c.y) * ownGrid_->width() + std::size_t(c.x);
                if (!in.require(c == want && ownGrid_->inBounds(c.x, c.y) && trunkOwner_[at] == kNoTree &&
                                ownGrid_->featureAt(std::uint32_t(c.x), std::uint32_t(c.y)) == Feature::None))
                    return false;
                trunkOwner_[at] = t;
                ts.trunk.push_back(c);
            }
            trees_[t] = std::move(ts);
        }
        for (std::uint32_t t = 0; t < nTrees; ++t) {
            const TreeState& ts = trees_[t];
            if (ts.trunk.empty()) continue;
            for (const CellXY c : ts.trunk) {
                ownGrid_->setFeature(std::uint32_t(c.x), std::uint32_t(c.y), trunkFeature(t));
                settleCell(c);
            }
            any = true;
        }
        if (any) paths_->finder().refreshCosts();
    }
    // Vehicle wrecks (#1335, wrecks.md 8.2): each value checked before it is stored, the load refused at the
    // first bad one: a hulk when the block is off; a vehicle that is not a vehicle's soldier index, or listed
    // twice; a stage that is not 0 or 1; a stage tick after the saved tick, or for a burning hulk more than
    // burn_s before it; more than 25 cells; a cell off the grid or owned by an earlier hulk. Then, after the
    // grid's other layers (lines, craters, ruins, props, trees: above), the owner table and each cell as the
    // hulk step writes it, and one path refresh.
    {
        const std::size_t nHulks = in.count(17); // a hulk with no cell: u32, u8, u32 and a 64-bit count
        // A save with hulks under rules without them is refused first by the header (`in.require(in.u64() ==
        // replay_.dataHash);` then `if (!in.ok()) return false;`: the hulks block is in the data hash). This
        // check stays because the cell loop below indexes hulkOwner_, which is empty when hulks are off.
        if (!in.require(nHulks == 0 || hulksOn_)) return false;
        std::vector<Hulk> list;
        for (std::size_t k = 0; k < nHulks; ++k) {
            Hulk hk;
            hk.vehicle = in.u32();
            if (!in.require(hk.vehicle < n && armoured(hk.vehicle))) return false;
            for (const Hulk& e : list)
                if (!in.require(e.vehicle != hk.vehicle)) return false;
            const std::uint8_t stage = in.u8();
            if (!in.require(stage <= static_cast<std::uint8_t>(HulkStage::Burning))) return false;
            hk.stage = static_cast<HulkStage>(stage);
            hk.stageTick = in.u32();
            if (!in.require(hk.stageTick <= tick_)) return false;
            if (!in.require(hk.stage != HulkStage::Burning || tick_ - hk.stageTick <= hulkBurnTicks_))
                return false;
            const std::size_t nCells = in.count(8);
            if (!in.require(nCells <= 25)) return false;
            for (std::size_t j = 0; j < nCells; ++j) {
                const CellXY c = readCell(in);
                if (!in.require(ownGrid_->inBounds(c.x, c.y))) return false;
                const std::size_t at = std::size_t(c.y) * ownGrid_->width() + std::size_t(c.x);
                if (!in.require(hulkOwner_[at] == kNoHulk)) return false;
                hulkOwner_[at] = static_cast<std::uint32_t>(list.size());
                hk.cells.push_back(c);
            }
            list.push_back(std::move(hk));
        }
        hulks_ = std::move(list);
        bool any = false;
        for (const Hulk& k : hulks_)
            for (const CellXY c : k.cells) {
                writeHulkCell(c);
                any = true;
            }
        if (any) paths_->finder().refreshCosts();
    }
    groundDirty_ = false; // the layers above were settled from the saved state: no offset changed this tick

    if (!in.require(in.boolean() == paths_.has_value())) return false;
    if (paths_ && !paths_->load(in)) return false;

    const std::size_t nPoints = in.count(13);
    if (!in.require(nPoints == points_.size())) return false;
    for (PointStatus& p : points_) {
        p.meter = in.i32();
        p.owner = in.enumU8<PointOwner>(static_cast<std::uint8_t>(PointOwner::B));
        p.presentA = in.u32();
        p.presentB = in.u32();
    }
    tickets_[0] = in.u32();
    tickets_[1] = in.u32();
    outcome_.state = in.enumU8<MatchState>(static_cast<std::uint8_t>(MatchState::Draw));
    outcome_.winner = in.u8();
    outcome_.reason = in.enumU8<MatchEndReason>(static_cast<std::uint8_t>(MatchEndReason::WoundedLost));
    outcome_.endTick = in.u32();
    // #1255 (PR #1274 review): a reason only its own mode can set. Annihilation and tickets end a victory
    // match; crossed, vehicle_lost and wounded_lost end a crossing; time ends either.
    {
        const MatchEndReason why = outcome_.reason;
        const bool crossingReason = why == MatchEndReason::Crossed || why == MatchEndReason::VehicleLost ||
                                    why == MatchEndReason::WoundedLost;
        const bool victoryReason = why == MatchEndReason::Annihilation || why == MatchEndReason::Tickets;
        if (!in.require(!(crossingReason && !config_.crossing) && !(victoryReason && !config_.victory)))
            return false;
    }
    // #1255: one entry per listed wounded man of the config this World was built with. A state is set after
    // the tick counter moves (tick() >= 1), never later than the saved tick, and a pending man has tick 0.
    if (!in.require(in.count(5) == crossingWounded_.size())) return false;
    for (CrossingWoundedStatus& w : crossingWounded_) {
        w.state = in.enumU8<CrossingWoundedState>(static_cast<std::uint8_t>(CrossingWoundedState::Lost));
        w.tick = in.u32();
        if (!in.require((w.state == CrossingWoundedState::Pending) == (w.tick == 0) && w.tick <= tick_))
            return false;
    }

    nextRoundId_ = in.u32();
    const std::size_t nRounds = in.count(38);
    rounds_.assign(nRounds, RoundInFlight{});
    for (RoundInFlight& r : rounds_) {
        r.id = in.u32();
        r.owner = in.u8();
        r.squad = in.u32();
        r.firer = in.u32();
        r.weapon = in.u32();
        r.impact = in.vec2();
        r.landTick = in.u32();
        r.rangingPoint = in.vec2();
        r.shell = in.enumU8<Shell>(static_cast<std::uint8_t>(kShellCount - 1));
        in.require(r.weapon < nWeapons && r.firer < n && r.squad < nSquads);
    }
    // Missiles in flight (#384, vehicles.md 10.5): each names two soldiers and a weapon that has a
    // missiles.weapons row (the impact step reads that row unchecked), with a finite launch point and hit
    // chance.
    const std::size_t nMissiles = in.count(kMissileBytes);
    missiles_.assign(nMissiles, MissileInFlight{});
    for (MissileInFlight& m : missiles_) {
        m.shooter = in.u32();
        m.target = in.u32();
        m.weapon = in.u32();
        m.launch = in.vec2();
        m.elevated = in.boolean();
        m.hitChance = in.f32();
        m.impactTick = in.u32();
        if (!in.require(m.shooter < n && m.target < n && weaponMissile(m.weapon) &&
                        std::isfinite(m.launch.x) && std::isfinite(m.launch.y) && std::isfinite(m.hitChance)))
            return false;
    }
    // Smoke reflexes (#385, vehicles.md 10.6): each names a squad (the reflex step indexes squads_ with it);
    // at most one per squad. A point that is not finite is refused here; one outside the map just fails the
    // salvo's own check when the reflex fires. (Tables without the missiles block never get this far: their
    // data hash differs from that of any World that scheduled a reflex.)
    const std::size_t nReflexes = in.count(kReflexBytes);
    reflexes_.assign(nReflexes, SmokeReflex{});
    for (std::size_t k = 0; k < nReflexes; ++k) {
        SmokeReflex& r = reflexes_[k];
        r.squad = in.u32();
        r.toward = in.vec2();
        r.tick = in.u32();
        if (!in.require(r.squad < nSquads && std::isfinite(r.toward.x) && std::isfinite(r.toward.y)))
            return false;
        for (std::size_t j = 0; j < k; ++j)
            if (!in.require(reflexes_[j].squad != r.squad)) return false;
    }
    nextCloudId_ = in.u32();
    const std::size_t nClouds = in.count(37);
    clouds_.assign(nClouds, SmokeCloud{});
    for (SmokeCloud& c : clouds_) {
        c.id = in.u32();
        c.source = in.enumU8<SmokeSource>(static_cast<std::uint8_t>(SmokeSource::Dust)); // #1036, #939
        // #939: a Dust cloud only with the blast_dust block (the only maker, landRound, needs a dustRule).
        if (!in.require(c.source != SmokeSource::Dust || (rules_ && rules_->blastDust.present))) return false;
        c.weapon = in.u32();
        c.centre = readCell(in);
        c.startTick = in.u32();
        c.rc = in.u32();
        c.buildTicks = in.u32();
        c.lifeTicks = in.u32();
        c.fadeTicks = in.u32();
    }
    in.array(smokeSet_);
    std::fill(smokeLayer_.begin(), smokeLayer_.end(), Scalar(0));
    // A density is a cloud's d(a): finite, in [0, 1] (#939, checked for the smoke layer too).
    const auto density = [](Scalar d) { return std::isfinite(d) && d >= 0 && d <= 1; };
    for (const auto c : smokeSet_) {
        const Scalar d = in.f32();
        if (!in.require(c < smokeLayer_.size() && density(d))) return false;
        smokeLayer_[c] = d;
    }
    // #939: the dust block is there exactly when this World has the dust layer, which the blast_dust block
    // and a grid decide; the save's data hash (blast_dust is in it only when present) and grid flag were
    // checked equal to this World's at the top of readSnapshot, so no flag of its own. smokeSet_ is checked
    // above.
    if (!dustLayer_.empty()) {
        std::fill(dustLayer_.begin(), dustLayer_.end(), Scalar(0));
        std::fill(seenLayer_.begin(), seenLayer_.end(), Scalar(0));
        for (const auto c : smokeSet_) {
            const Scalar d = in.f32();
            if (!in.require(density(d))) return false;
            dustLayer_[c] = d;
            seenLayer_[c] = std::max(smokeLayer_[c], d);
        }
    }
    return in.ok();
}

// ---- Commander -----------------------------------------------------------------------------------------

void Commander::save(SnapshotWriter& out) const {
    out.u8(player_);
    out.u64(levelFingerprint(level_));
    writeRng(out, rng_);
    out.count(memo_.size());
    for (const Memo& m : memo_) {
        out.boolean(m.owned);
        out.u8(static_cast<std::uint8_t>(m.job));
        out.u32(m.point);
        out.boolean(m.hasLastMove);
        out.vec2(m.lastGoal);
        out.u8(static_cast<std::uint8_t>(m.lastPace));
        out.u32(m.lastCmdTick);
        out.boolean(m.faced);
        out.u32(m.lastReface); // #929 (version 29)
        out.boolean(m.running);
        out.u32(m.restUntil);
        out.boolean(m.smoked);
        out.u32(m.rider);
        out.u32(m.pairedAt);
        out.boolean(m.rideDone);
        out.boolean(m.breachSent); // #449 (version 9)
        out.u32(m.sentCharges);
        out.u32(m.noBreachUntil);
        out.u32(m.garrisonBuilding); // #1061 (version 32)
        out.u32(m.garrisonPoint);
        out.vec2(m.garrisonT);
        out.boolean(m.garrisonEntered);
        out.boolean(m.garrisonFaced);
        out.u32(m.noGarrisonUntil);
    }
    out.count(points_.size());
    for (const PointMemo& p : points_) {
        out.boolean(p.seen);
        out.i32(p.lastMeter);
        out.boolean(p.threatened);
        out.u32(p.clearSince);
    }
    const auto writeContacts = [&](const std::vector<AiContact>& v) {
        out.count(v.size());
        for (const AiContact& c : v) {
            out.u32(c.squad);
            out.vec2(c.pos);
            out.u32(c.men);
            out.boolean(c.vehicle);
            out.u32(c.seen);
        }
    };
    writeContacts(contacts_);
    out.boolean(plan_.active);
    out.u32(plan_.target);
    out.u8(static_cast<std::uint8_t>(plan_.phase));
    out.vec2(plan_.stage);
    out.vec2(plan_.u);
    out.vec2(plan_.v);
    out.u32(plan_.firstArrival);
    out.u64(commandsIssued_);
    out.boolean(done_);
    out.u32(number_);
    out.u32(made_);
    out.array(scope_);
    out.u8(static_cast<std::uint8_t>(task_));
    out.u32(taskPoint_);
    out.vec2(g0_);
    out.boolean(hasHoldDir_);
    out.vec2(holdDir_);
    out.boolean(dissolved_);
    writeCommands(out, outbox_);
    // The read API as of the last think (section 9), so the debug overlay is unchanged right after a load.
    out.count(intent_.squads.size());
    for (const AiSquadIntent& s : intent_.squads) {
        out.u32(s.squad);
        out.u8(static_cast<std::uint8_t>(s.job));
        out.u32(s.point);
        out.u8(static_cast<std::uint8_t>(s.phase));
        out.boolean(s.hasGoal);
        out.vec2(s.goal);
        out.boolean(s.resting);
        out.u32(s.building); // #1061 (version 32)
    }
    out.boolean(intent_.plan.active);
    out.u32(intent_.plan.target);
    out.u8(static_cast<std::uint8_t>(intent_.plan.phase));
    out.vec2(intent_.plan.stage);
    out.vec2(intent_.plan.dir);
    out.u32(intent_.plan.firstArrival);
    writeContacts(intent_.contacts);
    out.u8(static_cast<std::uint8_t>(intent_.standing));
}

std::optional<Commander> Commander::load(SnapshotReader& in, const AiLevel& level) {
    const PlayerId player = in.u8();
    in.require(in.u64() == levelFingerprint(level));
    if (!in.ok()) return std::nullopt;
    Commander c(player, level, 0);
    readRng(in, c.rng_);
    constexpr auto kMaxJob = static_cast<std::uint8_t>(AiJob::Idle);
    constexpr auto kMaxPhase = static_cast<std::uint8_t>(AiPhase::Assault);
    c.memo_.assign(in.count(36),
                   Memo{}); // 36 = the fewest bytes one Memo entry takes (a sanity bound, not a cap)
    for (Memo& m : c.memo_) {
        m.owned = in.boolean();
        m.job = in.enumU8<AiJob>(kMaxJob);
        m.point = in.u32();
        m.hasLastMove = in.boolean();
        m.lastGoal = in.vec2();
        m.lastPace = in.enumU8<MovePace>(static_cast<std::uint8_t>(kMovePaceCount - 1));
        m.lastCmdTick = in.u32();
        m.faced = in.boolean();
        m.lastReface = in.u32(); // #929 (version 29)
        m.running = in.boolean();
        m.restUntil = in.u32();
        m.smoked = in.boolean();
        m.rider = in.u32();
        m.pairedAt = in.u32();
        m.rideDone = in.boolean();
        m.breachSent = in.boolean();
        m.sentCharges = in.u32();
        m.noBreachUntil = in.u32();
        // #1061 (version 32). The building and point indices are checked against the World where they are
        // read (Commander::garrisonTactic clears a record that does not fit it).
        m.garrisonBuilding = in.u32();
        m.garrisonPoint = in.u32();
        m.garrisonT = in.vec2();
        m.garrisonEntered = in.boolean();
        m.garrisonFaced = in.boolean();
        m.noGarrisonUntil = in.u32();
    }
    for (const Memo& m : c.memo_) // a rider is one of the commander's own squads
        in.require(m.rider == kNoSquad || (m.rider < c.memo_.size() && c.memo_[m.rider].owned));
    // #1061: a garrison record is whole (a building, the point it was sent for, on an owned squad) or empty
    // (no point, not entered, not faced), as R4c sets and clears it.
    for (const Memo& m : c.memo_)
        in.require(m.garrisonBuilding != kNoBuilding
                       ? m.owned && m.garrisonPoint != kNoPoint
                       : m.garrisonPoint == kNoPoint && !m.garrisonEntered && !m.garrisonFaced);
    c.points_.assign(in.count(10), PointMemo{});
    for (PointMemo& p : c.points_) {
        p.seen = in.boolean();
        p.lastMeter = in.i32();
        p.threatened = in.boolean();
        p.clearSince = in.u32();
    }
    const auto readContacts = [&](std::vector<AiContact>& v) {
        v.assign(in.count(21), AiContact{});
        for (AiContact& k : v) {
            k.squad = in.u32();
            k.pos = in.vec2();
            k.men = in.u32();
            k.vehicle = in.boolean();
            k.seen = in.u32();
        }
    };
    readContacts(c.contacts_);
    c.plan_.active = in.boolean();
    c.plan_.target = in.u32();
    c.plan_.phase = in.enumU8<AiPhase>(kMaxPhase);
    c.plan_.stage = in.vec2();
    c.plan_.u = in.vec2();
    c.plan_.v = in.vec2();
    c.plan_.firstArrival = in.u32();
    c.commandsIssued_ = in.u64();
    c.done_ = in.boolean();
    c.number_ = in.u32();
    c.made_ = in.u32();
    in.array(c.scope_);
    in.require(std::is_sorted(c.scope_.begin(), c.scope_.end()) &&
               std::adjacent_find(c.scope_.begin(), c.scope_.end()) == c.scope_.end());
    c.task_ = in.enumU8<AiTask>(static_cast<std::uint8_t>(AiTask::Hold));
    c.taskPoint_ = in.u32();
    c.g0_ = in.vec2();
    c.hasHoldDir_ = in.boolean();
    c.holdDir_ = in.vec2();
    c.dissolved_ = in.boolean();
    readCommands(in, c.outbox_);
    c.intent_.squads.assign(in.count(17), AiSquadIntent{});
    for (AiSquadIntent& s : c.intent_.squads) {
        s.squad = in.u32();
        s.job = in.enumU8<AiJob>(kMaxJob);
        s.point = in.u32();
        s.phase = in.enumU8<AiPhase>(kMaxPhase);
        s.hasGoal = in.boolean();
        s.goal = in.vec2();
        s.resting = in.boolean();
        s.building = in.u32(); // #1061 (version 32)
    }
    c.intent_.plan.active = in.boolean();
    c.intent_.plan.target = in.u32();
    c.intent_.plan.phase = in.enumU8<AiPhase>(kMaxPhase);
    c.intent_.plan.stage = in.vec2();
    c.intent_.plan.dir = in.vec2();
    c.intent_.plan.firstArrival = in.u32();
    readContacts(c.intent_.contacts);
    c.intent_.standing = in.enumU8<AiStanding>(static_cast<std::uint8_t>(AiStanding::Stalemate));
    c.standing_ = c.intent_.standing; // scratch, recomputed at the next think; kept equal for the read API
    if (!in.ok()) return std::nullopt;
    return c;
}

std::vector<std::uint8_t> Commander::saveSnapshot() const {
    SnapshotWriter out;
    out.u32(kSnapshotMagicCommander);
    out.u32(kSnapshotVersion);
    save(out);
    return out.take();
}

std::optional<Commander> Commander::loadSnapshot(std::span<const std::uint8_t> bytes, const AiLevel& level) {
    SnapshotReader in(bytes);
    in.header(kSnapshotMagicCommander);
    if (!in.ok()) return std::nullopt;
    auto c = load(in, level);
    if (!c || !in.ok() || !in.atEnd()) return std::nullopt;
    return c;
}

// ---- Delegation ----------------------------------------------------------------------------------------

std::vector<std::uint8_t> Delegation::saveSnapshot() const {
    SnapshotWriter out;
    out.u32(kSnapshotMagicDelegation);
    out.u32(kSnapshotVersion);
    out.u8(player_);
    out.u64(seed_);
    out.u64(levelFingerprint(level_));
    out.count(groups_.size());
    for (const Group& g : groups_) {
        out.u32(g.number);
        g.commander.save(out);
    }
    return out.take();
}

std::optional<Delegation> Delegation::loadSnapshot(std::span<const std::uint8_t> bytes,
                                                   const AiLevel& level) {
    SnapshotReader in(bytes);
    in.header(kSnapshotMagicDelegation);
    const PlayerId player = in.u8();
    const std::uint64_t seed = in.u64();
    in.require(in.u64() == levelFingerprint(level));
    if (!in.ok()) return std::nullopt;
    Delegation d(player, level, seed);
    const std::size_t n = in.count(4);
    for (std::size_t k = 0; k < n && in.ok(); ++k) {
        const std::uint32_t number = in.u32();
        auto c = Commander::load(in, level);
        // Groups ascending in 1..9, each commander this player's group commander with that number.
        if (!c || !in.require(number >= 1 && number <= kMaxDelegationGroups &&
                              (d.groups_.empty() || d.groups_.back().number < number) &&
                              c->number() == number && c->player() == player))
            return std::nullopt;
        d.groups_.push_back(Group{.number = number, .commander = std::move(*c)});
    }
    if (!in.ok() || !in.atEnd()) return std::nullopt;
    return d;
}

} // namespace simcore
