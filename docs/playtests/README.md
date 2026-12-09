# Playtests

The master plan ends every milestone with the PO playing a build. This folder is that loop: how to start
the game, what to look at for ten minutes, and where the notes go.

**Rule:** a milestone is not closed, and nothing from the GitHub milestone `Post-slice` (the master plan's M6+) is started, until a
playtest note for the current milestone exists here.

## 1. Start the game (home server)
1. Open PowerShell.
2. Run: `pwsh D:\Repos\Contention\tools\playtest\play.ps1`
3. Wait. The script first builds the latest code (a few minutes after a big merge, seconds otherwise), then
   opens the game in a 1920 ร— 1080 window. The first 45 seconds or so are shader preparation: the picture
   stutters, then settles.
4. To quit, close the window.

Options:
| Option | Use it when |
| --- | --- |
| `-Scenario demo` | you want the small demo fight instead of the slice battle |
| `-NoFog` | you want to see both sides (looking, not playing) |
| `-NoBuild` | you ran it a moment ago and nothing has merged since |
| `-Street` | you want to look at the look-dev street, not play (section 6) |
| `-WhatIf` | you only want to see the commands it would run |

## 2. Controls that exist today
| Input | Does |
| --- | --- |
| W A S D | pan the camera |
| Q, E | rotate |
| Mouse wheel | zoom |
| F | focus on the selection |
| Left click, drag | select a squad, or several |
| Right click on ground | move there |
| Right click on an enemy | engage it |
| X | stop |

`docs/design/hud.md` ยง6 lists the full set (paces, fire modes, Face, Fall back, smoke). Some of those keys
are not wired yet: #122 and #123. If a key does nothing, check those issues before reporting it.

## 3. Known limits (do not report these)
Keep this list short and current; the lead updates it when one is fixed.
- **The enemy does not think yet in Unreal.** The commander AI runs in `simcli` only; in the game it is
  #209 (needs #234). Until then the other side gets no orders: it fights back where it stands and does not attack.
- **The look is placeholder.** Models and the map dressing are being redone under ADR-0012 (#462). Judge the
  look only on the shots that issue shows you.
- No sound (#353).

## 4. Ten-minute checklist
Play, then copy `TEMPLATE.md` to `YYYY-MM-DD.md` in this folder and fill it in. Short answers are fine; "no"
and "boring" are useful answers. Tell Claude the file is there, or just say the answers in chat and Claude
writes the file.

1. **Start:** did it start without help? How long until you could play?
2. **Camera:** can you get the view you want? Anything fighting you?
3. **Orders:** select a squad, move it, make it attack. Did the men do what you meant?
4. **Reading the fight:** can you tell who is shooting at whom, who is pinned, who is winning?
5. **Cover and ground:** do walls, hedges and houses matter? Did anyone do something stupid?
6. **Vehicles:** do they drive and fight believably?
7. **Fun:** one moment you enjoyed, one moment you were bored or annoyed.
8. **Top three:** the three things you would fix first (its own section in the template).

## 5. What happens with the notes
The lead turns each "top three" item into an issue in the current milestone (or explains why not) and
links the issues at the bottom of the note. Taste calls waiting for the PO are answered here too.

## 6. Look at the street (free camera)
The look-dev street (#462) is the level the art is judged on. This opens it in the game with a camera you fly
yourself, and no battle: no squads, no HUD.
1. Open PowerShell.
2. Run: `pwsh D:\Repos\Contention\tools\playtest\play.ps1 -Street` (add `-NoBuild` if nothing has merged since
   your last run). It builds, then opens a 1920 ื 1080 window on the street.
3. Wait for the first 45 seconds or so of shader preparation: the picture stutters, then settles. The camera
   starts on shot 1.
4. Look around:

   | Input | Does |
   | --- | --- |
   | Mouse | look (the cursor is hidden and held in the window) |
   | W A S D | fly forward, left, back, right along where you look |
   | Q, E | down, up |
   | Shift | fast (5 ื); Ctrl is slow (0.2 ื) |
   | 1 | shot 1 `concept`: 26 m up looking north up the street, the concept frame's camera |
   | 2 | shot 2 `rts150`: the RTS camera at 150 m, 48 degrees down |
   | 3 | shot 3 `close5`: the closest the RTS camera gets (12 m up, 10 degrees down) behind where the lead fireteam will stand; the name says 5 m, the camera's lowest zoom band says 12 |

5. To compare, press 1, 2 or 3: the view is the one on the compare sheets (`concept_vs_concept.png` and the
   others, made by `tools/unreal/run_street_shots.ps1`), so your eye and the sheets see the same picture.
6. Press Esc to quit.

It runs at normal priority and on screen: this is for looking, not for the capture runs. `-Scenario`, `-Map` and
`-NoFog` do nothing with `-Street`. If it says `Street.umap` is missing, the street was never built on this
machine: tell the lead.
