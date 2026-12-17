"""Generate installer/kuzmix.ico from brand colours (no asset pipeline needed)."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "installer" / "kuzmix.ico"
SIZE = 512
ORANGE = (255, 140, 0, 255)
ORANGE_DEEP = (255, 109, 0, 255)
DARK = (10, 10, 15, 255)
WHITE = (255, 255, 255, 255)

img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

# Rounded square with a vertical brand gradient
radius = int(SIZE * 0.24)
grad = Image.new("RGBA", (SIZE, SIZE), ORANGE)
gd = ImageDraw.Draw(grad)
for y in range(SIZE):
    t = y / SIZE
    gd.line(
        [(0, y), (SIZE, y)],
        fill=(
            int(ORANGE[0] * (1 - t) + ORANGE_DEEP[0] * t),
            int(ORANGE[1] * (1 - t) + ORANGE_DEEP[1] * t),
            int(ORANGE[2] * (1 - t) + ORANGE_DEEP[2] * t),
            255,
        ),
    )
mask = Image.new("L", (SIZE, SIZE), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, SIZE - 1, SIZE - 1], radius=radius, fill=255)
img.paste(grad, (0, 0), mask)

# Chat bubble tail
d.polygon(
    [
        (SIZE * 0.30, SIZE * 0.74),
        (SIZE * 0.24, SIZE * 0.88),
        (SIZE * 0.44, SIZE * 0.78),
    ],
    fill=DARK,
)

# Bold K
font = None
for candidate in (
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
):
    try:
        font = ImageFont.truetype(candidate, int(SIZE * 0.52))
        break
    except Exception:
        continue
if font is None:
    font = ImageFont.load_default()

text = "K"
bbox = d.textbbox((0, 0), text, font=font)
w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
d.text(
    ((SIZE - w) / 2 - bbox[0], (SIZE - h) / 2 - bbox[1] - SIZE * 0.03),
    text,
    font=font,
    fill=DARK,
)

OUT.parent.mkdir(parents=True, exist_ok=True)
img.save(OUT, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print(f"wrote {OUT} ({OUT.stat().st_size/1024:.1f} KB)")
