# /// script
# requires-python = ">=3.11"
# dependencies = ["Pillow>=10", "fonttools>=4.47"]
# ///
"""Regenerate the README SVGs from the local refs/ directory."""

from base64 import b64encode
from html import escape
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageOps


ROOT = Path(__file__).resolve().parents[1]
REFS = ROOT / "refs"
ASSETS = ROOT / "assets"
LIMIT = 1_500_000

BG = "#13111c"
PANEL = "#1b1826"
BORDER = "#342e47"
AMBER = "#d99b52"
TEXT = "#e4dfd5"
MUTED = "#b8afc1"

# Coordinates refer to the 1344 × 756 source images.
WALK_X = (294, 507, 719, 932)
CAT_X = (276, 490, 703, 907)
ICON_BOXES = {
    "cube": (271, 584, 363, 686),
    "cctv": (445, 591, 550, 678),
    "lock": (639, 587, 716, 682),
    "term": (809, 592, 908, 677),
    "bulb": (989, 579, 1088, 690),
}
LAMP_BOX = (1168, 310, 1282, 505)
ASH_BOX = (1166, 581, 1273, 690)


class Lettering:
    def __init__(self, path):
        with TTFont(path) as font:
            self.cmap = font.getBestCmap()
            self.glyphs = font.getGlyphSet()
            self.cap_height = font["OS/2"].sCapHeight

    def line(self, words, x, y, height, color=TEXT, align="left"):
        scale = height / self.cap_height
        text_glyphs = [
            (self.glyphs[self.cmap[ord("-" if char == "–" else char)]], 1.6 if char == "–" else 1)
            for char in words
        ]
        width = sum(glyph.width * stretch * scale for glyph, stretch in text_glyphs)
        x -= width * {"left": 0, "center": 0.5, "right": 1}[align]
        pen = SVGPathPen(self.glyphs, ntos=lambda value: f"{value:.3f}".rstrip("0").rstrip("."))
        for glyph, stretch in text_glyphs:
            glyph.draw(TransformPen(pen, (scale * stretch, 0, 0, -scale, x, y)))
            x += glyph.width * stretch * scale
        return f'<path fill="{color}" d="{pen.getCommands()}"/>'


def keyed_crop(source, box, key=BG, tolerance=5):
    crop = source.crop(box).convert("RGB")
    # The reference uses near-key colors at the edges of its compressed pixels.
    channels = ImageChops.difference(crop, Image.new("RGB", crop.size, key)).split()
    delta = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
    crop.putalpha(delta.point([max(0, min(255, (value - tolerance) * 24)) for value in range(256)]))
    return crop


def strip(sheet, left_edges, top, width, height):
    canvas = Image.new("RGBA", (4 * width, height))
    for index, left in enumerate(left_edges):
        frame = keyed_crop(sheet, (left, top, left + width, top + height))
        canvas.paste(frame, (index * width, 0))
    return canvas


def png(image, x, y, width, height, css_class=""):
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    encoded = b64encode(buffer.getvalue()).decode("ascii")
    return (
        f'<image class="{css_class}" x="{x}" y="{y}" width="{width}" height="{height}" '
        f'preserveAspectRatio="none" href="data:image/png;base64,{encoded}"/>'
    )


def rect(x, y, width, height, fill, border=None, radius=0):
    stroke = f' stroke="{border}"' if border else ""
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{radius}" fill="{fill}"{stroke}/>'


def panel(width, height, radius=0):
    return rect(0.5, 0.5, width - 1, height - 1, PANEL, BORDER, radius)


def svg(title, width, height, contents, css=""):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">
<title>{escape(title)}</title>
<style>
image {{ image-rendering: pixelated; }}
{css}
</style>
{contents}
</svg>
'''


def hero(street, text):
    # The reference shows the center of the street artwork, above the sidewalk.
    street = street.quantize(colors=192, dither=Image.Dither.NONE)
    rain = """<defs>
  <pattern id="droplets" width="257" height="148" patternUnits="userSpaceOnUse">
    <path fill="#ded7e9" shape-rendering="crispEdges" d="M32 20h2v3h-2z m-2 3h2v3h-2z m-2 3h2v3h-2z
      M144 58h2v4h-2z m-2 4h2v4h-2z M74 114h2v3h-2z m-2 3h2v3h-2z
      M220 108h2v2h-2z m-2 2h2v2h-2z m-2 2h2v2h-2z m-2 2h2v2h-2z"/>
  </pattern>
</defs>
<rect class="rain" x="0" y="-148" width="1457" height="510" fill="url(#droplets)" opacity=".22"/>"""
    tag = rect(20.5, 20.5, 242, 37, BG, MUTED, 4)
    return svg(
        "DUSKYWORKS // INDIE", 1200, 362,
        png(street, 0, -152, 1200, 628) + rain + tag + text.line("DUSKYWORKS // INDIE", 31, 44, 12),
        """
image { image-rendering: auto; }
.rain { animation: rainfall 3.8s steps(74, end) infinite; }
@keyframes rainfall { to { transform: translate(-257px, 148px); } }
@media (prefers-reduced-motion: reduce) { .rain { animation: none; } }
""",
    )


def walkbar(sheet, layout):
    clean_paving = layout.crop((670, 442, 1130, 470)).resize((778, 42), Image.Resampling.NEAREST)
    pavement = Image.new("RGB", (1200, 42))
    pavement.paste(clean_paving, (0, 0))
    pavement.paste(ImageOps.mirror(clean_paving), (778, 0))
    walk = strip(sheet, WALK_X, 61, 112, 182)
    cat = strip(sheet, CAT_X, 367, 156, 109)
    lamp = keyed_crop(sheet, LAMP_BOX)
    return svg(
        "A walker and a calico cat pass a streetlamp", 1200, 72,
        rect(0, 0, 1200, 72, BG)
        + png(pavement, 0, 30, 1200, 42)
        + png(lamp, 151, 0, 40, 68, "lamp")
        + '<g class="travel" transform="translate(252 0)">'
        + '<svg x="0" y="3" width="37" height="61" overflow="hidden">'
        + png(walk, 0, 0, 148, 61, "walk") + '</svg>'
        + '<svg x="69" y="36" width="43" height="30" overflow="hidden">'
        + png(cat, 0, 0, 172, 30, "cat") + '</svg></g>',
        """
.travel { animation: crossing 19s -5s steps(448, end) infinite; }
.walk { animation: walking .78s steps(4, end) infinite; }
.cat { animation: trotting .62s steps(4, end) infinite; }
.lamp { animation: flicker 8s steps(1, end) infinite; }
@keyframes crossing { from { transform: translateX(-114px); } to { transform: translateX(1200px); } }
@keyframes walking { to { transform: translateX(-148px); } }
@keyframes trotting { to { transform: translateX(-172px); } }
@keyframes flicker {
  0%, 26%, 30%, 71%, 75% { filter: brightness(1); }
  27%, 72% { filter: brightness(.91); }
  29%, 74% { filter: brightness(.97); }
}
@media (prefers-reduced-motion: reduce) {
  .travel, .walk, .cat, .lamp { animation: none; }
}
""",
    )


def summary(text, icon, title, number="", status=""):
    height = 48
    artwork = png(icon, 18, 10, 28, 28)
    if number:
        artwork += text.line(number, 67, 30, 14, MUTED)
    artwork += text.line(title, 109 if number else 67, 30, 15)
    if status:
        artwork += text.line(status, 1178, 30, 14, AMBER, "right")
    return svg(" ".join(filter(None, (number, title, status))), 1200, height, panel(1200, height, 6) + artwork)


def project(text, icon, chevron, name, category):
    width, height = 588, 89
    artwork = (
        png(icon, 25, 24, 41, 41)
        + text.line(name, 83, 38, 17)
        + text.line(category, 83, 62, 12, MUTED)
        + png(chevron, 548, 35, 12, 19)
    )
    return svg(name, width, height, panel(width, height, 7) + artwork)


def experience(text):
    lines = (
        "YOLOv8 pothole detection",
        "OpenCV tracking + face rec",
        "EDA + precision/recall",
        "Arch Linux / bash / Git",
    )
    artwork = text.line("KAF Infotech // AI/ML Intern", 30, 44, 22)
    artwork += text.line("May 2024 – Oct 2024 // Mumbai", 30, 80, 19, MUTED)
    for index, words in enumerate(lines):
        y = 135 + index * 42
        artwork += rect(33, y - 13, 6, 6, MUTED) + text.line(words, 58, y, 20)
    return svg("KAF Infotech internship", 1200, 293, panel(1200, 293, 6) + artwork)


def amanah(text):
    artwork = text.line("Indie Game Dev", 24, 47, 22)
    artwork += text.line("// Dec 2026 – Present", 327, 47, 22, MUTED)
    artwork += rect(24, 73, 1152, 648, BG, BORDER, 5)
    artwork += (
        f'<path fill="none" stroke="{MUTED}" opacity=".5" '
        'd="M35 99v-15h15 M1150 84h15v15 M1165 695v15h-15 M50 710H35v-15"/>'
    )
    artwork += text.line("[ DEVLOG PREVIEW SLOT ]", 600, 407, 19, MUTED, "center")
    return svg("Amanah devlog preview slot", 1200, 745, panel(1200, 745, 6) + artwork)


def stack(text):
    artwork = panel(1200, 216, 6)
    for index, item in enumerate(("PYTHON", "PYTORCH", "OPENCV", "ARCH LINUX", "3D / MESH")):
        row, column = divmod(index, 3)
        x = 25.5 + column * 390
        y = 23.5 + row * 95
        artwork += rect(x, y, 369, 72, BG, BORDER, 7)
        artwork += text.line(item, x + 184.5, y + 44, 19, align="center")
    return svg("Python, PyTorch, OpenCV, Arch Linux, and 3D / mesh", 1200, 216, artwork)


def light_switch(text, ash):
    ash = ash.crop(ash.getbbox())
    width = round(150 * ash.width / ash.height)
    dark = rect(0, 0, 1200, 900, "#FFFFFF")
    dark += png(ash, (1200 - width) / 2, 375, width, 150)
    dark += text.line("my bad.", 600, 571, 22, BG, "center")
    light = rect(0, 0, 1200, 900, BG)
    light += text.line("already bright enough.", 600, 461, 22, TEXT, "center")
    return svg("my bad.", 1200, 900, dark), svg("already bright enough.", 1200, 900, light)


def build():
    with Image.open(REFS / "sprites_ref.png") as image:
        sheet = image.convert("RGB")
    with Image.open(REFS / "layout_ref.png") as image:
        layout = image.convert("RGB")
    with Image.open(REFS / "street.png") as image:
        street = image.convert("RGB")
    text = Lettering(REFS / "font.ttf")
    icons = {name: keyed_crop(sheet, box) for name, box in ICON_BOXES.items()}
    # The graph and card chevron only appear in the layout reference.
    graph = keyed_crop(layout, (684, 535, 708, 559), "#181520")
    chevron = keyed_crop(layout, (640, 541, 648, 553), "#181520")
    dark, light = light_switch(text, keyed_crop(sheet, ASH_BOX, tolerance=10))

    assets = {
        "hero": hero(street, text),
        "walkbar": walkbar(sheet, layout),
        "summary-projects": summary(text, icons["cube"], "PROJECTS", "01"),
        "summary-experience": summary(text, icons["cctv"], "EXPERIENCE", "02", "[ KAF INFOTECH ]"),
        "summary-amanah": summary(text, icons["lock"], "AMANAH", "03", "[ PRIVATE ]"),
        "summary-stack": summary(text, icons["term"], "STACK", "04"),
        "summary-light-switch": summary(text, icons["bulb"], "LIGHT_SWITCH", status="[ OFF ]"),
        "openmesh": project(text, icons["cube"], chevron, "OpenMesh Studio", "3D MESH TOOLS"),
        "hyades": project(text, graph, chevron, "Hyades", "KNOWLEDGE GRAPH"),
        "experience": experience(text),
        "amanah": amanah(text),
        "stack": stack(text),
        "light-switch-dark": dark,
        "light-switch-light": light,
    }
    for name, label in (("github", "GITHUB"), ("dotfiles", "DOTFILES")):
        artwork = panel(240, 51, 5) + text.line(label, 120, 33, 15, AMBER, "center")
        assets[f"link-{name}"] = svg(label, 240, 51, artwork)
    return assets


def main():
    assets = {name: source.encode("utf-8") for name, source in build().items()}
    for name, source in assets.items():
        ElementTree.fromstring(source)
        if len(source) >= LIMIT:
            raise ValueError(f"{name}.svg is {len(source):,} bytes (limit {LIMIT:,})")
    ASSETS.mkdir(exist_ok=True)
    for name, source in assets.items():
        (ASSETS / f"{name}.svg").write_bytes(source)
        print(f"{name}.svg: {len(source):,} bytes")


if __name__ == "__main__":
    main()
