package com.rewayaat.service;

import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.elasticsearch.core.MgetResponse;
import co.elastic.clients.elasticsearch.core.mget.MultiGetResponseItem;
import com.rewayaat.config.ESClientProvider;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * Reads precomputed hadith-to-Quran links from the Quranic insights index.
 *
 * <p>Since the v2 rebuild (2026-11) every link was reviewed and carries a {@code kind}
 * (quoted, explains, ruling, theme) and a one-line {@code reason} in English and Arabic
 * saying what connects the narration to the verse. The document also lists
 * {@code quotes}: the places where the narration's own text quotes or cites one of its
 * verses, with offsets into the {@code arabic} or {@code english} field, so the page can
 * make that text a link to the verse. Documents from the old index have neither, and
 * everything here treats them as absent rather than failing.
 */
@Service
public class QuranicInsightsService {

    private static final Logger LOGGER = LoggerFactory.getLogger(QuranicInsightsService.class);

    @Value("${quranic.insights.enabled:true}")
    private boolean enabled;

    @Value("${quranic.insights.index:rewayaat_quranic_insights}")
    private String indexName;

    @Value("${quranic.insights.max-candidates:10}")
    private int maxCandidates;

    /**
     * Candidate counts for many narrations at once.
     *
     * <p>The card's TAFSIR rail shows a count the way RELATED does, and a chapter page
     * renders up to 500 cards — asking per narration would be 500 round trips for a
     * number most readers never look at. One multi-get answers the whole page.
     */
    public Map<String, Integer> insightCounts(List<String> hadithIds) {
        List<String> ids = hadithIds == null ? List.of() : hadithIds.stream()
                .filter(id -> id != null && !id.isBlank())
                .distinct()
                .toList();
        if (!enabled || ids.isEmpty()) {
            return Map.of();
        }
        Map<String, Integer> counts = new LinkedHashMap<>();
        try (ESClientProvider provider = new ESClientProvider()) {
            MgetResponse<Map> response = provider.client().mget(
                    r -> r.index(indexName).ids(ids).sourceIncludes("candidate_count"), Map.class);
            for (MultiGetResponseItem<Map> item : response.docs()) {
                if (item.result() == null || !item.result().found() || item.result().source() == null) {
                    continue;
                }
                @SuppressWarnings("unchecked")
                Map<String, Object> source = item.result().source();
                counts.put(item.result().id(), intValue(source.get("candidate_count")));
            }
        } catch (Exception e) {
            // A missing count is a rail without a badge, not a broken page.
            LOGGER.warn("Could not load Quranic insight counts", e);
        }
        return counts;
    }

    public Map<String, Object> insightOverview(String hadithId, boolean countOnly, boolean all) {
        return overview(loadLightDocument(hadithId), countOnly, all);
    }

    /** The API payload for one index document's _source; package-visible for tests. */
    Map<String, Object> overviewFromSource(Map<String, Object> source, String hadithId, boolean countOnly, boolean all) {
        return overview(source == null ? null : parseLightDocument(source, hadithId), countOnly, all);
    }

    private Map<String, Object> overview(LightDocument document, boolean countOnly, boolean all) {
        int count = document == null ? 0 : document.count();

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("ok", true);
        payload.put("count", count);
        if (!countOnly && document != null) {
            java.util.stream.Stream<Candidate> candidates = document.candidates().stream();
            if (!all) {
                candidates = candidates.limit(Math.max(1, maxCandidates));
            }
            payload.put("candidates", candidates
                    .map(this::toOverviewMap)
                    .toList());
            payload.put("quotes", document.quotes());
            // One explanation per narration, covering every verse it is linked to; absent for most.
            if (document.explanation() != null) {
                payload.put("explanation", document.explanation());
            }
        } else if (!countOnly) {
            payload.put("candidates", List.of());
            payload.put("quotes", List.of());
        }
        return payload;
    }

    private LightDocument loadLightDocument(String hadithId) {
        String safeId = safeText(hadithId);
        if (!enabled || safeId.isBlank()) {
            return null;
        }
        try (ESClientProvider provider = new ESClientProvider()) {
            GetResponse<Map> response = provider.client().get(g -> g.index(indexName).id(safeId), Map.class);
            if (!response.found() || response.source() == null) {
                return null;
            }
            return parseLightDocument(response.source(), safeId);
        } catch (Exception ex) {
            LOGGER.warn("Unable to load Quranic light document for hadith {}", hadithId, ex);
            return null;
        }
    }

    private LightDocument parseLightDocument(Map source, String hadithId) {
        List<Candidate> candidates = new ArrayList<>();
        for (Map<String, Object> rawCandidate : readMapList(source.get("candidates"))) {
            String verseKey = safeText(rawCandidate.get("verse_key"));
            if (verseKey.isBlank()) {
                continue;
            }
            List<TafsirSnippet> snippets = readMapList(rawCandidate.get("tafsir_snippets")).stream()
                    .map(this::parseSnippet)
                    .filter(snippet -> !snippet.commentaryText().isBlank())
                    .sorted(Comparator.comparingDouble(TafsirSnippet::commentaryScore).reversed())
                    .toList();
            Candidate candidate = new Candidate(
                    verseKey,
                    safeText(rawCandidate.get("surah_name_english")),
                    intValue(rawCandidate.get("surah_number")),
                    intValue(rawCandidate.get("ayah_number")),
                    safeText(rawCandidate.get("text_english")),
                    safeText(rawCandidate.get("text_arabic")),
                    doubleValue(rawCandidate.get("combined_score")),
                    readStringList(rawCandidate.get("shared_tags")),
                    safeText(rawCandidate.get("kind")),
                    safeText(rawCandidate.get("reason")),
                    safeText(rawCandidate.get("reason_ar")),
                    safeText(rawCandidate.get("surah_name_arabic")),
                    Boolean.TRUE.equals(rawCandidate.get("quoted")),
                    snippets,
                    safeText(rawCandidate.get("mention")),
                    safeText(rawCandidate.get("cited"))
            );
            candidates.add(candidate);
        }
        candidates.sort(Comparator
                .comparingDouble(Candidate::combinedScore).reversed()
                .thenComparing(Candidate::verseKey));
        int count = intValue(source.get("candidate_count"));
        if (count <= 0) {
            count = candidates.size();
        }
        return new LightDocument(
                hadithId,
                safeText(source.get("hadith_book")),
                safeText(source.get("hadith_number")),
                safeText(source.get("hadith_chapter")),
                safeText(source.get("hadith_section")),
                safeText(source.get("hadith_english")),
                safeText(source.get("hadith_semantic_matn_source")),
                safeText(source.get("hadith_semantic_english_hint_source")),
                count,
                candidates,
                readQuotes(source.get("quotes")),
                source.get("explanation")
        );
    }

    /**
     * Quote spans, kept only when they point at a verse or a surah, in a field the page draws.
     *
     * <p>Since v3 the span pass stores the uncertain ones too (an echo it was not sure of), with
     * {@code shown: false}: they wait for a reviewer and are never given to a reader. A v2 span
     * has no {@code shown} and no {@code target}, and is a verse quote.
     */
    private List<Map<String, Object>> readQuotes(Object raw) {
        List<Map<String, Object>> quotes = new ArrayList<>();
        for (Map<String, Object> q : readMapList(raw)) {
            if (Boolean.FALSE.equals(q.get("shown"))) {
                continue;
            }
            String verseKey = safeText(q.get("verse_key"));
            String target = safeText(q.get("target"));
            if (target.isBlank()) {
                target = verseKey;
            }
            boolean surah = target.startsWith("surah:");
            String field = safeText(q.get("field"));
            String text = safeText(q.get("text"));
            if ((verseKey.isBlank() && !surah) || text.isBlank()
                    || !(field.equals("arabic") || field.equals("english"))) {
                continue;
            }
            Map<String, Object> quote = new LinkedHashMap<>();
            quote.put("verse_key", verseKey);
            quote.put("target", target);
            quote.put("kind", safeText(q.get("kind")));
            quote.put("source", safeText(q.get("source")));
            quote.put("field", field);
            quote.put("start", intValue(q.get("start")));
            quote.put("end", intValue(q.get("end")));
            quote.put("text", text);
            quote.put("occurrence", Math.max(1, intValue(q.get("occurrence"))));
            quote.put("occurrences", Math.max(1, intValue(q.get("occurrences"))));
            quote.put("also", readStringList(q.get("also")));
            quotes.add(quote);
        }
        return quotes;
    }

    /** "2:255" → [2:255]; "21:52-58" → [21:52 … 21:58], at most twelve; a surah → []. */
    static List<String> expandTarget(String target) {
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("(\\d+):(\\d+)(?:-(\\d+))?")
                .matcher(target == null ? "" : target.trim());
        if (!m.matches()) {
            return List.of();
        }
        int from = Integer.parseInt(m.group(2));
        int to = m.group(3) == null ? from : Integer.parseInt(m.group(3));
        List<String> keys = new ArrayList<>();
        for (int a = from; a <= Math.min(to, from + 11); a++) {
            keys.add(m.group(1) + ":" + a);
        }
        return keys;
    }

    private static final List<String> VERSE_QUOTE_FIELDS = List.of(
            "quotes", "span_verses", "surahs",
            "candidates.verse_key", "candidates.kind", "candidates.reason", "candidates.reason_ar",
            "candidates.text_arabic", "candidates.text_english", "candidates.surah_name_english",
            "candidates.surah_name_arabic", "candidates.surah_number", "candidates.ayah_number");

    /**
     * Where the text of each narration quotes, cites or names the Qur'an, for many narrations
     * at once, with the verses and surahs those places point at.
     *
     * <p>The page makes each place a link that opens the verse in place. A chapter page draws
     * twenty cards and a search page ten, so this is one multi-get for the page, and only the
     * fields that card needs: the tafsir passages stay behind for the Qur'an panel. A narration
     * with nothing to mark is left out.
     */
    public Map<String, Object> verseQuotes(List<String> hadithIds) {
        List<String> ids = hadithIds == null ? List.of() : hadithIds.stream()
                .map(this::safeText)
                .filter(id -> !id.isBlank())
                .distinct()
                .limit(100)
                .toList();
        Map<String, Object> narrations = new LinkedHashMap<>();
        if (enabled && !ids.isEmpty()) {
            try (ESClientProvider provider = new ESClientProvider()) {
                MgetResponse<Map> response = provider.client().mget(
                        r -> r.index(indexName).ids(ids).sourceIncludes(VERSE_QUOTE_FIELDS), Map.class);
                for (MultiGetResponseItem<Map> item : response.docs()) {
                    if (item.result() == null || !item.result().found() || item.result().source() == null) {
                        continue;
                    }
                    @SuppressWarnings("unchecked")
                    Map<String, Object> source = item.result().source();
                    Map<String, Object> entry = verseQuotesFromSource(source);
                    if (entry != null) {
                        narrations.put(item.result().id(), entry);
                    }
                }
            } catch (Exception e) {
                // Plain text is the page as it was before; nothing is lost but the links.
                LOGGER.warn("Could not load verse quotes", e);
            }
        }
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("narrations", narrations);
        return payload;
    }

    /** One narration's quotes and the verses and surahs they need; package-visible for tests. */
    Map<String, Object> verseQuotesFromSource(Map<String, Object> source) {
        List<Map<String, Object>> quotes = readQuotes(source.get("quotes"));
        if (quotes.isEmpty()) {
            return null;
        }
        LinkedHashSet<String> wanted = new LinkedHashSet<>();
        LinkedHashSet<Integer> wantedSurahs = new LinkedHashSet<>();
        for (Map<String, Object> q : quotes) {
            String target = (String) q.get("target");
            if (target.startsWith("surah:")) {
                wantedSurahs.add(intValue(target.substring(6)));
                continue;
            }
            wanted.addAll(expandTarget(target));
            @SuppressWarnings("unchecked")
            List<String> also = (List<String>) q.get("also");
            for (String a : also) {
                wanted.addAll(expandTarget(a));
            }
        }
        Map<String, Object> verses = new LinkedHashMap<>();
        for (Map<String, Object> c : readMapList(source.get("candidates"))) {
            String key = safeText(c.get("verse_key"));
            if (wanted.contains(key) && !verses.containsKey(key)) {
                verses.put(key, verseCard(c, true));
            }
        }
        for (Map<String, Object> v : readMapList(source.get("span_verses"))) {
            String key = safeText(v.get("verse_key"));
            if (wanted.contains(key) && !verses.containsKey(key)) {
                verses.put(key, verseCard(v, false));
            }
        }
        Map<String, Object> surahs = new LinkedHashMap<>();
        for (Map<String, Object> s : readMapList(source.get("surahs"))) {
            int n = intValue(s.get("surah_number"));
            if (wantedSurahs.contains(n)) {
                Map<String, Object> card = new LinkedHashMap<>();
                card.put("surah_number", n);
                card.put("surah_name_english", safeText(s.get("surah_name_english")));
                card.put("surah_name_arabic", safeText(s.get("surah_name_arabic")));
                card.put("ayah_count", intValue(s.get("ayah_count")));
                card.put("opening_arabic", safeText(s.get("opening_arabic")));
                card.put("opening_english", safeText(s.get("opening_english")));
                surahs.put(String.valueOf(n), card);
            }
        }
        Map<String, Object> entry = new LinkedHashMap<>();
        entry.put("quotes", quotes);
        entry.put("verses", verses);
        entry.put("surahs", surahs);
        return entry;
    }

    /** A verse as the popover shows it; a linked verse brings the reason it is linked. */
    private Map<String, Object> verseCard(Map<String, Object> raw, boolean linked) {
        Map<String, Object> card = new LinkedHashMap<>();
        card.put("verse_key", safeText(raw.get("verse_key")));
        card.put("surah_number", intValue(raw.get("surah_number")));
        card.put("ayah_number", intValue(raw.get("ayah_number")));
        card.put("surah_name_english", safeText(raw.get("surah_name_english")));
        card.put("surah_name_arabic", safeText(raw.get("surah_name_arabic")));
        card.put("text_arabic", safeText(raw.get("text_arabic")));
        card.put("text_english", safeText(raw.get("text_english")));
        card.put("linked", linked);
        if (linked) {
            card.put("kind", safeText(raw.get("kind")));
            card.put("reason", safeText(raw.get("reason")));
            card.put("reason_ar", safeText(raw.get("reason_ar")));
        }
        return card;
    }

    private TafsirSnippet parseSnippet(Map<String, Object> source) {
        return new TafsirSnippet(
                safeText(source.get("tafsir_slug")),
                safeText(source.get("tafsir_name")),
                safeText(source.get("commentary_text")),
                safeText(source.get("commentary_text_highlighted")),
                safeText(source.get("source_url")),
                safeText(source.get("section_title")),
                doubleValue(source.get("commentary_score")),
                safeText(source.get("language")),
                safeText(source.get("preview"))
        );
    }

    private Map<String, Object> toOverviewMap(Candidate candidate) {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("verse_key", candidate.verseKey());
        payload.put("reference", candidate.referenceLabel());
        payload.put("surah_name_english", candidate.surahNameEnglish());
        payload.put("surah_number", candidate.surahNumber());
        payload.put("ayah_number", candidate.ayahNumber());
        payload.put("text_english", candidate.textEnglish());
        payload.put("text_arabic", candidate.textArabic());
        payload.put("combined_score", candidate.combinedScore());
        payload.put("shared_tags", candidate.sharedTags());
        payload.put("surah_name_arabic", candidate.surahNameArabic());
        payload.put("kind", candidate.kind());
        payload.put("reason", candidate.reason());
        payload.put("reason_ar", candidate.reasonAr());
        payload.put("quoted", candidate.quoted());
        payload.put("mention", candidate.mention());
        payload.put("cited", candidate.cited());
        payload.put("tafsir_snippet_count", candidate.snippets().size());
        payload.put("sources", candidate.sourceNames());
        List<Map<String, Object>> snippets = new ArrayList<>();
        for (TafsirSnippet snippet : candidate.snippets()) {
            Map<String, Object> s = new LinkedHashMap<>();
            s.put("tafsir_slug", snippet.tafsirSlug());
            s.put("tafsir_name", snippet.tafsirName());
            s.put("commentary_text", snippet.commentaryText());
            s.put("commentary_text_highlighted", snippet.commentaryTextHighlighted());
            s.put("source_url", snippet.sourceUrl());
            s.put("section_title", snippet.sectionTitle());
            s.put("commentary_score", snippet.commentaryScore());
            s.put("language", snippet.languageOrInferred());
            s.put("preview", snippet.preview());
            snippets.add(s);
        }
        payload.put("tafsir_snippets", snippets);
        return payload;
    }

    private List<Map<String, Object>> readMapList(Object raw) {
        if (!(raw instanceof List<?> items)) {
            return List.of();
        }
        List<Map<String, Object>> values = new ArrayList<>();
        for (Object item : items) {
            if (item instanceof Map<?, ?> map) {
                Map<String, Object> value = new LinkedHashMap<>();
                for (Map.Entry<?, ?> entry : map.entrySet()) {
                    if (entry.getKey() != null) {
                        value.put(String.valueOf(entry.getKey()), entry.getValue());
                    }
                }
                values.add(value);
            }
        }
        return values;
    }

    private List<String> readStringList(Object raw) {
        if (!(raw instanceof List<?> items)) {
            return List.of();
        }
        LinkedHashSet<String> values = new LinkedHashSet<>();
        for (Object item : items) {
            String value = safeText(item);
            if (!value.isBlank()) {
                values.add(value);
            }
        }
        return new ArrayList<>(values);
    }

    private String safeText(Object raw) {
        return raw == null ? "" : String.valueOf(raw).trim();
    }

    private int intValue(Object raw) {
        if (raw instanceof Number number) {
            return number.intValue();
        }
        try {
            return Integer.parseInt(safeText(raw));
        } catch (NumberFormatException ex) {
            return 0;
        }
    }

    private double doubleValue(Object raw) {
        if (raw instanceof Number number) {
            return number.doubleValue();
        }
        try {
            return Double.parseDouble(safeText(raw));
        } catch (NumberFormatException ex) {
            return 0d;
        }
    }

    private String compactWhitespace(String value) {
        return safeText(value).replaceAll("\\s+", " ").trim();
    }

    private record LightDocument(
            String hadithId,
            String hadithBook,
            String hadithNumber,
            String hadithChapter,
            String hadithSection,
            String hadithEnglish,
            String hadithArabic,
            String hadithEnglishHint,
            int count,
            List<Candidate> candidates,
            List<Map<String, Object>> quotes,
            Object explanation) {

        private Candidate findCandidate(String verseKey) {
            String safeVerseKey = verseKey == null ? "" : verseKey.trim();
            if (safeVerseKey.isBlank()) {
                return null;
            }
            for (Candidate candidate : candidates) {
                if (safeVerseKey.equals(candidate.verseKey())) {
                    return candidate;
                }
            }
            return null;
        }
    }

    private record Candidate(
            String verseKey,
            String surahNameEnglish,
            int surahNumber,
            int ayahNumber,
            String textEnglish,
            String textArabic,
            double combinedScore,
            List<String> sharedTags,
            String kind,
            String reason,
            String reasonAr,
            String surahNameArabic,
            boolean quoted,
            List<TafsirSnippet> snippets,
            String mention,
            String cited) {

        private String referenceLabel() {
            if (!surahNameEnglish.isBlank() && ayahNumber > 0) {
                return surahNameEnglish + " " + ayahNumber;
            }
            if (surahNumber > 0 && ayahNumber > 0) {
                return surahNumber + ":" + ayahNumber;
            }
            return verseKey;
        }

        private List<String> sourceNames() {
            LinkedHashSet<String> names = new LinkedHashSet<>();
            for (TafsirSnippet snippet : snippets) {
                if (!snippet.tafsirName().isBlank()) {
                    names.add(snippet.tafsirName());
                }
            }
            return new ArrayList<>(names);
        }
    }

    private record TafsirSnippet(
            String tafsirSlug,
            String tafsirName,
            String commentaryText,
            String commentaryTextHighlighted,
            String sourceUrl,
            String sectionTitle,
            double commentaryScore,
            String language,
            String preview) {

        /**
         * The passage's language. The v1 index has no such field, so after a rollback the
         * slug decides: the Arabic tafsir slugs all start "ar-".
         */
        private String languageOrInferred() {
            if (!language.isBlank()) {
                return language;
            }
            return tafsirSlug.startsWith("ar-") ? "ar" : "en";
        }

        private String sourceLabel() {
            if (!tafsirName.isBlank()) {
                return tafsirName;
            }
            if (!tafsirSlug.isBlank()) {
                return tafsirSlug.replace('-', ' ').toUpperCase(Locale.ROOT);
            }
            return "Unknown Source";
        }
    }
}
