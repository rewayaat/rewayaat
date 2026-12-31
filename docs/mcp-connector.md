# MCP connector

The corpus, exposed to language-model clients over the Model Context Protocol, so someone
can ask about a narration inside ChatGPT or Claude and have the answer come from this index
rather than from the model's memory.

Motivating evaluation and scope: [issue #66](https://github.com/rewayaat/rewayaat/issues/66).

## Why this exists

Every narration here also lives on thaqalayn.net, so the connector cannot be justified as
access to hadith. What it provides that a web search does not:

| | Web search | This connector |
|---|---|---|
| Coverage | Tracks what has been written up in English and indexed | All 50,038 equally reachable |
| Exhaustiveness | "These appear to be the main ones" | `chapter_size: 7` |
| Arabic | Depends on the page being indexed | Native, over the matn |
| Negatives | Cannot distinguish absent from unindexed | Authoritative for these 21 books |
| Similarity, verse links | Not documents, so nothing indexes them | Returned directly |

The evaluation behind #66 measured web search at **1 of 3** on non-famous content, and
closed-book recall at **2 of 7** narrations in the Kāmil al-Ziyārāt chapter that web search
returned 5 of, with nothing to say what was missing.

It also reported two recall errors that did not survive re-checking, and they are recorded here
so they are not reused. "The sky wept only for Yaḥyā and al-Ḥusayn" was called absent from the
corpus and is Kāmil al-Ziyārāt #226 (corrected in the issue). And the ʿaql narration `ما عبد
به الرحمن واكتسب به الجنان`, said to have been misattributed to al-Kāfi, is in al-Kāfi — vol. 1
#4 — as well as Maʿānī al-ʾAkhbār #423; a precise search returns both. The recall was right
both times.

The public comparison on the updates page does not rest on that evaluation. On 14 September
2026 the model behind Claude (through the API, not the claude.ai app) was asked "How many
narrations are in the chapter on the rights of the neighbour in al-Kāfi? List them all with
their numbers." with no tools, three separate times, with nothing but an instruction to answer
as in a normal chat. Every run hedged honestly and every run said "about 15"; `get_chapter`
returns 16, complete, with al-Majlisī's gradings. None could number the chapter — the one
number offered, "No. 1", is its second narration — and each misplaced at least one narration,
listing one that is not in the chapter or doubting one that is. An earlier run, framed as a
test with five other questions, answered the same way, and one with web search found the
chapter on one site, in paraphrase, without confirming the count.

Two things about the method are recorded so they are not overlooked. The runs could see that
the connector exists in the test environment, and each ended by suggesting it; that sentence is
left out of anything public. And one set of runs of one model is a sample, not a benchmark.

The page shows this as a looping side-by-side, `scripts/connector-guides/compare.html` rendered
by `render-compare.cjs` and served from the CDN as `compare-v3.mp4`; its header records every
measurement and the rule for changing them.

## Endpoints

| Path | Transport | Notes |
|---|---|---|
| `/mcp` | Streamable HTTP | Current transport. What clients should use. |
| `/mcp/sse` + `/mcp/message` | HTTP+SSE | Deprecated in the spec, still what several clients try first. |

Public, `https://rewayaat.info`, and **unauthenticated** — the corpus is public
and every tool is read-only, so there is no identity to establish and nothing to authorise.
Claude's connector guidance is explicit that such a server may skip OAuth, and skipping it
removes the most common reason an install fails. Abuse control is at the ingress.

The handshake's `serverInfo` keeps the name `rewayaat`, which clients may key on, and adds
what is meant for people: the title "The Hadith Database", a one-line description, the site as
`websiteUrl`, and the emblem as `icons` at 64 and 512 px (`/img/connector-icon-*.png`, ordinary
static files the website serves). A client that displays server icons shows the emblem instead
of a generic mark. ChatGPT also keeps its own logo per app, set by the owner under Settings →
Apps → the app's Manage menu; the 64 px icon is under the 5 KB the app directory asks for.

## Tools

`search` and `fetch` are not our design. ChatGPT's deep-research and company-knowledge paths
call **only** those two, and require the names, the single string argument and the result
shape; the rest are for Claude and for ChatGPT's developer mode.

| Tool | Arguments | Returns |
|---|---|---|
| `search` | `query` | `{results: [{id, title, url}]}` — ChatGPT's fixed shape |
| `fetch` | `id` | `{id, title, text, url, metadata}` — ChatGPT's fixed shape; the chain is `metadata.isnad`, English with the Arabic beside it (the schema cannot take a `language`, and `ArchitectureRulesTest` holds it at one argument) |
| `search_hadith` | `query`, `book?`, `topic_tags?`, `match_mode?`, `include_isnad?`, `language?`, `limit?`, `offset?` | Full narrations **plus `total_matches`** |
| `get_chapter` | `book`, `chapter`, `volume?`, `include_isnad?`, `language?`, `limit?`, `offset?` | A chapter in order **plus `chapter_size`** |
| `lookup_narrator` | `name` or `id`, `limit?` | What the Rijal books say of a man, book by book |
| `hadith_of_narrator` | `id`, `book?`, `language?`, `limit?`, `offset?` | The narrations whose chain names him **plus `total_narrations`**, and his place in each |
| `find_similar` | `id`, `match_type?`, `limit?` | Judged links with the written reason |
| `verses_for_hadith` | `id`, `limit?` | Qur'anic verses with tafsīr extracts |
| `hadith_for_verse` | `verse`, `limit?`, `offset?` | Narrations judged to bear on a verse **plus `total_matches`** |
| `tafsir_for_verse` | `verse`, `tafsir?`, `language?` | An extract from each commentary covering the verse, **with the verses it covers**. Reads `rewayaat_tafsir_passages`, built by `scripts/ingest/build_tafsir_passages.py`; `rewayaat_tafsir` is not fit for this (see that script) |

Every tool is annotated `readOnlyHint: true`, which ChatGPT requires before it will treat one
as a knowledge source.

### Chains and narrators

Every name in an isnād is resolved offline to a man and stored on the narration as
`chain_people` (every step, in printed order, including those that resolved to nobody) and
`chain_links` / `chain_links_en` (the linked spans only). `ChainView` shapes that for a model.

- **Where it appears.** `fetch` always carries the chain, in `metadata.isnad` (ChatGPT's fixed
  shape has one free-form field). Search results and chapters stay lean and carry it only with
  `include_isnad`, which also lowers the page ceiling to 6: a six-step chain with names and links
  is about 2,400 characters, so a default 8-hit page would otherwise gain some 20,000.
- **Each step is one of five statuses**: `identified`, `ambiguous` (several men bear the name,
  nothing chooses), `unidentified` (no Rijal entry), `group` («بعض أصحابنا»), `reference` («وبهذا
  الإسناد», or a chain quoted from another book). Only `identified` carries a `narrator`, and only
  when the resolver stored a person; an outcome the view does not recognise degrades to
  `unidentified`, never to a name.
- **`basis` says how an identified man was reached**: `sole_name`, `context` (several men bear
  the name; one was chosen from the neighbouring names) or `convention` (a bare name taken to mean
  one man in this author's chains). The audits measured these at different accuracies
  (`narrator-system.md`), so the connector does not merge them.
- **Printed order, not travel order.** Step 1 is the compiler's own source and the last step is
  nearest the Imam; the output says so.
- **A chain that splits says so.** `chain_shape` gives each step a `takes_from` (step numbers), so
  the last man of one route is not reported as hearing from the first of the next. A man printed
  twice carries `same_man_as_step`, «أو» carries `one_or_the_other`, and where the text leaves the
  joins open `order` says so and no step has `takes_from`.
- **English is aligned, not resolved.** `chain_links_en` holds spans only for names that were
  linked, so a step the translation drops, or the Arabic left unanswered, comes back in Arabic
  with `words_language: "ar"`. Spans are matched to steps by person, walking forward, never by
  position.
- **No steps is not no chain.** About 5,900 narrations have no `chain_people`, among them 272 in
  al-Kāfī that print a chain this analysis does not cover; the note says so.
- **`hadith_of_narrator` takes an id, not a name**, and matches `chain_people.p.keyword`, so it
  finds the man the resolver decided on, not every man who bears the name. The total is a floor:
  a step left unanswered is linked to nobody. `basis` is reported per hit; it cannot be counted
  across the result because `chain_people` is a flattened array, not a nested one.

### `total_matches` and `chapter_size`

These are the point, not decoration. A model reading ten results with no denominator cannot
tell whether it has seen a subject or a tenth of it. The evaluation asked the open web for
the Kāmil al-Ziyārāt chapter on creation weeping for al-Ḥusayn and got five of its seven
narrations with no way to know two were missing; `get_chapter` returns `chapter_size: 7` and
says `Complete: all 7 narrations in this chapter are shown.`

### The corpus boundary

The evaluation found a model cannot tell "exists in the Shia tradition" from "exists in this
corpus" — it rated an absent narration high-confidence. We do not control the host's system
prompt, so the tool surface is the only channel: the boundary is in the server instructions,
in every tool description, and in the payload of every empty result and unknown-id error.

A miss means *not in these 21 books*. It is never evidence that a narration does not exist.

## Response shaping

A hadith `_source` is built for the website, which renders the matn, the isnād and the
similarity panel from separate pre-split fields. A model needs none of that.

```
five search results, raw _source   42,018 bytes
five search results, shaped         5,396 bytes   (7.8x)
```

Dropped: `llm_similar` (the largest field, and `find_similar`'s job), `englishContent` /
`arabicContent` (the matn again, pre-segmented), `englishChain` / `arabicChain` (the isnād,
split for rendering), and the `semantic_*_source` retrieval inputs.

The saving comes from two places, and it is worth keeping them straight. `llm_similar`, the
`semantic_*_source` fields and the `*_ar` metadata **are** stored, so a narrow `_source`
means they are never transferred out of Elasticsearch. The `*Content` and `*Chain` splits are
**not** stored at all — `HadithDisplaySegmenter` computes them on the way out — so what saves
those is not invoking it, which is what `QueryStringQueryResult.rawResult` skips.

This is not tidiness. **Claude caps a tool result near 150,000 characters** and Claude Code at
25,000 tokens, and full Arabic is far denser in tokens than its character count suggests —
fifty chapter narrations measured 94,594 characters. Page maxima are set against those
ceilings, and `total_matches` / `chapter_size` mean a short page is not a lossy one.

## Links carry UTM tags

Every link to this site in an MCP result is tagged on the way out by `ConnectorLinks`, so a
visit that starts from a connector answer is attributed in GA4 with no GA4 configuration: the
site's tag already runs on every narration page and reads UTM parameters by itself.

```
https://rewayaat.info/hadith/Al-Kafi-Volume-2-Kulayni:245
  ?utm_source=claude&utm_medium=ai-connector&utm_campaign=hadith-connector&utm_content=search_hadith
```

- `utm_source` is the client named in the MCP handshake, reduced to `claude`, `chatgpt` or
  `other` so it stays stable across that client's versions.
- `utm_content` is the tool whose result carried the link, so the reports show which tools'
  links people actually follow.
- Only this site's links are tagged. A tafsīr `source_url` is someone else's page.
- The site's own chatbot calls `McpToolCatalog.invoke` and is not tagged: it is not
  connector traffic.
- A narration page's canonical URL carries no query string, so a tagged link is never indexed
  as a second page.

In GA4 these land under Reports → Acquisition → Traffic acquisition: filter *Session campaign*
to `hadith-connector`, then break down by *Session source* and *Session manual ad content*.
`ai-connector` is not a medium GA4's default channel group recognises, so there the sessions
count as *Unassigned* unless a custom channel group names it.

The counts are a floor, not a total. A client can shorten or strip a query string when it
cites a link, and a visit through a link with its tags removed arrives looking like any other.

## Code

| File | Role |
|---|---|
| `mcp/McpServerConfig.java` | Both transports, server instructions, keepalive (SSE only) |
| `mcp/ConnectorAnalytics.java` | Sends one GA4 event per tool call |
| `mcp/McpToolCatalog.java` | Adapts tools to MCP; also the entry point for the site's own chatbot |
| `mcp/ConnectorLinks.java` | Tags this site's links in MCP results with UTM parameters |
| `mcp/McpTool.java` | What a tool implements |
| `mcp/NarrationRepository.java` | Elasticsearch reads; search delegates to `QueryStringQueryResult` |
| `mcp/NarrationView.java` | The shaping contract |
| `mcp/CorpusScope.java` | The 18-book boundary sentence |
| `mcp/tools/*.java` | One class per tool |

### One query builder, two output shapes

Search does **not** assemble its own query. It goes through the website's
`QueryStringQueryResult`, via a `rawResult(sourceIncludes)` seam that returns the raw
`_source` maps with no highlighting, no facet aggregation and none of the display segmenting.

An earlier version did build its own query, reasoning that the tools need a far tighter field
list. That was the wrong conclusion from a correct premise: the field list is a `_source`
argument, not grounds to reimplement a query. The fork silently lost field scoping
(`chapter:"..."`, `source:"..."`, `volume:"..."` and the rest), the precise-match handling and
the topic-tag slug normalisation — and it introduced a bug those would have prevented, where
an inline `book:"..."` was OR-ed against the search terms and widened the result set instead
of narrowing it. A search scoped to Kāmil al-Ziyārāt returned 3,348 matches, none of them from
that book.

The rule: a tool call and a website search must interpret the same words the same way. One
query builder, two output shapes — never two query builders. Three integration tests guard it,
and all three fail if field scopes stop reaching the query.

The `book` argument on `search_hadith` is expressed as a field scope on the query rather than
as a separate filter, so it travels that same path; it exists because a model handles a named
parameter more reliably than embedded Lucene syntax, not as a second mechanism.

`match_mode` is the same idea applied to strictness. The website has always accepted it; the
connector hardcoded `flexible`, so a model could not ask "does this exact wording occur"
at all — every search silently got the fuzzy-OR expansion. It now takes `flexible` (default)
or `precise`, and the aliases `strict` and `exact` that the REST endpoint accepts, because
the test for what counts as precise moved into `HadithQueryService` where both surfaces read
it. The answer echoes `match_mode` back, so a `total_matches` of zero is legible as strict
matching rather than as an absent narration.

Nearly all of the work is done by `enhanceQuery`, which joins terms with `AND` and stops
wrapping each one as `(term^6 OR term~)`. The flag is passed to `QueryStringQueryResult` as
well, matching what the controller does, but there it only sets the default operator and by
then the `AND`s are already explicit — mutation testing confirms only the `enhanceQuery` half
is observable today. It is passed anyway so that a later change to what strictness means
inside that class reaches the connector and the site together.

### Weighting the matn against the isnād

The evaluation recorded that keyword search drowns in chains of transmission: a query for
Yaḥyā b. Zakariyyā returned narrations transmitted by Muḥammad ibn Yaḥyā, because `arabic` and
`english` both carry the isnād and an isnād is a dense thicket of names. The issue proposed
solving this with vectors. It does not need them.

`semantic_matn_source` is the same narration with the chain removed. It exists as an input to
the embedding pipeline, but it is an ordinary `text` field, so BM25 searches it, and 32,516 of
32,519 narrations have one. `search_hadith` therefore searches a defined, weighted field set
rather than every field:

```
semantic_matn_source^4  english^2  arabic  chapter  chapter_ar
semantic_significant_terms_source  notes  book  topic_tags
```

Weighted, not restricted to the matn. `arabic` stays in the list so a search for a narrator
still finds the narrations he transmitted — demoted, not deleted, because that is sometimes
the question being asked. There is no matn-only field on the English side to pair with it:
`semantic_english_hint_source` averages about 116 characters, well short of a translation.

Measured on the live corpus with the evaluation's own query, of the top 20: chain-only matches
fall from 4 to 0, matn matches rise from 11 to 15. `chapter_ar` and
`semantic_significant_terms_source` are in the set only to hold recall level — without them an
Arabic query loses matches the website would return (`غدير`: 17 down to 13). With them every
query measured is at parity or within 0.1%. `scripts/search/measure_field_weighting.py`
reproduces all of it.

The integration test pins the **field set**, not the ranking. The ranking effect does not
reproduce across a handful of documents, where BM25's length normalisation and IDF behave
nothing like they do across 32,519; a synthetic fixture that produced the "right" order would
only be evidence that it had been tuned until it did.

It runs **in-process** rather than as a separate service. The tools need the data, not the
API: `llm_similar` is a nested field `/v1/narrations` does not expose on its own terms, and
shaping a response after 42 KB has crossed a network hop saves nothing. The website's chatbot
is the third consumer and lives in the same JVM, so it calls `McpToolCatalog.invoke` directly
and never speaks JSON-RPC to itself.

## Dependencies

`io.modelcontextprotocol.sdk:mcp-core` carries the Jakarta servlet transports, so no
Spring-specific artifact is needed; `mcp-json-jackson2` binds it to the Jackson 2 that Boot
3.3 manages, rather than the Jackson 3 the aggregate `mcp` artifact pulls in.

The SDK declares Jackson 2.21 and Reactor 3.7.0; Boot 3.3.2 pins them to 2.17.2 and 3.6.8.
Verified against a running server that the handshake, `tools/list` and `tools/call` are
unaffected — but it is the thing to check first if a version moves.

## Protocol version

The SDK negotiates up to `2025-11-25`. The current spec is `2026-07-28`, which replaces the
initialize handshake with a per-request version declaration and adds a mandatory
`server/discover`; it defines explicit backward compatibility with the handshake-based
revisions, and Claude's documented support tops out at `2025-11-25`. Revisit when the SDK
catches up.

## Deployment

`k8s/ingress-mcp.yaml` is a separate Ingress because nginx annotations apply per object, and
`/mcp` needs three things the website does not:

- **`limit-rpm: 300`** rather than 50. Every user of a hosted connector arrives from that
  client's shared egress addresses, so one bucket is shared by all of them, and a single
  answer costs several calls.
- **`proxy-buffering: off`.** Streamable HTTP answers as a one-event SSE stream; with
  buffering on, nginx holds the response until the upstream closes.
- **`proxy-read-timeout: 300`** to match Claude's own timeout, so a held-open client stream
  is not dropped every minute. The legacy SSE transport also sends a keepalive every 30s.
  Streamable HTTP does not: SDK 2.0.1 never expires its sessions, and pinging every one ever
  created filled the logs with failures (see `KEEP_ALIVE` in `McpServerConfig`).

## Testing

`McpProtocolIntegrationTest` speaks the real transport — session id, `tools/list`,
`tools/call`, both the JSON and SSE framings — and pins the parts of the contract that are
not ours to choose. It seeds its own index with an explicit mapping: under a dynamic one
`book` becomes a text field and every term filter would match nothing while still passing. The
chain tests seed nine narrations copied out of the live index (`src/test/resources/mcp/`) so the
shapes asserted on are the real ones; `ChainViewTest` runs the same fixtures without Spring.

On a machine whose Docker engine is newer than the one Testcontainers' client speaks, add
`-DargLine=-Dapi.version=1.44` alongside `-Dtestcontainers.enabled=true`; the default is
`localhost:9200`, which these tests write test indices to.

Probing a running server by hand:

```bash
curl -X POST http://localhost:8002/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{
       "protocolVersion":"2025-06-18","capabilities":{},
       "clientInfo":{"name":"probe","version":"1.0"}}}'
```

`tools/list` and `tools/call` need the returned `Mcp-Session-Id` header, and answer as SSE.

## The `number` field

Issue #66 recorded that `number` is off by one from the displayed hadith number, and warned
that a citation-emitting tool must handle it. Sampling 200 documents does not show this. The
prefix inside the narration text is chapter-local; `number` is book- or volume-global, so the
two disagree by design rather than by an off-by-one. The application is self-consistent with
`number`: `HadithCardFactory` renders `Hadith #{number}`, and the id suffix in a URL is
`number`. The tools therefore cite `number` unadjusted, which is what the website already
does. If a case is found where a citation built this way is wrong, this is the note to
revisit.

## Registering the connector

Each client has its own path in, and each was checked against a running server rather than
against memory.

### Claude

Customize → Connectors → **+** → Add custom connector, with the URL
`https://rewayaat.info/mcp`. Claude's help centre moved this out of Settings in
2026; on Team and Enterprise an owner adds it once under Organization settings → Connectors.

- **Auth is optional.** OAuth client id and secret live under Advanced settings and can be
  left empty, which is what a public read-only server wants.
- **Plans:** Free, Pro, Max, Team and Enterprise. Free is limited to one custom connector.
- **Reachability:** the server must answer from Anthropic's IP ranges over the public
  internet. A private network, a VPN or a firewall will not connect. Our ingress is public,
  so this is satisfied once it is applied.
- **No verification or directory submission.** Custom connectors are simply marked unverified
  by Anthropic, which is a label and not a gate.

### ChatGPT

Settings → Apps → Advanced settings → Developer mode, then Create app and paste the same URL.

- **`search` and `fetch` are mandatory and fixed.** Without developer mode ChatGPT rejects any
  server lacking both; with it, deep research still calls only those two. Each takes one string
  argument, and the result must come back as `structuredContent` *and* as the same JSON encoded
  into a text block. `search` results need `id`, `title`, `url`; `fetch` needs `id`, `title`,
  `text`, `url`, `metadata`. Citations appear only when `url` is a non-empty string.
- **Plans:** developer mode is beta on Plus, Pro, Business, Enterprise and Edu, on the web.
  Read-only connectors like this one work on all of them; only write-capable connectors are
  restricted to Business, Enterprise and Edu.
- **HTTPS and public reachability.** ChatGPT cannot reach localhost.
- **Training data:** on Free, Plus, Go and Pro, connector data may be used for training unless
  the user turns off "Improve the model for everyone". Everything here is already public, so
  this is a note rather than a risk.

### The site's own chatbot

No registration and no JSON-RPC: it calls `McpToolCatalog.invoke(name, arguments)` in-process.
This is why the tool catalogue is a bean rather than something welded to the transport.

### Setup guides on the updates page

`/updates.html#connector` carries written steps for each client followed by a looping
walkthrough. The videos are plain MP4s on the `rewayaat-media` Space, served through its CDN
endpoint (`rewayaat-media.nyc3.cdn.digitaloceanspaces.com`, 7-day edge TTL), not from the pods
and not through a player. Names carry a version (`claude-v2.mp4`): replacing a video means
uploading `-v2` and changing the URL in `recent_updates.json`, never overwriting, because the
edge would keep serving the old bytes for a week.

They are rendered, not recorded: `scripts/connector-guides/` holds the animation page and the
renderer, so a UI change in either client is a text edit and a re-render rather than a new
screen capture. The mock-ups follow each client's wording but are not pixel copies.

## Distribution: custom connector or directory listing

A custom connector is what works today, and it is a poor front door for this audience. In
ChatGPT it needs developer mode — paid plans, web only, behind an "unverified" warning — and in
Claude it means pasting a URL. Both clients have a directory that removes all of that, and a
listing is the long-term path; the setup guides stay as the fallback and cover the time a
review takes.

- **Claude Connectors Directory.** Submitted from the organisation admin portal, so it needs a
  **Team or Enterprise** organisation — that plan is the price of a listing, not a way to reach
  users. Requires tool titles and read-only annotations (both already present), a privacy
  policy URL (`/privacy` exists), documentation, and test instructions; a no-auth server is an
  accepted authentication mode.
- **ChatGPT app directory.** Submitted from a verified OpenAI Platform account (individual or
  organisation), not a ChatGPT workspace. Requires domain verification — served at
  `/.well-known/openai-apps-challenge` since dc8eec9 — a privacy policy, listing assets and
  test cases. There is no `/terms` page yet; add one before submitting if the form asks.

Paying for ChatGPT Business or Claude Team to *distribute* the connector does not work:
workspace connectors reach that workspace's members only.

## Analytics

Two things are measured, both in the site's GA4 property (`G-3HSRTQD7GM`):

- **Click-throughs** from an answer to a narration page, through the UTM tags above.
- **Use itself**, through `mcp/ConnectorAnalytics.java`: every MCP `tools/call` sends one
  `mcp_tool_call` event through the **Measurement Protocol**, a server-side `POST` to
  `https://www.google-analytics.com/mp/collect`.

| Parameter | Value |
|---|---|
| `client` | `claude`, `chatgpt` or `other`, from `ConnectorLinks.source` |
| `tool` | the tool's name |
| `outcome` | `ok`, `bad_arguments` (an `IllegalArgumentException` the model can retry) or `error` |
| `latency_ms` | time spent in the tool |

- **`client_id` is `exchange.sessionId()`.** The server is unauthenticated and every user of a
  hosted client arrives from that vendor's egress addresses, so there is no person to
  identify. A GA4 "user" in these reports is one MCP session, roughly one conversation, and
  no `user_id` is ever sent.
- **No query text.** A free-text query can contain anything a person types, and GA4's terms
  forbid personal data. If query analysis is wanted later, it belongs in our own logs with a
  retention limit, not in GA4.
- **Off the request path.** The event goes out with `HttpClient.sendAsync` and a five-second
  timeout; a failure is logged at debug and dropped, never retried. The site's chatbot calls
  `invoke` and never passes through it.
- **Disabled unless `REWAYAAT_GA4_API_SECRET` is set**, so local runs and the tests never talk to
  Google. The secret is created in GA4 under Admin → Data streams → (web stream) →
  Measurement Protocol API secrets, stored as the GitHub secret `REWAYAAT_GA4_API_SECRET`, synced by CI
  into the `rewayaat-v2-ga4` Kubernetes secret, and read only by the MCP pod.

To report on it, register `client`, `tool` and `outcome` as event-scoped custom dimensions
(Admin → Custom definitions) and `latency_ms` as a custom metric; GA4 only shows parameters
that are registered, and only from the day they are. Then Reports → Engagement → Events →
`mcp_tool_call`, or an Exploration broken down by `client` and `tool`, gives calls per day,
and its *Total users* is sessions.

Not built from the original design: an `empty` outcome (tools shape their results
differently, so "found nothing" needs a per-tool rule), `result_count`, `book`, `match_mode`,
and a separate `mcp_session_start` event, which would need per-session state the tool
handler does not have.

## Where this deviates from the spec, deliberately

One deviation, recorded rather than hidden.

`ServerTransportSecurityValidator.NOOP` means the `Origin` header is not validated, and the
Streamable HTTP spec words that as a MUST. The requirement exists to stop a web page in a
victim's browser from driving a server it should not be able to reach — a server on loopback or
inside a private network, whose protection is its network position. This server has no such
position to borrow: it is public, unauthenticated and read-only, so a page that could reach it
through a browser could equally reach it directly.

Enforcing it would also cost something real. Native clients send no `Origin` at all, so a
policy strict enough to matter has to allowlist whatever origins Claude and ChatGPT happen to
send, which we do not control and which can change without notice — a live outage traded for no
confidentiality. Note also that no CORS headers are returned on `/mcp`, verified against a
running server, so a browser cannot read a cross-origin response regardless.

The other MUST in that section — a 400 for an unsupported `MCP-Protocol-Version` — *is*
enforced, by `McpProtocolVersionFilter`, because the SDK's transport answers 200 and there is
no cost to being correct. Measured before the fix: `MCP-Protocol-Version: 1999-01-01` returned
200.

## Not built yet

- **The gap between a printed chain and an analysed one.** Both `lookup_narrator` and
  `hadith_of_narrator` ship now, against the `rewayaat_narrators` index of 15,518 people —
  the "out of scope for v1" note that stood here is obsolete, and the over-clustered June
  merge in `tmp/narrators_merged.json` was abandoned rather than fixed; it must not be
  indexed. What is still missing is coverage, not capability. About 5,900 narrations carry
  no analysed chain at all, and 272 of those are in al-Kāfī and *do* print one, so
  `fetch` returns their text with no `metadata.isnad`. A caller cannot tell that case from a
  narration that genuinely has no isnād. Until the resolver closes it, treat an absent
  `isnad` as "not analysed", never as "no chain".
- **A step's words are not always a name.** `Al-Kafi-Volume-1-Kulayni:1319` is a birth-and-death
  notice whose analysed steps include «وُلِدَ» and month names. They surface honestly, as
  `status: unidentified` carrying no narrator, which is the right failure — but they are noise
  in the output, and the fix belongs in the chain pipeline, not here.
- **Semantic `search_hadith`.** Matching is BM25, and this is much less of a gap than it
  first appears. Vector search exists to bridge the distance between how a person phrases a
  question and how the text is actually written — but on this surface there is already a
  language model standing in that gap. It reformulates, tries the Arabic, tries a synonym,
  and retries on an empty result, which is a strictly better version of what an embedding
  does in one shot, and it can iterate. The embedding model earns its keep in the *similar
  hadith* feature precisely because no model is in that loop: the comparison is
  document-to-document and automatic.

  Adding it would mean embedding the query at request time, which the stored vectors cannot
  do — they only support kNN between existing documents. That needs either the
  `rewayaat-multilingual-e5-large` inference endpoint (an ML node, plus a non-basic licence:
  `scripts/embeddings/setup_semantic_similarity.sh` has an explicit
  `license.expired.feature: inference` branch that starts a trial) or a sidecar that returns
  a vector to pass as `query_vector`. Two traps if it is ever done: the deployed model must
  be the LoRA-merged checkpoint with **mean** pooling, or query vectors land in a different
  space than the stored ones and results are confidently wrong; and the stored vectors
  predate a change to the embedding text format, so they may need regenerating first.

  What actually helps in the meantime is telling the model how to retry, which the tool
  description now does: an English gloss can miss what the Arabic finds exactly, a common
  name pulls in isnād chains, and an empty result is a prompt to rephrase rather than a
  finding.
