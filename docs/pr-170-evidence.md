# Issue #170 evidence

Local stack: this branch on :8012, read-only against the test Elasticsearch on :9202
(narrator index `rewayaat_narrators_20261207`, 50,038 narrations).

## Count parity (section 10.4)

`/v1/narrations?narrator=<id>` `totalResultSetSize` vs the narrator page's "In this collection"
figure vs `chains` from `/v1/narrators/<id>/preview`. The first five are the five most frequent
narrators of Al-Kafi (the largest book); the last five are men with 10-50 narrations who hold an
entry in the rijal books.

| id | filter total | page band | preview chains | agree |
|---|---:|---:|---:|---|
| n000706 | 4728 | 4728 | 4728 | yes |
| n034836 | 4223 | 4223 | 4223 | yes |
| n000034 | 4141 | 4141 | 4141 | yes |
| n000220 | 3310 | 3310 | 3310 | yes |
| n000912 | 2912 | 2912 | 2912 | yes |
| n000911 | 47 | 47 | 47 | yes |
| n000867 | 36 | 36 | 36 | yes |
| n001013 | 32 | 32 | 32 | yes |
| n013890 | 22 | 22 | 22 | yes |
| n000514 | 19 | 19 | 19 | yes |

No mismatch. (n000394 Hammad: 823 in all three, checked separately.)

## Performance (section 6)

`GET /v1/narrations?...&per_page=100`, 20 runs after 2 warm-ups, wall time through urllib on one
machine that was also running other work, so read to about +/-50 ms.

Baseline: a build of `origin/master` run from a temporary worktree on :8014 against the same
Elasticsearch. The three rows with new params have no "before" (master ignores them).

| case | before p50 / p95 ms | after p50 / p95 ms |
|---|---|---|
| q=prayer | 197 / 338 | 221 / 287 |
| q=الصلاة | 279 / 331 | 277 / 350 |
| narrator=n000394 | n/a | 756 / 910 |
| narrator=n000012&q=الصلاة (n000012 is not in this index; used as given) | n/a | 335 / 375 |
| book=al-kafi | n/a | 727 / 889 |
| book=al-kafi&book=al-amali&narrator=n000012 | n/a | 1036 / 1119 |

Append page 2 (no aggregations after this change):

| case | before p50 / p95 | after p50 / p95 |
|---|---|---|
| q=prayer | 521 / 625 | 500 / 587 |
| q=الصلاة | 276 / 419 | 268 / 369 |

Budget: first-page p95 of `q=prayer` rose by -51 ms (287 vs 338), inside the +60 ms budget; page 2
is not slower. The no-words rows are slow in absolute terms, which the budget did not cover: with
`per_page=1` the same `narrator=n000394` request takes about 100 ms, so the time is the per-hit
card work (chain rendering and highlighting for 100 narrations whose isnad is long), not the
aggregations, the base count or the sort script. Page 2 of the same query is just as slow.

## Sort script (AC-F8)

`/v1/narrations?book=<slug>&per_page=100` for every one of the 21 books returned 200 with a full
first page sorted by book, volume and number. No book errored, so `setupSortBuilders` was not
changed. `page=100` of Al-Kafi (the last page inside the 10,000 window) returns 100 rows;
`page=101` is a 500 from Elasticsearch, which the client never requests (the window cap stops at
10,000).

## Window cap (AC-F7)

See the report; measured in a browser by loading pages until `hasMoreNarrationsToReveal` went false.

## HTML TTFB (AC-C3)

10 runs each, `curl -w %{time_starttransfer}`: `/` 15.3 ms mean, `/?narrator=n000394` 19.4 ms mean
(+4 ms, +27% relative; the extra is the server-side narrator label lookup for the page title and
heading). Absolute cost is small but the 10% relative budget is not met.

## Full suite

`mvn test -Dtestcontainers.enabled=true`: 923 run, 2 failures, both in `ChapterChainLinksIntegrationTest`
(chapter page rendered no chain links). The class passes alone and together with `SearchFacetsIntegrationTest`,
so it is order dependent in the full run; not shown to be caused or cured by this branch.
