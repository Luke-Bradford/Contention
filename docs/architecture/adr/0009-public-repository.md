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

## Addendum (2026-12-06): Megascans and Fab assets (#39)
Checked against official sources on 2026-12-06:
- Quixel made the **full Megascans library free on Fab** on 2026-11-05 ("We're making the full Quixel
  Megascans library free on Fab", https://quixel.com/news/update-megascans-are-going-free-again). No end
  date was found.
- Assets claimed on Fab fall under the **Fab Standard License**. Its summary (https://www.fab.com/eula,
  not the binding text) says it allows use "with any compatible tools (usage is not limited to Unreal
  Engine)", commercial use, and sharing "via a private repository ... with your collaborators that are
  working on the Project". It forbids redistributing an asset "on a standalone basis".

Consequences for this project:
- Megascans are **allowed in the game**, in both Unreal and the offline look-dev tools (`tools/lookdev`,
  Blender). They live **only in Perforce** (private, collaborators only) and in local tool folders,
  **never in git**. The rule in Decision point 1 stands.
- Claims must be made on Fab by the PO's account. Assets claimed under the older Quixel/Bridge terms
  must be re-claimed on Fab to fall under the Standard License.
- **Not covered:** scanned humans/characters and MetaHuman. They have separate terms that have not been
  checked yet, and must be checked before use.
- Revisit this if Epic changes the Fab terms. The binding EULA text, not the summary, is what counts.

## Amendment, 2026-12-11

The 2026-12-06 addendum's allowance of Megascans in the game is superseded by ADR-0012 and its 2026-12-11
amendment: no Megascans or Fab content in the game or in look-dev tools. The engine plugins that link to them are to
be disabled in the project (#721).
