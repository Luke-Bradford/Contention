# LTV panel contact · #916 and #907

A vehicle hit needs a place on the body before the presenter can change
a [door](DOORS.md). On main 4c8c437, `UContentionVfxComponent::AimPoint`
uses the placeholder hull's 180 cm radius and a height of 120 cm. At
X = 0 a level broadside shot on an intact light vehicle meets the plate
101.02 cm off centre. The placeholder would stop the effect about 79 cm
short. The front pane starts at about 179 cm above ground. The normal
level shot here will never break that pane.

## Binding request

The private `Saved/Court/Strike907/door_surfaces.h` (2,943,990 bytes,
SHA-256 `0c32d34d999a8f9281ff6ebb3e1dde3214be10a540a7845c203cf8e8c0cc87da`)
includes [door_contact.h](door_contact.h) and uses [door_flight.h](door_flight.h).
Make the generated data available on the private include path of the
presenting code. There are no per-vehicle copies of the geometry.
The pose-specific sets in `CourtDoor::Side` are `adc_ltv_intact`,
`adc_ltv_damaged`, `edp_ltv_intact` and `edp_ltv_damaged`.

1. Keep a zero-initialised `CourtDoor::Panels` on the same vehicle across
   immobilisation, visibility changes and death. Reset it on vehicle reuse.
   Only use the query on the confirmed target, with its matching drawn pose.
   Use the shot's paired armour event. Check `contact.hit` and require
   `ArmourSide` before passing the signed side. Sim +1 is left, UE local -Y.
   A missing verdict, a cover hit, top attack or approximate armour guess
   cannot select a door. Do not play a second hit for `VehicleDamaged`.
2. Inverse-transform the actual incoming line into the vehicle's frame
   in UE cm. The damaged profile already accounts for the cabin lean.
   Use the default finite segment for a resolved shot. Only for the old
   180 cm vehicle aim use `End::placeholder180`, which continues the
   muzzle-to-aim line into the near skin. Keep the original line, time of
   arrival and target. A curved or retargeted path needs its own
   observed terminal segment. Never generate another line to find glass.
3. For a valid result use the same `point` and `normal` transformed to
   world space for the tracer end and impact. Share the hit time and
   location with audio. Respect fog, occluders and the existing sound
   budget. `Surface::none` leaves the existing effect and local state
   alone. `hardware` supplies a position on trim, cage or body and no
   removable key. `glass` can lose its pane. `plate` can bend or separate.
   The presenter selects severity from the actual event. No automatic
   escalation or damage timer.
4. Call `change` once on the same vehicle at arrival, after checking asset
   availability. Only a successful change to `missing` releases a loose
   piece. Use `local` for the hinge-space lever arm in [door flight](DOOR_FLIGHT.md).
   An old state, duplicate or attempted repair is rejected. If a second
   shot arrives after the first changes the mesh, resolve the second
   against the current skin. Keep missing pieces absent on the wreck.

```cpp
// Incoming line and kit refer to the same drawn target.
auto hit = CourtDoor::resolve(kit, panels, confirmed, side, from, to, endKind);
if (hit.surface == CourtDoor::Surface::glass && allowGlassLoss
    && CourtDoor::change(panels, hit, CourtDoor::Skin::broken))
{
    // On success update the mesh for hit.key and play the glass response once.
}
```

The query tests the first surface within 90–145 cm of the cabin centreline,
90–225 cm above its local origin. It uses the unleaned frame of the authored
doors. Lines must enter from outside, travel inward and remain within that
height band. Along the tested strip allow up to 3 cm longitudinal and 1 cm
vertical per cm of lateral travel. A through-window line stops at the inner
edge. The profile includes the static carrier and the selected panels at
LOD0. Check any earlier obstruction, moving equipment or upper assembly
separately. All choices are cosmetic. Gameplay never reads the result.

## Rebuild and check

From a developer PowerShell prompt in a fresh scratch directory set
`$court` to the absolute tools/art/court path, `$panels` to the private
Body916/Panels directory and `$army` to the #634 split FBX directory.
The first build uses only source. Keep generated headers and test files
outside git.

```powershell
cl /std:c++20 /EHsc /W4 /WX /O2 "$court/test_door_contact.cpp"
.\test_door_contact.exe
python -B -m unittest discover -s "$court" -p test_door_strip.py
blender -b --factory-startup --python-exit-code 1 -P "$court/door_surfaces.py" -- "$panels" .
blender -b --factory-startup --python-exit-code 1 -P "$court/door_reference.py" -- "$panels" "$army" .
cl /std:c++20 /EHsc /W4 /WX /O2 /DCOURT_CONTACTS /I. "/I$court" "$court/test_door_contact.cpp"
.\test_door_contact.exe contacts.txt
```

On 18 December a separate native comparison used the same indexed geometry
and 102,400 lines as this Blender reference. It matched all 24,083 plate
and 3,837 glass locations and keys within 0.001 cm. Six lines entered
above the strip and returned no panel. At (-158, 146) cm in cabin X,Z
the ADC rear plate takes the hit. The EDP cage intercepts it first.
Both native tests passed with MSVC 19.52 after rebuilding the fixtures
from source on 18 December. The combined COURT_CONTACTS run reported
27,920 panel contacts checked against Blender, passed the strip-edge,
fitting, missing-pane and bad-index cases and exited zero. All 64 state
cases are also checked at compile time. Repeat and record the combined
test before live binding when the geometry, exporter or resolver changes.

In a private UE 5.8 stage, 16 panel positions at 40 and 150 m each
changed from whole to broken, bent and missing for measurement. At
1920-wide scale, 50° FOV, a changed pixel (absolute RGB sum difference
above .01 in base colour) was within 0.7 pixels of the projected contact
in all 96 checks. At 150 m glass changed 19–32 pixels and removal changed
75–95. These fixed inputs test placement. Live selection, turn and arrival
timing, fog, audio, lighting and five-wreck cost remain open.
