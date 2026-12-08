#!/usr/bin/env python3
"""Stage 2 for nursing-practical-1: clean + structure every slide.
usage: nursing_clean.py slides_raw.json slides_clean.json
Per slide -> {"page", "title", "items":[{"kind":"li"|"p","text","level","n"?}], "lang"}
Text fixes: boilerplate removal, bullets, Persian letters/digits, ZWNJ, spacing, mirrored parentheses."""
import sys, re, json

FA = re.compile(r"[\u0600-\u06FF]")
LAT = re.compile(r"[A-Za-z]")
BOILER = [r"Fundamentals of Nursing Care", r"Copyright", r"F\.A\. ?Davis", r"Delmar", r"Thomson Learning", r"Pearson Education",
          r"www\.", r"themegallery", r"^Page\s*\d+$", r"^Chapter\s*\d+$", r"^[\d۰-۹٠-٩]{1,3}$", r"Click for Sound", r"^©", r"^[\-–—\s.]*$",
          r"^Fundamentals of Nursing"]
BOILER = [re.compile(p) for p in BOILER]
PUA = re.compile(r"[\uE000-\uF8FF]")
BULLET_CH = "•◼▪■●○◦➢➤►▶✓✔❖◆◇□◘▫‣⁃∙·\u2022\u25aa\u25cf"
VERBS = ("شود شوند شد شدند گیرد گیرند گردد گردند باشد باشند کند کنند کنیم کنید دهد دهند دهیم توان تواند توانند یابد یابند رود روند "
         "آید آیند رسد رسند سازد سازند نماید نمایند بخشد خورد خورند ماند گذارد گذارند کشد کشند بیند بینند پذیرد افتد افتند گویند نامند "
         "دارد دارند خواهد خواهند زند زنند بندد ریزد پوشاند گرداند شوید باید بایست بایستی گیرید کنند دانند داند شناسد آورد آورند "
         "سنجد بخشند ترسد خوابد خوابند نشیند نشینند پردازد پردازند پوشد مانند").split()
MI_VERB = re.compile(r"(?<![\u0600-\u06FF])(ن?می)\s?(" + "|".join(sorted(set(VERBS), key=len, reverse=True)) + r")(?![\u0600-\u06FF])")
ZW = "\u200c"

def boiler(t):
    return any(p.search(t) for p in BOILER)

def norm_chars(t):
    t = re.sub(r"(^|\s)-\s?([0-9٠-٩۰-۹]{1,2})(?=\s?[\u0600-\u06FF(])", r"\1\2- ", t)
    t = re.sub(r"(^|\s)\)\s?([0-9٠-٩۰-۹]{1,2})(?=\s?[\u0600-\u06FF])", r"\1\2) ", t)
    t = t.replace("ي", "ی").replace("ى", "ی").replace("ە", "ه").replace("ك", "ک").replace("ـ", "")
    t = t.replace("\u00a0", " ").replace("\u200f", "").replace("\u200e", "")
    t = re.sub(r"[٠-٩]", lambda m: chr(ord(m.group()) - 0x0660 + 0x06F0), t)
    return t

def fix_parens(t):
    if not FA.search(t): return t
    t = re.sub(r"و\)\s*\.{2,3}", "و ...)", t)
    # ")(" glued before/after a Latin/number run: "سلول )(ECF" -> "سلول (ECF)"
    t = re.sub(r"\)\(\s*([^()\u0600-\u06FF]*[A-Za-z0-9%۰-۹][^()\u0600-\u06FF]*?)\s*$", r" (\1)", t)
    t = re.sub(r"\)\(\s*([^()\u0600-\u06FF]*[A-Za-z0-9%۰-۹][^()\u0600-\u06FF]*?)\s*(?=[\u0600-\u06FF])", r" (\1) ", t)
    t = re.sub(r"\)\(", "", t) if t.count(")(") and not re.search(r"\(\S", t.replace(")(", "")) else t
    # whole-line mirrored: first bracket is ')' -> swap all
    first = re.search(r"[()]", t)
    if first and first.group() == ")" and t.count("(") == t.count(")"):
        t = t.translate(str.maketrans("()", ")("))
    t = re.sub(r"\(\)\s*([A-Za-z][^()\u0600-\u06FF]*?[A-Za-z.])(?=\s*(?:$|[\u0600-\u06FF:،]))", r"(\1)", t)
    t = re.sub(r"\(\(\s*([A-Za-z][^()\u0600-\u06FF]*?[A-Za-z.])\s*(?=$|[\u0600-\u06FF:،])", r"(\1) ", t)
    t = re.sub(r"\)\)\s*([A-Za-z][^()\u0600-\u06FF]*?[A-Za-z.])\s*$", r" (\1)", t)
    return t

def zwnj(t):
    if not FA.search(t): return t
    t = MI_VERB.sub(lambda m: m.group(1) + ZW + m.group(2), t)
    t = re.sub(r"([\u0600-\u06FF]{2,})\s(ها|های|هایی|هایش|هایشان|هاست)(?![\u0600-\u06FF])", r"\1" + ZW + r"\2", t)
    t = re.sub(r"([\u0600-\u06FF]*ه)\s(ای|ایی)(?![\u0600-\u06FF])", r"\1" + ZW + r"\2", t)
    t = re.sub(r"(?<![\u0600-\u06FF])(بی)\s(?=(اختیاری|حرکتی|قراری|خوابی|اشتهایی|حسی|هوشی|ثباتی|تفاوتی|کفایتی|نظمی|توجهی|دقتی|رنگ|علامت|ضرر|خطر|حال)(?![\u0600-\u06FF]))", r"\1" + ZW, t)
    return t

def spacing(t, rtl):
    t = re.sub(r"[ \t]+", " ", t).strip()
    if rtl:
        t = t.replace(",", "،").replace(";", "؛").replace("?", "؟")
        t = re.sub(r"%\s?([0-9۰-۹/.]+)", r"\1٪", t)
    t = re.sub(r"\s+([.،:؛!؟)])", r"\1", t)
    t = re.sub(r"([(])\s+", r"\1", t)
    t = re.sub(r"([،؛])(?=[^\s\d])", r"\1 ", t)
    t = re.sub(r":(?=[\u0600-\u06FF])", ": ", t)
    t = re.sub(r"\.(?=[\u0600-\u06FF])", ". ", t)
    t = re.sub(r"(?<=[\u0600-\u06FF])(?=[A-Za-z0-9])", " ", t)
    t = re.sub(r"(?<=[A-Za-z0-9%])(?=[\u0600-\u06FF])", " ", t)
    t = re.sub(r"(?<=[\u0600-\u06FF])(?=[(])", " ", t)
    t = re.sub(r"(?<=[)])(?=[\u0600-\u06FF])", " ", t)
    t = re.sub(r"(?<=[\u0600-\u06FF])\s(?=[۰-۹]+٪)", " ", t)
    t = re.sub(r"\.{4,}", "...", t)
    t = re.sub(r"\.\.(?!\.)", ".", t)
    t = re.sub(r"[ ]{2,}", " ", t)
    return t.strip()

NUM = re.compile(r"^\s*(?:([0-9۰-۹]{1,2})\s*[-.)–]\s*(?![0-9۰-۹])|([a-hA-H])\s*[).]\s+)")
NUM_END = re.compile(r"\s*[-.)–]\s*([0-9۰-۹]{1,2})\s*$")

def strip_bullet(t):
    """-> (text, is_bullet, n)"""
    s = t.strip()
    bul = False
    while s and (s[0] in BULLET_CH or PUA.match(s[0]) or s[0] == "-" and len(s) > 1 and s[1] != "-" and not s[1].isdigit()):
        s = s[1:].strip(); bul = True
    while s and (s[-1] in BULLET_CH or PUA.match(s[-1])):
        s = s[:-1].strip(); bul = True
    s = PUA.sub("", s).strip()
    n = None
    m = NUM.match(s)
    if m and len(s) > len(m.group(0)) + 1:
        n = m.group(1) or m.group(2); s = s[m.end():].strip(); bul = True
    return s, bul, n

def colsplit(lines):
    """Find a vertical whitespace gutter shared by most lines -> list of column-line lists (left..right) or None."""
    body = [l for l in lines if l.strip()]
    if len(body) < 3: return None
    W = max(len(l) for l in body)
    cand = []
    for l in body:
        for m in re.finditer(r"\S( {5,})\S", l):
            cand.append((m.start(1), m.end(1)))
    if len([1 for l in body if re.search(r"\S {5,}\S", l)]) < max(3, len(body) * 0.4): return None
    best = None
    for c in range(8, W - 8):
        ok = sum(1 for l in body if c >= len(l) or l[c] == " ")
        if ok == len(body):
            left = sum(1 for l in body if l[:c].strip()); right = sum(1 for l in body if l[c:].strip())
            if left >= 2 and right >= 2:
                if best is None or abs(c - W / 2) < abs(best - W / 2): best = c
    if best is None: return None
    return [[l[:best] for l in lines], [l[best:] for l in lines]]

CONNECT = ("و", "یا", "که", "را", "به", "از", "در", "با", "تا", "می", "شود", "باشد", "است", "and", "or", "of", "to", "the", "with", "in")

def structure(lines, rtl):
    """layout lines -> items (level always 0: slide indents are too noisy to trust)"""
    L = list(lines)
    while L and not L[0].strip(): L.pop(0)
    body = [l.strip() for l in L if l.strip()]
    if not body: return []
    W = max(len(x) for x in body)
    has_bul = sum(1 for l in L if l.strip() and strip_bullet(l)[1]) >= 2
    items = []
    prev_full = False; prev_end = ""; pending = False; after_colon = False
    for raw in L:
        if not raw.strip():
            prev_full = False; prev_end = "."
            continue
        txt, bul, n = strip_bullet(raw)
        if not txt:
            if bul: pending = True
            continue
        bul = bul or pending; pending = False
        first = txt.split()[0] if txt.split() else ""
        if bul or not items:
            items.append({"kind": "li" if bul else "p", "text": txt, "n": n})
            after_colon = txt.endswith(":")
        else:
            last = items[-1]
            cont = (prev_full or has_bul) and not prev_end.endswith(":")
            if not cont and not re.search(r"[.:؟!؛]$", prev_end) and (first in CONNECT or prev_end.split()[-1] in CONNECT or prev_end.endswith("،")):
                cont = True
            if after_colon and not cont:
                items.append({"kind": "li", "text": txt, "n": n})
            elif cont:
                last["text"] += " " + txt
            else:
                items.append({"kind": last["kind"], "text": txt, "n": n})
            if txt.endswith(":"): after_colon = True
        ln = len(raw.strip())
        prev_full = ln >= 0.85 * W
        prev_end = raw.strip()
    for it in items: it["level"] = 0
    return items

VOCAB = {}
AFFECTED = set()
SWAP = "یتبنثپ"
TOKRE = re.compile(r"[\u0621-\u06CC\u200c]+")
FIXLOG = []

def known(w):
    w2 = w.replace(ZW, "")
    return VOCAB.get(w, 0) + VOCAB.get(w2, 0)

def fix_tokens(t, page):
    """Calibri slides: dotted-letter confusions (تر->یر, هایی->هانی) and split words ('عملک رد').
    Only changes a token that is unknown to the vocabulary into a candidate that is known."""
    if True or page not in AFFECTED or not FA.search(t): return t  # disabled: too many false fixes; manual overrides instead
    toks = t.split(" ")
    out = []; i = 0
    while i < len(toks):
        w = toks[i]
        core = re.sub(r"[^\u0621-\u06CC\u200c]", "", w)
        if core and len(core) > 1 and not known(core):
            best = None
            # merge with next / previous token
            if i + 1 < len(toks):
                nx = re.sub(r"[^\u0621-\u06CC\u200c]", "", toks[i + 1])
                for cand, rep in ((core + nx, w + toks[i + 1]),):
                    if nx and known(cand) >= 2 and (best is None or known(cand) > best[0]): best = (known(cand), "next", rep)
            if out:
                pv = re.sub(r"[^\u0621-\u06CC\u200c]", "", out[-1])
                if pv and not known(pv) or pv and len(core) <= 2:
                    cand = pv + core
                    if known(cand) >= 2 and (best is None or known(cand) > best[0]): best = (known(cand), "prev", out[-1] + w)
            # one or two dotted-letter swaps
            pos = [k for k, ch in enumerate(core) if ch in SWAP]
            cands = set()
            for k in pos:
                for ch in SWAP:
                    if ch != core[k]: cands.add(core[:k] + ch + core[k + 1:])
            for c1 in list(cands):
                for k in [k for k, ch in enumerate(c1) if ch in SWAP]:
                    for ch in SWAP:
                        if ch != c1[k]: cands.add(c1[:k] + ch + c1[k + 1:])
            for cand in cands:
                if known(cand) >= 2 and (best is None or known(cand) > best[0]): best = (known(cand), "swap", w.replace(core, cand))
            if best:
                FIXLOG.append((page, w, best[2]))
                if best[1] == "next": out.append(best[2]); i += 2; continue
                if best[1] == "prev": out[-1] = best[2]; i += 1; continue
                w = best[2]
        out.append(w); i += 1
    return " ".join(out)

def clean_text(t, page=0):
    rtl = len(FA.findall(t)) >= len(LAT.findall(t))
    t = norm_chars(t)
    t = fix_parens(t)
    t = spacing(t, rtl)
    t = fix_tokens(t, page)
    t = fix_parens(t)
    t = re.sub(r"(?<=[\u0600-\u06FF])\(", " (", t)
    t = re.sub(r"[ ]{2,}", " ", t).strip()
    t = zwnj(t)
    return t

def process(s):
    lines = [norm_chars(l) for l in s["lines"]]
    lines = [l if not boiler(l.strip()) else "" for l in lines]
    while lines and not lines[-1].strip(): lines.pop()
    nonempty = [l for l in lines if l.strip()]
    if not nonempty: return {"page": s["page"], "title": "", "items": [], "lang": ""}
    alltext = " ".join(nonempty)
    rtl = len(FA.findall(alltext)) >= len(LAT.findall(alltext))
    # title
    tl = s["title_lines"]
    idx = [i for i, l in enumerate(lines) if l.strip()]
    title_parts = []
    if tl:
        for i in idx[:tl]:
            t, bul, _ = strip_bullet(lines[i])
            if bul or len(t) > 80: break
            title_parts.append(t); lines[i] = ""
    elif idx:
        t, bul, _ = strip_bullet(lines[idx[0]])
        if not bul and len(t) <= 60 and (len(idx) == 1 or not re.search(r"[.،]$", t)):
            title_parts.append(t); lines[idx[0]] = ""
    title = clean_text(" ".join(title_parts), s["page"]).rstrip(":： ").strip()
    title = re.sub(r"^[0-9۰-۹]{1,3}\s+|\s+[0-9۰-۹]{1,3}$", "", title).strip()
    cols = colsplit(lines) if s.get("mode", "layout") == "layout" else None
    groups = []
    if cols:
        order = [1, 0] if rtl else [0, 1]
        for k in order: groups.append(structure(cols[k], rtl))
    else:
        groups.append(structure(lines, rtl))
    items = []
    for g in groups:
        for it in g:
            t = clean_text(it["text"], s["page"])
            if not t or boiler(t): continue
            o = {"kind": it["kind"], "text": t, "level": it["level"]}
            if it.get("n"): o["n"] = norm_chars(it["n"])
            items.append(o)
    return {"page": s["page"], "title": title, "items": items, "lang": "fa" if rtl else "en", "cols": bool(cols)}

def main():
    S = json.load(open(sys.argv[1]))
    import os, collections
    here = os.path.dirname(os.path.abspath(sys.argv[1]))
    v = json.load(open(os.path.join(here, "fa_vocab.json")))
    for k, n in v.items(): VOCAB[norm_chars(k)] = VOCAB.get(norm_chars(k), 0) + n
    AFFECTED.update(json.load(open(os.path.join(here, "calibri_pages.json"))))
    doc = collections.Counter()
    for sl in S:
        if sl["page"] in AFFECTED: continue
        for w in TOKRE.findall(norm_chars(" ".join(sl["lines"]))): doc[w] += 1
    for k, n in doc.items():
        if n >= 2: VOCAB[k] = VOCAB.get(k, 0) + n
    out = [process(s) for s in S]
    json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
    json.dump(FIXLOG, open(os.path.join(here, "token_fixes.json"), "w"), ensure_ascii=False, indent=0)
    print(len(FIXLOG), "token fixes;", len(out), "slides;", sum(len(o["items"]) for o in out), "items;", sum(1 for o in out if o.get("cols")), "two-column")

if __name__ == "__main__":
    main()
