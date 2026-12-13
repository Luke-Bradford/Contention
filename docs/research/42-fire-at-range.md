# 42 — Fire at range: why most rounds suppress and few kill

Status: design spike for #809 (2026-12-13), after the PO's playtest: "Enemies are too accurate at range,
doesn't make for interesting or fun fire fights." The rules are in `docs/design/combat.md` §3.3 and §3.6;
the numbers are in `data/combat_rules.json` → `man_target` and `cover`; the sim work is #816. This page records what the
numbers rest on and which were bent for fun.

## What was wrong (measured, main `f382574`)
Two rifle squads (ADC `adc_rifle_squad`, 8 rifles + 1 LMG, against EDP `edp_rifle_squad`, 7 rifles + 1
GPMG), both lying still on rubble ground (light cover), 300 m apart: one squad is **dead in a median 9.8 s**
(100 seeds; 92 of 100 end in a wipe-out, 8 in a break). At 100 m it takes 6.3 s, so range hardly matters,
and with one side in the open 7.8 s. The rifle's hit chance at 300 m is
`0.35 + (0.08 − 0.35) × 300/400 = 0.1475`, × 0.7 in light cover = **0.10 a shot**, one hit kills (hp 1,
damage 1), and fifteen men fire about fifteen rounds a second. Suppression never gets a say: a squad is
dead before its mean reaches 80.

## Real-world anchors
- **Hit chance falls with the square of range.** A rifle's (or a machine gun's) rounds land in a cone of
  fixed angle; the spread at range d covers an area that grows with d², while a man stays the same size.
  Once the spread is larger than the target, the chance of a hit falls as 1/d². For a circular normal
  spread of σ = k·d around the aim point and a target of radius r, P = 1 − exp(−r² / 2σ²), which is ≈ 1 up
  close and ≈ r² / 2k²d² far out. Combat makes k large: range estimation errors (Hall's study assumes 20 %
  standard deviation), a target that is only partly seen, fear and haste.
- **Where real fire was effective.** The ORO study behind the post-war rifle (Hitchman, ORO-T-160,
  *Operational Requirements for an Infantry Hand Weapon*, 1952; [DTIC AD0000346](https://archive.org/stream/DTIC_AD0000346/DTIC_AD0000346_djvu.txt))
  found that hit probability in combat falls sharply beyond about 100 yards and is close to random beyond
  300, and that most effective rifle and LMG fire was at under 300 yards (secondary summary:
  [everydaymarksman.co](https://www.everydaymarksman.co/?p=2275)). Hall's BRL study (*An Effectiveness
  Study of the Infantry Rifle*, BRL MR 593, 1952; [DTIC AD0377335](https://apps.dtic.mil/sti/pdfs/AD0377335.pdf))
  models hit probability as falling mainly with range.
- **Most rounds do not hit anyone.** Rounds-per-casualty ratios in the tens of thousands are often quoted
  for modern wars; the best known ("250,000 rounds per insurgent killed") is a journalist's division of
  GAO's annual ammunition figure ([GAO-05-687](https://www.gao.gov/products/gao-05-687)) by an estimate of
  deaths, counts training rounds and is not a GAO finding, so we use it only for its order of magnitude:
  almost all fire in a firefight is suppressive.
- **Fire still works by suppressing.** US Army field work on suppression (already in
  `09-los-cover-suppression.md`) found that the number and closeness of passing rounds, not hits, stop men
  firing back. Our suppression rules (`combat.md` §4) are that, and with fewer hits they finally decide
  the fight.
- **Posture.** A man lying still behind a fold in the ground shows a target of about a head and shoulders;
  a man moving shows his whole body. Infantry manuals teach "down, crawl, observe, sights, fire" for that
  reason. We count a still or pinned man as a smaller target (§3.6 of `combat.md`).

## Games we looked at
- **Company of Heroes (1 and 3):** each weapon has an accuracy at near, mid and far range, multiplied by the
  target's received accuracy (cover cuts it, heavy more than light; `03-unit-ai-and-simulation.md` §4) and
  by suppression. A squad on squad trade at long range in cover lasts a minute or more and usually ends
  with one side retreating, not dead (play experience; no single published figure). We take the shape (range and cover multiply, suppression decides) and the pacing.
- **Close Combat:** hits fall steeply with range and with the target's exposure (prone, in cover); fire at
  range mostly pins (play experience, no published figures). The quadratic fall-off with a still-target
  factor is that idea in one line.

## The rule chosen, and the alternatives
Against a man (a target whose class has `uses_cover`), a small-arms or MG round's hit chance gets one more
factor, `1 / (1 + (d / half_m)²)`, with `half_m` 150 m for rifles (at 150 m it halves, at 300 m it is a
fifth) and 200 m for machine guns (a bipod or tripod and a beaten zone keep rounds on a man further out;
it also keeps the slice battle inside its win bound, `combat.md` §3.7), and a posture factor (still 0.6,
pinned 0.3). The range factor has the same 1/d² tail as the dispersion model above and needs only
multiply, add and divide (no `exp`), so it is deterministic on every platform (ADR-0003). Vehicles are
not men: neither factor applies to them, so armour fights do not change. Cover numbers change with it
(light and heavy `hit_mult` 0.4): without that, a squad in the open at 300 m lasted almost as long as one
in cover (`combat.md` §3.7).

| Alternative | Why not |
| --- | --- |
| Data only: lower `acc_long` (linear lerp) | a straight line cannot be high at 50 m and tiny at 300 m; a rifle that hits 2 % at 300 m would hit 7 % at 10 m |
| `(1 − d/range)^k` (power of the range fraction) | works for rifles; machine guns (range 900–1,500 m) stay deadly at 300 m unless k is 7 or more, so each kind needs its own power, and vehicles' fall-off would change too |
| Exponential `acc_short × (acc_long/acc_short)^(d/range)` | needs `pow`, which is not bit-identical across platforms |
| Lower each weapon's `acc_short` | close fighting must stay lethal: "closing in" is how a fight is won |

Prototype and measurement: `docs/design/combat.md` §3.7. Scratch harness (not in the repo):
`D:\Contention\tools\scratch\design-809`.

## Bent for fun
| Choice | Reality | Why we bent it |
| --- | --- | --- |
| A squad in light cover at 300 m breaks after about 2.5 minutes | real fire at 300 m at men in cover causes few casualties (anchors above) | a player must see a result; 2–4 minutes leaves time to flank or call mortars |
| Close range (≤ 100 m) still kills in seconds | about right | closing in is the reward for flanking |
| Light cover ×0.4 on the hit chance (was 0.7) | a hedge or rubble pile hides more than it stops | cover must matter clearly, so open ground is the mistake the player sees |
| Heavy cover ×0.4 on the hit chance (was 0.6) | — | heavy must never be worse than light against rounds that go through it (HMG, autocannon) |
