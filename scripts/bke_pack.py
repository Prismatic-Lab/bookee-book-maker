#!/usr/bin/env python3
"""Pack a source folder into a .bke file (spec/BKE-FORMAT.md v1).

usage: bke_pack.py SRC_DIR OUT.bke KEY_OUT.json

SRC_DIR layout (book):
  header.json          plain metadata (title, author, summary, description, category,
                       frequent_words, book_id, version, optional cover.jpg/.webp/.png next to it)
  book.json            manifest (goes into the encrypted container)
  units/*.json         unit files -> container names units/<file>
  dict.bin             optional, BKD1 dictionary
  media/**             optional, any files -> container names media/...
SRC_DIR layout (exam: header.json has "kind":"exam"; see spec/BKE-FORMAT.md "Exams"):
  header.json          plain metadata incl. "kind":"exam" and "exam":{items,points,time_limit_min,pass_mark}
  exam.json            the exam (container entry exam.json)
  media/**             optional
A fresh random 32-byte content key K is generated on every run and written ONLY
to KEY_OUT.json ({"key_id","key_hex"}); it is never stored in the .bke.
Requires: pip install cryptography
"""
import os, sys, json, struct, hashlib, base64, zlib
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

CHUNK = 65536

def collect(src, kind="book"):
    names = []
    if kind == "exam":
        ex = json.load(open(os.path.join(src, "exam.json"), encoding="utf-8"))
        assert ex.get("sections") or ex.get("items"), "exam.json has no sections/items"
        names.append(("exam.json", os.path.join(src, "exam.json")))
    else:
        names.append(("book.json", os.path.join(src, "book.json")))
        ud = os.path.join(src, "units")
        for f in sorted(os.listdir(ud)):
            if f.endswith(".json"):
                names.append(("units/" + f, os.path.join(ud, f)))
    md = os.path.join(src, "media")
    if os.path.isdir(md):
        for root, _, files in os.walk(md):
            for f in sorted(files):
                p = os.path.join(root, f)
                names.append(("media/" + os.path.relpath(p, md).replace(os.sep, "/"), p))
    if os.path.exists(os.path.join(src, "dict.bin")):
        names.append(("dict.bin", os.path.join(src, "dict.bin")))  # last: big, keeps small entries in early chunks
    return names

def build_bkc(names):
    datas = [open(p, "rb").read() for _, p in names]
    hdr_len = 8 + sum(2 + len(n.encode()) + 16 for n, _ in names)
    out = [b"BKC1", struct.pack("<I", len(names))]
    off = hdr_len
    for (n, _), d in zip(names, datas):
        nb = n.encode()
        out.append(struct.pack("<H", len(nb)) + nb + struct.pack("<QQ", off, len(d)))
        off += len(d)
    return b"".join(out) + b"".join(datas)

def main():
    src, out_path, key_path = sys.argv[1:4]
    meta = json.load(open(os.path.join(src, "header.json"), encoding="utf-8"))
    kind = meta.get("kind", "book")
    assert kind in ("book", "exam"), "kind must be book or exam"
    plain = build_bkc(collect(src, kind))
    chunks = (len(plain) + CHUNK - 1) // CHUNK
    header = {
        "format": 2, "kind": kind, "book_id": meta["book_id"], "version": meta["version"],
        "title": meta["title"], "author": meta["author"], "summary": meta["summary"],
        "description": meta["description"], "category": meta["category"],
        "language": meta.get("language", "en"), "ui_language": meta.get("ui_language", "fa"),
        "frequent_words": meta.get("frequent_words", [])[:200],
    }
    if kind == "exam": header["exam"] = meta.get("exam", {})
    # optional plain cover (spec/BKE-FORMAT.md "Cover image"): SRC/cover.jpg | cover.webp | cover.png, <= 256 KB
    for name, mime in (("cover.jpg", "image/jpeg"), ("cover.webp", "image/webp"), ("cover.png", "image/png")):
        cover = os.path.join(src, name)
        if os.path.exists(cover):
            cb = open(cover, "rb").read()
            assert len(cb) <= 256 * 1024, "cover > 256 KB"
            header["cover_mime"] = mime
            header["cover_b64"] = base64.b64encode(cb).decode()
            break
    comps = []
    for i in range(chunks):
        co = zlib.compressobj(9, zlib.DEFLATED, -15)
        comps.append(co.compress(plain[i * CHUNK:(i + 1) * CHUNK]) + co.flush())
    header.update({"cipher": "AES-256-GCM-CHUNKED", "compression": "deflate-raw", "chunk_size": CHUNK,
                   "plain_size": len(plain), "chunks": chunks,
                   "chunk_sizes": [12 + len(c) + 16 for c in comps],
                   "key_id": f'{meta["book_id"]}/v{meta["version"]}'})
    hb = json.dumps(header, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    hh = hashlib.sha256(hb).digest()
    key = os.urandom(32)
    g = AESGCM(key)
    with open(out_path, "wb") as f:
        f.write(b"BKE1" + struct.pack("<I", len(hb)) + hb)
        for i in range(chunks):
            nonce = os.urandom(12)
            f.write(nonce + g.encrypt(nonce, comps[i], hh + struct.pack("<I", i)))
    os.makedirs(os.path.dirname(os.path.abspath(key_path)), exist_ok=True)
    fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as kf:
        json.dump({"key_id": header["key_id"], "book_id": meta["book_id"], "version": meta["version"],
                   "key_hex": key.hex()}, kf)
    sha = hashlib.sha256(open(out_path, "rb").read()).hexdigest()
    print(json.dumps({"out": out_path, "size": os.path.getsize(out_path), "sha256": sha,
                      "plain_size": len(plain), "chunks": chunks, "key_file": key_path}))

if __name__ == "__main__":
    main()
