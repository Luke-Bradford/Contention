// Wreck13 contact study. Sample the same two triangles as bough_field.Surface.
#include "keel_flight.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <locale>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace
{
using namespace CourtDoor;
using Path = std::filesystem::path;

Vec read(std::istream& f)
{
    Vec v;
    if (!(f >> v.x >> v.y >> v.z) || !v.finite()) throw std::runtime_error("Invalid vector");
    return v;
}

void write(std::ostream& f, Vec v)
{
    f << ' ' << v.x << ' ' << v.y << ' ' << v.z;
}

struct Strip
{
    std::vector<double> xs, ys, edge, h;
    double roof[32][32]{};
    bool above(Vec p) const
    {
        // Conservative top of every quad overlapping a 2 m square.
        const double x = 16+p.x/200, y = 16+p.y/200;
        return x>=0 && x<32 && y>=0 && y<32 && p.z>roof[int(y)][int(x)]+.15;
    }
    explicit Strip(const Path& file)
    {
        std::ifstream f(file);
        int w, n;
        if (!(f >> w >> n) || w!=369 || n!=281) throw std::runtime_error("Check strip dimensions");
        auto row = [&](int count, std::vector<double>& out)
        {
            out.resize(count);
            for (double& v : out)
                if (!(f >> v) || !std::isfinite(v) || std::abs(v)>1.e7) throw std::runtime_error("Invalid strip");
        };
        row(w,xs);
        row(n,ys);
        for (const auto* axis : {&xs,&ys})
            for (std::size_t k=1; k<axis->size(); ++k)
                if ((*axis)[k]<=(*axis)[k-1]) throw std::runtime_error("Unordered strip axis");
        row(w,edge);
        row(w*n,h);
        for (int i=0; i<w-1; ++i)
            for (int j=0; j<n-1; ++j)
            {
                const int k = j*w+i;
                const double z = std::max({h[k],h[k+1],h[k+w],h[k+w+1]});
                const int x0 = int(std::floor(16+xs[i]/200)), x1 = int(std::floor(16+xs[i+1]/200));
                const int y0 = int(std::floor(16+(ys[j]+std::min(edge[i],edge[i+1]))/200));
                const int y1 = int(std::floor(16+(ys[j+1]+std::max(edge[i],edge[i+1]))/200));
                for (int b=std::max(0,y0); b<=std::min(31,y1); ++b)
                    for (int a=std::max(0,x0); a<=std::min(31,x1); ++a)
                        roof[b][a] = std::max(roof[b][a],z);
            }
    }

    Ground operator()(double x, double y) const
    {
        if (!(x>=xs.front() && x<xs.back())) return {};
        const auto i = std::upper_bound(xs.begin(),xs.end(),x)-xs.begin()-1;
        const double dx = xs[i+1]-xs[i], u = (x-xs[i])/dx;
        y -= std::lerp(edge[i],edge[i+1],u);
        if (!(y>=ys.front() && y<ys.back())) return {};
        const auto j = std::upper_bound(ys.begin(),ys.end(),y)-ys.begin()-1;
        const double dy = ys[j+1]-ys[j], v = (y-ys[j])/dy;
        const auto k = j*xs.size()+i;
        const double a=h[k], b=h[k+1], c=h[k+xs.size()], d=h[k+xs.size()+1];
        const bool lower = u+v<=1;
        const double z = lower ? a+u*(b-a)+v*(c-a) : d+(1-u)*(c-d)+(1-v)*(b-d);
        const double sy = (lower ? c-a : d-b)/dy;
        const double sx = ((lower ? b-a : d-c)-sy*(edge[i+1]-edge[i]))/dx;
        const Vec normal{-sx,-sy,1};
        return {z,normal*(1/std::sqrt(normal.square()))};
    }
};
}

int main(int argc, char** argv)
{
    if (argc!=3 && argc!=9) return 1;
    const Path root(argv[1]), dest(argv[2]);
    const Strip field(root/"earth.txt");
    std::ifstream source(root/"ring.txt");
    Turret body;
    if (!(source >> body.count) || body.count<4 || body.count>body.capacity) return 1;
    const Vec hull = read(source), top = read(source);
    body.centre = read(source);
    body.inverse = read(source);
    for (int i=0; i<body.count; ++i) body.points[i] = read(source);
    const double rad = std::acos(-1.)/180.;
    const Pose start{Frame{}.turn({0,0,74*rad}).world(hull),Frame{}.turn({0,0,94*rad})};
    auto number = [](const std::string& value)
    {
        std::istringstream input(value);
        input.imbue(std::locale::classic());
        double n{};
        if (!(input >> std::noskipws >> n) || !input.eof() || !std::isfinite(n))
            throw std::runtime_error("Invalid launch");
        return n;
    };
    auto arg = [&](int n) { return Vec{number(argv[n]),number(argv[n+1]),number(argv[n+2])}; };
    const Vec velocity = argc==9 ? arg(3) : Vec{-390,-112,1025};
    const Vec spin = argc==9 ? arg(6) : Vec{-.75,-.85,2.05};
    TurretFlight flight;
    if (std::filesystem::exists(dest) || !flight.release(body,start,velocity,spin)) return 1;
    // This strip belongs only to the study. In battle the caller supplies terrain.
    auto covered = [&](Vec p) { return field(p.x,p.y).normal.z>0; };
    if (!covered(start.hinge) || !covered(start.hinge+start.axes.world(body.centre))) return 1;
    std::ofstream out(dest);
    out << std::setprecision(16);
    for (int i=0; i<=1200; ++i)
    {
        RoadHit hit;
        if (i && flight.tick(field,&hit)==TurretFlight::State::inactive) return 1;
        const auto p = flight.pose();
        out << i;
        write(out,p.hinge-p.axes.world(top));
        write(out,p.axes.x);
        write(out,p.axes.y);
        write(out,p.axes.z);
        out << ' ' << hit.impulse;
        write(out,hit.point);
        write(out,hit.incoming);
        out << '\n';
        if (hit.impulse>55) std::cout << i << " load " << hit.impulse << " xy " << hit.point.x << ' ' << hit.point.y << '\n';
    }
    out.close();
    if (!out) return 1;
    using Clock = std::chrono::steady_clock;
    const auto begin = Clock::now();
    int last = 0;
    for (int repeat=0; repeat<8; ++repeat)
    {
        TurretFlight test;
        if (!test.release(body,start,velocity,spin)) return 1;
        int ticks=0;
        while (test.state()==TurretFlight::State::moving && ticks<1200)
        {
            test.tick(field);
            ++ticks;
        }
        if (test.state()!=TurretFlight::State::resting) return 2;
        last=ticks;
    }
    std::cout << "Settled tick " << last << ", 8 flights ms "
              << std::chrono::duration<double,std::milli>(Clock::now()-begin).count() << '\n';
}
