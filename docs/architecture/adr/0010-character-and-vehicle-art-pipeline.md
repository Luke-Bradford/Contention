# ADR-0010: Character and vehicle art pipeline

- **Status:** Accepted (Claude, under the PO's standing autonomy; the PO can veto)
- **Date:** 2026-12-07
- **Deciders:** Claude; PO direction in #43 and `docs/art/visual-target.md`

## Context
The game needs photoreal soldiers and vehicles for six factions (`docs/design/factions.md`), readable at
a 150 m RTS camera and good up close, with up to ~2,000 soldiers on screen. There are no artists and no
budget. The PO wants nothing to depend on them, but some free sources need an account in their name.

Research (2026-12-07, official sources unless noted; full notes on #43):
- **MetaHuman** (UE 5.6+): covered by the Unreal Engine licence, commercial use allowed, Python API
  since 5.7. But creating characters (auto-rig, texture synthesis) needs an **Epic account and Epic's
  cloud**. Crowds in 5.8 are experimental.
- **Fab / Megascans, Epic's Game Animation Sample:** free for commercial use (Fab Standard licence;
  Epic Content licence, Unreal-only for the samples). Both need an **Epic account** to download.
- **Mixamo:** royalty-free, needs an **Adobe account**. **CMU motion capture:** commercial use
  allowed (no resale), **no account**.
- **MakeHuman / MPFB2:** realistic parametric human bodies with rigs; exported characters are
  **CC0**, no account.
- **AI 3D generation:** Hunyuan3D's licence **excludes the UK**. TRELLIS (MIT) bundles NVIDIA
  research-only renderers. Most tools need 16-30 GB of VRAM (the server has 11 GB, and its driver
  faults). Fine for clutter, poor for hard-surface vehicles, unusable for rigged hero characters.

## Decision
Two tracks, so work never waits on an account:

**Track A: no account (start now).**
- Bodies: MakeHuman/MPFB2 base meshes and rigs (CC0 output), several builds and faces, skinned
  in Blender by script.
- Gear and weapons: modular hard-surface meshes modelled by script in Blender (helmets, plate
  carriers, pouches, packs, rifle families), textured with CC0 scanned materials (ambientCG).
- Camouflage: generated tileable patterns from each faction's `art.palette` (CPU, deterministic,
  fully owned); one master material with wear, dirt and wetness; a material instance per faction.
- Animation: CMU motion capture retargeted to the shared skeleton (locomotion, crouch, prone, aim,
  fire). It is licensed for commercial use with no resale, and is downloaded from the official CMU
  site only (some mirrors relabel it non-commercial).
- Vehicles: one scripted base mesh per family (MBT, IFV, 8x8 APC, 4x4, truck, artillery,
  helicopter, civilian pickup and SUV), plus faction details and paint. Fictional shapes only (ADR-0008).

**Track B: account-gated upgrades (when the PO signs the Epic launcher in on the server, once).**
MetaHuman heads and bodies for the close-up LOD, Megascans 3D debris and props, and the Game Animation
Sample for locomotion. Track A meshes keep working as the mid and far LODs.

**Not used:** Hunyuan3D (UK excluded), Bandai Namco motion data (non-commercial), and free models
that replicate real vehicles (ADR-0008).

**Distance tiers:** full skeletal mesh up to ~40 m, simplified skeletal LODs to ~120 m, then
instanced vertex-animation meshes (AnimToTexture), so 2,000 soldiers fit the budget in the look bible.

## Consequences
- Work starts immediately on Track A. Its quality ceiling is "very good game character", not
  "scanned human". Track B lifts the close-ups when the account step happens.
- All source assets stay out of git (ADR-0009). Only the scripts that build or modify them are
  committed. A licence manifest sits next to each downloaded set.
- The PO's only remaining action for art is the one-time Epic sign-in (recorded in STATUS.md).

## Addendum 2026-12-07: self-built, free only
PO decision: no paid assets, and we build our own rather than lean on shelf content. **Track A is the
plan; Track B (Epic account) is optional and nothing waits on it.** The PO no longer has an art action.

The primitive-mesh kit (`tools/art/soldier/soldier.py`) proved the faction reads: colour, camo and ID
markings are distinct at RTS distance. It also showed that its quality ceiling is a prototype. It stays as
tooling for markings and variants. Realism comes from:
- **Uniforms:** scripted garment patterns sewn onto the MPFB bodies with cloth simulation, and wrinkles
  baked to normal maps.
- **Gear and vehicles:** higher-fidelity scripted hard-surface modelling with high-to-low bakes and
  wear/dirt masks.
- **Surfaces:** CC0 scans (ambientCG; Poly Haven models, textures and skies).
- **AI generators:** local image-to-3D and texture generators only after a licence check (Hunyuan3D is
  excluded).

Order: the environment (a ruined street at RTS height) first, because it carries most of the image.

## Amendment, 2026-12-11

Superseded in part by the ADR-0012 amendment of the same date: third-party models are no longer an allowed input
(CC0 textures and sky images only), and the third-party body base under the soldiers gets no new use.
