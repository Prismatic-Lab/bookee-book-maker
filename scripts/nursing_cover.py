#!/usr/bin/env python3
"""Cover for nursing-practical-1: flat bottle-green leather, gilt title and rules (spec/DESIGN.md v2). No gradient, no shadow.
usage: nursing_cover.py OUT.jpg AUTHOR_LINE"""
import sys
from PIL import Image, ImageDraw, ImageFont
F = "/workspace/work/fonts/Vazirmatn-"
W, H = 640, 928
GREEN, GILT, CREAM = (0x1F, 0x3B, 0x2E), (0xB8, 0x92, 0x4A), (0xF2, 0xEA, 0xDB)
out, author = sys.argv[1], sys.argv[2]
im = Image.new("RGB", (W, H), GREEN)
d = ImageDraw.Draw(im)
# double gilt frame
for inset, w in ((34, 3), (46, 1)):
    d.rectangle([inset, inset, W - inset - 1, H - inset - 1], outline=GILT, width=w)
# spine-side strip (binding edge, right side for an RTL book)
d.rectangle([W - 22, 0, W, H], fill=(0x18, 0x2F, 0x25))
def ctext(y, s, size, weight="Bold", fill=GILT):
    f = ImageFont.truetype(F + weight + ".ttf", size, layout_engine=ImageFont.Layout.RAQM)
    bb = d.textbbox((0, 0), s, font=f, direction="rtl", language="fa")
    d.text(((W - 22 - (bb[2] - bb[0])) / 2 - bb[0], y), s, font=f, fill=fill, direction="rtl", language="fa")
    return bb[3] - bb[1]
ctext(300, "پراتیک", 92)
ctext(420, "پرستاری", 92)
cx = (W - 22) / 2
d.line([cx - 120, 572, cx + 120, 572], fill=GILT, width=2)
d.ellipse([cx - 5, 567, cx + 5, 577], fill=GILT)
ctext(612, author, 26, "Medium", CREAM)
ctext(H - 120, "Bookee", 22, "Regular", GILT)
im.save(out, "JPEG", quality=86, optimize=True)
print(out)
