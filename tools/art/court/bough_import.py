"""Import into a fresh, physical Reload stage. Never run in the game project."""

from pathlib import Path

import unreal as ue

import bough_checks as checks
from vale_hauler_import import BRUSH, import_part, material, rules


def run(folder):
    project = ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())
    jobs = checks.prepare(project, Path(folder), rules.check_record)
    mat = material(checks.MATERIAL, BRUSH, two_sided=False)
    if mat.get_editor_property("two_sided") or not mat.get_editor_property("used_with_instanced_static_meshes"):
        raise RuntimeError("Unexpected plant material")
    for path, row in jobs:
        actual = import_part(path, row, mat, BRUSH)
        if actual["triangles"] != row["triangles"] or actual["materials"] != [mat.get_path_name()]:
            raise ValueError("Unexpected import " + row["name"])
        ue.log("Bough checked " + row["name"])
