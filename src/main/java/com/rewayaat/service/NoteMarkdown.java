package com.rewayaat.service;

import org.commonmark.node.CustomNode;
import org.commonmark.node.Node;
import org.commonmark.node.Nodes;
import org.commonmark.parser.Parser;
import org.commonmark.parser.delimiter.DelimiterProcessor;
import org.commonmark.parser.delimiter.DelimiterRun;
import org.commonmark.renderer.NodeRenderer;
import org.commonmark.renderer.html.HtmlNodeRendererContext;
import org.commonmark.renderer.html.HtmlRenderer;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.jsoup.nodes.Entities;
import org.jsoup.safety.Safelist;
import org.springframework.stereotype.Component;

import java.util.Set;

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
                    "ul", "ol", "li", "blockquote", "code", "pre", "hr", "a", "mark")
            .addAttributes("a", "href")
            .addAttributes("ol", "start")
            .addProtocols("a", "href", "http", "https", "mailto")
            .addEnforcedAttribute("a", "rel", "nofollow noopener noreferrer")
            .addEnforcedAttribute("a", "target", "_blank");

    private final Parser parser = Parser.builder().customDelimiterProcessor(new MarkDelimiters()).build();
    private final HtmlRenderer renderer = HtmlRenderer.builder()
            .escapeHtml(true)
            .sanitizeUrls(true)
            // A reader who presses Enter once expects a new line.
            .softbreak("<br />")
            .nodeRendererFactory(MarkRenderer::new)
            .build();

    public String toHtml(String markdown) {
        if (markdown == null || markdown.isBlank()) {
            return "";
        }
        String html;
        try {
            html = renderer.render(parser.parse(markdown));
        } catch (StackOverflowError tooDeep) {
            // Thousands of nested quotes. One such note must not stop a page's others loading.
            html = "<pre>" + Entities.escape(markdown) + "</pre>";
        }
        return Jsoup.clean(html, "", ALLOWED, new Document.OutputSettings().prettyPrint(false));
    }

    /** {@code ==words==}: not in CommonMark, but what other note editors use for a highlight. */
    private static class Mark extends CustomNode {
    }

    private static class MarkDelimiters implements DelimiterProcessor {
        @Override
        public char getOpeningCharacter() {
            return '=';
        }

        @Override
        public char getClosingCharacter() {
            return '=';
        }

        @Override
        public int getMinLength() {
            return 2;
        }

        @Override
        public int process(DelimiterRun opening, DelimiterRun closing) {
            Node opener = opening.getOpener();
            Mark mark = new Mark();
            for (Node node : Nodes.between(opener, closing.getCloser())) {
                mark.appendChild(node);
            }
            opener.insertAfter(mark);
            return 2;
        }
    }

    private record MarkRenderer(HtmlNodeRendererContext context) implements NodeRenderer {
        @Override
        public Set<Class<? extends Node>> getNodeTypes() {
            return Set.of(Mark.class);
        }

        @Override
        public void render(Node node) {
            context.getWriter().tag("mark");
            for (Node child = node.getFirstChild(); child != null; child = child.getNext()) {
                context.render(child);
            }
            context.getWriter().tag("/mark");
        }
    }
}
