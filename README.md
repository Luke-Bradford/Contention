# Contention

A modern-era, realistic real-time strategy game in development: squads that use cover and
formations, armour and artillery, helicopters, engineers building forward bases, supply
lines worth fighting over, and battle maps built from real-world terrain data, with a
zoom from the strategic map down to individual firefights.

**Status:** early foundations (milestone M0). Nothing playable yet. See [STATUS.md](STATUS.md).

## Where things are
- [Master plan](docs/00-master-plan.md): vision, decisions, roadmap, risks
- [Research](docs/research/): engine, terrain, AI, VFX, vehicles, assets, tooling
- [Architecture decisions](docs/architecture/adr/)
- [Windows setup guide](docs/setup/windows-setup.md)
- [`simcore/`](simcore/): the engine-independent, deterministic simulation (C++20)

## Build the simulation core
```bash
cmake -S simcore -B simcore/build -DCMAKE_BUILD_TYPE=Release
cmake --build simcore/build --config Release
ctest --test-dir simcore/build -C Release --output-on-failure
```

## Notes
- All factions, places and equipment are fictional. Any resemblance to real equipment is
  loose inspiration only, and no endorsement by any manufacturer or government is implied.
- Art assets are not part of this repository.
- Code is released under the [MIT License](LICENSE). Purchased art assets are not part of
  the repository and are not covered by it.
