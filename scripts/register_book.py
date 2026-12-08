#!/usr/bin/env python3
"""Produce the D1 INSERT for a book version, with its content key K encrypted under BOOK_KEK.

usage: register_book.py KEY.json KEK_FILE REPO TAG ASSET_NAME [ASSET_ID] > book.sql
KEK_FILE holds base64 of 32 random bytes; it is created (mode 600) if missing.
Its content must be set as the Worker secret BOOK_KEK. key_enc = b64(iv || AES-GCM(KEK, K, aad="<id>/v<ver>")).
"""
import sys, os, json, base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

keyf, kekf, repo, tag, asset = sys.argv[1:6]
asset_id = sys.argv[6] if len(sys.argv) > 6 else None
k = json.load(open(keyf))
if not os.path.exists(kekf):
    fd = os.open(kekf, os.O_WRONLY | os.O_CREAT, 0o600)
    with os.fdopen(fd, "w") as f: f.write(base64.b64encode(os.urandom(32)).decode())
kek = base64.b64decode(open(kekf).read().strip())
iv = os.urandom(12)
ct = AESGCM(kek).encrypt(iv, bytes.fromhex(k["key_hex"]), f'{k["book_id"]}/v{k["version"]}'.encode())
enc = base64.b64encode(iv + ct).decode()
aid = asset_id if asset_id else "NULL"
print(f"""INSERT INTO books(id, version, repo, tag, asset_name, asset_id, key_enc, devices_max)
VALUES ('{k["book_id"]}', {int(k["version"])}, '{repo}', '{tag}', '{asset}', {aid}, '{enc}', 1)
ON CONFLICT(id) DO UPDATE SET version=excluded.version, repo=excluded.repo, tag=excluded.tag,
  asset_name=excluded.asset_name, asset_id=excluded.asset_id, key_enc=excluded.key_enc;""")
