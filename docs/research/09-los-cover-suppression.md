# 09 — Line of sight, cover and suppression: why the numbers

Status: short design spike for #72 (Dec 2026). The rules are in `docs/design/combat.md` sections 1–4;
the numbers are in `data/combat_rules.json`. This page records where each choice comes from, and which
ones were bent for fun. (08 is reserved for the globe-to-street spike, #33.)

## Models we borrowed
- **Company of Heroes** (see `03-unit-ai-and-simulation.md` §4): heavy / light cover, directional;
  suppression added by every bullet, hit or miss, with a smaller amount to squads nearby; two
  thresholds with hysteresis (suppressed, pinned); recovery after a quiet period, faster in cover
  (CoH: light ×2.5, heavy ×5). We keep the structure. Our recovery multipliers are smaller
  (×1.5, ×2) because we also cut the points received in cover (×0.8, ×0.5); taking CoH's recovery
  values on top of that would count cover twice.
- **WARNO / Eugen:** a slow morale meter on top of fast suppression. Deferred; our "broken" squad is the
  minimum version (mean suppression, with hysteresis).
- **Close Combat / Steel Division style LOS:** a blocker right next to the soldier does not block his
  own view. Our `peek` rule (features within 2 cells of either end are ignored) is that idea on a 2D
  grid, standing in for stance and height until the height issue.

## Real-world anchors
- **Miss distance:** US Army field work on suppressive fire found suppression falls roughly
  linearly with lateral miss distance, and rises with volume of fire and with the noise of passing
  rounds ([DTIC AD0519874](https://apps.dtic.mil/sti/pdfs/AD0519874.pdf);
  [DTIC ADA071116](https://apps.dtic.mil/sti/pdfs/ADA071116.pdf)). Hence near-miss points with a
  linear fall-off to 6 m, and a per-weapon `suppression` value that grows with calibre and rate.
- **Walls vs calibre:** single 5.56 mm rounds rarely defeat structural walls; sustained fire and
  heavier rounds do (US FM 3-06.11, urban operations, via
  [globalsecurity.org](https://www.globalsecurity.org/military/library/policy/army/fm/3-06-11/ch3.htm)).
  Reported trials: dozens of 5.56 rounds to hole 8 inches of reinforced concrete, and car bodies stop
  5.56 but not full-power 7.62 MG fire
  ([StrategyPage, 2003](https://www.strategypage.com/htmw/htinf/articles/20030627.aspx), secondary
  source). Hence `block_pen` 2: walls and armoured hulks stop rifles and the GPMG, not the HMG or
  anything heavier.
- **Sight in woods:** European mixed woodland gives sight lines of roughly 20–100 m depending on season
  and undergrowth (field experience; no single authoritative figure found). We chose 50 m to block,
  so a wood edge is a good position and a deep wood hides a company.
- **Spotting range by eye:** detection studies use 100–300 m for moving soldiers against cover
  ([DTIC AD0743158](https://apps.dtic.mil/sti/pdfs/AD0743158.pdf),
  [TNO conspicuity study](https://publications.tno.nl/publication/104023/GnDGNR/beintema-2011-conspicuity.pdf));
  open-ground detection of a moving man is longer. We use 400 m for a moving soldier in the open,
  240 m standing still, and firing doubles it, because muzzle flash and noise give a position away.

## Bent for fun (each can be retuned by data alone)
| Choice | Reality | Why we bent it |
| --- | --- | --- |
| Wall `block_chance` 0.5 | a wall stops nearly all rounds that hit it | fights must still produce casualties in minutes, not hours |
| Pinned in 2.7 s under one GPMG in the open | about right, maybe slower | MGs must feel decisive; cover (5.7 s) is the answer |
| Hedges block sight but stop no bullets | dense hedges with earth banks stop rounds | reads cleanly: hedge = hidden, wall = protected |
| Spotting instant within range | detection takes seconds to minutes | detection over time is a later issue; instant is readable |
| Broken squads ignore orders | troops who break do not take orders | harshest rule; flagged for the first playtest |
