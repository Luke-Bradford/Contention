# ADR-0002: Engine-agnostic simulation core

- **Status:** Accepted
- **Date:** 2026-12-05
- **Deciders:** Luke (PO), Claude

## Context
Thousands of units, AI, line of sight, supply and combat must be fast, testable without a GPU, reproducible, and survive an engine upgrade or change.

## Decision
All game rules live in `simcore/`: a plain C++20 static library with **no engine headers**, built with CMake. It is data-oriented (structure-of-arrays), runs on a fixed tick (20 Hz) and is driven only by `Command`s. Unreal reads snapshots and events, interpolates visuals, and sends commands.

## Consequences
- Claude can build and test it in a Linux sandbox and CI.
- It allows headless soak tests (AI vs AI), replays and lockstep multiplayer.
- Engine lock-in is limited to the presentation layer. The core could be wrapped for Unity or Godot.
- Cost: a bridge layer, and some engine features (Mass, NavMesh, StateTree) are used for presentation only, never for authority.
- Detail: research 01 §4 and 03 §2.
