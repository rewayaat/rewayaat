package com.rewayaat.integration;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** AC-C4: with the kill switch off the narrator page draws its figure without the link. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = "rewayaat.search.facet-filters.enabled=false")
class NarratorPageFilterLinkKillSwitchIntegrationTest extends SearchFacetsSeed {

    @Autowired
    private TestRestTemplate rest;

    @Test
    void theFigureIsPlainTextAgain() {
        ResponseEntity<String> response = rest.getForEntity("/narrator/n000001/zurara", String.class);
        assertEquals(HttpStatus.OK, response.getStatusCode());
        assertTrue(response.getBody().contains("corpus-band__count"), "the band itself must still render");
        assertFalse(response.getBody().contains("?narrator=n000001"), "no link to the filter");
    }
}
