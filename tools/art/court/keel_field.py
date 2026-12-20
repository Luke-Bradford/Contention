"""Keel field study. Keep the tracked triangles and change the growth along them."""

from math import cos, sin, hypot
from random import Random

import ardent_verge
from bough_field import Footprints, Surface
from brew_fittings import mul
from brew_track import axis, bank_edge, wheel
import hay_field
from keel_take import RATE
import marl_field

bed, cover, damp, surface = hay_field.bed, hay_field.cover, hay_field.damp, hay_field.surface


def planting():
    trees, shrubs, grass = hay_field.planting()
    # A younger tier on the open side of a stand, in groups of several
    # sizes. Follow the canopy inward, leaving the grazed side irregular.
    rng = Random(7341)
    r = rng.uniform
    for _, x, y, scale, _ in trees:
        if rng.random() < .56:
            continue
        a = r(-3., 3.)
        for _ in range(rng.randrange(6, 21)):
            u = x + r(1., 5.8)*cos(a) + rng.triangular(-3.8, 3.8)
            v = y + r(1., 5.8)*sin(a) + rng.triangular(-2.7, 2.7)
            if (abs(u) < 72 and abs(v) < 60 and hay_field.clear(u, v)
                    and abs(v-axis(u)) > 4.7 and abs(marl_field.gate(u, v)) > 3.):
                shrubs.append(("shrub_" + str(rng.randrange(3)), u, v, r(.37, 1.52)*scale, r(-180.,180.)))
    # Coppice shoots share wet pockets with taller trees, away from the
    # gate and travelled lane. Keep the existing canopy and fall test.
    shoots = []
    for _, x, y, scale, _ in trees:
        if rng.random() > .48 or scale < .65:
            continue
        for _ in range(3):
            u, v = x+r(-9.,9.), y+r(-6.,6.)
            if (abs(u)<68 and abs(v)<50 and abs(v-axis(u))>7.5 and hay_field.clear(u,v)
                    and abs(marl_field.gate(u,v))>4. and (v>axis(u) or abs(v-bank_edge(u))<4.5)):
                shoots.append((rng.choice(("tree_birch_2","tree_alder_0")),u,v,r(.29,.55),r(-180.,180.)))
    return list(marl_field.spaced(trees+shoots, 4.1)), list(marl_field.spaced(shrubs, 1.41)), grass


def shoulder(vertices):
    mesh = hay_field.shoulder(vertices)
    soil = Surface(vertices)
    rng = Random(3413)
    r = rng.uniform
    # Seed heads in the tall margins, bent couch grass and surviving tufts
    # between wheel cuts. Keep the fresh imprint and the first bite clear.
    for i in range(256):
        u = r(-38., 38.)
        edge = i % 3 == 0
        v = bank_edge(u)+r(-1.7, 4.) if edge else axis(u)+rng.choice((-1,1))*r(.1, 3.36)
        lean = r(.1, 1.84)
        tint = rng.choice(((.097,.139,.038), (.193,.179,.082), (.217,.158,.049)))
        for _ in range(27):
            x = u + rng.triangular(-2.98, 2.98)
            y = v - .24*(x-u) + rng.triangular(-.68, .68)
            clearance = min(abs(y-wheel(x,j)) for j in (-1,1))
            if clearance < .47 or (abs(x)<4.2 and abs(y-axis(x))<2.24):
                continue
            if hypot(x+9.95, y+2.55) < 3.15 or abs(marl_field.gate(x,y)) < 2.18:
                continue
            if edge and not hay_field.clear(x, y):
                continue
            h = r(.22,.74) if edge else r(.06,.28)*min(1.,clearance)
            ardent_verge.tuft(mesh,soil,rng,x,y,h,h*.95,lean+.4*sin(x),mul(tint,r(.58,1.24)))
    # Sweeps of bent, rough lower sward pass through the stiff seed stems.
    for _ in range(138):
        u = r(-22.,22.)
        v = axis(u)+rng.triangular(3.3,17.1,9.)
        seed = .5+.5*sin(.53*u+.46*v)
        tint = mul((.148,.16,.064), .49+.72*seed)
        for _ in range(54):
            x = u + rng.triangular(-3.1,3.1)
            y = v + .17*(x-u) + rng.triangular(-1.26,1.26)
            if not hay_field.clear(x,y) or y-axis(x)<2.46:
                continue
            h = r(.16,.44)*(.63+.41*seed)
            lean = .39+.57*cos(.43*x-.33*y)+r(-.38,.38)
            ardent_verge.tuft(mesh,soil,rng,x,y,h,1.63*h,lean,mul(tint,r(.58,1.37)))
    return mesh


BROKEN = """
// Cooler grass in low hollows and a rougher straw mass on the high side.
float swaleWet=saturate(.28+.42*band+.26*cos(.15*x-.19*y+.75*warp)+Wear.g);
float pastureMix=lowland*(1.-runOver)*(1.-lanes);
field*=lerp(float3(1.,1.,1.),float3(.67,.87,.72),pastureMix*(.44+.54*swaleWet));
float basal=saturate(.52+.65*warp+.54*bits+grain);
float woodGrass=saturate(brush*(.43+.35*basal));
field=lerp(field,lerp(litter*.81,green*.63,basal),woodGrass);
float dryPatch=smoothstep(-.2,.21,band+.21*warp+.19*grain+.28*sin(.16*x+.39*y));
field*=lerp(float3(1.,1.,1.),float3(.74,.69,.58),dryHead*dryPatch);
// A harvester turns along the short edge before rejoining the crop.
float headPath=away-3.8+.27*sin(.15*x)+.11*warp;
float turnWear=1.-smoothstep(1.61,3.52,abs(headPath)+.54*bits+.31*warp);
float apronPath=curve+.19*warp+.15*bits;
float turnArc=length(float2(min(0.,apronPath-6.7),headPath+6.7))-6.7;
float arc=(1.-smoothstep(6.,8.,apronPath))*smoothstep(-7.3,-4.9,headPath);
float turnDist=lerp(abs(headPath),abs(turnArc),arc);
float passTread=1.-smoothstep(.12,.43+aa,abs(turnDist-1.04)+.27*grain+.17*bits);
float ballast=saturate(.65+.45*band+.57*bits+grain);
float scoured=1.-smoothstep(1.45,2.74,turnDist+.37*bits);
float binding=head*(1.-thicket)*(1.-smoothstep(8.,15.,abs(apronPath)));
float headRoute=max(.41*turnWear,scoured*binding);
field=lerp(field,lerp(dry*float3(.56,.42,.28),sod*.64,ballast),headRoute*(.42+.36*ballast));
field*=1.-headRoute*passTread*(.21+.39*ballast);
float dusting=saturate(.5+1.25*grain+bits+.21*band);
float3 crumbs=Texture2DSample(Loam,LoamSampler,flow*float2(1.17,1.43)).rgb;
float crumb=clamp((crumbs.r-sodden.r)*3.,-.71,.71);
float wheelGrass=smoothstep(-.38,.57,.39*band+.19*sin(.58*x+.36*y)+.74*bits+.61*grain+.23*warp);
float vergeBreak=smoothstep(6.1,21.,abs(x))*(1.-.81*Wear.g);
float loose=abs(offset+.24*bits+.18*crumb+.18*warp+.13*wheelGrass);
float crumbled=1.-smoothstep(.12,.66,loose);
float roughEdge=1.-smoothstep(.06,.26,abs(loose-.47));
float soak=saturate(.17+1.23*Wear.g+.44*warp+.24*crumb+.2*band);
float3 broken=lerp(crumbs*float3(.78,.64,.48),dirt*float3(.34,.251,.168),soak);
float graze=1.-smoothstep(.92,2.51,abs(lateral-laneBend));
float left=1.-smoothstep(.4,1.29,loose);
float grassLine=graze*(1.-left)*(1.-runOver);
field=lerp(field,green*(.67+.55*basal+.67*grain),grassLine*(.19+.42*dusting));
float collar=roughEdge*lanes*saturate(.64+.59*crumb+.51*bits);
field=lerp(field,broken,collar*.68);
float deepRut=saturate(.48+.47*soak+.69*crumb+.49*grain);
exposure=saturate(exposure+.38*crumbled*(1.-runOver)+.14*collar);
exposure*=1.-vergeBreak*(.18+.74*wheelGrass)*(1.-.34*deepRut);
// Wash out selected stretches of old rut. Break the two sides at different
// places and retain the wet hollows. Leave the fresh pad centres intact.
float tide=vergeBreak*saturate(.66+.69*warp+.91*bits+.37*cos(.33*x+1.41*y));
float fillIn=tide*(1.-smoothstep(.41,1.1,loose+.17*grain));
field=lerp(field,sod*(.68+.69*crumb),grassLine*.18);
float padLoss=saturate(.54+1.44*bits+.57*crumb+.46*band+.33*warp);
float crumbledPad=packed*padLoss*(1.-smoothstep(.047,.106,fwidth(flow.x)));
clay=lerp(clay,broken,.78*crumbledPad);
float3 overgrown=lerp(green,sod,.62)*(.7+.62*dusting+.31*crumb);
field=lerp(field,overgrown,.78*fillIn);
exposure*=1.-fillIn*.92;
clay=lerp(clay,broken,(1.-packed)*(.38+.46*dusting));
clay*=max(.46,1.+.47*crumb+.41*bits);
clay*=lerp(float3(1.,1.,1.),float3(.69,.81,.83),.57+.33*deepRut);
"""


def marks(impacts):
    # Slide carries seconds since detachment. Generate a bounded local test
    # shader from the actual trace. In battle use a pool of projected marks.
    for tick, impulse, x, y, _, vx, vy, _ in impacts:
        r = min(1.95, .43 + .0031*impulse)
        dx, dy = vx*.0019, vy*.0019
        yield f"""
{{
    float age=Slide-{tick/RATE:.8f};
    float2 bite=p-float2({.01*x:.7f},{.01*y:.7f});
    float2 drag=float2({dx:.7f},{dy:.7f})*saturate(age*6.5);
    float along=saturate(dot(bite,drag)/max(.0001,dot(drag,drag)));
    float dist=length(bite-drag*along)/{r:.6f}+.36*crumb+.41*bits+.29*grain;
    float spreadMark=smoothstep(-.002,.048,age);
    float carve=(1.-smoothstep(.54,1.17,dist))*spreadMark;
    float rimSoil=(1.-smoothstep(.04,.34,abs(dist-.98)))*spreadMark;
    float3 wetBed=broken*(.31+.29*dusting);
    field=lerp(field,wetBed,carve);
    clay=lerp(clay,wetBed,carve);
    field=lerp(field,crumbs*float3(.71,.52,.26),.67*rimSoil);
}}
"""


class Edge(Footprints):
    def __init__(self, *, woody, landing):
        super().__init__(woody=woody)
        self.impacts = landing.impacts

    def cover(self, x, y):
        scrub, litter = super().cover(x, y)
        mass = .32 + .18*cos(.83*x+.56*y) + .1*sin(1.92*y-.44*x)
        return scrub*mass, litter

    def soil(self):
        empty = "float contact=0., first=0., cutRim=10.;\n"
        return Footprints.soil(ardent_verge.contact(marl_field.PADS, empty) + marl_field.TURN
                               + hay_field.TRAFFIC + BROKEN + "".join(marks(self.impacts)), imprint=False)
