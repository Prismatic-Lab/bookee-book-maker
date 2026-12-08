#!/usr/bin/env python3
"""Build dict.bin (BKD1) from the full WordNet 3.1 sqlite + KOReader en-fa sqlite.

usage: dict_build.py WORDNET.sqlite ENFA.sqlite OUT/dict.bin

Layout (little-endian): b"BKD1", u32 n, u32 key_off[n+1], key bytes,
u32 val_off[n+1], value bytes. Keys lowercase, sorted bytewise (UTF-8), unique.
Value JSON:
  full entry : {"fa": "...", "en": [{"pos":"n","gloss":"...","ex":[...]}, ...]}  (either part may be absent)
  redirect   : {"see": "lemma"}  (+ optional "see_all": [...] when several lemmas, + optional "fa")
Redirects come from WordNet exception lists (went->go, children->child) and
KOReader alternate forms, only when the form has no WordNet entry of its own.
A form that is a WordNet lemma itself but also an exception form (better) keeps
its full entry and gets an optional "forms_of": ["good","well"].
"""
import sqlite3, sys, json, struct, re
from collections import defaultdict, OrderedDict

wn_path, fa_path, out = sys.argv[1:4]
wn = sqlite3.connect(wn_path)
fa = sqlite3.connect(fa_path)

# --- English senses, in WordNet frequency order, grouped per lemma ---
en = defaultdict(list)
q = """select w.lemma, w.pos, s.gloss, s.examples from words w join synsets s on s.id=w.synset
       order by w.lemma, case w.pos when 'n' then 0 when 'v' then 1 when 'a' then 2 else 3 end, w.sense"""
for lemma, pos, gloss, exs in wn.execute(q):
    sense = OrderedDict(pos=pos, gloss=gloss)
    ex = json.loads(exs or "[]")
    if ex:
        sense["ex"] = ex
    en[lemma.lower()].append(sense)

# --- Persian meanings (case-insensitive merge, dedupe) ---
far = defaultdict(list)
for word, meaning in fa.execute("select word, meaning from entries"):
    k = word.strip().lower()
    m = (meaning or "").strip()
    if k and m and m not in far[k]:
        far[k].append(m)
far = {k: " | ".join(v) for k, v in far.items()}

# --- exception forms (WordNet) ---
exc = defaultdict(list)
for pos, form, lemma in wn.execute("select pos, form, lemma from exc"):
    f, l = form.lower(), lemma.lower()
    if l != f and l not in exc[f]:
        exc[f].append(l)

entries = {}
for k in set(en) | set(far):
    v = OrderedDict()
    if k in far: v["fa"] = far[k]
    if k in en: v["en"] = en[k]
    if k in exc and k in en: v["forms_of"] = exc[k]
    entries[k] = v

n_exc = 0
for f, lemmas in exc.items():
    if f in en:
        continue
    targets = [l for l in lemmas if l in entries] or lemmas
    v = OrderedDict(see=targets[0])
    if len(targets) > 1: v["see_all"] = targets
    if f in far: v["fa"] = far[f]
    entries[f] = v; n_exc += 1

# --- KOReader alternate forms as redirects (clean words only, target must exist) ---
clean = re.compile(r"^[a-z][a-z'\- ]*$")
n_syn = 0
for word, target in fa.execute("select word, target from syn"):
    w, t = word.strip().lower(), target.strip().lower()
    if w in entries or w == t or not clean.match(w) or t not in entries:
        continue
    entries[w] = OrderedDict(see=t); n_syn += 1

keys = sorted(entries, key=lambda s: s.encode("utf-8"))
kb = [k.encode("utf-8") for k in keys]
vb = [json.dumps(entries[k], ensure_ascii=False, separators=(",", ":")).encode("utf-8") for k in keys]

def offs(parts):
    o, acc = [0], 0
    for p in parts:
        acc += len(p); o.append(acc)
    return struct.pack("<%dI" % len(o), *o)

with open(out, "wb") as f:
    f.write(b"BKD1" + struct.pack("<I", len(keys)))
    f.write(offs(kb)); f.write(b"".join(kb))
    f.write(offs(vb)); f.write(b"".join(vb))
print(json.dumps({"keys": len(keys), "wordnet_lemmas": len(en), "fa_words": len(far),
                  "exc_redirects": n_exc, "syn_redirects": n_syn, "out": out}))
