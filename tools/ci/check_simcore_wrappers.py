#!/usr/bin/env python3
"""Check that Unreal compiles exactly the simcore sources CMake compiles (#2).

Source/Contention/Private/SimCore/SimCore_<name>.cpp must exist for every simcore/src/<name>.cpp, each must
include that file, and there must be no wrapper without a source. A missing wrapper would otherwise only
fail at link time, and only if something used its symbols. Stdlib only; run from anywhere.
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "simcore" / "src"
WRAPPERS = ROOT / "Source" / "Contention" / "Private" / "SimCore"


def problems(src: pathlib.Path = SRC, wrappers: pathlib.Path = WRAPPERS) -> list[str]:
    sources = {p.stem for p in src.glob("*.cpp")}
    wrapped = {p.stem.removeprefix("SimCore_"): p for p in wrappers.glob("SimCore_*.cpp")}
    out = [f"missing wrapper: {wrappers.name}/SimCore_{s}.cpp for simcore/src/{s}.cpp"
           for s in sorted(sources - wrapped.keys())]
    out += [f"wrapper without source: {p.name}" for s, p in sorted(wrapped.items()) if s not in sources]
    for s, p in sorted(wrapped.items()):
        includes = [ln.strip() for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip().startswith("#include")]
        if s in sources and not any(ln.endswith(f'simcore/src/{s}.cpp"') for ln in includes):
            out.append(f"{p.name} does not include simcore/src/{s}.cpp")
    return out


def main() -> int:
    errs = problems()
    for e in errs:
        print(f"ERROR: {e}")
    if not errs:
        print(f"simcore wrappers OK ({len(list(SRC.glob('*.cpp')))} sources)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
