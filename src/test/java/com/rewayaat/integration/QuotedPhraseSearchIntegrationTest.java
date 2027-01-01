package com.rewayaat.integration;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;

import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.IndexRequest;
import co.elastic.clients.elasticsearch.indices.CreateIndexRequest;
import co.elastic.clients.elasticsearch.indices.DeleteIndexRequest;
import co.elastic.clients.elasticsearch.indices.ExistsRequest;

import java.io.StringReader;
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * A narration quoted word for word is found, however its book spaces «و» and however many
 * salutations it prints. Built on the production mapping, whose Arabic analyzer is what
 * keeps a «و» set apart as a word of its own.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class QuotedPhraseSearchIntegrationTest extends ElasticsearchTestSupport {

    private static final Path PRODUCTION_MAPPING = Path.of("scripts/search/v2_mapping.json");
    private static final ObjectMapper JSON = new ObjectMapper();

    @Autowired
    private TestRestTemplate restTemplate;

    @BeforeEach
    void buildOnTheProductionMapping() throws Exception {
        if (client.indices().exists(ExistsRequest.of(e -> e.index(INDEX))).value()) {
            client.indices().delete(DeleteIndexRequest.of(b -> b.index(INDEX)));
        }
        String mapping = Files.readString(PRODUCTION_MAPPING, StandardCharsets.UTF_8);
        client.indices().create(CreateIndexRequest.of(b -> b.index(INDEX).withJson(new StringReader(mapping))));
        add("apart", "قال رسول الله حسين مني و أنا من حسين");
        add("joined", "وأما الحوادث الواقعة فارجعوا فيها إلى رواة حديثنا");
        add("salutations", "إن القرآن الذي جاء به جبرئيل ( عليه السلام ) إلى محمد "
                + "( صلى الله عليه وآله ) سبعة عشر ألف آية");
        add("patience", "الصبر رأس الإيمان");
        add("with-patience", "ضادوا الجزع بالصبر والصبر خير");
    }

    @Test
    @DisplayName("«و» joined or apart finds the narration printed the other way")
    void theSpacingOfWawDoesNotMatter() throws Exception {
        assertFinds("\"حسين مني وأنا من حسين\"", "apart");
        assertFinds("\"حسين مني و أنا من حسين\"", "apart");
        assertFinds("\"و أما الحوادث الواقعة\"", "joined");
        assertFinds("\"أما الحوادث الواقعة\"", "joined");
    }

    @Test
    @DisplayName("a quotation holding two salutations is found")
    void everySalutationIsStretchedOver() throws Exception {
        assertFinds("\"جاء به جبرئيل عليه السلام إلى محمد صلى الله عليه وآله سبعة عشر\"", "salutations");
        assertFinds("\"جاء به جبرئيل (ع) إلى محمد (ص) سبعة عشر\"", "salutations");
    }

    @Test
    @DisplayName("one quoted word finds that word and no other form of it")
    void oneQuotedWordStaysExact() throws Exception {
        assertFinds("\"الصبر\"", "patience");
        assertFinds("\"بالصبر\"", "with-patience");
    }

    @Test
    @DisplayName("words that are not together are still not a phrase")
    void otherWordsAreNotFound() throws Exception {
        assertEquals(0, search("\"حسين مني وأنا من علي\"").path("totalResultSetSize").asInt());
    }

    @Test
    @DisplayName("the words found are highlighted in either spelling and either mode")
    void theMatchIsHighlighted() throws Exception {
        for (String mode : new String[]{"flexible", "precise"}) {
            String body = search("\"حسين مني وأنا من حسين\"", mode).toString();
            assertTrue(body.contains("class=\\\"highlight\\\""), mode + ": " + body);
        }
    }

    private void add(String id, String arabic) throws Exception {
        String doc = JSON.writeValueAsString(java.util.Map.of("book", "Al-Kāfi", "number", "1", "volume", "1",
                "chapter", "One", "english", "text", "arabic", arabic));
        client.index(IndexRequest.of(b -> b.index(INDEX).id(id)
                .withJson(new StringReader(doc)).refresh(Refresh.True)));
    }

    private void assertFinds(String query, String id) throws Exception {
        for (String mode : new String[]{"flexible", "precise"}) {
            JsonNode body = search(query, mode);
            assertEquals(1, body.path("totalResultSetSize").asInt(), mode + " " + query);
            assertTrue(body.toString().contains("\"" + id + "\""), body.toString());
        }
    }

    private JsonNode search(String query) throws Exception {
        return search(query, "flexible");
    }

    private JsonNode search(String query, String mode) throws Exception {
        URI uri = URI.create(restTemplate.getRootUri() + "/v1/narrations?page=1&match_mode=" + mode + "&q="
                + URLEncoder.encode(query, StandardCharsets.UTF_8));
        String body = restTemplate.getForObject(uri, String.class);
        assertNotNull(body, "the search endpoint returned nothing for: " + query);
        return JSON.readTree(body);
    }

    @Test
    @DisplayName("a quotation stretched over two salutations is highlighted too")
    void aStretchedMatchIsHighlighted() throws Exception {
        for (String mode : new String[]{"flexible", "precise"}) {
            String body = search("\"به جبرئيل عليه السلام إلى محمد صلى الله عليه وآله سبعة\"", mode).toString();
            assertTrue(body.contains("class=\\\"highlight\\\""), mode + ": " + body);
        }
    }

    @Test
    @DisplayName("AND, OR and NOT do what they say, in either mode")
    void operatorsWork() throws Exception {
        for (String mode : new String[]{"flexible", "precise"}) {
            assertEquals(1, total("الصبر AND الإيمان", mode), mode);
            assertEquals(0, total("الصبر AND القرآن", mode), mode);
            assertEquals(2, total("الصبر OR القرآن", mode), mode);
            assertEquals(1, total("رسول NOT القرآن", mode), mode);
            assertEquals(0, total("الصبر NOT الإيمان", mode), mode);
            assertEquals(1, total("\"حسين مني وأنا\" AND رسول", mode), mode);
            assertEquals(5, total("book:\"Al-Kāfi\" AND text", mode), mode);
            assertTrue(search("الصبر OR القرآن", mode).toString().contains("class=\\\"highlight\\\""), mode);
        }
    }

    @Test
    @DisplayName("a salutation quoted alone finds only the narrations printing it")
    void aQuotedSalutationAlone() throws Exception {
        assertEquals(1, total("\"عليه السلام\"", "flexible"));
    }

    private int total(String query, String mode) throws Exception {
        return search(query, mode).path("totalResultSetSize").asInt(-1);
    }
}
