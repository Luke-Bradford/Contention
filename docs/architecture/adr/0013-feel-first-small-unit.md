# ADR-0013: Feel first, at small-unit scale; the play model stays open

- **Status:** Accepted as a direction (PO, 2026-12-21). The final play model is deliberately left open.
- **Date:** 2026-12-21
- **Deciders:** PO; written up by Claude (#1315)
- **Changes:** the M5 priorities. Look work aimed only at the RTS camera (ground at 150 m, eight-tank frame cost)
  stops.
- **Does not yet change:** the master plan pitch, ADR-0004 (map size) or ADR-0011 (campaign map). Those wait until a
  model is chosen by playing.

## Context
On 2026-12-21 the PO said the game has no settled play model. It started as an army RTS. Many RTS games are now being
made, so a small-unit game, where the player commands a few soldiers to complete objectives, is being considered. The
PO named Cannon Fodder as an example of the genre; it is a reference for mechanics only. The PO is "still in the air
trying to find something that works", and wants no fixed soldier names for now.

What the PO wants now, in their words:
> something fun, good demolitions and destructions, seeing the shots fired and impacts, targeted explosions having a
> real effect on vehicles and buildings, squads moving in tight formations and making good use of available terrain
> and destroyed vehicles for cover.

What we found:
- **The systems mostly exist.**
  - Destruction v2 is built: wall sections, roofs, storeys, rams, grenades through windows, craters, rubble
    (#848–#853).
  - So are mortar fire missions, engineer breaching, vehicle damage states, tracers, formations and squad drills.
- **Nobody watches them in play.** Lanes capture scripted stills of single effects, and nobody plays a fight
  through to see whether the parts add up.
- **Two gaps the PO named:**
  - Wrecks are not cover. The sim has a "hulk" cover type, but a destroyed vehicle never creates one
    (`combat.md` §1.2, "later").
  - Height hides nothing: sight is 2D (`maps.md`). Crests and folds can't be used.

## Decision
1. **Build feel before model.** Until the PO picks a model by playing, work is judged against the five wishes above:
   1. destruction;
   2. visible fire and impacts;
   3. explosions that really change vehicles and buildings;
   4. tight squads;
   5. use of terrain and wrecks.
2. **Small-unit scale is the test bed.** The player has about a platoon. The camera is close (20–60 m). Fights are
   short and local. This suits both a small-unit game and the close end of an RTS, so nothing is lost if the model
   goes either way.
3. **No fixed names, persistence or campaign** for now. They can come later.
4. **One showcase fight to judge everything:** a short assault scenario where those five things all happen, for
   example a platoon with engineers and a mortar against a defended hamlet with an APC. The lead watches it in play
   after every change that touches it, from a filmed sequence of frames, not single stills. The PO plays it when
   there is something worth playing.
5. **The crossing test stays** as the first objective scenario.

## Consequences
- **Paused:** look trials aimed at the 150 m camera, and ground-texture A/B runs. Codex, when back, works against
  shots from the showcase fight.
- **New work, in order:**
  1. a repeatable film of the showcase fight for the lead to review;
  2. wrecks become cover that drills and formations use;
  3. height in sight lines (#1317, running);
  4. a headless order-script tool so plans can be tried quickly (#1318, running);
  5. fixes from each review of the film.
- **Kept:** everything built so far.
- **The model gets chosen later by playing**, then written as a new ADR that supersedes the master plan pitch and
  ADR-0011 where needed.
