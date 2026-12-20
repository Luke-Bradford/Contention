// Compile with the generated header and run with plate.raw [Steel907/Mesh].
#include "ardent_sides.h"
#include "brew_capture.h"
#include "keel_flight.h"
#include "plate_scuff.h"
#ifdef COURT_SPUR
#include "spur_sides.h"
#endif

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <iostream>
#include <limits>
#include <stdexcept>

using namespace CourtDoor;
using namespace CourtDoor::Capture;
namespace A = CourtDoor::Ardent;

void check(bool ok)
{
    if (!ok) throw std::runtime_error("Unexpected armour response");
}

void turretTest()
{
    // An asymmetric proxy. At rest the box must be supported, but a
    // nose-down launch can meet a climbing bank with the tube first.
    Turret body;
    body.centre = {0,0,52};
    body.inverse = {.000074,.000163,.000056};
    for (double x : {-125.,125.})
        for (double y : {-193.,193.})
            for (double z : {-52.,54.})
                body.points[body.count++] = {x,y,z};
    body.points[body.count++] = {0,585,0};
    TurretFlight flight;
    const Pose ring{{-210,0,187},{}};
    const Vec speed{-334,0,990};
    check(!flight.release(Turret{},ring,speed,{}));
    auto invalid = body;
    invalid.inverse.y *= 10000.; // cm^-2 misread as m^-2
    check(!flight.release(invalid,ring,speed,{}));
    invalid.inverse.y = body.inverse.y/10000.;
    check(!flight.release(invalid,ring,speed,{}));
    check(!flight.release(body,{{1.e9,0,0},{}},speed,{}));
    check(!flight.release(body,ring,speed,{0,0,13}));
    static_assert(TurretFlight::step==1./240.);
    for (double grade : {0.,.14})
    {
        auto ground = [grade](double, double y)
        {
            const Vec n{0,-grade,1};
            return Ground{grade*y,n*(1./std::sqrt(n.square()))};
        };
        check(flight.release(body,ring,speed,{-.1,0,0}));
        check((flight.pose().hinge-ring.hinge).square()<1e-12);
        int first = 0;
        for (int tick=1; tick<=1680; ++tick)
        {
            RoadHit hit;
            const auto state = flight.tick(ground,&hit);
            check(state!=TurretFlight::State::inactive);
            const auto pose = flight.pose();
            check(pose.axes.valid());
            double gap = 1e6;
            for (int i=0; i<body.count; ++i)
            {
                const auto p = pose.hinge+pose.axes.world(body.centre+body.points[i]);
                const double d = p.z-ground(p.x,p.y).height;
                gap = d<gap ? d : gap;
            }
            check(gap>-.0001);
            if (!first && hit.impulse>0)
            {
                first = tick;
                check(hit.point.y>500 && hit.incoming.z<0);
                check(std::abs(hit.point.z-grade*hit.point.y)<1e-6);
            }
            if (state==TurretFlight::State::resting)
            {
                check(gap<.16);
                check(flight.tick(ground,&hit)==state && hit.impulse==0);
                check((flight.pose().hinge-pose.hinge).square()==0);
                break;
            }
        }
        check(first && flight.state()==TurretFlight::State::resting);
    }
    check(flight.release(body,ring,speed,{}));
    check(flight.tick([](double,double){ return Ground{}; })==TurretFlight::State::inactive);
}

template<class Plates>
void test(const Plates& mesh, const Mesh* driving)
{
    int contacts = 0;
    for (int i=0; i<A::count; ++i)
    {
        const Pose body{{-17600.,9000.,350.},turn(i*49.)};
        const auto pose = A::mount(body,i);
        const auto y = pose.axes.y;
        const Vec point = pose.hinge+pose.axes.z*11.;
        Vec start = point+y*900.;
        Face under{point-y*21.,y};
        auto trace = [&]()
        {
            if (!driving) return;
            double distance = 1100.;
            Vec normal;
            check(driving->intersect(body,start,y*(-1.),distance,normal));
            under = {start-y*distance,normal};
        };
        trace();
        A::History history;
        Flight loose;
        auto contact = [&](int seq, Verdict v, Vec kick, Part part=Part::hull, int key=89)
        {
            return history.record(key,seq,mesh,body,part,under,start,v,&loose,{}, {},kick);
        };
        check(contact(1,Verdict::penetration,y*500.).index==-1);
        history.reset(89);
        check(contact(1,Verdict::unknown,y*500.).index==-1);
        check(contact(1,Verdict::penetration,y*500.).index==-1);
        check(contact(2,Verdict::penetration,y*500.,Part::barrel).index==-1);
        check(contact(4,Verdict::penetration,y*500.,Part::hull,42).index==-1);
        auto scrape = contact(3,Verdict::bounce,y*500.);
        check(scrape.index==i && !scrape.released && history.panels()[i].damage==1);
        check((scrape.face.point-start).square()<(under.point-start).square());
        check(!contact(4,Verdict::penetration,y*(-500.)).released);
        check(!history.panels()[i].gone && history.panels()[i].damage==2);
        check(contact(5,Verdict::bounce,y*500.).index==-1 && history.panels()[i].damage==2);
        start = start+pose.axes.x*16.;
        under.point = under.point+pose.axes.x*16.;
        trace();
        const auto released = contact(6,Verdict::penetration,y*460.+Vec{0,0,118});
        check(released.index==i && released.released && history.panels()[i].gone);
        check(contact(7,Verdict::penetration,y*500.).index==-1);
        check((loose.pose().hinge-pose.hinge).square()<1e-10);
        const auto data = history.panels()[i].pack(i,0.);
        check(data[1]==2. && std::abs(data[2])<.01 && std::abs(data[3]-11.)<.01);
        for (int time=0; time<600; ++time)
        {
            history.advance(Flight::step);
            loose.tick([](double x, double)
            {
                return Ground{348.+.018*(x+17600.),unit({-.018,0,1})};
            });
            check(loose.state()!=Flight::State::inactive);
            check((loose.pose().hinge-pose.hinge).dot(y)>=-.001);
        }
        check(loose.state()==Flight::State::resting);
        const auto end = loose.pose();
        RoadHit impact;
        loose.tick([](double,double){ return Ground{}; },&impact);
        check((loose.pose().hinge-end.hinge).square()==0. && impact.impulse==0.);
        for (int j=0; j<A::count; ++j)
        {
            check(history.panels()[j].gone==(j==i));
            const auto before = A::mount(body,j), after = history.mounted(body,j);
            const bool adjacent = i/7==j/7 && std::abs(i-j)==1;
            check(((after.axes.z-before.axes.z).square()>.01)==adjacent);
            const Vec pin{0,-1.8,37.2};
            check((after.hinge+after.axes.world(pin)-before.hinge-before.axes.world(pin)).square()<1e-10);
        }
        history.reset(93);
        for (auto m : history.panels()) check(!m.gone && !m.damage && m.bend==0.);
        ++contacts;
    }
    std::cout << contacts << (driving ? " driving" : " synthetic") << " positions passed\n";
}

void scuffTest()
{
    using namespace CourtDoor::Scuff;
    const auto plane = [](double x, double y) { return .18*x-.07*y; };
    const Vec axis{-.18,.07,1.};
    const RoadHit hit{{0,0,0},axis*(1./std::sqrt(axis.square())),{54,550,-411},290};
    Trail trail;
    Patch mark;
    using R = Receiver;
    auto record = [&](int t, RoadHit sample, R surface, double wet)
    {
        return trail.record(t,sample,surface,wet,916,plane,mark);
    };
    check(!record(0,hit,R::soil,0.));
    check(!record(75,hit,R::none,0.));
    check(!record(76,hit,R::paving,1.2));
    RoadHit bad = hit;
    bad.impulse = 75.;
    check(!record(77,bad,R::soil,0.));
    bad = hit;
    bad.incoming.z = 1400.;
    check(!record(77,bad,R::soil,0.));
    bad.point.x = std::numeric_limits<double>::quiet_NaN();
    bad.incoming = hit.incoming;
    check(!record(77,bad,R::soil,0.));
    check(!trail.record(78,hit,R::soil,0.,916,[&](double x,double y)
    {
        return y>35. ? std::numeric_limits<double>::quiet_NaN() : plane(x,y);
    },mark));
    check(mark.count==0);
    check(record(78,hit,R::soil,0.));
    check(mark.count==92);
    const auto first = mark.faces[0];
    double extent = 0.;
    for (int i=0; i<mark.count; ++i)
    {
        const auto& f = mark.faces[i];
        check((f.b-f.a).cross(f.c-f.a).z>0.);
        check(f.colour.finite() && f.roughness>0. && f.roughness<=1.);
        for (auto v : {f.a,f.b,f.c})
        {
            const double dz = v.z-plane(v.x,v.y);
            check(dz>=-.401 && dz<12.);
            check(std::abs(v.x)<44.);
            extent = std::max(extent,v.y);
        }
    }
    check(extent>55.);
    check(!record(80,hit,R::soil,0.) && !mark.count);
    check(record(117,hit,R::soil,.8));
    check(mark.faces[0].roughness<first.roughness);
    check(record(163,hit,R::paving,0.));
    const auto rub = mark.faces[0];
    check(Trail{}.record(163,hit,R::soil,0.,916,plane,mark));
    check((rub.b-rub.c).square()<(mark.faces[0].b-mark.faces[0].c).square());
    check(!record(199,hit,R::soil,0.) && !mark.count);
    trail = Trail{};
    check(record(78,hit,R::soil,0.));
    check((mark.faces[0].a-first.a).square()==0.);
    check((mark.faces[0].colour-first.colour).square()==0.);
    const RoadHit drop{{},{0,0,1},{0,0,-290},180.};
    auto floor = [](double,double) { return 0.; };
    check(Trail{}.record(45,drop,R::soil,0.,0,floor,mark));
    check(mark.faces[0].a.x<0.);
    check(Trail{}.record(45,drop,R::soil,0.,180,floor,mark));
    check(mark.faces[0].a.x>0.);
    check(!Trail{}.record(45,drop,R::soil,0.,0,[](double,double){return 64.;},mark));
    check(!mark.count);
}

int main(int argc, char** argv)
{
    if (argc<2 || argc>3) return 1;
    turretTest();
#ifdef COURT_SPUR
    const std::filesystem::path kit = argv[1];
    const Spur::Set mesh{{readPart(kit/"Deep.raw"),readPart(kit/"Lift.raw"),readPart(kit/"Fold.raw")}};
    check(mesh.ready() && !Spur::Set{}.ready());
    // Probe above a wheel at three heights. Only the deep hem reaches
    // 96 cm here. All variants clear the lower shot and stop the upper.
    const Pose rig{{},turn(0)};
    for (int i=0; i<A::count; ++i)
    {
        const Pose pose = A::mount(rig,i);
        const auto y = pose.axes.y;
        for (const double h : {85.,96.,114.})
        {
            A::History state;
            state.reset(111);
            const Vec p = pose.hinge+Vec{0,0,h-124.};
            const auto result = state.record(111,1,mesh,rig,Part::hull,{p-y*30.,y},p+y*300.,
                                             Verdict::bounce);
            const bool hit = h>100. || (h==96. && Spur::station[i]==0);
            check(result.index==(hit ? i : -1));
            check(state.panels()[i].damage==(hit ? 1 : 0));
        }
    }
#else
    const auto mesh = readPart(argv[1]);
#endif
    scuffTest();
    test(mesh,nullptr);
    if (argc==3)
    {
        const auto hull = readPart(std::filesystem::path(argv[2])/"adc_mbt_Hull.raw");
        test(mesh,&hull);
    }
    return 0;
}
