"""Clear, matched Vale study with a separate pass for vegetation and contact."""

import hashlib
import json
from math import cos, sin
from pathlib import Path
from random import Random

import brew
import furrow_study
import import_vale_ground as importer
import tread_material
import tread_study
import unreal as ue
from course_study import full_detail
from muzzle_gpu import transform
from reed_contact import crush
from tread_grade import on_mesh
from vale_hauler_import import BRUSH, import_part, material, rules
from vale_hauler_rules import check_targets
from vale_map_digest import map_digests


def install(root, folder, kit):
    """Import only on top of the clean physical copies for the tread study."""
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    brew.private_stage(root, project)
    rows = json.loads(Path(__file__).with_name("reed_release.json").read_bytes())
    if rows != json.loads((kit / "reed.json").read_bytes()):
        raise ValueError("Wrong grass and bramble release")
    name = "M_Reed"
    check_targets(project / "Content/Environment/Dressing/Meshes", [name] + [r["name"] for r in rows])
    jobs = []
    for row in rows:
        path = kit / (row["name"] + ".fbx")
        if (
            row != json.loads(path.with_suffix(".json").read_bytes())
            or hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]
        ):
            raise ValueError(path)
        jobs.append((path, rules.check_record(row)))
    tread_study.install(root, folder)
    mat = material(name, BRUSH, two_sided=True)
    for path, row in jobs:
        actual = import_part(path, row, mat, BRUSH)
        if actual["triangles"] != row["triangles"] or actual["materials"] != [mat.get_path_name()]:
            raise ValueError(row["name"])
        ue.log("Reed " + str(actual))


SURFACE = """
float2 uv=AreaUV.xy;
float enabled=all(uv>0.) && all(uv<1.) ? saturate(Amount) : 0.;
float apron=TrackData.g;
float ridge=TrackData.r-.5;
float growth=TrackData.b;
float turf=smoothstep(.49,.65,growth);
float patch=smoothstep(.68,1.,growth);
float valid=smoothstep(.0,.33,growth)*enabled;
float3 ground=Prior.rgb;
float mean=dot(ground,float3(.26,.59,.15));
ground=lerp(ground,mean.xxx,.16*enabled);
float3 cut=ground*float3(.68,.66,.71)*(.81+.54*smoothstep(.29,.43,growth));
float3 stems=lerp(float3(.49,.48,.41),float3(.83,.641,.489),patch);
float3 field=lerp(cut,ground*stems,turf);
float3 litter=float3(.052,.031,.014)*(.84+ridge);
field=lerp(field,litter,.44*apron);
field*=max(.14,1.+ridge*.57-.59*apron);
return float4(lerp(ground*(1.-.13*enabled),field,valid),lerp(Dry.r,saturate(Dry.r+.28*ridge-.1*apron),valid));
"""
RELIEF = "float heightM = .108*(TrackData.r-.5);"


def ground_layer(folder):
    field = json.loads((folder / "reed_field.json").read_bytes())
    path = folder / "Reed.png"
    if hashlib.sha256(path.read_bytes()).hexdigest() != field["sha256"]:
        raise ValueError("Grass map")
    key = "T_Reed_" + field["sha256"][:16]
    tex = (
        ue.load_asset(importer.FOLDER + "/" + key)
        if ue.EditorAssetLibrary.does_asset_exist(importer.FOLDER + "/" + key)
        else None
    )
    if not tex:
        tex = importer.import_texture(path, key, "mask")
        tex.set_editor_property(
            "compression_settings", ue.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP
        )
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("never_stream", True)
        tex.modify(True)
        if not ue.EditorAssetLibrary.save_loaded_asset(tex, False):
            raise RuntimeError("Field mask")
    mat = ue.load_asset(importer.FOLDER + "/M_ValeGround")
    default = ue.load_asset(importer.FOLDER + "/T_ValeTraffic_Default")
    _, field_outputs = tread_material.connect(mat, tex, prefix="Reed", surface=SURFACE, height=RELIEF)
    track_inputs, _ = tread_material.connect(
        mat, default, surface=tread_material.SURFACE.replace("lerp(.66,1.04,grain)", "lerp(.96,1.19,grain)")
    )
    if track_inputs != field_outputs:
        raise RuntimeError("Track graph bypasses the new field colour, roughness or normal")
    ue.MaterialEditingLibrary.recompile_material(mat)
    return mat, field


class Study(tread_study.Passage):
    def __init__(self, drive, field, organic):
        super().__init__(drive)
        self.field = field
        self.hedges = json.loads((organic / "edges.json").read_bytes())["hedge"]

    def sow(self, add, wanted, plants, trees):
        super().sow(add, wanted, plants, trees)
        self.canopies = [
            (*t["at"], t["height_m"]) for t in trees if 254 < t["at"][0] < 480 and 710 < t["at"][1] < 866
        ]
        self.bushes = [
            (p["x"], p["y"], p["radius"], p["height"])
            for p in plants
            if p["kind"] == "scrub" and 254 < p["x"] < 480 and 710 < p["y"] < 866
        ]

    def meadow(self, data, z, *, height_at=on_mesh, contact=crush):
        mesh = {}
        counts = {}
        # The seeded draw order is part of the paired study. Keep the
        # vegetation fixed between growth and lighting captures.
        rng = Random(4398)

        def place(kind, x, y, a, w, h, variant=None):
            name = kind + "_" + str(rng.randrange(2) if variant is None else variant)
            if name not in mesh:
                mesh[name] = self.make_batch(full_detail(BRUSH + "/SM_Reed_" + name))
                mesh[name].set_cast_shadow(kind in ("Thorn", "Briar"))
            woody = kind in ("Thorn", "Briar")
            load, direction = contact(self.mask, self.route, x, y, w, woody)
            if woody:
                if load > 0:
                    a = direction
                    h *= 1.0 - 0.61 * min(1.0, 2.0 * load)
                w *= 1.0 - 0.42 * load
                h *= 1.0 - 0.81 * load
            else:
                w *= 1.0 - 0.42 * load
                h *= 1.0 - 0.973 * load
                if load > 0.8:
                    a = direction
                if kind in ("Bent", "Straw"):
                    h *= 0.77
                    w *= 0.94
            mesh[name].add_instance(transform(x, -y, height_at(z, x, y) - 0.038 * load, (w, w, h), -a))
            counts[kind] = counts.get(kind, 0) + 1

        for k, x, y, a, w, h in data["instances"]:
            place(("Bent", "Straw", "Seed", "Trash")[int(k) // 2], x, y, a, w, h, int(k) % 2)
        for x, y, r, height in self.bushes:
            a = rng.uniform(0, 6.28)
            place(rng.choice(("Thorn", "Briar")), x, y, a, 0.742 * r, 0.45 * height)
            for _ in range(rng.randrange(1, 5)):
                a += 2.4
                d = r * rng.uniform(0.43, 0.96)
                place("Briar", x + d * cos(a), y + d * sin(a), a, r * 0.57, height * rng.uniform(0.14, 0.31))
        for part in self.hedges:
            x, y = part["xy"]
            if not (254 < x < 480 and 710 < y < 866):
                continue
            for _ in range(rng.randint(1, 4)):
                a = part["yaw"] + rng.choice((1.57, -1.57))
                r = part["radius"] * rng.uniform(0.29, 0.84)
                place(
                    "Thorn",
                    x + r * cos(a),
                    y + r * sin(a),
                    a,
                    rng.uniform(0.61, 1.24),
                    min(1.23, part["height"] * 0.53),
                )
        for x, y, h in self.canopies:
            for k in range(20):
                a = k * 2.4 + rng.uniform(-0.4, 0.4)
                d = h * rng.uniform(0.07, 0.29)
                place(
                    rng.choice(("Thorn", "Briar")),
                    x + d * cos(a),
                    y + d * sin(a),
                    a,
                    rng.uniform(0.79, 1.47),
                    rng.uniform(0.52, 1.93),
                )
        ue.log("Reed instances " + str(counts))

    def render(self, world, frame, armour, z):
        # Retain the exact final track state and mounted vehicle in all three views.
        def baseline(name, h, yaw):
            if name == "After":
                frame("Before", h, yaw)

        super().render(world, baseline, armour, z)
        mat, data = ground_layer(self.field)
        mid = self.ground.create_dynamic_material_instance(0, mat)
        mid.set_texture_parameter_value("TreadMask", ue.load_asset(importer.FOLDER + "/T_StudyTreads"))
        mid.set_vector_parameter_value("TreadArea", ue.LinearColor(336, 752, 1.0 / 64, 0))
        mid.set_scalar_parameter_value("TreadAmount", 1.0)
        mid.set_vector_parameter_value("ReedArea", ue.LinearColor(240, 672, 1.0 / 256, 0))
        mid.set_scalar_parameter_value("ReedAmount", 1.0)
        self.meadow(data, z)
        ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
        for h in (150, 40):
            frame("Growth", h, -90)
        for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.DirectionalLight):
            light = actor.get_component_by_class(ue.DirectionalLightComponent)
            intensity = light.get_editor_property("intensity")
            if intensity > 4:
                actor.set_actor_rotation(ue.Rotator(yaw=-27, pitch=-24), False)
                light.set_intensity(6.24)
                light.set_light_color(ue.LinearColor(1.0, 0.927, 0.834, 1.0), True)
                light.set_editor_property("light_source_angle", 1.13)
                light.set_editor_property("contact_shadow_length", 0.004)
            else:
                light.set_intensity(intensity * 0.779)
                light.set_light_color(ue.LinearColor(0.585, 0.758, 1.0, 1.0), True)
        for h in (150, 40):
            frame("After", h, -90)


def record(root, drive, field, dest):
    plan = (Path(__file__).resolve().parents[3] / "data/maps/brodek_vale/map.json").read_bytes()
    if json.loads((field / "reed_field.json").read_bytes())["map_sha256"] not in map_digests(plan):
        raise ValueError("Wrong field layout")
    organic = root.parent / "Organic"
    furrow_study.record(root, organic, dest, travel=Study(drive, field, organic))
