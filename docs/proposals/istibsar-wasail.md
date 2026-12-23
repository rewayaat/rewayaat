# Al-Istibṣār and Wasāʾil al-Shīʿa, in our own AI translation

**Status (2026-12-23): al-Istibṣār is finished on staging and waits for approval to go live. Wasāʾil is on hold.**

| al-Istibṣār | |
|---|---|
| Narrations | 5,551 in 928 chapters, every one with an English translation, an AI chip and tags |
| Al-Ṭūsī's own remarks | shown as notes on 2,044 narrations |
| Similar | 5,061 have at least one; every link stands in both directions |
| Verses | 1,592 linked to a verse |
| Narrators | about 88% of names linked; 99.5% agree with the same report in Tahdhīb |
| Left out | al-Ṭūsī's preface, which the site has no place for |

What a later book should know:

- «عنه» after a full chain is often a man in the middle of it, not the shaykh who opens it. The test is
  whether he is ever seen by name narrating from the next man. Corrections are in
  `scripts/data/istibsar/chain_adopt.json`.
- `chain_tamyiz.py` works on the whole index. Loading one book with it moves links in the others; put
  those back from live before a release.
- Restamp narrator page addresses after `chain_links_en.py`, not before it.

## Rules

1. Our own translation, from the Arabic, by Opus. No published English is copied in, for either book.
2. Never redo work we have. When a narration is already in the database (its *twin*), its tags, verse
   links and similar links are copied from the twin. Agents only see what has no twin.
3. Every document carries `ai_generated: true`, and readers see it.
4. A checkpoint with the user before each agent pass and before any production write.

## What we measured

| | al-Istibṣār | Wasāʾil |
|---|---|---|
| Source | OpenITI `0460ShaykhTusi.Istibsar.Shia001157Vols` | OpenITI `1104...WasailShica.Zaydiyya0000248`, gaps from `Shia001187Vols` (both Āl al-Bayt edition) |
| Volumes | 4 | 30 |
| Narrations | 5,456 parsed; WikiShia gives 5,511 (author's count) or 5,558 | 35,163 of 35,868 numbers found; 705 to recover |
| Structure | clean: `### $` narration, `### \|\|` chapter (906) | numbers and chapters run inline; needs a real parser |
| Compiler's remarks | about 2,150 passages by al-Ṭūsī | al-Ḥurr's «أقول» remarks and «ورواه...» parallel routes |
| Editor's footnotes | markers such as (1) remain, but no footnote text was seen in the file | yes: source references (al-Kāfī 3: 190/905) and variant readings, about 457,000 words |
| Twin in our 57,046 | 2,503 (46%) at 0.7 match, 1,749 at 0.8 | about 41% at 0.7, counting al-Istibṣār as loaded |

The match compares three-word runs in the last 55% of each narration (at most 60 words). It is an
estimate: 0.7 lets in some wrong pairs, and short «مثله/نحوه» entries match falsely. The Wasāʾil
figure is from the 27,591 narrations the first parser could read.

## Phases (the same for both books)

**1. Extract.** Numbered narrations, volume, book, chapter, remarks, footnotes. Text carried over a page
break is rejoined and page marks removed. Gate: number sequence complete or each gap explained; 100
narrations read against the source.

**2. Find twins.** Match on the full text, not only the ending. For Wasāʾil, first use the footnote
reference (book, volume, page, number), then confirm by text. Three classes:
- `same`: same wording, copy everything below;
- `close`: a difference in chain or wording, checked by Sonnet before copying;
- `new`: goes through the agent passes.
Gate: 200 pairs read in full. «مثله» and «نحوه» entries never count as twins by text.

**3. Translate (Opus).** The brief from `translation-eval.md`, with a fixed glossary. The agent sees the
chapter title and the previous narrations, so «عنه» and «مثله» are read correctly. Chapter titles and
remarks are translated too. Wasāʾil reuses our own al-Istibṣār English where the text is the same.
Gate: 100-narration sample for the user and a hawza reader before the rest runs.

**4. Review (Sonnet, against the Arabic).** Every al-Istibṣār narration. For Wasāʾil, volume 1 in full and
a 15% sample after that, plus rule checks on all: empty or cut text, chain names dropped, numbers and
negations that differ. These are our translations, so errors are fixed, not only listed.

**5. Enrich.**

| Field | Has a twin | New |
|---|---|---|
| `topic_tags` | copied | Sonnet, 250 a batch |
| Qur'an links (insights) | copied with their reasons | v2 review; for Wasāʾil only narrations that quote or cite a verse |
| Clickable verse quotes | verse copied, position found again in the new text | `quoted_verses.py`, then the span pass |
| Similar narrations | the twin, plus the twin's own list | candidates judged: top 10 for al-Istibṣār, top 3 for Wasāʾil |
| Narrator links | not copied: chains differ | the resolver, by rule, no agents |
| `verse_keys`, `verse_surahs` | `verse_fields.py` | same |

New links are written in both directions, so existing narrations gain them too.

**6. Notes.** As in Tahdhīb, in Arabic and English under the narration: al-Ṭūsī's reconciliations, and
al-Ḥurr's «أقول» and parallel routes. Wasāʾil's footnote references become links to the narration in our
copy of the source book. The modern editors' variant notes are left out until we settle their rights.

**7. Site.** See below. **8. Load.** Staging index, local check in both languages, snapshot, new dated
index built from production's current documents, alias flip, restart, live check.

## The AI chip

- Field `ai_generated` (boolean) on the document, `HadithObject` and `CARD_FIELDS`.
- Chip **"AI-generated translation"** beside the English text, on the search card (`vue-components.js`)
  and the hadith page (`hadith-card.html`). Tapping it says: "Translated from the Arabic by AI. Check the
  Arabic before relying on it." It never suggests that the narration itself is AI-generated.
- The Arabic site shows no English, so no chip there; the book introduction still says it.
- Also in the Edition line, in copied and shared text, and in the connector's results.

## Introductions

**Al-Istibṣār (draft).** "The last of the Four Books, compiled by Abū Jaʿfar Muḥammad b. al-Ḥasan al-Ṭūsī,
known as Shaykh al-Ṭāʾifa (d. 460/1067). After *Tahdhīb al-Aḥkām* he gathered here the narrations that
appear to conflict. Each chapter opens with the reports he relies on, then gives those that seem to
oppose them and explains how they can be reconciled. His explanations appear in the notes beneath the
narrations. **The English translation of this book was made by AI from the Arabic and is marked on every
narration. It has not been published or approved by a scholar; please check the Arabic before relying on
it.** The Arabic text is from OpenITI."

**Wasāʾil (draft).** "The great legal hadith collection of Muḥammad b. al-Ḥasan al-Ḥurr al-ʿĀmilī
(d. 1104/1693). He arranged close to 36,000 narrations from the Four Books and many other works by legal
topic, naming the source of each. The chapter titles state the ruling he draws from the narrations under
them." Then the same AI notice.

Volume introductions (English and Arabic, `section_summaries.json`) are written from the extracted
headings, each ending "Translated by AI." For al-Istibṣār: 1 purification and prayer; 2 zakāt, fasting,
ḥajj; 3 debts, testimony, judgments, trade, marriage, divorce; 4 manumission to blood-money. To be checked
against the headings. Also needed: covers, Arabic names, `book_summaries.json`, shelf order (al-Istibṣār
fourth in `PRIMARY`, Wasāʾil by 1104), connector book list and counts.

## Cost

Estimates in tokens, from rates measured on Tahdhīb (tags 870 a narration, similar 834 a pair, verse review
1,740, spans about 1,000, translation review 1,450). Translation is a guess until the sample runs.

| Pass | al-Istibṣār | Wasāʾil |
|---|---|---|
| Translation (Opus) | 3M | 18M |
| Review | 8M | 8M |
| Tags | 2.6M | 18M |
| Similar | 21M | 53M |
| Verse links and spans | 8M | up to 58M, less with the quote filter |
| **Total** | **about 43M** | **about 155M at most** |

Without reuse and the Wasāʾil limits: about 70M and 500M.

## Risks to settle before Wasāʾil

- **Repeats in search.** About 40% of Wasāʾil repeats narrations we show already. Search should show the
  original first with "also in Wasāʾil", or results fill with doubles. Same for search engines: a repeated
  narration's page should not compete with the original's.
- **Production room.** The hadith index is 1.4 GB for 57,046 narrations; the disk has 4.4 GB free and the
  heap is 1 GB. Load-test before adding 35,868 more. `rewayaat_hadith_20260909` (1.2 GB) could go, if the
  user agrees.
- **Source terms.** Confirm OpenITI's licence and the credit it asks for before publishing.
