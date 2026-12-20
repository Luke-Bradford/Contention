// Optional bounded persistent CPU backing for tread_contact.h. Keep this with
// the viewer's presentation state, not with an individual vehicle or camera.
#pragma once

#include "tread_contact.h"
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

namespace CourtTread {
constexpr int pageSide = 16 * density;
struct Page {
    int x{}, y{}; // indices of the SW corner in mask texels
    std::array<Ink, pageSide * pageSide> pixels{};
    std::uint64_t touched{};
};

// Fixed 1 km Vale extent. A missing page is undisturbed ground. Allocation and
// zeroing occur on setup or page reuse. A query never allocates or refreshes.
template <int Limit> class Field {
  public:
    static constexpr int side = 1024 * density;
    static constexpr int across = side / pageSide;
    static_assert(Limit > 0 && Limit <= across * across);

    void clear() {
        slots.fill(0);
        live = 0;
        clock = 0;
    }

    int count() const { return live; }
    const Page& page(int k) const { return pages[k]; } // 0 <= k < count()

    Ink read(int x, int y) const {
        if (!inside(x, y)) return {};
        const int ref = slots[key(x, y)];
        return ref ? pages[ref - 1].pixels[at(x, y)] : Ink{};
    }

    // Extract a page or a whole view. SW corner and size in texels, rows
    // advance north. R is retained colour so a neutral texel is (255,0,0,255).
    // Reject an invalid window without touching any of the caller's storage.
    bool pack(int x, int y, int extent, std::span<std::uint8_t> rgba) const {
        if (extent <= 0 || extent > side || x < 0 || x > side - extent || y < 0 || y > side - extent ||
            rgba.size() != std::size_t(extent) * extent * 4)
            return false;
        std::size_t n = 0;
        for (int j = y; j < y + extent; ++j)
            for (int i = x; i < x + extent; ++i) {
                const Ink a = read(i, j);
                rgba[n++] = std::uint8_t(255 - a.pressure);
                rgba[n++] = a.earth;
                rgba[n++] = a.straw;
                rgba[n++] = 255;
            }
        return true;
    }

    // Store the strongest disturbance independently per channel. Revisiting
    // a resident page has no additive darkening or extra page allocation.
    void operator()(int x, int y, Ink stamp) {
        if (!inside(x, y) || !(stamp.pressure || stamp.earth || stamp.straw)) return;
        int& ref = slots[key(x, y)];
        if (!ref) {
            int k;
            if (live < Limit)
                k = live++;
            else {
                k = 0;
                for (int i = 1; i < Limit; ++i)
                    if (pages[i].touched < pages[k].touched) k = i;
                slots[key(pages[k].x, pages[k].y)] = 0;
            }
            Page& p = pages[k];
            p.x = x - x % pageSide;
            p.y = y - y % pageSide;
            p.pixels.fill({});
            ref = k + 1;
        }
        Page& p = pages[ref - 1];
        Ink& out = p.pixels[at(x, y)];
        out.pressure = std::max(out.pressure, stamp.pressure);
        out.earth = std::max(out.earth, stamp.earth);
        out.straw = std::max(out.straw, stamp.straw);
        p.touched = ++clock;
    }

  private:
    static bool inside(int x, int y) { return x >= 0 && y >= 0 && x < side && y < side; }
    static int key(int x, int y) { return x / pageSide + across * (y / pageSide); }
    static int at(int x, int y) { return x % pageSide + pageSide * (y % pageSide); }
    std::array<int, across * across> slots{};
    std::vector<Page> pages = std::vector<Page>(Limit);
    int live{};
    std::uint64_t clock{};
};
} // namespace CourtTread
