"""An authored base mesh under the intact Nanite house. Private diagnostics only."""
import sys,json
from pathlib import Path
import bpy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fall_export import Loss,facade,SURVEY,art,attachments,mapped,precision,bloom_export,basis
from fall_project import BUILD,FIELD,WORK,TRIAL,SITES,GABLE,read,digest
from fall_roof import CEMENT
from rose_roof import RANGES,level,stack,skylight,gutters
from home_mesh import mul
from bloom_form import TOP
from sill_distance import far

OUT=FIELD/"Fall/Timber/Build"
NAME=SITES[0]
art.OUT=bloom_export.BUILD=OUT


class Proxy(Loss):
    def tube(self,a,b,r,mat,tint,n=10):
        if self.tag.endswith("/gutter") and (r<.02 or abs(a[2]-b[2])==.026):
            return
        super().tube(a,b,r,mat,tint,min(5,n))


def cover(m):
    # Preserve each sheet and the surveyed ridge sag. Folds, bevels,
    # hidden timbers and indoor objects stay in the detailed source.
    for i,(a,b,y,half,_,_) in enumerate(RANGES):
        count=round((b-a)/1.117)
        step=(b-a)/count
        rows=3 if i else 4
        def p(x,q,d):
            return (x,y+q,level(i,x,q)+d)
        for sign in (-1,1):
            m.begin(None,f"cover/{i}/{sign}")
            for row in range(rows):
                q=sign*(half+.329)/rows
                for j in range(count):
                    x=a+step*j
                    colour=mul(CEMENT,1.317 if sign>0 and row==2 and j==count-4 else
                               m.stream(f"sheet/{i}/{sign}/{row}/{j}").uniform(.838,1.074))
                    u,v=sorted((q*row,q*(row+1)))
                    m.prism([p(l,t,.024) for l,t in ((x,u),(x+step,u),(x+step,v),(x,v))],
                            (0,0,.039),"Mineral",colour)
            gutters(m,i,sign)
        m.begin(None,f"ridge/{i}")
        for j in range(count):
            x=a+step*j
            m.tube(p(x,0,.047),p(x+step,0,.047),.114,"Mineral",CEMENT,5)
        stack(m,i)
    skylight(m,3.233,2.294)
    skylight(m,7.447,2.277)


def distance_plant(site,key):
    m=far(site,key)
    if key!=39:
        m.points=[(x,y,z+TOP[site.rsplit("/",1)[-1]]-.034) for x,y,z in m.points]
    return m


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    art.lib.reset_scene()
    bpy.context.preferences.filepaths.save_version=0
    detail=read(BUILD/(NAME+".json"))
    m=Proxy(read(SURVEY/"walls.json"),0)
    facade(m)
    cover(m)
    points=[(p[0]-m.shift[0],p[1]-m.shift[1],p[2]) for p in m.points]
    mesh=bpy.data.meshes.new(NAME)
    mesh.from_pydata(points,[],[ids for ids,*_ in m.faces])
    if mesh.validate():
        raise ValueError("Check reduced model")
    obj=bpy.data.objects.new(NAME,mesh)
    bpy.context.scene.collection.objects.link(obj)
    target=detail["slots"][:-1]
    if set(target)!=set(m.slots) or detail["slots"][-1]!="SillTint":
        raise ValueError("Material correspondence")
    mapping=[target.index(k) for k in m.slots]
    m.faces=[(ids,mapping[j],c,w,n) for ids,j,c,w,n in m.faces]
    m.slots=target
    for k in target:
        mesh.materials.append(bpy.data.materials.new(k))
    mesh.polygons.foreach_set("material_index",[f[1] for f in m.faces])
    mesh.attributes.new("SourceFace","INT","FACE").data.foreach_set("value",np.arange(len(mesh.polygons),dtype=np.int32))
    mesh.update()
    mapped(mesh,m)
    bloom_export.plant=distance_plant
    spots=attachments(m)
    bloom_export.fit(obj,m,spots)
    bpy.context.view_layer.update()
    precision(obj.data)
    record=art.export(obj,NAME,dict(openings=m.panes,planting=spots,source_sha256=digest(BUILD/(NAME+".fbx")),
                                   walls_cm=detail["walls_cm"]))
    spec=read(OUT/(NAME+".json"))
    for key in ("openings","slots","walls_cm","pivot_m"):
        if spec[key]!=detail[key]:
            raise ValueError(key)
    for k,slot in spec["planting"].items():
        for key in ("style","centre","normal"):
            if slot[key]!=detail["planting"][k][key]:
                raise ValueError(k)
    np.testing.assert_allclose(spec["bounds"],detail["bounds"],atol=.075,rtol=0)
    bloom_export.validate(spec)
    mesh,=[o.data for o in bpy.context.scene.objects if o.type=="MESH"]
    if bad:=basis(mesh):
        raise ValueError(bad)
    current=read(WORK/"base.json")["info"][NAME]["bindings"]["triangles"]
    if spec["triangles"]>=current:
        raise ValueError(("Check proxy budget",current,spec["triangles"]))
    files=[Path(__file__),BUILD/"checked.json",*(OUT/(NAME+"."+s) for s in ("fbx","blend","json"))]
    (OUT/"checked.json").write_text(json.dumps({str(p):digest(p) for p in files},indent=1))
    print("Proxy FBX verified",spec["triangles"],"against",current)


if __name__=="__main__":
    main()
