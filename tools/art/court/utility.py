"""ADC survey wagon. Broad shoulder, split screen, square hood and canvas cargo canopy."""
import math

SURFACES = {
    "Khaki": ("Concrete048", 1.52, (.64,.525,.338), .72, .12),
    "Flax": ("Concrete048", 1.37, (.84,.708,.494), .69, .17),
    "Tarp": ("Plaster007", 1.25, (.33,.31,.198), .99, 0),
    "Tyre": ("Concrete042A", 1.3, (.095,.087,.08), .93, 0),
    "Gasket": (None, 1, (.013,.015,.014), .58, 0),
    "Cab": (None, 1, (.027,.049,.058), .106, .54),
    "Blue": (None, 1, (.029,.158,.58), .59, .14),
    "Stop": (None, 1, (.42,.015,.009), .25, .21),
    "Turn": (None, 1, (.66,.172,.014), .27, .21),
    "Lens": (None, 1, (.58,.54,.424), .16, .53),
}


def wheel(m,s,y):
    """Rounded tyre shoulders with independent tread lugs and recessed steel dish."""
    m.group = ("Port" if s < 0 else "Starboard") + ("Fore" if y < 0 else "Aft")
    z = .46
    def cylinder(mat, x1,x2,r):
        m.rod(mat,(s*x1,y,z),(s*x2,y,z),r,32)
    cylinder("Tyre",.763,1.067,.422)
    cylinder("Gasket",1.063,1.075,.311)
    cylinder("Khaki",1.073,1.088,.277)
    cylinder("Iron",1.086,1.091,.241)
    cylinder("Flax",1.089,1.106,.185)
    cylinder("Khaki",1.103,1.14,.098)
    for i in range(10):
        a = i*math.tau/10
        for mat,rad,r,depth in (("Gasket",.206,.029,1.096),("Iron",.133,.016,1.121)):
            u,v = y+math.cos(a)*rad,z+math.sin(a)*rad
            m.rod(mat,(s*1.085,u,v),(s*depth,u,v),r,8)
    for i in range(32):
        a = i*math.tau/32
        for j in (0,1):
            def lug(x):
                def point(t,r):
                    return s*x, y+r*math.cos(t), z+r*math.sin(t)
                t = a + .054*j + (.058 if x==.915 else 0)
                vs = [point(t-.074,.41),point(t-.074,.458),point(t+.074,.458),point(t+.074,.41)]
                return vs if s==1 else vs[::-1]
            m.prism("Tyre",lug((.768,.915)[j]),lug((.915,1.062)[j]))


def wagon(m):
    box,rod = m.box,m.rod
    m.group = "Chassis"
    box("Gasket",-.73,-2.26,.39,.73,2.29,.9,.05)
    for y in (-1.56,1.57):
        rod("Iron",(-.98,y,.475),(.98,y,.475),.135)
        for s in (-1,1):
            wheel(m,s,y)
    m.group = "Coachwork"
    box("Khaki",-.97,-.98,.59,.97,1.0,1.41,.045)
    box("Khaki",-.966,-2.324,1.019,.966,2.325,1.34,.042)
    box("Khaki",-.941,-2.38,.69,.941,-2.105,1.164,.032)
    box("Khaki",-.95,2.125,.65,.95,2.461,1.29,.036)
    box("Iron",-1.048,-2.488,.565,1.048,-2.286,.777,.046)
    box("Iron",-1.044,2.312,.53,1.044,2.53,.704,.035)
    box("Gasket",-.547,-2.397,.802,.547,-2.373,1.225,.009)
    box("Gasket",-.246,-2.503,.586,.246,-2.486,.734,.006)
    box("Lime",-.224,-2.508,.603,.224,-2.498,.718)
    for i in range(7):
        x=-.188+.057*i
        box("Iron",x,-2.511,.628,x+.023,-2.507,.694)
    for i in range(-7,8):
        x = i*.068
        box("Khaki",x-.012,-2.419,.813,x+.012,-2.39,1.211,.008)
    # Sloping hood and short scuttle panel.
    m.solid("Flax",[(-.895,-2.354,1.278),(.895,-2.354,1.278),(.937,-.852,1.459),(-.937,-.852,1.459)],.121,.024)
    for s in (-1,1):
        u = s*.735
        rod("Gasket",(u,-2.37,1.005),(u,-2.41,1.005),.167,20)
        rod("Lens",(u,-2.41,1.005),(u,-2.426,1.005),.126,20)
        rod("Turn",(s*.891,-2.38,1.167),(s*.891,-2.406,1.167),.046,10)
        box("Gasket",u-.077,-2.50,.608,u+.077,-2.479,.72)
        for x in (u-.05,u+.05):
            rod("Iron",(x,-2.427,.84),(x,-2.427,1.171),.012)
        for i in range(6):
            x = s*(.49+i*.043)
            box("Iron",x-.013,-1.195,1.414,x+.013,-1.014,1.449)
    # Closed cabin swept through five stations along the wheelbase.
    def section(y,w,z):
        return [(-.951,y,1.29),(-w,y,z),(w,y,z),(.951,y,1.29)]
    profiles = [section(-.907,.934,1.461),section(-.507,.849,2.135),
                section(.91,.849,2.135),section(.98,.86,2.026)]
    for a,b in zip(profiles,profiles[1:]):
        m.prism("Khaki",a,b)
    box("Flax",-.91,-.586,2.11,.91,1.022,2.209,.043)
    m.group = "Glazing"
    for s in (-1,1):
        a,b = sorted([.031*s,.806*s])
        def screen(y):
            return [(a,-.93+y,1.463),(a,-.554+y,2.09),(b,-.554+y,2.09),(b,-.93+y,1.463)]
        m.prism("Cab",screen(0),screen(.025))
        rod("Gasket",(a+.058,-.95,1.459),(b-.065,-.89,1.568),.014)
        rod("Gasket",(a+.18,-.95,1.465),(b-.19,-.89,1.544),.011)
        # Door seams, pillars, glass and wing mirrors.
        def panel(mat,x,points,depth):
            def wall(h):
                ring = [(s*(h-.125*(z-1.41)),y,z) for y,z in points]
                return ring if s>0 else ring[::-1]
            m.prism(mat,wall(x),wall(x+depth))
        for y in (-.858,.039):
            def side(mat, inset, depth):
                y0,y1 = y+inset,y+.862-inset
                a = .29 if y<0 else 0
                panel(mat,.955+depth,[(y0,1.442+inset),(y1,1.442+inset),
                                      (y1,2.092-inset),(y0+a,2.092-inset)],.012)
            side("Gasket",.012,0)
            side("Cab",.047,.012)
            x = .975*s
            box("Iron",x-.01,y,.712,x+.01,y+.867,1.417)
            box("Khaki",x-.014,y+.012,.725,x+.014,y+.856,1.402,.008)
            box("Gasket",x-.031,y+.612,1.293,x+.031,y+.789,1.336,.007)
            box("Flax",x-.018,y+.073,.84,x+.018,y+.788,.893)
            for z in (.907,1.283):
                box("Flax",x-.023,y-.033,z,x+.023,y+.073,z+.065)
        x = s*.999
        box("Blue",x-.012,-.567,1.037,x+.012,-.352,1.252)
        box("Iron",x-.094,-.955,.488,x+.094,.967,.558,.014)
        rod("Iron",(s*.922,-.77,1.445),(s*1.181,-.734,1.63),.023)
        box("Gasket",s*1.167-.073,-.769,1.613,s*1.167+.073,-.689,1.854,.024)
        m.group = "Wheel arches"
        for y in (-1.56,1.57):
            points = [(-.685,.664),(-.45,1.031),(-.35,1.087),(.34,1.087),(.46,1.03),(.682,.671)]
            for (a,b),(c,d) in zip(points,points[1:]):
                lo,hi = sorted((s*.84,s*1.119))
                m.solid("Khaki",[(lo,y+a,b),(hi,y+a,b),(hi,y+c,d),(lo,y+c,d)],.081,.012)
            box("Gasket",s*.938-.14,y+.581,.184,s*.938+.14,y+.62,.644)
    m.group = "Canvas canopy"
    box("Khaki",-.975,.985,1.017,.975,2.466,1.455,.018)
    for s in (-1,1):
        for z in (.791,1.036):
            box("Stop" if z<1 else "Turn",.81*s-.082,2.45,z,.81*s+.082,2.478,z+.135,.008)
        for x in (s*.37,s*.64):
            rod("Iron",(x,2.465,1.35),(x,2.465,1.74),.018)
    def hoop(y,w,h):
        return [(-w,y,1.413),(-w*.973,y,h-.149),(-.782,y,h),(.782,y,h),
                (w*.973,y,h-.149),(w,y,1.413)]
    for k in range(4):
        y = 1.026+k*.354
        a = hoop(y,.955,2.103)
        mid = hoop(y+.18,.929,2.067)
        m.prism("Tarp",a,mid)
        m.prism("Tarp",mid,hoop(y+.354,.955,2.103))
        pts = hoop(y,.96,2.11)
        for b,c in zip(pts,pts[1:]):
            rod("Flax",b,c,.018)
    box("Gasket",-.55,2.437,1.608,.55,2.46,1.958,.008)
    box("Cab",-.504,2.455,1.645,.504,2.472,1.919)
    for x in (-.65,.65):
        rod("Iron",(x,2.493,.51),(x,2.493,.99),.019)
    for z in (.57,.781,.94):
        rod("Iron",(-.65,2.493,z),(.65,2.493,z),.023)
    m.group = "Roof rack"
    for x in (-.761,.761):
        for y in (-.376,.342,.896):
            rod("Iron",(x,y,2.177),(x,y,2.334),.022)
        rod("Iron",(x,-.398,2.332),(x,.938,2.332),.024)
    for i in range(7):
        y = -.354+i*.201
        rod("Iron",(-.76,y,2.244),(.76,y,2.244),.022)
    for x,y in ((-.401,.249),(.134,.428)):
        box("Tarp",x-.229,y-.39,2.26,x+.229,y+.39,2.484,.038)
        box("Khaki",x-.244,y-.4,2.454,x+.244,y+.4,2.513,.018)
        for t in (-.243,.243):
            box("Gasket",x-.237,y+t,2.512,x+.237,y+t+.042,2.526)
    rod("Khaki",(.55,-.351,2.374),(.55,.821,2.374),.127,12)
    for y in (-.179,.623):
        rod("Iron",(.55,y,2.374),(.55,y+.045,2.374),.134,12)
