# ADR-0005: Gameplay and visuals are separate layers

- **Status:** Accepted
- **Date:** 2026-12-05
- **Deciders:** Luke (PO), Claude

## Context
If rules read rendered geometry or particles, results become non-deterministic, slow and untestable.

## Decision
The simulation owns a gameplay grid (about 2 m cells: height, terrain class, movement cost, cover, concealment, line-of-sight blockers) built by the same pipeline as the visuals. Line of sight, smoke, weather effects, hits and damage states are sim data. Visuals (tracers, smoke particles, destruction) only display sim results.

## Consequences
- A debug overlay is required to check the two layers agree.
- Physics destruction is cosmetic only.
