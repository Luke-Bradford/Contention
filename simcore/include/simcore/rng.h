#pragma once
// The simulation's only source of randomness (ADR-0003).
// xoshiro256** seeded through splitmix64: fast, high quality, and the same
// sequence on every platform. Never use std::rand, std::random_device or
// std::*_distribution in simcore: their output differs between compilers.

#include <cstdint>

namespace simcore {

class Rng {
  public:
    explicit Rng(std::uint64_t seed = 0) { reseed(seed); }

    void reseed(std::uint64_t seed) {
        std::uint64_t x = seed;
        for (auto& word : s_)
            word = splitmix64(x);
    }

    std::uint64_t next() {
        const std::uint64_t result = rotl(s_[1] * 5, 7) * 9;
        const std::uint64_t t = s_[1] << 17;
        s_[2] ^= s_[0];
        s_[3] ^= s_[1];
        s_[1] ^= s_[2];
        s_[0] ^= s_[3];
        s_[2] ^= t;
        s_[3] = rotl(s_[3], 45);
        return result;
    }

    // Uniform integer in [0, bound). Uses Lemire's method, no modulo bias.
    std::uint32_t below(std::uint32_t bound) {
        if (bound == 0) return 0;
        std::uint64_t m = std::uint64_t(std::uint32_t(next() >> 32)) * bound;
        auto low = std::uint32_t(m);
        if (low < bound) {
            const std::uint32_t threshold = (0u - bound) % bound;
            while (low < threshold) {
                m = std::uint64_t(std::uint32_t(next() >> 32)) * bound;
                low = std::uint32_t(m);
            }
        }
        return std::uint32_t(m >> 32);
    }

    // Uniform float in [0, 1), built from 24 random bits so it is exact.
    float unit() { return float(next() >> 40) * (1.0f / 16777216.0f); }

    // True with probability p (0..1). Used for hit rolls etc.
    bool chance(float p) { return unit() < p; }

    const std::uint64_t* state() const { return s_; }
    // Restore a state() read earlier (a save game, #265). Not a seed: the four words are used as they are.
    void setState(const std::uint64_t (&s)[4]) {
        for (int k = 0; k < 4; ++k)
            s_[k] = s[k];
    }

  private:
    static std::uint64_t rotl(std::uint64_t x, int k) { return (x << k) | (x >> (64 - k)); }
    static std::uint64_t splitmix64(std::uint64_t& x) {
        std::uint64_t z = (x += 0x9E3779B97F4A7C15ull);
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
        z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
        return z ^ (z >> 31);
    }

    std::uint64_t s_[4]{};
};

} // namespace simcore
