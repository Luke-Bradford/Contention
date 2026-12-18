// Independent decoder and changing-ground fixture. No UE runtime needed.
#include "rim_stamp.h"

#include <cassert>
#include <cmath>
#include <initializer_list>
#include <limits>

using namespace CourtRim;

static void verify(bool big, int slot)
{
    const Site event{12.5, -12.5, Bed::soil, big ? Size::large : Size::small, 0x31415926u, .7};
    int count = 0;
    auto patch = [&](double x, double y) {
        assert(std::fmod(x,25.)==0. && std::fmod(y,25.)==0.);
        ++count;
        return 5283.+.001*(x-25.)*(y+25.);
    };
    Stamp out;
    assert(fit(out, slot, event, patch));
    assert(count==(big ? 841 : 225));
    assert(out.x==25. && out.y==-25. && out.z==5283. && out.scale==(big ? 1. : .5));
    const auto& p = out.data;
    assert(p[0]==slot && p[1]==(big ? 400 : 180) && p[2]==-12.5f && p[3]==12.5f);
    assert(std::abs(p[4]*p[4]+p[5]*p[5]-1.f)<1.e-6f);
    assert((p[6]==0 || p[6]==1) && p[7]==(big ? 245. : 61.25));
    assert(p[8]==.7f && p[9]>=.95f && p[9]<=1.05f);
    for (int y=0; y<32; ++y)
    for (int x=0; x<32; ++x)
    {
        const int q = out.tile[y*32+x];
        if (x>=29 || y>=29)
        {
            assert(q==0);
            continue;
        }
        // For f(x,y)=k*x*y the centre of the descending diagonal
        // is k*12.5^2 lower than the bilinear value.
        double z = 5283.+.625*(x-14)*(y-14)*out.scale*out.scale;
        if (!big && (x&1) && (y&1)) z -= .15625;
        const double gap = out.z+(q/255.-.5)*p[7]+.5+p[7]/510.-z;
        assert(gap>=.49999 && gap<=.50001+p[7]/255.);
    }
    Stamp repeat;
    assert(fit(repeat, slot, event, patch) && out.data==repeat.data && out.tile==repeat.tile);
    Site road = event;
    road.bed = Bed::asphalt;
    assert(fit(repeat, slot, road, patch));
    assert(repeat.data[6]==p[6]+2 && repeat.tile==out.tile);
    road.seed++;
    assert(fit(repeat, slot, road, patch) && repeat.data[4]!=p[4]);
    assert(fit(repeat, 1, event, [&](double x, double y) {
        return patch(x,y)-(x==175. && y==-25. ? 100. : 0.);
    }));
    assert(repeat.tile!=out.tile && repeat.data[0]==1);
    for (int i=1; i<10; ++i) if (i!=7) assert(repeat.data[i]==p[i]);
}

int main()
{
    for (int slot : {0, 63, 64, 2047})
    {
        verify(false, slot);
        verify(true, slot);
    }
    constexpr double inf = std::numeric_limits<double>::infinity();
    constexpr double nanValue = std::numeric_limits<double>::quiet_NaN();
    const Site good{0.,0.,Bed::asphalt,Size::large,0u,0.};
    const auto flat = [](double, double) { return -142.; };
    Stamp out;
    assert(fit(out,0,good,flat));
    assert(out.data[0]==0 && out.data[1]==400 && out.data[2]==0 && out.data[3]==0);
    assert(out.data[4]==1 && out.data[5]==0 && out.data[6]==2 && out.data[8]==0 && out.data[9]==.95f);
    assert(out.z==-142. && out.data[7]==0. && out.tile==Stamp{}.tile);
    assert(fit(out,2047,good,[](double x,double) { return x<0 ? 400. : 0.; }));
    assert(!fit(out,0,good,[](double x,double) { return x<0 ? 400.1 : 0.; }));
    assert(!out.scale && out.data==Stamp{}.data && out.tile==Stamp{}.tile);
    assert(!fit(out,0,good,[&](double x,double y) { return x==350. && y==350. ? inf : 0.; }));
    assert(!fit(out,0,good,[&](double,double) { return nanValue; }));
    for (int bad : {-1,2048}) assert(!fit(out,bad,good,flat));
    for (double bad : {-inf,nanValue,inf,1.e8})
    {
        auto s = good;
        s.x = bad;
        assert(!fit(out,0,s,flat));
        s = good;
        s.y = bad;
        assert(!fit(out,0,s,flat));
    }
    for (double bad : {-1.,1.1,nanValue,inf})
    {
        auto s = good;
        s.damp = bad;
        assert(!fit(out,0,s,flat));
    }
    auto invalid = good;
    invalid.bed = static_cast<Bed>(2);
    assert(!fit(out,0,invalid,flat));
    invalid = good;
    invalid.size = static_cast<Size>(2);
    assert(!fit(out,0,invalid,flat));
}
