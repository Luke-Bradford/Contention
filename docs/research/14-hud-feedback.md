# 14 — HUD and battlefield feedback in squad RTS games (#135)

*Background for `docs/design/hud.md`. Short: the HUD questions here are layout and legibility, not
simulation, so this note records the conventions we borrow, the ones we reject, and the arithmetic that
sets the sizes. Game references are from public play and documentation of the shipped games; nothing
here copies their art or names into ours (ADR-0008).*

## 1. What the player must read at a glance
A squad RTS player makes three decisions over and over: *where* to move, *whom* to shoot, and *when to
get out*. The HUD exists to answer the questions behind them, in this order:
1. **Which of my squads is in trouble?** (suppressed, pinned, broken, losing men)
2. **What is each squad doing?** (moving, how fast, holding fire, engaging whom)
3. **Where is the enemy, as far as my side knows?** (spotted now vs. last seen)
4. **Who is winning?** (points, tickets, clock)

Everything else (names, exact numbers) is secondary and can live on the selection card.

## 2. Conventions borrowed
| Convention | Seen in | Why we take it |
| --- | --- | --- |
| Squad-level status icon floating over the squad, same pixel size at every zoom | Company of Heroes (suppression/pinned icons over squads), Wargame / Steel Division / WARNO (unit labels that stay readable zoomed out) | Soldiers are sub-pixel at the operational zoom (§4); the icon *is* the unit there |
| Suppression shown as escalating states, not a number | Company of Heroes (suppressed → pinned), Combat Mission (morale states on the unit panel) | The sim already has hysteresis states (`combat.md` §4.3); a bar of 0–100 invites micro-reading a value the player cannot act on |
| A one-key retreat that is always visible on the order bar | Company of Heroes (retreat) | `orders.md` §6 Fall back is that order; the button reminds the player it exists |
| Fog of war at squad level: enemies drawn only while spotted; a fading marker where they were last seen | Combat Mission (contact markers), most modern wargames | The sim's side-shared spotting (`combat.md` §2.2) is the truth; the HUD must not leak more |
| Friendly rectangle, hostile diamond unit frames | NATO APP-6 / MIL-STD-2525 map symbology (public standards) | Shape + colour, so friend/foe reads for colour-blind players and in grey-box colours |
| Event feed with click-to-jump | Company of Heroes, StarCraft-style alerts | The player cannot watch the whole map; toasts say where to look |

## 3. Conventions rejected for M1
- **Minimap.** Standard in RTS, but map 01 is 1,024 m square and the operational camera band already
  shows ~1,400 × 800 m of it (§4). A minimap would duplicate that view at a tenth of the size. Revisit
  with the 2 × 2 km real-terrain maps (#30), where one screen no longer covers the map.
- **Per-soldier health bars.** Infantry here die from one or two hits (`units.csv` hp 1); a bar per man is
  noise. Squad strength (living / total) carries the information.
- **Showing the player which of his own soldiers the enemy has spotted.** Real soldiers do not know
  that; the debug overlay (#127) shows it for testing. The player learns it the hard way: incoming fire.
- **Precise origins of fire from unseen shooters.** Shown as a tracer segment near the target only (the
  crack and thump give a bearing, not a position). Fun first: the player still learns *a direction*.

## 4. Sizes: how big things are on screen
Camera from `Config/DefaultGame.ini` (#81): horizontal FOV 50°, bands close 12 m / −28°, tactical
90 m / −50°, operational 1,500 m / −82°. Reference viewport 1,600 × 900 (the PR test size).
Distance from eye to the focus point `d = height / sin(|pitch|)`; ground width across the screen centre
`w = 2 d tan(25°)`; pixels per metre `= 1600 / w`.

| Band | d (m) | w (m) | px / m | A man (0.5 × 1.8 m) | A 9-man wedge (~20 m) |
| --- | --- | --- | --- | --- | --- |
| close | 25.6 | 23.9 | 67 | 34 × 120 px | wider than the screen |
| tactical | 117.5 | 109.6 | 14.6 | 7 × 26 px | 290 px |
| operational | 1,515 | 1,413 | 1.13 | < 1 px | 23 px |

Vertical FOV at 16:9 is `2 atan(tan 25° × 9/16)` = 29.4°, so the operational band shows about
`2 × 1515 × tan 14.7°` ≈ 795 m top to bottom (a little more toward the top of the screen, which is
farther away). Map 01 (1,024 m) nearly fits: one pan covers the rest.

Consequences used in `hud.md`:
- At the operational band, two squads 20 m apart are 23 px apart: their icons (28 px wide) touch, so the
  icons need a declutter rule.
- At the tactical band (the default start height) men are 26 px tall: individual soldiers are readable,
  and icons should sit above their heads, not on them.
- Text below about 12 px tall at 900 px is hard to read on a TV-distance monitor; all HUD text is
  ≥ 12 px at the reference size and scales with viewport height.

## 5. Sources
- NATO APP-6(D) / MIL-STD-2525D, *Joint Military Symbology*: frame shapes (friend rectangle, hostile
  diamond) and the infantry (crossed lines) and armour (oval) icons. Public standards.
- Company of Heroes (Relic, 2006) and Company of Heroes 3 (2023): squad status icons, retreat button,
  event alerts. Combat Mission series (Battlefront): contact markers, Hunt, morale states.
  Wargame / Steel Division / WARNO (Eugen Systems): zoomed-out unit labels. All from play; only the
  conventions above are borrowed.
- Camera numbers: `Config/DefaultGame.ini`, PR #81.
