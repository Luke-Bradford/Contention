// One staged impact on the ADC tank for the private camera comparison.
#include "steel_strike.h"

#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iterator>
#include <numbers>
#include <stdexcept>
#include <vector>

namespace
{
using namespace CourtDoor;
using namespace CourtDoor::Steel;

Mesh readPart(const std::filesystem::path& path)
{
    std::ifstream f(path, std::ios::binary);
    std::vector<std::uint8_t> bytes(std::istreambuf_iterator<char>(f), {});
    Mesh mesh;
    if (!mesh.load(bytes)) throw std::runtime_error("Unreadable tank geometry");
    return mesh;
}

void write(std::ostream& f, Vec v)
{
    f << ' ' << v.x << ' ' << v.y << ' ' << v.z;
}

Frame turn(double degrees)
{
    const double d = degrees*std::numbers::pi/180.;
    return {{std::cos(d), std::sin(d), 0}, {-std::sin(d), std::cos(d), 0}, {0, 0, 1}};
}
}

int main(int argc, char** argv)
{
    if (argc != 3 || std::filesystem::exists(argv[2])) return 1;
    const std::filesystem::path folder = argv[1];
    const Mesh hull = readPart(folder/"adc_mbt_Hull.raw");
    const Mesh gun = readPart(folder/"adc_mbt_Turret.raw");
    const Mesh barrel = readPart(folder/"adc_mbt_Gun.raw");
    const Pose body{{}, turn(164)}, mount{body.axes.x*35.+Vec{0,0,187}, turn(184)};
    const Tank tank{hull, body, gun, mount, barrel, mount};
    const Vec start{-3800,2800,220}, stop{0,0,139};
    Face hit;
    if (tank.trace(hit, start, stop) != Part::hull) return 2;
    const auto clear = [&](Vec a, Vec b)
    {
        Face block;
        return b.z >= 0. && tank.trace(block, a, b) == Part::none;
    };
    constexpr Look penetration{100., .25, {1., .871, .527}};
    Burst burst;
    if (!burst.start(hit, stop-start, {}, Verdict::penetration, penetration, 878, true, clear)) return 3;
    std::ofstream f(argv[2]);
    f << std::setprecision(17);
    write(f, hit.point);
    write(f, unit(stop-start));
    f << '\n';
    for (int i=0; i<8; ++i)
    {
        std::array<Draw,Burst::capacity> out;
        const int n = burst.draw(out, i/30.);
        for (int j=0; j<n; ++j)
        {
            const auto& item = out[j];
            f << i;
            write(f, item.centre);
            write(f, item.scale);
            write(f, item.axes.x);
            write(f, item.axes.y);
            write(f, item.axes.z);
            for (auto x : item.data) f << ' ' << x;
            f << '\n';
        }
    }
    f.close();
    return f ? 0 : 4;
}
