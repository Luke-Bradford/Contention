# 16. Vehicles on grid paths: clearance, corners, three-point turns

Background for `docs/design/vehicles.md` §9 (#155). It builds on `10-vehicle-chassis.md` (9 m wheeled
radius, 0.3 g cornering) and the path follower built in #143 (`pursuePath`, PR #156). Tags:
**[sourced]** = backed by a source below, **[proto]** = measured with the Python prototype described in
§5, **[design]** = our choice.

## 1. The problem
A* on the 2 m grid returns a chain of cells. It knows nothing about how wide a vehicle is or how
tightly it turns, so:
- paths hug walls and buildings: a cell next to a wall is as cheap as any other, and a 2.5–3.7 m hull
  centred in it overlaps the wall;
- a wheeled vehicle (9 m radius, no reverse) standing next to a wall and facing the wrong way swings a
  9 m loop into the wall before it can follow the path (#155 case 1, map 01 churchyard);
- a fast vehicle reaches a sharp corner at full speed and runs wide or cuts the inside.

## 2. How games and robots handle it
- **Clearance on the grid.** Robot planners "inflate" obstacles by the robot's radius, either as hard
  no-go cells or as a cost that falls off with distance, so plans keep clear of walls unless there is
  no other way (e.g. the "inflation" layer of ROS navigation costmaps). **[design]**, from common
  robotics practice; no source checked here. A cost (not a ban) is what we want:
  a player may order a truck tight against a wall, and a gate one cell wide must stay usable.
- **Pure pursuit.** The follower we already have. Its single parameter is the look-ahead: short
  tracks tightly but oscillates; long is smooth but cuts corners. **[sourced: Coulter 1992; MathWorks]**
  One flaw in our port: a wheeled vehicle whose carrot is ahead but inside its turning circle drives
  *straight on* (a rule written for point goals). On a path that means it never rejoins a path it is
  more than `L² / (2r)` off (2 m at L = 6 m, r = 9 m). **[proto]**
- **Slow for corners.** Drivers brake before a bend, not in it. With a lateral limit `a`, a bend of
  radius R is taken at `sqrt(a·R)` (the #98 cap); planning that speed ahead of the bend is the missing
  piece. **[design]**
- **Three-point turn.** Drivers turn a vehicle round in a narrow space with alternate reverse and
  forward legs at full lock. RTS games mostly let vehicles turn on the spot; we keep the 9 m radius but
  allow short reversing legs at walking pace. **[design]**

## 3. Gate widths
Field gates for tractors are commonly 12 ft (3.7 m) or wider, double gates for trucks and trailers;
UK highway guidance puts an ordinary tractor at 2.55 m wide. **[sourced: forums, Nottinghamshire CC,
FAO]** A 1-cell (2 m) gap therefore admits a soldier, not a vehicle. Map 01's farm track cut 1–3 cell
gaps in the farm wall and the field_w hedges; the design widens those three crossings to 4–7 cells
(8–14 m, gateways with verges), so the farm stays reachable by trucks as `maps.md` intends.

## 4. Numbers chosen
| Number | Value | Why |
| --- | --- | --- |
| tight-cell cost multiplier | **×8** (wheeled, tracked) | Enough that a path moves one row off a wall for the price of a diagonal step, and prefers a detour of up to ~8 cells per tight cell; low enough that the only gate still gets used. **[proto]** |
| corner window | **12 m** | 8 m read the 1-cell jogs of a 3-cell road as bends and slowed a 70 km/h truck to 46 km/h on a straight road; 12 m does not, and still sees a real 90° corner as R = 12 m → 6.0 m/s (22 km/h). **[proto]** |
| manoeuvre speed | **2.0 m/s** (7 km/h) | Walking-pace reversing, as when shunting a truck. **[design]** |
| K-turn leg | **one turn radius (9 m)** per leg, at most **4 legs** | 9 m at full lock turns the nose 57°; two legs turn round in open ground. **[design]** |
| back-off | **3 m**, at most **3** per path | Safety net for a vehicle whose next step would enter a blocked cell. **[design]** |

## 5. Prototype
A Python port of `stepVehicle` / `pursuePath` (#13, #156) plus the #98 lateral cap, the A* of
`path.h` (8-connected, ×10/×14 step costs, no corner cutting), the `maps.md` rasteriser and the §9
rules behind switches, run on map 01 and on small synthetic grids. Results (float64; the sim is
float32, so tests use margins, not tick-exact values):

| Run (adc_ltv, 70 km/h unless noted) | all rules | without tight cost | without the steering fix | without K-turn |
| --- | --- | --- | --- | --- |
| #155 case 1: (512,505) facing N → farmyard (225,400) | arrives in 720 ticks, never nearer than **1.98 m** to a blocked cell | 0.66 m | 0.01 m, 2 back-offs | never arrives (4 back-offs at the churchyard wall) |
| #155 case 2: (510,440) → farmyard | 662 ticks, **1.98 m** | 0.46 m | 0.00 m | 0.27 m, 1 back-off |
| 10 m-wide L corridor, truck / tank | **2.14 / 2.10 m**, peak 7.4 / 6.2 m/s at the corner | 0.29 / 0.26 m | — | — |
| same, without the corner rule | 1.39 m at 14.8 m/s / tank 0.15 m and a back-off | | | |

The same runs on today's map (1-cell farm gate) end 0.27–0.29 m from the wall: the gate itself is too
narrow, hence §3. The prototype is not committed; it lives with the issue.

## Sources
- R. Craig Coulter, *Implementation of the Pure Pursuit Path Tracking Algorithm*, CMU-RI-TR-92-01, 1992:
  https://www.ri.cmu.edu/publications/implementation-of-the-pure-pursuit-path-tracking-algorithm/
- MathWorks, Pure Pursuit Controller (look-ahead trade-off):
  https://ch.mathworks.com/help/nav/ug/pure-pursuit-controller.html
- FAO, Vehicle access to farmsteads (tractor widths): https://www.fao.org/4/S1250E/S1250E1c.htm
- Nottinghamshire County Council, Agricultural access (gate and tractor widths):
  https://www.nottinghamshire.gov.uk/media/su5mrjsr/39-agricultural-access.pdf
- Tractor By Net forum, gate width discussion (12 ft minimum for tractors):
  https://www.tractorbynet.com/forums/threads/silly-question-about-gate-width.80298/page-4
