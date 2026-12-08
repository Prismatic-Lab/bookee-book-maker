#!/usr/bin/env python3
"""Verify / unpack a .bke (needs the key file).

usage: bke_unpack.py BOOK.bke KEY.json [OUT_DIR] [--lookup word ...]
Prints the header and container entries; with OUT_DIR extracts every entry;
with --lookup does dictionary lookups in dict.bin by binary search while
decrypting only the chunks it touches (as the app would).
"""
import zlib, sys, json, struct, hashlib, os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

class Bke:
    def __init__(self, path, key_hex):
        self.f = open(path, "rb")
        assert self.f.read(4) == b"BKE1", "bad magic"
        (hl,) = struct.unpack("<I", self.f.read(4))
        self.hb = self.f.read(hl)
        self.h = json.loads(self.hb)
        self.hh = hashlib.sha256(self.hb).digest()
        self.base = 8 + hl
        self.cs = self.h["chunk_size"]
        self.g = AESGCM(bytes.fromhex(key_hex))
        self.cache = {}
        self.decrypted = 0

    def chunk(self, i):
        if i not in self.cache:
            if self.h.get("format", 1) >= 2:
                cs = self.h["chunk_sizes"]
                self.f.seek(self.base + sum(cs[:i])); blob = self.f.read(cs[i])
            else:
                plen = min(self.cs, self.h["plain_size"] - i * self.cs)
                self.f.seek(self.base + i * (self.cs + 28)); blob = self.f.read(plen + 28)
            d = self.g.decrypt(blob[:12], blob[12:], self.hh + struct.pack("<I", i))
            if self.h.get("compression") == "deflate-raw":
                d = zlib.decompress(d, -15)
            self.cache[i] = d
            self.decrypted += 1
        return self.cache[i]

    def read(self, off, n):
        out = bytearray()
        while n > 0:
            i, o = divmod(off, self.cs)
            c = self.chunk(i)[o:o + n]
            out += c; off += len(c); n -= len(c)
        return bytes(out)

    def entries(self):
        assert self.read(0, 4) == b"BKC1"
        (cnt,) = struct.unpack("<I", self.read(4, 4))
        p, ents = 8, {}
        for _ in range(cnt):
            (nl,) = struct.unpack("<H", self.read(p, 2)); p += 2
            name = self.read(p, nl).decode(); p += nl
            off, ln = struct.unpack("<QQ", self.read(p, 16)); p += 16
            ents[name] = (off, ln)
        return ents

class Dict:
    def __init__(self, bke, off):
        self.b, self.o = bke, off
        assert bke.read(off, 4) == b"BKD1"
        (self.n,) = struct.unpack("<I", bke.read(off + 4, 4))
        self.ko = off + 8
        self.kb = self.ko + 4 * (self.n + 1)
        (klen,) = struct.unpack("<I", bke.read(self.ko + 4 * self.n, 4))
        self.vo = self.kb + klen
        self.vb = self.vo + 4 * (self.n + 1)

    def _pair(self, base, i):
        return struct.unpack("<II", self.b.read(base + 4 * i, 8))

    def key(self, i):
        a, z = self._pair(self.ko, i); return self.b.read(self.kb + a, z - a)

    def val(self, i):
        a, z = self._pair(self.vo, i); return json.loads(self.b.read(self.vb + a, z - a))

    def get(self, w):
        t, lo, hi = w.lower().encode(), 0, self.n - 1
        while lo <= hi:
            m = (lo + hi) // 2; k = self.key(m)
            if k == t: return self.val(m)
            if k < t: lo = m + 1
            else: hi = m - 1
        return None

    def lookup(self, w, depth=0):
        v = self.get(w)
        if v and "see" in v and depth < 3:
            return {"redirect": v, "target": v["see"], "entry": self.lookup(v["see"], depth + 1)}
        return v

def main():
    a = sys.argv[1:]
    look = a[a.index("--lookup") + 1:] if "--lookup" in a else []
    if "--lookup" in a: a = a[:a.index("--lookup")]
    path, keyf = a[0], a[1]
    outdir = a[2] if len(a) > 2 else None
    b = Bke(path, json.load(open(keyf))["key_hex"])
    h = {k: (v if k != "cover_jpeg_b64" else f"<{len(v)} b64 chars>") for k, v in b.h.items()}
    print("HEADER", json.dumps(h, ensure_ascii=False)[:1500])
    ents = b.entries()
    for n, (o, l) in ents.items(): print(f"  {n:28s} off={o} len={l}")
    if outdir:
        for n, (o, l) in ents.items():
            p = os.path.join(outdir, n); os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(b.read(o, l))
        print("extracted to", outdir, "chunks decrypted:", b.decrypted, "/", b.h["chunks"])
    if look:
        b.cache.clear(); b.decrypted = 0
        d = Dict(b, ents["dict.bin"][0])
        for w in look:
            r = d.lookup(w)
            print(f"LOOKUP {w}:", json.dumps(r, ensure_ascii=False)[:400])
        print("chunks decrypted for lookups:", b.decrypted)

if __name__ == "__main__":
    main()
