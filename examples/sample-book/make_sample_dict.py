#!/usr/bin/env python3
"""Build a tiny dict.bin (BKD1, spec/BKE-FORMAT.md) for the sample book.
Real books use the full shared dictionary (bookee/src/c2c-1/dict.bin, built by tools/dict_build.py);
this one has a handful of words so the sample stays a few KB.
usage: python3 make_sample_dict.py dict.bin   (run inside samples/sample-book)"""
import sys, json, struct
E = {
    "trail":  {"fa": "مسیر کوهستانی، کوره‌راه", "en": [{"pos": "n", "gloss": "a path through countryside or mountains", "ex": ["The trail was quiet."]}]},
    "summit": {"fa": "قله", "en": [{"pos": "n", "gloss": "the highest point of a mountain", "ex": ["She reached the summit."]}]},
    "steady": {"fa": "یکنواخت، پیوسته", "en": [{"pos": "a", "gloss": "not changing; regular", "ex": ["a steady pace"]}]},
    "spring": {"fa": "چشمه؛ بهار", "en": [{"pos": "n", "gloss": "a place where water comes up from the ground"}, {"pos": "n", "gloss": "the season after winter"}]},
    "map":    {"fa": "نقشه", "en": [{"pos": "n", "gloss": "a drawing of an area showing roads, paths and places"}]},
    "water":  {"fa": "آب", "en": [{"pos": "n", "gloss": "the clear liquid that people drink"}]},
    "walk":   {"fa": "راه رفتن، پیاده‌روی", "en": [{"pos": "v", "gloss": "move on foot"}]},
    # redirects: inflected / irregular forms point at the lemma (optional "fa" = the form's own gloss)
    "walked": {"see": "walk"},
    "maps":   {"see": "map"},
    "left":   {"see": "leave", "fa": "p.of leave"},
    "leave":  {"fa": "ترک کردن، رفتن", "en": [{"pos": "v", "gloss": "go away from a place"}]},
}
keys = sorted(E, key=lambda k: k.lower().encode())
kb = [k.lower().encode() for k in keys]
vb = [json.dumps(E[k], ensure_ascii=False, separators=(",", ":")).encode() for k in keys]
def table(parts):
    offs, o = [], 0
    for p in parts: offs.append(o); o += len(p)
    offs.append(o)
    return struct.pack(f"<{len(offs)}I", *offs) + b"".join(parts)
out = b"BKD1" + struct.pack("<I", len(keys)) + table(kb) + table(vb)
open(sys.argv[1], "wb").write(out)
print(len(keys), "keys,", len(out), "bytes ->", sys.argv[1])
