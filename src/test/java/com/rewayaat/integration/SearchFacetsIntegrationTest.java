package com.rewayaat.integration;

import com.rewayaat.service.SearchLog;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

/** The narrator and book filters over the real API: issue #170, sections 10.3 and AC-F1..F3. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class SearchFacetsIntegrationTest extends SearchFacetsSeed {

    @Autowired
    private TestRestTemplate rest;

    @MockBean
    private SearchLog searchLog;

    @Test
    void aNarratorAloneListsOnlyTheNarrationsWithHimInTheChain() {
        Map body = get("/v1/narrations?narrator=n000001");
        assertEquals(List.of("k1", "k2"), ids(body));
        assertEquals(2, ((Number) body.get("totalResultSetSize")).intValue());
    }

    @Test
    void noWordsAndNoValidPinAnswersNothingRatherThanTheWholeCorpus() {
        // Every pin dropped and no words: a bot's request, answered without a corpus-wide
        // script sort. The page shows the welcome content in this case.
        Map body = get("/v1/narrations?q=&narrator=abc&book=no-such-book");
        assertEquals(List.of(), ids(body));
        assertEquals(0, ((Number) body.get("totalResultSetSize")).intValue());
        Map applied = (Map) body.get("appliedFilters");
        assertEquals(List.of("abc"), applied.get("droppedNarrators"));
        assertEquals(List.of(), ids(get("/v1/narrations?q=")));
    }

    @Test
    void twoNarratorsAreBothRequired() {
        assertEquals(List.of("k1"), ids(get("/v1/narrations?narrator=n000001&narrator=n000002")));
        assertEquals(List.of(), ids(get("/v1/narrations?narrator=n000001&narrator=n000003")));
    }

    @Test
    void twoBooksAreTheUnionOfThem() {
        Map body = get("/v1/narrations?book=al-kafi&book=al-amali");
        assertEquals(3, ids(body).size());
        assertEquals(3, ((Number) body.get("totalResultSetSize")).intValue());
    }

    @Test
    void wordsTagsNarratorAndBookAllCombine() {
        assertEquals(List.of("k1"),
                ids(get("/v1/narrations?q=prayer&topic_tags=prayer&narrator=n000001&book=al-kafi")));
        assertEquals(List.of(),
                ids(get("/v1/narrations?q=prayer&topic_tags=fasting&narrator=n000002&book=al-kafi")));
    }

    @Test
    void bookCountsIgnoreTheBookPinWhileNarratorAndTopicCountsRespectIt() {
        Map body = get("/v1/narrations?q=prayer&book=al-kafi");
        Map<String, Number> books = counts((List<Map>) body.get("bookFacets"), "slug");
        assertEquals(2, books.get("al-kafi").intValue());
        assertEquals(1, books.get("al-amali").intValue(), "the other books must still show what they would add");
        assertEquals(1, books.get("nahj-al-balagha").intValue());

        Map<String, Number> narrators = counts((List<Map>) body.get("narratorFacets"), "id");
        assertEquals(2, narrators.get("n000001").intValue());
        assertEquals(1, narrators.get("n000002").intValue());
        assertFalse(narrators.containsKey("n000003"), "n000003 is only in al-Amali, which is not pinned");
        assertFalse(narrators.containsKey("i000001"), "Imams are not pinnable");

        Map topics = (Map) body.get("topicTagFacets");
        assertEquals(1, ((Number) topics.get("prayer")).intValue());
        assertEquals(1, ((Number) topics.get("fasting")).intValue());
        // the heading denominator is the words alone
        assertEquals(2, ((Number) body.get("totalResultSetSize")).intValue());
        assertEquals(4, ((Number) body.get("baseResultSetSize")).intValue());
    }

    @Test
    void narratorFacetsCarryTheHeadingAndCountOrder() {
        Map body = get("/v1/narrations?narrator=n000001");
        List<Map> facets = (List<Map>) body.get("narratorFacets");
        assertEquals("n000001", facets.get(0).get("id"));
        assertEquals("Zurara ibn A'yan", facets.get(0).get("display_en"));
        assertEquals("زرارة بن أعين", facets.get(0).get("display_ar"));
        assertEquals("zurara", facets.get(0).get("slug"));
    }

    @Test
    void appliedFiltersEchoTheNormalisedPinsAndListWhatWasDropped() {
        Map body = get("/v1/narrations?narrator=N000001&narrator=n000001&narrator=n999999&narrator=abc"
                + "&book=AL-KAFI&book=unknown");
        Map applied = (Map) body.get("appliedFilters");
        List<Map> narrators = (List<Map>) applied.get("narrators");
        assertEquals(1, narrators.size());
        assertEquals("n000001", narrators.get(0).get("id"));
        assertEquals(List.of("abc", "n999999"), applied.get("droppedNarrators"));
        List<Map> books = (List<Map>) applied.get("books");
        assertEquals(1, books.size());
        assertEquals("al-kafi", books.get(0).get("slug"));
        assertEquals("Al-Kāfi", books.get(0).get("name"));
        assertEquals("الكافي", books.get(0).get("nameAr"));
    }

    @Test
    void aMergedNarratorPinsTheManHeMovedTo() {
        Map body = get("/v1/narrations?narrator=n000004");
        assertEquals(List.of("k1", "k2"), ids(body));
        Map applied = (Map) body.get("appliedFilters");
        assertEquals("n000001", ((Map) ((List) applied.get("narrators")).get(0)).get("id"));
        assertTrue(((List) applied.get("droppedNarrators")).isEmpty());
    }

    @Test
    void withNoWordsTheListIsInBookOrderThenNumber() {
        assertEquals(List.of("a1", "k1", "k2", "n1"), ids(get("/v1/narrations?book=al-kafi&book=al-amali"
                + "&book=nahj-al-balagha")));
    }

    @Test
    void anExplicitSortBeatsTheNoWordsDefault() {
        List<String> ids = ids(get("/v1/narrations?narrator=n000001&sort_fields=number:desc"));
        assertEquals("k2", ids.get(0));
    }

    @Test
    void aNarratorInNoChainGivesAnEmptyListNotAnError() {
        Map body = get("/v1/narrations?narrator=n000005");
        assertEquals(List.of(), ids(body));
        assertEquals(0, ((Number) body.get("totalResultSetSize")).intValue());
    }

    @Test
    void anAppendPageRunsNoFacetsButStillEchoesTheAppliedPins() {
        Map body = get("/v1/narrations?narrator=n000001&per_page=1&page=2");
        assertEquals(List.of("k2"), ids(body));
        assertNull(body.get("bookFacets"));
        assertNull(body.get("narratorFacets"));
        assertTrue(((Map) body.get("topicTagFacets")).isEmpty());
        assertNotNull(body.get("appliedFilters"));
    }

    @Test
    void theNarratorSearchAddsChainCountsOnlyWhenAsked() {
        Map plain = get("/v1/narrators?q=zurara");
        List<Map> rows = (List<Map>) plain.get("narrators");
        assertFalse(rows.isEmpty());
        assertFalse(rows.get(0).containsKey("chains"), "chains must be opt in");

        Map counted = get("/v1/narrators?q=zurara&with_chains=1");
        List<Map> withCounts = (List<Map>) counted.get("narrators");
        Map zurara = withCounts.stream().filter(r -> "n000001".equals(r.get("person_id")))
                .findFirst().orElseThrow();
        assertEquals(2, ((Number) zurara.get("chains")).intValue());
    }

    @Test
    void facetOnlyBrowsingIsNotLoggedAsASearch() {
        get("/v1/narrations?narrator=n000001");
        verify(searchLog, never()).record(anyString(), anyLong(), anyInt(), anyString(), any(), any());
        get("/v1/narrations?q=prayer");
        verify(searchLog).record(eq("prayer"), anyLong(), anyInt(), anyString(), any(), any());
    }

    @Test
    void anyFilterOnTheSearchPageIsNoindexAndTheBarePageIsNot() {
        for (String prefix : List.of("", "/ar")) {
            assertFalse(page(prefix + "/").contains("name=\"robots\""), prefix + "/ must be indexable");
            for (String query : List.of("q=prayer", "narrator=n000394", "book=al-kafi", "topic_tags=prayer",
                    "narrator=n000394&book=al-kafi")) {
                String html = page(prefix + "/?" + query);
                assertTrue(html.contains("name=\"robots\" content=\"noindex, follow\""),
                        prefix + "/?" + query + " must say noindex, follow");
                assertTrue(html.matches("(?s).*<link[^>]*rel=\"canonical\"[^>]*href=\"[^\"?]*/\"[^>]*>.*"),
                        prefix + "/?" + query + " must keep the canonical on the bare page");
            }
        }
    }

    private String page(String path) {
        ResponseEntity<String> response = rest.getForEntity(path, String.class);
        assertEquals(HttpStatus.OK, response.getStatusCode(), path);
        return response.getBody();
    }

    static Map<String, Number> counts(List<Map> facets, String key) {
        assertNotNull(facets);
        Map<String, Number> out = new java.util.LinkedHashMap<>();
        for (Map f : facets) {
            out.put((String) f.get(key), (Number) f.get("count"));
        }
        return out;
    }

    private Map get(String url) {
        ResponseEntity<Map> response = rest.getForEntity(url, Map.class);
        assertEquals(HttpStatus.OK, response.getStatusCode());
        return response.getBody();
    }

    static List<String> ids(Map body) {
        List<String> ids = new ArrayList<>();
        for (Object o : (List) body.get("collection")) {
            ids.add((String) ((Map) o).get("_id"));
        }
        return ids;
    }
}
