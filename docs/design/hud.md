# HUD and battlefield feedback (v1: #135 designed)

*The player-facing HUD of the M1 playable grey-box: what is on screen, what each piece reads from the sim,
and what the player is not allowed to see. Debug overlays (#127, `Contention.Overlay`) are separate and
unchanged: they show everything, for testing. Designed here, not built; the issues that build it are in
§12. Background, the size arithmetic and references: `docs/research/14-hud-feedback.md`. Where a rule
comes from another page it says so: orders `orders.md`, points and tickets `scenarios.md`, suppression and
spotting `combat.md`.*

Design aim: **answer four questions at a glance, in this order.** Which of my squads is in trouble? What
is each one doing? Where is the enemy, as far as my side knows? Who is winning? Everything on this page
serves one of them. **Fun first** in two places, each marked: incoming tracers from unseen shooters show a
direction (§8.3), and a contested point says someone is there (§8.4).

## 1. Terms
| Term | Meaning |
| --- | --- |
| local player | `LocalPlayer` in `[/Script/Contention.ContentionOrderSettings]` (0 = ADC on map 01). "Own" = owned by the local player; "enemy" = any other owner |
| px | pixels at the **reference viewport 1,600 × 900**. Every size scales by `viewport height / 900` (so 1080p is × 1.2) |
| icon | a squad's floating marker (§7.1), the same px size at every zoom |
| state | a squad's displayed suppression state: `OK`, `SUPPRESSED`, `PINNED`, `BROKEN` (§5.2) |
| spotted | enemy soldier `i` with `World::spottedBy(local, i)` true (`combat.md` §2.2) |
| ghost | a last-known marker for an enemy squad that is no longer spotted (§8.2) |
| faction colour | `data/factions.json` → `colour` of the owner's faction (ADC `#3B6EA5`, EDP `#A33B3B`) |
| selection green | the built `SelectedColour` of `AContentionHUD` (#94): rings, drag box, selected outlines |
| step | one sim tick (1/20 s). HUD timers below are in sim ticks when they follow the battle and in real seconds when they are pure UI (toasts, flashes) |

Status colours (one set, used everywhere; shape and text always come with them, never colour alone):

| State | Colour | Glyph above the icon |
| --- | --- | --- |
| OK | none | none |
| SUPPRESSED | yellow `#E8C547` | one downward chevron `⌄` |
| PINNED | orange `#E8862A` | two downward chevrons `⌄⌄` |
| BROKEN | red `#E0443A`, flashing 2 Hz | `!` in a red triangle |

## 2. Screen layout
```
+------------------------------------------------------------------------------------------------+
| ADC  [##############------] 287  ▼-1/2s     28:41      [##########################] 300   EDP |  top bar §9.1
|                            (F) Farm   (V) Village   (R) Ridge                                  |  point chips
|                                                                                                |
| ! Rifle Squad 2 broken: falling back     <- toasts §9.2 (max 4, newest on top)                  |
| ✓ Village captured                                                                             |
|                                                                                                |
|                       ⌄⌄                                    ◇?  (ghost, fading)                |
|                     [✕ 2]   <- own icon §7.1                                                   |
|                     ▮▮▮▮▮▮▮▯▯                 ◇✕  <- spotted enemy icon                         |
|                        \                                                                       |
|                         \ - - - - -o  move line + destination ring §7.2                         |
|                                                                                                |
| +-----------------------------------+                                                          |
| | [✕] Rifle Squad 2            ADC  |   +-----------------------------------------------------+ |
| | ▮▮▮▮▮▮▮▯▯  7/9                    |   | MOVE  FAST  CAREFUL | STOP X | FACE V | FALL BACK R | |
| | PINNED   5 pinned · 2 suppressed  |   | FIRE AT WILL Z | RETURN FIRE C | HOLD FIRE G       | |
| | Moving fast        HOLD FIRE      |   +-----------------------------------------------------+ |
| | Engaging enemy                    |          order bar §6.1                                  |
| +-----------------------------------+                                                          |
|   selection panel §5                                                                           |
+------------------------------------------------------------------------------------------------+
```
- **Top bar**: full width, 40 px tall, plus a 22 px point-chip row under the clock.
- **Toasts**: left edge, 16 px in, starting 80 px from the top; each 360 × 24 px.
- **Selection panel**: bottom left, 16 px in from the left and bottom; 300 × 120 px for one squad, at most
  396 × 132 px for small cards (§5.1, §5.4).
- **Order bar**: bottom centre, 16 px up; two rows of 32 px buttons; only shown with a selection; each row
  at most 560 px wide (§5.4).
- **Minimum screen**: aspect 16:10 (viewport width ≥ 1.6 × height, 1,440 px wide at the reference
  height); 16:9 and wider are the target. Narrower screens (4:3, 5:4) are not supported yet: the panel may
  touch the order bar. Derivation in §5.4.
- Nothing else is fixed on screen. The debug overlay text (top left, #127) draws under the top bar and is
  pushed down by 64 px when both are on.

## 3. Readability at the camera bands (#81)
From the research note §4 (16:9, FOV 50°):

| Band | Height | px / m at screen centre | A soldier | What the player reads there |
| --- | --- | --- | --- | --- |
| close | 12 m | 67 | 34 × 120 px | individual men, cover, the icon over the squad |
| tactical (start) | 90 m | 14.6 | 7 × 26 px | men and their spacing, move lines, icons |
| operational | 1,500 m | 1.13 | under 1 px | icons only: the icon *is* the squad |

Rules that follow:
1. **Icons, rings, lines and text are drawn in screen space** (canvas), the same px size at every height,
   as #94 already does for rings. Nothing on this page scales with the world.
2. All text ≥ 12 px (reference). Names 13 px, card title 15 px, clock 22 px, banner 48 px.
3. **Icons always draw**, at every band (they are small enough not to hide men at close range: the icon
   sits above the leader's head, §7.1).
4. At the operational band icons can overlap (two squads 20 m apart are 23 px apart): the declutter rule
   of §7.1 applies at every band but only bites there.

## 4. Squad identity
Squads have no names in the sim. The HUD derives a **display name** once, when the battle starts, from data
the sim already has; it is presentation state, never sent back.

- **Unit type** of a squad = `World::soldierUnitType(members[0])` (every member of a squad has the same
  type). Generic squads (`kNoUnitType`, tests and benchmarks): name `Squad <index>`.
- **Display name** = `units.csv` → `name`, plus an **ordinal** when the same owner has more than one squad
  of that unit type. Ordinals count 1, 2, 3 … in **squad index order** (= scenario `forces` order, which
  is spawn order) per owner and unit type. A type the owner has once gets no number.
- **Short label** (on the icon, 1–2 characters): the ordinal if there is one, else nothing.

Map 01, ADC (forces order): `Rifle Squad 1` … `Rifle Squad 4` (x = 200, 400, 620, 820 m, west to east),
`Weapons Team`, `Anti-Armour Team`, `Ardent`. EDP gets `Motor Rifle Squad 1` … `4` and so on, but **enemy
names are never shown** (the player does not know which enemy squad is which); enemy icons and toasts use
the class word of §9.2.

**Unit glyph** (inside the icon frame; simplified APP-6, research §2), chosen by `units.csv` → `class` and
`role`:

| Class / role | Glyph |
| --- | --- |
| infantry, role `rifle`, `recon`, `mortar`, `air_defence` (and generic squads) | `✕` (crossed lines corner to corner) |
| infantry, role `mg` | `✕` with a filled dot below the crossing |
| infantry, role `at` | `∧` (inverted V) |
| engineer | `✕` with a bar across the top |
| mbt | oval (track) |
| ifv, apc | oval with `✕` inside |
| other (truck, artillery, aa, air) | the class id's first letter, upper case |

Frame: own = rectangle, enemy = diamond (APP-6 friend/hostile). Frame fill = faction colour at 85 %
opacity, glyph and frame line white. Unknown roles fall to the class row; a role the table lacks draws the
class glyph, never nothing.

## 5. Selection panel
### 5.1 What it shows
| Selection | Panel |
| --- | --- |
| none | nothing |
| 1 squad | one **big card**, 300 × 120 px |
| 2–8 squads | **small cards**, 96 × 64 px each, 4 px apart, in squad index order, **4 per row** (§5.4) |
| 9+ squads | one **summary line per unit type**: `[✕] Rifle Squad × 5   38/45   2 pinned · 1 broken` |

Big card, top to bottom:
1. Unit glyph, display name (15 px), faction short id right-aligned (`ADC`).
2. **Strength**: infantry, one pip per member, filled = alive (≤ 12 members; more: a bar), then `living/total`.
   Vehicle (one-member squad of a driving class): an **hp bar** `soldierHp / units.csv hp`, and `NN %`.
3. **State** word in its colour (§1), then the member counts that are not OK:
   `5 pinned · 2 suppressed`. Vehicles: `—` (vehicles are not suppressible, `combat.md` §4).
4. **Order label** (§5.3) left; **fire mode** right: `FIRE AT WILL` (white), `RETURN FIRE` (yellow),
   `HOLD FIRE` (cyan).
5. `Engaging enemy` in red when the squad has a focus (§7.3); empty otherwise.

Small card: glyph + short label, strength pips (or hp bar), state glyph and colour on the card border,
and a one-word order (`Move`, `Fast`, `Careful`, `Back`, `Hold`, `Halt`, `Broken`). Left click on a small
card selects only that squad; Shift + left click removes it from the selection; double click centres the
camera on its leader.

Summary line: count, summed `living/total`, then counts of squads per non-OK state. Click selects only
the squads of that line.

Dead squads (no living member) leave the selection (built, #94) and so leave the panel.

### 5.2 Squad state (displayed)
For a squad Q, first that applies:
1. `BROKEN` if Q is broken (`combat.md` §4.4).
2. Let `n` = Q's living **suppressible** members (infantry, engineers), `p` = how many of them are pinned,
   `s` = how many are suppressed. If `n = 0` (a vehicle): `OK`.
3. `PINNED` if `2p ≥ n`.
4. `SUPPRESSED` if `2(p + s) ≥ n`.
5. `OK`.

"Half or more" so that one pinned man does not paint a whole squad pinned, but a team of two with one
pinned does. The card always lists the exact counts, so nothing is hidden.

Worked examples:
- 9 living, 5 pinned, 2 suppressed: `2 × 5 = 10 ≥ 9` → **PINNED**, card `5 pinned · 2 suppressed`.
- 8 living, 3 pinned, 1 suppressed: `6 < 8`; `2 × 4 = 8 ≥ 8` → **SUPPRESSED**.
- MG team, 3 living, 1 pinned: `2 < 3`, `2 < 3` → **OK**, card `1 pinned`.
- MG team, 2 living (one dead), 1 pinned: `2 ≥ 2` → **PINNED**.

### 5.3 Order label
First that applies (state from the `Squad` fields of `orders.md` §7):
1. broken and moving → `Broken: running`; broken and not moving → `Broken`;
2. `fallingBack` → `Falling back`;
3. `moving` → `Moving` (pace normal), `Moving fast`, `Moving careful`;
4. a `ContactHalt` event for Q (§10, new) within the last 100 steps (5 s) → `Halted: contact`;
5. halted, and a living member is walking to cover: his goal is his cover cell's centre (within 0.01 m)
   and he is more than `arriveRadius` from it → `Taking cover` (small card `Cover`; `formations.md` §11.7,
   #159, #210). A man who stayed where he halted never counts;
6. otherwise `Holding`.

Drill labels (`Contact!`, `Bounding`, `Dragging wounded`) go after rule 2: `drills.md` §10 H-2 (#820).
Cover pip and the `· N in cover` card count: `formations.md` §11.7 (#159). Garrison labels (`Entering 3/9`, `Garrisoned`, `Exiting 5 inside`) go after rule 2: `buildings.md` §13 (#201).

### 5.4 Panel size and the order bar (#170)
Small cards wrap **4 per row**, rows filled in squad index order left to right, first row on top; the
bottom row sits on the 16 px bottom margin and extra rows grow the panel upward. Card `i` (0-based) of `N`
has its top-left at

`x = 16 + (i mod 4) × 100`, `y = H − 16 − 64 − (rows − 1 − ⌊i / 4⌋) × 68`, with `rows = ⌈N / 4⌉`

(100 = card 96 + gap 4; 68 = card 64 + gap 4; `H` = screen height in reference px, 900). Example, 5
squads at 1,600 × 900: cards 0–3 at y = 752, x = 16, 116, 216, 316; card 4 at x = 16, y = 820.
Summary lines (9+ squads) are at most 396 px wide; a longer line ends in `…` (the counts are cut, never the
name).

**Why 4 per row.** In reference px, with screen width `W = viewport width × 900 / viewport height` and
order bar rows at most `B` = 560 px wide (centred, so the bar's left edge is `(W − B) / 2`), the panel's right
edge `R` must leave a 16 px gap: `(W − B) / 2 ≥ R + 16`, so `W ≥ 2R + 32 + B`.

| Panel | `R` | Needs `W` ≥ | Fits |
| --- | --- | --- | --- |
| big card (300) | 316 | 1,224 | 4:3 (1,200) no; 16:10 and wider yes |
| 4 small cards per row (396) | 412 | 1,416 | 16:10 (1,440) yes, gap 28 px; 16:9 (1,600) gap 108 px |
| 8 small cards in one row (796) | 812 | 2,216 | nothing up to 21:9 (2,100): the #138 collision |

So 4 per row is the widest panel that fits 16:10, the minimum screen (§2); two rows are 132 px tall, 12 px
more than the big card. If the order bar ever needs more than 560 px a row, shorten its labels or split a
row; do not move the panel. All of these are `ContentionHudSettings` values (`SmallCardsPerRow`=4 is built,
#168); the numbers here are the reference for them.

## 6. Orders: bar, keys, cursor
### 6.1 Order bar
Shown only while something is selected. Two rows; each button shows its key in its corner, and clicking
it does exactly what the key does (one code path).

| Row | Buttons (key) |
| --- | --- |
| 1 | `MOVE` (right click), `FAST` (double right click), `CAREFUL` (Ctrl + right click) · `STOP` (X) · `FACE` (V) · `FALL BACK` (R) |
| 2 | `FIRE AT WILL` (Z) · `RETURN FIRE` (C) · `HOLD FIRE` (G) · `SMOKE` (B; only when a selected squad has smoke, `combat.md` §6.8, #181) |

- The three move buttons are **labels, not actions** (a move needs a point): clicking one arms that pace
  for the next right click on ground, shown by the cursor (§6.3), and disarms after that click, Esc, or a
  new selection.
- `FACE` clicked arms a face order: the next left click on ground sends `Face` at that point; Esc or right
  click cancels. The V key keeps the `orders.md` behaviour (faces toward the cursor at once).
- **Fire mode buttons show the current mode**: lit when every selected squad has that mode; none lit
  when they differ (and the panel shows each squad's mode).
- `FALL BACK` is always red-outlined: it is the button the player must find in a hurry.
- With a broken squad in the selection (`orders.md` §6.2 rule B), `STOP`, `FACE` and the fire-mode buttons
  still work for the others; the broken one refuses with its `OrderDropped` flash (§7.4). No greying out:
  the refusal is the feedback.

### 6.2 Keys
All from `orders.md` §2, unchanged: **WASD pans, X stops**; Z/C/G fire modes, V face, R fall back,
Ctrl + right click careful, double right click fast. New HUD keys, in the same settings section and
checked by the same `Validate()` (no clash with camera or order keys):

| Key | Does |
| --- | --- |
| Space | centre the camera on the newest toast's location (§9.2) |
| Alt (held) | show move lines for **all** own squads, not just the selected (§7.2) |
| Esc | disarm a move pace, face or smoke from the order bar (§6.1); else clear the selection |
| B | arm smoke: the next left click on ground sends it (`combat.md` §6.8, #181) |

### 6.3 Cursor
Decided every frame from what is under it (the built picking of #94: nearest soldier within
`ClickRadiusPixels`), first that applies:

| Under the cursor | With no selection | With a selection |
| --- | --- | --- |
| own soldier | select hand; its squad's icon highlights | select hand |
| **spotted** enemy soldier | default arrow | red crosshair + `ENGAGE` |
| enemy ghost (§8.2), within 16 px of it | default arrow | dim red crosshair + `ENGAGE (last seen)` |
| ground | default arrow | move arrow; `FAST` / `CAREFUL` beside it when armed or Ctrl held; face glyph when face is armed |
| sky / nothing traced | default arrow | crossed-out arrow (the built rule drops the order) |

- **Unspotted enemy soldiers are not pickable.** A right click where one stands is a move, exactly as if
  nobody were there (else the cursor would leak the enemy's position, §8.1).
- Right click on a ghost sends `Engage(that squad)`. The sim accepts an Engage on an unspotted squad and
  applies it once spotted (`orders.md` §4.3), so this is a real order: "shoot them when you see them".
- Text beside the cursor is 12 px, 12 px right and below the hotspot.

## 7. In-world markers
### 7.1 Squad icons
One icon per own squad with a living member, and per **enemy squad with at least one spotted member**.

```
      ⌄⌄            state glyph (§1), 12 px, coloured; BROKEN flashes
    +-----+
    | ✕ 2 |         28 × 18 px frame (enemy: diamond 22 × 22 px), glyph + short label
    +-----+
   ▮▮▮▮▮▮▮▯▯        strength: 3 × 5 px pips, 1 px gaps (own only); vehicles: 28 × 4 px hp bar
```
- **Anchor**: own squad, the leader's drawn position (`AContentionBattleView::GetSoldierLocation`) + 2.5 m
  up (vehicles + 4 m), projected; the icon's bottom centre sits there. Enemy: the mean drawn position of its
  **spotted** members, same height offset.
- **Own**: frame in own faction colour, short label, strength pips, state glyph. Selected: 2 px
  selection-green outline. Hover: 1 px white outline and the display name above in 13 px.
- **Enemy**: diamond in the enemy's faction colour, glyph only (no number, no strength: the player does
  not know them), and a state glyph from §5.2 computed over its **spotted** members only (`n`, `p`, `s` over
  spotted, living, suppressible members). Seeing an enemy go to ground is the feedback that your fire works.
- **Under fire**: an own icon whose squad had a `Shot` event targeting any of its members in the last
  40 steps (2 s) gets two short white brackets either side of the frame, so the player sees which squad is
  being shot at before it is suppressed.
- **Declutter**, each frame after projecting. An icon's **box** is its frame only (28 × 18 px own,
  22 × 22 px enemy; glyphs and pips may overlap neighbours). Selected icons first, then the rest; within
  each group, sort by anchor screen y, nearest the camera (largest y) first, ties by squad index. Place each
  in turn: if its box overlaps an already placed box, move it up by its own box height + 2 px and test
  again, at most 3 moves, then place it anyway. A moved icon draws a 1 px line from its bottom centre to
  its anchor. A selected icon only moves for another selected icon.
- Off-screen own squads get no edge arrow in M1 (§11).

### 7.2 Move lines and destinations
Extends the built line from a selected moving squad's leader to its destination (#94):

| Squad | Line colour | Destination mark |
| --- | --- | --- |
| moving, pace normal | selection green | ring 5 px |
| moving, pace fast | yellow `#E8C547` | ring 5 px + `»` |
| moving, pace careful | cyan `#4FC3D9` | ring 5 px, dashed line (6 px on, 4 px off) |
| falling back (order or broken) | orange-red `#E0643A` | ring 5 px, dashed |

- Drawn for **selected** squads; with Alt held, for all own squads at 50 % opacity.
- The yellow order flash where a move was pointed (built) stays; it takes the pace colour.
- No waypoint chain: M1 has no queued orders (`orders.md` §8).
- **Face**: on a Face order, a 30 px arrow at the leader pointing along the new heading, for 2 s, selection
  green.

### 7.3 Engage line
For each selected squad with a focus (`focusSquad`, `orders.md` §4.3): a red `#E0443A` line, 1.5 px, from
its leader to the focus squad's enemy icon if it has one, else to its ghost (dashed), else none (focus on a
squad the player has never seen: no line, the card still says `Engaging enemy`). This is #122's "red line".

### 7.4 Flashes at the squad
| Trigger | Shows | Time |
| --- | --- | --- |
| `OrderDropped` for an own squad (`orders.md`) | red ring 14 px at the leader + `✕` beside the icon | 0.6 s, fading |
| `ContactHalt` (§10) | white `!` beside the icon | 1.5 s |
| `SquadBroken` (own) | the icon's broken glyph starts (it stays while broken) and a toast (§9.2) | — |

### 7.5 Capture points
As `scenarios.md` §7 (circle of `radius_m` in the owner's faction colour or grey, a ring filling `|m| / C`
in the leaning side's colour, flashing outline while contested, name above). Sizes: the circle is drawn on
the ground (world size, so it shrinks with zoom); the **name and a 16 px chip** with the point's initial
are screen space, above the circle's centre, so a point stays findable at the operational band.

## 8. Fog of war (grey-box level)
The sim decides what the side knows (`combat.md` §2.2, spotting shared by the side, 3 s memory). The HUD
shows exactly that, nothing more. On by default; `Contention.Fog 0` (console) or `-ContentionNoFog`
(command line) reveals everything for testing. Debug overlays always show everything (#127).

### 8.1 Hidden from the player
For every enemy soldier `i` that is **not** spotted by the local side this step:
- its body (mannequin or vehicle block) is not drawn;
- it is not pickable (§6.3), gets no icon, and is not counted in its squad's enemy icon;
- its `Shot` events draw no muzzle flash, and the tracer is clipped (§8.3);
- an enemy soldier that dies while not spotted leaves no body.

Own soldiers are always drawn. An enemy soldier that dies while spotted leaves its body where it fell
(the sim stops spotting the dead; the body is presentation memory).

Spotted enemies are drawn at their **live** position, including during the sim's 3 s memory after the
side loses sight (`spottedUntil`): the sim says the side still knows where they are, and the HUD follows the
sim.

### 8.2 Ghosts (last known positions)
Presentation memory, per enemy squad E, updated every step:
- if E has a spotted living member: `lastSeenPos` = mean position of those members, `lastSeenTick` = now;
  no ghost (E has its icon);
- else, if E was seen before: a **ghost** at `lastSeenPos`: E's diamond, outline only, with `?`. With
  `age = step − lastSeenTick`, its opacity is `80 % − 55 % × min(age, 1200) / 1200` (80 % just lost, 25 %
  after 60 s), and it is removed once `age ≥ 2400` (120 s);
- a ghost is removed at once when a `Kill` event kills E's last living member **while that member is
  spotted** (the player saw the squad die). Otherwise the player does not know E is gone, and the ghost
  ages out.

Worked example: an EDP rifle squad walks into a wood at step 1,000 and its last spotted member leaves the
3 s memory after step 1,060 (`lastSeenTick` = 1,060). From step 1,061 a ghost sits at the last mean
position at 80 % (age 1); at step 1,660 (age 600) it is at 52.5 %; from step 2,260 (age 1,200) at 25 %; at
step 3,460 (age 2,400) it disappears. If an ADC MG sees one of them
again at step 1,500, the ghost goes and the live icon returns at the new position.

### 8.3 Incoming fire from unseen shooters (**fun first**)
A `Shot` event whose shooter is an enemy **not** spotted by the local side draws its tracer only over the
**last 40 m** before the target (all of it if the distance is under 40 m), no muzzle flash. The player
sees fire arrive and from which direction, not from where. Shots *at* an enemy are drawn whole (the
shooter is own, and the target must be spotted for it to fire, `combat.md` §2.3).

With combat effects (#245, `combat-vfx.md` §3.4): a Shot that is not a tracer round draws a faint
"unseen streak" over the same 40 m instead, so hidden rifle fire also shows its bearing.

Realism: soldiers under fire from a hidden position get a bearing from the crack and thump, not a range.
Showing nothing would make "why is my squad pinned?" unanswerable.

### 8.4 Deliberate leaks
- **Contested point**: the flashing outline of `scenarios.md` §7 shows when an enemy soldier is on a point
  even if he is not spotted. Kept on purpose: "the meter stopped, someone is in there" is the signal to go
  and find him (`scenarios.md` §3.4 contested example).
- **Tickets and point owners** are public (both bars always shown).

## 9. Top bar, toasts, end of match
### 9.1 Top bar (`scenarios.md` §7, refined)
```
 ADC  [##############------] 287  ▼-1/2s         28:41         [##########################] 300  EDP
                                  (F)  Farm    (V)  Village    (R)  Ridge
```
- **Own side always on the left**, enemy on the right (mirrored), each: faction short id, a 240 × 12 px
  ticket bar in faction colour filled `tickets / starting tickets`, the number.
- **Bleed**: next to the side that is bleeding (`scenarios.md` §4), `▼-k/2s` in that side's colour, where
  `k` = the owned-points difference and `2s` is `bleed_interval_s`; its bar pulses once per bleed.
- **Clock** (22 px, centre): time remaining `mm:ss` = `ticks remaining / 20`, rounded **up** to the second;
  red while fewer than 2,400 ticks (2:00) remain.
- **Point chips** (replaces `scenarios.md`'s "three pips each"): one 16 px chip per point in file order,
  initial inside, filled in the owner's colour or grey, the meter ring around it as on the map, flashing while
  contested; name beside it in 13 px. Clicking a chip centres the camera on the point.
- A scenario with no `victory` block: the bar shows only the clock counting **up** (elapsed,
  `floor(tick / 20)` seconds).

### 9.2 Toasts
| Event (source) | Text | Colour | Jump to |
| --- | --- | --- | --- |
| own squad under fire: a `Shot` at a member, the first or after 600 steps (30 s) without one | `Rifle Squad 2 under fire` | yellow | squad |
| own `SquadBroken` (#85) | `Rifle Squad 2 broken: falling back` | red | squad |
| own `SquadRallied` (#85) | `Rifle Squad 2 rallied` | white | squad |
| own squad lost: a `Kill` leaves it no living member | `Rifle Squad 2 lost` / `Ardent lost` | red | where it died |
| enemy vehicle spotted: a driving-class enemy becomes spotted after 1,200 steps (60 s) not spotted, or for the first time | `Enemy tank spotted` | yellow | it |
| enemy squad destroyed: §8.2's seen last kill | `Enemy anti-tank team destroyed` | own colour | where it died |
| `PointCaptured` by us / by them | `Village captured` / `Enemy captured Village` | own / enemy colour | point |
| `PointNeutralised`, previous owner us / them | `Farm lost` / `Ridge neutralised` | enemy / own colour | point |

- Enemy words come from `units.csv` → `class` and `role`, never the name: mbt `tank`, ifv `IFV`, apc `APC`,
  infantry with role `at` `anti-tank team`, role `mg` `machine-gun team`, other infantry and engineers
  `infantry squad`, any other class its class id (`truck`, `artillery`, …).
- **Feed**: at most 4 on screen, newest on top; each lasts 6 s real time, fading over its last 1 s. A fifth
  pushes the oldest out. The same text within 10 s does not add a line: it restarts that line's timer and
  appends `×2`, `×3`.
- Click a toast, or press **Space** for the newest, to centre the camera on its jump point (the point is
  fixed when the toast is made; a squad that has moved on is not followed).
- `OrderDropped` is **not** a toast (it is a flash at the squad, §7.4): toasts are for things the player did
  not just do.

### 9.3 End of match
As `scenarios.md` §7: on `MatchEnded`, stop stepping, a centred 48 px banner `Victory` / `Defeat` / `Draw`
from the local player's view, the reason line in 18 px (`Held more ground`, `Enemy destroyed`, `Time`), and
`Enter: restart · Esc: quit`. Toasts and the top bar stay; the order bar and cursor orders go.

## 10. What the HUD reads from the sim
Everything below is read-only (const accessors and `World::events()`), every frame or every step; nothing
is written back. "Built" = in `simcore/include/simcore/world.h` today.

| HUD item | Reads | State |
| --- | --- | --- |
| Display names, glyphs (§4) | `squads()[q].members`, `soldierUnitType`, `DataTables` units `name`, `class`, `role` | built |
| Strength, hp (§5, §7.1) | `soldierAlive`, `soldierHp`, `units.csv` hp, `soldierIsVehicle` | built |
| Squad state (§5.2), state glyphs | per soldier suppression **state** (none/suppressed/pinned); per squad **broken** | built (#85): `soldierSuppressionState(i)`, `squads()[q].broken` |
| Card counts | as above | built (#85) |
| Order label (§5.3) | `Squad::moving`, `pace`, `fallingBack`, broken | built (`moving`, broken); **#118** (pace), **#120** (fallingBack) |
| `Halted: contact`, `!` flash | `ContactHalt` event | **missing: new**, #137 (#118's careful halt) |
| Fire mode (§5.1, §6.1) | `Squad::fireMode` | **#119** |
| Engage line, `Engaging enemy` | `Squad::focusSquad` | **#119** |
| Dropped flash (§7.4) | `OrderDropped` event | **#119** |
| Move lines (§7.2) | `Squad::destination`, `moving`, `leader`, pace, `fallingBack` | built + #118 / #120 |
| Face arrow | `Squad::heading` | built |
| `Taking cover`, cover pip, `N in cover` (`formations.md` §11.7) | `soldierCoverCell(i)`, `soldierCoverRank(i)`, `squadCoverThreat(s)`; for the label `squadTakingCover(s)` | on main in `simcore/include/simcore/world.h` (`squadTakingCover`: PR #515; the HUD switches to it in #514) |
| Under fire (§7.1), toasts | `events()` `Shot` (target), `Kill` | built |
| Fog of war, ghosts (§8) | `spottedBy(local, i)`, `soldierPosition`, `Shot` shooter, `Kill` target | built |
| Broken / rallied toasts | `SquadBroken`, `SquadRallied` events | built (#85) |
| Points, top bar, chips, banner (§7.5, §9) | per point owner, `m`, `C`, `a`/`b`; per side tickets; ticks remaining; outcome; `PointCaptured`, `PointNeutralised`, `MatchEnded` | **#128** (designed, `scenarios.md` §7) |
| Smoke clouds, charges, previews (`combat.md` §6.8) | `smokeClouds()`, `smokeDensity(cell)`, `Squad::smokeSource`, `smokeCharges`, `smokeReadyTick`; `SmokeLaunched`, `Impact.shell` | built (sim #195, #196; HUD #197; gaps: `combat.md` §6.13) |
| Positions to draw at | `AContentionBattleView::GetSoldierLocation` (Unreal, built) | built |

**Missing, for the sim lane** (#137, §12):
1. **Accessors for suppression**: **done by #85** (`soldierSuppressionState(i)`, `broken` on the public
   `Squad`, `soldierSuppression(i)` for the debug overlay; the HUD does not show the value). Nothing left
   for #137 here.
2. **Readable order state** (with #118–#120): `pace`, `fireMode`, `focusSquad`, `fallingBack` on the
   public `Squad` struct (or accessors). `orders.md` §7 already lists them as sim state; this asks only that
   they are readable through `squads()`.
3. **`ContactHalt` event (new)**: emitted in step 4 (`orders.md` §7) for each squad that the careful
   halt-on-contact rule (`orders.md` §3 rule 4) stops this tick; payload the squad index; same output channel
   and rules as `SquadBroken` (not hashed, never read by the sim). Not emitted for `Stop`, arrival or a
   broken squad's run ending. Test: T-ORD-4's careful run emits exactly one `ContactHalt` for A, on the halt
   tick; the normal-pace run emits none.

## 11. Not in M1
- **Minimap: no.** Map 01 is 1,024 m square and the operational band already shows about 1,400 × 800 m of
  it (research §4): one wheel-out is the whole battle, with icons that read. A minimap would be the same
  picture at a tenth of the size, and one more widget to build and keep honest with fog of war. **Yes**
  once maps outgrow one screen (the 2 × 2 km real-terrain maps, #30).
- Off-screen arrows for own squads, control groups (Ctrl + number), unit portraits, ammunition (no ammo in
  the sim), veterancy, pause menu, sound cues for toasts, a kill feed, a score screen with statistics.
- Showing the player which own soldiers the enemy has spotted (debug only, research §3).
- Enemy names and enemy strength.
- Waypoint queues (no queued orders, `orders.md` §8).
- Greying out refused orders before they are sent (the `OrderDropped` flash is the feedback; predicting
  rule B in Unreal would copy sim logic).

## 12. Build order
Indirect fire adds an order button, cursor, mission marker, incoming warning and a shellfire toast:
`indirect-fire.md` §9 (#180), built by its own Unreal issue.

Sim (`role:sim`):
- **#137 S-HUD**: §10 items 1–3. Item 1 is done (#85), item 2 with #118–#120 (whichever
  are merged by then), item 3 after #118. Small.

Unreal (`role:unreal`), each reading this page; until a sim accessor exists, the item that needs it draws
its default (`OK`, `Holding`, `FIRE AT WILL`, no line) and lights up when the accessor lands:
- **#138 U-HUD1**: display names (§4), squad icons + declutter + under fire (§7.1), selection panel
  (§5), order bar and cursor (§6), move-line colours and Face arrow (§7.2), Esc / Alt keys. Needs nothing
  new to start.
- **#139 U-HUD2**: fog of war (§8: hidden enemies, not pickable, ghosts, clipped tracers,
  `Contention.Fog`), enemy icons, right click on a ghost = Engage (needs #119 for Engage). Needs nothing new
  to start (spotting is built).
- **#140 U-HUD3**: toast feed + Space jump (§9.2). The point toasts join when #129 lands.
- Existing issues take their visuals from this page: **#122** (tags → card + order bar §5–6, focus line
  §7.3), **#123** (broken marker §1/§7.1, dropped flash §7.4), **#129** (top bar and chips §9.1, point
  markers §7.5, banner §9.3).

No data or validator change: the HUD reads `units.csv` (`name`, `class`, `role`, `hp`) and
`factions.json` (`colour`) as they are. HUD sizes and colours are presentation settings in
`Config/DefaultGame.ini` (as the camera's are, #81), not `data/`.

## 13. Tests (T-HUD; Unreal automation, pure functions where possible)
- **T-HUD-1 (names):** map 01 forces give ADC `Rifle Squad 1`…`4` for squads 0–3 in order, `Weapons Team`,
  `Anti-Armour Team`, `Ardent` (no numbers). A generic squad 5 is `Squad 5`.
- **T-HUD-2 (state):** the four worked examples of §5.2, plus: broken wins over everything; a vehicle squad
  is `OK`; an all-dead squad is not drawn.
- **T-HUD-3 (order label):** each rule of §5.3 in precedence order; `Halted: contact` disappears 101 steps
  after the event.
- **T-HUD-4 (declutter):** four own icons with identical anchors (none selected) place at y, y − 20,
  y − 40, y − 60 (18 px + 2 a move), in squad index order; a fifth at y − 60 too (three moves, then
  placed anyway). Select the highest-index of the four: it is placed at y and the other three at y − 20,
  y − 40, y − 60.
- **T-HUD-5 (fog):** with fog on, an enemy soldier with `spottedBy` false is not drawn, not returned by
  picking, and a right click on it sends `Move`; with `Contention.Fog 0` it is drawn and picked (Engage).
- **T-HUD-6 (ghost):** the §8.2 worked example: no ghost at step 1,060, ghost from step 1,061, 52.5 % at
  1,660 (± 0.1 %), 25 % at 2,260 and 3,459, gone at 3,460; removed early on re-spot; removed at once when the last member dies while spotted;
  not removed when it dies unspotted.
- **T-HUD-7 (tracer clip):** a shot from an unspotted shooter 300 m away draws 40 m ending at the target; at
  25 m it draws all 25 m; from a spotted shooter, all 300 m.
- **T-HUD-8 (toasts):** 5 toasts in a row keep the newest 4; the same text twice within 10 s gives one line
  `×2`; `under fire` fires once for continuous fire and again only after 600 quiet steps.
- **T-HUD-9 (clock):** ticks remaining 36,000 → `30:00`; 35,999 → `30:00` (rounded up); 35,980 → `29:59`;
  2,400 → `2:00` white; 2,399 → `2:00` red (red means fewer than 2,400 ticks remain); 1 → `0:01`; 0 → `0:00`.
  No `victory`: tick 1,250 → `1:02` counting up (elapsed rounds down).
- **T-HUD-10 (keys):** the shipped ini passes `Validate()`; binding Space to a camera action or Alt to an
  order fails it.
- **T-HUD-11 (panel layout, §5.4):** at 1,600 × 900, 5 small cards have top-lefts (16, 752), (116, 752),
  (216, 752), (316, 752), (16, 820); 4 cards are one row at y = 820; 8 cards are two full rows. At 1,440 ×
  900 with 8 cards selected, the panel's right edge (412) is at least 16 px left of each order bar row's
  left edge; at 1,920 × 1,080 every value is × 1.2.
