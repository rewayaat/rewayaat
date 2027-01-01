# Branching Chains Implementation Plan

**Goal:** Every hadith whose chain splits is stored and shown with its real routes, and every one of the 62,605 records is accounted for.

**Architecture:** An offline reader turns each chain into "who took from whom". Rules settle what the text settles, readers settle the rest, and what nobody can settle is marked unclear. The result is one small extra field on the branched hadith. The server turns it into display blocks once; hadith pages, search cards and the AI connector all use those blocks.

**Working directory:** `/mnt/share/git/rewayaat-branching` (branch `feature/branching-chains`)

**Discovery evidence:** [`discovery-receipt.md`](2026-12-31-branching-chains/discovery-receipt.md) (R1–R5)

**Status:** approved 2026-12-31. Phases 1 to 4, 6 (page and search results) and 7 done; the list of link changes approved by the user the same day. Phase 8: update rehearsed locally (`scripts/narrators/branching/ship.py`), nothing live yet. Phase 5 and the narrator index rebuild come after the release.

**Execution policy:** One PR per code phase. Ask before any agent reading, and before any production write. Change of a man's identity needs a rijal book's words behind it (standing rule, 2026-12-29). No AI attribution on commits.

**Maintainability:** extend `chain_mentions`, `chain_resolve`, `chain_check`, `HadithCardFactory`, `ChainView`; no second pipeline. Existing CSS tokens and message bundles (English and Arabic).

---

## Decisions

| ID | Decision | Why / evidence | Proof | Risk |
|---|---|---|---|---|
| DEC-001 | Store edges ("step 2 takes from step 5"), not a list of full routes | al-Faqih 5:238 is 2×2×2: 8 routes, 7 men. Edges stay small and never repeat a man | schema tests | high |
| DEC-002 | New field `chain_shape`; `chain_people` keeps its flat order | `ImamInBody`, `KulayniGroups`, `NarratorController`, `correct_links.py` read the flat list | their tests stay green | high |
| DEC-003 | Written only on branched or unclear hadith. No field = straight chain | about 4,800 writes, not 62,605 | count query | standard |
| DEC-004 | Shape carries the offsets of the steps it was made for. On mismatch, show the names with no connecting lines | other scripts rewrite `chain_people`; an old shape must never draw a false route | unit test, monitor = 0 | high |
| DEC-005 | Unsettled joins are stored and shown as unclear, never guessed | R3: weakest rules are 7–63% right | audit | high |
| DEC-006 | "or" is its own type: one route, narrator unsure | R2 | unit test | standard |
| DEC-007 | Blocks computed once in Java, sent to the search card | `addChain` and `chainOf` are already two copies of one rule | parity test | standard |
| DEC-008 | Completeness proved by a ledger with one row per record | "not a single hadith left out" | ledger = 62,605, none unexplained | high |
| DEC-009 | Rules accepted by type, only at 98%+ on the answer key; everything else is read | R3 | score script | high |

## Data model

A data model change is needed, but only an addition. No existing field changes meaning.

```json
"chain_shape": {
  "v": 1,
  "at":  [3, 27, 50, 71, 80, 108, 130],
  "to":  [[1], [4], [3], [4], [5], [6], []],
  "alt": [],
  "same": [],
  "closed": [],
  "unclear": [],
  "why": {"2": "attested+equal"}
},
"chain_form": "branched"
```

- `at`: start offset of each `chain_people` step (DEC-004). `to[i]`: the steps man *i* took from; `[]` ends the chain.
- The example is al-Kafi 2:12 (offsets illustrative): Muhammad b. Yahya→Ahmad→Ibn Mahbub, and Ali b. Ibrahim→his father→Ibn Mahbub.
- `same`: a man printed twice, `[first place, later place]`; drawn once. `closed`: where a route ends because another begins («ورويته», «مثله»).
- `alt`: groups of steps joined by "or". `unclear`: steps whose join is unsettled; their `to` is `[]`.
- `why`: per join, one of `marked`, `case`, `attested+equal`, `pair`, `read`.
- `text`: spans stored as steps that are words of the question, not men. `aka`: another name of the man before («المعروف بابن مقبرة»). Neither is drawn as a step.
- `chain_form`: `branched` or `unclear`. For counting and monitoring.

Mapping (additive, no reindex):

```json
{"properties": {
  "chain_shape": {"type": "object", "enabled": false},
  "chain_form":  {"type": "keyword"}
}}
```

Validity: `at` and `to` match the step count; edges only point forward; no loops; every step reachable from a first step; every route reaches an end or an `unclear` step.

A second chain printed after the text (R2) is a separate chain, not a branch. Phase 5 stores it as `chain_more: [{people: [...], shape: {...}}]`.

---

## Phase 1: The reader

**Objective:** a tested function from chain text and steps to edges.

**Files:** create `scripts/narrators/chain_shape.py`, `test_chain_shape.py`, `chain_shape_score.py`, `scripts/data/narrators/chain_shape_gold.json`; modify `chain_mentions.py` + `test_chain_mentions.py`.

- [x] **Step 1 (Exact): failing tests**, one per shape in R2, from real hadith. Contract:

  ```python
  # shape(text, steps, evidence) -> {"to": [...], "alt": [...], "unclear": [...], "why": {...}}
  KAFI_2_12  = [[1], [4], [3], [4], [5], [6], []]
  FAQIH_5_238 = [[2, 3], [2, 3], [4, 5], [4, 5], [6], [6], []]

  def test_two_routes_that_meet():
      assert shape(*case("Al-Kafi-Volume-2-Kulayni:12"))["to"] == KAFI_2_12

  def test_three_pairs_in_a_row():
      assert shape(*case("Man-La-Yahduruh-al-Faqih-Volume-5-Saduq:238"))["to"] == FAQIH_5_238
  ```
- [x] **Step 2 (Structured): split merged names** in `chain_mentions.py` («صفوان وفضالة» → two). Split when the word after و opens a name in the corpus. Never split وهب, وهيب, واصل, الوليد, واقد, وكيع, ولاد, وضاح, or «عالم الغيب والشهادة».
- [x] **Step 3 (Structured): decide each join in order**: "or" → "together" word → case ending → pair attested → two routes attested and equal length → otherwise `unclear`. Evidence counts come only from unbranched chains.
- [ ] **Step 4 (Structured): gold set.** 300 chains read by hand, spread by book, shape, and vowels/no vowels. Not used to tune.
- [x] **Step 5: score** per rule and per book; drop any rule under 98% to "read".

**Done when:** [REQUIRED] every R2 shape has a passing test. [REQUIRED] each accepted rule is ≥98% on the «جميعا» answer key and on the gold set. [REQUIRED] existing narrator tests pass.

## Phase 2: Every hadith accounted for

**Objective:** one ledger row for each of the 62,605 records.

**Files:** create `scripts/narrators/chain_shape_ledger.py` + test; modify `chain_check.py`.

- [x] **Step 1 (Exact): outcomes.** `no_chain`, `single`, `branched`, `to_read`, `body_text`. No default: an unexplained record fails the run.
- [ ] **Step 2: three nets**, each independent of the reader:
  1. every word starting with و in a chain is a known join, part of a name, or on a reviewed list of non-names (913 words today);
  2. every "together" or dual word («جميعا», «قالا») has a split before it (28 today);
  3. every record with chain words but no steps (278) is examined.
- [ ] **Step 3: cross-book net.** al-Istibsar repeats Tahdhib, and `llm_similar` links parallels. A branched chain whose twin is straight goes to `to_read`. Where the twin has vowels, use them.
- [ ] **Step 4: misprint list.** Suspected misprints (al-Istibsar 3:433) are listed against the printed text. Nothing is changed without the user's approval.

**Done when:** [REQUIRED] ledger rows = index count, zero unexplained. [REQUIRED] 400 random `single` chains read by hand contain no branch. A miss means fix the net and draw a fresh 400. Zero in 400 still allows up to about 0.75% missed, so the three nets carry the claim, not the sample alone.

## Phase 3: Read the hard ones

**Objective:** settle the 968 chains rules cannot (1,815 before phase 1).

- [x] **Step 1: trial batch of 40**, two independent readers (Sonnet), planted known answers. Report accuracy and tokens, then **ask before the rest**.
- [x] **Step 2: remaining batches.** Two readings each. They see text, steps and evidence, not the rule's guess. Agreement → accepted. Disagreement → main model reads. Still open → `unclear`.
- [x] **Step 3: audit** 150 accepted at random.

**Done when:** [REQUIRED] ≥98% on planted answers and on the audit. [REQUIRED] no `to_read` rows left.

## Phase 4: Repair names and identifications

**Objective:** steps and links are right on branched chains.

**Files:** modify `chain_resolve.py`, `chain_links_en.py`, `isnad_neighbours.py`, `relations_check.py` and their tests.

- [ ] **Step 0: remove stored steps that are not men** (question text, «و آله», «وزاد فيه»). About 1 in 15 rule-settled splits is only this (receipt R6), so it comes before anything is drawn.
- [ ] **Step 1: apply split and missing steps** (up to about 1,900 hadith). Update `chain_people`, `chain_links`, then re-align English.
- [ ] **Step 2 (Structured): neighbours from edges.** `resolve_chain` replaces `keys[position ± 1]` with the men above and below on the route. Straight chains must resolve exactly as before.
- [ ] **Step 3: recheck the 1,493 links** that touch a join. Output: kept, changed, no longer supported.
- [ ] **Step 4: review list** for the user: each changed or removed link with the book's words. No book → leave the link and list it.
- [ ] **Step 5: teacher/student lists** use edges. This drops false pairs and adds the real pair where a route rejoins, which today is skipped.

Work from the live links, never a clean re-resolve: later hand corrections (`load_links.py`, `apply_moves.py`, `apply_links.py`) live only in the index.

**Done when:** [REQUIRED] zero link changes on straight chains. [REQUIRED] every identity change carries a citation and the user's approval.

## Phase 5: Second chains after the text

**Objective:** «ورواه … عن …» routes are captured.

- [ ] Read the 230 candidates plus al-Faqih's 46 restarted entries; discard false matches.
- [ ] Store as `chain_more`; show under the main chain as "Also narrated through".

**Done when:** [REQUIRED] every candidate has an outcome in the ledger.

## Phase 6: Show it

**Objective:** the Rijal panel draws the routes on every page that has it.

**Files:** create `core/ChainShape.java` + test; modify `HadithCardFactory.java`, `QueryStringQueryResult.java`, `HadithObject` if needed, field lists in `BookPageController`/`NarratorService`, `hadith-card.html`, `index.html`, `rewayaat.js`, `rijal-chain.js`, `manuscript.css`, `narrator-cards.css`, both message bundles, `ChainFieldsAreFetchedTest`. More than 10 files: split into 6a (Java and data) and 6b (templates, script, styles).

```
Two routes (al-Kafi 2:12)               Pairs (al-Faqih 5:238)

7 narrators · 2 routes                  7 narrators · side by side at 3 steps

┌ Route 1 ───────────┐                  ┌ together ───────────────┐
│ ◆ Muhammad b. Yahya│                  │ ◆ my father  ◆ Ibn Walid│
│ ◆ Ahmad b. Muhammad│                  └────────────┬────────────┘
├ Route 2 ───────────┤                  ┌ together ───────────────┐
│ ◆ Ali b. Ibrahim   │                  │ ◆ Sad       ◆ al-Himyari│
│ ◆ his father       │                  └────────────┬────────────┘
└─────────┬──────────┘                  ┌ together ───────────────┐
   both routes meet                     │ ◆ Ahmad     ◆ Ibrahim   │
 ◆ al-Hasan b. Mahbub                   └────────────┬────────────┘
 ◆ Hisham b. Salim                       ◆ al-Qasim b. Yahya
 ◆ Habib al-Sijistani
```

**State 2026-12-31:** built ahead of phase 4 for the server-drawn card. The user rejected stacked boxes (the sketch above) and asked for a tree whose line splits and rejoins; names are cut short, tapping one opens the narrator card, the panel widens for the tree and shrinks on other tabs, four across fit a phone. Not built: the search-result card. A chain the text leaves open is listed with no lines and a note. Preview: `run.sh` in the working folder, port 8092.

Changed the same day at the user's word: the tree reads from the Imam down to the book, with arrowheads,
and every chain is drawn this way, split or not. Only the `unclear` ones stay a list. An Imam named in
the narration and not in the chain stands at the top, with no note (removed at the user's word) (`ImamInBody`): only where the words
before his name show he was met; «أبا جعفر» and «أبا الحسن» alone are shown as the shared name, never
as one Imam. Still to do: the search-result card (Vue).
Then, also with the user: «narrated by» (Arabic «برواية») beside the first arrow only, never "narrated to" or
"heard from"; a sentence on top ("Reached Al-Kāfi by two routes, both going back to …"), left out where the text
gives no count; the last box names the compiler (`Compilers`, by id); hovering a name lights the same man in the
tree and in the printed chain, and clicking still opens his card (on phones he is lit while the card is open).

For phase 4: nine bare «سلمان» links to Salman al-Farsi, `scripts/data/narrators/salman_links_proposed.json`,
applied to the preview only.

- [ ] **Step 1 (Structured): `ChainShape.blocks(people, shape)`** returns `line`, `together`, `routes`, `either`, `unclear` blocks; nested where three routes meet at different points. Invalid or outdated shape → names without lines.
- [ ] **Step 2: panel.** Routes stacked by default, side by side when the panel is wide enough (container query). Straight chains look exactly as now.
- [ ] **Step 3: wording.** "7 narrators · 2 routes". "or" reads "one of these". Unclear reads "The text does not show where these routes join". Full Arabic wording, right to left.
- [ ] **Step 4: accessibility.** Nested ordered lists with "Route 1 of 2" labels. No meaning carried by lines or colour alone. Works without script and with reduced motion.
- [ ] **Step 5: `rijal-chain.js`** finds the last man by a data attribute, not `:last-child`, which nested lists break.
- [ ] **Step 6: screenshots** desktop and phone, English and Arabic, on hadith page, chapter, search and narrator page, for each block type.

**Done when:** [REQUIRED] server and search card give the same blocks for 50 real chains. [REQUIRED] straight-chain HTML unchanged. [REQUIRED] screenshots checked.

## Phase 7: AI connector

**Files:** `ChainView.java`, `NarrationRepository.java`, `ChainViewTest`, `real-chains.json`, `docs/mcp-connector.md`.

- [ ] Add `takes_from` (step numbers) to each step and `routes: n`; keep `step` numbering so existing users are not broken.
- [ ] Rewrite the "order" note: step order is print order, `takes_from` says who took from whom. State unclear joins and "or" plainly.

**Done when:** [REQUIRED] al-Kafi 2:12 returns Ahmad `takes_from` Ibn Mahbub, not Ali b. Ibrahim.

## Phase 8: Release and keep it right

- [ ] **Order:** code first (missing field = today's view), then data. Rehearse on the local index.
- [ ] **Production data (ask first):** snapshot → add mapping → save the before-values → update in small throttled batches → compare counts with the ledger. Undo: before-values file; new fields removed with `strip_chain_fields.py`.
- [ ] **Narrator pages:** new narrator index, alias switch, restart (6-hour cache).
- [ ] **Check live content:** one hadith per shape per book, on the page, in search and in the connector.
- [ ] **Guard:** `chain_check.py` fails on an invalid or outdated shape, or a record missing from the ledger. Chain reload runbook updated. New books (Wasa'il) go through the same steps.

**Done when:** [REQUIRED] live counts equal the ledger. [REQUIRED] outdated shapes = 0.

---

## Order and dependencies

1 → 2 → 3 → 4 → 8. Phase 6 and 7 need only the data model, so they can run alongside 3 and 4 using test data. Phase 5 can follow the first release.

## Risks

- **Books without vowels** (mainly al-Istibsar) carry most of the uncertainty. The Tahdhib twins help; some joins will stay unclear.
- **Answer key bias:** chains that say "together" may be easier than chains that do not. The hand-read gold set tests this.
- **The segmenter may cut a chain short.** The 278 records and the 400-chain sample test this.
- **Disk:** 22 GB free on `/mnt/share`, 9.8 GB on root. No extra full index copies.

## Out of scope, noted

- Clipped vowel marks at the start of some names («َعَلِيُّ» in al-Kafi 2:12): visible in the panel; fix with the phase 4 offsets.
- al-Kulayni's «عدة من أصحابنا» stays one step with its members listed, as now.
