"""Pure rules for the Alloy west-lane trial (#1284; tools/art/court/ALLOY.md). Stdlib only, so the tests run without the editor.

Codex's study files import `unreal` and his other study modules, so nothing here imports them: their constants (the lattice and the
pin in alloy_grade.py, the study areas, the HLSL strings) are read from their source with `ast`, one place for each.
"""
import ast
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COURT = ROOT / "tools" / "art" / "court"

# The game's copy of the baked profile, under Content/ (Perforce, never git): ContentionAlloy::ContentFile.
CONTENT_FILE = "Environment/Vale/alloy_lane.bin"
BYTES_PER_NODE = 4


def _module(path):
    return ast.parse(Path(path).read_text(encoding="utf-8"), filename=str(path))


def _value(node, env=None):
    """A constant expression: numbers, strings, + - * / and unary minus, tuples, and names of constants assigned before it in the
    same module (env: ROUGH = PAINT + "..."). Anything else is refused."""
    env = env or {}
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float, str)):
        return node.value
    if isinstance(node, ast.Name) and node.id in env:
        return env[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_value(node.operand, env)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
        a, b = _value(node.left, env), _value(node.right, env)
        if isinstance(node.op, ast.Div):
            return a / b if b else _refuse(node)
        return a + b if isinstance(node.op, ast.Add) else a - b if isinstance(node.op, ast.Sub) else a * b
    if isinstance(node, ast.Tuple):
        return tuple(_value(e, env) for e in node.elts)
    return _refuse(node)


def _refuse(node):
    raise ValueError(f"not a constant expression at line {getattr(node, 'lineno', '?')}")


def court_constants(path, names):
    """The module-level assignments `names` in a Codex file, by value (tuple targets too: WEST, EAST = 321, 419)."""
    env = {}  # every constant assigned so far, in file order, for names used in later ones

    def keep(name, node, wanted):
        try:
            env[name] = _value(node, env)
        except ValueError:
            env.pop(name, None)
            if wanted:
                raise

    for stmt in _module(path).body:
        if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1:
            continue
        target = stmt.targets[0]
        if isinstance(target, ast.Name):
            keep(target.id, stmt.value, target.id in names)
        elif isinstance(target, ast.Tuple) and isinstance(stmt.value, ast.Tuple) and len(target.elts) == len(stmt.value.elts):
            for t, v in zip(target.elts, stmt.value.elts):
                if isinstance(t, ast.Name):
                    keep(t.id, v, t.id in names)
    found = {name: env[name] for name in names if name in env}
    missing = set(names) - set(found)
    if missing:
        raise ValueError(f"{Path(path).name} has no {sorted(missing)}")
    return found


def study_area(path, parameter):
    """The (x, y, 1/side) a Codex study gives `parameter` (set_vector_parameter_value(parameter, LinearColor(x, y, 1 / side, 0)))."""
    areas = set()
    for node in ast.walk(_module(path)):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "set_vector_parameter_value"
                and len(node.args) == 2 and isinstance(node.args[0], ast.Constant) and node.args[0].value == parameter
                and isinstance(node.args[1], ast.Call)):
            areas.add(tuple(float(_value(a)) for a in node.args[1].args))
    if len(areas) != 1:
        raise ValueError(f"{Path(path).name}: {parameter} is set {len(areas)} different ways")
    (area,) = areas
    if len(area) != 4 or area[2] <= 0 or area[3] != 0:
        raise ValueError(f"{Path(path).name}: {parameter} {area} is not (x, y, 1/side, 0)")
    return area


def lattice():
    """alloy_grade.py's lattice and pin: WEST, EAST, SOUTH, NORTH, RATE and PIN."""
    return court_constants(COURT / "alloy_grade.py", ("WEST", "EAST", "SOUTH", "NORTH", "RATE", "PIN"))


def node_counts(grid):
    rate = grid["RATE"]
    return (grid["EAST"] - grid["WEST"]) * rate + 1, (grid["NORTH"] - grid["SOUTH"]) * rate + 1


def check_profile(raw, grid=None):
    """Codex's lane.bin: exactly the lattice's size and his pin (alloy_grade.Grade refuses anything else), or ValueError."""
    grid = grid or lattice()
    width, height = node_counts(grid)
    if len(raw) != width * height * BYTES_PER_NODE:
        raise ValueError(f"lane profile has {len(raw)} bytes, expected {width} x {height} x {BYTES_PER_NODE}")
    got = hashlib.sha256(raw).hexdigest()
    if got != grid["PIN"]:
        raise ValueError(f"lane profile sha256 {got} is not alloy_grade.PIN {grid['PIN']}")


def bake(raw):
    """The game's profile from Codex's, node by node (ALLOY.md, alloy_study.refine for a moving pass):
    - byte 0, the millimetre offset + 128, as delivered: no parked belt depression (`contact` is never subtracted: ALLOY.md "Clear the
      static footprint", the issue's "exclude PARK, belt and the demonstration depression");
    - apron and lip as delivered;
    - crown eased as refine(traffic=True) does, round(.78 * crown * crown / 255): "a moving pass gets its own final tread layer"
      (the game's, #1235).
    Python's round, as Codex's (halves to even)."""
    out = bytearray(raw)
    for k in range(2, len(out), BYTES_PER_NODE):
        crown = out[k]
        out[k] = round(.78 * crown * crown / 255)
    return bytes(out)


def shader(path, name):
    """A module-level HLSL string of a Codex file (gun_light.RUTS, reed_study.RELIEF, alloy_material.COAT ...)."""
    value = court_constants(path, (name,))[name]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{Path(path).name}.{name} is not HLSL text")
    return value


def strip_uv_hlsl():
    """The strip texture's uv at a pixel: AlloyArea is ContentionAlloy::StripArea, (x, y) of texel 0's corner in sim metres and
    texels per metre over the texture's size (world y is -sim y). A vector parameter's default output is RGB only, so its alpha
    (the y scale) comes in as its own input, AreaW."""
    return "return (LocationCm.xy*float2(.01,-.01) - Area.xy)*float2(Area.z, AreaW);"


def strip_mask_hlsl():
    """Strip (Codex's vertex RGB: apron, crown, lip) from the strip texture, 0 outside it (also with AlloyArea's default 0)."""
    return "return all(UV > 0.) && all(UV < 1.) ? Strip.rgb : float3(0.,0.,0.);"
