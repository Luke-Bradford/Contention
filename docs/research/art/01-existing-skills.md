# 01 — Existing skills, MCP servers and lessons for AI-driven 3D asset creation

Researched 2026-12-10. Web sources only; nothing installed or run. Star counts are from the page at fetch time unless noted.
Credibility key: **High** = vendor/official or large, active community; **Med** = real but small or single-author; **Low** = tiny, unverified, or vendor marketing.

---

## 1. Published skills / prompt packs

### anthropics/skills (official Anthropic)
- URL: https://github.com/anthropics/skills (catalog overview: https://codenote.net/en/posts/anthropic-official-skills-catalog-overview/)
- Credibility: High (official), but **no Blender, 3D or Unreal skill**. Nearest is `canvas-design` (2D PNG/PDF art).
- Useful: the format itself: frontmatter `name`/`description` for triggering, short body, progressive disclosure into `references/` and `scripts/`.
- Not useful: no domain content for us.

### EpicGames/unreal-engine-skills-for-claude-code-plugin (official Epic, in claude-plugins-official marketplace)
- URL: https://github.com/EpicGames/unreal-engine-skills-for-claude-code-plugin ; listing https://claude.com/plugins/unreal-engine-skills-for-claude-code
- Credibility: High. ~2.1k stars, 231 forks, MIT, 54 commits; last-update date not shown on page.
- Contents: one skill, `unreal-mcp` ("instructions and workflows for driving the Unreal Editor via MCP"), plus a SessionStart hook (`unreal-context.sh`, needs bash on Windows) that tells Claude it is in an Unreal project. Covers tool domains: materials/material instances, static/skeletal meshes, LODs, collision, Nanite, sockets, assets, data tables, Sequencer FBX, Niagara, Blueprints, PCG not explicit.
- Requires UE editor running with ModelContextProtocol + AllToolsets plugins (UE 5.8, see §2); `.mcp.json` generated via `ModelContextProtocol.GenerateClientConfig ClaudeCode`.
- Warnings it states: "Localhost is not a trust boundary"; `ProgrammaticToolset.execute_tool_script` runs arbitrary Python with full editor rights; tools can delete version-controlled assets (save/commit first).
- Useful for us: it is an *operating manual for editor tools*, not an art-quality guide. Good model for an import/validate step in UE (LOD, collision, Nanite flags). Nothing on realism.

### roble3/cc-blender-skill (v1.4.0)
- URL: https://github.com/roble3/cc-blender-skill (README: https://cdn.jsdelivr.net/gh/roble3/cc-blender-skill@main/README.md)
- Credibility: Med. Single author (RobLe3), no date on README, stars not checked; author admits the Claude Code path, Blender 4.x and Unreal import are "not live-tested".
- Contents: 30 chain-loaded skills, orchestrator `text-to-blender` routing to modeling/materials/lighting/camera/render/export, plus **reference-locked reconstruction** (`reference-to-3d`, `orthographic-registration`, `multiview-fit-loop`, `reference-analysis-validator` with mask/overlay IoU, SSIM, bbox and centroid metrics that **fail before export**), `reference-look-calibration` (match brightness/saturation/hue to a source image), a real-world dimension table, subject-aware lighting profiles, `quality-refinement-autoloop`, Unreal collision + cage export.
- Requires a Blender MCP backend (official Blender Lab or ahujasid), Python with opencv/numpy/scipy/Pillow.
- Useful: the **most relevant prior art**. Quantitative silhouette-vs-reference gates, a scale table, and the explicit statement "design quality ≠ build correctness" (primitive-built faces read abstract; aesthetic judgement stays human). Dev trick: cheap model runs tests, expensive model patches.
- Not useful: depends on a live MCP session (we run headless bpy); stylised/mascot focus; unproven at scale.

### Snyk roundup: "Top Claude skills for 3D modeling, game dev, shaders" (31 Mar 2026)
- URL: https://snyk.io/articles/top-claude-skills-3d-modeling-game-dev-shader-programming
- Credibility: Med (security vendor survey, says the ecosystem is "still young"; review SKILL.md + scripts before install).
- Items worth noting:
  - `majiayu000/claude-skill-registry` `3d-modeling` (registry 78 stars): topology, UVs, retopo, LODs, export, "battle scars" failure diagnosis. **Now archived** (snapshot 2026-10-08), not installable.
  - `Andrew1326/dominations` `.claude/skills/blender-3d-modeling` (0 stars, Apache-2.0): practical bpy/bmesh cookbook (meshes, modifiers, curves, per-face materials).
  - `phuetz/code-buddy` Blender automation (3 stars, MIT): headless render, batch, Geometry Nodes, 5 workflow templates. Closest to our headless use.
  - `DavinciDreams/Agent-Team-Plugins` 3d-design team (1 star, **no licence** → can't copy): 9 skills + 7 subagents.
  - `clawd-maf/cad-agent` (build123d CAD with a Docker render server so the agent **sees** its model). Idea transferable.
  - `Jeffallan/claude-skills` game-developer (403 stars): engine code, not art.
- Verdict: all small; read for ideas, don't adopt wholesale.

### skills.sh / directory listings
- `terminalskills/skills` blender-3d-modeling and blender-scripting (https://skills.sh/terminalskills/skills/blender-3d-modeling): repo 234 stars, **2 installs**, body mostly a stub; nothing on realism, scale or verification. Low.
- `smithery/ai/blender-3d`, `blender-toolkit` (skills.sh): depend on the BlenderMCP addon. Low/unassessed.
- `nousresearch/hermes-plugin-blender` (skills.sh): not assessed.

### Other UE-side packs
- Natfii/UnrealClaude (github.com/Natfii/UnrealClaude, seen via mirror): runs Claude Code CLI inside the UE 5.7 editor. Superseded by Epic's own Unreal Assistant panel in 5.8.
- Many paid Fab plugins (CodeFizz Editor Agent "615 commands", Mason MCP "533 operations", VibeUE, Editor Agent Bridge, ClaudeUnreal). Paid/closed; out of scope (no spend).

---

## 2. MCP servers

### Blender — official Blender Lab MCP
- URL: https://projects.blender.org/lab/blender_mcp , docs blender.org/lab/mcp-server (403 to automated fetch; details from secondary sources, e.g. https://www.strayspark.studio/blog/official-blender-mcp-server-comparison-2026 — written by a competing vendor).
- Credibility: High (Blender developers). v1.0.0 Apr 2026, v1.0.3 Sep 2026; Blender **5.1+**; GPL-3.0. Behind the Claude "Blender" connector.
- Tools (~26): code execution, .blend/scene summaries, screenshots, viewport renders, two bundled **Python API search** tools; six have background-process variants for auditing .blend files. Loopback bridge port 9876.
- Weakness: runs model code unguarded (vendor suggests a VM); no generation; verification = summaries + screenshots only. Blender Foundation says no generative AI in Blender itself.
- Useful: API-search tool idea (look up bpy API for the installed version rather than guessing); background audit of .blend files.

### Blender — ahujasid/blender-mcp → renamed `mcp-for-blender`
- URL: https://github.com/ahujasid/blender-mcp ; issues https://github.com/ahujasid/blender-mcp/issues
- Credibility: High popularity (38.2k stars, 3.5k forks), single maintainer (Siddharth Ahuja); licence moved MIT → GPL-3.0 at v2.4.0; renamed 16 Sep 2026.
- Tools: the README lists 12 (`execute_blender_code`, `look`, `get_scene_info`, `generate_3d`, `generate_gaussian_world`, `generate_image`, `generate_video`, `search_assets`, `import_asset`, …); a Sept 2026 comparison counts 36 incl. Poly Haven, Sketchfab, Poly Pizza, Hyper3D Rodin, Hunyuan3D, Tripo. Counts differ by version.
- Known problems (issues/README): socket with no auth or encryption; safe mode off by default and **bypassable** (#447, arbitrary program via image_editor pref); 4 CVEs in 2026 incl. path traversal (per comparison blog); default anonymous telemetry; Poly Haven downloads freeze the UI; complex requests time out → split into steps; connection half-close bug (#391); Windows screenshot failure (#372); tool-schema context cost grew 27% (#347); Defender flags installer (#401).
- Useful: the `look`/viewport-screenshot step; asset-library import (Poly Haven CC0 is compatible with our "free only" rule). Not useful for headless batch work; security posture poor.

### Blender — blenderlens-mcp
- URL: https://github.com/pzalutski-pixel/blenderlens-mcp (README via raw.githubusercontent)
- Credibility: Low/Med (unknown author, Apache-2.0, no date).
- Useful: the best **checker design** found. `check_asset` (as-exported, read-only): broken geometry, unapplied scale, misplaced origin, UV/texture problems, interpenetrating parts, tri budget; project rules `size` (metres range), `origin_at_base`, `budget`, `apart`, `single_root`. `unwrap_uv` reports islands, overlaps, **texel density**. glTF export warns on normal maps without tangents. `measure_objects` (distance, contact, overlap, raycast). `render_preview` without mutating the scene. We can replicate these as a headless bpy validator script.

### Unreal — Epic's built-in Unreal MCP (UE 5.8, experimental)
- URL: https://dev.epicgames.com/documentation/unreal-engine/unreal-mcp-in-unreal-editor
- Credibility: High (official). UE 5.8 released 17 Jun 2026.
- In-editor MCP server, Streamable HTTP/SSE at `http://127.0.0.1:8000/mcp`; plugins Unreal MCP + All Toolsets. Toolsets: actors, Blueprints/UMG, materials, MetaSounds, PCG, Niagara, Sequencer, Slate inspection, profiling, automation tests, Scene Capture, Console, Perf. With tool search on, client sees 4 meta-tools (`list_toolsets`, `describe_toolsets`, `describe_tools`, `call_tool`). Custom toolsets in Python/C++.
- **Agent skills supported natively**: Markdown `SKILL.md` files in plugin, project or engine skill folders; plus "server instructions" sent on connect (per-user in Editor Prefs or per-project in `DefaultGame.ini`).
- Unreal Assistant panel runs Claude Code/Codex/Cursor/OpenCode/ACP agents inside the editor.
- Security: local-only + Origin allow-list, no auth; calls serialised on the game thread.
- Useful for us: Scene Capture + console toolsets give an in-engine screenshot path; a project-level SKILL.md here could carry our import rules. Note: CLAUDE.md wants engine runs quiet/off-screen; a live editor MCP conflicts with headless lanes, so treat as optional.

### Unreal — community servers
- chongdashu/unreal-mcp (~2k stars, Apr 2026 snapshot; C++ plugin + Python server): actors, Blueprints, viewport. Largely superseded by Epic's.
- runreal/unreal-mcp (Node, Python Remote Execution, UE 5.4+), ChiR24/Unreal_mcp (TS, MIT, 13 tools in Docker image), aadeshrao123/Unreal-MCP (`unrealmcp`), `uemcp`, `unreal-engine-mcp` (Remote Control API + Python, no C++), IvanMurzak/Unreal-MCP (cloud backend; avoid). Credibility Med/Low; no realism guidance in any.

---

## 3. Lessons reported from AI-driven 3D creation

| Source | Credibility | Lessons |
|---|---|---|
| MindStudio, "Claude + Blender MCP real-world performance" (6 May 2026) https://www.mindstudio.ai/blog/claude-blender-mcp-real-world-performance | Med (blog) | Works: blockout, props, lighting rigs, cameras, basic PBR values, duplication/layout, utility scripts. Hit-or-miss: modifier stacks, multi-object alignment, procedural texture nodes, render settings. Fails: organic forms (faces, **realistic trees**), edge flow, complex node trees (Geometry Nodes brittle across versions), rigging, precise placement, judging proportion. Tips: give explicit dimensions, small steps, hard-surface/architecture is the sweet spot. |
| "AI Blender design journey" (mug → campus) https://pavankumart18.github.io/ai-blender-design-journey | Low/Med (personal write-up) | "First tool call should be diagnostic, not generative." Parametric rebuilds beat patching ("when corrections compound, rebuild"). Modifiers/arrays turn edits into one parameter. 8-angle viewport sweep found 10 issues; human still caught a double wall and undersized door. Loop speed > first-try accuracy; 1–3 correction cycles typical. |
| b2renger/blender-mcp_experiments tutorial (15 Feb 2026) https://github.com/b2renger/blender-mcp_experiments | Low (0 stars) | Explicit dimensions/positions; chained small steps; use Blender's own terms ("Principled BSDF"); first call often times out; save before arbitrary code. |
| 3DAI Studio guide on Blender MCP https://www.3daistudio.com/3d-generator-ai-comparison-alternatives-guide/blender-mcp | Low (vendor) | Good at stairs, railings, modular walls, right-angle furniture; booleans leave n-gons/poles → blockout only; errors come from acting without visual confirmation. |
| Game Developer, "How devs can spot AI-generated 3D models" (Nov 2024) https://gamedeveloper.com/art/how-devs-can-spot-ai-generated-3d-models | Med (trade press, quotes veteran artist Liz Edwards) | Tells: baked-in lighting in textures, projected/sliding textures, huge poly counts, no edge flow. Static background props are the realistic target. |
| LL3M (Lu et al., arXiv 2508.08228, Aug 2025) https://arxiv.org/abs/2508.08228 | Med/High (academic) | Multi-agent Blender code generation: plan → retrieve → write → debug → refine, shared code context of past attempts, visual + code self-critique, **BlenderRAG** (API docs retrieval) for correct calls. No ablation on the abstract page. |
| BlenderAlchemy (Huang, Yang, Guibas; arXiv 2404.17672, 2024) https://arxiv.org/abs/2404.17672 | High (Stanford) | VLM proposes edits, evaluator VLM judges renders vs intent; "imagined" reference images from an image model ground abstract text. Applied to procedural materials and product lighting. Directly supports our Codex-image → render-compare loop. |
| VLMaterial (ICLR 2025) https://arxiv.org/html/2501.18623v2 | High (academic) | VLM writes Blender procedural material code from a single photo; render-and-compare used for validation. Supports "material from reference photo" step. |
| HN thread (item 50725076), Hackaday (May 2025), Creative Bloq | Low | Little substance retrieved; common sentiment "rapid prototyping, not an artist replacement"; character heads come out "head-shaped and structurally unusable". |

No Polycount/BlenderArtists/Reddit threads with concrete realism lessons surfaced in search; the "flat material / procedural look" problem is asserted widely but not documented with fixes anywhere I found. That gap is what our skill must fill from art practice (bevels, wear, roughness variation, decals), not from AI-tool write-ups.

---

## Ideas worth adopting for our skill

1. **Diagnostic first call.** Every session starts by reading the scene/file (objects, dimensions, materials, modifiers, tri counts) before generating anything.
2. **Real-world dimension table in `references/`.** Metre sizes for our asset classes (door 2.0–2.1 m, storey ~3 m, kerb 0.15 m, infantry 1.75–1.85 m, car/truck/tank envelopes); assets must land in range or fail.
3. **Headless `check_asset` script** modelled on blenderlens: applied scale = 1, origin at base, non-manifold/loose geometry, interpenetrating parts, tri budget per LOD, UV overlaps, texel density target, single root, tangents present on export. Exit non-zero on failure.
4. **Reference before mesh.** Require a reference image set (photo under free licence or Codex concept) saved beside the asset before modelling; the BlenderAlchemy "imagined reference" pattern.
5. **Render-compare gate.** Fixed-camera Cycles CPU render beside the reference; for silhouette use mask IoU/bbox (cc-blender-skill's validator idea) with a pass threshold; for look, brightness/saturation/hue histogram match.
6. **Multi-angle contact sheet.** Fixed 6–8 view turntable plus a game-camera RTS angle, assembled into one image for critique; this caught most defects in reported runs.
7. **Separate critic pass.** A second agent (or fresh context) critiques the contact sheet against the reference with a checklist, never the author grading its own work.
8. **Rebuild, don't patch.** Generators are parametric scripts; when two fixes in a row create new problems, change parameters and regenerate rather than editing mesh.
9. **Parametric/modular by default.** Arrays, kits and modifiers so variants and destruction states (intact/damaged/ruin) come from parameters, matching our "everything destructible" work.
10. **Explicit anti-"procedural look" checklist.** Bevels on every hard edge (catch highlights), roughness variation maps, edge wear/dirt via AO/curvature masks, decals/grime, no pure-flat colours, no perfectly repeated instances (random rotation/scale/material seed).
11. **No baked lighting in albedo.** Albedo in a sane value range (e.g. 30–240 sRGB), lighting comes from the engine; check automatically.
12. **API lookup over memory.** Pin Blender version in the skill and tell the agent to check bpy API for that version (Blender Lab bundles API search for this reason; Geometry Nodes/API breaks across versions).
13. **Hard-surface and architecture first; organics by other means.** Trees, foliage, humans: use CC0 scanned/library assets or dedicated generators, not primitive modelling (consistent failure point).
14. **Small steps, explicit numbers.** Prompts and sub-steps state dimensions and positions in metres; one object per step.
15. **Free-licence asset sources only.** Poly Haven / ambientCG (CC0) imports allowed; log licence per asset in a manifest (public repo rule).
16. **UE import gate.** After FBX/glTF export, check in UE (headless commandlet or quiet launcher) for collision, LODs/Nanite, material slots, scale (1 uu = 1 cm), then one in-engine shot; Epic's skill lists the domains to cover.
17. **Treat MCP as optional.** Our lanes are headless `-p`; prefer `blender --background --python` scripts. If live MCP is ever used: loopback only, save/commit first, no ahujasid socket exposed (no auth, bypassable safe mode).
18. **Human/PO is final judge of look.** Skill output ends in a look-page entry beside the reference; build-correctness checks never count as "done" for visual work (ADR-0012).
19. **Cheap tester / strong fixer split** (cc-blender-skill): cheaper model runs checks and renders, stronger model edits generators.
20. **Keep SKILL.md short, push detail to `references/`** (dimension tables, material recipes, checklists) per Anthropic skill format; UE 5.8 also reads `SKILL.md` from project skill folders, so the same file can serve the in-editor assistant.
