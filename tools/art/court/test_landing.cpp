// Test translation unit only. Keep the checks live under release build flags.
#ifdef NDEBUG
#undef NDEBUG
#endif
#include "landing.h"

#include <cassert>
#include <cmath>
#include <initializer_list>
#include <limits>

using CourtLanding::Patch;
using CourtLanding::fit;
using CourtRim::Bed;
using CourtRim::Site;
using CourtRim::Size;

int main()
{
    constexpr double nanValue = std::numeric_limits<double>::quiet_NaN();
    constexpr double inf = std::numeric_limits<double>::infinity();
    static_assert(Patch::width==2560 && Patch::height==5120);
    const Site site{-12.5,12.5,Bed::asphalt,Size::large,17u,.5};
    auto grade = [](double x, double y) {
        assert(std::fmod(x,25.)==0. && std::fmod(y,25.)==0.);
        return -1200.+(x+25.)*.125-(y-25.)*.0625;
    };
    Patch out;
    for (int slot : {0,31,32,63,64,2047})
    for (bool withRim : {false,true})
    {
        assert(fit(out,slot,site,-1180.,0.,.37,withRim,grade));
        const auto& d = out.data;
        assert(out.rim.x==-25. && out.rim.y==25. && out.z==-1200.);
        assert(d[0]==0 && d[1]==.37f && d[2]==1 && d[3]==0 && d[4]==318.75f && d[5]==20 && d[6]==0);
        assert(d[7]==slot && d[8]==(withRim ? 400 : 0) && d[9]==12.5f && d[10]==-12.5f);
        for (int k=11; k<17; ++k) assert(d[k]==out.rim.data[k-7]);
        for (int y=0; y<69; ++y)
        for (int x=0; x<80; ++x)
        {
            const auto b = out.tile[80*y+x];
            if (x>=69) assert(b==0);
            else
            {
                const double input = (x-34)*3.125-(y-34)*1.5625;
                assert(std::abs((b/255.-.5)*d[4]-input)<=d[4]/510.+1.e-6);
            }
        }
        for (int i=0; i<879; ++i)
        {
            const int expected = withRim && i<841 ? out.rim.tile[(i/29)*32+i%29] : 0;
            assert(out.tile[69*80+i]==expected);
        }
        assert(out.tile.back()==255);
        const auto first = out;
        auto changed = [&](double x, double y) {
            return grade(x,y)-(x==175. && y==25. ? 100. : 0.);
        };
        assert(fit(out,slot,site,-1180.,0.,.37,withRim,changed));
        assert(out.tile[80*34+42]<first.tile[80*34+42]);
        assert(out.data[1]==first.data[1] && out.data[13]==first.data[13]);
        assert(fit(out,slot,site,-1180.,0.,.37,withRim,grade));
        assert(out.tile==first.tile && out.data==first.data);
    }
    // Fine relief at a large base must survive a launch point 200 cm higher.
    // At that offset a float would lose the sub-micrometre steps before encoding.
    constexpr double base = 99999000.;
    auto tiny = [&](double x, double) { return base+(x+25.)/25.*1.e-6; };
    assert(fit(out,0,site,base+200.,0.,0.,true,tiny));
    for (int i=1; i<69; ++i) assert(out.tile[i]>out.tile[i-1]);
    auto small = site;
    small.size = Size::small;
    const auto level = [](double,double){return 0.;};
    assert(fit(out,0,small,250.,0.,.9999999999,true,level));
    assert(out.data[8]==180 && out.data[4]==0 && out.data[1]==std::nextafter(1.f,0.f));
    assert(!fit(out,0,small,250.1,0.,0.,true,level));
    assert(!fit(out,0,small,-250.1,0.,0.,true,level));
    for (int bad : {-1,2048}) assert(!fit(out,bad,site,0.,0.,0.,true,level));
    for (double bad : {inf,-inf,nanValue})
    {
        assert(!fit(out,0,site,bad,0.,0.,true,level));
        assert(!fit(out,0,site,0.,bad,0.,true,level));
        assert(!fit(out,0,site,0.,0.,bad,true,level));
    }
    for (double bad : {-1.,1.}) assert(!fit(out,0,site,0.,0.,bad,true,level));
    for (double high : {400.,400.1,inf,nanValue})
    {
        auto edge = [high](double x, double y){return x==825. && y==875. ? high : 0.;};
        assert(fit(out,0,site,0.,0.,0.,true,edge)==(high==400.));
        if (high!=400.) assert(out.tile==Patch{}.tile && out.data==Patch{}.data && out.rim.scale==0.);
    }
}
