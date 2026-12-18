// MSVC or clang, C++20. COURT_CONTACTS adds the pinned, private #907 geometry.
#include "window_glass.h"
#ifdef COURT_CONTACTS
#include <door_surfaces.h>
#endif

#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
#include <limits>
#include <string_view>

namespace
{
using namespace CourtDoor;
using namespace CourtDoor::Glass;
using namespace CourtDoor::Side;

void check(bool ok, const char* msg)
{
    if (ok) return;
    std::fprintf(stderr,"Failed: %s\n",msg);
    std::exit(1);
}

const Plane street{{},{0,0,1}};

void track(const Burst& burst, Vec start)
{
    Draw draw;
    check(burst.read(0,0,draw) && (draw.centre-start).square()<1.e-12,"at contact");
    check(burst.first==burst.pieces[burst.leading].strike && burst.first>.01
        && burst.settled>burst.first && burst.settled<4,"clock");
    const Vec n = burst.floor.normal;
    for (int i=0; i<Burst::count; ++i)
    {
        const auto& chip = burst.pieces[i];
        check(chip.strike>=burst.first && chip.strike+chip.hop<=burst.settled,"bounds");
        const auto gap = [&](const Draw& d) {
            return n.dot(d.centre-burst.floor.point)-chip.support(d.axes,n);
        };
        for (int j=0; j<=160; ++j)
        {
            check(burst.read(i,burst.settled*j/160.,draw) && draw.axes.valid(),"rigid");
            check(gap(draw)>=-1.e-4 && draw.scale.x>0 && draw.scale.y>0 && draw.scale.z>0,"above plane");
        }
        for (double t : {chip.strike, chip.strike+chip.hop})
        {
            Draw previous;
            check(burst.read(i,t,draw) && burst.read(i,t-1.e-7,previous),"touch");
            check(std::abs(gap(draw))<1.e-4 && (draw.centre-previous.centre).square()<1.e-5,"no snap");
        }
        check(std::abs(n.dot(draw.axes.z))>.99999,"settles flat");
        Draw late;
        check(burst.read(i,600,late) && (late.centre-draw.centre).square()<1.e-12
              && (late.axes.x-draw.axes.x).square()<1.e-12,"stable cold pose");
        check(burst.read(i,chip.strike+chip.hop*.5,draw) && gap(draw)>0,"hop after seek");
    }
}

void exercise()
{
    constexpr Point p[] = {{-55,99,180},{60,99,180},{50,99,216},{-54,99,216}};
    constexpr Group window[] = {{{-55,99,180},{60,99,216},{{0,1,2,Surface::glass},{2,3,0,Surface::glass}}}};
    Kit kit{};
    kit.doors[0].shape[0] = {p,window};
    const Vec direction{0,-1,0};
    Contact hit{Surface::glass,Key::neg_front,{15,99,198},{0,1,0},{15,99,198}};
    Panels panels{};
    Burst burst{};
    Draw d;
    check(!burst.read(0,0,d),"not active");
    check(change(panels,hit,Skin::broken) && !change(panels,hit,Skin::broken),"one break");
    check(burst.prepare(kit,hit,{},direction,{},street,903),"release");
    track(burst,hit.point);
    check(!burst.read(32,0,d) && !burst.read(-1,0,d) && !burst.read(0,-.1,d)
        && !burst.read(0,std::numeric_limits<double>::quiet_NaN(),d),"invalid read");
    const auto rest = burst.pieces[7].at(5,street);
    check(burst.prepare(kit,hit,{},direction,{},street,903) && burst.read(7,7,d)
        && (d.centre-rest.centre).square()==0,"replay seed");
    check(burst.prepare(kit,hit,{},direction,{},street,904) && burst.read(7,7,d)
        && (d.centre-rest.centre).square()>1,"different seeds");
    check(burst.prepare(kit,hit,{},direction,{650,0,0},street,903) && burst.read(7,.1,d),"rolling");
    const Vec rolling = d.centre;
    check(burst.prepare(kit,hit,{},direction,{},street,903) && burst.read(7,.1,d)
        && (rolling-d.centre-Vec{65,0,0}).square()<1.e-12,"inherits velocity");
    const Pose pose{{9100,280,24},Frame{}.turn({0,0,1.2})};
    const Plane slope{pose.hinge, {0,.28,.96}};
    check(burst.prepare(kit,hit,pose,pose.axes.world(direction),{1250,0,0},slope,303),"slope");
    track(burst,pose.hinge+pose.axes.world(hit.point));
    // Verify the raised-floor fixture actually reaches a partial release.
    // Raising the plane cannot change origins, speeds or restitution.
    const Plane high{{0,0,132},street.normal};
    check(burst.prepare(kit,hit,{},direction,{},street,3),"partial release control");
    for (int i=0; i<6; ++i)
    {
        auto chip = burst.pieces[i];
        const double height = chip.start.z-high.point.z;
        const double spring = 490*chip.hop/(980*chip.strike-chip.velocity.z);
        check(height>65 && chip.land(height,high.normal,spring),"land before partial failure");
    }
    check(burst.pieces[6].start.z-high.point.z<=65,"seventh chip fails height gate");
    check(!burst.prepare(kit,hit,{},direction,{},high,3)
        && !burst.read(0,.1,d) && burst.first==0 && burst.settled==0 && burst.leading==0
        && burst.floor.normal.square()==0 && burst.pieces[0].start.square()==0
        && burst.pieces.back().strike==0, "partial failure clears the pool slot");
    check(!burst.prepare(kit,hit,{},direction,{},{{},{0,1,0}},3) && !burst.read(0,.1,d),"invalid plane clears");
    Flake bad{};
    bad.half = {4,4,.2};
    check(!bad.land(5,street.normal,.12) && !bad.land(80,{0,1,0},.12),"invalid contact bracket");
    bad.velocity.z = std::numeric_limits<double>::infinity();
    check(!bad.land(80,street.normal,.12),"invalid contact velocity");
    check(!burst.prepare(kit,hit,{},direction*(-1),{},street,3),"backwards");
    check(!burst.prepare(kit,hit,{},direction,{},{{0,0,193},{0,0,1}},3),"too close");
    check(!burst.prepare(kit,hit,{},direction,{5000,0,0},street,3),"invalid speed");
    for (auto kind : {Surface::none,Surface::plate,Surface::hardware})
    {
        auto other = hit;
        other.surface = kind;
        check(!burst.prepare(kit,other,{},direction,{},street,3),"not glazing");
    }
    auto stale = hit;
    stale.observed = Skin::broken;
    check(!burst.prepare(kit,stale,{},direction,{},street,3),"already broken");
    hit.point.x = hit.local.x = -90;
    check(!burst.prepare(kit,hit,{},direction,{},street,3),"off window");
}

// Both factions share these exterior triangles. The optional private sweep
// below adds all occluders. These eight clear segments also drive the UE test.
constexpr Point windows[4][6] = {
    {{-6.79848022e+1f,9.91778946e+1f,1.78732101e+2f},
     {4.98589020e+1f,9.91978912e+1f,1.78645096e+2f},
     {2.99147034e+1f,9.16412888e+1f,2.11583908e+2f},
     {-6.79848022e+1f,9.91778946e+1f,1.78732101e+2f},
     {2.99147034e+1f,9.16412888e+1f,2.11583908e+2f},
     {-7.13758011e+1f,9.16154861e+1f,2.11696411e+2f}},
    {{-2.14981598e+2f,9.91801910e+1f,1.78722092e+2f},
     {-1.10805405e+2f,9.16287918e+1f,2.11638687e+2f},
     {-1.98355103e+2f,9.16633911e+1f,2.11487610e+2f},
     {-2.14981598e+2f,9.91801910e+1f,1.78722092e+2f},
     {-1.18870995e+2f,9.91503906e+1f,1.78852295e+2f},
     {-1.10805405e+2f,9.16287918e+1f,2.11638687e+2f}},
    {{-7.13758011e+1f,-9.16155090e+1f,2.11696411e+2f},
     {4.98589020e+1f,-9.91979065e+1f,1.78645096e+2f},
     {-6.79848022e+1f,-9.91779099e+1f,1.78732101e+2f},
     {-7.13758011e+1f,-9.16155090e+1f,2.11696411e+2f},
     {2.99147034e+1f,-9.16413116e+1f,2.11583908e+2f},
     {4.98589020e+1f,-9.91979065e+1f,1.78645096e+2f}},
    {{-1.98355103e+2f,-9.16634140e+1f,2.11487610e+2f},
     {-1.18870995e+2f,-9.91504135e+1f,1.78852295e+2f},
     {-2.14981598e+2f,-9.91802063e+1f,1.78722092e+2f},
     {-1.98355103e+2f,-9.16634140e+1f,2.11487610e+2f},
     {-1.10805405e+2f,-9.16288147e+1f,2.11638687e+2f},
     {-1.18870995e+2f,-9.91504135e+1f,1.78852295e+2f}}
};

void samples(bool emit)
{
    constexpr Group group[] = {{{-220,-101,175},{55,101,216},
        {{0,1,2,Surface::glass},{3,4,5,Surface::glass}}}};
    constexpr double times[] = {0.,.04,.12,.32,.56,.8,1.35};
    // Independently calculated from the eight pane/pose pairs in NumPy.
    constexpr double baseline[] = {
        507593.834357265, 480056.892274198, 275887.027120452, 255391.683215988,
        486394.218521355, 531859.276884243, 263545.165121000, 270239.792825895};
    for (int row=0; row<8; ++row)
    {
        const int key = row%4;
        const int side = key<2 ? -1 : 1;
        Kit kit{};
        if (row>=4)
        {
            kit.axes = {{0.9999395013, -0.000582710898, -0.01098433044}, {-4.377232798e-09, 0.9985958338, -0.05297519639}, {0.01099977549, 0.05297198892, 0.9985353947}};
            kit.origin = {0,0,-10.19999981};
        }
        // The isolated strip has a carrier behind the ray's far limit.
        constexpr Point backing[] = {{-250,0,179},{100,0,179},{100,0,220}};
        constexpr Group trim[] = {{{-250,0,179},{100,0,220},{{0,1,2,Surface::hardware}}}};
        kit.carrier[key/2] = {backing,trim};
        kit.doors[key].shape[0] = {windows[key],group};
        Panels panels{Skin::missing,Skin::missing,Skin::missing,Skin::missing};
        panels[key] = Skin::whole;
        const Vec target = kit.origin+kit.axes.world({key%2 ? -162. : -10.,0,195});
        const Vec from = target+kit.axes.y*(-side*500.);
        const auto hit = resolve(kit,panels,true,side,from,target);
        Burst burst;
        check(change(panels,hit,Skin::broken) && burst.prepare(kit,hit,{},target-from,{},street,93654+row),
              "sample contact");
        track(burst,hit.point);
        double sum = 0.;
        for (int frame=0; frame<7; ++frame)
        for (int i=0; i<Burst::count; ++i)
        {
            Draw d;
            check(burst.read(i,times[frame],d),"sample draw");
            if (emit) std::printf("%d %d %d",row,frame,i);
            int k = 0;
            for (Vec vec : {d.centre,d.axes.x,d.axes.y,d.axes.z,d.scale})
            for (double v : {vec.x,vec.y,vec.z})
            {
                ++k;
                sum += (frame+1)*(i+1)*k*v*(k<=3 ? .01 : 1.);
                if (emit) std::printf(" %.12g",v);
            }
            if (emit) std::puts("");
        }
        if (std::abs(sum-baseline[row])>.001)
            std::fprintf(stderr,"row %d %.10g vs %.10g\n",row,sum,baseline[row]);
        check(std::abs(sum-baseline[row])<=.001,"sampled motion changed");
    }
}

#ifdef COURT_CONTACTS
void installed()
{
    int events = 0;
    for (const Kit* kit : {&adc_ltv_intact,&adc_ltv_damaged,&edp_ltv_intact,&edp_ltv_damaged})
    for (int key=0; key<4; ++key)
    {
        int before = events;
        const int side = key<2 ? -1 : 1;
        for (int dx : {-34,-19,0,21,36})
        for (int z : {184,195,207})
        {
            Vec target = kit->origin+kit->axes.world({(key%2 ? -162. : -10.)+dx,0,double(z)});
            const Vec from = target+kit->axes.y*(-side*500.);
            Panels panels{};
            const auto hit = resolve(*kit,panels,true,side,from,target);
            if (hit.surface!=Surface::glass) continue;
            check(int(hit.key)==key && change(panels,hit,Skin::broken),"first contact");
            Burst burst;
            check(burst.prepare(*kit,hit,{},target-from,{},street,events),"actual pane");
            check(resolve(*kit,panels,true,side,from,target).surface!=Surface::glass,"hole open");
            track(burst,hit.point);
            ++events;
        }
        check(events>before+2,"probe each pane");
    }
    std::printf("%d real contacts passed\n",events);
}
#endif
}

int main(int argc, char** argv)
{
    const bool trace = argc==2 && std::string_view(argv[1])=="--trace";
    exercise();
    samples(trace);
    if (trace) return 0;
#ifdef COURT_CONTACTS
    installed();
#endif
    std::puts("Glass OK");
}
