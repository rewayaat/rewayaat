# Branching chains: discovery receipt (2026-12-31)

Source: read-only export of production `rewayaat_hadith` (→ `_20261224`), 62,605 records. Nothing was written to any index.
Files: `/mnt/share/rewayaat-backup/tmp/branching_chains_20261231/` (`dump.py`, `prod.jsonl`, `survey0.py`, `seg/`, `proto.py`, `evalm.py`, `eval2.py`, `size.py`, `branched_ids.json`). Chain boundaries come from the site's own `HadithDisplaySegmenter`.
All counts are from a trial parser. They size the work; they are not the final list.

## R1. Where the chains are
| | records |
|---|---|
| all | 62,605 |
| segmenter finds an Arabic chain | 40,841 |
| have stored steps (`chain_people`) | 40,502 |
| two or more transmission words in the first 300 letters, no stored steps | 278 (mixed: some real, e.g. Tahdhib 1:152, Ghayba Tusi:440; some not chains) |
| **chains that look branched** | **4,816** |
| matched "and/or" but look like body text | 319 |

Joins per branched chain: one 3,580; two 790; three 250; four or more 196.

| Book | branched | | Book | branched |
|---|---|---|---|---|
| al-Kafi | 1,878 | | Uyun akhbar al-Rida | 87 |
| Tahdhib | 870 | | al-Amali | 87 |
| al-Istibsar | 571 | | al-Tawhid | 73 |
| al-Faqih | 482 | | Maani al-akhbar | 66 |
| Kamil al-Ziyarat | 212 | | Thawab al-amal | 53 |
| al-Khisal | 151 | | al-Zuhd | 13 |
| Mujam (Muhsini) | 130 | | Mishkat | 8 |
| al-Ghayba | 125 | | Sifat, Mumin, Duafa, Fadail | 4, 3, 2, 1 |

None found: Ghurar, Mizan, Nahj al-Balagha, Risalat al-Huquq (the trial matched 14 in Mizan, all judged body text; phase 2 confirms).

## R2. The shapes
| Shape | Example |
|---|---|
| Pair at one step | A عن B و C عن D |
| Two full routes that meet, said outright | A عن B و C عن D **جميعا** عن E |
| Two full routes that meet, not said | al-Kafi 2:12 |
| Splits in a row | al-Faqih 5:238 (2×2×2) |
| "and others" | محمد بن يحيى وغيره |
| Two brothers | الحسن ومحمد ابنا علي |
| Ends on two men | زرارة ومحمد بن مسلم قالا |
| "or" (narrator unsure) | معاوية **أو** غيره: NOT two routes |
| Second chain after the text | al-Kafi 3:297 «ورواه عن أبيه عن…» |
| Restarted chain in al-Faqih's source list | «ورويته عن…», 46 of 395 entries |
| "by this chain" pointing at a branched chain | 329 of 963 pointers |

The Sunni route mark «ح» is not used: 12 matches, all other text.

## R3. How well rules find the meeting point
Answer key: one-join chains where «جميعا» marks the meeting point, with that word hidden from the rule.
"Attested" = the last man of the left route is seen taking from that man in unbranched chains.

| Rule | right | wrong | |
|---|---|---|---|
| attested, and both routes equal length; vowels present | 323 | 4 | 98.8% |
| same; no vowels | 30 | 2 | 93.8% |
| pair, attested; vowels present | 186 | 15 | 92.5% |
| genitive after "and", attested later | 61 | 5 | 92.4% |
| attested only; no vowels | 71 | 0 | 100% (answer key may be unrepresentative) |
| attested only; vowels present | 18 | 13 | 58% |
| equal length only | 33 | 19 | 63% |
| evidence disputed | 6 | 82 | 7% |

Case endings decide where the second route starts: nominative = the compiler's own source, genitive = the previous man's partner. Vowels are nearly absent in al-Istibsar, al-Khisal, al-Ghayba, al-Tawhid, al-Amali, Maani and the Mujam.

Joins: plain pair 2,102; marked "together" 1,409; pair at the end 798; strong rule 764; "or" 301; need reading 1,749. **Chains with a join that needs reading: 1,815.**

## R4. Data faults found on the way
- **Two men stored as one step**: 992 of the branched chains, e.g. «صفوان وفضالة» (al-Istibsar 4:94). Neither man gets a link.
- **A printed name with no step**: 1,186 (includes parser noise). Either fault: 1,899.
- **Identification leaning on the wrong neighbour**: `chain_resolve.py` `resolve_chain` uses `keys[position ± 1]` as pupil/teacher without looking for "and". 1,493 `chosen` links in 1,244 hadith touch a join. They need rechecking; they are not known to be wrong.
- **Probable misprints**: «جميعا» with no "and", e.g. al-Istibsar 3:433 «ابن بكير عن النضر … جميعا».

## R5. Completeness check
Every word in a chain starting with و that the parser did not explain: 913 distinct words, 3,427 uses, 1,760 hadith not already listed. Most are not names (وجل, وما, وثلاثمائة), but real misses sit there (ووهيب, وغيرهما, والسري, ومحرز). 28 chains say "together" with no "and" found; at least 8 of 14 sampled were real misses.
Second-chain candidates after the text: 230, mixed with false matches.

## R6. Phase 1 results (2026-12-31)
Reader: `scripts/narrators/chain_shape.py`; scorer: `chain_shape_score.py`. Final output: `shapes6.jsonl`, `score6.txt` in the working folder.

| | chains |
|---|---|
| straight | 35,997 |
| split, settled by rule | 3,876 |
| split, left open for reading | 968 |
| structurally invalid | 0 |

Answer key («جميعا» hidden, every «و» scored): 1,211 right, 17 wrong (98.6%), 278 left open. Most of the 17 cannot be settled without the hidden word. Reason groups under 98% are small (7 to 189 joins); the phase 2 audit samples them separately.
A split chain here can still be body text or a biographical note («و كنيته أبو ضريس»); phase 2 sorts those out.

**Reader trial**, 40 chains, two independent Sonnet readers:
- same answer on 40 of 40;
- main-model check of all 40: 39 right. The miss was a planted chain with «جميعا» removed, marked "likely".
- cost: 78,303 and 78,577 tokens, about 75 seconds each.
- both readers corrected a rule: a genitive after «محمد بن يعقوب عن A عن B» belongs to al-Kulayni as easily as to A.
Limit: agreement between two readers of the same model is not proof. The audit in phase 3 stays.

**Still to do in phase 1:** the 300-chain gold set read by hand (steps 4 and 5).
