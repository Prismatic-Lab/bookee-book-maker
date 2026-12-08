# .bke format + licensing API contract v1 (binding for app and backend)

## File layout (all integers little-endian)
1. magic `BKE1` (4 bytes)
2. u32 header_len, then header JSON (UTF-8, NOT encrypted):
   { "format":1, "book_id":"c2c-1", "version":1, "title", "author", "summary", "description",
     "category", "language":"en", "ui_language":"fa", "frequent_words":[...<=200],
     "cover_jpeg_b64": optional small (<=40 KB),
     "cipher":"AES-256-GCM-CHUNKED", "chunk_size":65536, "plain_size":N, "chunks":M,
     "key_id":"c2c-1/v1", "header_sha256_excl": (not needed) }
   The app's search indexes these plain fields.
3. Encrypted payload: M chunks. Chunk i = nonce(12) || ciphertext(<=chunk_size) || tag(16).
   AAD = SHA-256(header JSON bytes) || u32 i. Key = 32-byte content key K (random per book version).
   Plaintext stream (concatenation of chunk plaintexts) = BKC container below. Random access: chunk = offset / chunk_size.

## BKC container (plaintext)
- magic `BKC1`, u32 entry_count, then entries: u16 name_len, name UTF-8, u64 offset, u64 length (offset relative to start of plaintext stream). Then the data.
- Entries: `book.json` (book manifest: chapters/units list, order, titles, printed page ranges), `units/unit-NN.json` (spec/book-schema.md schema, every block may carry `page` = printed page), `dict.bin`, `media/...` (optional figures/audio).

## dict.bin (dictionary inside every book)
- magic `BKD1`, u32 n, u32 key_off[n+1], key bytes (lowercase lemma/surface forms, sorted bytewise), u32 val_off[n+1], value bytes.
- value = UTF-8 JSON: {"fa":"...", "en":[{"pos":"n","gloss":"...","ex":["..."]}]} or redirect {"see":"lemma"} for inflected/exception forms. Built from WordNet 3.1 + KOReader en-fa (full, not a per-book subset — Amir's decision).
- Lookup: binary search over keys by reading only needed chunks; reader may also apply the morphological fallback (strip -s/-es/-ed/-ing etc) before giving up.

## Licensing API (Cloudflare Worker, JSON)
- POST /v1/redeem {code, device_id, device_pubkey_spki_b64} -> 200 {license_id, book_id, version, wrapped_key_b64, header_url?, download:{url, token, expires_at}, devices_used, devices_max}
- POST /v1/renew {license_id, device_id, device_pubkey_spki_b64} -> same shape (new token, re-wrapped key). Allowed if device already bound or devices_used < devices_max (2).
- Errors: 4xx {error:"invalid_code"|"code_used"|"rate_limited"|"device_limit"|"unknown_license"}.
- wrapped_key = RSA-OAEP(SHA-1, MGF1-SHA-1) of K with the device's Android Keystore RSA-2048 public key (Keystore only supports MGF1-SHA1; WebCrypto ties MGF1 to the hash, so SHA-1 for both). App unwraps inside Keystore; K never written to disk unwrapped; app stores wrapped_key only.
- download.url = GitHub REST asset URL (api.github.com/repos/<owner>/<book-repo>/releases/assets/<id>), fetched with `Authorization: Bearer <token>` + `Accept: application/octet-stream`. token = GitHub App installation token, permissions contents:read, repositories=[that book repo], <=1h.
- Codes: >=16 chars Crockford base32, stored only as SHA-256 hash in D1; consumed with atomic UPDATE ... WHERE used=0. Rate limit redeem per IP/device.
- K stored in D1 encrypted with a Worker secret (AES-GCM), or as Worker secret per book.

## Backend notes / additive clarifications (2026-12-04, backend v1 — no breaking change)
- dict.bin values, additive optional fields (readers may ignore):
  - redirect `{"see":"go"}` may also carry `"fa"` (the form's own Persian gloss, e.g. went → "p.of go") and `"see_all":[...]` when an exception form maps to several lemmas.
  - a full entry whose word is also a WordNet exception form (e.g. "better") carries `"forms_of":["good","well"]`.
  - `en[].pos` uses WordNet n/v/a/r (satellites filed under a); senses are in WordNet frequency order, grouped n, v, a, r.
- Container order: book.json, units/*, media/*, dict.bin last (small entries live in the first ~10 chunks).
- book.json: {"schema":1,"book_id","version","title","subtitle","units":[{"id","number","title","file":"units/unit-NN.json","printed_pages":[a,b],"pdf_pages":[a,b],"sections":[{"id","title","kind"}]}]}. Blocks carry no `page` yet (not derivable cheaply).
- Redeem extras: a repeated redeem of an already-used code from the SAME device_id returns 200 with that same license (lost-response retry). Other errors may include 400 {"error":"bad_request"}, 502 "upstream_error", 500 "server_error". Codes are normalized server-side: uppercase, spaces/dashes removed, I/L→1, O→0. Codes are shown as XXXXX-XXXXX-XXXXX-XXXXX (20 chars).
- Renew with a bound device_id replaces its stored pubkey (Keystore key regenerated after reinstall).
- No `header_url` field is returned in v1.

## Format v2 (2026-12-04, main agent) — current
- Header "format":2, "compression":"deflate-raw", "chunk_sizes":[stored byte length of each encrypted chunk incl. nonce+tag].
- Each 64 KiB plaintext chunk is raw-DEFLATE compressed, then AES-GCM encrypted (AAD unchanged). Chunk i offset = payload start + sum(chunk_sizes[:i]).
- c2c-1 book version 2: dist/c2c-1-v2.bke 13,309,146 B, sha256 03338c08…b02b, release tag v2 asset id 830987335; key secret/c2c-1-v2.key.json; secret/book-c2c-1.sql regenerated for v2. v1 (42.8 MB) kept on tag v1, obsolete.

## Container v2 summary (2026-12-04)
- `format:2` headers add `"compression":"deflate-raw"` and `"chunk_sizes":[…]` (stored size of every encrypted chunk incl. 12-byte nonce + 16-byte tag). Each 64 KiB slice of the BKC1 plaintext is raw-DEFLATE compressed, then AES-256-GCM encrypted with the same AAD as v1 (SHA-256(header bytes) || u32 i). Chunk i starts at payload_start + sum(chunk_sizes[:i]). `plain_size` and `chunks` refer to the uncompressed BKC1 stream. Readers accept format 1 and 2.

## Exams (2026-12-04, app 0.1.3)
An exam is published exactly like a book: same BKE1 file, same encryption, same container, same licensing (`book_id` holds the exam id; the Worker treats it as any item id).

### Plain header
- `"kind"`: `"book"` (default when absent) or `"exam"`. Apps show `exam` items in **Tests** only, never in the Library; books never in Tests.
- `"exam"`: optional plain summary so the app can list an exam without decrypting it: `{"items":20,"points":22,"time_limit_min":25,"pass_mark":60,"for_book":"c2c-1"}` (all optional).
- Other fields as for books (title, author, summary, description, category, frequent_words, cover_jpeg_b64…).

### Container
- Entry `exam.json` (required), optional `media/...`. No `book.json`, `units/`, or `dict.bin`.

### exam.json
```
{ "schema":1, "exam_id":"c2c-1-exam-1", "version":1,
  "title":"…", "description":"…",
  "time_limit_min":25,            // optional; absent/0 = no limit; on expiry the app submits automatically
  "pass_mark":60,                 // optional, percent of total points; absent = no pass/fail
  "sections":[
    { "id":"s1", "title":"…", "instruction":"…", "instruction_fa":"…",   // all optional except items
      "passage": {"title":"…", "paragraphs":["…","…"]},                   // optional shared reading text (or {"text":"p1\n\np2"} or a plain string)
      "items":[ ITEM, … ] } ] }
```
A file may give top-level `"items"` instead of `"sections"` (treated as one untitled section).

ITEM — common fields: `id` (unique in the exam; attempts store answers by it), `type`, `q` (prompt), `points` (default 1), `explain` (optional, shown in the review).
- `mcq` (single answer): `"options":["…","…"]`, `"answer": 2` (0-based index; `[2]` also accepted).
- `tf`: `"answer": true|false`.
- `fill`: `"accept":["continue","keep on"]` — the learner's text matches if, after normalisation, it equals any accepted answer. Normalisation: trim, collapse inner whitespace, lowercase, curly quotes → straight, trailing `.`/`!`/`?` removed.
- `match`: `"left":[…]`, `"right":[…]`, `"answer":[r0, r1, …]` = right index for each left entry. Partial credit: points × correct pairs ÷ pairs (rounded to 0.01).
Unknown item types are skipped by apps that don't know them (the plain `exam.items` count may then differ).

### Scoring and storage (app)
score = sum of item points earned; percent = score ÷ total × 100; passed = percent ≥ pass_mark. Each submitted attempt is stored in the learner DB (`exam_attempts`, schema v3): exam id, exam version, started/finished, score, max, pct, passed, answers JSON {item_id: answer}, result JSON {item_id: points}.

### Tools
- `bookee/tools/bke_pack.py SRC OUT.bke KEY.json` — when `SRC/header.json` has `"kind":"exam"`, packs `SRC/exam.json` (+ media) and writes `kind`/`exam` into the plain header.
- `bookee/tools/prep_c2c1_exam1.py` — builds the sample source `bookee/src/c2c-1-exam-1/`.
- D1 `books` has an additive column `kind TEXT NOT NULL DEFAULT 'book'`; `/v1/redeem` and `/v1/renew` responses now also carry `"kind"` (additive; apps decide from the downloaded header).

## Cover image (2026-12-04, app 0.1.4)
Optional, plain (NOT encrypted), in the BKE1 header JSON, for books and exams alike:
- `"cover_b64"`: base64 of the image file; `"cover_mime"`: `"image/jpeg"` (default when absent), `"image/webp"` or `"image/png"`.
- Recommended: the real front cover, cropped, ~600–900 px tall (portrait ~0.69 ratio), JPEG q≈78 or WebP, ≤ 256 KB (packer limit). Header length limit stays 4 MB.
- Legacy `"cover_jpeg_b64"` (format v1 notes, ≤40 KB) is still read; apps prefer `cover_b64`.
- The header is part of the AAD, so a cover can only be added by re-packing (new book version + key). Existing installs therefore get covers from the server instead:
  - **Worker** `GET|HEAD /cover/<book_id>` → 200 image (`content-type` = its mime, `cache-control: public, max-age=86400`, `ETag "<id>-<v>"`, 304 on If-None-Match) or 404 `{"error":"not_found"}`. Public, no auth. Images live in `bookee/worker/covers/` and are listed in `worker/src/covers.js` (bundled as Data modules); add one + `npx wrangler@3 deploy`.
- App order (0.1.4+): header cover → cached copy `filesDir/covers/<id>.img` → fetch once from `{api}/cover/<id>` and cache (a miss is remembered 24 h) → placeholder letter. Book files are never re-downloaded or modified for covers.
- `bookee/tools/bke_pack.py` embeds `SRC/cover.jpg|.webp|.png` as `cover_b64`/`cover_mime`. `bookee/src/c2c-1/cover.jpg` is staged for the next c2c-1 repack.

## Free items (2026-12-04, app 0.1.8) — additive
- D1 `books.free INTEGER NOT NULL DEFAULT 0` (migration `worker/migrations/2026-12-04-free.sql`). 1 = may be issued without a code.
- `POST /v1/free` (also `/free`) `{book_id, device_id, device_pubkey_spki_b64}` → same JSON as `/v1/redeem` (license_id, book_id, kind, version, wrapped_key_b64, download{url, token, expires_at}, devices_used, devices_max).
  - Only when `books.free=1`; otherwise `403 {"error":"not_free"}`. Unknown id → `404 {"error":"unknown_book"}`. Bad input → 400.
  - One license per (book, device): `license_id = "free-" + sha256(book_id + "\n" + device_id)[0:32]`; asking again only refreshes the device pubkey (idempotent). No device limit applies (each device has its own license).
  - `/v1/renew` works with that license_id like any other.
  - Rate limit `RL_FREE` (20/hour) per IP and per device.

## Delivery update (2026-12-04, Worker for app 0.1.11) — additive
- `download.url` is now `<api>/v1/download/<book_id>` on the Worker itself; `download.token` is a Worker-signed token (not a GitHub token) sent as `Authorization: Bearer`. `download` may also carry `size` and `sha256`. Range/resume as before (206/416).
- Market files: `<api>/v1/market.json` and `<api>/v1/market/<path>` (paths as in market.json). GitHub is no longer used for books, exams or the Market.
