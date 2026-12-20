"""Matched west lane cameras. Keep the same seated tank, plant transforms and exposures."""

from pathlib import Path
import json

import unreal as ue
from alder_import import DEST
from course_study import full_detail
import pannier_study


def replace_plants(world):
    meshes = json.loads(Path(__file__).with_name("alder_release.json").read_bytes())["meshes"]
    changes = []
    replacements = {}
    for actor in ue.GameplayStatics.get_all_actors_of_class(world, ue.StaticMeshActor):
        for batch in actor.get_components_by_class(ue.InstancedStaticMeshComponent):
            old = batch.get_editor_property("static_mesh")
            if not old or old.get_name() not in meshes:
                continue
            key = old.get_name()
            if key not in replacements:
                replacements[key] = full_detail(DEST + "/" + key)
            changes.append((batch, replacements[key], batch.get_instance_count()))
    for prefix in ("SM_tree_oak_", "SM_grass_", "SM_shrub_", "SM_Reed_", "SM_hedge_"):
        if not any(name.startswith(prefix) for name in replacements):
            raise ValueError("Missing group " + prefix)
    for batch, new, n in changes:
        batch.set_static_mesh(new)
        if batch.get_instance_count() != n or batch.get_editor_property("static_mesh") != new:
            raise ValueError("Lost plant instances")
    ue.log("ALDER plant instances " + str(sum(n for _, _, n in changes)))


class Study(pannier_study.Passage):
    def render(self, world, frame, armour, z):
        def compare(name, h, yaw):
            if name in ("Before", "Paint", "Fitted"):
                frame(name, h, yaw)
            if name != "Fitted" or h != 40:
                return
            key, = (sun for sun in ue.GameplayStatics.get_all_actors_of_class(world, ue.DirectionalLight)
                    if sun.get_component_by_class(ue.DirectionalLightComponent).get_editor_property("intensity") > 4)

            def pair(label, angle):
                # Preserve the same alternating sample pattern as the driving study.
                for height in (150, 40):
                    frame("Control" + label, height, yaw)
                key.set_actor_rotation(ue.Rotator(yaw=angle, pitch=-24), False)
                for height in (150, 40):
                    frame(label, height, yaw)

            pair("OldBack", 60)
            replace_plants(world)
            ue.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")
            pair("NewBack", 60)
            pair("Day", -27)
            pair("Cross", -59)

        super().render(world, compare, armour, z)


def record(root, dest):
    pannier_study.record(root, dest, passage=Study)
