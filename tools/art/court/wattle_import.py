"""Import seven standing and three broken sections on a physical copy with the Thorn material."""

from pathlib import Path

import unreal as ue

import brew
from vale_hauler_import import BRUSH, import_part, rules
from vale_hauler_rules import BRIAR_NAMES, CUT_NAMES, checked_hedges, check_targets


def install(root, folder):
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve(strict=True)
    brew.private_stage(root, project)
    check_targets(project / "Content/Environment/Dressing/Meshes", BRIAR_NAMES + CUT_NAMES)
    mat = ue.load_asset(BRUSH + "/M_ValeThorn")
    if (
        not mat
        or mat.get_editor_property("two_sided")
        or not mat.get_editor_property("used_with_instanced_static_meshes")
    ):
        raise ValueError("Load the existing single-sided Thorn material before importing")
    jobs = checked_hedges(folder, rules.check_record, "wattle_release.json")
    jobs.extend(checked_hedges(folder / "Cut", rules.check_record, "wattle_cut.json", CUT_NAMES))
    for path, row in jobs:
        actual = import_part(path, row, mat, BRUSH)
        if actual["triangles"] != row["triangles"] or actual["materials"] != [mat.get_path_name()]:
            raise ValueError("Unexpected import " + path.name)
