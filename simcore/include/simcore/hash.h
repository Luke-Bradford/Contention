#pragma once
// State checksum (ADR-0003). Every tick the world can be hashed; two runs with
// the same seed and commands must produce identical hashes. In multiplayer the
// hashes are compared between machines to detect desyncs the moment they happen.

#include <cstdint>
#include <cstring>
#include <type_traits>

namespace simcore {

class StateHasher {
public:
    void addBytes(const void* data, std::size_t size) {
        const auto* p = static_cast<const unsigned char*>(data);
        for (std::size_t i = 0; i < size; ++i) {
            h_ ^= p[i];
            h_ *= 0x100000001B3ull; // FNV-1a 64-bit prime
        }
    }

    template <typename T>
    void add(const T& value) {
        static_assert(std::is_trivially_copyable_v<T>, "hash only plain data");
        addBytes(&value, sizeof(T));
    }

    // Floats are hashed by bit pattern; normalise -0.0 so it equals +0.0.
    void add(float value) {
        if (value == 0.0f) value = 0.0f;
        std::uint32_t bits;
        std::memcpy(&bits, &value, sizeof bits);
        add(bits);
    }

    std::uint64_t value() const { return h_; }

private:
    std::uint64_t h_ = 0xCBF29CE484222325ull; // FNV-1a offset basis
};

} // namespace simcore
