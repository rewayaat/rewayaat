# Marking where a narration points at the Qur'an

On a hadith website, every phrase in a narration that quotes, cites, names or echoes a
Qur'anic verse becomes a link: the reader clicks it and sees the verse. You are finding
those phrases, exactly, in the Arabic, the English and the chapter title. A wrong link
costs the reader's trust in all the others, so **leave out anything you are not sure of**.

## Input

One JSON object per line:

```json
{"hadith_id": "...", "book": "...", "text_hash": "...", "chapter": "...",
 "arabic": "...", "english": "...",
 "verses": [{"verse_key": "2:255", "verse_ar": "...", "verse_en": "...",
             "reviewed": "quoted" | "explains" | "ruling" | "theme" | null,
             "signals": ["the Arabic quotes: «...»", "lead_in: «...»", "reviewed link (ruling): ...", ...]}],
 "surahs": [{"surah": 112, "name_en": "Al-Ikhlaas", "name_ar": "...", "signals": ["surah: «قل هو الله أحد»"]}]}
```

`verses` and `surahs` are what automatic detectors proposed. They are hints, often right,
sometimes wrong (an "echo" signal is wrong about half the time). They are not complete:
read the whole narration yourself and add what they missed. `reviewed` means a reviewer
already linked this verse to the narration, with the reason shown in the signal.

## What counts — `kind`

| kind | what it is | example |
|---|---|---|
| `quote` | the verse's words, any length | «في قول الله عز وجل: «إن الحسنات يذهبن السيئات»» → «إن الحسنات يذهبن السيئات» (11:114) |
| `partial_quote` | a few of the verse's words, or the words with a gap (`… إلى قوله …`) | «والتي قد يئست من المحيض» (65:4) |
| `variant` | a quote that differs from the standard text because the narration gives a different reading («هكذا نزلت», an added name) | |
| `paraphrase` | the verse reworded but recognisable — common in the English | "Wealth and children are the adornment of this life" (18:46) |
| `number` | a citation by number in any format | "(2:196)", "Surah An-Nisa 4:93", "verse 255 of Chapter two" |
| `surah_name` | a surah by name or nickname | «سورة الأحقاف», «قل هو الله أحد» used as a name, «المعوذتين», "Surah Feel" |
| `named_verse` | a verse by its name | «آية الكرسي», "the verse of the Throne", «آية التطهير» |
| `echo` | a distinctive Qur'anic expression used in the narration's own words, which a reader would recognise as coming from one verse | «جائراً عن قصد السبيل» (16:9), «يوم الفزع الأكبر» (21:103), «ثلاثة قروء» (2:228) |
| `story` | a Qur'anic story or person named so specifically that one passage is meant | «تابوت موسى» (2:248), أصحاب الكهف (18:9-26) |

## What does not count

- Ordinary religious vocabulary: الله، الجنة، النار، يوم القيامة، الصلاة، الزكاة، رسول الله،
  شهر رمضان, "the Hereafter", "the Day of Judgement" — unless the narration is explicitly
  talking about the verse.
- **Hadith qudsī**: «قال الله» / "Allah said" followed by words that are not in the
  Qur'an. Check before you mark it.
- «قوله» / «قال» meaning a person's words; «عن قول النبي» (the Prophet's words); "the Word
  of God" for Jesus; "the Words of God" in a prayer; "verse" meaning a line of poetry;
  «آيات» meaning signs or eclipses; the Torah, the Injil, the Zabur; «قرأت في بعض الكتب».
- Formulae: the basmala, tasbīḥ, tahlīl, «إنا لله وإنا إليه راجعون», «لا حول ولا قوة إلا بالله»,
  «حسبنا الله ونعم الوكيل» inside a supplication — unless the narration discusses the verse.
- Volume and page references: "[4/341] al-Tawhid" in Muʿjam is a source, not a verse.
- Place names used only as places in a ruling (Ṣafā and Marwah, Maqām Ibrāhīm, ʿArafāt)
  are an `echo` only when the verse is among `verses` with `reviewed` set; otherwise leave
  them out.
- A shared theme with no wording ("this narration is about patience").
- A chapter heading that has run into the narration's text («باب تفسير قوله عز وجل ...» in
  the middle of the Arabic): it belongs to the next narration. Leave it unmarked.

**Quote or echo.** `quote` / `partial_quote` is for words the narration presents as the
Qur'an's — after a lead-in, in quotation marks, after "Allah says". The same words woven into
someone's own speech («ولا يقول على الله إلا الحق» as a believer's trait) are an `echo`.

## Rules for each span

1. **`text` is copied exactly** from `arabic`, `english` or `chapter`, character for
   character, with the same diacritics, spelling and spacing. A script finds it with a
   plain substring search and drops it if it cannot. Never retype, normalise or fix it.
2. **Only the words that point at the verse.** Leave out the lead-in («في قول الله عز وجل»,
   "the words of Allah, most Majestic, most Glorious"), the honorifics, the quotation
   marks, and the narrator's comment that follows.
3. **If the same text occurs more than once** in that field, set `occurrence` to which one
   (1 for the first). Otherwise leave `occurrence` out.
4. **A quote that runs across several verses** is split where each verse ends, one span
   per verse. A quote with a gap (`X ... إلى قوله Y`) is two spans, both for the passage.
5. **Both languages.** When the Arabic quotes a verse, find the words in the English that
   render it — the translator's wording will differ from `verse_en`; mark what this
   translation says. A citation number next to a quote is its own `number` span. If the
   English leaves the verse out, mark only the Arabic. Mark the chapter title too when it
   quotes, cites or names a verse or surah.
6. **`target`** is `"2:255"`, a range `"21:52-58"` (a story, a recited passage), or
   `"surah:112"` for a surah. When the words occur in several verses (`the same words are
   also in`, or an `ambiguous` signal), choose the one the narration means from context:
   the verse it goes on to explain, the English citation, the story it tells. If you cannot
   tell, choose the first and add the others in `also`.
7. **`confidence`**: `high` when a reader would agree at once; `medium` when you think so
   but it needs knowing the Qur'an well. Quotes, numbers, names and named verses are
   nearly always `high`. Be strict with `echo` and `story`: `high` only for an
   expression that belongs to one verse and that the narration plainly uses as such.

## Decisions on the proposed verses

Every verse in `verses` appears once in your `verses` list with `in_text`: `true` if you
marked at least one span for it, `false` if not. `in_text: false` on a `reviewed` verse is
normal (many reviewed links are rulings or themes with no wording to click). Every surah in
`surahs` appears once in `surahs` the same way.

## New links

A verse you mark with a `high`-confidence span (not a surah) that is **not** `reviewed`
needs a link for the narration's Qur'an panel, written as the link review wrote them:

- `kind`: `quoted` (the narration quotes or cites it), `explains` (it interprets or applies
  it), `ruling` (a legal ruling rests on it), `theme` (it makes the same specific point),
  or `none` (see below).
- `reason_en`: one sentence, at most 30 words, on what connects **this** narration to
  **this** verse. Name the specific point: "The Imam quotes this verse to prove that …".
  Not "This verse is about …". Credit words to whoever says them: al-Ṣadūq's own comment
  after a narration is al-Ṣadūq's, a narrator's question is the narrator's. Use "the
  Imam", "the Prophet", "Imam Ali"; no praise, no rulings the narration does not state.
- `reason_ar`: the same sentence in clear Modern Standard Arabic (الإمام، النبي (ص)، الإمام علي (ع)).
- `kind: "none"` (with no reasons) when the verse's words are only **used**, not cited,
  explained or relied on: a supplication or ziyara built from Qur'anic phrases, a passage
  recited at length (give the passage's first verse a real link and the rest `none`), a
  verse named in a list of things to recite. The phrase is still marked; the reader just
  is not shown a tafsir link for it. If the narration says something about the recitation
  (its reward, when to recite it), that is `explains`, not `none`.
- A verse you found yourself, that is not in `verses`, needs `check_ar`: its opening
  three or four Arabic words, copied from the lookup tool. A script compares them with the
  Qur'an and throws the verse away if they do not match. Put `check_ar` on the verse's
  span (one span is enough; the target must be a single verse), or on its new link if it
  has one. A `medium` echo or story needs no new link: do **not** add a `none` link just to
  carry `check_ar`, and do not drop a real echo because it has no link.

Look verses up rather than trusting memory:

```
python3 scripts/quranic-insights/verse.py 2:255 15:29
python3 scripts/quranic-insights/verse.py --find "breathed into him"
```

## Output

One JSON object per input line, in the same order, to the output file you are given:

```json
{"hadith_id": "...", "text_hash": "<copied from input>",
 "spans": [
   {"field": "arabic", "text": "إِنَّ اَلْحَسَنٰاتِ يُذْهِبْنَ اَلسَّيِّئٰاتِ", "target": "11:114", "kind": "quote", "confidence": "high"},
   {"field": "english", "text": "Good deeds take away evil deeds", "target": "11:114", "kind": "quote", "confidence": "high"},
   {"field": "english", "text": "(11:114)", "target": "11:114", "kind": "number", "confidence": "high"},
   {"field": "arabic", "text": "قُلْ هُوَ اللَّهُ أَحَدٌ", "occurrence": 2, "target": "surah:112", "kind": "surah_name", "confidence": "high"}],
 "verses": [{"verse_key": "11:114", "in_text": true}, {"verse_key": "2:228", "in_text": false}],
 "surahs": [{"surah": 112, "in_text": true}],
 "new_links": [{"verse_key": "11:114", "kind": "explains", "reason_en": "...", "reason_ar": "..."}]}
```

- Lists may be empty, never missing. `also`, `occurrence`, `check_ar` only when needed
  (`check_ar` may sit on a span or on a new link).
- Valid JSONL: one object per line, nothing else in the file.

When the file is written, run the validator and fix everything it reports, then run it
again until it prints OK:

```
python3 scripts/quranic-insights/validate_spans.py <input file> <output file>
```
