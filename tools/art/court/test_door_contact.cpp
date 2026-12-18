// Build with COURT_CONTACTS and the generated private header for both LTV families.
#include "door_contact.h"
#ifdef COURT_CONTACTS
#include <door_surfaces.h>
#include <fstream>
#include <string>
#endif

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
#include <limits>

namespace
{
using namespace CourtDoor;
using namespace CourtDoor::Side;

void require(bool ok, const char* label)
{
    if (!ok)
    {
        std::fprintf(stderr, "Failed: %s\n", label);
        std::exit(1);
    }
}

// Even without the private fixtures, pin every transition and reject its replay.
constexpr bool transitions()
{
    for (int current=0; current<4; ++current)
    for (int next=0; next<4; ++next)
    for (int kind=0; kind<4; ++kind)
    {
        Panels p{Skin::missing,Skin::broken,Skin(current),Skin::bent};
        const auto before = p;
        Contact c{};
        c.key = Key::pos_front;
        c.surface = Surface(kind);
        c.observed = p[2];
        const bool state = change(p,c,Skin(next));
        const bool expected = (c.surface==Surface::glass && current==0 && next==1)
            || (c.surface==Surface::plate && ((current<2 && next==2) || (current<3 && next==3)));
        if (state!=expected || p[2]!=(expected ? Skin(next) : before[2])
            || p[0]!=before[0] || p[1]!=before[1] || p[3]!=before[3]
            || change(p,c,Skin(next))) return false;
    }
    return true;
}
static_assert(transitions());

void segment()
{
    constexpr Point points[] = {{-70,102,110},{70,102,110},{0,102,165},
                                {-70,98,175},{70,98,175},{0,98,210}};
    constexpr Group both[] = {{{-70,98,110},{70,102,210},{{0,1,2,Surface::plate},{3,4,5,Surface::glass}}}};
    constexpr Group steel[] = {{{-70,102,110},{70,102,165},{{0,1,2,Surface::plate}}}};
    const Mesh whole{points,both}, broken{points,steel};
    constexpr Point strip[] = {{-3,117,100},{3,117,100},{0,117,215}};
    constexpr Group bar[] = {{{-3,117,100},{3,117,215},{{0,1,2,Surface::hardware}}}};
    Kit kit{};
    kit.carrier[0] = {strip,bar};
    kit.doors[0] = {{65,102,125},{whole,broken,broken}};
    Panels state{};
    state[1] = Skin::missing;
    const Vec from{12,1000,120}, to{12,0,120};
    require(resolve(kit,state,false,-1,from,to).surface==Surface::none, "unconfirmed hit");
    for (int side : {0,1,2,-2})
        require(resolve(kit,state,true,side,from,to).surface==Surface::none, "invalid or opposite side");
    const double nan = std::numeric_limits<double>::quiet_NaN();
    require(resolve(kit,state,true,-1,from,{nan,0,120}).surface==Surface::none, "non-finite end");
    require(resolve(kit,state,true,-1,to,from).surface==Surface::none, "inside out");
    require(resolve(kit,state,true,-1,from,from).surface==Surface::none, "zero length");
    require(resolve(kit,state,true,-1,from,{12,103,120}).surface==Surface::none, "short segment");
    require(resolve(kit,state,true,-1,from,{12,110,120},End::placeholder180).surface==Surface::none,
            "cannot extend an unrelated point");
    const auto plate = resolve(kit,state,true,-1,from,to);
    require(plate.surface==Surface::plate && plate.key==Key::neg_front, "visible plate");
    require((plate.point-Vec{12,102,120}).square()<1.e-12 && plate.normal.y>.999, "impact and normal");
    require((plate.local-Vec{-53,0,-5}).square()<1.e-12, "hinge offset");
    auto blocker = resolve(kit,state,true,-1,{0,200,190},{0,0,190});
    require(blocker.surface==Surface::hardware && blocker.key==Key::none, "bar covers pane");
    require(!change(state,blocker,Skin::missing), "ignore hardware");
    const auto pane = resolve(kit,state,true,-1,{12,200,190},{12,0,190});
    require(pane.surface==Surface::glass && !change(state,pane,Skin::missing), "glass alone cannot shed door");
    require(change(state,pane,Skin::broken) && !change(state,pane,Skin::broken), "break only once");
    require(!change(state,plate,Skin::missing), "stale hit");
    require(resolve(kit,state,true,-1,{12,200,190},{12,0,190}).surface==Surface::none, "open window");
    state[0] = Skin::whole;
    constexpr Point edge[] = {{-40,145,100},{40,145,100},{0,145,210}};
    constexpr Group rim[] = {{{-40,145,100},{40,145,210},{{0,1,2,Surface::hardware}}}};
    kit.carrier[0] = {edge,rim};
    require(resolve(kit,state,true,-1,from,{12,145,120}).surface==Surface::none, "end at strip entry");
    require(resolve(kit,state,true,-1,from,{12,144,120}).surface==Surface::hardware, "just inside");
    constexpr Point trim[] = {{-40,101.99998f,100},{40,101.99998f,100},{0,101.99998f,210}};
    constexpr Group seam[] = {{{-40,101,100},{40,102,210},{{0,1,2,Surface::hardware}}}};
    kit.carrier[0] = {trim,seam};
    require(resolve(kit,state,true,-1,from,to).surface==Surface::hardware, "trim wins close tie");
    require(resolve(kit,state,true,-1,from,{12,102,120}).surface==Surface::plate, "never extend for trim");
    constexpr Group corrupt[] = {{{-70,98,110},{70,102,210},{{0,1,6,Surface::plate}}}};
    kit.doors[0].shape[0] = {points,corrupt};
    require(resolve(kit,state,true,-1,from,to).surface==Surface::none, "bad face invalidates earlier hit");
    kit.doors[0].shape[0] = whole;
    state[0] = static_cast<Skin>(-1);
    require(resolve(kit,state,true,-1,from,to).surface==Surface::none, "bad mesh index");
}

#ifdef COURT_CONTACTS
Contact cast(const Kit& kit, Panels panels, int side, double x, double z)
{
    auto toHull = [&](double y) { return kit.origin + kit.axes.world({x,-side*y,z}); };
    return resolve(kit,panels,true,side,toHull(300),toHull(0));
}

void fitted(const Kit& kit)
{
    Panels p{};
    for (int side : {-1,1})
    {
        const double y = -side*180.;
        const Vec from{0,y*50,120}, aim{0,y,120};
        require(resolve(kit,p,true,side,from,aim).surface==Surface::none, "respect the segment end");
        const auto touched = resolve(kit,p,true,side,from,aim,End::placeholder180);
        const bool trim = &kit==&edp_ltv_damaged && side==-1;
        require(touched.surface==(trim ? Surface::hardware : Surface::plate) &&
                touched.normal.y*side<-.9, "reach the drawn skin");
        require(std::abs(touched.point.x)<.001 && std::abs(touched.point.z-120)<.001, "preserve line");
        for (int rear : {0,1})
        {
            const int k = (side==1 ? 2 : 0)+rear;
            const double x = rear ? -158. : 0.;
            const auto pane = cast(kit,p,side,x,194);
            require(pane.key==static_cast<Key>(k) && change(p,pane,Skin::broken), "pane key");
            require(cast(kit,p,side,x,194).key==Key::none, "no repeated glass");
            require(change(p,cast(kit,p,side,x,140),Skin::bent), "confirmed plate");
            const auto torn = cast(kit,p,side,x,140);
            require(change(p,torn,Skin::missing) && !change(p,torn,Skin::missing), "one release");
            require(cast(kit,p,side,x,140).key==Key::none, "panel stays absent");
        }
    }
}

void compare(const char* filename)
{
    const Kit* kits[] = {&adc_ltv_intact, &adc_ltv_damaged, &edp_ltv_intact, &edp_ltv_damaged};
    std::ifstream file(filename);
    std::string stamp;
    require(file.is_open() && (file>>stamp) && stamp==sourceDigest, "matching reference file");
    int samples = 0;
    require(bool(file>>samples) && samples>0 && samples<=100000, "reference sample count");
    int contacts = 0, count = 0;
    const int states = int(Skin::missing)+1;
    for (int unit=0; unit<4; ++unit)
    for (int bank : {-1,1})
    for (int first=0; first<states; ++first)
    for (int second=0; second<states; ++second)
    for (int i=0; i<samples; ++i)
    {
        int model, side, front, rear, key;
        std::string kind;
        Vec a, b, p;
        require(bool(file>>model>>side>>front>>rear>>a.x>>a.y>>a.z>>b.x>>b.y>>b.z
                     >>kind>>key>>p.x>>p.y>>p.z), "reference row");
        require(model==unit && side==bank && front==first && rear==second, "coverage");
        ++count;
        require(a.finite() && b.finite() && p.finite() && key>=0 && key<=4, "valid reference");
        const Panels panels{Skin(front),Skin(rear),Skin(front),Skin(rear)};
        const auto c = resolve(*kits[model],panels,true,side,a,b);
        require(int(c.key)==key, "same visible door or no door");
        // The uncut assembly can return a seat beyond an open doorway. We stop at the inner edge.
        if (c.surface==Surface::none)
        {
            require(kind=="none" || kind=="hardware", "unmatched panel");
            continue;
        }
        const char* label = c.surface==Surface::glass ? "glass" : c.surface==Surface::plate ? "plate" : "hardware";
        require(kind==label && (p-c.point).square()<.05*.05, "same first surface within half a millimetre");
        contacts += key!=4;
    }
    require(contacts>count/5 && !(file>>stamp), "full fixture");
    std::printf("%d panel contacts checked against Blender\n", contacts);
}
#endif
}

int main(int argc, char** argv)
{
    segment();
#ifdef COURT_CONTACTS
    using namespace CourtDoor;
    using namespace CourtDoor::Side;
    require(argc==2, "pass contacts.txt");
    compare(argv[1]);
    for (const auto* kit : {&adc_ltv_intact,&adc_ltv_damaged,&edp_ltv_intact,&edp_ltv_damaged})
        fitted(*kit);
    require(cast(adc_ltv_intact,{},-1,-29,140).surface==Surface::hardware, "front fitting");
    require(cast(adc_ltv_intact,{},-1,-158,146).surface==Surface::plate, "ADC rear plate");
    require(cast(edp_ltv_intact,{},-1,-158,146).surface==Surface::hardware, "EDP rear cage");
#else
    (void)argc;
    (void)argv;
#endif
    std::puts("Door contact checks passed");
}
