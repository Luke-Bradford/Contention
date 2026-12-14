"""Blender export of the five blocks, preserving bay and side coordinates for the material bake."""
import sys,json
from pathlib import Path
from dataclasses import asdict
import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sky_project import HERE,BUILD,WORK,independent,digest,read
import build,block,skyline,variation,works,sky_paths

SPAN=42
def local(point,side):
    x,y,z=point
    a,b=((x,y),(y,-x),(-x,-y),(-y,x))[side]
    return (a,b,z)


class Housing(build.Model):
    def __init__(self,p):
        super().__init__()
        self.p=p
        self.openings={}
        self.glazing={}
        self.projection=[[] for _ in range(4)]
        self.active=None
        self.glazed=set()

    def register(self,key,w,window,use):
        if key in self.openings:
            raise ValueError(key)
        self.active=key
        a,b,z,h=window
        self.openings[key]=dict(index=len(self.openings)+1,side=w.side,rect=window,depth=w.distance,
                                centre=tuple(self.transform(((a+b)/2,.14,z))),kind=use,
                                shade=variation.seed(self.p.address,key+"/glazing")%128)

    def quad(self,mat,points):
        verts,faces,slots=self.parts[self.group,0]
        if mat in works.GLASS:
            assert self.active
            self.glazing[self.group,len(verts)]=self.active
        faces.append(list(range(len(verts),len(verts)+4)))
        slots.append(mat)
        verts.extend(self.transform(p) for p in points)

    def face(self,mat,a,b,y,z,h):
        if a>=b or z>=h:
            raise ValueError((mat,a,b,y,z,h))
        self.quad(mat,[(a,y,z),(b,y,z),(b,y,h),(a,y,h)])

    def reveal(self,mat,a,b,y,t,z,h):
        # Normals face into the recess.
        self.quad(mat,[(a,y,z),(a,t,z),(a,t,h),(a,y,h)])
        self.quad(mat,[(b,y,h),(b,t,h),(b,t,z),(b,y,z)])
        self.quad(mat,[(a,y,z),(b,y,z),(b,t,z),(a,t,z)])
        self.quad(mat,[(a,t,h),(b,t,h),(b,y,h),(a,y,h)])

    def objects(self,mats):
        for ob in super().objects(mats):
            mesh=ob.data
            group=ob.name.split(".")[0]
            mesh.uv_layers.new(name="Household")
            chart=mesh.uv_layers.new(name="Exposure")
            ids=mesh.uv_layers["Household"]
            mesh.uv_layers.active_index=0
            if group.startswith("Facing"):
                side=int(group[-1])
                distance=(self.p.width if side%2 else self.p.depth)*.5
                mesh.calc_loop_triangles()
                for tri in mesh.loop_triangles:
                    if local(tri.normal,side)[1]>-.55:
                        continue
                    pts=[]
                    for i in tri.vertices:
                        x,y,z=local(mesh.vertices[i].co,side)
                        pts.append((x,y+distance,z))
                    if max(q[1] for q in pts)<2.9:
                        self.projection[side].append(pts)
                for poly in mesh.polygons:
                    mat=mesh.materials[poly.material_index].name
                    if mat in works.WALL:
                        for i in poly.loop_indices:
                            x,y,z=local(mesh.vertices[mesh.loops[i].vertex_index].co,side)
                            chart.data[i].uv=((side%2+(x+SPAN/2)/SPAN)*.5,(side//2+z/SPAN+.025)*.5)
                    elif mat in works.GLASS:
                        key=self.glazing[group,poly.vertices[0]]
                        o=self.openings[key]
                        self.glazed.add(key)
                        zs=[mesh.vertices[v].co.z for v in poly.vertices]
                        for i,z in zip(poly.loop_indices,zs):
                            ids.data[i].uv=((o["index"]+.5)/1024,(o["shade"]+.5)/128)
                            chart.data[i].uv=((z-min(zs))/(max(zs)-min(zs)),z/32)
            mesh.update()
            yield ob


def main():
    independent(BUILD,WORK).mkdir(exist_ok=True,parents=True)
    src=WORK.parent/"Works/works.json"
    spec=read(src)["surfaces"]
    block.SURFACES.update(spec)
    block.SURFACES["Kiln"][1]=1.08
    inputs={str(p):digest(p) for p in (src,*(HERE/k for k in (
        "skyline.py","sky_roofs.py","sky_fittings.py","build.py","sky_export.py","variation.py","works.py")))}
    out={}
    for p in skyline.LOTS:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        name="SM_Yard"+p.name
        model=Housing(p)
        skyline.build(model,p)
        mats={s:build.make_material(s) for s in sorted({k for _,_,labels in model.parts.values() for k in labels})}
        row=build.write_mesh(name,lambda m:None,mats,BUILD,model)
        row.update(plot=asdict(p),tint=p.tint,sites=model.openings,glazed=sorted(model.glazed))
        assert set(model.openings)==model.glazed and len(model.glazed)<1024
        np.savez(BUILD/(name+".npz"),**{str(i):np.asarray(q,dtype=np.float32) for i,q in enumerate(model.projection)})
        bpy.ops.wm.save_as_mainfile(filepath=str(BUILD/(name+".blend")),compress=True)
        out[name]=row
        for ext in (".blend",".fbx",".npz"):
            path=BUILD/(name+ext)
            inputs[str(path)]=digest(path)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    m=build.Model()
    sky_paths.build(m)
    materials={s:build.make_material(s) for s in sorted({k for _,_,labels in m.parts.values() for k in labels})}
    paving=build.write_mesh("SM_CourtPaths",lambda _:None,materials,BUILD,m)
    bpy.ops.wm.save_as_mainfile(filepath=str(BUILD/"CourtPaths.blend"),compress=True)
    for path in (BUILD/"SM_CourtPaths.fbx",BUILD/"CourtPaths.blend",HERE/"sky_paths.py"):
        inputs[str(path)]=digest(path)
    (BUILD/"plots.json").write_text(json.dumps(dict(inputs=inputs,assets=out,paths=paving),indent=1))


main()
