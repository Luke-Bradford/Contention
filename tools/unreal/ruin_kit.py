"""Pure rules of the Codex ruin kit import (#633, runs 14 and 14-b): no `unreal` import, so tests run anywhere.

setup_ruins.py imports the kit with these. The kit's GLBs carry three embedded images each (the family's atlas); the
importer would make three textures per file, 837 files over. strip_glb() removes the images and texture references from a
GLB's JSON chunk, so the importer makes only the mesh and a material slot per primitive; the family material is set on
the slots afterwards (slot_kind says which).
"""
import json
import re
import struct

ID_PATTERN = re.compile(r"[A-Za-z0-9_]+")
FAMILIES = ("render", "brick", "stone")
GLB_MAGIC = 0x46546C67
JSON_CHUNK = 0x4E4F534A


def valid_id(text):
    """Asset ids and family names become folder and asset names and a delete path: letters, digits and _ only."""
    return isinstance(text, str) and ID_PATTERN.fullmatch(text) is not None


def safe_relative(path):
    """A manifest file path that stays inside the kit folder: relative, no drive, no '..' part."""
    if not isinstance(path, str) or path == "" or path.startswith(("/", "\\")) or re.match(r"[A-Za-z]:", path):
        return False
    return ".." not in re.split(r"[\\/]", path)


def slot_kind(name):
    """'dust' for the feathered ground residue slot (blend, vertex alpha), 'solid' for the rest."""
    return "dust" if "residue" in name else "solid"


def strip_glb(data):
    """The GLB bytes with `images`, `textures` and `samplers` removed from the JSON chunk and every material's texture
    infos dropped. The binary chunk is untouched (its image bytes are simply unreferenced)."""
    magic, version, _total = struct.unpack_from("<III", data, 0)
    if magic != GLB_MAGIC or version != 2:
        raise ValueError("not a glTF 2 binary")
    length, kind = struct.unpack_from("<II", data, 12)
    if kind != JSON_CHUNK:
        raise ValueError("first chunk is not JSON")
    doc = json.loads(data[20:20 + length])
    for key in ("images", "textures", "samplers"):
        doc.pop(key, None)
    for material in doc.get("materials", []):
        pbr = material.get("pbrMetallicRoughness", {})
        for key in ("baseColorTexture", "metallicRoughnessTexture"):
            pbr.pop(key, None)
        for key in ("normalTexture", "occlusionTexture", "emissiveTexture"):
            material.pop(key, None)
    body = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    body += b" " * (-len(body) % 4)
    rest = data[20 + length:]
    total = 12 + 8 + len(body) + len(rest)
    return struct.pack("<III", GLB_MAGIC, 2, total) + struct.pack("<II", len(body), JSON_CHUNK) + body + rest


def lod_files(asset):
    """[(lod, relative path)] of a manifest asset, LOD0 first; the lods must be 0, 1, 2 in order."""
    lods = sorted(asset["LODs"], key=lambda l: l["lod"])
    if [l["lod"] for l in lods] != [0, 1, 2]:
        raise ValueError(f"{asset['id']}: LODs are not 0, 1, 2")
    return [(l["lod"], l["file"]) for l in lods]


def check_manifest(manifest):
    """Problems with a kit manifest (an empty list is fine): bad or repeated ids, unknown families, missing LODs."""
    problems, seen = [], set()
    for asset in manifest.get("assets", []):
        aid = asset.get("id")
        if not valid_id(aid):
            problems.append(f"bad asset id {aid!r}")
            continue
        if aid in seen:
            problems.append(f"asset id {aid} listed twice")
        seen.add(aid)
        if asset.get("family") not in FAMILIES:
            problems.append(f"{aid}: family {asset.get('family')!r} is not one of {FAMILIES}")
        try:
            for _lod, rel in lod_files(asset):
                if not safe_relative(rel):
                    problems.append(f"{aid}: file path {rel!r} leaves the kit folder")
        except (ValueError, KeyError) as e:
            problems.append(str(e))
    for decal in manifest.get("decals", []):
        if not valid_id(decal.get("id")):
            problems.append(f"bad decal id {decal.get('id')!r}")
    return problems
