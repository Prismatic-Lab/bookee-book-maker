---
name: bookee-book-maker
description: Turn a PDF, slides, scans or text into an encrypted Bookee interactive book or exam (.bke) that the Bookee reader app (Android/Windows) opens. Use when asked to make, convert, update or check a Bookee book or exam.
---

# Bookee book maker

Produces a Bookee source folder, validates it, packs it into an encrypted `.bke` plus its key file, verifies it, and hands both to the owner. Publishing to the Bookee Market is a separate, owner-only step (section 6).

Everything referenced here is inside this skill folder:
- `reference/MAKE-BOOK.md`: the complete guide (block types, header, cover, dict, exams, updates). Read sections 2–9 and 15–16 before starting. Where it says `P/bookee/tools/...` or `bookee/docs/...`, use this folder's `scripts/`; where it says `src/c2c-1/dict.bin`, use `assets/dict.bin`.
- `reference/BKE-FORMAT.md`, `reference/book-schema.md`: the binding file format and JSON schema.
- `examples/sample-book/`: a small source folder that uses every block type. Copy its layout.
- `scripts/`: packer, unpacker, validator, ToUnicode fixer, cover generator, dictionary builder; `scripts/slides-pipeline/` for slide decks.
- `assets/dict.bin.gz`: the full shared English→Persian dictionary (BKD1); run `gunzip -k assets/dict.bin.gz` once to get `assets/dict.bin`. `assets/fonts/`: Vazirmatn (OFL) for Persian covers.

## Setup
```
pip install cryptography pymupdf fonttools pillow
apt install poppler-utils tesseract-ocr        # pdftotext, pdftoppm, OCR (Persian OCR needs fas.traineddata)
```

## Rules
1. Never put book content, covers, `.bke` files or key files on GitHub or any public place.
2. Never write the Bookee owner's personal name into a book, cover or page. Author = the real author of the book; if unknown, say so (e.g. «گردآوری از اسلایدهای درس …»), never invent one.
3. The key file (`<id>-vN.key.json`) is a secret: never print its contents; deliver it only to the owner.
4. Covers: flat colour only. No gradients, shadows, glass, rounded corners or generic icons. Portrait ~0.69 (548×800 to 640×928), JPEG, ≤256 KB. Look at the image before using it.
5. Keep block ids unique and stable across versions (notes attach to them). Every block gets a `page` anchor.
6. Persian/RTL books: `"language":"fa"` and per-block `lang`; `paragraph` and `list` blocks need Bookee 0.1.12+ (state it as `min_app`).
7. Ask the owner, as a plain question, for anything you cannot read from the source: author, book id, title, free or paid, doubtful answer keys. Never guess an answer key; list doubtful ones.

## Steps
1. **Extract** (guide §2): text PDF → `pdftotext -layout -enc UTF-8`. Garbled Persian → `python3 scripts/fix_tounicode.py in.pdf fixed.pdf` first. Scans → `pdftoppm -r 250 -png` + `tesseract`. Slides → `scripts/slides-pipeline/` (extract → clean → build, with your own copy of `nursing_overrides.py`).
2. **Structure** (guide §3–5): build `src/<id>/` = `header.json`, `book.json`, `units/unit-NN.json`, `media/`, `cover.jpg`, `dict.bin` (copy or symlink `assets/dict.bin`; omit only if the book has no English). Turn the book's own exercises into interactive blocks (choice, true/false, fill-in, matching, short answer) with answer keys.
3. **Cover** (guide §7): `python3 scripts/nursing_cover.py cover.jpg "AUTHOR LINE"` (edit title/colours in a copy).
4. **Validate**: `python3 scripts/validate_book.py src/<id>` → fix until clean.
5. **Pack**: `python3 scripts/bke_pack.py src/<id> out/<id>-vN.bke out/<id>-vN.key.json`. A new random key is made on every run; ship the `.bke` together with the key file from the same run.
6. **Verify**: `python3 scripts/bke_unpack.py out/<id>-vN.bke out/<id>-vN.key.json /tmp/u --lookup went children`, then `cmp` every source file against `/tmp/u` (no DIFF lines), then delete `/tmp/u`.

Exams (guide §15): `header.json` `"kind":"exam"` + `"exam":{items,points,time_limit_min,pass_mark,for_book}` and `exam.json` (items `mcq|tf|fill|match`). Updates (guide §16): bump version in header and book.json, keep block ids, repack.

## Handoff to the owner
Deliver one zip containing: `<id>-vN.bke`, `<id>-vN.key.json`, `cover.jpg`, `page.md` (Persian Market page with a rights-holders note) and `page.en.md`, plus a short report: id, version, size, sha256 (from the packer output), units/blocks count, `min_app`, doubtful items.

## Publishing (owner only, section 6)
Going live needs the owner's Cloudflare account access and the BOOK_KEK secret, which are not in this skill. With them: guide §10–14 (`scripts/d1_content.py`, `scripts/register_book.py`, `scripts/gen_codes.py`, `scripts/live_check.py`). Without them, stop at the handoff.
