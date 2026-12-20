"""Compare the idle strips with the issued Silt ground. Use a disposable project."""
import os
from pathlib import Path

import unreal as ue

import brew
import furrow_study
from silt_inputs import HERE, textures
from silt_study import maps, Study
from vale_map_digest import map_digests


def record(root, folder, dest, *, reopen=False):
    brew.private_stage(root, ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    repo = Path(os.environ["CONTENTION_REPO"]).resolve(strict=True)
    wanted = map_digests((repo / "data/maps/brodek_vale/map.json").read_bytes())
    before = textures(root.parent / "Silt916Kit", HERE / "silt_release.json", wanted)
    after = textures(folder, HERE / "fallow_release.json", wanted)
    original = maps(before, reopen)
    revised = maps(after, reopen)
    views = [("Before", original), ("After", revised), ("Return", original)]
    furrow_study.record(root, root.parent / "Organic", dest, travel=Study(views, root))
