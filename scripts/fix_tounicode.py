#!/usr/bin/env python3
"""Repair broken /ToUnicode maps of embedded Persian (B-series) Type0 fonts.
PowerPoint->iText PDFs often carry ToUnicode bfranges that increment through
presentation forms, so Persian extracts garbled («ّسف اس پذیزش»). The embedded
TrueType subset still has a correct (3,1) cmap (Unicode -> glyph); with
Identity-H + identity CIDToGIDMap, CID == GID, so we invert that cmap and write
a fresh ToUnicode for every such font.
usage: fix_tounicode.py IN.pdf OUT.pdf"""
import sys, io, unicodedata
import pymupdf as fitz
from fontTools.ttLib import TTFont

FIX = {"\u064a": "\u06cc", "\u0649": "\u06cc", "\u0643": "\u06a9", "\u06be": "\u0647", "\u06c1": "\u0647"}

def char_for(cps):
    base = [c for c in cps if 0x0600 <= c <= 0x06FF]
    for pref in (0x06CC, 0x06A9):
        if pref in base: return chr(pref)
    for pref in (0x0647,):
        if pref in base: return chr(pref)
    if base: s = chr(base[0])
    else: s = unicodedata.normalize("NFKC", chr(cps[0]))
    if len(s) == 1 and s in FIX: s = FIX[s]
    if 0xE000 <= ord(s[0]) <= 0xF8FF: return None
    # extractors reverse a multi-char mapping inside RTL runs; store lam-alef reversed so it comes out "لا"
    if len(s) > 1 and all(0x0600 <= ord(c) <= 0x06FF for c in s): s = s[::-1]
    return s

def parse_tounicode(data):
    """minimal CMap parser: bfchar + bfrange (incrementing and array forms) -> {cid: str}"""
    import re as _re
    t = data.decode("latin1"); m = {}
    def u(h): 
        b = bytes.fromhex(h)
        try: return b.decode("utf-16-be")
        except Exception: return ""
    for blk in _re.findall(r"beginbfchar(.*?)endbfchar", t, _re.S):
        for a, b in _re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]*)>", blk): m[int(a, 16)] = u(b)
    for blk in _re.findall(r"beginbfrange(.*?)endbfrange", t, _re.S):
        for a, b, rest in _re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(\[[^\]]*\]|<[0-9A-Fa-f]+>)", blk):
            a, b = int(a, 16), int(b, 16)
            if rest.startswith("["):
                for k, h in enumerate(_re.findall(r"<([0-9A-Fa-f]*)>", rest)): m[a + k] = u(h)
            else:
                base = bytes.fromhex(rest[1:-1])
                for k in range(b - a + 1):
                    v = bytearray(base); v[-1] = (v[-1] + k) & 0xFF
                    m[a + k] = u(bytes(v).hex())
    return m

def is_ar(s): return bool(s) and all(0x0600 <= ord(c) <= 0x06FF for c in s)

def gsub_closure(t, base):
    """base: {glyphname: str}. Follow GSUB single/alternate/multiple/ligature substitutions so derived glyphs get text."""
    if "GSUB" not in t: return base
    m = dict(base)
    lookups = t["GSUB"].table.LookupList.Lookup if t["GSUB"].table.LookupList else []
    subs = []
    for lk in lookups:
        for st in lk.SubTable:
            if lk.LookupType == 7: st = st.ExtSubTable
            subs.append(st)
    for _ in range(4):
        changed = False
        for st in subs:
            tp = st.LookupType if hasattr(st, "LookupType") else None
            if hasattr(st, "mapping"):          # single (multiple-subst values are lists: skipped)
                for a, b in st.mapping.items():
                    if isinstance(b, str) and a in m and b not in m: m[b] = m[a]; changed = True
            elif hasattr(st, "alternates"):
                for a, bs in st.alternates.items():
                    for b in bs:
                        if a in m and b not in m: m[b] = m[a]; changed = True
            elif hasattr(st, "ligatures"):
                for first, ligs in st.ligatures.items():
                    for lg in ligs:
                        comps = [first] + list(lg.Component)
                        if all(c in m for c in comps) and lg.LigGlyph not in m:
                            m[lg.LigGlyph] = "".join(m[c] for c in comps); changed = True
        if not changed: break
    return m

def cmap_stream(m):
    items = sorted(m.items())
    out = ["/CIDInit /ProcSet findresource begin", "12 dict begin", "begincmap",
           "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
           "/CMapName /Adobe-Identity-UCS def", "/CMapType 2 def",
           "1 begincodespacerange", "<0000> <FFFF>", "endcodespacerange"]
    for i in range(0, len(items), 100):
        part = items[i:i + 100]
        out.append(f"{len(part)} beginbfchar")
        for gid, s in part:
            out.append("<%04X> <%s>" % (gid, "".join("%04X" % ord(c) for c in s)))
        out.append("endbfchar")
    out += ["endcmap", "CMapName currentdict /CMap defineresource pop", "end", "end"]
    return "\n".join(out).encode()

def main():
    d = fitz.open(sys.argv[1]); fixed = []
    for x in range(1, d.xref_length()):
        try:
            if d.xref_get_key(x, "Subtype")[1] != "/Type0": continue
        except Exception: continue
        name = d.xref_get_key(x, "BaseFont")[1]
        desc = d.xref_get_key(x, "DescendantFonts")
        try:
            nm, ext, _, buf = d.extract_font(x)
            if not buf: continue
            t = TTFont(io.BytesIO(buf))
            cm = t["cmap"].getcmap(3, 1)
        except Exception: continue
        if not cm or not any(0x0600 <= c <= 0x06FF or 0xFB50 <= c <= 0xFEFF for c in cm.cmap): continue
        # descendant CIDToGIDMap must be identity
        dx = int(desc[1].strip("[] ").split()[0]) if desc[0] == "array" else None
        if dx:
            c2g = d.xref_get_key(dx, "CIDToGIDMap")
            if c2g[0] not in ("null", "name"): print("skip non-identity", name); continue
        rev = {}
        for cp, g in cm.cmap.items(): rev.setdefault(t.getGlyphID(g), []).append(cp)
        m = {}
        for gid, cps in rev.items():
            s = char_for(sorted(cps))
            if s: m[gid] = s
        # glyphs reachable only through GSUB (Calibri's ligatures such as تر): text from their components
        order = t.getGlyphOrder()
        byname = {order[g]: (v[::-1] if len(v) > 1 and is_ar(v) else v) for g, v in m.items()}
        for gname, v in gsub_closure(t, byname).items():
            gid = t.getGlyphID(gname)
            if gid not in m and v:
                m[gid] = v[::-1] if len(v) > 1 and is_ar(v) else v
        tu = d.xref_get_key(x, "ToUnicode")
        orig = parse_tounicode(d.xref_stream(int(tu[1].split()[0]))) if tu[0] == "xref" else {}
        both = [g for g in m if g in orig and is_ar(m[g]) and is_ar(orig[g])]
        agree = sum(1 for g in both if unicodedata.normalize("NFKC", orig[g]).replace("\u064a", "\u06cc") in (m[g], m[g][::-1]))
        broken = len(both) >= 1 and agree < 0.8 * len(both)
        if not broken and not orig: broken = True
        new = {}
        for g, v in orig.items():
            new[g] = v[::-1] if len(v) > 1 and is_ar(v) else (FIX.get(v, v) if len(v) == 1 else v)
        changed = 0
        for g, v in m.items():
            if is_ar(v) or g not in orig:
                if new.get(g) != v: changed += 1
                new[g] = v
        broken = changed > 0
        m = new
        if tu[0] == "xref":
            d.update_stream(int(tu[1].split()[0]), cmap_stream(m))
        else:
            nx = d.get_new_xref(); d.update_object(nx, "<<>>"); d.update_stream(nx, cmap_stream(m))
            d.xref_set_key(x, "ToUnicode", f"{nx} 0 R")
        fixed.append((x, name + (" [rebuilt]" if broken else " [ligatures]"), len(m)))
    d.save(sys.argv[2], garbage=1, deflate=True)
    print(len(fixed), "fonts:", sorted(set(n for _, n, _ in fixed)))

if __name__ == "__main__":
    main()
