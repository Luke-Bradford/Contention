"""Unreal Python. Extract unique rendered LOD0 points in a private Reload copy."""

import json

import unreal as ue

from ardent_import import DEST
import brew
from brew_import import asset


def xyz(v):
    return v.x, v.y, v.z


def scan(root):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    out = {}
    for key, name in (("hull", brew.FOLDER13 + "/SM_adc_mbt_turret_off"),
                      ("top", brew.FOLDER13 + "/SM_adc_mbt_detached"),
                      ("rack", DEST + "/SM_Ardent_Rack")):
        mesh = asset(name)
        settings = mesh.get_editor_property("nanite_settings")
        if settings.get_editor_property("enabled"):
            settings.set_editor_property("enabled", False)
            mesh.set_editor_property("nanite_settings", settings)
        points = set()
        for i in range(mesh.get_num_sections(0)):
            verts, indices = ue.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, i)[:2]
            points.update(xyz(verts[j]) for j in set(indices))
        socket = (0, 0, 0) if key == "rack" else xyz(
            mesh.find_socket("Turret").get_editor_property("relative_location"))
        out[key] = [socket, sorted(points)]
    with (root / "geometry.json").open("x", encoding="utf-8") as f:
        json.dump(out, f)
