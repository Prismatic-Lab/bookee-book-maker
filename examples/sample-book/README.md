# Bookee sample book (`sample-book`)

A tiny, valid Bookee book source for testing the tools. All text is original and made up; the
cover and the figure were drawn for this sample. It must **never** be uploaded to D1, listed in
`market.json`, or published.

Contents: `header.json` (plain header), `book.json` (manifest), `units/unit-01.json` (Persian/RTL:
heading, paragraph fa+en, instruction, skill, list with `n`/`level`/plain-string items, table,
image) and `units/unit-02.json` (English: reading with numbered paragraphs + `bold`, vocab, chart,
one exercise with all 8 item kinds: mcq, tf, tf with labels, fill, match, odd, order, open, note),
`media/hill.png`, `cover.jpg` (13 KB, flat design), `dict.bin` (11-entry BKD1 dictionary made by
`make_sample_dict.py`; real books use the shared full dictionary).

## Pack it (one command, from the project root)

```
python3 bookee/tools/bke_pack.py bookee/samples/sample-book /tmp/sample-book-v1.bke /tmp/sample-book-v1.key.json
```

## Check it

```
python3 bookee/docs/validate_book.py bookee/samples/sample-book
python3 bookee/tools/bke_unpack.py /tmp/sample-book-v1.bke /tmp/sample-book-v1.key.json /tmp/sample-unpacked --lookup summit walked left
```
Every extracted file must be byte-identical to the source (`cmp`). Keys and `.bke` stay in `/tmp`.

Full guide: `bookee/docs/MAKE-BOOK.md` (Persian summary: `MAKE-BOOK.fa.md`).
