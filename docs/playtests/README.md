# Playtests

The master plan ends every milestone with the PO playing a build. This folder is that loop: how to start
the game, what to look at for ten minutes, and where the notes go.

**Rule:** a milestone is not closed, and nothing from the GitHub milestone `Post-slice` (the master plan's M6+) is started, until a
playtest note for the current milestone exists here.

## 1. Start the game (home server)
1. Open PowerShell.
2. Run: `pwsh D:\Repos\Contention\tools\playtest\play.ps1`
3. Wait. The script first builds the latest code (a few minutes after a big merge, seconds otherwise), then
   opens the game in a 1920 × 1080 window. The first 45 seconds or so are shader preparation: the picture
   stutters, then settles.
4. To quit, close the window.

Options:
| Option | Use it when |
| --- | --- |
| `-Scenario demo` | you want the small demo fight instead of the slice battle |
| `-NoFog` | you want to see both sides (looking, not playing) |
| `-NoBuild` | you ran it a moment ago and nothing has merged since |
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

`docs/design/hud.md` §6 lists the full set (paces, fire modes, Face, Fall back, smoke). Some of those keys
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
