"""Art pins and timing for the Vale wreck A/B. No game rules."""

from hashlib import sha256
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
WIDTH, HEIGHT = 1920, 1080
HEIGHTS = (40, 150)
BEARING = -0.43
VALE = "a6a3d6768543bec6eccbfd275c15709297b7c10282fdeff65920193eeec51415"
OXIDE = "12f9e5fb3ea0a9409f4f2a6b5447b5b3960dbea5e778a27b4f06f766c090f93b"
SCORCH = "13e05703c8a6a87f3a85d36da5e948b18f69535e43cb58ab5268dbc9cf1e2a3c"
SHELL = {
    40: "63eb4467795261f41f7434292ffebdb9c97045d7c99b7417fb33d255a25f34a5",
    150: "deab9b9b04557ec8db3dabcfe8e0e4222704f512af4c95cc6ad2921dd6656305",
}
CONTROL = {
    "oil_column.png": "28450f44440554614adba80a081d2c90fa5a3e36c2dbe744bfec1358f585824f",
    "oil_column_rlt.png": "4103eeb93d5d150d22ea6e5b293354f3c1347fe30dadfdcd978bec53bbda63ca",
    "oil_column_bbf.png": "51a931e26b6dc27ce3c9a5f8b2195d86dd703fb47b31389a5fdd269b0b5db689",
    "building_fire.png": "8f26d1a08d5ff1bf0dd8ca019a3ecc15563560e7cb276d4b455b10a156123143",
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def checked(path, expected):
    if digest(path) != expected:
        raise ValueError("Changed asset " + str(path))


def verify_source(root, h):
    if h not in HEIGHTS:
        raise ValueError(h)
    file = root / "WreckLOD" / f"SM_adc_mbt_burnt_view{h}.json"
    checked(file, SHELL[h])
    rec = json.loads(file.read_bytes())
    checked(file.with_suffix(".fbx"), rec["sha256"])
    return file.with_suffix(".fbx"), rec
