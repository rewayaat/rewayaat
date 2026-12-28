package com.rewayaat.service;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

/**
 * Which of a man's names answered the reader's words.
 *
 * <p>Elasticsearch finds «Bazanti» and returns «Ahmad ibn Muhammad ibn Abi Nasr Zayd», and a
 * reader who does not already know they are one man cannot tell a right answer from a wrong
 * one. This says which name it was. It never decides who is found, only what is said of him,
 * so where no name plainly holds the words it says nothing.
 */
public final class NameMatch {

    /** What of a narrator this reads, and who he is. */
    static final List<String> FIELDS = List.of("person_id", "slug", "display_ar", "display_en", "also_named",
            "names_ar", "names_en", "kunyahs_ar", "titles", "nisbas_ar", "nisbas_en");

    /** No name of his holds every word. */
    static final int NONE = Integer.MAX_VALUE;

    /**
     * From here on a word was only respelt into the one asked. «Zorara» needs that to reach
     * Zurarah, but so does «Saduq» to reach al-Sadiq, so it counts only where nobody holds
     * the words as typed.
     */
    static final int RESPELT = 2;

    private static final Pattern MARKS = Pattern.compile("[\\u064B-\\u065F\\u0670\\u0640\\u06D6-\\u06ED]");
    private static final Pattern LATIN_MARKS = Pattern.compile("\\p{M}+");
    private static final Pattern NOT_LETTERS = Pattern.compile("[^\\p{L}\\p{Nd}]+");
    private static final Pattern APOSTROPHES = Pattern.compile("['’‘`ʿʾʼ]");
    private static final Pattern ARABIC = Pattern.compile("\\p{InArabic}");
    /** Two men's names, one skeleton: a vowel is the whole difference between them. */
    private static final Set<String> NOT_BY_SKELETON = Set.of("hasan", "husayn");

    private static final String ARABIC_CONSONANTS = "بتثجخدذرزسشصضطظغفقكلمن";
    private static final String LATIN_CONSONANTS = "bttjkddrzsssdtzgfqklmn";

    private NameMatch() {
    }

    /**
     * The name that answers the query, as {@code ar}, {@code en} and {@code kind} («name»,
     * «variant» or «conjecture», as the index files it, or «title»), or null where the name he is headed
     * by already does, or none does.
     */
    public static Map<String, Object> why(Map<String, Object> man, String query) {
        List<String> asked = words(query);
        if (man == null || asked.isEmpty()) {
            return null;
        }
        int best = Math.min(cost(asked, words(man.get("display_ar"))),
                cost(asked, words(man.get("display_en"))));
        int bestExtra = NONE;
        Map<String, Object> found = null;
        for (Map<String, Object> name : names(man)) {
            for (String script : List.of("en", "ar")) {
                List<String> held = words(name.get(script));
                int cost = cost(asked, held);
                // The heading wins a tie, and among his other names the shortest: «Abu Basir»
                // explains «Abu Basir» better than «Yahya ibn Ishaq Abu Basir» does.
                if (cost < best || found != null && cost == best && held.size() < bestExtra) {
                    best = cost;
                    bestExtra = held.size();
                    found = name;
                }
            }
        }
        return found;
    }

    /** How near any name of his comes to the words: see {@link #cost}. */
    static int nearest(Map<String, Object> man, String query) {
        List<String> asked = words(query);
        int best = Math.min(cost(asked, words(man.get("display_ar"))),
                cost(asked, words(man.get("display_en"))));
        for (Map<String, Object> name : names(man)) {
            best = Math.min(best, Math.min(cost(asked, words(name.get("ar"))),
                    cost(asked, words(name.get("en")))));
        }
        return best;
    }

    /**
     * Those who hold the words as typed; failing any, those a respelling reaches; and failing
     * those, all of them, on the search's own word.
     */
    public static List<Map<String, Object>> plainly(List<Map<String, Object>> men, String query) {
        for (int limit : new int[] {RESPELT, NONE}) {
            List<Map<String, Object>> held = men.stream().filter(m -> nearest(m, query) < limit).toList();
            if (!held.isEmpty()) {
                return held;
            }
        }
        return men;
    }

    /** Whether one printed name holds every word of the query, as typed. */
    static boolean holdsAsTyped(Object name, String query) {
        return cost(words(query), words(name)) < RESPELT;
    }

    /** Whether one printed name holds every word of the query. */
    public static boolean holds(Object name, String query) {
        List<String> asked = words(query);
        return !asked.isEmpty() && cost(asked, words(name)) != NONE;
    }

    /** Whether two printed names are the same words. */
    public static boolean same(Object one, Object two) {
        List<String> words = words(one);
        return !words.isEmpty() && words.equals(words(two));
    }

    /**
     * His names, the index's reviewed list first. {@code names_ar} is read only where that
     * list is missing: it still holds what the review took out as another man's name.
     *
     * <p>The titles and nisbas were never reviewed, so they are of kind «title», and one in
     * our alphabet counts only where an Arabic name of his has its consonants: «Mu'min al-Taq»
     * is «مؤمن الطاق», while the «al-Barqi» among Aḥmad b. Muḥammad b. ʿĪsā al-Ashʿarī's
     * titles is nothing any book calls him.
     */
    static List<Map<String, Object>> names(Map<String, Object> man) {
        List<Map<String, Object>> out = new ArrayList<>();
        if (man.get("also_named") instanceof Map<?, ?> also) {
            add(out, also.get("names"), "name");
            add(out, also.get("variant"), "variant");
            add(out, also.get("conjecture"), "conjecture");
        } else {
            for (String field : List.of("names_ar", "names_en", "kunyahs_ar")) {
                add(out, man.get(field), "name");
            }
        }
        List<Map<String, Object>> titles = new ArrayList<>();
        for (String field : List.of("titles", "nisbas_ar", "nisbas_en")) {
            add(titles, man.get(field), "title");
        }
        titles.stream().filter(t -> t.get("ar") != null).forEach(out::add);
        List<Map<String, Object>> arabic = out.stream().filter(n -> n.get("ar") != null).toList();
        for (Map<String, Object> title : titles) {
            if (title.get("ar") != null) {
                continue;
            }
            String consonants = consonants(title.get("en"));
            arabic.stream().filter(n -> consonants.equals(consonants(n.get("ar")))).findFirst()
                    .ifPresent(n -> {
                        Map<String, Object> both = new LinkedHashMap<>(n);
                        both.put("en", title.get("en"));
                        out.add(both);
                    });
        }
        return out;
    }

    /** A name's consonants in our alphabet, whichever of the two it is written in. */
    private static String consonants(Object name) {
        StringBuilder out = new StringBuilder();
        for (String word : words(name)) {
            for (char c : word.toCharArray()) {
                int at = ARABIC_CONSONANTS.indexOf(c);
                out.append(at >= 0 ? LATIN_CONSONANTS.charAt(at) : c >= 'a' && c <= 'z' ? c : ' ');
            }
            out.append('/');
        }
        // «kh», «sh» and «th» are one letter in Arabic; the vowels and the breathings go.
        return out.toString().replaceAll("[aeiouywh ]", "");
    }

    private static void add(List<Map<String, Object>> out, Object list, String kind) {
        if (!(list instanceof List<?> rows)) {
            return;
        }
        for (Object row : rows) {
            Map<String, Object> name = new LinkedHashMap<>();
            if (row instanceof Map<?, ?> both) {
                name.put("ar", both.get("ar"));
                name.put("en", both.get("en"));
            } else if (row instanceof String one) {
                name.put(ARABIC.matcher(one).find() ? "ar" : "en", one);
            }
            name.put("kind", kind);
            out.add(name);
        }
    }

    /**
     * How far the words asked are from words the name holds: 0 where every one is there as
     * typed, more for each half-typed or respelt, {@link #NONE} where one is missing.
     */
    static int cost(List<String> asked, List<String> held) {
        if (asked.isEmpty() || held.isEmpty()) {
            return NONE;
        }
        int total = 0;
        boolean[] used = new boolean[held.size()];
        for (int i = 0; i < asked.size(); i++) {
            int best = NONE;
            int at = -1;
            for (int j = 0; j < held.size(); j++) {
                int cost = used[j] ? NONE : apart(asked.get(i), held.get(j), i == asked.size() - 1);
                if (cost < best) {
                    best = cost;
                    at = j;
                }
            }
            if (at < 0) {
                return NONE;
            }
            used[at] = true;
            total += best;
        }
        return total;
    }

    private static int apart(String asked, String held, boolean last) {
        if (asked.equals(held)) {
            return 0;
        }
        // The box asks after every letter, so the last word is usually half typed.
        if (last && asked.length() >= 2 && held.startsWith(asked)) {
            return 1;
        }
        if (asked.length() < 4 || held.length() < 4 || asked.charAt(0) != held.charAt(0)
                || NOT_BY_SKELETON.contains(asked) && NOT_BY_SKELETON.contains(held)) {
            return NONE;
        }
        if (!ARABIC.matcher(asked).find()) {
            String skeleton = skeleton(asked);
            if (skeleton.length() >= 3 && skeleton.equals(skeleton(held))) {
                return RESPELT;
            }
        }
        return oneEdit(asked, held) ? RESPELT + 1 : NONE;
    }

    /** The consonants, the first letter kept: Umair and Umayr, Zorara and Zurarah. */
    private static String skeleton(String word) {
        return word.charAt(0) + word.substring(1).replaceAll("[aeiouyw]|h$", "");
    }

    private static boolean oneEdit(String a, String b) {
        if (Math.abs(a.length() - b.length()) > 1) {
            return false;
        }
        int i = 0;
        while (i < a.length() && i < b.length() && a.charAt(i) == b.charAt(i)) {
            i++;
        }
        String restA = a.substring(i);
        String restB = b.substring(i);
        return a.length() == b.length() ? restA.length() <= 1 || restA.substring(1).equals(restB.substring(1))
                : a.length() > b.length() ? restA.substring(1).equals(restB)
                : restB.substring(1).equals(restA);
    }

    /** A name as words that compare: no harakat, no article, «b.» and «bin» as «ibn». */
    static List<String> words(Object name) {
        if (!(name instanceof String text) || text.isBlank()) {
            return List.of();
        }
        String plain = ARABIC.matcher(text).find() ? arabic(text) : latin(text);
        List<String> out = new ArrayList<>();
        for (String word : NOT_LETTERS.split(plain)) {
            String said = canonical(word);
            if (said.isEmpty()) {
                continue;
            }
            // «عبد الله» and «عبدالله», «Abd Allah» and «Abdullah»: one name either way.
            int last = out.size() - 1;
            if (last >= 0 && (out.get(last).equals("عبد") || out.get(last).equals("abd"))) {
                out.set(last, out.get(last) + said);
            } else {
                out.add(said);
            }
        }
        return out;
    }

    private static String arabic(String text) {
        return MARKS.matcher(text).replaceAll("")
                .replaceAll("[آأإٱ]", "ا").replaceAll("[ىی]", "ي").replace('ة', 'ه').replace('ک', 'ك');
    }

    private static String latin(String text) {
        String plain = LATIN_MARKS.matcher(Normalizer.normalize(text, Normalizer.Form.NFKD)).replaceAll("");
        return APOSTROPHES.matcher(plain).replaceAll("").toLowerCase(Locale.ROOT);
    }

    private static String canonical(String word) {
        switch (word) {
            case "al", "el", "ال":
                return "";
            case "b", "bin", "ibn", "bn", "ben":
                return "ibn";
            case "abi", "aba", "abu":
                return "abu";
            case "ابن", "بن":
                return "بن";
            case "ابا", "ابي", "ابو":
                return "ابو";
            case "husain", "hussain", "hussein", "husein", "hussayn":
                return "husayn";
            case "hassan":
                return "hasan";
            default:
                return word.startsWith("ال") && word.length() > 4 && !word.equals("الله")
                        ? word.substring(2) : word;
        }
    }
}
