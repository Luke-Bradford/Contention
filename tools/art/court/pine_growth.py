"""Three mature pines for the measured Battle mesh slots. All dimensions in metres."""
from math import cos,sin,tau
from random import Random
import numpy as np

UP=np.array([0.,0.,1.])


def ray(a):
    return np.array([cos(a),sin(a),0.])


def unit(v):
    return v/np.linalg.norm(v)


class Pine:
    def __init__(self,kind,height,foot):
        if kind not in range(3) or height<10 or foot>=0:
            raise ValueError("Check tree dimensions")
        self.kind,self.height=kind,height
        self.rng=Random(4306091+kind*11089)
        self.r=self.rng.uniform
        self.parts={}
        self.vertices=[]
        self.indices=[]
        self.normals=[]
        self.faces=[]
        self.colors=[]
        self.uv=[]
        self.sprays=[0]*4
        self.boughs=[]
        self.foot=foot
        self.base=(.53,.36,.451)[kind]
        self.lean=ray((.23,-.61,2.19)[kind])*(.055,.017,.036)[kind]
        self.rise=ray(self.r(0,tau))
        self.wind=ray(self.r(0,tau))
        self.girth=height*(.0146,.0129,.0153)[kind]
        self.trunk()
        self.crown()
        # The crown tip is the reference for game scaling. Keep the ground pivot and
        # below-ground trunk length fixed as the crown varies between the three forms.
        self.vertices=np.array(self.vertices)
        top=self.vertices[:,2].max()
        self.vertices[:,2]*=np.where(self.vertices[:,2]>0,height/top,1.)
        self.vertices[:,2]=np.maximum(self.vertices[:,2],foot)

    def bend_weight(self):
        # For a rigid stem, age and lean begin above the root flare. The same
        # height equation reaches both sides of each bark-to-shoot attachment.
        height=np.clip((self.vertices[:,2]/self.height-.087)/.913,0.,1.)
        return height**1.63

    def quad(self,tag,points,uv,shades,normals):
        self.faces.append(tuple(range(len(self.vertices),len(self.vertices)+4)))
        self.vertices.extend(points)
        self.indices.append(int(tag=="spray"))
        self.parts[tag]=self.parts.get(tag,0)+2
        self.uv.extend(uv)
        self.colors.extend(shades)
        self.normals.extend(normals)

    def center(self,t):
        # Wind bends the second half of the bole. Gentle crooked growth at the base.
        offset=self.lean*self.height*(.43*t+.57*t**2)
        offset+=self.rise*(.136*sin(11*t)+.162*t*sin(15*t)+.234*t**4)
        return offset+UP*(self.height*t)

    def radius(self,t):
        return self.girth*(max(.008,1.-t)**.675+.011)

    def timber(self,tag,path,radii,sides,tint=1.):
        stem=tag=="bole"
        ring=None
        axis=None
        v=self.r(0,.19)
        start=self.r(0,.14)
        repeat=1. if stem else max(.05,min(.44,radii[0]*3.))
        for j,p in enumerate(path):
            direction=unit(path[min(j+1,len(path)-1)]-path[max(j-1,0)])
            if axis is None:
                axis=ray(.18) if stem or abs(direction[2])>.92 else UP
            axis=unit(axis-direction*np.dot(axis,direction))
            tangent=np.cross(direction,axis)
            if j:
                v+=np.linalg.norm(p-path[j-1])/1.63
            color=tint*(.66 if tag=="root" else 1.)
            t=max(0.,min(1.,(p[2]/self.height-.21)*2.29))
            # Vertex RGB controls albedo, copper of thinner upper bark and moss at the foot.
            tint_at=(min(.99,color*(.53+.34*min(1,abs(p[2])*.8))),t,
                     max(0.,min(.87,(1.54-p[2])*.59)))
            row=[]
            for i in range(sides+1):
                h=tau*(i%sides)/sides
                d=axis*cos(h)+tangent*sin(h)
                bulge=1.
                if stem:
                    bulge+=.032*cos(h*5+v*.95)+.019*sin(8*h-v)
                    bulge+=max(0.,1-p[2]*.96)*.15*cos(6*h+.48)
                row.append((p+radii[j]*bulge*d,(start+i/sides*repeat,v),tint_at,d))
            if ring:
                for i in range(sides):
                    self.quad(tag,*zip(ring[i],ring[i+1],row[i+1],row[i]))
            ring=row

    def trunk(self):
        r=self.r
        levels=[self.foot/self.height,0.,.013,.031,.06,.095,.151,.216,.28,.364,.421,.479,.53,
                .584,.631,.695,.744,.811,.866,.906,.95,.981]
        path=[self.center(t) for t in levels]
        path[0]=UP*self.foot
        radii=[self.radius(t)*(1+.48*max(0.,1-25*max(0.,t))**2) for t in levels]
        self.timber("bole",path,radii,18)
        for i in range(6):
            d=ray((tau*i-.48)/6)
            reach=r(.637,1.189)
            pts=[self.center(.029)+d*self.girth*.52,d*.321+UP*.167,d*reach*.69+UP*.069,
                 d*reach-UP*.097]
            self.timber("root",pts,[.081,.124,.096,.028],6)
        # Successive rings of shed limbs leave angular stubs of different ages.
        for i in range(21):
            t=self.base*(.275+.69*(i+r(-.29,.29))/20)
            d=ray(i*2.398+r(-.31,.31))
            length=self.radius(t)
            base=self.center(t)
            elbow=base+d*(length+.075)+UP*r(-.054,.118)
            top=elbow+d*r(.042,.13+.82*t)+UP*r(-.135,.266)
            width=r(.024,.068)
            self.timber("scar",[base+d*length*.65,elbow,top],[width,width*.61,width*.29],5,.78)

    def fan(self,base,axis,length,normal,shade):
        # The midrib follows the last segment of the young shoot. A cambered surface
        # carries the side shoots, plus a smaller spray angled up into its neighbour.
        r=self.r
        d=unit(axis)
        across=unit(np.cross(d,normal))
        n=unit(np.cross(across,d))
        kind=self.rng.randrange(4)
        self.sprays[kind]+=1
        u,v=kind%2,1-kind//2
        warm=r(.08,.78)
        season=r(.54,1.)
        tip=base+d*length
        low=(.58*shade,warm,.74*season)
        high=(min(.99,1.08*shade),warm,season)
        for sign in (-1,1):
            spread=length*(across*r(.29,.517)*sign-n*r(.129,.346))
            a,b=(u+.5)/2,(u+.5+.495*sign)/2
            lo,hi=(v+.002)/2,(v+.998)/2
            # Keep a soft highlight across a spray despite changes in leaf direction.
            side=unit(.39*n+across*.53*sign+UP*.69+.39*d)
            central=unit(n*.38+UP*.68+d*.41)
            self.quad("spray",[base,base+spread,tip+spread,tip][::sign],
                      [(a,lo),(b,lo),(b,hi),(a,hi)][::sign],[low,low,high,high][::sign],[central,side,side,central][::sign])

    def limb(self,at,d,reach,lift,thick,age):
        r=self.r
        normal=np.cross(UP,d)
        points=[at,at+d*reach*.32+UP*lift*.14,
                at+d*reach*.69+UP*(lift*.49+r(-.152,.192))+normal*r(-.18,.18),
                at+d*reach+UP*lift+normal*r(-.159,.161)]
        self.timber("limb",points,[thick,thick*.74,thick*.48,.009],5)
        if age<.12 and self.rng.random()<.31:
            return
        # Grow needles in lateral groups so a branch reads from the side and from above.
        for s in (-1,1):
            k=2 if self.rng.random()<.39 else 1
            branch=points[k]*.74+points[k+1]*.26
            out=unit(d*.46+normal*s*r(.52,1.01)+UP*r(.05,.72))
            end=branch+out*reach*r(.19,.38)
            self.timber("fork",[branch,end],[.025,.0047],3,.84)
            self.fan(branch,out,.74+r(.066,.23),UP+normal*s*.43,r(.453,.77))
            # Very short shoots at the elbow, some in a second plane, break the profile.
            secondary=unit(d*.56+normal*s*r(.49,1.17)+UP*r(-.42,.56))
            self.fan((points[1]+points[2])*.5,secondary,r(.56,1.07),normal*s+UP*.37,r(.56,.88))
            if self.rng.random()<.81:
                self.fan(end,out+d*.49+UP*r(-.63,.53),r(.53,.872),normal*s+UP*.06,r(.55,.88))
            self.fan(end-out*.123,d*.35+out*.61+UP*r(.03,1.02),r(.682,1.128),
                     UP+normal*s*r(.52,1.37),r(.64,.92))
        start=points[-2]*.51+points[-1]*.49
        for s in (-1,1):
            direction=d+normal*s*r(.21,.64)+UP*r(-.16,.75)
            self.fan(start,direction,r(.94,1.409),UP+normal*s*r(.16,1.37),r(.67,.92))
            self.fan(points[-1]-d*.18,d+normal*.68*s+UP*r(-.64,1.23),
                     r(.776,1.04),normal*s+UP*r(.09,.31),r(.65,.89))
        self.fan(points[-1]-d*.101,d*.47+UP*r(.51,1.39),r(.61,1.174),normal+UP*.21,r(.68,.96))

    def crown(self):
        r=self.r
        # Broad old crown, long narrow crown, then an off-centre, forked crown.
        tiers=(10,13,11)[self.kind]
        if self.kind==2:
            secondary=[self.center(.61),self.center(.72)-self.rise*.56,
                       self.center(.824)-self.rise*1.19,self.center(.912)-self.rise*1.44]
            self.timber("leader",secondary,[.122,.098,.068,.032],7,.94)
        for row in range(tiers):
            f=row/(tiers-1)
            start=self.base+f*(.94-self.base)
            count=self.rng.randint(3,5)
            rot=row*2.398+r(-.18,.18)
            for j in range(count):
                t=start+r(-.014,.014)
                angle=rot+j*tau/count+r(-.331,.317)
                d=ray(angle)
                reach=(2.514,2.41,2.647)[self.kind]*r(.698,1.185)
                reach*=1.+np.dot(self.wind,d)*(.181,.093,.213)[self.kind]
                taper=(.48,.736,.52)[self.kind]
                reach*=1-taper*f**(1.8 if self.kind!=1 else 1.14)
                if self.kind==2 and f>.46 and np.dot(d,self.rise)<-.3:
                    u=(f-.42)*3.31
                    k=int(u)+1
                    anchor=secondary[k]+(secondary[k+1]-secondary[k])*(u-int(u))
                    reach*=.617
                else:
                    anchor=self.center(t)
                lift=r(-.424,.692)+.932*f
                self.limb(anchor,d,reach,lift,r(.058,.102)*(1-.62*f),f)
                self.boughs.append([float(t),float(angle),float(reach)])
        for i in range(9):
            d=ray(i*2.398)
            self.fan(self.center(.968),UP+d*r(.06,.917),r(.711,1.117),d+UP*.23,.91)
