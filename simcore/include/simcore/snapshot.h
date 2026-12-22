#pragma once
// Save games (#265, reconciliation hedge H1): a versioned binary snapshot of everything that decides how a
// match goes on. World::saveSnapshot() / World::loadSnapshot() carry the World; Commander and Delegation,
// which live outside it (opponent-ai.md 2, delegation.md 3.4), carry their own (commander.h, delegation.h).
//
// A snapshot holds state, not static input: the balance data, grid, victory block, scenario sides and
// buildings are passed again on load (the same WorldConfig, or the same AiLevel) and checked against
// fingerprints in the snapshot, which then refuses to load against anything else.
//
// The encoding is fixed: little-endian integers, Scalar as its IEEE-754 bit pattern (exact, -0.0 and NaN
// kept), counts as uint64. So a snapshot written on one platform loads bit-identically on another. Each
// blob starts with a 4-byte magic and kSnapshotVersion; a reader refuses another version (no migration yet).
//
// Loading validates structure (sizes, counts against the bytes left, enum ranges, indices into the World's
// own arrays) and refuses a blob with trailing bytes, so a truncated or corrupt file fails cleanly instead
// of crashing the game. It is not a hardened parser for hostile input beyond that.

#include <bit>
#include <cstddef>
#include <cstdint>
#include <span>
#include <utility>
#include <vector>

#include "simcore/types.h"

namespace simcore {

// Bump when the layout changes. Old snapshots are refused (no migration until there are saves to keep).
// 2: AiIntent::standing (#347); 3: vehicle damage state and marks (#149); 4: Command::heading (#386);
// 5: Squad::slotOrder (#420); 6: infantry transport state (#400); 7: Commander ride state (#401);
// 8: breach state, charge and breach lists, the per-victim hit weapon (#448); 9: Commander breach state
// (#449); 10: missiles in flight (#384); 11: smoke reflexes (#385); 12: vehicle manoeuvres (#547, #162); 13:
// props (#612); 14: destruction cells (#613); 15: building faces and fallen half (#614); 16: lone trees
// (#617); 17: formation side per soldier (#106); 18: Squad::coverRetryTick (#823); 19: the drills'
// per-squad state (#836); 20: Squad::screenMoves and the SetScreen command's `on` (#838); 21: per soldier
// `wounded` and the soldier he drags (#839); 22: the bound phase (#837); 23: destruction v2's wall sections,
// roof cells, storey points, standing storeys and building revisions (#848); 24: each squad's ram state
// (#849); 25: groundRevision (#851); 26: each squad's grenades left, each soldier's grenade ready tick and
// the grenades in the air (#850); 27: Command::finalHeading and Squad::finalHeading (#910); 28: per soldier
// gun yaw, guard mode and guard bearing (#928); 29: Squad::packUntil, lay and hasLay, the commander's last
// re-face tick per squad (#929); 30: wall climb direction, timing and takeoff point (#916); 31: building
// fire F, t_i and cause per building, and the Fire cloud source (#1036); 32: the commander's garrison record
// per squad and AiSquadIntent::building (#1061); 33: the dust layer's cells and the Dust cloud source (#939);
// 34: Squad::carry, each soldier's carry link, phase and lift tick, and Command::wounded (#1256); 35: each
// listed wounded man's crossing state and tick (#1255); 36: the hulk list (#1335); 37: a path request's
// `covered` (#1364).
inline constexpr std::uint32_t kSnapshotVersion = 37;

// Blob kinds: the first four bytes.
inline constexpr std::uint32_t kSnapshotMagicWorld = 0x57534E43;      // "CNSW"
inline constexpr std::uint32_t kSnapshotMagicCommander = 0x43534E43;  // "CNSC"
inline constexpr std::uint32_t kSnapshotMagicDelegation = 0x44534E43; // "CNSD"

class SnapshotWriter {
  public:
    void u8(std::uint8_t v) { out_.push_back(v); }
    void boolean(bool v) { u8(v ? 1 : 0); }
    void u32(std::uint32_t v) {
        for (int k = 0; k < 4; ++k)
            out_.push_back(static_cast<std::uint8_t>(v >> (8 * k)));
    }
    void u64(std::uint64_t v) {
        for (int k = 0; k < 8; ++k)
            out_.push_back(static_cast<std::uint8_t>(v >> (8 * k)));
    }
    void i32(std::int32_t v) { u32(static_cast<std::uint32_t>(v)); }
    void f32(float v) { u32(std::bit_cast<std::uint32_t>(v)); }
    void vec2(Vec2 v) {
        f32(v.x);
        f32(v.y);
    }
    void count(std::size_t n) { u64(n); }
    // A count, then every element.
    void array(const std::vector<std::uint8_t>& v);
    void array(const std::vector<std::uint32_t>& v);
    void array(const std::vector<std::int32_t>& v);
    void array(const std::vector<std::uint64_t>& v);
    void array(const std::vector<float>& v);
    void array(const std::vector<Vec2>& v);

    const std::vector<std::uint8_t>& bytes() const { return out_; }
    std::vector<std::uint8_t> take() { return std::move(out_); }

  private:
    std::vector<std::uint8_t> out_;
};

// Reads what SnapshotWriter wrote. After the first failure (input too short, a bad value) ok() is false
// and every read returns 0; the caller checks ok() once at the end.
class SnapshotReader {
  public:
    explicit SnapshotReader(std::span<const std::uint8_t> in) : in_(in) {}

    bool ok() const { return ok_; }
    bool atEnd() const { return pos_ == in_.size(); }
    void fail() { ok_ = false; }
    // Fails unless `good`; returns it.
    bool require(bool good) {
        if (!good) ok_ = false;
        return good;
    }

    std::uint8_t u8();
    bool boolean(); // fails on anything but 0 or 1
    std::uint32_t u32();
    std::uint64_t u64();
    std::int32_t i32() { return static_cast<std::int32_t>(u32()); }
    float f32() { return std::bit_cast<float>(u32()); }
    Vec2 vec2() {
        const float x = f32();
        return {x, f32()};
    }
    // An enum stored as one byte: fails unless the value is at most `maxValue`.
    template <typename E> E enumU8(std::uint8_t maxValue) {
        const std::uint8_t v = u8();
        require(v <= maxValue);
        return static_cast<E>(ok_ ? v : 0);
    }
    // A count of items of at least `minBytes` bytes each: fails (and returns 0) if the input left cannot
    // hold them, so a corrupt count never allocates.
    std::size_t count(std::size_t minBytes);
    // A count then the elements, as SnapshotWriter::array wrote them.
    void array(std::vector<std::uint8_t>& v);
    void array(std::vector<std::uint32_t>& v);
    void array(std::vector<std::int32_t>& v);
    void array(std::vector<std::uint64_t>& v);
    void array(std::vector<float>& v);
    void array(std::vector<Vec2>& v);
    // array(), then fails unless it read exactly `n` elements.
    template <typename T> void arrayOf(std::vector<T>& v, std::size_t n) {
        array(v);
        if (!require(v.size() == n)) v.assign(n, T{});
    }
    // The 4-byte magic and the version: fails unless both match.
    void header(std::uint32_t magic);

  private:
    bool need(std::size_t n);

    std::span<const std::uint8_t> in_;
    std::size_t pos_ = 0;
    bool ok_ = true;
};

} // namespace simcore
