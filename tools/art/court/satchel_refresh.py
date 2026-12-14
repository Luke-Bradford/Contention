"""Recompile only the shared parent if a shader edit follows the private import."""
from pathlib import Path
import json,sys
import unreal as u
sys.path.insert(0,str(Path(__file__).resolve().parent))
from satchel_project import TRIAL,ROOT,REPORT,PARENT,CANVAS,SUIT,read,digest,code,inputs,independent

if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:raise ValueError("Check project")
record=read(independent(REPORT,ROOT))
for key,sha in record["files"].items():
    if digest(independent(TRIAL/key,TRIAL))!=sha:raise ValueError(key)
now=inputs()
if set(now)!=set(record["inputs"]):raise ValueError("Input set")
for key,sha in now.items():
    if key not in (str(CANVAS),str(SUIT)) and record["inputs"][key]!=sha:raise ValueError(key)

parent=u.load_asset("/Game/"+PARENT[8:-7])
mel=u.MaterialEditingLibrary
node=mel.get_material_property_input_node(parent,u.MaterialProperty.MP_BASE_COLOR)
if not isinstance(node,u.MaterialExpressionCustom):raise ValueError("Expected the shared parent")
node.set_editor_property("code",code())
mel.recompile_material(parent)
if not u.EditorAssetLibrary.save_loaded_asset(parent,False):raise ValueError("Save failed")
record["inputs"]=now
record["files"][PARENT]=digest(TRIAL/PARENT)
REPORT.write_text(json.dumps(record,indent=1))
u.log("Verified new canvas code")
