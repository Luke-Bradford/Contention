"""Build each proof asset separately. Local binary handoff in Saved/Court/Proof."""
import json
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import architecture
import block
import build
import street
import utility
import team

OUT = build.OUT / "Proof"
A = "SM_Court12_R2"
B = A + "_Structural"
C = "SM_Court14"


def opening(p):
    x,y,z = p
    if z > block.EAVES:
        return 0
    if abs(x) > 10:
        side, u, distance = (1 if x > 0 else 3), y, abs(x)-10.5
    else:
        side, u, distance = (0 if y < 0 else 2), x, abs(y)-6
    if side in (2,3):
        u = -u
    floor = max(0,min(3, int((z-block.GROUND)//3)))
    return 1+28*side+floor*7+round(u/3)+3+(112 if distance>.7 else 0)


class Facade(build.Model):
    def __init__(self, style):
        super().__init__()
        self.style = style
        self.ids = set()
        self.panes = {}

    def prism(self, mat, lower, upper, bevel=0):
        if self.style.annex and mat == "Brick":
            mat = "Render"
        if mat == "Pane" and self.group == "Roof":
            mat = "Iron"
        if mat == "Pane":
            assert bevel == 0
            first = len(self.parts[self.group, bevel][0])
            points = [self.transform(p) for p in lower + upper]
            value = opening([sum(axis)/len(points) for axis in zip(*points)])
            for i in range(first, first+len(points)):
                self.panes[self.group, i] = value
        super().prism(mat, lower, upper, bevel)

    def objects(self, materials):
        for obj in super().objects(materials):
            mesh = obj.data
            uv = mesh.uv_layers.new(name="OpeningOrWear")
            mesh.uv_layers.active_index = 0
            for face in mesh.polygons:
                material = mesh.materials[face.material_index].name
                if material == "Pane":
                    # ID from the centre of the solid. Top and bottom faces share
                    # the storey of their opening even at a balcony threshold.
                    value, = {self.panes[obj.name.split(".")[0], i] for i in face.vertices}
                    self.ids.add(value)
                    for j in face.loop_indices:
                        uv.data[j].uv = ((value+.5)/256, ((value*73)%127+.5)/128)
                elif material in ("Brick", "Render"):
                    for j in face.loop_indices:
                        x,y,z = mesh.vertices[mesh.loops[j].vertex_index].co
                        # Two wall charts, paired opposing faces.
                        main = abs(face.normal.y) >= abs(face.normal.x)
                        scar = 1 if self.style.damaged and y < -5.61 and main else 0
                        uv.data[j].uv = (scar+((x+11) if main else (y+29))/36, z/18)
            yield obj


def save(name, fn, extra, model=None, **metadata):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    block.SURFACES.update(extra)
    materials = {key: build.make_material(key) for key in block.SURFACES}
    info = build.write_mesh(name, fn, materials, OUT, model)
    if isinstance(model, Facade):
        info["openings"] = sorted(model.ids)
        assert 0 not in model.ids
    info.update(name=name, revision=2, **metadata)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / (name+".blend")))
    (OUT / (name+".json")).write_text(json.dumps(info, indent=2), encoding="utf-8")
    return info


def houses():
    pair = []
    for name, state in ((A,0),(B,2),(C,0)):
        style = architecture.Court(state==2, name==C)
        pair.append(save(name, style, architecture.SURFACES, Facade(style), state=state,
                         building_id="court14" if name==C else "court12", footprint_m=[21,12],
                         projections_m={"-X":.47,"+X":.47,"-Y":2.454,"+Y":2.454}))
    assert pair[0]["bounds"] == pair[1]["bounds"]
    assert set(pair[1]["openings"]) < set(pair[0]["openings"])
    print("PASS identical state bounds", pair[0]["bounds"], "removed openings",
          sorted(set(pair[0]["openings"])-set(pair[1]["openings"])))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else ["houses","street","team"]
    if "houses" in args:
        houses()
    if "street" in args:
        save("SM_CourtWagon",utility.wagon,utility.SURFACES)
        save("SM_CourtYard",street.scene,{**street.SURFACES,**architecture.SURFACES})
        save("SM_CourtPaving",block.street,{})
    if "team" in args:
        for leader in (True,False):
            team.save(OUT,leader)
