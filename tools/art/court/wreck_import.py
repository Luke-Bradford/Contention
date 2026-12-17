"""Unreal Python. The run 13 set lives separately from the current #907 models."""
import os
from pathlib import Path
import sys

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from combat_import import api, FOLDER, LIB, paint, REPO
from wreck_records import records, socket_cm

FOLDER13 = FOLDER + '/Wreck13'


def check(mesh, row):
    api.check_against_record(mesh, row)
    desc = api.describe(mesh)
    material = mesh.get_material(0)
    if (not desc['nanite'] or not desc['triangles'] or not material or
            material.get_path_name() != FOLDER+'/M_BurntSteel.M_BurntSteel' or
            not material.get_editor_property('used_with_nanite')):
        raise ValueError(desc)
    for name, xyz in [('Turret', socket_cm(row)), *api.rules.attach_sockets_cm(row)]:
        socket = mesh.find_socket(name)
        if not socket:
            raise ValueError(f"{row['name']} lacks {name}")
        pos = socket.get_editor_property('relative_location')
        if max(abs(a-b) for a, b in zip((pos.x, pos.y, pos.z), xyz)) > .01:
            raise ValueError(f"{row['name']} {name} moved")


def run(root, verify=False):
    rows = records(root, api.read_record)
    if not verify:
        material = paint('BurntSteel')
    for name, row in rows.items():
        if verify:
            mesh = LIB.load_asset(FOLDER13+'/'+name)
        else:
            mesh = api.import_mesh(str(root/'Vehicles'/f'{name}.fbx'), FOLDER13, row)
            mesh.set_material(0, material)
            old = mesh.find_socket('Turret')
            if old:
                mesh.remove_socket(old)
            socket = ue.StaticMeshSocket(outer=mesh)
            socket.set_editor_property('socket_name', 'Turret')
            socket.set_editor_property('relative_location', ue.Vector(*socket_cm(row)))
            mesh.add_socket(socket)
            if not LIB.save_loaded_asset(mesh, False):
                raise RuntimeError(name)
        check(mesh, row)
    ue.log(f'Checked {len(rows)} wreck parts, verify={verify}')


if __name__ == '__main__':
    run(Path(os.environ.get('CONTENTION_WRECKS', REPO/'Saved/Court/Wreck1040/Import')),
        verify=os.environ.get('CONTENTION_WRECK_VERIFY') == '1')
