package com.rewayaat.service;

import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * «Did this man narrate to or from him?», asked on a narrator's own page by any name.
 *
 * <p>His lists print each man once, under the name he is headed by, and al-Bazanti is not
 * found by «Bazanti» in a list that says «Ahmad ibn Muhammad ibn Abi Nasr». So the names are
 * searched the way the main search does, and the answer says which rows of his lists to keep.
 * A man who is known but not linked to him is said to be exactly that.
 */
@Service
public class NarratorFinder {

    private static final int OTHERS = 4;
    private static final int BETWEEN = 3;
    /** Fewer narrations than this and a step may be one chain with a man dropped from it. */
    private static final int A_REAL_STEP = 3;

    private final NarratorService narrators;
    private final FamilyChains familyChains;

    public NarratorFinder(NarratorService narrators, FamilyChains familyChains) {
        this.narrators = narrators;
        this.familyChains = familyChains;
    }

    /** What one man's page and the other's say of the two of them; empty lists where nothing. */
    private record Link(List<Map<String, Object>> from, List<Map<String, Object>> to) {
        boolean none() {
            return from.isEmpty() && to.isEmpty();
        }
    }

    /** The answer for one query, or null where there is no such narrator. */
    public Map<String, Object> find(String id, String query) {
        Map<String, Object> self = narrators.getNarrator(id);
        if (self == null) {
            return null;
        }
        Set<String> listed = new LinkedHashSet<>();
        for (String side : List.of("from", "to")) {
            rows(self, id, side).forEach(r -> listed.add(idOf(r)));
        }
        listed.remove(null);
        listed.remove(id);

        List<Map<String, Object>> matches = new ArrayList<>();
        List<Map<String, Object>> linked = new ArrayList<>();
        List<Map<String, Object>> others = new ArrayList<>();
        Set<String> seen = new LinkedHashSet<>(Set.of(id));
        // Punctuation alone names nobody, and must not keep every row as if it named them all.
        boolean asked = !NameMatch.words(query).isEmpty();
        Map<String, Object> among = asked && !listed.isEmpty()
                ? narrators.search(query, 1, listed.size(), listed) : Map.of("named", true);
        Map<String, Object> everyone = asked ? narrators.search(query, 1, OTHERS + 1) : Map.of("named", true);
        if (!among.containsKey("named") || !everyone.containsKey("named")) {
            // The search failed, which is not the same as nobody answering to the name.
            throw new IllegalStateException("Narrator search is unavailable");
        }
        List<Map<String, Object>> found = new ArrayList<>(men(among));
        if (!Boolean.FALSE.equals(everyone.get("named"))) {
            // A word three thousand men share names nobody, so only his own lists answer it.
            found.addAll(men(everyone));
        }
        // Judged together: «Abu Nasr» in his lists is no answer to «Abu Basir» when the real
        // Abu Basir is known, only not linked to him.
        found = NameMatch.plainly(found, query);
        for (Map<String, Object> man : found) {
            String other = String.valueOf(man.get("person_id"));
            if (!seen.add(other)) {
                continue;
            }
            if (listed.contains(other)) {
                Map<String, Object> match = named(man);
                match.put("matched", man.get("matched"));
                matches.add(match);
                continue;
            }
            // The other's page is read too: a pair can be recorded on one side only.
            Map<String, Object> his = narrators.getNarrator(other);
            Link link = link(self, id, his, other);
            if (!link.none()) {
                linked.add(linkedRow(man, link));
            } else if (others.size() < OTHERS) {
                Map<String, Object> row = brief(man);
                row.put("between", between(self, id, his, other));
                others.add(row);
            }
        }
        Map<String, Object> out = new LinkedHashMap<>();
        // Rows his lists already hold, those only the other man's page records, and those of
        // the name with no link to him.
        out.put("matches", matches);
        out.put("linked", linked);
        out.put("others", others);
        out.put("unidentified", unidentified(self, query, found));
        return out;
    }

    /** Every row on one side of a man's page, the Imams' and the family's included. */
    private List<Map<String, Object>> rows(Map<String, Object> man, String id, String side) {
        List<Map<String, Object>> rows = new ArrayList<>();
        // Of the Imams' rows only whom he heard: «imams_to» is an index naming the two together,
        // and read as a direction it had al-Bāqir narrating from Zurāra.
        for (String field : "from".equals(side) ? List.of("narrated_", "chain_", "imams_")
                : List.of("narrated_", "chain_")) {
            rows.addAll(men(Map.of("narrators", man.get(field + side) instanceof List<?> l ? l : List.of())));
        }
        rows.addAll("from".equals(side) ? familyChains.teachersOf(id) : familyChains.pupilsOf(id));
        return rows;
    }

    private Link link(Map<String, Object> self, String id, Map<String, Object> his, String other) {
        List<Map<String, Object>> from = new ArrayList<>(naming(rows(self, id, "from"), other));
        List<Map<String, Object>> to = new ArrayList<>(naming(rows(self, id, "to"), other));
        if (his != null) {
            from.addAll(naming(rows(his, other, "to"), id));
            to.addAll(naming(rows(his, other, "from"), id));
        }
        return new Link(from, to);
    }

    private static List<Map<String, Object>> naming(List<Map<String, Object>> rows, String id) {
        return rows.stream().filter(r -> id.equals(idOf(r))).toList();
    }

    private Map<String, Object> linkedRow(Map<String, Object> man, Link link) {
        Map<String, Object> row = brief(man);
        List<Map<String, Object>> both = new ArrayList<>(link.from());
        both.addAll(link.to());
        row.put("from", !link.from().isEmpty());
        row.put("to", !link.to().isEmpty());
        row.put("narrations", narrations(both));
        row.put("books", union(both, "books"));
        row.put("books_ar", union(both, "books_ar"));
        // Every row that puts them together rests on a book's index alone, or is doubted.
        row.put("doubt", both.stream().allMatch(NarratorFinder::weak));
        return row;
    }

    /** The narrations the two stand side by side in, each once however many rows hold it. */
    private static int narrations(List<Map<String, Object>> rows) {
        Set<Object> ids = new LinkedHashSet<>();
        int most = 0;
        for (Map<String, Object> row : rows) {
            if (row.get("narration_ids") instanceof List<?> held) {
                ids.addAll(held);
            } else if (row.get("narrations") instanceof Number n) {
                most = Math.max(most, n.intValue());
            }
        }
        return Math.max(most, ids.size());
    }

    private static List<Object> union(List<Map<String, Object>> rows, String field) {
        Set<Object> all = new LinkedHashSet<>();
        rows.forEach(r -> {
            if (r.get(field) instanceof List<?> books) {
                all.addAll(books);
            }
        });
        return new ArrayList<>(all);
    }

    private static boolean weak(Map<String, Object> row) {
        return List.of("unconfirmed", "date_doubt", "place_doubt", "era_doubt", "chain_doubt")
                .stream().anyMatch(f -> Boolean.TRUE.equals(row.get(f)));
    }

    /**
     * The men who join two who never stand side by side: one narrates from him, and he from
     * the other. Only steps nothing doubts, and the ones met most often first.
     */
    private Map<String, Object> between(Map<String, Object> self, String id,
                                        Map<String, Object> his, String other) {
        if (his == null) {
            return null;
        }
        Map<String, Object> up = joined(rows(self, id, "from"), rows(his, other, "to"), "up");
        Map<String, Object> down = joined(rows(self, id, "to"), rows(his, other, "from"), "down");
        if (up == null || down == null) {
            return up == null ? down : up;
        }
        return (int) up.get("total") >= (int) down.get("total") ? up : down;
    }

    private static Map<String, Object> joined(List<Map<String, Object>> mine,
                                              List<Map<String, Object>> theirs, String way) {
        Map<String, Integer> steps = new LinkedHashMap<>();
        theirs.stream().filter(r -> idOf(r) != null && !weak(r))
                .forEach(r -> steps.merge(idOf(r), narrations(List.of(r)), Math::max));
        Map<String, Map<String, Object>> men = new LinkedHashMap<>();
        for (Map<String, Object> row : mine) {
            String man = idOf(row);
            // Everyone meets at the Imams: standing by the same one links nobody.
            if (man == null || weak(row) || !steps.containsKey(man) || row.get("imam_id") != null
                    || man.startsWith("i")) {
                continue;
            }
            int weight = Math.min(narrations(List.of(row)), steps.get(man));
            if (weight < A_REAL_STEP) {
                continue;
            }
            Map<String, Object> shown = named(row);
            shown.put("weight", weight);
            men.merge(man, shown, (a, b) -> (int) a.get("weight") >= (int) b.get("weight") ? a : b);
        }
        if (men.isEmpty()) {
            return null;
        }
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("way", way);
        out.put("total", men.size());
        out.put("men", men.values().stream()
                .sorted(Comparator.comparingInt(m -> -(int) m.get("weight"))).limit(BETWEEN).toList());
        return out;
    }

    /**
     * The names his lists print for people nobody has identified, as printed, where the words
     * asked, or an Arabic name of a man they found, is the name.
     */
    private static Set<Object> unidentified(Map<String, Object> self, String query,
                                            List<Map<String, Object>> found) {
        List<Object> known = new ArrayList<>();
        for (Map<String, Object> man : found) {
            known.add(man.get("display_ar"));
            NameMatch.names(man).stream().filter(n -> "name".equals(n.get("kind")))
                    .forEach(n -> known.add(n.get("ar")));
        }
        Set<Object> printed = new LinkedHashSet<>();
        for (String field : List.of("narrated_from", "chain_from", "narrated_to", "chain_to")) {
            for (Map<String, Object> row : men(Map.of("narrators",
                    self.get(field) instanceof List<?> l ? l : List.of()))) {
                Object ar = row.get("name_ar") != null ? row.get("name_ar") : row.get("name");
                if (idOf(row) == null && (NameMatch.holdsAsTyped(row.get("name"), query)
                        || NameMatch.holdsAsTyped(ar, query)
                        || known.stream().anyMatch(k -> NameMatch.same(k, ar)))) {
                    printed.add(ar);
                    printed.add(row.get("name"));
                }
            }
        }
        printed.remove(null);
        return printed;
    }

    private static Map<String, Object> brief(Map<String, Object> man) {
        Map<String, Object> row = named(man);
        row.put("matched", man.get("matched"));
        row.put("life", man.get("life"));
        return Honorifics.dressed(row);
    }

    private static Map<String, Object> named(Map<String, Object> man) {
        Map<String, Object> row = new LinkedHashMap<>();
        row.put("person_id", idOf(man));
        row.put("slug", man.get("slug"));
        row.put("display_ar", man.get("display_ar") != null ? man.get("display_ar") : man.get("name_ar"));
        row.put("display_en", man.get("display_en") != null ? man.get("display_en") : man.get("name"));
        return Honorifics.dressed(row);
    }

    /** An Imam's row carries his id under a name of its own. */
    private static String idOf(Map<String, Object> row) {
        Object id = row.get("person_id") != null ? row.get("person_id") : row.get("imam_id");
        return id == null ? null : String.valueOf(id);
    }

    @SuppressWarnings("unchecked")
    private static List<Map<String, Object>> men(Map<String, Object> result) {
        return result.get("narrators") instanceof List<?> rows
                ? rows.stream().filter(Map.class::isInstance).map(r -> (Map<String, Object>) r).toList()
                : List.of();
    }
}
