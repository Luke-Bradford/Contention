"""The original ground floor, broken room partitions and material from the fallen side."""

from hashlib import sha256
import json
from math import atan2, ceil, cos, exp, hypot, pi, sin
from pathlib import Path
from random import Random
import sys

import numpy as np

from course_mesh import BOARD, BRICK, HEIGHT, LIME, Mesh, SOURCE, STONE, TILE, retain, survey


def wall(mesh, rng, start, end, standing):
    # Snap the brick steps into groups of one to four headers. Retain the
    # inside and outside skins below the fracture. No repeated crest mesh.
    x, y = start
    dx, dy = end[0]-x, end[1]-y
    angle = atan2(dy, dx)
    length = hypot(dx, dy)
    ux, uy = dx/length, dy/length
    r = rng.uniform
    t, phase = 0., r(-pi,pi)
    while t < length-.001:
        step = min(length-t, r(.32,.96))
        mid = t + step*.5
        a, b = x+mid*ux-.18*uy, y+mid*uy+.18*ux
        crest = .53+.27*sin(1.62*t+phase)+.26*sin(.62*t-phase)
        height = .09 * max(0, round(crest*r(1.3,5.2)))
        if standing:
            base = HEIGHT-.035
        else:
            base = .24
            mesh.block(STONE,(a,b,.095),(step,.36,.29),.54,angle)
            height += .28*crest+.31*max(0.,sin(.85*t+phase))
        if height > .04:
            mesh.block(BRICK,(a,b,base+height*.5),(step+.005,.354,height),
                       r(.47,.85),angle,bite=r(.01,.22))
        if height > .12:
            scale = r(.25,.94)
            mesh.block(LIME,(a+.176*uy,b-.176*ux,base+height*scale*.5),
                       (step*.93,.018,height*scale),r(.56,.9),angle,bite=.31)
        t += step


def shell(mesh, rng):
    plan = mesh.plan
    for p,q in plan.edges():
        if plan.kept(p[1])*plan.kept(q[1]) < 0:
            cross = p[0],plan.split
            wall(mesh,rng,p,cross,plan.kept(p[1])>0)
            wall(mesh,rng,cross,q,plan.kept(q[1])>0)
            # The exposed end of the brick core closes the cross-cut.
            x = p[0] - .18*(1 if q[1]>p[1] else -1)
            mesh.block(BRICK,(x,plan.split,1.34),(.365,.061,2.68),.63)
            for j in range(19):
                mesh.block(BRICK,(x+rng.uniform(-.045,.045), plan.split, .09+j*.14),
                           (.294,rng.uniform(.1,.44),.133),rng.uniform(.49,.89),bite=.27)
        else:
            wall(mesh,rng,p,q,plan.kept((p[1]+q[1])*.5)>0)


def rooms(mesh, rng, left, right, depth):
    p = mesh.plan
    r = rng.uniform
    # Partition lines divide the exposed rooms. One beam remains at the
    # tear, with floor joists projecting by different amounts beyond it.
    def at(x, v, z):
        return x,p.split+p.sign*v,z

    if depth < 1.45:  # The short return at the farmhouse door.
        return
    sections = max(2,round((right-left)/3.7))
    edges = np.linspace(left+.25,right-.25,sections+1)
    for x in edges[1:-1]:
        for k in range(2):
            a,b = ((.06,depth*.48-.41),(depth*.48+.41,depth-.33))[k]
            if b-a < .12:
                continue
            h = r(1.2,2.44)
            mesh.block(LIME, at(x,(a+b)*.5,h*.5), (b-a,.16,h), (.36,.34,.28),pi/2)
            mesh.block(BRICK, at(x,(a+b)*.5,h+.06), (b-a,.145,.13), .52,pi/2,bite=.26)
    deck = rng.randrange(sections)
    for i,(lo,hi) in enumerate(zip(edges,edges[1:])):
        # A solid bearing pier at the back of the opening.
        if i:
            mesh.block(BRICK,at(lo,.18,1.30),(.29,.34,2.6),.52)
        mesh.block(BOARD,at((lo+hi)*.5,.18,2.47),(hi-lo+.17,.23,.23),.53)
        bays = max(4,round((hi-lo)/.61))
        for j in range(bays):
            x = lo+(hi-lo)*(j+.5)/bays
            if i != deck and rng.random() < .24:
                continue
            start = -r(.09,.69)
            stop = depth-.16
            # One end of a group has slipped off the split-side beam.
            # The other still bears on the far masonry.
            if i != deck and j in (1,2) and depth>1.8:
                start = .36
                drop = r(.72,1.65)
                mesh.block(BOARD, at(x,(start+stop)*.5,2.67-.5*drop),
                           (hypot(stop-start,drop),.116,.21),r(.38,.63),pi*.5*p.sign,
                           atan2(drop,stop-start),r(-.42,.42),bite=.09)
                continue
            mesh.block(BOARD, at(x,(start+stop)*.5,2.67),
                       (stop-start,.116,.21),r(.42,.83),pi*.5*p.sign,r(-.023,.023),bite=.045)
        # Partial floor boards over one room only. Expose joist ends.
        if i == deck:
            for j in range(int((depth-.5)/.194)):
                offset = depth-.42-.194*j
                if offset < .49 or rng.random()<.09:
                    continue
                span = (hi-lo)*min(1.,.43+.34*offset+r(-.08,.08))
                mesh.block(BOARD, at(lo+span*.5,offset,2.797),
                           (span,.186,.066),r(.51,.84),pitch=r(-.012,.012),bite=r(0,.078))
        else:
            # Furniture-sized debris sits in the rooms rather than a bare floor plane.
            for _ in range(9):
                mesh.block(rng.choice((BOARD,STONE,BRICK)),at(r(lo+.36,hi-.36),r(.36,depth-.5),.146),
                           (r(.14,.7),r(.12,.29),r(.13,.27)),r(.33,.76),r(-pi,pi),bite=.45)


class Heap:
    """Triangulated rubble bed. Sample the same triangles to seat loose material."""

    def __init__(self, mesh, rng, left, right, depth):
        self.p = mesh.plan
        self.x = np.linspace(left,right,ceil((right-left)/.47)+1)
        self.v = np.linspace(-.48,depth,ceil((depth+.48)/.45)+1)
        self.z = np.empty((len(self.x),len(self.v)))
        seed = rng.uniform(-3.,3.)
        for i,x in enumerate(self.x):
            for j,v in enumerate(self.v):
                zone = max(0.,min(1.,(v+.48)*1.22,(depth+.24-v)*1.41))
                ridge = .42+.19*sin(.92*x+seed)+.12*cos(1.45*v-.48*x)
                ridge += .54*exp(-((v-.56*depth-.64*sin(.7*x))**2)/1.68)
                self.z[i,j] = .13+zone*max(.18,ridge+rng.uniform(-.19,.24))
                if i and j:
                    a,b,c,d = [self.corner(k,l) for k,l in ((i-1,j-1),(i,j-1),(i-1,j),(i,j))]
                    for tri in ((a,b,c),(d,c,b)):
                        mesh.face(STONE,tri[::-1] if self.p.sign>0 else tri,
                                  np.array((.49,.395,.32))*rng.uniform(.61,1.13),.81)
        # Close all four edges down to below grade, including the short wing return.
        boundary = ([self.corner(i,0) for i in range(len(self.x))]
                    +[self.corner(-1,j) for j in range(1,len(self.v))]
                    +[self.corner(i,-1) for i in reversed(range(len(self.x)-1))]
                    +[self.corner(0,j) for j in reversed(range(1,len(self.v)-1))])
        if self.p.sign>0:
            boundary.reverse()
        for a,b in zip(boundary,boundary[1:]+boundary[:1]):
            mesh.face(STONE,[(a[0],a[1],-.03),(b[0],b[1],-.03),b,a],.37)

    def corner(self,i,j):
        return self.x[i],self.p.split-self.p.sign*self.v[j],self.z[i,j]

    def at(self,x,v):
        if not self.x[0]<=x<=self.x[-1] or not self.v[0]<=v<=self.v[-1]:
            raise ValueError("Rubble anchor off bed")
        i,j = (int(np.clip(a.searchsorted(b)-1,0,len(a)-2)) for a,b in ((self.x,x),(self.v,v)))
        s,t = (x-self.x[i])/(self.x[i+1]-self.x[i]),(v-self.v[j])/(self.v[j+1]-self.v[j])
        a,b,c,d = self.z[i,j],self.z[i+1,j],self.z[i,j+1],self.z[i+1,j+1]
        z = a+s*(b-a)+t*(c-a) if s+t<=1 else d+(1-s)*(c-d)+(1-t)*(b-d)
        return np.array((x,self.p.split-self.p.sign*v,z))


def scatter(mesh, rng, bed):
    r = rng.uniform
    left,right,depth = bed.x[0],bed.x[-1],bed.v[-1]
    # Blocks of bonded masonry break up into smaller chunks and individual tiles.
    area = (right-left)*depth
    for i in range(round(5.4*area)):
        x,v = r(left+.14,right-.14),r(.06,depth-.11)
        a = bed.at(x,v)
        mat = rng.choice((BRICK,BRICK,STONE,STONE,TILE,LIME,BOARD))
        scale = r(.14,.46) if i%6 else r(.55,1.13)
        dims = (scale,.57*scale,.32*scale+.034)
        if mat == TILE:
            dims = (.32,.205,.067)
        elif mat == BOARD:
            dims = (scale*1.83,.14,.108)
        mesh.block(mat,a,dims,r(.28,.72),r(-pi,pi),r(-.66,.66),r(-.72,.72),r(.12,.89))
    # Two contact points on the exact heap locate each slumped rafter.
    for j in range(round(.22*area)):
        x = r(left+.5,right-.5)
        v = r(.11,depth-.13)
        u = np.clip(x+r(-2.7,2.7),left+.18,right-.18)
        w = np.clip(v+r(-2.,2.),0.,depth-.12)
        a,b = bed.at(x,v),bed.at(u,w)
        d = b-a
        span = np.linalg.norm(d)
        if span < .74:
            continue
        mesh.block(BOARD,(a+b)*.5,(span+.24,.157,.184),r(.23,.59),
                   atan2(d[1],d[0]),atan2(d[2],hypot(*d[:2])),r(-.35,.35),bite=.048)
    if depth < 2.:
        return
    # Fallen contiguous strips of tiled sheathing. The two long bearing
    # lines follow the pile. Keep exposed battens at the missing tiles.
    count = 2 if area > 44 else 1
    for k in range(count):
        x0 = left+(right-left)*(k+.29)/count
        x1 = x0 + min(r(1.65,3.05),.57*(right-left)/count)
        v = r(.89,depth-.84)
        a,b = bed.at(x0,v),bed.at(x1,v)
        angle = atan2(b[2]-a[2],x1-x0)
        u = (b-a)/np.linalg.norm(b-a)
        lean = r(-.42,.42)
        side = np.array((-sin(angle)*sin(lean),cos(lean),cos(angle)*sin(lean)))
        up = np.cross(u,side)
        for j in range(-2,3):
            start = a + j*.295*side
            length = np.linalg.norm(b-a)
            mesh.block(BOARD,start+u*(length*.5),(length+.17,.095,.125),.46,pitch=angle,roll=lean)
            for n in range(int(length/.235)):
                if rng.random()<.15+.32*(n==0):
                    continue
                mesh.block(TILE,start+u*(n+.5)*.235+up*.077,(.222,.316,.052),
                           r(.62,1.03),pitch=angle,roll=lean+.073,bite=.13)
        for t in (0.,1.):
            mesh.block(BOARD,a+(b-a)*t-up*.082,(1.57,.135,.135),.36,
                       atan2(side[1],side[0]),atan2(side[2],hypot(*side[:2])))


def spill(mesh, rng, bed):
    # Rubble overtops the footing in lobes, then runs out to individual
    # fragments on the ground. Keep the occupied footprint sockets unchanged.
    r = rng.uniform
    left,right,depth = bed.x[0],bed.x[-1],bed.v[-1]
    sign = mesh.plan.sign
    centre = r(left+1.72,right-1.72)
    phase = r(-pi,pi)
    last = None
    for x in bed.x:
        burst = exp(-((x-centre)/1.74)**2)
        width = .14+.51*(.5+.5*sin(1.74*x+phase))+1.39*burst
        width *= min(1.,(x-left+.02)*1.5,(right-x+.02)*1.5)
        back = bed.at(x,depth-.39)
        base = bed.at(x,depth)
        lip = base+np.array((0.,sign*.095,0.))
        lip[2] = .15+.48*width+r(-.07,.05)
        foot = base+np.array((0.,-sign*width,0.))
        foot[2] = .055
        row = (back,lip,foot)
        if last is not None:
            for a,b,c,d in zip(last,last[1:],row,row[1:]):
                for tri in ((a,c,b),(d,b,c)):
                    mesh.face(STONE,tri[::-1] if sign>0 else tri,
                              np.array((.44,.36,.31))*r(.76,1.04),.8)
        last = row
        for _ in range(int(1.+3.2*width)):
            t = r(.14,1.)
            point = lip*(1.-t)+foot*t
            point[0] += r(-.22,.22)
            span = r(.14,.54)+.26*burst
            mesh.block(rng.choice((BRICK,BRICK,LIME,STONE,TILE)),point,
                       (span,.56*span,.36*span),r(.28,.66),
                       r(-2.,2.),r(-.53,.53),r(-.55,.55),bite=r(.15,.71))
        # Grade is 10 cm up the plinth. Embed the small outliers at grade.
        for _ in range(rng.randint(0,3)):
            span = r(.1,.37)
            mesh.block(rng.choice((BRICK,TILE,STONE)),(x+r(-.21,.21),foot[1]-sign*r(0.,.73),.108),
                       (span,.59*span,.116),r(.36,.66),r(-pi,pi),r(-.3,.3),bite=.38)
    # A slab of the outside wall fell outward. Its brick core and the
    # remnant lime face are bonded, tilted as one and buried at the toe.
    yaw = r(-.32,.32)
    along = np.array((cos(yaw),sin(yaw),0.))
    roll = sign*.53
    side = np.array((-sin(yaw)*cos(roll),cos(yaw)*cos(roll),sin(roll)))
    top = np.cross(along,side)
    mid = bed.at(centre,depth)
    mid[1] -= sign*.96
    mid[2] = .49
    mesh.block(BRICK,mid,(2.43,1.58,.335),.52,yaw,roll=roll,bite=.53)
    mesh.block(LIME,mid+.167*top-.13*along,(1.97,1.48,.035),.48,yaw,roll=roll,bite=.81)


def damage(mesh):
    p = mesh.plan
    rng = Random((81 if p.name=="village_house_1" else 47)*100+p.sign)
    shell(mesh,rng)
    for left,right,south,north in p.strips():
        heights = sorted([p.kept(south),p.kept(north)])
        rooms(mesh,rng,left,right,heights[1])
        bed = Heap(mesh,rng,left,right,-heights[0])
        scatter(mesh,rng,bed)
        spill(mesh,Random(rng.getrandbits(32)),bed)


def export(source, dest):
    dest.mkdir()
    rows = []
    for name in SOURCE:
        data = (source/"glb"/(name+"_lod0.glb")).read_bytes()
        for fall in ("low","high"):
            mesh = Mesh(survey(name,fall))
            p = mesh.plan
            windows = retain(mesh,data)
            damage(mesh)
            binary = mesh.encode()
            (dest/(p.asset+".glb")).write_bytes(binary)
            rows.append(dict(asset=p.asset, source=name, fall=fall, sockets_cm=p.sockets(),
                             windows=windows, slots=list(mesh.rows),
                             triangles=sum(len(tris)//3 for tris in mesh.rows.values()),
                             sha256=sha256(binary).hexdigest()))
            print(p.asset,rows[-1]["triangles"],"triangles",len(windows),"window sockets")
    (dest/"parts.json").write_bytes((json.dumps(rows,indent=2)+"\n").encode("ascii"))


if __name__ == "__main__":
    export(*map(Path,sys.argv[1:]))
