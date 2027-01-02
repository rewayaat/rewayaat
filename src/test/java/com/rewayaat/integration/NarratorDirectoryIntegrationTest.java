package com.rewayaat.integration;

import com.rewayaat.service.NarratorDirectory;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.Instant;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The lists under /narrators: every man reachable by a link, at a fixed set of addresses. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = "narrator.directory.per-page=5")
class NarratorDirectoryIntegrationTest extends SearchFacetsSeed {

    @Autowired
    private TestRestTemplate rest;

    @Autowired
    private NarratorDirectory directory;

    @BeforeEach
    void seedMenToList() throws Exception {
        narrator("i06", "جعفر بن محمد الصادق", "Jaʿfar al-Ṣādiq", "jafar-al-sadiq", null, Map.of("kind", "imam"));
        for (int i = 0; i < 7; i++) {
            narrator(String.format("n1%05d", i), "بشر " + i, String.format("Bishr %03d", i), "bishr-" + i, null,
                    Map.of("books", List.of("najashi"), "imam_ordinals", List.of(6),
                            "life", Map.of("city", "Kufa", "city_ar", "الكوفة")));
        }
        ReflectionTestUtils.setField(directory, "readAgainAt", Instant.EPOCH);
    }

    @Test
    void aLetterListsItsMenAndLeavesOutThePagesThatMoved() {
        String html = get("/narrators/letter/z");
        assertTrue(html.contains("href=\"/narrator/n000001/zurara\""));
        assertFalse(html.contains("n000004"), "a merged page is somebody else's");
        assertTrue(html.contains("<link rel=\"canonical\" href=\"https://rewayaat.info/narrators/letter/z\""));
        assertFalse(html.contains("rel=\"alternate\""), "the Latin alphabet has no Arabic page");
        assertFalse(html.contains("noindex"));
        assertStatus(HttpStatus.NOT_FOUND, "/ar/narrators/letter/z");
    }

    @Test
    void aLongListIsPagedByPath() {
        String first = get("/narrators/book/najashi");
        assertTrue(first.contains("/narrator/n100000/bishr-0\"") && !first.contains("/narrator/n100006/"));
        assertTrue(first.contains("href=\"/narrators/book/najashi/2\""));
        String second = get("/narrators/book/najashi/2");
        assertTrue(second.contains("/narrator/n100006/bishr-6\""));
        assertTrue(second.contains("href=\"https://rewayaat.info/narrators/book/najashi/2\""), "its own canonical");
        assertStatus(HttpStatus.NOT_FOUND, "/narrators/book/najashi/3");
        assertStatus(HttpStatus.NOT_FOUND, "/narrators/book/nobody");
    }

    @Test
    void theCompanionsOfAnImamAreListedInBothLanguages() {
        String html = get("/narrators/imam/6");
        assertTrue(html.contains("Companions of Imam Jaʿfar al-Ṣādiq (a.s.)"));
        assertTrue(html.contains("rel=\"alternate\" hreflang=\"ar\"") || html.contains("https://rewayaat.info/ar/narrators/imam/6"));
        assertTrue(html.contains(">Kufa<"), "the city, which tells two men of one name apart");
        String arabic = get("/ar/narrators/imam/6");
        assertTrue(arabic.contains("أصحاب الإمام جعفر بن محمد الصادق عليه السلام"));
        assertTrue(arabic.contains("href=\"/ar/narrator/n100000/bishr-0\""));
        assertStatus(HttpStatus.NOT_FOUND, "/narrators/imam/13");
    }

    @Test
    void theHubAndTheSitemapLeadToTheLists() {
        String hub = get("/narrators");
        for (String path : List.of("/narrators/letter/b", "/narrators/book/najashi", "/narrators/imam/6")) {
            assertTrue(hub.contains("href=\"" + path + "\""), path);
            assertTrue(get("/sitemap-static.xml").contains("https://rewayaat.info" + path + "<"), path);
        }
        assertTrue(get("/ar/narrators").contains("href=\"/ar/narrators/book/najashi\""));
    }

    private String get(String path) {
        ResponseEntity<String> response = rest.getForEntity(path, String.class);
        assertEquals(HttpStatus.OK, response.getStatusCode(), path);
        return response.getBody();
    }

    private void assertStatus(HttpStatus expected, String path) {
        assertEquals(expected, rest.getForEntity(path, String.class).getStatusCode(), path);
    }
}
