#!/usr/bin/env python3
"""Pepper Plank - all art drawn in code with PIL. No AI images, no
downloads. A Basque rooftop before a storm: white walls, green
shutters, terracotta tiles, strings of red peppers, a pergola with a
big ceiling fan, a striped awning under the gap, and the family.
PIL y is down; the game uses GUI coords (y up), so PIL top = GUI top.
PIL ImageDraw on RGBA REPLACES pixels, never blends: every
semi-transparent fill goes through blend() (alpha-composite a solid
layer) so the art has no see-through holes.
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.path.join(os.path.dirname(HERE), "art")
os.makedirs(ART, exist_ok=True)

rng = random.Random(20261211)

INK = (38, 30, 24, 255)
WHITE = (250, 246, 236, 255)
CREAM = (246, 236, 214, 255)
GREEN = (34, 96, 62, 255)
GREEN_D = (24, 70, 46, 255)
GREEN_L = (64, 138, 88, 255)
TERRA = (186, 92, 58, 255)
TERRA_D = (150, 68, 42, 255)
TERRA_L = (214, 122, 80, 255)
RED = (204, 42, 34, 255)
RED_D = (158, 28, 24, 255)
RED_L = (232, 84, 62, 255)
WOOD = (172, 124, 78, 255)
WOOD_D = (128, 88, 52, 255)
WOOD_L = (204, 160, 108, 255)
SKY_T = (74, 96, 112, 255)
SKY_B = (196, 178, 150, 255)
STORM = (66, 72, 88, 255)
STORM_D = (48, 52, 68, 255)
GOLD = (238, 186, 64, 255)
SKIN = (232, 182, 140, 255)
SKIN_D = (198, 146, 104, 255)
HAIR = (52, 38, 28, 255)
GREY = (150, 148, 144, 255)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def save(img, name):
    p = os.path.join(ART, name)
    img.save(p, "PNG")
    print("wrote", p, img.size)


def blend(img, draw_fn):
    """Draw semi-transparent shapes on a layer and composite it,
    so ImageDraw never punches see-through holes in the art."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    draw_fn(d)
    img.alpha_composite(layer)


def circle(d, cx, cy, r, fill, outline=None, width=1):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill,
              outline=outline, width=width)


def rrect(d, box, rad, fill, outline=None, width=1):
    d.rounded_rectangle(box, radius=rad, fill=fill, outline=outline,
                        width=width)


def pepper_string(d, x, y, n=6, scale=1.0, sway=0):
    """A hanging string of red peppers, top at (x, y)."""
    step = int(17 * scale)
    d.line([(x, y), (x + sway, y + n * step)], fill=GREEN_D, width=3)
    for i in range(n):
        px = x + sway * (i + 1) // n + (6 if i % 2 else -6)
        py = y + 8 + i * step
        w = int(9 * scale)
        h = int(20 * scale)
        d.polygon([(px - w, py), (px + w, py), (px, py + h)],
                  fill=RED if i % 2 else RED_L, outline=RED_D)
        d.line([(px, py), (px, py - 5)], fill=GREEN, width=3)


def roof_tiles(d, x0, y0, x1, y1):
    d.rectangle([x0, y0, x1, y1], fill=TERRA, outline=INK, width=3)
    row_h = 16
    y = y0
    r = 0
    while y < y1:
        d.line([(x0, y), (x1, y)], fill=TERRA_D, width=2)
        off = 18 if r % 2 else 0
        x = x0 + off
        while x < x1:
            d.arc([x, y - 6, x + 36, y + row_h + 6], 0, 180,
                  fill=TERRA_D, width=2)
            x += 36
        y += row_h
        r += 1
    d.rectangle([x0, y0, x1, y0 + 8], fill=TERRA_L)


def house_window(d, x, y, w=64, h=88):
    d.rectangle([x, y, x + w, y + h], fill=(120, 150, 160, 255),
                outline=INK, width=3)
    d.line([(x + w // 2, y), (x + w // 2, y + h)], fill=INK, width=2)
    d.line([(x, y + h // 2), (x + w, y + h // 2)], fill=INK, width=2)
    for sx in (x - 26, x + w + 4):
        d.rectangle([sx, y, sx + 22, y + h], fill=GREEN, outline=INK,
                    width=2)
        for sy in range(y + 8, y + h - 4, 12):
            d.line([(sx + 3, sy), (sx + 19, sy)], fill=GREEN_D, width=2)
    # flower box
    d.rectangle([x - 4, y + h, x + w + 4, y + h + 14], fill=TERRA_D,
                outline=INK, width=2)
    for fx in range(x + 6, x + w, 16):
        circle(d, fx, y + h - 2, 6, RED_L, RED_D, 1)
        circle(d, fx + 7, y + h + 2, 5, GREEN_L, GREEN_D, 1)


def background():
    # GUI layout anchors (PIL y = 640 - GUI y): queue roof surface
    # GUI y 300 -> PIL 340; gap x 500..760; right house x 760..1136;
    # awning GUI y 170 -> PIL 470; pergola top GUI 560 -> PIL 80.
    W, H = 1136, 640
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        c = tuple(int(SKY_T[i] + (SKY_B[i] - SKY_T[i]) * t)
                  for i in range(3))
        d.line([(0, y), (W, y)], fill=c + (255,))
    # Storm darkening from the right.
    blend(img, lambda gd: [gd.rectangle(
        [W - r, 0, W, 360], fill=(40, 46, 64, int(90 * (1 - r / 560))))
        for r in range(560, 0, -40)])
    d = ImageDraw.Draw(img)
    # Distant green hills + tiny Basque houses.
    d.polygon([(0, 300), (180, 210), (380, 280), (560, 200), (760, 270),
               (940, 215), (1136, 290), (1136, 640), (0, 640)],
              fill=(86, 128, 84, 255))
    d.polygon([(0, 340), (240, 270), (520, 330), (820, 265), (1136, 335),
               (1136, 640), (0, 640)], fill=(64, 106, 66, 255))
    for hx, hy, s in ((90, 262, 1.0), (300, 288, 0.8), (620, 252, 0.9),
                      (1010, 268, 0.85)):
        w, h = int(56 * s), int(40 * s)
        d.rectangle([hx, hy, hx + w, hy + h], fill=WHITE, outline=INK,
                    width=2)
        d.polygon([(hx - 6, hy), (hx + w // 2, hy - int(24 * s)),
                   (hx + w + 6, hy)], fill=TERRA, outline=INK)
        d.rectangle([hx + w // 2 - 6, hy + 14, hx + w // 2 + 6, hy + h],
                    fill=GREEN, outline=INK, width=1)
    # Left building: white wall, terracotta roof the queue stands on.
    d.rectangle([0, 340, 500, 640], fill=WHITE, outline=INK, width=3)
    roof_tiles(d, -10, 312, 512, 356)
    d.rectangle([0, 356, 500, 366], fill=GREEN, outline=INK, width=2)
    house_window(d, 90, 430)
    house_window(d, 330, 430)
    pepper_string(d, 250, 386, 7, 1.1)
    pepper_string(d, 452, 386, 6, 1.0)
    pepper_string(d, 40, 386, 6, 1.0)
    # Chimney on the left roof.
    d.rectangle([60, 252, 104, 318], fill=(176, 120, 96, 255),
                outline=INK, width=3)
    d.rectangle([52, 240, 112, 256], fill=TERRA_D, outline=INK, width=2)
    # Right house: the door everyone is crossing to.
    d.rectangle([760, 300, 1136, 640], fill=WHITE, outline=INK, width=3)
    roof_tiles(d, 742, 150, 1146, 202)
    d.polygon([(742, 202), (1146, 202), (1100, 236), (788, 236)],
              fill=TERRA_D, outline=INK)
    d.rectangle([760, 236, 1136, 248], fill=GREEN, outline=INK, width=2)
    # Stone step / terrace at door level (GUI y 300 -> PIL 340).
    d.rectangle([748, 332, 1136, 356], fill=(168, 156, 140, 255),
                outline=INK, width=3)
    # Big green door, centre x 945.
    d.rectangle([888, 248, 1002, 340], fill=GREEN, outline=INK, width=4)
    d.rectangle([900, 260, 990, 328], outline=GREEN_D, width=3)
    d.line([(945, 248), (945, 340)], fill=GREEN_D, width=3)
    circle(d, 930, 298, 6, GOLD, INK, 2)
    circle(d, 960, 298, 6, GOLD, INK, 2)
    # Warm light in the door window.
    d.rectangle([916, 262, 974, 292], fill=(255, 206, 110, 255),
                outline=INK, width=2)
    house_window(d, 796, 420)
    house_window(d, 1030, 420)
    pepper_string(d, 782, 262, 6, 1.0)
    pepper_string(d, 1110, 262, 7, 1.1)
    # Gap walls below: shadowed alley.
    d.rectangle([500, 356, 760, 640], fill=(92, 84, 78, 255),
                outline=INK, width=3)
    for y in range(380, 640, 44):
        d.line([(500, y), (760, y)], fill=(70, 62, 56, 255), width=2)
    blend(img, lambda gd: gd.rectangle([500, 356, 760, 640],
                                       fill=(20, 24, 36, 70)))
    d = ImageDraw.Draw(img)
    # Pergola over the queue: posts + beams (fan hangs in-game).
    for px in (36, 470):
        d.rectangle([px, 96, px + 14, 330], fill=WOOD_D, outline=INK,
                    width=2)
    for bx in range(10, 520, 62):
        d.rectangle([bx, 74, bx + 40, 92], fill=WOOD, outline=INK, width=2)
    d.rectangle([0, 92, 530, 108], fill=WOOD_D, outline=INK, width=2)
    # Vine + peppers on the pergola.
    for vx in range(30, 520, 34):
        circle(d, vx, 104 + (vx % 3) * 4, 13, GREEN_L, GREEN_D, 1)
    pepper_string(d, 120, 112, 6, 1.0)
    pepper_string(d, 410, 112, 6, 1.0)
    pepper_string(d, 488, 112, 5, 0.9)
    # Ground shadow at the very bottom.
    blend(img, lambda gd: gd.rectangle([0, 596, W, 640],
                                       fill=(24, 20, 16, 90)))
    save(img, "background.png")


def title():
    W, H = 700, 180
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, 84)
    lines = [("PEPPER", RED), ("PLANK", GREEN)]
    y = 8
    for text, fill in lines:
        d.text((W // 2, y), text, font=font, fill=fill,
               stroke_width=10, stroke_fill=CREAM, anchor="ma")
        y += 86
    # Little peppers flanking the title.
    pepper_string(d, 36, 18, 5, 1.2)
    pepper_string(d, W - 36, 18, 5, 1.2)
    save(img, "title.png")


# ------------------------------------------------------------ family --
def figure(kind, body, pants, skin=SKIN, hair=HAIR, dress=False,
           hat=None, bun=False, cane=False, wide=0, short=0, beard=False,
           shawl=None):
    W, H = 120, 180
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = W // 2
    top = 18 + short
    head_r = 17
    head_y = top + head_r
    # legs
    leg_top = H - 52
    if dress:
        d.polygon([(cx - 26 - wide, leg_top + 16), (cx + 26 + wide,
                   leg_top + 16), (cx + 14, top + 52), (cx - 14, top + 52)],
                  fill=body, outline=INK)
        for lx in (cx - 13, cx + 13):
            d.rectangle([lx - 6, leg_top + 14, lx + 6, H - 8],
                        fill=skin, outline=INK, width=2)
            d.ellipse([lx - 10, H - 14, lx + 12, H - 2], fill=INK)
    else:
        for lx in (cx - 13, cx + 13):
            d.rectangle([lx - 8, leg_top, lx + 8, H - 8], fill=pants,
                        outline=INK, width=2)
            d.ellipse([lx - 12, H - 14, lx + 13, H - 2], fill=INK)
        # torso
        rrect(d, [cx - 24 - wide, top + 34, cx + 24 + wide, leg_top + 8],
              10, body, INK, 3)
    if dress:
        rrect(d, [cx - 20 - wide, top + 34, cx + 20 + wide, top + 78],
              10, body, INK, 3)
    # belt / apron stripe
    d.rectangle([cx - 20 - wide, top + 74, cx + 20 + wide, top + 84],
                fill=CREAM, outline=INK, width=1)
    # arms
    for sgn in (-1, 1):
        x0 = cx + sgn * (22 + wide)
        d.line([(x0, top + 44), (x0 + sgn * 14, top + 92)],
               fill=body, width=13)
        circle(d, x0 + sgn * 15, top + 96, 7, skin, INK, 2)
    if shawl:
        d.polygon([(cx - 28, top + 40), (cx + 28, top + 40),
                   (cx, top + 92)], fill=shawl, outline=INK)
    # head
    circle(d, cx, head_y, head_r, skin, INK, 3)
    # hair arc
    d.pieslice([cx - head_r, head_y - head_r - 3, cx + head_r,
                head_y + head_r - 6], 180, 360, fill=hair)
    if bun:
        circle(d, cx, head_y - head_r - 4, 9, hair, INK, 2)
    if beard:
        d.pieslice([cx - 14, head_y - 2, cx + 14, head_y + 22], 0, 180,
                   fill=(226, 222, 214, 255))
    # eyes + smile
    circle(d, cx - 6, head_y + 1, 2.4, INK)
    circle(d, cx + 6, head_y + 1, 2.4, INK)
    d.arc([cx - 7, head_y + 2, cx + 7, head_y + 13], 15, 165, fill=INK,
          width=2)
    circle(d, cx - 12, head_y + 7, 4, (240, 150, 130, 255))
    circle(d, cx + 12, head_y + 7, 4, (240, 150, 130, 255))
    if hat == "beret":
        d.ellipse([cx - 24, head_y - head_r - 9, cx + 24,
                   head_y - head_r + 7], fill=(40, 40, 48, 255),
                  outline=INK, width=2)
        circle(d, cx, head_y - head_r - 9, 4, (40, 40, 48, 255), INK, 1)
    elif hat == "cap":
        d.pieslice([cx - 19, head_y - head_r - 6, cx + 19,
                    head_y + 8], 180, 360, fill=RED, outline=INK)
        d.ellipse([cx + 8, head_y - 12, cx + 34, head_y - 4], fill=RED_D,
                  outline=INK, width=2)
    elif hat == "scarf":
        d.pieslice([cx - 20, head_y - head_r - 5, cx + 20,
                    head_y + head_r], 180, 360, fill=CREAM, outline=INK)
        circle(d, cx + 16, head_y - 8, 6, CREAM, INK, 2)
    if cane:
        d.line([(cx + 40, top + 92), (cx + 46, H - 6)], fill=WOOD_D,
               width=5)
        d.arc([cx + 30, top + 78, cx + 48, top + 98], 270, 90,
              fill=WOOD_D, width=5)
    save(img, "member_%s.png" % kind)


def cat():
    W, H = 120, 100
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    orange = (232, 138, 60, 255)
    orange_d = (196, 104, 40, 255)
    # tail
    d.arc([6, 18, 52, 74], 90, 300, fill=orange, width=11)
    # body
    d.ellipse([30, 44, 96, 92], fill=orange, outline=INK, width=3)
    for sx in (48, 62, 76):
        d.line([(sx, 50), (sx - 3, 66)], fill=orange_d, width=5)
    # legs
    for lx in (44, 82):
        d.rectangle([lx - 6, 82, lx + 6, 97], fill=orange, outline=INK,
                    width=2)
    # head
    circle(d, 92, 40, 21, orange, INK, 3)
    for sgn in (-1, 1):
        ex = 92 + sgn * 14
        d.polygon([(ex - 8, 28), (ex + 8, 28), (ex, 8)], fill=orange,
                  outline=INK)
        d.polygon([(ex - 4, 26), (ex + 4, 26), (ex, 14)],
                  fill=(244, 170, 170, 255))
    circle(d, 85, 38, 2.6, INK)
    circle(d, 99, 38, 2.6, INK)
    d.polygon([(89, 45), (95, 45), (92, 49)], fill=RED_L, outline=INK)
    for sgn in (-1, 1):
        for wy in (44, 49):
            d.line([(92 + sgn * 8, wy), (92 + sgn * 24, wy - 2)],
                   fill=INK, width=1)
    save(img, "member_cat.png")


def family():
    cat()
    figure("kid", (240, 178, 52, 255), (52, 92, 150, 255), hat="cap",
           short=34)
    figure("cousin", (52, 150, 150, 255), (120, 84, 52, 255), short=26,
           hair=(110, 72, 40, 255))
    figure("grandma", (128, 72, 120, 255), None, dress=True, bun=True,
           hair=(226, 222, 214, 255), shawl=(240, 178, 52, 255),
           short=10)
    figure("grandpa", (96, 110, 88, 255), (84, 72, 60, 255), hat="beret",
           beard=True, cane=True, short=8)
    figure("mum", RED, None, dress=True, hair=(70, 44, 30, 255))
    figure("aunt", GREEN_L, None, dress=True, hat="scarf",
           hair=(30, 26, 24, 255))
    figure("dad", (52, 92, 150, 255), (60, 58, 66, 255), hat="beret")
    figure("uncle", (240, 240, 235, 255), (150, 68, 42, 255), wide=10,
           beard=True, hair=(40, 32, 26, 255))


# ------------------------------------------------------------ props --
def plank():
    W, H = 320, 44
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rrect(d, [2, 6, W - 2, H - 6], 6, WOOD, INK, 3)
    d.rectangle([2, 6, W - 2, 14], fill=WOOD_L)
    for i in range(7):
        y = 14 + i * 4 + rng.randint(-1, 1)
        pts = [(8 + j * 38, y + rng.randint(-2, 2)) for j in range(9)]
        d.line(pts, fill=WOOD_D, width=2)
    for kx in (70, 210):
        d.ellipse([kx - 9, 14, kx + 9, 30], outline=WOOD_D, width=2)
        circle(d, kx, 22, 3, WOOD_D)
    for nx in (18, W - 18):
        circle(d, nx, 22, 4, GREY, INK, 1)
    save(img, "plank.png")


def cracked():
    W, H = 320, 44
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for x0 in (60, 150, 240):
        pts = [(x0, 4)]
        x, y = x0, 4
        while y < H - 6:
            x += rng.randint(-14, 14)
            y += rng.randint(6, 11)
            pts.append((x, min(y, H - 4)))
        d.line(pts, fill=(52, 34, 20, 255), width=3)
        d.line([(pts[1][0], pts[1][1]), (pts[1][0] + 26, pts[1][1] + 8)],
               fill=(52, 34, 20, 255), width=2)
    save(img, "cracked.png")


def pepper():
    img = Image.new("RGBA", (64, 130), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pepper_string(d, 32, 2, 6, 1.15)
    save(img, "pepper.png")


def fan():
    W = H = 220
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = cy = W // 2
    # blades: 4 broad paddles
    for i in range(4):
        a = math.radians(45 + i * 90)
        tip_x = cx + int(100 * math.cos(a))
        tip_y = cy + int(100 * math.sin(a))
        px, py = -math.sin(a), math.cos(a)
        pts = [(cx + int(16 * px), cy + int(16 * py)),
               (tip_x + int(30 * px), tip_y + int(30 * py)),
               (tip_x - int(30 * px), tip_y - int(30 * py)),
               (cx - int(16 * px), cy - int(16 * py))]
        d.polygon(pts, fill=WOOD, outline=INK)
        d.line([(cx, cy), (tip_x, tip_y)], fill=WOOD_D, width=3)
    circle(d, cx, cy, 30, GREEN, INK, 3)
    circle(d, cx, cy, 17, GOLD, INK, 2)
    circle(d, cx, cy, 6, INK)
    save(img, "fan.png")


def cloud():
    W, H = 320, 130
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for cx, cy, r in ((70, 82, 42), (130, 58, 54), (200, 50, 60),
                      (262, 74, 46), (160, 86, 52)):
        circle(d, cx, cy, r, STORM)
    d.rectangle([40, 78, 290, 112], fill=STORM)
    for cx, cy, r in ((120, 66, 40), (205, 58, 44)):
        circle(d, cx, cy, r, (84, 92, 112, 255))
    d.rectangle([40, 104, 290, 116], fill=STORM_D)
    # rain streaks
    for rx in range(60, 290, 26):
        d.line([(rx, 118), (rx - 7, 130)], fill=(150, 180, 210, 255),
               width=3)
    save(img, "cloud.png")


def awning():
    W, H = 320, 100
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # sloped striped canopy with scalloped front edge
    stripe = 32
    for i in range(W // stripe + 1):
        x = i * stripe
        col = RED if i % 2 else CREAM
        d.polygon([(x, 26), (x + stripe, 26), (x + stripe + 10, 74),
                   (x + 10, 74)], fill=col, outline=INK)
        d.pieslice([x + 2, 58, x + stripe + 8, 92], 0, 180, fill=col,
                   outline=INK)
    d.rectangle([0, 16, W, 28], fill=WOOD_D, outline=INK, width=2)
    save(img, "awning.png")


def star():
    img = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        r = 44 if i % 2 == 0 else 19
        pts.append((48 + r * math.cos(a), 48 + r * math.sin(a)))
    d.polygon(pts, fill=GOLD, outline=INK)
    save(img, "star.png")


def lock():
    img = Image.new("RGBA", (72, 96), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.arc([14, 6, 58, 56], 180, 360, fill=GREY, width=9)
    rrect(d, [8, 40, 64, 90], 8, GOLD, INK, 3)
    circle(d, 36, 60, 8, INK)
    d.rectangle([32, 60, 40, 76], fill=INK)
    save(img, "lock.png")


def particle():
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    circle(d, 16, 16, 13, (255, 255, 255, 255))
    save(img, "particle.png")


if __name__ == "__main__":
    background()
    title()
    family()
    plank()
    cracked()
    pepper()
    fan()
    cloud()
    awning()
    star()
    lock()
    particle()
    print("art done")
