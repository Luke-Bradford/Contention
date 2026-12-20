#include "strike_bed.h"
#include <iostream>
#include <locale>

struct Comma final : std::numpunct<char> {
    char do_decimal_point() const override { return ','; }
};

int main() {
    std::cin.imbue(std::locale(std::locale::classic(), new Comma));
    using namespace CourtStrike;
    Surface height;
    if (!height.read(std::cin)) return 1;
    if (!std::isnan(height(335., 780.)) || !std::isnan(height(366., 816.))) return 2;
    Contact contact;
    std::vector<std::uint8_t> raw;
    if (contact.apply(raw) || contact.observe({100., 100., 0.}, height)) return 3;
    if (!contact.observe({356., 772., 0.}, height) || contact.apply(raw)) return 4;
    // Maximum disturbance everywhere. Read back the physically supported fraction.
    raw.resize(side * side * 4, 255);
    for (int i = 0; i < side * side; ++i) raw[4*i] = 0;
    if (!contact.apply(raw)) return 5;
    int left{}, right{};
    for (int j = 0; j < side; ++j) {
        for (int i = 0; i < side; ++i) {
            const int k = 4 * (j * side + i);
            if (raw[k] + raw[k+1] != 255 || raw[k+2] != raw[k+1] || raw[k+3] != 255) return 6;
            if (!raw[k+1]) continue;
            const double x = (i + .5) / 16. - 20., y = (j + .5) / 16. - 20.;
            if (std::abs(x) > 3.4 || std::abs(std::abs(y)-1.49) > .283) return 7;
            ++(y < 0 ? left : right);
        }
    }
    std::cout << height(336.03125, 752.09375) << ' ' << height(336.09375, 752.03125)
              << ' ' << left << ' ' << right << '\n';
}
