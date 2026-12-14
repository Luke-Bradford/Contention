"""Add the faction dye to the role 1 parent. Keep its existing linked surface inputs and pack code."""
import sys,json
from pathlib import Path
import unreal as u
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from twill_dye import TRIAL,ROOT,MODE,BAG,PARENT,inputs,code,independent,digest

if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=TRIAL:raise ValueError("Check project")
parent=u.load_asset("/Game/"+PARENT[8:-7])
mel=u.MaterialEditingLibrary
node=mel.get_material_property_input_node(parent,u.MaterialProperty.MP_BASE_COLOR)
if not isinstance(node,u.MaterialExpressionCustom):raise ValueError("Missing existing canvas")
if node.get_editor_property("code").replace("\r","").strip()!=BAG.read_text(encoding="utf8").strip():
    raise ValueError("Unexpected parent code")
node.set_editor_property("code",code())
mel.recompile_material(parent)
if not u.EditorAssetLibrary.save_loaded_asset(parent,False):raise ValueError("Save failed")
record=dict(mode=MODE,inputs=inputs(),files={PARENT:digest(TRIAL/PARENT)})
independent(ROOT/"bindings.json",ROOT).write_text(json.dumps(record,indent=1))
u.log("Verified the single EDP dye parent")
