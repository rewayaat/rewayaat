package com.rewayaat.service;

import org.commonmark.parser.Parser;
import org.commonmark.renderer.html.HtmlRenderer;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.jsoup.safety.Safelist;
import org.springframework.stereotype.Component;

/**
 * Turns the Markdown of a private note into HTML that is safe to put on the page.
 *
 * <p>Two independent guards: the renderer escapes any HTML the reader typed, and what it
 * produces is then cut down to a short list of tags. Done here rather than in the browser
 * so both card renderers show the same thing, and so nothing depends on the old Markdown
 * library the search page loads for footnotes.
 */
@Component
public class NoteMarkdown {

    private static final Safelist ALLOWED = new Safelist()
            .addTags("p", "br", "strong", "em", "h1", "h2", "h3", "h4", "h5", "h6",
                    "ul", "ol", "li", "blockquote", "code", "pre", "hr", "a")
            .addAttributes("a", "href")
            .addAttributes("ol", "start")
            .addProtocols("a", "href", "http", "https", "mailto")
            .addEnforcedAttribute("a", "rel", "nofollow noopener noreferrer")
            .addEnforcedAttribute("a", "target", "_blank");

    private final Parser parser = Parser.builder().build();
    private final HtmlRenderer renderer = HtmlRenderer.builder()
            .escapeHtml(true)
            .sanitizeUrls(true)
            // A reader who presses Enter once expects a new line.
            .softbreak("<br />")
            .build();

    public String toHtml(String markdown) {
        if (markdown == null || markdown.isBlank()) {
            return "";
        }
        String html = renderer.render(parser.parse(markdown));
        return Jsoup.clean(html, "", ALLOWED, new Document.OutputSettings().prettyPrint(false));
    }
}
