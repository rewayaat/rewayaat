package com.rewayaat.service;

import co.elastic.clients.elasticsearch._types.Refresh;
import com.rewayaat.config.ESClientProvider;
import com.rewayaat.integration.ElasticsearchTestSupport;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.io.StringReader;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

/** A surah's page lists the narrations that name it, and a verse's page those linked to the verse. */
@SpringBootTest(properties = "verse.links.index=" + VerseExploreServiceIntegrationTest.LINKS)
class VerseExploreServiceIntegrationTest extends ElasticsearchTestSupport {

    static final String LINKS = "rewayaat_verse_links_explore_test";

    @Autowired
    private VerseExploreService explore;

    @BeforeEach
    void load() throws Exception {
        drop();
        try (ESClientProvider provider = new ESClientProvider()) {
            provider.client().indices().create(c -> c.index(LINKS).withJson(new StringReader("""
                    {"mappings":{"properties":{"hadith_id":{"type":"keyword"},"verse_key":{"type":"keyword"},
                     "surah_number":{"type":"integer"},"shown":{"type":"boolean"}}}}""")));
        }
        // As the index is built: a link to the whole surah has an empty verse, or none.
        put("a", "{\"hadith_id\":\"B:1\",\"verse_key\":\"\",\"surah_number\":112,\"shown\":true}");
        put("b", "{\"hadith_id\":\"B:2\",\"surah_number\":112,\"shown\":true}");
        put("c", "{\"hadith_id\":\"B:3\",\"verse_key\":\"112:1\",\"surah_number\":112,\"shown\":true}");
        put("d", "{\"hadith_id\":\"B:4\",\"verse_key\":\"\",\"surah_number\":112,\"shown\":false}");
    }

    @AfterEach
    void drop() throws Exception {
        try (ESClientProvider provider = new ESClientProvider()) {
            provider.client().indices().delete(d -> d.index(LINKS).ignoreUnavailable(true));
        }
    }

    @Test
    void aSurahListsTheNarrationsThatNameItAndNotThoseOnOneVerse() {
        assertEquals(List.of("B:1", "B:2"), ids(explore.surahLinks(112)));
    }

    @Test
    void aVerseListsOnlyItsOwn() {
        assertEquals(List.of("B:3"), ids(explore.verseLinks("112:1")));
    }

    private static List<String> ids(List<VerseExploreService.Link> links) {
        return links.stream().map(VerseExploreService.Link::hadithId).toList();
    }

    private static void put(String id, String json) throws Exception {
        try (ESClientProvider provider = new ESClientProvider()) {
            provider.client().index(i -> i.index(LINKS).id(id).withJson(new StringReader(json)).refresh(Refresh.True));
        }
    }
}
