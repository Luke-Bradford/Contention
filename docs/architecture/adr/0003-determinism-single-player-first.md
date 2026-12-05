# ADR-0003: Single-player first, determinism-ready

- **Status:** Accepted
- **Date:** 2026-12-05
- **Deciders:** Luke (PO), Claude

## Context
Lockstep multiplayer needs bit-identical simulation on every machine. Retrofitting that later is the classic RTS project killer, but full fixed-point maths now is expensive.

## Decision
Ship single-player first, and follow the cheap determinism rules from day one:
- every state change is a recorded `Command`
- `simcore::Rng` (xoshiro256**) is the only source of randomness
- stable iteration order
- no wall-clock time
- all maths through `simcore::Scalar` (currently `float`)
- `-ffp-contract=off` and `/fp:precise`
- `World::stateHash()` covers all state, and tests check that replays reproduce it.

CI compares `simcli` hashes on Linux and Windows.

## Consequences
- Replays and desync detection are available from the start.
- If we choose multiplayer, `Scalar` becomes fixed-point behind the same alias.
- Float results may differ across CPUs and compilers. The CI hash comparison tells us early.
