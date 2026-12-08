#!/usr/bin/env python3
"""Stage 3 for nursing-practical-1: chapters, sections, blocks, images -> bookee/src/nursing-practical-1/
usage: nursing_build.py PROJECT_ROOT
Inputs : work/nursing/slides_clean.json, work/nursing/slides_raw.json, work/nursing/fixed.pdf,
         bookee/tools/nursing_overrides.py (manual corrections, chapter map, image picks)
Outputs: bookee/src/nursing-practical-1/{book.json, units/unit-NN.json, media/*.webp} and work/nursing/review.md
Block types used (spec/book-schema.md, "Persian/RTL books"): heading, paragraph, list, table, image; every block has page = slide."""
import sys, os, re, json, io, hashlib, importlib.util
import pymupdf as fitz
from PIL import Image

P = sys.argv[1]
NOMEDIA = "--keep-media" in sys.argv
W = os.path.join(P, "work/nursing")
OUT = os.path.join(P, "bookee/src/nursing-practical-1")
UOUT = "/tmp/nsrc" if "--review" in sys.argv else OUT   # review runs keep units out of the project
spec = importlib.util.spec_from_file_location("ov", os.path.join(P, "bookee/tools/nursing_overrides.py"))
ov = importlib.util.module_from_spec(spec); spec.loader.exec_module(ov)

S = {s["page"]: s for s in json.load(open(os.path.join(W, "slides_clean.json")))}
R = {s["page"]: s for s in json.load(open(os.path.join(W, "slides_raw.json")))}
doc = fitz.open(os.path.join(W, "fixed.pdf"))
FA = re.compile(r"[\u0600-\u06FF]")
LAT = re.compile(r"[A-Za-z]")

def lang_of(t, default):
    f, l = len(FA.findall(t)), len(LAT.findall(t))
    if f == 0 and l == 0: return default
    return "fa" if f >= l * 0.5 or f > 12 else "en"

def apply_slide_overrides(p, s):
    s = json.loads(json.dumps(s))
    if p in ov.ITEMS:
        s["items"] = [x if isinstance(x, dict) else ({"kind": "li", "text": x[2:]} if x.startswith("• ") else
                      {"kind": "h", "text": x[2:]} if x.startswith("# ") else {"kind": "p", "text": x}) for x in ov.ITEMS[p]]
    for f, r in ov.REPLACE.get(p, []):
        hit = False
        if f in s["title"]: s["title"] = s["title"].replace(f, r); hit = True
        for it in s["items"]:
            if f in it["text"]: it["text"] = it["text"].replace(f, r); hit = True
        if not hit: print(f"  ! replace miss p{p}: {f!r}")
    if p in ov.TITLES: s["title"] = ov.TITLES[p]
    for f, r in ov.GLOBAL_REPLACE:
        s["title"] = s["title"].replace(f, r)
        for it in s["items"]: it["text"] = it["text"].replace(f, r)
    for f, r in getattr(ov, "GLOBAL_RE", []):
        s["title"] = re.sub(f, r, s["title"])
        for it in s["items"]: it["text"] = re.sub(f, r, it["text"])
    s["items"] = [it for it in s["items"] if it["text"].strip()]
    if hasattr(ov, "transform"): s = ov.transform(p, s)
    return s

def norm_key(s):
    return re.sub(r"[\s\u200c.،:]+", "", " ".join([s["title"]] + [i["text"] for i in s["items"]]))

def crop_image(p, spec_):
    page = doc[p - 1]
    if spec_ == "full":
        rect = page.rect
    elif isinstance(spec_, (list, tuple)):
        rect = fitz.Rect(*spec_)
    else:
        boxes = [fitz.Rect(im["bbox"]) for im in R[p]["images"] if im["uses"] <= 2 and 0.012 <= im["frac"] <= 0.6]
        if not boxes: boxes = [fitz.Rect(im["bbox"]) for im in R[p]["images"] if im["uses"] <= 2 and 0.012 <= im["frac"] <= 0.97]
        H = page.rect.height
        low = [b for b in boxes if not (b.y1 < 0.38 * H)]      # drop title banners drawn as pictures
        if low: boxes = low
        if not boxes: boxes = [page.rect]
        rect = boxes[0]
        for b in boxes[1:]: rect |= b
    rect = (rect + (-4, -4, 4, 4)) & page.rect
    pix = page.get_pixmap(matrix=fitz.Matrix(2.2, 2.2), clip=rect, alpha=False)
    im = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
    if im.width > 960: im = im.resize((960, round(im.height * 960 / im.width)), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "WEBP", quality=70, method=6)
    return b.getvalue(), im.size

def main():
    os.makedirs(os.path.join(UOUT, "units"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "media"), exist_ok=True)
    if not NOMEDIA:
        for f in os.listdir(os.path.join(OUT, "media")): os.remove(os.path.join(OUT, "media", f))
    for f in os.listdir(os.path.join(UOUT, "units")): os.remove(os.path.join(UOUT, "units", f))
    units, review, stats = [], [], {"blocks": 0, "images": 0, "dropped": [], "dupes": [], "img_bytes": 0}
    for n, ch in enumerate(ov.CHAPTERS, 1):
        uid = f"unit-{n:02d}"
        a, b = ch["pages"]
        pages = []
        for p in range(a, b + 1):
            pages.append(p); pages += ch.get("insert_after", {}).get(p, [])
        pages += ch.get("extra", [])
        sections, seen, bi = [], {}, 0
        cur = None
        review.append(f"\n\n# {n}. {ch['title']}  [{a}-{b}]")
        for p in pages:
            if p in ov.DROP:
                stats["dropped"].append(p); continue
            s = apply_slide_overrides(p, S[p])
            key = norm_key(s)
            imgs = ov.IMAGES.get(p)
            if key in seen and len(key) > 10 and not imgs:
                stats["dupes"].append((p, seen[key])); review.append(f"\n[{p}] duplicate of {seen[key]} — dropped"); continue
            seen.setdefault(key, p)
            title = s["title"].strip() or (cur["title"] if cur else ch["title"])
            if p in ov.NEW_SECTION or cur is None or (s["title"].strip() and re.sub(r"\W", "", title) != re.sub(r"\W", "", cur["title"])):
                cur = {"id": f"{uid}-s{len(sections) + 1:02d}", "title": title, "kind": "section", "blocks": []}
                sections.append(cur)
                review.append(f"\n## {title}")
            review.append(f"[{p}]")
            def add(bl):
                nonlocal bi
                bi += 1
                bl["id"] = f"{uid}-b{bi:03d}"; bl["page"] = p
                cur["blocks"].append(bl); stats["blocks"] += 1
            # body
            lst = None
            for it in s["items"]:
                lg = lang_of(it["text"], s.get("lang") or "fa")
                if it["kind"] == "h":
                    lst = None
                    add({"type": "heading", "level": 3, "text": it["text"], "lang": lg}); review.append(f"### {it['text']}"); continue
                if it["kind"] == "li":
                    item = {"text": it["text"]}
                    if it.get("n"): item["n"] = it["n"]
                    if it.get("level"): item["level"] = it["level"]
                    if lst is None or lst["lang"] != lg:
                        lst = {"type": "list", "items": [], "lang": lg}; add(lst)
                    lst["items"].append(item)
                    review.append(f"- {(it.get('n') + ') ') if it.get('n') else ''}{it['text']}")
                else:
                    lst = None
                    add({"type": "paragraph", "text": it["text"], "lang": lg}); review.append(it["text"])
            for xb in getattr(ov, "EXTRA_BLOCKS", {}).get(p, []):
                xb = json.loads(json.dumps(xb)); add(xb); review.append(f"[{xb['type']} {xb.get('title', '')}]")
            if p in ov.TABLES:
                t = ov.TABLES[p]
                rows = t["rows"] if isinstance(t, dict) else t
                bl = {"type": "table", "rows": rows, "lang": lang_of(" ".join(" ".join(r) for r in rows), "fa")}
                if isinstance(t, dict) and t.get("caption"): bl["caption"] = t["caption"]
                add(bl); review.append("| " + " |\n| ".join(" | ".join(r) for r in rows) + " |")
            if imgs:
                for k, im in enumerate(imgs if isinstance(imgs, list) else [imgs]):
                    cs = im.get("crop", "auto") if isinstance(im, dict) else im
                    name = f"media/s{p:03d}{'-' + str(k + 1) if k else ''}.webp"
                    if NOMEDIA and os.path.exists(os.path.join(OUT, name)):
                        data = open(os.path.join(OUT, name), "rb").read(); size = Image.open(io.BytesIO(data)).size
                    else:
                        data, size = crop_image(p, cs)
                        open(os.path.join(OUT, name), "wb").write(data)
                    bl = {"type": "image", "src": name, "w": size[0], "h": size[1]}
                    cap = im.get("caption") if isinstance(im, dict) else None
                    if cap: bl["caption"] = cap; bl["lang"] = lang_of(cap, "fa")
                    add(bl); stats["images"] += 1; stats["img_bytes"] += len(data)
                    review.append(f"[image {name} {size} {len(data)//1024}KB] {cap or ''}")
        sections = [sct for sct in sections if sct["blocks"]]
        unit = {"schema": 1, "id": uid, "number": n, "title": ch["title"], "lang": "fa", "pages": [a, b], "sections": sections}
        json.dump(unit, open(os.path.join(UOUT, "units", uid + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        units.append({"id": uid, "number": n, "title": ch["title"], "file": f"units/{uid}.json", "pdf_pages": [a, b],
                      "sections": [{"id": x["id"], "title": x["title"], "kind": x["kind"]} for x in sections]})
    book = {"schema": 1, "book_id": "nursing-practical-1", "version": 1, "title": "پراتیک پرستاری", "subtitle": ov.SUBTITLE,
            "language": "fa", "direction": "rtl", "units": units,
            "page_note": "page on every block = slide number of the source slide deck (609 slides); pdf_pages = slide range of the chapter"}
    json.dump(book, open(os.path.join(UOUT, "book.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open("/tmp/review.md" if "--review" in sys.argv else os.path.join(W, "review.md"), "w").write("\n".join(review))
    stats["units"] = len(units)
    if "--review" not in sys.argv: json.dump(stats, open(os.path.join(W, "build_stats.json"), "w"), indent=0)
    print(json.dumps({k: (v if not isinstance(v, list) else len(v)) for k, v in stats.items()}))

if __name__ == "__main__":
    main()
