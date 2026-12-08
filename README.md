# Bookee book maker (agent skill)

An agent skill that turns a PDF, slides, scans or text into an encrypted **Bookee** interactive book or exam (`.bke`) for the Bookee reader app (Android and Windows).

## Use
Give this folder to any AI agent that can run a shell, and say: *"Use SKILL.md to make a Bookee book from this PDF."*
The agent returns a zip with the `.bke`, its key file, the cover and Market pages. Keep the key file private.
Persian guide: `reference/MAKE-BOOK.fa.md`.

## Contents
- `SKILL.md`: the skill (start here)
- `scripts/`: packer, unpacker, validator, cover generator, Persian PDF fixer, dictionary builder
- `reference/`: full guide, `.bke` format, book JSON schema
- `examples/sample-book/`: a tiny original sample using every block type
- `assets/dict.bin.gz`: English→Persian dictionary; `assets/fonts/`: Vazirmatn

## Licenses
Dictionary built from WordNet 3.1 (WordNet license) and an MIT-licensed en-fa list; Vazirmatn under SIL OFL 1.1. See `licenses/`.
Publishing to the Bookee Market is done by the Bookee owner only; no server keys are in this repo.
