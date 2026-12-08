# unit.json schema (v1)

```json
{
  "schema": 1,
  "id": "unit-01",
  "number": 1,
  "title": "Marriage",
  "pages": [1, 14],
  "sections": [
    {
      "id": "u01-p1",
      "title": "Part 1: Getting Married",
      "kind": "part1 | part2 | extensive | intro | review",
      "blocks": [ BLOCK, ... ]
    }
  ]
}
```

## BLOCK types
Every block has `"id"` (unique in unit, e.g. "u01-p1-b07") and `"type"`.

- `{"type":"heading","level":1|2|3,"text":"Before Reading"}`
- `{"type":"instruction","text":"Answer the questions.","fa":"به سوال‌ها جواب بده."}` (fa optional, short)
- `{"type":"skill","title":"Reading Skill: Scanning","text":"..."}` — strategy boxes.
- `{"type":"reading","title":"The Couple That Loves Weddings","source":"...optional","words":312,
    "paragraphs":[ {"n":1,"sentences":["Sentence one.","Sentence two."]}, ... ]}`
  Sentences must be split correctly (Mr./Mrs./Dr./numbers). Keep the exact book text, OCR errors fixed. Paragraph numbers as in the book.
- `{"type":"image","src":"images/u01-couple.webp","caption":"..."}` (optional; only if the picture carries meaning)
- `{"type":"vocab","items":[{"word":"attitude","def":"...","example":"..."}]}`
- `{"type":"table","rows":[["..",".."],...]}`
- `{"type":"chart","title":"Timed Repeated Reading Chart","note":"..."}` (non-interactive pages)

### Exercise block
```json
{"type":"exercise","id":"u01-p1-ex-a","title":"A. Finding Main Ideas","instruction":"Circle the correct answer.",
 "ref":"reading id or null",
 "items":[ ITEM, ... ]}
```
ITEM kinds (`"kind"`):
- `mcq`: {"kind":"mcq","q":"What is the main idea?","options":["a ...","b ...","c ..."],"answer":[1],"explain":"why, short, English","explain_fa":"optional"}
  (answer = list of correct option indexes, 0-based)
- `tf`: {"kind":"tf","q":"...","answer":true,"explain":"..."}  (also used for Yes/No; set "labels":["Yes","No"] if so)
- `fill`: {"kind":"fill","q":"They got married in ___ .","answer":["1998"],"alts":[["in 1998"]],"bank":["optional word bank"]} — one or more blanks `___`, answer per blank, alts optional.
- `match`: {"kind":"match","left":["a","b"],"right":["x","y"],"answer":[1,0]}  (answer[i] = index in right for left[i])
- `odd`: {"kind":"odd","q":"attitudes","options":["viewpoints","outlooks","decrease"],"answer":[2]} — "circle the word that does not belong" (same as mcq, separate kind for UI text)
- `order`: {"kind":"order","items":["...","..."],"answer":[2,0,1]}
- `open`: {"kind":"open","q":"Do you think ...?","model":"A model answer, 1–3 simple sentences at the learner's level (pre-intermediate).","keywords":["optional","words for loose checking"]}
  For personal/discussion questions write a natural sample answer as if a learner answered.
- `note`: for timed-reading / chart tasks with no right answer: {"kind":"note","q":"..."}

Every question in the book must appear, with a correct answer key you derived from the reading text. Be accurate: check each answer against the text.

## Rules
- Drop watermarks ("Telegram:@IELTSMatters", "Instagram:@IELTS_Matters", "www.ZabanBook...").
- Drop page numbers/running headers.
- Plain UTF-8, curly quotes ok. No HTML.
- Validate with spec/validate.py before finishing.
