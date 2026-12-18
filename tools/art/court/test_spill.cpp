#ifdef NDEBUG
#undef NDEBUG
#endif
#include "spill.h"

#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <initializer_list>
#include <iostream>
#include <limits>
#include <string_view>

using CourtSpill::Draw;
using CourtSpill::Site;
using CourtSpill::Stamp;
using CourtSpill::fit;
using CourtSpill::pose;

constexpr double missing = std::numeric_limits<double>::quiet_NaN();

struct Measure
{
    int pixels{}, early{};
    double centre{};
};

Measure inspect(const Stamp& stamp)
{
    Measure m;
    for (int j=0; j<128; ++j)
    for (int i=0; i<128; ++i)
    {
        const int k = 4*(j*128+i);
        const auto& a = stamp.rgba;
        assert(a[k+1]<=a[k] && a[k+2]<=a[k]);
        if (i<3 || j<3 || i>109 || j>109) assert(!a[k]);
        if (a[k]<110) continue;
        ++m.pixels;
        if (a[k+1]*3<=a[k]) ++m.early;
        m.centre += (i-56)*6.25;
    }
    assert(m.pixels>0 && m.early>0 && m.early<m.pixels);
    m.centre /= m.pixels;
    return m;
}

void check()
{
    static_assert(Stamp::stride==128 && Stamp::side==113 && Stamp::capacity==64);
    const auto level = [](double, double) { return -910.; };
    const Site site{0.,0.,1.,391};
    Stamp s, fresh;
    for (int slot : {0,7,8,63})
    {
        assert(fit(s,slot,site,level));
        assert(s.slot==slot && s.x==0. && s.y==0. && s.z==-910. && s.range==0.);
        const auto m = inspect(s);
        assert(std::abs(m.centre)<25. && m.pixels>450 && m.pixels<1300);
        if (slot==0) fresh = s;
        assert(s.rgba==fresh.rgba && s.phase==fresh.phase);
    }
    assert(fit(s,1,{0.,0.,1.,33},level));
    int changed = 0;
    for (int i=0; i<128*128; ++i)
        changed += (s.rgba[i*4]>109)!=(fresh.rgba[i*4]>109);
    assert(changed>90);
    assert(fit(s,2,{0.,0.,.32,391},level));
    assert(inspect(s).pixels<inspect(fresh).pixels*.8);
    for (double sign : {-1.,1.})
    {
        int queries = 0;
        const auto road = [&](double x, double y) {
            ++queries;
            assert(std::fmod(x,25.)==0. && std::fmod(y,25.)==0.);
            return -x*.04*sign;
        };
        assert(fit(s,62,site,road) && queries==841);
        assert(inspect(s).centre*sign>75.);
        assert(s.range==28.);
        for (int j=0; j<29; ++j)
        for (int i=0; i<29; ++i)
        {
            const double z = s.z+s.range*(s.rgba[(j*4*128+i*4)*4+3]/255.-.5);
            assert(std::abs(z-road((i-14)*25.,(j-14)*25.))<=s.range/510.+1.e-7);
        }
    }
    // A missing column between the leak and lower ground may never be crossed.
    assert(fit(s,2,site,[](double x, double) { return x==75. ? missing : -x*.04; }));
    for (int j=0; j<128; ++j)
    for (int i=64; i<128; ++i) assert(!s.rgba[4*(j*128+i)]);
    for (double sign : {-1.,1.})
    for (bool alongX : {false,true})
    {
        // Cut a void from the border toward a downhill edge and make
        // sure flow cannot wrap around or paint on the excluded quad.
        assert(fit(s,0,site,[&](double x,double y) {
            const double d = sign*(alongX ? x : y);
            return d>=125. ? missing : -.08*d;
        }));
        for (int j=0; j<113; ++j)
        for (int i=0; i<113; ++i)
            if (sign*((alongX ? i : j)-56)>=16.) assert(!s.rgba[4*(j*128+i)]);
    }
    assert(fit(s,0,{-12.5,12.5,.05,0},level));
    assert(s.x==-25. && s.y==25.);
    assert(fit(s,0,site,[](double x, double) { return x>0. ? 200. : 0.; }));
    assert(!fit(s,0,site,[](double x, double) { return x>0. ? 200.1 : 0.; }));
    assert(!fit(s,0,site,[](double, double) { return missing; }));
    assert(!fit(s,0,site,[](double x, double) { return x==0. ? missing : 0.; }));
    for (int slot : {-1,64}) assert(!fit(s,slot,site,level));
    for (double bad : {0.,.04999,1.01,missing}) assert(!fit(s,0,{0.,0.,bad,0},level));
    for (double bad : {1.e8,-1.e8,missing})
    {
        assert(!fit(s,0,{bad,0.,1.,0},level));
        assert(!fit(s,0,{0.,bad,1.,0},level));
    }
    assert(s.slot==-1 && s.rgba==Stamp{}.rgba);
    Draw d;
    assert(!pose(d,s,1.,1.,1.,0.,0.));
    assert(pose(d,fresh,20.,.67,.1,4.,3.));
    assert(d.data[2]==6.25f && d.data[3]==.67f && d.data[4]==.1f);
    assert(std::abs(std::hypot(d.data[6],d.data[7])-.58)<1.e-5);
    assert(d.fireZ==fresh.z+74. && d.height==160.);
    const auto before = d.data;
    assert(pose(d,fresh,300.,0.,1.,0.,0.) && d.data[3]==0.f && d.data[4]==1.f);
    assert(pose(d,fresh,20.,.67,.1,4.,3.) && d.data==before);
    for (double bad : {-1.,1.1,missing})
    {
        assert(!pose(d,fresh,0.,bad,0.,0.,0.));
        assert(!pose(d,fresh,0.,0.,bad,0.,0.));
    }
    assert(!pose(d,fresh,-1.,1.,0.,0.,0.));
    assert(!pose(d,fresh,missing,1.,0.,0.,0.));
    assert(!pose(d,fresh,1.,1.,0.,missing,0.));
    assert(!pose(d,fresh,1.,1.,0.,0.,missing));
    assert(d.data==Draw{}.data);
}

// Private GPU fixture. Read one sampled grade at a time and emit the
// exact tile and instance data consumed by the two material batches.
int main(int argc, char** argv)
{
    check();
    if (argc==1) return 0;
    if (argc!=2 || std::string_view(argv[1])!="--fixture") return 1;
    int slot;
    std::uint32_t seed;
    std::array<double,29*29> heights{};
    if (!(std::cin>>slot>>seed)) return 1;
    for (double& h : heights) if (!(std::cin>>h)) return 1;
    Stamp s;
    if (!fit(s,slot,{0.,0.,1.,seed},[&](double x,double y) {
        return heights[(14+int(y/25.))*29+14+int(x/25.)];
    })) return 1;
    std::cout<<s.z<<' '<<s.range<<' '<<s.phase<<'\n';
    for (auto v : s.rgba) std::cout<<int(v)<<' ';
    std::cout<<'\n';
    double age, heat, scorch, wx, wy;
    while (std::cin>>age>>heat>>scorch>>wx>>wy)
    {
        Draw d;
        if (!pose(d,s,age,heat,scorch,wx,wy)) return 1;
        for (auto v : d.data) std::cout<<v<<' ';
        std::cout<<'\n';
    }
    return 0;
}
