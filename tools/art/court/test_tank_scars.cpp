#include "tank_scars.h"

#include <cstdio>
#include <cstdlib>

#ifdef COURT_PRIVATE_MBT
#include "patina_map.h"
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iterator>
#include <string>
#endif

namespace
{
using namespace CourtDoor;
using namespace CourtDoor::Steel;
using namespace CourtDoor::Steel::Scars;

void check(bool ok, const char* reason)
{
    if (ok) return;
    std::fprintf(stderr,"Failed %s\n",reason);
    std::exit(1);
}

void exercise()
{
    constexpr Run faces[] = {{1,7},{2,1},{3,5},{4,0}};
    Bank table{};
    for (auto& row : table.runs)
        for (auto& part : row) part = faces;
    table.pose[1][0] = {{3,4,5},Frame{}.turn({0,0,std::numbers::pi*.5})};
    table.pose[4][2].hinge = {2,3,-30};
    Mesh mesh;
    std::uint32_t raw[] = {3,3,0,0,0,0x3f800000,0,0,0,0x3f800000,0,0,1,2};
    check(mesh.load({reinterpret_cast<const std::uint8_t*>(raw),sizeof(raw)}),"load test mesh");
    const Pose mount{{500,400,310},Frame{}.turn({0,0,.8})};
    const Pose tube = pitched(mount,100.,40.,17.);
    const Tank tank{mesh,{{500,400,120},{}},mesh,mount,mesh,tube};
    History h;
    const auto record = [&](unsigned id, unsigned tri=0, Verdict v=Verdict::penetration){
        return h.record(42,id,tank,Part::hull,{{510,400,120},{0,0,1},tri},{1,0,-1},v,6.);
    };
    check(!record(1) && !h.advance(State::damaged),"no owner");
    h.reset(42,table);
    check(!record(1,0,Verdict::unknown) && !record(1) && !record(2,3) && !record(3,4),"unverified contact");
    check(record(4,0,Verdict::bounce) && !record(4) && record(5,1) && record(6,2),"order");
    check(h.pack(Piece::lower)[3]==-6 && h.pack(Piece::upper)==Payload{},"separate channels");
    const Vec p{320,0,40};
    const Face gun{tube.hinge+tube.axes.world(p),tube.axes.z,0};
    check(h.record(42,7,tank,Part::barrel,gun,tube.axes.z*-1.,Verdict::penetration,4.),"gun contact");
    auto top = h.pack(Piece::upper);
    check(top[0]==320 && top[2]==40 && top[7]>6,"undo elevation and slew");
    check(h.advance(State::damaged) && !h.advance(State::intact),"no implicit repair");
    auto body = h.pack(Piece::lower);
    check(body[0]==3 && body[1]==14 && body[2]==5 && body[3]==-6 && body[11]==0,"lean and plate loss");
    check(std::abs(body[7]-std::numbers::pi*.5)<1.e-5,"scrape direction");
    check(h.advance(State::disabled) && !record(8) && h.advance(State::separated),"terminal poses");
    check(h.pack(Piece::upper)[0]==322 && h.pack(Piece::upper)[2]==10,"moved gun");
    check(h.pack(Piece::lower)[11]==0 && !h.advance(State::burnt),"no resurrected plates");
    h.reset(41,table);
    check(!record(9) && h.pack(Piece::upper)==Payload{} && h.pack(Piece::lower)==Payload{},"pooled owner");
    h.reset(42,table);
    check(!h.record(42,1,tank,Part::none,gun,{0,0,-1},Verdict::penetration,6.),"invalid part");
    check(!h.record(42,2,tank,Part::barrel,gun,tube.axes.z,Verdict::bounce,4.),"backwards shot");
    check(!h.record(42,3,tank,Part::barrel,gun,tube.axes.z*-1.,Verdict::bounce,.24),"undersize");
    check(!h.record(42,4,tank,Part::barrel,gun,tube.axes.z*-1.,Verdict::bounce,14.01),"oversize");
    check(!h.advance(State(9)) && h.advance(State::damaged) && record(5),"accept hit on damaged plate");
    check(!h.advance(State::burnt) && h.advance(State::disabled),"use matching disabled mesh");
    h.reset(42,table);
    check(record(1) && record(2,1,Verdict::bounce) && record(3) && record(4) && record(5),"full plate");
    check(!record(6,0,Verdict::bounce) && h.pack(Piece::lower)[11]==6,"preserve penetrations");
}

#ifdef COURT_PRIVATE_MBT
Mesh load(const std::filesystem::path& file)
{
    std::ifstream in(file,std::ios::binary);
    std::vector<std::uint8_t> bytes{std::istreambuf_iterator<char>(in),{}};
    Mesh mesh;
    check(mesh.load(bytes),"mesh file");
    return mesh;
}

void probe(const std::string& unit, const Bank& bank, const std::filesystem::path& mesh,
           const std::filesystem::path& wreck, std::ostream& fixture)
{
    const Mesh hull = load(mesh/(unit+"Hull.raw")), turret = load(mesh/(unit+"Turret.raw"));
    const Mesh barrel = load(mesh/(unit+"Gun.raw"));
    const Pose mount{{35,0,187},{}};
    const Tank tank{hull,{},turret,mount,barrel,mount};
    const std::string names[5][3] = {{"Hull","Turret","Gun"},{"Hull_Damaged","Turret_Damaged","Gun_Damaged"},
        {"burnt","seated","seated"},{"disabled","disabled_seated","disabled_seated"},
        {"turret_off","detached","detached"}};
    unsigned checked = 0, lost = 0;
    double worst = 0.;
    for (unsigned j=0; j<3; ++j)
    {
        std::array<Mesh,5> targets;
        for (unsigned i=0; i<5; ++i)
            targets[i] = load((i<2 ? mesh : wreck)/(unit+names[i][j]+".raw"));
        const Part part = Part(j+1);
        const Piece piece = j ? Piece::upper : Piece::lower;
        double best = 1.e20, front = 1.e20;
        Face chosen{}, mantlet{};
        for (int x=-370; x<605; x+=6)
            for (int y=-174; y<=174; y+=6)
            {
                Face face;
                if (tank.trace(face,{x+.27,y+.13,600},{x+.27,y+.13,0})!=part) continue;
                History h;
                h.reset(1,bank);
                if (!h.record(1,1,tank,part,face,{0,0,-1},Verdict::penetration,9.)) continue;
                bool survived = true;
                for (unsigned i=0; i<5; ++i)
                {
                    History copy = h;
                    check(copy.advance(State(i)),"target state");
                    const auto data = copy.pack(piece);
                    if (!data[3]) { ++lost; survived = false; continue; }
                    const Vec p{data[0],data[1],data[2]}, n{data[4],data[5],data[6]};
                    Vec normal;
                    double limit = .04;
                    check(targets[i].intersect({},p+n*.02,n*-1.,limit,normal),"missing transferred face");
                    worst = std::max(worst,std::abs(limit-.02));
                    ++checked;
                }
                const Vec aim = j==0 ? Vec{-292,52,155} : j==1 ? Vec{-23,53,266} : Vec{440,0,234};
                const double score = (face.point-aim).square();
                if (!survived || face.normal.z<=.9) continue;
                if (score<best) { best = score; chosen = face; }
                const double centre = (face.point-Vec{166,4,251}).square();
                if (centre<front) { front = centre; mantlet = face; }
            }
        check(best<1.e20,"surviving near-horizontal plate");
        const auto emit = [&](Face target, Verdict verdict) {
            History h;
            h.reset(1,bank);
            check(h.record(1,1,tank,part,target,{.7,0,-1},verdict,j==2 ? 4. : 10.),"chosen contact");
            for (unsigned i=0; i<5; ++i)
            {
                History copy = h;
                check(copy.advance(State(i)),"pose");
                fixture<<unit<<' '<<j<<' '<<i;
                for (float value : copy.pack(piece)) fixture<<' '<<value;
                fixture<<'\n';
            }
        };
        for (Verdict verdict : {Verdict::penetration,Verdict::bounce}) emit(chosen,verdict);
        if (j==1)
        {
            check(front<100.,"mantlet");
            for (Verdict verdict : {Verdict::penetration,Verdict::bounce}) emit(mantlet,verdict);
        }
    }
    std::printf("%s %u retained / %u dropped, maximum plane error %.6f cm\n",unit.c_str(),checked,lost,worst);
    check(checked>1000 && lost>100 && worst<.01,"transfer accuracy");
}
#endif
}

int main(int argc, char** argv)
{
    exercise();
#ifdef COURT_PRIVATE_MBT
    check(argc==4 && !std::filesystem::exists(argv[3]),"expected mesh directory, wreck directory and new trace");
    std::ofstream out(argv[3]);
    out<<std::setprecision(9);
    probe("adc_mbt_",adc,argv[1],argv[2],out);
    probe("edp_mbt_",edp,argv[1],argv[2],out);
    out.close();
    check(bool(out),"trace output");
#else
    (void)argc;
    (void)argv;
#endif
}
