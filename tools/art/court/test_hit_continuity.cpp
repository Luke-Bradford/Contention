// Standalone C++20 integration test. No engine headers or art packages required.
#include "hit_continuity.h"
#include "vent.h"
#include "door_contact.h"
#include "door_flight.h"
#include "panel_landing.h"
#include "steel_strike.h"
#include "plate_scars.h"
#include "window_glass.h"

#ifdef COURT_CONTACTS
#include "ltv_models.h"
#endif

#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
#include <limits>

namespace
{
using namespace CourtDoor;
using namespace CourtDoor::Damage;

void check(bool ok, const char* message)
{
    if (ok) return;
    std::fprintf(stderr,"Failed %s\n",message);
    std::exit(1);
}

bool same(Vec a, Vec b) { return (a-b).square()<1.e-12; }

constexpr Side::Point vertices[] = {
    {-65,102,110},{55,102,110},{55,102,166},{-65,102,166},
    {-55,99,179},{45,99,179},{45,99,216},{-55,99,216},
    {63,111,110},{95,111,110},{95,111,166},{63,111,166}
};
constexpr Side::Group plate{{-65,102,110},{55,102,166},
                           {{0,1,2,Surface::plate},{0,2,3,Surface::plate}}};
constexpr Side::Group window{{-55,99,179},{45,99,216},
                            {{4,5,6,Surface::glass},{4,6,7,Surface::glass}}};
constexpr Side::Group trim{{63,111,110},{95,111,166},
                          {{8,9,10,Surface::hardware},{8,10,11,Surface::hardware}}};
constexpr Side::Group whole[] = {window,plate}, metal[] = {plate}, fixed[] = {trim};
constexpr Side::Mesh closed{vertices,whole}, open{vertices,metal}, backup{vertices,fixed};
constexpr Vec hinge{54,102,125};
constexpr Side::Door door{hinge,{closed,open,open}}, filler{{},{backup,backup,backup}};
constexpr Side::Kit level{{},{},{backup,backup},{door,filler,filler,filler}};
const Side::Kit lean{Frame{}.turn({-.05,.02,0}),{0,0,-10},{backup,backup},{door,filler,filler,filler}};

Paint::Sheets sheets(double offset)
{
    Paint::Sheets result{};
    for (int i=0; i<3; ++i)
        result.panel[0][i] = {Vec{-65+offset,102,110}-hinge,Vec{55,102,110}-hinge,
                              Vec{55,102,166}-hinge,Vec{-65+offset,102,166}-hinge};
    return result;
}
const auto fresh = sheets(0), ash = sheets(3), stopped = sheets(6), bare = sheets(9);
constexpr Shape box{{-59,0,20},{.0008,.0002,.0005},1,8,
                    {{-59,-3,-36},{-59,3,-36},{59,-3,-36},{59,3,-36},
                     {-59,-3,36},{-59,3,36},{59,-3,36},{59,3,36}}};
const Model model{level,lean,fresh,ash,stopped,bare,{&box}};
constexpr Motion drive{{{12345,-2441,10},{{0,1,0},{-1,0,0},{0,0,1}}},{71,-38,0},{0,0,.3}};
constexpr auto front = Key::neg_front;
constexpr Response breakOff{true,Plate::shed,Paint::Finish::penetration,7.};
constexpr Glass::Plane street{{},{0,0,1}};
constexpr std::uint64_t id = 35;
constexpr double timeAtHit = 13.41;

Vec world(const Side::Kit& pose, Vec cabin)
{
    return drive.hull.hinge+drive.hull.axes.world(pose.origin+pose.axes.world(cabin));
}
Arrival aim(std::uint64_t order, double height, double x = 0, const Side::Kit& pose = level)
{
    return {id,order,timeAtHit,true,-1,world(pose,{x,700,height}),world(pose,{x,0,height})};
}

void smoke()
{
    using namespace CourtDoor::Vent;
    Vehicle car(model,id);
    const Response puncture{false,Plate::keep,Paint::Finish::penetration,6.};
    const auto hit = car.arrive(aim(1,140),drive,puncture);
    check(hit.mark.radius==6 && hit.lifetime==id,"accepted puncture");
    Trail trail;
    Draw draw;
    Source vent;
    const Vec wind{60,-40,0};
    check(locate(hit,car,drive,wind,vent) && (vent.point-hit.point).square()<1.e-8 &&
          same(vent.outward,hit.normal) && same(vent.velocity,drive.velocity(vent.point)),"mounted hole");
    const auto duplicate = car.arrive(aim(2,140),drive,puncture);
    check(!duplicate.painted && duplicate.mark.radius==0 && !trail.start(duplicate,car,drive,wind,3,0),
          "duplicate cannot vent");
    auto graze = aim(3,135);
    graze.from = world(level,{-75,700,135});
    const auto scrape = car.arrive(graze,drive,{false,Plate::keep,Paint::Finish::scrape,3.});
    check(scrape.mark.radius<0 && !trail.start(scrape,car,drive,wind,3,0),"no vent from scrape");
    Vehicle bent = car;
    const auto high = bent.arrive(aim(4,159,-21),drive,{false,Plate::bend,Paint::Finish::penetration,3.});
    check(high.changed && high.mark.v>high.mark.u && locate(high,bent,drive,wind,vent) &&
          (vent.point-high.point).square()<1.e-8 && same(vent.outward,high.normal),"other half of sheet");
    check(bent.swap(Body::damaged) && locate(high,bent,drive,wind,vent) &&
          (vent.point-world(lean,{-21,102,159})).square()<1.e-8,"lowered pin");
    check(!trail.start(hit,car,drive,{0,0,1},3,0) && !trail.start(hit,car,drive,wind,0,0),"input bounds");
    check(trail.start(hit,car,drive,wind,3,33) && !trail.read(0,1,draw),"empty initial volume");
    check(!trail.update(-.1,car,drive,wind) && trail.update(.1,car,drive,wind),"time order");
    auto turning = drive;
    turning.hull.axes = drive.hull.axes.turn({0,0,.04});
    check(trail.update(.2,car,turning,wind) && trail.read(.2,1,draw),"rotating plate");
    Trail jump = trail;
    auto distant = turning;
    distant.hull.hinge.x += 10000;
    check(!jump.update(.21,car,distant,wind) && jump.read(.25,1,draw) &&
          draw.scale.x<4 && draw.scale.y<4,"no bridge across teleport");
    const auto release = car.arrive(aim(4,130),drive,breakOff);
    check(release.changed && !trail.update(.25,car,turning,wind) && trail.read(.25,1,draw)
          && std::abs(draw.data[12]-.05)<1.e-6,"shed stops source, airborne smoke persists");
    check(!trail.read(1.71,1,draw) && trail.done(1.71) && draw.data[15]==0,"retired");
    check(!trail.start(hit,car,drive,wind,3,1),"missing door");

    Vehicle moving(model,id);
    auto shot = aim(1,140);
    shot.from = {0,700,140};
    shot.to = {0,0,140};
    Damage::Motion pose{};
    pose.speed = {600,0,0};
    const auto hole = moving.arrive(shot,pose,puncture);
    check(trail.start(hole,moving,pose,wind,3,7),"moving hole");
    Trail sparse = trail;
    for (int i=1; i<=181; ++i)
    {
        const double t = i/60.;
        pose.hull.hinge.x = 600.*t;
        check(trail.update(t,moving,pose,wind)==(i<=180),"duration");
        if (i%10==0) check(sparse.update(t,moving,pose,wind),"sparse");
        if (i==6 || i==45 || i==120 || i==180)
        {
            check(trail.read(t,.8,draw),"live smoke");
            if (i%10==0)
            {
                Draw other;
                check(sparse.read(t,.8,other) && same(other.centre,draw.centre) && other.data==draw.data,
                      "motion independent of update rate");
            }
            // Pass actual controls to the independent straight-line fixture.
            std::printf("%.17g %.17g %.17g %.17g",t,draw.centre.x,draw.centre.y,draw.centre.z);
            for (float f : draw.data) std::printf(" %.9g",double(f));
            std::puts("");
        }
    }
    check(trail.read(3.5,1,draw) && draw.data[12]==.5f && draw.data[13]==1.5f &&
          !trail.read(4.5,1,draw),"last smoke leaves");
    check(!trail.start(hole,Vehicle(model,id+1),pose,wind,3,0) && !trail.read(.2,1,draw),"reuse");
    check(trail.start(hole,moving,pose,wind,3,9),"restart");
    check(!trail.update(.26,moving,pose,wind) && !trail.update(.27,moving,pose,wind),"history gap");
    check(moving.swap(Body::burnt) && !trail.start(hole,moving,pose,wind,3,3),"wreck takes over");
}

void settle(Flight& flight, unsigned completed)
{
    Landing::Sequence sequence;
    unsigned count = 0;
    const auto flat = [](double,double) { return Ground{0,{0,0,1}}; };
    while (completed<1200 && flight.state()==Flight::State::moving)
    {
        RoadHit hit;
        flight.tick(flat,&hit);
        const auto cue = sequence.contact(++completed,hit,Landing::Bed::pavement,0.,13);
        if (cue.bed==Landing::Bed::none) continue;
        check(std::abs(cue.point.z)<1.e-6 && cue.gain>0. && cue.amount>0. &&
              cue.rebound==(count==1) && cue.seconds==completed*Flight::step,"strike on the road");
        ++count;
    }
    check(flight.state()==Flight::State::resting && count>=1 && count<=2,"audible landing");
}

void checkFlash(const Arrival& shot, const Impact& contact)
{
    check(shot.hit && contact.surface==Surface::plate && contact.lifetime==shot.vehicle &&
          shot.seconds==contact.seconds,"paired plate impact");
    Steel::Burst burst;
    const Steel::Look flash{100.,.25,{1.,.871,.527}};
    check(burst.start({contact.point,contact.normal},shot.to-shot.from,drive.velocity(contact.point),
                      Steel::Verdict::penetration,flash,12,false,[](Vec, Vec) { return true; }),
          "plate takes a flash");
    std::array<Steel::Draw,Steel::Burst::capacity> draws;
    check(burst.draw(draws,0.)==1 && same(draws[0].centre,contact.point) && !burst.ricochet,
          "flash on the actual entry point");
}

void sequence()
{
    Vehicle car(model,id);
    check(!car.split() && car.body()==Body::intact,"cheap first draw");
    auto oldAim = aim(1,120);
    oldAim.to = world(level,{0,180,120});
    check(car.arrive(oldAim,drive,breakOff).surface==Surface::none,"short finite shot");
    oldAim.end = End::placeholder180;
    oldAim.order = 2;
    const auto paint = car.arrive(oldAim,drive,{false,Plate::keep,Paint::Finish::penetration,4});
    check(paint.painted && !paint.changed && car.split() && paint.surface==Surface::plate &&
          paint.key==front && paint.seconds==timeAtHit && same(paint.point,world(level,{0,102,120})) &&
          same(paint.normal,drive.hull.axes.y),"move old endpoint to plate exactly once");
    checkFlash(oldAim,paint);
    const auto before = car.piece(front);
    check(before.skin==Skin::whole && before.paint[19]==4,"retained mark");

    Glass::Burst spray;
    Detached loose;
    const Debris slots{&spray,street,678,&loose,{-403,0,98}};
    const auto pane = car.arrive(aim(3,199),drive,breakOff,slots);
    check(pane.surface==Surface::glass && pane.changed && !pane.painted && !pane.detached && pane.scattered
        && car.piece(front).skin==Skin::broken && car.piece(front).paint==before.paint,"pane only");
    Glass::Draw flake;
    check(spray.read(0,0,flake) && same(flake.centre,pane.point) &&
          spray.read(spray.leading,spray.first,flake) && same(flake.centre,pane.landing) &&
          pane.landingSeconds==pane.seconds+spray.first && pane.landingSeconds>pane.seconds,"sound sync");
    for (auto shot : {aim(2,140),aim(3,140),aim(4,199)})
        check(car.arrive(shot,drive,breakOff).surface==Surface::none,"stale arrival or empty window");

    check(car.swap(Body::damaged) && car.piece(front).skin==Skin::broken,"immobilise");
    auto graze = aim(5,140,-20,lean);
    graze.from = world(lean,{-105,700,140});
    auto fold = car.arrive(graze,drive,{false,Plate::bend,Paint::Finish::scrape,3.});
    const auto bent = car.piece(front);
    check(fold.changed && fold.painted && bent.skin==Skin::bent && bent.paint[19]==4 &&
          bent.paint[23]==-3 && same(bent.relative.hinge,lean.origin+lean.axes.world(hinge)),"fold after paint");

    Vehicle survivor = car;
    for (auto body : {Body::disabled,Body::burnt,Body::turret_off})
    {
        check(survivor.swap(body),"wreck swap");
        const auto doorOnWreck = survivor.piece(front);
        const auto wanted = body==Body::disabled ? -113 : body==Body::burnt ? -116 : -110;
        check(doorOnWreck.skin==Skin::bent && doorOnWreck.paint[0]==wanted &&
              doorOnWreck.paint[19]==4 && doorOnWreck.paint[23]==-3 &&
              same(doorOnWreck.relative.hinge,{}) && same(doorOnWreck.relative.axes.y,{0,1,0}),"wreck socket");
        check(!survivor.swap(Body::intact) && !survivor.swap(Body::damaged),"no resurrection");
        check(survivor.arrive(aim(6,140),drive,breakOff).surface==Surface::none,"no shot on dead geometry");
    }

    const auto tear = car.arrive(aim(6,131,29,lean),drive,breakOff,slots);
    auto& flight = loose.flight;
    const Pose pose = flight.pose();
    check(tear.changed && tear.detached && !tear.scattered && tear.painted && loose.key==front &&
          loose.paint[19]==4 && loose.paint[23]==-3 && loose.paint[27]==7,"loose piece has final hit too");
    check(same(pose.hinge,world(lean,hinge)) && same(pose.axes.x,drive.hull.axes.world(lean.axes.x)) &&
          same(pose.axes.y,drive.hull.axes.world(lean.axes.y)),"release without pose jump");
    check(car.arrive(aim(7,142,0,lean),drive,breakOff).surface==Surface::none &&
          car.swap(Body::burnt) && car.piece(front).skin==Skin::missing &&
          car.piece(front).paint==Paint::PaintData{},"empty jamb stays empty");
    car = Vehicle(model,id+1);
    check(!car.split() && car.piece(front).skin==Skin::whole && car.piece(front).paint==Paint::PaintData{} &&
          car.arrive(aim(8,154),drive,breakOff).surface==Surface::none,"pool reuse");
    const auto flat = [](double,double) { return Ground{0,{0,0,1}}; };
    const Vec centre = pose.hinge+pose.axes.world(box.centre);
    flight.tick(flat);
    const auto moved = flight.pose();
    const auto dt = Flight::step;
    check(same(moved.hinge+moved.axes.world(box.centre),
               centre+(drive.velocity(centre)+slots.kick)*dt-Vec{0,0,490.5*dt*dt}),"spin contributes to speed");
    settle(flight,1);
    check(flight.state()==Flight::State::resting && loose.paint[27]==7,"settled independently");
}

void invalidInput()
{
    Vehicle car(model,id);
    const auto noHit = [&](Arrival shot, Motion motion)
    {
        const auto r = car.arrive(shot,motion,breakOff);
        check(r.surface==Surface::none && !car.split(),"bad arrival changed vehicle");
    };
    for (std::uint64_t order : std::array<std::uint64_t,4>{
        0,Arrival::invalidOrder,1ull<<32,std::numeric_limits<std::uint64_t>::max()})
        noHit(aim(order,140),drive);
    for (double bad : {std::numeric_limits<double>::quiet_NaN(),std::numeric_limits<double>::infinity()})
    {
        Motion m = drive;
        m.speed.y = bad;
        noHit(aim(1,140),m);
        m = drive;
        m.spin.z = bad;
        noHit(aim(1,140),m);
        m = drive;
        m.hull.hinge.x = bad;
        noHit(aim(1,140),m);
        m = drive;
        m.hull.axes.x.y = bad;
        noHit(aim(1,140),m);
        auto shot = aim(1,140);
        shot.from.z = bad;
        noHit(shot,drive);
        shot = aim(1,140);
        shot.to.x = bad;
        noHit(shot,drive);
    }
    check(car.arrive(aim(1,140),drive,{false,Plate::bend}).changed,"invalid input poisoned order");
    check(car.arrive(aim(Arrival::invalidOrder-1,140),drive,breakOff).changed,"upper valid order");
}

void fallback()
{
    Vehicle car(model,id);
    Arrival shot = aim(1,154);
    shot.hit = false;
    check(car.arrive(shot,drive,breakOff).surface==Surface::none,"miss");
    for (int side : {0,1,2})
    {
        shot = aim(shot.order+1,154);
        shot.side = side;
        check(car.arrive(shot,drive,breakOff).surface==Surface::none,"wrong or unknown side");
    }
    shot = aim(5,144);
    shot.seconds = std::numeric_limits<double>::quiet_NaN();
    check(car.arrive(shot,drive,breakOff).surface==Surface::none,"bad clock");
    Motion bad = drive;
    bad.hull.axes.z = {};
    check(car.arrive(aim(6,134),bad,breakOff).surface==Surface::none,"bad frame");
    const auto trimHit = car.arrive(aim(7,144,78),drive,breakOff);
    check(trimHit.surface==Surface::hardware && !car.split() && !trimHit.changed &&
          !car.swap(static_cast<Body>(50)) && car.piece(Key::none).skin==Skin::missing,"hardware and bad keys");
    const auto keep = car.arrive(aim(8,191),drive,{});
    check(keep.surface==Surface::glass && !car.split(),"no authorised reaction");
    const auto crack = car.arrive(aim(9,191),drive,breakOff);
    check(crack.changed && !crack.scattered && car.piece(front).skin==Skin::broken,"no glass budget");
    Vehicle copy = car;
    auto shed = car.arrive(aim(10,139),drive,breakOff);
    check(shed.changed && !shed.detached && car.piece(front).skin==Skin::missing,"no door budget");
    Detached piece;
    shed = copy.arrive(aim(10,139),drive,breakOff,{nullptr,street,0,&piece,{200,0,0}});
    check(shed.changed && !shed.detached && piece.key==Key::none &&
          copy.piece(front).skin==Skin::missing,"invalid kick cannot undo loss");
}

#ifdef COURT_CONTACTS
// Catch a crossed side, shape or hinge at compile time with the private tables.
consteval bool aligned(const Model& family, int i)
{
    const auto& mounted = family.intact.doors[i];
    const auto& lowered = family.damaged.doors[i];
    const Vec pivot = mounted.hinge;
    const auto& shape = *family.loose[i];
    if (shape.outwardY*pivot.y<=0 || shape.count<4 || shape.count>Shape::capacity) return false;
    if (pivot.x!=lowered.hinge.x || pivot.y!=lowered.hinge.y || pivot.z!=lowered.hinge.z) return false;
    for (int k=0; k<3; ++k)
    {
        const auto mesh = mounted.shape[k];
        if (mesh.vertices.data()!=lowered.shape[k].vertices.data()) return false;
        const auto& q = family.driving.panel[i][k];
        for (const auto point : {q.a,q.b,q.c,q.d})
        {
            bool found = false;
            for (auto v : mesh.vertices)
            {
                const double x = v.x-pivot.x-point.x, y = v.y-pivot.y-point.y, z = v.z-pivot.z-point.z;
                if (x*x+y*y+z*z<1.e-6) { found = true; break; }
            }
            if (!found) return false;
        }
    }
    return true;
}

static_assert(aligned(adc,0) && aligned(adc,1) && aligned(adc,2) && aligned(adc,3));
static_assert(aligned(edp,0) && aligned(edp,1) && aligned(edp,2) && aligned(edp,3));

void real(const Model& family)
{
    for (auto body : {Body::intact,Body::damaged})
    for (int i=0; i<4; ++i)
    {
        const auto key = static_cast<Key>(i);
        const auto& frame = body==Body::intact ? family.intact : family.damaged;
        const auto& shape = *family.loose[i];
        const int sign = i<2 ? 1 : -1;
        check(shape.outwardY==sign,"real shape side");
        Vehicle car(family,id);
        check(car.swap(body),"real body");
        const auto pin = car.piece(key).relative;
        check(same(drive.hull.hinge+drive.hull.axes.world(pin.hinge),world(frame,frame.doors[i].hinge)),
              "real hinge");
        bool found = false;
        std::uint64_t order = 0;
        for (int x=60; x>=-232 && !found; x-=2)
        {
            const auto ray = [&](double y) { return world(frame,{double(x),sign*y,132}); };
            Arrival shot{id,++order,timeAtHit,true,-sign,ray(800),ray(0)};
            Vehicle candidate = car;
            Detached part;
            const auto hit = candidate.arrive(shot,drive,breakOff,
                {nullptr,street,0,&part,drive.hull.axes.world(pin.axes.y)*(450.*sign)});
            if (hit.key!=key || !hit.painted) continue;
            check(hit.detached && part.key==key && part.paint[19]==7,"real tear");
            checkFlash(shot,hit);
            settle(part.flight,0);
            found = true;
        }
        check(found,"real panel unreachable");
    }
}
#endif
} // namespace

int main()
{
    sequence();
    smoke();
    fallback();
    invalidInput();
#ifdef COURT_CONTACTS
    real(adc);
    real(edp);
#endif
}
