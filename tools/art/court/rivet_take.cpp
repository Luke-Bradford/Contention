// Replay two observed entrances in the posed west-lane tank. All lengths in cm.
// Offline fixture only. Feed the battle's actual ordered contacts to the runtime histories.
#include "brew_capture.h"
#include "patina_map.h"
#include "plate_scuff.h"
#include "spur_sides.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <locale>
#include <stdexcept>
#include <vector>

using namespace CourtDoor;
using namespace CourtDoor::Capture;

namespace
{
constexpr int side = 177;
struct Bed
{
    std::vector<double> z = std::vector<double>(side*side);
    double east{}, north{};

    double height(double x, double y) const
    {
        const double i = (x+east)/12.5, j = (north-y)/12.5;
        if (!(i>=0 && i<side-1 && j>=0 && j<side-1)) return std::nan("");
        const double u = i-int(i), v = j-int(j);
        const int k = int(j)*side+int(i);
        return z[k]*(1.-std::max(u,v)) + z[k+side+1]*std::min(u,v) + z[k+(u>v ? 1 : side)]*std::abs(u-v);
    }

    Ground operator()(double x, double y) const
    {
        return {height(x,y),unit({height(x-5,y)-height(x+5,y),height(x,y-5)-height(x,y+5),10.})};
    }
};

void pose(Pose p)
{
    for (Vec v : {p.hinge,p.axes.x,p.axes.y,p.axes.z}) write(std::cout,v);
}

void input(Vec& v)
{
    if (!(std::cin >> v.x >> v.y >> v.z) || !(v.square()<1.e10)) throw std::runtime_error("Invalid vector");
}
} // namespace

int main()
{
    std::cin.imbue(std::locale::classic());
    std::cout.imbue(std::locale::classic());
    std::cout << std::setprecision(16);
    const std::filesystem::path kit("../Spur916Kit"), steel("../Steel907/Mesh");
    Spur::Set mesh{{readPart(kit/"Deep.raw"),readPart(kit/"Lift.raw"),readPart(kit/"Fold.raw")}};
    const auto lower = readPart(steel/"adc_mbt_Hull.raw");
    const auto upper = readPart(steel/"adc_mbt_Turret.raw");
    const auto gun = readPart(steel/"adc_mbt_Gun.raw");
    Pose body{};
    input(body.axes.x);
    input(body.axes.y);
    input(body.axes.z);
    // Both observed contacts are low hull hits. No test of the gun or turret.
    const Tank tank{lower,body,upper,body,gun,body};
    Ardent::History history;
    Scars::History wear;
    history.reset(120);
    wear.reset(120,Scars::adc);
    Flight sheet;
    std::array<Burst,2> bursts{};
    for (int i = 0; i<2; ++i) {
        Vec from, reported;
        input(from);
        input(reported);
        const Vec d = unit(body.axes.world(reported)-from);
        Vec n;
        double t = 20000.;
        std::uint32_t id{};
        if (!lower.intersect(body,from,d,t,n,&id)) return 2;
        const Face hull{from+d*t,n,id};
        if (!wear.record(120,i+1,tank,Part::hull,hull,d,Verdict::penetration,12.)) return 3;
        // Same side and kick as ContentionPlates::RecordOn. This subject is stationary.
        const Vec kick = body.axes.world({std::copysign(82.,body.axes.x.dot(d)),
                                         -std::copysign(465.,body.axes.y.dot(d)),182.});
        const auto c = history.record(120,i+1,mesh,body,Part::hull,hull,from,Verdict::penetration,&sheet,{},{},kick);
        if (i==0 ? (c.index!=3 || !c.released) : c.index!=-1) return 4;
        const Face entry = c.index>=0 ? c.face : hull;
        std::cout << "hit " << c.index;
        write(std::cout,entry.point);
        write(std::cout,hull.point);
        std::cout << '\n';
        if (!bursts[i].start(entry,d,{},Verdict::penetration,{145.,.16,{1.,.5,.12}},
                             173u+unsigned(i),false,[](Vec,Vec){return true;})) return 5;
    }
    // A cold knockout retains the driving surface and its original scar coordinates.
    // Move to the charred mesh only when an actual fire warrants that transition.
    std::cout << "paint";
    for (float v : wear.pack(Scars::Piece::lower)) std::cout << ' ' << v;
    std::cout << "\nplate";
    for (float v : history.panels()[3].pack(3,0)) std::cout << ' ' << v;
    std::cout << '\n';
    Bed bed;
    for (double& z : bed.z) if (!(std::cin >> z) || !std::isfinite(z)) return 7;
    if (!(std::cin >> bed.east >> bed.north)) return 7;
    Scuff::Trail trail;
    for (int step = 0; step<=600; ++step) {
        RoadHit event{};
        if (step && sheet.tick(bed,&event)==Flight::State::inactive) return 8;
        if (step) history.advance(Flight::step);
        std::cout << "frame " << step;
        pose(sheet.pose());
        for (int j : {2,4}) pose(history.mounted(body,j));
        std::cout << ' ' << event.impulse;
        write(std::cout,event.point);
        std::cout << '\n';
        for (const auto& burst : bursts) {
            std::array<Draw,Burst::capacity> out{};
            const int count = burst.draw(out,step*Flight::step);
            for (int k = 0; k<count; ++k) {
                std::cout << "spark " << step;
                pose({out[k].centre,out[k].axes});
                write(std::cout,out[k].scale);
                for (float f : out[k].data) std::cout << ' ' << f;
                std::cout << '\n';
            }
        }
        Scuff::Patch patch;
        if (trail.record(step,event,Scuff::Receiver::soil,.22,1203,
                         [&](double x,double y){ return bed.height(x,y); },patch)) {
            for (int j = 0; j<patch.count; ++j) {
                const auto& f = patch.faces[j];
                std::cout << "soil " << step;
                for (Vec v : {f.a,f.b,f.c,f.colour}) write(std::cout,v);
                std::cout << ' ' << f.roughness << '\n';
            }
        }
        if (sheet.state()==Flight::State::resting) {
            std::cout << "rest " << step << '\n';
            return std::cout.flush() ? 0 : 9;
        }
    }
    return 10;
}
