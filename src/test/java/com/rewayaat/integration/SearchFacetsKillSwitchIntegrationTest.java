package com.rewayaat.integration;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** AC-C4: with {@code rewayaat.search.facet-filters.enabled=false} the params are ignored. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = "rewayaat.search.facet-filters.enabled=false")
class SearchFacetsKillSwitchIntegrationTest extends SearchFacetsSeed {

    @Autowired
    private TestRestTemplate rest;

    @Test
    void narratorAndBookParamsAreIgnoredAndNoFacetCountsAreReturned() {
        Map body = rest.getForObject("/v1/narrations?q=prayer&narrator=n000001&book=al-amali", Map.class);
        // the filters did nothing: all four narrations match the word
        assertEquals(4, ((List) body.get("collection")).size());
        assertFalse(body.containsKey("bookFacets"));
        assertFalse(body.containsKey("narratorFacets"));
        Map applied = (Map) body.get("appliedFilters");
        assertNotNull(applied);
        assertTrue(((List) applied.get("books")).isEmpty());
        assertTrue(((List) applied.get("narrators")).isEmpty());
        // topic tags still work
        assertFalse(((Map) body.get("topicTagFacets")).isEmpty());
    }

    @Test
    void aNarratorAloneWithTheSwitchOffIsNotTurnedIntoTheWholeCorpus() {
        // In an incident a bot's /?narrator=… must cost nothing, not an unfiltered search.
        Map body = rest.getForObject("/v1/narrations?q=&narrator=n000001", Map.class);
        assertTrue(((List) body.get("collection")).isEmpty());
        assertEquals(0, ((Number) body.get("totalResultSetSize")).intValue());
    }
}
