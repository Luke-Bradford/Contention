"""Facade spec for precast panel blocks: one set of numbers drives the layout guide, the 3D geometry and the
check of the painted texture (#52).

Pipeline (hybrid, ADR-0010 addendum):
  1. `layout()` draws a flat, exact elevation of the facade: panels, joints, window openings and balcony bays.
  2. An image model repaints the layout as a photoreal, flat-lit texture (prompt in `paint_prompt()`).
  3. `facade_grid.check()` confirms the painted joints sit where the spec says.
  4. tools/art/buildings/panel_block.py builds the geometry from the same spec and maps the texture on 1:1.

    python tools/art/facade_spec.py --out build/art/buildings/panel9_layout.png
"""
from __future__ import annotations

import argparse
import json
import pathlib
from dataclasses import asdict, dataclass, field

WINDOW, BALCONY = "window", "balcony"


@dataclass(frozen=True)
class Facade:
    """A section of a precast panel facade. Metres; floors count from the bottom of the painted area."""
    bays: tuple[str, ...] = (WINDOW, BALCONY, WINDOW, BALCONY, WINDOW)
    floors: int = 9
    bay_w: float = 3.2         # panel width
    floor_h: float = 2.7       # panel height (one storey)
    win_w: float = 1.5         # window bay: opening size and sill height inside the panel
    win_h: float = 1.45
    sill: float = 0.85
    loggia_w: float = 2.7      # balcony bay: loggia opening, parapet height, glazing head
    parapet: float = 1.0
    loggia_head: float = 2.45
    px_per_m: float = 40.0
    notes: dict = field(default_factory=dict)

    @property
    def width(self) -> float:
        return len(self.bays) * self.bay_w

    @property
    def height(self) -> float:
        return self.floors * self.floor_h

    def size_px(self) -> tuple[int, int]:
        return round(self.width * self.px_per_m), round(self.height * self.px_per_m)

    def joints_px(self) -> tuple[list[float], list[float]]:
        """Interior joint positions in image pixels (x from the left, y from the top)."""
        s = self.px_per_m
        xs = [i * self.bay_w * s for i in range(1, len(self.bays))]
        ys = [i * self.floor_h * s for i in range(1, self.floors)]
        return xs, ys

    def openings(self) -> list[dict]:
        """Every opening, in metres from the facade's bottom-left: kind, bay, floor, x0, z0, x1, z1."""
        out = []
        for f in range(self.floors):
            for b, kind in enumerate(self.bays):
                cx = (b + 0.5) * self.bay_w
                base = f * self.floor_h
                if kind == WINDOW:
                    x0, x1, z0, z1 = cx - self.win_w / 2, cx + self.win_w / 2, base + self.sill, base + self.sill + self.win_h
                else:
                    x0, x1, z0, z1 = cx - self.loggia_w / 2, cx + self.loggia_w / 2, base, base + self.loggia_head
                out.append({"kind": kind, "bay": b, "floor": f, "x0": x0, "z0": z0, "x1": x1, "z1": z1})
        return out


def layout(spec: Facade):
    """Flat colour-coded elevation: grey concrete, dark joints, black glass with white frames, balcony parapets
    lighter than the wall. The image model keeps these shapes and paints the surface."""
    from PIL import Image, ImageDraw  # here, so Blender (no Pillow) can import the spec
    w, h = spec.size_px()
    s = spec.px_per_m
    img = Image.new("RGB", (w, h), (150, 150, 146))
    d = ImageDraw.Draw(img)

    def box(x0, z0, x1, z1):  # metres (z up) -> pixel box (y down)
        return [x0 * s, h - z1 * s, x1 * s, h - z0 * s]

    for o in spec.openings():
        if o["kind"] == WINDOW:
            d.rectangle(box(o["x0"], o["z0"], o["x1"], o["z1"]), fill=(28, 32, 36), outline=(235, 235, 230), width=5)
            mid = (o["x0"] + o["x1"]) / 2
            d.line([(mid * s, h - o["z1"] * s), (mid * s, h - o["z0"] * s)], fill=(235, 235, 230), width=4)
        else:
            # recessed loggia: dark interior, a parapet panel at the bottom, three-pane glazing above it
            d.rectangle(box(o["x0"], o["z0"], o["x1"], o["z1"]), fill=(45, 45, 45))
            d.rectangle(box(o["x0"], o["z0"], o["x1"], o["z0"] + spec.parapet), fill=(175, 175, 170))
            g = box(o["x0"] + 0.05, o["z0"] + spec.parapet + 0.05, o["x1"] - 0.05, o["z1"] - 0.05)
            d.rectangle(g, fill=(28, 32, 36), outline=(235, 235, 230), width=5)
            for k in (1, 2):
                x = g[0] + (g[2] - g[0]) * k / 3
                d.line([(x, g[1]), (x, g[3])], fill=(235, 235, 230), width=4)
    xs, ys = spec.joints_px()
    for x in xs:
        d.line([(x, 0), (x, h)], fill=(45, 45, 45), width=5)
    for y in ys:
        d.line([(0, y), (w, y)], fill=(45, 45, 45), width=5)
    return img


def paint_prompt(spec: Facade) -> str:
    return (
        "Use your image generation tool with the attached layout image as an exact template. Repaint it as a "
        "photoreal, perfectly straight-on ORTHOGRAPHIC texture of a weathered 1970s Eastern-European precast "
        "concrete panel apartment facade. Keep EVERY line and rectangle exactly where it is in the layout: the "
        "dark lines are panel joints sealed with dark mastic, black rectangles with white frames are windows "
        "(paint varied glazing: old white-painted timber frames, some newer white PVC, net curtains, blinds, "
        "a few cracked or boarded panes), the lighter rectangles at the bottom of the recessed bays are "
        "balcony parapet panels (paint corrugated or flat sheet, rust streaks), the dark recesses are loggias "
        "with glazing. Concrete: grey with exposed aggregate, water stains under each sill and parapet, rust "
        "streaks, patched joints. Flat even overcast light, NO cast shadows, NO perspective, NO sky or ground, "
        "no people, no text, no signs, no logos. Fill the whole frame edge to edge, same aspect ratio as the "
        f"layout ({spec.size_px()[0]}x{spec.size_px()[1]} px)."
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="layout PNG path; a .json spec and .prompt.txt go beside it")
    a = ap.parse_args()
    spec = Facade()
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    layout(spec).save(out)
    out.with_suffix(".json").write_text(json.dumps(asdict(spec), indent=1), encoding="utf-8")
    out.with_suffix(".prompt.txt").write_text(paint_prompt(spec), encoding="utf-8")
    print(f"{out} {spec.size_px()} px, {spec.width:.1f} x {spec.height:.1f} m")


if __name__ == "__main__":
    main()
