package com.rewayaat.integration;

import co.elastic.clients.elasticsearch._types.Refresh;
import com.fasterxml.jackson.databind.JsonNode;
import com.rewayaat.controllers.rest.NoteController;
import com.rewayaat.core.data.UserAccount;
import com.rewayaat.service.AuthService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.SpyBean;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Private notes against a real index: whose they are, and what a stale save does. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class PrivateNotesIntegrationTest extends ElasticsearchTestSupport {

    private static final String NOTES = "rewayaat_user_notes";
    private static final String HADITH = "Al-Kafi:1";

    @Autowired
    private TestRestTemplate rest;

    @SpyBean
    private AuthService auth;

    @BeforeEach
    void seed() throws Exception {
        if (client.indices().exists(e -> e.index(NOTES)).value()) {
            client.indices().delete(d -> d.index(NOTES));
        }
        client.index(i -> i.index(INDEX).id(HADITH).refresh(Refresh.True)
                .document(Map.of("book", "Al-Kāfi", "number", "1", "english", "text")));
        for (String name : List.of("ali", "zahra")) {
            UserAccount user = new UserAccount();
            user.setEmail(name + "@example.test");
            Mockito.doReturn(user).when(auth).authenticatedUser(name);
        }
    }

    @Test
    void nobodySignedOutGetsAnything() {
        assertEquals(401, call(null, HttpMethod.POST, "/lookup", Map.of("hadithIds", List.of(HADITH)))
                .getStatusCode().value());
        assertEquals(401, save(null, "x", "").getStatusCode().value());
        assertEquals(401, call(null, HttpMethod.POST, "/preview", Map.of("body", "x")).getStatusCode().value());
        assertEquals(401, call(null, HttpMethod.DELETE, "?version=&hadith_id=" + HADITH, null).getStatusCode().value());
    }

    @Test
    void aLookupBeforeAnyNoteExistsIsEmpty() {
        assertEquals(0, lookup("ali").size());
    }

    @Test
    void aNoteIsItsOwnersAlone() {
        ResponseEntity<JsonNode> saved = save("ali", "**mine**", "");
        assertEquals(200, saved.getStatusCode().value(), String.valueOf(saved.getBody()));
        assertTrue(saved.getHeaders().getCacheControl().contains("no-store"));

        assertEquals("**mine**", lookup("ali").get(0).get("body").asText());
        assertTrue(lookup("ali").get(0).get("html").asText().contains("<strong>mine</strong>"));
        assertEquals(0, lookup("zahra").size(), "another reader can see the note");

        // The same narration, a different reader: a second note, not a conflict or an overwrite.
        assertEquals(200, save("zahra", "hers", "").getStatusCode().value());
        delete("zahra");
        assertEquals("**mine**", lookup("ali").get(0).get("body").asText());
    }

    /** The live site has one Elasticsearch server; a replica there can never be placed. */
    @Test
    void theIndexAsksForNoReplica() throws Exception {
        save("ali", "x", "");
        assertEquals("0", client.indices().getSettings(g -> g.index(NOTES)).get(NOTES)
                .settings().index().numberOfReplicas());
    }

    @Test
    void aStaleSaveIsRefusedAndShownWhatIsThere() {
        String first = save("ali", "one", "").getBody().at("/note/version").asText();
        String second = save("ali", "two", first).getBody().at("/note/version").asText();

        ResponseEntity<JsonNode> stale = save("ali", "three", first);
        assertEquals(409, stale.getStatusCode().value());
        assertEquals("two", stale.getBody().at("/current/body").asText());
        assertEquals(409, save("ali", "three", "").getStatusCode().value(), "create over an existing note");
        assertEquals("two", lookup("ali").get(0).get("body").asText());
        assertEquals(200, save("ali", "three", second).getStatusCode().value());
    }

    @Test
    void deletingLeavesNothingAndTwiceIsFine() {
        save("ali", "one", "");
        for (int i = 0; i < 2; i++) {
            assertEquals(200, delete("ali").getStatusCode().value());
        }
        assertEquals(0, lookup("ali").size());
    }

    @Test
    void highlightsAndTheNoteDoNotDisturbEachOther() {
        JsonNode first = highlight("ali", "te", List.of()).getBody().get("note");
        assertEquals("", first.get("body").asText());
        String id = first.at("/highlights/0/id").asText();

        // Written beside the highlight, from the version it left behind.
        assertEquals(200, save("ali", "a note", first.get("version").asText()).getStatusCode().value());
        assertEquals("te", lookup("ali").get(0).at("/highlights/0/quote").asText());
        assertEquals(0, lookup("zahra").size(), "another reader can see the highlight");

        // A wider one takes the place of the one it overlaps, and the note stays.
        JsonNode wider = highlight("ali", "text", List.of(id)).getBody().get("note");
        assertEquals(1, wider.get("highlights").size());
        assertEquals("a note", wider.get("body").asText());

        // Deleting the note leaves the highlight; removing that leaves nothing at all.
        delete("ali");
        assertEquals("text", lookup("ali").get(0).at("/highlights/0/quote").asText());
        call("ali", HttpMethod.DELETE, "/highlights?hadith_id=" + HADITH + "&id="
                + wider.at("/highlights/0/id").asText(), null);
        assertEquals(0, lookup("ali").size());
    }

    @Test
    void badHighlightsAreTurnedAway() {
        assertEquals(401, highlight(null, "text", List.of()).getStatusCode().value());
        assertEquals(400, highlight("ali", " ", List.of()).getStatusCode().value());
        assertEquals(400, highlight("ali", "x".repeat(60_001), List.of()).getStatusCode().value());
        assertEquals(404, call("ali", HttpMethod.POST, "/highlights",
                Map.of("hadithId", "No-Such:1", "quote", "x")).getStatusCode().value());
        assertEquals(0, lookup("ali").size());
    }

    @Test
    void badNotesAreTurnedAway() {
        assertEquals(400, save("ali", "  ", "").getStatusCode().value());
        assertEquals(400, save("ali", "x".repeat(20_001), "").getStatusCode().value());
        Map<String, Object> body = Map.of("hadithId", "No-Such:1", "body", "x");
        assertEquals(404, call("ali", HttpMethod.PUT, "", body).getStatusCode().value());
    }

    @Test
    void aPageOpenedForAnotherReaderCanDoNothing() {
        save("zahra", "hers", "");
        String version = lookup("zahra").get(0).get("version").asText();
        // Ali's tab, after Zahra signed in: her cookie, his page.
        for (String page : Arrays.asList("ali%40example.test", null)) {
            HttpHeaders headers = cookie("zahra");
            headers.remove(NoteController.READER_HEADER);
            if (page != null) {
                headers.add(NoteController.READER_HEADER, page);
            }
            Map<String, Object> written = Map.of("hadithId", HADITH, "body", "his", "version", version);
            for (ResponseEntity<JsonNode> answer : List.of(
                    send(headers, HttpMethod.PUT, "", written),
                    send(headers, HttpMethod.POST, "/lookup", Map.of("hadithIds", List.of(HADITH))),
                    send(headers, HttpMethod.POST, "/highlights", Map.of("hadithId", HADITH, "quote", "text")),
                    send(headers, HttpMethod.DELETE, "?version=" + version + "&hadith_id=" + HADITH, null))) {
                assertEquals(403, answer.getStatusCode().value());
                assertFalse(String.valueOf(answer.getBody()).contains("hers"));
            }
        }
        assertEquals("hers", lookup("zahra").get(0).get("body").asText());
        assertEquals(0, lookup("zahra").get(0).get("highlights").size());
    }

    @Test
    void whoIsSignedInIsNeverCached() {
        for (String session : Arrays.asList("ali", null)) {
            assertEquals("no-store", rest.exchange("/v1/auth/me", HttpMethod.GET, new HttpEntity<>(cookie(session)),
                    JsonNode.class).getHeaders().getCacheControl());
        }
    }

    @Test
    void aStaleDeleteIsRefused() {
        String first = save("ali", "one", "").getBody().at("/note/version").asText();
        save("ali", "one and much more", first);
        ResponseEntity<JsonNode> stale = call("ali", HttpMethod.DELETE,
                "?version=" + first + "&hadith_id=" + HADITH, null);
        assertEquals(409, stale.getStatusCode().value());
        assertEquals("one and much more", stale.getBody().at("/current/body").asText());
        assertEquals("one and much more", lookup("ali").get(0).get("body").asText());
    }

    @Test
    void aBodyThatIsNotJsonIsTheCallersMistake() {
        HttpHeaders headers = cookie("ali");
        headers.setContentType(MediaType.APPLICATION_JSON);
        assertEquals(400, send(headers, HttpMethod.PUT, "", "{\"hadithId\":").getStatusCode().value());
        headers.setContentType(MediaType.TEXT_PLAIN);
        assertEquals(415, send(headers, HttpMethod.PUT, "", "x").getStatusCode().value());
    }

    @Test
    void theNoteNeverReachesThePublicPage() {
        save("ali", "a-very-private-phrase", "");
        HttpHeaders headers = cookie("ali");
        String html = rest.exchange("/hadith/" + HADITH, HttpMethod.GET,
                new HttpEntity<>(headers), String.class).getBody();
        assertTrue(html != null && html.contains("data-my-note=\"" + HADITH + "\""), "no mount on the page");
        assertFalse(html.contains("a-very-private-phrase"));
    }

    private JsonNode lookup(String session) {
        return call(session, HttpMethod.POST, "/lookup", Map.of("hadithIds", List.of(HADITH, "Al-Kafi:2")))
                .getBody().get("notes");
    }

    private ResponseEntity<JsonNode> highlight(String session, String quote, List<String> replaces) {
        return call(session, HttpMethod.POST, "/highlights",
                Map.of("hadithId", HADITH, "quote", quote, "prefix", "", "suffix", "", "replaces", replaces));
    }

    private ResponseEntity<JsonNode> save(String session, String body, String version) {
        Map<String, Object> payload = new HashMap<>();
        payload.put("hadithId", HADITH);
        payload.put("body", body);
        payload.put("version", version);
        return call(session, HttpMethod.PUT, "", payload);
    }

    private ResponseEntity<JsonNode> call(String session, HttpMethod method, String path, Object body) {
        return send(cookie(session), method, path, body);
    }

    private ResponseEntity<JsonNode> send(HttpHeaders headers, HttpMethod method, String path, Object body) {
        return rest.exchange("/v1/notes" + path, method, new HttpEntity<>(body, headers), JsonNode.class);
    }

    /** As the page does it: the version it is showing, or none when there is nothing. */
    private ResponseEntity<JsonNode> delete(String session) {
        JsonNode found = lookup(session);
        return call(session, HttpMethod.DELETE, "?hadith_id=" + HADITH + "&version="
                + (found.isEmpty() ? "" : found.get(0).get("version").asText()), null);
    }

    private static HttpHeaders cookie(String session) {
        HttpHeaders headers = new HttpHeaders();
        if (session != null) {
            headers.add(HttpHeaders.COOKIE, AuthService.AUTH_COOKIE + "=" + session);
            headers.add(NoteController.READER_HEADER, session + "%40example.test");
        }
        return headers;
    }
}
