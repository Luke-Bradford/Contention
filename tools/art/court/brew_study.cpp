// One staged impact on the ADC tank for the private camera comparison.
#include "brew_capture.h"

#include <filesystem>

int main(int argc, char** argv)
{
    using namespace CourtDoor::Capture;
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
    return save(argv[2],tank,hit,stop-start) ? 0 : 3;
}
