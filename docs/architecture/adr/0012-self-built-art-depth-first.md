# ADR-0012: Self-built art, depth before breadth

- **Status:** Accepted (PO decision, 2026-12-08)
- **Date:** 2026-12-08
- **Deciders:** PO; written up by Claude
- **Supersedes:** the "Buy" list and M5 art budget in the master plan v0.2 (§6, §10); the scanned-asset
  route of #39; Track B of ADR-0010 as a dependency (it stays possible, nothing may wait on it).

## Context
On 2026-12-08 the PO reviewed the game in Unreal and judged that it looks nothing like the target
(`docs/art/visual-target.md`; concept frames in `D:\Contention\tools\refs`). The frames showed a flat farm field with
soldiers and vehicles assembled from primitives.

Three things caused it:
1. **Method.** Models were assembled from primitive shapes with tiling textures, a whole roster in a few
   hours. There was no high-poly source, no bake, and no comparison against the reference.
2. **Breadth first.** Every unit type got a first pass before any single asset reached the target. The look
   proof the visual target asks for (one street, shots 1 and 2) was never built; the lanes dressed map 01's
   fields instead.
3. **Conflicting documents.** The master plan said to buy soldier, vehicle and animation packs. ADR-0010's
   addendum said free and self-built. Sessions followed whichever they read.

The PO's decisions, restated on 2026-12-08:
- **No spend on assets.**
- **Everything is built in-house, models included.** Other people's templates and packs are not the default.

## Decision
1. **Source: self-built.** Meshes, rigs' gear, uniforms, vehicles, buildings, props, effects textures and
   sounds are made by this project's scripts and tools. Allowed inputs:
   - CC0 surface scans (ambientCG, Poly Haven) as material inputs;
   - the CC0 MPFB body as the anatomical base under a self-made uniform and gear;
   - CMU motion capture, as ADR-0010 states.
   The PO may remove any of these; each is recorded in the licence manifests. Nothing paid. No shelf models.
2. **Method: a real modelling pipeline, by script, in Blender.** High-poly source (subdivision, bevels,
   booleans, displacement) → low-poly → baked normal, ambient-occlusion and curvature maps → layered PBR
   materials whose wear, dirt and wetness masks are driven by the bakes. Assembled primitives are a
   blocking-out stage, never a deliverable.
3. **Depth before breadth.** One asset of each kind is taken to the target before the next one starts:
   one street, one building family, one soldier, one vehicle (#462). No roster-wide pass and no map-wide
   dressing pass until that proof is accepted.
4. **Reference-compare loop.** Every asset is rendered at the game cameras (RTS at about 150 m, close at
   about 5 m) beside the reference. The author lists the visible differences and iterates. Before the PO is
   asked, a fresh reviewer agent that sees only the two images must fail to name a category-level gap:
   silhouette, material response, wear, scene density, grade.
5. **Acceptance is the PO's eye.** A visual issue is done when the PO has looked at the in-engine shots
   beside the reference and accepted them. A merged PR is not acceptance. Statistics about an image
   (histograms, saturation) guide the work and do not replace the look.
6. **Scene and grade count as much as models.** Density (rubble, cables, kerbs, clutter, smoke, wrecks) and
   the overcast grade are part of the proof, not a later polish step.

## Consequences
- Slower per asset, and far fewer assets at first. The slice may ship its first playtest with some
  grey-box units next to target-quality ones; that is accepted.
- Honest ceiling: hard-surface work (vehicles, buildings, rubble, street furniture) can get close to the
  target. Soldiers at the close camera are the hardest and will lag. The concept frames are paintings; the
  goal is "clearly the same world" in a real-time frame on the home server's GPU, not a pixel match.
- The primitive-built unit meshes and the field dressing passes (#278, #310, #381, #428) are placeholders.
  The plumbing they proved stays: LOD tiers, animation states, material instances per faction, VFX keys.
- Epic-account content (Megascans, MetaHuman, Game Animation Sample) is not used. If the PO later allows
  scanned surfaces from Fab, the licence check in `docs/setup/fab-assets.md` still has to be done first.
- Engine capture runs for this loop follow #461 (off-screen, low priority, small look-dev map), because the
  loop produces many renders.

## Amendment, 2026-12-11 (PO)

- **Own work.** No third-party meshes, however licensed, and nothing anyone could point at and name the source of.
  Generic CC0 surface textures and CC0 sky images are allowed, licence logged. Reference photos and generated concept
  pictures are for looking only. Existing breaches are tracked: downloaded dressing props (#720); the soldiers' body
  base from a third-party human generator (no new use; replaced by a self-built body in a later issue).
- **Target frames.** The PO accepted eight generated concept frames of one fictional district as the look target.
  A target frame is rebuilt like for like: an object register, a frozen match camera, per-object checks, and the two
  pictures side by side from the first rough pass (#719).
- **Cameras.** Decision 4's "about 150 m, close at about 5 m" is replaced by the game cameras at 40, 90 and 150 m,
  each with its own pitch; close views are for diagnosis only.
- **Order of work** is scene before asset: layout and depth, vegetation mass, light, ground, then surfaces
  (`.claude/skills/photoreal-art`, research in `docs/research/art-2026-12/`).
