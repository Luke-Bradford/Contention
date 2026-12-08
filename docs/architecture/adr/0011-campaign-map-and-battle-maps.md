# ADR-0011: Campaign map plus battle maps (Total War model)

- **Status:** Accepted
- **Date:** 2026-12-08
- **Deciders:** Luke (PO), Claude
- **Amends:** ADR-0004 (the campaign layer is now in scope), master plan §2 non-goals
- **Context docs:** `docs/architecture/proposals/2026-12-08-global-warfare-*.md` (#260)

## Context
The PO's design-bible supplement proposed one continuous world, zooming from a globe to squads. The
reconciliation (#260, conflict C1) recommended against it: no shipped RTS does this, and it multiplies
the LOD, data and simulation risk. The PO agreed: "it would be messy to have the continuous".

## Decision
**Two layers, two scenes**, like the Total War series:

1. **Campaign map.** A theatre map of regions. The player:
   - moves armies between regions;
   - recruits units and builds in regions;
   - holds or takes territory.

   Moving an army into an enemy-held or contested region, or being attacked in your own, starts a battle.
2. **Battle map.** A real-time tactical battle on a large map: 8×8 km first, 16–32 km later
   (ADR-0004 stands). It is bigger than most RTS maps.
   - The zoom goes out further than usual: the whole battlefield as a map table with unit symbols.
   - **No base building and no unit production in battle.** You fight with the forces that entered.
   - Artillery and other **off-map support** are available only if those campaign assets are in the
     region or close enough to it.
3. **Objectives come from the campaign situation.** Examples:
   - eliminate the enemy force;
   - capture posts;
   - defend structures.

   The capture and ticket rules in `docs/design/scenarios.md` are one building block, not the only mode.
4. **One authoritative state across both layers.**
   - A battle is *created from* campaign state: which forces, where they enter, what support they have,
     the map and the objectives.
   - Its result is *written back*: survivors keep their IDs, plus casualties, ammo and fuel, building
     damage, and who holds which posts.
   - Both layers are deterministic `simcore` code (ADR-0002, ADR-0003). The transition between them is
     a scene change, not a continuous zoom.

## Not decided here (design work, then PO taste)
- How attacking into occupied territory and defending it look and behave: deployment zones, entry
  edges, the defender's prepared positions, reinforcement from neighbouring regions, and how a
  battle ends and what that means for the region. Spec in `docs/design/campaign-battles.md` (#270).
- Whether the campaign is turn-based or real-time. Default: **turn-based**, as in Total War.
- What "build" means on the campaign map (economy, recruitment, infrastructure).
- Whether engineers may dig field works in battle from the supply they carried in. Default: yes. This
  is not production, and the master plan keeps engineers.
- How the campaign map looks (3D terrain theatre map, or a stylised map table).

## Consequences
- The master plan's non-goal "continent-scale campaign map" becomes "campaign layer after the M5
  slice". The slice stays first: one battle map, played as a standalone battle.
- Scenario and victory design must be able to take its forces and objectives from a campaign battle. The
  current standalone scenarios become "custom battles".
- The supplement's global economy, diplomacy and research shrink to whatever the campaign layer needs.
  They are defined later, not in v1.
- New hedges, cheap now: world snapshots (#265), map georeference (#266), building damage states (#267).
