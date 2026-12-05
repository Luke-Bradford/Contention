# ADR-0009: Public GitHub repository

- **Status:** Accepted
- **Date:** 2026-12-05
- **Deciders:** Luke (PO), Claude

## Context
The PO prefers a public repo: hosted GitHub Actions are free and unlimited for public repos, and nothing at this stage needs to be secret.

## Decision
The text-tier repo is **public** under the **MIT License** (chosen by the PO when creating the repo). Third-party assets are never in the repo, so they are never covered by it. Safeguards:
1. Never commit marketplace, Fab or Megascans assets, Unreal Engine source, or secrets. `.gitignore` blocks `Content/` and binaries.
2. Workflows using the self-hosted runner (the home server) run only on `push` to `main` and `workflow_dispatch`, never on `pull_request` from forks.
3. In Settings, set Actions to "Require approval for all outside collaborators".
4. Branch protection on `main`.

## Consequences
- Free CI on Linux and Windows hosted runners, which also gives a free cross-platform determinism check.
- Design and code are visible to anyone. The PO accepts this.
- MIT lets anyone reuse the code, including commercially. The PO accepts this. Art, audio and the game's brand are not covered because they aren't in the repo.
