"""Build or upgrade run 13 wrecks. Reimport only bodies that need new Nanite residency."""
import os
from pathlib import Path
import sys

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from combat_import import api, FOLDER, LIB, REPO
import wreck_char
from wreck_char import FOLDER13
from wreck_records import PAIRS, UNITS, records, socket_cm, split_records

PANELS = FOLDER13+'/Doors'
OLD = FOLDER+'/M_BurntSteel.M_BurntSteel'
NEW = wreck_char.PATH+'.'+wreck_char.NAME
# Keep the outline at the door cut when only root pages are available.
RESIDENT_KB = 256
LIGHT_BODIES = {f'SM_{u}_{s}{tail}' for u in UNITS if u.endswith('_ltv')
                for s, _ in PAIRS.values() for tail in ('', '_carrier')}


def needs_detail(mesh):
    if mesh.get_name() not in LIGHT_BODIES:
        return False
    settings = mesh.get_editor_property('nanite_settings')
    return settings.get_editor_property('target_minimum_residency_in_kb') < RESIDENT_KB


def apply_finish(mesh, material):
    changed = False
    if needs_detail(mesh):
        # Modify a copy so the editor can detect the change and rebuild the Nanite data.
        settings = mesh.get_editor_property('nanite_settings').copy()
        settings.set_editor_property('target_minimum_residency_in_kb', RESIDENT_KB)
        mesh.set_editor_property('nanite_settings', settings)
        changed = True
    if mesh.get_material(0) != material:
        mesh.set_material(0, material)
        changed = True
    return changed


def extra_sockets(row):
    if 'turret_ring_m' in row:
        yield 'Turret', socket_cm(row)
    yield from row.get('panel_sockets_cm', {}).items()


def check(mesh, row, folder, upgrading=False):
    path = folder+'/'+row['name']+'.'+row['name']
    if not isinstance(mesh, ue.StaticMesh) or mesh.get_path_name() != path:
        raise ValueError('Missing or redirected mesh '+path)
    if not upgrading and needs_detail(mesh):
        raise ValueError('Check Nanite residency on '+path)
    allowed = (OLD, NEW) if upgrading else (NEW,)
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
        apply_finish(mesh, material)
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


def existing(rows, folder, upgrading=False):
    meshes = {}
    for name, row in rows.items():
        mesh = LIB.load_asset(folder+'/'+name)
        check(mesh, row, folder, upgrading)
        meshes[name] = mesh
    return meshes


def run(root, verify=False, upgrade=False, doors=None):
    if upgrade and (verify or doors is not None):
        raise ValueError('Run upgrade alone, before the optional panel pass')
    rows = records(root, api.read_record)
    if upgrade:
        # Check the entire installed set first. An interrupted save can resume with mixed bindings.
        meshes = existing(rows, FOLDER13, upgrading=True)
        material = wreck_char.material(False)
        for name, mesh in meshes.items():
            # A settings-only rebuild can replace the imported bounds with the simplified
            # fallback's box. Reimport this body to keep its original footprint and sockets.
            if needs_detail(mesh):
                install(root, {name: rows[name]}, FOLDER13, material)
            elif apply_finish(mesh, material):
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
    ue.log(f'Checked {len(rows)} wreck parts, verify={verify}, upgrade={upgrade}')


def flag(name):
    value = os.environ.get(name, '0')
    if value not in ('0', '1'):
        raise ValueError(name)
    return value == '1'


if __name__ == '__main__':
    ash = os.environ.get('CONTENTION_WRECK_DOORS')
    run(Path(os.environ.get('CONTENTION_WRECKS', REPO/'Saved/Court/Wreck1040/Import')),
        verify=flag('CONTENTION_WRECK_VERIFY'), upgrade=flag('CONTENTION_WRECK_UPGRADE'),
        doors=Path(ash) if ash else None)
