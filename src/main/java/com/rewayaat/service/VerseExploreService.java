package com.rewayaat.service;

import co.elastic.clients.elasticsearch.core.MgetResponse;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.mget.MultiGetResponseItem;
import co.elastic.clients.elasticsearch.core.search.Hit;
import com.rewayaat.config.ESClientProvider;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The Qur'an as a way into the narrations: which surahs and verses the narrations are linked
 * to, and for one verse, which narrations and why.
 *
 * <p>The counts come from {@code verse_keys} and {@code verse_surahs} on the narration index,
 * the fields the search filters on, so a count here is the count the search gives. Why each
 * narration is linked comes from the {@code verse_links} index, one record per verse and
 * narration. Both are written from the same file; see docs/pipelines/quranic-insights.md.
 */
@Service
public class VerseExploreService {

    private static final Logger LOGGER = LoggerFactory.getLogger(VerseExploreService.class);

    /** Strongest link first; a phrase with no reviewed link last. */
    public static final List<String> KIND_ORDER = List.of("quoted", "ruling", "explains", "theme", "mention");
    private static final Pattern VOLUME = Pattern.compile("-Volume-(\\d+)-");
    private static final Pattern NUMBER = Pattern.compile(":(\\d+)$");

    /** One narration linked to a verse, or to a surah by name. */
    public record Link(String hadithId, String book, String kind, String reason, String reasonAr) {
    }

    public record SurahCount(int surah, long narrations, int verses) {
    }

    private final BookCatalog catalog;

    @Value("${verse.links.index:rewayaat_verse_links}")
    private String linksIndex;

    public VerseExploreService(BookCatalog catalog) {
        this.catalog = catalog;
    }

    /** Per surah: how many narrations are linked to it, and to how many of its verses. */
    public Map<Integer, SurahCount> surahCounts() {
        Map<Integer, SurahCount> out = new TreeMap<>();
        try (ESClientProvider provider = new ESClientProvider()) {
            SearchResponse<Map> response = provider.client().search(s -> s.index(ESClientProvider.INDEX)
                    .size(0)
                    .aggregations("surahs", a -> a.terms(t -> t.field("verse_surahs").size(200)))
                    .aggregations("verses", a -> a.terms(t -> t.field("verse_keys").size(7000))),
                    Map.class);
            Map<Integer, Integer> verses = new HashMap<>();
            for (var bucket : response.aggregations().get("verses").sterms().buckets().array()) {
                int surah = Integer.parseInt(bucket.key().stringValue().split(":")[0]);
                verses.merge(surah, 1, Integer::sum);
            }
            for (var bucket : response.aggregations().get("surahs").sterms().buckets().array()) {
                int surah = Integer.parseInt(bucket.key().stringValue());
                out.put(surah, new SurahCount(surah, bucket.docCount(), verses.getOrDefault(surah, 0)));
            }
        } catch (Exception e) {
            LOGGER.warn("Could not count narrations by surah: {}", e.getMessage());
        }
        return out;
    }

    /** Ayah number to how many narrations are linked to that verse, for one surah. */
    public Map<Integer, Long> verseCounts(int surah) {
        Map<Integer, Long> out = new TreeMap<>();
        try (ESClientProvider provider = new ESClientProvider()) {
            SearchResponse<Map> response = provider.client().search(s -> s.index(ESClientProvider.INDEX)
                    .size(0)
                    .query(q -> q.term(t -> t.field("verse_surahs").value(String.valueOf(surah))))
                    .aggregations("verses", a -> a.terms(t -> t.field("verse_keys").size(400)
                            .include(i -> i.regexp(surah + ":[0-9]+")))),
                    Map.class);
            for (var bucket : response.aggregations().get("verses").sterms().buckets().array()) {
                out.put(Integer.parseInt(bucket.key().stringValue().split(":")[1]), bucket.docCount());
            }
        } catch (Exception e) {
            LOGGER.warn("Could not count narrations for surah {}: {}", surah, e.getMessage());
        }
        return out;
    }

    /** Every shown link to this verse ("2:255"), strongest kind first, then in book order. */
    public List<Link> verseLinks(String verseKey) {
        return links(verseKey, 0);
    }

    /** Narrations that name the surah itself rather than one of its verses. */
    public List<Link> surahLinks(int surah) {
        return links(null, surah);
    }

    private List<Link> links(String verseKey, int surah) {
        List<Link> out = new ArrayList<>();
        try (ESClientProvider provider = new ESClientProvider()) {
            SearchResponse<Map> response = provider.client().search(s -> s.index(linksIndex)
                    .size(2000)
                    .source(src -> src.filter(f -> f.includes(List.of(
                            "hadith_id", "hadith_book", "link_kind", "reason", "reason_ar"))))
                    .query(q -> q.bool(b -> {
                        b.filter(f -> f.term(t -> t.field("shown").value(true)));
                        if (verseKey != null) {
                            b.filter(f -> f.term(t -> t.field("verse_key").value(verseKey)));
                        } else {
                            b.filter(f -> f.term(t -> t.field("surah_number").value(surah)));
                            // Not "exists": a link to the whole surah carries an empty verse_key, and to
                            // Elasticsearch an empty string is a value, so that found none of them.
                            b.mustNot(m -> m.wildcard(w -> w.field("verse_key").value("?*")));
                        }
                        return b;
                    })), Map.class);
            for (Hit<Map> hit : response.hits().hits()) {
                Map<?, ?> src = hit.source();
                if (src == null || src.get("hadith_id") == null) {
                    continue;
                }
                String kind = text(src.get("link_kind"));
                out.add(new Link(String.valueOf(src.get("hadith_id")), text(src.get("hadith_book")),
                        kind.isEmpty() ? "mention" : kind, text(src.get("reason")), text(src.get("reason_ar"))));
            }
        } catch (Exception e) {
            LOGGER.warn("Could not read the links for {}: {}", verseKey != null ? verseKey : "surah " + surah,
                    e.getMessage());
        }
        out.sort(order());
        return out;
    }

    /** The narration documents for these ids, in the order given; a missing one is left out. */
    public Map<String, Map<String, Object>> narrations(List<String> ids, List<String> fields) {
        Map<String, Map<String, Object>> found = new HashMap<>();
        if (ids.isEmpty()) {
            return found;
        }
        try (ESClientProvider provider = new ESClientProvider()) {
            MgetResponse<Map> response = provider.client().mget(r -> r.index(ESClientProvider.INDEX)
                    .ids(ids).sourceIncludes(fields), Map.class);
            for (MultiGetResponseItem<Map> item : response.docs()) {
                if (item.result() != null && item.result().found() && item.result().source() != null) {
                    @SuppressWarnings("unchecked")
                    Map<String, Object> source = item.result().source();
                    found.put(item.result().id(), source);
                }
            }
        } catch (Exception e) {
            LOGGER.warn("Could not read narrations: {}", e.getMessage());
        }
        Map<String, Map<String, Object>> ordered = new LinkedHashMap<>();
        for (String id : ids) {
            if (found.containsKey(id)) {
                ordered.put(id, found.get(id));
            }
        }
        return ordered;
    }

    private Comparator<Link> order() {
        Map<String, Integer> shelf = new HashMap<>();
        int i = 0;
        for (BookCatalog.Book book : catalog.books()) {
            shelf.put(book.name(), i++);
        }
        return Comparator.<Link>comparingInt(l -> rank(l.kind()))
                .thenComparingInt(l -> shelf.getOrDefault(l.book(), Integer.MAX_VALUE))
                .thenComparingInt(l -> number(VOLUME, l.hadithId()))
                .thenComparingInt(l -> number(NUMBER, l.hadithId()))
                .thenComparing(Link::hadithId);
    }

    static int rank(String kind) {
        int at = KIND_ORDER.indexOf(kind);
        return at < 0 ? KIND_ORDER.size() : at;
    }

    private static int number(Pattern pattern, String id) {
        Matcher m = pattern.matcher(id);
        return m.find() ? Integer.parseInt(m.group(1)) : 0;
    }

    private static String text(Object value) {
        return value == null ? "" : String.valueOf(value).trim();
    }
}
