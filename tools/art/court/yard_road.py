"""EDP load hauler and two crewed personnel carriers for the prototype factions."""
import math
import bpy
from math import sin,cos,pi,radians,tau
from yard_detail import Sheet as Panels,pressing,aperture
from yard_parts import finish,rail,grab,disk,rim,loft,shell,figure,stencil,badge,material
from pool_truck import running,bed,PACKHORSE_RISE
from pool_mesh import locker
from haul import axles as truck_wheels


def glazing(team):
    glass=material(team,'glass')
    t=glass.node_tree
    add=t.nodes.new
    link=t.links.new
    pane=add('ShaderNodeBsdfTransparent')
    pane.inputs[0].default_value=(.74,.827,.841,1)
    mix=add('ShaderNodeMixShader')
    mix.inputs[0].default_value=.768
    node=next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL')
    link(node.inputs['Surface'].links[0].from_socket,mix.inputs[1])
    link(pane.outputs[0],mix.inputs[2])
    link(mix.outputs[0],node.inputs['Surface'])


def seat(m,x,y,z,turn=0):
    a=radians(turn)
    for u,h,l,w,d,t in [(0,-.192,.329,.373,.388,11),(0,.036,.453,.464,.124,11),
                         (-.249,.36,.115,.477,.708,11),(-.277,.771,.143,.294,.206,11)]:
        m.box((x+u*cos(a),y+u*sin(a),z+h),(l,w,d),t,(0,-7 if u else 0,turn),11)


def pressed_roof(m,back,front,w,z):
    # A rolled, double-curved edge returns to the gutter above the door.
    xmid=(back+front)*.5
    rings=[]
    for over,dz in ((.042,-.039),(.066,-.018),(.068,.004),(.03,.047),
                    (-.029,.083),(-.103,.105),(-.246,.132),(-.537,.149)):
        loop=[]
        for i in range(48):
            a=tau*i/48
            def arc(v):return math.copysign(abs(v)**.284,v)
            loop.append((xmid+((front-back)*.5+over)*arc(cos(a)),(w+over)*arc(sin(a)),z+dz))
        rings.append(loop)
    loft(m,rings)
    for i in range(-3,4):
        y=.222*i
        h=z+.154-.029*(y/.81)**2
        rail(m,[(back+.179,y,z+.09),(back+.335,y,h),(front-.344,y,h),(front-.191,y,z+.089)],.017,0)


def bonnet(m,x):
    sections=[]
    for u,w,h in ((-.07,.915,2.04),(.113,.916,2.038),(.432,.874,2.009),
                  (1.232,.755,1.877),(1.351,.732,1.849),(1.399,.686,1.803)):
        profile=[(0,h),(.53*w,h-.022),(.825*w,h-.052),(.925*w,h-.094),
                 (.984*w,h-.166),(w,h-.24),(w,1.368),(.91*w,1.255)]
        sections.append([(x+u,y,z) for y,z in profile[::-1]]+
                        [(x+u,-y,z) for y,z in profile[1:]])
    loft(m,sections)
    for s in (-1,1):
        rail(m,[(x+u,s*w,z) for u,w,z in ((.02,.855,1.917),(.32,.861,1.865),
                (.935,.785,1.779),(1.268,.739,1.691),(1.381,.718,1.616))],.018,11)
        for i in range(10):
            u=.383+i*.081
            m.box((x+u,s*(.946-u*.134),1.571),(.045,.068,.259),11,(0,-12,0))
        for u in (.233,1.245):
            y=s*(.96-u*.143)
            m.tube((x+u,y,1.489),(x+u,y,1.801),.015,11)
            m.box((x+u,y,1.662),(.053,.054,.062),12)
    rail(m,[(x-.022,0,2.035),(x+.432,0,2.015),(x+1.232,0,1.883),(x+1.381,0,1.843)],.019,0)


def cab(m,back,front,w,floor,roof):
    length=front-back
    x=(back+front)/2
    belt=roof-.688
    slope=.26
    m.box((x,0,floor),(length,2*w,.113),11)
    m.box((back+.032,0,(floor+roof)/2),(.093,2*w,roof-floor),6,edge=11)
    m.box((front-.09,0,(floor+belt)*.5),(.205,2*w,belt-floor),0)
    m.box((front-.334,0,belt-.117),(.425,1.91*w,.206),11,edge=11)
    pressed_roof(m,back,front-slope,w,roof)
    m.box((front-slope+.057,0,roof-.025),(.244,w*2+.141,.054),0,(0,9,0))
    # Gutter lips, ribbed visor, seals and small cast fittings.
    for s in (-1,1):
        rail(m,[(back-.04,s*(w+.047),roof-.036),(front-slope+.044,s*(w+.047),roof-.036)],.017)
        m.box((back+.096,s*(w+.058),roof-.413),(.112,.074,.736),0)
        for i in range(5):
            m.box((back+.106,s*(w+.106),roof-.137-i*.059),(.131,.028,.031),11,(22*s,0,0))
    for s in (-1,1):
        y=s*w
        m.box((x,y,(floor+belt)/2),(length,.077,belt-floor),0)
        pressing(m,back,front,y,belt,floor)
        m.box((back+.12,y,(belt+roof)*.5),(.245,.104,roof-belt),0)
        m.box((back+.293,y,(belt+roof)*.5),(.054,.063,roof-belt),11)
        m.box((x,y,belt-.016),(length,.139,.058),11)
        side=[(back+.213,y,belt),(front,y,belt),(front-slope,y,roof),(back+.213,y,roof)]
        m.poly(side[::-s],4)
        l,r=sorted((.023*s,(w-.024)*s))
        wind=[(front,l,belt),(front,r,belt),(front-slope,r,roof),(front-slope,l,roof)]
        m.poly(wind,4)
        rail(m,wind+[wind[0]],.034)
        rail(m,side+[side[0]],.027)
        m.tube((front,y,belt),(front-slope,y,roof),.066,0)
        u=front-.226
        for h in (.087,.529):
            rail(m,[(u,y,belt+h),(u-.033,y+.281*s,belt+h)],.019)
        m.box((u-.033,y+.274*s,belt+.32),(.071,.232,.421),11,(0,0,-s*17),11)
        m.box((u-.077,y+.268*s,belt+.32),(.021,.211,.395),4,(0,0,-s*17))
        rail(m,[(front+.04,y*.75,belt),(front+.05-slope*.247,y*.501,belt+.165)],.015)
        rail(m,[(front+.05-slope*.247,y*.237,belt+.165),(front+.05-slope*.247,y*.798,belt+.165)],.017)

        badge(m,x+.122,y+s*.124,belt-.291,.281)
        stencil(m,'093',(x+.122,y+s*.124,belt-.471),s,.177)
        for i in (0,1):
            m.box((back+.427,y+s*.033,floor-.082-.206*i),(.631,.243,.063),15,edge=11)
        rail(m,[(back+.077,y*1.02,belt+.241),(back+.077,y*1.119,belt+.212),
                (back+.077,y*1.119,floor+.246),(back+.077,y*1.02,floor+.216)],.022)
        cx=back+.743
        seat(m,cx,s*.566,floor+.401)
        figure(m.team,1 if s<0 else 2,(cx,s*.566,floor-.402),0,None,False,(-17 if s<0 else 4))
    # Visible steering wheel through the cab glass.
    v=back+1.269
    def wheel_point(a):return v-.101*sin(a),-.559+.205*cos(a),belt+.018+.162*sin(a)
    rail(m,[wheel_point(pi*i/12) for i in range(25)],.018)
    for i in range(3):rail(m,[(v,-.559,belt+.018),wheel_point(2*pi*i/3)],.015)
    rail(m,[(v,-.559,belt+.018),(v+.126,-.559,belt-.238)],.044)
    m.box((front-.195,0,floor+.12),(.182,2*w+.022,.226),12)
    bonnet(m,front)
    front+=1.387
    for i in range(20):
        m.box((front+.087,0,1.283+.027*i),(.029,1.236,.012),11)
    m.box((front+.038,0,1.448),(.086,1.279,.771),2,edge=11)
    for j in range(9):m.box((front+.097,.134*(j-4),1.465),(.042,.042,.759),11)
    for s in (-1,1):
        m.box((front+.023,s*.929,1.436),(.251,.399,.284),12)
        m.box((front+.153,s*.929,1.452),(.044,.324,.198),10,edge=11)
        for j in (-1,1):
            m.tube((front+.155,s*.929+j*.086,1.449),(front+.197,s*.929+j*.086,1.449),.071,11,16,10)
        rail(m,[(front+.192,s*1.113,1.253),(front+.192,s*1.113,1.637),
                (front+.192,s*.746,1.637),(front+.192,s*.746,1.253)],.019)
        m.box((front-.599,s*.912,1.314),(1.214,.481,.111),12)
        m.box((front-.359,s*.912,1.246),(.123,.471,.224),11)
        rail(m,[(front-.132,s*.621,1.799),(front-.164,s*.653,1.921),
                (front-1.237,s*.744,2.057),(front-1.297,s*.741,1.988)],.019)
    m.box((front-.134,0,1.202),(.357,2.178,.327),11,edge=11)
    m.box((front+.085,0,1.105),(.269,2.433,.216),12,edge=11)
    for s in (-1,1):
        m.box((front+.213,.665*s,1.093),(.107,.231,.185),9)
        m.tube((front+.277,.609*s,1.157),(front+.277,.721*s,1.157),.028,11)
        m.box((front+.041,1.144*s,1.126),(.482,.187,.231),0,(0,0,-19*s))
        for y in (.38,.859,1.001):
            m.tube((front+.203,s*y,1.124),(front+.241,s*y,1.124),.022,11,6)
    m.box((front+.218,0,1.04),(.049,.488,.133),11)


def drape(m,lo,hi,w,deck):
    # Continuous crown and curved shoulders with gravity sag between bows.
    for s in (-1,1):
        for j in range(4):
            def section(u):
                x=lo+(j+u)*(hi-lo)/4
                sag=sin(u*pi)
                ridge=1.549-sag*(.038+.013*j)
                return [(x,s*(y+.018*sin(3*pi*u)*v),deck+z) for y,z,v in [
                    (w+.059,.328+.045*sag,1),(w+.027,.462,1),(w-.032*sag,1.075,.6),
                    (w-.027-.057*sag,ridge-.296,.27),(w-.137,ridge-.139,0),
                    (w-.349,ridge-.054,0),(.328,ridge,0),(0,ridge+.017,0)]]
            for k in range(12):
                a=k/12
                b=(k+1)/12
                l,r=section(a),section(b)
                for i in range(7):
                    def uv(u,v):
                        return (.06+.88*(1-u if j%2 else u),(.03,.13,.61,.79,.823,.88,.929,.964)[v])
                    m.poly([l[i],r[i],r[i+1],l[i+1]],7,[uv(a,i),uv(b,i),uv(b,i+1),uv(a,i+1)])
            p=section(0)
            rail(m,[(p[0][0],s*(w+.073),deck+.079),*p],.021,11)
        for x in (lo,hi):
            side=section(0 if x==lo else 1)
            m.poly(side+[(x,0,deck+.308)],7)


def freight(row):
    team=row['team']
    m=Panels(team)
    glazing(team)
    front=4.23
    rear=-4.405
    axles=[rear+.93,rear+2.34,3.213]
    running(m,rear,front,axles,1.249,.591,PACKHORSE_RISE,truck_wheels)
    back=.957
    cab(m,back,front-1.387,1.037,1.356,2.871)
    # Connect the steps to the sill, with perforated treads.
    for s in (-1,1):
        for u in (.155,.699):
            rail(m,[(back+u,s*.902,1.338),(back+u,s*1.127,1.338),(back+u,s*1.127,1.051)],.021)
        for i in range(2):
            for k in range(9):
                m.box((back+.212+.052*k,s*1.08,1.309-.206*i),(.021,.149,.02),11)
        x=back-.205
        m.tube((x,s*.954,.84),(x,s*.954,3.033),.072,11)
        m.tube((x,s*.954,2.006),(x,s*.954,2.82),.115,12)
        for z in (2.141,2.657):
            m.tube((x,s*.954,z),(x,s*.954,z+.04),.126,11)
            m.box((back-.107,s*.953,z),(.223,.102,.038),11)
        rail(m,[(x,s*.954,3.026),(x-.083,s*.945,3.133),(x-.176,s*.922,3.148)],.069)
    for s in (-1,1):
        locker(m,-.546,s*1.115,.817,1.408,.677)
        m.box((-.54,.924*s,.824),(1.385,.449,.68),12)
        for x in (-1.072,-.062):
            m.box((x,1.192*s,.813),(.076,.051,.713),11)
    lo,hi=rear+.125,back-.397
    bed(m,lo,hi,1.191,1.442,.447,4)
    for s in (-1,1):
        for j in range(4):
            x=lo+(j+.5)*(hi-lo)/4
            for k in range(3):
                m.box((x,s*1.222,1.567+.118*k),((hi-lo)/4-.083,.037,.051),0)
            for u in (-1,1):
                m.box((x+.419*u,s*1.251,1.469),(.047,.056,.163),11)
        m.box((-.48,1.183*s,.781),(1.147,.093,.547),13)
        rail(m,[(rear-.16,s*1.068,1.41),(rear-.16,s*1.068,.612),(rear-.16,s*.57,.612),(rear-.16,s*.57,1.41)],.031)
        for v in (.57,1.068):rail(m,[(rear-.16,s*v,1.41),(rear+.176,s*v,1.41)],.033)
        for k in range(2):m.tube((rear-.156,s*1.065,.886+k*.276),(rear-.156,s*.573,.886+k*.276),.029)
    m.box((hi,0,2.017),(.08,2.388,1.231),6)
    finish(m,'Hauler | Cab and bed')
    load=Panels(team)
    drape(load,lo,hi,1.182,1.431)
    return {finish(load,'Freight | Tilt'):'load'}


def vehicle(row):
    if row['role']=='logistics':return freight(row)
    return carrier(row)


def ramp(m,back,top,open_gate):
    # A single crew door swings down with the two textured walkways facing up.
    length=top-.881
    a=math.acos(-.818/length) if open_gate else 0
    def plate(d,y,h,dx,dy,dz,t):
        m.box((back+d*cos(a)-h*sin(a),y,.857+h*cos(a)+d*sin(a)),(dx,dy,dz),t,(0,-math.degrees(a),0))
    plate(0,0,length*.5,.124,1.724,length,0)
    for s in (-1,1):
        plate(.067,s*.44,length*.5,.041,.624,length-.123,15)
        plate(-.077,s*.423,length*.5,.039,.777,length-.148,1)
        plate(-.104,s*.681,length*.5,.043,.041,length-.279,0)
        for i in range(11):
            plate(.097,s*.449,.137+i*(length-.211)/11,.022,.618,.033,11)
        plate(-.131,s*.272,length*.41,.061,.046,.338,11)


def carrier(row):
    from patrol_render import light
    team=row['team']
    t=material(team,'glass').node_tree
    glass=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    glass.inputs['Roughness'].default_value=.351
    glass.inputs['Coat Weight'].default_value=.089
    glass.inputs['Specular IOR Level'].default_value=.162
    tall=team=='adc'
    m=Panels(team)
    back=-3.647 if tall else -3.436
    top=2.604 if tall else 2.467
    y0=1.434 if tall else 1.382
    axles=[-2.641,-1.253,.886,2.436] if tall else [-2.381,-.921,.664,2.203]
    truck_wheels(team,axles,1.263,.581)
    m.box((0,0,.636),(6.726,1.955,.348),11)
    m.box(((back+.324)/2,0,.782),(.324-back,2.587,.15),15,edge=11)
    front=3.806 if tall else 3.638
    knee=1.864 if tall else 1.373
    shell(m,[(.256,y0,.497,top,.996,top-.46),
             (knee,y0,.51,top if tall else top-.141,1.133,top-.529),
             (front-.411,1.381,.759,1.62,1.092,1.417),
             (front,1.188,1.004,1.304,1.115,1.226)])
    m.box(((.321+back)/2,0,top-.046),(.321-back,2.189,.11),0)
    m.box((.267,0,1.602),(.127,2.163,1.483),11)
    m.box((.177,.092,1.519),(.082,.893,1.238),1)
    m.box((.118,.092,1.852),(.068,.772,.315),2)
    for s in (-1,1):
        rail(m,[(.167,.486*s,1.049),(.041,.486*s,1.167),(.041,.486*s,2.118),(.167,.486*s,2.166)],.028)
        m.box((-1.698,.321*s,.863),(3.499,.504,.021),15)
    # Scalloped shoulders, recessed cab lights and folded window brow.
    z0=top if tall else top-.141
    grade=(z0-1.62)/(front-.411-knee)
    angle=math.degrees(math.atan(grade))
    for s in (-1,1):
        y=y0*s
        for j in range(2):
            a=knee+(.361 if tall else .543)+j*(.735 if tall else .814)
            b=(.613 if tall else .505)*s
            z=z0-grade*(a-knee)
            if j==1:
                m.box((a,b,z+.018),(.513,.881,.057),1,(0,angle,0))
                for k in (-.342,.342):
                    m.box((a+.154,b+k,z-.007),(.174,.034,.086),11,(0,angle,0))
        m.box((front-.021,s*.656,1.207),(.157,.781,.219),12,(0,38,0))
        rail(m,[(front-.126,s*.897,1.267),(front+.097,s*.921,1.114),
                (front+.097,s*.697,1.114),(front-.126,s*.669,1.267)],.044)
        for j in range(3):
            m.box((front-.431+.082*j,s*.636,1.605-.065*j),(.079,.688,.043),0,(0,38,0))
        m.box((knee-.321,s*1.319,z0-.354),(.62,.099,.27),2,(s*25,0,0))
        for u in (-1,1):
            rail(m,[(knee+u*.094,s*1.19,z0-.21),(knee+.04+u*.094,s*1.675,z0+.038),
                    (knee+.028+u*.094,s*1.675,z0+.334)],.017)
        m.box((knee+.044,s*1.668,z0+.239),(.224,.102,.344),11,(0,0,-s*35),11)
        m.box((knee+.073,s*1.716,z0+.239),(.206,.017,.325),4,(0,0,-s*35))
        for j in range(4):
            u=back+.562+j*.797
            m.box((u,.92*s,1.633),(.756,.063,1.189),1)
        m.box((back+.101,s*1.045,2.043),(.153,.291,.665),0)
        for u in (1.138,1.846):
            rail(m,[(back+.045,s*1.179,u),(back-.174,s*1.179,u),
                    (back-.174,s*1.179,u+.39),(back+.045,s*1.179,u+.39)],.026)
        # Walls and angled returns around an empty passenger compartment.
        x=(back+.34)/2
        m.box((x,s*1.156,1.433),(.34-back,.479,1.185),0)
        m.face([(back,y,top-.566),(.34,y,top-.566),(.34,1.066*s,top),(back,1.066*s,top)][::-s],0,.115)
        m.box((back+.061,1.002*s,(top+.807)/2),(.216,.252,top-.81),12)
        rail(m,[(back-.067,.888*s,.853),(back-.067,.888*s,top-.103),
                (back-.085,0,top-.103)],.035,11)
        m.box((back+.046,0,top-.083),(.237,1.863,.121),0)
        for i in range(4):
            x=back+.582+i*.796
            seat(m,x,s*.748,1.228,-s*90)
            if i in (1,3):
                figure(team,(i+(s>0))%3,(x,s*.736,.45),-s*90,None,False,(-32 if i==1 else 11)*s,True)
            rail(m,[(x,s*.863,top-.092),(x,s*.863,top-.224),(x+.215,s*.863,top-.224),
                    (x+.215,s*.863,top-.092)],.016)
        rail(m,[(back+.211,s*.612,top-.151),(.168,s*.612,top-.151)],.031,0)
        m.box((back+.426,s*.398,top-.127),(.527,.151,.036),11)
        # Fenders rise over each of the four articulated wheel pairs.
        for x in axles:
            m.tube((x,-1.252,.581),(x,1.252,.581),.107,11)
            pts=[(x-.741,.729),(x-.534,1.112),(x-.361,1.266),(x+.359,1.266),
                 (x+.562,1.104),(x+.731,.762)]
            for (a,z),(b,t) in zip(pts,pts[1:]):
                m.face([(a,s*1.025,z),(b,s*1.025,t),(b,s*1.559,t),(a,s*1.559,z)][::s],12,.074)
            rail(m,[(u,s*1.562,z) for u,z in pts],.021)
        m.box((-.107,1.312*s,1.358),(6.495,.441,.197),12)
        m.box((axles[0]-.692,1.285*s,.622),(.069,.522,.754),9,(0,9,0))
        if tall:
            for j in range(5):
                x=back+.559+j*1.123
                aperture(m,x,1.396*s,1.682,1.073,.544,.113,.085,11,0)
                grab(m,x,1.471*s,1.943,.312)
                for k in (-.41,.41):
                    m.box((x+k,s*1.51,1.826),(.074,.062,.206),11)
                    m.tube((x+k,s*1.532,1.912),(x+k,s*1.561,1.912),.036,0,8)
                if j<3:
                    m.box((x,1.343*s,2.221),(.943,.154,.31),1,(s*27,0,0))
                    for k in (-1,1):m.box((x+.338*k,1.432*s,2.222),(.056,.049,.353),11,(s*27,0,0))
            locker(m,-.127,s*1.403,.918,.693,.651)
            badge(m,-3.09,s*1.519,1.72,.406)
            stencil(m,'281',(-1.967,s*1.521,1.702),s,.214)
        else:
            for i in range(3):
                u=-2.708+1.726*i
                aperture(m,u,s*1.39,1.694,1.669,.538,.096,.108,11,0)
                for k in range(4):
                    x=u+(k-1.5)*.359
                    m.box((x,s*1.497,1.644),(.292,.044,.269),1)
                    m.tube((x-.134,s*1.522,1.805),(x+.134,s*1.522,1.805),.024,11)
            for j in range(3):
                locker(m,-2.956+j*.812,s*1.367,2.087,.785,.407)
            rail(m,[(-3.33,1.207*s,2.206),(-3.33,1.361*s,2.348),(-.929,1.361*s,2.348),(-.929,1.207*s,2.214)],.028)
            badge(m,.746,s*1.491,1.871,.512)
        m.box((front-.736,s*1.254,1.493),(.468,.364,.191),0)
        m.box((front-.482,s*1.254,1.486),(.051,.313,.169),10,edge=11)
        rail(m,[(front-.978,s*1.397,1.443),(front-.893,s*1.397,1.668),
                (front-.459,s*1.397,1.668),(front-.456,s*1.397,1.376)],.021)
        m.box((back-.071,s*1.123,1.433),(.134,.246,.213),10,edge=11)
        for u in (-2.628,-1.454):
            m.box((u,.498*s,top+.042),(.977,.84,.092),14)
            grab(m,u-.094,.767*s,top+.083)
        light((-1.773,s*.321,top-.303),(-1.773,s*.541,1.25),.474,12.19,(1,.893,.763))
    light((back-.903,0,1.91),(-1.633,0,1.255),.831,16.,(.76,.844,1))
    # Passengers remain below the closed roof in both ramp poses.
    hx=.326 if tall else -.146
    disk(m,hx,-.444,top-.051,.373,.092,14)
    disk(m,1.235 if tall else .853,-.393,top-.104,.339,.141,14)
    disk(m,.274,.408,top-.052,.464,.14,0)
    from fleet_surface import Panel,materials
    from fleet_design import ROAD
    from fleet_cab import frame
    from fleet_finish import field_coat
    field_coat(material(team,'paint'),20)
    trim=Panel(row,materials(row),ROAD[row['id']])
    pane=trim.mat[7].node_tree
    bs=next(n for n in pane.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Specular IOR Level'].default_value=.051
    bs.inputs['Metallic'].default_value=.078
    bs.inputs['Coat Weight'].default_value=0
    for side in (-1,1):
        def pt(u,v):
            x=knee+.105+u
            return (x,side*v,z0-grade*(x-knee)+.047)
        frame(trim,pt,(.48,0,.89),[(0,.029),(.558,.029),(.558,1.079),(0,.981)],
              [(.074,.108),(.487,.116),(.487,.621),(.464,.976),(.071,.897),(.063,.471)],.057)
        for i in (0,.558):
            for v in (.17,.368,.631,.881):
                x,y,z=pt(i,v)
                trim.bolt(x,y,z,.013)
        for v in (.167,.817):
            trim.line([pt(.528,v),pt(.712,v),pt(.792,v)],.017,16)
        for u in (-2.628,-1.454):
            lip=[(u+x,.498*side+v,top+.099) for x,v in
                 [(-.418,-.264),(-.322,-.352),(.381,-.352),(.425,-.272),(.425,.301),(.358,.351),(-.418,.351)]]
            trim.sheet(lip,(0,0,-.024),1,False)
            trim.line(lip+[lip[0]],.009)
            for k in range(2):
                ax=u-.369+k*.711
                trim.tube((ax-.071,side*.117,top+.121),(ax+.079,side*.117,top+.121),.026,2)
            for v in (.179,.811):trim.bolt(u+.369,side*v,top+.103,.015)
        trim.line([(knee-.211,side*.982,z0-.012),(knee+.043,side*.982,z0+.037),
                   (front-.446,side*.979,1.684),(front-.101,side*.934,1.433)],.026,16)
        for i in range(3):
            trim.tube((front-.174,side*(.793+.098*i),1.519),(front-.089,side*(.793+.098*i),1.519),.049,6,n=16)
        for u in (.051,.921):
            yy=-.426 if side<0 else .479
            if side>0:continue
            centre=(.326 if tall else -.146) if u<.1 else (1.235 if tall else .853)
            for j in range(14):
                ang=tau*j/14
                trim.bolt(centre+.306*cos(ang),yy+.306*sin(ang),top+.044,.016)
            trim.handle(centre,yy,top+.044,.124)
        for i in range(5):
            x=-3.174+.713*i
            a=[(x+u,v*side,z) for u,v,z in
               [(0,1.033,top+.008),(.678,1.033,top+.008),(.678,1.283,top-.264),(0,1.283,top-.264)]]
            trim.sheet(a,(0,-side*.075,-.04),1,False)
            for u in (.091,.586):
                trim.bolt(x+u,side*1.084,top-.047,.017)
            trim.line([a[0],a[1]],.017,2)
        for i in range(6):
            x=knee+.787+.083*i
            if x>front-.498:continue
            z=z0-grade*(x-knee)
            trim.line([(x,side*(.123+j*.713),z+.095) for j in range(2)],.017,16)
        for i in range(3):
            x=front-.273+i*.079
            z=1.62-(x-front+.411)*.763
            trim.line([(x,0,z+.017),(x,side*1.047,z+.017)],.017,16)
    trim.finish('Cab trim')
    pivot=bpy.data.objects.new('turret_pivot',None)
    bpy.context.scene.collection.objects.link(pivot)
    pivot.location=(.274,.408,top+.112)
    # Low travelling roof pod with a recessed lid and a raised brow.
    shell_top=Panel(row,trim.mat,ROAD[row['id']])
    shell_top.tube((0,0,-.019),(0,0,.074),.417,16,n=40)
    rings=[]
    for dz,scale in ((.048,.834),(.107,1),(.211,1),(.323,.761),(.342,.694)):
        outline=[(x*scale,y*scale,dz) for x,y in [(-.538,-.292),(-.297,-.405),(.245,-.405),
                 (.499,-.287),(.522,.18),(.368,.376),(-.383,.376),(-.538,.206)]]
        if rings:
            a=rings[-1]
            for j in range(8):
                shell_top.poly([a[j-1],a[j],outline[j],outline[j-1]],kind=16 if dz<.156 else 1)
        rings.append(outline)
    shell_top.poly(outline,kind=1)
    shell_top.tube((-.082,0,.308),(-.082,0,.369),.247,2,n=32)
    shell_top.tube((-.082,0,.369),(-.082,0,.392),.232,1,n=32)
    shell_top.handle(-.082,.016,.388,.095)
    for j in range(8):
        a,b=rings[1][j-1],rings[1][j]
        q=[tuple((1-t)*u*1.012+t*v*1.012 for u,v in zip(a,b)) for t in (.172,.828)]
        shell_top.sheet([(u,v,d) for (u,v,_),d in ((q[0],.135),(q[1],.135),(q[1],.192),(q[0],.192))],(0,0,-.015),7,False)
    shell_top.finish('Moving | Upper shell').parent=pivot
    body=finish(m,'Personnel compartment')
    # Reproject the large planes onto the same faction paint as their return edges.
    mesh=body.data
    main=m.kinds.index('paint')
    mesh.materials[main]=trim.mat[20]
    for face in mesh.polygons:
        if face.material_index!=main:continue
        axis=max(range(3),key=lambda i:abs(face.normal[i]))
        for i in face.loop_indices:
            x,y,z=mesh.vertices[mesh.loops[i].vertex_index].co
            a,b=(x,y) if axis==2 else ((x,z-1.59) if axis==1 else (y,z-1.59))
            mesh.uv_layers.active.data[i].uv=((.25 if tall else .75)+a*.059,.833-b*.064)
    states={}
    for down in (False,True):
        gate=Panels(team)
        ramp(gate,back-.112,top-.055,down)
        states[finish(gate,'Ramp | '+('Open' if down else 'Shut'))]='down' if down else 'up'
    return states
