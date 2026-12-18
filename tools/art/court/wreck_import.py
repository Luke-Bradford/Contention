"""Build the run 13 wrecks, or correct their material in place without reimporting FBXs."""
import os
from pathlib import Path
import sys

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from combat_import import api, FOLDER, LIB, REPO
import wreck_char
from wreck_char import FOLDER13
from wreck_records import records, socket_cm, split_records

PANELS = FOLDER13+'/Doors'
OLD = FOLDER+'/M_BurntSteel.M_BurntSteel'
NEW = wreck_char.PATH+'.'+wreck_char.NAME


def extra_sockets(row):
    if 'turret_ring_m' in row:
        yield 'Turret', socket_cm(row)
    yield from row.get('panel_sockets_cm', {}).items()


def check(mesh, row, folder, allowed=(NEW,)):
    path = folder+'/'+row['name']+'.'+row['name']
    if not isinstance(mesh, ue.StaticMesh) or mesh.get_path_name() != path:
        raise ValueError('Missing or redirected mesh '+path)
    api.check_against_record(mesh, row)
    desc = api.describe(mesh)
    material = mesh.get_material(0)
    if (not desc['nanite'] or not desc['triangles'] or not material or
            material.get_path_name() not in allowed or not material.get_editor_property('used_with_nanite')):
        raise ValueError(desc)
    for name, xyz in [*extra_sockets(row), *api.rules.attach_sockets_cm(row)]:
        socket = mesh.find_socket(name)
        if not socket:
            raise ValueError(f"{row['name']} lacks {name}")
        pos = socket.get_editor_property('relative_location')
        if not all(abs(a-b) <= .01 for a, b in zip((pos.x, pos.y, pos.z), xyz)):
            raise ValueError(f"{row['name']} {name} moved")


def install(root, rows, folder, material):
    for name, row in rows.items():
        mesh = api.import_mesh(str(root/'Vehicles'/f'{name}.fbx'), folder, row)
        mesh.set_material(0, material)
        for key, cm in extra_sockets(row):
            old = mesh.find_socket(key)
            if old:
                mesh.remove_socket(old)
            socket = ue.StaticMeshSocket(outer=mesh)
            socket.set_editor_property('socket_name', key)
            socket.set_editor_property('relative_location', ue.Vector(*cm))
            mesh.add_socket(socket)
        check(mesh, row, folder)
        if not LIB.save_loaded_asset(mesh, False):
            raise RuntimeError(name)


def existing(rows, folder, allowed=(NEW,)):
    meshes = {}
    for name, row in rows.items():
        mesh = LIB.load_asset(folder+'/'+name)
        check(mesh, row, folder, allowed)
        meshes[name] = mesh
    return meshes


def run(root, verify=False, rebind=False, doors=None):
    if rebind and (verify or doors is not None):
        raise ValueError('Run rebind alone, before the optional panel pass')
    rows = records(root, api.read_record)
    if rebind:
        # Check the entire installed set first. An interrupted save can resume with mixed bindings.
        meshes = existing(rows, FOLDER13, (OLD, NEW))
        material = wreck_char.material(False)
        for name, mesh in meshes.items():
            if mesh.get_material(0) != material:
                mesh.set_material(0, material)
                check(mesh, rows[name], FOLDER13)
                if not LIB.save_loaded_asset(mesh, False):
                    raise RuntimeError(name)
    elif verify or doors is not None:
        material = wreck_char.material(True)
        existing(rows, FOLDER13)
        if doors is not None:
            panels = split_records(doors, rows, api.read_record)
            if verify:
                existing(panels, PANELS)
            else:
                install(doors, panels, PANELS, material)
            ue.log(f'Checked {len(panels)} wreck door parts, verify={verify}')
    else:
        install(root, rows, FOLDER13, wreck_char.material(False))
    ue.log(f'Checked {len(rows)} wreck parts, verify={verify}, rebind={rebind}')


def flag(name):
    value = os.environ.get(name, '0')
    if value not in ('0', '1'):
        raise ValueError(name)
    return value == '1'


if __name__ == '__main__':
    ash = os.environ.get('CONTENTION_WRECK_DOORS')
    run(Path(os.environ.get('CONTENTION_WRECKS', REPO/'Saved/Court/Wreck1040/Import')),
        verify=flag('CONTENTION_WRECK_VERIFY'), rebind=flag('CONTENTION_WRECK_REBIND'),
        doors=Path(ash) if ash else None)
