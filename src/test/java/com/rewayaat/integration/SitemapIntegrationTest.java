package com.rewayaat.integration;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rewayaat.config.ESClientProvider;
import com.rewayaat.controllers.SitemapController;
import com.rewayaat.service.PageLocale;

import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import co.elastic.clients.elasticsearch.core.bulk.BulkOperation;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;

/**
 * Covers the ways the hadith sitemap has silently gone missing: a search failure that
 * emitted a well-formed but empty urlset, and a page count derived from a total that
 * Elasticsearch caps at 10,000. Both were fixed without tests; these pin the behaviour
 * so the next rewrite of the controller cannot quietly reintroduce either one.
 */
// Every scheduling duration is zero so these tests see the behaviour the controller had
// before the quiet start, the staggered expiry and the failure back-off: invalidateCache()
// followed by a request builds the list at once. SitemapQuietStartIntegrationTest covers the
// non-zero case.
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = {
        "rewayaat.sitemap.first-scan-delay=PT0S",
        "rewayaat.sitemap.first-scan-jitter=PT0S",
        "rewayaat.sitemap.rescan-jitter=PT0S",
        "rewayaat.sitemap.retry-after-failure=PT0S"
})
class SitemapIntegrationTest extends ElasticsearchTestSupport {

    private static final String BASE_URL = "https://rewayaat.info";
    private static final int PAGE_SIZE = 10000;
    private static final int BULK_BATCH_SIZE = 2000;
    private static final long VISIBILITY_TIMEOUT_MS = 30000L;
    private static final String MISSING_INDEX = "rewayaat_index_that_does_not_exist";
    /** A port in the IANA ephemeral range that nothing in the test JVM binds. */
    private static final int DEAD_PORT = 59999;

    private static final Pattern LOC = Pattern.compile("<loc>(.*?)</loc>");

    @Autowired
    private TestRestTemplate restTemplate;

    @Autowired
    private SitemapController sitemapController;

    /**
     * The controller memoises the id list for hours, so without this every test after
     * the first would be served the previous test's index contents.
     */
    @BeforeEach
    void clearSitemapCache() {
        sitemapController.invalidateCache();
    }

    @Test
    void hadithSitemap_listsIndexedHadith() throws Exception {
        indexDoc("Al-Kafi-Volume-2-Kulayni:391", "{\"english\":\"hello world\"}");
        indexDoc("Uyun-akhbar-al-Rida-Volume-1-Saduq:145", "{\"english\":\"hello there\"}");
        indexDoc("Nahj-al-Balagha-Sharif-al-Radi:1", "{\"english\":\"help needed\"}");

        ResponseEntity<String> response = restTemplate.getForEntity("/sitemap-hadith-1.xml", String.class);
        assertEquals(HttpStatus.OK, response.getStatusCode());

        List<String> locs = locations(response.getBody());
        assertEquals(3, locs.size(), () -> "Expected one <loc> per indexed hadith, got: " + locs);
        assertTrue(locs.contains(BASE_URL + "/hadith/Al-Kafi-Volume-2-Kulayni:391"), () -> "Missing hadith URL in " + locs);
        assertTrue(locs.contains(BASE_URL + "/hadith/Uyun-akhbar-al-Rida-Volume-1-Saduq:145"), () -> "Missing hadith URL in " + locs);
        assertTrue(locs.contains(BASE_URL + "/hadith/Nahj-al-Balagha-Sharif-al-Radi:1"), () -> "Missing hadith URL in " + locs);
    }

    @Test
    void sitemapIndex_countsHadithPagesBeyondTheTenThousandHitCap() throws Exception {
        int total = PAGE_SIZE + 1;
        bulkIndexStubs(total);

        ResponseEntity<String> response = restTemplate.getForEntity("/sitemap.xml", String.class);
        assertEquals(HttpStatus.OK, response.getStatusCode());

        List<String> locs = locations(response.getBody());
        assertTrue(locs.contains(BASE_URL + "/sitemap-static.xml"), () -> "Static sitemap missing from index: " + locs);

        List<String> hadithSitemaps = new ArrayList<>();
        for (String loc : locs) {
            if (loc.contains("/sitemap-hadith-")) {
                hadithSitemaps.add(loc);
            }
        }
        // 10,001 documents span two pages. Deriving the count from hits().total() without
        // track_total_hits caps it at 10,000 and advertises a single page, hiding the
        // overflow; deriving it from a capped search window does the same.
        assertEquals(2, hadithSitemaps.size(), () -> "Expected two hadith sitemap pages, got: " + hadithSitemaps);
        assertTrue(hadithSitemaps.contains(BASE_URL + "/sitemap-hadith-1.xml"), () -> "Missing page 1 in " + hadithSitemaps);
        assertTrue(hadithSitemaps.contains(BASE_URL + "/sitemap-hadith-2.xml"), () -> "Missing page 2 in " + hadithSitemaps);
    }

    @Test
    void hadithSitemap_pagesThroughEveryDocumentWithoutDuplicates() throws Exception {
        int total = PAGE_SIZE + 1;
        bulkIndexStubs(total);

        List<String> firstPage = locations(okBody("/sitemap-hadith-1.xml"));
        List<String> secondPage = locations(okBody("/sitemap-hadith-2.xml"));

        assertEquals(PAGE_SIZE, firstPage.size(), "First sitemap page should be full");
        assertEquals(total - PAGE_SIZE, secondPage.size(), "Second sitemap page should hold the remainder");

        Set<String> unique = new HashSet<>(firstPage);
        unique.addAll(secondPage);
        assertEquals(total, unique.size(), "Every indexed hadith should appear exactly once across the pages");
        for (String loc : unique) {
            assertTrue(loc.startsWith(BASE_URL + "/hadith/"), () -> "Unexpected sitemap URL: " + loc);
        }
    }

    /**
     * The narrator and book filters are a tool, not a landing page (issue #170, AC-C5): the
     * indexable pages for the same lists are the narrator's own page and the book's. None of
     * the sitemaps may carry a filter URL on the search page.
     */
    @Test
    void noSitemapListsAFilterUrl() throws Exception {
        bulkIndexStubs(3);
        for (String path : List.of("/sitemap.xml", "/sitemap-static.xml", "/sitemap-books.xml",
                "/sitemap-hadith-1.xml", "/sitemap-narrators-1.xml")) {
            ResponseEntity<String> response = restTemplate.getForEntity(path, String.class);
            String body = response.getBody() == null ? "" : response.getBody();
            assertFalse(body.contains("narrator="), () -> path + " lists a narrator filter URL");
            assertFalse(body.contains("book="), () -> path + " lists a book filter URL");
            assertFalse(body.contains("topic_tags="), () -> path + " lists a topic filter URL");
        }
    }

    @Test
    void staticSitemap_doesNotDependOnElasticsearch() {
        withMissingIndex(() -> {
            ResponseEntity<String> response = restTemplate.getForEntity("/sitemap-static.xml", String.class);
            assertEquals(HttpStatus.OK, response.getStatusCode());
            List<String> locs = locations(response.getBody());
            assertTrue(locs.contains(BASE_URL + "/"), () -> "Missing home page URL in " + locs);
            assertTrue(locs.contains(BASE_URL + "/search_tips.html"), () -> "Missing search tips URL in " + locs);
        });
    }

    @Test
    void hadithSitemap_failsLoudlyWhenElasticsearchIsUnavailable() {
        withMissingIndex(() -> {
            // A well-formed empty urlset served with 200 looks healthy to crawlers and to
            // monitoring, which is exactly how the empty sitemap went unnoticed.
            ResponseEntity<String> response = restTemplate.getForEntity("/sitemap-hadith-1.xml", String.class);
            assertEquals(HttpStatus.INTERNAL_SERVER_ERROR, response.getStatusCode());
        });
    }

    @Test
    void sitemapIndex_failsLoudlyWhenElasticsearchIsUnavailable() {
        withMissingIndex(() -> {
            ResponseEntity<String> response = restTemplate.getForEntity("/sitemap.xml", String.class);
            assertEquals(HttpStatus.INTERNAL_SERVER_ERROR, response.getStatusCode());
        });
    }

    @Test
    void sitemapIndex_failsLoudlyWhenElasticsearchIsUnreachable() {
        // A missing index fails with a runtime exception, which Spring turns into a 500
        // on its own. A connection failure surfaces as an IOException, which the counter
        // used to swallow into a total of zero -- still advertising page 1, which then
        // 500s. Only this path distinguishes the two.
        withUnreachableElasticsearch(() -> {
            ResponseEntity<String> response = restTemplate.getForEntity("/sitemap.xml", String.class);
            assertEquals(HttpStatus.INTERNAL_SERVER_ERROR, response.getStatusCode());
        });
    }

    @Test
    void staleList_isServedAtOnceAndRefreshedBehindTheRequest() throws Exception {
        indexDoc("Al-Kafi-Volume-2-Kulayni:391", "{\"english\":\"hello world\"}");
        indexDoc("Al-Kafi-Volume-2-Kulayni:392", "{\"english\":\"hello there\"}");
        assertEquals(2, locations(okBody("/sitemap-hadith-1.xml")).size());

        // The rescan takes minutes in production. A request that finds the list stale
        // must not be the one that waits for it, nor fail because the rescan would fail.
        sitemapController.expireCache();
        withUnreachableElasticsearch(() -> {
            assertEquals(2, locations(okBody("/sitemap-hadith-1.xml")).size());
            assertEquals(HttpStatus.OK, restTemplate.getForEntity("/sitemap.xml", String.class).getStatusCode());
        });

        indexDoc("Al-Kafi-Volume-2-Kulayni:393", "{\"english\":\"help needed\"}");
        sitemapController.expireCache();
        long deadline = System.currentTimeMillis() + VISIBILITY_TIMEOUT_MS;
        int seen = locations(okBody("/sitemap-hadith-1.xml")).size();
        while (seen != 3 && System.currentTimeMillis() < deadline) {
            Thread.sleep(100);
            seen = locations(okBody("/sitemap-hadith-1.xml")).size();
        }
        assertEquals(3, seen, "The background rescan should have replaced the stale list");
    }

    @Test
    void expiredList_isRescannedEvenWhileAnEarlierScanHangs() throws Exception {
        indexDoc("Al-Kafi-Volume-2-Kulayni:391", "{\"english\":\"hello world\"}");
        assertEquals(1, locations(okBody("/sitemap-hadith-1.xml")).size());

        // Closing the client just as a request starts can leave that request hanging for
        // good. Scans are single-flight, so a hung one used to block every rescan after it.
        try (ServerSocket silent = new ServerSocket(0)) {
            silent.setSoTimeout(10000);
            withElasticsearchPort(silent.getLocalPort(), () -> {
                sitemapController.expireCache();
                assertEquals(1, locations(okBody("/sitemap-hadith-1.xml")).size());
                try (Socket hungScan = silent.accept()) {
                    sitemapController.expireCache();
                    assertEquals(1, locations(okBody("/sitemap-hadith-1.xml")).size());
                    silent.accept().close();
                } catch (SocketTimeoutException e) {
                    fail("The hung scan should not stop the expired list from being rescanned");
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                }
            });
        }
    }

    @Test
    void coldPod_answers503RatherThanHoldingTheCrawler() throws Exception {
        // Accepts connections and never answers, like an Elasticsearch busy with a scan
        // that takes minutes. The kernel completes the handshake from the backlog.
        try (ServerSocket silent = new ServerSocket(0)) {
            System.setProperty("ELASTIC_PORT", String.valueOf(silent.getLocalPort()));
            ESClientProvider.resetSharedClient();
            try {
                // Not restTemplate: its Apache client honours Retry-After itself and would
                // sleep the full ten minutes before handing the 503 back.
                HttpClient plain = HttpClient.newHttpClient();
                HttpRequest request = HttpRequest.newBuilder(
                        URI.create(restTemplate.getRootUri() + "/sitemap-hadith-1.xml")).build();
                long startedAt = System.currentTimeMillis();
                HttpResponse<String> response = plain.send(request, HttpResponse.BodyHandlers.ofString());
                long tookMs = System.currentTimeMillis() - startedAt;
                assertEquals(HttpStatus.SERVICE_UNAVAILABLE.value(), response.statusCode());
                assertTrue(response.headers().firstValue("Retry-After").isPresent(), "A 503 should say when to come back");
                assertTrue(tookMs < 20000, () -> "The crawler was held for " + tookMs + "ms");
            } finally {
                System.setProperty("ELASTIC_PORT", String.valueOf(elasticPort));
                ESClientProvider.resetSharedClient();
            }
        }
    }

    private String okBody(String path) {
        ResponseEntity<String> response = restTemplate.getForEntity(path, String.class);
        assertEquals(HttpStatus.OK, response.getStatusCode(), () -> path + " should be served");
        return response.getBody();
    }

    private List<String> locations(String xml) {
        assertNotNull(xml, "Sitemap body should not be null");
        List<String> locs = new ArrayList<>();
        Matcher matcher = LOC.matcher(xml);
        while (matcher.find()) {
            locs.add(matcher.group(1));
        }
        return locs;
    }

    /** Points the controller at an index that does not exist, so every search fails. */
    private void withMissingIndex(Runnable body) {
        System.setProperty("REWAYAAT_INDEX", MISSING_INDEX);
        ESClientProvider.resetIndex();
        try {
            body.run();
        } finally {
            System.setProperty("REWAYAAT_INDEX", INDEX);
            ESClientProvider.resetIndex();
        }
    }

    /** Points the shared client at a port nothing is listening on, so every call fails with an IOException. */
    private void withUnreachableElasticsearch(Runnable body) {
        withElasticsearchPort(DEAD_PORT, body);
    }

    private void withElasticsearchPort(int port, Runnable body) {
        System.setProperty("ELASTIC_PORT", String.valueOf(port));
        ESClientProvider.resetSharedClient();
        try {
            body.run();
        } finally {
            System.setProperty("ELASTIC_PORT", String.valueOf(elasticPort));
            ESClientProvider.resetSharedClient();
        }
    }

    private void indexDoc(String id, String json) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        Map<String, Object> doc = mapper.readValue(json, new TypeReference<Map<String, Object>>() {
        });
        client.index(i -> i.index(INDEX).id(id).document(doc).refresh(Refresh.True));
    }

    private void bulkIndexStubs(int count) throws Exception {
        for (int start = 0; start < count; start += BULK_BATCH_SIZE) {
            int end = Math.min(start + BULK_BATCH_SIZE, count);
            List<BulkOperation> operations = new ArrayList<>();
            for (int i = start; i < end; i++) {
                String id = "stub-hadith-" + i;
                Map<String, Object> doc = Map.of("english", "stub narration " + i);
                operations.add(BulkOperation.of(op -> op.index(idx -> idx.index(INDEX).id(id).document(doc))));
            }
            BulkResponse response = client.bulk(b -> b.index(INDEX).operations(operations));
            assertFalse(response.errors(), "Bulk indexing of sitemap stubs reported errors");
        }
        client.indices().refresh(r -> r.index(INDEX));
        awaitVisible(count);
    }

    /** Waits for the freshly bulk-indexed stubs to become searchable before the sitemap is requested. */
    private void awaitVisible(int expected) throws Exception {
        long deadline = System.currentTimeMillis() + VISIBILITY_TIMEOUT_MS;
        long indexed = 0;
        while (System.currentTimeMillis() < deadline) {
            indexed = client.count(c -> c.index(INDEX)).count();
            if (indexed == expected) {
                return;
            }
            Thread.sleep(100);
            client.indices().refresh(r -> r.index(INDEX));
        }
        final long lastSeen = indexed;
        assertEquals(expected, lastSeen, "Seeded documents never became searchable");
    }

    @Test
    void staticSitemapPairsEachPageWithItsArabicVersion() {
        ResponseEntity<String> response = restTemplate.getForEntity("/sitemap-static.xml", String.class);
        assertEquals(HttpStatus.OK, response.getStatusCode());
        String xml = response.getBody();
        assertNotNull(xml);

        assertTrue(xml.contains("xmlns:xhtml=\"http://www.w3.org/1999/xhtml\""),
                "hreflang annotations need the xhtml namespace declared or the file will not parse");

        List<String> locations = locations(xml);
        assertTrue(locations.contains(BASE_URL + "/"), "the English home page is still listed");
        assertTrue(locations.contains(BASE_URL + "/ar/"), "the Arabic home page is listed too");
        assertTrue(locations.contains(BASE_URL + "/ar/books"), locations.toString());

        // A page with no Arabic version gets one entry and no annotation, rather than an
        // alternate pointing at a URL that 404s. Asked of PageLocale rather than of a
        // named example: /search_tips.html was the example, and when it gained an Arabic
        // version the assertion became a statement that the new page must not be listed.
        assertTrue(locations.contains(BASE_URL + "/search_tips.html"));
        for (String loc : locations) {
            if (loc.startsWith(BASE_URL + "/ar")) {
                continue;
            }
            String path = loc.substring(BASE_URL.length());
            boolean listedInArabic = locations.contains(PageLocale.ARABIC.urlFor(path));
            assertEquals(PageLocale.hasArabicVersion(path), listedInArabic,
                    path + ": the sitemap and PageLocale disagree about whether this page "
                            + "exists in Arabic. A listed URL that 404s is worse than an "
                            + "unlisted one.");
        }
    }

    @Test
    void everyAnnotatedPageIsNamedBackByItsAlternate() {
        // hreflang is only honoured when it is reciprocal. Emitting the pair from one
        // place is what makes that true here, so this is the assertion that the pair
        // cannot drift: every href that appears as an alternate must itself be a <loc>.
        ResponseEntity<String> response = restTemplate.getForEntity("/sitemap-static.xml", String.class);
        String xml = response.getBody();
        assertNotNull(xml);

        Set<String> located = new HashSet<>(locations(xml));
        Matcher alternate = Pattern.compile("hreflang=\"([^\"]+)\" href=\"([^\"]+)\"").matcher(xml);
        int seen = 0;
        while (alternate.find()) {
            seen++;
            assertTrue(located.contains(alternate.group(2)),
                    "alternate " + alternate.group(2) + " is not listed as a page of its own");
        }
        assertTrue(seen > 0, "expected the static sitemap to carry hreflang annotations");
    }

    /**
     * A page that exists in Arabic and is allowed into the index is in a sitemap.
     *
     * <p>The static sitemap is written by hand, one {@code appendLocalisedUrl} per page,
     * and the failure mode of a hand-written list is omission: nothing breaks, no test
     * fails, the page simply never appears. {@code /privacy} was missing that way — both
     * halves of it, from every sitemap, for as long as the Arabic site has existed.
     *
     * <p>So the list is checked against the other place that already knows which pages
     * have an Arabic version. {@link com.rewayaat.service.PageLocale#hasArabicVersion}
     * names them, a few by exact path and the rest by prefix; the exact ones are the
     * static pages and are read out of its source here. Two exclusions, both deliberate
     * and both declared elsewhere rather than repeated: a path carrying
     * {@code X-Robots-Tag: noindex} is not a sitemap candidate, and the narration pages
     * are a prefix rather than an exact path, so they never enter this list at all.
     */
    @Test
    void everyIndexableArabicStaticPageIsListed() throws IOException {
        Set<String> declared = arabicCapableExactPaths();
        assertFalse(declared.isEmpty(),
                "no exact paths were read out of PageLocale, so this checked nothing");

        Set<String> noindex = noindexPaths();
        Set<String> located = new HashSet<>(locations(
                restTemplate.getForEntity("/sitemap-static.xml", String.class).getBody()));

        List<String> missing = new ArrayList<>();
        for (String path : declared) {
            if (noindex.contains(path)) {
                continue;
            }
            if (!located.contains(BASE_URL + path) || !located.contains(BASE_URL + "/ar" + path)) {
                missing.add(path);
            }
        }

        assertTrue(missing.isEmpty(),
                "these pages exist in both languages and are indexable, but one or both "
                        + "halves are in no sitemap: " + missing
                        + "\nAdd an appendLocalisedUrl for each in SitemapController, or "
                        + "give it a noindex directive if it is not meant to be found.");
    }

    /** The {@code strippedPath.equals("…")} branches of {@code PageLocale}. */
    private static Set<String> arabicCapableExactPaths() throws IOException {
        String source = Files.readString(
                Path.of("src/main/java/com/rewayaat/service/PageLocale.java"), StandardCharsets.UTF_8);
        int from = source.indexOf("public static boolean hasArabicVersion");
        assertTrue(from > 0, "hasArabicVersion has been renamed; this test needs updating");
        String body = source.substring(from, source.indexOf("\n    }", from));

        Set<String> paths = new LinkedHashSet<>();
        Matcher exact = Pattern.compile("strippedPath\\.equals\\(\"([^\"]+)\"\\)").matcher(body);
        while (exact.find()) {
            paths.add(exact.group(1));
        }
        return paths;
    }

    /** The paths {@code CrawlerDirectivesConfig} keeps out of the index. */
    private static Set<String> noindexPaths() throws IOException {
        String source = Files.readString(
                Path.of("src/main/java/com/rewayaat/config/CrawlerDirectivesConfig.java"),
                StandardCharsets.UTF_8);
        Matcher list = Pattern.compile("NOINDEX_PATHS = List\\.of\\(([^)]*)\\)").matcher(source);
        assertTrue(list.find(), "NOINDEX_PATHS has moved; this test needs updating");

        Set<String> paths = new LinkedHashSet<>();
        Matcher entry = Pattern.compile("\"([^\"]+)\"").matcher(list.group(1));
        while (entry.find()) {
            paths.add(entry.group(1));
        }
        return paths;
    }
}
