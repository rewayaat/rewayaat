package com.rewayaat.integration;

import com.rewayaat.controllers.SitemapController;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * What a search engine can read of a narrator.
 *
 * <p>robots.txt disallows every narrator URL with a query, so the notices that lived at
 * {@code ?tab=books} and the teachers and students at {@code ?tab=chains} were invisible to
 * every crawler. The notices are on the man's own page now and his teachers and students
 * have a path; these pin both, and the title and description a search result shows.
 */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class NarratorPageIndexingIntegrationTest extends SearchFacetsSeed {

    /** A man no other test reads, so the narrator cache cannot hand back another's copy. */
    private static final String ID = "n000006";
    private static final String PAGE = "/narrator/" + ID + "/hisham";
    private static final String TEACHERS = PAGE + "/teachers-and-students";
    private static final String NOTICE = "هشام بن سالم الجواليقي مولى بشر بن مروان ثقة ثقة";
    private static final String BLURB = "Hisham ibn Salim kept company with al-Sadiq and al-Kazim. "
            + "Rijal al-Najashi holds him reliable.";

    @Autowired
    private TestRestTemplate rest;

    @Autowired
    private SitemapController sitemap;

    @BeforeEach
    void seedOneNarratorTheBooksSaySomethingAbout() throws Exception {
        Map<String, Object> entry = new java.util.LinkedHashMap<>();
        entry.put("book", "najashi");
        entry.put("book_title", "Rijāl al-Najāshī");
        entry.put("book_author", "Aḥmad b. ʿAlī al-Najāshī (d. 450)");
        entry.put("page_first", 434);
        entry.put("pages", List.of(434));
        entry.put("entry_number", 1165);
        entry.put("heading_ar", "هشام بن سالم");
        entry.put("text_ar", NOTICE);
        entry.put("text_en", "A client of Bishr ibn Marwan, trustworthy, trustworthy.");
        entry.put("grade", "thiqa");
        entry.put("grade_said", "thiqa — trustworthy");
        entry.put("under_imams", List.of());
        // Every key the template reads: a real entry carries them all, null or not, and
        // Thymeleaf fails on a key that is missing rather than null.
        for (String key : List.of("grade_leaning", "grade_said_ar", "book_note", "edition_ar",
                "edition_en", "volume", "book_entry_index", "book_entry_total",
                "same_work_other_headings", "shares_page_with", "under_imams_ar")) {
            entry.putIfAbsent(key, null);
        }
        entry.put("grade_leaning", "for");
        narrator(ID, "هشام بن سالم", "Hisham ibn Salim", "hisham", null, Map.of(
                "entries", List.of(entry),
                "standing", "trusted",
                "blurb", BLURB,
                "teacher_count", 2,
                "student_count", 3,
                "chain_only_count", 4,
                "also_named", Map.of("names", List.of(Map.of("ar", "هشام", "en", "Hishaam")),
                        "variant", List.of(), "conjecture", List.of())));
        ReflectionTestUtils.setField(sitemap, "cachedNarratorPaths", List.of());
    }

    @Test
    void theNoticesAreOnTheMansOwnPage() {
        String html = get(PAGE);
        assertTrue(html.contains(NOTICE), "the book's own words are on the page");
        assertTrue(html.contains("id=\"tarajim\""), "the section the old tab's 301 lands on");
        Matcher hrefs = Pattern.compile("href=\"([^\"]*)\"").matcher(html);
        while (hrefs.find()) {
            String href = hrefs.group(1);
            assertFalse(href.contains("tab=books") || href.contains("tab=chains"),
                    () -> "a link to an address robots.txt shuts: " + href);
        }
        assertTrue(html.contains("href=\"" + TEACHERS + "\""), "the tab is the path");
    }

    @Test
    void theOldTabAddressesMovePermanently() {
        assertMoved(PAGE + "?tab=books", PAGE + "#tarajim");
        assertMoved(PAGE + "?tab=chains", TEACHERS);
        assertMoved("/ar" + PAGE + "?tab=chains", "/ar" + TEACHERS);
        assertMoved("/narrator/" + ID + "/old-name/teachers-and-students", TEACHERS);
    }

    @Test
    void theTitleSaysWhereTheBooksLeaveHim() {
        String html = get(PAGE);
        assertEquals("Hisham ibn Salim — thiqa (reliable) in the Shia rijal books", title(html));
        assertEquals(BLURB, meta(html, "description"));
        Matcher h1 = Pattern.compile("<h1[^>]*>(.*?)</h1>", Pattern.DOTALL).matcher(html);
        assertTrue(h1.find());
        assertTrue(h1.group(1).contains("Hisham ibn Salim"), "the English name is in the h1");
        assertTrue(h1.group(1).contains("هشام بن سالم"), "and the Arabic");
        assertTrue(html.contains("\"Hishaam\""), "the English spellings are alternate names");
    }

    @Test
    void theArabicTitleIsTheTarjamaSearch() {
        assertEquals("ترجمة هشام بن سالم — ثقة في كتب الرجال الشيعية", title(get("/ar" + PAGE)));
    }

    @Test
    void theTeachersPageIsItsOwnCanonicalAndIndexable() {
        String html = get(TEACHERS);
        assertTrue(html.contains("rel=\"canonical\" href=\"https://rewayaat.info" + TEACHERS + "\""),
                "self-canonical: " + canonical(html));
        assertTrue(html.contains("hreflang=\"ar\" href=\"https://rewayaat.info/ar" + TEACHERS + "\""));
        assertEquals(null, meta(html, "robots"), "nine men listed is a page");
        assertEquals("Teachers and students of Hisham ibn Salim — Shia rijal", title(html));
        assertFalse(html.contains(NOTICE), "the notices are the overview's, not repeated here");
        get("/ar" + TEACHERS);
    }

    @Test
    void aTeachersPageWithNobodyOnItIsNotIndexed() {
        assertEquals("noindex, follow", meta(get("/narrator/n000005/none/teachers-and-students"), "robots"));
    }

    @Test
    void theSitemapListsTheTeachersPagesThatAreIndexable() {
        String xml = get("/sitemap-narrators-1.xml");
        assertTrue(xml.contains("<loc>https://rewayaat.info" + TEACHERS + "</loc>"), xml);
        assertTrue(xml.contains("<loc>https://rewayaat.info" + PAGE + "</loc>"));
        assertFalse(xml.contains("/narrator/n000005/none/teachers-and-students"),
                "a page asking not to be indexed is not offered");
    }

    @Test
    void theHubNamesTheSubjectItShouldRankFor() {
        String html = get("/narrators");
        assertTrue(title(html).startsWith("Shia Rijal"), title(html));
        Matcher h1 = Pattern.compile("<h1[^>]*>(.*?)</h1>", Pattern.DOTALL).matcher(html);
        assertTrue(h1.find() && h1.group(1).contains("Shia Rijal"), "the hub's h1 names it");
        assertFalse(h1.find(), "one h1: «Most Narrated From» is a section of the page, not its title");
        for (String book : List.of("Rijāl al-Najāshī", "Al-Fihrist", "Rijāl al-Ṭūsī",
                "Ikhtiyār Maʿrifat al-Rijāl", "Kitāb al-Ḍuʿafāʾ", "Jāmiʿ al-Ruwāt",
                "Muʿjam Rijāl al-Ḥadīth")) {
            assertTrue(html.contains(book), () -> "the hub lists " + book);
        }
        assertTrue(html.contains("What each narrator&#39;s page shows"),
                "a message with no arguments prints its apostrophe once");
        assertEquals(null, meta(html, "robots"));
        assertTrue(title(get("/ar/narrators")).startsWith("كتب الرجال الشيعية"));
    }

    @Test
    void aSearchOnTheHubKeepsItsOwnHeadingAndStaysUnindexed() {
        String html = get("/narrators?q=zurara");
        assertEquals("noindex, follow", meta(html, "robots"));
        assertFalse(html.contains("rijal-books"), "the hub's prose is the hub's, not every search's");
    }

    private void assertMoved(String from, String to) {
        ResponseEntity<String> response = rest.getForEntity(from, String.class);
        assertEquals(HttpStatus.MOVED_PERMANENTLY, response.getStatusCode(), from);
        assertNotNull(response.getHeaders().getLocation(), from);
        assertTrue(response.getHeaders().getLocation().toString().endsWith(to),
                () -> from + " went to " + response.getHeaders().getLocation());
    }

    private String get(String path) {
        ResponseEntity<String> response = rest.getForEntity(path, String.class);
        assertEquals(HttpStatus.OK, response.getStatusCode(), path);
        return response.getBody();
    }

    private static String title(String html) {
        Matcher m = Pattern.compile("<title>(.*?)</title>", Pattern.DOTALL).matcher(html);
        return m.find() ? org.springframework.web.util.HtmlUtils.htmlUnescape(m.group(1).trim()) : null;
    }

    private static String meta(String html, String name) {
        Matcher m = Pattern.compile("<meta[^>]*name=\"" + name + "\"[^>]*content=\"([^\"]*)\"").matcher(html);
        return m.find() ? org.springframework.web.util.HtmlUtils.htmlUnescape(m.group(1)) : null;
    }

    private static String canonical(String html) {
        Matcher m = Pattern.compile("rel=\"canonical\" href=\"([^\"]*)\"").matcher(html);
        return m.find() ? m.group(1) : null;
    }
}
