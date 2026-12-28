package com.rewayaat.service;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.SortOrder;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;
import com.rewayaat.config.ESClientProvider;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.text.Normalizer;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

/**
 * Every narrator, listed: by first letter, by the book that enters him, by the Imam whose
 * companions the books count him among.
 *
 * <p>Four narrators in five stand in no chain of this collection, so no narration links to
 * them, and /narrators names some thirty men. A crawler, or a reader without a name in mind,
 * had no way to the rest. These lists are a fixed set of paths, a few hundred in all, and take
 * no filter: the November 2026 outage was a crawler walking combinations of filters.
 *
 * <p>Read from Elasticsearch once in six hours and held as short rows, so a page costs no query.
 */
@Service
public class NarratorDirectory {

    private static final Logger LOGGER = LoggerFactory.getLogger(NarratorDirectory.class);
    private static final Duration CACHE_TTL = Duration.ofHours(6);
    /** After a failed read, how long the last good copy is served before asking again. */
    private static final Duration RETRY_AFTER = Duration.ofMinutes(1);
    private static final int BATCH = 2000;

    /** The books in the order /narrators names them. */
    public static final List<String> BOOKS = List.of(
            "najashi", "fihrist", "tusi", "kashshi", "duafa", "ardabili", "khoei");

    /** The Prophet and the twelve Imams, by the ordinal the index stores. */
    public static final int LAST_IMAM = 12;

    /** One man, as much of him as a list shows. */
    public record Row(String path, String nameEn, String nameAr, String cityEn, String cityAr,
                      List<Integer> imams, List<String> books, String sortEn, String sortAr) {
    }

    /** One page of a list. */
    public record Page(List<Row> rows, int number, int pages, int total) {
    }

    @Value("${narrator.index:rewayaat_narrators}")
    private String index;

    @Value("${narrator.directory.per-page:200}")
    private int perPage;

    private volatile List<Row> rows = List.of();
    private volatile Instant readAgainAt = Instant.EPOCH;

    /** The Latin letters that begin a name, each with how many names it begins. */
    public Map<String, Integer> letters() {
        Map<String, Integer> found = new TreeMap<>();
        for (Row row : all()) {
            String letter = letter(row);
            if (!letter.isEmpty()) {
                found.merge(letter, 1, Integer::sum);
            }
        }
        return found;
    }

    /** How many men each book enters, in the order of {@link #BOOKS}. */
    public Map<String, Integer> books() {
        Map<String, Integer> found = new LinkedHashMap<>();
        for (String book : BOOKS) {
            int men = (int) all().stream().filter(r -> r.books().contains(book)).count();
            if (men > 0) {
                found.put(book, men);
            }
        }
        return found;
    }

    /** How many men the books count among each Imam's companions. */
    public Map<Integer, Integer> imams() {
        Map<Integer, Integer> found = new TreeMap<>();
        for (Row row : all()) {
            for (Integer imam : row.imams()) {
                if (imam >= 0 && imam <= LAST_IMAM) {
                    found.merge(imam, 1, Integer::sum);
                }
            }
        }
        return found;
    }

    public Page byLetter(String letter, int page) {
        return page(all().stream().filter(r -> letter(r).equals(letter)).toList(), page, false);
    }

    public Page byBook(String book, int page, boolean arabic) {
        return page(all().stream().filter(r -> r.books().contains(book)).toList(), page, arabic);
    }

    public Page byImam(int imam, int page, boolean arabic) {
        return page(all().stream().filter(r -> r.imams().contains(imam)).toList(), page, arabic);
    }

    /** The slice asked for, or null where the list has no such page. */
    private Page page(List<Row> men, int number, boolean arabic) {
        int pages = (men.size() + perPage - 1) / perPage;
        if (number < 1 || number > pages) {
            return null;
        }
        List<Row> ordered = men.stream()
                .sorted(Comparator.comparing(arabic ? Row::sortAr : Row::sortEn)
                        .thenComparing(Row::path))
                .toList();
        int from = (number - 1) * perPage;
        return new Page(ordered.subList(from, Math.min(from + perPage, ordered.size())),
                number, pages, ordered.size());
    }

    private static String letter(Row row) {
        String first = row.sortEn().isEmpty() ? "" : row.sortEn().substring(0, 1);
        return first.matches("[a-z]") ? first : "";
    }

    private List<Row> all() {
        if (Instant.now().isBefore(readAgainAt)) {
            return rows;
        }
        synchronized (this) {
            if (Instant.now().isBefore(readAgainAt)) {
                return rows;
            }
            try {
                rows = read();
                readAgainAt = Instant.now().plus(rows.isEmpty() ? RETRY_AFTER : CACHE_TTL);
            } catch (Exception e) {
                LOGGER.warn("Could not list the narrators: {}", e.getMessage());
                readAgainAt = Instant.now().plus(RETRY_AFTER);
            }
            return rows;
        }
    }

    /** The men the narrator sitemap lists: not a later scholar, not a page that moved. */
    private List<Row> read() throws IOException {
        List<Row> found = new ArrayList<>();
        try (ESClientProvider provider = new ESClientProvider()) {
            ElasticsearchClient client = provider.client();
            List<FieldValue> cursor = null;
            while (true) {
                final List<FieldValue> after = cursor;
                SearchResponse<Map> response = client.search(s -> {
                    s.index(index).size(BATCH).trackTotalHits(t -> t.enabled(false))
                            .query(q -> q.bool(b -> b
                                    .mustNot(m -> m.exists(e -> e.field("moved_to")))
                                    .mustNot(m -> m.terms(t -> t.field("kind").terms(v -> v.value(
                                            List.of(FieldValue.of("scholar"), FieldValue.of("imam"))))))))
                            .source(src -> src.filter(f -> f.includes("person_id", "slug",
                                    "display_en", "display_ar", "books", "imam_ordinals",
                                    "life.city", "life.city_ar")))
                            .sort(so -> so.field(f -> f.field("person_id").order(SortOrder.Asc)));
                    if (after != null) {
                        s.searchAfter(after);
                    }
                    return s;
                }, Map.class);
                List<Hit<Map>> hits = response.hits().hits();
                if (hits.isEmpty()) {
                    return List.copyOf(found);
                }
                for (Hit<Map> hit : hits) {
                    if (hit.source() != null) {
                        found.add(row(hit.source()));
                    }
                }
                cursor = hits.get(hits.size() - 1).sort();
            }
        }
    }

    private static Row row(Map<?, ?> man) {
        String id = text(man.get("person_id"));
        String slug = text(man.get("slug"));
        String ar = text(man.get("display_ar"));
        String en = text(man.get("display_en"));
        Map<?, ?> life = man.get("life") instanceof Map<?, ?> m ? m : Map.of();
        List<Integer> imams = new ArrayList<>();
        if (man.get("imam_ordinals") instanceof List<?> list) {
            list.forEach(v -> {
                if (v instanceof Number n) {
                    imams.add(n.intValue());
                }
            });
        }
        List<String> books = man.get("books") instanceof List<?> list
                ? list.stream().map(String::valueOf).toList() : List.of();
        return new Row("/narrator/" + id + (slug.isEmpty() ? "" : "/" + slug),
                en.isEmpty() ? ar : en, ar, text(life.get("city")), text(life.get("city_ar")),
                List.copyOf(imams), books, sortKeyEn(en), sortKeyAr(ar));
    }

    /** «al-Ḥasan» files under h, «'Abd Allāh» under a: the article and the marks do not count. */
    static String sortKeyEn(String name) {
        String plain = Normalizer.normalize(name, Normalizer.Form.NFKD).replaceAll("\\p{M}", "")
                .toLowerCase(Locale.ROOT).replaceAll("^[^a-z]+", "");
        return plain.replaceFirst("^(al|as|ash|at|an|ar|ad|az)-[^a-z]*", "").replaceAll("[^a-z ]", "");
    }

    /** The hamza's seats are one letter, and the article does not count. */
    static String sortKeyAr(String name) {
        return name.replaceAll("[\\u064B-\\u0652\\u0640]", "").replaceAll("[أإآٱ]", "ا")
                .replaceAll("^ال(?=\\S{3})", "").trim();
    }

    private static String text(Object value) {
        return value == null ? "" : String.valueOf(value).trim();
    }
}
