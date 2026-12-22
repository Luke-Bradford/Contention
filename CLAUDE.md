# CLAUDE.md — Contention project memory

Read this first in every session. Then read `STATUS.md` (where we are) and the
issue you were asked to work on. Claude does not remember earlier sessions:
**anything that matters must be written down in this repo.**

## What this is
**Contention** — a modern-era, realistic real-time strategy game (squads, cover,
suppression, armour, artillery, helicopters, engineers, logistics, real-terrain maps,
zoom from strategic map to close combat). Solo project.
- Product owner (PO): Luke. Sets priorities, playtests, accepts work, does editor-only tasks.
- Developer: Claude. Writes code, tests, data tools, docs; manages the backlog.
- Plan: `docs/00-master-plan.md`. Research: `docs/research/`. Decisions: `docs/architecture/adr/`.
- Art: ADR-0012 (self-built, no spend; depth before breadth).

## Golden rules
1. **Simulation lives in `simcore/`** — plain C++20, **no Unreal or other engine headers, ever**.
   Unreal (`Source/`) only presents: rendering, audio, input, UI. (ADR-0002, ADR-0005)
2. **Determinism** (ADR-0003): all state changes come from `Command`s; randomness only from
   `simcore::Rng`; maths through `simcore::Scalar`; iterate in stable index order (no
   unordered containers in sim state, no pointer-ordered anything); no wall-clock time,
   no threads changing results. Every new piece of state goes into `World::stateHash()`.
3. **Gameplay never reads visuals.** No raycasts against meshes/particles for rules. LOS,
   cover, smoke and weather effects are sim data. Tracers are cosmetic and match sim results.
4. **Data-driven balance**: unit/weapon/armour stats in `data/*.csv|json`, validated by
   `tools/data/validate.py`. Never hard-code stats in C++.
5. **C++ over Blueprints.** Blueprints/materials/maps are binary and Claude cannot read
   them. Keep Blueprints thin (visual wiring only). Prefer setting up assets by script.
6. **Public repo** (ADR-0009): never commit marketplace/Fab assets, Megascans, Unreal Engine
   source, secrets, or anything from `Content/`. Binary content lives in Perforce.
7. **Fictional names** (ADR-0008): no real manufacturer names, trademarks or logos
   (no "Black Hawk", "Abrams", "Leopard"...). Factions and equipment are fictionalised; names
   live in data so they can be changed.
8. Tests with every change. `simcore` changes need unit tests; determinism tests must stay green.

## Layout
```
simcore/        engine-agnostic sim library (CMake), tests, tools/simcli
data/           balance data + schemas + test scenarios
docs/           plan, research, ADRs, setup guides
docs/playtests/ PO playtest notes (a milestone closes on one)
tools/          python + powershell tooling (data validation, terrain pipeline, builds)
tools/playtest/play.ps1  start the game for a playtest
Source/ Config/ Unreal project (added in M0, once UE 5.8 is installed)
Content/        NOT in git (Perforce)
```

## Commands
```bash
# build + test the simulation (Linux/macOS/Windows)
cmake -S simcore -B simcore/build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build simcore/build
ctest --test-dir simcore/build --output-on-failure
simcore/build/simcli --seed 1 --squads 250 --size 8 --ticks 1200   # benchmark + hash
simcore/build/pathbench --size 1024 --queries 200                   # A* throughput + result hash

python3 tools/data/validate.py   # check data files against schemas
clang-format -i $(git ls-files 'simcore/*.cpp' 'simcore/*.h')   # 22.1.3 (pip clang-format==22.1.3); CI checks
```

## Workflow
- Work comes from GitHub Issues. Labels: `type:*`, `area:*`, `ai-ready` (Claude can do it
  end to end) vs `needs-editor` (PO must do part in the Unreal editor).
- One issue → one branch (`feature/<issue#>-short-name` or `fix/<issue#>-short-name`) → PR
  using the template, with "How to verify" steps for the PO. Keep PRs small.
- `main` is protected (admins included): no direct pushes, no force-push. Required checks:
  `build-test (ubuntu-latest)`, `build-test (windows-latest)`, `cross-platform-determinism`,
  `validate`, `verify-issue-link`, `review`. `review` is Claude's PR review
  (`.github/workflows/claude-review.yml`) and passes only on an **APPROVE** verdict for the
  latest commit. Reply to every finding with what was done + commit SHA, then push. Merge
  (squash) only when all checks are green; head branches auto-delete on merge. Locally,
  prune with `git fetch --prune` and delete `[gone]` branches.
- The `review` gate can't protect itself: a PR runs its *own* copy of the workflow, so a PR
  that edits `.github/` or `scripts/` can weaken the gate it is judged by. Never merge such a
  PR from anyone but the PO/Claude without reading those files (public repo: forks can try).
  The same goes for `.claude/settings.json`: it auto-approves commands for every session that
  checks the branch out. It allows only `gh pr view/checks` and `scripts/merge_pr.sh <number>`
  (fixed repo, squash, `--match-head-commit`, no other flags); lanes merge with that script.
  That saves a prompt; it is not a security boundary (a shell can rewrite any file). The boundary
  is branch protection: `enforce_admins` on `main` means no merge skips the required checks.
  Never check out a fork's branch in a session that runs in auto mode.
- PR title references its issue (`... (#N)`), and the body must link it: `Closes #N` for
  complete work, `Refs #N` / `Part of #N` for partial (`verify-issue-link` enforces this).
- **Self-review before the first push.** Read your own diff against `docs/review-lessons.md` and fix
  what it catches. Every factual claim about the code in the PR description ("X is validated", "Y is
  passed as an array") is one you checked in the diff, not one you remember intending.
- **Every `[PREVENTION]` item is filed.** When a review gives one, add a line to
  `docs/review-lessons.md` in the same PR (the check, and the PR it came from), unless it is already
  there. The lead prunes the file to one screen and notes the day's median review rounds per PR in
  `STATUS.md` (target: median 1, nothing above 3; if it doesn't move in two days, a hook replaces the rule).
- **Design and its data may travel in one PR.** A new validator check still merges first, in its own
  `role:lead` PR, before data that needs it.
- Update `STATUS.md` at the end of every session: what changed, what's next, blockers.
- Big or uncertain choices → write an ADR (`docs/architecture/adr/NNNN-title.md`) and
  ask the PO before building on it.
- When the PO must do something in the editor, write numbered click-by-click steps.
- **Visual work is done when the PO accepts it**, not when the PR merges: in-engine shots beside the
  reference (ADR-0012). Depth before breadth: no roster-wide or map-wide art pass until the look
  proof (#462) is accepted.
- **Engine runs are quiet:** capture runs use the shared launcher from #461 (off-screen, below-normal
  priority, small look-dev map, a named shot list). The slice map is loaded only when the change is
  about the battle.
- **Playtest gate:** a milestone closes on a note in `docs/playtests/`. Start the game with
  `tools/playtest/play.ps1`.

## Lanes (parallel sessions, #70)
Work runs in lanes, each a separate Claude session, plus one **lead** session.
1. **Issues are the board.** Each issue carries one `role:sim`, `role:unreal`, `role:art` or `role:design`
   label; `ai-ready` means a lane may pick it up. Lead-only work is `role:lead`.
2. **One issue = one fresh session = one PR.** The lead starts it headless as a background task,
   in its own worktree with its role file, logging to `D:/Contention/work/lanes/`:
   `claude -p --worktree <lane>-<issue#> --agent <lane> --permission-mode auto "Work on issue #N. Lead session: <name>" > D:/Contention/work/lanes/<lane>-<issue#>.log 2>&1`.
   Set the long-lived token for the lane first, or it runs on the stored sign-in, which has a fixed end date
   (`claude auth status`, `loginExpiresAt`) (#741):
   `t="$(powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('CLAUDE_CODE_OAUTH_TOKEN','User')" | tr -d '\r\n')"; [ -n "$t" ] && export CLAUDE_CODE_OAUTH_TOKEN="$t"`.
   A lane log that starts with `this sign-in can end at any time` did not get it.
   Never `claude --bg`: it can sit blocked for hours on a permission prompt; `-p` can't wait for
   one. The exit notifies the lead, which reviews, merges or rules, and starts the next issue.
   The session follows the Workflow above to a merged PR (it may merge its own PR with
   `scripts/merge_pr.sh <number>` once APPROVE + all checks green), then exits. Nothing lives long
   enough to go stale.
3. **Lanes own folders.** sim: `simcore/` (incl. its tests and tools). unreal: `Source/`,
   `Config/`, `tools/unreal/`, `Contention.uproject`. art: `tools/art/`, `docs/art/` (Blender asset
   pipeline, ADR-0012; hands assets to Unreal through `D:uildĲ-assets\manifest.json`). design: `data/`
   (incl. schemas), `docs/design/`, `docs/research/`. Need a change outside your folders? File an issue with the
   right `role:*` label or message the lead; don't edit it. **No lane edits** `.github/`,
   `scripts/`, `tools/data/` (the validator must not change in the PR whose data it judges),
   `STATUS.md`, `CLAUDE.md` or `.claude/`: those go through the lead.
4. **The lead** (one long-running session in the main checkout) starts a lane only for an issue in
   the **current milestone** (now: `M5 Slice`), one session per lane at a time. An idle lane is
   fine. `ai-ready` is set only on current-milestone issues. Work for later goes to the
   `Post-slice` milestone and is not started until the PO's playtest note for the current
   milestone exists in `docs/playtests/`. The lead also answers lane messages, resolves cross-lane
   conflicts, and alone edits `STATUS.md`, `CLAUDE.md` and `.claude/`.
5. **Done** = PR merged. The lead records it in `STATUS.md`.
6. **The PO is asked only for taste and priority** ("does this feel right?", "what next?").
   Everything else the lead decides.

Unreal worktrees have no `Content/` (Perforce, git-ignored): link the shared one with
`cmd /c mklink /J <worktree>\Content <main checkout>\Content` (paths: "Machines"). Only the unreal lane runs
the editor. The start prompt names the lead's session; message it with `SendMessage`. While waiting
for an answer, keep working on what you can.

- `Source/Contention/Private/SimCore/SimCore_*.cpp` (one wrapper per `simcore/src` file, enforced by
  `tools/ci/check_simcore_wrappers.py`) belong to the **sim** lane: add one with every new simcore source.
- Role memory is `memory: user` (`~/.claude/agent-memory/<lane>/`), so it outlives worktrees.
- **Removing a finished lane's worktree** (lead): first `cmd /c rmdir <worktree>\Content` (removes the
  junction only), *then* `git worktree remove --force`. A recursive delete through the junction would
  wipe the shared `Content/`. On 2026-12-07 all lane sessions died around a `claude rm` call (cause not
  confirmed): prefer `git worktree remove` for cleanup, and check `claude agents --json` after.
  Order: `claude stop <id>` first (a live session keeps its folder locked). Unreal builds leave
  UnrealBuildTool `dotnet` servers running (40 of them, 5.5 GB, by the end of 2026-12-07); after an unreal
  lane finishes, stop `D:\UE\5.8\...\dotnet.exe` processes older than 30 min so no running build is hit.

## Machines
- **Home server** (Windows, lots of CPU/RAM, RTX 2080 Ti): Perforce server, self-hosted
  CI runner (UE builds, soak tests), shared DDC, terrain pipeline, backups.
  Paths: main checkout `D:\Repos\Contention`, engine `D:\UE\5.8` (UE build:
  `D:\UE\5.8\Engine\Build\BatchFiles\Build.bat ContentionEditor Win64 Development "-Project=<checkout>\Contention.uproject" -WaitMutex`),
  CC0 textures `D:\Contention\tools\cc0\ambientcg` (`CONTENTION_CC0`).
  Everything of ours outside the repo and the engine is under `D:\Contention` (#738), nothing loose in
  the drive root: `work\` (per-issue captures `work\<issue#>`, asset kit runs `work\assets-*`, lane logs
  `work\lanes`), `tools\` (Blender, CC0 textures, references), `perforce\` (server root, nightly
  checkpoints), `shares\` (SMB: builds, DDC). Windows Update is set to download and wait (no restart
  on its own, #738): install and restart by hand when no lane is running.
- **Gaming PC** (strong GPU): playtesting, performance measurement, visual tuning.
- **Claude's sandbox** (Linux, no GPU): builds/tests `simcore`, data and docs only.
