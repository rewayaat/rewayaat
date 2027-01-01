package com.rewayaat.core;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;

/**
 * Puts a link on each name in an isnād, where the resolver decided whose name it is.
 *
 * <p>The spans are precomputed and stored on the narration as {@code chain_links}: start and
 * end offsets into the chain text, the text they cover, and the person they belong to. The
 * offsets were taken from {@link HadithDisplaySegmenter}'s own output, which is what this
 * renders into, but the two are computed at different times and the text is the contract: a
 * span whose covered text no longer matches is dropped rather than trusted. An offset that has
 * drifted would otherwise slice a name in half or wrap a link around the wrong word.
 *
 * <p>Everything outside a link is escaped. The chain reached the page unescaped before this
 * class existed, since it is our own corpus text, but injecting markup into it makes the
 * distinction matter.
 */
public final class ChainLinks {

    private static final String CLASS = "chain-name";

    /**
     * The markup Elasticsearch wraps a search term in, which arrives inside the chain on a
     * results page. A chain carrying it is already HTML and must be handed on untouched:
     * escaping it printed «&lt;span class="highlight"&gt;» in the middle of the isnād, in
     * Arabic, on every search that matched a name in a chain. The links are lost for that
     * one chain, which is the bargain the search page was always making — the highlight
     * moves the text under the stored offsets — but the text itself now survives.
     */
    private static final String HIGHLIGHT = "<span class=\"highlight\">";

    private ChainLinks() {
    }

    /**
     * The chain as HTML, where it may open partway into the narration's text, {@code raw}: an
     * entry of al-Ṣadūq's mashyakha reads «و ما كان فيه عن حفص بن غياث فقد رويته» before its
     * chain begins. The stored offsets count from the start of the text, so they are moved back
     * by as much; without that, not one name in those chains was linked.
     */
    public static String render(String chain, Object raw, Object stored, String prefix) {
        int opens = chain == null || chain.isBlank() || !(raw instanceof String text) ? 0
                : text.trim().indexOf(chain.trim());
        if (opens <= 0 || !(stored instanceof List<?> rows)) {
            return render(chain, stored, prefix);
        }
        List<Map<String, Object>> moved = new ArrayList<>(rows.size());
        for (Object row : rows) {
            if (row instanceof Map<?, ?> link && number(link.get("s")) >= opens) {
                Map<String, Object> copy = new java.util.HashMap<>();
                link.forEach((key, value) -> copy.put(String.valueOf(key), value));
                copy.put("s", number(link.get("s")) - opens);
                copy.put("e", number(link.get("e")) - opens);
                moved.add(copy);
            }
        }
        return render(chain, moved, prefix);
    }

    /** The chain as HTML, with a link on every name whose man is known. */
    public static String render(String chain, Object stored, String prefix) {
        if (chain == null || chain.isBlank()) {
            return chain == null ? "" : chain;
        }
        if (chain.contains(HIGHLIGHT)) {
            return chain;
        }
        List<Span> spans = spans(chain, stored);
        if (spans.isEmpty()) {
            return escape(chain);
        }
        String base = prefix == null ? "" : prefix;
        StringBuilder out = new StringBuilder(chain.length() + spans.size() * 48);
        int at = 0;
        for (Span span : spans) {
            out.append(escape(chain.substring(at, span.start)));
            out.append("<a class=\"").append(CLASS)
                    .append("\" href=\"").append(escape(base))
                    .append("/narrator/").append(escape(span.person))
                    .append(span.slug.isEmpty() ? "" : "/" + escape(span.slug))
                    .append("\">")
                    .append(escape(chain.substring(span.start, span.end)))
                    .append("</a>");
            at = span.end;
        }
        out.append(escape(chain.substring(at)));
        return out.toString();
    }

    /**
     * The narration's English body with a link on each name the English links place there.
     *
     * <p>Two kinds of English link fall outside the chain block. Where the display segmenter
     * finds no chain in a translation — al-Ṣadūq's Faqīh, which drops its isnāds, writes «It
     * has been narrated from The Commander of the Faithful» — the whole text is the body. And
     * where the translation drops the Imam from the chain («… from Samāʿa who has said the
     * following»), it names him in the report: «I once asked abu Jaʿfar (a.s.)». Both are
     * stored with offsets into the narration's English text, {@code raw}, trimmed as the
     * segmenter trims it — the origin the chain's own links count from.
     *
     * <p>The body is handed on as it arrived, not escaped: it holds {@code <br>} in 133
     * narrations, and on a results page the highlight markup, and it was already rendered as
     * HTML. Only the links are added. The highlight is stepped around — the offsets count the
     * stored text, which has none — and a name the highlight cuts through is left unlinked
     * rather than broken.
     */
    public static String linkBody(String body, String raw, Object stored, String prefix) {
        if (body == null || body.isBlank() || raw == null || !(stored instanceof List<?>)) {
            return body;
        }
        StringBuilder plain = new StringBuilder(body.length());
        List<Integer> at = new ArrayList<>(body.length() + 1);
        java.util.regex.Matcher tag = java.util.regex.Pattern
                .compile(java.util.regex.Pattern.quote(HIGHLIGHT) + "|</span>").matcher(body);
        int from = 0;
        while (tag.find()) {
            for (int i = from; i < tag.start(); i++) {
                plain.append(body.charAt(i));
                at.add(i);
            }
            from = tag.end();
        }
        for (int i = from; i < body.length(); i++) {
            plain.append(body.charAt(i));
            at.add(i);
        }
        at.add(body.length());
        // The offsets count in the trimmed text, as the segmenter's chain does, so that every
        // English link — in the chain block or out of it — shares one origin.
        String text = raw.trim();
        int lead = 0;
        while (lead < plain.length() && plain.charAt(lead) <= ' ') {
            lead++;
        }
        int base = text.indexOf(plain.toString().trim());
        if (base < 0) {
            return body;
        }
        base -= lead;
        List<Span> spans = spans(text, stored);
        String linkBase = prefix == null ? "" : prefix;
        StringBuilder out = new StringBuilder(body.length() + spans.size() * 48);
        int written = 0;
        for (Span span : spans) {
            int start = span.start - base;
            int end = span.end - base;
            if (start < 0 || end > plain.length()) {
                continue;
            }
            int bodyStart = at.get(start);
            int bodyEnd = at.get(end - 1) + 1;
            if (bodyEnd - bodyStart != end - start || bodyStart < written) {
                continue;  // a highlight falls inside the name
            }
            out.append(body, written, bodyStart);
            out.append("<a class=\"").append(CLASS)
                    .append("\" href=\"").append(escape(linkBase))
                    .append("/narrator/").append(escape(span.person))
                    .append(span.slug.isEmpty() ? "" : "/" + escape(span.slug))
                    .append("\">")
                    .append(body, bodyStart, bodyEnd)
                    .append("</a>");
            written = bodyEnd;
        }
        if (written == 0) {
            return body;
        }
        out.append(body.substring(written));
        return out.toString();
    }

    /**
     * Links the English body of an enriched narration in place: its {@code englishContent}
     * where the segmenter split one off, and its {@code english}, which a page shows where it
     * did not. {@code raw} is the stored English, before any highlight was put on it.
     */
    public static void linkEnglishBody(Map<String, Object> narration, Object raw, String prefix) {
        linkBodies(narration, raw, "chain_links_en", List.of("englishContent", "english"), prefix);
    }

    /**
     * The same for the Arabic, where a chain runs on past the point the segmenter ended it:
     * «… عن الصفار قال حدثني أحمد بن إسحاق عن بكر بن محمد» leaves its last men in the body.
     */
    public static void linkArabicBody(Map<String, Object> narration, Object raw, String prefix) {
        linkBodies(narration, raw, "chain_links", List.of("arabicContent", "arabic"), prefix);
    }

    private static void linkBodies(Map<String, Object> narration, Object raw, String field,
                                   List<String> keys, String prefix) {
        if (!(raw instanceof String stored)) {
            return;
        }
        Object links = narration.get(field);
        for (String key : keys) {
            if (narration.get(key) instanceof String body) {
                narration.put(key, linkBody(body, stored, links, prefix));
            }
        }
    }

    /** Where {@code name} sits in {@code chain} at {@code start}, or up to three characters off. */
    static int near(String chain, String name, int start) {
        for (int shift = 0; shift <= 3; shift++) {
            for (int at : new int[] {start - shift, start + shift}) {
                if (at >= 0 && at + name.length() <= chain.length() && chain.startsWith(name, at)) {
                    return at;
                }
            }
        }
        return -1;
    }

    private static List<Span> spans(String chain, Object stored) {
        List<Span> spans = new ArrayList<>();
        if (!(stored instanceof List<?> rows)) {
            return spans;
        }
        for (Object row : rows) {
            if (!(row instanceof Map<?, ?> link)) {
                continue;
            }
            int start = number(link.get("s"));
            int end = number(link.get("e"));
            String person = text(link.get("p"));
            String covers = text(link.get("t"));
            if (person.isEmpty() || start < 0 || end <= start) {
                continue;
            }
            if (!covers.isEmpty()) {
                // Offsets count from the trimmed text, but some books' Arabic links were
                // measured before a leading space was trimmed (al-Kāfī 1, Thawāb al-Aʿmāl:
                // 2,400 chains lost every name). The exact name a few characters away is
                // the same name; anything further has really moved, and stays unlinked.
                int found = near(chain, covers, start);
                if (found < 0) {
                    continue;
                }
                end = found + (end - start);
                start = found;
            } else if (end > chain.length()) {
                continue;
            }
            spans.add(new Span(start, end, person, text(link.get("g"))));
        }
        spans.sort(Comparator.comparingInt(span -> span.start));
        List<Span> kept = new ArrayList<>(spans.size());
        int reached = 0;
        for (Span span : spans) {
            if (span.start >= reached) {
                kept.add(span);
                reached = span.end;
            }
        }
        return kept;
    }

    private static int number(Object value) {
        if (value instanceof Number n) {
            return n.intValue();
        }
        try {
            return Integer.parseInt(String.valueOf(value).trim());
        } catch (RuntimeException ignored) {
            return -1;
        }
    }

    private static String text(Object value) {
        return value == null ? "" : String.valueOf(value);
    }

    private static String escape(String raw) {
        StringBuilder out = new StringBuilder(raw.length() + 16);
        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            switch (c) {
                case '&' -> out.append("&amp;");
                case '<' -> out.append("&lt;");
                case '>' -> out.append("&gt;");
                case '"' -> out.append("&quot;");
                case '\'' -> out.append("&#39;");
                default -> out.append(c);
            }
        }
        return out.toString();
    }

    private record Span(int start, int end, String person, String slug) {
    }
}
