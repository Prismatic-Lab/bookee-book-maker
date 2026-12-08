#!/usr/bin/env python3
"""Live end-to-end check of a published Bookee item, acting as a throwaway device.
usage:
  python3 bookee/docs/live_check.py BOOK_ID [--key bookee/secret/<id>-vN.key.json] [--code-file FILE --code-line N]
- Free item: uses POST /v1/free.  Paid item: needs --code-file/--code-line (a line of bookee/secret/codes-<id>.txt;
  that code is BURNED by this test -> void it afterwards with the SQL printed at the end).
- Checks: health, market.json lists the item (version/size/sha256), /cover/<id>, /v1/market/<page/cover>, /v1/free
  refusal for paid items, license issue, RSA-OAEP(SHA-1) unwrap of the content key (compared with --key if given,
  never printed), full download sha256, Range resume (206+206) joined sha256, 416 past end, 401 without token.
- Prints the cleanup SQL (test licence, device and rate-limit rows; code voiding). Run it with wrangler.
Never prints the code or the key. Requires: pip install cryptography"""
import sys, json, os, hashlib, base64, secrets, argparse, urllib.request, urllib.error, datetime
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import hashes, serialization

API = os.environ.get("BOOKEE_API", "https://bookee-license.sivrsc-dev.workers.dev")
ap = argparse.ArgumentParser(); ap.add_argument("book_id"); ap.add_argument("--key"); ap.add_argument("--code-file"); ap.add_argument("--code-line", type=int)
a = ap.parse_args()
ok = True
def check(name, cond, info=""):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name + (f"  ({info})" if info else ""))
def req(path, method="GET", body=None, headers=None):
    r = urllib.request.Request(API + path if path.startswith("/") else path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"content-type": "application/json", "user-agent": "Bookee-LiveCheck/1", **(headers or {})})
    try:
        with urllib.request.urlopen(r, timeout=120) as resp: return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as e: return e.code, dict(e.headers), e.read()

s, _, b = req("/"); check("health", s == 200, b[:60].decode(errors="replace"))
s, _, b = req("/v1/market.json"); m = json.loads(b) if s == 200 else {}
item = next((i for i in m.get("items", []) if i["id"] == a.book_id), None)
check("market.json lists item", item is not None)
item = item or {}
for k in ("cover", "page", "page_en"):
    if item.get(k):
        s, h, b = req("/v1/market/" + item[k]); check(f"market file {item[k]}", s == 200 and len(b) > 0, h.get("Content-Type", h.get("content-type", "")))
s, h, b = req("/cover/" + a.book_id)
if s == 404: print("WARN /cover/<id> 404 (no Worker cover; fine for an exam or a book whose .bke header has cover_b64)")
else: check("/cover/<id>", s == 200, f"{h.get('Content-Type', h.get('content-type'))} {len(b)} B")

priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
spki = base64.b64encode(priv.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)).decode()
dev = "livecheck-" + secrets.token_hex(8)
body = {"book_id": a.book_id, "device_id": dev, "device_pubkey_spki_b64": spki}
s, _, b = req("/v1/free", "POST", body)
if item.get("free"):
    check("/v1/free issues", s == 200, f"status {s}"); lic = json.loads(b) if s == 200 else None
else:
    check("/v1/free refuses paid item", s == 403 and b"not_free" in b, f"status {s}")
    lic = None
    if a.code_file and a.code_line:
        line = open(a.code_file).read().splitlines()[a.code_line - 1].split("\t")
        code = line[1]
        if len(line) > 2 and "VOID" in line[2]: sys.exit("that code line is marked VOID; pick another")
        s, _, b = req("/v1/redeem", "POST", {"code": code, "device_id": dev, "device_pubkey_spki_b64": spki})
        check("/v1/redeem", s == 200, f"status {s} {b[:80] if s != 200 else ''}"); lic = json.loads(b) if s == 200 else None
    else:
        print("SKIP redeem/download (paid item, no --code-file/--code-line)")
if lic:
    check("version matches market", lic.get("version") == item.get("version"), f"server v{lic.get('version')} market v{item.get('version')}")
    K = priv.decrypt(base64.b64decode(lic["wrapped_key_b64"]), padding.OAEP(mgf=padding.MGF1(hashes.SHA1()), algorithm=hashes.SHA1(), label=None))
    check("unwrapped key is 32 bytes", len(K) == 32)
    if a.key: check("unwrapped key == packer key", K.hex() == json.load(open(a.key))["key_hex"])
    d = lic["download"]; auth = {"authorization": "Bearer " + d["token"]}
    s, _, full = req(d["url"], headers=auth); sha = hashlib.sha256(full).hexdigest()
    check("full download", s == 200 and len(full) == item.get("size") and sha == item.get("sha256"), f"{len(full)} B sha {sha[:12]}…")
    mid = len(full) // 2
    s1, _, p1 = req(d["url"], headers={**auth, "range": f"bytes=0-{mid - 1}"})
    s2, _, p2 = req(d["url"], headers={**auth, "range": f"bytes={mid}-"})
    check("range resume 206+206", s1 == 206 and s2 == 206 and hashlib.sha256(p1 + p2).hexdigest() == sha)
    s, _, _ = req(d["url"], headers={**auth, "range": f"bytes={len(full) + 10}-"}); check("past end 416", s == 416)
    s, _, _ = req(d["url"]); check("no token 401", s == 401)
    L = lic["license_id"]; today = datetime.date.today().isoformat()
    print("\n-- cleanup SQL (run: npx --yes wrangler@3 d1 execute bookee --remote --yes --file cleanup.sql)")
    if not L.startswith("free-"): print(f"UPDATE codes SET used=1, license_id='void-test-{today}' WHERE license_id='{L}';")
    print(f"DELETE FROM devices WHERE license_id='{L}';\nDELETE FROM licenses WHERE id='{L}';")
    print(f"DELETE FROM rate_limits WHERE k LIKE '%dev:{dev}';")
    if not L.startswith("free-"): print(f"-- and append '\\tVOID (redeemed in live test {today}, licence deleted)' to line {a.code_line} of {a.code_file}")
print("\nALL PASS" if ok else "\nSOME CHECKS FAILED")
