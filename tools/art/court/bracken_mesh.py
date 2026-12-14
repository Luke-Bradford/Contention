"""Mesh two clusters of dried bracken. Split the crown at the vein and curl the tip."""
from pathlib import Path
import json,sys
from math import sin,cos,pi,tau
sys.path.insert(0,str(Path(__file__).resolve().parent))
import field_mesh,field_readback
from export_verge import Plant,polar,V,UP
from bracken_project import BUILD,HERE,MODELS,digest
from variation import seed

field_mesh.OUT=field_readback.OUT=BUILD


def cluster(key,index):
    m=Plant(seed(key,"stems"),["bracken"])
    r=m.rng.uniform
    number=(6,7)[index]
    angles=[]
    for j in range(number):
        angle=(j+r(-.27,.27))/number*tau+index*.95
        angles.append(angle)
        axis=polar(angle)
        side=polar(angle+pi/2)
        base=axis*r(.01,.105)+side*r(-.061,.061)-UP*r(.038,.065)
        length=r(.63,1.02)
        height=r(.42,.77) if j%4 else r(.22,.4)
        if index:height*=.85
        reach=r(.83,.98)
        drag=r(-.17,.17)
        half=r(.167,.27)
        curl=r(.01,.12)
        tilt=r(-.46,.46)
        twist=r(-.83,.83)
        rib=r(.18,.4)
        tile=(index+j+int(j==3))%4
        sourceX=.25+.5*(tile%2)
        sourceY=.5 if tile<2 else 0
        tone=r(.65,1.12)
        dull=r(.77,1.27)
        tip=(.204*tone,.108*tone*dull,.045*tone*dull)
        rows=[]
        for t in (0,.156,.345,.535,.724,.893,1):
            # Bend outwards late. The last blade plunges and twists back under its own centre.
            forward=length*(.38*t+.71*t*t)-curl*t**6
            rise=height*sin(pi*reach*t)
            centre=base+axis*forward+UP*rise+side*drag*t*t
            mid=tilt+twist*t*t
            tangent=(axis*length*(.38+1.42*t)+UP*height*pi*reach*cos(pi*reach*t)).normalized()
            up=tangent.cross(side).normalized()
            wings=side*cos(mid)+up*sin(mid)
            down=up*cos(mid)-side*sin(mid)
            folded=half*(rib+t*.16)
            # Keep the atlas width at the stalk to preserve the stem, narrow it at the tips.
            hw=half*(1.-.23*t*t)
            outer=(centre-wings*hw-down*folded,centre+wings*hw-down*folded)
            shade=.24+.70*min(1.,t*1.8)+.21*(rise/height)
            rows.append(([outer[0],centre,outer[1]],[(sourceX+k*.248,sourceY+.002+t*.496) for k in (-1,0,1)],
                         [tuple(c*shade*f for c in tip) for f in (.64,1.,.78)]))
        for lo,hi in zip(rows,rows[1:]):
            for a,b in ((0,1),(1,2)):
                p,uv,tint=([lo[k][a],lo[k][b],hi[k][b],hi[k][a]] for k in range(3))
                m.poly(p,"bracken",tint,uv)
    return m.save(key,dict(fronds=number,azimuth=angles))


def main():
    files={"Fronds.png":digest(BUILD/"Fronds.png")}
    source={name:digest(HERE/name) for name in ("bracken_mesh.py","bracken_atlas.py","field_mesh.py",
            "field_readback.py","variation.py","export_verge.py")}
    for i,key in enumerate(MODELS):
        record=cluster(key,i)
        if field_readback.check(key,record)!=[{},{}]:raise ValueError("Invalid UVs")
        for ext in (".blend",".fbx",".json"):files[key+ext]=digest(BUILD/(key+ext))
    (BUILD/"plants.json").write_text(json.dumps(dict(files=files,source=source),indent=1))


if __name__=="__main__":main()
