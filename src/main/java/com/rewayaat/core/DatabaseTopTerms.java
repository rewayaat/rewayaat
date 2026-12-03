package com.rewayaat.core;

import com.rewayaat.config.ESClientProvider;

import java.io.IOException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;
import org.json.JSONArray;

/**
 * The words of the corpus that begin with what a reader has typed, most frequent first.
 *
 * <p>Arabic is compared the way the index stores it — the harakat and tatweel dropped, the
 * alef forms, «ى» and «ة» folded ({@code arabic_normalization}) — so «الصلاة», «الصَّلَاة» and
 * «الصلاه» are one prefix. The raw prefix used to go straight into a prefix query against
 * those normalized tokens and found nothing as soon as it carried a single mark, and the
 * words offered were cut out of the vowelled text at every haraka, «الصَّلَاةِ» coming back in
 * pieces. A word is offered as the books write it, without its marks.
 */
public class DatabaseTopTerms {

    private static final Pattern MARKS = Pattern.compile("[\\u0610-\\u061A\\u064B-\\u065F\\u0670\\u06D6-\\u06ED\\u0640]");
    // Spaces and punctuation end a word, and so do the marks a text carries without showing
    // them — zero-width joiners, direction marks — the Qur'an's ornate brackets and curly
    // quotes: «القرآن» came back as «القرآن\u200c», «Prophet’s» as a word of its own.
    private static final Pattern WORD_BREAK = Pattern.compile(
            "[\\s\\p{Punct}–—،؛؟«»“”‘’﴾﴿\\u200b-\\u200f\\u202a-\\u202e\\u2066-\\u2069\\ufeff]+");

    private final String language;
    private final int size;
    private final String prefix;

    public DatabaseTopTerms(int size, String prefix) {
        this.size = size;
        this.prefix = prefix == null ? "" : prefix.trim();
        this.language = new RewayaatTerm(this.prefix).isArabic() ? "arabic" : "english";
    }

    /** A word without its harakat and tatweel, as it is written unvowelled. */
    static String unvowelled(String word) {
        return MARKS.matcher(word).replaceAll("");
    }

    /** The form the index's {@code arabic_normalization} reduces a word to. */
    static String folded(String word) {
        return unvowelled(word).replaceAll("[أإآٱ]", "ا").replace('ى', 'ي').replace('ة', 'ه')
                .toLowerCase();
    }

    /**
     * The words in «texts» beginning with «prefix», compared folded, most frequent first, each
     * in the unvowelled spelling the texts use most for it.
     */
    static List<String> suggestions(List<String> texts, String prefix, int size) {
        String wanted = folded(prefix);
        Map<String, Integer> counts = new HashMap<>();
        Map<String, Map<String, Integer>> spellings = new HashMap<>();
        for (String text : texts) {
            for (String raw : WORD_BREAK.split(text == null ? "" : text)) {
                String word = unvowelled(raw).trim();
                if (word.isEmpty()) {
                    continue;
                }
                String key = folded(word);
                if (!key.startsWith(wanted)) {
                    continue;
                }
                counts.merge(key, 1, Integer::sum);
                spellings.computeIfAbsent(key, k -> new LinkedHashMap<>()).merge(word, 1, Integer::sum);
            }
        }
        // Two words the text runs together, «الصلاةالمفروضة»: a candidate that is another
        // candidate followed by a word of its own («ال…») is not a word of the corpus.
        List<String> keys = new ArrayList<>();
        for (String key : counts.keySet()) {
            boolean glued = false;
            for (String other : counts.keySet()) {
                String rest = key.startsWith(other) ? key.substring(other.length()) : "";
                // «الصلاةالمفروضة», and «القراءةوالصلاة», «الجنةومن»: the next word, or «و» and it
                if (!other.equals(key) && !rest.isEmpty()
                        && ((rest.startsWith("ال") && rest.length() >= 4)
                            || (rest.startsWith("و") && rest.length() >= 3 && other.length() >= 4))) {
                    glued = true;
                    break;
                }
            }
            if (!glued) {
                keys.add(key);
            }
        }
        keys.sort((a, b) -> counts.get(b).equals(counts.get(a)) ? a.compareTo(b)
                : counts.get(b) - counts.get(a));
        List<String> out = new ArrayList<>();
        for (String key : keys) {
            if (out.size() >= size) {
                break;
            }
            out.add(spellings.get(key).entrySet().stream()
                    .max(Map.Entry.comparingByValue()).map(Map.Entry::getKey).orElse(key));
        }
        return out;
    }

    public JSONArray terms() throws IOException {
        JSONArray result = new JSONArray();
        String wanted = "arabic".equals(language) ? folded(prefix) : prefix.toLowerCase();
        if (wanted.length() < 2) {
            return result;
        }
        try (ESClientProvider provider = new ESClientProvider()) {
            Query prefixQuery = Query.of(q -> q.prefix(p -> p.field(this.language).value(wanted)));
            SearchResponse<Map> response = provider.client().search(s -> s
                    .index(ESClientProvider.INDEX)
                    .query(prefixQuery)
                    .source(HadithSourceFilter.searchSource())
                    .size(this.size * 10),
                    Map.class);
            List<String> texts = new ArrayList<>();
            for (Hit<Map> hit : response.hits().hits()) {
                Map<String, Object> source = hit.source();
                if (source != null && source.get(this.language) != null) {
                    texts.add(source.get(this.language).toString());
                }
            }
            for (String term : suggestions(texts, prefix, size)) {
                result.put(term);
            }
            return result;
        }
    }
}
