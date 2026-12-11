#!/usr/bin/env python3
"""Pepper Plank - GD thumbnails from real gameplay screenshots.
Rules enforced: JPG only; exact sizes 512x384 / 512x512 / 200x120 /
1280x720 / 1280x550; no squeezing (crops match target aspect exactly);
200x120 and 1280x550 have NO added text, logo, or buttons; main sizes
carry the bold PEPPER PLANK title; no IP (all original art).
Usage: python3 tools/make_thumbnails.py [source.png]
Default source: verify/03-play.png (level 1 play: the queue, the
plank across the gap, pepper strings, storm clouds, the house door).
Layout (page coords, PNG y down = 640 - GUI y): top bar y 0-48,
queue members y 196-292, plank y 321-363, awning y 425-519, plank
cards and SEND/FAN buttons y 452-586 (avoided in no-text crops).
1280x720 is the title screen (title already rendered in-game).
"""
import sys
import os
from PIL import Image, ImageDraw, ImageFont

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)


def crop_exact(im, box, tw, th):
    """Crop `box` adjusted to exactly tw:th aspect, centred."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    want = tw / th
    if w / h > want:
        nw = int(h * want)
        cx = (x0 + x1) // 2
        x0, x1 = cx - nw // 2, cx + nw // 2
    else:
        nh = int(w / want)
        cy = (y0 + y1) // 2
        y0, y1 = cy - nh // 2, cy + nh // 2
    return im.crop((x0, y0, x1, y1)).resize((tw, th), Image.LANCZOS)


def add_title(im, lines, y_frac, scale=0.16):
    """Bold outlined PEPPER PLANK title, one word per line."""
    d = ImageDraw.Draw(im)
    W, H = im.size
    fs = int(W * scale)
    fills = [(204, 42, 34), (34, 96, 62)]
    while True:
        font = ImageFont.truetype(FONT, fs)
        widths = [d.textbbox((0, 0), ln, font=font,
                             stroke_width=max(2, fs // 10))[2]
                  for ln in lines]
        if max(widths) <= int(W * 0.92) or fs <= 10:
            break
        fs = int(fs * 0.92)
    lh = int(fs * 1.18)
    y = int(H * y_frac - lh * len(lines) / 2)
    for i, line in enumerate(lines):
        d.text((W // 2, y), line, font=font, fill=fills[i % len(fills)],
               stroke_width=max(2, fs // 10),
               stroke_fill=(246, 236, 214), anchor="ma")
        y += lh
    return im


def save(im, path):
    im.convert('RGB').save(path, 'JPEG', quality=90)
    print('wrote', path, im.size)


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        PROJ, 'verify', '03-play.png')
    im = Image.open(src).convert('RGB')
    out = os.path.join(PROJ, 'dist', 'gd-upload')
    os.makedirs(out, exist_ok=True)
    jobs = [
        # Queue, plank, door and clouds. Title over the sky/hills.
        ('thumbnail_512x384.jpg', (2, 48, 770, 624), 512, 384,
         ['PEPPER PLANK'], 0.11, None, 0.095),
        ('thumbnail_512x512.jpg', (40, 48, 900, 608), 512, 512,
         ['PEPPER', 'PLANK'], 0.20, None),
        # Front of queue + plank + door band, no added text, no
        # buttons (crop ends above the weight badges and cards).
        ('thumbnail_200x120.jpg', (250, 185, 750, 485), 200, 120,
         None, 0, None),
        # Title screen: PEPPER PLANK already rendered in-game.
        ('thumbnail_1280x720.jpg', (0, 0, 1136, 640), 1280, 720,
         None, 0, 'verify/01-title.png'),
        # Rooftop band: queue, plank, awning, door. No added title,
        # no buttons (crop ends above the plank cards).
        ('thumbnail_1280x550.jpg', (150, 135, 1136, 385), 1280, 550,
         None, 0, None),
    ]
    for job in jobs:
        name, box, tw, th, title, y_frac, srcname = job[:7]
        tscale = job[7] if len(job) > 7 else 0.16
        sim = Image.open(os.path.join(PROJ, srcname)).convert('RGB') \
            if srcname else im
        img = crop_exact(sim, box, tw, th)
        if title:
            img = img.convert('RGBA')
            img = add_title(img, title, y_frac, tscale)
        save(img, os.path.join(out, name))


if __name__ == '__main__':
    main()
