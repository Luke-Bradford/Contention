"""Prompts for the image model that makes the sheets of the four sheet-method houses (#746).

  python tools/art/sheet_house/make_prompts.py --out D:/Contention/work/746/gen

Then, from an EMPTY folder per sheet, with the Codex CLI on the image model:
  cd <out>/<house>/<sheet> ; '' | codex exec --skip-git-repo-check -s workspace-write -m gpt-6.2-sol -c model_reasoning_effort=medium "$(cat prompt.txt)"
which writes <sheet>.png beside the prompt. Each prompt is a rectified, orthographic, flat-light survey photograph of one wall (`long`, `end`) or one
roof plane (`roof`) or a chimney face (`chimney`) of a fictional building, with the metres it shows, its colours and its openings from the register's
specs (D:/Contention/work/737/final/specs.md). Four sheets per house, none shared between buildings.
"""
import os, json
PRE = ("Use your image generation tool. Photorealistic, like a rectified architectural survey photograph: perfectly orthographic, camera exactly perpendicular to the surface, zero perspective, no vanishing lines. "
       "Flat even overcast daylight, no cast shadows, no sun direction, no sky, no ground, no people, no vehicles, no trees, no text, no signs, no logos. Fictional building. "
       "The surface fills the entire image edge to edge with nothing else visible. ")
WIN = "Every window: old off-white timber casement with a vertical bar and a horizontal bar, set deep in the wall so the reveal is in shadow, a pale plaster surround band and a projecting stone sill; glass very dark, almost black. "
CAL = "The colour across the wall changes in large soft blotches and a few long rain streaks; no fine speckle, no repeating pattern, no single dark smudge. "
def wall(w, h, desc, wide=True):
    return (f"Subject: {desc} The image shows exactly that wall, {w} m wide and {h} m tall, from its left corner to its right corner and from the ground line at the bottom edge to just under the eaves at the top edge. ")
def roof(w, h, desc):
    return (f"Subject: one roof plane of an old house seen exactly square-on to the roof plane, {w} m wide and {h} m from the eave (bottom edge) to the ridge (top edge). {desc} "
            "Broad soft changes of colour across the plane, a few large lighter and darker areas, dirt streaks running down to the eave, a darker damp band near the bottom edge, soft green-grey moss in only a few places. "
            "No fine white speckle, no salt-and-pepper noise, no single dark smudge. No chimneys, no roof windows, no gutters, no ridge tiles. Wide landscape 16:9. ")
def chim(desc):
    return (f"Subject: one side face of an old brick chimney stack, 0.7 m wide and 1.6 m tall, filling the image from side to side and bottom to top. {desc} "
            "Heavy black soot over the top third, a projecting brick band two courses below the top, lead flashing stained grey along the bottom edge. Portrait 2:3. ")
H = {
 "house_yellow": {
  "long": (10.84, 6.4, wall(10.84, 6.4, "the street-side long wall of an old two-storey Central European small-town house from the 1930s.") +
     "Calm, pale warm ochre-yellow plaster, more yellow than orange or brown, only slightly uneven: large soft patches of older and newer plaster, stains below the eaves, flaking down to grey render only low near the plinth. Hairline cracks few. " + CAL +
     "Rough grey stone plinth 0.9 m high along the bottom. Upper floor: five evenly spaced tall windows on a 2.4 m pitch. Ground floor: four of the same windows and one old dark brown wooden door, third from the left, no step, in the same five bays. " + WIN + "Wide landscape 16:9. "),
  "end": (10.02, 6.4, wall(10.02, 6.4, "the short end wall of the same house, under a hip roof so the wall top is a straight horizontal line.") +
     "Calm, pale warm ochre-yellow plaster, large soft blotches only, a mostly blank wall: exactly one small old casement window high on the upper floor at the right third and one small window on the ground floor at the left third, no other openings. A grey stone plinth 0.9 m high. A few stains from a gutter. " + WIN + "Wide landscape 3:2. "),
  "roof": (12.0, 7.5, roof(12.0, 7.5, "Old dark grey plain concrete roof tiles, large tiles in about 24 horizontal courses from bottom to top, slightly lighter along the top, courses slightly wavy, not ruler straight.")),
  "chimney": chim("Weathered red-brown brick in real courses with recessed grey mortar, uneven brick colour, a few spalled bricks, white efflorescence streaks."),
 },
 "house_green": {
  "long": (11.5, 6.4, wall(11.5, 6.4, "the street-side long wall of an old two-storey Central European small-town house from the 1930s.") +
     "Pale sage-green plaster, grey-green, with a yellow-grey patch of older plaster below some sills; large soft blotches, stains below the eaves. " + CAL +
     "Dark grey-green plinth 0.8 m high along the bottom, damp. Upper floor: five evenly spaced windows. Ground floor: four of the same windows and one dark brown wooden door, the fourth bay from the left, no step. " + WIN + "Wide landscape 16:9. "),
  "end": (8.54, 6.4, wall(8.54, 6.4, "the short end wall of the same house, under a hip roof so the wall top is a straight horizontal line.") +
     "Pale sage-green plaster with large soft blotches. Four narrow tall windows in total: two on the upper floor and two on the ground floor, vertically aligned, each about 0.8 m wide. Dark plinth 0.8 m. " + WIN + "Wide landscape 3:2. "),
  "roof": (12.0, 7.5, roof(12.0, 7.5, "Old warm terracotta clay roof tiles, orange-brown, about 26 horizontal courses from bottom to top, darker tone variation row by row, a few lighter repair batches, courses slightly wavy, not ruler straight.")),
  "chimney": chim("Dull red-brown brick with recessed grey mortar, plaster-rendered lower half in pale green-grey, uneven colour, a few spalled bricks."),
 },
 "house_sw": {
  "long": (15.43, 6.4, wall(15.43, 6.4, "the long side wall of an old two-storey brick house from the 1930s.") +
     "Orange-red common brick laid in running bond with recessed mortar, bricks uneven in colour, large soft patches of darker and lighter brick, some soot and rain streaks, a few repaired patches in different brick. Pale grey stone plinth band 0.8 m high along the bottom. Pale stone lintels over every opening. Upper floor: five tall windows on a 3 m pitch. Ground floor: five windows in the same bays. Every window: old off-white timber casement with two sashes and a glazing bar, set deep, pale stone sill, glass very dark almost black. Wide landscape 16:9. "),
  "end": (8.97, 6.4, wall(8.97, 6.4, "the street-facing end wall of the same brick house, under a hip roof so the wall top is a straight horizontal line.") +
     "Orange-red common brick in running bond with recessed mortar, uneven colour, large soft patches. Pale grey stone plinth band 0.8 m high. Pale stone lintels. Upper floor: three windows on a 3 m pitch. Ground floor: two windows and a dark brown door in the middle bay. Windows: old off-white timber casement with two sashes and a glazing bar, set deep, pale sill, glass very dark almost black. Wide landscape 3:2. "),
  "roof": (12.0, 7.5, roof(12.0, 7.5, "Dark grey-brown clay roof tiles with small courses, about 34 horizontal courses from bottom to top, a few lighter repair batches and a few rust-red tile patches, courses slightly wavy.")),
  "chimney": chim("Orange-red brick in real courses with recessed grey mortar, a white stone cap slab on top, uneven colour, a few spalled bricks."),
 },
 "house_brick_r": {
  "long": (8.23, 6.0, wall(8.23, 6.0, "the street-side long wall of an old two-storey red-brick house from the 1930s.") +
     "Red brick in running bond with recessed mortar, uneven colour, large soft darker and lighter patches, soot streaks below the eaves. Light grey stone plinth band 0.7 m high along the bottom. Small pale lintels. Upper floor: three windows. Ground floor: two windows and a dark brown door at the right. " + WIN.replace("pale plaster surround band and ", "") + "Wide landscape 4:3. "),
  "end": (5.2, 6.0, wall(5.2, 6.0, "the short side wall of the same brick house, under a hip roof so the wall top is a straight horizontal line.") +
     "Red brick in running bond with recessed mortar, uneven colour, soft patches. Light grey plinth band 0.7 m high. Small pale lintels. Four narrow tall windows: two on the upper floor, two on the ground floor, aligned. Old off-white timber casements with a bar, glass almost black. Portrait 5:6. "),
  "roof": (12.0, 7.5, roof(12.0, 7.5, "Old weathered grey cement tiles and sheet, about 22 horizontal courses from bottom to top, with several rust-red repair patches, courses slightly wavy.")),
  "chimney": chim("Red brick in real courses with recessed grey mortar, uneven colour, a few spalled bricks."),
 },
}

def write_prompts(base):
    """One prompt.txt per house and sheet under <base>/<house>/<sheet>/, and <base>/sheet_meta.json (the metres each sheet shows). Returns the meta."""
    meta = {}
    for h, sheets in H.items():
        meta[h] = {}
        for name, v in sheets.items():
            d = f"{base}/{h}/{name}"
            os.makedirs(d, exist_ok=True)
            if name == "chimney":
                txt = v
                meta[h][name] = [0.7, 1.6]
            else:
                w, hh, txt = v
                meta[h][name] = [w, hh]
            with open(f"{d}/prompt.txt", "w", encoding="utf-8") as f:
                f.write(PRE + txt + f"Save it as {name}.png in the current directory.")
    with open(f"{base}/sheet_meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f)
    return meta


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="folder for <house>/<sheet>/prompt.txt")
    write_prompts(ap.parse_args().out)
