# Windows setup guide (PO)

Step-by-step setup for the **home server** and the **gaming PC**. Tick each box as you go.
Where a step says "check Epic's page", that's because tool versions change and Epic's
requirements page for UE 5.8 is the source of truth.

Time needed: roughly an evening, mostly waiting for downloads (Unreal is ~100 GB with
editor symbols).

---

## Part A: both machines

- [ ] **Git for Windows**: https://git-scm.com/download/win (defaults are fine).
- [ ] **Visual Studio 2026** (Community is free). Epic's UE 5.8 page (checked Dec 2026):
  VS 2019 is **not supported**; VS 2022 needs 17.14+; **VS 2026 18.0+ is recommended**.
  Minimums: MSVC 14.38 (14.50 recommended), Windows SDK 10.0.22621 (10.0.26100 recommended),
  .NET 10. Workloads to tick:
  - *Desktop development with C++*, plus **C++ CMake tools for Windows** (gives CMake and Ninja)
  - *.NET desktop development*
  - *.NET Multi-platform App UI development*
  - *Game development with C++*, plus *C++ profiling tools*, *C++ AddressSanitizer*, and a
    *Windows 11 SDK (10.0.26100)*

  Or let winget do it unattended (only a UAC prompt; used on the home server):
  ```powershell
  winget install --id Microsoft.VisualStudio.Community --exact --override "--passive --wait --norestart --includeRecommended --add Microsoft.VisualStudio.Workload.NativeDesktop --add Microsoft.VisualStudio.Workload.ManagedDesktop --add Microsoft.VisualStudio.Workload.NetCrossPlat --add Microsoft.VisualStudio.Workload.NativeGame --add Microsoft.VisualStudio.Component.VC.CMake.Project --add Microsoft.VisualStudio.Component.VC.ASAN --add Microsoft.VisualStudio.Component.VC.DiagnosticTools --add Microsoft.VisualStudio.Component.Windows11SDK.26100"
  ```
  Reboot afterwards. CMake and Ninja are on PATH only in a *Developer PowerShell for VS 2026*.
- [ ] **Epic Games Launcher** (`winget install --id EpicGames.EpicGamesLauncher --exact`), then
  sign in and install **Unreal Engine 5.8** (Library → Engine Versions → +) onto a big drive.
  In Options, tick *Editor symbols for debugging* (large, but makes crash logs useful).
- [ ] **Python 3.12+** from python.org (tick "Add to PATH"). Then:
  `pip install jsonschema==4.23.0 pyproj==3.8.0` (the versions CI pins in `.github/workflows/data.yml`;
  `tools/data/validate.py` needs pyproj to check a real map's georeference, #303)
- [ ] **P4V** (Perforce visual client; also installs `p4` and P4Admin) from
  perforce.com/downloads, or `winget install --id Perforce.P4V --exact`.
- [ ] Clone the repo:
  ```powershell
  cd D:\dev            # any fast drive with plenty of space
  git clone https://github.com/Luke-Bradford/contention.git
  cd contention
  cmake -S simcore -B simcore/build
  cmake --build simcore/build --config Release
  ctest --test-dir simcore/build -C Release --output-on-failure
  simcore\build\Release\simcli.exe --seed 1 --squads 250 --size 8 --ticks 2400
  ```
  [ ] The last line shows `final hash <h>`: `<h>` must equal the movement hash in
  `docs/determinism-runs.md` (the value Linux and Windows CI produce). A different value means a determinism problem (ADR-0003): tell Claude.

---

## Part B: home server

> **As built on the home server (`GHASSTSERVERV2`, 2026-12-05, by Claude, unattended):**
> - **B1 Perforce**: P4D 2026.2 (checksum + Authenticode verified) as Windows service
>   `Perforce` (`p4s.exe` in `C:\Program Files\Perforce\Server`, delayed auto-start, restart on
>   failure). `P4ROOT=D:\Contention\perforce` (NVMe; ACL SYSTEM + Administrators only), port `1666`,
>   firewall: TCP 1666 from **LocalSubnet** only. Super user `luke` (password in Credential
>   Manager → `Perforce:contention`), protections = `super user luke * //...` only,
>   `security=3`, `dm.user.noautocreate=2`, `run.users.authorize=1`. Stream depot `contention`,
>   mainline `//contention/main`, typemap below. Connect: `GHASSTSERVERV2:1666`.
> - **B2 runner**: deferred to #5 (public repo: fork PRs can target self-hosted runners).
> - **B3 shares**: `\\GHASSTSERVERV2\contention-builds` (read) and `\\GHASSTSERVERV2\ue-ddc`
>   (change), folders under `D:\Contention\shares\`, PO account only, inheritance from `D:\` removed.
> - **B4 backups**: `tools/infra/install-backup-task.ps1 -Destination V:\backups\contention`
>   (V: = separate 6 TB disk). Daily 03:00 as SYSTEM; restore drill passed.
> - Repo ACL `D:\Repos\Contention`: SYSTEM, Administrators, PO only (the backup runs git as
>   SYSTEM on it, so nobody else may be able to write `.git/config`).
>
> The checklist below is kept as the recipe for rebuilding or a second server.

### B1. Perforce server (binary assets, ADR-0006)
- [ ] Download **P4 Server (p4d)** for Windows from perforce.com (the free tier needs no
  licence key: up to 5 users / 20 workspaces).
- [ ] Install it as a Windows service. Put the server root on a big drive, e.g. `E:\p4root`.
  Port: `1666`.
- [ ] In P4V, connect to `localhost:1666`, create your user `luke`, set a password.
- [ ] Create a stream depot named `contention` with a mainline stream `//contention/main`
  (Admin → New Depot → type *stream*).
- [ ] Set the typemap (P4Admin → Tools → Administration → Typemap, or `p4 typemap`):
  ```
  TypeMap:
      binary+l //contention/....uasset
      binary+l //contention/....umap
      binary+l //contention/....fbx
      binary+l //contention/....psd
      binary+l //contention/....wav
      binary+S2w //contention/....pak
  ```
  `+l` = exclusive lock, so two editors can't make conflicting changes to a binary file.
- [ ] Windows Firewall: allow inbound TCP 1666 on your **home network only**. Don't expose it
  to the internet. If you want remote access later, use a VPN such as Tailscale.

### B2. Self-hosted GitHub runner (Unreal builds), locked down for a public repo (ADR-0009)
- [ ] GitHub → repo **Settings → Actions → General**:
  - *Fork pull request workflows from outside collaborators* → **Require approval for all
    outside collaborators**.
  - *Workflow permissions* → **Read repository contents**.
- [ ] Create a local Windows user `gh-runner` (standard user, not admin).
- [ ] **Settings → Actions → Runners → New self-hosted runner → Windows**. Follow the
  commands it shows; install it **as a service running as `gh-runner`**. Add the label
  **`ue-builder`** when asked.
- [ ] Give `gh-runner` read access to the UE 5.8 install folder and write access to a build
  folder, e.g. `E:\ci`.
- [ ] Claude will only target this runner from workflows triggered by `push` to `main` or
  manual `workflow_dispatch`, never from pull requests.
- Tip: pause the service while you're using the server heavily. Unreal builds use every core.

### B3. Shared build drop and DDC
- [ ] Create a share `\\SERVER\contention-builds` (read-only for your gaming PC user).
  CI copies packaged builds there.
- [ ] Create a share `\\SERVER\ue-ddc` (read/write) for Unreal's shared derived data cache,
  so shaders compile once for both machines. Claude will add the `DefaultEngine.ini` setting.

### B4. Backups (3-2-1)
- [ ] Plug in an external drive. Claude will provide `tools/infra/backup.ps1`: a nightly
  Perforce checkpoint, a git bundle, and robocopy to the external drive, scheduled with Task
  Scheduler.
- [ ] Optional offsite: a Backblaze B2 account plus `rclone` (about $6.95/TB/month, first 10 GB
  free). Claude will script this when the asset library grows.

### B5. VS Code (optional but handy)
Extensions: *C/C++*, *CMake Tools*, *Python*, *GitHub Pull Requests*, *Perforce for VS Code*.

---

## Part C: gaming PC
- [ ] Part A done.
- [ ] In P4V, connect to `SERVER:1666` and create a workspace for `//contention/main` mapped
  into the **same folder** as your git clone. Git ignores `Content/`, and Perforce owns it.
- [ ] Map `\\SERVER\contention-builds` as a drive (e.g. `B:`) to play CI builds.

---

## Part D: GitHub account safety (free tier, £0)
- [ ] **Settings → Billing and licensing → Budgets**: set **$0** budgets for Actions,
  Git LFS, Codespaces and Packages, so going over a limit blocks instead of billing.
  (Public repos already get free Actions minutes.)
- [ ] Repo **Settings → Branches**: protect `main` (require PRs and passing status checks).
  As the only human you can still merge your own PRs.
- [ ] Never drag marketplace or Megascans files into GitHub. They live in Perforce.

When done, tell Claude which steps worked, paste the `simcli` hash, and Claude will add the
Unreal project and the server build workflow.
