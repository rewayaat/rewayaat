package com.rewayaat.service;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class NoteMarkdownTest {

    private final NoteMarkdown markdown = new NoteMarkdown();

    @Test
    void rendersWhatTheToolbarOffers() {
        String html = markdown.toHtml("## Title\n\n**bold** *it*\n\n- one\n\n> said\n\n[site](https://rewayaat.info)");
        assertTrue(html.contains("<h2>Title</h2>"), html);
        assertTrue(html.contains("<strong>bold</strong> <em>it</em>"), html);
        assertTrue(html.contains("<li>one</li>"), html);
        assertTrue(html.contains("<blockquote>"), html);
        assertTrue(html.contains("href=\"https://rewayaat.info\""), html);
        assertTrue(html.contains("noopener"), html);
    }

    @Test
    void numbersAndHighlights() {
        assertEquals("<ol><li>one</li><li>two</li></ol>", markdown.toHtml("1. one\n2. two").replace("\n", ""));
        assertEquals("<p>a <mark>b <strong>c</strong></mark> d</p>", markdown.toHtml("a ==b **c**== d").trim());
        assertEquals("<p>a = b == c</p>", markdown.toHtml("a = b == c").trim());
        assertEquals("<p><mark>&lt;b&gt;</mark></p>", markdown.toHtml("==<b>==").trim());
    }

    @Test
    void absurdNestingStillRenders() {
        assertFalse(markdown.toHtml(">".repeat(20_000) + " <b>x").contains("<b>"));
        assertFalse(markdown.toHtml("[".repeat(20_000)).isEmpty());
        assertFalse(markdown.toHtml("**a ".repeat(3_000) + "b** ".repeat(2_000)).isEmpty());
    }

    @Test
    void oneEnterIsANewLineAndArabicSurvives() {
        assertEquals("<p>الأول<br>الثاني</p>", markdown.toHtml("الأول\nالثاني").trim());
    }

    @ParameterizedTest
    @ValueSource(strings = {
            "<script>alert(1)</script>",
            "<img src=x onerror=alert(1)>",
            "[x](javascript:alert(1))",
            "[x](JaVaScRiPt:alert(1))",
            "[x](data:text/html;base64,PHNjcmlwdD4=)",
            "![x](https://example.test/track.gif)",
            "[x](https://a.test \"\\\" onmouseover=\\\"alert(1)\")"})
    void nothingExecutableOrRemoteGetsThrough(String body) {
        var parsed = org.jsoup.Jsoup.parseBodyFragment(markdown.toHtml(body));
        assertTrue(parsed.select("script, img, iframe, style").isEmpty(), parsed.html());
        parsed.body().getAllElements().forEach(el -> el.attributes().forEach(a ->
                assertFalse(a.getKey().startsWith("on"), parsed.html())));
        parsed.select("a[href]").forEach(a ->
                assertTrue(a.attr("href").startsWith("https://"), parsed.html()));
    }

    @Test
    void anEmptyNoteIsEmpty() {
        assertEquals("", markdown.toHtml(null));
        assertEquals("", markdown.toHtml("  \n"));
    }
}
