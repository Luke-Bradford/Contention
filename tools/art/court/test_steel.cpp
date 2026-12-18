// Stand-alone C++20. Optional arguments are the private mesh directory
// and an empty path for the UE readback fixture.
#include "door_flight.h"
#include "steel_strike.h"
#include "steel_surface.h"

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <initializer_list>
#include <iterator>
#include <limits>
#include <numbers>
#include <string>
#include <vector>

namespace
{
using namespace CourtDoor;
using namespace CourtDoor::Steel;
constexpr Look bounce{40.,.3,{1.,.63,.216}}, penetration{100.,.25,{1.,.871,.527}};
constexpr auto clear = [](Vec,Vec) { return true; };

void check(bool result, const char* why)
{
    if (result) return;
    std::fprintf(stderr,"Failed %s\n",why);
    std::exit(1);
}

void geometry()
{
    // 16 planes in reverse depth order, same ray through both branches.
    std::vector<std::uint8_t> raw;
    const auto add = [&](auto x)
    {
        const auto old = raw.size();
        raw.resize(old+sizeof(x));
        std::memcpy(raw.data()+old,&x,sizeof(x));
    };
    add(48u);
    add(48u);
    for (int i=0; i<16; ++i)
        for (Vec point : {Vec{-20.,0.,-20.},Vec{0.,0.,20.},Vec{20.,0.,-20.}})
        {
            add(float(point.x));
            add(float(i+85));
            add(float(point.z));
        }
    for (unsigned i=0; i<48; ++i) add(i);
    Mesh mesh;
    check(mesh.load(raw),"load synthetic geometry");
    const Frame axes = Frame{}.turn({0,0,1.43});
    const Vec base{5000,1200,0};
    const Tank tank{mesh,{base,axes},mesh,{base+Vec{0,0,120},axes},mesh,{base+Vec{0,0,320},axes}};
    Face hit;
    const auto at = [&](double y) { return base+axes.y*y; };
    check(tank.trace(hit,at(600),at(180))==Part::none,"actual segment stops short");
    check(tank.trace(hit,at(600),at(180),EndPoint::placeholder180)==Part::hull
          && hit.triangle==15 && (hit.point-at(100)).square()<1.e-9 && hit.normal.dot(axes.y)>.9999,"nearest hull triangle");
    check(tank.trace(hit,at(600),at(175),EndPoint::placeholder180)==Part::none,"wrong aim offset");
    check(tank.trace(hit,at(600),at(600))==Part::none,"zero ray");
    check(tank.trace(hit,at(600)+Vec{0,0,120},at(5)+Vec{0,0,120})==Part::turret,"turret transform");
    const Tank overlap{mesh,{base,axes},mesh,{at(32),axes},mesh,{base+Vec{0,0,320},axes}};
    check(overlap.trace(hit,at(600),at(0))==Part::turret && (hit.point-at(132)).square()<1.e-9,
          "turret conceals hull");
    check(overlap.trace(hit,at(-600),at(500))==Part::hull && hit.triangle==0 && hit.normal.dot(axes.y)<-.9999,
          "nearer hull wins in reverse");
    const Pose mount{at(70),axes};
    const Pose tube = pitched(mount,15.,18.,20.);
    const Tank raised{mesh,{base,axes},mesh,{base,axes},mesh,tube};
    const Vec trunnion{15.,0,18.};
    check((tube.hinge+tube.axes.world(trunnion)-mount.hinge-mount.axes.world(trunnion)).square()<1.e-9 &&
          tube.axes.x.z>.34,"barrel pivot and elevation after slewing");
    const Vec muzzle = tube.hinge+tube.axes.world({0,100,0});
    check(raised.trace(hit,muzzle+tube.axes.y*500.,muzzle-tube.axes.y*8.)==Part::barrel &&
          (hit.point-muzzle).square()<1.e-9,"barrel conceals turret");
    check(!pitched(mount,15.,18.,95.).axes.valid(),"bad pitch");
    raw.back() = 255;
    check(!mesh.load(raw) && !mesh.ready() && tank.trace(hit,at(600),at(0))==Part::none,"bad index clears mesh");
    raw.pop_back();
    check(!mesh.load(raw),"truncation");
}

void reactions()
{
    const Vec d{1,-.36,0};
    const Face face{{8,0,4},{0,1,0}};
    Burst strike;
    std::array<Draw,Burst::capacity> items{};
    check(strike.start(face,d,{},Verdict::bounce,bounce,42,true,clear) && strike.ricochet,"outward glancing hit");
    const Vec end = strike.endpoint-face.point;
    check(end.y>0 && end.x>0 && end.z>0 && end.square()>=4.e6 && end.square()<=36.e6,"tracer limits");
    check(strike.draw(items,-.001)==0 && strike.draw(items,0.)==1 &&
          (items[0].centre-face.point).square()==0. && strike.draw(items,bounce.life)==0,"contact and life");
    std::array<Draw,Burst::capacity> other{};
    const int count = strike.draw(items,.04);
    check(count==9,"core plus eight shaving streaks");
    check(strike.start(face,d,{},Verdict::bounce,bounce,42,false,clear) && !strike.ricochet
          && strike.draw(other,.04)==count,"chance gate");
    for (int i=0; i<count; ++i)
        check((items[i].centre-other[i].centre).square()==0 && items[i].data==other[i].data,
              "chance changes only the long tracer");
    check(strike.start(face,d,{},Verdict::bounce,bounce,43,true,clear) &&
          strike.draw(other,.04)==count && (other[1].centre-items[1].centre).square()>.1,"seed variation");
    check(strike.start(face,d,{},Verdict::penetration,penetration,42,true,clear) && !strike.ricochet
          && strike.draw(items,.03)==11,"no penetration tracer");
    check(strike.start(face,{0,-1,0},{},Verdict::bounce,bounce,42,true,clear)
          && !strike.ricochet,"head-on cone cannot escape");
    check(strike.start(face,d,{},Verdict::bounce,bounce,42,true,[](Vec,Vec) { return false; })
          && !strike.ricochet && strike.draw(items,.03)==1,"blocked trajectories");
    check(!strike.start(face,d,{},Verdict::unknown,bounce,42,true,clear)
          && !strike.ricochet && !strike.draw(items,0.),"missing verdict clears recycled burst");
    check(!strike.start(face,d*(-1.),{},Verdict::bounce,bounce,42,true,clear),"backwards normal");
    check(!strike.start(face,{}, {},Verdict::bounce,bounce,42,true,clear),"invalid line");
    check(!strike.start(face,d,{},Verdict::bounce,{40.,std::numeric_limits<double>::quiet_NaN(),{}},42,true,clear),
          "bad look");
    int traces = 0;
    constexpr double rad = std::numbers::pi/180.;
    for (int i=-89; i<=89; ++i)
        for (int j=-80; j<=80; j+=5)
        {
            const Vec travel{std::sin(i*rad),-std::cos(i*rad),0};
            const Vec normal{0,std::cos(j*rad),std::sin(j*rad)};
            const Vec out = glance(travel,normal);
            if (out.square()==0.) continue;
            const double deflection = std::acos(travel.dot(out))/rad;
            check(normal.dot(out)>.05 && out.z>=std::sin(5.*rad)-1.e-9 && out.z<=.50001 &&
                  deflection>=19.999 && deflection<=60.001 && std::abs(out.square()-1.)<1.e-8,
                  "outward cone");
            ++traces;
        }
    check(traces>100,"reachable glances");
    std::printf("Directional checks %d eligible of 5907\n",traces);
}

Mesh load(const std::filesystem::path& path)
{
    std::ifstream f(path,std::ios::binary);
    check(bool(f),"open mesh");
    std::vector<std::uint8_t> bytes(std::istreambuf_iterator<char>(f),{});
    Mesh mesh;
    check(mesh.load(bytes),"read mesh");
    return mesh;
}

void write(std::ostream& f, Vec v) { f << ' ' << v.x << ' ' << v.y << ' ' << v.z; }

void sample(std::ostream& f, const Tank& tank, int id, int rayId, Vec start, Vec stop, EndPoint type)
{
    Face hit;
    const Part part = tank.trace(hit,start,stop,type);
    check(part!=Part::none && hit.normal.dot(start-hit.point)>0.,"face for UE");
    for (int pen=0; pen<2; ++pen)
    {
        Burst burst;
        const auto free = [&](Vec a, Vec b)
        {
            Face block;
            return b.z>=0. && tank.trace(block,a,b)==Part::none;
        };
        check(burst.start(hit,stop-start,{},pen ? Verdict::penetration : Verdict::bounce,
                          pen ? penetration : bounce,unsigned(700+id*4+rayId),true,free),"private hit");
        f << id << ' ' << rayId << ' ' << pen << ' ' << int(part) << ' ' << int(burst.ricochet);
        write(f,start);
        write(f,stop);
        write(f,hit.point);
        write(f,hit.normal);
        write(f,burst.endpoint);
        for (double age : {0.,.04,.11,.31})
        {
            std::array<Draw,Burst::capacity> draws{};
            const int count = burst.draw(draws,age);
            f << ' ' << count;
            for (int i=0; i<count; ++i)
            {
                const auto& item = draws[i];
                check(item.axes.valid(),"orient streak");
                write(f,item.centre);
                write(f,item.scale);
                write(f,item.axes.x);
                write(f,item.axes.y);
                write(f,item.axes.z);
                for (auto x : item.data) f << ' ' << x;
            }
        }
        f << '\n';
        std::printf("%d ray%d %s part%d (%.1f %.1f %.1f) normal (%.2f %.2f %.2f) tracer%d\n",
                    id,rayId,pen ? "penetrate" : "bounce",int(part),hit.point.x,hit.point.y,hit.point.z,
                    hit.normal.x,hit.normal.y,hit.normal.z,int(burst.ricochet));
    }
}

void checkBore(const Tank& tank, int index, int pitch, std::ostream& results)
{
    // Sample the top at a fixed station of the drawn barrel. Compare the
    // centred screen ray at the normal game angles against the same mesh.
    for (int h : {40,150})
    {
        const double angle = (h==40 ? 42.17779 : 52.78174)*std::numbers::pi/180.;
        const Vec back{0,std::cos(angle),std::sin(angle)};
        Face best;
        double largest = -1.;
        for (int y=-400; y<=400; y+=2)
        {
            const Vec point{482.,double(y),220.};
            Face face;
            if (tank.trace(face,point+back*650.,point-back*650.)!=Part::barrel) continue;
            const double score = face.normal.dot(back);
            if (score<=largest) continue;
            largest = score;
            best = face;
        }
        check(largest>.5,"visible barrel");
        results << index << ' ' << pitch << ' ' << h;
        write(results,best.point);
        results << '\n';
    }
}

void study(const std::filesystem::path& folder, std::ostream& f, std::ostream& elevations)
{
    constexpr double rad = std::numbers::pi/180.;
    int attempts = 0, hits = 0, wouldTrace = 0, cleared = 0, tooShort = 0, deep = 0;
    double largest = 0., total = 0.;
    std::ifstream pivots(folder/"trunnions.txt");
    for (int i=0; i<4; ++i)
    {
        const std::string stem = i<2 ? "adc_mbt_" : "edp_mbt_";
        const std::string suffix = i%2 ? "_Damaged.raw" : ".raw";
        const Mesh hull = load(folder/(stem+"Hull"+suffix)), gun = load(folder/(stem+"Turret"+suffix));
        const Mesh tube = load(folder/(stem+"Gun"+suffix));
        const Pose mount{{35,0,187},{}};
        Tank tank{hull,{},gun,mount,tube,mount};
        std::string name;
        double pivotX{}, pivotZ{};
        pivots >> name >> pivotX >> pivotZ;
        check(bool(pivots) && name+".raw"==stem+"Turret"+suffix,"pivot order");
        for (int angle : {-5,0,12})
        {
            tank.tube = pitched(mount,pivotX,pivotZ,angle);
            checkBore(tank,i,angle,elevations);
        }
        tank.tube = mount;
        const auto begin = std::chrono::steady_clock::now();
        int glancing = -1;
        double best = -1.;
        for (int elevation : {-5,0,5})
            for (int j=0; j<360; ++j)
            {
                const Vec toward{std::sin(j*rad),std::cos(j*rad),0};
                const Vec stop = toward*180.+Vec{0,0,120};
                const Vec start = stop+toward*5000.+Vec{0,0,5000.*std::tan(elevation*rad)};
                ++attempts;
                Face hit;
                if (tank.trace(hit,start,stop,EndPoint::placeholder180)==Part::none) continue;
                ++hits;
                const double shift = (hit.point-stop).dot(toward);
                if (shift<-.1) ++tooShort;
                if (shift>.1) ++deep;
                largest = std::max(largest,std::abs(shift));
                check(hit.normal.dot(start-hit.point)>0.,"outward normal");
                const auto free = [&](Vec a, Vec b)
                {
                    Face block;
                    return b.z>=0. && tank.trace(block,a,b)==Part::none;
                };
                Burst burst;
                check(burst.start(hit,stop-start,{},Verdict::bounce,bounce,unsigned(j),true,free),"annular strike");
                if (glance(unit(stop-start),hit.normal).square()>0.) ++wouldTrace;
                if (!burst.ricochet) continue;
                ++cleared;
                const Vec d = unit(burst.endpoint-hit.point);
                check(d.dot(hit.normal)>.05 && free(hit.point+d*.05,burst.endpoint),"clear outward tracer");
                if (elevation==0 && toward.y>.4 && hit.normal.y>.1)
                {
                    const double score = std::abs(d.x)+hit.normal.y;
                    if (score>best) { glancing = j; best = score; }
                }
            }
        total += std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-begin).count();
        check(glancing>=0,"visible glancing case");
        const Vec oblique{std::sin(glancing*rad),std::cos(glancing*rad),0};
        const Vec base{0,0,120};
        sample(f,tank,i,0,{0,5180,120},{0,180,120},EndPoint::placeholder180);
        sample(f,tank,i,1,base+oblique*5180.,base+oblique*180.,EndPoint::placeholder180);
        sample(f,tank,i,2,{35,5000,231},{35,0,231},EndPoint::exact);
        sample(f,tank,i,3,{5180,0,120},{180,0,120},EndPoint::placeholder180);
    }
    std::printf("attempts %d hits %d short %d deep %d largest %.2f cm, candidates %d clear %d, %.3f ms\n",
                attempts,hits,tooShort,deep,largest,wouldTrace,cleared,total);
}
}

int main(int argc, char** argv)
{
    geometry();
    reactions();
    if (argc==1) return 0;
    check(argc==4 && !std::filesystem::exists(argv[2]) && !std::filesystem::exists(argv[3]),"expected mesh directory and new output");
    std::ofstream f(argv[2]);
    f << std::setprecision(17);
    std::ofstream elevations(argv[3]);
    elevations << std::setprecision(17);
    study(argv[1],f,elevations);
    elevations.close();
    check(bool(elevations),"save barrel samples");
    f.close();
    check(bool(f),"save trace");
}
