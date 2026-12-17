"""Import the single-sided hedges into an empty, physical Court staging folder."""
import json
import os
from pathlib import Path
import sys

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vale_hauler_import import BRUSH, import_part, material, rules
from vale_hauler_rules import BRIAR_NAMES, CUT_NAMES, check_targets, checked_thorn, stage_root


def run():
    project = ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())
    root = stage_root(project, __file__)
    target = root/'Content/Environment/Dressing/Meshes'
    check_targets(target, [*BRIAR_NAMES, *CUT_NAMES, 'M_ValeThorn'])
    folder = Path(os.environ['CONTENTION_VALE_THORN']).resolve(strict=True)
    jobs = checked_thorn(folder, rules.check_record)
    if len(jobs) != 10:
        raise RuntimeError('Expected seven sections and three cut patches')
    mat = material('M_ValeThorn', BRUSH, two_sided=False)
    if (mat.get_editor_property('two_sided') or
            not mat.get_editor_property('used_with_instanced_static_meshes')):
        raise RuntimeError('Wrong hedge material settings')
    report = []
    for path, row in jobs:
        actual = import_part(path, row, mat, BRUSH)
        if actual['triangles'] != row['triangles'] or actual['materials'] != [mat.get_path_name()]:
            raise RuntimeError('Unexpected import '+row['name'])
        report.append(actual)
    (root/'Saved/vale_thorn_import.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    ue.log('Vale thorn checked seven sections and three cut patches')


if __name__ == '__main__':
    run()
