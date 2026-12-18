// Standalone art check. Define COURT_PANELS with the generated header on the include path
// to run the same checks on the actual eight bent meshes in addition to the test plate.
#include "door_flight.h"
#include "panel_landing.h"
#ifdef COURT_PANELS
#include <door_profiles.h>
#include <fstream>
#endif

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
#include <limits>

namespace
{
using namespace CourtDoor;
constexpr Shape plate{{-70,0,20}, {.001,.0004,.0006}, 1, 8, {
    {-70,-4,-50},{70,-4,-50},{-70,-4,50},{70,-4,50},
    {-70,4,-50},{70,4,-50},{-70,4,50},{70,4,50}}};

void require(bool ok, const char* message)
{
    if (!ok)
    {
        std::fprintf(stderr, "Failed: %s\n", message);
        std::exit(1);
    }
}

int flights = 0, singles = 0, doubles = 0;
double earliest = 6., latest = 0.;

void longTurn()
{
    Frame axes;
    for (int i=0; i<1000000; ++i)
    {
        axes = axes.turn({.0123,.0101,.0064});
        require(axes.valid(), "orientation drift");
    }
}

void contacts()
{
    using namespace Landing;
    const auto nan = std::numeric_limits<double>::quiet_NaN();
    const RoadHit hit{{13.,-200.,44.},{0.,.6,.8},{-240.,-300.,-400.},400.};
    Sequence seq;
    require(seq.contact(1,hit,Bed::none,0.,0).bed==Bed::none, "unknown surface");
    RoadHit bad = hit;
    bad.normal = {};
    require(seq.contact(2,bad,Bed::earth,0.,0).bed==Bed::none, "missing normal");
    bad = hit;
    bad.impulse = nan;
    require(seq.contact(3,bad,Bed::earth,0.,0).bed==Bed::none, "invalid load");
    bad = hit;
    bad.incoming = hit.normal*(-60.);
    require(seq.contact(4,bad,Bed::earth,0.,0).bed==Bed::none, "gentle rolling");
    const Cue dry = seq.contact(5,hit,Bed::earth,0.,2);
    require(dry.take==2 && !dry.rebound && dry.basis.valid()
            && dry.basis.x.x<-.99 && dry.basis.z.dot(hit.normal)>.9999, "slope and slide");
    const Cue wet = Sequence{}.contact(5,hit,Bed::earth,1.,2);
    const Cue paved = Sequence{}.contact(5,hit,Bed::pavement,0.,2);
    require(wet.gain==dry.gain && wet.gain>0. && wet.amount==0., "wet suppresses dust only");
    require(paved.gain>dry.gain && paved.amount<dry.amount && paved.size<dry.size
            && paved.duration<dry.duration, "pavement rings louder with less dust");
    require(seq.contact(23,hit,Bed::earth,0.,2).bed==Bed::none, "too early");
    require(seq.contact(27,hit,Bed::earth,0.,2).bed==Bed::none, "continuous contact");
    require(seq.contact(18,hit,Bed::earth,0.,2).bed==Bed::none, "out of order");
    const Cue echo = seq.contact(32,hit,Bed::earth,0.,2);
    require(echo.rebound && echo.take==0 && echo.pitch>dry.pitch && echo.gain<=dry.gain*.52
            && echo.amount<dry.amount, "different secondary strike");
    require(seq.contact(67,hit,Bed::earth,0.,2).bed==Bed::none, "no third strike");
    seq = {};
    require(seq.contact(5,hit,Bed::earth,0.,2).gain==dry.gain, "reuse");
    Draw draw;
    for (auto cue : {dry, paved, echo})
    {
        require(pose(draw,cue,cue.duration*.5,{1000,20,30},{0,0,1},1.), "live volume");
        const Vec origin = draw.centre-draw.axes.x*(draw.scale.x*100./6.)-draw.axes.z*(43.75*draw.scale.z);
        require((origin-cue.point).square()<1.e-10 && draw.data[0]==.5f && draw.data[3]<0.f
                && std::abs(draw.data[3])<=draw.scale.x*.06001, "stationary source and limited drift");
        for (const auto v : draw.data) require(std::isfinite(v), "finite shader data");
    }
    require(!pose(draw,wet,.01,{},{},1.) && draw.data[1]==0.f, "clear stale draw");
    for (double age : {-.001, dry.duration, nan})
        require(!pose(draw,dry,age,{},{},1.), "expire");
}

void launch()
{
    Flight f;
    const Pose start{{4200,-5400,160}, Frame{}.turn({0,0,1.13})};
    const Vec drift{350,200,0}, kick = start.axes.world({0,200,100});
    const auto floor = [](double, double) { return Ground{0,{0,0,1}}; };
    const auto missing = [](double, double) { return Ground{}; };
    require(f.tick(floor) == Flight::State::inactive, "unused slot");
    require(!f.release(plate,start,drift,{},plate.centre,kick*(-1)), "kick into cabin");
    Shape bad = plate;
    bad.count = Shape::capacity+1;
    require(!f.release(bad,start,drift,{},plate.centre,kick), "point limit");
    bad = plate;
    bad.points[2].x = std::numeric_limits<double>::quiet_NaN();
    require(!f.release(bad,start,drift,{},plate.centre,kick), "invalid support");
    require(f.release(plate,start,drift,{},plate.centre,kick), "centre kick");
    require((f.pose().hinge-start.hinge).square()<1e-12, "first pose on hinge");
    for (int i=0; i<30; ++i) f.tick(floor);
    const Vec expected = start.hinge+(drift+kick)*.25-Vec{0,0,981*.25*.25/2};
    require((f.pose().hinge-expected).square()<1e-12, "ballistic arc and inherited speed");
    require((f.pose().axes.x-start.axes.x).square()<1e-12, "centre kick does not invent spin");
    require(f.tick(missing) == Flight::State::inactive, "unavailable terrain");

    for (int direction : {-1,1})
    {
        const Vec contact = plate.centre+Vec{direction*55.,0,0};
        require(f.release(plate,start,drift,{},contact,kick), "off-axis kick");
        f.tick(floor);
        require(direction*f.pose().axes.x.dot(start.axes.y)>0, "spin follows lever arm");
    }
}

template<class Surface>
void landing(const Shape& panel, const Surface& floor, double pinX)
{
    Flight f;
    for (int i=0; i<24; ++i)
    {
        const Frame axes = Frame{}.turn({0,0,i*.26179938779915});
        Vec pin = axes.world({pinX,104.8*panel.outwardY,126});
        pin.z += floor(0,0).height;
        const Vec drift = axes.world({(i%3)*175.,0,0});
        const Vec kick = axes.world({0,panel.outwardY*(260.+i%4*100.),110.+(i%5)*45.});
        const Vec hit = panel.centre+Vec{(i%5-2)*27.,0.,(i%7-3)*11.};
        Flight fresh;
        require(fresh.release(panel,{pin,axes},drift,{},hit,kick), "fresh slot");
        require(f.release(panel,{pin,axes},drift,{},hit,kick), "pool reuse");
        double inside = 0;
        for (int k=0; k<panel.count; ++k)
        {
            const double y = panel.outwardY*(panel.centre+panel.points[k]).y;
            if (y<inside) inside = y;
        }
        bool airborne = true;
        Landing::Sequence sequence;
        int events = 0;
        double first = 0., gain = 0.;
        for (int j=1; j<=720 && f.state()==Flight::State::moving; ++j)
        {
            RoadHit road{};
            f.tick(floor, &road);
            fresh.tick(floor);
            const Pose p = f.pose(), q = fresh.pose();
            require(f.state()==fresh.state() && (p.hinge-q.hinge).square()==0
                    && (p.axes.x-q.axes.x).square()==0 && (p.axes.y-q.axes.y).square()==0
                    && (p.axes.z-q.axes.z).square()==0, "slot reuse changes the motion");
            require(p.axes.valid(), "rigid orientation");
            double gap = 1.e6;
            for (int k=0; k<panel.count; ++k)
            {
                const Vec point = p.hinge+p.axes.world(panel.centre+panel.points[k]);
                const double height = point.z-floor(point.x,point.y).height;
                if (height<gap) gap = height;
                if (airborne)
                {
                    const Vec relative = point-pin-drift*(j*Flight::step);
                    require(relative.dot(axes.y)*panel.outwardY >= inside-1.e-6, "cabin clearance");
                }
            }
            const auto cue = sequence.contact(j,road,Landing::Bed::earth,0.,unsigned(i));
            if (cue.bed!=Landing::Bed::none)
            {
                require(gap<.2 && road.impulse>0. && road.incoming.dot(road.normal)<-80., "ground strike");
                const Vec pt = cue.point;
                require(std::abs(pt.z-floor(pt.x,pt.y).height)<1.e-6, "reported point on terrain");
                bool edge = false;
                for (int k=0; k<panel.count; ++k)
                {
                    const Vec v = p.hinge+p.axes.world(panel.centre+panel.points[k])-pt;
                    if (v.x*v.x+v.y*v.y<1.e-10 && std::abs(v.z)<.151) edge = true;
                }
                require(edge && cue.basis.valid() && cue.seconds==j*Flight::step, "edge and time");
                require(cue.gain>0. && cue.gain<=1. && cue.rebound==(events==1), "response");
                if (events==0)
                {
                    first = cue.seconds;
                    gain = cue.gain;
                    if (first<earliest) earliest = first;
                    if (first>latest) latest = first;
                }
                else require(cue.seconds-first>.15 && cue.gain<gain, "distinct softer rebound");
                ++events;
                require(sequence.contact(j,road,Landing::Bed::earth,0.,unsigned(i)).bed==Landing::Bed::none,
                        "one sound per tick");
            }
            require(gap > -1.e-6, "no buried support");
            if (gap < .2) airborne = false;
            if (f.state()==Flight::State::resting) require(gap<.2, "no hovering");
        }
        ++flights;
        if (events==1) ++singles;
        if (events==2) ++doubles;
        require(events>=1 && events<=2, "one primary and at most one rebound");
        require(f.state()==Flight::State::resting, "settled within six seconds");
        const Pose p = f.pose();
        require(std::abs(p.axes.y.dot(floor(p.hinge.x,p.hinge.y).normal))>.9, "broad side down");
        RoadHit last{};
        last.impulse = 1.;
        f.tick([](double, double) { require(false, "sleep costs no samples"); return Ground{}; },&last);
        require(last.impulse==0., "no stale sound during sleep");
        require((f.pose().hinge-p.hinge).square()==0, "sleep holds the last position");
    }
}
#ifdef COURT_PANELS
// Private check on 40 m patches where the Vale relief completely replaces the
// coarse heights. The default two steps per cell sample every other grade point.
struct Patch
{
    double z[41][41]{};

    void read(std::ifstream& grade, int east, int north)
    {
        for (int j=0; j<=40; ++j)
            for (int i=0; i<=40; ++i)
            {
                const int index = 2049*2*(north+j-20)+2*(east+i-20);
                float pair[2]{};
                grade.seekg(index*8);
                grade.read(reinterpret_cast<char*>(pair),sizeof(pair));
                require(grade.good() && std::isfinite(pair[0]) && pair[1]==1, "full relief patch");
                z[j][i] = pair[0];
            }
    }

    Ground operator()(double x, double y) const
    {
        x = 20+x/100;
        y = 20-y/100;
        require(x>=0 && x<40 && y>=0 && y<40, "inside grade patch");
        const int i = int(x), j = int(y);
        const double h = z[j][i], u = x-i, v = y-j;
        const double dx = u>=v ? z[j][i+1]-h : z[j+1][i+1]-z[j+1][i];
        const double dy = u>=v ? z[j+1][i+1]-z[j][i+1] : z[j+1][i]-h;
        const Vec n{-dx,dy,1};
        return {100*(h+u*dx+v*dy),n*(1/std::sqrt(n.square()))};
    }
};
#endif
}

int main(int argc, char** argv)
{
    longTurn();
    launch();
    contacts();
    const CourtDoor::Shape* panels[] = {
        &plate,
#ifdef COURT_PANELS
        &CourtDoor::adc_ltv_neg_front, &CourtDoor::adc_ltv_neg_rear,
        &CourtDoor::adc_ltv_pos_front, &CourtDoor::adc_ltv_pos_rear,
        &CourtDoor::edp_ltv_neg_front, &CourtDoor::edp_ltv_neg_rear,
        &CourtDoor::edp_ltv_pos_front, &CourtDoor::edp_ltv_pos_rear,
#endif
    };
    int index = 0;
    for (const auto* panel : panels)
    {
        const double x = (index++%2) ? 72.8 : -96.;
        for (double slope : {0.,.16,-.12})
        {
            const Vec n{0,-slope,1};
            landing(*panel, [=](double, double y) {
                return Ground{slope*y,n*(1/std::sqrt(n.square()))};
            }, x);
        }
    }
#ifdef COURT_PANELS
    require(argc==2, "pass the Vale grade.rg32f path");
    std::ifstream grade(argv[1],std::ios::binary);
    require(grade.is_open(), "cannot open private grade file");
    for (const auto& centre : {Vec{95,415,0},Vec{755,755,0},Vec{385,585,0}})
    {
        Patch patch;
        patch.read(grade,int(centre.x),int(centre.y));
        for (int j=1; j<=8; ++j)
            landing(*panels[j],patch,(j%2) ? 72.8 : -96.);
    }
#else
    (void)argc;
    (void)argv;
#endif
    std::printf("Flights %d single %d double %d first time %.5f..%.5f s\n",
                flights,singles,doubles,earliest,latest);
    std::puts("Door flight checks passed");
}
