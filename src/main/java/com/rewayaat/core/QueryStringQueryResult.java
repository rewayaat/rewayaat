package com.rewayaat.core;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.rewayaat.config.ESClientProvider;
import com.rewayaat.core.data.HadithObject;
import com.rewayaat.tools.TopicTaxonomySupport;

import co.elastic.clients.elasticsearch._types.SearchType;
import co.elastic.clients.elasticsearch._types.SortOptions;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch.core.SearchRequest;
import co.elastic.clients.elasticsearch.core.search.SourceConfig;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Highlight;
import co.elastic.clients.elasticsearch.core.search.HighlightField;
import co.elastic.clients.elasticsearch.core.search.Hit;
import co.elastic.clients.elasticsearch._types.query_dsl.Operator;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.util.NamedValue;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.net.UnknownHostException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.LinkedList;
import java.util.List;
import java.util.Map;
import java.util.Map.Entry;
import java.util.Objects;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

/**
 * Represents a processed query for narrations.
 */
public class QueryStringQueryResult implements RewayaatQueryResult {

    private static final Logger LOGGER = LoggerFactory.getLogger(QueryStringQueryResult.class);
    private static final Pattern BOOST_PATTERN = Pattern.compile("\\^(\\d+(?:\\.\\d+)?)");
    private static final Pattern FUZZY_SUFFIX_PATTERN = Pattern.compile("(?<!\")~\\d*");
    /** The stretch on a quoted phrase, which highlighting needs as much as matching does. */
    private static final Pattern PHRASE_SLOP_PATTERN = Pattern.compile("(?<=\")~\\d+");
    private static final Pattern NOT_EVERY_WORD_PATTERN = Pattern.compile("\\b(?:OR|NOT)\\b");
    private static final Pattern BOOLEAN_OPERATOR_PATTERN = Pattern.compile("(?i)\\b(?:AND|OR|NOT)\\b");
    /**
     * The group HadithQueryService writes for a quoted phrase, ("as typed" OR "..."^n), or for one
     * Arabic word, (صبر OR الصبر^n).
     */
    private static final Pattern PHRASE_READINGS_PATTERN =
            Pattern.compile("\\((\"[^\"]+\"|[\\u0621-\\u0671]+)(?:~\\d+)?"
                    + "(?: OR (?:\"[^\"]+\"|[\\u0621-\\u0671]+)(?:~\\d+)?\\^[\\d.]+)+\\)");
    private static final Pattern HIGHLIGHT_TOKEN_PATTERN = Pattern.compile("\"[^\"]+\"(?:~\\d+)?|\\S+");
    private static final List<TopicTaxonomySupport.TopicTaxonomyEntry> TAXONOMY = loadTaxonomy();
    private static final Map<String, List<TopicTaxonomySupport.TopicTaxonomyEntry>> TAXONOMY_CHILDREN =
            TopicTaxonomySupport.childrenByParent(TAXONOMY);
    // Do not change without considering impact on front-end
    private int pageSize;
    private String query;
    private int page;
    private List<SortOptions> sortBuilders = new ArrayList<>();
    private boolean strictMatchMode;
    private int maxResultWindow;
    private List<String> topicTags = Collections.emptyList();
    private List<String> topicTagsAny = Collections.emptyList();
    private List<String> queryFields = null;
    /** Narrator ids (chain_links.p) that must all be in the chain; already validated. */
    private List<String> narratorIds = Collections.emptyList();
    /** Book names (the {@code book} keyword values) of which any one may hold the narration. */
    private List<String> bookNames = Collections.emptyList();
    /** Verse keys ({@code verse_keys}, «2:255») that must all be linked to the narration. */
    private List<String> verseKeys = Collections.emptyList();
    /** The verses counted in a result list: the thirty most linked, as with narrators. */
    private static final int VERSE_FACETS = 30;
    /** False skips the book and narrator counts: the facet kill switch. */
    private boolean facetCounts = true;
    private final ObjectMapper mapper = new ObjectMapper();

    /**
     * Keeps only narrations whose isnād holds every one of these narrators. The ids arrive
     * validated and normalised by {@link com.rewayaat.service.SearchFacets}; this class
     * trusts them. A fluent setter, not a constructor parameter, so the callers that never
     * filter by narrator (the MCP repository) compile and behave as before.
     */
    public QueryStringQueryResult withNarrators(List<String> ids) {
        this.narratorIds = ids == null ? Collections.emptyList() : List.copyOf(ids);
        return this;
    }

    /**
     * Keeps only narrations from any one of these books, given by the {@code book} keyword
     * value (the name, not the slug). Applied as a post_filter so that the book counts
     * still show what the other books would add.
     */
    public QueryStringQueryResult withBooks(List<String> names) {
        this.bookNames = names == null ? Collections.emptyList() : List.copyOf(names);
        return this;
    }

    /**
     * Keeps only narrations linked to every one of these verses, as {@code verse_keys} on the
     * narration holds them (scripts/quranic-insights/verse_fields.py). Validated upstream.
     */
    public QueryStringQueryResult withVerses(List<String> keys) {
        this.verseKeys = keys == null ? Collections.emptyList() : List.copyOf(keys);
        return this;
    }

    /** Turns the book and narrator counts off; the facet-filter kill switch. */
    public QueryStringQueryResult withFacetCounts(boolean on) {
        this.facetCounts = on;
        return this;
    }

    /** «/ar» where the reader is reading Arabic, so a link does not drop him into English. */
    private String linkPrefix = "";

    public QueryStringQueryResult withLinkPrefix(String prefix) {
        this.linkPrefix = prefix == null ? "" : prefix;
        return this;
    }

    /** The reader's words as one phrase, from HadithQueryService.phraseOf; null for none. */
    private String phrase;

    /**
     * Ranks narrations holding the reader's words in order above those holding them apart.
     * A boost, not a filter: the set of narrations found is the same with or without it.
     */
    public QueryStringQueryResult withPhrase(String phrase) {
        this.phrase = phrase == null || phrase.isBlank() ? null : phrase;
        return this;
    }

    /** The boost a phrase match adds; see {@link #applyPhraseBoost}. */
    static final float PHRASE_BOOST = 12.0f;

    /** One word may stand between, for a kunya a reader left out: «علي بن حمزة» still meets
     * «علي بن أبي حمزة». More would let two names in one chain pass for one man. */
    private static final int NAME_PHRASE_SLOP = 1;

    /**
     * The phrase as a should clause over the matn and its translation.
     *
     * <p>Shared with the page lookup in HadithController, which has to rank exactly as the
     * search does or it sends a reader to the wrong page.
     */
    public static void applyPhraseBoost(
            co.elastic.clients.elasticsearch._types.query_dsl.BoolQuery.Builder boolBuilder,
            String phrase) {
        if (phrase == null || phrase.isBlank()) {
            return;
        }
        boolBuilder.should(s -> s.multiMatch(m -> m
                .query(phrase)
                .type(co.elastic.clients.elasticsearch._types.query_dsl.TextQueryType.Phrase)
                .slop(NAME_PHRASE_SLOP)
                .fields("arabic", "english")
                .boost(PHRASE_BOOST)));
    }

    private static String text(Object value) {
        return value == null ? "" : String.valueOf(value);
    }

    public QueryStringQueryResult(String query, int page, int perPage,
            List<SortOptions> sortBuilders, boolean strictMatchMode, int maxResultWindow) {
        this(query, page, perPage, sortBuilders, strictMatchMode, maxResultWindow, Collections.emptyList(),
                Collections.emptyList());
    }

    public QueryStringQueryResult(String query, int page, int perPage,
            List<SortOptions> sortBuilders, boolean strictMatchMode, int maxResultWindow,
            List<String> topicTags, List<String> topicTagsAny) {
        this.query = query;
        this.page = page;
        this.pageSize = perPage;
        this.sortBuilders = sortBuilders;
        this.strictMatchMode = strictMatchMode;
        this.maxResultWindow = maxResultWindow;
        this.topicTags = sanitizeTags(topicTags);
        this.topicTagsAny = sanitizeTags(topicTagsAny);
    }

    /**
     * Restricts and weights the fields the query string searches.
     *
     * <p>Null, the default, uses {@link #SEARCHABLE_FIELDS}, which is what the website
     * does and what its relevance has always been tuned against. It is a seam for
     * callers whose failure mode is different - see
     * {@link com.rewayaat.mcp.NarrationRepository}, where an unweighted search over every
     * field lets isnād chains outrank the matn.
     *
     * @param fields query_string field specs, boosts included, e.g. {@code "english^2"}.
     */
    public QueryStringQueryResult queryFields(List<String> fields) {
        this.queryFields = fields == null || fields.isEmpty() ? null : List.copyOf(fields);
        return this;
    }

    @Override
    public HadithObjectCollection result() throws Exception {
        List<HadithObject> hadithes = new ArrayList<HadithObject>();
        Highlight highlightBuilder = getHighlightBuilder(this.query);
        SearchRequest searchRequest = buildSearchRequest(query, highlightBuilder);
        boolean hasTopicTags = !topicTags.isEmpty() || !topicTagsAny.isEmpty();
        boolean hasPins = hasTopicTags || !narratorIds.isEmpty() || !bookNames.isEmpty()
                || !verseKeys.isEmpty();
        // Only the first page counts; an append page already has its base on screen.
        boolean needsBase = hasPins && page == 0;

        try (ESClientProvider provider = new ESClientProvider()) {
            // If any filter is applied, first get the base count without them
            long baseHits = 0;
            if (needsBase) {
                SearchRequest baseRequest = buildBaseSearchRequest(query, highlightBuilder);
                SearchResponse<Map> baseResp = provider.client().search(baseRequest, Map.class);
                baseHits = baseResp.hits().total() == null ? 0 : baseResp.hits().total().value();
                if (maxResultWindow > 0) {
                    baseHits = Math.min(baseHits, maxResultWindow);
                }
            }

            SearchResponse<Map> resp = provider.client().search(searchRequest, Map.class);
            List<Hit<Map>> results = resp.hits().hits();
            LOGGER.debug("Query returned {} results", results.size());
            for (Hit<Map> hit : results) {
                processHit(hadithes, hit);
            }
            long totalHits = resp.hits().total() == null ? hadithes.size() : resp.hits().total().value();
            if (maxResultWindow > 0) {
                totalHits = Math.min(totalHits, maxResultWindow);
            }
            // With no filters, or on an append page that skipped the base count, the base
            // is the total itself.
            if (!needsBase) {
                baseHits = totalHits;
            }

            HadithObjectCollection collection = new HadithObjectCollection(
                    new LinkedList<>(new LinkedHashSet<>(hadithes)), totalHits, baseHits);
            collection.setTopicTagFacets(extractTerms(resp, "topic_tag_counts"));
            collection.setBookCounts(extractTerms(resp, "book_counts"));
            collection.setNarratorCounts(narratorCountsOf(extractTerms(resp, "narrator_counts")));
            collection.setVerseCounts(extractTerms(resp, "verse_counts"));
            return collection;
        }
    }

    private void processHit(List<HadithObject> hadithes, Hit<Map> hit) {
        Map<String, Object> source = hit.source();
        if (source == null) {
            return;
        }
        Map<String, Object> result = new HashMap<>(source);
        result.put("_id", hit.id());
        Map<String, List<String>> highlights = hit.highlight();
        if (highlights != null) {
            for (Entry<String, List<String>> entry : highlights.entrySet()) {
                if (!entry.getValue().isEmpty()) {
                    // Metadata is highlighted through its analysed .text sub-field, but the
                    // client knows the field by its base name and overlays the marked-up
                    // value onto it. Without this the highlight arrives under a key nothing
                    // reads and the metadata renders unmarked.
                    String field = entry.getKey();
                    if (field.endsWith(METADATA_TEXT_SUFFIX)) {
                        field = field.substring(0, field.length() - METADATA_TEXT_SUFFIX.length());
                    }
                    result.put(field, entry.getValue().get(0));
                }
            }
        }
        HadithDisplaySegmenter.enrich(result);
        // The isnād carries its links here too. They were rendered on a hadith's own page
        // and on a narrator's narrations, and not in search results — which is the page a
        // reader actually arrives on, so the whole feature was invisible to most of them.
        // A chain the search has highlighted keeps its highlight and loses its links: the
        // spans are offsets into the stored text, and ChainLinks drops any whose covered
        // text no longer matches rather than slicing a name in half.
        result.put("arabicChain", ChainLinks.render(text(result.get("arabicChain")),
                source.get("arabic"), result.get("chain_links"), linkPrefix));
        result.put("englishChain", ChainLinks.render(text(result.get("englishChain")),
                source.get("english"), result.get("chain_links_en"), linkPrefix));
        // And the names the English links place outside the chain block: a translation with
        // no chain the segmenter reads, and the Imam named in the report.
        ChainLinks.linkEnglishBody(result, source.get("english"), linkPrefix);
        // Who al-Kulaynī's «عدة من أصحابنا» are, worked out here for the same reason as below.
        result.computeIfPresent("chain_people", (key, steps) -> KulayniGroups.name(steps,
                text(source.get("book")), text(source.get("arabic")), linkPrefix));
        for (String chain : List.of("arabicChain", "englishChain")) {
            result.computeIfPresent(chain, (key, html) -> KulayniGroups.mark(text(html), result.get("chain_people")));
        }
        // Where the isnād names no Imam and the narration does, say where the chain ends.
        // Computed here rather than in the browser so that the roster of the fourteen
        // stays in one place: the search card draws its chain from chain_people in JS,
        // and a second copy of «which kunya is which Imam» is how the two come to differ.
        Object endsInBody = ImamInBody.endsInBody(result.get("chain_people"),
                text(result.get("arabicContent")), linkPrefix);
        if (endsInBody != null) {
            result.put("chainEndsInBody", endsInBody);
        }
        // Last, because the line above reads the Arabic body as plain text.
        ChainLinks.linkArabicBody(result, source.get("arabic"), linkPrefix);
        hadithes.add(mapper.convertValue(result, HadithObject.class));
    }

    private SearchRequest buildSearchRequest(
            String fuzziedQuery, Highlight highlightBuilder) throws UnknownHostException {
        return buildSearchRequest(fuzziedQuery, highlightBuilder, HadithSourceFilter.searchSource());
    }

    /**
     * Builds the search this class runs.
     *
     * <p>{@code sourceConfig} and a null {@code highlightBuilder} are the seams a caller that
     * wants the query but not the display shaping uses - see {@link #rawResult(List)}. Every
     * caller shares the field scoping, the topic-tag filters, the strictness handling and the
     * sorting below, because a second implementation of those is a second set of search
     * semantics for the same corpus.
     */
    private SearchRequest buildSearchRequest(
            String fuzziedQuery, Highlight highlightBuilder, SourceConfig sourceConfig)
            throws UnknownHostException {
        int from = Math.max(0, page * this.pageSize);
        int size = Math.max(0, this.pageSize);
        if (maxResultWindow > 0) {
            if (from >= maxResultWindow) {
                size = 0;
            } else {
                size = Math.min(size, maxResultWindow - from);
            }
        }
        // Use match_all for empty queries to avoid search_phase_execution_exception
        String finalQuery = (fuzziedQuery == null || fuzziedQuery.trim().isEmpty()) ? "*" : fuzziedQuery.trim();

        LOGGER.debug("buildSearchRequest: strictMatchMode={}, finalQuery={}", strictMatchMode, finalQuery);

        List<FieldScope> fieldScopes = parseFieldScopes(finalQuery);
        String residualQuery = removeFieldScopes(finalQuery);

        LOGGER.debug("buildSearchRequest: fieldScopes.size={}, residualQuery='{}'", fieldScopes.size(), residualQuery);

        SearchRequest.Builder builder = new SearchRequest.Builder()
                .index(ESClientProvider.INDEX)
                .searchType(SearchType.DfsQueryThenFetch)
                .query(q -> q.bool(b -> {
                    if (!residualQuery.isBlank()) {
                        // The metadata fields carry an analysed .text sub-field, which the
                        // default "*" field expansion reaches, so one query_string covers
                        // matn and metadata alike. See METADATA_TEXT_FIELDS.
                        b.must(s -> s.queryString(qs -> {
                            qs.query(residualQuery);
                            qs.fields(queryFields != null ? queryFields : SEARCHABLE_FIELDS);
                            qs.fuzzyPrefixLength(FUZZY_PREFIX_LENGTH);
                            qs.phraseSlop(PHRASE_SLOP);
                            if (strictMatchMode) {
                                qs.defaultOperator(Operator.And);
                            }
                            return qs;
                        }));
                        applyMetadataRankingBoost(b, residualQuery);
                        applyPhraseBoost(b, phrase);
                    } else if (fieldScopes.isEmpty()) {
                        b.must(s -> s.queryString(qs -> qs.query("*")));
                    }
                    if (!fieldScopes.isEmpty()) {
                        LOGGER.debug("Applying {} field scopes", fieldScopes.size());
                        applyFieldScopes(b, fieldScopes);
                    }
                    if (!pinsAPlace(fieldScopes)) {
                        b.mustNot(CorpusKinds.notANarration());
                    }
                    for (String topicTag : topicTags) {
                        List<String> expanded = expandSelectedTag(topicTag);
                        if (expanded.size() == 1) {
                            b.filter(f -> f.term(t -> t.field("topic_tags").value(expanded.get(0))));
                        } else if (!expanded.isEmpty()) {
                            b.filter(f -> f.terms(t -> t.field("topic_tags")
                                    .terms(tv -> tv.value(expanded.stream()
                                            .map(FieldValue::of)
                                            .collect(Collectors.toList())))));
                        }
                    }
                    if (!topicTagsAny.isEmpty()) {
                        List<String> expandedAny = topicTagsAny.stream()
                                .flatMap(tag -> expandSelectedTag(tag).stream())
                                .distinct()
                                .collect(Collectors.toList());
                        b.filter(f -> f.terms(t -> t.field("topic_tags")
                                .terms(tv -> tv.value(expandedAny.stream()
                                        .map(FieldValue::of)
                                        .collect(Collectors.toList())))));
                    }
                    for (String narratorId : narratorIds) {
                        // The clause NarratorService counts a man's narrations with, so the
                        // number here is the number on his page.
                        b.filter(f -> f.term(t -> t.field("chain_links.p.keyword").value(narratorId)));
                    }
                    for (String verseKey : verseKeys) {
                        b.filter(f -> f.term(t -> t.field("verse_keys").value(verseKey)));
                    }
                    return b;
                }))
                .source(sourceConfig)
                .from(from)
                .size(size);
        if (!narratorIds.isEmpty() || !bookNames.isEmpty() || !verseKeys.isEmpty()
                || !topicTags.isEmpty() || !topicTagsAny.isEmpty()) {
            // Elasticsearch stops counting at 10,000 unless asked. Al-Kāfī alone is 14,242,
            // and the heading, the window cap and the denominator all need the true figure.
            builder.trackTotalHits(t -> t.enabled(true));
        }

        // A post_filter, so the book counts below ignore it and a reader who pinned one
        // book still sees what the others would add. It limits hits and hits.total too.
        Query bookFilter = bookFilter();
        if (bookFilter != null) {
            builder.postFilter(bookFilter);
        }

        if (highlightBuilder != null) {
            // Highlighting and the facet aggregations exist for the website's result list.
            // A tool result has nowhere to render either, and both cost time and bytes.
            builder.highlight(highlightBuilder);
            // First page only: an append page has the facets on screen already, and the
            // narrator terms aggregation is the dearest thing here.
            if (page == 0) {
                addFacetAggregations(builder, bookFilter);
            }
        }

        for (SortOptions sort : this.sortBuilders) {
            builder.sort(sort);
        }
        return builder.build();
    }

    private Query bookFilter() {
        if (bookNames.isEmpty()) {
            return null;
        }
        return Query.of(q -> q.terms(t -> t.field("book")
                .terms(tv -> tv.value(bookNames.stream().map(FieldValue::of).toList()))));
    }

    /**
     * The topic, book and narrator counts.
     *
     * <p>{@code book_counts} sits at the top level so the book post_filter cannot touch it.
     * The other two are nested under {@code in_books} when books are pinned, so they count
     * what the reader is looking at.
     */
    private void addFacetAggregations(SearchRequest.Builder builder, Query bookFilter) {
        if (facetCounts) {
            builder.aggregations("book_counts", a -> a.terms(t -> t.field("book").size(50)));
        }
        if (bookFilter == null) {
            builder.aggregations("topic_tag_counts", a -> a.terms(t -> t.field("topic_tags").size(200)));
            if (facetCounts) {
                builder.aggregations("narrator_counts", a -> a.terms(narratorTerms()));
                builder.aggregations("verse_counts", a -> a.terms(t -> t.field("verse_keys").size(VERSE_FACETS)));
            }
            return;
        }
        builder.aggregations(IN_BOOKS, a -> {
            var nested = a.filter(bookFilter).aggregations(
                    "topic_tag_counts", sub -> sub.terms(t -> t.field("topic_tags").size(200)));
            if (facetCounts) {
                nested = nested.aggregations("narrator_counts", sub -> sub.terms(narratorTerms()))
                        .aggregations("verse_counts", sub -> sub.terms(t -> t.field("verse_keys").size(VERSE_FACETS)));
            }
            return nested;
        });
    }

    /**
     * The most frequent people in the chains, with room for the Imams, who are dropped in
     * {@link #narratorCountsOf} to leave the 30 most frequent narrators.
     *
     * <p>No {@code include} pattern. An {@code include: "n[0-9]{6}"} did the same filtering
     * in Elasticsearch and cost 22ms of a 28ms aggregation on "prayer" (3,664 hits), because
     * the pattern is run against every term of the field; without it the aggregation took
     * 5.5ms. The Imams are a fixed handful (13 ids, «i00»-«i12», in the index), so asking for
     * that many more rows and dropping them here gives the same 30.
     */
    private static co.elastic.clients.elasticsearch._types.aggregations.TermsAggregation narratorTerms() {
        return co.elastic.clients.elasticsearch._types.aggregations.TermsAggregation.of(t -> t
                .field("chain_links.p.keyword")
                .size(NARRATOR_FACET_SIZE + IMAM_ROOM));
    }

    /** The narrators among the counted people, Imams and anything else not «n» + six digits left out. */
    static Map<String, Long> narratorCountsOf(Map<String, Long> counted) {
        Map<String, Long> narrators = new java.util.LinkedHashMap<>();
        if (counted == null) {
            return narrators;
        }
        for (Map.Entry<String, Long> entry : counted.entrySet()) {
            if (narrators.size() >= NARRATOR_FACET_SIZE) {
                break;
            }
            if (entry.getKey() != null && NARRATOR_ID.matcher(entry.getKey()).matches()) {
                narrators.put(entry.getKey(), entry.getValue());
            }
        }
        return narrators;
    }

    private static final java.util.regex.Pattern NARRATOR_ID = java.util.regex.Pattern.compile("n[0-9]{6}");
    /** More than the Imam ids the chains carry, so dropping them still leaves 30 narrators. */
    static final int IMAM_ROOM = 14;

    static final String IN_BOOKS = "in_books";
    static final int NARRATOR_FACET_SIZE = 30;

    /** One hit, before any display shaping: the id and the trimmed {@code _source}. */
    public record RawHit(String id, Map<String, Object> source) {
    }

    /** {@link #rawResult} output: the page, and the true total behind it. */
    public record RawResult(List<RawHit> hits, long total) {
    }

    /**
     * Runs this query and returns the raw {@code _source} maps, limited to
     * {@code sourceIncludes}, with no highlighting, no facet aggregation and none of the
     * segmenting {@link #result()} applies.
     *
     * <p>For callers that shape their own output - the MCP tools, which send a language model
     * the matn and the citation and nothing else. They reuse this rather than assembling
     * their own query so that a tool call and a website search interpret the same words the
     * same way: a fork loses the field scoping and the strictness handling above, and the
     * connector then quietly disagrees with the site it claims to index.
     */
    public RawResult rawResult(List<String> sourceIncludes) throws Exception {
        SourceConfig sourceConfig = SourceConfig.of(sc -> sc.filter(f -> f.includes(sourceIncludes)));
        SearchRequest request = buildSearchRequest(this.query, null, sourceConfig);

        try (ESClientProvider provider = new ESClientProvider()) {
            SearchResponse<Map> response = provider.client().search(request, Map.class);
            List<RawHit> hits = new ArrayList<>();
            for (Hit<Map> hit : response.hits().hits()) {
                if (hit.source() == null) {
                    continue;
                }
                @SuppressWarnings("unchecked")
                Map<String, Object> source = new LinkedHashMap<>((Map<String, Object>) hit.source());
                hits.add(new RawHit(hit.id(), source));
            }
            long total = response.hits().total() == null ? hits.size() : response.hits().total().value();
            if (maxResultWindow > 0) {
                total = Math.min(total, maxResultWindow);
            }
            return new RawResult(hits, total);
        }
    }

    /**
     * Builds a search request without topic tag filters to get the base count.
     * Used to calculate the denominator for "showing X/Y results" display.
     */
    private SearchRequest buildBaseSearchRequest(
            String fuzziedQuery, Highlight highlightBuilder) throws UnknownHostException {
        String finalQuery = (fuzziedQuery == null || fuzziedQuery.trim().isEmpty()) ? "*" : fuzziedQuery.trim();

        List<FieldScope> fieldScopes = parseFieldScopes(finalQuery);
        String residualQuery = removeFieldScopes(finalQuery);

        SearchRequest.Builder builder = new SearchRequest.Builder()
                .index(ESClientProvider.INDEX)
                .searchType(SearchType.DfsQueryThenFetch)
                .query(q -> q.bool(b -> {
                    if (!residualQuery.isBlank()) {
                        // The metadata fields carry an analysed .text sub-field, which the
                        // default "*" field expansion reaches, so one query_string covers
                        // matn and metadata alike. See METADATA_TEXT_FIELDS.
                        b.must(s -> s.queryString(qs -> {
                            qs.query(residualQuery);
                            qs.fields(queryFields != null ? queryFields : SEARCHABLE_FIELDS);
                            qs.fuzzyPrefixLength(FUZZY_PREFIX_LENGTH);
                            qs.phraseSlop(PHRASE_SLOP);
                            if (strictMatchMode) {
                                qs.defaultOperator(Operator.And);
                            }
                            return qs;
                        }));
                        applyMetadataRankingBoost(b, residualQuery);
                    } else if (fieldScopes.isEmpty()) {
                        b.must(s -> s.queryString(qs -> qs.query("*")));
                    }
                    if (!fieldScopes.isEmpty()) {
                        applyFieldScopes(b, fieldScopes);
                    }
                    if (!pinsAPlace(fieldScopes)) {
                        b.mustNot(CorpusKinds.notANarration());
                    }
                    // Note: No topic tag filters here - we want the base count
                    return b;
                }))
                .source(HadithSourceFilter.searchSource())
                .trackTotalHits(t -> t.enabled(true))
                .from(0)
                .size(0); // We only need the count, not actual results

        for (SortOptions sort : this.sortBuilders) {
            builder.sort(sort);
        }
        return builder.build();
    }

    /**
     * Builds the highlighting, which is a second query run over the matched documents.
     *
     * <p>The metadata is asked for by its {@code .text} sub-field: the base {@code keyword}
     * is one token, so highlighting it marks the whole value, and "The Book of Commerce"
     * comes back wholly wrapped for a search for {@code commerce}. The sub-field marks the
     * word. Both field lists and the query below are plain query_string, which reaches a
     * multi-field through the default "*" expansion, so this stays in step with the
     * matching query without either side maintaining clauses of its own.
     */
    private Highlight getHighlightBuilder(String fuzziedQuery) {
        List<NamedValue<HighlightField>> fields = new ArrayList<>();
        for (String field : List.of("english", "arabic", "chapter", "notes")) {
            fields.add(NamedValue.of(field, new HighlightField.Builder().build()));
        }
        for (String field : METADATA_TEXT_FIELDS) {
            fields.add(NamedValue.of(field, new HighlightField.Builder().build()));
        }
        Highlight.Builder highlightBuilder = new Highlight.Builder()
                .fields(fields)
                .postTags("</span>")
                .preTags("<span class=\"highlight\">")
                .highlightQuery(q -> q.queryString(qs -> {
                    qs.query(buildHighlightQueryString(query)).fields(SEARCHABLE_FIELDS);
                    qs.fuzzyPrefixLength(FUZZY_PREFIX_LENGTH);
                    qs.phraseSlop(PHRASE_SLOP);
                    // With an OR, the reader's or between spellings of a phrase, or a NOT, no
                    // narration need hold every word, so they cannot all be required.
                    if (strictMatchMode && !NOT_EVERY_WORD_PATTERN.matcher(query).find()) {
                        qs.defaultOperator(Operator.And);
                    }
                    return qs;
                }))
                .numberOfFragments(0);
        return highlightBuilder.build();
    }

    private static String buildHighlightQueryString(String query) {
        String raw = (query == null || query.trim().isEmpty()) ? "*" : query.trim();
        if ("*".equals(raw)) {
            return raw;
        }
        String residual = removeFieldScopes(raw);
        if (residual.isBlank()) {
            return "*";
        }
        String normalized = BOOST_PATTERN.matcher(residual).replaceAll("");
        normalized = FUZZY_SUFFIX_PATTERN.matcher(normalized).replaceAll("");
        normalized = BOOLEAN_OPERATOR_PATTERN.matcher(normalized).replaceAll(" ");
        normalized = normalized.replace("(", " ").replace(")", " ");
        normalized = normalized.replaceAll("\\s+", " ").trim();
        if (normalized.isBlank()) {
            return "*";
        }
        Matcher matcher = HIGHLIGHT_TOKEN_PATTERN.matcher(normalized);
        LinkedHashSet<String> uniqueTokens = new LinkedHashSet<>();
        while (matcher.find()) {
            String token = matcher.group().trim();
            if (!token.isEmpty()) {
                uniqueTokens.add(token);
            }
        }
        if (uniqueTokens.isEmpty()) {
            return "*";
        }
        return String.join(" ", uniqueTokens);
    }


    /**
     * The fields a free-text search actually reads.
     *
     * <p>The default was Elasticsearch's "*", which searches every field in the mapping.
     * That included the embedding pipeline's working copies - semantic_matn_source is the
     * chain-stripped matn and holds no narration that {@code arabic} does not, measured at
     * zero unique hits for الصلاة, الزكاة and الصوم - so a match counted two or three times
     * and the affected narrations outranked equally good ones for no reason a reader could
     * see. It also included a dozen fields that hold nothing at all.
     *
     * <p>Arabic and English metadata are both listed: the sub-fields are analysed, so they
     * match a bare word, and {@link #applyMetadataRankingBoost} decides where they sort.
     * Anything absent here is deliberately unsearchable - annotations, footnotes, gradings,
     * translation suggestions, the llm_similar bookkeeping and the semantic sources.
     */
    /**
     * How far a quoted phrase may stretch.
     *
     * <p>A reader quoting a narration is quoting one edition of it, and the editions
     * differ in what they put between the words: «قال أبو عبد الله عليه السلام» in one
     * book, «قال أبو عبد الله (ع)» in another, and the salutation is dropped from the
     * query in {@code HadithQueryService} rather than guessed at. Four is the width of
     * the longest of those insertions, «صلى الله عليه وآله», and no wider: a phrase is
     * still a phrase.
     */
    public static final double PHRASE_SLOP = 4;

    private static final List<String> SEARCHABLE_FIELDS = List.of(
            "english", "arabic", "chapter", "notes",
            "book.text", "volume.text", "part.text", "section.text",
            "source.text", "publisher.text", "cited_from.text",
            "book_ar", "chapter_ar.text", "part_ar.text", "section_ar.text", "source_ar.text",
            "cited_from_ar.text",
            "topic_tags");

    /**
     * The metadata fields that carry an analysed {@code .text} sub-field.
     *
     * <p>These are mapped as {@code keyword}, so the stored value is a single token: the
     * 1,062 narrations under part "The Book of Commerce" hold one term, "The Book of
     * Commerce", and a bare search for {@code commerce} matches none of them. The sub-field
     * indexes the same value word by word, which is what makes it both findable and
     * highlightable a word at a time rather than a whole value at a time.
     *
     * <p>The base {@code keyword} is left in place, so the exact term filters in
     * {@link #applyFieldScopes} are unaffected. Nothing here needs a clause of its own:
     * query_string's default "*" expansion already covers a multi-field, so matching and
     * highlighting both pick these up from the one query. The list exists so the highlight
     * builder asks for the right field names.
     */
    /** The sub-field suffix, stripped before a highlight is handed to the client. */
    /**
     * How far a metadata match is lifted above a matn match.
     *
     * <p>Both sides are BM25 over analysed text, so they sit on one scale and the gap is
     * small - the old wildcard scored a flat 1.0 and needed a thousand to be seen at all.
     * The figure is the knee rather than a margin: swept over commerce, zakat, prayer,
     * fasting, pilgrimage, knowledge, marriage, hassan, mercy and ghadir against the
     * enhanced {@code (term^6 OR term~)} form the site actually sends, twelve still left
     * The Book of Commerce below three matn hits, twenty-five put every query that has
     * matching metadata at the top of its results, and fifty, eighty, a hundred and twenty
     * and two hundred changed nothing further. Past the knee a larger number buys no
     * ordering and only flattens relevance within the metadata itself.
     *
     * <p>hassan, mercy and ghadir stay matn-first at every value, which is correct: no
     * book, part or section is named for them, so there is nothing to lift.
     */
    private static final float METADATA_RANKING_BOOST = 25f;

    /**
     * How much of a fuzzied word has to be right before the first edit is allowed.
     *
     * <p>A single edit at the front of a short word lands somewhere unrelated: kisa loses
     * its k and becomes isa, which names ʿIsa and appears in 3,929 isnād chains, so a term
     * with one real match reported 4,218 results. Requiring the first letter holds cuts
     * that to 190 - people mistype the middle of a word, not its opening.
     *
     * <p>It keeps the edits that are worth having, which are at the end: ziyara still
     * reaches Ziyarat and Ziyārah, sajda still reaches Sajdah.
     */
    private static final int FUZZY_PREFIX_LENGTH = 1;

    /** The sub-field suffix, stripped before a highlight is handed to the client. */
    private static final String METADATA_TEXT_SUFFIX = ".text";

    private static final List<String> METADATA_TEXT_FIELDS =
            List.of("book.text", "volume.text", "part.text", "section.text",
                    "source.text", "publisher.text", "cited_from.text");

    /**
     * Sorts a metadata match above a matn match without changing what matches.
     *
     * <p>Someone searching "commerce" wants The Book of Commerce before a narration that
     * happens to use the word in passing. This is a {@code should} beside the {@code must}
     * above, so it contributes score only - the {@code must} has already decided the result
     * set, and a narration that matches nothing here is neither excluded nor required to.
     *
     * <p>The boost is modest because both sides are now BM25 over analysed text and so are
     * already on one scale; the old wildcard scored a flat 1.0 and needed three orders of
     * magnitude to be seen at all. A short metadata value also scores high on its own
     * through BM25 field-length normalisation, which does much of the work unaided.
     *
     * <p>Every word of the query must be in the metadata for it to count. Any one word was
     * enough before, and a name is mostly connectives: «Ibn Abi Umayr» earned the full boost
     * from a Mīzān al-Ḥikma narration cited from «Ibn Abi al-Ḥadīd», and nine of the first
     * ten results did not name Ibn Abi Umayr at all. A one-word query is unaffected.
     */
    private void applyMetadataRankingBoost(
            co.elastic.clients.elasticsearch._types.query_dsl.BoolQuery.Builder boolBuilder,
            String residualQuery) {
        // Every word has to match here, so a phrase written out in several spellings of its
        // «و», or a word with and without its article, would match nothing: only the reader's
        // own spelling, the first, is asked for.
        String asTyped = PHRASE_READINGS_PATTERN.matcher(residualQuery).replaceAll("$1");
        String normalized = PHRASE_SLOP_PATTERN.matcher(buildHighlightQueryString(asTyped)).replaceAll("");
        if (normalized == null || normalized.isBlank() || "*".equals(normalized)) {
            return;
        }
        boolBuilder.should(s -> s.multiMatch(m -> m
                .query(normalized)
                .fields(METADATA_TEXT_FIELDS)
                .operator(Operator.And)
                .boost(METADATA_RANKING_BOOST)));
    }

    /**
     * The buckets of one terms aggregation, in the order Elasticsearch ranked them.
     *
     * <p>Reads {@code in_books} when the book filter nested the aggregation there, else the
     * top level. Counts are clamped to the max result window, as the totals are.
     */
    private Map<String, Long> extractTerms(SearchResponse<Map> response, String name) {
        if (response == null || response.aggregations() == null) {
            return new LinkedHashMap<>();
        }
        try {
            var aggs = response.aggregations();
            var holder = aggs.get(IN_BOOKS);
            var terms = holder != null && holder.isFilter()
                    && holder.filter().aggregations().containsKey(name)
                            ? holder.filter().aggregations().get(name)
                            : aggs.get(name);
            if (terms == null) {
                return new LinkedHashMap<>();
            }
            long maxCount = maxResultWindow > 0 ? maxResultWindow : Long.MAX_VALUE;
            return terms.sterms().buckets().array().stream()
                    .filter(Objects::nonNull)
                    .collect(Collectors.toMap(
                            bucket -> bucket.key().stringValue(),
                            bucket -> Math.min(bucket.docCount(), maxCount),
                            (left, right) -> left,
                            LinkedHashMap::new));
        } catch (Exception ex) {
            LOGGER.debug("Unable to extract {} from aggregation response.", name, ex);
            return new LinkedHashMap<>();
        }
    }

    private List<String> sanitizeTags(List<String> tags) {
        if (tags == null || tags.isEmpty()) {
            return Collections.emptyList();
        }
        return tags.stream()
                .filter(Objects::nonNull)
                .map(String::trim)
                .filter(tag -> !tag.isEmpty())
                .distinct()
                .collect(Collectors.toList());
    }

    private static List<String> expandSelectedTag(String tag) {
        String slug = TopicTaxonomySupport.normalizeSlug(tag);
        if (slug.isBlank()) {
            return List.of();
        }
        // Only return the tag itself for exact matching - no hierarchical expansion
        // This means parent tags like "prayer" only match hadith with "prayer" tag directly,
        // not hadith with child tags like "friday-prayer"
        return List.of(slug);
    }

    private static List<TopicTaxonomySupport.TopicTaxonomyEntry> loadTaxonomy() {
        try {
            return TopicTaxonomySupport.loadBundledTaxonomy();
        } catch (Exception ex) {
            LOGGER.warn("Unable to load taxonomy for hierarchical topic-tag filters.", ex);
            return List.of();
        }
    }

    /**
     * Represents a field-scoped query like field:"value"
     */
    private static class FieldScope {
        String field;
        String value;

        FieldScope(String field, String value) {
            this.field = field;
            this.value = value;
        }
    }

    /**
     * Fields that are keyword type (no .keyword subfield needed).
     * These fields use exact matching without text analysis.
     */
    /**
     * Fields that are mapped {@code keyword} outright and so have no {@code .keyword} child.
     *
     * <p>A field missing from this list is filtered as {@code field.keyword}, which for a
     * field that is already a keyword names something that does not exist - the filter then
     * matches nothing and the scope silently returns no results. That is what
     * {@code source:"..."} and {@code topic_tags:"..."} did: both are populated, on 32,519
     * and 31,809 narrations, and both returned zero.
     */
    private static final String[] KEYWORD_ONLY_FIELDS = new String[]{"book", "volume", "part", "section",
            "number", "edition", "publisher", "source", "topic_tags"};

    private boolean isKeywordOnlyField(String fieldName) {
        for (String kwField : KEYWORD_ONLY_FIELDS) {
            if (kwField.equals(fieldName)) {
                return true;
            }
        }
        return false;
    }

    /**
     * Fields that have simple values (numbers, short strings) suitable for term queries.
     */
    private boolean isSimpleValueField(String fieldName) {
        return "volume".equals(fieldName) || "section".equals(fieldName) || "number".equals(fieldName);
    }

    /**
     * Parses field-scoped queries from the query string.
     * Handles patterns like: field:"quoted value" joined by " AND "
     * Returns a list of FieldScopes.
     */
    private static List<FieldScope> parseFieldScopes(String query) {
        List<FieldScope> scopes = new ArrayList<>();
        if (query == null || query.trim().isEmpty()) {
            return scopes;
        }

        // Pattern to match field:"value" - handles quoted values with any characters
        // The query may have " AND " between field scopes in strict mode
        Pattern pattern = Pattern.compile("(\\w+):\"([^\"]*)\"");
        Matcher matcher = pattern.matcher(query);

        while (matcher.find()) {
            String field = matcher.group(1);
            String value = matcher.group(2);
            if (field != null && value != null) {
                LOGGER.debug("Parsed field scope: {} = {}", field, value);
                scopes.add(new FieldScope(field, value));
            }
        }

        LOGGER.debug("Total field scopes parsed: {}", scopes.size());
        return scopes;
    }

    private static String removeFieldScopes(String query) {
        if (query == null || query.trim().isEmpty()) {
            return "";
        }
        String stripped = query.replaceAll("(\\w+):\"([^\"]*)\"", " ");
        stripped = stripped.replaceAll("\\s+", " ").trim();
        if (stripped.isEmpty()) {
            return "";
        }
        String[] tokens = stripped.split("\\s+");
        List<String> cleaned = new ArrayList<>();
        boolean expectingTerm = true;
        for (String token : tokens) {
            if (token == null || token.isBlank()) {
                continue;
            }
            String upper = token.toUpperCase();
            boolean isBoolean = "AND".equals(upper) || "OR".equals(upper);
            if (isBoolean) {
                if (expectingTerm || cleaned.isEmpty()) {
                    continue;
                }
                cleaned.add(upper);
                expectingTerm = true;
                continue;
            }
            cleaned.add(token);
            expectingTerm = false;
        }
        if (!cleaned.isEmpty()) {
            String tail = cleaned.get(cleaned.size() - 1);
            if ("AND".equalsIgnoreCase(tail) || "OR".equalsIgnoreCase(tail)) {
                cleaned.remove(cleaned.size() - 1);
            }
        }
        return String.join(" ", cleaned).trim();
    }

    /**
     * A search pinned to a place in a book (a chapter, volume or number) shows whatever is there,
     * mashyakha entries included; any other search is for narrations and leaves them out.
     */
    private static boolean pinsAPlace(List<FieldScope> fieldScopes) {
        return fieldScopes.stream().anyMatch(scope -> scope.field.equals("chapter") || scope.field.equals("volume")
                || scope.field.equals("number") || scope.field.equals("part") || scope.field.equals("section"));
    }

    private void applyFieldScopes(co.elastic.clients.elasticsearch._types.query_dsl.BoolQuery.Builder boolBuilder,
                                  List<FieldScope> fieldScopes) {
        for (FieldScope scope : fieldScopes) {
            String field = isKeywordOnlyField(scope.field) ? scope.field : scope.field + ".keyword";
            String wildcardValue = scope.field.equals("book") ? scope.value : "*" + scope.value + "*";
            if (scope.field.equals("book") || isSimpleValueField(scope.field)) {
                boolBuilder.filter(f -> f.term(t -> t.field(field).value(scope.value)));
            } else {
                boolBuilder.filter(f -> f.wildcard(w -> w.field(field).value(wildcardValue)));
            }
        }
    }
}
