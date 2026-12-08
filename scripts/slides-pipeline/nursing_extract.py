#!/usr/bin/env python3
"""Stage 1 for nursing-practical-1: per-slide raw structure from the ToUnicode-fixed PDF.
usage: nursing_extract.py FIXED.pdf OUT.json
For each slide: layout lines (pdftotext -layout, bidi marks removed), number of title lines
(top-of-slide lines in the largest font, from PyMuPDF), and image boxes with a content hash."""
import sys, re, json, subprocess, hashlib
import pymupdf as fitz

pdf, out = sys.argv[1], sys.argv[2]
d = fitz.open(pdf)
txt = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", pdf, "-"], capture_output=True, text=True).stdout
pages = txt.split("\f")
rawp = subprocess.run(["pdftotext", "-enc", "UTF-8", pdf, "-"], capture_output=True, text=True).stdout.split("\f")
BIDI = re.compile("[\u200e\u200f\u202a-\u202e]")
img_use = {}
slides = []
for i, p in enumerate(d):
    lines = [BIDI.sub("", l).rstrip() for l in pages[i].split("\n")]
    rlines = [BIDI.sub("", l).rstrip() for l in rawp[i].split("\n")]
    mlines = [BIDI.sub("", l).rstrip() for l in p.get_text().split("\n")]
    H = p.rect.height
    # title: spans in the top 32% of the slide with the biggest font size
    spans = []
    for b in p.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                if s["text"].strip() and not re.fullmatch(r"[\s\d•▪■◼●\-–]+", s["text"]):
                    spans.append((round(s["size"], 1), s["bbox"][1], s["bbox"][3], s["text"], s["flags"], s["color"]))
    sizes = sorted({s[0] for s in spans}, reverse=True)
    tbands = []
    if spans:
        top = [s for s in spans if s[1] < H * 0.32]
        if top:
            mx = max(s[0] for s in top)
            body_max = max([s[0] for s in spans if s[1] >= H * 0.32] or [0])
            for s in sorted(top, key=lambda s: s[1]):
                if s[0] >= mx - 0.6 and (mx > body_max + 0.5 or len(top) <= 3):
                    if not tbands or s[1] > tbands[-1][1] - 2: tbands.append([s[1], s[2]])
                    else: tbands[-1][1] = max(tbands[-1][1], s[2])
    imgs = []
    for im in p.get_image_info(hashes=True, xrefs=True):
        r = fitz.Rect(im["bbox"]) & p.rect
        if r.is_empty: continue
        h = im.get("digest").hex() if im.get("digest") else str(im.get("xref"))
        imgs.append({"bbox": [round(v, 1) for v in r], "frac": round(r.width * r.height / (p.rect.width * p.rect.height), 3), "hash": h,
                     "w": im.get("width"), "h": im.get("height")})
        img_use.setdefault(h, set()).add(i + 1)
    # vector drawings area (diagrams drawn as shapes)
    try: ndraw = len(p.get_drawings())
    except Exception: ndraw = 0
    slides.append({"page": i + 1, "lines": lines, "raw": rlines, "mupdf": mlines, "title_lines": len(tbands), "sizes": sizes[:4], "images": imgs, "drawings": ndraw})
for s in slides:
    for im in s["images"]: im["uses"] = len(img_use[im["hash"]])
# choose layout vs raw per slide: fraction of Persian tokens that are known words (seen on >=2 slides)
from collections import Counter
TOK = re.compile(r"[\u0621-\u06CC]+")
seen = Counter()
for s in slides:
    for w in set(TOK.findall(" ".join(s["lines"])) + TOK.findall(" ".join(s["raw"])) + TOK.findall(" ".join(s["mupdf"]))): seen[w] += 1
def score(ls):
    ws = TOK.findall(" ".join(ls))
    if not ws: return 1.0
    good = sum(1 for w in ws if (len(w) > 1 or w == "و") and seen[w] >= 2)
    return good / len(ws)
for s in slides:
    sc = {"layout": score(s["lines"]), "raw": score(s["raw"]), "mupdf": score(s["mupdf"])}
    best = max(sc, key=lambda k: sc[k] + (0.03 if k == "layout" else 0))
    s["mode"] = best
    if best != "layout": s["lines"] = s[best]
    s["score"] = round(sc[best], 3); s["scores"] = {k: round(v, 3) for k, v in sc.items()}
    del s["raw"], s["mupdf"]
json.dump(slides, open(out, "w"), ensure_ascii=False, indent=0)
print(len(slides), "slides")
