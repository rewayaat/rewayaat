# Are these really his names?

You read Arabic rijāl text. A narrator's page lists "also known as" names. For each name, decide
what it is, from the passage it came from. Judge every name on its own evidence; there is no
expected answer and no pattern to apply across names or narrators.

## Each packet item (a narrator)
- `name`, `en`, `died`, `imams`, `entry_headings`: who he is and the entries the page holds.
- `names`: the distinct names shown (forms differing only in hamza, diacritics or the case of
  أبو/أبا/أبي are already grouped under `forms` — that folding is handled separately; judge the
  name, not its spelling variants). Each has a `source`:
  - "heads an entry": the name is the heading of a book's entry on him; `passage` is that entry.
  - "appears in an entry": the name occurs inside an entry's text; `passage` is the text around it.
  - "no passage we hold contains it": judge from the name and what you know; say so in the note.

## Verdicts (use exactly these)
- `his_name` — a genuine form by which the books name him: ism + nasab, kunya, laqab, nisba,
  trade name, or a shortened form of these.
- `variant_or_misprint` — a manuscript or edition variant, or a misprint, of his name: the passage
  itself says the correct reading is another (or the form is a plain corruption of his name).
- `scan_error` — broken text: letters split or run together, fragments that are not words.
- `tentative` — the book only conjectures that the name means him (e.g. «الظاهر أنه…», «لعله…»,
  «يحتمل…»); the passage does not establish it.
- `another_man` — the name belongs to a different person (a father, son, namesake…), not to him.
- `not_a_name` — a phrase or description rather than a name.
- `cannot_tell`.

## Output: `out/<group>.json`
`[{"id": "n000912", "names": [{"n": 1, "verdict": "his_name", "note": "short reason, quoting the passage where it decides"}]}]`
Every narrator in your packet, every name. Write only that file. Reply with counts per verdict.
