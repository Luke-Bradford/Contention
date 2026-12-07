# 11 — Squad formations: why the numbers

*Backs `docs/design/formations.md` (#76). Confidence: **high** = doctrine text or our own measurement,
**medium** = secondary copy of doctrine or a single game-dev source, **low** = judgement.*

## Spacing between soldiers
- **Real: about 10 m (medium).** US Army infantry doctrine (FM 3-21.8, 2007, and the older squad
  manuals it replaced) gives the fire-team wedge as the basic formation with a normal interval of
  about 10 m between soldiers, reduced in rough terrain, at night or in poor visibility so each soldier
  can still see the team leader. Read from secondary copies (globalsecurity.org); the 2024 ATP 3-21.8
  text was not checked, so the interval may have been reworded.
- **Game: 5 m (fun first, low).** At 10 m a 9-man wedge is 80 m wide and 40 m deep: wider than a city
  block, and too spread to read as one unit at RTS zoom. Half the
  real interval keeps the shape (wedge, line, file) and the reason for it (one burst does not hit
  everyone: see below) at a size the maps and the camera can carry.
- **Column 4 m (low).** Columns are for roads and streets where width is the limit; a slightly
  tighter file keeps a 9-man squad to 32 m, about two building frontages.

## Spacing vs our suppression numbers (high: arithmetic on `data/combat_rules.json`)
- Near-miss radius 6 m, share falls linearly to 0 at 6 m (`combat.md` §4). Line at 5 m: the
  neighbour gets 1/6 of the share. Wedge: nearest neighbour 7.07 m, none. Column at 4 m: the soldier
  in front and behind each get 1/3, so a column under fire suffers more, as it should.
- Casualty-shock radius 15 m: if the leader of a wedge falls, ranks 1–2 (up to 14.1 m away) are
  shaken; a flank casualty shakes its neighbours along both arms. Spacing spreads suppression, not
  shock, as intended.

## Leader-relative slots, 2 s lead, catch-up (medium)
Jurney, "Company of Heroes Squad Formations Explained" (AI Game Programming Wisdom 4), summarised in
`03-unit-ai-and-simulation.md` §3.2: only the leader paths; followers aim at slots around the leader's
position predicted about 2 s ahead; units ahead of their slot slow down and units behind speed up;
casualties reassign roles minimally. Our 2 s, the leader-ahead slots and the hurry/ease idea come
from there. The hurry and ease values (1.25×, 0.75×) are our own (low): a jog and a checked stride,
small enough not to look like sprinting or stopping.

## Two flaws in the built rule (high: own measurement and code reading)
1. **Stragglers never close the last band (#105).** A Python replica of `World::updateFormations`
   (one wedge follower, leader marching straight at 1.6 m/s, 20 Hz ticks, follower starting 4 m behind
   its slot): built rule 4.0 → 2.00 m at 5 s → **1.98 m at 10 s and at 20 s**. Proportional rule
   (formations.md §4.3): 2.00 m at 5 s → 0.73 m at 10 s → 0.10 m at 20 s. Started 1 m ahead: −0.37 m
   at 5 s, −0.02 m at 20 s. Replica script not kept in the repo (scratch); the #105 tests reproduce it.
2. **A casualty reshuffles the squad (#106).** `updateFormations` gives slots by `slot++` over living
   followers each tick and odd/even slots alternate sides, so one death flips every later follower to
   the other side: 10–40 m runs across a 9-man wedge. Jurney's "reassign minimally" is the fix
   direction; keeping each follower's side is the smallest version of it.

## Sources
- FM 3-21.8 *The Infantry Rifle Platoon and Squad* (2007), Marines.mil copy:
  https://www.marines.mil/Portals/1/Publications/FM%203-21.8%20%20The%20Infantry%20Rifle%20Platoon%20and%20Squad_3.pdf
- Fire-team wedge interval, globalsecurity.org copies of Army doctrine:
  https://www.globalsecurity.org/military/library/policy/army/fm/7-7/Ch4.htm and
  https://www.globalsecurity.org/military/library/policy/army/accp/in0202/le2c.htm
- ATP 3-21.8 (current Army publication, supersedes the 2016 edition; interval not re-checked):
  https://tamucc.edu/education/departments/rotc/files/atp_3-21.8.pdf
- Jurney, Company of Heroes squad formations (excerpt):
  https://forum.arongranberg.com/uploads/short-url/rWod3K2KhNWcOEdjewnsLXQKU6A.pdf
