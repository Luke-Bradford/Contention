// Standalone. Define COURT_PLATES to include the generated sheet coordinates.
#include "plate_scars.h"
#ifdef COURT_PLATES
#include <plate_sheets.h>
#endif

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
#include <limits>

namespace
{
using namespace CourtDoor;
using namespace CourtDoor::Paint;

void require(bool ok, const char* label)
{
    if (!ok)
    {
        std::fprintf(stderr, "Failed: %s\n",label);
        std::exit(1);
    }
}

Vec sample(const Quad& q, double u, double v)
{
    return q.a + (q.c-q.a)*(u<v ? u : v) + (u>=v ? (q.b-q.a)*(u-v) : (q.d-q.a)*(v-u));
}

void checkSheet(const Quad& q, Key k)
{
    for (int i=0; i<=20; ++i)
    for (int j=0; j<=20; ++j)
    {
        const Vec p = sample(q,i*.05,j*.05);
        const Slot m = project(q,k,p,{1,2,3},Finish::penetration,5.);
        require(m.radius==5 && (sample(q,m.u,m.v)-p).square()<1.e-9,"both faces and fold");
    }
}

void synthetic()
{
    static_assert(width(Key::neg_front)==160.f && width(Key::pos_front)==160.f);
    static_assert(width(Key::neg_rear)==138.f && width(Key::pos_rear)==138.f);
    constexpr Key key = Key::neg_front;
    const Quad q{{0,0,0},{160,0,0},{160,0,52},{4,18,40}};
    checkSheet(q,key);
    for (double x : {.9999, 1., 1.0001})
    {
        // Both cross products have length x in cm squared.
        const Quad tiny{{0,0,0},{x,0,0},{x,0,1},{0,0,1}};
        require(tiny.valid()==(x>1.),"minimum squared normal");
        for (double u : {.25, .75})
        {
            const Slot m = project(tiny,key,sample(tiny,u,.5),{0,1,0},Finish::penetration,1.);
            require((m.radius>0)==(x>1.),"reject either face at reciprocal clamp");
        }
    }
    Sheets s{};
    s.panel[0][0] = q;
    s.panel[0][2] = q;
    s.panel[0][2].d.y = 23.;
    Side::Kit pose{};
    pose.axes = Frame{}.turn({.2,-.3,1.57});
    Panels panels{};
    History h{};
    Contact c{Surface::plate,key,{},{},{115.,0.,12.},Skin::whole};
    const Vec heading = pose.axes.world({-1.,-2.,1.});
    auto record = [&] { return h.record(pose,s,panels,c,heading,Finish::scrape,3.); };
    require(record() && !record(),"single mark");
    const PaintData old = h.pack(s,key,Skin::whole);
    History direct{};
    Slot hit{};
    auto apply = [&] {
        return direct.recordLocal(s,panels[0],c,{-1.,-2.,1.},Finish::scrape,3.,&hit);
    };
    require(!direct.any() && apply() && direct.any() && hit.radius==-3,"split on first bounce");
    require(!apply() && hit==Slot{} && direct.pack(s,key,panels[0])==old,"same result without resolving twice");
    c.local = {120.,0.,8.};
    for (Surface surface : {Surface::none, Surface::glass, Surface::hardware})
    {
        c.surface = surface;
        require(!apply(),"ignore non-metal contacts");
    }
    c.surface = Surface::plate;
    for (Key invalid : {Key(-1),Key::none,Key(63)})
    {
        c.key = invalid;
        require(!apply() && !record(),"invalid key before indexing");
    }
    c.key = key;
    require(!direct.recordLocal(s,Skin::bent,c,{1.,2.,3.},Finish::scrape,3.),"stale local contact");
    c.observed = Skin::bent;
    c.local = sample(s.panel[0][2],.28,.76);
    require(direct.recordLocal(s,Skin::bent,c,{1.,2.,3.},Finish::penetration,7.),"second hit on folded steel");
    const PaintData repeated = direct.pack(s,key,Skin::bent);
    require(repeated[19]==-3 && repeated[23]==7 && repeated[20]==.28f && repeated[21]==.76f,"both traces");
    direct = {};
    require(!direct.any() && direct.pack(s,key,Skin::bent)==PaintData{},"reset vehicle");
    c.observed = Skin::whole;
    c.local = {115.,0.,12.};
    History sparse{};
    sparse.doors[0].slots[3] = h.doors[0].slots[0];
    const PaintData last = sparse.pack(s,key,Skin::whole);
    require(last[3]==160 && last[19]==0 && last[31]==-3,"only last slot populated");
    for (bool first : {true,false})
    {
        Sheets bad = s;
        (first ? bad.panel[0][0].b : bad.panel[0][0].d) = q.c;
        require(h.pack(bad,key,Skin::whole)==PaintData{},"suppress both halves of degenerate sheet");
        History empty{};
        require(!empty.recordLocal(bad,Skin::whole,c,{1.,2.,3.},Finish::penetration,4.) && !empty.any(),
                "no split for a degenerate sheet");
    }
    for (double distance : {.05,.0999,.10,.1001})
    {
        const Slot mark = project(q,key,c.local+Vec{0.,distance,0.},heading,Finish::penetration,3.);
        require((mark.radius>0)==(distance<.10),"strict one millimetre limit");
    }
    require(old[3]==160 && old[19]==-3 && std::abs(old[18]-std::atan2(1.,-1.))<1.e-6,"travel direction");
    require(change(panels,c,Skin::bent) && !record(),"stale pose");
    const PaintData bent = h.pack(s,key,Skin::bent);
    require(old[13]!=bent[13] && old[16]==bent[16] && old[17]==bent[17],"follows bend");
    c.observed = Skin::bent;
    require(change(panels,c,Skin::missing) && !record(),"gone");
    require(h.pack(s,key,Skin::missing)==PaintData{} && h.pack(s,key,Skin::bent)==bent,"loose only");
    require(h.pack(s,Key::pos_front,Skin::whole)==PaintData{} && !s.get(Key(-1),Skin::whole)
            && !s.get(key,Skin(-1)) && !s.get(Key::none,Skin::whole),"isolation");
    panels[0] = Skin::bent;
    for (Surface surface : {Surface::none, Surface::glass, Surface::hardware})
    {
        c.surface = surface;
        require(!record(),"only steel");
    }
    const double nan = std::numeric_limits<double>::quiet_NaN();
    for (Vec v : {Vec{},Vec{nan,1.,2.},Vec{0.,-1.,0.}})
        require(!project(q,key,c.local,v,Finish::scrape,3.).radius,"invalid scrape direction");
    for (double r : {nan,0.,-1.,100.})
        require(!project(q,key,c.local,heading,Finish::penetration,r).radius,"bad radius");
    for (Vec p : {Vec{nan,0.,0.},Vec{300.,0.,1.},Vec{110.,2.,10.}})
        require(!project(q,key,p,heading,Finish::penetration,3.).radius,"off plate");
    require(!project(q,key,c.local,heading,Finish::none,3.).radius,"no verdict");

    Marks m{};
    for (float r : {1.f,-2.f,3.f,4.f,5.f})
        require(m.add({.2f,.4f,0.f,r}),"insert");
    require(m.slots[0].radius==1 && m.slots[1].radius==3 && !m.add({.4f,0.f,0.f,-1.f}),"keep punctures");
    require(m.add({0.f,0.f,0.f,6.f}) && m.slots[0].radius==3 && m.slots[3].radius==6,"bound");
}

#ifdef COURT_PLATES
void fitted(const Sheets& running, const Sheets& wreck)
{
    Side::Kit pose{};
    pose.axes = Frame{}.turn({.12,-.04,0.});
    for (int i=0; i<4; ++i)
    for (int shape=0; shape<3; ++shape)
    {
        const Key k = Key(i);
        const Skin skin = Skin(shape);
        const Quad& q = *running.get(k,skin);
        checkSheet(*wreck.get(k,skin),k);
        Panels p{};
        p[i] = skin;
        History h{}, local{};
        const Vec arrow = pose.axes.world({.5,i<2 ? -1. : 1.,-.2});
        for (double x : {.24, .72})
        {
            const Vec point = sample(q,x,.42);
            Contact c{Surface::plate,k,{},{},point,skin};
            require(h.record(pose,running,p,c,arrow,Finish::penetration,4.),"valid plate contact");
            require(local.recordLocal(running,skin,c,{.5,i<2 ? -1. : 1.,-.2},Finish::penetration,4.),"local");
        }
        const PaintData mark = h.pack(wreck,k,skin);
        require(local.pack(wreck,k,skin)==mark,"pre-resolved transfer");
        require(mark[19]==4 && mark[23]==4 && mark[16]<.25 && mark[20]>.7,"both faces");
        require(mark[3]==width(k) && mark[0]==float(wreck.get(k,skin)->a.x),"wreck basis");
        const PaintData loose = h.pack(running,k,Skin::bent);
        for (int j=16; j<32; ++j)
            require(loose[j]==mark[j],"same marks during separation");
    }
}
#endif
}

int main()
{
    synthetic();
#ifdef COURT_PLATES
    for (const Sheets* s : {&adc_ltv_burnt,&adc_ltv_disabled,&adc_ltv_turret_off})
        fitted(adc_ltv_driving,*s);
    for (const Sheets* s : {&edp_ltv_burnt,&edp_ltv_disabled,&edp_ltv_turret_off})
        fitted(edp_ltv_driving,*s);
    for (const Sheets* s : {&adc_ltv_driving,&edp_ltv_driving})
        for (int i=0; i<4; ++i)
            for (int j=0; j<3; ++j)
                checkSheet(s->panel[i][j],Key(i));
#endif
    std::puts("Plate tests passed");
}
