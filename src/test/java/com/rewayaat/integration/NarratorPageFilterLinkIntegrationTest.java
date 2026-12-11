package com.rewayaat.integration;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** AC-F9 and AC-C1: the narrator page's figure links to the filter, and to nothing combinatorial. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class NarratorPageFilterLinkIntegrationTest extends SearchFacetsSeed {

    private static final Pattern HREF = Pattern.compile("<a\\b[^>]*\\bhref=\"([^\"]*)\"[^>]*>");

    @Autowired
    private TestRestTemplate rest;

    @Test
    void theFigureLinksToTheFilterWithNofollow() {
        String html = page("/narrator/n000001/zurara");
        Matcher link = Pattern.compile("<a\\b[^>]*href=\"/\\?narrator=n000001\"[^>]*>").matcher(html);
        assertTrue(link.find(), "the band's figure should link to /?narrator=n000001");
        assertTrue(link.group().contains("rel=\"nofollow\""), link.group());
    }

    @Test
    void theArabicPageKeepsTheReaderOnTheArabicSite() {
        String html = page("/ar/narrator/n000001/zurara");
        Matcher link = Pattern.compile("<a\\b[^>]*href=\"/ar/\\?narrator=n000001\"[^>]*>").matcher(html);
        assertTrue(link.find(), "the Arabic page's figure should link to /ar/?narrator=n000001");
        assertTrue(link.group().contains("rel=\"nofollow\""), link.group());
    }

    @Test
    void noLinkOnEitherPageLeadsToACombinationOfFilters() {
        for (String path : new String[] {"/narrator/n000001/zurara", "/ar/narrator/n000001/zurara", "/", "/ar/"}) {
            Matcher m = HREF.matcher(page(path));
            while (m.find()) {
                String href = m.group(1);
                int filters = 0;
                for (String key : new String[] {"narrator=", "book=", "topic_tags="}) {
                    if (href.contains("?" + key) || href.contains("&" + key)
                            || href.contains("&amp;" + key)) {
                        filters++;
                    }
                }
                assertTrue(filters < 2, () -> path + " links to a combination of filters: " + href);
            }
        }
    }

    private String page(String path) {
        ResponseEntity<String> response = rest.getForEntity(path, String.class);
        assertEquals(HttpStatus.OK, response.getStatusCode(), path);
        return response.getBody();
    }

}
