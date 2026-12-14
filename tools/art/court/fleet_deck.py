"""Folded fenders, daylight gaps, rolled lips and fastening details on the game fleet."""
from math import sin,cos,pi,tau
from mathutils import Vector
from fleet_crown import cloth

def detail(m,s,bend,belt,slope,road):
    w,h,l=m.w,m.h,m.l
    team=m.team
    tank=m.src=='armour'
    if not road:
        # A continuous folded wing above the front turn of the tread.
        sections=[]
        for x in [bend,l*.68,l-.72,l-.433,l-.138,l+.026]:
            t=max(0,(x-l*.68)/(.32*l))
            y=w+.011-.047*t
            z=max(1.286,slope(x)-.058)
            if x>l-.16:z-=.077 if x<l else .238
            sections.append([(x,s*(y-.757),z+.034),(x,s*(y-.112),z+.026),
                             (x,s*y,z-.072),(x,s*y,z-.165)])
        for j,(a,b) in enumerate(zip(sections,sections[1:])):
            for i in range(3):
                m.sheet([a[i],a[i+1],b[i+1],b[i]],(0,-s*.018,-.038),1 if j<4 else 16,False)
            m.line([a[1],b[1]],.013,2)
            m.line([a[2],b[2]],.012,16)
            for y in (-.659,-.289,-.146):
                x,v,z=a[1]
                m.bolt(x,s*(abs(v)+y+.114),z+.004,.018)
        for u in (-.586,-.194):
            x,y,z=sections[-2][1]
            m.tube((x-.027,s*(w+u-.066),z+.018),(x-.027,s*(w+u+.056),z+.018),.029,2,n=10)
        # Fine panel returns over the track run catch the high light at game scale.
        for i in range(7):
            start=-l+.192
            span=(l+bend-.251)/7
            a=start+span*i
            b=a+span-.016
            y=w+.076
            top=h-.068
            def pt(x,p):return (x,s*(y-.055*p),top-.146*p)
            m.sheet([(x,s*v,z) for x,v,z in [(a,y-.416,top+.081),(b,y-.416,top+.081),
                (b,y-.024,top+.014),(a,y-.024,top+.014)]],(0,0,-.088),1,False)
            m.sheet([pt(a,0),pt(b,0),pt(b,1),pt(a,1)],(0,-s*.116,0),16,False)
            m.line([pt(a,.08),pt(b,.08)],.011,2)
            for x in (a+.069,b-.069):
                m.box((x,s*(y+.007),top-.076),(.063,.041,.182),1)
                for k in (.031,.138):m.tube((x,s*y,top-k),(x,s*(y+.043),top-k),.016,6,n=6)
            if i in (1,5):m.handle((a+b)*.5,s*(y-.177),top+.038,.109)
            if tank and team in ('edp','iof','dsa') and i>1:
                z=.667+.036*sin(4*i+s)
                q=[(x,s*(y+.019),q) for x,q in [(a+.009,top-.169),(b-.007,top-.169),
                    (b-.007,z+.106),(b-.111,z),(a+.088,z),(a+.009,z+.076)]]
                m.sheet(q,(0,-s*.106,.019),1,False)
                for x in (a+.087,b-.079):
                    for v in (top-.243,z+.115):
                        m.tube((x,s*(y+.006),v),(x,s*(y+.044),v),.021,6,n=6)
                m.line([(a+.033,s*(y+.027),z+.31),(b-.019,s*(y+.027),z+.31)],.012)
        if tank and team=='edp':
            # A loosely gathered tow of cloth in place of the flat printed chains.
            cloth(m,-l+.188,w+.145,h+.026,1.149,.646,s,.586)
        if team in ('edp','iof','scu') and tank:
            for k in range(2):
                z=h-.208-.048*k
                path=[(-l+.215+t*(l+.682),s*(w+.125),z-.156*sin(t*pi)**2-.062*sin(t*4*pi)) for t in (i/31 for i in range(32))]
                m.line(path,.017,2)
                for x,y,v in path[2::8]:m.box((x,y,v),(.048,.071,.141),16)
    # Beaded access covers, offset hinge straps and recessed seams.
    if m.src in ('armour','support'):
        for i in range(2 if m.src=='support' else 1):
            u=bend+.097+i*.629
            half=.517 if m.src=='support' else .712
            corner=[(u,.082),(u+half-.102,.082),(u+half,.166),(u+half,.804),
                    (u+half-.097,.907),(u,.907)]
            for j,z in enumerate((.022,.042)):
                m.sheet([(x,s*v,slope(x)+z) for x,v in corner],(0,0,-.016),16 if not j else 1,False)
            for x,y in [(u+.063,.142),(u+.057,.831),(u+half-.061,.218),(u+half-.066,.752)]:
                m.bolt(x,s*y,slope(x)+.044,.017)
            for x in (u+.123,u+half-.143):
                m.tube((x-.066,s*.854,slope(x-.066)+.073),(x+.066,s*.854,slope(x+.066)+.073),.024,2)
        if m.src=='support':
            m.vent(.453,s*.532,h+.024,.741,.701)
    # Extra depth on the front face and a kink in the folded lower lip.
    z=max(belt-.069,h*.64)
    for j in range(3):
        a=.033+j*.32
        q=[(l+.012,s*(a+t),z-v) for t,v in ((0,.028),(.306,.028),(.296,.196),(.049,.196),(0,.129))]
        m.sheet(q,(-.157,0,-.051),16,False)
        for dy in (.062,.259):
            m.tube((l,s*(a+dy),z-.079),(l+.034,s*(a+dy),z-.079),.019,6,n=6)
    m.line([(l+.008,0,z-.211),(l+.008,s*.921,z-.211),(l-.117,s*1.083,z-.193)],.027,2)
    # One side of the roof carries a pressed recess, the other a raised cover.
    if m.src in ('wheels','carrier','dismount'):
        if m.src=='dismount' and team=='edp':
            if s<0:cloth(m,1.288,w+.077,h+.001,1.037,.823,s,1.036,.197)
            else:m.vent(1.471,s*.683,slope(1.471)+.015,.516,.43)
        if m.src=='dismount' and team in ('adc','iof'):
            for j in range(3):
                x=-l+.692+j*.773
                y=w+.153 if team=='iof' else w+.096
                z=h-.358
                for k in (0,1,2):
                    dx,dz=.269-.026*k,.129-.019*k
                    m.box((x,s*(y+.047*k),z), (2*dx,.16-.043*k,2*dz),[1,2,7][k])
                m.line([(x-.258,s*(y+.122),z+.127),(x+.258,s*(y+.122),z+.127)],.018,16)
        if m.src=='dismount' or m.src=='wheels':
            # Shallow rails at the back corner leave the open doorway unobstructed.
            x=-l+.723
            z=h+.062
            y=w-.253
            if team=='edp' or m.key in ('psa_assault_gun','scu_tank_destroyer'):
                x=-l+.642
                z=h-.148
                y=w+.142
            m.basket(x,s*y,z,1.152,.484,.331)
            for u in (-.519,.507):
                m.box((x+u,s*y,z-.061),(.072,.489,.126),16)
            for j in range(4):
                m.line([(x-.569+j*.379,s*(y+.244),z+.032),(x-.569+j*.379,s*(y+.244),z+.327)],.012)
            if team in ('iof','dsa','adc') and s>0:
                m.bag(x,s*y,z+.336,1.058,.469,.372,7*s)
            if s<0 and team in ('iof','adc','psa') and m.key!='psa_assault_gun':
                cloth(m,-l+.143,w+.138,h+.429,.938,.813,s,.697)
        if m.src=='dismount' and team in ('edp','dsa'):
            for j in range(2 if team=='dsa' else 1):
                x=-l+1.316+j*.988
                z=h-.628
                m.box((x,s*(w+.064),z),(.947,.117,.342),3)
                for k in range(6):
                    m.box((x,s*(w+.136),z-.151+.059*k),(.924,.054,.027),16)
                for u in (-.491,.491):m.box((x+u,s*(w+.086),z),(.043,.197,.368),1)
