"""Rebind the two ground maps in the same standing west lane study, in memory only."""

from hashlib import sha256
import json
from pathlib import Path

import unreal as ue
import alder_study
import brew
import import_vale_ground as importer
import pannier_study


def samples(mat):
    """Find the two fixed samples, leaving the scans and runtime parameters alone."""
    lib = ue.MaterialEditingLibrary
    nodes = [
        lib.get_material_property_input_node(mat, prop)
        for prop in (
            ue.MaterialProperty.MP_BASE_COLOR,
            ue.MaterialProperty.MP_ROUGHNESS,
            ue.MaterialProperty.MP_NORMAL,
        )
    ]
    seen = set()
    found = {}
    while nodes:
        node = nodes.pop()
        if not node or node.get_path_name() in seen:
            continue
        seen.add(node.get_path_name())
        if isinstance(node, ue.MaterialExpressionTextureSample):
            tex = node.get_editor_property("texture")
            for key in ("albedo", "substrate"):
                if tex and tex.get_name() == "T_ValeGround_" + key.title():
                    if key in found:
                        raise ValueError("Repeated ground map " + key)
                    found[key] = node
        nodes.extend(lib.get_inputs_for_material_expression(mat, node))
    if set(found) != {"albedo", "substrate"}:
        raise ValueError("Missing original map samples")
    return found


def inputs(folder):
    release = json.loads(Path(__file__).with_name("till_release.json").read_bytes())
    if release != json.loads((folder / "till.json").read_bytes()) or release["ground"] != json.loads(
        (folder / "ground.json").read_bytes()
    ):
        raise ValueError("Unreviewed field release")
    files = {}
    for key in ("albedo", "substrate", "detail"):
        rec = release[key] if key == "detail" else release["ground"][key]
        path = folder / rec["file"]
        if (
            path.resolve(strict=True).parent != folder.resolve(strict=True)
            or sha256(path.read_bytes()).hexdigest() != rec["sha256"]
        ):
            raise ValueError("Mismatched tillage layer " + key)
        files[key] = path, "T_Till_" + key + "_" + rec["sha256"][:16]
    rec = release["litter"]
    path = folder / rec["file"]
    if path.resolve(strict=True).parent != folder.resolve(strict=True):
        raise ValueError("Stubble outside package")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != rec["sha256"]:
        raise ValueError("Different stubble placement")
    sprays = json.loads(raw)
    if len(sprays) != rec["count"]:
        raise ValueError("Wrong spray count")
    return files, sprays


def load_maps(files):
    assets = ue.EditorAssetLibrary
    content = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_content_dir()))
    folder = content / importer.FOLDER.removeprefix("/Game/")
    names = [name for _, name in files.values()]
    if len(set(names)) != len(names):
        raise ValueError("Repeated field destination")
    for name in names:
        if assets.does_asset_exist(importer.FOLDER + "/" + name) or (folder / (name + ".uasset")).exists():
            raise FileExistsError(name)
    result = {}
    pending = []
    try:
        for key, (path, name) in files.items():
            pending.append(importer.FOLDER + "/" + name)
            tex = importer.import_texture(path, name, "colour" if key == "albedo" else "mask")
            if key == "detail":
                tex.set_editor_property(
                    "compression_settings", ue.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP
                )
                tex.set_editor_property("srgb", False)
                tex.set_editor_property("never_stream", True)
                tex.modify(True)
                if not ue.EditorAssetLibrary.save_loaded_asset(tex, False):
                    raise RuntimeError(name)
            if not tex or tex.get_editor_property("srgb") != (key == "albedo"):
                raise ValueError(name)
            result[key] = tex
    except Exception:
        for target in reversed(pending):
            try:
                if assets.does_asset_exist(target) and not assets.delete_asset(target):
                    ue.log_warning("Discard this disposable project after failure at " + target)
            except Exception as error:
                ue.log_warning(f"Could not unwind {target}: {error}")
        raise
    return result


class Study(alder_study.Study):
    def seed(self, z, pair):
        from course_study import full_detail
        from muzzle_gpu import transform
        from reed_contact import crush
        from tread_grade import on_mesh

        clumps = {}
        pressed = []
        for k, x, y, a, w, h in self.sprays:
            kind = ("Seed", "Trash", "Bent", "Straw")[int(k) // 2]
            name = f"SM_Reed_{kind}_{int(k) % 2}"
            if name not in clumps:
                mesh = full_detail(alder_study.DEST + "/" + name)
                clumps[name] = self.make_batch(mesh)
                clumps[name].set_cast_shadow(kind in ("Bent", "Straw"))
            level = on_mesh(z, x, y)
            group = clumps[name]
            lateral = w * (0.67 + 0.36 * (h - 0.4))
            i = group.add_instance(transform(x, -y, level, (w, lateral, h), -a))
            load, direction = crush(self.mask, self.route, x, y, w, False)
            if load > 0.0:
                height = h * (1.0 - 0.973 * load)
                span = w * (1.0 - 0.42 * load)
                yaw = direction if load > 0.8 else a
                t = transform(
                    x, -y, level - 0.038 * load, (span, lateral * (1.0 - 0.42 * load), height), -yaw
                )
                pressed.append((group, i, t))
        if pressed:
            pair("Upright")
            for group, i, pose in pressed:
                if not group.update_instance_transform(i, pose, False, True, True):
                    raise RuntimeError("Unable to flatten a stem")
        counts = {key: g.get_instance_count() for key, g in clumps.items()}
        if sum(counts.values()) != len(self.sprays):
            raise RuntimeError("Lost stubble")
        ue.log(f"TILL counts {counts}, pressed {len(pressed)}")

    def render(self, world, frame, armour, z):
        def compare(name, h, yaw):
            frame(name, h, yaw)
            if name != "Cross" or h != 40:
                return
            mat = ue.load_asset(importer.FOLDER + "/M_ValeGround")
            mid = self.ground.get_material(0)
            if not isinstance(mid, ue.MaterialInstanceDynamic):
                raise ValueError("Expected the moving tread and planted ground material")
            nodes = samples(mat)
            maps = load_maps(self.files)

            def pair(label):
                ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
                for prefix in ("Control", ""):
                    for height in (150, 40):
                        frame(prefix + label, height, yaw)

            for key, node in nodes.items():
                node.set_editor_property("texture", maps[key])
            ue.MaterialEditingLibrary.recompile_material(mat)
            mid.set_texture_parameter_value("ReedMask", maps["detail"])
            pair("Soil")
            self.seed(z, pair)
            pair("Worked")
            mid.set_scalar_parameter_value("TreadAmount", 0.0)
            pair("NoPrints")
            mid.set_scalar_parameter_value("TreadAmount", 1.0)
            pair("Returned")

        super().render(world, compare, armour, z)


def drive_folder(root, fallow):
    name = "Trample" if fallow else "Drive"
    folder = root / name
    pins = json.loads(Path(__file__).with_name("till_traces.json").read_bytes())[name]
    for key, expected in pins.items():
        data = (folder / key).read_bytes()
        if key == "poses.txt":
            data = data.replace(b"\r\n", b"\n")
        if sha256(data).hexdigest() != expected:
            raise ValueError("Unexpected " + name + " input " + key)
    return folder


def record(root, kit, dest, *, fallow=False, study_type=Study, route_from=drive_folder):
    """Install the selected drive on a fresh baseline and bind that same trace to the hull and stems."""
    import tread_study

    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    files, sprays = inputs(kit)
    route = route_from(root, fallow)
    if dest.exists():
        raise FileExistsError(dest)
    tread_study.install(root, route)
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")

    def study(_drive, field, organic):
        instance = study_type(route, field, organic)
        instance.files = files
        instance.sprays = sprays
        return instance

    pannier_study.record(root, dest, passage=study)
