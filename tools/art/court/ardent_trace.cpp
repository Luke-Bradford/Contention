// One real visual contact, admitted as a penetration for the art study only.
#include "ardent_sides.h"
#include "brew_capture.h"
#include "plate_scuff.h"
#ifdef COURT_SPUR
#include "spur_sides.h"
#endif

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <ostream>
#include <stdexcept>
#include <string_view>
#include <vector>

namespace
{
using namespace CourtDoor::Capture;

// 5 cm samples on a 20 m square of the private, triangulated tracking strip.
struct Strip
{
    std::vector<float> grid;
    explicit Strip(const std::filesystem::path& path) : grid(401*401)
    {
        std::ifstream input(path,std::ios::binary);
        if (!input.read(reinterpret_cast<char*>(grid.data()),grid.size()*sizeof(float)) ||
            input.peek()!=std::ifstream::traits_type::eof())
            throw std::runtime_error("Expected the Ardent ground grid");
    }

    Ground operator()(double x, double y) const
    {
        const double u = x/5.+200., v = y/5.+200.;
        if (!(u>=0 && v>=0 && u<400 && v<400)) return {};
        const int i = int(u), j = int(v), k = 401*j+i;
        const double a = grid[k], b = grid[k+1], c = grid[k+401], d = grid[k+402];
        const double s = u-i, t = v-j;
        return {std::lerp(std::lerp(a,b,s),std::lerp(c,d,s),t),
                unit({std::lerp(a-b,c-d,t),std::lerp(a-c,b-d,s),5.})};
    }
};

void pose(std::ostream& f, Pose p)
{
    write(f,p.hinge);
    write(f,p.axes.x);
    write(f,p.axes.y);
    write(f,p.axes.z);
}
}

int main(int argc, char** argv)
{
    using namespace CourtDoor;
    using namespace CourtDoor::Capture;
    namespace A = CourtDoor::Ardent;
    const bool marks = argc==6 && std::string_view(argv[5])=="--scuffs";
    if (argc!=5 && !marks) return 1;
    const std::filesystem::path folder = argv[1], kit = argv[2], dest = argv[4];
    const auto hull = readPart(folder/"adc_mbt_Hull.raw"), gun = readPart(folder/"adc_mbt_Turret.raw");
    const auto tube = readPart(folder/"adc_mbt_Gun.raw");
#ifdef COURT_SPUR
    const Spur::Set mesh{{readPart(kit/"Deep.raw"), readPart(kit/"Lift.raw"), readPart(kit/"Fold.raw")}};
#else
    const auto mesh = readPart(kit/"plate.raw");
#endif
    const Strip ground(argv[3]);
    const Pose body{{},turn(164)}, head{body.axes.x*35.+Vec{0,0,187},turn(184)};
    const Tank tank{hull,body,gun,head,tube,head};
    const Vec from = body.axes.world({1620,-3400,230}), to = body.axes.world({11,0,131});
    Face hullHit;
    if (tank.trace(hullHit,from,to)!=Part::hull) return 2;
    A::History state;
    state.reset(75);
    Flight free;
    auto contact = state.record(75,1,mesh,body,Part::hull,hullHit,from,Verdict::penetration,
                                &free,{}, {},body.axes.world({-82,-465,182}));
    if (!contact.released || !std::filesystem::create_directory(dest)) return 3;
    std::cout << "Side hit " << contact.index << " at";
    write(std::cout,contact.face.point);
    std::cout << " underlay";
    write(std::cout,hullHit.point);
    std::cout << '\n';
    if (!save(dest/"steel.txt",tank,contact.face,to-from)) return 4;
    std::ofstream track(dest/"flight.txt");
    track << std::setprecision(17);
    track << contact.index;
    write(track,hullHit.point);
    track << '\n';
    for (int i=0; i<A::count; ++i)
    {
        pose(track,A::mount(body,i));
        for (auto channel : state.panels()[i].pack(i,0)) track << ' ' << channel;
        track << '\n';
    }
    std::ofstream skid;
    Scuff::Trail trail;
    if (marks)
    {
        skid.open(dest/"scuffs.txt");
        skid << std::setprecision(17);
    }
    for (int tick=0; tick<620; ++tick)
    {
        RoadHit strike;
        if (tick && free.tick(ground,&strike)==Flight::State::inactive) return 5;
        if (marks && strike.impulse>75)
        {
            auto bed = [&](double x, double y)
            {
                const auto floor = ground(x,y);
                return floor.normal.z>0 ? floor.height : std::numeric_limits<double>::quiet_NaN();
            };
            Scuff::Patch patch;
            if (trail.record(tick,strike,Scuff::Receiver::soil,.34,916,bed,patch))
            {
                for (int j=0; j<patch.count; ++j)
                {
                    const auto& face = patch.faces[j];
                    skid << tick;
                    for (Vec v : {face.a,face.b,face.c,face.colour}) write(skid,v);
                    skid << ' ' << face.roughness << '\n';
                }
            }
        }
        if (tick) state.advance(Flight::step);
        pose(track,free.pose());
        track << ' ' << strike.impulse;
        write(track,strike.point);
        for (int i=0; i<A::count; ++i)
            if (state.panels()[i].bend>0.) pose(track,state.mounted(body,i));
        track << '\n';
        if (strike.impulse>75) std::cout << tick << " impulse " << strike.impulse << '\n';
    }
    if (marks)
    {
        skid.close();
        if (!skid) return 7;
    }
    track.close();
    if (!track || free.state()!=Flight::State::resting) return 6;
    return 0;
}
