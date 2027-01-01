package com.rewayaat.service;

import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;
import com.rewayaat.config.ESClientProvider;
import com.rewayaat.core.CorpusKinds;
import com.rewayaat.core.SimilarHadithRanking;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The passages nearest in wording to a quoted Arabic phrase that no narration holds.
 *
 * <p>Narrations are quoted from memory, and a word out is enough to find nothing:
 * «قلع باب خيبر» where the book has «قلعت باب خيبر». These are never results. They come
 * apart from the results, only when there are none, and the page says so above them.
 *
 * <p>Elasticsearch proposes narrations sharing at least half the words; each is then aligned
 * with the phrase, word by word and in order, a rare word counting for more than a common one.
 * A passage is offered when the words it shares carry enough of the phrase's weight, so a
 * phrase that resembles nothing gets nothing.
 */
@Service
public class ClosestWording {

    private static final Logger LOGGER = LoggerFactory.getLogger(ClosestWording.class);

    /** A search that is one quoted phrase and nothing else. */
    private static final Pattern ONE_QUOTATION = Pattern.compile("\\s*\"([^\"]+)\"\\s*");
    private static final Pattern WORD = Pattern.compile("[\\p{L}\\p{M}\\u0640]+");
    /** The article, with what may be joined on in front of it, or a «و» or «ف» alone. */
    private static final Pattern JOINED_ON = Pattern.compile("^(?:[وف]?(?:ال|[بك]ال|لل)|[وف])(?=.{3})");

    /** What the page says where a passage is from, in either language. */
    private static final List<String> REFERENCE =
            List.of("book", "book_ar", "volume", "number", "chapter", "chapter_ar");

    /** Two words always resemble something. */
    private static final int MIN_WORDS = 3;
    private static final int MAX_WORDS = 40;
    private static final int MAX_TEXT_WORDS = 5000;
    private static final int CANDIDATES = 100;
    private static final int SHOWN = 3;
    private static final int WORDS_AROUND = 6;
    /** The least share of the phrase's weight a passage may hold and still be offered. */
    static final double ENOUGH = 0.6;
    /** What a word standing between two matched ones costs, against an average word. */
    private static final double GAP = 0.1;

    /** A stretch of a passage, marked if it is one of the words searched for. */
    public record Part(String text, boolean match) {
    }

    /** Where a passage comes nearest to the phrase. */
    record Alignment(double score, List<Integer> matched) {
    }

    private record Word(String text, int start, int end) {
    }

    private final ESClientProvider elasticsearch;

    public ClosestWording(ESClientProvider elasticsearch) {
        this.elasticsearch = elasticsearch;
    }

    /** Never fails a search: on any trouble there is simply nothing close. */
    public List<Map<String, Object>> find(String query) {
        List<String> words = wordsOfQuotation(query);
        if (words.size() < MIN_WORDS) {
            return List.of();
        }
        try {
            return nearest(words);
        } catch (Exception e) {
            LOGGER.warn("Could not look for the closest wording", e);
            return List.of();
        }
    }

    /** The words of a search that is one quoted Arabic phrase, or none for any other search. */
    static List<String> wordsOfQuotation(String query) {
        Matcher quotation = ONE_QUOTATION.matcher(query == null ? "" : query);
        if (!quotation.matches()) {
            return List.of();
        }
        List<String> words = new ArrayList<>();
        for (Word word : wordsOf(HadithQueryService.dropHonorifics(quotation.group(1)), MAX_WORDS)) {
            if (!"و".equals(word.text())) {
                words.add(word.text());
            }
        }
        return words;
    }

    private List<Map<String, Object>> nearest(List<String> words) throws Exception {
        List<Query> each = words.stream().distinct()
                .map(w -> Query.of(q -> q.match(m -> m.field("arabic").query(w)))).toList();
        SearchResponse<Map> response = elasticsearch.client().search(s -> s
                .index(ESClientProvider.INDEX)
                .size(CANDIDATES)
                .timeout("3s")
                .source(f -> f.filter(i -> i.includes("arabic").includes(REFERENCE)))
                .query(q -> q.bool(b -> b.should(each).minimumShouldMatch("50%")
                        .mustNot(CorpusKinds.notANarration())))
                // How many narrations hold each word, which is what makes one rare.
                .aggregations("words", a -> a.global(g -> g).aggregations("each",
                        e -> e.filters(f -> f.filters(b -> b.array(each))))), Map.class);

        var counts = response.aggregations().get("words").global();
        var buckets = counts.aggregations().get("each").filters().buckets().array();
        List<String> distinct = words.stream().distinct().toList();
        double[] weights = new double[words.size()];
        for (int i = 0; i < weights.length; i++) {
            long holding = Math.max(1, buckets.get(distinct.indexOf(words.get(i))).docCount());
            weights[i] = Math.log(1 + (double) counts.docCount() / holding);
        }

        record Near(Hit<Map> hit, String text, List<Word> in, Alignment alignment) {
        }
        List<Near> near = new ArrayList<>();
        for (Hit<Map> hit : response.hits().hits()) {
            String text = hit.source() == null ? "" : String.valueOf(hit.source().get("arabic"));
            List<Word> in = wordsOf(text, MAX_TEXT_WORDS);
            Alignment alignment = align(words, weights, in.stream().map(Word::text).toList());
            // One rare word can outweigh the rest of a phrase, and is not a likeness.
            int matched = alignment.matched().size();
            if (alignment.score() >= ENOUGH && matched >= 2 && matched * 2 >= words.size()) {
                near.add(new Near(hit, text, in, alignment));
            }
        }
        near.sort(Comparator.comparingDouble((Near n) -> n.alignment().score()).reversed());
        List<Map<String, Object>> shown = new ArrayList<>();
        for (Near n : near.subList(0, Math.min(SHOWN, near.size()))) {
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("_id", n.hit().id());
            for (String field : REFERENCE) {
                if (n.hit().source().get(field) != null) {
                    row.put(field, n.hit().source().get(field));
                }
            }
            row.put("passage", passage(n.text(), n.in(), n.alignment().matched()));
            shown.add(row);
        }
        return shown;
    }

    /**
     * The best in-order match of the phrase within a text. Words of the phrase the text lacks
     * are left out of the score; words of the text between two matched ones take a little off.
     */
    static Alignment align(List<String> phrase, double[] weights, List<String> text) {
        int rows = phrase.size();
        int columns = text.size();
        double total = Arrays.stream(weights).sum();
        double gap = GAP * total / Math.max(1, rows);
        double[][] best = new double[rows + 1][columns + 1];
        int bestRow = 0;
        int bestColumn = 0;
        for (int i = 1; i <= rows; i++) {
            for (int j = 1; j <= columns; j++) {
                double alike = alike(phrase.get(i - 1), text.get(j - 1));
                double value = Math.max(best[i - 1][j], best[i][j - 1] - gap);
                if (alike > 0) {
                    value = Math.max(value, best[i - 1][j - 1] + alike * weights[i - 1]);
                }
                best[i][j] = Math.max(0, value);
                if (best[i][j] > best[bestRow][bestColumn]) {
                    bestRow = i;
                    bestColumn = j;
                }
            }
        }
        List<Integer> matched = new ArrayList<>();
        int i = bestRow;
        int j = bestColumn;
        while (i > 0 && j > 0 && best[i][j] > 0) {
            if (best[i][j] == best[i - 1][j]) {
                i--;
            } else if (best[i][j] == best[i][j - 1] - gap) {
                j--;
            } else {
                matched.add(0, j - 1);
                i--;
                j--;
            }
        }
        return new Alignment(total == 0 ? 0 : best[bestRow][bestColumn] / total, matched);
    }

    /** 1 for the same word, less for one with a different article or a letter's difference. */
    static double alike(String a, String b) {
        if (a.equals(b)) {
            return 1;
        }
        String x = JOINED_ON.matcher(a).replaceFirst("");
        String y = JOINED_ON.matcher(b).replaceFirst("");
        if (x.equals(y)) {
            return 0.95;
        }
        return oneLetterApart(x, y) ? 0.7 : 0;
    }

    /** Adding a letter makes a form of the same word from three up; changing one, from four. */
    private static boolean oneLetterApart(String a, String b) {
        String shorter = a.length() <= b.length() ? a : b;
        String longer = a.length() <= b.length() ? b : a;
        int more = longer.length() - shorter.length();
        if (more > 1 || shorter.length() < (more == 1 ? 3 : 4)) {
            return false;
        }
        int at = 0;
        while (at < shorter.length() && shorter.charAt(at) == longer.charAt(at)) {
            at++;
        }
        return shorter.substring(more == 1 ? at : Math.min(at + 1, shorter.length()))
                .equals(longer.substring(Math.min(at + 1, longer.length())));
    }

    private static List<Word> wordsOf(String text, int most) {
        List<Word> words = new ArrayList<>();
        Matcher word = WORD.matcher(text);
        while (words.size() < most && word.find()) {
            String plain = SimilarHadithRanking.normalizeArabic(word.group());
            if (!plain.isEmpty()) {
                words.add(new Word(plain, word.start(), word.end()));
            }
        }
        return words;
    }

    /** The matched words as the book prints them, with a few on either side. */
    private static List<Part> passage(String text, List<Word> words, List<Integer> matched) {
        int first = Math.max(0, matched.get(0) - WORDS_AROUND);
        int last = Math.min(words.size() - 1, matched.get(matched.size() - 1) + WORDS_AROUND);
        List<Part> parts = new ArrayList<>();
        int at = words.get(first).start();
        if (first > 0) {
            parts.add(new Part("… ", false));
        }
        for (int index : matched) {
            Word word = words.get(index);
            if (word.start() > at) {
                parts.add(new Part(text.substring(at, word.start()), false));
            }
            parts.add(new Part(text.substring(word.start(), word.end()), true));
            at = word.end();
        }
        if (words.get(last).end() > at) {
            parts.add(new Part(text.substring(at, words.get(last).end()), false));
        }
        if (last < words.size() - 1) {
            parts.add(new Part(" …", false));
        }
        return parts;
    }
}
