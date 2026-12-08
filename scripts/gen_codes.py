#!/usr/bin/env python3
"""Generate purchase codes for a book.

usage: gen_codes.py BOOK_ID COUNT PLAINTEXT_OUT.txt SQL_OUT.sql
Codes: 20 Crockford base32 chars (100 bits), shown as XXXXX-XXXXX-XXXXX-XXXXX.
PLAINTEXT_OUT gets the codes (APPENDED, mode 600) — keep it out of every repo.
SQL_OUT gets INSERTs of SHA-256(normalized code) only; apply with
  wrangler d1 execute bookee --remote --file SQL_OUT.sql
"""
import sys, os, secrets, hashlib

ALPH = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"  # Crockford base32 (matches worker normalizeCode)

def new_code():
    raw = "".join(secrets.choice(ALPH) for _ in range(20))
    return raw, "-".join(raw[i:i + 5] for i in range(0, 20, 5))

def main():
    book, n, txt, sql = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    assert all(c.isalnum() or c in "-_" for c in book)
    os.makedirs(os.path.dirname(os.path.abspath(txt)), exist_ok=True)
    fd = os.open(txt, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    rows = []
    with os.fdopen(fd, "a") as f:
        for _ in range(n):
            raw, shown = new_code()
            f.write(f"{book}\t{shown}\n")
            rows.append(f"INSERT INTO codes(hash, book_id, used) VALUES ('{hashlib.sha256(raw.encode()).hexdigest()}', '{book}', 0);")
    open(sql, "w").write("\n".join(rows) + "\n")
    print(f"{n} codes appended to {txt}; SQL in {sql}")

if __name__ == "__main__":
    main()
