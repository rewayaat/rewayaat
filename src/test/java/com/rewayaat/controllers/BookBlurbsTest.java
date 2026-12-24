package com.rewayaat.controllers;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The Arabic blurbs load, and the hero gets text rather than markup. */
class BookBlurbsTest {

    private final BookBlurbs blurbs = new BookBlurbs();

    @Test
    @DisplayName("the Arabic blurb is served for an Arabic page")
    void arabicBlurbIsServed() {
        String arabic = blurbs.forSlug("al-kafi", true);
        assertNotNull(arabic, "al-kafi should carry an Arabic blurb");
        assertTrue(arabic.codePoints().anyMatch(c -> c >= 0x0600 && c <= 0x06FF),
                "expected Arabic script, got: " + arabic.substring(0, Math.min(60, arabic.length())));
    }

    @Test
    @DisplayName("the hero summary never carries the blurb's markup")
    void arabicSummaryIsUnwrapped() {
        // The hero is one paragraph. A summary may link a publisher, but the blurb's
        // headings and paragraphs do not belong in it.
        String summary = blurbs.summaryForSlug("al-kafi", true);
        assertNotNull(summary);
        assertFalse(summary.contains("<"), "hero summary must carry no markup: " + summary);
        assertFalse(summary.contains("&lt;"), "nor escaped markup: " + summary);
    }

    @Test
    @DisplayName("an Arabic book page opens with Arabic, never with the English intro")
    void theArabicIntroIsArabic() {
        // This used to draw on the Arabic blurb, which only five of the eighteen books
        // have, so thirteen Arabic book pages opened with nothing while their English
        // twins opened with a paragraph. Kitab al-Ghayba was one of them.
        for (String slug : new String[]{"kitab-al-ghayba", "al-tawhid", "risalat-al-huquq",
                "kitab-al-du-afa", "al-kafi"}) {
            String arabic = blurbs.summaryForSlug(slug, true);
            assertNotNull(arabic, slug + " has no Arabic intro");
            assertNotEquals(blurbs.summaryForSlug(slug, false), arabic,
                    slug + " is showing the English intro on its Arabic page");
            assertTrue(arabic.codePoints().anyMatch(c -> c >= 0x0600 && c <= 0x06FF),
                    slug + " intro is not in Arabic script: " + arabic);
        }
    }

    @Test
    @DisplayName("a slug nobody has written about gets no intro at all")
    void anUnknownBookGetsNoIntro() {
        assertNull(blurbs.summaryForSlug("no-such-book", true));
        assertNull(blurbs.summaryForSlug("no-such-book", false));
    }

    @Test
    @DisplayName("English pages are untouched")
    void englishIsUnchanged() {
        assertTrue(blurbs.forSlug("al-kafi").startsWith("<"), "the English blurb is still HTML");
        String english = blurbs.summaryForSlug("al-kafi", false);
        if (english != null) {
            assertFalse(english.contains("<"), "the English hero summary is plain text");
        }
    }

    @Test
    @DisplayName("Bab Ul Qaim is linked to its own site wherever a hero names it")
    void thePublisherIsLinkedInTheHero() {
        String link = "<a href=\"https://babulqaim.com/\" rel=\"noopener\" target=\"_blank\">";
        for (boolean arabic : new boolean[]{false, true}) {
            for (String summary : new String[]{
                    blurbs.summaryForSlug("tahdhib-al-ahkam", arabic),
                    blurbs.summaryForSlug("man-la-yahduruh-al-faqih", arabic),
                    blurbs.sectionSummaryForPath("books/tahdhib-al-ahkam/volume/1", arabic)}) {
                assertNotNull(summary);
                assertTrue(summary.contains(link), "publisher is not linked: " + summary);
                assertFalse(summary.replace(link, "").replace("</a>", "").contains("<"),
                        "the hero carries no other markup: " + summary);
            }
        }
    }
}
