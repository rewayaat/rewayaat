package com.rewayaat.mcp;

import com.rewayaat.core.ChainShape;
import com.rewayaat.core.KulayniGroups;
import com.rewayaat.core.SuppliedRoutes;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * A narration's chain of transmission, shaped for a model that has to say who is in it and how
 * sure the site is.
 *
 * <p>The data is {@code chain_people}, written offline by the resolver: every step of the
 * isnād in the order it is printed, including the ones that resolved to nobody. This class
 * sorts those answers into five statuses and does not decide anything itself. Two rules follow
 * from that and are the point of the class:
 *
 * <ul>
 *   <li><b>A step is {@code identified} only when the resolver stored a person for it.</b>
 *       Everything else is one of four kinds of unanswered step, and each says which kind.
 *       There is no path by which a guess becomes a name.</li>
 *   <li><b>How the man was reached travels with the identification.</b> A plain name that only
 *       one man is filed under and no other man answers to ({@code sole_name}) is not the
 *       same claim as one his filing merely won ({@code filed_under}), nor as a name several men hold
 *       and the resolver chose between ({@code context}), nor as a bare name that in this
 *       author's chains is taken to mean one particular man ({@code convention}). The audits
 *       measured them at different accuracies, so the output keeps them apart.</li>
 * </ul>
 *
 * <p>A chain that splits says so step by step ({@code takes_from}), from {@code chain_shape}.
 *
 * <p>Steps keep the order the chain is printed in, which is the reverse of the order the
 * report travelled: the first is the compiler's own source and the last is nearest the Imam.
 * That is said in the output, because a model that assumes the other direction will misreport
 * who heard from whom.
 *
 * <p>English is not resolved a second time. The English chain is aligned against the Arabic
 * one, so {@code chain_links_en} holds spans only for the names that were linked, and a step
 * the Arabic left unanswered has no English span at all. Such a step is given in Arabic, and
 * says so, rather than being dropped or having English invented for it.
 */
public final class ChainView {

    public static final String ARABIC = "ar";
    public static final String ENGLISH = "en";
    /**
     * English first, with the Arabic words and name beside it. For {@code fetch}, whose
     * schema ChatGPT fixes at one argument and so cannot take a language.
     */
    public static final String BOTH = "both";

    /** The ways a link was reached, as stored in {@code chain_people.o}, in the output's words. */
    private static final String SOLE_NAME = "sole_name";
    private static final String FILED_UNDER = "filed_under";
    private static final String CONTEXT = "context";
    private static final String CONVENTION = "convention";
    private static final String UNRECORDED = "unrecorded";

    private static final String ORDER = "Steps are in the order the chain is printed: the first "
            + "is the compiler's own source and the last is nearest the Imam. The report "
            + "travelled the other way.";

    private static final String SPLIT_ORDER = "This chain splits into routes. Steps are numbered "
            + "in the order the chain is printed, from the compiler's side towards the Imam, but "
            + "a step did not always take from the one after it: takes_from says whom each step "
            + "took the report from. A step with no takes_from is where a route begins.";
    private static final String UNCLEAR_ORDER = "This chain splits into routes, and the text does "
            + "not show how they join. Steps are in the order the chain is printed, from the "
            + "compiler's side towards the Imam. Do not say who took from whom.";

    /** The status of a place where the book itself says names were left out. */
    private static final String NAMES_LEFT_OUT = "names_left_out";

    private ChainView() {
    }

    /** One step of a chain before it is given names. */
    record Step(int index, String person, String slug, String kind, String outcome,
                String arabic, String english, String refersTo, String refNumber,
                String quotedFrom, int alsoAnswering, Object members, boolean either, int at) {

        /** The five things a step can be, decided only from what the resolver stored. */
        String status() {
            if (!quotedFrom.isEmpty() || "backref_chain".equals(kind)) {
                return "reference";
            }
            if (ChainShape.GAP.equals(kind)) {
                return NAMES_LEFT_OUT;
            }
            if ("collective".equals(kind) || "collective".equals(outcome)) {
                return "group";
            }
            if (!person.isEmpty()) {
                return "identified";
            }
            return "several".equals(outcome) ? "ambiguous" : "unidentified";
        }

        String basis() {
            return switch (outcome) {
                // `one` means one man was filed under the name. Where other men answer to it
                // too - their entries mention it, so the resolver never weighed them against
                // his filing - saying only one man bears it would be false. The loader counts
                // them; see chain_resolve.contested_by.
                case "one" -> alsoAnswering > 0 ? FILED_UNDER : SOLE_NAME;
                case "chosen" -> CONTEXT;
                case "convention" -> CONVENTION;
                default -> UNRECORDED;
            };
        }
    }

    /** Every narrator id the chain names, so a caller can fetch their names in one read. */
    public static Set<String> personIds(Map<String, Object> source) {
        Set<String> ids = new LinkedHashSet<>();
        for (Step step : steps(source)) {
            if (!step.person().isEmpty() && "identified".equals(step.status())) {
                ids.add(step.person());
            }
        }
        more(source).forEach(chain -> ids.addAll(personIds(chain)));
        supplied(source).forEach(chain -> ids.addAll(personIds(chain)));
        return ids;
    }

    /** The chains printed after the narration, each as if it were a narration with that chain alone. */
    private static List<Map<String, Object>> more(Map<String, Object> source) {
        List<Map<String, Object>> chains = new ArrayList<>();
        for (Map<?, ?> row : rows(source.get(ChainShape.MORE))) {
            Map<String, Object> alone = new LinkedHashMap<>();
            alone.put("book", source.get("book"));
            alone.put("arabic", source.get("arabic"));
            alone.put("chain_people", row.get("people"));
            alone.put(ChainShape.FIELD, row.get("shape"));
            alone.put(RELATION, ChainShape.SEPARATE.equals(row.get("kind")) ? SEPARATE_REPORT : ANOTHER_ROUTE);
            chains.add(alone);
        }
        return chains;
    }

    /**
     * The compiler's own ways to the man the chain opens with, each as a chain that ends with him.
     */
    private static List<Map<String, Object>> supplied(Map<String, Object> source) {
        List<Map<String, Object>> chains = new ArrayList<>();
        for (Map<?, ?> route : SuppliedRoutes.of(source)) {
            List<Object> men = new ArrayList<>((List<?>) route.get("people"));
            men.add(((List<?>) source.get("chain_people")).get(((Number) route.get("at")).intValue()));
            List<Map<String, Object>> people = new ArrayList<>();
            for (Object man : men) {
                Map<String, Object> step = new LinkedHashMap<>();
                ((Map<?, ?>) man).forEach((k, v) -> step.put(String.valueOf(k), v));
                step.put("s", people.size());
                people.add(step);
            }
            List<Object> to = new ArrayList<>((List<?>) route.get("to"));
            to.add(List.of());
            Map<String, Object> shape = new LinkedHashMap<>();
            shape.put("at", SuppliedRoutes.offsets(people.size()));
            shape.put("to", to);
            shape.put("same", route.get("same"));
            shape.put("alt", route.get("alt"));
            Map<String, Object> alone = new LinkedHashMap<>();
            alone.put("chain_people", people);
            alone.put(ChainShape.FIELD, shape);
            alone.put("entry", NarrationView.str(route.get("entry")));
            alone.put("list", route.get("list"));
            alone.put("covers", route.get("covers"));
            alone.put("words", route.get("words"));
            alone.put("page", route.get("page"));
            chains.add(alone);
        }
        return chains;
    }

    private static final String SUPPLIED = "Not printed with this narration. Al-Saduq opens a narration with "
            + "the man whose book he took it from, and gives his own route to that man once, in the mashyakha "
            + "at the end of the book. This is that route; its last step is the man the printed chain opens "
            + "with. Say it comes from the mashyakha when you use it.";

    private static final String SUPPLIED_BEFORE = "Not printed with this narration. Compilers often leave out the "
            + "head of a chain where it is the same as in a narration just before, and open with 'by this chain', with "
            + "'from him', or with a man further along. These steps are the head as that earlier narration (source_url) "
            + "gives it. The last step of each route is where the printed chain takes over; where that step is a "
            + "reference, the text names nobody after 'by this chain' and the route is the whole chain. Say these steps "
            + "come from the earlier chain when you use them.";

    private static final String SUPPLIED_TUSI = "Not printed with this narration. Al-Tusi usually opens a chain "
            + "with the author whose book he is quoting, and lists his own routes to those authors once, in the "
            + "mashyakha at the end of the Tahdhib and the Istibsar. The last step of each route is the man the "
            + "printed chain opens with. Where there are several routes to one man, al-Tusi does not say which "
            + "one this narration came by: do not present one of them as its chain. Say it comes from the "
            + "mashyakha when you use it.";
    private static final Map<Object, String> TUSI_COVERS = Map.of(
            "all", "what he quotes from this man",
            "book", "what he took from this man's own book",
            "some", "some of what he quotes from this man; he does not say which");

    private static final String RELATION = "relation";
    private static final String ANOTHER_ROUTE = "Another chain the book gives for this same report. Where it "
            + "stops at a man who is also in the main chain, it goes on from him as the main chain does.";
    private static final String SEPARATE_REPORT = "The chain of a different report printed in the same entry. "
            + "It is not another route of the main one.";

    /** Whether the narration carries any resolved chain at all. */
    public static boolean hasChain(Map<String, Object> source) {
        return !steps(source).isEmpty();
    }

    /**
     * The chain as the connector returns it.
     *
     * @param language {@code en} or {@code ar}; the language the words and names are given in
     * @param names narrator id to the record {@code NarratorService.names} returns; a man
     *        missing from it is still identified, by id and page, just not by name
     */
    public static Map<String, Object> isnad(Map<String, Object> source, String language,
                                            Map<String, Map<String, Object>> names,
                                            String baseUrl) {
        boolean english = !ARABIC.equals(language);
        boolean both = BOTH.equals(language);
        List<Step> steps = steps(source);
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("language", both ? "en+ar" : english ? ENGLISH : ARABIC);
        if (steps.isEmpty()) {
            out.put("steps", List.of());
            out.put("note", "No analysed chain is recorded for this narration. That does not "
                    + "mean it has none: some books give no chain (Nahj al-Balagha is sayings, "
                    + "not transmitted reports), and in others a chain that is printed has not "
                    + "been analysed. Read the Arabic text for it.");
            return out;
        }

        List<Map<String, Object>> rows = new ArrayList<>();
        Set<String> legend = new LinkedHashSet<>();
        int identified = 0;
        int fallback = 0;
        Map<String, Integer> bases = new LinkedHashMap<>();
        Map<String, Integer> unanswered = new LinkedHashMap<>();

        for (Step step : steps) {
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("step", step.index());
            String words = english && !step.english().isEmpty() ? step.english() : step.arabic();
            row.put("words", words);
            if (english && step.english().isEmpty()) {
                row.put("words_language", ARABIC);
                fallback++;
            } else if (both) {
                row.put("words_ar", step.arabic());
            }
            String status = step.status();
            row.put("status", status);
            if (!step.kind().isEmpty() && !"name".equals(step.kind())
                    && !"backref_chain".equals(step.kind()) && !"collective".equals(step.kind())
                    && !ChainShape.GAP.equals(step.kind())) {
                row.put("kind", kindLabel(step.kind()));
            }
            if ("identified".equals(status)) {
                identified++;
                row.put("narrator", narrator(step, language, names, baseUrl));
                row.put("basis", step.basis());
                bases.merge(step.basis(), 1, Integer::sum);
                legend.add(step.basis());
            } else {
                unanswered.merge(status, 1, Integer::sum);
                legend.add(status);
            }
            if (step.members() instanceof List<?> men) {
                row.put("members", men.stream().map(man -> member((Map<?, ?>) man, baseUrl)).toList());
                row.put("members_from", MEMBERS_FROM);
            } else if (step.either()) {
                row.put("members_note", "Al-Kulayni said who this group is, but his list depends on "
                        + "which Ahmad b. Muhammad comes next, and that is undecided here.");
            }
            if (!step.refersTo().isEmpty()) {
                Map<String, Object> refers = new LinkedHashMap<>();
                refers.put("id", step.refersTo());
                if (!step.refNumber().isEmpty()) {
                    refers.put("number", step.refNumber());
                }
                refers.put("url", NarrationView.url(step.refersTo(), baseUrl));
                row.put("refers_to", refers);
            }
            if (!step.quotedFrom().isEmpty()) {
                row.put("quoted_from", step.quotedFrom());
            }
            rows.add(row);
        }

        out.put("order", order(source.get(ChainShape.FIELD), steps, rows));
        out.put("steps", rows);
        out.put("summary", summary(steps.size(), identified, bases, unanswered));
        Map<String, String> explained = new LinkedHashMap<>();
        for (String key : legend) {
            explained.put(key, LEGEND.get(key));
        }
        List<Map<String, Object>> others = new ArrayList<>();
        for (Map<String, Object> chain : more(source)) {
            Map<String, Object> shown = isnad(chain, language, names, baseUrl);
            Map<String, Object> other = new LinkedHashMap<>();
            other.put(RELATION, chain.get(RELATION));
            other.put("order", shown.get("order"));
            other.put("steps", shown.get("steps"));
            others.add(other);
            if (shown.get("legend") instanceof Map<?, ?> theirs) {
                theirs.forEach((code, meaning) -> explained.putIfAbsent(String.valueOf(code), String.valueOf(meaning)));
            }
        }
        if (!others.isEmpty()) {
            out.put("other_chains", others);
        }
        boolean tusi = false;
        boolean before = false;
        List<Map<String, Object>> routes = new ArrayList<>();
        for (Map<String, Object> chain : supplied(source)) {
            Map<String, Object> shown = isnad(chain, language, names, baseUrl);
            Map<String, Object> route = new LinkedHashMap<>();
            if (SuppliedRoutes.TUSI.equals(chain.get("list"))) {
                tusi = true;
                route.put("source", "al-Tusi's mashyakha, as quoted in Wasa'il al-Shi'a 30:" + chain.get("page"));
                route.put("source_words", chain.get("words"));
                route.put("covers", TUSI_COVERS.getOrDefault(chain.get("covers"), ""));
            } else {
                before = SuppliedRoutes.BEFORE.equals(chain.get("list"));
                route.put("source_url", NarrationView.url(NarrationView.str(chain.get("entry")), baseUrl));
            }
            route.put("order", shown.get("order"));
            route.put("steps", shown.get("steps"));
            routes.add(route);
            if (shown.get("legend") instanceof Map<?, ?> theirs) {
                theirs.forEach((code, meaning) -> explained.putIfAbsent(String.valueOf(code), String.valueOf(meaning)));
            }
        }
        if (before) {
            out.put("from_earlier_chain", Map.of("note", SUPPLIED_BEFORE, "routes", routes));
        } else if (!routes.isEmpty()) {
            out.put("from_mashyakha", Map.of("note", tusi ? SUPPLIED_TUSI : SUPPLIED, "routes", routes));
        }
        out.put("legend", explained);
        if (fallback > 0) {
            out.put("note", fallback + (fallback == 1 ? " step is" : " steps are") + " given in "
                    + "Arabic because the English translation does not carry that step as a "
                    + "linked name - a name the translator dropped, or one the books leave "
                    + "unanswered. The English words are aligned to the Arabic, not resolved "
                    + "separately.");
        }
        return out;
    }

    /**
     * How the steps join, and, on a chain that splits, whom each step took from. Printed order
     * alone would make a model say that the last man of one route heard from the first of the next.
     */
    private static String order(Object shape, List<Step> steps, List<Map<String, Object>> rows) {
        if (!(shape instanceof Map<?, ?>)) {
            return ORDER;
        }
        List<Set<Integer>> from = ChainShape.takesFrom(shape, steps.stream().map(Step::at).toList());
        if (from == null) {
            return UNCLEAR_ORDER;
        }
        for (int i = 0; i < rows.size(); i++) {
            if (!from.get(i).isEmpty()) {
                rows.get(i).put("takes_from", numbered(from.get(i)));
            }
        }
        for (Set<Integer> pair : ChainShape.printedTwice(shape)) {
            int first = pair.iterator().next();
            pair.stream().skip(1).forEach(i -> rows.get(i).put("same_man_as_step", first + 1));
        }
        for (Set<Integer> group : ChainShape.alternatives(shape)) {
            group.forEach(i -> rows.get(i).put("one_or_the_other", numbered(group)));
        }
        return SPLIT_ORDER;
    }

    private static List<Integer> numbered(Set<Integer> steps) {
        return steps.stream().map(i -> i + 1).toList();
    }

    private static final String MEMBERS_FROM = "Al-Kulayni's own list for this source, reported by "
            + "al-Allama al-Hilli in Khulasat al-aqwal.";

    private static Map<String, Object> member(Map<?, ?> man, String baseUrl) {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("name", man.get("name"));
        String href = NarrationView.str(man.get("href"));
        if (!href.isEmpty()) {
            out.put("id", href.split("/")[2]);
            out.put("url", baseUrl + href);
        }
        return out;
    }

    /**
     * Adds an {@code isnad} to each already-shaped narration, with one name lookup for the
     * whole page rather than one per narration. {@code shaped} is parallel to {@code sources}.
     */
    public static void attach(List<NarrationRepository.Narration> sources,
                              List<Map<String, Object>> shaped, String language,
                              com.rewayaat.service.NarratorService narrators, String baseUrl) {
        Set<String> ids = new LinkedHashSet<>();
        for (NarrationRepository.Narration narration : sources) {
            ids.addAll(personIds(narration.source()));
        }
        Map<String, Map<String, Object>> names = narrators.names(ids);
        for (int i = 0; i < sources.size(); i++) {
            shaped.get(i).put("isnad", isnad(sources.get(i).source(), language, names, baseUrl));
        }
    }

    /**
     * Where one man stands in one narration: each step that is his, with how he was reached.
     * A man can stand twice in a chain, so this is a list.
     */
    public static List<Map<String, Object>> placesOf(Map<String, Object> source, String personId,
                                                     String language) {
        boolean english = !ARABIC.equals(language);
        List<Step> steps = steps(source);
        List<Map<String, Object>> places = new ArrayList<>();
        for (Step step : steps) {
            if (!personId.equals(step.person()) || !"identified".equals(step.status())) {
                continue;
            }
            Map<String, Object> place = new LinkedHashMap<>();
            place.put("step", step.index());
            place.put("of", steps.size());
            String words = english && !step.english().isEmpty() ? step.english() : step.arabic();
            place.put("words", words);
            if (english && step.english().isEmpty()) {
                place.put("words_language", ARABIC);
            }
            place.put("basis", step.basis());
            if (!step.kind().isEmpty() && !"name".equals(step.kind())) {
                place.put("kind", kindLabel(step.kind()));
            }
            places.add(place);
        }
        for (Map<String, Object> chain : more(source)) {
            for (Map<String, Object> place : placesOf(chain, personId, language)) {
                place.put("in_other_chain", chain.get(RELATION));
                places.add(place);
            }
        }
        return places;
    }

    /** What each {@code basis} and each status means, given once per result and only if used. */
    static final Map<String, String> LEGEND = Map.of(
            SOLE_NAME, "Only one man in the Rijal books bears this name.",
            FILED_UNDER, "Only one man is filed under this name, and he is the one named here, "
                    + "but other men's entries mention the same name. The books' own filing "
                    + "was followed; it was not weighed against those men. Check it against "
                    + "the chain before resting anything on it.",
            CONTEXT, "Several men bear this name; this one was chosen because the books show "
                    + "him transmitting with the neighbouring name in a chain. A weaker "
                    + "identification than sole_name.",
            CONVENTION, "A bare name that, in this author's chains, is conventionally taken to "
                    + "mean one particular man. It rests on that convention, not on the name "
                    + "alone.",
            UNRECORDED, "A man was linked but the data does not record how.",
            "unidentified", "A step the books do not let us name: no Rijal entry is filed under "
                    + "these words. Left unanswered on purpose; not a missing record.",
            "ambiguous", "Several men bear this name and nothing in the books chooses between "
                    + "them. Left unanswered rather than guessed.",
            "group", "A group or a person the chain does not name (for example 'some of our "
                    + "companions'). One exception: al-Kulayni said who he meant by 'a number of "
                    + "our companions' (ʿidda min aṣḥābinā) in al-Kafi, by the man they narrate from.",
            NAMES_LEFT_OUT, "The book says here, with 'he raised it' (rafaʿahu) or 'by his chain' "
                    + "(bi-isnādihi), that names between the two steps were left out. Not a man; "
                    + "the steps on either side did not necessarily meet.",
            "reference", "Points to an earlier chain (for example 'by this chain') or to a "
                    + "chain in another book; it is not a man.");

    /** The explanations for the given codes, in the order given, skipping any not recognised. */
    public static Map<String, String> legend(Iterable<String> codes) {
        Map<String, String> explained = new LinkedHashMap<>();
        for (String code : codes) {
            if (LEGEND.containsKey(code)) {
                explained.put(code, LEGEND.get(code));
            }
        }
        return explained;
    }

    private static String summary(int total, int identified, Map<String, Integer> bases,
                                  Map<String, Integer> unanswered) {
        StringBuilder text = new StringBuilder();
        text.append(total).append(total == 1 ? " step" : " steps").append("; ")
                .append(identified).append(" identified");
        if (!bases.isEmpty()) {
            List<String> parts = new ArrayList<>();
            bases.forEach((basis, count) -> parts.add(count + " by " + basis));
            text.append(" (").append(String.join(", ", parts)).append(")");
        }
        int open = unanswered.values().stream().mapToInt(Integer::intValue).sum();
        text.append("; ").append(open).append(" not identified");
        if (open > 0) {
            List<String> parts = new ArrayList<>();
            unanswered.forEach((status, count) -> parts.add(count + " " + status));
            text.append(" (").append(String.join(", ", parts)).append(")");
        }
        return text.append(".").toString();
    }

    private static String kindLabel(String kind) {
        return switch (kind) {
            case "imam" -> "imam";
            case "relative" -> "relative";
            case "backref_man" -> "back_reference";
            default -> kind;
        };
    }

    private static Map<String, Object> narrator(Step step, String language,
                                                Map<String, Map<String, Object>> names,
                                                String baseUrl) {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("id", step.person());
        boolean both = BOTH.equals(language);
        Map<String, Object> record = names == null ? null : names.get(step.person());
        if (record != null) {
            String ar = NarrationView.str(com.rewayaat.service.Honorifics.titled(record.get("display_ar"), step.person(), true));
            String en = NarrationView.str(com.rewayaat.service.Honorifics.titled(record.get("display_en"), step.person(), false));
            String name = ARABIC.equals(language) ? (ar.isEmpty() ? en : ar)
                    : (en.isEmpty() ? ar : en);
            if (!name.isEmpty()) {
                out.put("name", name);
            }
            if (both && !ar.isEmpty()) {
                out.put("name_ar", ar);
            }
        }
        String slug = step.slug().isEmpty() && record != null
                ? NarrationView.str(record.get("slug")) : step.slug();
        out.put("url", baseUrl + "/narrator/" + step.person() + (slug.isEmpty() ? "" : "/" + slug));
        return out;
    }

    /** Parses {@code chain_people} into steps, in printed order, with English aligned to them. */
    static List<Step> steps(Map<String, Object> source) {
        List<Map<?, ?>> people = rows(KulayniGroups.name(source.get("chain_people"),
                NarrationView.str(source.get("book")), String.valueOf(source.get("arabic")), ""));
        if (people.isEmpty()) {
            return List.of();
        }
        people.sort(Comparator.comparingInt(row -> number(row.get("s"))));
        List<Map<?, ?>> english = rows(source.get("chain_links_en"));
        english.sort(Comparator.comparingInt(row -> number(row.get("s"))));

        List<Step> steps = new ArrayList<>();
        int cursor = 0;
        int index = 0;
        for (Map<?, ?> row : people) {
            String words = NarrationView.str(row.get("t"));
            if (words.isEmpty()) {
                continue;
            }
            String person = NarrationView.str(row.get("p"));
            // The English side is matched by person, walking forward, so a man who stands
            // twice in one chain gets his two English spans in order and not the first twice.
            String englishWords = "";
            if (!person.isEmpty()) {
                for (int at = cursor; at < english.size(); at++) {
                    if (person.equals(NarrationView.str(english.get(at).get("p")))) {
                        englishWords = NarrationView.str(english.get(at).get("t"));
                        cursor = at + 1;
                        break;
                    }
                }
            }
            steps.add(new Step(++index, person, NarrationView.str(row.get("g")),
                    NarrationView.str(row.get("k")), NarrationView.str(row.get("o")),
                    words, englishWords, NarrationView.str(row.get("r")),
                    NarrationView.str(row.get("rn")), NarrationView.str(row.get("qf")),
                    count(row.get("a")), row.get(KulayniGroups.MEMBERS),
                    row.get(KulayniGroups.EITHER) != null, number(row.get("s"))));
        }
        return steps;
    }

    private static List<Map<?, ?>> rows(Object raw) {
        List<Map<?, ?>> rows = new ArrayList<>();
        if (raw instanceof List<?> list) {
            for (Object item : list) {
                if (item instanceof Map<?, ?> map) {
                    rows.add(map);
                }
            }
        }
        return rows;
    }

    /** A count, nought when the key is absent - unlike {@link #number}, whose default is the
     * end of the sort order. A step without {@code a} is a name no other man answers to. */
    private static int count(Object value) {
        return value instanceof Number n ? Math.max(n.intValue(), 0) : 0;
    }

    private static int number(Object value) {
        if (value instanceof Number n) {
            return n.intValue();
        }
        try {
            return Integer.parseInt(String.valueOf(value).trim());
        } catch (RuntimeException ex) {
            return Integer.MAX_VALUE;
        }
    }
}
