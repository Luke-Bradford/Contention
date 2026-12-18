// Private verification rows, generated against Tumble907/door_profiles.h.
// Columns are consumed in clatter_gpu.py. No mesh coordinates live in git.
#include "door_flight.h"
#include "panel_landing.h"
#include <door_profiles.h>

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>

namespace
{
using namespace CourtDoor;

void emit(Vec v)
{
    std::printf(" %.17g %.17g %.17g", v.x,v.y,v.z);
}

void axes(Frame b)
{
    emit(b.x);
    emit(b.y);
    emit(b.z);
}

void sweep(const Shape& panel, int index, Landing::Bed bed)
{
    const double slope = (index%3-1)*.12;
    const Vec n{0,-slope,1}, up = n*(1./std::sqrt(n.square()));
    const auto floor = [=](double, double y) { return Ground{slope*y,up}; };
    const Frame mount = Frame{}.turn({0,0,index*.63});
    const Vec pin = mount.world({index%2 ? -96. : 72.8,104.8*panel.outwardY,126.});
    Flight f;
    if (!f.release(panel,{pin,mount},mount.world({210,0,0}),{},
                   panel.centre+Vec{33.,0.,-25.},mount.world({0.,435.*panel.outwardY,180.})))
        std::exit(1);
    Landing::Sequence seq;
    Landing::Cue cue;
    int start = 0;
    for (int j=1; j<=720; ++j)
    {
        RoadHit hit;
        f.tick(floor,&hit);
        const auto note = seq.contact(j,hit,bed,0.,unsigned(index)*1271u);
        if (note.bed!=Landing::Bed::none && !note.rebound)
        {
            start = j;
            cue = note;
        }
        const int age = j-start;
        if (!start || !(age==0 || age==8 || age==18 || age==34)) continue;
        Landing::Draw draw;
        if (!Landing::pose(draw,cue,age*Flight::step,{80.,-110.,0.},{.6,0.,.8},1.))
            std::exit(1);
        const Pose pose = f.pose();
        const Frame surface{{1,0,0},{0,up.z,-up.y},up};
        std::printf("%d %d %d",index,int(bed==Landing::Bed::earth),age);
        emit(up*(-25.)-cue.point);
        axes(surface);
        emit(pose.hinge-cue.point);
        axes(pose.axes);
        emit(draw.centre-cue.point);
        axes(draw.axes);
        emit(draw.scale);
        for (const float value : draw.data) std::printf(" %.9g",double(value));
        std::puts("");
        if (age==34) return;
    }
    std::exit(1);
}
}

int main()
{
    using namespace CourtDoor;
    const Shape* panels[]{&adc_ltv_neg_front,&adc_ltv_neg_rear,&adc_ltv_pos_front,&adc_ltv_pos_rear,
                          &edp_ltv_neg_front,&edp_ltv_neg_rear,&edp_ltv_pos_front,&edp_ltv_pos_rear};
    for (int i=0; i<8; ++i)
        for (const auto bed : {Landing::Bed::pavement,Landing::Bed::earth})
            sweep(*panels[i],i,bed);
}
