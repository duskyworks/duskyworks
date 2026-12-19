# /// script
# requires-python = ">=3.11"
# dependencies = ["Pillow>=10", "fonttools>=4.47"]
# ///
"""Regenerate the README GIFs and SVGs from the local refs/ directory."""

from base64 import b64encode
from html import escape
from io import BytesIO
from pathlib import Path
from random import Random
from xml.etree import ElementTree

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
REFS = ROOT / "refs"
ASSETS = ROOT / "assets"
LIMIT = 1_500_000
WIDTH = 1000
CARD_WIDTH = 492
HEADER = 14
LABEL = 11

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


def png(image, x, y, width, height):
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    encoded = b64encode(buffer.getvalue()).decode("ascii")
    return (
        f'<image x="{x}" y="{y}" width="{width}" height="{height}" '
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
    font = ImageFont.truetype(str(REFS / "font.ttf"), 20)
    banner = "DUSKYWORKS // INDIE"
    draw.rectangle((16, 16, 36 + round(draw.textlength(banner, font=font)), 46), BG, BORDER)
    draw.text((26, 39), banner, font=font, fill=TEXT, anchor="ls")
    lamp_boxes = [(111, 117, 136, 134), (641, 126, 660, 151), (602, 262, 621, 286)]
    lamps = [scene.crop(box) for box in lamp_boxes]
    rng = Random(21)
    drops = [(rng.randrange(WIDTH), rng.randrange(320), rng.randint(2, 4)) for _ in range(66)]
    frames = []
    for index in range(48):
        frame = scene.copy()
        for lamp_index, (lamp, box) in enumerate(zip(lamps, lamp_boxes)):
            level = (1, .93, 1.04, .98, 1.02, .96)[(index // 2 + 2 * lamp_index) % 6]
            frame.paste(ImageEnhance.Brightness(lamp).enhance(level), box)
        draw = ImageDraw.Draw(frame)
        for left, top, length in drops:
            y = (top + index * 320 // 48) % 320 - 8
            x = (left - y // 2) % WIDTH
            if y > 48 or x > 280:
                for step in range(length):
                    draw.point((x - step // 2, y + step), fill="#7f7491")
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
    lamps = [ImageEnhance.Brightness(lamp).enhance(level) for level in (1, .95, .89, .97)]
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
        frames.append(frame)
    return looping_gif(frames, 90)


MENU_CSS = """
.cursor { animation: blink 1.25s steps(1) infinite; }
.led { animation: pulse 2.8s ease-in-out infinite; }
@keyframes blink { 50% { opacity: 0; } }
@keyframes pulse { 50% { opacity: .54; } }
@media (prefers-reduced-motion: reduce) { .cursor, .led { animation: none; } }
"""


def summary(text, icon, title, status=""):
    height = 44
    contents = panel(WIDTH, height, 5) + png(icon, 16, 9, 25, 25)
    contents += '<g class="cursor">' + text.line(">", 53, 29, HEADER, AMBER) + '</g>'
    contents += text.line(title, 76, 29, HEADER)
    if status:
        contents += '<g class="led">' + text.line(status, 979, 27, LABEL, AMBER, "right") + '</g>'
    return svg(f"{title} {status}".strip(), WIDTH, height, contents, MENU_CSS)


def project(text, icon, name, category):
    height = 82
    contents = panel(CARD_WIDTH, height, 6) + png(icon, 18, 24, 34, 34)
    contents += text.line(name, 69, 36, HEADER)
    contents += text.line(category, 69, 58, LABEL, MUTED)
    contents += text.line(">", 466, 46, HEADER, AMBER, "right")
    return svg(name, CARD_WIDTH, height, contents)


# One-bit loadout icons and the quest key use an 8-pixel grid.
PIXELS = {
    "key": ("11100000", "10100000", "11111111", "00100101"),
    "eye": ("00111000", "01000100", "10010010", "10010010", "01000100", "00111000"),
    "track": ("11100111", "10000001", "00111000", "00101000", "00111000", "10000001", "11100111"),
    "chart": ("10000001", "10000001", "10010001", "10010001", "11010001", "11010101", "11111111"),
    "shell": ("11111111", "10000001", "11000001", "10100001", "11001101", "10000001", "11111111"),
    "mesh": ("00011000", "00100100", "01000010", "11111111", "01000010", "00100100", "00011000"),
}


def pixel_icon(name):
    rows = PIXELS[name]
    icon = Image.new("RGBA", (8, 8))
    offset = (8 - len(rows)) // 2
    for y, row in enumerate(rows, start=offset):
        for x, bit in enumerate(row):
            if bit == "1":
                icon.putpixel((x, y), (228, 223, 213, 255))
    return icon


def key_reward(text, icon):
    contents = panel(WIDTH, 64, 5) + png(icon, 18, 16, 32, 32)
    contents += text.line("KEY ACQUIRED -> CHECK UPSTAIRS", 66, 37, HEADER, AMBER)
    return svg("KEY ACQUIRED -> CHECK UPSTAIRS", WIDTH, 64, contents)


def amanah(text):
    height = 394
    contents = panel(WIDTH, height, 6)
    contents += text.line("AMANAH", 24, 35, HEADER)
    contents += text.line("INDIE GAME DEV // DEC 2026 – PRESENT", 24, 57, LABEL, MUTED)
    contents += text.line("LOCKED ROOM // DEVLOG PENDING", 975, 35, LABEL, AMBER, "right")
    contents += rect(244, 87, 512, 288, BG, BORDER, 5)
    contents += text.line("[ DEVLOG PREVIEW SLOT ]", 500, 235, LABEL, MUTED, "center")
    return svg("Amanah indie game devlog", WIDTH, height, contents)


def loadout(text):
    skills = (
        ("eye", "COMPUTER VISION", "YOLOv8 DETECTION"),
        ("track", "OBJECT TRACKING", "OPENCV TRACKING & FACE"),
        ("chart", "MODEL EVAL", "EDA, PRECISION/RECALL"),
        ("shell", "LINUX & AUTOMATION", "ARCH, BASH, GIT"),
        ("mesh", "3D & GAME TOOLING", "PYTHON, PYTORCH, MESH"),
    )
    contents = ""
    for index, (icon, label, detail) in enumerate(skills):
        row, col = divmod(index, 2)
        x, y = col * 508, row * 70
        contents += rect(x + .5, y + .5, 491, 61, PANEL, BORDER, 5)
        contents += png(pixel_icon(icon), x + 15, y + 14, 32, 32)
        contents += text.line(label, x + 61, y + 26, HEADER)
        contents += text.line(detail, x + 61, y + 46, LABEL, MUTED)
    return svg("Skill loadout", WIDTH, 202, contents)


def contact(text, label):
    contents = '<g transform="scale(3)">'
    contents += rect(.5, .5, WIDTH / 3 - 1, 37, PANEL, BORDER, 5)
    contents += text.line(label, WIDTH / 6, 23, LABEL, AMBER, "center") + "</g>"
    return svg(label, WIDTH, 114, contents)


def light_switch(text, ash):
    ash = ash.crop(ash.getbbox())
    width = round(148 * ash.width / ash.height)
    dark = rect(0, 0, WIDTH, 1500, "#FFFFFF")
    dark += png(ash, (WIDTH - width) / 2, 676, width, 148)
    dark += text.line("my bad.", 500, 851, LABEL, BG, "center")
    light = rect(0, 0, WIDTH, 330, BG)
    light += text.line("already bright enough.", 500, 170, LABEL, TEXT, "center")
    return svg("my bad.", WIDTH, 1500, dark), svg("already bright enough.", WIDTH, 330, light)


def build():
    with Image.open(REFS / "sprites_ref.png") as image:
        sheet = image.convert("RGB")
    with Image.open(REFS / "layout_ref.png") as image:
        layout = image.convert("RGB")
    with Image.open(REFS / "street.png") as image:
        street = image.convert("RGB")
    text = Lettering(REFS / "font.ttf")
    icons = {name: keyed_crop(sheet, box) for name, box in ICON_BOXES.items()}
    graph = keyed_crop(layout, (684, 535, 708, 559), "#181520")
    key = pixel_icon("key")
    dark, light = light_switch(text, keyed_crop(sheet, ASH_BOX, tolerance=10))
    svgs = {
        "summary-alley": summary(text, icons["cube"], "INSPECT_ALLEY", "[ LIVE ]"),
        "summary-pet-cat": summary(text, key, "PET_STRAY_CAT", "[ LOCKED ]"),
        "summary-upstairs": summary(text, icons["lock"], "UPSTAIRS_DOOR", "[ PRIVATE ]"),
        "summary-loadout": summary(text, icons["term"], "SKILL_LOADOUT", "[ KAF INFOTECH // INDIE ]"),
        "summary-light-switch": summary(text, icons["bulb"], "LIGHT_SWITCH", "[ OFF ]"),
        "openmesh": project(text, icons["cube"], "OPENMESH STUDIO", "3D MESH TOOLS"),
        "hyades": project(text, graph, "HYADES", "KNOWLEDGE GRAPH"),
        "key-reward": key_reward(text, key),
        "amanah": amanah(text),
        "loadout": loadout(text),
        "light-switch-dark": dark,
        "light-switch-light": light,
    }
    for label in ("GITHUB", "LINKEDIN", "DOTFILES"):
        svgs[f"link-{label.lower()}"] = contact(text, label)
    assets = {f"{name}.svg": source.encode("utf-8") for name, source in svgs.items()}
    assets.update({"hero.gif": hero(street), "walkbar.gif": walkbar(sheet, layout)})
    return assets


def main():
    assets = build()
    for name, source in assets.items():
        if len(source) >= LIMIT:
            raise ValueError(f"{name} is {len(source):,} bytes (limit {LIMIT:,})")
        if name.endswith(".svg"):
            root = ElementTree.fromstring(source)
            width = CARD_WIDTH if name in ("openmesh.svg", "hyades.svg") else WIDTH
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
