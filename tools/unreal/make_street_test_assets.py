"""Write a test asset folder for the street importer (#462): grey boxes in the manifest's format, so
import_street_assets.py can be run and checked without the Blender pipeline's assets, and nothing binary is committed.

  python tools/unreal/make_street_test_assets.py --out Saved/StreetTestAssets

Plain Python. Writes manifest.json (version 1, street_manifest.py) and, per asset, a .glb mesh and 8 x 8 textures:
  panel_block_a   46 x 13 x 27 m at the first panel block's place, with masks and one LOD
  panel_block_b   40 x 13 x 27 m at the second, no masks (the optional texture left out)
  corner_house    26 x 13 x 9.9 m placed with yaw 90 (the house's long side runs north), collision "mesh"
Each box is authored to the manifest's frame (metres, Z up, pivot at the base centre) and carries a porch: a small
box on its -Y face toward its +X end. A screenshot therefore shows whether an import turned or mirrored the mesh,
which the bounds alone cannot. glTF is Y up, so the writer maps (x, y, z) to (x, z, -y), as Blender's exporter does.
"""
import argparse
import hashlib
import json
import os
import struct

import vfx_textures

MAX_VERTICES = 65536  # indices are written as unsigned 16 bit

FACES = [  # outward normal, then the two in-plane axes u, v with u x v = normal
    ((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
    ((0, 1, 0), (0, 0, 1), (1, 0, 0)), ((0, -1, 0), (1, 0, 0), (0, 0, 1)),
    ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (0, 1, 0), (1, 0, 0)),
]


def box(centre, size):
    """Positions, normals, UVs and triangle indices of a box, in the manifest's frame."""
    positions, normals, uvs, indices = [], [], [], []
    half = [s / 2.0 for s in size]
    for normal, u, v in FACES:
        base = len(positions)
        for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            positions.append(tuple(centre[i] + half[i] * (normal[i] + su * u[i] + sv * v[i]) for i in range(3)))
            normals.append(normal)
            uvs.append(((su + 1) / 2.0, (sv + 1) / 2.0))
        indices += [base, base + 1, base + 2, base, base + 2, base + 3]
    return positions, normals, uvs, indices


def write_glb(path, boxes):
    """One mesh from (centre, size) boxes, as binary glTF 2.0."""
    positions, normals, uvs, indices = [], [], [], []
    for centre, size in boxes:
        p, n, t, i = box(centre, size)
        indices += [k + len(positions) for k in i]
        positions += p
        normals += n
        uvs += t

    if len(positions) > MAX_VERTICES:
        raise ValueError(f"{path}: {len(positions)} vertices, but the indices are 16 bit ({MAX_VERTICES} at most)")

    def y_up(v):
        return (v[0], v[2], -v[1])

    positions = [y_up(p) for p in positions]
    normals = [y_up(n) for n in normals]
    chunks = [b"".join(struct.pack("<3f", *p) for p in positions), b"".join(struct.pack("<3f", *n) for n in normals),
              b"".join(struct.pack("<2f", *t) for t in uvs), struct.pack(f"<{len(indices)}H", *indices)]
    views, offset = [], 0
    for i, chunk in enumerate(chunks):
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(chunk),
                      "target": 34963 if i == 3 else 34962})  # element array buffer for the indices, else array buffer
        offset += len(chunk) + (-len(chunk)) % 4
    binary = b"".join(chunk + b"\0" * ((-len(chunk)) % 4) for chunk in chunks)
    count = len(positions)
    document = {
        "asset": {"version": "2.0", "generator": "contention make_street_test_assets"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "box"}],
        "meshes": [{"name": "box", "primitives": [
            {"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2}, "indices": 3, "material": 0}]}],
        "materials": [{"name": "grey", "pbrMetallicRoughness": {"baseColorFactor": [0.35, 0.35, 0.35, 1.0],
                                                                "metallicFactor": 0.0, "roughnessFactor": 0.8}}],
        "buffers": [{"byteLength": len(binary)}], "bufferViews": views,
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": count, "type": "VEC3",
             "min": [min(p[i] for p in positions) for i in range(3)],
             "max": [max(p[i] for p in positions) for i in range(3)]},
            {"bufferView": 1, "componentType": 5126, "count": count, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": count, "type": "VEC2"},
            {"bufferView": 3, "componentType": 5123, "count": len(indices), "type": "SCALAR"},
        ],
    }
    text = json.dumps(document, separators=(",", ":")).encode("utf-8")
    text += b" " * ((-len(text)) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(text) + 8 + len(binary)))
        f.write(struct.pack("<I4s", len(text), b"JSON") + text)
        f.write(struct.pack("<I4s", len(binary), b"BIN\0") + binary)


def flat_png(path, rgb):
    vfx_textures.write_png(path, 8, 8, [c for _ in range(64) for c in (*rgb, 1.0)])


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


# id -> size (x, y, z), places, collision, has masks, has a LOD
ASSETS = {
    "panel_block_a": ((46.0, 13.0, 27.0), [(-42.0, 78.0, 0.0)], "box", True, True),
    "panel_block_b": ((40.0, 13.0, 27.0), [(46.0, 168.0, 0.0)], "box", False, False),
    "corner_house": ((26.0, 13.0, 9.9), [(21.0, 24.0, 90.0)], "mesh", True, False),
}


def write_assets(out):
    manifest = {"version": 1, "assets": []}
    for asset_id, (size, places, collision, masks, lod) in ASSETS.items():
        folder = os.path.join(out, asset_id)
        os.makedirs(folder, exist_ok=True)
        porch = ((size[0] * 0.3, -size[1] / 2.0 - 0.5, 1.5), (4.0, 1.0, 3.0))
        boxes = [((0.0, 0.0, size[2] / 2.0), size), porch]
        files = {"mesh": f"{asset_id}/{asset_id}.glb"}
        write_glb(os.path.join(out, files["mesh"]), boxes)
        if lod:
            files["lod"] = f"{asset_id}/{asset_id}_lod1.glb"
            write_glb(os.path.join(out, files["lod"]), boxes[:1])
        textures = {"base_color": (0.35, 0.35, 0.35), "normal": (0.5, 0.5, 1.0), "orm": (1.0, 0.8, 0.0)}
        if masks:
            textures["masks"] = (0.0, 0.0, 0.0)
        for name, colour in textures.items():
            files[name] = f"{asset_id}/{name}.png"
            flat_png(os.path.join(out, files[name]), colour)
        manifest["assets"].append({
            "id": asset_id, "mesh": files["mesh"], "lods": [files["lod"]] if lod else [],
            "textures": {name: files[name] for name in textures},
            "collision": collision,
            "place": [{"x": x, "y": y, "yaw_deg": yaw} for x, y, yaw in places],
            # The porch stands 1 m proud of the -Y face: the bounds are 1 m deeper than the box.
            "size_m": [size[0], size[1] + 1.0, size[2]],
            "sha256": {relative: sha256(os.path.join(out, relative)) for relative in files.values()},
        })
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1)
    return manifest


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    manifest = write_assets(args.out)
    print(f"wrote {len(manifest['assets'])} test assets and manifest.json to {os.path.abspath(args.out)}")


if __name__ == "__main__":
    main()
