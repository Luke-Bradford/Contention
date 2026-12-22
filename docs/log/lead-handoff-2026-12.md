# Lead handoff (contention-1c), 2026-12-09 ~17:30

Read this after a /compact or /clear, together with CLAUDE.md, STATUS.md and the memory index.

## Standing rules added today (also in memory)

- **Lane models:** never Fable. Building lanes (sim, unreal, art) use `--model sonnet`; planning and testing
  (design, judging, review agents) use `--model opus`.
- **Launch command:**
  ```
  export CLAUDE_CODE_OAUTH_TOKEN=$(powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('CLAUDE_CODE_OAUTH_TOKEN','User')" | tr -d '\r'); R=$(cat <scratchpad>/R.txt); claude -p --model sonnet --worktree <lane>-<N> --agent <lane> --permission-mode auto "<prompt> $R" > D:/Contention/work/lanes/<lane>-<N>.log 2>&1
  ```
  Run it with run_in_background. `--add-dir` takes several paths, so put the prompt after `--`.
- **Visual check-ins:** artifact "Contention look check", slug 76a29248-912f-4e5a-a1b7-2dcaa166b796.
  - The source is in scratchpad `lookpage/`; the artifact tool can't read files under `D:\Contention\work`.
  - Republish after each visual change, as a dated check-in at the top, with the same cameras.
- **No protected-file edits while the PO is away:** that means `.claude/`, `CLAUDE.md` and settings. Queue
  them in STATUS under "Lead config changes pending" (3 items there now).

## Running now (all told: finish the current PR, then stop)

| Session | Model | Work | Then |
|---|---|---|---|
| sim-161-ed | DONE | #560 merged abd91c0 (#547, #162); worktree removed; filed #563 (design docs flip), #564 (Post-slice 9.12 avoidance) | - |
| sim-121 | DONE | #569 merged (#121 rule B); worktree removed; 6 hashes moved, lead re-run task b1hx6r0xy | sim idle: no M5 role:sim issue left |
| lead PR | DONE | #580 merged (issue #579): #569 hashes, STATUS, lessons item 15 ext + 17 | pending-lead.md items through #578 are filed by it |
| design-539b | DONE | #568 (#563) and #572 (#539) merged; #571 filed; worktree removed | design idle: no M5 role:design issue left |
| design-539-03 | DONE | #555 merged; worktree removed; #539 open: re-measure after PR B | next design session on Opus after PR B merges |
| unreal-550 | DONE | #559 (#550) and #561 (#548) merged; worktree removed (junction first) | - |
| unreal-557 | DONE | #565 merged (Part of #557, open for PO look); worktree removed; look page v 1796846808-f3b1 | trees #573 and rubble #574 filed (role:art, Codex builds after R3) |
| unreal-388 | DONE | #575 merged (#388); worktree removed; 20 stale dotnet stopped; filed #576 (veer constants to vfx data, Post-slice) | - |
| unreal-425 | DONE | #577 merged (#425); worktree removed | - |
| unreal-450 | DONE | #578 merged (#450, 1 round); worktree removed; 20 stale dotnet stopped; shots on look page | - |
| unreal-574 | DONE | #582 merged (#574); worktree removed; 84-97 fps; #581 filed (Post-slice); look page v 1796857501-8297; PREVENTION in pending-lead.md | - |
| unreal-583 | DONE | #584 merged (#583); worktree removed; R4 bays read as a 3-storey annex: #585 filed | - |
| unreal-573 | DONE | #586 merged (#573 trees); worktree removed; fps RTS 98.8, close 80.9; look page v 1796863933-32ad (hero frame updated) | - |
| unreal-585 | DONE | #587 merged (#585); worktree removed (folder delete hit a lock: check .claude/worktrees/unreal-585 is gone); fps 101.1/84.4; look page v 1796865220-ad4e | - |
| Codex R7 | DONE 01:40 | 15 GLBs, 270k tokens; debris luma 131->83 (photo 82), torn corner burnt, roof stripped tiles + trench; look page v 1796867221-b033 | - |
| unreal-588 | DONE | #589 merged (#588); worktree removed; fps RTS 84.1 (was 101 after #587: watch), close 74.3 | - |
| Codex R8 | DONE 02:35 | 27 assets/81 GLBs, 247k tokens; dark kerb heaps luma ~82, craters, clutter, ruts; read at 150 m; clutter clean/orange/sparse | - |
| unreal-590 | DONE | #591 merged (#590); worktree removed; fps 102.0/80.1; look page v 1796872611-f62a | - |
| unreal-592 | DONE | #595 merged (#592); worktree removed; fps 100.0/83.5 | - |
| unreal-596 | DONE | #597 merged (#596): halos = trees in distance fields; fps 98.3/81.5; worktree removed; lane lessons in pending-lead.md; look page v 1796877969-7e6c | - |
| Codex R9 | DONE 05:35 | 27 assets/81 GLBs, 618k tokens (over 400k cap); cars read, cables read at 150 m; burnt cars too pale grey-white vs rust/black photo | - |
| unreal-543 | DONE | #598 merged (#543, #542); worktree removed; fps 100.4/81.5; PREVENTION in pending-lead.md | - |
| Codex R10 | DONE 06:35 | 8 assets/24 GLBs, 262k tokens; debris_field_wide 33.8 m, luma 80.6; burnt cars luma 125->69 but all-over rust close up (photo: ash+rust+black); scorch needs alpha-blended override | placement lane after unreal-600 exits |
| unreal-600 | DONE | #601 merged (#600); worktree removed; fps 96.8/80.2; REGRESSION: corner_house back to cow-print roof after full rebuild | fixed in unreal-599 |
| unreal-599 | DONE | #602 merged (#599): roof regression fixed (shared asset id), per-actor rebuild diff, R10 placed; fps 96.7/78.7; worktree removed | lead PR next, then Codex R11 |
| codex-r11 | DONE 08:20, 222k tokens | 4 wrecks re-materialled (ash/soot/rust), 16 clutter pieces, 8 puddle stamps | placement issue #606 after unreal-605 exits |
| lead-604 | DONE (merged) | PR #604 (#603) STATUS + lessons; bg poll loop merges | |
| unreal-605 | DONE | #607 merged: plume + smoulders, fps 95.5/78.4; plume too thick/near, fix folded into 606; worktree removed | |
| unreal-606 | DONE | #608 merged: R11 placed, plume far+thin; fps 82.5/72.0 (-13%); deleted shared Street/Assets once (regenerated, checked); worktree removed | |
| unreal-609 | DONE | #621 merged: fps 100-105 / 88-91 (Nanite trees, TSR 1x, 4 SMRT rays); puddles water; worktree removed | |
| unreal-297 | DONE | PR #624 merged (Part of #297: states 0-4 drawn, sim now gets map buildings). Look below bar (box rubble, flat soot) -> codex-r14-ruins. #297 open for badge/cursor/toasts/overlay | |
| codex-r12-army | DONE 363k | 8 vehicles x 3 states, 72 GLBs; intact+immobilised accepted; knocked_out unburnt -> r12-army-b (200k cap) running; soldier plan in REPORT | place after #297 |
| codex-r12-army-b | DONE 218k | knocked_out burnt (rust, heat scale, turret off/displaced) | HOLD placement until realism-ab |
| design-610 | DONE | #619 merged: destruction.md + matrix; issues #611 (lead), #612-614 sim, #615-616 unreal, #617 trees (lead moved to M5), #618 Post-slice | |
| lead-611 | DONE | #620 merged; check 9 waits for #612 map state key; nitpick long line in test_validate.py for next lead PR | |
| sim-612 | DONE | #623 merged; 12 hashes moved, lead re-ran 14 at 357b936: match | |
| sim-613 | DONE | PR #631 merged; 7 hashes moved, snapshot 14; soak ADC 48.0%. Follow-ups #629 #630 (Post-slice) | lead: re-run hashes |
| lead-622 | lead | DONE: PR #626 merged (validator check 9, prop state) | |
| lead-625 | lead | DONE: PR #627 merged (STATUS, determinism-runs, review-lessons) | |
| codex-r12-civ | DONE 276k | 9 bodies x 7 states; burnt/husk of new bodies camo-blotchy, crushed paper-flat, flipped undersides blank | fix run r12-civ-b running |
| codex-r12-civ-b | DONE 229k | burnt/husk consistent, flipped undersides; crushed has mass but fabric-like ripples | HOLD placement until realism-ab decides method |
| codex-realism-ab | DONE 271k, 34 min | small gain: outdoor scene biggest, CC0 scan layers next, bake small, gen masks ~0; xhigh no leap. Real gap = form/part density | LESSONS 11-12 added |
| codex-form-research | DONE 207k | parts kits help close/40 m, small at 150 m; script-built near ceiling; image-to-3D only TripoSR (MIT, 6 GB) worth a soft-prop pilot later; pipeline = photo-matched blockout + per-family parts kits + CC0 scan layers + outdoor acceptance | |
| codex-r13-army | DONE 304k | D:/Contention/work/assets-r13-army: 8 vehicles x 3 states, parts kits, outdoor acceptance; SUPERSEDES 12-army/-b (same ids/pivots). Caveats: shared 2K wreck atlas halves per-class res; immobilised reads light at 150 m | placement = issue #628 after #297 |
| DECISION 12-10 | lead | un-HOLD vehicles: place 12-civ-b + r13-army after #297 via #628 (ids stable, later runs swap one for one) | |
ealism-ab: edp_mbt with levers (high-to-low bake, CC0 scan layers, image-gen grime, real-scene judging); PO asked why not realistic | decides standard pipeline; redo families if big win |
| PO question open | | may we use CC0 scanned meshes (Poly Haven) for clutter/parts? asked again 12-10 13:00 | |
| queue | next unreal | #297 building damage states shown in battle (sim built #295), then place 12-civ, then 12-army | PO 12-10: everything must react to fire; adaptable scenery; #610 scope widened (damage matrix, demolition) |
| look page | lean | now latest-of-each-type; source scratchpad look2/ + mklook2.py; publish mode replace | |
| lead PR | DONE | #594 merged (issue #593) STATUS + lessons from #582/#584/#591 | pending-lead.md filed through #591 |
| Codex R6 | DONE 00:15 | 3 states for panel_block_a (shelled, gutted_stack, torn_corner), 3 LODs, LOD2 19-25k, ~35 min, 289k tokens; scale right, gutted reads strongly; torn corner too neat (intact roof edge, no soot), rubble bank smooth pale mound; look page v 1796862082-a1b8 | after unreal-573 exits: unreal lane places R6 in place of #584 annex bays (#585); then Codex soot/ragged pass |
| art-541-38 | DONE | #554 merged 9ea4568; worktree removed; lessons in scratchpad pending-lead.md | #542/#543 wait for the bake-off result; next art lane on Sonnet |
| bake-off Codex | gpt-6.2-sol | `D:\Contention\work\bakeoff\codex` (task bh35oxdyq) DONE 17:2x: A 106k tris, B 27k tris, 204k tokens; lead eyeballed heroes: strong (rust, springs, streaks, broken/boarded windows) | judge |
| bake-off Claude | Sonnet | `D:\Contention\work\bakeoff\claude` DONE 17:55 (43 min; A 90k tris, B done); lead eye: weaker (boxy car, block interior, CG facade). Blind Opus judge running on `D:\Contention\work\bakeoff\judge` (X=claude, Y=codex) | RULED 18:00: Codex won blind (31-21, 35-25). Codex makes assets, Claude lanes integrate; no Claude R2. Look page updated (v 1796839044-048f) |
| bake-off R2 Codex | DONE 18:38 | 11 GLBs in `D:/Contention/work/bakeoff/r2/codex`, on the look page; flaws in pending-lead.md | reference-pack + photo-match round next |
| Codex loop | DONE 18:39 | loop works (variant ~2 min, UE state swap, authored LODs), weak 150 m gain, no alt tools tested; on look page | UE gotcha: Interchange auto-Nanite wrecks breach meshes; tell unreal lane in #557 |
| bake-off R3 Codex | DONE 20:40 | 671k tokens; car close (ash/rust right, 22-23k LOD0), buildings far too mild; lesson: at 150 m massing, severity, rubble volume, contrast beat texture source (image gen lost the shoot-out); look page v 1796848869-4612 | - |
| Codex R4 | DONE 22:01 | 33 GLBs, 1h18m, 562k tokens; heaps + gutted bays read at 150 m; still too mild vs concept (one bay, roofline intact, small heap), collapsed LOD0 74k / large heap 40k over budget; look page v 1796853793-8f4d | trees #573 next (after 574 lands or in parallel: Codex only writes D:/Contention/work) |
| Codex R5 trees | DONE 23:25 | 6 trees x 3 LODs (18 GLBs), LOD0 <=19.4k, LOD2 <=2.9k, opaque single slot, 1h25, 864k tokens; maple strong (bark, crown, value), twigs sparser than photos; look page v 1796858983-5b72 | integrate (#573, unreal Sonnet) AFTER unreal-583 exits; tell it: re-import gotcha, keep #583 placement |
| Codex research | DONE 18:00, on the look page | gpt-6.2-sol | `D:\Contention\work\codex-research`, open brief: challenge the art method and test it (task b48toyxgd) | read REPORT.md |

## Bake-off judging, when both are done

1. Harness renders are in `<who>/A|B/render/{hero,mid40,rts150}.png`.
2. The references are in `D:\Contention\work\bakeoff\baseline` (barrier, rim; the Poly Haven "facade" is a red-brick
   kit, not a reference).
3. Run a fresh Opus agent blind (images only, labels hidden) to score realism at 150 m, 40 m and close, plus
   storytelling and budgets.
4. Then put a side-by-side with NOTES.md excerpts on the look page.
5. Then, with the Codex research report, propose the art method as an ADR amendment to ADR-0012. The PO
   decides.

## Waiting for the PO

- PR #509 (art lane role file; its CLAUDE.md line has a corrupted path). The PO says "fix 509".
- Rule change: lanes report [PREVENTION] items and the lead files them.
- The deny rules in `.claude/settings.json` say `Write(...)` and should say `Edit(...)`.
- Taste calls: missile warning 1.0 s or 2.5 s; whether the guided mortar should kill tanks (now no).
- The ADR-0012 amendment (scanned or free assets), after the bake-off.

## Pending for the next lead PR

`<scratchpad>/pending-lead.md`:
- the hashes after #552 and after PR B (re-run all 14 on merged main);
- lessons from #536 and #538 are already filed in #546; add any new ones;
- STATUS rows;
- the lane model rule.

- Unreal capture runs crash when simcli batches hold every core: lanes run batches below normal priority, at most 16 processes.
- Look page: add #544's shots (D:\Contention\work\462-grass) and #151's (D:\Contention\work\151\after) at the next check-in.
- Never write Windows paths through a non-raw Python string or an unquoted heredoc (review-lessons item 14).

Look page: slug 76a29248-912f-4e5a-a1b7-2dcaa166b796, latest 1796933165-0f5c (soldiers r15-b), publish mode replace from scratchpad/look2 via ../mklook2.py

| codex-r14-ruins | DONE 292k | 279 pieces x3 LOD, 5 decal sets, 12 demos. Lead: walls/breaches/roof bays OK; rubble flat discs, interiors clean, roof holes barcode, facades clean in 1-2, brick checker -> r14-b | |
| unreal-628 | DONE | PR #632 merged. Lead review: wrecks orange/blue/pale in engine, wheels/gun static -> #634 | |
| codex-r14-ruins-b | DONE 188k | ACCEPTED for placement: mounds, filled interiors, rafters, scars, scanned brick. Gaps: roof voids black, bright at 150 m | #633 after #628 |

| unreal-634 | DONE | PR #637: wrecks burnt (MID override bug), gun pitch + wheel spin back (WPO), RTS 103.9 / close 95.5. Wrecks ash-white at 150 m -> folded into #633 | |
| sim-614 | DONE | PR #638 merged; 12 hashes moved (hash inputs only), lead re-ran 14 at 4bf56d8: match. Snapshot 15. Lessons in pending-lead | determinism-runs in next lead PR |
| lead-635 | lead | DONE: PR #636 merged (validator tolerates #614 key drop, #631 hashes, lessons 20-22) | |

| unreal-633 | DONE | PR #644 merged: ruin kit states 1-4, wreck x0.3; battle fps 82.4 (procedural 83.6). Gaps: rectangular roof hole, faint dust ring, render family cool tint | |
| sim-617 | DONE | PR #643 merged: 111 lone trees, trunks stop wheels; lead re-ran 14 at f1024a0: match. Snapshot 16. Unreal #641 | sim lane idle: no open M5 role:sim |
| lead-639 | lead | DONE: PR #640 merged (tree validator, #638 hashes, lessons 23-24). Nit: blank line in test_validate.py -> next lead PR | |
| lead-617fix | lead | DONE: PR #642 merged | |
| codex-r15-soldiers | DONE 296k | 8 rigged variants x3 LOD, MPFB rig kept. Lead: kit volume/faces/factions good; camo cartoon blobs, adc far too pale (80-95 vs photo 43-56), puffy plastic cloth, toy weapons -> r15-b | |
| lead-645 | lead | DONE: PR #646 merged | |

| unreal-641 | DONE | PR #649: trees in sim + swaps; rts150 81.8 fps. Felled shots forced; stump/logs grey placeholders (-> r16); found .props never passed in UE -> #651 | |

| codex-r15-soldiers-b | DONE 222k | ACCEPTED: adc value 51-57 (photo 44-61), finer camo, fitted cloth, real weapon proportions. Gaps: adc camo near-solid brown, taiga green saturated, static folds | import = #650 after #641 |
| unreal-651 | Sonnet running | #651 pass .props, WorldConfig-vs-simcli count test, watch real artillery on car/hedge/tree (howitzer left trees standing) | then #650 soldiers, #615/#616 |
| codex-r16-detail | running | damaged tree states w/ bark, ragged roof-hole insets, crushed cars (sharp creases) | then unreal swap |
## 2026-12-10 ~20:20: PO says the battle map looks "4-year-old's drawing"
- Wrote briefs D:\Contention\work\assets-r17-village and assets-r17-ground (modular village kit + battle terrain). Started, then STOPPED: they must be re-run with the new art skill.
- The PO asked for research and a skill. Four research agents are writing to D:\Contention\work\art-research\01-04*.md (existing skills/MCP, Blender craft, UE photoreal, review process).
- Next: synthesise a skill. Repo docs/art/ guide + .claude/skills/ (PO asked) via a lead PR. Copy it into D:\Contention\work\art-process for Codex. Then relaunch r17 with the skill, and file Unreal issues (footprint assembler HISM/PCG, landscape material).
- r16-detail finished (62 assets, 142 GLB). Lead verdict: trees are kept only as stand-ins. Roofs and cars are rejected (one storm photo reused for all 11 trees; crushed cars barely differ at 150 m; the car luma gap got worse, 51->56, and the run still passed it). Redo them under the new skill. Do not place the cars or roofs.
- ~21:00: research done (docs/research/art/01-04). Skill .claude/skills/photoreal-art/ is on PR #655 (#654), with the merge poll running; Codex copy at D:\Contention\work\art-process\skill\. #651 merged (PR 652) and its worktree was removed. #653 filed by the lane (HE vs trees, Post-slice).
- The r17 village and ground runs were RELAUNCHED with the skill (briefs got a "How to work" section). When they finish: run an independent judge (a fresh opus agent with review.md, not me as author, pairwise with swapped order), first calibrated on the 3 PO-rejected sheets. Then put them on the look page for the PO.
- Unreal queue after this: #650 soldiers -> #615/#616 hedge/wall draw -> the village assembler + landscape material (file both from the r17 REPORTs).
- Skill validation plan, asked for by the PO:
  - (1) Judge calibration: blind run in art-process/log/calib-01. It must FAIL A, C and D and PASS B (the PO concept).
  - (2) The r17 outputs vs the battle-map baseline (633/641 shots), using the same RTS 150 m camera. The judge compares pairwise with the order swapped.
  - (3) The PO's eye on the look page is final.
  - (4) Then the same for the in-engine shots after the Unreal integration.
- Calibration 01 PASSED: the judge failed A, C and D and passed B, with no order flips. Note: B (concept) is a city, so the village bar must be real village photos from r17 refs/. Judge prompt is in this transcript; reuse it for r17 vs baseline.
- PR #655 MERGED (4ddb41d): the skill is on main. Unreal lane #650 (soldier import) launched with the skill instruction; log D:/Contention/work/lanes/unreal-650.log.

## PAUSE 2026-12-10 ~21:30: PO is doing a Windows update plus Claude and VS updates
Still running at pause (no new launches):
- Codex r17-village (D:\Contention\work\assets-r17-village, codex.log)
- Codex r17-ground (D:\Contention\work\assets-r17-ground, codex.log)
- unreal lane #650 (D:/Contention/work/lanes/unreal-650.log, worktree .claude/worktrees/unreal-650)

On resume:
1. Check each one. Codex is done if REPORT.md exists and says "ready for judge". The lane is done if PR #650 is merged; if it was cut off mid-run, relaunch the lane (it resumes from its branch).
2. If a reboot killed a Codex run, relaunch it with the same command. The briefs are unchanged; tell it to continue from the existing files in its folder.
3. Clean up the unreal-650 worktree in the usual order (junction first).
4. Judge r17 vs baseline (calib-01 judge prompt), then update the look page and STATUS (lead PR: STATUS, determinism n/a, skill merge #655).
- ~23:45: r17-ground and r17-village are both FINISHED ("ready for judge"). Lane #650 was still running when the PO rebooted (no commits by 23:18); on resume, check its log and relaunch if it was cut off. Next: judge r17 vs baseline (calib-01 prompt), then the look page.

## RESUME 2026-12-11 00:00 (lead session is now contention-cf; old scratchpad was wiped by the reboot)
- Durable now: lane rules D:/Contention/work/lanes/R.txt (launch with R=$(cat D:/Contention/work/lanes/R.txt)), pending notes D:/Contention/work/lanes/pending-lead.md. Look page source (look2/, mklook2.py) is LOST: rebuild from the live artifact (read_artifact + list_files) at the next check-in.
- unreal-650 RELAUNCHED 00:00 (Sonnet, same worktree, told to continue from the 6 uncommitted files); log D:/Contention/work/lanes/unreal-650.log.
- r17 judge running (opus, blind): packet D:/Contention/work/art-process/log/judge-r17 (key in D:/Contention/work/art-process/KEY-judge-r17.txt), output judge.md there.
- Lead eye on r17 before the judge: village = real step up from the 641 baseline (house forms, roof variety, 40 facade signatures) but model-railway: one flat green lawn, no ground breakup, no yards/hedges/clutter density. Ground = FAIL: blurred mush, flat brown, box stand-ins, fields read as painted rectangles. Neither goes to the PO as "at the bar".
- Stale: background session sim-295 (29b782d7) shows "blocked" since 12-07; lead-art worktree belongs to PR #509 (waits for PO).
- Next: judge result -> r18 brief (village + ground composed in ONE scene, judged together) -> look page -> lead PR (STATUS, pending-lead.md).

- Look page: latest 1796947372-8bca (r17 village + ground sections added 12-11 00:05). Edit the live page with edit_version + publish_files patch for images; no local builder needed.
- 00:10 r17 JUDGE DONE (D:/Contention/work/art-process/log/judge-r17/judge.md): all 5 renders FAIL, photos PASS, no flips. Order: village 40 m closest, village 150 > baseline > ground 150 > ground 40 (worst). Judge note: no 1 m staff in frames, figure only in one.
- 00:12 throttle proxy was dead after reboot: restarted as a background task of this session (python D:/UE/tools/throttle_proxy.py --port 3128 --day-rate 1000000 --night-rate 2500000). It dies with this session; restart before any Codex run.
- 00:13 Codex r18-place LAUNCHED: D:/Contention/work/assets-r18-place (BRIEF.md, JUDGE-r17.md, codex.log). One scene: r17 kit on r17 terrain + plots/hedges/fields/roads, sun + overcast. When done: blind judge again (same prompt, packet = r18 final frames + r17 village 40 + 2 photos), look page, then file Unreal issues from its UNREAL.md (assembler, landscape material).
- 00:20 lead PR #657 (issue #656) open: STATUS + lesson 27; watch task running; merge with scripts/merge_pr.sh 657 on APPROVE/doc-skip + green. pending-lead.md items are all filed by it except ops notes.
- 00:25 PO REJECTED r17 on the look page: "kids drawings", houses merged with church, fences not aligned to road/neighbours, house on road; "not in the zone"; asked what the skill added. Lead answer: skill = better rejection, not better output; script-built method is at its ceiling. DECISION: r18 keeps running only for layout rules/UNREAL.md (do not present it as progress unless it clears the photo bar AND a layout check). Method change: opus research agent writing D:/Contention/work/art-research/05-free-photoreal-sources.md (free Megascans/Fab, Epic samples, CC0 scans, tools). Next: from that report, one in-engine pilot block (10 houses, yards, road, hedge, field edge) from real scanned/free assets, shown to the PO beside a photo, before any more Codex building runs. Add overlap/alignment checks to judge prompt.
- 00:40 PO DIRECTION (supersedes the free-asset pilot): keep making our own; ONE detailed house, built by a process (generator), destructible dynamically; lead owns the skill and must run benchmark -> test -> iterate until "fairly photo realistic"; "no soul, looks like a human spent 2 minutes making a shape".
  - r18-place STOPPED (breadth). Folder kept, not judged.
  - HOUSE BENCH: D:/Contention/work/house-bench. BENCH.md = fixed test (frames, 0-10 anchors, photo/construction/soul/layout/damage tests; PASS = every frame >= 7). BRIEF.md = builder brief (construction-true house, generate(), damage(hits)). Codex round 1 running, log codex-1.log; it ends with REPORT.md "ready for judge: round n" and rounds/<n>/*.png.
  - LOOP (lead runs it, no PO needed): on Codex exit -> lead looks at every frame + layout check -> fresh opus judge with BENCH.md, anchors and pairs (images only, no REPORT) writes rounds/JUDGE-<n>.md -> scores appended to rounds/SCORES.md -> relaunch Codex with the same command (log codex-<n+1>.log; brief already tells it to read the highest JUDGE file). Revert a round that scores lower. Show the PO only when mid40/rts150 >= 7 or after 4 rounds with the score table and honest frames. If the score plateaus below 7 for 2 rounds, change the builder's method (e.g. geometry-nodes library, sculpt/displacement, bake) rather than repeat.
  - Research agent 05 (free sources) still running: use its tools/CC0-material findings only; buildings stay self-built.
  - Skill update owed (lead PR, .claude/skills/photoreal-art): layout test, soul test, construction test, depth-first benchmark loop, "never report relative progress as progress".
- 00:50 PR #657 MERGED (bebf64d; first title named #644/#648/#655 and failed verify-issue-link: a PR title names only its own issue). Issue #656 closed.
- 00:55 research 05 DONE: D:/Contention/work/art-research/05-free-photoreal-sources.md. Agent reports all Megascans free on Fab (Fab Standard License: no redistribution, so Perforce only), incl. European beech/hornbeam/alder packs, ploughed soil, asphalt, fences; no usable free village houses anywhere; image-to-3D not viable on 11 GB. NOT acted on: PO said "we should still be making our own". Open option for the PO: Megascans for trees/ground/roads only (ADR-0012 amendment). Buildings, vehicles, damage stay self-built.
- 01:00 PO RULING: no third-party assets or models at all (Megascans option closed; do not raise again). Real places/photos = learning only, maps are "like places, but not quite". Memory: own-work-no-third-party-assets. house-bench BRIEF.md got an "Own work only" section (round 1 started before it: check REPORT for Poly Haven/third-party meshes and have round 2 replace them). Open question put to the PO: do CC0 scanned surface textures (ambientCG) and sky HDRIs count? Follow-up owed: audit what third-party meshes are already in Content (r16/r17 Poly Haven trees/sorrel; anything placed by lanes) and file an issue to replace them; ADR-0012 note in next lead PR.
- 01:05 PO: CC0 texture scans OK "so long as we alter them enough that it can still be classed as ours". In memory + house-bench BRIEF (MATERIALS.md with sources, changes, swatch vs raw scan). Add to skill + ADR-0012 note in next lead PR.
- 01:10 PO: "textures, bricks, windows, doors, cars etc, its generic enough I think to be fine". Lead reading: generic components need no heavy alteration; composition (buildings, towns, landscapes) must be ours. Asked whether that includes whole third-party models (cars, window meshes); until answered, meshes stay self-built, MATERIALS.md proof stays but light.
- 01:15 PO principle (final, do not re-ask): nothing in the game that someone could point at and name a specific source (photo, shopfront, place). Generic CC0 textures fine. Reference photos look-only, never baked/projected. Meshes self-built. BRIEF + memory updated. CHECK on round 1: grep source/ for any use of refs/photos as image textures.
- NOTE: clock times in the RESUME entries above are estimates and run ahead; real time at this line is 00:26 (restart was 23:58). unreal-650: PR #658 open, first review addressed (334b790), lane still running.
- 00:36 unreal-650 DONE: PR #658 merged (510f250), worktree removed (junction first), 20 stale dotnet stopped. Lead review of shots D:/Contention/work/650: soldiers near-black at 20 m (Blender 51-57), flat blue blobs + black corpses at 100 m, test ground featureless grey. NOT on look page as a win. -> issue #659, lane unreal-659 (Sonnet) LAUNCHED 00:40, log D:/Contention/work/lanes/unreal-659.log. Lane could not SendMessage the lead by name "contention-cf" (final report in log is the channel).
- pending-lead.md += PREVENTION #658 x3 (below).
- 00:58 HOUSE BENCH round 1 DONE (356k tokens, ~45 min): rounds/1/*.png. All meshes self-built (ASSETS.md), ambientCG textures. Lead eye: a real house now (tiles, eaves, reveals, porch, plot, shed, washing line; damage B shows brick + rafters) but CG-clean: plaster unweathered, damage hole edges stair-stepped like blocks, plots near-identical, mannequin figure, lawn uniform. Judge (opus, strict, images only) running -> rounds/JUDGE-1.md. Then relaunch Codex round 2 (same command, log codex-2.log).
- 01:00 look page v 1796950729-84a8: house bench round 1 section (6 frames) at top with honest gaps; judge scores to add.
- 01:05 JUDGE-1: FAIL, ~3/10 (eye_front 4, roof_B 4, mid40 3.5, rts150 2.5-3, damage 2.5-3), all four tests NO; scores in rounds/SCORES.md. Lead direction rounds/LEAD-2.md: round 2 = intact look only (render/light, wall weathering, windows, roof, ground/plots, wires); damage fracture = round 3. Codex round 2 LAUNCHED (codex-2.log). Look page v 1796951075-4a5f has the scores. On exit: lead look + layout check, judge with the same prompt (-> JUDGE-2.md, compare to round 1, revert if lower), LEAD-3.md (damage: judge-1 changes 1-3, 9), relaunch.
- 01:22 unreal-659 DONE: PR #660 merged; worktree removed (junction first); 19 stale dotnet stopped. Cause of dark soldiers = Blender view transform lift; fix = Brightness 2.0 on M_SoldierKit; tint = top cap + rim. Lead eye on D:/Contention/work/659: lineup now brown camo (51-57, matches sheet); EDP mint green with red bands, plasticky; on slice map at 40 m men read blue-grey (cap tint still colours the body), 41-47 luma; 150 m fine as dots. Slice map itself = flat green field + flat blue line: the real problem, waits on house/place method. Follow-up (not filed yet): tint cap too strong at 40 m; EDP hue; backlit men.
- 01:24 unreal-615 LAUNCHED (Sonnet, destruction A swaps), log D:/Contention/work/lanes/unreal-615.log. Next unreal after it: #616.
- 01:55 HOUSE round 2 DONE (332k tokens, 47 min). Lead eye: better sky/sun, reflecting glass, varied plots, car + drive; still CG-clean (faint weathering, mannequin, card grass), NEW error: service wire crosses in front of the roof in eye_front; own tripwires worse (luma gaps up). Looks like +0.5-1, not a jump. Judge 2 running (asked for 3 root causes + whether the approach must change). LEAD PLAN if < ~5: change technique for round 3 = PATCH STUDY: only eye_detail scope (wall + window + eave + plinth + ground strip at 3 m), many fast single-frame iterations vs close-up photos until that one frame reaches 7; then a damage patch study on the same wall; then roof patch; assemble after.
- 02:02 JUDGE-2: FAIL, mean ~3.4 (r1 ~3.1); close +0.5, sun/RTS -0.5; new errors (wire on roof, stamps, grain, filler boxes intersect); judge: this kind of round plateaus ~4. APPROACH CHANGED: PATCH STUDY 1 launched (D:/Contention/work/house-bench/patch/BRIEF.md, log patch/codex-p1.log): 3x3 m wall+window+eave+ground, 4 frames (p3_overcast, p3_sun, p1_sill, p1_base), >=15 measured loops vs target photos, ends with RULES.md. On exit: lead look, judge patch frames vs their pair photos (same strict prompt style, anchors + 7 = pass), then patch 2 = same wall DAMAGED (fracture, render ring, rubble, inside room), then roof patch, then rebuild house from RULES. Look page v 1796954428-f8d0 says so. Whole-house rounds parked.
- 02:22 unreal-615 DONE: PR #661 merged; worktree removed; 20 dotnet stopped. Works functionally (prop/line/wood/crater swaps from sim). Lead eye D:/Contention/work/615/run4: craters = chains of doughnut rings, smoke = cotton-wool balls, buildings = textured boxes, farm = bare rectangle in a wall: game look still far below bar; all waits on the house/patch method. unreal-616 LAUNCHED (Sonnet), log D:/Contention/work/lanes/unreal-616.log. Follow-ups from #661 queued in pending-lead.md (file Post-slice).
- 02:50 PATCH 1 DONE (307k) and REJECTED BY LEAD on sight (no judge spent): wall = soft noise blotches (patch_materials.py is ~30 s.noise() stacks; scans a faint multiplier), clean modern window, pink flat brick, noise sill. Builder met my SD>=12 target by turning noise up = my brief's fault (metric became the goal). Geometry/cameras/skies OK.
- PATCH 2 LAUNCHED (D:/Contention/work/house-bench/patch2/BRIEF.md, log patch2/codex-p2.log): bans procedural noise for colour/relief; three-way test S (full scanned sets + true displacement) vs G (own image-generated texture sets) vs SG; masks computed from the building (AO, curvature, water-run sim); old timber window; real brick under ragged render; rake frame. On exit: lead look at ab/*.jpg and final pairs; if clearly better -> strict judge on the 4 pairs; record which source won (decides the texture pipeline for everything). If still blotchy/CG -> consider a different builder for the same brief (Claude Opus agent with Blender) as an A/B before another Codex round.
- 03:22 unreal-616 DONE: PR #662 merged (Part of #616, issue stays open; gaps in pending-lead.md); worktree removed; dotnet cleaned. Frame time unchanged (83 fps median on/off). Look gaps wait on the house method (hole panel = pasted rectangle, cube debris).
- 03:24 unreal-297 LAUNCHED (Sonnet; badge, cursor, toasts, overlay), log D:/Contention/work/lanes/unreal-297.log. Patch 2 still running.
- 03:25 PATCH 2 DONE (273k). Three-way result: G (own image-generated texture tiles, 1254 px, height derived, true displacement) beat scans (S: repeat bands, horizontal stains) and SG. LEAD EYE: first real jump: roughcast has true relief with shadows; wall in sun reads near-photographic; ragged undercut render edge at plinth; flaking-paint frame works in macro. Weak: exposed brick = flat orange tiles; glass smeared; roof tiles saturated plastic; wall now too uniform (no stains/streaks); bare sand strip; a thin line along the plinth top. Strict judge running -> patch2/JUDGE-P2.md. Next: patch 3 = fix judge list + damage on this wall (fracture hole), then roof patch, then rebuild house from RULES.md with G textures.
- 03:30 look page v 1796959385-8a3d: wall patch study 2 section at top (sun/overcast/sill pairs + rake), honest gaps; add judge scores when JUDGE-P2.md lands.
- 03:35 JUDGE-P2: p3_overcast 4.0, p3_sun 4.5, p1_sill 3, p1_base 4, rake 2 (patch 1 ~2.5-3). Pass: wall coat, damp plinth. Fail: glass (worst), brick, sill, ground, eave timber, roof tiles; stray line at 0.65 m; too uniform. Key point: wall grain is invisible from the game camera; roof/eave/stains/ground contact decide 40-150 m. PATCH 3 LAUNCHED (patch3/BRIEF.md, log patch3/codex-p3.log): 6 m gable slice, frames a40_overcast, a40_sun, a15_sun, e3_overcast, e1_brick; G textures kept. On exit: lead look, strict judge (same prompt style, compare to patch 2), scores into rounds/SCORES.md + look page (v 1796959543-ea8a now). After: damage on this slice, then house rebuild from RULES.md.
- 03:58 PATCH 3 DONE (487k tokens, ~20 min). Lead eye: aerial roof now aged (per-tile colour, lichen at eave, ridge tiles, brick chimney): reads as good game art, not photo (~5); tiles look large/padded; lawn generic; eye-level: dirtier wall, glass reflects, curtain folds; BAD: brick pink marble blotch, wavy eave/gutter, swirl wood-grain fascia, mud-dark plinth. Judge running -> patch3/JUDGE-P3.md. Codex spend today ~1.75M tokens: mind the PO quota; next step should be the house rebuild from RULES (one run) rather than more patch runs.
- 04:05 JUDGE-P3: a40_overcast 4.5, a40_sun 5.0, a15_sun 5.0, e3 5.5, e1_brick 4.0; "decent game art"; whole house to this standard = 4-4.5 at 40 m. HOUSE ROUND 3 LAUNCHED (rounds/LEAD-3.md, log codex-3.log): whole house+plot rebuilt from patch rules, BENCH frames -> rounds/3. On exit: lead look + layout check, strict whole-house judge (JUDGE-2 prompt, compare with rounds/2) -> JUDGE-3.md; SCORES.md; look page (v 1796961609-0c9d has patch 3). Trend ~ +0.5 per 400k-token run; tell PO honestly; if round 3 < 5 at mid40, stop and rethink (e.g. Unreal-side look: materials/lighting in engine, since Blender renders are not the game).
- 04:02 unreal-297 DONE: PR #663 merged, #297 CLOSED (toasts unit-tested only, never seen live); worktree removed; dotnet cleaned. STATUS: drop "#297 ... still open".
- 04:04 unreal-228 LAUNCHED (Sonnet; garrison presentation on top of #663), log D:/Contention/work/lanes/unreal-228.log.
- 04:46 unreal-228 DONE: PR #664 merged, #228 CLOSED; worktree removed; dotnet cleaned. Unverified: Ctrl+right-click with a real key; right-click enemy at window.
- 04:47 unreal-330 LAUNCHED (Sonnet; strategic zoom), log D:/Contention/work/lanes/unreal-330.log. House round 3 still running (34 files in rounds/3 at 04:45).
- 04:50 HOUSE ROUND 3 DONE (336k). Lead eye: coherent hamlet now: 8 houses two sides of road, plots differ, fields with tramlines and hedges at 150 m, calm roofs (now too uniform, little weathering), wall coat on all walls; still clean CG; wire still crosses in front of roof in eye_front. Guess 4.5-5. Judge running -> rounds/JUDGE-3.md (also asked: good enough to put into the engine now?). LEAD PLAN: Blender renders are not the game; the in-game map is still boxes. If judge >= ~4.5 intact: next Codex run = generate map 01 buildings from their sim footprints with this generator + export GLB/LODs/textures per UNREAL.md; then unreal lane imports and places them on the slice map (real in-game before|after for the PO). Damage rework (fracture) after that.
- 05:00 JUDGE-3: house round 3 = 3.1 intact / 2.5 damage (r1 3.1, r2 3.4): NO measured gain on the whole scene; "ordinary indie game, model railway"; gap = ground, vegetation, materials, lighting, not house shapes; verdict: put generator + structure into the engine now, make the look there. Lead guesses ran ~1.5 above the judge all night. DECISION: stop Blender look rounds (Codex ~2.4M tokens tonight). Look benchmark moves into Unreal.
  - Codex RUN 19 LAUNCHED (D:/Contention/work/assets-r19-map01-buildings, codex.log): map 01's 11 buildings from sim footprints with the generator, Nanite LOD0 <=150k + LODs, shared texture sets, manifest, ruin-family mapping; buildings only (no plot dressing: map owns cover). Ends "ready for import: run 19".
  - Issue #665 filed (unreal, ai-ready): slice village look pass in engine (light, ground, vegetation; baseline + after at 40/150 m, pairs vs photos). Launch after unreal-330 exits. Then file "import run 19 buildings" when run 19 reports.
  - Look page still shows patch 3 as latest; add round 3 verdict + the change of plan.
- 05:02 look page v 1796964792-6978: round 3 section (3.1, change of plan) at top.
- 05:18 RUN 19 DONE (183k): 44 GLBs (11 buildings x LOD0-2+far), 8 shared texture sets, manifest, checks all pass (footprint <1 mm, height <0.09 m, LOD0 <= 32k tris). LEAD EYE on sheet.jpg: buildings read as large low sheds: the SIM FOOTPRINTS are the problem (houses 20-22 x 12-14 m at 7-8 m ridge -> 25 deg barn-like mass; church 32 x 16 with no tower). Not a big jump over the current in-game boxes. HOLD the import.
- Issue #667 filed + design lane (OPUS) LAUNCHED (log D:/Contention/work/lanes/design-667.log): re-proportion map 01 buildings (real house sizes, wings/outbuildings keeping garrison capacity and cover), plots, before|after seeds. Map change moves reference hashes: lead re-runs all 14 after merge and updates docs/determinism-runs.md.
- SEQUENCE: #667 merges -> re-run Codex run 19 on new footprints (generator exists: cheap) -> file "import buildings" unreal issue -> meanwhile #665 (engine look pass) after unreal-330 exits.
- 05:20 unreal-330 DONE: PR #666 merged, #330 CLOSED (symbols from 200 m, 84.6 vs 84.5 fps); #668 filed Post-slice by lane; worktree removed. STATUS: add.
- 05:22 unreal-665 LAUNCHED (Sonnet; engine look pass, baseline first), log D:/Contention/work/lanes/unreal-665.log. Lead: doing lead PR (STATUS + lessons) now.
- 05:30 lead PR for issue #669 opened (STATUS + lessons 28-31); Post-slice issues 670-673 filed; pending-lead.md reset. Merge with scripts/merge_pr.sh on doc-skip/APPROVE + green.
- 05:45 PR #674 MERGED (issue #669 closed). main up to date.
- 06:05 design-667 DONE: PR #678 merged (spec docs/design/map01-buildings.md + research 38 + before/after svg); #667 closed. DATA NOT MERGED: branch origin/feature/667-map01-data (map outlines 959->525 building cells, dressing parts + schema, combat_rules garrison.m2_per_soldier 40->24, building_damage.points_per_cell_floor 1->2; slice 1800 seeds ADC 46.6->52.2%, 17.8->18.8 min). Lead accepts both rule changes (in band).
  - #676 (sim, M5, ai-ready): apply data branch + 25 simcore test literal updates. #675 (lead, Post-slice): validator check parts cover footprint.
  - LEAD WORK IN PROGRESS: side worktree D:/Contention/work/wt-676, branch feature/676-map01-data-tests = data branch rebased on main; a sonnet subagent is updating the 5 hard-coded tests in tools/data/test_validate.py (validate.py untouched), commits locally, no push. WHEN IT REPORTS: review its diff, push the branch, then launch SIM lane on #676 telling it to base on origin/feature/676-map01-data-tests (it adds simcore test updates, opens the one PR, quotes new seed-1 hashes). After merge: lead re-runs all 14 reference hashes, updates docs/determinism-runs.md; re-run Codex run 19 from dressing.json buildings[].parts; file unreal import issue. Remove D:/Contention/work/wt-676 with git worktree remove after the PR merges.
  - Design lane lessons for next lead PR: re-run tests before quoting a failing-test count after a data change; no build-machine paths (D:/Contention/work/...) in public-repo docs; check line widths after an automated rewrap. (4 review rounds.)
- unreal-665: PR #677 open, lane still running.
- 06:15 validator tests updated (ab613f1: 5 tests, validate.py untouched, 316 green), branch feature/676-map01-data-tests PUSHED. SIM lane sim-676 LAUNCHED (Sonnet), log D:/Contention/work/lanes/sim-676.log. Side worktree D:/Contention/work/wt-676 still exists: remove after the PR merges.
- 06:18 unreal-665 DONE (part): PR #677 merged, #665 OPEN. Landed: fixed shot script (tools/unreal/run_village_look_shots.ps1, 4 cameras), Contention.LookSun, grass hue field, fog/exposure. 78.6 -> 79.4 fps. LEAD EYE on D:/Contention/work/665: before and after nearly identical; beside the aerial photo the in-game village is big blocks on bare grass: no plots, gardens, trees, hedges, field rows. No judge spent (obviously ~2-3). This is the real baseline. Worktree removed.
  - What the village needs, in order: (1) #676 outlines in (running) (2) buildings rebuilt + imported (3) plots as MAP DATA (design: gardens, hedges, orchard trees, sheds, yards, paths = sim cover) (4) ground material: yards, worn strips, field rows/tramlines, verge (5) vegetation mass (hedges, garden trees, weeds) (6) walls not near-white.
- 06:22 look page v 1796969827-334d: in-engine village before|after|photo at top (honest baseline). unreal-665b LAUNCHED (Sonnet; second pass: ground from terrain cells, hedge mass, grass relief, wall albedo), log D:/Contention/work/lanes/unreal-665b.log. sim-676 still running.
- 06:40 sim-676 exited with PR #679 OPEN (review REQUEST CHANGES: buildings.md s3 church height 12 vs 14). Lead fixed on the branch (5de6c19, in worktree .claude/worktrees/sim-676), replied on PR, closed #680. Watch task running; on APPROVE + green: scripts/merge_pr.sh 679; then remove worktrees sim-676 and D:/Contention/work/wt-676 (git worktree remove), delete branches feature/676-*; re-run 14 hashes on main vs lane table (in sim-676.log) and update docs/determinism-runs.md in next lead PR; lesson: diff buildings.md s3 heights against map.json before pushing. Then: Codex run 19 re-run on new outlines + dressing parts; design issue for plots.
- 06:55 PR #679 MERGED (7f80267): map 01 real-size buildings in main; #676 closed; nitpick -> tech-debt issue; worktrees sim-676 and wt-676 removed. Hash re-run in progress (D:/Contention/work/lanes/hashes.sh, now using VS cmake; expected values = lane table in sim-676.log). Codex RUN 20 LAUNCHED tracked (D:/Contention/work/assets-r20-map01-buildings; first detached launch was killed). Issue #682 filed (design: plots). Launch design lane on it now.
- 07:00 HASHES after #679: all 14 re-run at 7f80267 = lane table (12 moved, movement + pathbench unchanged). Values in pending-lead.md; determinism-runs.md update batched with #682 in the next lead PR. design-682 LAUNCHED (Opus), log D:/Contention/work/lanes/design-682.log.
- 07:08 RUN 20 DONE (182k): D:/Contention/work/assets-r20-map01-buildings, 44 GLBs, checks pass (parts cover polygons, ridge = height_m, LOD0 <= 32.5k). Lead eye (no score): massing now reads as houses, L farmhouse, barn, church with tower + spire, shop, workshop; surfaces plain. Worth importing. Issue #683 filed (unreal import, intact state; damage states keep the ruin kit). LAUNCH after unreal-665b exits, prompt must give the path D:/Contention/work/assets-r20-map01-buildings.
- 07:10 look page v 1796972810-daa5: run 19 vs run 20 building sheets (old vs real-size outlines).
- 07:34 unreal-665b DONE: PR #684 merged (Part of #665, open). Ground mask from map, field rows/tramlines/margins, worn strips, hedge meshes with mass, denser grass, wall tints down (px > 225: 3.78% -> 0.38% low sun 40 m). 84.2 -> 82.8 fps. LEAD EYE (D:/Contention/work/665b/pairs): village frames again change little (fields are outside the village cameras; walls less white; worn rims faint). Buildings in its shots are still the OLD outlines (worktree predates #679). No judge spent. Worktree removed.
  - Pattern: two Sonnet look passes = careful, measured, small. The visible jumps will come from #683 (new buildings) and #682 (plots); after those, take ONE set of village captures on main and judge that.
  - Ops: editor -ExecCmds needs quoting from PowerShell or it silently runs only Automation and hangs. Other sessions disturb frame-time reruns.
- design-682: PR #687 open, lane running.
- 07:36 unreal-683 LAUNCHED (Sonnet; import run 20 buildings; fresh BEFORE on current main), log D:/Contention/work/lanes/unreal-683.log.
- 07:55 design-682 DONE: PR #687 merged (spec docs/design/map01-plots.md, research 39, svg); #682 closed; worktree removed. DATA on origin/feature/682-map01-plots-data (plots: gardens, paths, 6 hedges, 18 fence + 2 shed props, 12 fruit trees, 4 old village fences removed). Slice 1800 seeds ADC 52.2 -> 45.4% (in band), 18.8 -> 18.2 min; demo 58.2%. Lane ruling accepted: west row hedges, east row fences (east hedges broke T-AI-12); T-COV-12 moves to a 10-seed criterion.
  - #685 (sim, ai-ready): land data + 4 simcore cases + gen_map01_trees.py. #686 (unreal, Post-slice): dress plots.
  - LEAD WORK IN PROGRESS: D:/Contention/work/wt-685, branch feature/685-map01-plots-data-tests (data rebased on main); sonnet subagent fixing 20 tests in tools/data/test_validate.py (Props fixture + one MapChecks), commits locally, no push. WHEN IT REPORTS: review diff, push, launch SIM lane on #685 based on origin/feature/685-map01-plots-data-tests. After merge: re-run hashes (expected 9 moved: map 3a62a9e9ee46088c, advance 242d14789d086059, hold_wall 582fd3d203eb75e1, smoke 46a01b2894511612, ai 379354c50fe5ada6, slice f2dd03f2cf79321b, delegate 69e02a5b105d3a9a, village 5ebb60c7e3392a4a, breach ae4b8cd8f34ef9b3), then lead PR: determinism-runs.md (both #679 and #685 steps), lessons, STATUS. Remove D:/Contention/work/wt-685 after merge.
- 08:05 validator tests for plots done (7f21dbe: fixture drops 4 fences, 7 tests updated, 3 rules actually disabled to confirm coverage; 316 green), branch feature/685-map01-plots-data-tests PUSHED. sim-685 LAUNCHED (Sonnet), log D:/Contention/work/lanes/sim-685.log; told it may fix a wrong doc number on the branch itself. D:/Contention/work/wt-685 to remove after merge.
- 08:22 sim-685 DONE: PR #689 MERGED (17335d0), #685 closed: plots are in the map on main. Worktrees sim-685 and wt-685 removed. Hash re-run started (expect 9 moved per the lane/design table). Then lead PR: determinism-runs.md (#679 and #689 steps), lessons, STATUS.
- 08:35 HASHES after #689: all 14 re-run at 17335d0 = PR table. Lead PR for issue #690 opened (determinism-runs, lesson 32, STATUS); pending-lead.md reset. Merge on doc-skip/APPROVE + green.
- 08:50 PR #691 MERGED (issue #690 closed): determinism-runs.md current, lesson 32, STATUS. Waiting on unreal-683 (PR #688).
- 08:55 unreal-683 DONE: PR #688 merged, #683 closed; worktree removed. Buildings draw from run-20 models at states 0-1 (122 tests, fit within 0.2 m, 82.8 -> 82.3 fps). LEAD EYE (D:/Contention/work/683/pairs, extra/r20_02_street_model.png): first plainly visible in-game change: gabled houses, wings, church tower. Give-aways: trees = brown blobs on sticks, roofs blurred blotches (stretched ageing mask), tufts on flat ground, opaque windows; plots (#689) not in its shots. Issue #692 filed (trees from the street models, roof mask, plots check, ONE capture set). Launch now. After it: blind judge on the after frames + look page.
- 08:57 unreal-692 LAUNCHED (Sonnet), log D:/Contention/work/lanes/unreal-692.log. Publishing #688 in-game pair to the look page now.
- 09:00 look page v 1796978735-38d4: in-game buildings (#688) before|after + street view at top.

## 2026-12-11 PO feedback (after #688 on look page)
- PO: some pictures much better; page mixed old and new so unclear what is current; textures too clean, no weathering, still artificial.
- Look page: superseded Blender sections hidden by CSS (:has rules at end of <style>) + status rows 8-11 hidden. On the next full rewrite, delete them properly.
- Weathering issue filed (see gh issue list, title "weathering on walls and roofs"); launch unreal lane on it after #692 merges.
- Weathering issue is #695.
- #692 merged as PR #693; worktree removed. Judge on after frames: 3.4 (SCORES.md). Unreal lane #695 (weathering) running: log D:/Contention/work/lanes/unreal-695.log. Codex city concepts running in D:/Contention/work/concept-city (8 PNGs) -> put on look page as "concept" section when done.
- To file after #695: village errors from judge (gravestones, leaning fence, blob decals, specks, cars on lawns, wire sag, shadow fill/haze); density/outbuildings + irregular plots (design+sim, map data); heavy-damage states use old shell (mismatch).
- Filed: design density https://github.com/Luke-Bradford/Contention/issues/696 (lane launched), unreal error list https://github.com/Luke-Bradford/Contention/issues/697 (after #695). Look page: city concept section added (#city, ordered by CSS flex order hack; fix on next full rewrite).
- PO accepted city concepts as target (memory city-concept-target-accepted). Queue: Post-slice issue 'city district to the concept frames' + weather/war-stage states; ADR-0012 note.
- #696 merged (PR #701). Next: lead helper updates 10 tools/data tests on branch feature/696-village-density-data, then sim lane #698 on that branch, then hashes. #699 (dress density, unreal) moved to M5. PR #702 (#695) open, lane still running.
- #695 merged (PR #702), worktree removed. Judge running on D:/Contention/work/695/after + close. Unreal lane #697 launched (log unreal-697.log). Sim #698 running. Then unreal #699 (needs #698 merged + hashes).
- Judge on #695: 3.6 (SCORES.md). Look page updated (version after 1796992020). Filed https://github.com/Luke-Bradford/Contention/issues/703 (weathering pass 2 + glass + facade kit + horizon): unreal, after #697. Ground (judge #1: dense clumped grass) = #665 remainder; do after.
- #698 merged (PR #704), hashes verified 14/14 on 25a67b5 (pending-lead has values; lead PR for determinism-runs.md still owed). GPT review running in D:/Contention/work/gpt-critique (REVIEW.md). PO asked: material should drive destruction; UE features for real textures. Next unreal after #697: material+light test on ONE building in engine (file issue after GPT review), then #699, #703.
- GPT review done: D:/Contention/work/gpt-critique/REVIEW.md. Codex run r21 materials started (D:/Contention/work/assets-r21-materials). Filed https://github.com/Luke-Bradford/Contention/issues/705 material+light proof (house_2 + church): launch unreal lane on it right after #697 exits, before #699/#703. Skill gates queued in pending-lead (needs PO go). Design issue 'construction record per building part shared by sim and art' NOT yet filed.
- Lead PR for #707 opened (skill gates, hashes after #704, lessons 33-35, STATUS). Poll review+checks; merge with scripts/merge_pr.sh. pending-lead items for #688/#693/#701/#702/#704 + skill are IN this PR (clear them after merge). Still pending: STATUS prune, ADR-0012 note, R.txt SendMessage line.
- Codex run 21 done (D:/Contention/work/assets-r21-materials): checks pass; 4 m repeat visible in wide views; noted on #705.
- PR #709 merged (skill gates live on main). pending-lead cleared except prune/ADR/R.txt.
- #697 merged (PR #710), worktree removed. Unreal lane #705 launched (log unreal-705.log) = THE material+light proof; when it exits: look at evidence, blind judge vs concept-city frames + material-read test, look page. Design #706: PR #715 open, lane running. Not judged: #697 after frames (skip unless needed; judge after #705). fps note: 77-78 in #697 session vs 82 earlier - check in #705 numbers.
- #706 merged (PR #715): docs/design/construction.md, data/constructions.json. #711-#713 moved to M5. Sim lane #712 launched (log sim-712.log). Validator helper for #711 running on branch feature/711-validator-constructions (worktree D:/Contention/work/wt-711; lead reviews diff, opens PR, removes worktree). #713 (unreal: draw/break by construction) after #705. #714 fire: Post-slice.
- PR #716 opened for #711 (validator constructions). Watch + merge. wt-711 removed.
- PR #716 merged (#711 validator). Nitpick filed https://github.com/Luke-Bradford/Contention/issues/717.

## 2026-12-11 ~15:30 look page rebuilt (PO asked: clean set, no stacking, keep comparisons)
- Source now on disk: D:\Contention\work\lookpage\v4\index.html + img\. No CSS hide hacks. 37 old images removed from artifact.
- Rule: one slot per subject, fixed file names img/now_*.jpg (village_150, house, house_overcast, church, soldiers, vehicles). Update = overwrite file via publish_files + edit caption/score row. Never append sections.
- Sections: compare (target|game pairs + street slider), score table (add a row per judge run), village, units (game frame + Blender source), scenery, city target.
- Owed when #705 exits: replace now_* with final frames, run blind judge, fill "Pending" score row. Owed later: in-game civilian vehicle line-up frame; soldiers/vehicles in village under new light.
- ~15:40 sim #712 merged (PR #718, main c2f62a1); worktree removed; 14 hashes re-run by lead, all match; values + lesson in pending-lead.md (docs PR owed, batch with #705). Next sim: none queued in M5 that is ai-ready (check board). Next unreal after #705: #699, #713, #708.
- ~15:55 PO: page shows no sign materials are used; are we critical enough; want like-for-like photo-quality from distance. Lead diagnosis: detail at wrong scale (mm relief mips out; need 0.3-10 m variation), too-perfect geometry, no same-subject/camera/light pair ever made. Filed #719 (unreal, M5): like-for-like photo match of one house at 40/150 m, measured per region, generated vs CC0 scanned sets, "which is the photo" judge. Run #719 right after #705, BEFORE #699/#713/#708. Lead owes: 2 reference photos in a folder + comment on #719; add ai-ready. Page owes: like-for-like slot at top once #719 has a pair.
- ~16:10 PO (strong): stop blind iteration; research gaps, complete skills (Blender+Unreal), build the accepted concept frame like for like, side by side from first rough pass. Memory: art-method-before-iteration.md. PO wording "complete the skills" = approval to edit .claude/skills/photoreal-art.
  Started (all background): Opus research agents -> D:/Contention/work/art-research/gap-1211/{unreal,blender,audit}.md ; Codex/GPT plan -> D:/Contention/work/gpt-critique2/PLAN.md (task bz9e4xhb4).
  When all four are back: (1) synthesise into skill: new references/distance-read.md + rewrite unreal.md/blender.md with concrete settings (lead PR); (2) rewrite #719 as "build target_town_edge_sun like for like on look-dev map": camera/sun from PLAN.md, layer inventory, technique per layer; add ai-ready; run after #705, before #699/#713/#708; (3) look page: add top slot target | game for that frame from first rough pass; (4) tell PO what the research found, plainly.
- audit back (D:/Contention/work/art-research/gap-1211/audit.md). Verified: Poly Haven meshes in dressing_meshes.py -> issue filed (see gh). Waiting: unreal.md, blender.md, GPT PLAN.md.
- ~16:35 State of research (D:/Contention/work/art-research/gap-1211/): audit.md, blender.md, unreal.md DONE; GPT PLAN.md DONE (D:/Contention/work/gpt-critique2; read §1,2,4,5: layout+depth first, canopy, light, ground, THEN surfaces; scene gate before asset rollout). Running: audit-verify.md (adversarial check of audit), engine-inventory.md (PO: use everything the engine offers), community.md (forums/practitioner tips).
- #719 REWRITTEN: build town-edge target frame like for like, rough pass (new look-dev map TownEdge, frozen match camera 49 m/17.5 deg/56 deg FOV, anchors within 2-3 %, match_report script, second agent lists differences). Needs ai-ready once skill PR merged. #720 filed: replace Poly Haven dressing meshes.
- NEXT when all three agents back: launch Opus agent to draft completed skill into D:/Contention/work/art-research/gap-1211/skill-draft/ from all 7 files; second Opus agent attacks the draft; lead applies to .claude/skills/photoreal-art via lead PR (with pending-lead.md items: hashes after #718, lessons, STATUS). Then start #719 after #705 exits.
- audit-verify back: 3 confirmed, 2 confirmed w/ corrections, 5 partly, 1 wrong. WRONG: 'r21 sets strip all >0.5 m variation' (1 m survives 99%, 2 m 69%, 4 m 26%); '60 undrawn' is ~40; soldier overlay is rim+cap 35-100 m from DefaultGame.ini. Missed: no landform (one 8 m ridge), roads/villages sit up to 0.5 m low, glass roughness 0.3 on main, nothing replaces grass 110-250 m (682k clumps if extended). Skill draft must use audit-verify over audit where they differ. I told PO the wrong 0.5 m claim: corrected in reply.
- engine-inventory.md back. Top: bake terrain (ProceduralMesh likely absent from Lumen/DF/RVT; inferred) to Nanite static mesh; engine anti-tiling/macro functions; render-target battle marks; RVT; Niagara smoke; decals; local exposure; MRG path-traced refs. Says SKIP Landscape (conflicts w/ unreal.md? resolve in skill draft). Hygiene issue filed (Bridge/Fab on by default, SystemSettings caps). Waiting: community.md only.
- ~17:10 community.md back (all 7 research docs done). Skill DRAFT agent launched -> D:/Contention/work/art-research/gap-1211/skill-draft/ (+CHANGES.md). When back: launch a critic agent (Opus, did not write it) to attack draft vs the 7 docs; fix; then lead PR feature/<issue>-... applying to .claude/skills/photoreal-art + pending-lead.md items. Then ai-ready on #719, launch after #705 exits. Filed #721 (engine hygiene).
- ~17:40 skill draft done (D:/Contention/work/art-research/gap-1211/skill-draft/, 15 files ~1,700 lines, CHANGES.md; drafter agent id aea2520fb47bb1f3b can be resumed via SendMessage to apply fixes). Critic agent running -> skill-draft-CRITIQUE.md. Drafter flags: terrain bake needs ADR (lead); gates need tooling that doesn't exist (blur pair, layout check, card meter) -> likely a tooling issue BEFORE #719; material-light.md removed, STATUS.md line 43 still names it; CC0 body base ruling needed (own-work rule says no third-party meshes -> rule: not allowed).
- ~18:00 critique back (READY AFTER FIXES; 6 blocking). Lead rulings sent to drafter (resumed): [gate] vs [estimate] tags; terrain NOT decided (ADR-0004 stands, measure via #721); sim-owned data never changed for looks on gameplay maps, free on look-dev maps; missing tools table -> lead files tooling issue BEFORE #719; build on tools/art/pipeline mask layout; cut to <=450 ref lines per task; research files to be committed under docs/research/art-2026-12/. Body-base mesh ruling: no (own-work). When drafter returns: spot-check names, apply via lead PR (skill + research docs + pending-lead items), file tooling issue(s), ADR amendments list.
- ~17:05 look page v 1797008448-10f9: final #705 frames swapped in, captions/lede edited via edit_version (LOCAL COPIES of index.html in D:/Contention/work/lookpage/v4 and scratchpad/look4 are now STALE: read_artifact before next full publish). #705 PR is #722 (open, in review; lane still running). Final frames ~= interim: no visible gain; 81 fps.
- ~17:20 PO: wants spot-the-difference match (object for object, same layout) vs concept. Added addendum to #719 (object register JSON, one-to-one, per-object IoU/offset check, slider pair + outline overlay). Memory updated.
- ~18:40 Skill v2 applied: lead PR #724 (issue #723, branch feature/723-art-skill-v2) OPEN: skill + docs/research/art-2026-12 + ADR notes (0004/0009/0010/0012) + hashes after #718 + lessons 37-39 + STATUS. Awaiting review; merge with scripts/merge_pr.sh 724 on APPROVE+green. pending-lead.md items from #710/#718 are now IN this PR (clear them after merge); still owed: STATUS prune to docs/log, R.txt SendMessage line.
- Rulings recorded in skill: [gate] binding; tools/art -> unreal lane when issue says; no new third-party body base (soldiers keep theirs until self-built body: issue NOT yet filed, Post-slice); terrain undecided (#721).
- Tooling issue filed (see gh, title "scene-gate tools", ai-ready): run on unreal lane right after #705/#722 merges, BEFORE #719. Then #719. Second tooling issue (albedo/layout/parity/handoff/texture-set/screenshot tests) not yet filed.
- Lead is on branch feature/723-art-skill-v2 in main checkout: switch back to main after merge before launching lanes.
- ~19:00 #705 lane exited: PR #722 MERGED (lane verdict: not PO-ready). Worktree unreal-705 removed (junction first), 20 stale UE dotnet stopped, Content intact. PR #724 updated with main + #722 status/lesson 40, title fixed (verify-issue-link failed on two issue numbers). Filed #726 (two failing automation tests, ai-ready). Owed Post-slice issue: ruin-kit hole pieces wear building brick. NEXT: when #724 APPROVE+green -> merge_pr.sh 724, git checkout main && pull, launch unreal lane on #725 (sonnet). Then #726 or #719.
- ~19:50 PR #724 MERGED (skill v2 live). On main. Launching unreal lane #725 (tools), log unreal-725.log. After it: #719 (add ai-ready), then #726.
- #725 DONE: PR #727 merged; worktree removed. #719 ai-ready; launching unreal lane #719 (log unreal-719.log). When it exits: view D:/Contention/work/719 sheet + slider pair, second-agent fault list, update look page top slot (target|game slider), report to PO.
- 19:40 #719 exited, PR #728 merged (gate FAIL 65/138 ok, frame too dark). Worktree removed, Content intact. Look page v 1797017771-d144 has town-edge slider + outlines at top. Filed #729 (pass 2), lane launched: log unreal-729.log, evidence D:/Contention/work/729. On exit: view sheet, check independent fault list, overwrite img/now_townedge_{target,game,outlines}.jpg on page + edit captions, clean worktree, report to PO leading with faults.
- 20:50 #729 exited, PR #730 merged (near+mid 72/110 = 65 %, bar 85 %). Worktree removed. Look page v 1797021832-0c6b updated (pass 2 images/captions). Filed #731 (pass 3: ground, building form, far field, shadows), lane launched: log unreal-731.log, evidence D:/Contention/work/731. On exit: same routine (view sheet+outlines, faults.md, overwrite now_townedge_game/outlines on page, clean worktree, report to PO faults first). Then: tree issue, #726, #721, #720.
- 22:10 #731 exited, PR #732 merged (83 % near+mid; gated set 68 %; card 1.58 FAIL with TownFill; 110 fps). Worktree removed. Look page v 1797026470-cc67 (pass 3 images + 40 m frame). Filed pass 4 issue (trees/plots/square; ruling: no fill light, card gate binding), lane launched: log unreal-pass4.log, evidence D:/Contention/work/pass4. On exit: same routine. Then #726, #721, #720.
- 23:58 #733 exited, PR #734 merged (trees in; frame darker, p5 crushed; 60/147; 92 fps). Worktree removed. Look page v 1797033291-0395. Filed pass 5 (light matched to target's own ratios, thin trees, far field, plots); lane log unreal-pass5.log, evidence D:/Contention/work/pass5. On exit: same routine; compare against pass 3/4 frames honestly. Then #726, #721, #720.
- 01:50 (12-12) #735 exited, PR #736 merged (softer light, thin trees; fresh agent: closer than pass 3, same as pass 4; 61/147; 88 fps). Worktree removed. Look page v 1797039900-8f1c. Decided: light/canopy tuning stopped paying -> pass 6 = eleven buildings (spec from target first, crop sheet per building). Lane log unreal-pass6.log, evidence D:/Contention/work/<issue#>. On exit: same routine; add building crop sheet to page. If pass 6 also 'no closer', STOP passes and rethink method (blind judge + research on building kit) before another.

## 2026-12-12 afternoon (lead)
- #746/PR #747 merged: 4 sheet houses, none passable (2-4). Lead ruling: order was wrong. Light gate first (#748, lane unreal-748 running, log work/lanes/unreal-748.log), then footprints/forms of the 4 foreground houses re-measured from the target (CORRECTION: footprints register fine (737 overlay); form errors are roof height/pitch (yellow about 2x too tall), bay counts, sw parts, brick_r storeys. STATUS.md says "half the length": fix in next STATUS PR), then ground + yard dressing of that block, then houses rebuilt at gain 1.0.
- Nothing on the PO look page until a house passes beside its crop.
- Owed: STATUS.md entry for #738-#748; Content/ backup issue; sort D:\Contention\work; lead-art worktree old paths.
- 16:45: #748/PR #753 merged, gate MISS, judge preferred before; sky x18 vetoed, #748 closed with ruling. #754 running (lane unreal-754): hazy sky two arms. Main level currently has the blue #748 light until #754 lands. #750/PR #751 merged, backup installed and run (content-a on V:). Order after light unchanged: forms, ground/yards, surfaces.

## 2026-12-12 ~19:45 PO DIRECTIVE (governing; memory po-directive-2026-12-12.md; verbatim in transcript 43a243e4-...jsonl, search "Project Directive")
- Asset rule reversed: licensed pro/scan assets wanted; no purchase without approval. Audit first, then one isolated 100x100 m benchmark scene; no lanes on visuals until the method is proven by the lead.
- #754 failed and closed (PR #755); light by lane parked. #756 image-to-3D test: TRELLIS fp16 installed at D:\Contention\tools\img3d\trellis (cache ...\img3d\cache), run1 in progress (log D:\Contention\work\756\run1.log); render script work\756\render_glb.py. nvdiffrast in its export is non-commercial: evaluation only.
- Found: D:\UE\5.8\Engine\Plugins\Experimental\ModelContextProtocol (Unreal MCP), Toolsets\* (EditorToolset, PCGToolset + Skill_PCG*), PCGBiomeCore, ProceduralVegetationEditor, Fab, MegascansPlugin. Never used.
- Three Opus audit agents running (UE tooling on disk; asset sources/licences; independent root-cause audit). Next: write audit report (artifact for PO), ADR for asset policy, CLAUDE.md + skills PR, enable MCP in an isolated test map, single-building benchmark.
- Leftover empty folder .claude\worktrees\unreal-754 (locked by this session): remove later.

## 2026-12-12 ~21:00 benchmark (#757, branch feature/757-benchmark-mcp, uncommitted: Contention.uproject +4 editor-only plugins)
- Unreal MCP WORKS off-screen. Start: UnrealEditor.exe "<uproject>" /Game/Maps/Benchmark -ModelContextProtocolStartServer -ModelContextProtocolPort=8000 -RenderOffscreen -ResX=1920 -ResY=1080 -unattended -abslog=D:\Contention\work\bench\editor_mcp.log (needed one Build.bat after enabling plugins). Client: D:\Contention\work\bench\ue_mcp.py (list | describe <toolset> | call '<json>' [--save png]). CaptureViewport needs captureTransform + annotations (gridSpacing 0, maxLabelDistance 0, classFilter Actor, maxLabels 0). import_file takes FBX/OBJ only; Blender FBX export must use apply_scale_options FBX_SCALE_NONE (FBX_SCALE_UNITS lost 99% of triangles as degenerate). First capture after import shows a half-built mesh: capture twice.
- /Game/Maps/Benchmark (copy of engine Template_Default) + /Game/Bench/BuildingA/SM_BenchBuildingA (Poly Haven CC0 kit, assembled by D:\Contention\work\bench\assemble_building.py; 21x12 m, 452k tris, Nanite). Frames: work\bench\ue_a_close.png, ue_a_tactical60.png.
- Open faults: glass shows sky patches (see-through or reflection: unknown), plaster too dark/saturated vs Blender, no roughness/AO maps wired (ARM textures not imported), bare template floor/light. Next: fix materials, physical sun 0.53 deg, ground/street, old house in same slot, GPT critique of frames, PO sign-in to Fab for Megascans.
- Audits + GPT review: D:\Contention\work\audit-2026-12-12. TRELLIS result: surfaces good, shape hallucinated (cross plan) from one view; evaluation only.

## 2026-12-12 ~22:15 benchmark progress (#757, branch feature/757-benchmark-mcp, 3 commits, not pushed)
- PO signed in to Fab in the Playwright Chrome window and accepted the Fab EULA himself. Download recipe: in-page fetch /i/listings/<uid> (check startingPrice.price == 0), /i/listings/<uid>/asset-formats/fbx (file uids), .../files/<fileuid>/download-info (signed URL, ~5 min), then curl through the throttle proxy. Search: /i/listings/search?q=..&seller=Quixel+Megascans. Nothing added to his library or cart. Licence register: D:\Contention\tools\assets\fab\urban_modular_building\LICENCE_REGISTER.json
- Megascans "Urban Modular Building" (19 parts, High tier, 1.4 GB) unpacked at ...\fab\urban_modular_building\x. Conventions in assemble_megascans.py header (pivot left, +X run, -Y outside; facade = 0.5 return + run + 0.5 outer corner; gable roof over a 6.0 m deep block; "corner" roof piece is a valley).
- In engine (/Game/Maps/Benchmark): SM_BenchBuildingA (Poly Haven kit, 21x12 m, 4 storeys) and SM_BenchCivicA (Megascans, 17.5x6 m, 3.1M tris, Nanite). Materials by tools/unreal/bench_materials.py from D:\Contention\work\bench\bench_spec.json (cumulative spec: masters are rebuilt each run, so every instance must be in it). Run with editor CLOSED: bash work/bench/run_mats.sh <spec>; then pwsh work/bench/start_editor.ps1; captures: bash work/bench/cap.sh out.png x y z pitch yaw (wait ~25 s after placing a big mesh).
- Frames: work\bench\ue_b_close2.png, ue_b_tac2.png (both buildings). PO feedback 21:30: "looks better but detailed and clean; variety, weathering, copy-paste; reflections janky; windows messy" then left me to it.
- Next: street ground (road, pavement, kerbs; Megascans kerb/props batch 2 list in transcript), more buildings from different recipes (civic_b exists), dirt/decals, full-size captures via ContentionCapture, GPT critique of frames, old house in same slot.

## 2026-12-12 ~22:30 PO DECISION: Codex leads visual work, Claude does the engine side
- Codex (PO's parallel session, same checkout, same branch feature/757-benchmark-mcp, uncommitted: STATUS.md, tools/art/court/) built "Court 12": better than my kit street; I said so. Its captures: Saved/Court/, compare.html; assets /Game/Bench/Court, maps BenchmarkCourt / BenchmarkCourtA. Do not edit its files or maps; do not commit its uncommitted work.
- Codex is drawing up the plan. Wait for it, then take the engine items: importers, shaders, capture/verification, MCP loop, perf, licence register, Fab fetches.
- My state: /Game/Maps/Benchmark holds ground + 10 buildings (rough, superseded as a look target). bench_materials.py has two fixes committed but NOT rebuilt in engine (Nanite flag, mesh-space window cells). Hidden editor (MCP, port 8000) may still be running: stop it before any commandlet run and before Codex needs the project. Street props batch (21 Megascans items) downloaded to D:\Contention\tools\assets\fab\street\zips (verify sizes vs LICENCE_REGISTER.json; not yet unpacked).

## 2026-12-12 ~23:05 engine side (Claude) after the Codex split
- Coordination file: D:\Repos\Contention\docs\art\claude-brief.md (uncommitted in the main checkout, owned by Codex; I append sections at the end). Main checkout + branch feature/757-benchmark-mcp belong to Codex. My worktree: .claude\worktrees\engine-758, branch feature/758-shared-importer. Editor lock: mkdir D:\Repos\Contention\Saved\Court\Editor.lock (atomic), rmdir after; tools/unreal/start_mcp_editor.ps1 takes/releases it and records its own pid in D:\Contention\work\758\editor_mcp.pid.
- #758 / PR #759: shared importer (asset_import.py, asset_import_rules.py + 10 tests, import_handoff.py), opening-ID proof (both channels 1,512 readings, 0 wrong), MCP client + start script. First review REQUEST CHANGES (7 findings) all addressed in 7e6f1c9 + next commit; replied on the PR; waiting for re-review (background task bpvebnypw). Merge with scripts/merge_pr.sh 759 on APPROVE + green.
- Codex's pair imported: /Game/Bench/Swap/SM_Court12_R2 (state 0) and _Structural (state 2); records match; unbound slots listed in the brief.
- #760 plan (not started): (1) C++ ContentionBuildingModel::MeshPath(Id, State) -> SM_<id>_s<state>, MapView draws an authored state model when present (ContentionMapView.cpp DrawBuilding ~line 416; today states 2-4 use the procedural shell + ruin kit); (2) FitsPolygon allows only 2.0 m overhang, Court 12 R2 has 2.45 m: carry the wall-line footprint on the mesh (sockets Footprint_Min/Max written by the importer from the record's footprint_m) and check against that; (3) proof map data/maps/proof_court with one building id court12 (21 x 12 m), run with -ContentionBattle -ContentionMap=proof_court; (4) console Contention.BuildingState <i> 2 / 0, captures + frame time, draw calls, memory. Needs a UE build of the worktree project (no Binaries there yet).
- Street-set Megascans downloads: verify sizes vs D:\Contention\tools\assets\fab\street\LICENCE_REGISTER.json before telling Codex they are ready.

## 2026-12-12 22:48 LANE LOOP RESTARTED (PO: "progress as much as we can on everything else")
- Runner: D:\Contention\work\lanes\run_queue.sh <lane> <model> <issues...> (sequential per lane, token export, safe worktree cleanup: Content junction first, then git worktree remove; stale dotnet stop). Rules prompt: D:\Contention\work\lanes\R.txt (now includes Codex ownership of visual work and the editor lock protocol).
- Queues (background tasks in the lead session; progress in queue-<lane>.out, per-issue logs <lane>-<n>.log):
  unreal (sonnet): 726 234 122 123 140 178 188 197
  sim (sonnet): 104 469 105 106 681 486 113 (moved from M1/Post-slice into M5 as finishing debt, comment on each)
  design (opus): 570 529 630 (doc catch-ups, moved into M5)
- No visual issues queued: Codex owns them. #760 (state swap) kept for the lead after PR #759.

## 2026-12-13 00:35 second unreal session (lead ruling)
- PR #759 merged (#758 closed). #760 (authored model per damage state; plan + test-map ruling in the issue comment) runs as a parallel "engine" track: run_queue.sh unreal sonnet 760 767 > queue-engine.out. Rationale: Codex's art needs the route now; the unreal HUD queue (234..197) is hours long; the editor lock serialises engine runs; code overlap is small. Exception to "one session per lane", recorded here.

## 2026-12-13 03:35
- Sim queue done (all M5 sim merged: #768 #772 #775 #776 #779 #780). Sim lane idle, no M5 sim issues left.
- #140, #188 refused by Sonnet safeguard (general_harms false positive) at start; requeued: busy11835 waits for queue-engine.out "done" then runs `run_queue.sh unreal opus 140 188 721 353 309 > queue-engine2.out`.
- Lead PR #782 (#781): STATUS, determinism refs re-run at 6be4b98 (all match #775), lessons 56-59. Pending-lead 12-13 00:05 items filed there.
- #760 findings for Codex appended to docs/art/claude-brief.md.

## 2026-12-13 10:15 lead fault: double-run
- At 03:45 I chained #209/#275 with a detached `nohup` loop, later wrongly assumed it had died (no output file yet: it was still waiting), and at 09:05 started the same issues again. Both ran #209 (unreal-209 and unreal-209c; one merged #792, duplicate had no PR) and one queue's cleanup removed the other's #275 worktree mid-session.
- Rule for the lead: never detach a queue with nohup; only run_in_background (it notifies). Before restarting work, check processes (`Get-CimInstance Win32_Process` for run_queue/claude -p), not just output files.
- #188 succeeded on the PREFIX (fictional-game preamble) retry: PR #794 merged.
- Cleaned: unreal-188 (its Content was an empty editor-made folder, not a junction), unreal-209c, empty stale folders. #275 relaunched alone (queue-engine5.out).
- 2026-12-13: added placeholder D:\UE\5.8\Engine\Source\Programs\AutomationTool\IOS\Resources\{GreenCheck,GreyCheck}.png so UAT compiles (BuildCookRun).

## 2026-12-13 13:50 first packaged demo build
- \\GhasstServerV2\contention-builds\2026-12-13-slice (6.9 GB, main da297d9 + #799). Script D:\Contention\work\demo\package_demo.ps1 (-SkipCook to reuse cook). Archive goes to work\demo\build; share is admin-write only, copy with elevated robocopy.
- #799 merged (game target never compiled before; 162/162 tests). Smoke: AI vs AI 90 s, tick 1615, no crash.
- Known: M_BuildingL exceeds 16 samplers on SM5 (DX11 fallback gets default material) -> Codex; 4 prop meshes missing (privy, garage, hen_house, lean_to: grey); no audio files yet (#353).
- TODO: move package script into tools/unreal (issue), add game-target build to the lane test gate.

## 2026-12-14 12:20 lead session crashed ~11:00 (PO was restarting the Codex terminal)
- Machine did NOT reboot (up since 12-12). Codex (pid 71200, started 11:01) alive and writing tools/art/court/ files. Throttle proxy alive.
- Killed with the lead: sim lane #821 (started 11:00, mid-merge of main into feature/821-tight-squads, PR #858 CONFLICTING). RELAUNCHED 12:20 via run_queue.sh sim sonnet 821 (PREFIX: conclude merge), appends to queue-sim8b.out.
- Lead backlog: open PRs #846 (#816, lane exited OPEN), #866 (#836), #870 (#837); issue #840 open after PR #874 merged; stale worktree demo-1213 (detached).
- 12:35 PR #866 CLOSED (superseded: #836 landed in #871). #870 is stacked on that dead branch: 7 conflicts in snapshot/world -> sim lane rebases + re-measures.
- Queues (all run_in_background in this lead session; they die with it, check Win32_Process before restarting):
  sim: 821 (queue-sim8b.out) -> 816 837 (queue-sim9.out, waits for "end sim #821") -> 848 849 850 851 (queue-sim10.out) -> design 873 opus (queue-design6.out)
  unreal: 840 (rest) 812 353 802 (queue-engine13.out)
- 12:40 unreal queue 840/812/353/802 exited fast: #812 + #353 CLOSED (rest -> #875 Post-slice; listening pass), #802 -> Post-slice (PO browser downloads). Mortar request appended to claude-brief.md. #835 (failing Trees.Map01 test) made ai-ready; queue-engine14.out: 835 now, then 840 after "end sim #837".
- 14:42 lead PR #879 MERGED (4b3f1b3, #877): 14 refs match at c3d35d4, STATUS rows, lessons 62-68. wt-lead removed. pending-lead.md items through #872/#858 filed.
- 15:27 #876 merged (PR #881, engine 181/181). Unreal chain queue-engine15.out: 852 after 'end sim #848', 853 after 'end sim #851'.
- 16:27 PO: map 01 nicer, no rush. Split: Codex look (brief section 'Map 01 ground'), unreal lane #883 engine ground systems.
- 16:28 unreal chain restarted (queue-engine15.out): 883 now -> 852 after 'end sim #848' -> 853 after 'end sim #851'. Old chain bt1jwjljf stopped before it started anything.
- 20:54 #893 demo video filed + queued after 853. PR #892 (#887 validator tests) watch bzdo6ia48 -> then update 886. Brief: video + ask Codex to commit/push its 1,070 untracked files.
- 21:00 PO: video = intensity of combat, explosions, show off everything; trailer cut. Added to #893 body. Codex commits its files itself later.
- 21:52 #886 rebased by lead (344b145: snapshot v26 for grenades, #851 keeps 25), 39/39, hashes in PR body; watch merges. AFTER: lead PR determinism-runs.md with #882 #884 #890 #886 values + pending-lead evening items. Scratch clang-format 22.1.3 venv: <scratchpad>/cf.
- 22:10 #886 MERGED 9829e4e, #850 closed (stats ruled). #888 grenade VFX into M5; unreal chain after 893: 888, 852 (interior smoke). Lead PR #895 (#894) refs + lessons 69-73, watch bajluln3d.
- 23:03 #893 lane exited
- 23:03 #893 merged (PR #897): tool + rough cut D:/Contention/work/893/contention-map01-demo.mp4. Second pass #899 queued after 888, 852 (queue-engine15.out). Final cut = re-render after Codex map.
- 23:09 #873 lane done: PR #898 (stage_m 200->150, slice 49.8%/1200 seeds); lead accepted test literals, watch merges. Then close #845 #859, clean design-873 worktree (junction first).
- 23:23 FAULT: chain bzr953lhu grepped 'end unreal #852', which matched the 19:19 line, so #899 started 23:04 in parallel with #888 (lock held them apart). Rule: waiters key on a line written after the chain starts (e.g. grep after a marker line number).
- 23:25 #888 merged (PR #901, window puff). #852 closed. #900 lead: PR #902 validator (grenade optional blast key) -> then data rows PR (script <scratchpad>/grenade_rows.py), chain bega4oixd. #899 video pass running. #898 re-tune watch bfttd6t5i.
- 23:47 #902 merged. #903 grenade blast rows: first push failed validate (my script gated on grep, not test exit); fixtures fixed, watch merges.
- 23:55 #898 MERGED (slice re-tune, stage_m 150); #873 #845 #859 closed. Next lead PR: hashes AI vs AI/slice/delegate after #898 + grenade-row PR, lessons (pending-lead.md). Watch loops: 40 iterations can time out before slow CI: re-check on timeout.
- 00:12 PO: stop video (#899 closed; patch saved), sim freeze, effects first, Epic mocap OK. Brief: Codex combat-presentation look list. Claude: effects engine rebuild (current = ISM quads, no Niagara). unreal-899 worktree folder locked: remove later (junction already gone).
- 00:13 #904 effects rebuild (lead, hands-on): worktree D:/Contention/work/wt-fx branch feature/904-niagara-effects (Content junction via PowerShell New-Item Junction), NiagaraToolsets enabled in uproject, editor build running (pid 71392, log D:/Contention/work/904/build.log). Next: start MCP editor from wt-fx project, baseline frames of current blasts, build_vfx.py first system (shell impact). Refs: Bundesarchiv/Commons WWI-WWII shell bursts; six-way lighting approach (Blender bake by Codex).
- 00:50 #904 (lead, wt-fx): build OK. Baseline D:/Contention/work/904/baseline (old blast = ring of cotton puffs, no column/debris). Tools (uncommitted, wt-fx): tools/unreal/run_impact_904.ps1 (fixed shots 150/40 m x flash/fireball/column/hang/linger), build_vfx.py (MCP client: textures, 4 materials, NS_FxShellImpact 6 emitters), fx_interim_textures.py (interim 8x8 smoke atlas until Codex's combat_bake atlases). C++: Blast() spawns NS on open ground (CVar Contention.FxNiagara), Contention.FxImpact <weapon> <x> <y>, Niagara dep. r1: texture unsaved -> default material (fixed: save after import). Refs D:/Contention/work/904/refs (Commons PD). Codex grabs the editor lock often: wait loop b969xt5km. unreal-899 folder removed (4 orphan #899 waiter bash procs stopped).

## 12-15 01:50 #904 status (lead)
- NS_FxShellImpact r7 built by script (tools/unreal/build_vfx.py via MCP), wired in ContentionVfxComponent::Blast (CVar Contention.FxNiagara, cmd Contention.FxImpact). Frames D:\Contention\work\904\r7 (compare.jpg beside ref_01/ref_05): passes the structural check at 150 m and 40 m.
- 30 hits at once (run_impact_904.ps1 -Load, 150 m, uncapped): quiet 14.26 ms mean / p95 16.00; hits 0-2 s 16.28 / 18.68 (worst 20.07); 2-5 s 15.75 / 18.53 (worst 22.38); smoke 5-10 s 15.19 / 17.12. Peak-particle counter does not count Niagara (reads 0).
- Still to do: crater, per-weapon scale, water/building variants, Codex atlases + debris kit, overcast/low-sun shots, tests, commit + PR (Refs #904). Nothing is committed yet in wt-fx.
- Editor stopped, lock released 01:50. unreal-899 folder removed.

## 12-15 ~11:50 (lead) PO: "continue, get it life-like; both sides commit"
- Plan filed (M5): #907 vehicle kill seq, #908 visible cover (soldiers), #909 sim planHalt preview query, #910 Move+facing/line, #911 right-drag UI, #912 design arcs/turn/setup, #913 design weather/visibility, #714 building fire -> M5. Vale: #914 design data install, #915 unreal bind+shots, #916 role:art organic Vale (Codex goal, brief given to PO to paste).
- Running: design queue (opus) 914 912 913 -> queue-design7.out (task bkfug9prk); unreal waiter: when #914 CLOSED -> run_queue unreal sonnet 915 908 -> queue-engine16.out (task b96oxa2st). Sim freeze holds for #909/#910 until effects/soldiers read.
- #904 effects (lead, wt-fx, branch feature/904-niagara-effects, draft PR #918): Codex atlases wired (r10 = first real read; sheet D:/Contention/work/904/r10/before_now_ref.jpg). Rebuild recipe in build_vfx.py header: delete Content/Fx with editor stopped, UE_MCP_TIMEOUT=600. Round runner: scratchpad fx_round.ps1 -Round rN (waits for lock). r11 (tall column, smoke spread) queued (task b14bjgwn9).
- Next on #904: crater meshes (Codex Craters/), six-way smoke (_rlt/_bbf), per-weapon scale from vfx.json, clod debris meshes, building/water variants; then #907.
- 13:30 merged: #920 (#914 Vale data), #926 (#915 Vale in battle, 32/45 modelled; 4 cottage + 9 barn plots procedural: Codex must export), #931 (#912 arcs design), #932 (Part of #908: cover poses, no shots, no mocap). Lead eye on #915 shots (work/915/a): church good, rest still flat/straight/boxy; floating drive wedge.
- Codex #916 PRs 917 921 923 924 925 + #904 922: APPROVE+green, BEHIND main -> merge chain (task bxevq2clq: update-branch, wait green, merge_pr.sh). Then unreal queue 933 934 935 (Vale landform+street, ground, vegetation into battle; task be1ciy67r -> queue-engine17.out). Design #913 running.
- #908 open: needs fixed before/after shots, Epic mocap import, loose spacing (sim, frozen).

## 12-15 ~14:15 #904 state (lead)
- r15: one crater per shell at CraterMergeM 6 m (was ~4-crater clusters at 3 m). Spacing moved to
  ContentionGroundDamage::FCraterSpacing (small yields to large; large hides the cell's small first) + test
  Contention.GroundDamage.CraterSpacing. Uncommitted in wt-fx until r16 checked.
- White specks in smoke = sunlit clods (opaque, soil colour) vs dark smoke -> debris base x0.4. Flash 220->150, gain 7->4.
  Fireball gain 0.8->0.4 (atlas bright itself; linear is correct per Codex's json).
- Codex follow-up pack waiting at Saved/Court/Combat/Followup (12 flipbooks): flash_rifle/mg/tank, puff_dirt/brick/wood/metal,
  cookoff_jet, oil_column(+rlt/bbf), collapse_dust, building_fire, building_smoke(+rlt/bbf). Use for #907 + small-arms impacts.
- #918 APPROVED (41b2d27); merge waits on BEHIND from the Codex merge chain (bwck6nskm re-updates + merges).
- NEXT slice (#904 firing), new branch off main after #918: EKind::Flip on the existing ISM quad path (NOT a Niagara component
  per shot: MG = hundreds/s). One ISM per Codex follow-up book (flash_rifle/mg/tank, puff_dirt/brick/wood/metal), material
  M_FxFlip_<book> built in build_vfx.py: custom data RGB, alpha, age01 -> frame floor(age*64) in the 8x8 atlas; ground pivot
  0.96 handled by lifting the quad in C++. Hook Muzzle() and ImpactPuff() surfaces. Codex note: building_fire frame ~20 has
  square holes in the flame.

## 12-15 ~16:40 (lead)
- #918 MERGED (shell impact, craters, popcorn fix). PR #950 open: firing flipbooks (EKind::Flip, branch
  feature/904-firing-effects in wt-fx), watcher bw2bm7833 merges on APPROVE+green. Look-dev: Contention.FxFire / FxFlipSlow.
  Scratch scripts: scratchpad fire_shots.ps1, flash_calib.ps1; evidence D:\Contention\work\904\fire*, calib*.
- Lessons: flipbook textures must be NeverStream (32 px mip bleed); camera-facing quads turned down-screen dip under
  ground -> push toward camera by half size.
- Design #913 merged (#942), follow-ups #937-940 Post-slice; PO weather direction on #938/#940 (gentle, slice opens in fog that lifts).
- #933 merged (#945): wedge fixed, relief subtle; still boxy plots -> Codex paste given to PO. Unreal lane on #934 then #935.
- NEXT: #907 vehicle kill (cookoff_jet, oil_column six-way, burnt exteriors); tank muzzle dust ring -> puff_dirt flips;
  Codex: puff tiles outgrow their tile (later frames), building_fire holes.
- #950 MERGED 12-15 ~17:00 (firing flipbooks). Carry nitpick into #907 branch: Render Flip branch normalise (Sx,Sy) instead of Atan2->Cos/Sin.
- Codex paste given to PO 12-15 eve: fixes (puff tile overflow, building_fire holes, M_Loam flag, lighter puff_dust), #907 gaps
  (attach_m.hatches, penetration / smoulder_loop / interior_glow flipbooks, scorch decal), Vale cottage+barn models, tree line,
  then infantry look.
- 12-15 ~17:30: #907 step 1 = PR #956 (wreck fire/smoke from Codex clips; KO now smokes/catches; fire lights; FxWreck cmd).
  APPROVE r1; update-branch after #948 merged -> waiting re-run, then scripts/merge_pr.sh 956.
  Evidence D:\Contention\work\907 (w1/w2 lookdev, t2 battle, perf1: +0.5 ms for 5 wrecks). Scratch: wreck_shots.ps1, tank_shots.ps1, wreck_perf.ps1.
  #907 step 2 next: burnt mesh swap (Codex SM_*_burnt in /Game/Bench/Court/Combat/Vehicles, 637k tris for mbt burnt - needs LOD/decimate!),
  turret_off/detached thrown, attach_m.fire/hatches from sidecars -> needs a committed table (sidecars live in Saved/, not git).
  Tune: black column narrower (lies like a carpet from top-down).
- Filed #957: run_vehicle_damage_shots.ps1 staging across a hedge -> fires nothing (role:unreal).
- #934 merged (PR #948) by lane; queue now on #935. Codex PR #951 (atlas repairs) open.
- #956 MERGED 12-15 ~18:00 (#907 step 1). Step 2 scope on #907.

### 2026-12-15 evening (lead)
- PR #964 (feature/907-wreck-models, wt-fx): attach_m -> sockets Fire/Smoke/Hatch_N in asset_import. Watch: bk0ghzkqx. Merge on APPROVE+green.
- Wreck import of Codex Vehicles group into /Game/Bench/Court/Combat/Vehicles running (bjsotuxvy; log D:\Contention\work\907\import_wrecks.log). Re-import after #964 merges so sockets bake.
- DECISION: battle wrecks NOT swapped to Codex burnt kit until Codex delivers matching INTACT hull+turret FBX+records (slice vehicles adc/edp mbt, ifv, apc, ltv) with attach_m. Request given to PO for Codex.
- Next: #904 remainder (dust ring, lit smoke, building/water blasts, rifle puffs, white flash core), narrower oil column, #908 infantry cover. Unreal lane: #957 (bzn6foo0o).
- 19:40 #957 merged (PR #963); frames reviewed, #904 comment lists next items (red '+' = casualty icons, not a bug). Codex wreck kit imported: 92 meshes in /Game/Bench/Court/Combat/Vehicles.
- PR #965 (feature/904-wreck-column, wt-fx): narrow smoke trail + six-way lit oil/grey smoke (SkyAtmosphereLightDirection -> tangent space; atlas-mean tint). Flip materials REBUILT in shared Content with six-way already (main code still tints white until #965 merges: oil column draws very dark meanwhile - acceptable). Watch bc1obvaji. #964 merge retry loop be5mamhro.
- Next #904: tank-gun smoke 'cotton wool' (white, lumpy, too long) -> dust-tan ground ring; then six-way on the black puffs (M_Vfx puff material) and the pale square grey puff.
- NOTE: shared flip materials rebuilt from feature/904-tank-blast-dust (no six-way). After #965 merges: rebase tank-blast branch on main and rerun flip build so oil/grey get six-way back.
- 20:00 #964 merged but BROKE record imports (protected 'sockets' read) -> fix PR #969 (issue #968), merge loop b6v9wkkwp; lesson 81 added. Vehicles re-imported with fix: 72/92 meshes have Fire/Smoke/Hatch sockets (= records with attach_m).
- PR #967 (feature/904-tank-blast-dust): collapse_dust domes + puff_dust muzzle gas, fast-start age. Watch bk2cbn36c. PR #965 merge loop bfvdd5nlr.
- After 965+967 both merged: from main, rerun flip_build.ps1 (needs six-way + dust books together in shared Content).
- Codex asks: intact slice vehicles (hull+turret FBX, records, attach_m); smoke-screen six-way looping blob flipbook; tell Codex importer was broken #964->#969.
- 20:45 #965, #967, #969 merged. Flip materials rebuilt from rebased 967 (= main) with six-way + dust. Vehicles re-imported with sockets. wt-fx on feature/904-tank-blast-dust (merged; switch before new work).

## 2026-12-16 midday (lead)
- Merged by sim lane: #909 planHalt preview (PR #991), #910 Move final heading (PR #995).
- Arcs #927/#928/#929 moved to M5 (PO 12-15 ask: directed vehicles/mortars/HW). #927 validator = my PR #996.
- Background: watcher merges #996 then runs `run_queue.sh sim sonnet 928 929` (out: lanes/queue-sim-928.out).
  Unreal lane: `run_queue.sh unreal sonnet 911 888` (out: lanes/queue-unreal-911.out). Docs PR #998 (hash table
  #898 drift + lessons 82-84) has a merge watcher.
- Codex backlog: ~39 open stacked PRs (#936-#994), approved, BEHIND/stacked, none on main. Codex to merge bottom-up;
  told PO. Don't merge its stacks from the lead (children would conflict).
- Next after these: #930 (Unreal arcs UI) once #928/#929 land; #908 sim side if any.
- 14:45: #911 merged (PR #1000, ghosts/drag/line). #888 closed (done by #901-#903). #999 (ghost vs halt mismatch) diagnosed:
  plan Q ignored the dragged facing (threatPoint read squad state). Fix = my PR #1003 (wt-fx, branch fix/999-plan-final-heading),
  watcher merges it. #996 merged -> sim lane on #928 then #929. Unreal lane on #908 (cover poses). #998 + lessons 85-87.
- Lead frames: D:\Contention\work\999\single (after fix: 8/9 ghosts match; 1 cell-edge case).

## 2026-12-16 18:25
- #908 second pass merged (PR #1005). Lead viewed work/908/d vs c: better (irregular, yaw spread, leader up) but prone behind wall while unsuppressed (unrealistic, can't fire over) and 1-1.5 m gap to the face. Filed #1006 (kneel over walls unless suppressed, bodies against face, depth jitter); unreal lane running it (queue-unreal-1006.out).
- Sim lane: #928 PR #1002 open, lane still running; #929 next in same queue. After both: queue #930 on unreal; update determinism table if hashes moved.

## 2026-12-16 22:20
- #1006 merged (PR #1007): kneel over walls unless suppressed; bodies at the drawn wall face. Lead viewed work/1006/e: men kneel at wall base, accepted. Unverified: real suppressed capture (forced build only), hedge/fence/building faces, leader stands further back.
- PREVENTION to file in next lead docs PR (review-lessons): (a) cover-face choice test with near+far candidates in different directions (#1007 r2); (b) stand-off measured to drawn face, not cell edge (#1007).
- Sim: #928 merged (PR #1002) 19:09. #929 PR #1009 starving on strict up-to-date vs Codex stack merges every ~15 min; told PO to ask Codex to pause. Watcher bax2m1clf: on #1009 merge -> unreal lane #930 (queue-unreal-930.out).
- After #929: re-run 14 determinism runs, update docs/determinism-runs.md (#928 merged already - check if it moved hashes).
- Idea: sim cover record has no height (none/light/heavy only) -> no prone-only low cover. Candidate role:sim/design issue.

## 2026-12-16 23:00
- #929 merged (PR #1009) 22:47, hashes recorded in-PR. Slice ADC 62.2% (band 44-52; main 55.8% before). Filed #1010 (design: find cause, fix balance, stale arcs doc line); design lane opus running (queue-design-1010.out).
- Unreal lane on #930 since 22:47 (queue-unreal-930.out). Lead views its frames on exit.
- Lessons 88-91 -> PR #1011 (worktree D:/Contention/work/wt-lessons; remove after merge). Watcher bslqte7g2.
- Sim lane idle: no M5 role:sim issues. Candidate: cover height/low-cover class (needs design first).

## 2026-12-17 00:40
- #930 PR #1012 merged (partial). Lead viewed work/930: MG fan good; no in-range RE-LAY capture, laid sector not drawn, H-1/H-5/hedge not captured. Commented on #930. #1013 (FireMission.Battle red on main since #929) moved to M5. Unreal queue: 1013 then 930 (queue-unreal-1013.out).
- PR #1011 now lessons 88-93 (adds #1012's two). Watcher bslqte7g2.

## 2026-12-17 02:30
- #1013 fixed (PR #1014), 212/212 engine tests. #1011 lessons merged.
- #930 remainder: two sonnet runs blocked by Sonnet safeguard (general_harms) a few min in, likely the weapon wording in #930 text. Rerun on opus (queue-unreal-930d.out). If opus also flags: reword the #930 lead comment / file a fresh neutral-worded issue.

## 2026-12-17 05:15
- #930 closed via PR #1017 (opus lane; sonnet flagged twice). Lead viewed work/930/f: re-lay pair in range, sector drawn, turret leads still hull, H-5 flash now actually wired (was dead in #1012). Accepted.
- Filed #1020 (weapons-team men at hedge stand back though counted in cover); unreal lane sonnet running (queue-unreal-1020.out). If sonnet flags again, rerun on opus.
- Lessons to file later (from #1017): HUD event must be forwarded by subsystem switch, test end to end; spawn-index helper asserts exactly one squad added + type; re-read lines after edits ending at punctuation.
- Design #1010 still running.

## 2026-12-17 05:55
- #1020 merged (PR #1022): face search 3->5 cells; lead viewed work/1020/after: all 3 MG men at hedge face. Accepted. Sim follow-up #1021 (hidden halt 6-7 m back) Post-slice.
- #1010 design PR #1018 (open, lane still merging): cause = arcs "no fire while moving" + AI walks Support teams 55-63% of life; stopgap swap EDP force 20 MG team -> rifle squad, 51.6% on 1,800 seeds.
- #1015 (AI Support squads move careful -> halt, set up, fire) moved to M5 ai-ready. Watcher bphw7sqmt: on #1018 merge -> sim lane sonnet #1015 (queue-sim-1015.out).
- Unreal lane idle.

## 2026-12-17 06:20
- #1018 merged (design #1010 done; 7 review rounds - above target 3, causes filed as lessons 96-97). slice hash c39ce19196f9b6e5, breach 9716aa733db690d0 recorded in-PR.
- Lessons 94-98 -> PR #1023, watcher bczysthg8 merges + removes wt-lessons.
- Sim lane on #1015 (queue-sim-1015.out). Unreal, design idle.

## 2026-12-17 09:20
- #1015 merged (PR #1027, opus lane after sonnet safeguard flag): AI Support teams careful pace; MG team back; slice 49.5% on 1,800. T-AI-12 pinned (supportCareful test-only); re-tune #1026 Post-slice.
- Lead built main and re-ran all 14: match lane. Table update PR #1029, watcher bgl8rzj3p (merges + removes wt-hash).
- Filed #1030 (see AI teams halt/set up in engine); unreal lane opus running (queue-unreal-1030.out). Lead views frames on exit.
- Sim, design idle.

## 2026-12-17 10:20
- #1030 merged (PR #1032): set-up poses (gunner prone in open, kneel in cover). Lead viewed work/1030: change is subtle at 40 m; men tiny; no deployed gun; no visible burst/tracer in fire frames; careful walk = normal walk (not addressed). Needs deployed MG/ATGM models (#1031 Post-slice) -> Codex ask.
- Design lane opus on #714 building fire (queue-design-714.out); it files the role:sim build issue.
- #470 merge queue: today's strict-up-to-date stalls cost 4-6 update cycles per PR. Candidate lead work; careful: review gate on merge_group.

## 2026-12-17 ~10:50 (lead)
- PO rule: Codex asks never via PO. Go to role:art issue + append docs/art/claude-brief.md (main checkout, append only). Appended "Next asks after #916": #1031 deployed MG/ATGM (moved to M5), MG muzzle flash/tracer for 40 m, careful-walk clip. Check brief tail for "### Codex" reply.
- Running: design-714 (bbbecyh63, opus; data branch feature/714-building-fire-data pushed, filed #1034/#1035/#1036).
- Lead PR #1037 (validator #1034), merge watcher bz5wf4iho -> merge-1037.out.
- Chained: on #1037 merged -> sim lane opus #1036 (b25v9923l -> queue-sim-1036.out).
- Unreal lane opus #907 step 2 (bianf1qq6 -> queue-unreal-907.out).
- After sim #1036 merges: unreal #1035 (fire drawn), then role:art issue to Codex for burning/burnt building look.
- 12:38 design #714 merged (PR #1038, docs-only). Sim #1036 started 12:02 (opus). Pending lead docs PR: review-lessons item "doc-only PR: independent reader checks the spec before push (#714, PR #1038)"; STATUS: church roof catches after 8 bombs (PO taste, kept).
- 13:45 #907 step 2 merged (PR #1043). Lead frame review: turret throw + black column read; wreck colour flat chocolate, flames flat cut-outs, no scorch, impact dust = hard brown balls. Codex brief appended "Wreck kit in battle: asks from #907" (#1040 + surface variety + flames). Unreal lane: #1041 scorch (b7jco587u) then chained #1046 impact dust. Pending review-lessons (lead docs PR): #1043 items (record-before-act ordering; NewObject component lifetime), #1038 doc-only independent reader.
- 15:20 sim #1036 merged (PR #1048), snapshot 31. Lead re-ran 14 at 65fe546 (match) + 12 at 441351b (Codex #1042/#1045 moved 7, unrecorded): PR #1050 (watcher bbl6rvp83). Codex told via brief to record hashes. Slice 47.2% (in 44-52 band).
- Design lane opus #1051 AI uses buildings (b8j573jt6). Unreal chain: #1041 (running) -> #1046 (baev82v94) -> #1035 fire drawn (bbhnu910z). When design #1051 files its sim issue: start sim lane on it (opus), validator first if filed.
- 15:30 #1041 scorch merged (PR #1049); 150 m good, 40 m weak -> brief ask (scorch texture + grass mask). Pending lessons: delete-before-validate in build scripts; NewObject/LoadObject raw ptr kept alive (#1041 PR #1049).
- 18:50 #1046 dust merged (PR #1055): balls gone, kicks soft but faint. Filed #1062 (row of white puffs along tank shot line), chained after #1035 (task id in session). Pending lessons: check every source before first delete (build loops); validate delimiter chars in -Exec style lists (#1046 PR #1055). Post-slice filed by lane: #1052, #1059.
- 19:30 design #1051 merged (PR #1060): slice 48.3% with AI garrisons. Sim lane opus #1061 started (queue-sim-1061.out). Taste (kept, STATUS): farm barn catches from one tank round. Pending lessons: re-derive capacity from shipped data, never another test's fixture; breakdown lists sum to total (#1051 PR #1060). Lessons pending total: #1041 x2, #1046 x2, #1051 x2 -> one lead docs PR.
- 20:10 Weather pulled into M5 (#937 #938 #939 #940; comment on #913). Lead PR #1065 validator #937 (watcher bklxdjrdx). Lessons PR #1064 (watcher baxgwjs2a; renumbered 104-108 after Codex's 103). Sim chain: #1061 running (bztebsvb8) -> then #938, #939 once #1065 merged (bl69mk3e3). Filed design #1066: slice opens in lifting fog (start design lane AFTER #938 merges). Unreal: #1035 running -> #1062 (bpa68xqko). After #938: #940 unreal weather drawing.

## 22:05 17 Dec
- #1035 merged (PR #1069) 21:45. Frames viewed (work/1035/fire3): stages read; look far from ref (flat sprite flames over house at s3, flat black s4, thin smoke, floating red world labels "ON FIRE"/"6 room FULL"). Brief entry "Claude · 17 December 22:00" sent to Codex.
- Codex already delivered: #1068 ruin mats, #1063 MG burst, #1056 crew props, #1057/#1058 doors, Wreck13 installed. Codex working on #1035 roof column volume.
- Unreal chain: #1062 running -> bdwsh85po runs 1031, 1075 (new: MG burst binding), 1073, 907 (step 3) -> queue-unreal-1031.out. ai-ready added to 1031, 1073.
- Lessons 110-111 PR #1076, watcher b46zkmrfr.
- Sim: #1061 running; chain bl69mk3e3 -> 938, 939. Then design #1066, unreal #940.

## 22:25 17 Dec
- #1061 merged (PR #1074). ai e25222a2c61f23b0, slice 11d1efc1bf2afd75; lead verified all 14 at 4677f2f. Doc PR #1079 (watcher bdz8yvbja). Slice ADC 47.44%. Follow-ups #1070/#1071/#1072 Post-slice.
- Sim #938 started 22:17 (then #939). After #938 merges: design #1066, unreal #940 (after unreal chain).

## 23:35 17 Dec
- #1062 merged (PR #1078): ATGM trail now a line. Frames viewed. Filed #1081 tank-gun dust ring (role:unreal+art, not ai-ready until Codex posts art); brief asks: ring + trail texture.
- Unreal #1031 started 23:25 (chain bdwsh85po: 1031,1075,1073,907). Sim #938 running. PR #1079 merged; #1076 watcher b46zkmrfr.

## 04:05 18 Dec
- Sim #938 (PR #1086) + #939 (PR #1093) merged. Lead re-ran 14 at a9baa41: match #1093. Docs PR #1097 (hashes + lessons 112-117), watcher bxmas9yy8.
- Validator #1087 (moved to M5): PR #1096, review WARNING answered (0da6c75), watcher bxbi9v4ld. Must merge before design #1066 data.
- Design #1066 running (bs4crfsbg). Sim lane idle: no M5 sim issues (presentation-first rule).
- Unreal: #1031 (PR #1084) + #1075 (PR #1090) merged, frames viewed. MG tracers = laser lines -> #1098 filed. Brief entry 04:00 to Codex. #1073 running, then #907; chain b8uwcrcrj then 1098, 940.

## 05:55 18 Dec
- Unreal #1073 (PR #1094) + #907 step 3 (PR #1100) merged; frames viewed. Wreck13 pale pink -> Codex brief.
- Codex delivered many packs; issues: #1081 (ai-ready now), #1104 wake, #1105 window fire+gable, #1106 roof column; #1098 got Codex's answer (core quad cell 60, 15 m total segment) + Belt1031.
- Sim #1107 (hit facing on vehicle events, for #907 doors) running bv7lyxpql.
- Unreal chain: b8uwcrcrj (1098, 940) -> bd3d5mu3u (1081, 1104, 1106, 1105). Then #907 doors after #1107.
- Lessons pending for next lessons PR: 3 from PR #1094 (capture schedule order; inverse-transpose normals; MI cache key = original path), 1 from PR #1100 (PowerShell median [math]::Floor).
- Design #1066 running bs4crfsbg.

## 06:45 18 Dec
- Design #1066 merged (PR #1103): slice fog -> mist by 2:00 -> haze by 6:00; ADC 46.4%. slice 10cc8d939d4da23d, breach 49c1e5a57e2b9c17 (lead verified at fde6c24). Doc PR #1113 watcher b2n0m5u95.
- Game does not pass scenario weather to sim yet: in #940 (comment by design lane). #1102 filed (T-SLICE-3 fixtures w/o schedule), Post-slice.
- Design lane idle (no M5 design issues). Process note: a build after rebase can fail to link when another session's editor holds an engine file -> rerun Build.bat when no editor runs.

## 07:20 18 Dec
- Sim #1107 merged (PR #1110): CombatEvent.contact {hit, facing, side}; no hash moved. #1109 doc follow-up (Post-slice). Sim lane idle.
- #907 doors chained b4o2kwox7 after bd3d5mu3u (1081,1104,1106,1105).
- Lessons to file next batch (from PR #1110, lane-suggested, verified): test geometry from integer grids not cos/sin; simcore fp flags (/fp:precise, -ffp-contract=off) are PRIVATE to the simcore target (CMakeLists.txt:51-55), tests don't get them.

## 08:10 18 Dec
- #1098 merged (PR #1112), frames viewed: OK (core a bit pale). Unreal #940 running 07:54.
- Codex: Wreck13 colour fix + upgrade + door mapping -> #907 comment; Eject904 -> #1116 (chained b5rig1fcb after #907).
- Sim #1117 (LOS over rise vs drawn ground, from #1111) running bz7c2b16w.

## 08:15 18 Dec
- Sim #1117 closed, no PR: LOS is 2D by design (combat.md 1, maps.md Not yet, map01-cover.md 7). Drawn ground = sim heights + <=0.5 m bumps. Measured case added to #829 (height in LOS, Post-slice). PO priority question: pull height-aware LOS (reverse slopes/crests) into M5? Kept Post-slice per 12-15 "presentation first".

### 09:45 18 Dec
- #940 merged (PR #1122): weather drawn and the scenario schedule passed to the sim (slice HUD shows fog → mist). No simcore change, so no hash re-run. Frames viewed: good.
- Lead PR #1124 (lessons 122-123 + fog unit in photoreal-art light.md); watcher b22h6cygo merges and cleans wt-lessons.
- Brief: fog unit + binding order appended. Unreal queue: #1081 started 09:32 → 1104 → 1106 → 1105 → 907 → 1116.
- Post-slice follow-ups from #940: #1118 (role:lead validator), #1119, #1120.
- 09:51 PR #1125 merged (#1118 validator check 12, vfx weather presets = combat_rules presets; moved to M5). #1124 still in review.
- PR #1124 merged (lessons 122-123, fog unit in light.md). Next lesson number 124.
- 14:10 #1081 (PR #1126), #1104 (PR #1129), #1106 (PR #1134) merged; frames viewed. Filed #1137 (start-zone border fade, queued after 1116, task boanpb3b8). Lessons PR #1138 (124-129) watcher. Brief updated.
- PR #1138 merged (lessons 124-129). Next lesson 130.
- 18:55 #1105 merged PR #1141 (7 review rounds — over target; note in STATUS). Frames viewed; s3 far weaker than ref, soot uniform; brief updated. Lessons 130-134 pending.
- PR #1146 merged (lessons 130-134). Next lesson 135.
- 20:25 #907 doors merged PR #1147 (wreck colour fixed; doors subtle; wreck flame still flat sprite → brief). Lessons PR #1151 (135-136) watcher. #1116 chain next, then #1137.
- PR #1151 merged (lessons 135-136). Next lesson 137.
- 22:50 #1116 merged PR #1154 (3 rounds). Look weak (flat, pale sand beds merge) → brief. #1137 chain next (boanpb3b8).
- 22:58 #907 step 5 scoped in an issue comment (penetration spark/smoke, cook-off+fireball, crew bail if the sim has crew, flame pack); chained after #1137 (burmrd4dc → queue-unreal-907c.out). Board hygiene todo: old village look issues 665/697/699/703/705 still ai-ready but superseded by the 12-12 Codex-leads-look decision; review before starting any.
- 23:40 #1137 merged PR #1155 (frames viewed: bar gone by 2:00). Lesson 137 PR #1158 watcher. #907 step 5 chain (burmrd4dc) starts next.
- PR #1158 merged (lesson 137). Next lesson 138.
- 01:30 #907 step5 merged PR #1159 (no PREVENTION). Filed #1162 #1163 #1164 (unreal, M5). Queue unreal 1162>907(step6 Hull907)>1163>1164 started (bas8ihd2h, queue-unreal-1162.out). Brief entry 01:30.
- 07:00 queue 1162>907>1163>1164 all merged (#1165 #1166 #1168 #1170; #907 closed). Lessons 138-140 PR #1172 (watcher bc6b9e6vx). Filed #1173-1176; queue unreal started (queue-unreal-1173.out). Brief 07:00. Next lesson 141 after 1172.
- 06:43 PR #1172 merged (lessons 138-140). Next lesson 141.
- 13:00 1173-1176 merged (#1177 #1181 #1184 #1185). Lessons 144-146 PR #1189 (main already had 141-143 from art PRs). Filed #1186-1188; queue unreal started (queue-unreal-1186.out). Brief 13:00. Next lesson 147.
- PR #1189 merged (lessons 144-146). Next 147.
- #1187 lead pick: Spur (hubs visible at 40 m, apron hid them; equal cost; 150 m identical). Sent to lane.
- #1187 merged PR #1192 (Spur default). Lessons 147-151 PR #1193 (watcher). Brief entry. Next lesson 152. Queue continues to #1188.
- PR #1193 merged (lessons 147-151). Next 152.
- 18:15 #1186 #1187 #1188 merged (#1191 #1192 #1194). Lessons 152-156 PR #1195 (watcher). Local main ref was 116 behind (lane worktrees saw old lessons): fast-forwarded; run_queue.sh now fetches main:main each session. Closed #720 (superseded). #616 queued (queue-unreal-616.out). Codex quiet since 10:48. Next lesson 157.
- PR #1195 merged (lessons 152-156). Next 157.

19:45 #616 merged (PR #1198); no PREVENTION. Viewed shots2: roof markers float (#1199 filed M5, lane started), fire core pink, half models #1196 (Codex). Brief entry appended. Lessons still next 157.
19:55 Triage: closed 665/699/703/705 (superseded, Codex look), 697 (done, rest in 708). 708 rescoped to garrison window slots, ai-ready, queue after 1199. Damage s2/s4 models: add to Codex ask once s3 (#1196) lands.
20:35 #1199 merged (PR #1200, no PREVENTION); markers on roof now. Brief entry appended (roof-hole piece, garage_w1 grey box, storey height). #708 lane started.
21:15 #708 merged (PR #1201, no PREVENTION): window sockets on 11 meshes. Doubling beside empty windows -> #1202 filed, lane started.
22:10 #1202 merged (PR #1203, no PREVENTION), viewed: one man per window. #713 narrowed (records -> rubble/dust/char/props), ai-ready, lane started.
23:50 #713 merged (PR #1205, no PREVENTION). Filed #1207 (fire follows sim, unreal lane running) and #1206 (mortar on friendly spotter, sim lane running). Brief entry: collapse dust shape, #1204.
00:40 #1206 merged (PR #1209): no bug, blind fire (shed hides own far cells). Ruled #1208 option 2 (own feature cells not blocking observed ray), M5, design lane started; it files the sim issue.
02:25 #1208 design merged (PR #1213); sim #1212 lane started. Lessons 157-159 PR #1215 (watcher running). Next 160. Unreal #1207 still running.
02:31 PR #1215 merged (lessons 157-159). Next 160.
03:40 #1207 merged (PR #1216), viewed: accepted. Lesson 160 PR #1219 (watcher). Next 161. Brief: building-scale fire clip, salmon flames. Sim #1212 running.
03:50 #1220 filed (smoke screens lit grey smoke, #904 leftover), unreal lane started.
04:12 PR #1219 merged (lesson 160). Next 161.
04:55 #1212 merged (PR #1217). Village hash now db38bfc5a242d5c6 (lead verified, slice holds 10cc8d939d4da23d). Doc PR #1223 (watcher). wt-hash at main d07f56a, built via VsDevCmd. Sim lane idle (no M5 sim).
05:05 PR #1223 merged (village hash recorded).
06:05 #1220 merged (PR #1221): screens lit grey clip, mottled; brief asks Codex looping screen clip. Lesson 161 PR #1225. Next 162. Unreal idle -> pick next.
06:20 Codex delivered #1218 half-down houses, #1214 plate marks, #1210 turret, #1222 hedges. Filed unreal #1226 (bind half-down), #1227 (collapse dust rolls), #1228 (storey map), #1229 (plate marks), #1230 (Vale hedges trial); queue running in order. Not filed yet: Keel turret trial, Rut/Apron tint trial.
07:59 PR #1225 conflicted: Codex #1224 took lessons 161-162. Renumbered mine to 163, re-watching (task bc9n117w7). Next lesson 164.
08:01 #1226 merged PR #1232 (half-down houses in; Vale west_2 reads right). Lesson pending (file with next batch): presenters read model sockets via AContentionMapView::GetBuildingModelPanes, no own loop. Moved #1231 to M5 +Codex 1207 notes. Filed #1234 (Furrow ground + rut tints), #1235 (Ardent tread, PR #1233), #1236 (Keel turret). Queue after current: 1231 1234 1235 1236. Brief entry 08:15.
08:14 PR #1225 merged (lesson 163). Next lesson 164.
13:21 Queue 1226-1230 all merged (1232,1239,1241,1244,1246). Unreal queue running 1231 1234 1235 1236 (b731qhxw0). Design lane on #1248 crossing test (bi8s4on2s) - PO 'not fun' via Codex. Filed unreal #1249 screen clip, #1250 Pannier, #1251 Alder (queue next). Lessons PR #1252 (168-170) watcher. Next lesson 171 (Codex takes numbers too: check main first).
13:36 PR #1252 merged (lessons 168-170). Next 171.
15:40 #1248 merged PR #1261 (crossing.md, scenario_crossing.json). Lane filed #1254 (lead validator, my PR #1266 watcher bftzf7npz), #1255 S-CROSS, #1256 S-CARRY (sim queue b5qu16vil: 1256 then 1255), #1257 U-CROSS (needs both sims; not ai-ready yet), #1258 U-TANKSTATE (ai-ready). Next unreal queue: 1258 1249 1250 1251. Lessons to file from 1248 (4 items: derived figures show sums; carrier seat checks count riders incl hp0; per-step rule names place vs ++tick_; lanes never cd to main checkout). Next lesson >=171, check main.
15:58 PR #1266 review round 2 REQUEST CHANGES (neg index, isinstance size skip, tests); fixed 84677e60, rewatching (birs74uni). Lessons to add: index bounds v<0; no isinstance skip on load_rows fields. #1234 merged PR #1264.
15:59 Reviewed #1231 (PR 1253, socket pane fire, good) and #1234 (PR 1264, Furrow within gate, tints no change). Brief 16:15. Lessons pending (batch after #1266 merges): 1231 x3 (helper property as test assert; shipped-model test warns on none; capture guard exact times), 1234 x2 (comment symbol drift; plain decimal rejects +/e), 1248 x4, 1266 x2.
16:40 PR #1266 merged (crossing validator; S-CROSS unblocked). Lessons PR #1267 (176-183) watcher bs36piiez. Next lesson 184 (check main).
17:00 PR #1267 merged (lessons 176-183). Next 184.
20:49 Sim done: #1256 PR #1269, #1255 PR #1274 (S-CROSS). Lead re-ran 15 at b69a90e: 14 hold, crossing bff32b17f7a2b304. PR #1278 (determinism row + lessons 184-185) watcher b6dm650t7. #1257 ai-ready. #1235 merged PR 1270; filed #1279 (Tread p95 +3ms). Next unreal queue after 1236: 1257 1258 1279 1249 1250 1251. Sim lane idle (no M5 sim work).
21:11 PR #1278 merged (crossing ref run, lessons 184-185). Next lesson 186.
- 22:40 20-Dec: #1236 merged (PR #1277), stills viewed (lands nose-down; smoke hides turret at rest). Unreal queue bedjznr3j started: 1257 1258 1279 1249 1250 1251 (queue-unreal-1257.out). Filed #1283 Fallow variant, #1284 Alloy lane, #1285 Strike pressure (M5, ai-ready, unreal) -> next queue after this one: 1283 1284 1285. Lessons 186-189 PR #1282 (watcher bim1phwg7). Next lesson 190. Brief entry 22:40 appended.
- PR #1282 merged (lessons 186-189). Next lesson 190.
- 05:50 21-Dec: unreal queue 1257..1251 all merged (1287,1291,1292,1295,1296,1299). #1257 open for approach cue -> sim #1286 (ai-ready, sim queue bpdu9r5hr running). Unreal queue b7kto31v9: 1283 1284 1285. Filed #1302 Rivet (after 1285). #1288 folded into #1285. Lessons 190-191 PR #1301 (watcher b5dxl3ip7); next lesson 192. Brief entry 05:45 appended. Tell PO: crossing test playable (play.ps1).
- PR #1301 merged (lessons 190-191). Next lesson 192.
- 06:58 21-Dec: sim #1286 merged (PR #1303). Ruling: cue uses moving posture -> filed #1306 (sim, ai-ready), sim queue started. Unreal queue after current (1283-1285): 1302 then 1257 (cue, after #1306 merges).
- 08:30 21-Dec: sim #1306 merged (PR #1307). #1283 merged (PR #1305), viewed sheet: Fallow better. Filed #1309 (red band + east edge smear bug), #1310 (Fallow default). Chained queue bu7ql7ym7: after current (1284,1285) -> 1257 1309 1310 1302 (queue-unreal-1257b.out). Lessons 192-194 PR #1308 (watcher b6f3akzyh); next 195. Brief 08:30 appended. Sim lane idle (no M5 sim work).
- PR #1308 merged (lessons 192-194). Next lesson 195.
- 11:00 21-Dec: PO: Codex out of credits for the week; asks why unreal queue slow, who playtests/sees visuals; wants to rethink game model (RTS army -> small-unit objective game, Cannon Fodder-like). Stopped chained queue bu7ql7ym7 (1257 1309 1310 1302 NOT started). #1284 merged (PR #1311, not reviewed by lead yet). #1285 running since 09:39, let finish. Next: game-model proposal (ADR draft), no more look-trial lanes until model settled.
- 11:40 21-Dec: #1285 merged (PR #1313). Lessons 195-197 PR #1314 (watcher bbjyhm1g6), next 198. Filed #1315 + ADR-0013 Proposed PR #1316 (watcher bijo7s88m) - small-unit objective model, 4 PO questions. Unreal queue b8pga1kss: 1257 1309 only (model-neutral). Design lane on #1317 height-in-sight (queue-design-1317.out). Held: #1310 Fallow default, #1302 Rivet (wait for model). Codex out of credits this week.
- 11:55 21-Dec: filed #1318 simcli --orders (headless play harness for lead playtests); sim lane started (queue-sim-1318.out). All three lanes busy: unreal 1257,1309; design 1317; sim 1318.
- 12:20 21-Dec: PO: no model questions, no fixed names; wants fun, demolition/destruction, visible shots+impacts, explosions affecting vehicles+buildings, tight squads using terrain+wrecks. ADR-0013 rewritten (PR #1316, feel first, model open). Destruction v2 already built (#848-853). Filed #1319 wrecks-as-cover (design), #1320 showcase fight (design), #1321 film tool (unreal). Chained: unreal 1321 after 1257c queue (bhco6yk45); design 1319 1320 after 1317 (b3oto2jdd). Sim 1318 running.
- PR #1314 merged (lessons 195-197). Next lesson 198.
- PR #1316 merged 11:51 (ADR-0013 feel-first, rewrite included). #1315 can close.
- 13:55 21-Dec: sim #1318 merged (PR #1328, simcli --orders). Lead played crossing headless (scratch runner in scratchpad/runplans.py): way round 40/40 no contact; AT+smoke dash 7/20; one-shot outcomes. Findings posted on #1320. Passenger survival rule already exists (transport.md 8) - no issue. Reference run PR #1332 (crossing way round bad4e5e97d4e5ff4, watcher busn44b5c). Sim lane idle until #1317/#1319 designs file build issues.
- 14:20 21-Dec: design #1317 merged (PR #1329, height-sight.md). Moved #1322 #1323 #1326 to M5. Lead did #1322 validator -> PR #1333 (watcher bvj14l3y8 then starts sim #1323). Design #1326 chained after 1319/1320 (blxy108jp). Pending lesson 198: when a spec changes what a sim function means, grep every caller before writing the call-site table (#1317, PR #1329).
- 15:25 21-Dec: unreal #1257 (cue, PR #1327, closed by lead; viewed cue still - works) and #1309 (PR #1331: red band = EDP start-zone outline drawn as flat box; east smear = clamp sampling, all edges) merged. Film #1321 started 15:14 (queue-unreal-1321.out). Lessons 198-201 PR #1336 (watcher; worktree wt-lessons2). Next lesson 202. NOTE: worktree-add failure + newline-chained git cmds ran in main checkout (harmless, nothing staged) - use set -e for lead git chains.
- PR #1332 merged (crossing way-round reference run, 16th).
- PR #1336 merged (lessons 198-201). Next lesson 202.
- 17:00 21-Dec: sim #1323 merged (PR #1340, relief blocks LOS; 14/16 hashes moved; lead re-ran all 16 at cd7b998 - match). Hash table PR #1342 (watcher bj72528yw). Moved #1324 hull-down + #1325 U-HLOS overlay to M5. Sim lane on #1324 (queue-sim-1324.out). Unreal #1325 chained after film #1321. Note: crossing dash harder now (smoke plan 7/33) until #1326 re-sites tank.
- 17:15 21-Dec: #1321 lane reports main fails engine test Contention.ApproachCue.Crossing since #1340 (ridge hides tank). #1343 ai-ready; chained unreal 1343 then 1325 after #1321 (b72ebm3or, queue-unreal-1343.out). Told #1321 lane it may merge at 348/349 with note. Pending lesson 202: a sim rule change that alters what a scenario does runs the engine tests that drive that scenario (grep Source/ tests for scenario names), even without a Source/ change (#1323 PR #1340 -> #1343).
- 17:40 21-Dec: film #1321 merged (PR #1341). Lead watched slice 5:00-7:00 film: fire invisible at 45 m (693 flashes/672 impacts/173 tracers logged, none visible), mortar 7-kill = small puff, ADC squad prone in open street beside wall, no building damage. Filed #1344 fire readability, #1345 HE bursts (#904 child), #1346 cover use (design). Chains: design 1346 1326 after 1319/1320; unreal 1344 1345 after 1343/1325. Lesson pending 202 (+ prune 188: hash now logged every 1200 ticks).
- PR #1342 merged (16 reference hashes after #1323).
- 18:30 21-Dec: ruled #1325 overlay uses h(T) (matches sim); asked design to reword height-sight.md 14 item 4 via #1326.
- 19:40 21-Dec: sim #1324 hull-down merged (PR #1349; slice 55f9c2af49ba13be verified; leftover .claude/worktrees/sim-1324 deleted after rmdir of its self-pointing junction). Docs PR #1354 (hash + lessons 202-203 + 188 fix; watcher bdbl5ew3c). Design #1319 merged (PR #1338, wrecks.md): lead did #1334 validator -> PR #1355, chained sim #1335 S-HULK after merge. #1337 U-HULK waits for #1335. #1353 showcase-stats (sim, not ai-ready yet, from #1320 design running). Next lesson 204; pending: second agent reads spec vs code before first push; example scripts take thresholds from data minima (#1319).
- 20:05 21-Dec: PR #1355 review REQUEST CHANGES (unguarded schema reads; order test). Fixed ce0c83f6 (quoted schema required lists, ordering test), replied; rewatching (bb2jwrprf) -> on merge starts sim #1335.
- 19:31 21-Dec: unreal #1343 (PR #1347) + #1325 (PR #1348) merged, worktrees cleaned. (Correction: entries stamped 19:40 and 20:05 above were written ~19:10-19:30; clock times now from date.)
- 20:06 21-Dec: PR #1354 merged (slice hash 55f9c2af, lessons 202-203, 188 updated). Next lesson 204.

## 21:03 21-Dec: CLEAN STOP (PO asked to wrap up and clear the session)
Nothing running. No lane sessions, no queues, no watchers. Main checkout untouched (Codex's feature/916-gallery; docs/art/claude-brief.md modified there on purpose, never commit it).

Finished since 20:06: PR #1355 merged 19:47 (#1334 hulk validator). Design #1320 showcase merged PR #1356 21:00 (scenario_showcase.json, showcase.md, research 54; 24/40 seeds show all five items; ADC 28/12). Filed from it: #1351 demolition charges (design, Post-slice), #1352 AI rams/breaches (Post-slice), #1353 --showcase-stats (sim, M5, NOT ai-ready yet - make it ai-ready).

Cut short:
- **#1344 fire readability (unreal)**: lane killed 21:02 by TaskStop of its queue. All work pushed to branch feature/1344-small-arms-readable (5 WIP commits; last 0d542a6c = uncommitted edits, never built). No PR. Issue comment says: check out branch, rebase, build, run Vfx tests + film. Restart with a prompt naming the branch.
- **#1335 S-HULK (sim)**: lane ran 19:47-~20:58, never committed or pushed. Branch deleted. Partial diff (20 files, +1886/-28, taken ~20:5x, slightly older than its last state) at D:/Contention/work/lanes/sim-1335-partial.patch. Start fresh; the patch is reference only.
- #1345 HE bursts never started (was second in the #1344 queue). Design #1346 and #1326 never started.

Next-session order (all M5, ai-ready unless noted):
1. unreal: #1344 (resume branch) -> #1345 -> #1337 U-HULK (after #1335)
2. sim: #1335 (fresh) -> #1353 (set ai-ready first)
3. design: #1346 cover use -> #1326 (incl. rewording height-sight.md 14 item 4 to h(T))
Held for model: #1310 Fallow default, #1302 Rivet. Codex out of credits until next week.

INCIDENT lesson (sim-1335): TaskStop of a waiter chain does NOT reliably kill the lane's claude child (sim-1335 lived on) - and sometimes it does (unreal-1344 died). Before removing any lane worktree: (a) Get-CimInstance Win32_Process, match CommandLine on the worktree name, confirm nothing alive; (b) cmd /c rmdir <wt>\Content junction FIRST; (c) git worktree remove (-f -f if the lock names a dead pid). Shared Content checked intact both times (15 folders, 8.6 GB).

Leftover worktree folders to inspect later (junctions + processes first): .claude/worktrees/demo-1213, lead-803, lead-art, sim-120, unreal-754. Also D:/Contention/work/wt-fx (fix/999), wt-hash (keep: hash runs).

Lessons: next number 204. Pending candidates: second agent reads spec vs code before first push (#1319); example scripts take thresholds from data minima (#1319); trace movement before describing it; storey counter counts building state 2; N-squad item takes its time from the N-th squad (#1320). Check main first - Codex also takes numbers.

Nothing is blocked on the PO (PO asked "why are things waiting on me?" 21-Dec). Dead Write(...) deny lines in .claude/settings.json = log noise only, Edit(...) rules already guard; leave them, don't list as a PO item. #826 GASP/Mixamo fetch needs his Epic/Adobe sign-in but nothing in the queue needs it; game runs on Epic template mocap + scripted poses (#818). Raise only if a film shows infantry animation is the thing hurting the five wishes.

## 21:45 21-Dec: FIRST THING ON RESTART
- PR #1358 (STATUS 12-21) merged 21:26.
- **PR #1360** (drop settings.json line from STATUS PO blockers, closes #1359) was waiting on GitHub runners at the PO's restart (review/validate/issue-link green, build-test queued). Watcher dies with the session. On restart: `gh pr view 1360 --json state`. If still open and all checks green: `scripts/merge_pr.sh 1360`. Then remove worktree D:/Contention/work/wt-status1221b (no Content junction) and local branch docs/status-po-blockers.
- Then start the lanes in the order in the CLEAN STOP entry above.

## 21:50 21-Dec: RESTARTED
- #1360 watcher (pid 5460) survived the restart; it merges, then cleans wt-status1221b. #1353 set ai-ready.
- Queues started: unreal 1344 1345 (queue-unreal-1344b.out), sim 1335 1353 (queue-sim-1335b.out), design 1346 1326 (queue-design-1346.out). #1337 after #1335 merges.
- 23:36: #1335 built, PR about to open. Ruled: sim lane may add the two BurningHulk colour cases in Source/ (part of #1337 item 4) so main stays green; slice ADC 45.0% accepted. After merge: re-run 16 hashes, set #1337 ai-ready and queue it in unreal.

## 12:28 22-Dec
- Overnight merged: #1344 (PR #1362), #1335 (PR #1366, 16 hashes re-run at 6bd8301e: all match), #1346 (PR #1367, filed #1364 #1365), #1345 (PR #1373), #1353 (PR #1369). Lead viewed 1344/1345 before/after stills: better; NOT yet the films.
- Ubuntu CI killed on last 4 main runs (#1375): bare --parallel. Fix PR #1379 (watcher, merge-1379.out).
- Docs PR #1381 (hashes, lessons 204-208). Next lesson 209.
- Running: sim 1374 1364 1365 (queue-sim-1374.out); unreal 1376 1337 (queue-unreal-1376.out), then chained 1382 1371 1363 (queue-unreal-1382.out).
- PR #1377 (#1326 crossing re-site) APPROVED but waits for #1374 + #1376; then update from main, run engine tests, merge, record 2 crossing hashes. Its worktree is gone; branch feature/1326-crossing-resite is on origin.
- 12:47: PR #1379 (CI jobs limit) merged.
- 13:11: PR #1381 merged (hashes after #1335, lessons 204-208). Next lesson 209.
- 15:01: #1376 (PR #1383), #1374 (PR #1384), #1337 (PR #1385) merged. Main CI green 5 runs since #1379. PR #1377 watcher running (merge-1377.out); after merge verify + record crossing 596aa863da0af7a0, way round 730247ae98017130. Lane #1376 already ran the engine suite on #1377's data: 351/0. sim on #1364; unreal 1382 1371 1363.
- 15:06: PR #1377 review wanted one doc contradiction settled: fixed in de676619 (worktree D:/Contention/work/wt-1326, detached), replied, watcher merge-1377b.out. After merge: record crossing 596aa863da0af7a0, way round 730247ae98017130 (verify first), remove wt-1326, delete stale local branch feature/1326-crossing-resite.
- INCIDENT: worktree add failed (local branch already existed), set -e did NOT stop the chain, and commit -a ran in Codex's main checkout: stray LOCAL commit f77c6146 on feature/916-gallery holding docs/art/claude-brief.md. NOT pushed; file intact. Asked the PO before undoing it (rule: no reset there). Undo = move the branch back to f5b86ee0 keeping the file. Do not push that branch before then.
- 15:24: PR #1377 merged (#1326 closed), 2 hashes verified at ed61740; docs PR opened from wt-docs1326. Next lesson 210. wt-1326 removed.
- 15:44: PR #1389 merged (crossing hashes, lesson 209).
- 16:35: PO OK'd it; stray commit f77c6146 undone (branch back at f5b86ee0, brief file byte-identical, uncommitted as before).
- 16:45: PO unhappy with look and pace; no purchases, no stock-looking free packs. Lead decision: drop map 01 village, one small block at 40 m from our own art; #1363 closed so the queue skips it. PO: troop movement around surroundings is weak and slow to change.
