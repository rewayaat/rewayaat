# Quranic Insights

Connects each hadith to the Quranic verses that illuminate it, with tafsir commentary
attached. Served at runtime by `QuranicInsightsService` from the
`rewayaat_quranic_light_filtered` index — no LLM calls happen during a request.

## v2 — reviewed links (2026-11)

The index the site serves is now built by the v2 pipeline below. Stages 1–5 further down
are the v1 history that produced `rewayaat_quranic_light_filtered`; their outputs feed v2
only as candidates and as reusable `<em>` highlights.

Why it was rebuilt: a 50-narration spot check on 2026-11-24 found about 38% of links
strong, 36% on-topic but generic (any divorce hadith got 65:1), and 26% weak or wrong.
Narrations that quote a verse usually did not get that verse, because the v1 judges
only ever chose among three retrieved candidates. Readers saw a verse and a long
commentary on it with nothing saying why it was there.

| # | Step | Script | Agents |
|---|------|--------|--------|
| 0 | Dump the pipeline's indices to JSONL (read-only) | `dump_sources.py` | — |
| 1 | Find the verses each narration quotes (Arabic) or cites (English), with spans | `quoted_verses.py` | — |
| 2 | Review batches: live links scoring ≥ 5 plus quoted verses | `prepare_review_batches.py` | — |
| 3 | Review: keep/drop, add the precise verse, reason in English and Arabic | `REVIEW_INSTRUCTIONS.md`, `validate_review.py`, `verse.py` | Sonnet, 50 narrations a batch |
| 4 | Build documents: clean and choose tafsir passages, previews, quote spans | `build_insights_index.py`, `snippets.py` | — |
| 5 | Load a dated index and point the `rewayaat_quranic_insights` alias at it | `load_insights_index.py` | — |

Result of the 2026-11-25 run: 13,280 narrations reviewed in 266 batches (Sonnet, about
22.5M tokens); 7,526 narrations keep 10,287 links (4,886 quoted, 1,587 explains, 1,752
ruling, 2,062 theme); 553 verses were added that no retrieval had proposed; 820 links
have no English tafsir passage. A random 50 graded the way the November spot check was:
40 strong, 10 on topic but generic, none weak (it was 19 / 18 / 13).

All data lives in `tmp/qlight-v2/`. Run order:

```bash
kubectl port-forward -n elastic-v2 elasticsearch-v2-0 9201:9200 &
python3 scripts/quranic-insights/dump_sources.py --es-host http://localhost:9201 --out tmp/qlight-v2/sources
python3 scripts/quranic-insights/quoted_verses.py --hadith tmp/qlight-v2/sources/hadith.jsonl \
    --quran tmp/qlight-v2/sources/quran.jsonl --out tmp/qlight-v2/quoted_verses.jsonl
python3 scripts/quranic-insights/prepare_review_batches.py --sources tmp/qlight-v2/sources \
    --quoted tmp/qlight-v2/quoted_verses.jsonl --out tmp/qlight-v2/review/inputs
# one agent per batch, writing tmp/qlight-v2/review/outputs/batch_NNNN.jsonl
python3 scripts/quranic-insights/validate_review.py --all tmp/qlight-v2/review/inputs tmp/qlight-v2/review/outputs
python3 scripts/quranic-insights/build_insights_index.py --generated-at <ISO time>
python3 scripts/quranic-insights/load_insights_index.py --es-host <host> --index rewayaat_quranic_insights_<date>
python3 scripts/quranic-insights/load_insights_index.py --es-host <host> --alias-to rewayaat_quranic_insights_<date>
```

**Quote detection.** The books write the Qur'an in ordinary spelling and `rewayaat_quran`
is Uthmani, so both sides are reduced to a consonant skeleton (no diacritics, long
vowels or hamza seats; ة→ه). A run of 4+ matching words is a quote. A run of 4–5 words
must also match with و and ي kept (قال/قيل and إن/إني collide otherwise), have no
punctuation inside it, avoid prayer formulae (tahlil, in sha' Allah, …) and carry two
words the Qur'an uses at most 60 times. English citations are read from "(2:196)",
"(Surah An-Nisa 4:93)", "[Qur'an 21:69]". Each hit keeps its exact text and offsets.

**Review rules** are in `scripts/quranic-insights/REVIEW_INSTRUCTIONS.md`: a link is kept
only if a reader would say "that is the verse behind this narration"; kinds are quoted,
explains, ruling and theme; fiqh prefers the precise verse (2:234 for a widow's waiting
period, not 2:228); additions must quote the verse's opening, which the validator checks
against the Qur'an text. The two pilot batches were audited before the rest ran; the
audit added the attribution, phrasing and mis-citation rules.

**Tafsir passages** (`snippets.py`): the Quranic Reflections page header and adverts
are cut (the seasonal hadith, then verse and citation, that open many issues); the verse
repeated at the top of Enlightening Commentary and al-Mizan is cut; Divine Lights
passages that only restate verses are dropped; a passage split out of a multi-verse
section that never names the verse is shown at most once, after those that do;
identical text is shown once; Pooya only when no other English tafsir covers the verse.
Up to three English passages and one Arabic, each with a `preview` (the `<em>` span
chosen in v1 when the same passage survives, else the opening sentences).

### v2 document

```
hadith_id, hadith_book, hadith_chapter, candidate_count, top_verse_keys, version: "v2"
quotes: [{verse_key, source: arabic_quote|reference|reference_quote, field: arabic|english,
          start, end, text}]        # where the narration's own text quotes a kept verse
candidates: [{verse_key, surah_number, ayah_number, surah_name_english, surah_name_arabic,
              text_arabic, text_english, kind, reason, reason_ar, quoted, rank,
              combined_score,          # len - rank, so old readers keep the order
              tafsir_snippets: [{tafsir_slug, tafsir_name, section_title, source_url,
                                 language, commentary_text, commentary_text_highlighted,
                                 preview, commentary_score}]}]
```

Only `hadith_id`, `hadith_book`, `top_verse_keys`, `candidate_count`, `generated_at` and
`version` are mapped; the rest is `_source` only, since everything is read by id except
`hadith_for_verse`, which filters on `top_verse_keys`.

**Rollback** is one alias action: `load_insights_index.py --alias-to
rewayaat_quranic_light_filtered` points the app back at the v1 index, which the v2
code still reads (no reasons or previews; everything else as before).

## v3 — span pass (prepared 2026-11-27, run 2026-12-22)

Makes every phrase in a narration that points at the Qur'an clickable: a quote of any
length, a citation number in any format, a surah by name or nickname, a named verse
(«آية الكرسي»), a recited passage, a high-confidence echo or story. It also links verses the
review never saw, and writes one record per verse and narration for a future verse page.

**Why agents.** Measured per book before the design (2026-11-27). The detectors miss short
quotes after a lead-in (~565, «في قول الله عز وجل «إن الحسنات يذهبن السيئات»»). English
placement depends on the translator: ʿUyūn, al-Tawḥīd and al-Khiṣāl almost never cite
numbers, al-Tawḥīd often uses no quotation marks. Echoes need a reader. A blind Opus read of
375 narrations no detector flagged found no missed quotes, numbers or names, but echoes in
about 4% of them, and phrases in about 12% of linked narrations that share no wording with
their verse. Thawāb al-Aʿmāl's Arabic is typed with Persian ی/ک, which quoted_verses.py now
folds (15 → 74 quoting narrations).

| # | Step | Script | Agents |
|---|------|--------|--------|
| 1 | Quotes and citations (Persian letters folded) | `quoted_verses.py` | — |
| 2 | Lead-in quotes, surahs, named verses, spelled-out references, chapter titles, echoes | `verse_mentions.py` | — |
| 3 | Batches: every narration any detector, the link review or a Qur'an marker flags (10,451), by text size | `prepare_span_batches.py` | — |
| 4 | Mark the phrases, both languages and the chapter title; new links with reasons | `SPAN_INSTRUCTIONS.md`, `validate_spans.py`, `span_pass.workflow.js` | Sonnet, 501 batches |
| 5 | Build: spans into `quotes`, new links into `candidates`, `verse_links` records | `build_insights_index.py --spans` | — |
| 6 | Load both, dated; move the aliases | `load_insights_index.py` | — |

Pilot (69 narrations, all 21 books, every detector): 244 phrases, none wrong on audit;
the fixes were rules (`kind: none` for verses only used in a supplication, a ziyara or a
recited passage; a chapter heading run into the text is not marked; verse words in someone's
own speech are an echo). Pilot outputs are in `spans/pilot-outputs/` (older instructions,
so the full run redoes them). Projected cost of the full run: about 45–52M tokens.

```bash
cd ~/git/rewayaat-tafsir-links
python3 scripts/quranic-insights/quoted_verses.py --hadith tmp/qlight-v2/sources/hadith.jsonl \
    --quran tmp/qlight-v2/sources/quran.jsonl --out tmp/qlight-v2/quoted_verses.jsonl
python3 scripts/quranic-insights/verse_mentions.py --root tmp/qlight-v2
python3 scripts/quranic-insights/prepare_span_batches.py --root tmp/qlight-v2      # -> spans/inputs (done)
python3 scripts/quranic-insights/validate_spans.py --pending tmp/qlight-v2/spans/inputs tmp/qlight-v2/spans/outputs > pending.json
# Workflow({scriptPath: "scripts/quranic-insights/span_pass.workflow.js", args: <the list in pending.json>})
# repeat the two lines above until nothing is pending (each rerun takes only failed or missing batches)
python3 scripts/quranic-insights/validate_spans.py --all tmp/qlight-v2/spans/inputs tmp/qlight-v2/spans/outputs
python3 scripts/quranic-insights/build_insights_index.py --generated-at <ISO time> \
    --spans tmp/qlight-v2/spans/outputs --out insights_v3
python3 scripts/quranic-insights/load_insights_index.py --es-host <host> --index rewayaat_quranic_insights_<date> \
    --docs tmp/qlight-v2/insights_v3.jsonl --mapping tmp/qlight-v2/insights_v3_mapping.json
python3 scripts/quranic-insights/load_insights_index.py --es-host <host> --alias rewayaat_verse_links \
    --index rewayaat_verse_links_<date> --docs tmp/qlight-v2/verse_links_v3.jsonl \
    --mapping tmp/qlight-v2/verse_links_v3_mapping.json --alias-to rewayaat_verse_links_<date>
python3 scripts/quranic-insights/load_insights_index.py --es-host <host> --alias-to rewayaat_quranic_insights_<date>
```

**Later runs only read what changed.** Every output carries the narration's `text_hash`
(Arabic, English and chapter). `prepare_span_batches.py --skip-done spans/outputs --out
spans/inputs-<date>` leaves out narrations already done with the same text; the build
ignores a span output whose hash no longer matches the narration (`spans_stale_text_changed`).
Spans are stored as exact text plus occurrence, and placed again at build time.

**Echoes.** An echo, story or paraphrase marked `medium` is stored with `shown: false`; the
page must show only `shown` spans. A separate Opus read of Mīzān al-Ḥikma, Nahj al-Balāgha
and al-Khiṣāl (about 6,500 short narrations not in the pass, ~60% of the estimated missed
echoes) was considered and left optional: Sonnet found 44% of the echoes Opus found on the
blind set.

### v3 document additions

```
quotes: [{verse_key, target: "2:255" | "21:52-58" | "surah:112", surah, source: "span",
          kind: quote|partial_quote|variant|paraphrase|number|surah_name|named_verse|echo|story,
          confidence: high|medium, shown, field: arabic|english|chapter, start, end, text, also}]
span_verse_keys, span_surahs                # mapped: every verse / surah a shown phrase points at
span_verses: [{verse_key, surah_number, ayah_number, surah names, text_arabic, text_english}]
                                            # verses a phrase points at that are not candidates
surahs: [{surah_number, surah_name_english, surah_name_arabic, ayah_count,
          opening_arabic, opening_english}]
text_hash, version: "v3"
```

A narration whose only references are phrases (a surah named, a verse used in a prayer) now
has a document with `candidate_count: 0`. The current `readQuotes` keeps only Arabic and
English spans with a verse key, and ignores `shown`; the clickable-text UI must read `shown`,
`target` and the chapter field.

`verse_links` (alias `rewayaat_verse_links`), id `<verse_key or surah:N>|<hadith_id>`:
`verse_key, surah_number, ayah_number, hadith_id, hadith_book, link_kind, reason, reason_ar,
span_kinds, phrases[{field, text, kind, confidence, shown}], shown, generated_at`.

## Stage Status

| # | Stage | Script | State |
|---|-------|--------|-------|
| 1 | Build candidate connections | `scripts/quranic-insights/build_quranic_light_index.py` | done |
| 2 | LLM judge — keep only strong links | `apply_quranic_light_filter.py` | done (651/651 batches) |
| 3 | Strict re-judge | `generate_strict_judge_batches.py`, `apply_strict_judge_filter.py` | done |
| 4 | Extract `relevant_excerpt` | `prepare_excerpt_batches.py`, `apply_excerpts.py` | **partial — 8,947 / 17,612 snippets (51%)** |
| 5 | Add `<em>` highlighting | `generate_highlight_batches.py`, `apply_highlighting.py` | done (17,612 / 17,612) |

v1 index (`rewayaat_quranic_light_filtered`) as served until the v2 rebuild: 11,426 narrations, 14,325 links (this line used to say 22,640, which was the count before the strict re-judge).

## Index Shape

`rewayaat_quranic_light_filtered`, keyed by `hadith_id`:

```
hadith_id, hadith_book, hadith_chapter, hadith_english, hadith_topic_tags, ...
candidates: nested
  verse_key, surah_number, ayah_number, surah_name_english
  text_arabic, text_english
  combined_score, rank, signal_scores, shared_tags
  tafsir_snippets: nested
    tafsir_slug, tafsir_name, section_title, source_url
    commentary_text                 # full tafsir passage
    commentary_text_highlighted     # same text with <em> around the relevant part
    relevant_excerpt                # 1-3 sentence exact substring of commentary_text
    commentary_score
```

Canonical tafsir slugs: `enlightening-commentary`, `quranic-reflections`,
`pooya-mir-ahmad-ali`, `ar-amthal`, `divine-lights`, `al-mizan`, `imam-askari`.

`relevant_excerpt` and `commentary_text_highlighted` are independent and coexist:
the excerpt is a short standalone pull-quote, the highlighted variant keeps the whole
passage and marks the important span inside it.

## Stage 1 — Build Candidates

```bash
python3 scripts/quranic-insights/build_quranic_light_index.py
```

Scores every hadith against every verse using four signals, then keeps the top-ranked
candidates above a threshold:

| Signal | Description |
|--------|-------------|
| Tag overlap | Hadith `topic_tags` vs verse `topic_tags` |
| Arabic citation | Direct Quran quotation detected in the hadith matn |
| Verse terms | Distinctive Quranic vocabulary appearing in the hadith |
| Tafsir content | Hadith text matching tafsir commentary for the verse |

Output lands in `rewayaat_quranic_light` (unfiltered).

## Stage 2 — LLM Judge

Sub-agents read each hadith with its candidate verses and rule each connection
**strong**, moderate, or weak. Only *strong* survives.

```bash
python3 scripts/quranic-insights/export_quranic_light_for_filtering.py   # -> tmp/qlight-judge-inputs/
# agents write tmp/qlight-judge-outputs/batch_XXXX.jsonl
python3 scripts/quranic-insights/apply_quranic_light_filter.py           # -> rewayaat_quranic_light_filtered
```

> **Known issue**: `export_quranic_light_for_filtering.py` truncates `commentary_text`
> at `SNIPPET_TEXT_MAX = 600` chars. The full text lives in `rewayaat_tafsir`; repair
> truncated snippets with `scripts/quranic-insights/backfill_snippet_text.py`.

## Stage 3 — Strict Re-judge

A second, stricter judge reads only the connections stage 2 kept as strong and drops
any that are general rather than specific. Its output is
`{"hadith_id", "kept": [verse_key], "removed": [verse_key]}`.

```bash
python3 scripts/quranic-insights/generate_strict_judge_batches.py   # -> tmp/qlight-strict-judge-inputs/
# agents write tmp/qlight-strict-judge-outputs/batch_XXXX.jsonl
python3 scripts/quranic-insights/apply_strict_judge_filter.py --dry-run
python3 scripts/quranic-insights/apply_strict_judge_filter.py
```

`apply_strict_judge_filter.py` also applies stage-2 outputs (only `strength: strong`
survives) and keeps `candidate_count` and `top_verse_keys` in step with the remaining
candidates; it deletes a doc left with none.

> **Known issue (live index)**: the original stage 3 judges received empty verse text
> (the exporter read fields that do not exist, fixed in f92ddc7), and the original apply
> left `candidate_count` and `top_verse_keys` stale. On the live index 1,153 docs
> over-count and 9,869 docs list removed verses in `top_verse_keys`, which
> `hadith_for_verse` searches.

### Restored books (Ghurar, Mīzān, Mishkāt), October 2026

The original judge prompts were not preserved; the rebuilt ones are
`quranic-insights-v1-restore-judge-prompt.md` (stage 2) and
`quranic-insights-v1-restore-strict-prompt.md` (stage 3). Built in the staging index
`rewayaat_quranic_light_v1restore` (stage-1 copy `_stage1`), then copied create-only
into the live index:

| | hadith | verses |
|---|---|---|
| Stage 1 candidates | 17,518 | 59,071 |
| Stage 2 strong | 3,565 | 4,499 (12,721 moderate, 41,851 removed) |
| Stage 3 kept | 2,870 | 3,394 (1,105 removed) |

## Stage 4 — Relevant Excerpts *(unfinished)*

Extracts the 1-3 sentences of a tafsir snippet that most directly explain the
verse-hadith link, so the UI can show a short preview with an expand affordance.

```bash
python3 scripts/quranic-insights/prepare_excerpt_batches.py     # -> tmp/qlight-excerpt-inputs/
# agents write tmp/qlight-excerpt-outputs/batch_XXXX.jsonl
python3 scripts/quranic-insights/apply_excerpts.py
python3 scripts/quranic-insights/import_excerpts_to_es.py
```

Input line:
```json
{"hadith_id": "Al-Kafi-Volume-7-Kulayni:778", "verse_key": "5:87",
 "tafsir_slug": "enlightening-commentary", "tafsir_name": "...",
 "hadith_english": "...", "hadith_topic_tags": ["oaths-vows"],
 "commentary_text": "Full tafsir text about verse 5:87..."}
```

Output line:
```json
{"hadith_id": "Al-Kafi-Volume-7-Kulayni:778", "verse_key": "5:87",
 "tafsir_slug": "enlightening-commentary",
 "relevant_excerpt": "The 1-3 sentences that explain the connection..."}
```

Rules the agent must follow:

- `relevant_excerpt` must be an **exact substring** of `commentary_text` — the frontend
  locates it to wrap in `<em>`. Copy, never paraphrase.
- 1-3 sentences, enough to see *why* this verse matters to this hadith.
- Commentary under 300 chars: return it whole.
- Nothing clearly relevant: pick the most informative passage about the verse's meaning.
- Skip anything whose `commentary_text` already has `<em>` tags, emitting
  `{"...": "...", "relevant_excerpt": null, "skipped_reason": "already_has_em_tags"}`.

To resume, find the first missing output batch:

```bash
for f in tmp/qlight-excerpt-inputs/batch_*.jsonl; do
  b=$(basename "$f")
  [ ! -f "tmp/qlight-excerpt-outputs/$b" ] && echo "NEXT: $b" && break
done
```

Then spawn 2-3 Sonnet sub-agents, one batch each (~100 items, ~3-5 min per batch).

## Stage 5 — `<em>` Highlighting

Keeps the full commentary and wraps the relevant span in `<em>`, writing
`commentary_text_highlighted`.

```bash
python3 scripts/quranic-insights/generate_highlight_batches.py   # -> tmp/qlight-highlight-inputs/
# agents write tmp/qlight-highlight-outputs/batch_XXXX.jsonl
python3 scripts/quranic-insights/apply_highlighting.py --dry-run
python3 scripts/quranic-insights/apply_highlighting.py
```

The agent adds `<em>` tags and must not rewrite the text. `apply_highlighting.py` is
non-destructive: it matches on the `(hadith_id, verse_key, tafsir_slug)` triplet and
only fills `commentary_text_highlighted` where it is missing.

Push to production with:

```bash
kubectl port-forward -n elastic-v2 elasticsearch-v2-0 9201:9200 &
python3 scripts/quranic-insights/apply_highlights_to_prod.py --es-host http://localhost:9201
```

## Serving

```
GET /v1/narrations/quranic_insights?id={hadithId}
GET /v1/narrations/quranic_insights?id={hadithId}&count_only=true
```

`QuranicInsightsService` reads the `rewayaat_quranic_insights` alias
(`quranic.insights.index`) by narration id and returns its links in order, each with
`kind`, `reason`, `reason_ar`, `quoted` and its tafsir passages (`preview`, `language`),
plus the narration's `quotes` spans. `count_only` serves the badge count. The Tafsir
panel shows the reason with a kind badge, the reader's language first, and each
passage as its preview with the whole passage behind Show more.

### The 2026-12-22 run

- **Main corpus:** 501 batches, 10,451 narrations, 3 Sonnet agents at a time. Every batch passed the validator, using 48.2M tokens.
- **Tahdhīb al-Aḥkām:** 74 more batches covering 1,920 narrations, 7.1M tokens. It was loaded the same day by a separate session.
  - Its inputs were built in a second root, `tmp/qlight-v2-tahdhib`:
    - `sources/hadith.jsonl` is the main dump plus a fresh dump of the Tahdhīb staging index;
    - `insights_v2.jsonl` is the main file plus Tahdhīb's own v2 build;
    - `review/{inputs,outputs}` symlink both review runs, prefixed `main_` and `tahdhib_`;
    - `light.jsonl` is concatenated.
  - The span inputs hold the Tahdhīb records only.
- **The v3 build runs from that combined root**, so Tahdhīb's links are kept:

```
python3 scripts/quranic-insights/build_insights_index.py --root tmp/qlight-v2-tahdhib --generated-at <date> \
    --spans tmp/qlight-v2/spans/outputs --spans tmp/qlight-v2-tahdhib/spans/outputs --out insights_v3
```

- **Check before trusting the build:** run the same command without `--spans`. It must reproduce what prod serves, apart from:
  - 18 Thawāb narrations, from the Persian-letter fix;
  - Tahdhīb 3:235, whose offsets on prod were stale after a later English cleanup.
- **Result:** 10,301 docs and 14,000 links, 1,966 of them added by the span pass. 31,089 phrases are shown and 3,122 hidden. 17,951 verse_link records.
- **Overlaps:** a page cannot draw a link inside a link. The build settles overlapping spans (0.1% of them):
  - a nested span moves to the next free occurrence of its text, or is dropped;
  - two spans with the same range are merged.
- **Agents' notes:** in `tmp/qlight-v2/spans/agent_notes.json`. They list printed verse numbers in the English that point at the wrong verse, English that belongs to a different narration, and reviewed links on the neighbouring verse. These are the data for a fix list.

**Checked against prod's text before loading (2026-12-23).** The page finds each phrase by its
words, so what matters is that the words are still in prod's text, which kept changing after the
pass read it (the corpus repairs on master, the Tahdhīb English cleanup). All 30,460 shown phrases
in 5,487 narrations were looked up in `rewayaat_hadith` on prod: 30,451 found as they are, 9 found
once spaces are ignored (the page does the same), 2 missing. Those two (al-Kāfī 2:654 and 3:1199)
had been read with a broken character, «رَق��يبٌ», that the repair has since mended; their text and
offsets were set to prod's in `insights_v3.jsonl` (the file before is kept as
`insights_v3.before-fffd.jsonl`). After that, none missing. Rerun the check before any later load.

### Verse fields on the narrations (2026-12-23)

The search's Verse filter and the unlisted `/quran` pages count by `verse_keys` and
`verse_surahs` on the narration index, written from `verse_links_v3.jsonl` by
`scripts/quranic-insights/verse_fields.py` (shown links only; a surah a narration names counts
in `verse_surahs` alone). They live only on the narration documents, so **every rebuild or copy
of the narration index must run the script again**, as it does chain_links, or the filter goes
empty. On prod they were written in place on `rewayaat_hadith_20261222` (10,301 narrations;
snapshot `before-verse-links-20261223`). `--clear-only` takes them away again.

Why each narration is linked (the verse page's reasons) is read from `rewayaat_verse_links`.

## Tafsir extracts from whole passages (v4, 2026-12-23)

`rewayaat_tafsir` turned out to be damaged (lost first pieces, split pieces filed under a
neighbouring verse, al-Qummī under wrong surahs, Kanz under a section's first verse). 24% of
the live extracts came from those pieces. v4 cuts every extract from the whole-passage file
built by `scripts/ingest/build_tafsir_passages.py` (PR #194) instead:

```
python3 scripts/quranic-insights/passage_sources.py --passages <passages.jsonl> \
    --quran tmp/qlight-v2-tahdhib/sources/quran.jsonl --out tmp/qlight-v4/tafsir_passages.jsonl
python3 scripts/quranic-insights/build_insights_index.py --root tmp/qlight-v2-tahdhib --generated-at <date> \
    --spans tmp/qlight-v2/spans/outputs --spans tmp/qlight-v2-tahdhib/spans/outputs \
    --tafsir tmp/qlight-v4/tafsir_passages.jsonl --mentions --out insights_v4
```

- `passage_sources.py` gives each verse of a passage its own part: the whole passage for one
  verse; else from where the passage (past the verses quoted together at its top) quotes the
  verse's words or its numbered translation, or names it, to where another verse starts. Kanz
  starts at its word-by-word gloss, not the ﴿﴾ line. 1,996 of 14,574 cuts find no such place
  and keep the opening (mostly Pooya, which discusses its verses together); `snippets.anchored()`
  still asks those to name or quote the verse.
- `--mentions` puts every verse a shown phrase points at into the Tafsir tab as kind `mention`,
  with a reason quoting the phrase. Before, 1,612 such links were underlined and filterable but
  missing from the tab (266 narrations showed Tafsir 0).
- A live highlight is kept where its words recur in the new cut (5,026 extracts).
- Result: 10,301 docs, 15,612 links, 34,443 extracts; links without English tafsir 1,221 → 725.
  Every field outside the candidates matched v3, apart from `span_verses` in the 716 narrations
  whose mention verses moved into the candidates. Re-apply the two U+FFFD quote fixes (Kāfī 2:654,
  3:1199) after any rebuild.

## "Same teaching" links re-judged (2026-12-23)

A blind audit of 340 shown links found about 98% right for quoted, explains, mention and surah
links, about 88% for rulings and about 75% for `theme` ("Same teaching"): loose ties on short
aphorisms, the right idea under the wrong verse (42:37 for 3:134), one item of a long list. All
2,470 `theme` links were then re-read by Sonnet readers, 30 a batch, against a rubric with
three outcomes: keep (with a new reason), move (to the verse that makes the point, giving its
number and its first Arabic words), or hide. Calibration on the 54 audited links in the first
300: 43 agreed, and the differences were borderline. Every move's number was checked against
the Arabic the reader quoted (`quoted_verses.tokens` 3-grams over `quran.jsonl`). Readers saw
the first 7,000 characters of a narration; verdicts they flagged as resting on the unseen part
were re-read on the full text.

The verdicts go in through `--link-overrides`, a JSON keyed `"<hadith_id>|<verse_key>"`:

```
python3 scripts/quranic-insights/build_insights_index.py ... --mentions \
    --link-overrides tmp/qlight-v2-tahdhib/theme_overrides.json --out insights_v5
```

- Only `theme` links are touched. A move onto a verse the narration already links is dropped
  (the existing link stays). The moved link gets the new verse's own tafsir and the reader's
  reason, never the old verse's.
- An echo, story or paraphrase phrase pointing at a hidden or moved-away verse is hidden too,
  or `--mentions` would bring the link back. A quotation or a verse number stays, and shows as
  a `mention` with the quoted words (Uyūn 1:180 quotes «أُمْطِرَ عَلَيْهِمْ حِجارَةً مِنْ سِجِّيلٍ»).
- Result (insights_v5): of 2,470 theme links 1,540 kept, 359 moved (58 of them onto a verse
  already linked, so dropped), 571 hidden; 78 loose phrases hidden with them. 9,766 docs,
  14,989 links; 535 narrations lost their only links, 9,352 keep at least one candidate (the
  `verses_for_hadith` coverage line). Re-apply the two U+FFFD quote fixes, then re-run
  `verse_fields.py`: it clears every narration first, so the 535 lose their verse filter too.

## Rulings, translator glosses and echoes (2026-12-24, insights_v6)

Three more passes, all through the same `--link-overrides` file (now
`tmp/qlight-v2-tahdhib/link_overrides.json`, 5,592 entries):

- **Rulings.** All 3,033 `ruling` links re-read by Sonnet readers against a rubric with four
  outcomes: keep, move (to the verse the rule actually rests on), relabel as `theme` (the
  narration makes the verse's point but draws no rule from it), or hide. Entries carry
  `"kind": "ruling"`; an override only applies to a link of its own kind. Result: 2,573 kept,
  132 moved (50 onto a verse already linked), 45 relabelled, 283 hidden. All moves passed the
  3-gram check; the three changed verdicts on text clipped at 7,000 characters were re-read on
  the full text (al-Kāfī 1:1425 stays on 59:7: its unseen part defines the anfāl in 59:6's words).
- **Translator glosses.** 378 links whose only evidence was the English (a verse range like
  "2:255-257", a surah named in brackets, a verse the Arabic does not quote) were checked
  against the Arabic; 90 are blocked: `{"decision": "block"}` drops every link, mention and
  verse-page record for that verse (or `surah:N`) in that narration. An entry with another
  verdict can carry `"also_block": true`; a move off a blocked verse still applies.
- **Echoes.** The 6,736 narrations of Mīzān al-Ḥikma, Nahj al-Balāgha and al-Khiṣāl the span
  pass had not read were read for verse wording (`spans-echo/outputs/echo_pass.jsonl`, span
  format, `kind: echo`). 205 high-confidence echoes in 184 narrations are shown; 194 medium ones
  stay hidden like every other medium echo.
- **Keep reasons.** Before this build a `keep` override did not apply its new reason, so the
  1,540 kept theme links of insights_v5 still showed their old reasons. Fixed.
- **al-Istibsar** is built from its own root (`/mnt/share/rewayaat-backup/istibsar/quran`, run
  through a symlinked copy so nothing is written there; without overrides it reproduces the
  release exactly). Its 847 rulings copied from Tahdhīb follow the Tahdhīb verdict; its 657
  own rulings and 10 theme links were read like the rest. Load the two builds together, and
  feed `verse_fields.py` the combined verse-links file, or one book loses its links.

Result: main 9,674 docs + al-Istibsar 1,577 = 11,251; 18,971 verse-link records; 10,794
narrations keep at least one link. Every verse page's count matched its list (2,875 verses).

## "Explains" links re-judged (2026-12-24, insights_v7)

A fresh blind audit of 370 live links (insights_v6) found every `explains` link that quotes or
numbers its verse right (72 of 72 over two audits); every wrong one had no citation. The 944
uncited `explains` links were re-read against a rubric with four outcomes: keep, move (to the verse
the narration explains), `theme` (makes the verse's point without explaining it) or hide. Entries
carry `"kind": "explains"` in the same override files (al-Istibsar's in its own). Calibration on the
46 audited links: all 15 the audit called explanations kept, all 9 it called unrelated hidden or
relabelled. Every move passed the 3-gram check. All verdicts that changed a link were checked for
the verse's wording in the narration's full Arabic. Readers had missed it in long narrations, so 9
were reversed (e.g. al-Kāfī 8:2 «هم أهل الذكر الذين أمر الله هذه الأمة بسؤالهم» stays on 16:43).

Result: 501 kept, 221 relabelled, 55 moved (43 onto a verse already linked), 167 hidden; 27 of the
hidden come back as mentions because the narration quotes the verse. 11,141 docs, 18,803
verse-link records, 10,683 narrations keep at least one link; every verse page's count matched
its list (2,865 verses).
