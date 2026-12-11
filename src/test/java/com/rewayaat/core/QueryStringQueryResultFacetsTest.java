package com.rewayaat.core;

import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.elasticsearch.core.SearchRequest;
import co.elastic.clients.elasticsearch.core.search.SourceConfig;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Method;
import java.util.Collections;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The narrator and book filters and the three facet aggregations (issue #170, section 10.1). */
class QueryStringQueryResultFacetsTest {

    private static final String CHAIN = "chain_links.p.keyword";

    @Test
    void oneNarratorIsOneTermFilterOnTheChain() throws Exception {
        SearchRequest request = website("", 0, new Pins().narrators("n000394"));
        List<Query> terms = termsOn(request, CHAIN);
        assertEquals(1, terms.size());
        assertEquals("n000394", terms.get(0).term().value().stringValue());
    }

    @Test
    void twoNarratorsAreTwoFiltersSoBothMustBeInTheChain() throws Exception {
        SearchRequest request = website("", 0, new Pins().narrators("n000394", "n000012"));
        assertEquals(2, termsOn(request, CHAIN).size());
    }

    @Test
    void narratorsTagsAndWordsAllApply() throws Exception {
        SearchRequest request = website("prayer", 0,
                new Pins().narrators("n000394").tags("fasting"));
        List<Query> filters = request.query().bool().filter();
        assertEquals(2, filters.size());
        assertEquals("topic_tags", filters.get(0).term().field());
        assertEquals(CHAIN, filters.get(1).term().field());
        assertTrue(request.query().bool().must().stream().anyMatch(Query::isQueryString));
    }

    @Test
    void booksArePostFilterWithBookCountsAtTopAndTheRestUnderInBooks() throws Exception {
        SearchRequest request = website("prayer", 0, new Pins().books("Al-Kāfi", "Al-Amālī"));
        Query post = request.postFilter();
        assertNotNull(post);
        assertEquals("book", post.terms().field());
        assertEquals(2, post.terms().terms().value().size());
        // The book filter is not in the query itself, or the book counts would see it.
        assertTrue(request.query().bool().filter().isEmpty());

        var aggs = request.aggregations();
        assertTrue(aggs.containsKey("book_counts"));
        assertFalse(aggs.containsKey("topic_tag_counts"));
        assertFalse(aggs.containsKey("narrator_counts"));
        var inBooks = aggs.get("in_books");
        assertNotNull(inBooks);
        assertTrue(inBooks.aggregations().containsKey("topic_tag_counts"));
        assertTrue(inBooks.aggregations().containsKey("narrator_counts"));
    }

    @Test
    void noBooksNoPostFilterAndEveryAggregationAtTheTop() throws Exception {
        SearchRequest request = website("prayer", 0, new Pins());
        assertNull(request.postFilter());
        var aggs = request.aggregations();
        assertTrue(aggs.containsKey("book_counts"));
        assertTrue(aggs.containsKey("topic_tag_counts"));
        assertTrue(aggs.containsKey("narrator_counts"));
        assertFalse(aggs.containsKey("in_books"));
    }

    @Test
    void narratorCountsAskForRoomForTheImamsAndNoPattern() throws Exception {
        // An include pattern made Elasticsearch test every term of the field: 22ms of a 28ms
        // aggregation on "prayer". The Imams are dropped after the answer instead.
        SearchRequest request = website("prayer", 0, new Pins());
        var terms = request.aggregations().get("narrator_counts").terms();
        assertEquals(CHAIN, terms.field());
        assertEquals(30 + 14, terms.size());
        assertNull(terms.include());
    }

    @Test
    void theImamsAreDroppedFromTheCountsAndThirtyNarratorsKept() {
        java.util.Map<String, Long> counted = new java.util.LinkedHashMap<>();
        counted.put("i05", 900L);
        for (int i = 1; i <= 35; i++) {
            counted.put(String.format("n%06d", i), 500L - i);
            if (i == 3) {
                counted.put("i06", 400L);
            }
        }
        var narrators = QueryStringQueryResult.narratorCountsOf(counted);
        assertEquals(30, narrators.size());
        assertFalse(narrators.containsKey("i05") || narrators.containsKey("i06"));
        assertEquals("n000001", narrators.keySet().iterator().next());
        assertEquals(java.util.List.copyOf(narrators.keySet()).get(29), "n000030");
    }

    @Test
    void anAppendPageRunsNoAggregation() throws Exception {
        SearchRequest request = website("prayer", 1, new Pins().narrators("n000394").books("Al-Kāfi"));
        assertTrue(request.aggregations().isEmpty());
        // ...but the filters still apply to it.
        assertEquals(1, termsOn(request, CHAIN).size());
        assertNotNull(request.postFilter());
    }

    @Test
    void theRawPathHasNoAggregationsButKeepsBothFilters() throws Exception {
        QueryStringQueryResult result = new QueryStringQueryResult(
                "prayer", 0, 20, Collections.emptyList(), false, 0)
                .withNarrators(List.of("n000394")).withBooks(List.of("Al-Kāfi"));
        Method m = QueryStringQueryResult.class.getDeclaredMethod(
                "buildSearchRequest", String.class, co.elastic.clients.elasticsearch.core.search.Highlight.class,
                SourceConfig.class);
        m.setAccessible(true);
        SearchRequest request = (SearchRequest) m.invoke(result, "prayer", null,
                SourceConfig.of(sc -> sc.filter(f -> f.includes(List.of("arabic")))));
        assertTrue(request.aggregations().isEmpty());
        assertEquals(1, termsOn(request, CHAIN).size());
        assertNotNull(request.postFilter());
    }

    @Test
    void theKillSwitchSkipsTheBookAndNarratorCounts() throws Exception {
        QueryStringQueryResult result = new QueryStringQueryResult(
                "prayer", 0, 20, Collections.emptyList(), false, 0).withFacetCounts(false);
        SearchRequest request = build(result, "prayer");
        assertTrue(request.aggregations().containsKey("topic_tag_counts"));
        assertFalse(request.aggregations().containsKey("book_counts"));
        assertFalse(request.aggregations().containsKey("narrator_counts"));
    }

    @Test
    void theBaseCountLeavesOutTheNarratorAndBookFilters() throws Exception {
        QueryStringQueryResult result = new QueryStringQueryResult(
                "prayer", 0, 20, Collections.emptyList(), false, 0)
                .withNarrators(List.of("n000394")).withBooks(List.of("Al-Kāfi"));
        Method m = QueryStringQueryResult.class.getDeclaredMethod(
                "buildBaseSearchRequest", String.class, co.elastic.clients.elasticsearch.core.search.Highlight.class);
        m.setAccessible(true);
        SearchRequest base = (SearchRequest) m.invoke(result, "prayer", null);
        assertEquals(0, termsOn(base, CHAIN).size());
        assertNull(base.postFilter());
        assertEquals(0, base.size());
    }

    // --- helpers ---

    private static List<Query> termsOn(SearchRequest request, String field) {
        return request.query().bool().filter().stream()
                .filter(q -> q.isTerm() && field.equals(q.term().field())).toList();
    }

    private static SearchRequest website(String query, int page, Pins pins) throws Exception {
        QueryStringQueryResult result = new QueryStringQueryResult(
                query, page, 20, Collections.emptyList(), false, 0, pins.tags, Collections.emptyList())
                .withNarrators(pins.narrators).withBooks(pins.books);
        return build(result, query);
    }

    private static SearchRequest build(QueryStringQueryResult result, String query) throws Exception {
        Method highlight = QueryStringQueryResult.class.getDeclaredMethod("getHighlightBuilder", String.class);
        highlight.setAccessible(true);
        Object h = highlight.invoke(result, query);
        Method build = QueryStringQueryResult.class.getDeclaredMethod(
                "buildSearchRequest", String.class, co.elastic.clients.elasticsearch.core.search.Highlight.class);
        build.setAccessible(true);
        return (SearchRequest) build.invoke(result, query, h);
    }

    private static final class Pins {
        List<String> narrators = List.of();
        List<String> books = List.of();
        List<String> tags = List.of();

        Pins narrators(String... v) { narrators = List.of(v); return this; }
        Pins books(String... v) { books = List.of(v); return this; }
        Pins tags(String... v) { tags = List.of(v); return this; }
    }
}
