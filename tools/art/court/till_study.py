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
    return files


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
            pair("Worked")
            mid.set_scalar_parameter_value("TreadAmount", 0.0)
            pair("NoPrints")
            mid.set_scalar_parameter_value("TreadAmount", 1.0)
            pair("Returned")

        super().render(world, compare, armour, z)


def record(root, kit, dest):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    files = inputs(kit)

    def study(*args):
        instance = Study(*args)
        instance.files = files
        return instance

    pannier_study.record(root, dest, passage=study)
