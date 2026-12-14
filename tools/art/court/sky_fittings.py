"""Glazing, joinery and individual alterations for the courtyard blocks."""
import math


def casement(m,p,key,rect,use):
    a,b,z,h=rect
    rng=p.roll(key+"/glass")
    # Frames cross in front of the glazing. Leave the backing in the reveal.
    frame="DirtyWhite" if rng.random()<.76 else "Dust" if rng.random()<.62 else "Oxide"
    m.face(frame,a,b,.163,z,h)
    middle=.5*(a+b)
    width=b-a
    cuts=[a,b]
    if use!="P":
        cuts=[a,a+width*.37,b] if use in ("K","H") else [a,a+width*.31,b-width*.35,b]
    material=rng.choice(("RainGlass","RainGlass","RainGlass","Smoke"))
    bottom=z+.077
    top=h-.077
    # Each household has its own curtains, blinds, and occasional tilted light.
    blinds=p.roll(key+"/blinds")
    blind=blinds.uniform(.13,.72) if use in ("K","W") and blinds.random()<.27 else 0
    for j,(x,y) in enumerate(zip(cuts,cuts[1:])):
        left=x+(.067 if x==a else .029)
        right=y-(.067 if y==b else .029)
        low=bottom
        if use in ("R","L") and j:
            low=z+.78
        m.face(material,left,right,.14,low,top)
        if blind and (j or blinds.random()<.76):
            k=top-(top-low)*blind
            m.face(blinds.choice(("Linen","DirtyWhite","Dust")),left,right,.132,k,top)
            m.face("Iron",left,right,.123,k,k+.028)
        elif use=="W" and j==0 and blinds.random()<.23:
            m.face("Linen",left,left+(right-left)*.46,.128,low,top)
        if j and rng.random()<.074:
            # A casement ajar, attached along a continuous vertical hinge.
            m.quad("Iron",[(left,.125,low),(right,-.129,low),(right,-.129,top),(left,.125,top)])
            m.box(frame,right-.041,-.156,low,right,-.108,top)
        if use=="H" or p.brick:
            m.face(frame,left,right,.106,top-.445,top-.397)
    if use not in ("R","L"):
        m.box("Lip",a-.078,-.123,z-.049,b+.078,.178,z+.015)
        if use!="P":
            # A pair of projecting stiles breaks the flush surface of the frame.
            for u in cuts[1:-1]:
                m.box(frame,u-.026,.085,z+.018,u+.026,.152,h-.037)
            if use=="W" and blinds.random()<.14:
                u=middle+blinds.uniform(-.24,.24)
                m.box("Iron",u-.424,-.21,z+.014,u+.424,.091,z+.173)
                m.box("Oxide",u-.443,-.23,z+.162,u+.443,.098,z+.197)
                for i in range(8):
                    v=u+blinds.uniform(-.37,.37)
                    m.rod("Iron",(v,-.125,z+.19),(v+blinds.uniform(-.105,.12),-.112,
                          z+blinds.uniform(.217,.45)),.012,4)
    if use=="H":
        m.box("Iron",a-.07,-.117,h-.01,b+.07,.134,h+.078)
    if use in ("R","L"):
        m.box(frame,cuts[1]-.021,.079,z,cuts[1]+.021,.129,h)


def door(m,p,x,z,h,width):
    b=m.box
    d=width*.5
    m.face("Iron",x-d,x+d,.135,z,h)
    for s in (-1,1):
        u=x+s*width*.25
        w=d*.5-.083
        m.face(p.accent,u-w,u+w,.101,z+.076,h-.462)
        m.face("Smoke",u-w+.072,u+w-.072,.084,z+.801,h-.53)
        b("Lip",x+s*.11-.024,.02,z+.94,x+s*.11+.024,.087,z+1.28)
    m.face("RainGlass",x-d+.06,x+d-.06,.104,h-.38,h-.067)
    b("Base",x-1.3,-1.405,h+.04,x+1.3,.19,h+.22,.021)
    b(p.accent,x-1.314,-1.43,h+.128,x+1.314,-1.402,h+.238)
    for i in range(3):
        b("Base" if i<2 else "Plinth",x-1.21,-1.97+.33*i,.025,x+1.21,.18,z-(2-i)*.152)
    for s in (-1,1):
        u=x+s*1.096
        m.rod("Iron",(u,-.132,h-.512),(u,-1.22,h+.046),.046,6)
        b("Iron",u-.024,-1.29,z,u+.024,-1.23,z+.81)
        b("Iron",u-.024,-.2,z,u+.024,-.14,z+.81)
        b("Iron",u-.024,-1.32,z+.8,u+.024,-.096,z+.853)


def hatch(m,x,h):
    m.box("Linen",x-.37,-.399,h,x+.37,-.045,h+.457,.013)
    m.box("DirtyWhite",x-.38,-.412,h+.441,x+.38,-.029,h+.479)
    z=h+.222
    u=x-.106
    m.rod("Iron",(u,-.395,z),(u,-.414,z),.194,20)
    m.rod("Dust",(u,-.413,z),(u,-.438,z),.055,10)
    for i in range(-6,7):
        dx=math.sqrt(.19**2-(i*.028)**2)
        m.face("Linen",u-dx,u+dx,-.433,z+i*.028-.005,z+i*.028+.005)
    for i in range(-2,3):
        dz=math.sqrt(.18**2-(i*.068)**2)
        u1=u+i*.068
        m.face("Linen",u1-.005,u1+.005,-.431,z-dz,z+dz)
    m.face("Dust",x+.152,x+.161,-.406,h+.016,h+.431)
    m.face("Faded",x+.197,x+.313,-.406,h+.298,h+.37)
    for i in range(5):
        m.face("Dust",x+.194,x+.317,-.407,h+.071+i*.031,h+.085+i*.031)
    for start,end in (((.358,.169),(.469,.117)),((.469,.117),(.482,.374)),((.482,.374),(.552,.449))):
        m.rod("Linen",(x+start[0],-.207,h+start[1]),(x+end[0],-.207,h+end[1]),.025,6)
    m.rod("Linen",(x+.552,-.207,h+.449),(x+.552,.018,h+.449),.025,6)
    for s in (-1,1):
        u=x+s*.26
        m.box("Iron",u-.026,-.379,h-.042,u+.026,.02,h)
        m.rod("Iron",(u,-.286,h-.038),(u,.017,h-.211),.022,5)


def downpipe(m,x,z,base):
    m.rod("Iron",(x,-.117,base+.27),(x,-.117,z),.064,7)
    m.rod("Iron",(x,-.117,base+.27),(x,-.307,base+.144),.064,7)
    for i in range(int((z-base)/3)):
        h=base+.45+i*3
        m.box("Oxide",x-.073,-.19,h,x+.073,.032,h+.066)


def loggia(m,p,key,x,span,z,ceiling,narrow,top):
    b=m.box
    r=p.roll(key+"/balcony")
    width=2.21 if narrow else span-.31
    a=x-width/2
    d=x+width/2
    front=-.82 if narrow else -1.224
    floor=z+.027
    b("Plinth",a,front,z-.147,d,.132,floor)
    b("Lip",a-.017,front-.024,z-.047,d+.017,front+.083,floor+.005)
    if top:
        b("Base",a,front,ceiling-.139,d,.048,ceiling+.021)
    screen=r.choice(("Faded","Dust",p.accent,"Linen","Oxide"))
    enclosed=not narrow and r.random()<(.72 if p.name=="Crown" else .53)
    railing=narrow or (not enclosed and r.random()<.45)
    h=floor+1.038
    bar="Iron" if railing else "DirtyWhite"
    for end in (a,d-.081):
        b("Iron" if railing else "Base",end,front,floor,end+.081,.009,
          h if railing else ceiling-.147)
    if railing:
        for i in range(12):
            post=a+.088+(width-.207)*i/11
            b("Iron",post,front,floor,post+.027,front+.038,h)
        if r.random()<.49:
            b(screen,x-.847,front-.024,floor+.12,x+.847,front+.009,h-.117)
    else:
        b(screen,a+.075,front,floor,d-.075,front+.097,h)
        for i in range(1,4):
            u=a+width*i/4
            m.face("Dust",u-.018,u+.018,front-.012,floor,h)
    b(bar,a,front-.038,h-.054,d,front+.107,h+.027)
    if enclosed:
        divisions=r.choice((3,4,5))
        b(bar,a+.07,front+.138,h,d-.07,front+.189,ceiling-.142)
        for j in range(divisions):
            left=a+.109+(width-.218)*j/divisions
            end=left+(width-.218)/divisions
            m.face("Smoke" if r.random()<.55 else "RainGlass",left+.027,end-.027,front+.103,
                   h+.061,ceiling-.219)
            if j:
                b(bar,left-.024,front+.066,h,left+.024,front+.137,ceiling-.149)
            if r.random()<.23:
                m.face("Linen",left+.04,end-.04,front+.064,h+.05,ceiling-.382)
    elif r.random()<.41:
        # A rusting planter, the frame and a projecting lip.
        b("Oxide",a+.215,front-.203,h-.158,a+1.09,front+.07,h+.044)
        b("Iron",a+.184,front-.221,h+.03,a+1.115,front+.073,h+.076)
    elif not narrow:
        # Cloth folded over the line. Vary sag and lengths by household.
        h=ceiling-.51
        m.rod("Iron",(a+.038,front+.211,h),(d-.038,front+.211,h),.011,5)
        for j in range(r.randint(1,3)):
            u=a+.196+j*.691
            low=h-r.uniform(.54,1.22)
            mat=r.choice(("Petrol","DirtyWhite","Dust","Oxide"))
            m.quad(mat,[(u-.065,front+.216,low),(u+.51,front+.285,low+.069),
                        (u+.56,front+.211,h+.01),(u,front+.211,h+.01)])
