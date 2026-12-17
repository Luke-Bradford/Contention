"""Exercise both paths without loading the editor."""
from itertools import product
import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


class MaterialUsage(unittest.TestCase):
    def test_usage_and_save(self):
        usage = {'Loam': 'used_with_instanced_static_meshes', 'BurntSteel': 'used_with_nanite', 'Stone': None}
        for (slot, flag), exists, enabled in product(usage.items(), (False, True), (False, True)):
            ue = MagicMock()
            lib = ue.EditorAssetLibrary
            lib.does_asset_exist.return_value = exists
            mat = (lib.load_asset.return_value if exists else
                   ue.AssetToolsHelpers.get_asset_tools().create_asset.return_value)
            mat.get_editor_property.return_value = enabled
            with patch.dict(sys.modules, unreal=ue, asset_import=MagicMock()), \
                    patch.object(sys, 'path', sys.path.copy()):
                api = runpy.run_path(str(Path(__file__).with_name('combat_import.py')))
                self.assertIs(api['paint'](slot), mat)
            with self.subTest(slot=slot, exists=exists, enabled=enabled):
                if flag and not enabled:
                    mat.set_editor_property.assert_called_once_with(flag, True)
                else:
                    mat.set_editor_property.assert_not_called()
                if not exists or (flag and not enabled):
                    ue.MaterialEditingLibrary.recompile_material.assert_called_once_with(mat)
                    lib.save_loaded_asset.assert_called_once_with(mat, False)
                else:
                    ue.MaterialEditingLibrary.recompile_material.assert_not_called()
                    lib.save_loaded_asset.assert_not_called()
