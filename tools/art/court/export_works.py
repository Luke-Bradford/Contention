"""Build the game meshes from the art records. Run with Blender, background CPU."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import lane_render
import block
import build
import lane
import urban
import works
import variation

OUT=build.OUT/"Works"
SOURCE=build.OUT/"Lane"


class Asset(build.Model):
    def __init__(self,depth,key,cell=None,mirror=False):
        super().__init__()
        self.depth,self.key,self.cell,self.mirror=depth,key,cell,mirror
        self.ids=set()
        self.glazing={}
        self.triangles=[]

    def prism(self,mat,lower,upper,bevel=0):
        # Put the textile inside the reveal, just ahead of the opaque game glazing.
        if mat in ("Blind","Curtain") and self.group not in ("Shop","Piers"):
            lower,upper=([ (x,y-.137,z) for x,y,z in points ] for points in (lower,upper))
        if mat in works.GLASS:
            # The opening number belongs to a complete light, before any edge split.
            bevel=0
            start=len(self.parts[self.group,bevel][0])
            x,y,z=[sum(axis)/len(axis) for axis in zip(*(self.transform(p) for p in lower+upper))]
            if self.cell is None:
                number=0
            elif self.side in (1,2):
                floor=max(0,min(3,int((z-.72)//3.22)))
                number=49+floor*6+round((7-x)/2.8) if self.side==2 else 81+floor*2+int(y>5)
            else:
                number=works.opening(x,z)+(24 if y<-.74 else 0)
            for v in range(start,start+len(lower+upper)):
                self.glazing[self.group,v]=number
        super().prism(mat,lower,upper,bevel)

    def objects(self,materials):
        for ob in super().objects(materials):
            mesh=ob.data
            group=ob.name.split(".")[0]
            mesh.uv_layers.new(name="Opening")
            chart=mesh.uv_layers.new(name="Masonry")
            ids=mesh.uv_layers["Opening"]
            mesh.uv_layers.active_index=0
            if self.cell is not None:
                mesh.calc_loop_triangles()
                for tri in mesh.loop_triangles:
                    if tri.normal.y>-.01:
                        continue
                    coords=[tuple(mesh.vertices[v].co) for v in tri.vertices]
                    if max(abs(p[1]) for p in coords)<2.52:
                        self.triangles.append(coords)
            for face in mesh.polygons:
                material=mesh.materials[face.material_index].name
                if material in works.GLASS:
                    number,={self.glazing[group,idx] for idx in face.vertices}
                    if number:
                        self.ids.add(number)
                    heights=[mesh.vertices[i].co.z for i in face.vertices]
                    base=min(heights)
                    height=max(max(heights)-base,.001)
                    value=variation.seed(self.key,"glass/"+str(number))%127
                    for j in face.loop_indices:
                        ids.data[j].uv=((number+.5)/256,(value+.5)/128)
                        z=mesh.vertices[mesh.loops[j].vertex_index].co.z
                        chart.data[j].uv=((z-base)/height,z/18)
                if material in works.WALL:
                    for j in face.loop_indices:
                        x,y,z=mesh.vertices[mesh.loops[j].vertex_index].co
                        main=abs(face.normal.y)>=abs(face.normal.x)
                        # Atlas cells are 20 m by 20 m. The back and sides take
                        # the generic field in a separate sheet, without front AO.
                        f=self.cell is not None and main and y<1
                        u=x if main else y-self.depth*.5
                        if f:
                            tu=(u+10)/20
                            tv=(z+.5)/20
                            chart.data[j].uv=((tu+self.cell%2)*.5,(tv+self.cell//2)*.5)
                        else:
                            chart.data[j].uv=(2+(u+10)/20,(z+.5)/20)
            for vertex in mesh.vertices:
                vertex.co.y-=self.depth*.5
                if self.mirror:
                    vertex.co.x*=-1
            if self.mirror:
                for p in mesh.polygons:
                    p.flip()
            mesh.update()
            yield ob


def export(name,fn,depth=0,style=None,cell=None,**extra):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    model=Asset(depth,style.key if style else name,cell,style.mirror if style else False)
    fn(model)
    used={slot for _,_,slots in model.parts.values() for slot in slots}
    materials={k:build.make_material(k) for k in sorted(used)}
    info=build.write_mesh(name,lambda _:None,materials,OUT,model)
    if model.triangles:
        np.save(OUT/(name+".npy"),np.asarray(model.triangles,dtype=np.float32))
    info.update(extra,name=name,openings=sorted(model.ids))
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/(name+".blend")),compress=True)
    return info


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    # Surface chart indices follow the parcel, even if a source list is reordered.
    saved=json.loads((SOURCE/"Flats.json").read_text())
    by_number={row["address"]:row for row in saved}
    if len(saved)!=len(works.HOMES) or set(by_number)!={n for n,_,_ in works.HOMES}:
        raise ValueError("Unexpected or duplicate tram works address")
    records={}
    for idx,(n,_,_) in enumerate(works.HOMES):
        row=by_number[n]
        style=variation.address(row["settings"]["key"])
        if json.loads(json.dumps(vars(style)))!=row["settings"]:
            raise ValueError(f"Appearance changed for number {n}")
        name=f"SM_Works{n}"
        x,y=row["centre"]
        info=export(name,lambda m:works.render_home(m,style,n==30),10.43,style,idx,
                    centre=[x,y+5.215],footprint_m=[17.3,10.43],address=n,appearance=row["settings"])
        records[name]=info
        if n==30:
            for num in works.SITES:
                assert num not in info["openings"]
                for broken in (False,True):
                    key=f"SM_Flat30_{num}"+("_Lost" if broken else "_Whole")
                    records[key]=export(key,lambda m:works.insert(m,style,num,broken),10.43,style,idx,
                                        centre=info["centre"],opening=num,broken=broken)
                    assert records[key]["openings"]==([] if broken else [num])
    records["SM_TramPaving"]=export("SM_TramPaving",works.tramway)
    records["SM_Foundry"]=export("SM_Foundry",lane.works,16)
    records["SM_RepairShop"]=export("SM_RepairShop",lane.shops,8.26)
    for key,(span,depth,n,kind,seed) in works.NEIGHBOURS.items():
        lot=urban.Lot(0,0,span,depth,n,kind)
        records[key]=export(key,lambda m:urban.residential(m,lot,seed))
    slots={k for spec in records.values() for k in spec["slots"]}
    surfaces={k:block.SURFACES[k] for k in sorted(slots)}
    (OUT/"works.json").write_text(json.dumps(dict(assets=records,surfaces=surfaces),indent=1))
    print("Works exported",len(records),"meshes",len(slots),"materials",flush=True)


if __name__=="__main__":
    main()
