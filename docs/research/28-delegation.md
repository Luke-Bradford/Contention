# 28. Delegating squads to an AI commander (#268)

Background for `docs/design/delegation.md`. Short on purpose: the AI itself is `opponent-ai.md` and its
research `20-skirmish-ai.md`; this note covers only how games and armies hand forces to a subordinate and
take them back.

## 1. What was found
| Source | What it says | Kind |
| --- | --- | --- |
| Total War: Rome II battle manual, "Conflict: groups" (r2encv2.totalwar.com) | After grouping units the player can give the group to an AI commander; the AI reacts to nearby threats and keeps control until the battle ends **or the player takes back control**. | official manual |
| "AI General 3" mod for Total War: Warhammer III (Steam Workshop changelog) | A hotkey temporarily removes the selected units from the AI so the player can order them; they **return to the AI after being idle a few seconds**. Its Warhammer II version adds a button that toggles AI control of the selected units. | community mod, changelog |
| Mission-type tactics / *Auftragstaktik* (Wikipedia summary) | Subordinates are told the intent of the order and act on their own within it. | encyclopedia |
| US Army tactical mission tasks (FM 3-90 family; definitions quoted from FM 1-02 via course notes and a USMC glossary) | **Seize:** take possession of a designated area with overwhelming force. **Retain:** keep a friendly-held terrain feature free of enemy occupation or use. The 2023 FM 3-90 wording was not checked. | doctrine, secondary |
| Flashpoint Campaigns: Southern Storm dev log (Matrix Games) | Orders reach units through HQs with **command delays** set by HQ level, readiness and electronic warfare. | developer blog |

Not found: Command Ops 2's own description of its delegation (the search returned nothing specific); it is
not cited.

## 2. What the design takes from it
1. **Hand a group, with an objective, to an AI; take it back any time** (Total War). Our AI is the opponent
   commander already built (#229), scoped to the group.
2. **Two mission tasks: Take (seize) and Hold (retain)**, named in plain words. They map onto the
   opponent's attack plan and its holders, so no new AI is needed.
3. **Take back = any order** rather than the mod's idle-timer return. The mod's rule needs the player to
   learn when the AI comes back; ours has no hidden timer. The timer variant is kept as a PO taste call.
4. **No command delay** (Flashpoint's model) in v1: the group already reacts with the opponent's 1–3 s.
   Radio delay and range are later operational-scale features.

## Sources
- [Total War: Rome II manual, battle groups](https://r2encv2.totalwar.com/en/manual/single-player/0082_enc_page_battle_play_phase_conflict_groups/index.html)
- [AI General 3 (Warhammer III) changelog](https://steamcommunity.com/sharedfiles/filedetails/changelog/2799316652)
- [AI General II (Warhammer II) discussion](https://steamcommunity.com/workshop/filedetails/discussion/1165729756/2265815747939506548)
- [Mission-type tactics](https://www.Wikipedia.org/wiki/Auftragstaktik)
- [USMC tactical tasks](https://www.trngcmd.marines.mil/Portals/207/Tactical%20Tasks.doc)
- [FM 3-90 (2023)](https://irp.fas.org/doddir/army/fm3-90.pdf)
- [Flashpoint Campaigns: Southern Storm dev log 2](https://www.matrixgames.com/news/flashpoint-campaigns-southern-storm-dev-log-2)
