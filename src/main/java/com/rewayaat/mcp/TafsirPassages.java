package com.rewayaat.mcp;

import co.elastic.clients.elasticsearch.core.SearchResponse;
import com.rewayaat.config.ESClientProvider;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/**
 * Reads the commentary on a verse from the passages {@code build_tafsir_passages.py} makes.
 *
 * <p>Not from {@code rewayaat_tafsir}: that index holds commentary on several verses cut into even
 * pieces, one per verse, so a piece is often about its neighbour, and the first piece of each is
 * gone. A passage here is whole and is filed under every verse it covers.
 */
@Component
public class TafsirPassages {

    private static final int MOST = 60;

    private final String index;

    public TafsirPassages(@Value("${tafsir.passages.index:rewayaat_tafsir_passages}") String index) {
        this.index = index;
    }

    /** Every passage covering the verse, the narrowest first, so a passage on it alone leads. */
    @SuppressWarnings({"unchecked", "rawtypes"})
    public List<Map<String, Object>> covering(String verseKey) throws Exception {
        try (ESClientProvider provider = new ESClientProvider()) {
            SearchResponse<Map> response = provider.client().search(s -> s
                    .index(index).size(MOST)
                    .query(q -> q.term(t -> t.field("verse_keys").value(verseKey))), Map.class);
            List<Map<String, Object>> passages = new ArrayList<>();
            response.hits().hits().forEach(hit -> passages.add((Map<String, Object>) hit.source()));
            passages.sort(java.util.Comparator.comparingInt(TafsirPassages::span));
            return passages;
        }
    }

    static int span(Map<String, Object> passage) {
        return number(passage.get("ayah_end")) - number(passage.get("ayah_start"));
    }

    static int number(Object value) {
        return value instanceof Number n ? n.intValue() : 0;
    }

    /** Where the passage reaches this verse, or 0 where that is not known. */
    public static int startFor(Map<String, Object> passage, String verseKey) {
        String ayah = verseKey.substring(verseKey.indexOf(':') + 1);
        return passage.get("verse_starts") instanceof Map<?, ?> starts ? number(starts.get(ayah)) : 0;
    }

    /** «2:255», or «2:255-257» for a passage on several verses together. */
    public static String covers(Map<String, Object> passage) {
        int from = number(passage.get("ayah_start"));
        int to = number(passage.get("ayah_end"));
        return number(passage.get("surah_number")) + ":" + from + (to > from ? "-" + to : "");
    }
}
