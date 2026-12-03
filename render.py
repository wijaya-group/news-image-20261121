#!/usr/bin/env python3
"""Render the 21 November 2026 world-news poster ("Red Saturday Edition").

Draws a 1024x1024 picture-led poster: masthead, Tusk quote strip, a 3x2 grid
of story cards (each with its own painted scene), and a sources footer.
Every number and quote comes from the verified draft; nothing is invented.
Deterministic: same input, same bytes, every run.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W = H = 1024
HERE = Path(__file__).resolve().parent
OUT = HERE / "entry.png"

# ---------------------------------------------------------------- palette
INK = (247, 241, 230)          # near-white headline text
MUTED = (205, 191, 169)        # warm grey body text
GOLD = (233, 182, 77)
GOLD_DIM = (185, 138, 46)
RED = (194, 47, 36)
RED_BRIGHT = (255, 90, 74)
CARD_BG = (42, 18, 21)
CARD_EDGE = (107, 74, 31)
SKY_TOP = (29, 10, 13)
SKY_BOT = (46, 17, 19)

STORIES = [
    dict(
        num="01", tag=None, tag_fill=None,
        kicker="SECURITY · POLAND", kicker_col=(255, 107, 94),
        head="Russian missiles fall in Poland",
        body="Two missiles and a drone landed near the Nowa Dęba exercises — Tusk calls it an 'intentional provocation'; no casualties.",
        scene="poland",
    ),
    dict(
        num="02", tag="-5.3%", tag_fill=(20, 10, 12),
        kicker="MARKETS · NEW YORK", kicker_col=GOLD,
        head="Nasdaq plunges 5.3% in market rout",
        body="The S&P and Dow entered correction; Nvidia fell 14% and the VIX jumped to a 19-month high.",
        scene="markets",
    ),
    dict(
        num="03", tag=None, tag_fill=None,
        kicker="ESPIONAGE · COPENHAGEN", kicker_col=(127, 179, 255),
        head="Denmark foils Russian plot to kill rapper",
        body="Two men were charged over a planned killing at a Copenhagen concert; Russia's defence attaché was expelled.",
        scene="denmark",
    ),
    dict(
        num="04", tag=None, tag_fill=None,
        kicker="TECH POLICY · WASHINGTON", kicker_col=GOLD,
        head="Trump vows big tax on US data centres abroad",
        body="Firms building centres overseas face a 'tremendous tax' — he named Google's €13bn project in Finland.",
        scene="datacentres",
    ),
    dict(
        num="05", tag="2032", tag_fill=(20, 10, 12),
        kicker="NEW YORK · RIKERS", kicker_col=(127, 179, 255),
        head="Mamdani to shut Rikers Island by 2032",
        body="The first full plan to close the jail complex — four borough-based jails replace it; inmates 6,600 to 4,100.",
        scene="rikers",
    ),
    dict(
        num="06", tag="€1BN", tag_fill=(20, 10, 12),
        kicker="EUROPE · BRUSSELS", kicker_col=GOLD,
        head="EU approves €1bn joint arms buy for Ukraine",
        body="Drones, air defences and ammunition, delivered by end-2027 — part of a €6.6bn deal.",
        scene="eu",
    ),
]

QUOTE = "“It is no coincidence that these objects fell near the site of military exercises.”"
FOOTER = "Sources: Reuters · AP · BBC · CNN · WSJ · The Times · Council of the EU — All events reported on 21 November 2026"

# ---------------------------------------------------------------- fonts
FONT_DIRS = ["/usr/share/fonts/truetype/noto", "/usr/share/fonts/truetype/liberation",
             "/usr/share/fonts/truetype/dejavu"]


def font(names, size):
    for name in names:
        for d in FONT_DIRS:
            p = Path(d) / name
            if p.exists():
                return ImageFont.truetype(str(p), size)
    raise FileNotFoundError(f"none of {names} found")


def serif_black(size):
    return font(["NotoSerif-Black.ttf", "NotoSerif-Bold.ttf", "DejaVuSerif-Bold.ttf"], size)


def serif_bold(size):
    return font(["NotoSerif-Bold.ttf", "DejaVuSerif-Bold.ttf"], size)


def serif_italic(size):
    return font(["NotoSerif-Italic.ttf", "DejaVuSerif-Italic.ttf"], size)


def sans_black(size):
    return font(["NotoSansDisplay-Black.ttf", "NotoSans-Bold.ttf", "LiberationSans-Bold.ttf"], size)


def sans_bold(size):
    return font(["NotoSansDisplay-Bold.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"], size)


def sans_reg(size):
    return font(["NotoSansDisplay-Regular.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf"], size)


# ---------------------------------------------------------------- paint kit
def vgrad(w, h, top, bottom):
    """Vertical gradient image, RGB."""
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top_a = np.array(top, dtype=np.float32)[None, None, :]
    bot_a = np.array(bottom, dtype=np.float32)[None, None, :]
    arr = (top_a * (1 - t) + bot_a * t).astype(np.uint8)
    return Image.fromarray(np.repeat(arr, w, axis=1), "RGB")


def soft_disc(canvas, cx, cy, r, color, peak=140):
    """Add a soft radial glow disc onto an RGBA canvas."""
    x0, y0 = max(0, int(cx - r)), max(0, int(cy - r))
    x1, y1 = min(canvas.width, int(cx + r)), min(canvas.height, int(cy + r))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    fall = np.clip(1 - d, 0, 1) ** 2
    layer = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
    for i, c in enumerate(color):
        layer[:, :, i] = c
    layer[:, :, 3] = (fall * peak).astype(np.uint8)
    canvas.alpha_composite(Image.fromarray(layer, "RGBA"), (x0, y0))


def orb(canvas, cx, cy, r, base, hi=(255, 240, 200)):
    """Glossy sphere: dark base, bright offset highlight, rim light."""
    disc = Image.new("RGBA", (r * 2, r * 2), (0, 0, 0, 0))
    dd = ImageDraw.Draw(disc)
    dd.ellipse([0, 0, r * 2, r * 2], fill=base + (255,))
    glow = Image.new("RGBA", (r * 2, r * 2), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([int(r * 0.45), int(r * 0.3), int(r * 1.25), int(r * 1.1)],
               fill=hi + (170,))
    disc = Image.alpha_composite(disc, glow)
    canvas.alpha_composite(disc, (int(cx - r), int(cy - r)))
    d = ImageDraw.Draw(canvas)
    d.arc([cx - r, cy - r, cx + r, cy + r], start=200, end=340,
          fill=(255, 255, 255, 90), width=2)


def star5(d, cx, cy, r_out, r_in, fill):
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = math.pi * i / 5 - math.pi / 2
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    d.polygon(pts, fill=fill)


def slab(d, x, y, w, h, depth, face, top_c, side_c):
    """Extruded 3D bar: front face, lighter top, darker side."""
    d.polygon([(x + depth, y - depth), (x + w + depth, y - depth),
               (x + w, y), (x, y)], fill=top_c)
    d.polygon([(x + w, y), (x + w + depth, y - depth),
               (x + w + depth, y + h - depth), (x + w, y + h)], fill=side_c)
    d.rectangle([x, y, x + w, y + h], fill=face)


# ---------------------------------------------------------------- text kit
def wrap_lines(d, text, f, max_w):
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if d.textlength(trial, font=f) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def fit_block(d, text, maker, size, max_w, max_lines, leading):
    """Shrink the font until the wrapped text fits; raise if it cannot."""
    for s in range(size, 11, -1):
        f = maker(s)
        lines = wrap_lines(d, text, f, max_w)
        if len(lines) <= max_lines:
            return lines, f
    raise ValueError(f"text does not fit in {max_lines} lines: {text!r}")


def centred(d, text, f, cx, y, fill):
    d.text((cx - d.textlength(text, font=f) / 2, y), text, font=f, fill=fill)


# ---------------------------------------------------------------- scenes
def scene_poland(pic):
    w, h = pic.size
    sky = vgrad(w, h, (58, 14, 18), (146, 58, 26)).convert("RGBA")
    pic.paste(sky, (0, 0))
    d = ImageDraw.Draw(pic)
    soft_disc(pic, w * 0.78, h * 0.30, 90, (255, 150, 60), 110)
    soft_disc(pic, w * 0.22, h * 0.62, 60, (255, 120, 40), 90)
    # distant hills + field furrows
    d.polygon([(0, h * 0.62), (w * 0.4, h * 0.55), (w, h * 0.66), (w, h), (0, h)],
              fill=(24, 8, 10, 255))
    for i, yy in enumerate(range(int(h * 0.68), h, 12)):
        d.line([(0, yy), (w, yy - 6)], fill=(70, 30, 22, 255), width=2)
    # little church silhouette, left
    bx, by = int(w * 0.10), int(h * 0.42)
    d.rectangle([bx, by + 18, bx + 46, by + 78], fill=(12, 5, 7, 255))
    d.polygon([(bx - 4, by + 20), (bx + 23, by - 6), (bx + 50, by + 20)], fill=(12, 5, 7, 255))
    d.line([(bx + 23, by - 14), (bx + 23, by + 2)], fill=(233, 182, 77, 255), width=3)
    d.line([(bx + 16, by - 8), (bx + 30, by - 8)], fill=(233, 182, 77, 255), width=3)
    d.rectangle([bx + 18, by + 44, bx + 28, by + 78], fill=(255, 170, 60, 255))
    # missile streak with smoke
    d.line([(w * 0.52, h * 0.30), (w * 0.72, h * 0.58)], fill=(255, 235, 200, 220), width=5)
    d.line([(w * 0.50, h * 0.28), (w * 0.58, h * 0.40)], fill=(255, 255, 255, 255), width=3)
    for i, (sx, sy, sr) in enumerate([(0.60, 0.44, 7), (0.65, 0.50, 9), (0.70, 0.56, 11)]):
        soft_disc(pic, w * sx, h * sy, sr, (255, 200, 140), 70)
    soft_disc(pic, w * 0.74, h * 0.60, 26, (255, 190, 90), 190)


def scene_markets(pic):
    w, h = pic.size
    pic.paste(vgrad(w, h, (26, 8, 12), (52, 14, 16)).convert("RGBA"), (0, 0))
    d = ImageDraw.Draw(pic)
    soft_disc(pic, w * 0.85, h * 0.75, 70, (255, 190, 90), 80)
    heights = [0.78, 0.66, 0.55, 0.42, 0.30]
    tops = []
    bw, gap, base = 52, 26, h * 0.92
    for i, frac in enumerate(heights):
        x = 34 + i * (bw + gap)
        bh = h * frac
        slab(d, x, int(base - bh), bw, int(bh), 10,
             (176, 32, 26), (226, 72, 56), (110, 18, 16))
        tops.append((x + bw / 2, base - bh - 8))
    pts = tops + [(w - 40, h * 0.86)]
    d.line(pts, fill=(255, 255, 255, 235), width=3, joint="curve")
    for x, y in pts[:-1]:
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(255, 255, 255, 255),
                  outline=(176, 32, 26, 255), width=2)
    orb(pic, w * 0.88, h * 0.80, 24, (201, 154, 52))
    dd = ImageDraw.Draw(pic)
    centred(dd, "$", sans_black(26), w * 0.88, h * 0.80 - 13, (60, 38, 8, 255))


def scene_denmark(pic):
    w, h = pic.size
    pic.paste(vgrad(w, h, (10, 16, 34), (24, 30, 58)).convert("RGBA"), (0, 0))
    d = ImageDraw.Draw(pic)
    for cx in (w * 0.30, w * 0.68):
        d.polygon([(cx - 46, 0), (cx + 46, 0), (cx + 14, h * 0.95), (cx - 14, h * 0.95)],
                  fill=(150, 190, 255, 26))
    # microphone on a stand, centre, lit by the two spotlights
    orb(pic, w * 0.50, h * 0.38, 20, (140, 150, 175))
    d.line([(w * 0.50, h * 0.55), (w * 0.50, h * 0.92)], fill=(200, 205, 220, 255), width=4)
    d.line([(w * 0.44, h * 0.92), (w * 0.56, h * 0.92)], fill=(200, 205, 220, 255), width=4)
    # shield badge, left
    sx, sy = w * 0.16, h * 0.42
    d.polygon([(sx, sy - 22), (sx + 22, sy - 14), (sx + 22, sy + 12),
               (sx, sy + 30), (sx - 22, sy + 12), (sx - 22, sy - 14)],
              fill=(24, 58, 120, 255), outline=GOLD + (255,), width=2)
    d.line([(sx - 9, sy + 2), (sx - 2, sy + 10), (sx + 11, sy - 8)],
           fill=GOLD + (255,), width=4, joint="curve")
    # Danish flag, right
    fx, fy, fw, fh = int(w * 0.76), int(h * 0.30), 74, 52
    d.rectangle([fx, fy, fx + fw, fy + fh], fill=(200, 16, 46, 255))
    d.rectangle([fx + 22, fy, fx + 34, fy + fh], fill=(255, 255, 255, 255))
    d.rectangle([fx, fy + 20, fx + fw, fy + 32], fill=(255, 255, 255, 255))


def scene_datacentres(pic):
    w, h = pic.size
    pic.paste(vgrad(w, h, (14, 18, 34), (30, 34, 58)).convert("RGBA"), (0, 0))
    d = ImageDraw.Draw(pic)
    soft_disc(pic, w * 0.82, h * 0.30, 80, (255, 200, 110), 70)
    # White House dome silhouette, left
    dx, dy = int(w * 0.10), int(h * 0.58)
    d.rectangle([dx, dy + 26, dx + 84, dy + 62], fill=(90, 100, 130, 255))
    d.pieslice([dx + 22, dy - 8, dx + 62, dy + 34], 180, 360, fill=(120, 132, 165, 255))
    d.rectangle([dx + 40, dy - 18, dx + 44, dy - 8], fill=(120, 132, 165, 255))
    for i in range(5):
        d.rectangle([dx + 8 + i * 16, dy + 36, dx + 16 + i * 16, dy + 58],
                    fill=(30, 36, 58, 255))
    # server racks with LEDs
    rng = random.Random(11)
    for ri, rx in enumerate((w * 0.44, w * 0.64, w * 0.82)):
        d.rectangle([rx, h * 0.18, rx + 62, h * 0.92], fill=(12, 14, 24, 255),
                    outline=(70, 82, 110, 255), width=2)
        for row in range(9):
            for col in range(3):
                c = rng.choice([(80, 220, 130), (255, 200, 70), (90, 170, 255)])
                d.rectangle([rx + 8 + col * 18, h * 0.24 + row * 11,
                             rx + 20 + col * 18, h * 0.24 + row * 11 + 5], fill=c + (255,))
    orb(pic, w * 0.90, h * 0.78, 22, (201, 154, 52))
    dd = ImageDraw.Draw(pic)
    centred(dd, "%", sans_black(24), w * 0.90, h * 0.78 - 12, (60, 38, 8, 255))


def scene_rikers(pic):
    w, h = pic.size
    pic.paste(vgrad(w, h, (10, 14, 34), (22, 28, 52)).convert("RGBA"), (0, 0))
    d = ImageDraw.Draw(pic)
    rng = random.Random(21)
    # night skyline
    x = 0
    while x < w:
        bw = rng.randint(34, 62)
        bh = rng.randint(38, 84)
        d.rectangle([x, h * 0.62 - bh, x + bw, h * 0.62], fill=(8, 10, 24, 255))
        for _ in range(rng.randint(3, 9)):
            wx, wy = x + rng.randint(4, bw - 8), h * 0.62 - bh + rng.randint(6, bh - 10)
            d.rectangle([wx, wy, wx + 4, wy + 5], fill=(255, 205, 110, 255))
        x += bw + 4
    # water with light streaks
    d.rectangle([0, int(h * 0.62), w, h], fill=(16, 26, 48, 255))
    for i in range(7):
        y = int(h * 0.66) + i * 10
        d.line([(rng.randint(0, 120), y), (rng.randint(200, w), y)],
               fill=(90, 130, 190, 160), width=2)
    # gate, right
    gx, gy = int(w * 0.74), int(h * 0.60)
    d.rectangle([gx, gy, gx + 8, gy + 58], fill=(233, 182, 77, 255))
    d.rectangle([gx + 78, gy, gx + 86, gy + 58], fill=(233, 182, 77, 255))
    for i in range(5):
        d.line([(gx, gy + 8 + i * 10), (gx + 86, gy + 8 + i * 10)],
               fill=(233, 182, 77, 255), width=3)
    d.rectangle([gx - 4, gy - 6, gx + 90, gy + 2], fill=(233, 182, 77, 255))


def scene_eu(pic):
    w, h = pic.size
    pic.paste(vgrad(w, h, (10, 20, 44), (20, 34, 66)).convert("RGBA"), (0, 0))
    d = ImageDraw.Draw(pic)
    soft_disc(pic, w * 0.24, h * 0.48, 95, (255, 210, 90), 60)
    # ring of twelve stars
    cx, cy, rr = w * 0.24, h * 0.48, 52
    for i in range(12):
        a = 2 * math.pi * i / 12 - math.pi / 2
        star5(d, cx + rr * math.cos(a), cy + rr * math.sin(a), 9, 3.6, GOLD + (255,))
    # drone silhouette, centre-right
    bx, by = w * 0.58, h * 0.42
    d.ellipse([bx - 34, by - 12, bx + 34, by + 12], fill=(16, 18, 30, 255),
              outline=(140, 160, 200, 255), width=2)
    for sx in (-30, 30):
        d.ellipse([bx + sx - 16, by - 26, bx + sx + 16, by - 14],
                  fill=(120, 140, 175, 200))
        d.line([(bx + sx, by - 14), (bx + sx - 8, by - 4)], fill=(160, 175, 210, 255), width=2)
    d.ellipse([bx - 5, by - 5, bx + 5, by + 5], fill=(255, 80, 70, 255))
    # crates, bottom
    for i, (cx0, cw, ch) in enumerate([(0.52, 58, 30), (0.66, 46, 22), (0.78, 66, 36)]):
        x = int(w * cx0)
        y = int(h * 0.94 - ch)
        d.rectangle([x, y, x + cw, y + ch], fill=(150, 104, 52, 255),
                    outline=(90, 58, 26, 255), width=2)
        d.polygon([(x, y), (x + cw, y), (x + cw - 8, y + 8), (x + 8, y + 8)],
                  fill=(186, 138, 74, 255))
        d.line([(x + cw // 2, y), (x + cw // 2, y + ch)], fill=(90, 58, 26, 255), width=2)


SCENES = {"poland": scene_poland, "markets": scene_markets, "denmark": scene_denmark,
          "datacentres": scene_datacentres, "rikers": scene_rikers, "eu": scene_eu}

# ---------------------------------------------------------------- cards
CARD_W, CARD_H, PIC_H = 479, 246, 124
GRID_X = (24, 519)
GRID_Y = (224, 482, 740)


def draw_card(page, story, x, y):
    card = Image.new("RGBA", (CARD_W, CARD_H), CARD_BG + (255,))
    d = ImageDraw.Draw(card)
    pic = Image.new("RGBA", (CARD_W, PIC_H), (0, 0, 0, 0))
    SCENES[story["scene"]](pic)
    card.alpha_composite(pic, (0, 0))
    d.rectangle([0, PIC_H, CARD_W - 1, CARD_H - 1], outline=CARD_EDGE + (255,), width=1)
    d.rectangle([0, 0, CARD_W - 1, CARD_H - 1], outline=CARD_EDGE + (255,), width=2)
    # number badge
    d.rounded_rectangle([10, 10, 44, 36], radius=6, outline=GOLD + (255,), width=2,
                        fill=(20, 10, 12, 220))
    centred(d, story["num"], sans_bold(17), 27, 13, GOLD + (255,))
    # tag pill
    if story["tag"]:
        f = sans_bold(17)
        tw = d.textlength(story["tag"], font=f)
        d.rounded_rectangle([CARD_W - 16 - tw - 18, 10, CARD_W - 10, 36], radius=8,
                            fill=story["tag_fill"] + (235,), outline=GOLD + (255,), width=1)
        d.text((CARD_W - 16 - tw - 9, 13), story["tag"], font=f, fill=GOLD + (255,))
    # kicker
    d.text((14, PIC_H + 8), story["kicker"], font=sans_black(15),
           fill=story["kicker_col"] + (255,))
    # headline, up to two lines
    lines, hf = fit_block(d, story["head"], sans_black, 26, CARD_W - 28, 2, 26)
    yy = PIC_H + 26
    for line in lines:
        d.text((14, yy), line, font=hf, fill=INK + (255,))
        yy += 26
    # summary, up to two lines, right below the headline
    lines, bf = fit_block(d, story["body"], sans_reg, 15, CARD_W - 28, 2, 18)
    yy += 4
    for line in lines:
        d.text((14, yy), line, font=bf, fill=MUTED + (255,))
        yy += 18
    assert yy <= CARD_H + 2, f"card text overflows: {story['num']} ends at {yy}"
    page.alpha_composite(card, (x, y))


# ---------------------------------------------------------------- poster
def build():
    page = vgrad(W, H, SKY_TOP, SKY_BOT).convert("RGBA")
    d = ImageDraw.Draw(page)
    d.rectangle([5, 5, W - 6, H - 6], outline=GOLD + (255,), width=3)
    d.rectangle([14, 14, W - 15, H - 15], outline=GOLD_DIM + (255,), width=1)
    centred(d, "— RED SATURDAY EDITION —", sans_bold(19), W // 2, 28, RED_BRIGHT + (255,))
    # title, shrunk only if it ever overflows
    title = "THE WORLD IN ONE DAY"
    tf = serif_black(62)
    while d.textlength(title, font=tf) > 940 and tf.size > 30:
        tf = serif_black(tf.size - 2)
    centred(d, title, tf, W // 2, 52, INK + (255,))
    d.line([(40, 126), (W - 40, 126)], fill=GOLD + (255,), width=3)
    centred(d, "SATURDAY, 21 NOVEMBER 2026", sans_black(33), W // 2, 136, GOLD + (255,))
    # quote strip
    d.rectangle([24, 176, W - 24, 208], fill=RED + (255,))
    d.text((40, 183), "01 · POLAND", font=sans_bold(15), fill=GOLD + (255,))
    qf = serif_italic(21)
    qw = d.textlength(QUOTE, font=qf)
    d.text(((W - qw) / 2 + 40, 181), QUOTE, font=qf, fill=INK + (255,))
    # cards
    for i, story in enumerate(STORIES):
        draw_card(page, story, GRID_X[i % 2], GRID_Y[i // 2])
    # footer
    centred(d, FOOTER, sans_reg(14), W // 2, 994, (190, 170, 130, 255))
    rgb = page.convert("RGB")
    rgb.save(OUT, "PNG", optimize=True)
    im = Image.open(OUT)
    im.load()
    size = OUT.stat().st_size
    assert im.size == (1024, 1024), im.size
    assert size <= 1_048_576, size
    print(f"wrote {OUT} ({size} bytes, {im.size[0]}x{im.size[1]})")


if __name__ == "__main__":
    build()
