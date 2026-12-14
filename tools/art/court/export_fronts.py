"""Build three editable properties with independent glazing IDs and front relief UVs."""
import sys,json
from pathlib import Path
from dataclasses import asdict
import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build,block,fronts,works,variation
from front_project import WORK,BUILD,SCRIPTS,read,digest,independent
from front_details import PRINTS


class Property(build.Model):
    def __init__(self,p):
        super().__init__()
        self.plot=p
        self.cell=fronts.CELLS[p.id]
        self.sites={}
        self.vertices={}
        self.prints={}
        self.relieft=[]
        self.code=None

    def register(self,key,data,tag):
        if key in self.sites or len(self.sites)>=255:
            raise ValueError(key)
        self.code=len(self.sites)+1
        self.sites[key]=dict(id=self.code,centre=data[0],width=data[1],height=data[2],
                             face=tag,shade=variation.seed(str(self.plot.id),key)%127)

    def prism(self,mat,lower,upper,bevel=0):
        if mat.startswith("Photo"):
            start=len(self.parts[self.group,0][0])
            for i in range(start,start+len(lower)*2):
                self.prints[self.group,i]=int(mat[-1])
            mat="Print"
        if mat in works.GLASS:
            assert self.code and not bevel
            start=len(self.parts[self.group,0][0])
            for i in range(start,start+len(lower)*2):
                self.vertices[self.group,i]=self.code
        super().prism(mat,lower,upper,bevel)

    def objects(self,mats):
        shades={s["id"]:s["shade"] for s in self.sites.values()}
        used=set()
        for ob in super().objects(mats):
            mesh=ob.data
            group=ob.name.split(".")[0]
            mesh.uv_layers.new(name="Opening")
            wall=mesh.uv_layers.new(name="Masonry")
            ids=mesh.uv_layers["Opening"]
            mesh.uv_layers.active_index=0
            mesh.calc_loop_triangles()
            for tri in mesh.loop_triangles:
                if tri.normal.y<-.01:
                    xyz=[tuple(mesh.vertices[v].co) for v in tri.vertices]
                    if max(abs(a[1]) for a in xyz)<3.04:
                        self.relieft.append(xyz)
            for f in mesh.polygons:
                mat=mesh.materials[f.material_index].name
                if mat=="Print":
                    idx,={self.prints[group,v] for v in f.vertices}
                    xs,ys,zs=zip(*(mesh.vertices[v].co for v in f.vertices))
                    for j,x,z in zip(f.loop_indices,xs,zs):
                        ids.data[j].uv=(idx,.5)
                        if f.normal.y<-.99:
                            mesh.uv_layers[0].data[j].uv=((x-min(xs))/(max(xs)-min(xs)),(z-min(zs))/(max(zs)-min(zs)))
                if mat in works.GLASS:
                    k,={self.vertices[group,v] for v in f.vertices}
                    used.add(k)
                    zs=[mesh.vertices[v].co.z for v in f.vertices]
                    for j,z in zip(f.loop_indices,zs):
                        ids.data[j].uv=((k+.5)/256,(shades[k]+.5)/128)
                        wall.data[j].uv=((z-min(zs))/max(max(zs)-min(zs),.001),z/18)
                if mat in works.WALL:
                    main=abs(f.normal.y)>=abs(f.normal.x)-.001
                    front=main and max(mesh.vertices[v].co.y for v in f.vertices)<2.99
                    for j in f.loop_indices:
                        x,y,z=mesh.vertices[mesh.loops[j].vertex_index].co
                        if front:
                            wall.data[j].uv=((self.cell%2+(x+12)/24)*.5,(self.cell//2+(z+.6)/24)*.5)
                        else:
                            u=x if main else y-self.plot.depth*.5
                            wall.data[j].uv=(2+(u+12)/24,(z+.6)/24)
            for v in mesh.vertices:
                v.co.y-=self.plot.depth/2
            mesh.update()
            yield ob
        self.glazed=sorted(used)


def display_glass(name,model):
    m=build.Model()
    points,faces,mats=m.parts["Sheets",0]
    ids=[]
    for key,s in model.sites.items():
        x,y,z=s["centre"]
        if not key.startswith(("Books/0/","Print/0/")) or abs(y-.49)>.0001:
            continue
        for side in (-1,1):
            a,b=sorted((x+side*.02,x+side*(s["width"]*.5-.038)))
            depth=.166-model.plot.depth*.5+side*.004
            top=z+s["height"]-.623
            i=len(points)
            points.extend(((a,depth,z+.039),(b,depth,z+.039),(b,depth,top),(a,depth,top)))
            faces.append([i,i+1,i+2,i+3])
            mats.append("Sheet")
            ids.append([key,side])
    if not ids:
        return None
    bpy.ops.wm.read_factory_settings(use_empty=True)
    block.SURFACES["Sheet"]=(None,2.7,(.18,.24,.23),.17,.1)
    spec=build.write_mesh(name,lambda _:None,{"Sheet":build.make_material("Sheet")},BUILD,m)
    spec["ids"]=ids
    bpy.ops.wm.save_as_mainfile(filepath=str(BUILD/(name+".blend")),compress=True)
    return spec


def main():
    independent(BUILD,WORK).mkdir(exist_ok=True,parents=True)
    schemes=WORK.parent/"Works/works.json"
    info=read(schemes)
    info["surfaces"]["Print"]=[None,1,[1,1,1],.49,0]
    block.SURFACES.update(info["surfaces"])
    # The brick scan on the test street produced masonry blocks almost
    # half a metre long. Recut UV0 for a smaller course on these three lots.
    block.SURFACES["Kiln"][1]=1.08
    inputs={str(p):digest(p) for p in (schemes,*(SCRIPTS/s for s in (
        "build.py","fronts.py","front_details.py","shop_front.py","export_fronts.py",
        "lane.py","works.py","variation.py")))}
    results={}
    for shot in PRINTS:
        photo=WORK.parent/"Field"/(shot+".png")
        inputs[str(photo)]=digest(photo)
    for n,p in fronts.PLOTS.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        m=Property(p)
        fronts.build(m,p)
        colors={s for _,_,ss in m.parts.values() for s in ss}
        assert colors<=set(info["surfaces"]),colors-set(info["surfaces"])
        mats={s:build.make_material(s) for s in sorted(colors)}
        name=f"SM_Front{n}"
        record=build.write_mesh(name,lambda _:None,mats,BUILD,m)
        record.update(plot=asdict(p),centre=p.centre,cell=m.cell,sites=m.sites,glazed=m.glazed)
        np.save(BUILD/(name+".npy"),np.array(m.relieft,dtype=np.float32))
        bpy.ops.wm.save_as_mainfile(filepath=str(BUILD/(name+".blend")),compress=True)
        results[name]=record
        for ext in (".npy",".blend",".fbx"):
            path=BUILD/(name+ext)
            inputs[str(path)]=digest(path)
        sheet="SM_Display"+str(n)
        record["sheets"]=display_glass(sheet,m)
        if record["sheets"]:
            for ext in (".blend",".fbx"):
                path=BUILD/(sheet+ext)
                inputs[str(path)]=digest(path)
    (BUILD/"fronts.json").write_text(json.dumps(dict(assets=results,inputs=inputs),indent=1))
    print("Exported",list(results))


if __name__=="__main__":
    main()
