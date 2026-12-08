#!/usr/bin/env python3
"""Writes SQL that stores files in the D1 `content` / `content_chunks` tables (private storage, 2026-12-04).
Usage: d1_content.py out.sql KEY=FILE [KEY=FILE ...]. Chunks are base64 TEXT of 72,000 raw bytes so each
INSERT stays under D1's 100 KB statement limit. Re-running replaces the keys."""
import sys, hashlib, base64, mimetypes, time
CH = 72000
out = open(sys.argv[1], "w")
for arg in sys.argv[2:]:
    key, path = arg.split("=", 1)
    data = open(path, "rb").read()
    mime = {".bke": "application/octet-stream", ".md": "text/markdown; charset=utf-8", ".json": "application/json; charset=utf-8"}.get(
        path[path.rfind("."):], mimetypes.guess_type(path)[0] or "application/octet-stream")
    n = (len(data) + CH - 1) // CH
    q = key.replace("'", "''")
    out.write(f"DELETE FROM content_chunks WHERE key='{q}';\n")
    for i in range(n):
        out.write(f"INSERT INTO content_chunks(key,idx,b64) VALUES('{q}',{i},'{base64.b64encode(data[i*CH:(i+1)*CH]).decode()}');\n")
    out.write(f"INSERT OR REPLACE INTO content(key,size,sha256,mime,chunk_size,n,updated) VALUES('{q}',{len(data)},'{hashlib.sha256(data).hexdigest()}','{mime}',{CH},{n},{int(time.time())});\n")
