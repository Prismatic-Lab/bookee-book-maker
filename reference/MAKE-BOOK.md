# Making and publishing a Bookee book — complete guide

For an agent with no memory of earlier work. Follow it top to bottom to turn a source (PDF, slide deck,
scans) into a live, encrypted, licensed Market item. Everything here was checked against the tools and
the live server on 2026-12-05.

- **Project root** `P = /workspace/projects/12209145-ee3f-43bd-a3b7-cbc597571d23`. All paths below are relative to `P` unless absolute.
- **Live API (Worker)** `https://bookee-license.sivrsc-dev.workers.dev` (name `bookee-license`, D1 database `bookee`).
- **Binding specs**: `spec/BKE-FORMAT.md` (file format, licensing API, exams, covers, free items), `spec/book-schema.md` (unit schema), `spec/BOOKEE.md` (product decisions), `bookee/worker/deploy.md` (Worker), `bookee/market/README.md` (catalog).
- **Worked examples**: `bookee/src/nursing-practical-1/` (Persian/RTL book from 609 slides), `bookee/src/c2c-1/` (English textbook from scans, 943 exercise items), `bookee/src/c2c-1-exam-1/` (exam). Reports: `bookee/NURSING-REPORT.md`, `bookee/BACKEND-REPORT.md`, `bookee/APP-REPORT.md`.
- **Sample**: `bookee/samples/sample-book/` — a tiny valid source using every block type (pack it, never publish it).
- **Helpers written with this guide**: `bookee/docs/validate_book.py` (source validator for all block types), `bookee/docs/live_check.py` (live end-to-end check as a throwaway device).

---

## 0. Hard rules (read first)

1. **Nothing of a book goes to GitHub**: no `.bke`, no source units, no covers, no market files, no keys, no codes. Books, exams and the Market are served only by the Worker from D1 (since app 0.1.11; the old GitHub repos were deleted on purpose to isolate copyright risk). The only GitHub repo still in use is the app code (`Prismatic-Lab/bookee-app`, private).
2. **Never write the owner's real name** anywhere user-visible (header, market pages, covers, About). Author/publisher fields use the real book author, a neutral description of the source, or `Bookee`. The owner's public contact is the Telegram ID already in `market.json` (`contact.telegram`).
3. **Never print secrets**: not in chat, logs, reports, market pages or memory. Secrets are files under `bookee/secret/` (mode 600) and the vault. Refer to them by path only:
   - `bookee/secret/book_kek.b64` — BOOK_KEK (also set as the Worker secret `BOOK_KEK`); wraps every content key in D1.
   - `bookee/secret/<id>-vN.key.json` — the content key K of one book version (written by the packer).
   - `bookee/secret/book-<id>.sql` — the `books` row (K encrypted under BOOK_KEK).
   - `bookee/secret/codes-<id>.txt` — plaintext purchase codes (the ONLY place they exist); `codes-<id>.sql` — their hashes.
   - Cloudflare API token: vault, injected by the shell `credentials` provider `cloudflare` (never in env files).
4. **Rights**: book content belongs to its authors/publishers. Each Market page carries a short rights-holders note and a takedown contact (Telegram). Real author unknown → say so (e.g. «گردآوری از اسلایدهای درس …»), never invent one.
5. **New block types need a new app**: an app only renders block types it knows (unknown blocks are skipped). If a book uses a type newer than the oldest app in use, set `min_app` in the market entry and say "needs Bookee X+" in the summary and page. Current minimums: `paragraph`, `list`, and Persian RTL layout (`language:"fa"`, per-block `lang`) need **0.1.12+**; everything else works from 0.1.0; exams need 0.1.3+; covers from header/Worker 0.1.4+; free items/Market 0.1.8+. **Windows**: the Windows app (Bookee for Windows 0.1.12, `bookee/windows/`) reads the same `.bke` files, Market, Worker endpoints and covers with no extra step, and supports everything 0.1.12 supports; `min_app` applies to it the same way. A purchase code is per device: a PC is its own device, so a buyer who wants phone + PC needs two codes (or a code with `devices_max` 2).
6. Purchase codes: plaintext only in `bookee/secret/codes-<id>.txt` (mode 600), hashes in D1. A code used in a test must be voided (§13).
7. A test/sample item (e.g. `sample-book`) is never uploaded to D1 or listed in `market.json`.

---

## 1. Environment

```
pip install cryptography pymupdf fonttools pillow        # packer, ToUnicode fix, extraction, covers
apt: poppler-utils (pdftotext, pdftoppm), tesseract-ocr (eng installed; Persian needs fas.traineddata, see §2.3)
Node 18+ for wrangler (always via npx --yes wrangler@3; nothing is installed in bookee/worker/node_modules/.bin)
Fonts: /workspace/work/fonts/Vazirmatn-{Regular,Medium,Bold}.ttf (also P/app/android/assets/fonts/)
```

Wrangler is always run **from `bookee/worker/`** (it reads `wrangler.toml`: D1 binding `DB` → database `bookee`, id `<D1_DATABASE_ID>`) with the Cloudflare credential injected by the shell tool:

```
# shell tool call with credentials=[{"provider":"cloudflare"}]
cd P/bookee/worker && CLOUDFLARE_ACCOUNT_ID=<CLOUDFLARE_ACCOUNT_ID> npx --yes wrangler@3 <command>
```

If npx fails with `ENOENT … _npx/<hash>/node_modules/workerd`, delete that `~/.npm/_npx/<hash>` folder and rerun (corrupt npx cache). The token can deploy Workers and use D1; it **cannot** create R2 or KV (auth error 10000) and has no Pages permission — that is why content lives in D1.

---

## 2. Extraction (source → raw text)

Pick the path by what the source is. Keep all working files in `P/work/<book>/` (never in `bookee/src`).

### 2.1 Text PDF (has a real text layer)
```
pdftotext -layout -enc UTF-8 src.pdf out.txt     # layout mode, keeps columns/indents
pdftotext -enc UTF-8 src.pdf raw.txt             # reading-order mode
```
Also read PyMuPDF (`page.get_text("dict")`) for font sizes (titles), bold flags and image boxes. `bookee/tools/nursing_extract.py FIXED.pdf slides_raw.json` is the reference: per page it keeps layout lines (bidi marks `U+200E/200F/202A–202E` removed), title lines (largest font in the top 32 % of the page), image boxes with content hashes (to spot template images repeated on many pages), and picks layout / raw / mupdf text per page by the share of Persian tokens that look like real words.

### 2.2 Persian PDF with garbled text → fix the ToUnicode maps first
PowerPoint→PDF exports often have broken `/ToUnicode` CMaps for Persian fonts: the text extracts as nonsense (e.g. «ّسف اس پذیزش»). Test a page with `pdftotext`; if Persian is garbled but the slide looks right, run:
```
python3 bookee/tools/fix_tounicode.py src.pdf fixed.pdf
```
It inverts the embedded TrueType (3,1) cmap of each Identity-H Type0 font (CID == GID) and writes fresh ToUnicode maps; it also normalises Arabic ي/ك/ه forms to Persian ی/ک/ه and stores lam-alef reversed so RTL extraction yields «لا». Then extract from `fixed.pdf`. Glyphs that still don't map are listed by the tool (see `work/nursing/unmapped_glyphs.json` for the nursing case) — fix those by overrides (§3).

### 2.3 Scans / images (no text layer) → OCR
```
pdftoppm -r 250 -png src.pdf ocr/png/p            # one PNG per page (~250 dpi worked best)
tesseract ocr/png/p-020.png ocr/txt/p-020 -l eng --psm 4
```
English OCR (c2c-1, 179 scanned pages) ran ~1.3 s/page and was near clean; it still needs proofreading against the page image (OCR errors fixed, watermarks dropped). Persian OCR: only `eng` and `osd` traineddata are installed; get `fas.traineddata` (tessdata_best) into a folder, set `TESSDATA_PREFIX` to it and use `-l fas+eng`. Persian OCR has not been used in this project yet — expect more manual correction and prefer a text PDF when one exists.

### 2.4 Slides
Treat each slide as a page (`page` anchor = slide number). Drop decorative/title-only/closing slides, template images (images that appear on many slides) and boilerplate (publisher footers, "Copyright", page numbers, "Click for Sound"). `nursing_extract.py` + `nursing_clean.py` + `nursing_build.py` are the full slide pipeline.

---

## 3. Cleaning and overrides (raw → clean structured items)

Reference: `bookee/tools/nursing_clean.py slides_raw.json slides_clean.json`, then `bookee/tools/nursing_build.py P` (add `--review` to write units to `/tmp/nsrc` and `/tmp/review.md` without touching the project).

Cleaning rules that proved necessary:
- Remove boilerplate by regex list (footers, copyright, `www.`, bare page numbers), PUA characters (`U+E000–F8FF`), watermarks (`Telegram:@…`, `www.ZabanBook…`).
- Persian normalisation: ي→ی, ى→ی, ك→ک, ە→ه, remove tatweel `ـ`, NBSP→space, remove LRM/RLM; Persian digits in Persian text; ZWNJ (`U+200C`) in «می‌شود», «کتاب‌ها», etc. (`MI_VERB` regex); fix mirrored parentheses and list numbers that land at the wrong end in RTL (`-2` → `2-`); no space before punctuation `. ، : ؛ ! ؟`.
- Bullets (`• ▪ ■ ● ➢ ✓ …`) become list items; indentation becomes `level`; numbers become `n`.
- English text inside a Persian book stays English (block `lang:"en"` or script detection). Fix English typos only when obviously OCR/typing errors (list them, e.g. `EN_FIX`).
- Never add content that the source does not say. Mark doubtful spots in a review list (the nursing review lists slides to check by hand).

**Manual layer** (`bookee/tools/nursing_overrides.py`, the template for any new book — copy it as `<book>_overrides.py`):

| name | purpose |
|---|---|
| `CHAPTERS` | `[{"title", "pages":(a,b), "insert_after":{page:[extra pages]}}]` → one unit per chapter |
| `SUBTITLE` | book.json subtitle |
| `DROP` | set of pages to skip (decorative, empty, title-only) |
| `NEW_SECTION` | pages that start a new section even if the title repeats |
| `TITLES` | `{page: "corrected title"}` |
| `REPLACE` | `{page: [(find, replace), …]}` per-page text fixes |
| `GLOBAL_REPLACE` / `GLOBAL_RE` | whole-book string / regex fixes |
| `EN_FIX` | English typo fixes |
| `ITEMS` | `{page: ["• bullet", "# subheading", "plain paragraph", …]}` — replace a page's items completely |
| `TABLES` | `{page: [[row], …]}` — rebuild a table the extraction broke |
| `IMAGES` | `{page: {"crop": "auto" \| "full" \| [x0,y0,x1,y1]}}` — only pictures that carry meaning; saved as `media/sNNN.webp` (WebP q70) |
| `EXTRA_BLOCKS` | `{page: [block, …]}` — e.g. a review-question `exercise` taken from the slide |
| `transform(p, s)` | last-resort per-page function (chainable) |

---

## 4. Source folder layout

```
bookee/src/<book_id>/
  header.json        plain header (§6) — NOT encrypted, searchable in the app
  book.json          manifest (§5)            → container entry book.json
  units/unit-NN.json one per chapter/unit (§5) → units/unit-NN.json
  media/…            figures (webp/jpg/png)   → media/…
  dict.bin           dictionary (§8)          → dict.bin (always packed last)
  cover.jpg|.webp|.png  cover (§7)            → header cover_b64 (plain)
```
Exam variant: `header.json` (with `"kind":"exam"`) + `exam.json` + optional `media/` (§15). Anything else in the folder is ignored by the packer.

Validate before packing:
```
python3 bookee/docs/validate_book.py bookee/src/<book_id>
```
(`spec/validate.py` is the old C2C-only checker and does not know `paragraph`/`list`.)

---

## 5. book.json and unit files

### book.json
```json
{
  "schema": 1, "book_id": "nursing-practical-1", "version": 1,
  "title": "پراتیک پرستاری", "subtitle": "…", "language": "fa", "direction": "rtl",
  "units": [
    {"id": "unit-01", "number": 1, "title": "پذیرش، انتقال و ترخیص بیمار", "file": "units/unit-01.json",
     "printed_pages": [1, 13], "pdf_pages": [1, 13],
     "sections": [{"id": "unit-01-s01", "title": "هدف از پذیرش", "kind": "section"}]}
  ],
  "page_note": "page on every block = slide number of the source deck"
}
```
- `book_id` and `version` must equal `header.json` (c2c-1 has book.json version 1 under header version 2 — harmless, but keep them equal).
- `units[].sections` must list the unit's sections (id, title, kind) in order; the table of contents is built from it.
- `printed_pages` = page numbers printed in the book; `pdf_pages` = page/slide indexes of the source file. Either may be omitted.
- `kind` values in use: `section`, `intro`, `part1`, `part2`, `extensive`, `review`.

### unit-NN.json
```json
{"schema": 1, "id": "unit-01", "number": 1, "title": "…", "lang": "fa", "pages": [1, 13],
 "sections": [{"id": "unit-01-s01", "title": "…", "kind": "section", "blocks": [BLOCK, …]}]}
```

### Common block fields
- `id` — unique within the unit and **stable across versions** (learner highlights, notes, bookmarks and answers are stored against block ids/anchors; renumbering ids in an update orphans them).
- `type` — one of the types below.
- `page` — optional positive int, the **page anchor**: the printed page (or slide number) the block comes from. The reader shows a small page label whenever the page changes and "Go to page" jumps to it. Put it on every block when you can.
- `lang` — optional `"fa"` | `"en"`, only meaningful in a book whose header has `"language":"fa"`: forces the block's direction (fa = RTL with Vazirmatn, en = LTR reading style). Without it the direction follows the text's script.
- Plain UTF-8 text only; no HTML, no Markdown. Curly quotes are fine.

### Block types (all rendered by `ReaderActivity`)

**heading** — `level` 1 (chapter), 2, 3.
```json
{"id": "u01-b01", "type": "heading", "level": 1, "text": "فصل ۱: آماده شدن برای کوه", "lang": "fa", "page": 1}
```

**paragraph** (app 0.1.12+) — interactive like reading text: English words get dictionary lookup, highlight, notes, long-press sentence panel; sentences split at `. ! ? ؟`.
```json
{"id": "u01-b02", "type": "paragraph", "text": "پیش از هر برنامهٔ کوه، مسیر را روی نقشه نگاه کنید.", "lang": "fa", "page": 1}
```

**list** (app 0.1.12+) — items are objects `{text, n?, level?}` or plain strings; `n` = the shown marker ("۱", "a", "2-"), `level` = indent (0 default).
```json
{"id": "u01-b06", "type": "list", "lang": "fa", "page": 2, "items": [
  {"text": "آب کافی برای کل مسیر", "n": "۱"},
  {"text": "دست‌کم دو لیتر در روزهای گرم", "level": 1},
  "نقشه یا مسیر ذخیره‌شده در گوشی"]}
```

**instruction** — task line with optional short Persian gloss.
```json
{"id": "u01-b04", "type": "instruction", "text": "Read the checklist.", "fa": "فهرست را بخوان.", "page": 1}
```

**skill** — strategy box.
```json
{"id": "u01-b05", "type": "skill", "title": "Skill: Planning a Route", "text": "Mark the water points on your map."}
```

**reading** — the main English text; one sentence per array element (split correctly around Mr./Dr./numbers); paragraph numbers as in the book. Optional: `subtitle`, `source`, `words` (word count, shown and used by the stopwatch), `timed` (true = stopwatch), `note`, `image_caption`, `bold` (words to bold everywhere in the text), `numbered` (default true), paragraph `style:"italic"` or `summary:true`.
```json
{"id": "u02-r1", "type": "reading", "title": "The Early Start", "source": "Original sample text", "words": 64,
 "bold": ["steady", "summit"], "page": 3,
 "paragraphs": [{"n": 1, "sentences": ["Sara left the village at five in the morning.", "The trail was quiet."]}]}
```

**vocab** — tap a word to open the word panel.
```json
{"id": "u02-b02", "type": "vocab", "items": [{"word": "summit", "def": "the highest point of a mountain", "example": "She reached the summit."}]}
```

**table** — first row is bold (header). In an RTL book the table is RTL unless `lang:"en"`. Wide tables scroll horizontally.
```json
{"id": "u01-b08", "type": "table", "lang": "fa", "rows": [["هوا", "آب در هر ساعت"], ["گرم", "۰٫۶ لیتر"]]}
```

**image** — only pictures that carry meaning. `src` is the container path (`media/x.webp`; the app also tries `media/<basename>`). `w`/`h` optional (pixel size), `caption` optional. Any format Android decodes (WebP preferred, q≈70, ≤ ~900 px wide).
```json
{"id": "u01-b09", "type": "image", "src": "media/hill.png", "w": 240, "h": 140, "caption": "نیم‌رخ مسیر", "lang": "fa", "page": 2}
```

**chart** — a non-interactive page from the book (e.g. a reading-speed chart).
```json
{"id": "u02-b03", "type": "chart", "title": "Reading Speed Chart", "note": "Write your reading time here."}
```

**exercise** — every question in the source must appear with a correct answer key derived from the text.
```json
{"id": "u02-ex1", "type": "exercise", "title": "A. Check Your Understanding", "instruction": "Answer the questions.",
 "instruction_fa": "به سؤال‌ها جواب بده.", "ref": "u02-r1", "items": [ITEM, …]}
```
`ref` = id of the reading it is about, or `null`. ITEM kinds (answers are 0-based indexes):
```json
{"kind": "mcq",   "q": "Main idea?", "options": ["…", "…", "…"], "answer": [1], "explain": "…", "explain_fa": "…"}
{"kind": "tf",    "q": "Sara left at five.", "answer": true, "explain": "…"}
{"kind": "tf",    "q": "Is a steady pace good?", "answer": true, "labels": ["Yes", "No"]}
{"kind": "fill",  "q": "She reached the ___ by ten.", "answer": ["summit"], "alts": [["top"]], "bank": ["summit", "spring"]}
{"kind": "match", "left": ["spring", "summit"], "right": ["highest point", "water source"], "answer": [1, 0]}
{"kind": "odd",   "q": "steady", "options": ["even", "regular", "sudden"], "answer": [2]}
{"kind": "order", "items": ["c", "a", "b"], "answer": [1, 2, 0]}
{"kind": "open",  "q": "Why did she turn back?", "model": "A short model answer.", "keywords": ["safe", "rain"]}
{"kind": "note",  "q": "Start: ___  Finish: ___"}
```
Rules: `fill` has one `answer` per `___`; `match.answer[i]` = right index for left i; `order.answer` is a permutation; `open` needs `model`; `labels` relabels tf buttons.

---

## 6. header.json (plain, unencrypted)

```json
{
  "book_id": "nursing-practical-1",
  "version": 1,
  "kind": "book",
  "title": "پراتیک پرستاری",
  "author": "گردآوری از اسلایدهای درس پراتیک پرستاری",
  "publisher": "Bookee",
  "summary": "one or two lines (Persian)",
  "description": "a paragraph (Persian), incl. a rights line",
  "category": "پرستاری",
  "language": "fa",
  "ui_language": "fa",
  "direction": "rtl",
  "rights": "free-form note on who owns the content",
  "frequent_words": ["pressure", "pulse", "…"],
  "exam": {"items": 20, "points": 22, "time_limit_min": 25, "pass_mark": 60, "for_book": "c2c-1"}
}
```
| field | required | packed into the .bke header? | notes |
|---|---|---|---|
| `book_id` | yes | yes | lowercase `a-z0-9-`, ≤80 chars; equals D1 `books.id`, market `id`, content key path |
| `version` | yes | yes | int ≥1; `key_id` becomes `<id>/v<version>` |
| `kind` | no (`book`) | yes | `book` or `exam` (§15) |
| `title`, `author`, `summary`, `description`, `category` | yes | yes | shown and searched in the app (plain) |
| `language` | no (`en`) | yes | content language; `fa` = RTL reader (app 0.1.12+) |
| `ui_language` | no (`fa`) | yes | |
| `frequent_words` | no | yes (first 200) | search terms (most frequent content words; skip names/stopwords) |
| `exam` | exams | yes | plain summary for the Tests list |
| `publisher`, `direction`, `rights` | no | **no** | documentation only; the packer drops them. Publisher shows via `market.json`; direction comes from `language`; rights go in `description` and the Market page |

The packer adds `format:2`, `cipher`, `compression:"deflate-raw"`, `chunk_size:65536`, `plain_size`, `chunks`, `chunk_sizes`, `key_id`, and `cover_b64`/`cover_mime` from the cover file. The header is part of every chunk's AAD, so changing anything in it (even the cover) means a repack = new version + new key.

---

## 7. Cover

- Design rules (the owner's brief, `spec/DESIGN.md`): flat colour, **no gradients, no shadows, no glass, no rounded corners, no generic icons/decoration**. Leather-book look: bottle green `#1F3B2E`, oxblood `#5E1F1B`, navy `#1E2A3A`, walnut `#5A3A22`, gilt `#B8924A`, cream `#F2EADB`, ink `#2A211A`; gilt double frame, gilt rule, a binding strip on the spine side (right for RTL books), title in Vazirmatn Bold (Persian) set with RAQM `direction="rtl", language="fa"`, small "Bookee" at the bottom. Never the owner's name on a cover.
- Size: portrait ~0.69 ratio, 548×800 to 640×928 px, JPEG q≈78–86; **≤256 KB** (packer refuses more; Market README asks <200 KB; current covers are 25–74 KB).
- Generator: `python3 bookee/tools/nursing_cover.py OUT.jpg "AUTHOR LINE"` (copy and change title/colours for a new book). Look at the result image before using it.
- The same JPEG is used in three places: `bookee/src/<id>/cover.jpg` (embedded in the .bke header), `bookee/worker/covers/<id>.jpg` (served at `/cover/<id>` for installs whose header has no cover), `bookee/market/items/<id>/cover.jpg` (Market).

---

## 8. dict.bin (dictionary)

Every English-containing book carries the **full** shared EN dictionary (owner's decision: no per-book subset). It is 42.2 MB raw (~341k keys: WordNet 3.1 + KOReader en-fa, with redirects for inflected forms); after per-chunk deflate a book is ~13–15 MB.
- Reuse it: `ln -s ../c2c-1/dict.bin bookee/src/<id>/dict.bin` (nursing does this; the packer follows the symlink).
- Rebuild only if needed: `python3 bookee/tools/dict_build.py packs/build/dict-wordnet31/wordnet.sqlite packs/build/dict-enfa/enfa.sqlite bookee/src/c2c-1/dict.bin` (~9 s).
- Format `BKD1`: `u32 n`, `u32 key_off[n+1]`, key bytes (lowercase, sorted bytewise, unique), `u32 val_off[n+1]`, value bytes. Value = JSON `{"fa": "…", "en": [{"pos": "n|v|a|r", "gloss": "…", "ex": ["…"]}]}` or redirect `{"see": "lemma", "fa"?: "…", "see_all"?: [...]}`; optional `forms_of`. A tiny example builder: `bookee/samples/sample-book/make_sample_dict.py`.
- A book with no English at all may omit `dict.bin` (no word lookup).

---

## 9. Pack and verify locally

```
cd P/bookee
python3 docs/validate_book.py src/<id>
python3 tools/bke_pack.py src/<id> dist/<id>-vN.bke secret/<id>-vN.key.json
```
Prints `{"out","size","sha256","plain_size","chunks","key_file"}` — keep size and sha256 for `market.json`. A **fresh random key is generated on every run**: if you repack, the old key file is overwritten and any earlier `.bke` of that version becomes undecryptable with it — always upload the `.bke` that matches the current key file, and repack before registering, never after.

Verify (decrypt everything, compare, test dictionary lookups the way the app does):
```
rm -rf /tmp/<id>-unpacked
python3 tools/bke_unpack.py dist/<id>-vN.bke secret/<id>-vN.key.json /tmp/<id>-unpacked --lookup pressure went children
cd src/<id> && for f in book.json units/*.json dict.bin $(find media -type f); do cmp "$f" "/tmp/<id>-unpacked/$f" || echo "DIFF $f"; done
```
Expect no `DIFF` lines, redirects resolved (`went → go`), and only a few chunks decrypted per lookup. Delete `/tmp/<id>-unpacked` afterwards (it is plaintext content).

---

## 10. Upload to D1 and register the book

### 10.1 Content (the .bke + market files)
```
cd P/bookee
python3 tools/d1_content.py /tmp/<id>-content.sql \
  book/<id>/vN.bke=dist/<id>-vN.bke \
  market/market.json=market/market.json \
  market/items/<id>/page.md=market/items/<id>/page.md \
  market/items/<id>/page.en.md=market/items/<id>/page.en.md \
  market/items/<id>/cover.jpg=market/items/<id>/cover.jpg
cd worker && CLOUDFLARE_ACCOUNT_ID=<CLOUDFLARE_ACCOUNT_ID> npx --yes wrangler@3 d1 execute bookee --remote --yes --file /tmp/<id>-content.sql
```
Files are stored as base64 chunks of 72,000 B (each INSERT < D1's 100 KB statement limit); re-running replaces a key. Do `market.json` **last** in practice (after §11), so the Market never lists an item whose `books` row or content is missing — it is fine to run d1_content twice (first the .bke + item files, then market.json). Delete `/tmp/*.sql` afterwards. D1 is ~39 MB now; the Cloudflare Free plan caps a D1 database at 500 MB (check the current limit before adding many large books).

### 10.2 The books row (key wrapped with BOOK_KEK)
```
cd P/bookee
python3 tools/register_book.py secret/<id>-vN.key.json secret/book_kek.b64 d1 vN book/<id>/vN.bke > secret/book-<id>.sql
chmod 600 secret/book-<id>.sql
cat >> secret/book-<id>.sql <<'SQL'
UPDATE books SET kind='book', free=0, devices_max=1 WHERE id='<id>';
SQL
cd worker && CLOUDFLARE_ACCOUNT_ID=<CLOUDFLARE_ACCOUNT_ID> npx --yes wrangler@3 d1 execute bookee --remote --yes --file ../secret/book-<id>.sql
```
- Args: KEY.json, KEK file, repo (`d1`), tag (`vN`), asset_name (= the D1 content key). `key_enc = b64(iv ‖ AES-GCM(BOOK_KEK, K, aad="<id>/v<N>"))`.
- `register_book.py` inserts `devices_max=1` but its `ON CONFLICT` update does **not** touch `kind`, `free` or `devices_max` — always append the `UPDATE` line: `kind` = `book`|`exam`; `free` = 1 for a free item (`/v1/free`), 0 paid; `devices_max` = devices per purchase code (owner's rule: **1**). A single code can override it via `codes.devices_max`.
- Never pass the wrong KEK: `secret/book_kek.b64` must be the value set as Worker secret `BOOK_KEK` (it is; don't regenerate it — register_book creates a new KEK only if the file is missing, which would break every book).

Check: `npx --yes wrangler@3 d1 execute bookee --remote --json --command "SELECT id,version,kind,free,devices_max,repo,asset_name FROM books"`.

---

## 11. Worker cover + deploy

```
cp bookee/src/<id>/cover.jpg bookee/worker/covers/<id>.jpg
```
Edit `bookee/worker/src/covers.js`:
```js
import myBook1 from "../covers/<id>.jpg";
export const COVERS = {
  …,
  "<id>": { mime: "image/jpeg", data: myBook1, v: 1 },   // bump v when the image changes (ETag)
};
```
Deploy (the only Worker change a new book needs):
```
cd P/bookee/worker && CLOUDFLARE_ACCOUNT_ID=<CLOUDFLARE_ACCOUNT_ID> npx --yes wrangler@3 deploy
```
It prints the version id; record it in the report. Covers are bundled as Data modules (`[[rules]] type="Data"` in wrangler.toml). Don't touch secrets (`BOOK_KEK` is already set; the `GITHUB_APP_*` secrets are unused leftovers).

---

## 12. Market entry

Files: `bookee/market/items/<id>/page.md` (Persian, required), `page.en.md` (English, optional), `cover.jpg`. Markdown the app renders: `#`/`##`/`###`, paragraphs, `-`/`*` and `1.` lists, `**bold**`, `*italic*`, links, images relative to the item folder, `---`. Each line gets its own direction.
Page content: title, one-line pitch, what the reader gets in Bookee, table of contents (with page/slide ranges), "needs Bookee X+" when `min_app` is set, a rights-holders note (content belongs to its authors/publishers; takedown via the Telegram contact). No owner name.

Entry in `bookee/market/market.json` (`items[]`; also bump top-level `updated`):
```json
{
  "id": "<id>", "kind": "book", "title": "…", "subtitle": "…", "author": "…", "publisher": "Bookee",
  "language": "fa", "ui_language": "fa", "category": "…", "free": false,
  "version": 1, "size": 15428301, "sha256": "<sha256 of the .bke>",
  "summary": "Persian one line (… نیازمند Bookee ۰.۱.۱۲+.)", "summary_en": "English one line",
  "min_app": "0.1.12",
  "cover": "items/<id>/cover.jpg", "page": "items/<id>/page.md", "page_en": "items/<id>/page.en.md",
  "tags": ["…"]
}
```
Exams add `"kind":"exam"` and `"related_book":"<book id>"`. `free` must mirror `books.free`; `version/size/sha256` must match the uploaded `.bke` (a version above the installed one shows "Update"). Then upload `market.json` with `d1_content.py` (§10.1). Apps cache the catalog; the Worker serves it with 60 s cache.

---

## 13. Purchase codes

```
cd P/bookee
python3 tools/gen_codes.py <id> 10 secret/codes-<id>.txt secret/codes-<id>.sql
chmod 600 secret/codes-<id>.sql
cd worker && CLOUDFLARE_ACCOUNT_ID=<CLOUDFLARE_ACCOUNT_ID> npx --yes wrangler@3 d1 execute bookee --remote --yes --file ../secret/codes-<id>.sql
```
- Codes: 20 Crockford base32 chars (100 bits), shown `XXXXX-XXXXX-XXXXX-XXXXX`; the `.txt` is **appended** (mode 600), one line `<id>\t<code>[\t<note>]`; the `.sql` holds only SHA-256 hashes of the normalised code (uppercase, no dashes/spaces, I/L→1, O→0).
- Give codes to the owner only in a private message when asked; never in reports, logs, memory, market pages or repos. Count usable codes without printing them, e.g. `awk -F'\t' '$3!~/VOID/' secret/codes-<id>.txt | wc -l`.
- Free items need no codes.

---

## 14. Live check, then void the test code

```
cd P
python3 bookee/docs/live_check.py <id> --key bookee/secret/<id>-vN.key.json --code-file bookee/secret/codes-<id>.txt --code-line 1
```
(free items: omit `--code-file/--code-line`.) It acts as a throwaway device (fresh RSA-2048 key, `device_id = livecheck-…`) and checks: health `{"service":"bookee-license","v":1}`; `/v1/market.json` lists the item; market page/cover files 200; `/cover/<id>` 200 image/jpeg (404 is only a warning, fine for exams); `/v1/free` → 403 `not_free` for a paid item (or 200 for a free one); `/v1/redeem` 200 with the right `version`/`kind`/`devices_max`; the RSA-OAEP(SHA-1) unwrapped key equals the packer key (never printed); full `/v1/download/<id>` size + sha256 equal the market entry; Range resume 206+206 joins to the same sha256; past end 416; no token 401. All lines must be PASS.

It prints cleanup SQL. Put it in a file and run it:
```sql
UPDATE codes SET used=1, license_id='void-test-YYYY-MM-DD' WHERE license_id='<lic>';   -- paid: void the burned code
DELETE FROM devices WHERE license_id='<lic>';
DELETE FROM licenses WHERE id='<lic>';
DELETE FROM rate_limits WHERE k LIKE '%dev:livecheck-…';
```
Then mark that line in `secret/codes-<id>.txt` by appending `\tVOID (redeemed in live test YYYY-MM-DD, licence deleted)` (edit with Python/sed without echoing the code). Confirm 0 rows left: `SELECT count(*) FROM devices WHERE device_id LIKE 'livecheck-%'`. A code is voided, never deleted, so the hash can't be reused.

Manual extras: open the Market in the current app on a device if one is available (RTL books need 0.1.12+); no device testing has been possible from the sandbox so far. Linux check of the Windows app: `cd bookee/windows && BOOKEE_DEV_INSECURE=1 BOOKEE_IMPORT_DIR=<dir with .bke + key json> xvfb-run -a npx electron --no-sandbox tools/smoke.js <outdir> <steps.json>` renders the book in the real reader and saves screenshots (local key files only; never commit them).

---

## 15. Exams variant

Same file format, encryption, licensing and publishing; only the source differs (`spec/BKE-FORMAT.md` "Exams"; example `bookee/src/c2c-1-exam-1/`, builder `tools/prep_c2c1_exam1.py`).
- `header.json`: `"kind":"exam"`, `"book_id":"<exam id>"` (e.g. `c2c-1-exam-1`), plus `"exam":{"items","points","time_limit_min","pass_mark","for_book"}`.
- `exam.json` (instead of book.json/units/dict.bin):
```json
{"schema": 1, "exam_id": "c2c-1-exam-1", "version": 1, "title": "…", "description": "…",
 "time_limit_min": 25, "pass_mark": 60,
 "sections": [{"id": "s1", "title": "…", "instruction": "…", "instruction_fa": "…",
   "passage": {"title": "…", "paragraphs": ["…", "…"]},
   "items": [
     {"id": "q1", "type": "mcq", "q": "…", "options": ["…", "…"], "answer": 0, "points": 1, "explain": "…"},
     {"id": "q2", "type": "tf", "q": "…", "answer": false},
     {"id": "q3", "type": "fill", "q": "…___…", "accept": ["continue", "keep on"]},
     {"id": "q4", "type": "match", "left": ["…"], "right": ["…"], "answer": [0], "points": 2}]}]}
```
  Exam items use `type` (not `kind`), `mcq.answer` is a single index, `fill` uses `accept`, `match` gives partial credit. Item ids must be unique and stable (attempts are stored by id and exam version).
- D1 row: append `UPDATE books SET kind='exam', free=<0|1>, devices_max=1 WHERE id='<exam id>';`.
- Market: `"kind":"exam"`, `"related_book"`. Apps 0.1.3+ show exams only under Tests.

---

## 16. Updating a published book (new version)

1. Edit the source; keep block ids stable. Bump `version` in `header.json` and `book.json`.
2. Pack to `dist/<id>-v(N+1).bke` with key `secret/<id>-v(N+1).key.json` (new random K — the header is in the AAD, so even a cover change needs this).
3. Upload `book/<id>/v(N+1).bke`; re-run `register_book.py` with the new key, tag and asset name (+ the `UPDATE` line); update `market.json` `version/size/sha256` (+ `updated`) and upload it.
4. Live check (§14), void the test code.
5. After the check, optionally delete the old content: `DELETE FROM content_chunks WHERE key='book/<id>/vN.bke'; DELETE FROM content WHERE key='book/<id>/vN.bke';`. Keep old key files in `secret/`.

Implications: the server now serves only the new version. Download tokens are bound to the version (old tokens → 409 `token_outdated`). Owners see "Update" in the Market; updating calls `/v1/renew` (no new code needed, same device), gets the new wrapped key and **re-downloads the whole .bke** (~13–15 MB with the dictionary). Highlights/notes/answers survive only where block ids are unchanged. App updates never re-download books.

---

## 17. Final checklist

- [ ] Source validated (`validate_book.py` OK); no watermarks/boilerplate; doubtful spots listed.
- [ ] Cover flat, ≤256 KB, looked at; copied to src, worker/covers, market/items.
- [ ] Packed; local decrypt byte-identical; lookups work; plaintext temp dirs deleted.
- [ ] D1: content key uploaded; books row with correct kind/free/devices_max/version.
- [ ] covers.js line + `wrangler deploy` (version id recorded).
- [ ] market.json entry (version/size/sha256/free/min_app) + page.md/page.en.md uploaded last.
- [ ] Codes generated (paid), hashes applied, plaintext only in `secret/codes-<id>.txt` (600).
- [ ] `live_check.py` ALL PASS; cleanup SQL run; test code marked VOID; 0 test rows left.
- [ ] Nothing pushed to GitHub; no secret or owner name in any output; report written (`bookee/<BOOK>-REPORT.md`) with sizes, sha256, Worker version, usable-code count (not the codes).
