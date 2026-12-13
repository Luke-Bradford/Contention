# Playtest 2026-12-13

- **Build:** the first packaged demo (`\\GhasstServerV2\contention-builds\2026-12-13-slice`, main `da297d9` + #799) or its sound rebuild (`...-slice-sound`, main `4840a9e`). Scenario `slice`.
- **Machine:** gaming PC.
- **Minutes played:** not recorded.

The PO's words, in full:

> buildings turn into blocky buildings when they get hit, not demolished versions. soldiers formations look silly,
> large v's, no using cover, slow to move. Map is too open, wont play well. Enemies are too accurate at range, doesn't
> make for interesting or fun fire fights. Mortar don't appear to be in a mortar position when firing, soldiers not
> holding guns. basics are there but not fun or looking that good still

| # | Question | Answer (from the words above) |
| --- | --- | --- |
| 1 | Start: did it start without help? Time until playable? | Not mentioned. |
| 2 | Camera: anything fighting you? | Not mentioned. |
| 3 | Orders: did the men do what you meant? | They moved, but "slow to move", in "large v's", and did not use cover. |
| 4 | Reading the fight: who shoots whom, who is pinned, who is winning? | Not mentioned directly. Enemy fire at range is "too accurate". |
| 5 | Cover and ground: do they matter? Anything stupid? | "Map is too open, wont play well"; soldiers do not use cover. |
| 6 | Vehicles: believable? | Not mentioned. |
| 7 | Fun: one good moment, one bad one | "basics are there but not fun or looking that good still". |

## 8. Top three to fix
1. Firefights: accuracy at range kills too fast to be interesting (#809).
2. Infantry movement: tight formations, cover on halt, brisker pace (#810); and a map with cover to fight through (#811).
3. Looks that break belief: damaged buildings turn into blocks instead of ruins (Codex, through the #760 route); weapons are not in the soldiers' hands, and mortars do not deploy (#812).

## Issues filed from this note (lead)
- #809 Design: firefights at range last and swing.
- #810 Design: tighter formations, cover on halt, pace (sim issues follow from its PR).
- #811 Design: map 01 has cover to fight through.
- #812 Unreal: weapons held; mortar crews deploy and fire from the tube.
- Damaged buildings: handed to Codex in `docs/art/claude-brief.md`. The route for authored state models has been in the game since #760 (PR #773).

## Lead ruling
This is the slice's first playtest note. The rule is that M5 closes on a note, but the PO's verdict is "not fun", so M5 stays open for a fun pass made of the issues above. The next demo build follows when #809-#812 merge, and the next note judges whether the fun pass worked.
