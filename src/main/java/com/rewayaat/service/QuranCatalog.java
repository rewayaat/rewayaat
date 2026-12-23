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
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The 114 surahs, their names and lengths, and the text of any verse, from the Qur'an index.
 *
 * <p>The surah table is read once, on first use, and kept: it never changes. A failed read is
 * not kept, so the next request tries again rather than serving an empty Qur'an for the life
 * of the process.
 */
@Service
public class QuranCatalog {

    private static final Logger LOGGER = LoggerFactory.getLogger(QuranCatalog.class);
    private static final Pattern VERSE_KEY = Pattern.compile("^(\\d{1,3}):(\\d{1,3})$");
    /** «سُورَةُ البَقَرَةِ» is how the index names it; a label wants «البَقَرَةِ». */
    private static final Pattern SURAH_WORD = Pattern.compile("^\\s*سُ?ورَ?ةُ?\\s+");

    public record Surah(int number, String nameEn, String nameAr, String meaning, int ayahCount,
                        String revelation) {
    }

    @Value("${quran.index:rewayaat_quran}")
    private String index;

    private volatile List<Surah> surahs;

    /** All 114 in order, or an empty list when the index cannot be read just now. */
    public List<Surah> surahs() {
        List<Surah> held = surahs;
        if (held != null) {
            return held;
        }
        synchronized (this) {
            if (surahs == null) {
                List<Surah> loaded = load();
                if (!loaded.isEmpty()) {
                    surahs = loaded;
                }
                return loaded;
            }
            return surahs;
        }
    }

    public Optional<Surah> surah(int number) {
        List<Surah> all = surahs();
        return number >= 1 && number <= all.size() ? Optional.of(all.get(number - 1)) : Optional.empty();
    }

    /** "2:255" when it names a verse that exists, otherwise empty; leading zeros dropped. */
    public Optional<String> verseKey(String raw) {
        if (raw == null) {
            return Optional.empty();
        }
        Matcher m = VERSE_KEY.matcher(raw.trim());
        if (!m.matches()) {
            return Optional.empty();
        }
        int s = Integer.parseInt(m.group(1));
        int a = Integer.parseInt(m.group(2));
        return surah(s).filter(found -> a >= 1 && a <= found.ayahCount()).map(found -> s + ":" + a);
    }

    /** Arabic and English text of each verse asked for, keyed "2:255", in the order asked. */
    public Map<String, Map<String, Object>> verses(List<String> keys) {
        Map<String, Map<String, Object>> out = new LinkedHashMap<>();
        if (keys == null || keys.isEmpty()) {
            return out;
        }
        try (ESClientProvider provider = new ESClientProvider()) {
            MgetResponse<Map> response = provider.client().mget(r -> r.index(index).ids(keys)
                    .sourceIncludes(List.of("text_arabic", "text_english", "surah_number", "ayah_number")), Map.class);
            for (MultiGetResponseItem<Map> item : response.docs()) {
                if (item.result() != null && item.result().found() && item.result().source() != null) {
                    @SuppressWarnings("unchecked")
                    Map<String, Object> source = item.result().source();
                    out.put(item.result().id(), source);
                }
            }
        } catch (Exception e) {
            LOGGER.warn("Could not read verses {}: {}", keys, e.getMessage());
        }
        return out;
    }

    /** The surah's name for a label: «البقرة» on the Arabic site, «Al-Baqara» on the English. */
    public static String label(Surah surah, boolean arabic) {
        return arabic ? surah.nameAr() : surah.nameEn();
    }

    private List<Surah> load() {
        try (ESClientProvider provider = new ESClientProvider()) {
            SearchResponse<Map> firsts = provider.client().search(s -> s.index(index)
                    .size(200)
                    .query(q -> q.term(t -> t.field("ayah_number").value(1)))
                    .source(src -> src.filter(f -> f.includes(List.of("surah_number", "surah_name_english",
                            "surah_name_arabic", "surah_name_english_transliteration", "revelation_type")))),
                    Map.class);
            SearchResponse<Map> lengths = provider.client().search(s -> s.index(index)
                    .size(0)
                    .aggregations("by_surah", a -> a.terms(t -> t.field("surah_number").size(200))
                            .aggregations("last", sub -> sub.max(m -> m.field("ayah_number")))),
                    Map.class);
            Map<Integer, Integer> ayahs = new LinkedHashMap<>();
            for (var bucket : lengths.aggregations().get("by_surah").lterms().buckets().array()) {
                ayahs.put((int) bucket.key(), (int) Math.round(bucket.aggregations().get("last").max().value()));
            }
            Surah[] table = new Surah[114];
            for (Hit<Map> hit : firsts.hits().hits()) {
                Map<?, ?> src = hit.source();
                if (src == null) {
                    continue;
                }
                int n = Integer.parseInt(String.valueOf(src.get("surah_number")));
                if (n < 1 || n > 114) {
                    continue;
                }
                String ar = SURAH_WORD.matcher(String.valueOf(src.get("surah_name_arabic"))).replaceFirst("").trim();
                table[n - 1] = new Surah(n, String.valueOf(src.get("surah_name_english")), ar,
                        src.get("surah_name_english_transliteration") == null ? ""
                                : String.valueOf(src.get("surah_name_english_transliteration")),
                        ayahs.getOrDefault(n, 0),
                        src.get("revelation_type") == null ? "" : String.valueOf(src.get("revelation_type")));
            }
            List<Surah> list = new ArrayList<>();
            for (Surah s : table) {
                if (s == null) {
                    LOGGER.warn("The Qur'an index is missing a surah; the catalog is not kept");
                    return List.of();
                }
                list.add(s);
            }
            return List.copyOf(list);
        } catch (Exception e) {
            LOGGER.warn("Could not read the surah table: {}", e.getMessage());
            return List.of();
        }
    }
}
