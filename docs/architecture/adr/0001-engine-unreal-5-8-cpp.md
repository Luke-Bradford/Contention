# ADR-0001: Engine: Unreal Engine 5.8, C++ first

- **Status:** Accepted
- **Date:** 2026-12-05
- **Deciders:** Luke (PO), Claude

## Context
We need a photoreal look (dynamic lighting, volumetric fog and clouds, weather, big terrain) that a solo developer can't build alone. Claude writes most code but can't open an editor or read binary assets.

## Decision
Use **Unreal Engine 5.8** with gameplay in **C++**. Blueprints only for thin visual wiring. Assets set up by script (editor Python, or the experimental UE 5.8 MCP plugin) where possible.

## Consequences
- Best photoreal toolset: Lumen and Lumen Lite, Nanite, MegaLights, volumetrics, Niagara, World Partition, procedural foliage and placement tools (PCG), Large World Coordinates.
- Free until $1M gross, then 5%.
- Epic says 5.8 is the last planned major UE5 release before UE6. We stay on 5.8.x and plan one UE6 migration once it's mature. A thin adapter layer (ADR-0002) keeps that cheap.
- Runner-up: Unity 6/7 (C#, text scenes, mature ECS). Rejected: its high-end renderer (HDRP) is in maintenance mode, and it needs a custom floating origin for large worlds.
- Detail: `docs/research/01-engine-and-rendering.md`.
