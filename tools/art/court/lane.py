"""Old tram works. Metres with facades facing local -Y. Each address has its own section."""
import math
import random

BAYS=((-7.01,1.49),(-4.52,1.56),(-1.87,1.52),(1.14,1.18),(4.08,1.91),(6.98,1.43))


def pane(m,r,x,z,w,h,frame,lights=2,depth=.215,factory=False):
    """Recessed casements with their own returns, weather bars and cast sills."""
    a,b=x-w/2,x+w/2
    box=m.box
    box("Void",a,depth+.159,z,b,depth+.18,z+h)
    for u in (a,b-.062):
        box(frame,u,depth-.025,z,u+.062,depth+.066,z+h,.009)
    for v in (z,z+h-.067):
        box(frame,a,depth-.026,v,b,depth+.06,v+.067)
    glass=None
    for j in range(lights):
        u=a+.04+(w-.08)*j/lights
        v=a+.04+(w-.08)*(j+1)/lights
        if j:
            box(frame,u-.031,depth-.014,z+.01,u+.031,depth+.049,z+h)
        pick=r.choice(["SootGlass","SootGlass","Reflex","Pane"] if factory else
                       ["Reflex","Pane","Smoke","Reflex","Smoke","WarmGlass"])
        if not glass or factory:
            glass=pick
        left=depth+r.uniform(.022,.04)
        right=left+r.uniform(-.024,.023)
        m.solid(glass,[(u,left,z+h-.04),(v,right,z+h-.04),(v,right+.01,z+h-.04),(u,left+.01,z+h-.04)],h-.08)
        if not factory and r.random()<.48:
            stop=z+h*r.uniform(.11,.76)
            cloth=r.choice(["Blind","Curtain","Curtain"])
            for fold in range(7):
                t=u+(v-u)*fold/7
                box(cloth,t,depth+.086+(fold%2)*.019,stop,t+(v-u)/7,depth+.113,z+h-.04)
            box("Base",u,depth+.081,stop-.023,v,depth+.115,stop+.01)
        elif not factory:
            box("Lath",u,depth+.133,z+.044,v,depth+.155,z+.106)
        if factory and r.random()<.31:
            box("RainGlass",u+.019,depth+.005,z+.024,v-.019,depth+.014,z+.5*h)
    for v in ([.25,.5,.75] if factory else [.708]):
        box(frame,a,depth-.022,z+h*v-.022,b,depth+.043,z+h*v+.022)
    front=min(-.137,depth-.086)
    box("Concrete",a-.083,front,z-.099,b+.083,max(.02,depth+.03),z+.003,.012)
    box("Lip",a-.091,front-.016,z-.027,b+.091,front+.009,z+.001)


def pipe(m,x,h):
    m.group="Rainwater"
    rod=m.rod
    for dz in range(1,math.ceil(h),2):
        if dz>h-.64:
            break
        rod("Oxide",(x,-.153,dz-.048),(x,-.153,dz+.032),.091,12)
        rod("Iron",(x,-.145,dz),(x,.013,dz),.036)
    rod("Lip",(x,-.153,.32),(x,-.153,h-.56),.079,12)
    rod("Lip",(x,-.153,h-.56),(x,-.458,h-.11),.079,12)
    rod("Oxide",(x,-.153,.33),(x,-.474,.164),.078,12)
    rod("Void",(x,-.476,.168),(x,-.481,.165),.068,12)


def cable(m,a,b,sag,rad=.012,mat="Iron"):
    for k in range(18):
        def at(t):
            return tuple(x+(y-x)*t-(4*sag*t*(1-t) if i==2 else 0) for i,(x,y) in enumerate(zip(a,b)))
        m.rod(mat,at(k/18),at((k+1)/18),rad,5)


def roofs(m,a,b,d,base,peak,mat):
    """Two roof pitches with end gables, a zinc ridge and a boxed eaves gutter."""
    m.group="Attic"
    for x in (a,b-.4):
        m.prism("OchreWash",[(x,0,base),(x,d,base),(x,d*.5,peak)],[(x+.4,0,base),(x+.4,d,base),(x+.4,d*.5,peak)])
    m.solid(mat,[(a-.18,-.43,base),(b+.18,-.43,base),(b+.18,d*.5,peak),(a-.18,d*.5,peak)],.143)
    m.solid(mat,[(a-.18,d*.5,peak),(b+.18,d*.5,peak),(b+.18,d+.43,base),(a-.18,d+.43,base)],.143)
    m.rod("Lip",(a-.21,d*.5,peak),(b+.21,d*.5,peak),.122,12)
    m.rod("Oxide",(a-.22,-.433,base-.094),(b+.22,-.433,base-.094),.112,12)
    for k in range(math.floor((b-a)/.62)):
        x=a+.26+k*.62
        if mat=="Seam":
            m.rod("Lip",(x,-.43,base),(x,d*.5,peak),.024,6)
        m.box("Lath",x,-.364,base-.207,x+.08,.024,base-.095)


def shell(m,a,b,depth,h,mat,lining=.593):
    m.group="Returns"
    m.box(mat,a,.048,-.21,a+.366,depth,h)
    m.box(mat,b-.366,.048,-.21,b,depth,h)
    m.box(mat,a+.32,depth-.33,-.21,b-.32,depth,h)
    m.box("Void",a+.26,lining,0,b-.26,lining+.17,h)
    m.box("Pitch",a,.22,h-.19,b,depth,h)


def tenement(m,style=None,glaze=pane):
    """Workers' flats. Asymmetric stair light, an enclosed loggia and two iron balconies."""
    r=random.Random(191)
    box,rod=m.box,m.rod
    a,b=-8.65,8.65
    h=13.85
    shell(m,a,b,10.43,h,"OchreWash",4.36 if style else .593)
    m.group="Limewash"
    box("Plinth",a,0,-.26,b,.436,.61)
    box("Concrete",a-.033,-.09,.61,b+.033,.47,.72)
    bays=BAYS
    for i in range(4):
        z=.72+i*3.22
        edge=a
        for j,(x,w) in enumerate(bays):
            if style:
                r=style.windows(i,j)
            stair=j==3
            balcony=j==(style.balcony if style else 1) and i>0
            door=stair and i==0
            if door:
                w=1.84
            sill=z+(.042 if door or balcony or stair else .676)
            top=z+(2.63 if door else 2.01 if stair else 2.51)
            mat="OldPatch" if (i,j) in (style.patch if style else ((1,5),)) else "OchreWash"
            left,right=x-w/2,x+w/2
            box("OchreWash",edge,0,z,left,.434,z+3.22)
            box(mat,left,0,z,right,.433,sill)
            box(mat,left,0,top,right,.433,z+3.22)
            edge=right
            if door:
                box("Void",left,.236,z,right,.43,top)
                for u in (left+.028,x+.012):
                    box(style.paint if style else "Faded",u,.127,z,u+.875,.235,z+2.12,.024)
                    for z0,z1 in ((.12,.74),(.87,1.99)):
                        box("Pane" if z0>.5 else "Petrol",u+.094,.097,z+z0,u+.789,.134,z+z1,.018)
                    for k in range(3):
                        rod("Iron",(u+.21+.23*k,.07,z+.83),(u+.21+.23*k,.07,z+2),.014)
                for u in (x-.113,x+.113):
                    rod("Tin",(u,.018,z+.81),(u,.018,z+1.27),.024)
                pane(m,r,x,z+2.164,w,.43,"Petrol",3,.117,True)
                box("Concrete",left-.46,-1.69,top+.08,right+.46,.11,top+.296,.018)
                box("Lip",left-.51,-1.74,top+.271,right+.51,.16,top+.321)
                for k in range(5):
                    box("Concrete",left-.397,-2.475+.324*k,-.093,right+.397,.136,.15+.15*k,.023)
                for s in (-1,1):
                    u=x+1.184*s
                    rod("Iron",(u,-2.27,1.006),(u,-.91,1.642),.039)
                    rod("Iron",(u,-.91,1.642),(u,0,1.642),.039)
                    for k in range(5):
                        y=-2.27+k*.337
                        rod("Oxide",(u,y,.134+.146*k),(u,y,1.005+.159*k),.019)
                box("Petrol",left-.81,-.069,2.16,left-.29,.046,2.533,.01)
                for u in (left-.772,left-.325):
                    for v in (2.204,2.488):
                        rod("Tin",(u,-.067,v),(u,-.078,v),.015)
                box("Tin",left-.493,-.077,1.66,left-.282,.046,1.95,.009)
                for row in range(4):
                    for column in range(3):
                        xx=left-.447+column*.061
                        zz=1.705+row*.041
                        rod("Iron",(xx,-.077,zz),(xx,-.088,zz),.014)
                for row in range(4):
                    z0=1.863+row*.018
                    box("Iron",left-.45,-.079,z0,left-.31,-.075,z0+.007)
                box("Iron",x-.268,-.44,top-.023,x+.269,-.123,top+.09,.029)
                box("Bulb",x-.217,-.41,top-.059,x+.216,-.142,top-.019,.014)
                for u in (left-.415,right+.35):
                    box("Plinth",u,-2.46,-.062,u+.076,.016,.128)
                    for k in range(1,5):
                        box("Plinth",u,-2.45+.324*k,.117+.15*(k-1),u+.076,.025,.128+.15*k)
                continue
            frame=r.choice(["DirtyWhite","DirtyWhite","OldWood","Lime"]) if not stair else "Petrol"
            glaze(m,r,x,sill,w,top-sill,frame,3 if w>1.8 else 2)
            if not stair:
                box("Sill",left-.137,-.089,top+.044,right+.139,.057,top+.186,.014)
                for k in (left-.118,right):
                    box("Sill",k,-.033,sill+.011,k+.118,.034,top+.056)
            if style and (i,j) in style.condenser:
                u=left+.11
                box("DirtyWhite",u,-.454,sill-.642,u+.855,-.077,sill-.175,.034)
                rod("Char",(u+.31,-.442,sill-.408),(u+.31,-.468,sill-.408),.184,20)
                for k in range(-4,5):
                    xx=u+.31+k*.039
                    rod("Tin",(xx,-.476,sill-.619),(xx,-.476,sill-.19),.008)
                cable(m,(u+.79,-.37,sill-.29),(u+.91,-.034,sill+.089),.544,.024,"Lime")
            if balcony:
                u,v=x-1.44,x+1.44
                box("Concrete",u,-1.201,z-.193,v,.05,z+.012,.017)
                if i in (style.enclosed if style else (2,)):
                    box(style.paint if style else "Faded",u,-1.152,z,v,-1.063,z+.925)
                    for k in range(21):
                        t=u+k*.134
                        box("Petrol",t,-1.19,z,t+.031,-1.149,z+.89)
                    box("DirtyWhite",u,-1.114,z+.93,v,-1.02,z+2.75)
                    for j2 in range(5):
                        t=u+.053+j2*.569
                        box("Reflex" if j2!=3 else "Blind",t,-1.136,z+.998,t+.5,-1.064,z+2.69)
                    for t in (u,v-.078):
                        box("DirtyWhite",t,-1.124,z,t+.078,0,z+2.76)
                    m.solid("Seam",[(u-.1,-1.28,z+2.774),(v+.1,-1.28,z+2.774),(v+.1,0,z+2.944),(u-.1,0,z+2.944)],.06)
                else:
                    for k in range(21):
                        t=u+.06+k*.138
                        rod("Oxide",(t,-1.11,z),(t,-1.11,z+1.05),.017)
                    for hh in (.118,.91,1.055):
                        rod("Iron",(u,-1.11,z+hh),(v,-1.11,z+hh),.028)
                        for xx in (u,v):
                            rod("Iron",(xx,-1.11,z+hh),(xx,.01,z+hh),.027)
                    if not style or r.random()<.62:
                        box("Oxide",x-.73,-1.345,z+.859,x+.41,-1.073,z+1.122,.03)
                        box("Earth",x-.68,-1.3,z+1.12,x+.36,-1.096,z+1.143)
                    else:
                        for k in range(3):
                            u=x-.8+.55*k
                            box(r.choice(["Curtain","Linen","Faded"]),u,-1.15,z+r.uniform(.25,.74),u+.49,-1.072,z+1.103)
        box("OchreWash",edge,0,z,b,.434,z+3.22)
    box("OchreWash",a,0,13.6,b,.49,h)
    for z,w in ((.7,.09),(3.94,.077),(13.41,.154),(13.57,.217)):
        box("Concrete" if z<1 else "Sill",a-.047,-w,z,b+.047,.069,z+.122,.012)
    for x in (-7.22,-3.98,-.68,3.77,6.97):
        box("Iron",x-.57,-.043,.084,x+.57,.01,.497)
        for k in range(9):
            rod("Lip",(x-.51+k*.127,-.067,.079),(x-.51+k*.127,-.067,.519),.013)
    roof=style.roof if style else "Seam"
    if roof=="Flat":
        box("Pitch",a,-.035,h,b,10.5,h+.067)
        for y in (0,10.16):
            box("OchreWash",a,y,h,b,y+.291,h+.68)
            box("Lip",a-.042,y-.069,h+.68,b+.042,y+.36,h+.748)
        for x in (a,b-.24):
            box("OchreWash",x,0,h,x+.24,10.43,h+.68)
        box("OldPatch",-.229,3.512,h,3.56,6.124,h+2.115)
        box("Lip",-.392,3.356,h+2.115,3.72,6.291,h+2.258)
        stacks=((-6.5,3.2,15.06),(5.47,5.36,15.21))
    else:
        roofs(m,a,b,10.43,h,16.57 if roof=="Seam" else 17.82,roof)
        stacks=((-6.5,3.2,16.87),(-1.23,6.44,17.11),(4.27,4.77,17.81))
    if style and style.aerial:
        aerial=style.windows(-1,0)
        pole=aerial.uniform(-4.4,-2.44)
        top=aerial.uniform(18.28,20.76)-(2.32 if roof=="Flat" else 0)
        rod("Iron",(pole,4.04,h),(pole,4.04,top+.1),.041)
        rod("Iron",(pole-1.26,4.04,top),(pole+1.21,4.04,top),.028)
        for j in range(9):
            xx=pole-1.15+j*.289
            rod("Tin",(xx,3.45,top),(xx,4.62,top),.024)
    for x,y,cap in stacks:
        if roof=="Tile":
            cap+=1.12
        z0=h if roof=="Flat" else 14.77
        box("Kiln",x-.65,y-.386,z0,x+.65,y+.386,cap)
        box("Concrete",x-.729,y-.466,cap,x+.729,y+.466,cap+.127)
        for u in (-.34,0,.34):
            rod("Oxide",(x+u,y,cap+.122),(x+u,y,cap+.38),.143,12)
    for x in (a+.279,2.735,b-.278):
        pipe(m,x,h)
    cable(m,(a,-.196,4.66),(b,-.139,4.475),.388,.023)
    cable(m,(a,-.196,4.61),(1.95,-.139,4.48),.76,.013)
    if not style or style.cycle:
        bicycle(m,-2.64,-.402)


def bicycle(m,x,y):
    m.group="Bicycle"
    def p(u,v,w=0):
        return (x+u,y+w+v*.151,v)
    def line(a,b,r=.018,mat="Iron"):
        m.rod(mat,p(*a),p(*b),r)
    for u in (-.546,.546):
        for i in range(36):
            def rim(j,r):
                a=j*math.tau/36
                return (u+math.cos(a)*r,.371+math.sin(a)*r)
            line(rim(i,.338),rim(i+1,.338),.024,"Char")
            line(rim(i,.311),rim(i+1,.311),.012,"Tin")
            if i%2==0:
                line((u,.371,.028*(-1)**(i//2)),rim(i,.31),.003,"Tin")
        line((u,.371,-.072),(u,.371,.072),.024)
    for a,b in (((-.546,.371),(-.041,.317)),((-.546,.371),(-.194,.894)),
                ((-.227,1.018),(-.041,.317)),((-.041,.317),(.361,.849)),
                ((-.194,.894),(.344,.882)),((.546,.371),(.283,1.089))):
        line(a,b,.021,"Petrol")
    line((-.334,1.019),(-.117,1.029),.044,"Char")
    line((.281,1.098,-.283),(.281,1.098,.272),.018,"Tin")
    for s in (-1,1):
        line((.281,1.098,s*.268),(.16,1.092,s*.268),.024)
        line((-.041,.317,s*.079),(-.04+s*.151,.317+s*.107,s*.079),.013,"Tin")
        line((-.04+s*.151,.317+s*.107,s*.079),(-.04+s*.151,.317+s*.107,s*.194),.025)
    line((-.041,.317,.047),(-.041,.317,.063),.099,"Tin")


def works(m):
    """Former tram workshop, sawtooth glazing and corbelled brick pilasters."""
    a,b=-9,9
    box=m.box
    r=random.Random(246)
    shell(m,a,b,16,7.3,"Kiln")
    m.group="Piers"
    box("Plinth",a,0,-.221,b,.47,.63)
    for j in range(5):
        x=a+1.8+3.6*j
        left,right=x-1.282,x+1.282
        gate=j==1
        box("Kiln",x-1.8,0,.63,left,.43,7.3)
        box("Kiln",right,0,.63,x+1.8,.43,7.3)
        box("Kiln",left,0,5.697,right,.43,7.3)
        if gate:
            for u in (left,x+.016):
                box("Oxide",u,-.246,.091,u+1.261,-.186,4.33)
                for k in range(11):
                    box("Iron",u+.106*k,-.264,.146,u+.106*k+.019,-.238,4.312)
                for z in (.18,2.18,4.25):
                    box("Oxide",u,-.306,z,u+1.26,-.235,z+.07)
                m.rod("Oxide",(u,-.281,.24),(u+1.25,-.281,2.17),.049)
            pane(m,r,x,4.38,right-left,1.317,"Iron",6,.226,True)
        else:
            box("Kiln",left,0,.63,right,.428,1.54)
            pane(m,r,x,1.54,right-left,4.157,"Iron",5,.229,True)
            box("SootGlass",left,-.027,3.601,right,.289,3.75)
            if j==4:
                for k in range(6):
                    box("OldWood",left+.417*k,-.023,1.523,left+.417*k+.407,.084,r.uniform(2.29,2.505))
        for k in range(19):
            def p(t,d,y):
                f=t/19
                return (x-1.41+2.82*f,y,5.66+.194*4*f*(1-f)+d)
            def ring(t):
                return [p(t,0,-.094),p(t+.958,0,-.094),p(t+.958,.32,-.094),p(t,.32,-.094)]
            face=ring(k)
            m.prism(r.choice(["Brick","Kiln","Fireclay"]),face,[(x1,.041,z) for x1,_,z in face])
    for i in range(6):
        x=a+3.6*i
        box("Kiln",x-.305,-.217,.41,x+.305,.14,7.689)
        for z,w in ((.143,.412),(.458,.351),(6.52,.387),(6.79,.493),(7.69,.409)):
            box("Concrete" if z<2 else "Brick",x-w,-w+.061,z,x+w,.248,z+.237,.011)
    box("Kiln",a,-.124,7.24,b,.374,7.588)
    for i in range(50):
        x=a+.36*i
        box("Brick",x,-.195,7.03,x+.171,.03,7.25)
    box("Concrete",a-.28,-.223,7.588,b+.28,.46,7.709)
    for i in range(3):
        y=.22+i*5.195
        m.solid("Slate",[(a-.17,y,7.597),(b+.17,y,7.597),(b+.17,y+5.16,9.47),(a-.17,y+5.16,9.47)],.112)
        box("RainGlass",a,y+5.04,7.36,b,y+5.161,9.454)
        for x in (a,b-.232):
            m.prism("Kiln",[(x,y,7.31),(x,y+5.166,7.31),(x,y+5.166,9.432)],
                    [(x+.232,y,7.31),(x+.232,y+5.166,7.31),(x+.232,y+5.166,9.432)])
        for k in range(17):
            x=a+k*1.11
            m.rod("Lip",(x,y,7.603),(x,y+5.161,9.481),.036,6)
    pipe(m,8.46,7.56)
    m.group="Flue"
    for z in (0,8,16,24):
        rad=1.33-z*.03
        def ring(h,s):
            return [(4.3+math.cos(i*math.tau/28)*s,13.1+math.sin(i*math.tau/28)*s,h) for i in range(28)]
        m.prism("Kiln",ring(z,rad),ring(z+8,rad-.24))
        for j in range(4):
            h=z+j*2
            m.prism("Iron",ring(h,rad+.04-.06*j),ring(h+.111,rad+.04-.06*j))
    m.rod("Char",(4.3,13.1,31.84),(4.3,13.1,32.47),.497,24)


def shops(m):
    """Repair shop with a boarded window and a later sheet-metal canopy."""
    r=random.Random(441)
    a,b=-5.69,5.69
    shell(m,a,b,8.26,4.231,"Shop")
    m.group="Shop"
    box=m.box
    box("Plinth",a,0,-.26,b,.287,.492)
    box("Shop",a,0,3.16,b,.478,4.966)
    box("Concrete",a-.07,-.172,4.966,b+.07,.524,5.061,.016)
    for x in (-5.51,-1.18,1.18,5.51):
        box("Shop",x-.177,0,.492,x+.177,.416,3.18)
        box("Plinth",x-.199,-.079,.093,x+.199,.125,.75)
    for x in (-3.35,3.35):
        pane(m,r,x,.516,3.976,2.67,"Petrol",4,.084)
    pane(m,r,0,.518,2.02,2.69,"OldWood",2,.163)
    for k in range(3):
        box("Concrete",-1.38,-1.194+.291*k,-.02,1.38,.23,.171*(k+1),.018)
    for i in range(7):
        left=-5.346+i*.553
        box("OldWood",left,-.023,.503,left+.541,.048,2.22+r.uniform(-.07,.07))
    for z in (.77,1.991):
        box("Lath",-5.291,-.082,z,-1.431,.027,z+.107)
    box("Petrol",-4.896,-.151,3.731,4.896,.036,4.708,.019)
    for x in range(-5,6):
        m.rod("Oxide",(x,0,3.842),(x,-1.32,3.148),.028)
        m.rod("Iron",(x,-1.33,3.124),(x,.028,3.298),.033)
    m.solid("Faded",[(a,-1.373,3.157),(b,-1.373,3.157),(b,0,3.362),(a,0,3.362)],.036)
    for i in range(71):
        x=a+.16*i
        m.rod("Lip",(x,-1.377,3.16),(x,.013,3.379),.023,5)
    box("Faded",a,-1.399,3.006,b,-1.354,3.19)
    m.rod("Iron",(-3.64,4,4.22),(-3.64,4,7.96),.092)
    m.rod("Oxide",(-3.64,4,7.78),(-3.64,4,8.07),.138)
    pipe(m,5.46,4.87)


def ground(m,row=False,tram=False):
    box=m.box
    r=random.Random(21)
    m.group="Pavement"
    box("Gravel",-120,-60,-1,120,50,-.221)
    box("WetRoad",-100,-11.72,-.337,100,-3.38,-.137)
    box("Plinth",-100,-3.47,-.28,100,14,-.052)
    for k in range(-74,75):
        x=k*1.12+r.uniform(-.012,.012)
        z=r.uniform(.002,.02)
        box("Concrete",x,-3.57,-.23,x+1.102,-3.293,z,.019)
        box("Concrete",x,-11.92,-.26,x+1.087,-11.62,z,.019)
        if k%7==2:
            box("Marking",x,-7.56,-.14,x+3.06,-7.448,-.129)
        for j in range(3):
            y=-3.28+j*1.099
            box(r.choice(["Paving","Slab","Slab","Paving","Stone"]),x,y,-.085,x+1.105,y+1.079,r.uniform(-.012,.014),.009)
    for k in range(1):
        x=r.uniform(-21,24)
        y=r.uniform(-10,-4.69)
        m.rod("Iron",(x,y,-.139),(x,y,-.12),.433,24)
        m.rod("Gravel",(x,y,-.124),(x,y,-.112),.37,24)
    for k in range(3200):
        x=r.uniform(-31,32)
        edge=r.choice([0,1,1,1,2])
        y=[r.gauss(-.339,.234),r.gauss(-3.657,.286),r.gauss(-3.12,.14)][edge]
        z=.021 if y>-3.58 else -.131
        w=r.uniform(.014,.107)
        m.solid(r.choice(["Bark","Earth","Leaf","Char","Weed","Core"]),[(x-w,y,z),(x+.12*w,y-.45*w,z+.028),
                (x+w,y,z+.007),(x+.065*w,y+.48*w,z+.017)],.004)
    m.group="Power"
    poles=(-36,-23.42,7.26 if row else 11.63,33.7)
    for x in poles:
        m.rod("Bark",(x,-3.03,-.33),(x+.183,-3.03,9.31),.142,12)
        for z in (7.86,8.71):
            box("Bark",x+.015,-3.97,z,x+.217,-2.069,z+.162)
            for k in (-.736,-.369,.368,.736):
                m.rod("DirtyWhite",(x+.12,-3.03+k,z+.14),(x+.12,-3.03+k,z+.311),.071)
        m.rod("Tin",(x+.146,-3.03,5.88),(x+.146,-4.49,6.44),.045)
        box("Iron",x-.017,-4.99,6.285,x+.32,-4.27,6.492,.064)
        box("Lime",x+.018,-4.883,6.219,x+.282,-4.403,6.293,.026)
    for x,xx in zip(poles,poles[1:]):
        for k in (-.736,-.369,.368,.736):
            cable(m,(x+.12,-3.03+k,8.979),(xx+.12,-3.03+k,8.979),.84+.077*k,.017)
        cable(m,(x+.12,-3.766,8.157),(xx+.12,-3.766,8.157),1.227,.031)
    if row:
        if tram:
            box("Grass",-182,-111,-.36,182,-32,-.047)
            box("Grass",-152,-23,-.36,152,-12,-.047)
        else:
            box("Grass",-120,-64,-.36,120,-12,-.047)
        box("Paving",-120,-14.38,-.084,120,-11.888,-.024)
        for x in (-19.72,0,19.44):
            for k in range(14):
                u=x-1.18+k*.164
                box("OldWood",u,1.072,.034,u+.154,1.167,r.uniform(1.73,1.88))
            for z in (.29,1.37):
                box("Bark",x-1.21,1.01,z,x+1.17,1.09,z+.087)
        return
    m.group="Yard"
    for a,b,y in ((-11.6,-8.71,.16),(8.69,12.61,.33),(-37,-23.03,1.06),(30.69,46,1.54)):
        for k in range(int((b-a)/.181)):
            xx=a+k*.181
            box("OldWood",xx,y,.041,xx+.166,y+.046,r.uniform(1.78,2.02))
        for z in (.27,1.44):
            box("Bark",a,y+.036,z,b,y+.112,z+.143)
