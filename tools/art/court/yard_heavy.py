"""Fictional tank exteriors. One parent carries the complete rotating silhouette."""
from math import pi,tau,radians,sin,cos
import bpy
from pool_army import donor,rollers
from yard_detail import Sheet as Panels
from yard_parts import finish,rail,grab,disk,rim,shell,loft,figure,stencil,badge


def lower(m,wide,heavy):
    team=m.team
    # The long flat shoulders and the cut-back rounded body use separate profiles.
    if wide:
        specs=[(-3.65,1.544,.79,1.53,.91,1.47),(-3.37,1.703,.49,1.621,.86,1.535),
               (-1.22,1.742,.442,1.689,.926,1.587),(1.171,1.759,.455,1.699,.941,1.578),
               (3.462,1.59,.636,1.212,.852,1.161),(3.792,1.344,.884,1.084,.938,1.018)]
    else:
        specs=[(-3.46,1.479,.681,1.45,.836,1.308),(-3.076,1.507,.429,1.508,.741,1.456),
               (-1.871,1.574,.413,1.551,.772,1.443),(1.675,1.566,.427,1.552,.742,1.426),
               (2.916,1.476,.526,1.287,.861,1.186),(3.526,1.228,.864,1.016,.917,.972)]
    shell(m,specs)
    deck=1.699 if wide else 1.553
    for s in (-1,1):
        y=1.81*s
        m.box((-.097,s*1.519,1.226),(6.947,.595,.131),12)
        if wide:
            pts=[(-3.479,1.467,1.169),(-2.756,1.58,1.128),(-1.095,1.621,.974),
                 (1.246,1.61,.951),(2.583,1.425,.914),(3.362,1.274,1.104)]
        else:
            pts=[(-3.303,1.291,1.13),(-2.276,1.332,1.04),(-1.402,1.38,.914),
                 (.024,1.389,.928),(1.645,1.377,.871),(2.66,1.305,.853),(3.22,1.204,1.053)]
        for j,((a,at,ab),(b,bt,bb)) in enumerate(zip(pts,pts[1:])):
            drop=.187 if heavy else 0
            w=y+.043*s
            m.face([(a+.011,w,ab-drop),(b-.011,w,bb-drop),(b-.011,w,bt),(a+.011,w,at)][::-s],
                   12 if j in (0,3) else 0,.176)
            for x,z in ((a+.098,at),(b-.098,bt)):
                m.box((x,w+s*.018,z-.062),(.093,.043,.105),11)
                m.tube((x,w,z-.073),(x,w+.049*s,z-.073),.021,0)
            if j in (1,2,3):
                for k in range(3 if heavy else 2):
                    n=3 if heavy else 2
                    x=a+(k+.5)*(b-a)/n
                    h=(at+bt-ab-bb)/2+drop
                    m.box((x,w+s*.029,(at+bt+ab+bb)/4-.5*drop),((b-a)/n-.018,.055,h-.137),
                          1 if heavy else 0,(s*6,0,0))
        if wide:
            badge(m,-2.224,y+.116*s,1.332,.35)
            stencil(m,{'adc':'417','dsa':'08','psa':'35'}[team],(-1.59,y+.116*s,1.311),s,.242)
        else:
            badge(m,-.932,y+.116*s,1.129,.443)
            for k in range(4):
                x=-3.147+.434*k
                m.box((x,1.53*s,1.415),(.417,.485,.251),2 if k==0 else 1)
            m.box((-.432,1.544*s,1.425),(1.746,.439,.229),13)
        # Individual flexible flaps, latch rods and weighted side runs.
        if team in ('psa','iof') or heavy:
            for i in range(12):
                x=-2.962+.507*i
                h=.294+.052*cos(.66*i)
                m.box((x,1.893*s,.935-h/2),(.488,.048,h),11,(s*6,i%3-1,0),11)
        if team in ('scu','dsa'):
            for z in (.84,1.017,1.187):
                rail(m,[(-3.35,1.797*s,z),(-3.15,2.019*s,z),(.615,2.019*s,z),(.787,1.8*s,z)],.023)
            for j in range(6):
                u=-3.08+.718*j
                rail(m,[(u,1.813*s,1.252),(u,2.018*s,1.252),(u,2.018*s,.832)],.021)
        if wide:
            for i in range(3):
                a=-1.062+i*.747
                m.box((a+.344,1.61*s,1.626),(.716,.259,.045),1)
            for j in range(2):
                rail(m,[(-1.018+i*.214,1.941*s,1.462-.185*sin(pi*i/10)+j*.049) for i in range(11)],.017)
            for u in (-1.021,.052,1.126):
                m.box((u,1.932*s,1.466-.172*(abs(u)<.2)),(.073,.068,.157),11)
        for x in (-3.488,3.308):
            side=1 if x>0 else -1
            m.box((x,1.498*s,1.108),(.147,.644,.558),12,(0,-side*26,0))
            m.box((x+.069*side,1.494*s,.745),(.064,.632,.377),9,(0,-side*12,0),11)
            for u in (-.213,0,.213):
                m.tube((x,1.496*s+u,1.135),(x+side*.087,1.496*s+u,1.135),.023,11)
        for j in range(2):
            x=2.639+j*.245
            m.box((x,1.432*s,1.303),(.196,.252,.161),11)
        m.box((2.946,1.431*s,1.351),(.122,.291,.161),10,edge=11)
        for d in (-.153,.153):
            v=1.435*s+d
            rail(m,[(2.604,v,1.309),(2.666,v,1.502),(3.025,v,1.502),(3.077,v,1.24)],.018)
        for j in range(2):
            x=-2.898+.898*j
            z=(1.653+j*.027) if wide else (1.535+j*.029)
            m.box((x,s*.662,z),(.837,1.188,.044),3,edge=11)
            for i in range(9):
                m.box((x-.356+.089*i,s*.662,z+.033),(.03,1.178,.036),0,(0,24,0))
        m.box((-3.51 if wide else -3.37,s*.717,1.116),(.216,1.037,.478),2)
        x=1.6 if wide else 1.71
        h=1.613 if wide else 1.554
        m.box((x+.677,s*.583,h-.142),(1.236,1.102,.036),0,(0,12,0))
        for k in range(4):
            grab(m,-3.16+k*.773,s*1.337,1.59 if wide else 1.487,.22)
    # Low driver's hatch and small ceramic vision panes.
    x=1.64 if wide else 1.601
    disk(m,x,0,deck-.138,.391,.124,0)
    disk(m,x,0,deck-.017,.348,.041,14)
    for j in range(3):
        m.box((x+.236,(j-1)*.16,deck+.033),(.126,.141,.074),11)
    return deck


def top_shape(m,wide,heavy):
    if wide:
        footprint=[(-2.244,-.892),(-1.623,-1.204),(.411,-1.361),(1.791,-.681),(1.922,-.336),
                   (1.922,.336),(1.791,.681),(.411,1.361),(-1.623,1.204),(-2.244,.892)]
        heights=[(.117,.827,.849),(.298,1.,1.),(.65,.968,.978),(.993,.747,.746)]
    elif heavy:
        footprint=[(-1.924,-.764),(-1.227,-1.226),(.246,-1.479),(1.34,-1.058),(1.753,-.325),
                   (1.753,.325),(1.34,1.058),(.246,1.479),(-1.227,1.226),(-1.924,.764)]
        heights=[(.126,.73,.781),(.322,1.,1.),(.788,.889,.916),(1.044,.681,.718)]
    else:
        footprint=[(1.625*cos(a)-.044,1.289*sin(a)*(1-.122*cos(a))) for a in [tau*j/24 for j in range(24)]]
        heights=[(.117,.71,.742),(.22,.921,.959),(.391,1.,1.),(.554,.93,.93),(.72,.767,.764),(.814,.653,.644)]
    loft(m,[[(x*fx,y*fy,z) for x,y in footprint] for z,fx,fy in heights])
    h=heights[-1][0]
    disk(m,0,0,.022,1.146,.157,0)
    for i in range(28):
        a=tau*i/28
        m.box((1.148*cos(a),1.148*sin(a),.089),(.039,.183,.112),0,(0,0,i*360/28))
    for s in (-1,1):
        if wide:
            for j in range(4):
                a=.476+j*.317
                b=a+.307
                def pt(x,f):
                    return (x-.265*f,s*(1.384-.481*(x-.406)-.216*f),.624+.262*f)
                m.face([pt(a,0),pt(b,0),pt(b,1),pt(a,1)][::-s],1,.046)
            m.box((-.227,s*.982,.923),(.34,.186,.094),3)
        if not wide:
            rail(m,[(-.966,s*.966,.679),(-.803,s*1.07,.773),(.234,s*1.07,.773),(.409,s*.937,.671)],.021)
    for j in range(3):
        u=.62+j*.123
        m.box((u,0,h+.006),(.092,.478,.057),11)
    for s in (-1,1):
        if wide:
            # Faceted shoulders follow the long swept cheeks.
            for i in range(3):
                a=.406+.45*i
                b=a+.447
                def q(x,z):
                    return (x-z*.257,s*(1.398-(x-.406)*.483-z*.22),.31+z)
                m.face([q(a,0),q(b,0),q(b,.481),q(a,.481)][::-s],0,.089)
            for i in range(3):
                x=-1.707+i*.585
                rail(m,[(x,1.128*s,.625),(x,1.332*s,.625),(x,1.332*s,.867)],.021)
            for z in (.622,.756,.863):
                rail(m,[(-2.07,s*1.082,z),(-1.737,s*1.34,z),(-.468,s*1.34,z),(-.331,s*1.192,z)],.018)
        else:
            for i in range(6):
                a=(.248+i*.125)*pi
                x=1.647*cos(a)
                y=1.284*sin(a)
                if heavy:x*=1.113;y*=1.12
                m.box((x-.04,s*y,.461),(.221,.462,.45 if heavy else .333),0,(0,-19,s*a*180/pi))
            for z in (.401,.616):
                rail(m,[(-1.428,1.117*s,z),(-1.931,.772*s,z),(-1.931,0,z)],.023)
            for x,y in ((-1.428,1.117),(-1.921,.776)):
                rail(m,[(x,s*y,.391),(x,s*y,.632)],.02)
        # Pane lips, rail supports and vent slats have separate shadow lines.
        for j in range(4):
            u=(-1.61 if wide else -.941)+.128*j
            m.box((u,.437*s,h-.012),(.049,.655,.083),11,(0,19,0))
        if wide or heavy:
            m.box((-1.39 if wide else -1.092,.422*s,h-.041),(.516,.698,.117),3)
        for i in range(2):
            grab(m,-.141+.409*i,s*.752,h-.028,.187)
    # Corner lockers and a cloth roll stay in the rotating frame.
    if wide:
        m.box((-2.087,0,.576),(.491,1.958,.442),1)
        for k in (-.754,-.241,.241,.754):
            m.box((-2.341,k,.57),(.043,.458,.377),2 if k<0 else 1)
            grab(m,-2.161,k,.771,.16)
    else:
        from depot_parts import Parts
        from depot_gear import canvas
        bag=Parts('edp')
        canvas(bag,(-1.217,-.505,.733),.77,.132)
        return h,bag.finish('Rolled cover',.003)
    return h,None


def hatch(m,x,y,h):
    rim(m,x,y,h-.021,.407,.086)
    disk(m,x,y,h+.058,.349,.027,11)
    for i in range(7):
        a=(i-3)*.493
        u=x+.39*cos(a)
        v=y+.39*sin(a)
        m.box((u,v,h+.079),(.106,.129,.094),11,(0,0,a*180/pi))
        m.box((u+.052*cos(a),v+.052*sin(a),h+.091),(.016,.111,.041),4,(0,0,a*180/pi))


def heavy_model(row):
    team=row['team']
    wide=team in ('adc','psa','dsa')
    heavy=row['design']=='heavy'
    donor_team='adc' if wide else 'edp'
    parts=donor(donor_team,'mbt',team)
    prop=parts['weapon']
    prop.parent=None
    pivot=parts['turret_pivot']
    pivot.parent=None
    lead=row['id'] in ('adc_mbt','edp_mbt')
    if lead:
        from yard_cast import studio
        if team=='edp':
            prop.name='Retired donor'
        deck,h=studio(team,parts,pivot)
    else:
        deck=standard_body(parts,team,wide,heavy)
    x=-.04 if wide else .158
    pivot.location=(x,0,deck+.056)
    return dress(team,pivot,prop,wide,heavy,lead,h if lead else None)


def standard_body(parts,team,wide,heavy):
    bpy.data.objects.remove(parts['hull'],do_unlink=True)
    bpy.data.objects.remove(parts['turret'],do_unlink=True)
    m=Panels(team)
    rollers(m,parts,True)
    for s in (-1,1):
        for i in range(7):
            x=-2.095+(5.77-1.753)*i/6
            m.tube((x,1.653*s,.411),(x,1.721*s,.411),.142,11,20,0)
            for j in range(7):
                a=tau*(j+.06*i)/7
                u=x+.102*cos(a)
                v=.411+.102*sin(a)
                m.tube((u,1.718*s,v),(u,1.738*s,v),.016,11,6)
    deck=lower(m,wide,heavy)
    x=-.04 if wide else .158
    disk(m,x,0,deck-.041,1.227,.104,0)
    finish(m,'Fixed | Lower hull',width=.008)
    return deck


def dress(team,pivot,prop,wide,heavy,lead,h):
    pivot.rotation_mode='XYZ'
    if lead and team=='edp':
        bpy.data.objects.remove(prop,do_unlink=True)
    elif lead:
        from fleet_profile import painted_profile
        from fleet_surface import materials
        from yard_data import models
        row=next(r for r in models() if r['id']=='adc_mbt')
        bpy.data.objects.remove(prop,do_unlink=True)
        painted_profile(row,materials(row),(12,695,306,161,7.36,3.71,1.61),pivot,1.823,5.68,.437,'low')
    else:
        prop.parent=pivot
        from pool_mesh import multiply
        original=prop.data.materials[0].copy()
        prop.data.materials[0]=original
        t=original.node_tree
        base=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED').inputs[0]
        t.links.new(multiply(t,base.links[0].from_socket,(.387,.401,.382)),base)
        prop.location=(1.414,0,.476)
    top=Panels(team)
    if not lead:
        h,bag=top_shape(top,wide,heavy)
        if bag:bag.parent=pivot
    x,y=(-.366,-.394) if wide else (-.248,-.347)
    hatch(top,x,y,h)
    disk(top,.157,.366,h-.028,.298,.068,14)
    grab(top,.158,.362,h+.039)
    finish(top,'Hatch surround' if lead else 'Moving | Upper shell',pivot,.008)
    lid=Panels(team)
    disk(lid,x,y,h+.083,.312,.04,14)
    grab(lid,x,y,h+.121)
    closed=[finish(lid,'Hatch | Shut',pivot)]
    lid=Panels(team)
    lid.tube((x-.40,y,h+.232),(x-.349,y,h+.242),.311,11,32,14)
    lid.box((x-.32,y,h+.106),(.156,.318,.124),0)
    opened=[finish(lid,'Hatch | Raised',pivot)]
    opened+=figure(team,2 if team in ('adc','edp') else 1,(x+.017,y,h-1.206),-22,pivot,True,-13)
    return {o:'closed' for o in closed}|{o:'open' for o in opened}
