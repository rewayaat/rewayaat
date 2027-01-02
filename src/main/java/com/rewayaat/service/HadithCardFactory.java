package com.rewayaat.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.rewayaat.core.CorpusKinds;
import com.rewayaat.core.ChainLinks;
import com.rewayaat.core.ChainShape;
import com.rewayaat.core.SuppliedRoutes;
import com.rewayaat.core.Weave;
import com.rewayaat.core.Compilers;
import com.rewayaat.core.HadithDisplaySegmenter;
import com.rewayaat.core.ImamInBody;
import com.rewayaat.core.KulayniGroups;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.MessageSource;
import org.springframework.stereotype.Component;

import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.LinkedHashSet;
import java.util.Optional;
import java.util.stream.Collectors;

/**
 * Shapes one narration for the shared hadith card.
 *
 * <p>Lives here rather than in a controller because three surfaces render the same
 * card: chapter pages, the narration's own page, and — through the same class names —
 * the search results. Building the model in two places is how the surfaces started to
 * drift the first time.
 */
@Component
public class HadithCardFactory {

    private static final Logger LOGGER = LoggerFactory.getLogger(HadithCardFactory.class);
    private static final ObjectMapper JSON = new ObjectMapper();

    /**
     * What a narration card needs, in both languages.
     *
     * <p>Built rather than listed so the Arabic twin of a field cannot be forgotten when
     * a field is added.
     */
    public static final List<String> CARD_FIELDS = buildCardFields();

    private static List<String> buildCardFields() {
        List<String> translated = List.of("book", "part", "section", "chapter", "source",
                "edition", "publisher", "notes");
        List<String> fields = new ArrayList<>(List.of(
                "number", "english", "arabic", "volume", "topic_tags", "llm_similar", "kind", "ai_generated",
                // chain_links / chain_links_en are the spans that turn the names inside the
                // printed isnad into links. Without them the card still draws its RIJAL
                // panel from chain_people, so the omission read as "the panel works, the
                // chain is plain text" rather than as a missing field.
                "chain_people", "chain_links", "chain_links_en",
                // Whom each man took from, on the chains that split.
                ChainShape.FIELD, ChainShape.MORE, SuppliedRoutes.FIELD,
                // What we changed in a publisher's text, shown by the "Edited" label.
                "publisher_edits"));
        for (String field : translated) {
            fields.add(field);
            fields.add(field + "_ar");
        }
        return List.copyOf(fields);
    }

    private final BookCatalog catalog;
    private final TopicLabelSource topicLabels;
    private final MessageSource messages;

    public HadithCardFactory(BookCatalog catalog, TopicLabelSource topicLabels,
                             MessageSource messages) {
        this.catalog = catalog;
        this.topicLabels = topicLabels;
        this.messages = messages;
    }

    /**
     * @param tagBase the page a tag pill filters — the page the card is on. A tag pill
     *                filters in place rather than running a search, because the search
     *                backend has no topic_tags field syntax.
     */
    public Map<String, Object> build(String id, Map<String, Object> source, String tagBase, String baseUrl) {
        return build(id, source, tagBase, baseUrl, PageLocale.ENGLISH);
    }

    /**
     * The same card, named and linked in the reader's language.
     *
     * <p>An Arabic page was showing this sidecar entirely in English — the labels, the
     * book and chapter names, and links that took the reader back to the English site
     * — because the card was built without knowing which language it was being built
     * for. The share-card renderer draws in English and keeps the shorter signature.
     */
    public Map<String, Object> build(String id, Map<String, Object> source, String tagBase,
                                     String baseUrl, PageLocale locale) {
        Map<String, Object> segmented = new LinkedHashMap<>();
        segmented.put("english", source.get("english"));
        segmented.put("arabic", source.get("arabic"));
        segmented.put("chain_people", source.get("chain_people"));
        segmented.put("chain_links_en", source.get("chain_links_en"));
        try {
            HadithDisplaySegmenter.enrich(segmented);
        } catch (Exception e) {
            LOGGER.debug("Could not segment narration {}", id, e);
        }

        String book = str(source.get("book"));
        String number = str(source.get("number"));

        Map<String, Object> row = new LinkedHashMap<>();
        row.put("id", id);
        row.put("url", locale.prefix() + "/hadith/" + id);
        row.put("number", number);
        String bookLabel = localised(source, "book", book, locale);
        row.put("label", (bookLabel + (number.isBlank() ? "" : " #" + number)).trim());
        row.put("reference", reference(bookLabel, str(source.get("volume")), number, locale));
        // The isnād carries a link on each name whose man the rijāl books identify; the
        // spans were measured against this same segmenter's output (see ChainLinks).
        Object chainLinks = source.get("chain_links");
        // English is what most readers of this site see, and its links are not resolved a
        // second time: the English chain was aligned against the Arabic one name for name,
        // so a name carries the man the Arabic name in the same place was given and the two
        // languages cannot disagree about the same isnād (see chain_links_en.py).
        Object chainLinksEn = source.get("chain_links_en");
        row.put("englishChain", ChainLinks.render(str(segmented.get("englishChain")),
                source.get("english"), chainLinksEn, locale.prefix()));
        // The names the English links place outside the chain block (see ChainLinks.linkBody).
        row.put("english", ChainLinks.linkBody(
                firstNonBlank(str(segmented.get("englishContent")), str(source.get("english"))),
                str(source.get("english")), chainLinksEn, locale.prefix()));
        row.put("arabicChain", ChainLinks.render(str(segmented.get("arabicChain")),
                source.get("arabic"), chainLinks, locale.prefix()));
        String arabicBody = firstNonBlank(str(segmented.get("arabicContent")), str(source.get("arabic")));
        row.put("arabic", ChainLinks.linkBody(arabicBody, str(source.get("arabic")), chainLinks,
                locale.prefix()));
        row.put("notes", notesFor(source, locale));
        // An entry of al-Ṣadūq's mashyakha: part of the book, not a narration.
        // The English, never the narration: the card says who translated it, not who said it.
        row.put("aiGenerated", Boolean.TRUE.equals(source.get("ai_generated")));
        // The English site only, and not over an AI translation: that label already says the
        // words are not the publisher's, and the two would share a corner.
        if (source.get("publisher_edits") instanceof List<?> edits && !edits.isEmpty()
                && !locale.isArabic() && !Boolean.TRUE.equals(source.get("ai_generated"))) {
            row.put("edits", write(edits));
        }
        row.put("notANarration", CorpusKinds.MASHYAKHA.equals(source.get(CorpusKinds.FIELD)));
        row.put("metadata", metadataRows(source, number, locale));
        row.put("tags", topicTags(source, tagBase, locale));
        row.put("tagSlugs", tagSlugs(source));
        row.put("similarCount", source.get("llm_similar") instanceof List<?> l ? l.size() : 0);
        row.put("shareUrl", baseUrl + "/hadith/" + id);
        Object steps = KulayniGroups.name(source.get("chain_people"), str(source.get("book")), str(source.get("arabic")), locale.prefix());
        for (String chain : List.of("arabicChain", "englishChain")) {
            row.computeIfPresent(chain, (key, html) -> KulayniGroups.mark(str(html), steps));
        }
        addChain(row, steps, source.get(ChainShape.FIELD),
                arabicBody, locale);
        addMoreChains(row, source, locale);
        addSuppliedRoutes(row, source, locale);
        addGroupMembers(row, locale);
        String bookAr = locale.isArabic() ? ArabicNames.book(str(source.get("book"))) : null;
        row.put("chainBook", bookAr == null ? bookLabel : bookAr);
        Compilers.Compiler compiler = Compilers.of(id);
        if (compiler != null) {
            row.put("chainCompiler", locale.isArabic() ? compiler.ar() : compiler.en());
        }
        // The generated share card, in the two themes the share menu offers. Dark is the
        // default and is what og:image points at; light exists for the newsletter, whose
        // templates are white.
        row.put("reportHref", reportHref(id, book, number, baseUrl));
        row.put("copyJson", write(Map.of(
                "english", stripHtml(str(source.get("english"))),
                "arabic", stripHtml(str(source.get("arabic"))))));
        return row;
    }

    /**
     * The isnād as the rijāl panel draws it: one entry per link, in the order the chain
     * says them, with the counts the panel's summary line is made of.
     *
     * <p>Nothing here is worked out from the narration text. The resolver decided offline
     * who each phrase is and stored the answer as {@code chain_people}; this only sorts
     * those answers into the four kinds of link the panel draws differently. A narration
     * with no {@code chain_people} gets an empty list and no panel, rather than a panel
     * that says it knows nothing.
     *
     * <p>A relative («أبيه») the resolver named a man for is drawn as that man. One it did
     * not is drawn as an unidentified name, because that is what it is to a reader: a
     * step in the chain that no book holds an entry for.
     *
     * <p>{@code open} marks a link whose connector to the one below is dashed, which is
     * every step that touches a collective or an unidentified man on either side. The weak
     * joint is a property of the pair, not of one link, so it is decided here once and the
     * stylesheet only draws it.
     */
    private static void addChain(Map<String, Object> row, Object stored, Object shape, String body,
                                 PageLocale locale) {
        List<Map<String, Object>> links = new ArrayList<>();
        List<Integer> offsets = new ArrayList<>();
        int identified = 0;
        int notFound = 0;
        int groups = 0;
        int namedGroups = 0;
        int several = 0;
        int gaps = 0;
        int imams = 0;
        int named = 0;
        if (stored instanceof List<?> items) {
            for (Object item : items) {
                if (!(item instanceof Map<?, ?> raw)) {
                    continue;
                }
                String words = str(raw.get("t"));
                if (words.isBlank()) {
                    continue;
                }
                offsets.add(raw.get("s") instanceof Number n ? n.intValue() : -1);
                String person = str(raw.get("p"));
                String slug = str(raw.get("g"));
                String declared = str(raw.get("k"));
                String kind;
                List<Map<String, String>> candidates = candidatesOf(raw.get("c"), locale);
                // A pointer inside a quoted chain. Muḥsinī's Muʿjam prints «[231/2] الكافي:»
                // and then al-Kāfī's own isnād, so its «وعنه» reaches back inside al-Kāfī,
                // where this book has printed nothing. There is no narration here to link
                // it to, so the step names the book that holds the answer instead.
                String quotedFrom = str(raw.get("qf"));
                if (!quotedFrom.isBlank()) {
                    Map<String, Object> quoted = new LinkedHashMap<>();
                    quoted.put("words", words);
                    quoted.put("kind", "backref");
                    quoted.put("person", "");
                    quoted.put("weak", false);
                    quoted.put("quotedFrom", quotedFrom);
                    links.add(quoted);
                    continue;
                }
                // «وبهذا الإسناد» — the chain above, repeated. Not a man and not an
                // unnamed one either: it points at a narration, and the step says which.
                if ("backref_chain".equals(declared)) {
                    Map<String, Object> back = new LinkedHashMap<>();
                    back.put("words", words);
                    back.put("kind", "backref");
                    back.put("person", "");
                    back.put("weak", false);
                    String refers = str(raw.get("r"));
                    if (!refers.isBlank()) {
                        back.put("href", locale.prefix() + "/hadith/" + refers);
                        back.put("number", str(raw.get("rn")));
                    }
                    links.add(back);
                    continue;
                }
                if (raw.get(KulayniGroups.MEMBERS) != null || raw.get(KulayniGroups.EITHER) != null) {
                    kind = "group";
                    namedGroups++;
                } else if (ChainShape.GAP.equals(declared)) {
                    // «رفعه»: the book says it left names out here. A place in the chain, not a man in it.
                    kind = ChainShape.GAP;
                    gaps++;
                } else if ("collective".equals(declared)) {
                    kind = "collective";
                    groups++;
                } else if (Honorifics.houseOf(person) != null || "imam".equals(declared) && !person.isBlank()) {
                    // By who he is and not by how the step is worded: «his father» is al-Bāqir too.
                    // Counted on his own. Nobody grades an Imam, so he is not one of the
                    // men the rijāl books identified; left out of every count, though, the
                    // summary stopped adding up — a chain of the fourteen written out in
                    // full read "9 links · 1 identified · 3 not found".
                    kind = "imam";
                    imams++;
                } else if (!person.isBlank()) {
                    kind = "man";
                    identified++;
                } else if (!candidates.isEmpty()) {
                    // The resolver found two to nine men of this name and would not pick
                    // one. That is not "not found", and counting it as such told the reader
                    // nobody was known when several men were; it is its own kind and count.
                    kind = "several";
                    several++;
                } else {
                    kind = "unknown";
                    notFound++;
                }
                if ("name".equals(declared)) {
                    named++;
                }
                // An undecided step is open like an unidentified one: the joint is not known.
                boolean open = "collective".equals(kind) || ChainShape.GAP.equals(kind) || "unknown".equals(kind)
                        || "several".equals(kind) || raw.get(KulayniGroups.EITHER) != null;
                Map<String, Object> link = new LinkedHashMap<>();
                link.put("words", words);
                link.put("kind", kind);
                link.put("person", person);
                link.put("weak", open);
                if (!person.isBlank() && !"collective".equals(kind)) {
                    link.put("href", locale.prefix() + "/narrator/" + person
                            + (slug.isBlank() ? "" : "/" + slug));
                }
                if (raw.get(KulayniGroups.MEMBERS) != null) {
                    link.put("members", raw.get(KulayniGroups.MEMBERS));
                }
                boolean either = raw.get(KulayniGroups.EITHER) != null;
                link.put("either", either);
                if ("several".equals(kind)) {
                    link.put("candidates", candidates);
                    String refused = str(raw.get("rf"));
                    if (!refused.isBlank()) {
                        link.put("refused", refused);
                    }
                }
                links.add(link);
            }
        }
        // A man the chain comes back to has one box in the tree, and is one man in the summary.
        int again = 0;
        for (Set<Integer> same : ChainShape.printedTwice(shape)) {
            for (int i : same.stream().skip(1).filter(i -> i < links.size()).toList()) {
                again++;
                switch (str(links.get(i).get("kind"))) {
                    case "imam" -> imams--;
                    case "man" -> identified--;
                    case "several" -> several--;
                    case "unknown" -> notFound--;
                    default -> again--;
                }
            }
        }
        for (int i = 0; i < links.size(); i++) {
            boolean below = i + 1 < links.size() && (Boolean) links.get(i + 1).get("weak");
            links.get(i).put("open", (Boolean) links.get(i).get("weak") || below);
        }
        // Where the isnād does not name an Imam, the narration itself often does: «… قال:
        // سمعت أبا عبد الله جعفر بن محمد عليهما السلام يقول». The report rests on him
        // either way, and a panel that stopped at the last narrator was showing a chain
        // that looked truncated. He is not added as a step — he is not in the chain, and
        // the counts above are counts of the chain — but the panel says where it ends.
        Map<String, String> ends = ImamInBody.endsInBody(stored, body, locale.prefix());
        if (ends != null) {
            if (locale.isArabic()) {
                ends.put("words", ends.get("wordsAr"));
            }
            row.put("chainEndsInBody", ends);
        } else if (imams == 0) {
            ImamInBody.Kunya heard = ImamInBody.kunyaInOpening(body);
            if (heard != null) {
                row.put("chainHeard", locale.isArabic() ? heard.ar() : heard.en());
            }
        }
        row.put("chain", links);
        List<ChainShape.Block> blocks = shape == null ? ChainShape.line(links.size())
                : ChainShape.blocks(shape, offsets);
        if (blocks != null && !blocks.isEmpty()) {
            row.put("chainBlocks", ChainShape.draw(blocks, links));
            int splits = ChainShape.splits(blocks);
            if (splits > 0) {
                row.put("chainSplits", splits);
            }
            row.put("chainWidth", ChainShape.width(blocks));
            int routes = ChainShape.routes(blocks);
            if (routes > 0) {
                row.put("chainRoutes", routes);
                int source = ChainShape.source(blocks);
                if (source >= 0) {
                    row.put("chainRoutesFrom", links.get(source).get("person"));
                }
            } else if (splits == 0 && links.stream().allMatch(l -> !List.of("backref", "group", "collective", ChainShape.GAP)
                    .contains(l.get("kind")))) {
                // An Imam is not counted among the narrators, at the end of the chain or along it.
                int narrators = (int) links.stream().filter(l -> !"imam".equals(l.get("kind"))).count();
                if (narrators > 0) {
                    row.put("chainNarrators", narrators);
                }
            }
            // The Imam the narration names stands above the man who heard him, if there is one such man.
            row.put("chainFromImam", blocks.get(blocks.size() - 1).isMan());
        }
        // A shape that no longer fits its chain: the names still stand, the line does not.
        row.put("chainUndrawn", shape != null && blocks == null);
        row.put("chainUnsettled", ChainShape.unsettled(shape));
        // The rail badge used to count only the steps the cutter called names, so a chain
        // written out as the fourteen — every step of it an Imam — showed 3 beside a panel
        // whose first words are "9 links". The badge counts what the panel draws.
        row.put("chainNamed", links.size() - gaps - again);
        row.put("chainGaps", gaps);
        row.put("chainNames", named);
        row.put("chainIdentified", identified);
        row.put("chainNotFound", notFound);
        row.put("chainGroups", groups);
        row.put("chainNamedGroups", namedGroups);
        row.put("chainSeveral", several);
        row.put("chainImams", imams);
        row.put("chainIds", links.stream().map(l -> str(l.get("person")))
                .filter(v -> !v.isBlank()).distinct().collect(Collectors.joining(",")));
    }

    /**
     * The chains printed after the narration, «ورواه فلان عن فلان مثله»: each drawn as the first one
     * is, under it. {@code joins} says that the man such a chain stops at stands in the first chain,
     * so the rest of the way is the one already shown and the page can say so.
     */
    private static void addMoreChains(Map<String, Object> row, Map<String, Object> source, PageLocale locale) {
        if (!(source.get(ChainShape.MORE) instanceof List<?> stored)) {
            return;
        }
        Set<String> everyone = new LinkedHashSet<>(List.of(str(row.get("chainIds")).split(",")));
        Set<String> first = new LinkedHashSet<>(everyone);
        // Above the man the first chain ends at there is nothing more to follow.
        if (row.get("chain") instanceof List<?> links && !links.isEmpty()) {
            first.remove(str(((Map<?, ?>) links.get(links.size() - 1)).get("person")));
        }
        List<Map<String, Object>> more = new ArrayList<>();
        for (Object item : stored) {
            if (!(item instanceof Map<?, ?> chain)) {
                continue;
            }
            Map<String, Object> drawn = new LinkedHashMap<>();
            addChain(drawn, KulayniGroups.name(chain.get("people"), str(source.get("book")),
                    str(source.get("arabic")), locale.prefix()), chain.get("shape"), "", locale);
            if (!(drawn.get("chain") instanceof List<?> links) || links.isEmpty()) {
                continue;
            }
            boolean separate = ChainShape.SEPARATE.equals(chain.get("kind"));
            drawn.put("separate", separate);
            Map<?, ?> last = (Map<?, ?>) links.get(links.size() - 1);
            drawn.put("joins", !separate && Boolean.TRUE.equals(drawn.get("chainFromImam"))
                    && "man".equals(last.get("kind")) && first.contains(str(last.get("person"))));
            everyone.addAll(List.of(str(drawn.get("chainIds")).split(",")));
            more.add(drawn);
        }
        if (!more.isEmpty()) {
            everyone.remove("");
            row.put("chainMore", more);
            row.put("chainIds", String.join(",", everyone));
        }
    }

    /**
     * The compiler's own way to the man the narration opens with, from his mashyakha: drawn under
     * that man in the same tree, and marked. The counts above it stay counts of the printed chain.
     */
    private static void addSuppliedRoutes(Map<String, Object> row, Map<String, Object> source, PageLocale locale) {
        List<Map<?, ?>> all = SuppliedRoutes.of(source);
        if (all.isEmpty() || row.get("chainBlocks") == null
                || !(row.get("chain") instanceof List<?> printed)) {
            return;
        }
        // Al-Ṣadūq's routes to one man are one picture. Al-Ṭūsī's are offered one at a time.
        Map<Integer, List<List<Map<?, ?>>>> frames = new LinkedHashMap<>();
        List<Map<String, Object>> entries = new ArrayList<>();
        for (Map<?, ?> route : all) {
            List<List<Map<?, ?>>> choices = frames.computeIfAbsent(((Number) route.get("at")).intValue(), k -> new ArrayList<>());
            if (choices.isEmpty() || SuppliedRoutes.TUSI.equals(route.get("list"))) {
                choices.add(new ArrayList<>());
            }
            choices.get(choices.size() - 1).add(route);
            String entry = str(route.get("entry"));
            String number = str(route.get("number"));
            if (entries.stream().noneMatch(e -> number.equals(e.get("number")))) {
                entries.add(!SuppliedRoutes.TUSI.equals(route.get("list"))
                        ? Map.of("number", number, "href", locale.prefix() + "/hadith/" + entry)
                        : Map.of("number", number, "words", str(route.get("words")), "page", str(route.get("page"))));
            }
        }
        Set<String> everyone = new LinkedHashSet<>(List.of(str(row.get("chainIds")).split(",")));
        Map<Object, List<List<Map<String, Object>>>> drawn = new LinkedHashMap<>();
        for (Map.Entry<Integer, List<List<Map<?, ?>>>> frame : frames.entrySet()) {
            List<List<Map<String, Object>>> choices = new ArrayList<>();
            for (List<Map<?, ?>> routes : frame.getValue()) {
                List<Map<String, Object>> one = suppliedTree(routes, printed.get(frame.getKey()), everyone,
                        str(source.get("book")), locale);
                if (one == null) {
                    return;
                }
                choices.add(one);
            }
            drawn.put(frame.getKey(), choices);
        }
        @SuppressWarnings("unchecked")
        List<Map<String, Object>> tree = labelled((List<Map<String, Object>>) row.get("chainBlocks"), drawn, false);
        String by = all.get(0).get("list") == null ? "saduq" : str(all.get(0).get("list"));
        int drawnFrames = frames(tree);
        // «وبهذا الإسناد» is not a stored step everywhere; the route says so where it is only in the text.
        boolean again = SuppliedRoutes.BEFORE.equals(by) && (withoutPointers(tree, frames.keySet())
                | all.stream().anyMatch(route -> Boolean.TRUE.equals(route.get("again"))));
        // A man inside a crossing has no place under him for his route, and a note about an outlined
        // part would then speak of nothing.
        if (drawnFrames < drawn.size()) {
            return;
        }
        int most = drawn.values().stream().mapToInt(List::size).max().orElse(1);
        List<Integer> widths = new ArrayList<>();
        for (int k = 0; k < most; k++) {
            widths.add(across(tree, k));
        }
        row.put("chainBlocks", tree);
        row.put("chainWidth", widths.get(0));
        row.put("chainSupplied", entries);
        row.put("chainSuppliedWidths", widths);
        row.put("chainSuppliedBy", by);
        row.put("chainSuppliedOpen", most > 1);
        row.put("chainSuppliedAgain", again);
        if (again) {
            countAgain(row, printed, drawn.values());
            // The Imam the narration names is not set over the chain when it has him already.
            if (row.get("chainEndsInBody") instanceof Map<?, ?> ends && everyone.contains(str(ends.get("person")))) {
                row.remove("chainEndsInBody");
            }
        }
        // «Reached al-Faqīh through two narrators» would be said over a tree that shows six.
        row.remove("chainNarrators");
        row.remove("chainRoutes");
        row.remove("chainRoutesFrom");
        everyone.remove("");
        row.put("chainIds", String.join(",", everyone));
    }

    /**
     * Takes out «وبهذا الإسناد» where the steps it stands for are drawn: beside them it would read as one more
     * man. It is the step the frame hangs on, where the text names nobody after it, or the one before.
     */
    private static boolean withoutPointers(List<Map<String, Object>> tree, Set<Integer> frames) {
        return tree.removeIf(block -> block.get("link") instanceof Map<?, ?> link && "backref".equals(link.get("kind"))
                && block.get("index") instanceof Integer at && (frames.contains(at) || frames.contains(at + 1)));
    }

    /** «وبهذا الإسناد» stands for its men, so the summary counts them, each once, and not the phrase. */
    private static void countAgain(Map<String, Object> row, List<?> printed,
                                   Collection<List<List<Map<String, Object>>>> drawn) {
        Map<String, String> kinds = new LinkedHashMap<>();
        printed.forEach(link -> count((Map<?, ?>) link, kinds));
        drawn.forEach(choices -> choices.forEach(blocks -> count(blocks, kinds)));
        kinds.values().removeIf("backref"::equals);
        Map<String, Integer> sums = new HashMap<>();
        kinds.values().forEach(kind -> sums.merge(kind, 1, Integer::sum));
        row.put("chainIdentified", sums.getOrDefault("man", 0));
        row.put("chainImams", sums.getOrDefault("imam", 0));
        row.put("chainSeveral", sums.getOrDefault("several", 0));
        row.put("chainNotFound", sums.getOrDefault("unknown", 0));
        row.put("chainGroups", sums.getOrDefault("collective", 0));
        row.put("chainNamedGroups", sums.getOrDefault("group", 0));
        row.put("chainGaps", sums.getOrDefault(ChainShape.GAP, 0));
        row.put("chainNamed", kinds.size() - sums.getOrDefault(ChainShape.GAP, 0));
    }

    /** Every box of a drawing by who stands in it: a man by his page, anybody else by his place. */
    private static void count(Object drawing, Map<String, String> kinds) {
        if (drawing instanceof List<?> items) {
            items.forEach(item -> count(item, kinds));
        } else if (drawing instanceof Map<?, ?> map) {
            if (map.get("words") != null && map.get("kind") != null) {
                String person = str(map.get("person"));
                kinds.putIfAbsent(person.isBlank() ? "@" + System.identityHashCode(map) : person, str(map.get("kind")));
            } else {
                map.values().forEach(value -> count(value, kinds));
            }
        }
    }

    /** The routes to one man as one drawing under him, each of their men in one box; null where they cannot be drawn. */
    private static List<Map<String, Object>> suppliedTree(List<Map<?, ?>> routes, Object man, Set<String> everyone,
                                                          String book, PageLocale locale) {
        List<Map<String, Object>> links = new ArrayList<>();
        List<Map<?, ?>> here = new ArrayList<>();
        for (Map<?, ?> route : routes) {
            List<Map<String, Object>> men = suppliedMen(route, Map.of("p", str(((Map<?, ?>) man).get("person")), "t", str(((Map<?, ?>) man).get("words"))), book, locale);
            if (men == null) {
                return null;
            }
            links.addAll(men);
            Map<String, Object> moved = new LinkedHashMap<>();
            route.forEach((k, v) -> moved.put(String.valueOf(k), v));
            moved.put("at", 0);
            here.add(moved);
        }
        links.forEach(l -> everyone.add(str(l.get("person"))));
        @SuppressWarnings("unchecked")
        Map<String, Object> above = (Map<String, Object>) man;
        links.add(above);
        Map<String, Object> shape = SuppliedRoutes.joined(here, null, 1);
        List<Integer> offsets = SuppliedRoutes.offsets(links.size());
        List<String> who = new ArrayList<>();
        for (int i = 0; i < links.size(); i++) {
            String person = str(links.get(i).get("person"));
            who.add(person.isEmpty() || i == links.size() - 1 ? "step " + i : person);
        }
        for (Set<Integer> same : ChainShape.printedTwice(shape)) {
            same.forEach(i -> who.set(i, who.get(same.iterator().next())));
        }
        Weave.Merged once = Weave.merge(who, ChainShape.takesFrom(shape, offsets));
        List<Map<String, Object>> men = once.steps().stream().map(links::get).toList();
        List<List<Integer>> either = ChainShape.alternatives(shape).stream()
                .map(g -> g.stream().map(once.steps()::indexOf).filter(i -> i >= 0).toList()).toList();
        List<ChainShape.Block> blocks = ChainShape.blocks(Map.of("at", SuppliedRoutes.offsets(men.size()),
                "to", once.to().stream().map(List::copyOf).toList(), "alt", either), SuppliedRoutes.offsets(men.size()));
        // He is drawn already, over them all.
        return blocks == null ? null : ChainShape.draw(blocks, men).stream().skip(1).toList();
    }

    private static int frames(List<?> blocks) {
        return blocks.stream().map(b -> (Map<?, ?>) b).mapToInt(b -> b.containsKey("from") ? 1
                : b.get("arms") instanceof List<?> arms ? arms.stream().mapToInt(a -> frames((List<?>) a)).sum() : 0).sum();
    }

    /** How many stand side by side, with route {@code choice} shown where there is a choice. */
    private static int across(List<?> blocks, int choice) {
        int widest = 1;
        for (Object item : blocks) {
            Map<?, ?> block = (Map<?, ?>) item;
            int here = 1;
            if (block.get("arms") instanceof List<?> arms) {
                here = arms.stream().mapToInt(a -> across((List<?>) a, choice)).sum();
            } else if (block.get("choices") instanceof List<?> choices) {
                here = across((List<?>) choices.get(Math.min(choice, choices.size() - 1)), choice);
            } else if (block.get("weave") instanceof Map<?, ?> weave) {
                @SuppressWarnings("unchecked")
                Map<String, Object> drawn = (Map<String, Object>) weave;
                here = Weave.width(drawn);
            }
            widest = Math.max(widest, here);
        }
        return widest;
    }

    /** A route's men as links, or null where one could not be made. */
    private static List<Map<String, Object>> suppliedMen(Map<?, ?> route, Map<?, ?> leadsTo, String book, PageLocale locale) {
        Map<String, Object> drawn = new LinkedHashMap<>();
        List<Object> steps = new ArrayList<>((List<?>) route.get("people"));
        steps.add(leadsTo);
        List<?> named = (List<?>) KulayniGroups.name(steps, SuppliedRoutes.BEFORE.equals(route.get("list")) ? book : "",
                null, locale.prefix());
        addChain(drawn, named.subList(0, named.size() - 1), null, "", locale);
        if (!(drawn.get("chain") instanceof List<?> men) || men.size() != ((List<?>) route.get("people")).size()) {
            return null;
        }
        List<Map<String, Object>> out = new ArrayList<>();
        for (Object man : men) {
            @SuppressWarnings("unchecked")
            Map<String, Object> link = (Map<String, Object>) man;
            link.put("supplied", true);
            out.add(link);
        }
        return out;
    }

    /** The men al-Kulaynī said he meant by «عدة من أصحابنا», drawn under the words: he took the report from each. */
    private static void addGroupMembers(Map<String, Object> row, PageLocale locale) {
        if (!(row.get("chainBlocks") instanceof List<?> blocks)) {
            return;
        }
        Set<String> everyone = new LinkedHashSet<>(List.of(str(row.get("chainIds")).split(",")));
        int before = everyone.size();
        List<Map<String, Object>> tree = withMembers(blocks, everyone, locale);
        if (everyone.size() == before && tree.equals(blocks)) {
            return;
        }
        row.put("chainBlocks", tree);
        row.put("chainGroup", true);
        row.put("chainWidth", across(tree, 0));
        if (row.get("chainSuppliedWidths") instanceof List<?> widths) {
            row.put("chainSuppliedWidths", java.util.stream.IntStream.range(0, widths.size()).mapToObj(k -> across(tree, k)).toList());
        }
        everyone.remove("");
        row.put("chainIds", String.join(",", everyone));
    }

    private static List<Map<String, Object>> withMembers(List<?> blocks, Set<String> everyone, PageLocale locale) {
        List<Map<String, Object>> out = new ArrayList<>();
        for (Object item : blocks) {
            Map<String, Object> block = new LinkedHashMap<>();
            ((Map<?, ?>) item).forEach((k, v) -> block.put(String.valueOf(k), v));
            out.add(block);
            if (block.get("arms") instanceof List<?> arms) {
                List<List<Map<String, Object>>> lines = arms.stream()
                        .map(arm -> withMembers((List<?>) arm, everyone, locale)).toList();
                block.put("arms", lines);
                block.put("across", lines.stream().map(line -> across(line, 0)).toList());
            } else if (block.get("choices") instanceof List<?> choices) {
                block.put("choices", choices.stream().map(c -> withMembers((List<?>) c, everyone, locale)).toList());
            } else if (block.get("link") instanceof Map<?, ?> link && link.get("members") instanceof List<?> members) {
                // «عدة من أصحابنا» is a phrase, not a man: it heads the frame its men stand in, and has no box.
                out.remove(out.size() - 1);
                List<Map<String, Object>> steps = new ArrayList<>();
                for (Object one : members) {
                    Map<?, ?> member = (Map<?, ?>) one;
                    steps.add(Map.of("t", str(member.get("words")), "p", str(member.get("person")),
                            "g", str(member.get("slug")), "k", "name"));
                    everyone.add(str(member.get("person")));
                }
                Map<String, Object> drawn = new LinkedHashMap<>();
                addChain(drawn, steps, null, "", locale);
                List<List<Map<String, Object>>> arms = ((List<?>) drawn.get("chain")).stream()
                        .map(l -> List.<Map<String, Object>>of(new LinkedHashMap<>(Map.of("link", l)))).toList();
                Map<String, Object> fork = new LinkedHashMap<>();
                fork.put("style", "together");
                fork.put("meets", true);
                fork.put("arms", arms);
                fork.put("across", arms.stream().map(a -> 1).toList());
                out.add(new LinkedHashMap<>(Map.of("from", "full", "by", "group", "words", str(link.get("words")), "choices", List.of(List.of(fork)))));
            }
        }
        return out;
    }

    /** Sets the supplied routes under each man they lead to, as a part of the tree with its own heading. */
    private static List<Map<String, Object>> labelled(List<Map<String, Object>> blocks,
                                                      Map<Object, List<List<Map<String, Object>>>> routes, boolean inArm) {
        List<Map<String, Object>> out = new ArrayList<>();
        for (Map<String, Object> plain : blocks) {
            Map<String, Object> block = new LinkedHashMap<>(plain);
            if (block.get("arms") instanceof List<?> arms) {
                List<List<Map<String, Object>>> lines = arms.stream().map(arm -> {
                    @SuppressWarnings("unchecked")
                    List<Map<String, Object>> line = (List<Map<String, Object>>) arm;
                    return labelled(line, routes, true);
                }).toList();
                block.put("arms", lines);
                block.put("across", lines.stream().map(line -> across(line, 0)).toList());
            }
            out.add(block);
            if (routes.containsKey(block.get("index"))) {
                out.add(Map.of("from", inArm ? "short" : "full", "choices", routes.get(block.get("index"))));
            }
        }
        return out;
    }

    /**
     * The men an undecided step could be, each with the page that would settle it. Built
     * the way a {@code man} link is, so a candidate lands on the same URL the identified
     * step would have. Anything without a person id is skipped; a name the index could not
     * supply falls back to the id rather than an empty link.
     */
    private static List<Map<String, String>> candidatesOf(Object stored, PageLocale locale) {
        List<Map<String, String>> found = new ArrayList<>();
        if (!(stored instanceof List<?> items)) {
            return found;
        }
        for (Object item : items) {
            if (!(item instanceof Map<?, ?> raw)) {
                continue;
            }
            String person = str(raw.get("p"));
            if (person.isBlank()) {
                continue;
            }
            String slug = str(raw.get("g"));
            String name = str(raw.get("n"));
            Map<String, String> candidate = new LinkedHashMap<>();
            candidate.put("person", person);
            candidate.put("name", name.isBlank() ? person : name);
            // The epithet is stored in English only; the Arabic name already carries the
            // nisba it is taken from, so the Arabic page shows the name alone.
            candidate.put("title", locale.isArabic() ? "" : str(raw.get("h")));
            candidate.put("href", locale.prefix() + "/narrator/" + person
                    + (slug.isBlank() ? "" : "/" + slug));
            found.add(candidate);
        }
        return found;
    }

    /**
     * The sidecar rows, in the order and with the icons the search card uses.
     *
     * <p>Book, volume, part and chapter each carry a URL. Section is the one level with
     * no page of its own, so it renders as plain text rather than as a link that leads
     * nowhere. Part was plain text too until part pages existed; it is a link now.
     */
    private List<Map<String, String>> metadataRows(Map<String, Object> source, String number,
                                                   PageLocale locale) {
        String book = str(source.get("book"));
        String volume = str(source.get("volume"));
        String chapter = str(source.get("chapter"));

        Optional<BookCatalog.Book> catalogued = catalog.bookByName(book);
        String bookUrl = catalogued.map(b -> "/books/" + b.slug()).orElse(null);
        String volumeUrl = bookUrl == null || volume.isBlank() || catalogued.get().volumes().size() <= 1
                ? null : bookUrl + "/volume/" + encode(volume);
        String chapterUrl = catalog.chapterFor(book, volume, str(source.get("part")),
                str(source.get("section")), chapter).map(BookCatalog.Chapter::url).orElse(null);
        // Matched within the volume: the same part title recurs across volumes, and the
        // catalogue disambiguates the slugs accordingly.
        String partTitle = str(source.get("part"));
        String partUrl = partTitle.isBlank() ? null : catalogued
                .flatMap(b -> b.partsInVolume(volume).stream()
                        .filter(candidate -> partTitle.equals(candidate.title()))
                        .findFirst())
                .map(BookCatalog.Part::url)
                .orElse(null);

        List<Map<String, String>> rows = new ArrayList<>();
        addRow(rows, "fa fa-hashtag", label("card.hadithNumber", locale), number, null, locale);
        addRow(rows, "fa fa-book", label("filter.book", locale),
                localised(source, "book", book, locale), bookUrl, locale);
        addRow(rows, "fa fa-layer-group", label("filter.volume", locale), volume, volumeUrl, locale);
        addRow(rows, "fa fa-bookmark", label("filter.section", locale),
                localised(source, "section", str(source.get("section")), locale), null, locale);
        addRow(rows, "fa fa-clone", label("filter.part", locale),
                localised(source, "part", partTitle, locale), partUrl, locale);
        addRow(rows, "fa fa-heading", label("filter.chapter", locale),
                localised(source, "chapter", chapter, locale), chapterUrl, locale);
        addRow(rows, "fa fa-arrow-right-from-bracket", label("js.source", locale),
                localised(source, "source", str(source.get("source")), locale), null, locale);
        addRow(rows, "fa fa-quote-right", label("js.citedFrom", locale),
                localised(source, "cited_from", str(source.get("cited_from")), locale), null, locale);
        addRow(rows, "fa fa-pen-to-square", label("card.edition", locale),
                localised(source, "edition", str(source.get("edition")), locale), null, locale);
        addRow(rows, "fa fa-building", label("card.publisher", locale),
                localised(source, "publisher", str(source.get("publisher")), locale), null, locale);
        return rows;
    }

    /** "Al-Kafi · Vol. 2 · #829": the head of the card on a phone. No hash in Arabic, where
     * it is no convention and would land on the wrong side of the numeral. */
    private String reference(String bookLabel, String volume, String number, PageLocale locale) {
        List<String> parts = new ArrayList<>();
        parts.add(bookLabel);
        if (!volume.isBlank()) {
            parts.add(messages.getMessage("card.volumeShort",
                    new Object[]{LocaleDigits.in(locale, volume)}, "Vol. {0}", locale.locale()));
        }
        if (!number.isBlank()) {
            parts.add(locale.isArabic() ? LocaleDigits.in(locale, number) : "#" + number);
        }
        return String.join(" · ", parts);
    }

    private String label(String key, PageLocale locale) {
        return messages.getMessage(key, null, key, locale.locale());
    }

    /**
     * A narration's notes, which follow a stricter rule than the rest.
     *
     * <p>Every other field falls back to its English when there is no Arabic: a chapter
     * named in English is still a usable citation. A note is not a name, it is an essay —
     * the fifteen that exist run to 3,680 characters of translator's commentary — and
     * dropping one of those into an Arabic page is not a citation the reader can still
     * use, it is a wall of English. So the Arabic site shows a note only when the note
     * itself has been translated.
     *
     * <p>The pair is notes/notes_ar, like every other translated field on the document.
     */
    private static String notesFor(Map<String, Object> source, PageLocale locale) {
        if (!locale.isArabic()) {
            return str(source.get("notes"));
        }
        return str(source.get("notes_ar"));
    }

    /**
     * The Arabic reading of a field where the index holds one.
     *
     * <p>Falling back to the English is deliberate: a blank row would hide a level of
     * the citation, and a reader who can see the chapter is in English can still use it.
     */
    private static String localised(Map<String, Object> source, String field, String english,
                                    PageLocale locale) {
        if (!locale.isArabic()) {
            return english;
        }
        String arabic = str(source.get(field + "_ar"));
        return arabic.isBlank() ? english : arabic;
    }

    private static void addRow(List<Map<String, String>> rows, String icon, String label,
                               String value, String url, PageLocale locale) {
        if (value == null || value.isBlank()) {
            return;
        }
        Map<String, String> row = new LinkedHashMap<>();
        row.put("icon", icon);
        row.put("label", label);
        // Values carrying a number -- the hadith number, the volume, a section written
        // as "al-qism 1" -- were the last Latin left on an otherwise Arabic panel.
        row.put("value", LocaleDigits.in(locale, value));
        if (url != null) {
            row.put("url", locale.prefix() + url);
        }
        rows.add(row);
    }

    private List<Map<String, String>> topicTags(Map<String, Object> source, String tagBase,
                                               PageLocale locale) {
        List<Map<String, String>> tags = new ArrayList<>();
        if (!(source.get("topic_tags") instanceof List<?> raw) || tagBase == null) {
            return tags;
        }
        for (Object slug : raw) {
            String value = str(slug);
            if (value.isBlank()) {
                continue;
            }
            tags.add(Map.of("label", topicLabels.label(value, locale),
                    // Prefixed like every other link the card carries: a tag pill on an
                    // Arabic page filters the Arabic chapter, not the English one.
                    // A fragment, so the chapter has one URL however many topics it holds;
                    // chapter-filter.js picks the topic from it.
                    "url", locale.prefix() + tagBase + "#tag=" + encode(value)));
        }
        return tags;
    }

    private static List<String> tagSlugs(Map<String, Object> source) {
        if (!(source.get("topic_tags") instanceof List<?> raw)) {
            return List.of();
        }
        return raw.stream().map(HadithCardFactory::str).filter(v -> !v.isBlank()).toList();
    }

    private static String reportHref(String id, String book, String number, String baseUrl) {
        String descriptor = (book + (number.isBlank() ? "" : " #" + number)).trim();
        return "/contact?about=narration&id=" + encode(id)
                + "&label=" + encode(descriptor.isBlank() ? "Hadith " + id : descriptor)
                + "&url=" + encode(baseUrl + "/hadith/" + id);
    }

    private String write(Object value) {
        try {
            return JSON.writeValueAsString(value);
        } catch (Exception e) {
            LOGGER.warn("Could not serialise card data", e);
            return "{}";
        }
    }

    static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8).replace("+", "%20");
    }

    private static String stripHtml(String html) {
        return html == null ? "" : html.replaceAll("<[^>]*>", " ").replaceAll("\\s+", " ").trim();
    }

    private static String firstNonBlank(String first, String second) {
        return first != null && !first.isBlank() ? first : (second == null ? "" : second);
    }

    private static String str(Object value) {
        return value == null ? "" : value.toString();
    }
}
