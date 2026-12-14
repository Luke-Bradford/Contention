"""Measure the local 2 m terrain triangles under the two kitchen gardens."""
from functools import lru_cache
from math import floor,hypot
from allotment_project import BASE,MAP,DRESSING,read

def lattice(x,y,key):
    h=((x*0x8DA6B343)^(y*0xD8163841)^(key*0xCB1AB31F))&0xffffffff
    h=((h^(h>>13))*0x5BD1E995)&0xffffffff
    return ((h^(h>>15))&0xffffff)/0xffffff

def noise(x,y,period,key):
    i,j=floor(x/period),floor(y/period)
    def smooth(t):
        return t*t*(3-2*t)
    u,v=smooth(x/period-i),smooth(y/period-j)
    return sum(lattice(i+a,j+b,key)*r*s for a,r in enumerate((1-u,u)) for b,s in enumerate((1-v,v)))

def inside(p,x,y):
    # The two mapped plots are convex and their vertices run anticlockwise.
    return all((x-a)*(d-b)<=(y-b)*(c-a) for (a,b),(c,d) in zip(p,p[1:]+p[:1]))

def cells(polygon):
    return frozenset((i,j) for i in range(278,290) for j in range(224,256)
                     if inside(polygon,i*2+1,j*2+1))

@lru_cache(maxsize=1024)
def corner(tilled,i,j):
    # ContentionTerrainMesh.cpp. Urban corners are level. The ridge lies north of these plots.
    if not all((i+a,j+b) in tilled for a in (-1,0) for b in (-1,0)):
        return 0.
    return .34*noise(i*2,j*2,45,1)+.16*noise(i*2,j*2,13,2)

def surface(tilled,x,y):
    i,j=floor(x*.5),floor(y*.5)
    u,v=x*.5-i,y*.5-j
    return ((1-max(u,v))*corner(tilled,i,j)+min(u,v)*corner(tilled,i+1,j+1)
            +abs(u-v)*corner(tilled,i+int(u>=v),j+int(v>u)))

def survey():
    map_data=read(BASE/MAP)
    plan=read(BASE/DRESSING)
    terrain={p["id"]:p for p in map_data["terrain"]}
    objects={p["id"]:p for p in map_data["features"]}
    yards,=[a["items"] for a in plan["areas"] if a["id"]=="yards"]
    if (terrain["village"]["polygon"]!=[[450,440],[580,440],[580,600],[450,600]]
        or any(min(y for _,y in r["crest"])-r["half_width_m"]<520 for r in map_data["relief"])):
        raise ValueError("Check surrounding terrain")
    results=[]
    for plot,kind,n,origin in [("E1","garden_plot",49,[560,460]),("E2","veg_brassica",32,[564,500])]:
        lookup={p["asset"]:p for p in yards if p["rule"].startswith(plot+":")}
        lot=terrain["garden_"+plot.lower()]
        poly=lot["polygon"]
        if (lot["class"]!="field" or poly!=lookup[kind]["polygon"] or lookup[kind]["cover_pct"]!=70
            or len(cells(poly))!=n):
            raise ValueError("Check mapped bed "+plot)
        trees=[tuple(t["at"]) for t in map_data["trees"] if inside(poly,*t["at"])]
        results.append(dict(address=map_data["id"]+"/"+lot["id"],gate=origin,plot=plot,bed=poly,
                            yard=lookup["gravel"]["polygon"],trees=trees,crop=kind))
    if objects["village_shed_2"]["polygon"]!=[[554,472],[556,472],[556,474],[554,474]]:
        raise ValueError("Moved shed")
    if objects["trailer_e2"]["polygon"]!=[[552,496],[556,496],[556,498],[552,498]]:
        raise ValueError("Moved trailer")
    results[1]["stack"]=objects["village_woodpile_3"]["polygon"]
    return results

def check_terrain(folder):
    first,shop=survey()
    for name,rec in (("cabbage",shop),("ridge",first),("field",first),("shed",first),("trailer",shop)):
        meta=read(folder/(name+".json"))
        actual=meta["eye_z_m"]-meta["height_above_ground_m"]
        expected=.1+surface(cells(rec["bed"]),*meta["eye_sim_m"])
        if abs(actual-expected)>.001:
            raise ValueError((name,expected,actual))
        print(name,"ground",round(expected,5),"m")
