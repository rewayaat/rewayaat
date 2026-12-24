package com.rewayaat.service;

import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.rewayaat.config.ESClientProvider;
import com.rewayaat.core.CorpusKinds;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

/**
 * The narrations the Fourteen carry from one another: al-Ṣādiq from his father, ʿAlī from the
 * Prophet.
 *
 * <p>The index build keeps the Fourteen out of the lists of teachers and pupils, so their own
 * pages said «Nobody he narrates from is named» over chains that name him. They are read here
 * from the chains themselves. Two of them side by side is not enough: «عن أبي جعفر وأبي عبد
 * الله» is one man hearing both, and «أنّ عليًّا لم يغسل عمّارًا» is a report about ʿAlī. A step
 * counts only where the words between the two say that one transmitted the other's words.
 */
@Service
public class FamilyChains {

    private static final Logger LOGGER = LoggerFactory.getLogger(FamilyChains.class);

    /** Oldest first; a step runs from a later one to an earlier one. */
    private static final List<String> ORDER = List.of("i00", "i01", "i13", "i02", "i03", "i04",
            "i05", "i06", "i07", "i08", "i09", "i10", "i11", "i12");
    /** Far above the 1,700 narrations that name two of them; the index caps a page at 10,000. */
    private static final int MOST = 10000;

    private static final Pattern VOWELS = Pattern.compile("[\\u064B-\\u065F\\u0670\\u0640\\u06D6-\\u06ED]");
    private static final Pattern NOT_LETTERS = Pattern.compile("[^\\p{L}]+");
    private static final Pattern SALUTATION = Pattern.compile(
            "(?<!\\S)(?:صلوات الله (?:و ?سلامه )?عليه(?:ما|م)?(?: اجمعين)?"
            + "|صلي الله عليه(?: و ?اله)?(?: و ?سلم)?"
            + "|عليه(?:ما|م)? ?(?:افضل )?(?:الصلاه و ?)?السلام"
            + "|ع|ص|عل)(?!\\S)");
    private static final Pattern TRANSMITS = Pattern.compile(
            "(?:و ?غيره )?(?:و ?هو اخذ بشعره )?(?:انه )?"
            + "(?:(?:قال )?(?:عن|حدثني|حدثنا|اخبرني|اخبرنا|سمعت)|قال قال(?: لي)?)");
    private static final Pattern SPEAKS = Pattern.compile("(?:قال|كان يقول|سئل)(?!\\S).*");
    private static final Pattern ASKED = Pattern.compile("(?:.* )?(?:سال|سالت|سالنا|سئل)");
    private static final Pattern ASKED_HIM = Pattern.compile("قال سالت(?:ه)?(?!\\S).*");
    private static final Pattern GRANDFATHER = Pattern.compile("جد(?:ه|ي|هم|هما)");
    private static final Pattern FATHER = Pattern.compile("ابيه|ابي|ابوه|ابيهما|ابيهم");

    @Autowired
    private NarratorService narrators;

    private final Cache<String, Map<String, Map<String, List<String>>>> cache = Caffeine.newBuilder()
            .maximumSize(1)
            .expireAfterWrite(Duration.ofHours(6))
            .build();

    /** One of the Fourteen carrying the words of another. */
    record Step(String from, String to) {
    }

    /** Those of the Fourteen he narrates from, nearest to him first. */
    public List<Map<String, Object>> teachersOf(String id) {
        Map<String, List<String>> held = steps().getOrDefault(id, Map.of());
        List<Map<String, Object>> rows = new ArrayList<>();
        for (int i = ORDER.size() - 1; i >= 0; i--) {
            addRow(rows, ORDER.get(i), held.get(ORDER.get(i)));
        }
        return rows;
    }

    /** Those of the Fourteen who narrate from him, nearest to him first. */
    public List<Map<String, Object>> pupilsOf(String id) {
        List<Map<String, Object>> rows = new ArrayList<>();
        for (String other : ORDER) {
            addRow(rows, other, steps().getOrDefault(other, Map.of()).get(id));
        }
        return rows;
    }

    /** The narrations in which either of the two carries the other's words. */
    public Set<String> between(String one, String two) {
        if (!ORDER.contains(one) || !ORDER.contains(two)) {
            return Set.of();
        }
        Set<String> ids = new LinkedHashSet<>(steps().getOrDefault(one, Map.of()).getOrDefault(two, List.of()));
        ids.addAll(steps().getOrDefault(two, Map.of()).getOrDefault(one, List.of()));
        return ids;
    }

    private void addRow(List<Map<String, Object>> rows, String other, List<String> ids) {
        Map<String, Object> him = ids == null || ids.isEmpty() ? null : narrators.getNarrator(other);
        if (him == null) {
            return;
        }
        Map<String, Object> row = new LinkedHashMap<>();
        row.put("person_id", other);
        row.put("slug", him.get("slug"));
        row.put("display_en", him.get("display_en"));
        row.put("display_ar", him.get("display_ar"));
        row.put("narrations", ids.size());
        rows.add(row);
    }

    private Map<String, Map<String, List<String>>> steps() {
        Map<String, Map<String, List<String>>> held = cache.getIfPresent("all");
        if (held != null) {
            return held;
        }
        try {
            held = read();
        } catch (Exception e) {
            // Not kept: the next page asks again.
            LOGGER.warn("Could not read the chains between the Fourteen: {}", e.getMessage());
            return Map.of();
        }
        cache.put("all", held);
        return held;
    }

    private Map<String, Map<String, List<String>>> read() throws Exception {
        Map<String, Map<String, List<String>>> held = new LinkedHashMap<>();
        try (ESClientProvider provider = new ESClientProvider()) {
            SearchResponse<Map> response = provider.client().search(s -> s
                    .index(ESClientProvider.INDEX)
                    .size(MOST)
                    .source(src -> src.filter(f -> f.includes("arabic", "chain_people")))
                    .query(q -> q.bool(b -> {
                        b.mustNot(CorpusKinds.notANarration());
                        for (String id : ORDER) {
                            b.should(sh -> sh.constantScore(c -> c.filter(f -> f.term(t ->
                                    t.field("chain_people.p.keyword").value(id)))));
                        }
                        return b.minimumShouldMatch("2");
                    }))
                    .sort(o -> o.field(f -> f.field("_doc"))), Map.class);
            for (Hit<Map> hit : response.hits().hits()) {
                if (hit.source() == null) {
                    continue;
                }
                for (Step step : stepsIn(hit.source().get("arabic"), hit.source().get("chain_people"))) {
                    held.computeIfAbsent(step.from(), k -> new LinkedHashMap<>())
                            .computeIfAbsent(step.to(), k -> new ArrayList<>()).add(hit.id());
                }
            }
        }
        return held;
    }

    private record Name(String id, int start, int end, boolean settled) {
    }

    /** The steps one narration's chain states, each once. */
    static Set<Step> stepsIn(Object text, Object chain) {
        Set<Step> steps = new LinkedHashSet<>();
        if (!(text instanceof String arabic) || !(chain instanceof List<?> spans)) {
            return steps;
        }
        List<Name> names = names(arabic, spans);
        for (int i = 0; i + 1 < names.size(); i++) {
            Name later = names.get(i);
            Name earlier = names.get(i + 1);
            int from = ORDER.indexOf(later.id());
            int to = ORDER.indexOf(earlier.id());
            if (to < 0 || from <= to || !later.settled() || !earlier.settled()
                    || later.end() > earlier.start()) {
                continue;
            }
            String before = plain(arabic.substring(Math.max(0, later.start() - 30), later.start()));
            String between = plain(arabic.substring(later.end(), earlier.start()));
            String after = plain(arabic.substring(earlier.end(), Math.min(arabic.length(), earlier.end() + 80)));
            // «سئل أبو عبد الله عن النبي»: asked about him, not narrating from him.
            if (ASKED.matcher(before).matches()) {
                continue;
            }
            // «عن أبي محمد عن أبي عبد الله قال سألته»: nobody questions a man generations dead,
            // so one of the two names is someone else's.
            if (from - to > 2 && ASKED_HIM.matcher(after).matches()) {
                continue;
            }
            if (TRANSMITS.matcher(between).matches()
                    || "ان".equals(between) && SPEAKS.matcher(after).matches()) {
                steps.add(new Step(later.id(), earlier.id()));
            }
        }
        return steps;
    }

    /**
     * The chain's names in order. «عن أبيه عن جده» does not say whose grandfather is meant,
     * the first man's or his father's, and the two are different Imams; that name, and every
     * «his father» counted from it, is left unsettled until the chain names someone.
     */
    private static List<Name> names(String arabic, List<?> spans) {
        List<Map<?, ?>> placed = new ArrayList<>();
        for (Object span : spans) {
            if (span instanceof Map<?, ?> m && m.get("s") instanceof Number s && m.get("e") instanceof Number e
                    && s.intValue() >= 0 && s.intValue() < e.intValue() && e.intValue() <= arabic.length()) {
                placed.add(m);
            }
        }
        placed.sort(Comparator.comparingInt(m -> ((Number) m.get("s")).intValue()));
        List<Name> names = new ArrayList<>();
        boolean settled = true;
        for (Map<?, ?> m : placed) {
            int start = ((Number) m.get("s")).intValue();
            int end = ((Number) m.get("e")).intValue();
            String written = plain(arabic.substring(start, end));
            if (GRANDFATHER.matcher(written).matches()) {
                settled = false;
            } else if (!FATHER.matcher(written).matches()) {
                settled = true;
            }
            names.add(new Name(String.valueOf(m.get("p")), start, end, settled));
        }
        return names;
    }

    /** Letters only, one spelling, and without the salutations that follow a name. */
    private static String plain(String text) {
        String s = VOWELS.matcher(text).replaceAll("")
                .replaceAll("[إأآٱ]", "ا").replace('ی', 'ي').replace('ى', 'ي')
                .replace('ک', 'ك').replace('ة', 'ه');
        s = NOT_LETTERS.matcher(s).replaceAll(" ").trim();
        return SALUTATION.matcher(s).replaceAll(" ").replaceAll("\\s+", " ").trim();
    }
}
