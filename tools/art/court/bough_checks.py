"""Preflight the Court trees before any asset is imported."""

import hashlib
import json
from pathlib import Path

from brew import private_stage
from vale_hauler_rules import check_targets

MATERIAL = 'M_ValeBough'


def checked(folder, validate):
    rows = json.loads(Path(__file__).with_name("bough_release.json").read_bytes())
    if rows != json.loads((folder / "bough.json").read_bytes()):
        raise ValueError("Wrong Bough release")
    jobs = []
    for row in rows:
        path = folder / (row["name"] + ".fbx")
        if (row != json.loads(path.with_suffix(".json").read_bytes())
                or hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]):
            raise ValueError("Mismatched Bough files " + path.name)
        jobs.append((path, validate(row)))
    return jobs


def prepare(project, folder, validate):
    stage = Path(project).resolve(strict=True)
    private_stage(stage.parent, stage)
    jobs = checked(folder, validate)
    check_targets(stage / "Content/Environment/Dressing/Meshes", [MATERIAL] + [row["name"] for _, row in jobs])
    return jobs
