# /// script
# requires-python = ">=3.11"
# dependencies = ["Pillow>=10", "fonttools>=4.47"]
# ///
"""Regenerate the README GIFs and SVGs from the local refs/ directory."""

from argparse import ArgumentParser
from html import escape
from io import BytesIO
from pathlib import Path
from random import Random
from xml.etree import ElementTree

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
REFS = ROOT / "refs"
ASSETS = ROOT / "assets"
LIMIT = 1_500_000
WIDTH = 1000
CARD_WIDTH = 492
CARD_HEIGHT = 76
CARD_PAD = 20
ICON_SIZE = 24
ICON_GAP = 16
HEADER = 14
STATUS_SIZE = 10

BG = "#13111c"
PANEL = "#1b1826"
BORDER = "#342e47"
AMBER = "#d99b52"
TEXT = "#e4dfd5"
MUTED = "#8f88a6"
HAIRLINE = "#262038"
MONO = "JetBrains Mono, ui-monospace, Consolas, Liberation Mono, monospace"

# Coordinates refer to the 1344 × 756 source images.
WALK_X = (294, 507, 719, 932)
CAT_X = (276, 490, 703, 907)
LAMP_BOX = (1168, 310, 1282, 505)


class Lettering:
    def __init__(self, path):
        with TTFont(path) as font:
            self.cmap = font.getBestCmap()
            # Give H two uninterrupted stems and a full, centered crossbar.
            h = self.cmap[ord("H")]
            pen = TTGlyphPen(None)
            pen.moveTo((125, 0))
            for point in ((125, 625), (250, 625), (250, 375), (625, 375),
                          (625, 625), (750, 625), (750, 0), (625, 0),
                          (625, 250), (250, 250), (250, 0)):
                pen.lineTo(point)
            pen.closePath()
            font["glyf"][h] = pen.glyph()
            font["hmtx"][h] = (875, 125)
            self.glyphs = font.getGlyphSet()
            self.cap_height = font["glyf"][self.cmap[ord("E")]].yMax

    def line(self, words, x, y, height, color=TEXT, align="left"):
        scale = height / self.cap_height
        text_glyphs = [self.glyphs[self.cmap[ord(char)]] for char in words]
        width = sum(glyph.width * scale for glyph in text_glyphs)
        x -= width * {"left": 0, "center": 0.5, "right": 1}[align]
        pen = SVGPathPen(self.glyphs, ntos=lambda value: f"{value:.3f}".rstrip("0").rstrip("."))
        for glyph in text_glyphs:
            glyph.draw(TransformPen(pen, (scale, 0, 0, -scale, x, y)))
            x += glyph.width * scale
        return f'<path fill="{color}" d="{pen.getCommands()}"/>'


def keyed_crop(source, box, key=BG, tolerance=5):
    crop = source.crop(box).convert("RGB")
    # The reference uses near-key colors at the edges of its compressed pixels.
    channels = ImageChops.difference(crop, Image.new("RGB", crop.size, key)).split()
    delta = ImageChops.lighter(ImageChops.lighter(channels[0], channels[1]), channels[2])
    crop.putalpha(delta.point([max(0, min(255, (value - tolerance) * 24)) for value in range(256)]))
    return crop


def rect(x, y, width, height, fill, border=None, radius=0):
    stroke = f' stroke="{border}"' if border else ""
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{radius}" fill="{fill}"{stroke}/>'


def panel(width, height, x=0, y=0, fill=PANEL, border=BORDER):
    return rect(x + .5, y + .5, width - 1, height - 1, fill, border, 4)


def svg(title, width, height, contents, css=""):
    elements = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
                f'viewBox="0 0 {width} {height}" role="img">']
    if title:
        elements.append(f"<title>{escape(title)}</title>")
    if css:
        elements.append(f"<style>\n{css.strip()}\n</style>")
    if contents:
        elements.append(contents)
    return "\n".join(elements) + "\n</svg>\n"


def looping_gif(frames, duration):
    # One palette gives Pillow stable indices for delta compression.
    palette = frames[0].quantize(colors=252, dither=Image.Dither.NONE)
    colors = palette.getpalette()
    colors[756:768] = [127, 116, 145, 136, 220, 220, 222, 164, 97, 19, 17, 28]
    palette.putpalette(colors)
    indexed = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    output = BytesIO()
    indexed[0].save(output, format="GIF", save_all=True, append_images=indexed[1:],
                    duration=duration, loop=0, optimize=True, disposal=1)
    return output.getvalue()


def hero(street):
    scene = street.crop((0, 183, 1344, 620)).resize((WIDTH, 302), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(scene)
    font = ImageFont.truetype(str(REFS / "font.ttf"), 22)
    banner = "DUSKYWORKS // INDIE"
    banner_right = 36 + round(draw.textlength(banner, font=font))
    draw.rectangle((16, 16, banner_right, 46), BG, BORDER)
    draw.text((26, 39), banner, font=font, fill=TEXT, anchor="ls")
    lamp_boxes = [(111, 117, 136, 134), (641, 126, 660, 151), (602, 262, 621, 286)]
    lamps = [scene.crop(box) for box in lamp_boxes]
    rng = Random(21)
    drops = [(rng.randrange(WIDTH), rng.randrange(336), rng.randint(3, 5)) for _ in range(84)]
    frames = []
    for index in range(48):
        frame = scene.copy()
        for lamp_index, (lamp, box) in enumerate(zip(lamps, lamp_boxes)):
            level = (1, .93, 1.04, .98, 1.02, .96)[(index // 2 + 2 * lamp_index) % 6]
            frame.paste(ImageEnhance.Brightness(lamp).enhance(level), box)
        draw = ImageDraw.Draw(frame)
        for left, top, length in drops:
            y = (top + index * 7) % 336 - 12
            x = (left - y // 2) % WIDTH
            for step in range(length):
                px, py = (x - step // 2) % WIDTH, y + step
                if not (16 <= px <= banner_right and 16 <= py <= 46):
                    draw.point((px, py), fill="#7f7491")
        if index % 12 < 6:
            draw.polygon(((504, 118), (510, 115), (510, 117), (504, 120)), fill="#88dcdc")
        frames.append(frame)
    return looping_gif(frames, 70)


def sprite_frames(sheet, coordinates, top, width, height, size):
    return [
        keyed_crop(sheet, (left, top, left + width, top + height)).resize(size, Image.Resampling.NEAREST)
        for left in coordinates
    ]


def walkbar(sheet, layout):
    scene = Image.new("RGB", (WIDTH, 72), BG)
    sidewalk = layout.crop((670, 442, 1130, 470)).resize((648, 42), Image.Resampling.NEAREST)
    scene.paste(sidewalk, (0, 30))
    scene.paste(ImageOps.mirror(sidewalk), (648, 30))
    person = sprite_frames(sheet, WALK_X, 61, 112, 182, (37, 61))
    cat = sprite_frames(sheet, CAT_X, 367, 156, 109, (43, 30))
    lamp = keyed_crop(sheet, LAMP_BOX).resize((40, 68), Image.Resampling.NEAREST)
    glow_box = (12, 6, 40, 34)
    glow = lamp.crop(glow_box)
    lamps = []
    for level in (1, .96, .86, .94):
        lantern = lamp.copy()
        lantern.paste(ImageEnhance.Brightness(glow).enhance(level), glow_box)
        lamps.append(lantern)
    frames = []
    # Start with both sprites in view. Wrap only when they have cleared the edge.
    for index in range(80):
        frame = scene.copy()
        lantern = lamps[(index // 4) % len(lamps)]
        frame.paste(lantern, (128, 0), lantern)
        x = (index * 14 + 315) % 1120 - 120
        walker = person[(index // 2) % 4]
        stray = cat[(index // 2 + 1) % 4]
        frame.paste(walker, (x, 3), walker)
        frame.paste(stray, (x + 66, 36), stray)
        ImageDraw.Draw(frame).rectangle((0, 0, WIDTH - 1, 71), outline=BORDER)
        frames.append(frame)
    return looping_gif(frames, 90)


STATUS_CSS = """
.blink { animation: blink 1.25s steps(1) infinite; }
.pulse { animation: pulse 2.8s ease-in-out infinite; }
@keyframes blink { 50% { opacity: 0; } }
@keyframes pulse { 50% { opacity: .55; } }
@media (prefers-reduced-motion: reduce) { .blink, .pulse { animation: none; } }
"""

PIXELS = {
    "bulb": ("00111100", "01000010", "10000001", "10011001", "01011010", "00100100", "00111100", "00111100"),
    "cube": ("00011000", "01100110", "10000001", "11100111", "10011001", "10011001", "01100110", "00011000"),
    "graph": ("11000011", "11100111", "00100100", "00011000", "00011000", "00001000", "00011100", "00011100"),
    "lock": ("00111100", "01000010", "01000010", "11111111", "11100111", "11100111", "11111111", "11111111"),
    "eye": ("00000000", "00111100", "01000010", "10011001", "10011001", "01000010", "00111100", "00000000"),
    "track": ("11100111", "10000001", "00100100", "00011000", "00011000", "00100100", "10000001", "11100111"),
    "chart": ("10000000", "10000001", "10000001", "10010001", "10010101", "11010101", "11010101", "11111111"),
    "shell": ("11111111", "10000001", "10100001", "10010001", "10100101", "10000001", "10000001", "11111111"),
    "chip": ("00100100", "01111110", "11000011", "01011010", "01011010", "11000011", "01111110", "00100100"),
    "game": ("00000000", "01111110", "11000011", "10100101", "11110011", "10100101", "11000011", "01111110"),
    "arrow": ("00100000", "00010000", "00001000", "00000100", "00000100", "00001000", "00010000", "00100000"),
}


def pixel_icon(name, x, y, color=TEXT, scale=3):
    pixels = "".join(
        f"M{col} {row}h1v1h-1z"
        for row, bits in enumerate(PIXELS[name])
        for col, bit in enumerate(bits)
        if bit == "1"
    )
    return (
        f'<path fill="{color}" shape-rendering="crispEdges" '
        f'transform="translate({x} {y}) scale({scale})" d="{pixels}"/>'
    )


def mono_line(words, x, y, align="start"):
    return (
        f'<text x="{x}" y="{y}" fill="{MUTED}" font-family="{MONO}" font-size="12" '
        f'font-weight="400" letter-spacing=".25" text-anchor="{align}">{escape(words)}</text>'
    )


def heading(text, title, subtitle=""):
    height = 36
    contents = rect(20, 15, 5, 5, AMBER)
    contents += text.line(title, 36, 23, HEADER)
    if subtitle:
        contents += mono_line(subtitle, WIDTH - 20, 22, "end")
    contents += rect(0, height - 5, WIDTH, 1, HAIRLINE)
    return svg(f"{title} {subtitle}".strip(), WIDTH, height, contents)


def primary_button(text, title, light=False):
    height = 54
    contents = panel(CARD_WIDTH, height, border=BORDER if light else AMBER)
    if light:
        contents += pixel_icon("bulb", 17, 15, AMBER)
        contents += '<g class="pulse">' + text.line("[ OFF ]", CARD_WIDTH - 16, 33, STATUS_SIZE, AMBER, "right") + '</g>'
    else:
        contents += '<g class="blink">' + pixel_icon("arrow", 19, 19, AMBER, scale=2) + '</g>'
    contents += text.line(title, 54, 34, HEADER)
    return svg(f"{title} [ OFF ]" if light else title, CARD_WIDTH, height, contents, STATUS_CSS)


def card_contents(text, width, icon, title, subtitle, tag="", link=False):
    label_x = CARD_PAD + ICON_SIZE + ICON_GAP
    contents = panel(width, CARD_HEIGHT)
    contents += pixel_icon(icon, CARD_PAD, (CARD_HEIGHT - ICON_SIZE) // 2, AMBER)
    contents += text.line(title, label_x, 34, HEADER)
    contents += mono_line(subtitle, label_x, 53)
    if tag:
        contents += text.line(tag, width - CARD_PAD, 42, STATUS_SIZE, AMBER, "right")
    if link:
        contents += pixel_icon("arrow", width - CARD_PAD - 16, 30, AMBER, scale=2)
    return contents


def project_card(text, width, icon, title, subtitle, tag="", top_gap=0):
    contents = card_contents(text, width, icon, title, subtitle, tag, link=not tag)
    if top_gap:
        contents = f'<g transform="translate(0 {top_gap})">{contents}</g>'
    return svg(f"{title} | {subtitle} {tag}".strip(), width, CARD_HEIGHT + top_gap, contents)


def loadout(text):
    skills = (
        ("eye", "COMPUTER VISION", "YOLOv8 hazard detection"),
        ("track", "OBJECT TRACKING", "OpenCV tracking · face"),
        ("chart", "MODEL EVAL", "EDA · precision/recall"),
        ("shell", "LINUX & OPS", "Arch · Bash · Git"),
        ("chip", "AI & ML CORE", "Python · PyTorch"),
        ("game", "3D & GAME DEV", "OpenMesh · Amanah"),
    )
    gap = 10
    edge = (WIDTH - 2 * CARD_WIDTH - gap) // 2
    cards = []
    for index, (icon, title, subtitle) in enumerate(skills):
        row, col = divmod(index, 2)
        x, y = edge + col * (CARD_WIDTH + gap), row * (CARD_HEIGHT + gap)
        contents = card_contents(text, CARD_WIDTH, icon, title, subtitle)
        cards.append(
            f'<svg x="{x}" y="{y}" width="{CARD_WIDTH}" height="{CARD_HEIGHT}" '
            f'viewBox="0 0 {CARD_WIDTH} {CARD_HEIGHT}">{contents}</svg>'
        )
    return svg("Loadout", WIDTH, CARD_HEIGHT * 3 + gap * 2, "\n".join(cards))


def contact(text, label):
    height = 48
    contents = text.line(label, CARD_PAD, 30, HEADER)
    contents += pixel_icon("arrow", CARD_WIDTH - CARD_PAD - 16, 16, AMBER, scale=2)
    return svg(label, CARD_WIDTH, height, contents)


def build_gifs():
    with Image.open(REFS / "sprites_ref.png") as image:
        sheet = image.convert("RGB")
    with Image.open(REFS / "layout_ref.png") as image:
        layout = image.convert("RGB")
    with Image.open(REFS / "street.png") as image:
        street = image.convert("RGB")
    return {"hero.gif": hero(street), "walkbar.gif": walkbar(sheet, layout)}


def build_svgs():
    text = Lettering(REFS / "font.ttf")
    svgs = {
        "gutter": svg("", WIDTH, 1, ""),
        "section-space": svg("", WIDTH, 28, ""),
        "btn-play": primary_button(text, "PLAY DUSKY STREET"),
        "btn-light": primary_button(text, "LIGHT_SWITCH", light=True),
        "projects-heading": heading(text, "PROJECTS", "[ CODE // GAME DEV ]"),
        "openmesh": project_card(text, CARD_WIDTH, "cube", "OPENMESH STUDIO", "3D mesh tools"),
        "hyades": project_card(text, CARD_WIDTH, "graph", "HYADES", "Knowledge graph"),
        "amanah": project_card(text, WIDTH, "lock", "AMANAH", "Indie game · Dec 2026 – Present", "[ PRIVATE ]", top_gap=10),
        "loadout-heading": heading(text, "LOADOUT", "[ KAF INFOTECH // INDIE ]"),
        "loadout": loadout(text),
        "links-heading": heading(text, "LINKS", "[ EXTERNAL ]"),
        "link-github": contact(text, "GITHUB"),
        "link-linkedin": contact(text, "LINKEDIN"),
    }
    return {f"{name}.svg": source.encode("utf-8") for name, source in svgs.items()}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--svg-only", action="store_true", help="Refresh SVGs without rewriting the GIFs.")
    args = parser.parse_args()
    assets = build_svgs()
    if not args.svg_only:
        assets.update(build_gifs())
    for name, source in assets.items():
        if len(source) >= LIMIT:
            raise ValueError(f"{name} is {len(source):,} bytes (limit {LIMIT:,})")
        if name.endswith(".svg"):
            root = ElementTree.fromstring(source)
            if name.startswith(("btn-", "link-")) or name in ("openmesh.svg", "hyades.svg"):
                width = CARD_WIDTH
            else:
                width = WIDTH
            if root.attrib["viewBox"] != f'0 0 {width} {root.attrib["height"]}':
                raise ValueError(f"{name} has the wrong viewBox")
        else:
            with Image.open(BytesIO(source)) as image:
                height = 72 if name == "walkbar.gif" else 302
                if image.size != (WIDTH, height) or image.n_frames <= 4 or image.info.get("loop") != 0:
                    raise ValueError(f"{name} is not a looping GIF at the requested size")
                print(f"{name}: {image.n_frames} frames")
    ASSETS.mkdir(exist_ok=True)
    for name, source in assets.items():
        (ASSETS / name).write_bytes(source)
        print(f"{name}: {len(source):,} bytes")


if __name__ == "__main__":
    main()
