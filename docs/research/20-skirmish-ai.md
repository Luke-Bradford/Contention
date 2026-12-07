# 20. Skirmish opponent AI: how CoH-like RTS games structure it (#200)

Background for `docs/design/opponent-ai.md`. Kept short on purpose: the deeper survey of AI techniques
(utility AI, HTN, influence maps, Halo Wars 2's commander) is `03-unit-ai-and-simulation.md` §7–8. Relic
has published no design notes on the Company of Heroes skirmish AI that this search found; what is said
about it below comes from a developer interview, patch notes and player observation, and is marked so.

## 1. What is known
| Source | What it says | Kind |
| --- | --- | --- |
| Company of Heroes developers, PC Gamer "making of" | When the series moved from influence-based territory to fixed territory points, the AI programmer asked for the **best points to be tagged on the map** for the AI instead of having it infer them. | developer interview |
| Company of Heroes 3 patch notes (Steam changelog) | The AI chooses "military points" to capture with **weights**; a patch lowered them to add **variety** to its choices, and fixed a bug where it **stopped capturing**. | patch notes |
| Player guide "What I believe to know about the AI" (Steam) | The CoH AI appears to **know where every enemy unit is** but not attack until they leave the fog; it handles choke points badly and never builds defences. | player observation |
| Player forum threads (CoH 1) | The AI spreads small units to grab sectors all over the map: "whack-a-mole". | player observation |
| Halo Wars 2 (Game Developer article, `03` §8) | Layered: a **strategy planner** (alerts, strategic decisions) over ~10 **unit behaviours**; personality and difficulty in **data tables**; **no cheating**, for fairness. | developer article |
| Killzone 2 (Verweij), `03` §7 | **Hierarchically layered** bots: strategic → squad → individual, each on its own cadence. | thesis |
| Dave Mark, influence maps (Game AI Pro 2), `03` §8 | Per-side proximity/threat maps, queried for "safest approach", "front line". | book chapter |

## 2. The common shape
Every source that describes structure has the same three layers, each slower than the one below it:
1. **Strategic** (seconds): which objectives to attack or hold, scored with weights.
2. **Group/operational**: send a group of squads to an objective, usually in a staged way (assemble, then
   assault).
3. **Unit**: what each squad does on its own (take cover, return fire, retreat). In Contention most of this
   layer already exists in the sim and serves the player too: cover-seeking at a halt (`formations.md`
   §11), fire at will, broken squads running (`combat.md` §4.4), careful pace halting on contact.

## 3. What we take, what we refuse
- **Take:** three layers on a slow cadence; weighted point choice with a little randomness so it is not
  predictable (CoH3's "variety" fix); objectives come from the map data (the capture points *are* the
  tagged good places, as in the CoH interview); a group assembles before it assaults; difficulty and
  personality are numbers in data (Halo Wars 2).
- **Refuse:** the observed CoH omniscience. Our AI reads only what its side has spotted (the same
  `spottedUntil` the player's fog uses), plus the two public leaks the HUD also shows (`hud.md` §8.4). A
  test (T-AI-5) proves it: moving an unseen enemy squad must not change one AI command.
- **Defer:** influence maps and terrain analysis (no "safest approach"): the A* pathfinder picks routes,
  and the AI chooses only *where to stand*. Map 01 has three points and seven squads a side; an influence
  map is worth it when maps and forces grow (later issue). Also deferred: HTN operation templates (`03` §8
  proposes them for M2+); this design's single "stage → assault" plan is the one template M1 needs.
- **Avoid "whack-a-mole":** the M1 AI concentrates its squads on one target at a time instead of spreading
  one squad per point. It is easier to read as a player (you see the attack coming) and more realistic
  (doctrine masses force at the decisive point).

## Sources
- PC Gamer, "The making of Company of Heroes: prototypes, design and the 'Donkeyschreck'":
  https://www.pcgamer.com/the-making-of-company-of-heroes-design-prototypes-and-the-donkeyschreck/
- Company of Heroes 3 changelog (Steam): https://steamcommunity.com/sharedfiles/filedetails/changelog/2942790265?p=5
- Steam guide, "What I believe to know about the AI": https://steamcommunity.com/sharedfiles/filedetails/?id=2991127419
- Narkive archive, "The Company of Heroes 'AI', some observations":
  https://comp.sys.ibm.pc.games.strategic.narkive.com/dz1hrBLQ/the-company-of-heroes-ai-some-observations
- Halo Wars 2, Killzone 2 and influence-map sources: `docs/research/03-unit-ai-and-simulation.md` §7–8.
