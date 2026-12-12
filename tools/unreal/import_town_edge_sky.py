"""Imports a prepared sky (town_edge_hdri.py output, a long-lat Radiance .hdr) as a texture cube asset for the TownEdge sky light (#754, arm B).

Run: UnrealEditor-Cmd.exe <repo>\\Contention.uproject -run=pythonscript -script="<repo>/tools/unreal/import_town_edge_sky.py <file.hdr> <AssetName>" -unattended
The asset lands in /Game/Lighting/<AssetName> (Content is not in git: the .hdr stays under D:/Contention/work/754). An existing asset of that name is replaced.
The asset's class is logged: a long-lat HDR must come in as a TextureCube for a sky light's cubemap slot (the importer does that for 2:1 HDR files of a power-of-two size)."""
import sys

import unreal

args = sys.argv[1:]
if len(args) != 2:
    raise RuntimeError("usage: import_town_edge_sky.py <file.hdr> <AssetName>")
src, name = args
task = unreal.AssetImportTask()
task.set_editor_property("filename", src)
task.set_editor_property("destination_path", "/Game/Lighting")
task.set_editor_property("destination_name", name)
task.set_editor_property("replace_existing", True)
task.set_editor_property("automated", True)
task.set_editor_property("save", True)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
asset = unreal.load_asset(f"/Game/Lighting/{name}")
if asset is None:
    raise RuntimeError(f"import of {src} made no asset")
print(f"CONTENTION sky import: /Game/Lighting/{name} is a {asset.get_class().get_name()}")
unreal.log_warning(f"CONTENTION sky import: /Game/Lighting/{name} is a {asset.get_class().get_name()}")
