# 04 - Visual quality bar and review process for an AI art loop

Research date 2026-12-10. Scope: how studios define and enforce a visual bar; structured critique; objective
metrics an AI can compute; what the LLM-for-Blender literature says about critic loops; why scanned
materials look real; how a believable European village is dressed. Ends with process rules for our loop.

Confidence notes: items marked (practitioner) are forum/tutorial advice, not studies. Numbers are quoted
from the cited page; where sources disagree it is stated.

---

## 1. How studios define the bar

- **Art bible = single source of truth**, written after mood boarding and before production; the art
  director reviews all assets against it and judgements should rest on stated reasons, not taste.
  https://www.gamedeveloper.com/design/who-needs-an-art-bible-game-art-direction-from-indie-to-aaa ;
  https://www.ixiegaming.com/?p=35038 (bible used by QA/producers to catch inconsistencies before engine)
- **Vertical slice sets the bar**: a small self-contained section polished to near-final quality
  (3-5 weeks in one account), often isolated from gameplay. Everything after is judged against it.
  https://lunarnorthstar.itch.io/exclusion-zone-reclamation-demo/devlog/650582/prototype-to-vertical-slice-visual-progress ;
  https://unity.com/en/blog/how-playside-studios-built-kill-knight-visual-identity
- **Uncodified bars fail**: teams struggle when leads never write down what "acceptable quality" means.
  https://geekvibesnation.com/why-game-art-doesnt-fail-on-talent-it-fails-on-scale-consistency-and-control/
- **Gated phases with fix lists** (Frozenbyte level art): research/reference -> base art (blockout +
  preliminary light; AD "base art check" -> written fix list) -> detailing (AD "detailing check" -> fix
  list) -> polish to content lock. Before/after screenshots **from the same camera positions** document
  every fix round. https://wiki.frozenbyte.com/index.php/Level_Art:_The_Level_Art_Phases
- **Paintovers** settle direction: mock the slice, then paint over renders to show what is missing.
  https://abeloroz.artstation.com/projects/Ovlweg
- **Reference boards (PureRef)**: 10-20 images organised by shape / material / detail; pick exact colours
  from refs; make the board semi-transparent to model "behind" the reference.
  https://80.lv/articles/learn-how-to-work-with-references-in-pureref-effectively ;
  https://www.coohom.com/article/optimizing-your-3d-modeling-workflow-with-reference-boards ;
  https://creativebloq.com/how-to/pureref
- **Polish is a trap if isolated**: high-fidelity art looks like progress in slices and milestone demos
  but may not survive gameplay camera/scale. https://www.juegostudio.com/blog/game-art-clarity-vs-visual-fidelity

## 2. Structured critique techniques (practitioner)

- **Squint test**: blur away detail; only big pools of light/shadow remain. If it falls apart squinted,
  the value structure is wrong. https://onlineartlessons.com/tutorial/how-to-judge-tonal-values-in-your-paintings/
- **Greyscale/value check**: desaturate, set black/white points; values that do not read in grey are
  fixed and rechecked. https://tips.clip-studio.com/de-de/articles/2893?org=1
- **Flip / negative**: mirror the image (or invert) to break familiarity with your own work.
  https://painterskeys.com/?p=18384
- **Silhouette**: fill shapes black; a form must read from outline alone.
  https://pressbooks.cuny.edu/illustration/chapter/working-in-black-and-white-for-drama/
- **Same-camera A/B**: before/after (and reference vs render) from identical camera positions
  (Frozenbyte, above). Our extension: put the reference photo and the render side by side at equal size
  and equal exposure, and also as a 50% blend / flicker pair.
- **Scale figure in shot**: a 1.8 m human and a 1 m checker/ruler in every asset check image makes
  proportions (door 2.0-2.2 m, storey ~3 m, kerb ~0.15 m, window sill ~0.9 m) checkable. (Standard
  practice; the LL3M critic sizes cameras to the bounding box, which hides scale errors - see 4.)

## 3. Objective, computable checks (what an AI can measure)

- **Albedo range (non-metals)**: sources disagree slightly - ~50-243 sRGB (Unity validator charts) or
  60-240 sRGB (Shinsoj chart; carbon ~0.04 linear, fresh snow ~0.8). Metals 186-255 sRGB. Check in
  linear space. https://docs.unity3d.com/Manual/MaterialValidator.html ;
  https://shinsoj.artstation.com/blog/Q9j6/pbr-color-space-conversion-and-albedo-chart ;
  https://helpx.adobe.com/substance-3d-sampler/filters/tools/pbr-validate.html
- **Texel density**: no industry standard; consistency matters most. Common anchors: 512 px/m
  (3rd-person, forum claim), 1024 px/m (1st-person hero). For an RTS camera, set one project value
  and check every asset against it.
  https://forums.unrealengine.com/t/texel-density-standards-for-aaa-first-person-shooter-games/1646118 ;
  https://rebusfarm.net/blog/texel-density-basics-every-artist-should-know ;
  https://help.maxon.net/c4d/en-us/Content/html/Texel_Density.html
- **Physical lighting/exposure**: UE lights in lux/EV100; auto-exposure EV100 = log2(N^2/t * 100/ISO);
  HDR (Eye Adaptation) visualiser shows scene EV100 histogram; narrow histogram min/max for stability.
  Using physical units makes render-vs-photo comparison meaningful.
  https://dev.epicgames.com/documentation/en-us/unreal-engine/using-physical-lighting-units-in-unreal-engine ;
  https://dev.epicgames.com/documentation/en-us/unreal-engine/auto-exposure-in-unreal-engine
- **Histogram / luminance matching to reference photos**: compare luminance histograms, mean/percentile
  luminance, saturation distribution and local contrast of render vs a reference photo of the same
  subject and light. Useful to catch "too clean, too saturated, too flat" - not proof of realism.
- **Image-similarity metrics and their limits**:
  - FID: distributional realism, needs many images, loosely correlated with humans, misses irregular
    textures; DINOv2 features suggested instead of Inception.
    https://proceedings.neurips.cc/paper_files/paper/2023/file/0bc795afae289ed465a65a3b4b1f4eb7-Paper-Conference.pdf ;
    https://ar5iv.labs.arxiv.org/html/2306.04675
  - CLIPScore: semantic alignment, insensitive to visual fidelity - a primitive house still scores "house".
    https://huggingface.co/blog/PrunaAI/objective-metrics-for-image-generation-assessment
  - LPIPS: needs a paired reference image (same view); good for "does render match this photo" but not
    a realism score. https://arxiv.org/pdf/2503.21721v2
  - Conclusion: no metric strongly tracks human realism (17 metrics tested in the NeurIPS 2023 study).
    Use metrics as **tripwires** (fail fast), never as the pass verdict.

## 4. LLM/VLM-driven Blender research: what worked, what failed

- **3D-GPT** (2023): dispatch / conceptualisation / modelling agents writing Blender Python over
  procedural generators (Infinigen). Works because it drives a strong procedural library rather than
  modelling from primitives. https://arxiv.org/abs/2310.12945
- **SceneCraft** (ICML 2024): scene graph -> numeric layout constraints -> Blender script -> render ->
  GPT-4V checks image vs text -> revise; learns a reusable "spatial skill" library. Gains measured by
  CLIP score (+45% vs BlenderGPT) - i.e., semantic layout, not photorealism.
  https://arxiv.org/abs/2403.01248 ; https://proceedings.mlr.press/v235/hu24g.html
- **BlenderAlchemy** (ECCV 2024): GPT-4V edit generator proposes b program variants; renders compared
  **pairwise** by a VLM evaluator in a tournament; best-so-far is kept (reversion) so a bad batch cannot
  derail; alternating small "tweak" and structural "leap" edits; DALL-E "imagined" reference image grounds
  abstract intent. Best budget depth 4 x breadth 8 (~$3/material). Out-of-box VLMs "have a poor
  understanding of the visual consequences of Blender program edits"; single-pass edits rarely succeed.
  https://arxiv.org/abs/2404.17672
- **LL3M** (2025): planner / retrieval (BlenderRAG docs) / coding (Claude) / critic / verifier. Critic
  renders 5 views sized to the bounding box, VLM lists problems + fixes; a **separate verifier** re-renders
  and checks each fix was actually applied. Failure modes: partial fixes, regenerating from scratch,
  deleting error lines and **falling back to primitives** without retrieval, VLM missing spatial
  artifacts (disconnected handles); remaining issues "usually need user correction".
  https://arxiv.org/html/2508.08228v1 ; https://github.com/threedle/ll3m
- **GPT-4V as 3D evaluator** (CVPR 2024): pairwise comparisons -> Elo; RGB + normal renders, multiple
  views; one criterion per query aligned better than joint criteria; ensembling prompts cuts variance.
  Kendall tau 0.710 vs humans (best baseline 0.671). Experts used as ground truth because lay users
  agreed poorly (kappa ~0.3). Limits: hallucination, **position bias**, gameable.
  https://arxiv.org/html/2401.04092v2
- **Gen3DEval** (CVPR 2025): general VLMs (GPT-4o) align "significantly worse" with human 3D quality
  judgement than a fine-tuned evaluator. https://arxiv.org/html/2504.08125v1
- **3D-DefectBench** (2026): judge fine-grained defects as a binary checklist across geometry/texture/
  prompt adherence rather than a holistic score. https://arxiv.org/pdf/2607.10826
- **VLMs are blind** (ACCV 2024): best VLMs ~74% on trivially easy geometric tasks (overlaps,
  intersections, counting); weak at precise spatial detail. https://arxiv.org/abs/2407.06581
- **Self-preference bias**: LLM judges rate their own outputs higher, especially where they are weak as
  generators; long reasoning before verdict and multi-dimensional rubrics reduce it.
  https://arxiv.org/html/2410.21819v1 ; https://arxiv.org/html/2504.03846v3
- **Takeaways for us**: (a) absolute "is this good?" questions to the author model are the failure
  mode we see; (b) pairwise vs a real reference, one criterion per question, by a different model/
  session, with a checklist, is what the literature supports; (c) build from a strong procedural/asset
  library (3D-GPT, LL3M with retrieval) - from-primitives modelling regresses to primitives.

## 5. Why scanned materials look real; lighting reference

- Scanners capture albedo, roughness, displacement, AO, normal etc. **from the same physical sample**, so
  their imperfections are coherent across maps - the main reason scans read as real.
  https://80.lv/articles/billy-lundevall-creating-content-for-megascans/
- **Delighting**: baked light/shadow in textures looks wrong under engine light; must be removed.
  https://www.unrealengine.com/blog/imperfection-for-perfection
- **Calibration**: Poly Haven shoots cross-polarised (or overcast/shade), processes linear (RawTherapee/
  Darktable, not Lightroom), and calibrates with a colour chart to "about 95%" accuracy; their textures
  are photo-sourced only and "diffuse" = albedo.
  https://blog.polyhaven.com/?p=977 ;
  https://docs.polyhaven.com/en/technical-standards/texture-color-calibration ;
  https://docs.polyhaven.com/en/technical-standards/textures
- **Caveats**: piling procedural weathering on a scan undoes it (the scan already has weathering); same
  scans across many games look samey. https://80.lv/articles/josh-lynch-a-personal-take-on-scanned-materials
- **Overcast HDRIs** (Poly Haven, CC0): e.g. schadowplatz (urban, overcast, low contrast, ~6 EV),
  soliltude, overcast_soil. Check EV/histogram before use; one forum thread reports overcast_soil reads too
  bright after conversion. https://polyhaven.com/a/schadowplatz ; https://polyhaven.com/a/soliltude ;
  https://polyhaven.com/a/overcast_soil ; https://gamedev.net/forums/topic/717589-problem-with-polyhavens-hdris
- Implication: for our CC0 pipeline (ambientCG/Poly Haven), the **material** realism is bought, not made;
  AI effort should go to geometry proportion, UV/texel density, placement, wear logic and lighting.

## 6. Dressing a believable European village

- **Entropy logic**: dirt/rust/damage are results of events: liquids pool in low spots, dust on flat
  tops, wind-worn exposed edges, rain streaks under sills and copings.
  https://80.lv/articles/3d-environment-artist-on-what-makes-environments-believable/
- **Functional connectivity**: answer "how does this work?" - how goods arrive, where power and cables
  run, doors, drainpipes, meters. (same source)
- **Shared narrative, usage-based placement**: props placed where used, not on a grid; every detail
  justifies its existence; too much clutter muddies the story.
  https://www.creativebloq.com/how-to/10-key-techniques-for-creating-environment-art-that-drives-visual-storytelling ;
  https://www.cubebrush.co/blog/storytelling-in-environment-art-level-design
- **Large shapes first, then small clutter**; layered materials with masks for dirt/moss/wear keep
  variation consistent. https://forums.unrealengine.com/t/ask-epic-art-production-january-25-2024-10-am-et/1626687/35 ;
  https://80.lv/articles/combining-workflows-to-create-weathered-rusty-building
- **Real-world European clutter** (cities even legislate against it, i.e. it is what the real thing
  looks like): overhead telecom lines across streets and between buildings, chaotic shop signage, cars
  parked wherever they fit, overgrown verges. https://www.themayor.eu/en/a/view/riga-declares-war-on-unsightly-wires-7173 ;
  https://notesfrompoland.com/2022/08/01/concrete-pastels-and-billboards-the-battle-for-beauty-in-polands-cities/
- Checklist derived (ours): kerbs + gutters + drains; poles + wires + streetlights; signs (street,
  traffic, shop); parked/abandoned cars; fences/walls/gates per plot; gardens, hedges, weeds in joints and
  at wall bases; moss on north/damp faces; roof variety (colour, age, patched tiles, chimneys, satellite
  dishes); window variety (curtains, shutters open/closed, flower boxes); bins, benches, bus stop, war
  memorial/church as landmark; no two adjacent facades identical.

---

## Process rules for our AI art loop

Gates are numbered; nothing advances without the listed evidence. "Author" = the agent that built the
asset; "Judge" = a fresh session (preferably a different model) that never saw the author's reasoning.

1. **Reference first (gate 0).** Before any modelling, the author files a reference sheet: 3-6 real
   photos (CC0/own/Wikimedia with licence) of the exact subject type + region, plus measured dimensions
   (height, footprint, door/window/storey sizes) with sources. No reference sheet, no work.
2. **Target image per asset family.** Each family has one accepted "bar" image (photo + our best
   accepted render). New work is judged against that bar, never in isolation.
3. **The PO accepts bars; the AI enforces them.** Only the PO can raise or set a bar (ADR-0012); agents
   compare against it. An agent may never declare a new bar.
4. **Fixed check-shot rig.** Every asset renders from the same named cameras: RTS gameplay distance,
   mid, close, 3/4 overhead, plus silhouette (black on white) and greyscale variants. Same HDRI, same
   exposure (physical EV), same resolution.
5. **Scale figure always in shot.** A 1.8 m human and a 1 m checker staff stand beside the asset in every
   check image. Judge measures door/storey/window against them.
6. **Side-by-side sheet is the unit of review.** The reviewed PNG is a contact sheet: reference photo |
   render, same framing and size, plus greyscale and squint (Gaussian-blurred) versions of both. A render
   without its reference beside it is not reviewable.
7. **Automated tripwires run before any AI judge** (fail = back to author, no judge call): albedo within
   50-243 sRGB non-metal / 186-255 metal; texel density within +/-25% of project value; no faces without
   UVs; triangle budget; no missing textures; luminance histogram of render vs reference within set
   tolerance (mean and 5th/95th percentile); saturation not above reference by > set margin; dimensions
   vs reference sheet within 5%.
8. **Judge is not the author.** A fresh session (different model where possible) reviews; it gets the
   sheet and the rubric, not the author's notes or claims. Self-approval is never a pass.
9. **Pairwise, not absolute.** The judge answers "which is closer to the reference, A or B, and why?"
   (new vs previous accepted, new vs reference). Swap A/B order and ask again; disagreement = fail
   (position bias).
10. **One criterion per question, checklist form.** Separate questions for proportion/scale, silhouette,
    material read, wear logic, value structure, detail density at gameplay distance. Each is a yes/no
    with a named defect, not a 1-10 score.
11. **Mandatory defect list.** The judge must list at least 5 concrete differences from the reference
    (with location in the image) before any verdict. "Looks good" with no defect list is invalid.
12. **The "4-year-old" test is explicit.** Judge question: "If a professional environment artist saw this
    beside the photo, would they call it primitive? Name the three biggest tells." Any tell from a fixed
    list (box primitives, flat single colour, no bevels/trim, no wear, repeating identical units, floating
    objects, wrong proportions) fails the gate.
13. **Verifier checks fixes applied.** After a fix round, a verifier re-renders and confirms each listed
    defect is addressed (LL3M pattern); partial fixes go back, not forward.
14. **Keep best-so-far; never regress.** Every iteration is compared pairwise with the last accepted
    version; if not better, revert (BlenderAlchemy reversion). Iteration budget: ~4 rounds x a few variants,
    then escalate rather than loop.
15. **Build from libraries, not primitives.** Use CC0 scanned materials (ambientCG/Poly Haven, calibrated
    albedo) unmodified as the base; add wear via masks driven by geometry (cavity, up-facing, height),
    not by painting new colours. Modelling from cubes without a kit/procedural library is a red flag.
16. **Metrics are tripwires, not verdicts.** CLIP/FID/LPIPS may reject; they may never approve. CLIPScore
    is semantic only; LPIPS only for paired same-view comparisons.
17. **Lighting is physical and shared.** All check renders use the same overcast and sunny reference
    HDRIs with recorded EV; in-engine checks use physical units and fixed exposure so photo vs render
    comparisons are fair.
18. **Gameplay-distance check is decisive.** The RTS camera shot is judged first; close-ups cannot
    rescue an asset that reads poorly at play distance (and close-ups must not look primitive either).
19. **Scene dressing checklist.** Village scenes are reviewed against the section 6 checklist (wires,
    kerbs, signs, cars, vegetation encroachment, grime logic, no identical neighbours); each item present
    or consciously omitted with reason.
20. **Same-camera before/after in every PR.** PR body includes before/after from identical named cameras
    and the reference sheet; the review comment cites them.
21. **PO look-check closes the loop.** An asset family is "done" only when the PO accepts the side-by-side
    sheet (ADR-0012). AI pass = "ready for PO", never "done".
22. **Calibrate the judge.** Keep a small set of PO-rejected and PO-accepted sheets; before trusting a
    judge prompt/model, run it on that set - it must reject every PO-rejected one. Re-run whenever the
    rubric or model changes.
23. **Log every verdict.** Store sheet, tripwire numbers, judge answers and PO verdict per iteration, so
    disagreements between AI and PO become new rubric items (like review-lessons for code).
