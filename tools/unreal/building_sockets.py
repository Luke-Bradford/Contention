"""Window sockets on a run-20 building mesh (#708), for setup_building_windows.py and setup_buildings_r20.py. No side effects on import.

The game stands garrisoned men at these (ContentionGarrisonWindows): Window_00, Window_01, ... one per pane of the model's glass, from
building_r20.glazing_panes / window_sockets.
"""
import unreal

import building_r20


def set_window_sockets(mesh, glb_data):
    """Replace the mesh's Window_ sockets with the panes of its LOD0 GLB; returns how many. Raises SystemExit when the mesh's bounds
    (plan and top) are not the file's under window_sockets' axis mapping (the sockets would land in the wrong place). Old sockets are removed by
    name: a mesh's socket list is protected from Python (#968)."""
    lo, hi = building_r20.glb_bounds(glb_data)
    want_lo, want_hi = building_r20.gltf_bounds_cm(lo, hi)
    box = mesh.get_bounding_box()
    got_lo, got_hi = (box.min.x, box.min.y, box.min.z), (box.max.x, box.max.y, box.max.z)
    # Plan (x, y) both ways and the top; not the bottom: SM_village_house_2 reports 15 cm under its file's ground while its plan and
    # top match to a millimetre (not from its LOD files, whose bottoms are all 0), so the bottom says nothing about the axes.
    worst = max(abs(g - w) for g, w in zip(got_lo[:2] + got_hi, want_lo[:2] + want_hi))
    if worst > building_r20.SIZE_TOLERANCE_M * 100.0:
        raise SystemExit(f"{mesh.get_name()}: bounds {got_lo} {got_hi} cm are not the file's {want_lo} {want_hi} under the window "
                         f"sockets' axes ({worst:.1f} cm off)")
    for i in range(building_r20.MAX_WINDOWS):
        old = mesh.find_socket(f"{building_r20.WINDOW_SOCKET}{i:02d}")
        if old:
            mesh.remove_socket(old)
    sockets = building_r20.window_sockets(building_r20.glazing_panes(glb_data))
    for name, (x, y, z), yaw, (sx, sy, sz) in sockets:
        socket = unreal.StaticMeshSocket(outer=mesh)
        socket.set_editor_property("socket_name", name)
        socket.set_editor_property("relative_location", unreal.Vector(x, y, z))
        socket.set_editor_property("relative_rotation", unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
        socket.set_editor_property("relative_scale", unreal.Vector(sx, sy, sz))
        mesh.add_socket(socket)
    return len(sockets)


def check_window_sockets(mesh, count):
    """Raise SystemExit unless the mesh carries Window_00 .. Window_<count - 1> and no more: run on the mesh loaded again after the save
    (review lesson 59: an importer that adds sockets reads them back)."""
    names = [f"{building_r20.WINDOW_SOCKET}{i:02d}" for i in range(building_r20.MAX_WINDOWS)]
    have = [n for n in names if mesh.find_socket(n)]
    if have != names[:count]:
        raise SystemExit(f"{mesh.get_name()}: {len(have)} window sockets after the save, expected {count}")
