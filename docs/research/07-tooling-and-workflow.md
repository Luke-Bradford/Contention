# 07 — Tooling, Repo & Workflow for AI-Assisted Solo Game Dev

*Spike date: 2026-12-05. Scope: version control, storage, repo layout, AI-friendly practices, testing/CI, backlog process, project memory, release targets. Cost minimisation is a first-class criterion (PO constraint: no recurring GitHub costs; existing repos are public on a free account).*

---

## 1. Summary & recommendation

### TL;DR

**Split the project into two storage tiers and pay roughly $0–2/month.**

| Tier | What goes there | Where | Cost |
|---|---|---|---|
| **Text tier** (what Claude works on) | C++ source, `.uproject`, `Config/*.ini`, engine-agnostic sim core + tests, docs/ADRs, data tables (CSV/JSON), CI workflows, scripts | **GitHub, private repo** on the free account, **no Git LFS** | **$0**. Private repos are free, and self-hosted Actions runners are free |
| **Binary tier** (what only the editor touches) | `Content/**/*.uasset/*.umap`, Fab/Megascans/marketplace packs, source art (.fbx, .blend, .psd, audio) | **Perforce P4 (Helix Core) free tier, self-hosted on the PO's PC** (≤5 users / 20 workspaces), *or* plain local folders | **$0** |
| **Backup** | Nightly copy of the P4 depot/checkpoints + the git repo | External drive (local) **+ Backblaze B2** (offsite) | B2 ≈ $6.95/TB/month, first 10 GB free. Expect **$0.50–$2/month** for 75–300 GB |

**Expected monthly cost: about $0 at the start, and $1–3/month once the asset library reaches a few hundred GB with offsite backup.** No GitHub spend at all, provided we (a) never enable Git LFS on GitHub beyond the free 10 GB, (b) run private-repo CI on a self-hosted runner or stay inside the free 2,000 hosted minutes, and (c) leave Codespaces off.

### What actually costs money on GitHub (verified Nov–Dec 2026)

| Item | Free account allowance | What triggers cost |
|---|---|---|
| **Private repos themselves** | Unlimited and free (GitHub Free) | Nothing. A private repo alone costs $0 |
| **Git LFS** | **10 GiB storage + 10 GiB bandwidth per month** | This is the usual cost for game devs. Pre-paid data packs were replaced with **metered billing**: storage is billed hourly as GiB-months, and bandwidth per GiB downloaded. A single UE project with Megascans passes 10 GB quickly, and each fresh clone or CI checkout uses bandwidth. With no payment method or a $0 budget, pushes are blocked or LFS is disabled until next month rather than billed |
| **Actions: public repos** | **Free and unlimited** on standard GitHub-hosted runners | Nothing |
| **Actions: private repos** | **2,000 min/month + 500 MB artifact storage** (Free plan) | Hosted minutes beyond that, at a higher rate for Windows and large runners. A UE5 Windows build on a hosted runner is impractical anyway: too slow, not enough disk, and no engine installed |
| **Actions: self-hosted runners** | **Free** (GitHub docs, 2026) | The $0.002/min "platform fee" for self-hosted runners on private repos, announced Dec 2025 for March 2026, was **postponed indefinitely** after backlash. **Watch this:** it is the one GitHub cost that could reappear |
| **Codespaces** | 120 core-hours + 15 GB storage/month | Not needed, since the AI runs in its own sandbox. Leave it disabled or set a $0 budget |
| **Packages** | 500 MB + 1 GB transfer | Not needed |

**Action item:** in GitHub Billing, **set a $0 budget for every metered product** (LFS, Actions, Codespaces, Packages). Overages then fail closed instead of billing.

### Public vs private repo for the text tier

| | Public | Private |
|---|---|---|
| Actions on hosted runners | Unlimited and free (incl. Windows runners) | 2,000 min/month, then paid |
| Self-hosted runner | Free, but **dangerous**: a fork's PR could run code on the PO's PC. GitHub advises against self-hosted runners on public repos | Free and safe (only the PO and Claude push) |
| Exposure | Game design, code and roadmap visible to anyone, and can be cloned for competitors or for low-effort copies | Hidden |
| Licensing traps | You must not publish **Fab/marketplace assets** (the Fab Standard License allows use in your product, not redistribution as source files) or **Unreal Engine source**. Your own game C++ that `#include`s engine headers is fine. The binary tier stays out of git regardless | Fewer worries, but marketplace assets still belong in the binary tier for size reasons |
| Community/marketing | Can build interest (devlog-style transparency) | None |

**Recommendation:** **private** for the main game repo. The Linux sim-core CI fits in about 2–5 min per run, so roughly 400+ runs/month stay within 2,000 free minutes. Heavier jobs (UE build) go to the **self-hosted Windows runner** on the PO's PC, which is free and safe in a private repo. Optional: publish the **engine-agnostic sim core** later as a separate public repo, which then gets unlimited free CI and some open-source goodwill. Defer that decision (ADR).

### Overall recommendation

1. **Engine:** UE5 C++ (consistent with the other spikes). Keep Blueprints thin: visuals, UI wiring, designer tweaks.
2. **Repos:** `rts-game` (private GitHub): source, config, docs, data, `simcore/` library. The **P4 depot** `//rts/Content` holds UE binary content. Both are mapped into the same working folder on the PO's PC (see section 3).
3. **Sim core:** a pure C++20 library (no UObjects) with doctest/GoogleTest, built with CMake, run on `ubuntu-latest` CI. This is where Claude is most productive, because it can compile and test the code without an editor or GPU.
4. **Data-driven:** unit stats, weapons and armour live as **CSV/JSON in git**, validated by Python schema checks in CI and imported into UE DataTables (via editor Python/commandlet on the PO's PC or the self-hosted runner).
5. **Process:** GitHub Issues + a Project board, a small label set, milestones per vertical slice, PR template with playtest checklist, and `CLAUDE.md` (plus an `AGENTS.md` pointer) at the repo root as the AI's memory.
6. **Release:** Steam Direct ($100 per app, recouped after $1,000 revenue) and Early Access once a vertical slice is fun.

---

## 2. Version control & storage

### 2.1 Options compared (for a single dev with heavy binary assets)

| Option | Free terms (verified 2026) | File locking | UE editor integration | Fit for us |
|---|---|---|---|---|
| **Git + GitHub LFS** | 10 GiB storage + 10 GiB bandwidth/month, then metered | Yes (`git lfs lock`, `lockable` attribute) | UE has a Git source-control provider (beta in UE5) plus the community "Git LFS 2" plugin | Excellent for code. **Poor for assets** under the no-cost constraint |
| **Git + Azure DevOps Repos** | Free for small teams (up to 5 Basic users). MS docs say Azure Repos "fully supports Git LFS and offers it for free". LFS objects don't count toward the 250 GB repo cap. Pushes are capped at 5 GB, plus a 1-hour upload limit | Yes (LFS locks) | Same git plugins | **Best "all-git, $0" alternative** for assets, if the PO prefers one tool. Risk: "free" LFS is a long-standing policy, not a contractual quota, and there's no hard number on the docs page. CI would be Azure Pipelines or a GitHub runner fetching from Azure |
| **GitLab.com Free** | **10 GiB per project** (repo + LFS count), then read-only unless you buy storage packs | Yes (Premium for some lock features) | git plugins | No advantage over GitHub here |
| **Perforce P4 (Helix Core)** | **Free for up to 5 users and 20 workspaces**, on-prem or cloud. Self-host on the PO's PC with no storage limit except the disk | Yes, native exclusive checkout (`+l` typemap) | **First-class**. Epic uses P4 internally. Built-in UE provider, and the editor auto-checks-out on save | **Recommended for binary tier.** Steeper concepts (depot, workspace, changelist, typemap) for someone who knows git, but the free tier works for a solo dev |
| **Diversion** | **Indie plan (eligibility needed): free for 5 users, 100 GB, 5 repos**, then $10/month per extra 100 GB. Pro $25/user/month. "Hard locks" only on Studio ($35/user/month) | Soft locks on lower tiers | Free UE plugin ("officially recommended by Epic" per Diversion) | Good cloud-hosted alternative if the PO doesn't want to run a server. Young company (vendor risk), 100 GB cap |
| **Unity Version Control (Plastic)** | From **1 March 2026: seat charges removed in public cloud, free storage raised 5 → 25 GB, 100 GB free egress** | Yes | Unity-native, UE plugin exists | Only compelling if the engine choice flips to Unity. 25 GB is small for photoreal content |
| **Plain folders + backup** | $0 | n/a | none | Fine for *third-party, unmodified* marketplace packs, since you can always redownload them from Fab. Not fine for your own edited maps |

### 2.2 Recommended hybrid ("text in git, binaries in P4")

```
D:\RTS\                       <- one working folder on the PO's PC
  .git\                       <- GitHub private repo (text only)
  Source\  Config\  simcore\  data\  docs\  tools\  RTS.uproject
  Content\                    <- P4 workspace root mapping //rts/Content/...  (ignored by git)
  Plugins\ThirdParty\...      <- P4 if binary-heavy, else git
```

- Git ignores `Content/` entirely (except a tiny `Content/.keep`). P4's workspace view maps only `Content/...` and `RawAssets/...`, and P4 ignores `.git/`, `Source/`, etc. via `.p4ignore`.
- The UE editor's Source Control provider is set to **Perforce**, so the editor auto-checks-out `.uasset` files on edit. Claude never touches `Content/`.
- A tag convention links the two histories: each P4 changelist description includes the git short SHA it was authored against (`[git:abc1234]`), and release tags in git record the P4 CL number (`p4cl: 1234` in the tag message). This is cheap and good enough for a solo dev.
- **Simpler fallback (week 1):** skip P4 entirely, keep `Content/` as a local folder, and back it up nightly to an external drive + B2 with restic/rclone/Backblaze. Move to P4 once you have custom maps you'd be sad to lose or want history for. Write an ADR either way.
- **Why not single-tool Git LFS?** It works technically (and Azure DevOps makes it $0), but UE's git integration is weaker than its P4 integration, and big LFS repos get slow. The PO already knows git for code, and that's where Claude works. Keeping assets out of git also keeps the AI's clone tiny: Claude's sandbox can't use the assets and shouldn't download GBs.

### 2.3 Backup (3-2-1)

- **P4:** nightly `p4 admin checkpoint` + copy of the depot folder → external drive (robocopy/Task Scheduler) → B2 (rclone `sync` or restic with encryption).
- **B2 pricing (Dec 2026):** $6.95/TB/month, first 10 GB free, egress free up to 3× average stored data. 200 GB ≈ $1.39/month.
- Alternatives: a NAS, a second internal drive, or a flat-rate personal backup service (check its licence covers external drives). Git is already backed up by GitHub.

### 2.4 `.gitignore` (text tier)

```gitignore
# --- Unreal build products ---
Binaries/
Intermediate/
Saved/
DerivedDataCache/
Build/*/  # keep Build/ root config files if any
!Build/**/*.ini
.vs/
.idea/
*.sln
*.suo
*.VC.db
*.opensdf
*.sdf
# --- Binary content lives in Perforce, not git ---
Content/
!Content/.keep
RawAssets/
*.uasset
*.umap
*.fbx
*.psd
*.blend
*.wav
*.png      # except docs images: re-include below
!docs/**/*.png
# --- Plugins: track source, ignore their build outputs ---
Plugins/**/Binaries/
Plugins/**/Intermediate/
# --- Sim core / tooling ---
simcore/build/
simcore/out/
__pycache__/
.venv/
*.log
# --- Perforce ---
.p4config
.p4ignore.local
```

### 2.5 `.gitattributes`

```gitattributes
* text=auto eol=lf
*.cpp  text eol=lf
*.h    text eol=lf
*.cs   text eol=lf
*.ini  text eol=crlf      # UE writes CRLF on Windows; avoid churn
*.uproject text eol=crlf
*.uplugin  text eol=crlf
*.bat  text eol=crlf
*.ps1  text eol=crlf
*.csv  text eol=lf
*.json text eol=lf
*.md   text eol=lf
# Safety net: if a binary ever slips in, don't diff/merge it (no LFS = no cost)
*.uasset binary
*.umap   binary
*.png    binary
```

Add a CI check (`tools/ci/check_no_binaries.py`) that fails a PR containing any file > 5 MB or any `*.uasset/*.umap`. GitHub also hard-blocks files > 100 MB without LFS.

### 2.6 P4 typemap (binary tier)

```
TypeMap:
    binary+l //rts/....uasset
    binary+l //rts/....umap
    binary+l //rts/....fbx
    binary+l //rts/....psd
    binary+l //rts/....wav
    binary+S2w //rts/....pak
```

`+l` = exclusive lock, so the UE editor can't create conflicting edits. Mostly relevant if a collaborator joins.

---

## 3. Repo structure

```
rts-game/                          (GitHub, private)
├── CLAUDE.md                      # AI project memory (see section 7)
├── AGENTS.md                      # 3-line pointer to CLAUDE.md for other agents
├── README.md                      # human onboarding: setup on Windows, P4 + git
├── RTS.uproject
├── .gitignore  .gitattributes  .editorconfig  .clang-format  .clang-tidy
├── .github/
│   ├── ISSUE_TEMPLATE/{feature.yml,bug.yml,playtest.yml,spike.yml,config.yml}
│   ├── pull_request_template.md
│   ├── labels.yml                 # synced by a workflow
│   └── workflows/
│       ├── simcore.yml            # Linux: build + unit tests + sanitizers (hosted, free tier)
│       ├── data.yml               # Linux: schema-validate data/*.csv|json
│       ├── docs.yml               # markdown lint/link check (optional)
│       └── ue-build.yml           # Windows self-hosted: compile, cook, UE automation tests
├── docs/
│   ├── vision.md                  # one-page pitch, pillars, non-goals
│   ├── design/                    # GDD split by system: combat.md, logistics.md, ui.md ...
│   ├── architecture/
│   │   ├── overview.md            # module diagram, sim/presentation split
│   │   └── adr/0001-engine-choice.md, 0002-vcs-hybrid.md, ...
│   ├── research/                  # these spikes (01..NN)
│   ├── playtests/2027-01-15.md    # PO notes + screenshots (small PNGs only)
│   └── process.md                 # DoR/DoD, labels, release checklist
├── simcore/                       # engine-agnostic C++20 library
│   ├── CMakeLists.txt  CMakePresets.json
│   ├── include/simcore/{world.h, unit.h, weapons.h, los.h, pathfinding.h, orders.h, rng.h, fixed.h}
│   ├── src/
│   ├── tests/                     # doctest/GoogleTest; golden replays
│   ├── bench/                     # micro-benchmarks (1000-unit tick time)
│   └── tools/simcli/              # headless CLI: load scenario JSON, run N ticks, dump JSON
├── data/                          # source of truth for balance (data engineer's home turf)
│   ├── schema/{units.schema.json, weapons.schema.json}
│   ├── units.csv  weapons.csv  armor.csv  factions.json
│   └── scenarios/*.json           # sim test scenarios
├── Source/
│   ├── RTS/                       # UE game module: thin adapters over simcore
│   │   ├── Sim/ (USimSubsystem wraps simcore::World)
│   │   ├── Units/ Camera/ UI/ Input/ Data/ (FTableRowBase structs)
│   │   └── Tests/                 # UE Automation specs (IMPLEMENT_SIMPLE_AUTOMATION_TEST / Spec)
│   ├── RTSEditor/                 # editor-only module: data import commandlets
│   ├── RTS.Target.cs  RTSEditor.Target.cs
├── Plugins/                       # code plugins in git; binary-heavy plugins in P4
├── Config/                        # DefaultEngine.ini, DefaultGame.ini, DefaultInput.ini ...
├── Content/                       # <- Perforce (git-ignored)
└── tools/
    ├── data/validate.py  csv_to_ue.py
    ├── ue/build.ps1  test.ps1  cook.ps1  import_data.py (UE editor python)
    └── ci/check_no_binaries.py  collect_logs.ps1
```

**Key design rule:** `simcore` has **zero** Unreal dependencies. Deterministic fixed-step ticks, integer/fixed-point maths where it matters (lockstep multiplayer later), seeded RNG. UE subscribes to sim events and interpolates visuals. Claude can develop and test it end to end in the Linux sandbox. This is the main productivity lever for an AI with no editor access.

---

## 4. AI-friendly development practices

### 4.1 The constraint

Claude (cloud Linux, no GPU, no memory between sessions) can't open the UE editor, see the viewport, edit `.uasset` files (binary), or run PIE. It **can** write C++/C#/Python, run CMake/GCC/Clang, run unit tests, edit `.ini`/CSV/JSON/Markdown, read logs and screenshots the PO attaches, and open PRs.

### 4.2 Practices

1. **Logic in C++, not Blueprints.** Blueprints are binary `.uasset` files that are not diffable or reviewable and that Claude can't author. Rule: C++ owns all behaviour. Blueprints only subclass C++ classes to assign meshes, materials, sounds and VFX (pure "asset wiring"), done by the PO with Claude's step-by-step instructions. Expose tunables as `UPROPERTY(EditDefaultsOnly)` or, better, read them from DataTables.
2. **Sim/presentation split** (section 3). Roughly 60–70% of RTS gameplay code (orders, movement, targeting, damage, suppression, LOS, supply, AI) can live in `simcore`.
3. **Data in text.** Unit/weapon stats in `data/*.csv`, matching `FTableRowBase` row structs (first column `Name` = row key). UE imports CSV/JSON into DataTables and CurveTables, and reimport reuses the original file path. Automate with an **editor Python script / commandlet** (`UnrealEditor-Cmd.exe RTS.uproject -run=pythonscript -script=tools/ue/import_data.py`) run on the PO's PC or the self-hosted runner. CI validates the CSVs with JSON Schema/pandera **before** UE ever sees them. The PO can own balance changes in a spreadsheet and Claude reviews the diffs: a natural fit for a data engineer.
4. **Config in `.ini`.** Input mappings, rendering, game settings, and `[/Script/...]` defaults are text and diffable.
5. **Spawn content from code where feasible.** Test maps built procedurally (a C++ `ATestArenaGameMode` that spawns units from a scenario JSON) mean Claude can create new test scenarios without touching `.umap` files.
6. **Headless/commandline everything** (Windows, run by the PO or runner):
   - Build: `RunUAT.bat BuildCookRun -project=... -platform=Win64 -clientconfig=Development -build -cook -stage -pak -archive`
   - Tests: `RunUAT.bat RunUnreal -test=UE.EditorAutomation -runtest=RTS. -project=... -build=editor` (Gauntlet), or `UnrealEditor-Cmd.exe RTS.uproject -ExecCmds="Automation RunTests RTS.;Quit" -unattended -nullrhi -log`
   - Boot smoke test: Gauntlet `UE.BootTest` / `UE.EditorBootTest`.
   Wrap these in `tools/ue/*.ps1` so the PO runs one command and pastes one output file.
7. **Feedback loop with the human:**
   - `tools/ue/collect_logs.ps1` zips `Saved/Logs/*.log`, automation reports and the latest screenshots into `playtest-<date>.zip`. The PO attaches the relevant log tail and 1–3 screenshots to the issue/PR.
   - An in-game **debug overlay and console commands** (`rts.DumpSimState`, `rts.Screenshot`) that write JSON state dumps Claude can read.
   - Automation **screenshot comparison tests** (UE functional tests) on the self-hosted runner, with diffs uploaded as artifacts (keep under the 500 MB private-repo artifact cap, or set short retention).
   - Structured logging with a `LogRTS` category and the git SHA in the log header.
8. **Small PRs, one issue each.** Claude includes "How to verify" steps tailored for the PO in every PR.
9. **Unreal text-asset limitations:** `.uasset`/`.umap` are binary. UE5's *One File Per Actor* (World Partition) reduces map conflicts but files are still binary. There's no official text serialization, and plugins that export assets to text exist but aren't reliable round-trip. Editor Python and commandlets *can* create or modify assets programmatically, so Claude can write such scripts for the PO to run.
10. **Unity comparison:** Unity's YAML scene/prefab serialization ("Force Text") is genuinely more AI-editable, Unity Test Framework runs in `-batchmode -nographics`, and C# compiles faster. This is the strongest argument for Unity in an AI-heavy workflow, and should be weighed in the engine ADR against UE5's photoreal advantage.

---

## 5. Testing & CI

### 5.1 Test pyramid

| Layer | Tool | Runs where | Owner |
|---|---|---|---|
| Sim unit tests | doctest/GoogleTest + CTest | GitHub hosted `ubuntu-latest` | Claude |
| Sim scenario / golden replays | `simcli` runs scenario JSON for N ticks and compares the state hash | ubuntu | Claude |
| Determinism | Same scenario run twice, and on gcc vs clang/MSVC; hashes must match | ubuntu + Windows runner | Claude |
| Data validation | Python (jsonschema/pandera) on `data/` | ubuntu | Claude/PO |
| Sanitizers / static analysis | ASan/UBSan builds, clang-tidy | ubuntu | Claude |
| UE compile | UBT `Build.bat RTSEditor Win64 Development` | **self-hosted Windows** (PO's PC) | auto |
| UE automation tests | Automation Spec / Functional tests via `RunUnreal` | self-hosted | auto |
| Boot / smoke | Gauntlet `UE.BootTest` on packaged build | self-hosted | auto |
| Playtest | Human, with checklist | PO | PO |

### 5.2 GitHub Actions

`simcore.yml` (sketch):

```yaml
name: simcore
on: { pull_request: { paths: ['simcore/**','data/**','.github/workflows/simcore.yml'] }, push: { branches: [main] } }
jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: hendrikmuhs/ccache-action@v1
      - run: cmake --preset ci && cmake --build --preset ci -j && ctest --preset ci --output-on-failure
      - run: python tools/data/validate.py data/
```

`ue-build.yml`: `runs-on: [self-hosted, windows, ue5]`, triggered on PRs labelled `needs-ue-build` and on `main`, plus `workflow_dispatch`. Steps: checkout (`clean: false` to keep Intermediate/ for incremental builds), `p4 sync //rts/Content/...`, `tools/ue/build.ps1`, `tools/ue/test.ps1`. Upload logs as artifacts with `retention-days: 7`.

### 5.3 Costs and practicalities

- **Hosted Linux (private repo):** 2,000 free min/month. With path filters, `ccache` and `timeout-minutes`, expect 200–600 min/month: **$0**.
- **Self-hosted Windows runner on the PO's PC:** **$0** today (GitHub docs: self-hosted usage is free). Watch the postponed $0.002/min fee, which would be about $0.60/month at 300 min. Set a $0 Actions budget so it would fail closed.
- **Runner hygiene:** private repo only. Run as a dedicated low-privilege Windows user. Jobs only run when the PC is on, so queue them and let the PO kick them off. Pause the runner while gaming or playtesting, since UE builds use all cores.
- **Why not hosted Windows for UE:** the engine isn't preinstalled (tens of GB), hosted disks are too small, builds take hours, and per-minute cost is higher. Epic's licence also restricts redistributing engine binaries into shared images.
- Optional later: Horde (Epic's build system) or TeamCity/Jenkins are overkill for one person.

---

## 6. Backlog & process

### 6.1 Tools

GitHub Issues + **GitHub Projects (v2)** board (free on private repos). Views: *Board* (Status: Inbox → Ready → In Progress → In Review → Playtest → Done), *Roadmap* (by milestone), *Bugs*. Custom fields: `Size` (XS/S/M/L), `Priority` (P0–P3), `Area`.

### 6.2 Labels (`.github/labels.yml`)

| Group | Labels |
|---|---|
| type | `type:feature`, `type:bug`, `type:spike`, `type:chore`, `type:docs`, `type:balance` |
| area | `area:simcore`, `area:ue-gameplay`, `area:ui`, `area:camera-input`, `area:ai`, `area:data`, `area:art-pipeline`, `area:ci`, `area:audio`, `area:netcode` |
| who | `needs-po` (needs a PO decision/asset/editor action), `needs-editor` (requires human editor work), `ai-ready` (Claude can complete without editor) |
| flow | `needs-ue-build`, `blocked`, `playtest-required`, `good-first-slice` |
| priority | `P0-critical`, `P1-high`, `P2-normal`, `P3-later` |

### 6.3 Milestones (proposed)

1. **M0 — Foundations:** repos, P4, CI, CLAUDE.md, sim core skeleton, ADRs 0001–0005.
2. **M1 — "Box Battle":** grey-box units (cubes) selectable, moving and fighting on a flat map, driven by simcore. Data-driven stats.
3. **M2 — Combat core:** LOS/fog of war, cover, suppression, weapons vs armour, morale.
4. **M3 — Vertical slice:** one photoreal map, 2 factions × 6 units, skirmish AI, UI and camera polish. **Go/no-go playtest.**
5. **M4 — Content & meta:** deployment/deck system, more units and maps, save/replay.
6. **M5 — Multiplayer prototype** (lockstep with the deterministic simcore).
7. **M6 — Steam Early Access readiness.**

### 6.4 Definition of Ready / Done

**Ready** (PO + Claude agree before work starts): user story or problem stated; acceptance criteria testable; `ai-ready` vs `needs-editor` marked; dependencies and data/asset needs listed; size ≤ M (else split).

**Done:** acceptance criteria met; unit tests added or updated and CI green; UE build green (if it touches `Source/`); docs/ADR updated if behaviour or architecture changed; PR has "How to verify" steps; PO playtest checklist passed for `playtest-required` items; CLAUDE.md updated if a convention changed.

### 6.5 Issue template (`.github/ISSUE_TEMPLATE/feature.yml`)

```yaml
name: Feature
description: New gameplay/tech capability
labels: ["type:feature"]
body:
  - type: textarea
    id: story
    attributes: { label: User story / problem, placeholder: "As a player I want ... so that ..." }
    validations: { required: true }
  - type: textarea
    id: ac
    attributes: { label: Acceptance criteria, placeholder: "- [ ] Given ... when ... then ..." }
    validations: { required: true }
  - type: dropdown
    id: editor
    attributes: { label: Needs editor work by PO?, options: ["No (ai-ready)", "Yes (needs-editor)", "Unsure"] }
  - type: textarea
    id: data
    attributes: { label: Data / assets needed, description: "CSV rows, meshes, Fab packs, sounds" }
  - type: textarea
    id: notes
    attributes: { label: Design notes / references, description: "Links to docs/design, screenshots, CoH/WARNO references" }
```

Also: `bug.yml` (steps, expected/actual, log excerpt, screenshot, git SHA + P4 CL), `playtest.yml` (session goal, build, findings list → each becomes an issue), `spike.yml` (question, timebox, output doc path).

### 6.6 PR template + playtest checklist

```markdown
## What & why
Closes #

## How to verify (PO)
1. `git pull` / `p4 sync` ; run `tools/ue/build.ps1`
2. Open map ... / run `rts.Scenario tank_duel`
3. Expect ...

## Checklist
- [ ] simcore tests added/updated, CI green
- [ ] UE build green (self-hosted) or N/A
- [ ] Data schema updated or N/A
- [ ] Docs/ADR/CLAUDE.md updated or N/A

## Playtest checklist (PO, if `playtest-required`)
- [ ] Builds and launches without errors in log
- [ ] Feature behaves as per acceptance criteria
- [ ] No obvious perf drop (stat fps / stat unit screenshot)
- [ ] Feels right? (1–5 + one sentence)
- [ ] Screenshot/video attached
```

### 6.7 Cadence

Weekly loop: the PO grooms the Inbox (15 min), Claude proposes the next 3–5 `Ready` issues, implements them as PRs, the PO reviews/playtests in batch, and findings become new issues. Each Claude session starts by reading `CLAUDE.md` + the board's *In Progress/Ready* columns (`gh project item-list`, `gh issue list`).

---

## 7. Project memory (draft `CLAUDE.md`)

Claude Code reads `CLAUDE.md` at the repo root each session. Since v2.1.277 (Sep 2026) it also falls back to `AGENTS.md` when no `CLAUDE.md` exists, and `CLAUDE.md` wins when both are present. Keep `CLAUDE.md` canonical and make `AGENTS.md` a pointer, so other tools also work.

```markdown
# CLAUDE.md — RTS project memory

## What this is
Modern-day photoreal RTS (CoH / WARNO / Broken Arrow inspired). Solo PO (data engineer, Windows,
plays/tests) + AI dev (Claude, cloud Linux, no GPU, no editor, no memory between sessions).
Vision: docs/vision.md. Current milestone: see GitHub milestones. Decisions: docs/architecture/adr/.

## Golden rules
1. All gameplay logic goes in `simcore/` (pure C++20, no Unreal headers) unless it is presentation.
2. UE code in `Source/RTS` is a thin adapter: subsystems, actors, UI binding. No gameplay maths in Blueprints.
3. Balance numbers live in `data/*.csv|json` — never hard-code stats. Update `data/schema/` too.
4. Never add binary files to git (`Content/`, .uasset, .umap, .fbx, images > 1 MB). Binary content is in
   Perforce (`//rts/Content`) and is the PO's job; write step-by-step editor instructions instead.
5. Do not enable Git LFS, Codespaces or paid runners. Keep CI minutes low (path filters, ccache).
6. Determinism: simcore uses fixed timestep (`kTickHz`), seeded `simcore::Rng`, no `float` in
   lockstep-critical state (use `Fixed`), no unordered iteration affecting results.
7. One issue → one branch (`feat/123-short-name`) → one small PR with "How to verify (PO)".

## Commands
- Sim core: `cmake --preset dev && cmake --build --preset dev && ctest --preset dev`
- Scenario: `./simcore/build/dev/simcli data/scenarios/tank_duel.json --ticks 600 --dump out.json`
- Data check: `python tools/data/validate.py data/`
- (PO, Windows) UE build: `tools/ue/build.ps1`; tests: `tools/ue/test.ps1`; logs: `tools/ue/collect_logs.ps1`

## Conventions
- C++: Unreal style in Source/ (U/A/F prefixes); snake_case files + PascalCase types in simcore;
  clang-format enforced. Tests next to feature in simcore/tests/<area>_test.cpp.
- UE row structs mirror CSV columns 1:1; first column `Name`.
- Commits: Conventional Commits (`feat(simcore): ...`). PRs squash-merged.
- Docs: new architectural choice → ADR (`docs/architecture/adr/NNNN-title.md`, template in 0000).

## Session start checklist
1. Read this file, docs/architecture/overview.md, and the issue you're assigned.
2. `gh issue list --label ai-ready --state open` / check project board "Ready".
3. If the task needs editor work, split: code PR + `needs-editor` issue with exact steps.

## Known gotchas
- PO's working copy mixes git (text) and P4 (Content/). Don't move files across that line.
- UE `.ini` files are CRLF. Don't reflow them.
- UE version pinned in RTS.uproject (`EngineAssociation`). Upgrades need an ADR.
```

`AGENTS.md`: "See CLAUDE.md for all project conventions; it is the single source of truth."

Also keep `docs/architecture/overview.md` and a running **`docs/STATUS.md`** (last 5 merged PRs, current focus, open questions for the PO). Claude updates it at the end of each session, which gives cheap continuity across sessions with no memory.

---

## 8. Release targets (later)

- **Steam Direct:** $100 per app, non-refundable, recouped after the product earns $1,000 adjusted gross revenue. Plan for Steam's review time and a "Coming Soon" page well ahead of launch (wishlists drive visibility). Check current Steamworks docs for minimum lead times at that point.
- **Early Access:** suits an RTS (balance iteration with players). Requires a playable build with honest feature disclosure. Target after M3/M4.
- **Steam Playtest** (free, separate app ID) is a good intermediate step for external feedback.
- **UE licence:** free to use; royalty applies only above Epic's gross-revenue threshold (currently 5% above $1M lifetime per product, check at release). Marketplace (Fab) assets under the Standard License may ship inside the game but not be redistributed as source.
- Build pipeline: add `tools/ue/package.ps1` + SteamPipe upload (`steamcmd` with `app_build.vdf`) to the self-hosted runner in M6.

---

## 9. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| GitHub reinstates the self-hosted runner fee or changes free quotas | Small monthly cost | $0 budgets (fail closed); fees would be about $1/month at our volume; sim CI can move to a public sim-core repo |
| Accidental LFS/binaries pushed to GitHub | Repo bloat, quota | `.gitignore` + `check_no_binaries` CI + pre-commit hook; no LFS install in the repo |
| PO's PC is a single point of failure (P4 server, runner, assets) | Loss of assets | 3-2-1 backup: external drive + B2 nightly; restore drill each milestone |
| P4 learning curve for a git user | Friction | Start with local folders + backup in M0; adopt P4 when real map/asset edits begin; one-page `docs/p4-cheatsheet.md` |
| Two VCS histories drift | Confusing repro | SHA/CL cross-referencing convention; release tags record both |
| AI can't see the game | Wrong visual/feel results | Sim/presentation split, debug overlays, JSON state dumps, screenshot tests, PO playtest checklist |
| Blueprint creep | Logic invisible to AI | Rule in CLAUDE.md; PR review flags new Blueprint logic |
| Marketplace licence breach in a public repo | Legal | Keep game repo private; assets never in git |
| Public sim-core repo + self-hosted runner | Remote code execution on the PO's PC | Never attach a self-hosted runner to a public repo |
| Azure DevOps "free LFS" or Diversion terms change | Migration cost | Not on the critical path; P4 self-hosted has no vendor quota |
| Session amnesia | Rework, inconsistent style | CLAUDE.md + STATUS.md + ADRs + small issues |
| UE build times on a home PC | Slow feedback | Incremental builds on the runner (`clean: false`), unity builds, build only on `needs-ue-build`/main |

---

## 10. Sources

GitHub billing and quotas
- Git LFS billing (metered, 10 GiB free): https://docs.github.com/en/billing/concepts/product-billing/git-lfs
- Included product usage (Actions 2,000 min/500 MB, Codespaces 120 core-h/15 GB, LFS 10 GB): https://docs.github.com/en/billing/reference/product-usage-included
- Actions billing (free for public repos and self-hosted runners): https://docs.github.com/en/actions/concepts/billing-and-usage
- 2026 Actions pricing changes: https://github.com/resources/insights/2026-pricing-changes-for-github-actions
- GitHub changelog on Actions pricing: https://github.blog/changelog/2025-12-16-coming-soon-simpler-pricing-and-a-better-experience-for-github-actions/
- Self-hosted fee postponed: https://www.techzine.eu/news/devops/137396/github-bends-to-criticism-and-delays-paid-self-hosting-of-runners/
- GitHub pricing calculator: https://github.com/pricing/calculator

Alternatives / storage
- Perforce P4 free tier: https://www.perforce.com/products/helix-core/free-version-control
- Diversion pricing: https://diversion.dev/pricing
- Unity DevOps 2026 changes: https://discussions.unity.com/t/unity-devops-updates-in-2026/1711090
- Unity pricing updates: https://unity.com/products/pricing-updates
- Azure Repos Git limits: https://learn.microsoft.com/en-us/azure/devops/repos/git/limits
- Azure Repos large files / LFS: https://learn.microsoft.com/vsts/git/manage-large-files
- GitLab storage quotas: https://docs.gitlab.com/user/storage_usage_quotas
- Backblaze B2 pricing: https://www.backblaze.com/cloud-storage/pricing

Unreal Engine
- Gauntlet / RunUnreal: https://dev.epicgames.com/documentation/en-us/unreal-engine/running-gauntlet-tests-in-unreal-engine
- Gauntlet overview: https://dev.epicgames.com/documentation/unreal-engine/gauntlet-automation-framework-overview-in-unreal-engine
- UAT overview: https://dev.epicgames.com/documentation/unreal-engine/unreal-automation-tool-overview-for-unreal-engine
- Data-driven gameplay (DataTables/CSV): https://dev.epicgames.com/documentation/en-us/unreal-engine/data-driven-gameplay-elements-in-unreal-engine
- DataTable reimport via Python (forum): https://forums.unrealengine.com/t/reimport-datatable-csv-with-python/567768
- Fab licences: https://dev.epicgames.com/documentation/fab/licenses-and-pricing-in-fab
- Fab assets on GitHub (unresolved forum question): https://forums.unrealengine.com/t/github-project-distribution-and-free-fab-assets/2665655

Process / memory / release
- AGENTS.md: https://agents.md/
- Claude Code reads AGENTS.md (Sep 2026): https://infoworld.com/article/4224410/claude-code-now-also-accepts-instructions-in-openais-agents-md-format.html
- Steam Direct fee: https://partner.steamgames.com/doc/gettingstarted/appfee

*Unverified this spike (from prior knowledge, re-check before relying on it):* exact per-GiB LFS overage rates, the UE royalty threshold, Azure DevOps hard LFS quotas (none published), the maturity of the UE5 built-in Git provider, and GitHub's guidance against self-hosted runners on public repos (long-standing in GitHub's security docs).
