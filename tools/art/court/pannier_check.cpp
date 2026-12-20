// Fixture for the west lane. Two admitted roof contacts on the 72 cm rear deck.
#include "pannier_contact.h"

#include <fstream>
#include <iostream>
#include <iterator>

using namespace CourtDoor;

int main(int argc, char** argv)
{
    if (argc!=2) return 1;
    std::ifstream input(argv[1], std::ios::binary);
    Steel::Mesh cloth;
    std::vector<std::uint8_t> bytes{std::istreambuf_iterator<char>(input),{}};
    if (!cloth.load(bytes)) return 2;
    const Pose pose{{38061,-78999,260},Frame{}.turn({.011,-.032,-.628})};
    auto world = [&](Vec p) { return pose.hinge+pose.axes.world(p); };
    Pannier::Load load;
    load.reset(8);
    auto hit = [&](int id, int seq, double y, Steel::Verdict v, double height=360.,
                   Steel::Part part=Steel::Part::turret, double x=-150.)
    {
        return load.record(id,seq,cloth,pose,part,world({x-0.45*(height-72),y,height}),
                           {world({x,y,72}),pose.axes.z},v);
    };
    constexpr auto pierce = Steel::Verdict::penetration;
    constexpr auto graze = Steel::Verdict::bounce;
    if (hit(9,1,20,pierce) || hit(8,1,20,pierce,360.,Steel::Part::hull)) return 3;
    if (hit(8,2,20,Steel::Verdict::unknown)) return 9;
    if (hit(8,3,20,pierce,50.)) return 10;
    if (hit(8,4,20,pierce,360.,Steel::Part::turret,-40.)) return 11;
    Pose invalid = pose;
    invalid.axes.x = {};
    if (load.record(8,5,cloth,invalid,Steel::Part::turret,world({-200,20,300}),
                    {world({-150,20,72}),pose.axes.z},pierce)) return 12;
    if (hit(8,5,20,pierce,360.,Steel::Part::barrel)) return 13;
    if (!hit(8,5,-62,graze) || hit(8,5,20,pierce) || hit(8,6,20,graze)) return 4;
    auto mark = load.pack(.35f,0.f);
    if (mark[1]!=1 || std::abs(mark[5]+62)>.01 || mark[3]<=80) return 5;
    if (!hit(8,7,20,pierce) || hit(8,8,-62,pierce)) return 6;
    mark = load.pack(.35f,0.f);
    if (mark[1]!=2 || std::abs(mark[5]-20)>.01 || mark[3]<100 || mark[3]>130
        || std::abs(mark[2]+150.+.45*(mark[3]-72.))>.01) return 7;
    load.reset(9);
    if (load.pack(.35f,0.f)[1]!=0 || hit(8,9,20,pierce) || !hit(9,1,20,pierce)) return 8;
    // The new lifetime must reproduce the saved study contact.
    if (load.pack(.35f,0.f)!=mark) return 14;
    std::cout << '[';
    for (int i=0; i<6; ++i) std::cout << (i ? "," : "") << mark[i];
    std::cout << "]\n";
    return 0;
}
