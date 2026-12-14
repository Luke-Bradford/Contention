"""Three-dimensional upper silhouettes from the faction drawings.
Cross sections run from the back of the silhouette to the nose.
"""
from math import cos,sin,tau,pi
from mathutils import Vector
from random import Random

# Each rib sets the tip of the ridge and the inset upper edge independently.
# Break the even perimeter of the earlier polygon rings.
RIBS={
 'edp':[(-1,.625,.76),(-.84,.825,.89),(-.512,.873,.99),(-.421,.979,1),(-.126,1,1),
        (.233,.978,.982),(.582,.832,.839),(.85,.532,.718),(1,.236,.634)],
 'psa':[(-1,.555,.574),(-.831,.688,.744),(-.54,.917,.841),(-.42,.956,.988),
        (-.148,1,1),(.18,.992,.98),(.527,.738,.727),(.736,.511,.611),(1,.198,.507)],
 'dsa':[(-1,.657,.771),(-.832,.825,.819),(-.526,.914,.933),(-.313,1,.997),
        (.115,.972,1),(.426,.924,.943),(.763,.654,.779),(1,.237,.603)],
 'iof':[(-1,.611,.747),(-.846,.731,.85),(-.638,.886,.974),(-.302,.932,1),
        (.047,.971,1),(.219,1,.967),(.512,.84,.796),(.72,.567,.71),(1,.202,.583)],
 'adc':[(-1,.73,.63),(-.861,.837,.91),(-.473,.943,1),(-.114,1,1),
        (.33,.944,.883),(.698,.57,.686),(1,.207,.609)]
}

def cloth(m,x,y,z,dx,drop,s,top=.652,falloff=0):
    # Loose cut strips across an open weave. Keep the ragged edge in the folded silhouette.
    rng=Random(74+int(abs(x*42))+s)
    cols=int(dx/.054)
    def pt(u,t):
        bend=sin(.5*pi*min(t/.395,1))
        ripple=.036*sin(23*u+2*t)+.026*sin(62*u-5*t)
        fall=max(0,(t-.349)/.651)
        return Vector((x+u*dx+.038*sin(11*t+7*u),s*(y-top*(1-bend)+ripple+.057*sin(3*t)),
                       z+.035*sin(7*u)+.044*cos(19*t+3*u)+.019*sin(56*u)-.133*t-falloff*u-
                       drop*fall*(.742+.14*cos(13*u)+.125*sin(4*u))))
    for i in range(cols):
        for j in range(18):
            a,b,c,d=[pt((i+l)/cols,(j+k)/18) for l,k in [(0,0),(1,0),(0,1),(1,1)]]
            m.poly([a,b,b.lerp(d,.148),a.lerp(c,.148)],kind=13)
            m.poly([a,c,c.lerp(d,.14),a.lerp(b,.14)],kind=11)
            if rng.random()<.244:continue
            n=Vector((.004,s*min(1,j/6),max(0,1-j/9)))
            v=(a+b+c+d)/4+n*rng.uniform(.013,.041)
            e=Vector((.019,0,.01))
            f=Vector((rng.uniform(-.034,.036),.01*s,-rng.random()*.06))
            colour=rng.choice([11,12,13,14,13,12])
            m.poly([a,a.lerp(b,.834),v+e,v-e],kind=colour)
            m.poly([v-e,v+e,d+f,c+f],kind=colour)

def solid_plates(m,loops,small,high):
    for a,b in zip(loops,loops[1:]):
        for i in range(len(a)):
            face=[a[i-1],a[i],b[i],b[i-1]]
            m.poly(face,kind=16 if i in (0,1,len(a)-1) else 1)
    m.poly(loops[0][::-1],kind=16)
    m.poly(loops[-1],kind=1)
    # Hand-fitted veneers on the chines with returns, fine split lines and worn studs.
    for s in (-1,1):
        for i,(a,b) in enumerate(zip(loops,loops[1:])):
            # The seam follows the ridge, even when the two panels lean differently.
            def tile(t,v):
                l,r=(1,2) if s>0 else (-2,-3)
                if v>1:l,r,v=r,r+s,v-1
                return Vector(a[l]).lerp(Vector(b[l]),t).lerp(Vector(a[r]).lerp(Vector(b[r]),t),v)
            if high or (small and m.team in ('edp','dsa')) or (i==0 and m.team!='iof'):
                m.line([tile(.02,1.005),tile(.98,1.005)],.012,2)
                continue
            for f0,f1 in ([(0,1),(1,1.962)] if m.team in ('edp','iof','psa') else [(.146,1),(1,1.789)]):
                gap=.013 if not small else .023
                tilt=(i%3-1)*.022 if m.team=='iof' else 0
                dv=Vector((.018 if i>=len(loops)-3 else 0,s*((.047 if small else .093)+tilt),
                           -.009 if f0==0 else .018))
                q=[tile(u,v)+dv for u,v in [(gap,f0+.012),(1-gap,f0+.012),(1-gap,f1-.012),(gap,f1-.012)]]
                m.sheet(q,-dv*1.17,1,False)
                for f in (.098,.902):
                    c=q[0].lerp(q[1],f).lerp(q[3].lerp(q[2],f),.78)
                    m.tube(c-dv*.28,c+dv*.215,.011 if small else .018,6,n=6)
                if i==len(loops)-3 and m.team in ('edp','psa','iof'):
                    def stripe(u,t):
                        return q[0].lerp(q[1],u).lerp(q[3].lerp(q[2],u),t)+dv*.054
                    u=.377+(f0-1)*.226
                    m.poly([stripe(u,0),stripe(u+.244,0),stripe(u+.47,1),stripe(u+.226,1)],kind=19)

def sculpt(m,tank,high,half,w,h):
    team=m.team
    if team=='scu':
        # An older curved shell. The outline blends gradually into a flatter crown.
        n=56
        levels=[(.024,.891),(.065,.977),(.143,1),(.278,.982),(.462,.938),(.654,.87),(.784,.793),(.9,.693),(.975,.573),(1,.531)]
        rings=[]
        for v,r in levels:
            rings.append([(half*r*cos(j*tau/n)-.102*v,w*r*sin(j*tau/n)*(1-.109*cos(j*tau/n)),.021+v*h) for j in range(n)])
        for k,(a,b) in enumerate(zip(rings,rings[1:])):
            for i in range(n):m.poly([a[i-1],a[i],b[i],b[i-1]],kind=16 if k==0 else 1)
        m.poly(rings[-1],kind=1)
        m.poly(rings[0][::-1],kind=2)
        m.line(rings[2]+rings[2][:1],.011,16)
        for s in (-1,1):
            for i in range(5):
                a=(.226+.144*i)*pi
                u=half*.938*cos(a)-.042
                v=s*w*.938*sin(a)*(1-.109*cos(a))
                m.tube((u,v*.91,h*.489),(u,v*1.038,h*.509),.036,2,n=10)
                m.tube((u,v*1.027,h*.507),(u,v*1.052,h*.511),.02,6,n=6)
            def decal(j,v):
                a,b=rings[j],rings[j+1]
                return Vector(a[s*14]).lerp(Vector(b[s*14]),v)+Vector((0,.011*s,0))
            if tank:
                for i in range(3):
                    a=decal(3+i,0);b=decal(3+i,1)
                    d=Vector((.067,0,0))
                    for k in (-1,1):m.poly([a+d*(3-i)*k,a+d*(2-i)*k,b+d*(1-i)*k,b+d*(2-i)*k],kind=19)
        return
    rib=RIBS[team]
    if high:
        rib=[(-1,.74,.806),(-.895,.856,.974),(-.67,.928,1),(-.19,.974,1),
             (.285,1,.969),(.52,.982,.809),(.792,.781,.628),(1,.352,.526)]
    loops=[]
    for u,width,crest in rib:
        edge=.362 if team=='psa' else .419 if team=='iof' else .326
        if high:edge=.166
        def point(s):
            return [(half*u*f+shift,s*w*width*r,.035+v*h) for f,r,v,shift in [
                (.878,.712,.009,0),(.947,.932,edge*.648,0),(1,1,edge,0),
                (.995 if high else .946,.959 if high else .924,min(crest*.93,edge+.316),-.012),
                (.881,.795,crest*.924,-.04),(.82,.681,crest,-.062)]]
        loops.append(point(1)+point(-1)[::-1])
    solid_plates(m,loops,not tank,high)
    for s in (-1,1):
        j=4 if s==1 else -5
        path=[Vector(row[j])+Vector((0,0,.006)) for row in loops]
        m.line(path,.009,16)
        for i in range(1,len(path)-1):
            x,y,z=path[i]
            m.bolt(x,y,z,.017)
        if high:
            for i in [1,2,3,4]:
                j=2 if s>0 else -3
                a=loops[i]
                m.line([a[j],a[j+s],a[j+2*s]],.017,16)
            for j in range(7):
                z=h*.29+j*.042
                m.box((-.589,s*(w*.942+.033),z),(.777,.076,.027),2)


def raised(m,layout,tank,high=False):
    key=m.team
    medium=m.key in ('scu_tank_destroyer','psa_assault_gun')
    if high:half,w,h=1.834,1.491,{'adc':1.538,'iof':1.381,'edp':1.292}[key]
    elif tank:
        half,w,h={'edp':(2.067,1.614,.837),'psa':(2.297,1.587,.663),'dsa':(2.05,1.535,.736),
                  'scu':(1.629,1.371,.821),'iof':(2.128,1.568,.789)}[key]
    elif medium:half,w,h=(1.317,1.071,.563) if key=='psa' else (1.189,1.089,.671)
    else:half,w,h={'edp':(.846,.78,.398),'scu':(.82,.751,.422),'psa':(.935,.876,.483),
                   'dsa':(.77,.766,.386),'iof':(.914,.815,.412),'adc':(.947,.829,.454)}[key]
    sculpt(m,tank,high,half,w,h)
    h+=.035
    if tank or high:
        if key in ('scu','edp','iof') or high:
            span=.896 if tank else .784
            x=-half-.132
            m.basket(x,0,.165,span,1.566*w,.536 if not high else .792)
            for s in (-1,1):
                for j in range(5):
                    y=(j+.42)*s*w*.158
                    m.line([(x-span*.5,y,.176),(x-span*.5,y,.688 if not high else .948)],.011,16)
                for j in range(3):
                    m.bag(x+.063,s*(.206+.323*j),.648,.746,.362,.418,j*6+s)
                if key=='iof':
                    cloth(m,-half-.316,w+.083,h+.094,1.557,.491,s,.906)
                if key=='edp':
                    for i in range(4):
                        u=-half+.281+.209*i
                        y=s*(w*.83+.031)
                        m.box((u,y,.587),(.198,.196,.358),16)
                        m.line([(u-.052,y+.106*s,.694),(u-.052,y+.128*s,.747),
                                (u+.048,y+.128*s,.747),(u+.048,y+.106*s,.694)],.011)
            if key=='scu':
                for j in range(4):
                    m.bag(-half+.078,(j-1.5)*.567,.709,.842,.519,.439,7*j)
        else:
            for s in (-1,1):
                x=-half+.237
                m.basket(x,s*.606,h*.794,.701,1.147,.322)
                m.line([(x-.36,s*1.179,h*.852),(x-.36,s*1.179,.182),
                        (x+.195,s*.812,.167)],.031,2)
            if key=='dsa':m.bag(-half+.25,-.581,h*1.133,.729,.955,.387,4)
        for s in (-1,1):
            x=-.883 if s>0 else -1.083
            y=s*.606
            for z,d,r,k in [(h-.139,.165,.107,16),(h+.025,.056,.066,2),(h+.081,.076,.038,6)]:
                m.tube((x,y,z),(x,y,z+d),r,k,n=16)
            m.line([(x,y,h+.144),(x-.027,y,h+.706),(x-.066,y,h+1.024+.167*s)],.007,2)
        # A second recessed lid and distinct grip cutouts along the roof.
        for z,r,k in [(.009,.369,2),(.042,.34,1),(.079,.306,16),(.104,.271,1)]:
            m.tube((-.329,.427,h-.091),(-.329,.427,h+z),r,k,n=40)
        m.handle(-.317,.415,h+.107)
        for i in range(14):
            a=tau*i/14
            m.bolt(-.329+.32*cos(a),.427+.32*sin(a),h+.043,.015)
        for i in range(5):
            y=(i-2)*.122
            m.box((-.983,y,h-.007),(.418,.086,.071),16)
        for s in (-1,1):
            for i in range(2):
                m.handle(.116+.339*i,s*.694,h-.056,.087)
                for u in (-.113,.113):m.bolt(.116+.339*i+u,s*.694,h-.052,.015)
    # Offset glazed blister, cheek fasteners and a raised rain lip.
    x,y=(.447,.512) if tank or high else (.006,.258)
    scale=1 if tank or high else .713
    m.tube((x,y,h-.106),(x,y,h+.043),.267*scale,16,n=20)
    m.tube((x,y,h+.037),(x,y,h+.061),.233*scale,2,n=24)
    m.tube((x,y,h+.06),(x,y,h+.117),.161*scale,1,n=16)
    def loop(d,lift):
        return [(x+scale*d,y+v*scale,h+scale*(z+lift)) for v,z in
          [(-.199,.155),(-.143,.109),(.138,.109),(.193,.147),(.193,.316),(.14,.369),(-.143,.369),(-.199,.311)]]
    a=loop(-.234,0)
    m.poly(a[::-1],kind=16)
    for d,k in [(-.199,2),(.091,1),(.137,16),(.155,2)]:
        b=loop(d,0)
        for i in range(8):m.poly([a[i-1],a[i],b[i],b[i-1]],kind=k)
        a=b
    m.poly(a,kind=16)
    # A dark single recess under a returned lip replaces the paired round highlights.
    for d,dy,dz,k in [(.161,.303,.172,2),(.169,.245,.124,7)]:
        m.box((x+d*scale,y,h+.233*scale),(.018,dy*scale,dz*scale),k)
    m.box((x+.185*scale,y,h+.329*scale),(.108*scale,.327*scale,.021),16)
    for side in (-1,1):
        for i in range(3):
            m.tube((x+(.071*i-.127)*scale,y+side*.165*scale,h+.23*scale),
                   (x+(.071*i-.127)*scale,y+side*.213*scale,h+.23*scale),.014,6,n=6)
    if high:
        for s in (-1,1):
            for u in (-1.248,.226):
                v=s*(w*.951)
                m.line([(u,v,.43),(u,v+s*.112,.49),(u,v+s*.101,.856),(u,v-s*.213,1.085)],.018)
            for j in range(4):
                x1=-1.023+j*.359
                m.tube((x1,s*(w-.183),.748),(x1,s*(w+.014),.748),.028,6,n=6)
            if key=='edp':
                m.sheet([(xx,s*yy,zz) for xx,yy,zz in [(-1.498,1.334,.51),(-.241,1.497,.51),
                         (.544,1.527,.514),(.523,1.517,.584),(-.24,1.471,.584),(-1.498,1.314,.584)]],
                         (0,-s*.116,0),19,False)
            elif key=='adc':
                m.box((-.844,s*1.332,.904),(.633,.143,.558),16)
                m.box((-.844,s*1.414,.904),(.528,.042,.487),1)
                m.box((-.836,s*1.438,.919),(.189,.019,.177),19)
    if tank:
        for s in (-1,1):
            for j in range(2 if key=='psa' else 3):
                x1=.142+.271*j
                z=h-.011-.081*max(0,j-1)
                m.box((x1,s*.881,z-.093),(.243,.146,.192),16)
                m.box((x1,s*.881,z+.007),(.248,.161,.023),1)
                for dx in (-.079,.079):m.bolt(x1+dx,s*.879,z+.021,.011)
            if key=='edp':
                cloth(m,-half-.331,w+.069,h+.101,1.092,.382,s,.782)
            if key=='scu':
                m.bag(-1.027,s*1.079,h*.655,1.041,.428,.379,6)
    for j in range(4):
        m.box((x+(-.157+.061*j)*scale,y,h+.364*scale),(.034,.302*scale,.024),16)
    if not tank:
        for i in range(4):
            m.bolt(-.313+i*.118,-.441,h-.008,.013)
        for s in (-1,1):
            m.line([(-.63,s*.348,h-.121),(-.62,s*.451,h+.035),(-.241,s*.451,h+.035),
                    (-.212,s*.417,h-.124)],.014)
        m.line([(-.633,.417,h-.133),(-.673,.417,h+.487)],.009)
    return h,half
