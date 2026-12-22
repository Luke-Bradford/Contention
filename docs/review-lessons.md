# Review lessons

*Checks that reviews keep finding. Read your diff against this list before the first push (CLAUDE.md
"Workflow"). Lanes now report a review's `[PREVENTION]` items in the PR description, and the lead files them
here, because lanes racing on this file caused conflicts. CLAUDE.md is updated to match once the PO is
back. The lead prunes this to one screen, grouped by theme; the PR in brackets is where a lesson came from.*

Seeded from 2026-12-08 (122 PRs merged, 305 review rounds, median 2; #474).

Regrouped in #545 (old number: new item): 1: 1; 2: 4; 3: 7; 4, 5: 6; 6: 16; 7, 8, 18: 2; 9: 4; 10, 17, 11: 5;
12: 11; 13: 9; 14: 9; 15: 3; 16: 7; 19: 14. Items were merged, not dropped; the per-theme finding counts from
2026-12-08 were left out.

## Claims and docs

1. Comments, doc lines and the PR body say what the code does now. Re-read each after the last change;
   every factual claim is checked in the diff. A figure quoted from another PR is derived again from the
   code (a "300 m" may be a round 290 m) (#474, #527). Evidence the reviewer needs (a run on another OS,
   command output) goes in the PR body: the review does not read PR comments (#554). A code comment that cites
   build flags or another file quotes the lines verbatim, or is dropped: the reviewer reads only the diff (#623).
2. Every path a doc names exists (`git ls-files`), or says "arrives in #N" (#478). Recount every "N runs"
   claim, and every list of rows a PR moved, against its table (#478, #545). Renumbering a cited list keeps an
   old-to-new map (#545). When a constant changes, grep docs and the PR body for the old number (#490).
3. After re-measuring on a new main, every figure names its main and seed range. A rate states its base
   (decided games or all seeds), and a results table states what its rows include (#501, #523, #536).

## Inputs and state

4. Anything that reaches a command line, path, index or size is validated where it enters (pattern, range,
   finite, on-map). Names use `re.fullmatch(r"[A-Za-z0-9_]+", ...)`, never `str.isalnum` (#474, #487); `re.match`
   with a trailing `$` lets a trailing newline through (#582). Dict-key states are checked against the known set
   before any per-state table is indexed (#584). `s.split("_", 1)[1]` on a name is guarded by a prefix check
   (`str.partition`) (#598).
5. Parse every argument before the first long stage (#487). A tool that replaces output validates all the
   new output first, then replaces it; files another lane reads are written to a temp file then `os.replace`d (#487, #490).
   A lock is an OS file lock (`msvcrt.locking`, `fcntl.flock`), never a lock file's existence (#554).
6. A number used twice is a named constant or a data key. New sim state is in `stateHash()` and the
   snapshot round trip (#474). A snapshot block present only under some config carries an explicit presence flag
   checked on load, tested both ways; a derived structure is built under the narrowest predicate (rules enabled
   and polygon props present), not "list non-empty" (#623). A new CSV column has both a `required` entry and a `properties` entry with its
   range in the schema; if that entry is outside the diff, the PR body names its line (#560).

## Tests

7. Each new rule has a test that fails without the change. Where one check guards two limits, each limit gets
   its own test at every caller. "Optional key" means a test without the key (#474, #522, #490). Pin exact
   per-kind counts, so the PR text and the constants cannot drift apart (#591). A placement with a radius is
   tested on its whole extent against the bounds, not its centre (#591). In a seeded plan, a rejection draws no
   extra random numbers, or a test shows it moves no other piece (#582).
8. A test that claims to pin a table reads the table, not a literal copy. Generated code that mirrors a
   formula is evaluated at sample points against the formula; substring checks are not parity (#524, #538).
9. Mesh claims ("closed") are tested on topology from a pure function (#504). Segmenting a whole element:
   check full coverage and diff an unchanged-options run (#497).
10. Each symbol a new test line uses has a direct `#include`; if that include is an unchanged line, say so at the use (#540).

## Engine and tool scripts

11. Pure rules of `bpy` or `unreal` scripts live in a plain module with tests from the first push (#487, #521, #538).
    Run `python -m pyflakes tools` before the first push; `validate` runs it (#554). An editor script runs every
    plan, check and material build before its first spawn, hide or save, so a failure leaves the level as it was (#584): a
    level-mutating tool validates every input and makes its new actors before its first `destroy_actor` or
    `remove_instance` (#598). Each test file imports every stdlib module it uses; grep it (#602).
12. A script that empties and rebuilds a level asserts what it kept, by exact class and count, and logs what it
    removed: `isinstance(x, Brush)` also spares every PostProcessVolume (#521). A rebuild check compares each
    placed actor's mesh path, triangles, materials and instance count, not only counts: a swapped model lost on
    rebuild kept the counts equal (#601, found in #602). Two assets never share one asset id: an import
    overwrote the other (#602). Triangle counts come from one accessor,
    `get_static_mesh_description(0).get_triangle_count()`; `get_num_triangles` is the Nanite fallback (#602). A cleanup helper that builds a delete path from an id
    validates the id (non-empty, `[A-Za-z0-9_]+`) first: a null id emptied a shared Content folder (#608). A
    documented rebuild order lists every kit that supplies an id the level needs (#608).
13. When one option replaces others, build the result in one function that leaves them out, and test that no
    key order lets them win (#521). Two places that share a convention (sim y north = world -Y) call one
    function, and a test pins its sign (#538).

## Shell and process

14. Writing Windows paths through a shell: grep the diff for non-ASCII and `D:[^\\/]` (`\b`, `\NNN` get
    eaten) (#509). `git archive | tar` runs in bash; a PowerShell pipe is not a byte pipe (#532). After a
    chained `git checkout -b`, check `git status -sb` (#526). Python that rewrites a text file passes
    `encoding="utf-8"` to both open calls (#559).
15. Post the reply to a review before pushing the next commit; a later reply misses that round (#540). Before
    asking for a cross-lane exception, grep the target for every literal your change touches (#523). A PR
    title that names a second issue needs a `Refs #N` line for it in the body, or `verify-issue-link` fails (#555);
    so does a PR number in the title (#552 in #567 and #568): name PRs in the body only.
16. `.claude/settings.json` allow rules are a convenience, not a boundary; rely on server-side checks (#251).

## Presentation (Unreal)

17. Matching view objects to sim list entries: an entry claimed earlier in the same pass is excluded, so two
    objects never bind one entry (#575 salvo warning, #578 charge props). Check the result of every
    `SubmitOrder` before logging success or changing UI state (disarming a mode) (#578).
18. An override material on an ISM sets `used_with_instanced_static_meshes`; per-instance local space needs the
    Instance transform source. A scratch script named `inspect.py` shadows the stdlib module (#597).
19. A property set from Python does not dirty its package, and `save_loaded_asset` skips clean packages yet returns
    True: call `modify(True)`, save with `only_if_is_dirty=False`, and re-read in a fresh process. A Nanite mesh
    draws the default material unless the material has `used_with_nanite`: grep the log for `usage flag`. Frame-time
    comparisons take 3 or more repeats on the same content state; an ablation left in `Content/` spoils later runs (#621).
20. Sim: grep each new `grid->` dereference for a null guard where sibling helpers accept a null grid, or quote the
    guard; every `rebuildCostsAt` call uses the one terrain-rules object with the ruin, destruction and forest rows;
    every added `cellLine_[` read sits under a `cellsOn_` check (#631).
21. Unreal: run an editor import longer than 2 min in the background with a long timeout (a tool timeout kills the
    editor); remove a glTF kit folder through the filesystem, not `delete_directory` (it can half-delete and return
    False); a new `LoadObject` reachable from Tick or Sync* needs a cache or a tried-once flag; a C++ table copying a
    Python table gets a test that reads both. Compare every imported damage state with its Blender sheet before
    merging: "imported" is not "looks the same" (#632, #634).
22. A test fixture filtered by schema keys indexes the schema section with `[...]`, never `.get(..., fallback)`, and
    asserts `required` against `properties` (or an explicit allowed difference) (#636).
23. Sim snapshot load validates each value before storing it and returns at once (`if (!in.require(..)) return
    false`), never relying on a later `in.ok()`; a derived "drop these cells" filter (the fallen half) has a fallback
    when it could leave none and names the validator check that guarantees it (#638).
24. Unreal: swapping a static mesh on a component that already has override MIDs calls `EmptyOverrideMaterials()`
    first, or the new mesh wears the old materials (#637). A test that edits a schema in a data copy clears
    `validate.load_schema`'s cache before and after (#639).
25. A presenter that reads a sim accessor: grep the sim's construction site to confirm that input (e.g. `.buildings`)
    is passed in, not only that the accessor exists (#624). A validator test for an optional key passes with the key
    present or absent, never asserting it is missing; run it against the data lane's worktree before merging (#642).
26. A skill or guide with a summary file and references: grep every number in a summary rule (m, °, sRGB) against the
    references before pushing, and give each absolute rule its exceptions (#655).
27. A PR that turns compiler warnings into errors (or adds flags) runs the new flags on every CI compiler and on the
    Unreal build before merging, and attaches the result: the Unreal build treated shadowing as an error while
    simcore only warned, so #643 broke the Unreal build on `main` (#648).
28. Unreal presenters: a role-to-variant or enum-to-asset mapping that falls back to index 0 logs a warning; an
    added `Arts[0]`-style read has a `Num() > 0` check before it; a presenter that reads a map accessor guards
    `GetMap()` (null on the open plain) and `Data->combat` in every event case (#658, #662).
29. Python tools: `all()` over a manifest is guarded with `if manifest and` (`all([])` is True); `float(os.environ...)`
    sits in try/except ValueError so every bad value leaves through the same SystemExit; an in-place asset rebuild
    fails loudly when the asset or a dependency is missing instead of creating a new one (#658, #660).
30. Instance bookkeeping: a counter tied to an instance is paired when the instance is hidden or replaced; a skipped
    draw is not recorded as drawn; change detection that gates applying a state compares the state, never a hash; a
    swap that adds instances reuses or guards against repeats; a per-squad "remembered" set is pruned when the squad
    leaves the state, not only on the closing event (#661, #664).
31. A new vertical offset on a presented object goes into every reader of its position (muzzle, impact, cover lerp);
    after inserting a `case`, re-read the comment directly above it. A PR title names only its own issue: any other
    `#N` there fails `verify-issue-link` (#664, #657).
32. Map and design numbers: after editing a doc table that mirrors data (e.g. `buildings.md` section 3), diff every
    value against the data file and the test table before pushing; after a data change that moves a failing-test
    count, re-run the tests before quoting the count; a cell total in a doc is the net change, not the cells walked.
    No build-machine paths in repo docs. Unreal console commands null-check every `Cast<>` and component getter and
    keep cached level state per `UWorld`, not in a global (#679, #678, #687, #677).
33. Unreal drawing code: components spawned while drawing an object are tracked and destroyed at the next redraw;
    `NewObject` with a repeated name gets `MakeUniqueObjectName`; a look-dev switch redraws every state it covers; a
    skipped test logs a visible skip note; after inserting a CVar, re-read the comment above it (#688).
34. Unreal placement code: a new `FeatureIds.IsEmpty()` gate is checked for asset-specific conditions; no by-value
    loop over a large array (`for (Type X : Array)`); when a per-instance mesh is swapped, every field derived from
    it (`MeshHeightCm`) is recomputed, with a fallback where the loader can return 0 (#693).
35. Schemas: a new JSON Schema keyword (`prefixItems`) is checked against `$schema` and the validator's draft, with
    one accepted and one rejected sample in the `tools/data` tests (#701). glTF readers assert `byteStride` is absent
    or equals the element size and have a test on a small generated file (#702).
36. Skills: a tripwire built from numbers the skill itself calls unmeasured carries "provisional" in the summary
    file too; every new gate names the tool or script that checks it, or says it is checked by eye (#709).
37. Unreal: a name-to-material map is checked against the keys of the dict it indexes; no `Instances.Last()` after a
    call that may skip adding (#710).
38. Loaders: a loader that drops a malformed optional key when no validation table is present needs a World-side
    check that sees the raw state; grep `if (!wellFormed) return;` (#718).
39. Findings from one agent are checked by a second before they drive work or reach the PO: the 2026-12-11 art audit
    had 1 of 11 claims wrong and 5 partly wrong, and the first skill draft had an invented console variable (#723).
40. Save and restore: for every property saved in a restore struct, grep that the restore writes it back; a
    save-once guard covers every command that mutates the saved state, and restore never returns early before undoing
    it. Scripts that derive file names from user strings assert the names are unique (#722).
41. A documented shell capture of a Windows value strips `\r` (`tr -d '\r\n'`), exports only when non-empty, and is
    run as written before the PR: check the captured length and the command it feeds (#742).
42. A per-id spec table is indexed by the id alone, never shifted by a sub-index (`% len(table)`); consecutive identical emit/`box_side` calls are one call (#740).
43. Unreal scripts: never assign another module's attribute (`SF.DIR = ...`) without restoring it in a `finally`; find what an import made from `imported_object_paths`, never by listing the destination folder (#745).
44. A tool that writes calibrated numbers into a file (`--apply`) checks every input box lies inside the image and every ratio is finite before writing; a test feeds it a black frame (#747).
45. Every key a spec JSON carries is read by a builder or tool, and a test lists them; seeds for jitter come from stable rounded values, not truncated floats (#747).
46. Rotating backup targets are never chosen by calendar parity (`DayOfYear % 2` repeats at the year boundary), and a mirror (`/MIR`) into a rolling target writes a completion marker only after success and never overwrites the newest complete copy (#751).
47. A recursive file walk over a user tree (`EnumerateFiles`, `AllDirectories`) uses `EnumerationOptions` with `IgnoreInaccessible` and skips reparse points; order by a time written in the file, not the file's own timestamp (#751).
48. A PowerShell script that takes a value from a `python` call checks `$LASTEXITCODE` and the shape of the output before using it; a meter that divides by looked-up rows raises a message naming the place and the missing row first (#753).
49. A "negative means keep the level's" override key is checked for a legal value of 0 (aerosol, anisotropy) and says so at the key; state saved under a null guard is restored under the same guard (a default must never overwrite the level's own) (#755).
50. A tool that ships a lighting or look arm checks its own gate table before choosing what the level carries: an arm that fails a gate does not become the saved level's light; the winner is selectable and the level keeps what passed (#755).
51. A test that accepts several exception types asserts the one it claims and reaches the new guard, not an earlier failure; a length check added to a binary reader covers every `read(n)` in the same loop (one `_take` helper) (#755).
52. An importer checks what arrived against its record before anything is saved, and removes a refused new asset; "refuses" in a docstring means nothing reached the disk (#759).
53. A stop script ends only the process it started (recorded id and start time) and releases only its own lock; no `Stop-Process` by name. A readiness loop is bounded by a clock and by a per-call timeout, and reads an exit code, not a name in the output (#759).
54. A refused replacement must not leave a refused copy in the session either: check an import in a scratch location and import over the real asset only after it passes; engine "reload" calls may open dialogs headless (#759).
55. Cleanup of a temporary asset runs in a `finally` that cannot raise; a loaded asset is checked for type before it is bound or used (`load_asset` may return None or the wrong class) (#759).
56. A new tree asset in `data/maps/*/map.json` has a `Draws[]` entry in `ContentionDressing.cpp` (a test enforces it); after a map-data change, grep Unreal tests for hard-coded map coordinates (#765).
57. A comment that names a test or case quotes its exact title (grep it); a test renamed in the same PR is re-checked in every comment that cites it (#768).
58. Division by a data value: grep added lines for `/ row.` and `/ form.`; a zero is rejected by the schema or guarded in the code. A PR that relaxes an existing test threshold states in its body what regression the old threshold caught (#772).
59. A PR that widens a redraw or rebuild condition states its frame-time cost in the body; an importer that adds sockets or metadata reads them back after the save (#773).
60. Unreal code that loads data files: grep for `ProjectDir()` and give an override or a documented location; a config struct that stores a pointer to a local says in a comment that the local must outlive the struct (#778).
61. A new validator check reads only schema-required blocks with `doc["<block>"]`; an optional block is guarded with `in` / `.get`, and the docstring names which checks skip without it (#857).
62. A PR that lowers or moves a test bound links a design issue and a lead ruling that names the new value (grep the diff for changed literals in `CHECK(` lines beside comments citing the old bound); a test pinned to old data or a soak override cites its tracking issue in the comment (#846, #858).
63. CLI counts are parsed as 64-bit and capped before narrowing (`strtoull` into `uint32_t` wraps); a helper behind a capped CLI argument still bounds-checks its own input (#846).
64. After adding a CSV column, every inline bad-row loader case carries all columns, so it reaches the check it claims to test (#858).
65. Snapshot load: a tick-valued field is bounded against the saved tick, and every new flag has its invariant checked on load, each with a refusal test (#871, #872).
66. Run the pinned clang-format 22.1.3 after every edit, comments included (the system 23.x disagrees), then re-read declaration blocks so trailing `//` comments stayed on their line (#858, #871).
67. A test fixture that mirrors a sim rule picks the same soldier the rule picks (#871).
68. Bring a PR branch up to date by rebase or `gh pr update-branch`, not by merging main (the reviewer reads main's code as the PR's); branch from main, not from another open PR (verify-issue-link fails until retarget); after a rebase, re-read the PR body for stale versions and numbers (#858, #870).
69. A test that stages an under-fire reaction keeps the move target well past where fire starts, and checks the squad is still moving when the shot lands (#881).
70. A PR that adds a data row (`weapons.csv`, `units.csv` ...) runs `python -m unittest discover -s tools/data -p test_validate.py` before the first push and lists any failure with a lead issue; a guard that mutation shows unreachable is removed, not kept (#886).
71. Dedupe before any early return that changes state; check a queue's early-out guard before popping (or re-queue); a catch-up read keys on "revision moved / new sim", not on an empty delta list; packed keys bound every field width (#889, #891).
72. Two PRs that both bump the snapshot version conflict in `snapshot.h`: the one that merges second takes the next number and moves its comment and the `test_vpath.cpp` pin with it (#886).
73. Lane hygiene: check the `Content` junction (`Test-Path Content\Maps\Battle.umap`) before any editor run; multi-line edits with the Edit tool, not `perl -0pi`; never a bare `cat > file` before a heredoc in a chained command (#840, #889).
74. A lock folder is removed only by the run that created it: set an ownership flag after your own successful claim.
    A scripted camera or override ends on any player input; `LexTryParseString` is lenient, so CLI integers are checked
    digits-only and length-bounded; a caption drawn into video is checked against what fits at its font size (#897).
75. Before changing a `combat_rules.json` `ai` value, grep `simcore/tests` for it as a literal (`test_commander.cpp`
    pins designed numbers and raw file text) (#898).
76. Gate a commit on the command's own exit code, never on a grep of its output (`grep -E 'FAILED|OK'` matches the
    failure too). In the main checkout, only read (`git show`, `ls-tree`, `fetch`): never checkout, switch or reset there (#903, lead).
77. A hard-coded table mirroring data (id -> model) has a test comparing it with the data file; a test that skips when
    `Content/` is absent still asserts the one asset new to the change; a cache keyed by one id keys by the id it
    actually loads; an editor script run with `-script` has a `__main__` guard (#926). A test that could pass with
    nothing to check forces a case or asserts the scenario produced one (#932).
78. JSON numbers: a double from `TryGetNumberField` is checked finite, whole and in range before `static_cast<int32>`;
    stored into a float, the float is checked with `FMath::IsFinite` (`1e300` becomes inf); a time read from data has
    an upper cap, so nothing derived from it lasts forever (#945, #958, #956). `IsValid()` on each array element before
    `->AsNumber()`; a function indexing a cached array by grid size starts with a `Fits(Grid)` check (#945).
79. `Meshes.Num() > 0` before any modulo by a table size; thinning by a place hash includes a per-record index, so
    coincident records are decided independently (#958).
80. A range-for over `cond ? Member : TArray<T>()` copies the member into a temporary; pointers kept from it dangle
    after the loop. Branch on the condition inside the loop instead (#956, lead self-review).
81. Python that runs inside Unreal (`asset_import.py`, the `build_*` scripts) is not reached by `unittest`: run the changed
    path once in the editor (an import or a build) before the PR and quote its log line. Read sockets by name with
    `find_socket`; a mesh's socket list is protected from Python (#964 broke every record import, fixed in #968).
82. A preview or query that mirrors a sim rule (leader choice, formation resolution, cover pick) calls the same
    function as the real path, never a copy of it; test the dead-leader case (#909).
83. A diff that adds a `std::` call includes its header in that file; if the include is an unchanged line, a comment at
    the use says so (#909).
84. A PR that moves a reference hash and leaves `docs/determinism-runs.md` to the lead: the lead updates the table in
    the same session it merges, or files an issue for it (#898's three moves went unrecorded for two days).
85. When a preview mirrors an order's validity gate, both call one predicate (an `IsDragOrder` that includes the bounds
    check), never two copies (#911, PR #1000).
86. Order-time decisions read the input, not presentation state: a preview that returns early (match over, no sim) must
    not change what the release sends (#911, PR #1000).
87. A query that previews a command takes every command field that changes the outcome (a Move's final heading), and
    reads none of them from the state the command would replace; test it against a real run of that command (#999).
88. Choosing among candidate faces or targets: test a near and a far candidate in different directions, so distance
    decides and alignment alone cannot pass the test (#1006, PR #1007).
89. A stand-off against a drawn object is measured to the face as the map view draws it, not to the grid cell edge;
    check where the view places that geometry (#1006, PR #1007).
90. A test that mutates a copy of shared `DataTables` (`data.combat->arcs = ...`) says in a comment why the copy is
    deep and asserts the shared tables are unchanged afterwards (#929, PR #1009).
91. A helper called while a snapshot blob is still being validated bounds every index it reads: a failed
    `in.require` does not stop later reads (#929, PR #1009).
92. New code that indexes `members[0]` (or any `[0]`) has an `empty()`/`size()` check beside it; grep the diff for
    `\[0\]` before the first push (#930, PR #1012).
93. A PR-body claim of the form "every X is guarded/validated" is backed by a grep over the diff, run before writing
    it (#930, PR #1012).
94. When the HUD handles a new sim event, check the subsystem's event switch forwards it to the HUD queue and test
    the path end to end; #1012's re-aim flash never fired because it did not (#930, PR #1017).
95. A test helper that returns "the squad I just spawned" asserts exactly one squad was added and that it has the
    expected unit type (#930, PR #1017).
96. Before the first push of a design change, grep the doc for every count or roster figure the change makes stale:
    header, rule paragraphs, test text (#1010, PR #1018: 7 review rounds).
97. Wrap added prose to the file's line width before the first push (#1010, PR #1018).
98. A balance run on a data copy checks its seed-1 hash against the roster it means to test, so a half-edited
    worktree cannot silently stand in (#1010, PR #1018).
99. When one place records a state that another place acts on (a brew-up fate and the wreck it draws), show the
    record always comes first: grep the writers of the flag against the callers of the action (#907, PR #1043).
100. Every `NewObject<UStaticMeshComponent>` added to a view has a named place where it is destroyed when the view
     is rebuilt (#907, PR #1043).
101. A doc-only PR skips the bot review, so before its first push an independent reader checks the spec against
     the code it describes; on #714 that read found five blocking errors (#714, PR #1038).
102. For a new `ESoldierAnim`, check every switch and test clip name, fallback, rate, looping and blend
     into and out of the pose (#916, PR #1044).
103. When a temporary action changes a shared component flag, change it on entry and restore it only
     if that action changed it. Check hidden actors and early exits. Trace every destruction and replacement
     of the component and clear its restore flag with it (#916, PR #1044).
104. A build script that rebuilds several assets checks that every source file exists before its first delete, so
     a missing input cannot leave a half-deleted set (#1041, PR #1049; #1046, PR #1055).
105. Grep added `NewObject<` results and `LoadObject<` members held in non-`UPROPERTY` raw pointers and name what
     keeps each alive (#1041, PR #1049).
106. A script that joins caller-supplied strings into a delimited list validates or escapes the delimiter
     characters (#1046, PR #1055).
107. A test or spec never borrows a capacity or other derived number from another test's fixture; derive it again
     from shipped data (#1051, PR #1060).
108. A breakdown list in a doc or PR body sums to the total it states, or has an "other" entry (#1051, PR #1060).
109. Bound flood-fill neighbours on both axes and test holes touching each edge of the mask (#916, PR #1068).
110. A "last drawn" or "last built" value that gates a rebuild is stored only after the rebuild succeeds, so a failed
     or skipped build is retried next frame (#1035, PR #1069).
111. A lambda parameter or local in Unreal draw code never reuses an enclosing local's name; MSVC treats the shadow
     as an error in the editor build (#1035, PR #1069).
112. A new optional config block lists every assumption its readers make (order, no overlap) and checks each in
     `worldConfigError` with a test, even when the loaders already guarantee it (#938, PR #1086).
113. A rule checked in seconds but run on rounded ticks is checked again on the ticks; rounding each time separately
     can break it by one tick (#938, PR #1086).
114. A pass that writes cells from several overlapping sources into one list has a test that each cell is listed
     once (#939, PR #1093).
115. A uniqueness rule on a data key has a load-error test, or the PR names what already enforces it (the JSON
     parser refuses repeated keys) (#939, PR #1093).
116. A test that pins a round-half result uses binary-exact values, or asserts the floating-point product it relies
     on, checked by a run before the push (#1087, PR #1096).
117. A new `SetNum(FMath::Min(...))` or similar size call has a non-negative lower bound on its config value, or
     names where the config load clamps it (#1075, PR #1090).
118. When several camera views share one scheduled capture run, each view's camera move comes after the previous
     view's still; check the sorted schedule around each `Shot` before trusting a frame (#1073, PR #1094).
119. An outward normal taken from an instance transform uses the inverse transpose of the scale (the sign of a
     mirrored axis) and is normalised, not `TransformVectorNoScale` (#1073, PR #1094).
120. A material-instance cache whose instances copy parameters from an original material is keyed by that
     original's path, not by the path of the instance it creates (#1073, PR #1094).
121. A median computed in PowerShell uses `[math]::Floor` for the index (never `[int]`, which rounds halves to
     even), and the printed median is checked against the per-run lines before it is quoted (#907, PR #1100).
122. Test geometry for angles and facings comes from whole-number grids or exact offsets, not `std::cos`/`std::sin`
     results that sit on a threshold (#1107, PR #1110).
123. simcore's floating-point flags (`/fp:precise`, `-ffp-contract=off`) are PRIVATE to the simcore target; a PR does
     not claim that test-side maths follows them (#1107, PR #1110).
124. A new `.cpp` includes the header that owns a constant rather than copying its value with a "// see X::Y"
     comment; grep new files for `constexpr .* // .*::` before the push (#1106, PR #1134).
125. A fallback that runs after a pack or upload fails checks its own result: an empty buffer that decodes to a
     sentinel (an empty `FGround` reads as -10.24 m everywhere) clamps to a safe value or skips the draw
     (#1081, PR #1126).
126. A per-frame GPU-time meter logs "n/a" when the RHI returns no timing, never a 0 ms mean (#1081, PR #1126).
127. A counter's label names every path that increments it; check each `++` site against the label (#1081, PR #1126).
128. A PR claim about a type or value outside the diff is enforced inside the diff (a `static_assert` at the point of
     use), since the reviewer sees only the diff (#1104, PR #1129).
129. Tool scripts find the main checkout from `git rev-parse --git-common-dir`, with an environment variable to
     override it; never a default machine path (#1104, PR #1129).
130. An `FStringView` (or any view) built from a temporary, such as `Obj->GetName()` passed straight to a helper,
     dangles after the full expression; hold the `FString` in a local first (#1105, PR #1141).
131. State another object owns (a flag, a mode) is read from its owner each frame, not copied into a second
     member that can go stale (#1105, PR #1141).
132. A random index into an array filled by another function has a fallback at the point of use for the empty
     case (#1105, PR #1141).
133. Per-call state goes to a helper's constructor, not into setters on a helper object reused across calls
     (#1105, PR #1141).
134. Window and frame margins on a gable wall follow the roof lines, not a level wall top (#1105, PR #1141).
135. A presenter that consumes a new sim event shows its new path firing in a battle-run log before the PR; a count
     of 0 live hits is a bug even when the unit tests pass (#907, PR #1147).
136. Resolver tests include the exact input shape the live caller produces (such as a placeholder aim point that
     stops short of the target), not only idealised lines (#907, PR #1147).
137. A `Build*` function that can run again lists every member it owns and resets each one (arrays cleared, flags
     reset) on entry, or says in a comment why a member is kept (#1137, PR #1155).
138. An editor script that rebuilds a shared asset updates it in place; `delete_asset` is a force delete and breaks
     every material that reads it. If delete-then-build can't be avoided, build to a temp folder and swap, and
     check every reader loads after an editor restart (#1162, PR #1165; #1164, PR #1170).
139. A Python module that other setup scripts import has no import-time side effects (git subprocess, environment
     reads); do them lazily inside the function that needs them (#1164, PR #1170).
140. The reviewer sees only the diff. When a rebuttal rests on an unchanged line, bring that evidence into the diff
     (a comment beside the code); a file:line reply alone stays unverified (#1164, PR #1170).
141. Run standalone art C++ contact tests from art discovery using regenerated public tables so CI covers
     the geometry without the private delivery (#916, PR #1171).
142. Initialise comparison controls before the first shared draw, including values usually
     set by the capture loop (#916, PR #1178).
143. Test a shader gain against the complete colour and alpha expression, including
     grouping and placement relative to normalisation (#916, PR #1178).
144. After changing when a console variable is read, re-read the comment above its declaration as well as its help
     text; both describe the timing (#1173, PR #1177).
145. A test that pins a generated table checks every order tuple the generator emits against the C++ enums, not
     just one; a comment is not a check (#1174, PR #1181).
146. `Contention.FrameWindow` counts real seconds, one window at a time; an uncapped fixed-step run runs game time
     ahead, so windows set in game time can overlap. After a run, check every window label is in the log (#1174).
147. An instanced-mesh batch is updated in place each frame, writing transforms or custom data only when they
     changed; rebuilding it every frame cost +1.4 ms GPU and doubled draw calls (#1187, PR #1192).
148. Shared art is picked by an explicit key, never by `TMap` iteration order (#1187, PR #1192).
149. A cull distance that comes from the art is read every frame, not set once at creation (#1187, PR #1192).
150. A command queue fed from the console has a cap (#1187, PR #1192).
151. A batch guards on every asset it draws with (the mesh as well as the art entry) (#1187, PR #1192).
152. A new `FFrameWindow` field is reset where the window starts; grep the start for every field you add
     (#1186, PR #1191).
153. Test a delete guard against an asset you know is referenced before relying on it, and in a commandlet scan
     `/Game` into the asset registry first, or every asset looks unreferenced (#1186, PR #1191).
154. A polygon's inward direction comes from its winding (signed area), never from a probe point beside an edge,
     which lands outside a concave part or a sliver; test a sliver in both ring orders (#1188, PR #1194).
155. An editor script that writes a temporary file for an import deletes it in a `finally` that cannot raise
     (#1188, PR #1194).
156. A test that reads a number out of a script compares it as text (e.g. against `FString::SanitizeFloat`), not
     through `Atof`, which depends on the locale (#1188, PR #1194).
157. A test spec that reuses another test's setup is checked against that test's code, not its prose: positions
     in the text drift from the code (#1208, PR #1213).
158. A test that needs a narrow blocker between watcher and target places single soldiers
     (`WorldTestAccess::place`); a whole squad spreads its men about ±6 m round the blocker (#1208, PR #1213).
159. A rule keyed on which building or prop owns a cell is tested with buildings and props given as map entries;
     hand-set feature cells belong to no entry and silently skip the rule (#1208, PR #1213).
160. When an effect is scaled by a rule that returns "empty" on bad or missing input, check that the empty case
     doesn't zero effects that don't depend on that rule (#1207, PR #1216).
161. Use the same Vale map digest helper in exporters, Unreal studies and tests. Keep the historic LF pin first
     and test both checkout line endings (#916, PR #1224).
162. For optional private gallery sets test publication with missing, partial and complete media. Check the
     fallback and complete routes in the viewer as well (#916, PR #1224).
163. A presenter that bounds a shape in sim metres and draws it in world space builds both through one
     `ContentionCoords` call, with a test that maps the drawn result back to sim space (#1220, PR #1221).
164. If a volume bake uses calibrated grid spacing, check its resolution before creating any release files.
     Check the light and colour sheet order separately from the content hashes (#916, PR #1238).
165. On a failed editor import, unwind only the new assets in the private destination, material before texture.
     Verify the destination was empty before claiming any path (#916, PR #1238).
166. Validate the hit and pose before advancing a presentation recorder's sequence. Test an invalid event
     followed by a corrected event with the same number (#916, PR #1240).
167. Put a compile-and-run check for a C++ art fixture in the test directory discovered by validate.
     Check the emitted values as well as the exit code (#916, PR #1240).
168. A presenter that places things at a model's sockets reads them through the shared helper
     (`AContentionMapView::GetBuildingModelPanes`), never its own copy of the socket loop (#1226, PR #1232).
169. After any `git reset --soft` onto a newer `origin/main`, read `git status --short` before committing: a
     squash can silently revert files that main changed since the branch point (#1227, PR #1239).
170. After switching an art kit between Nanite and non-Nanite, A/B the frame time and also look at 150 m and a far
     low angle: Nanite thins foliage into broken lines unless area preservation is set (#1230, PR #1246).
171. Put `#undef NDEBUG` before all includes in an assertion-based C++ test and exercise it in a release
     build so the checks still run with the production flags (#916, PR #1247).
172. Check the platform and compiler before building a helper that produces hash-pinned art. Exercise
     its release flags in the reader test and verify output bytes separately (#916, PR #1247).
173. Check exported geometry against pins in CI. Document any cross-platform tolerance and verify exact
     delivery bytes on the import host (#916, PR #1265).
174. Test the maximum row and column of a packed shader mask, plus both overflows. Reserve seed and
     padding slots explicitly (#916, PR #1265).
175. Exercise geometry pins on both sides of rounding ties by perturbing every generated vertex
     channel within the stated tolerance (#916, PR #1265).
176. A validator that indexes a list with a data value rejects `v < 0` as well as `v >= len` (Python reads -1
     from the end), and never skips a check behind `isinstance` on a `load_rows` field: report the bad value
     (#1254, PR #1266).
177. When a shared helper replaces inline code and relies on a property the old code didn't (a unit vector, a
     sorted list), assert that property in a test in the same diff (#1231, PR #1253).
178. A test over shipped assets fails or warns when it finds none, or when an asset lacks what it checks, rather than
     logging a quiet skip (#1231, PR #1253).
179. Grep every comment that names a C++ symbol against the declarations in the diff: renamed symbols leave stale
     comments that review catches late (#1234, PR #1264).
180. A console argument meant to be a plain decimal rejects `+`, `e` and `E`: `FCString::IsNumeric` accepts a sign
     (#1234, PR #1264).
181. A design doc's derived figures (route lengths, counts worked out from runs) show their sums from the measured
     inputs, not round estimates (#1248, PR #1261).
182. A spec that adds riders or carried men to a carrier states how every existing seat check counts them,
     including men at hp 0 (#1248, PR #1261).
183. A new per-step sim rule names exactly where it runs in the tick, relative to `++tick_` and the existing steps
     (#1248, PR #1261).
184. For every new `World` member, grep `stateHash()` and `saveSnapshot()` for it in the same diff (#1255, PR #1274).
185. When adding enum values, tie each snapshot check on that enum's maximum to the config that can produce the new
     values, so a save from one mode can't load another mode's value (#1255, PR #1274).
186. A bounded LRU cache that frees entries inside a write updates any data derived from it right after that write,
     not on the next read (#1235, PR #1270).
187. A guard that relies on another file's layout quotes the line it relies on, so a change there is caught in review
     (#1235, PR #1270).
188. The game logs its sim hash every 1200 ticks (since #1321): a hash comparison for an event runs past the next
     logged tick after that event (#1236, PR #1277; updated #1321).
189. A solver that catches up in one call is checked at every caller that passes an "already landed" age, so none
     solves a whole flight in one frame (#1236, PR #1277).
190. A parser for a UE CSV profile stops at the header row repeated after the last frame, or it counts one extra
     all-zero frame (#1279, PR #1292).
191. On a large instanced component, `UpdateInstanceTransform` is not called with `bMarkRenderStateDirty=true`: in
     UE 5.8 it rebuilds the whole component and causes a GPU hitch a few frames later (#1279, PR #1292).
192. A test of a check runs it on a wrong input and asserts the refusal: a check run on a copy of its own input can
     never fail (#1283, PR #1305).
193. Regex matches are read by named groups, not numbers, so a new group can't shift the others (#1283, PR #1305).
194. When a safeguard lives in a file outside the diff, a comment at the call site names it and quotes the line, so
     the reviewer can see it (#1283, PR #1305; #1306, PR #1307).
195. When a reload path nulls a material or instance pointer, grep that function for the call that re-applies
     materials to existing components (#1284, PR #1311).
196. Every path that stands plants back up also clears their pressed state (`FTreadPlant::Brush`) (#1285, PR #1313).
197. Map extents come from the grid or field constants, never literals like 1024 (#1285, PR #1313).
198. When a spec changes what a sim function means, grep every caller (Unreal included) before writing the
     call-site table (#1317, PR #1329).
199. In a UE material script, `connect_material_expressions` takes the editor's short pin names: "Bias" for MipBias,
     "Level" for MipLevel, "UVs" for Coordinates (#1309, PR #1331).
200. A mark drawn lying on the ground uses a translucent material, not a masked dither: the dither darkens the
     ground around it (#1309, PR #1331).
201. After `gh pr update-branch --rebase` or `git reset --hard`, rebuild before any editor run, or the editor exits
     with "game module could not be found" (#1309, PR #1331).
202. A sim rule change that alters how a scenario plays runs the Unreal engine tests that drive that scenario (grep
     `Source/` tests for the scenario name), even with no `Source/` change (#1323, PR #1340, broke #1343).
203. A ground-blocks-sight test on flat ground checks nothing (the flat-map shortcut skips the walk): turn the
     shortcut off in the test and assert the walk ran (#1324, PR #1349).
204. A parallel build in CI names its job count: a bare `cmake --build --parallel` is an unlimited `make -j` with
     Makefiles, and the runner is killed once there are enough files (#1375, PR #1379).
205. Before moving a unit in a scenario, search `simcore/tests` and the `Source/` tests for its coordinates and for
     checks on what is seen from there (#1326, PR #1377, needed #1374 and #1376 first).
206. Before claiming a scripted plan beats the baseline, re-run it with several near-identical placements: one smoke
     placement crossed on 171 of 200 seeds, its neighbours on 118-121 (#1326, PR #1377).
207. A time stored by two code paths needs one stated origin (the sim's ruling or the round's arrival) (#1345, PR #1373).
208. Check ground effects on "urban" cells as well as open ground and road: village grass counts as concrete (#1345,
     PR #1373).
209. Numbers a scenario's or plan's `doc` string takes from an issue or another PR are measured before the first push,
     not listed as unconfirmed in the PR body (#1374, PR #1384).
