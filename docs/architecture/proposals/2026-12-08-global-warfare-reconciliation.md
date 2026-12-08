# Reconciliation: "Persistent Global Warfare RTS" supplement (#260)

*Lead session, 2026-12-08. Input: `2026-12-08-global-warfare-supplement.md` (PO-supplied, kept verbatim
next to this file). The supplement asks to be reconciled before it is treated as authoritative. This
document is that reconciliation. **Nothing here changes an accepted ADR yet.** The two calls that are
the PO's (scope and order) are listed in section 6.*

## 1. Summary

The supplement agrees with most of what is built. The setting (2030–2035), the six factions, the
fictional-names rule, the authoritative simulation separate from Unreal, true-scale units, the ruined
street at a ~45° camera, swap-model destruction and 60 fps at 1440p are all already decided or in
progress.

The real difference is **scope**:
- The supplement wants **one persistent world, from an orbital globe down to squads**, with global
  economy, diplomacy, research and industry.
- The current plan (master plan §2, ADR-0004) is **bounded 8×8 km battle maps**. It lists a
  continent-scale campaign as a v1 non-goal and adds a campaign layer later, as a separate scene.

**Recommendation:**
- Treat the supplement as the long-term north star for the campaign layer (M6+).
- Do not re-order current work: the vertical slice comes first, then the operational, theatre and
  global layers.
- Adopt five cheap hedges now (section 5) so that path stays open.

## 2. What already holds

| Supplement | Where it already holds |
| --- | --- |
| Authoritative sim; UE actors and Mass are views (§5) | ADR-0002, ADR-0005. `simcore` is engine-free; Unreal reads snapshots and events, sends Commands. Stronger than the supplement asks: deterministic, with a state hash checked on Linux and Windows in CI (ADR-0003). |
| Single authoritative clock (§5 invariants) | Fixed sim tick; no wall-clock time (ADR-0003). |
| Stable identifiers (§5) | `simcore::EntityId` (index + generation, `types.h`); squads and soldiers live in stable index order. |
| Camera never decides whether a unit exists (§1, §5) | True by construction: everything on the map is fully simulated every tick, wherever the camera is. |
| Fictional factions ADC, EDP, PSA, SCU, DSA, IOF (§8) | Same six (`docs/design/factions.md`, `data/factions.json`, ADR-0008). |
| No real names, flags or logos (§8) | ADR-0008 and the banned-word check. |
| Tactical look: photoreal UAV-style, muted, true scale, readability first (§6) | `docs/art/visual-target.md`, `docs/art/look-bible.md`. Current priority is the visual pass: #221 done, #222 in progress, then #223 and #43. |
| Reference frame: ruined street at 45°, ~100 m, 1440p (§3, §10.1) | Look bible: 45–50° pitch at 120–150 m, 1440p at 60 fps. ADR-0010 builds "the environment (a ruined street at RTS height) first". |
| Swap-model destruction plus cosmetic Chaos; nav and occupancy follow state (§7) | Research 02 §5: state-swapped models are the default, Chaos is cosmetic only. Navigation and occupancy follow automatically because the gameplay grid is sim data (ADR-0005). Buildings are indestructible in M1 (`buildings.md`). |
| Mass, Niagara, Nanite, HLOD (§4) | Master plan §4/§5 and ADR-0002. Mass is used for presentation only. |
| Stress tests up to 2,000 entities (§11) | M1.5 scale spike: slice at 800 soldiers / 80 vehicles, engine proven to 2,000 / 300. |
| Lighting studies: overcast default, thermal as post-process (§9) | Overcast default is in #221. Thermal and night vision as view modes are in master plan §5. |

## 3. Conflicts

| # | Supplement | Current plan | Assessment |
| --- | --- | --- | --- |
| C1 | One continuous world, orbit to squad, no separate modes (§1–3); first step is a globe zoom proof (§12.1) | ADR-0004: bounded maps; the continent view is a separate scene reached by a camera transition. Master plan §2 lists the continent-scale campaign as a v1 non-goal. | **Main conflict.** Research 02 option D: no shipped RTS does a true continent-to-soldier zoom. It multiplies LOD, data and simulation problems for a solo project. The *player experience* (pick a formation on a globe, fly down, fight, fly back) can be delivered with a scene change hidden by a camera transition. Whether a visible transition is acceptable is a PO taste call (section 6, P1). |
| C2 | Off-screen regions progress at lower fidelity; aggregate↔detailed handover (§5) | One fidelity level: everything on the map is detailed. | No conflict for battles. Needed only once a theatre layer exists. Can be built deterministically in `simcore` as a separate aggregate model (section 4). |
| C3 | Global economy, diplomacy, research, industry, international logistics (§2) | Not in the plan. Logistics is a supply network *within* one battle (master plan §5). | New scope, several times larger than the whole slice. Belongs after the M5 go/no-go. |
| C4 | Development order: globe first, tactical slice third (§12) | Tactical slice first (M1–M5); the campaign layer is M6+. | Recommend keeping the current order (section 6, P2). The tactical game must be fun before the layers above it matter. The supplement's own §12.3 is our M5. |
| C5 | StateTree as a candidate for local unit behaviour (§4) | Unit behaviour is sim logic in `simcore` (`opponent-ai.md`); StateTree is presentation-only (ADR-0002). | Keep ours. Behaviour in Unreal would break determinism and headless testing. StateTree may drive animation and cosmetic behaviour only. |
| C6 | Cesium for Unreal for the globe (§4) | Research 02: a candidate for a campaign view. Google Photorealistic 3D Tiles may not be baked into a shipped game (their terms). | Use it only for the globe layer, only with offline-capable, licence-clean data (e.g. our own DEM and imagery tiles). Decide in a spike when the layer starts. |
| C7 | Six building damage states, 0 Intact to 5 Cleared (§7) | Research 02: intact / damaged / ruined. | Compatible. Adopt states 0–4 as a data enum when building damage lands. "Cleared" comes with engineers. |
| C8 | UI accents (ADC #456987 …) (§8) | `data/factions.json` uses different UI colours (e.g. ADC #3B6EA5). | Data-only change. The design lane can adopt them if the PO prefers. The supplement marks them as proposed. |
| C9 | Detailed test area 2×2 km (§11) | The whole 8×8 km map is simulated; rendering by distance tiers. | No conflict. 2×2 km is a fair *visible-detail* test area for the perf pass. |

## 4. Answers to the supplement's §13 questions

1. **Which ADRs and systems already satisfy it?** See section 2: ADR-0002, 0003, 0005, 0007, 0008 and
   0010, the look bible, `factions.md`, `simcore` (deterministic sim, `EntityId`, commands, hash), and
   research 02's destruction model.
2. **What conflicts?** See section 3. The main items are C1 (continuous globe), C3 (global strategy
   scope) and C4 (order).
3. **Engine, hardware and rendering targets?**
   - Engine: UE 5.8, staying on 5.8.x until UE6 (ADR-0001).
   - Target: 60 fps at tactical zoom, 1440p with upscaling, on the gaming PC (look bible).
   - Dev box: RTX 2080 Ti server. #221 measured ~84 fps (11 ms) at 1080p there.
   - Single-player first (ADR-0003).
4. **Globe and terrain source, coordinates, streaming?**
   - No globe exists.
   - Battle maps come from GIS data through Python/GDAL (ADR-0004). Map 01 is currently a greybox.
   - Coordinates are map-local metres on a ~2 m sim grid. Maps are not georeferenced yet (hedge H2 below).
   - No streaming: maps of 8 km or less stay resident (research 02 §2.4). World Partition comes in at 16 km or more.
5. **Authoritative model, persistence, aggregation?**
   - The model is `simcore`: fixed tick, command-driven, seeded RNG and a state hash.
   - Persistence today = scenario + seed + command log, which replays to the same hash. There is no
     snapshot save file yet (hedge H1).
   - There is no aggregation.
   - Proposed shape for later: a separate deterministic **theatre model** in `simcore` (regions,
     formations as records, routes, stocks). A battle is *spawned* from theatre state and its result is
     *written back*: survivors, casualties, ammo, damage and ownership carry the same IDs. This is the
     supplement's "explicit handover between detail levels". It is testable headless as a round-trip
     test with conservation checks.
6. **Experimental or incompatible features?**
   - Mass is used, but only for presentation.
   - Research 01 marks Mesh Terrain as experimental. ADR-0010 marks MetaHuman crowds in 5.8 as experimental.
   - StateTree must not own unit behaviour (C5).
   - Cesium is a third-party plugin, and its data licensing must be checked (C6).
   - Chaos is cosmetic only.
   - Other maturity claims in the supplement's §4 table have not been re-verified here.
7. **Smallest next milestone and its test?**
   - **For the game now:** unchanged. Finish the visual pass (#222 → #223 → #43) and continue to the slice.
   - **For the supplement's vision, first step:** a `simcore` spike, "theatre ↔ battle handover".
     - Two theatre regions and one formation.
     - Spawn map 01 from it, run the battle headless, write the result back.
     - Test: same IDs, conserved soldiers and stocks, deterministic hash.
     - No Unreal work. It costs a few days and proves the hardest invariant in §5 before any globe art exists.

## 5. Cheap hedges to adopt now (no roadmap change)

| # | Hedge | Lane | Why now |
| --- | --- | --- | --- |
| H1 | World snapshot save/load, with a round-trip test (save, load, same hash, same continuation) | sim | Persistence is a §5 invariant and a save-game need anyway. It costs more the more state there is. |
| H2 | Georeference metadata per map (origin lat/lon, CRS, north) in the map JSON, plus a validator check | design (+ lead for the validator) | Lets a future globe place each battle map. Free now, painful to retrofit. |
| H3 | A data enum for building damage states 0–4, and their effect on garrison and cover, in `buildings.md` | design | Fixes the §7 model before the damage work starts. |
| H4 | Add a 100 m / 45° framing to the standard screenshot set | unreal (with #222) | It is the supplement's reference frame. One extra camera preset. |
| H5 | Write up player-side delegation (an AI commander runs your companies) as a design note | design | §1 "delegate lower-level decisions" can reuse the opponent commander (`opponent-ai.md`) and will be needed at operational scale. |

## 6. Decisions pending for the PO (taste and priority only)

- **P1. Continuous globe vs a camera-transitioned scene change.**
  - Recommended: a scene change hidden by a camera transition, with the same IDs and state on both sides.
  - The PO may insist on a truly seamless zoom. That is a major R&D item, and should be judged only
    after the handover spike shows the state side works.
- **P2. Order.**
  - Recommended: keep the slice first (M5 go/no-go), then operational → theatre → global.
  - Alternative: pull the handover spike (section 4.7) forward now. It is sim-only and does not
    disturb the visual pass.
- **P3. UI accents (C8).** Adopt the supplement's hex values or keep the current ones.

If accepted, P1 and P2 become ADR-0011 ("Layered campaign above bounded battle maps"), which amends ADR-0004.
