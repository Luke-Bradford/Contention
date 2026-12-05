# ADR-0007: Data-driven balance in CSV/JSON

- **Status:** Accepted
- **Date:** 2026-12-05
- **Deciders:** Luke (PO), Claude

## Context
Balance changes constantly and must be reviewable, diffable and editable without recompiling. The PO is a data engineer.

## Decision
Unit, weapon, armour and faction data live in `data/` as CSV/JSON with JSON schemas. `tools/data/validate.py` runs in CI. Data is loaded by `simcore` and imported into Unreal DataTables for presentation.

## Consequences
- No stats hard-coded in C++.
- Renames (ADR-0008) are data changes.
