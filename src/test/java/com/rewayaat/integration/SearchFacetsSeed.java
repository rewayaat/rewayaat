package com.rewayaat.integration;

import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.indices.CreateIndexRequest;
import co.elastic.clients.elasticsearch.indices.DeleteIndexRequest;
import co.elastic.clients.elasticsearch.indices.ExistsRequest;
import com.rewayaat.service.BookCatalog;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import java.io.StringReader;
import java.util.List;

/**
 * Four narrations in three books with isnād links, and five narrators, indexed with the
 * field types production uses where the filters care: {@code book} and {@code topic_tags}
 * are keywords, and a chain link's {@code p} is text with a {@code keyword} child.
 *
 * <p>The base class maps every string as analysed text, which would tokenise a book name
 * and make a terms filter on it meaningless, so this replaces its index.
 */
abstract class SearchFacetsSeed extends ElasticsearchTestSupport {

    /** Never the production name: this class drops it before each test. */
    static final String NARRATORS = "rewayaat_narrators_facets_itest";

    @DynamicPropertySource
    static void ownNarratorIndex(DynamicPropertyRegistry registry) {
        registry.add("narrator.index", () -> NARRATORS);
    }

    @Autowired
    protected BookCatalog catalog;

    @BeforeEach
    void seedFacetData() throws Exception {
        recreate(INDEX, """
                {"mappings":{"properties":{
                  "book":{"type":"keyword"},"volume":{"type":"keyword"},"number":{"type":"keyword"},
                  "part":{"type":"keyword"},"section":{"type":"keyword"},"chapter":{"type":"text","fields":{"keyword":{"type":"keyword"}}},
                  "topic_tags":{"type":"keyword"},
                  "english":{"type":"text"},"arabic":{"type":"text"},
                  "chain_links":{"properties":{"p":{"type":"text","fields":{"keyword":{"type":"keyword"}}}}}
                }}}""");
        doc("k1", "Al-Kāfi", "1", "1", "prayer hello", List.of("prayer"), "n000001", "n000002", "i000001");
        doc("k2", "Al-Kāfi", "1", "2", "prayer again", List.of("fasting"), "n000001");
        doc("a1", "Al-Amālī", "1", "1", "prayer here", List.of("prayer"), "n000002", "n000003");
        doc("n1", "Nahj al-Balāgha", "1", "1", "prayer wisdom", List.of());

        recreate(NARRATORS, java.nio.file.Files.readString(java.nio.file.Path.of("scripts/search/narrators_mapping.json")));
        narrator("n000001", "زرارة بن أعين", "Zurara ibn A'yan", "zurara", null);
        narrator("n000002", "حماد بن عيسى", "Hammad ibn Isa", "hammad", null);
        narrator("n000003", "محمد بن يحيى", "Muhammad ibn Yahya", "m-yahya", null);
        narrator("n000004", "زرارة (قديم)", "Zurara, merged", "zurara-old", "n000001");
        narrator("n000005", "بلا سند", "In no chain", "none", null);
        // each test gets a fresh index, and the catalog must see this one
        catalog.books();
    }

    private void recreate(String index, String body) throws Exception {
        if (client.indices().exists(ExistsRequest.of(e -> e.index(index))).value()) {
            client.indices().delete(DeleteIndexRequest.of(b -> b.index(index)));
        }
        client.indices().create(CreateIndexRequest.of(b -> b.index(index).withJson(new StringReader(body))));
    }

    private void doc(String id, String book, String volume, String number, String english,
            List<String> tags, String... chain) throws Exception {
        StringBuilder links = new StringBuilder();
        for (String p : chain) {
            links.append(links.length() == 0 ? "" : ",").append("{\"p\":\"").append(p).append("\"}");
        }
        String tagJson = tags.stream().map(t -> "\"" + t + "\"").reduce((a, b) -> a + "," + b).orElse("");
        String json = "{\"book\":\"" + book + "\",\"volume\":\"" + volume + "\",\"number\":\"" + number
                + "\",\"chapter\":\"Chapter\",\"english\":\"" + english + "\",\"arabic\":\"نص\","
                + "\"topic_tags\":[" + tagJson + "],\"chain_links\":[" + links + "]}";
        client.index(i -> i.index(INDEX).id(id).withJson(new StringReader(json)).refresh(Refresh.True));
    }

    private void narrator(String id, String ar, String en, String slug, String movedTo) throws Exception {
        String json = "{\"person_id\":\"" + id + "\",\"display_ar\":\"" + ar + "\",\"display_en\":\"" + en
                + "\",\"slug\":\"" + slug + "\"" + (movedTo == null ? "" : ",\"moved_to\":\"" + movedTo + "\"") + "}";
        client.index(i -> i.index(NARRATORS).id(id).withJson(new StringReader(json)).refresh(Refresh.True));
    }
}
