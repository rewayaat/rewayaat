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

    /** A narrator document with every field the page and the name lookup read. */
    private void narrator(String id, String ar, String en, String slug, String movedTo) throws Exception {
        narrator(id, ar, en, slug, movedTo, java.util.Map.of());
    }

    /** The same, with fields a test needs set otherwise laid over the defaults. */
    protected void narrator(String id, String ar, String en, String slug, String movedTo,
                            java.util.Map<String, Object> overrides) throws Exception {
        java.util.Map<String, Object> doc = new java.util.LinkedHashMap<>();
        doc.put("person_id", id);
        doc.put("display_ar", ar);
        doc.put("display_en", en);
        doc.put("display_en_made", false);
        doc.put("slug", slug);
        doc.put("kind", "narrator");
        doc.put("names_ar", List.of(ar));
        doc.put("headings_ar", List.of(ar));
        doc.put("search_ar", List.of(ar));
        doc.put("normalized_ar", List.of(ar));
        doc.put("names_en", List.of());
        doc.put("names_group_ar", List.of());
        doc.put("names_group_en", List.of());
        doc.put("normalized_en", List.of());
        doc.put("kunyahs_ar", List.of());
        doc.put("titles", List.of());
        doc.put("nisbas_ar", List.of());
        doc.put("nisbas_en", List.of());
        doc.put("books", List.of("tusi"));
        doc.put("entry_count", 1);
        doc.put("entries", List.of());
        doc.put("verdicts", List.of());
        doc.put("where_books_stand", List.of());
        doc.put("reported_without_a_passage", List.of());
        doc.put("for_him", List.of());
        doc.put("against_him", List.of());
        doc.put("for_him_ar", List.of());
        doc.put("against_him_ar", List.of());
        doc.put("standing", "unstated");
        doc.put("standing_rests_on", "");
        doc.put("said_by", List.of());
        java.util.Map<String, Object> life = new java.util.LinkedHashMap<>();
        for (String key : List.of("city", "city_ar", "died", "died_ar", "city_reported", "city_reported_ar",
                "died_reported", "died_reported_ar")) {
            life.put(key, null);
        }
        life.put("imams", List.of());
        life.put("imams_ar", List.of());
        life.put("no_imam", true);
        life.put("no_imam_books", List.of());
        life.put("no_imam_books_ar", List.of());
        doc.put("life", life);
        doc.put("blurb", en);
        doc.put("blurb_ar", ar);
        doc.put("generations", List.of());
        doc.put("imam_ordinals", List.of());
        doc.put("cities_or_tribes", List.of());
        doc.put("death_years", List.of());
        doc.put("unsaid_from", List.of());
        doc.put("unsaid_to", List.of());
        doc.put("chain_from", List.of());
        doc.put("chain_to", List.of());
        doc.put("imams_from", List.of());
        doc.put("imams_to", List.of());
        doc.put("teacher_count", 0);
        doc.put("student_count", 0);
        doc.put("chain_only_count", 0);
        doc.put("mention_count", 1);
        doc.put("holds_entry", true);
        doc.put("chain_count", 2);
        doc.put("sect_flags", List.of());
        doc.put("also_named", java.util.Map.of("names", List.of(), "variant", List.of(), "conjecture", List.of()));
        if (movedTo != null) {
            doc.put("moved_to", movedTo);
        }
        doc.putAll(overrides);
        String json = new com.fasterxml.jackson.databind.ObjectMapper().writeValueAsString(doc);
        client.index(i -> i.index(NARRATORS).id(id).withJson(new StringReader(json)).refresh(Refresh.True));
    }
}
