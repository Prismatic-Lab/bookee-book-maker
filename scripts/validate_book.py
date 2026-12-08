#!/usr/bin/env python3
"""Validate a Bookee book/exam SOURCE folder before packing (all block types incl. paragraph/list).
usage: python3 bookee/docs/validate_book.py SRC_DIR
Checks header.json fields, cover size, book.json <-> units/, unique block ids, known block types,
exercise answer keys, image files in media/, page anchors, dict.bin magic. Exit 1 on any error.
(spec/validate.py is the older C2C-only checker; it does not know paragraph/list.)"""
import sys, os, json, re

BT = {"heading", "paragraph", "list", "instruction", "skill", "reading", "image", "vocab", "table", "chart", "exercise"}
NEW_BT = {"paragraph": "0.1.12", "list": "0.1.12"}          # block type -> first app version that renders it
KINDS = {"mcq", "tf", "fill", "match", "odd", "order", "open", "note"}
EXAM_TYPES = {"mcq", "tf", "fill", "match"}
errs, warns = [], []
def E(m): errs.append(m)
def W(m): warns.append(m)

src = sys.argv[1]
h = json.load(open(os.path.join(src, "header.json"), encoding="utf-8"))
for k in ("book_id", "version", "title", "author", "summary", "description", "category"):
    if k not in h: E(f"header.json: missing {k}")
bid = h.get("book_id", "")
if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,78}", bid): E(f"header.json: book_id {bid!r} must be lowercase a-z0-9-")
if not isinstance(h.get("version"), int) or h.get("version", 0) < 1: E("header.json: version must be an int >= 1")
kind = h.get("kind", "book")
if kind not in ("book", "exam"): E("header.json: kind must be book or exam")
if h.get("language", "en") not in ("en", "fa"): W(f"header.json: language {h.get('language')} (apps know en/fa)")
if len(h.get("frequent_words", [])) > 200: W("frequent_words > 200 (packer keeps first 200)")
covers = [c for c in ("cover.jpg", "cover.webp", "cover.png") if os.path.exists(os.path.join(src, c))]
if not covers: W("no cover.jpg/.webp/.png (book will show a placeholder unless the Worker serves /cover/<id>)")
for c in covers[:1]:
    n = os.path.getsize(os.path.join(src, c))
    if n > 256 * 1024: E(f"{c} is {n} B > 256 KB (packer refuses)")
used_new = set()

def check_exam():
    ex = json.load(open(os.path.join(src, "exam.json"), encoding="utf-8"))
    if ex.get("exam_id") != bid: E("exam.json exam_id != header book_id")
    secs = ex.get("sections") or [{"items": ex.get("items", [])}]
    ids, n = set(), 0
    for s in secs:
        for it in s.get("items", []):
            n += 1; i = it.get("id")
            if not i or i in ids: E(f"exam item id missing/duplicate: {i}")
            ids.add(i); t = it.get("type")
            if t not in EXAM_TYPES: W(f"exam item {i}: type {t} unknown to apps (skipped)"); continue
            if t == "mcq":
                a = it.get("answer"); a = a[0] if isinstance(a, list) else a
                if not isinstance(a, int) or not 0 <= a < len(it.get("options", [])): E(f"{i}: mcq answer")
            if t == "tf" and not isinstance(it.get("answer"), bool): E(f"{i}: tf answer must be true/false")
            if t == "fill" and not it.get("accept"): E(f"{i}: fill needs accept[]")
            if t == "match" and (len(it.get("answer", [])) != len(it.get("left", [])) or max(it.get("answer", [0])) >= len(it.get("right", []))): E(f"{i}: match answer")
    if h.get("exam", {}).get("items") not in (None, n): W(f"header exam.items={h['exam'].get('items')} but exam.json has {n}")
    print(f"exam: {n} items")

def check_item(bid_, i, it):
    k = it.get("kind")
    if k not in KINDS: E(f"{bid_}#{i}: kind {k}"); return
    if k in ("mcq", "odd"):
        a = it.get("answer")
        if not isinstance(a, list) or not a or max(a) >= len(it.get("options", [])): E(f"{bid_}#{i}: answer must be a non-empty list of option indexes")
    if k == "tf" and not isinstance(it.get("answer"), bool): E(f"{bid_}#{i}: tf answer must be true/false")
    if k == "fill" and len(it.get("answer", [])) != it.get("q", "").count("___"): E(f"{bid_}#{i}: one answer per ___ blank")
    if k == "match" and (len(it.get("answer", [])) != len(it.get("left", [])) or max(it.get("answer", [0])) >= len(it.get("right", []))): E(f"{bid_}#{i}: match answer")
    if k == "order" and sorted(it.get("answer", [])) != list(range(len(it.get("items", [])))): E(f"{bid_}#{i}: order answer must be a permutation")
    if k == "open" and not it.get("model"): E(f"{bid_}#{i}: open needs model")

def check_book():
    b = json.load(open(os.path.join(src, "book.json"), encoding="utf-8"))
    if b.get("book_id") != bid: E("book.json book_id must equal header.json book_id")
    if b.get("version") != h.get("version"): W("book.json version != header.json version (keep them equal; the header one is what counts)")
    files = {u["file"] for u in b.get("units", [])}
    on_disk = {"units/" + f for f in os.listdir(os.path.join(src, "units")) if f.endswith(".json")}
    for f in files - on_disk: E(f"book.json lists {f} but it is missing")
    for f in on_disk - files: W(f"{f} is packed but not listed in book.json")
    nb = nq = 0
    for u in b.get("units", []):
        p = os.path.join(src, u["file"])
        if not os.path.exists(p): continue
        x = json.load(open(p, encoding="utf-8"))
        if x.get("schema") != 1 or x.get("id") != u["id"]: E(f"{u['file']}: schema must be 1 and id must equal book.json unit id")
        sec_ids = [s["id"] for s in x.get("sections", [])]
        if sec_ids != [s["id"] for s in u.get("sections", [])]: W(f"{u['file']}: section ids differ from book.json sections")
        ids = set()
        for s in x.get("sections", []):
            for bl in s.get("blocks", []):
                nb += 1; i = bl.get("id"); t = bl.get("type")
                if not i or i in ids: E(f"{u['file']}: block id missing/duplicate {i}")
                ids.add(i)
                if t not in BT: E(f"{i}: unknown type {t}"); continue
                if t in NEW_BT: used_new.add(t)
                if "page" in bl and not (isinstance(bl["page"], int) and bl["page"] > 0): E(f"{i}: page must be a positive int")
                if "lang" in bl and bl["lang"] not in ("fa", "en"): E(f"{i}: lang must be fa or en")
                if t in ("heading", "paragraph") and not bl.get("text", "").strip(): E(f"{i}: empty text")
                if t == "heading" and bl.get("level") not in (1, 2, 3): W(f"{i}: heading level should be 1-3")
                if t == "list" and not bl.get("items"): E(f"{i}: list without items")
                if t == "reading":
                    for pp in bl.get("paragraphs", []):
                        if not pp.get("sentences"): E(f"{i}: empty paragraph")
                if t == "table" and not all(isinstance(r, list) for r in bl.get("rows", [])): E(f"{i}: rows must be lists")
                if t == "image":
                    s_ = bl.get("src", "")
                    cands = [s_, "media/" + s_, "media/" + s_.rsplit("/", 1)[-1]]
                    if not any(os.path.exists(os.path.join(src, c)) for c in cands if c.startswith("media/")): E(f"{i}: image {s_} not found under media/")
                if t == "exercise":
                    for k_, it in enumerate(bl.get("items", [])): nq += 1; check_item(i, k_, it)
                txt = json.dumps(bl, ensure_ascii=False)
                if re.search(r"<[a-z/][^>]*>", txt): W(f"{i}: looks like HTML; blocks are plain text")
    if os.path.exists(os.path.join(src, "dict.bin")):
        if open(os.path.join(src, "dict.bin"), "rb").read(4) != b"BKD1": E("dict.bin: bad magic (want BKD1)")
    else: W("no dict.bin (no word lookup in this book)")
    print(f"book: {len(b.get('units', []))} units, {nb} blocks, {nq} exercise items")

(check_exam if kind == "exam" else check_book)()
if used_new: print("uses newer block types:", ", ".join(f"{t} (app {NEW_BT[t]}+)" for t in sorted(used_new)), "-> set min_app in market.json")
for w in warns: print("WARN", w)
for e in errs: print("ERR ", e)
print("OK" if not errs else f"{len(errs)} error(s)")
sys.exit(1 if errs else 0)
