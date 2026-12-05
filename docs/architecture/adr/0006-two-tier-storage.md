# ADR-0006: Two storage tiers: text in git, binaries in Perforce

- **Status:** Accepted
- **Date:** 2026-12-05
- **Deciders:** Luke (PO), Claude

## Context
Unreal projects quickly reach tens or hundreds of GB of binary content. GitHub large-file storage (LFS) is free only to 10 GiB storage and 10 GiB bandwidth a month, then metered.

## Decision
- **Text tier:** code, docs, data and CI go in GitHub (public, ADR-0009) with **no LFS**.
- **Binary tier:** `Content/` and marketplace packs go in **Perforce P4 free tier** (up to 5 users and 20 workspaces) on the home server.
- **Backup:** nightly to an external drive plus Backblaze B2.
- Set a $0 budget on every metered GitHub product.

## Consequences
- Running costs about £0–3 a month.
- Two version-control tools to learn, but Perforce is the industry standard for game assets and Unreal supports it natively.
- Detail: research 07.
