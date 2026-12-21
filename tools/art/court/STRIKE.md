# Brodek Vale · west lane approach · #916 · 20 Dec 2026

The [21 Dec field margin study](THICKET.md) updates the four stills.
Open `Saved/Art/index.html` on the art machine. Choose **West lane**,
switch to **150 m**, then toggle **Tracks off** and **Tracks on**.
Look for the arc where the tank turned and the two wider paths
crossing the farm ruts. At **40 m** check the raised verge and the
broken grass between the wheels. **More studies → Parked tank**
returns to the previous comparison.

At 150 m the cultivated plots still show transverse bands and the two
large trees stand apart on the verge. At 40 m the pivot still makes a
regular loop. The reverse camera leaves little wheel detail in shadow.
The private scene shows the ground just as the second salvo launches.
It reconstructs one observed drive on the latest art terrain. The tank's
XY positions, hull and turret headings, damage state and launch ticks
come from simcore. Ground height, light, the jammed gun pose and the
vegetation response are staging. There is no gameplay, collision or
visibility change.

## Which fight

[The first #1235 run](../../unreal/run_tread_shots.ps1) deploys the
valley scenario on seed 1 and orders an extra ADC tank into the field.
[The observer](strike_take.cpp) repeats the spawn at tick 600 and the
face, move, stop and move orders for squad 28. It excludes both
developer plate losses from the view test. No shots or damage are
ordered.

The table below comes from the observed run. The hash is the checkpoint
before the launches. The later events are checked separately.

| Tick | Observation |
| --- | --- |
| 617 | The first penetration disables the gun. The hull can still move. |
| 842 | The tank receives a stop order on the bank. |
| 882 | It moves again, turning onto the lane. |
| 1200 | World hash `5138713ac28a86d2` matches the Unreal log. Soldiers 108 and 111 launch. |
| 1216 | Two penetrations on the same side. Vehicle 120 is knocked out. |

The ground comparison ends at 1200. Both views omit projectiles,
smoke, crew and the later knockout. The full observation runs to
1320 so that a different outcome invalidates the fixture. The missile
positions are simulation launches. Rendered muzzle offsets differ.

## Ground contact

The same two-metre triangles and 12.5 cm lane lattice as
[the parked study](ALLOY.md) supply pre-traffic height. The observer
runs Travel and solve from [Ride](RIDE.md) on the recorded game ticks.
Each of the 154 shoes contributes only where its underside comes close
to the local surface. Maximum observed support scales the accumulated
pressure, displaced soil and straw within a single 64 m window. This
uses the route's fallow field type. It has no field-kind lookup for a
different route, fog transitions or battle page eviction.

Four samples around each refined vertex depress the bed by at most
26 mm. The original lane and cut banks are still underneath. The
existing tread material resolves the finer pad shapes last. Scrub can
bend under the hull. Grasses and stubble respond to contact at their
roots and around their spread. Extra grass grows in patches outside
the old wheel paths.
A belt over a hollow can brush tall stems without a corresponding
soil mark. This plant response approximates the projected track width.
It does not resolve stems against the underside of each link. The final
soil layer uses the lane's clay and mud scans with a separate roughness
response. The control omits the tank's influence
on the ground and plants. The old parked footprint is off in both.
The tank uses the rigid Run 13 hull fitted at rest. It settles on each
surface separately, so its height and tilt change slightly.

## Reproduce on the art machine

Use a fresh physical project as in [ALLOY.md](ALLOY.md) with the same
input kits, grade, Shoulder and lane.bin. Include the Ardent rail,
rack and plate materials and the three Spur meshes from the pinned
installs. Keep the stage under the study root, separate from all
game packages.

Build simcore in Release and compile strike_take.cpp with the same
MSVC version, /std:c++20 /O2 /EHsc /MD /fp:precise, simcore/include
and simcore.lib. Put the output outside the source tree. From the
checkout root run

```powershell
python -B tools/art/court/strike_bake.py $Study $Exe
python -B -m unittest discover -s tools/art/court -p test_strike.py
python -B -m unittest discover -s tools/art -p test_strike_bed.py
```

The output folder Passage must be new. The verified three files also
live in `Saved/Court/Strike916Kit/Passage` on the art machine.
The bake checks the trace, raw pressure and
encoded texture. The trace pin also checks the order and content of
ricochets, which the ground comparison omits. A compiler, data or simulation change can invalidate
a byte pin. Recompare to a fresh battle before accepting new pins.

The four gallery WebPs are optional private files. Publication tests
in test_furrow.py use stand-ins for all subsets in prefix order. The
local browser test in check_marl_gallery.cjs checks the real entries,
including fallback when any one is missing.

In the isolated commandlet call `strike_study.record(root, dest)`.
Use absolute Path objects and leave 60 seconds clear between editor
runs. Use a new destination and `reopen=True` on subsequent runs.
Set `loaded=False` for the control. Review Lane, Pivot and Impact
(the incoming side) at 150 m and 40 m. Discard the stage after review.

This is a bounded offline bake. It is unsuitable for stamping directly
into a playable map. The Unreal lane needs to test the persistent
traffic pages on streamed terrain, including visibility, plate
landings, battle-scale cost and transitions back to unrefined ground.

## West lane update · 20 Dec 2026

The current gallery pair uses `sod=True` on the two calls to
`strike_study.record`. The first uses `loaded=True` and the second
`loaded=False`. Use separate fresh processes and output folders.
The default keeps the original surface for reproducing earlier
studies, including the side hit film. Both stills use the same
bank survey, planting seeds and 1200 pose. The older comparison
is available from the source revision for #1280.

In [the sod layer](sod_ground.py) worn ground, damp hollows and
rough grass draw from the existing lane, substrate, grass cover
and surface scan inputs. The track mixes clay, stones and wet mud
in response to the site. The original pressure channels determine
how much to press, expose or displace. Zero ink leaves colour and
roughness alone. The underlying pasture has a quieter colour
transition in both views.

At tick 840 the centre of one track is at about (357.09, 782.68).
The pressure sample there is zero. Tall stems can still be brushed
as a track bridges a hollow. The separate vertex alpha on the
12.5 cm survey estimates that contact from the swept belt centres.
It fades out under pressure to avoid double darkening. It affects
stalk colour and leaves the bare lane, pressure map,
terrain height and rules unchanged. Low plants bend near the track
and hull. This approximation has no per-stem collision. The
parked comparison still uses that alpha for stationary pressure.

The west-lane capture adds 1,311 short clumps near the surveyed
banks, including plants seeded from the farm lane kit. The four
existing meshes account for 378,036 extra source triangles before
culling. Check frame time, draw counts, visible triangles and
streaming memory in battle before expanding the area.

Run the public checks with
`python -B -m unittest discover -s tools/art/court -p test_sod.py`.
With the DirectX Shader Compiler (`dxc`) on PATH the tests also compile
the parked, pasture and traffic shaders. On the art machine compare
Lane and Pivot at both heights with
the same sun. Check the loop in the lower left, the two openings
in the grass and where the fresh marks overlap the farm ruts.
At 150 m the tracks can still merge visually with farm traffic.
The hedge spacing and the isolated trees remain open.
