package com.rewayaat.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.regex.Pattern;

/**
 * The one place the search filters by narrator and by book are validated, and the one place
 * ids and book names become labels.
 *
 * <p>The page and the API both take {@code narrator=} and {@code book=}, and a reader can
 * type anything into either, so every pin is normalised here before it reaches a query and
 * the normalised pins are echoed back ({@code appliedFilters}) for the page to rewrite its
 * address with. Nothing is silently trusted, and nothing is silently kept.
 *
 * <p>The URL space is bounded on purpose: three narrators and five books at most, however
 * many params a request carries, so a hostile URL with fifty of them costs what one with
 * three costs. See issue #170, sections 3.1 and 14.1.
 */
@Service
public class SearchFacets {

    private static final Logger LOGGER = LoggerFactory.getLogger(SearchFacets.class);

    public static final int MAX_NARRATORS = 3;
    public static final int MAX_BOOKS = 5;
    public static final int MAX_VERSES = 3;
    /** How many raw values are looked at; past this the rest are noise and are not even read. */
    private static final int MAX_RAW = 10;
    private static final Pattern NARRATOR_ID = Pattern.compile("^n\\d{6}$");

    public record Narrators(List<String> ids, List<Map<String, Object>> labels, List<String> dropped) {
        public static Narrators none() {
            return new Narrators(List.of(), List.of(), List.of());
        }
    }

    public record Books(List<String> names, List<Map<String, Object>> labels) {
        public static Books none() {
            return new Books(List.of(), List.of());
        }
    }

    public record Verses(List<String> keys, List<Map<String, Object>> labels) {
        public static Verses none() {
            return new Verses(List.of(), List.of());
        }
    }

    private final NarratorService narrators;
    private final BookCatalog catalog;
    private final QuranCatalog quran;
    private final boolean enabled;

    @Autowired
    public SearchFacets(NarratorService narrators, BookCatalog catalog, QuranCatalog quran,
            @Value("${rewayaat.search.facet-filters.enabled:true}") boolean enabled) {
        this.narrators = narrators;
        this.catalog = catalog;
        this.quran = quran;
        this.enabled = enabled;
    }

    /** Without the Qur'an catalog: no verse pins, no verse counts. */
    public SearchFacets(NarratorService narrators, BookCatalog catalog, boolean enabled) {
        this(narrators, catalog, null, enabled);
    }

    /** The kill switch: false means narrator and book filters and counts are off. */
    public boolean enabled() {
        return enabled;
    }

    /**
     * Normalises narrator pins: trimmed, lowercased, {@code ^n\d{6}$} only, de-duplicated; a
     * merged man is replaced by the man he moved to; ids that name nobody are dropped (and
     * reported); the first three are kept. Values that are not an id at all are reported as
     * dropped too, so the page can say so; blank ones are ignored. Imam ids are not valid
     * (decision D6).
     */
    public Narrators resolveNarrators(List<String> raw) {
        if (!enabled || raw == null || raw.isEmpty()) {
            return Narrators.none();
        }
        Set<String> candidates = new LinkedHashSet<>();
        Set<String> dropped = new LinkedHashSet<>();
        int seen = 0;
        for (String value : raw) {
            if (value == null || value.isBlank()) {
                continue;
            }
            if (++seen > MAX_RAW) {
                break;
            }
            String id = value.trim().toLowerCase(Locale.ROOT);
            if (NARRATOR_ID.matcher(id).matches()) {
                candidates.add(id);
            } else {
                dropped.add(id.length() > 40 ? id.substring(0, 40) : id);
            }
        }
        if (candidates.isEmpty()) {
            return new Narrators(List.of(), List.of(), new ArrayList<>(dropped));
        }
        Map<String, Map<String, Object>> found = narrators.names(candidates);
        Set<String> chosen = new LinkedHashSet<>();
        // A merged man is followed once; the man he moved to needs his own lookup.
        Set<String> targets = new LinkedHashSet<>();
        for (String id : candidates) {
            Map<String, Object> doc = found.get(id);
            String movedTo = doc == null ? null : text(doc.get("moved_to"));
            if (movedTo != null) {
                String target = movedTo.trim().toLowerCase(Locale.ROOT);
                if (NARRATOR_ID.matcher(target).matches() && !found.containsKey(target)) {
                    targets.add(target);
                }
            }
        }
        Map<String, Map<String, Object>> all = new LinkedHashMap<>(found);
        if (!targets.isEmpty()) {
            all.putAll(narrators.names(targets));
        }
        List<Map<String, Object>> labels = new ArrayList<>();
        for (String id : candidates) {
            Map<String, Object> doc = all.get(id);
            if (doc == null) {
                dropped.add(id);
                continue;
            }
            String movedTo = text(doc.get("moved_to"));
            String finalId = id;
            if (movedTo != null) {
                finalId = movedTo.trim().toLowerCase(Locale.ROOT);
                doc = all.get(finalId);
                if (doc == null || text(doc.get("moved_to")) != null) {
                    dropped.add(id);
                    continue;
                }
            }
            if (chosen.size() >= MAX_NARRATORS) {
                break;
            }
            if (chosen.add(finalId)) {
                labels.add(narratorLabel(finalId, doc));
            }
        }
        return new Narrators(new ArrayList<>(chosen), labels, new ArrayList<>(dropped));
    }

    /**
     * Normalises book pins from catalog slugs: trimmed, lowercased, known slugs only,
     * de-duplicated, order kept, five at most. {@code names} holds the {@code book} keyword
     * values the query filters on.
     */
    public Books resolveBooks(List<String> rawSlugs) {
        if (!enabled || rawSlugs == null || rawSlugs.isEmpty()) {
            return Books.none();
        }
        Set<String> slugs = new LinkedHashSet<>();
        List<String> names = new ArrayList<>();
        List<Map<String, Object>> labels = new ArrayList<>();
        int seen = 0;
        for (String value : rawSlugs) {
            if (value == null || value.isBlank()) {
                continue;
            }
            if (++seen > MAX_RAW || names.size() >= MAX_BOOKS) {
                break;
            }
            String slug = value.trim().toLowerCase(Locale.ROOT);
            if (!slugs.add(slug)) {
                continue;
            }
            Optional<BookCatalog.Book> book = catalog.book(slug);
            if (book.isPresent()) {
                names.add(book.get().name());
                labels.add(bookLabel(book.get()));
            }
        }
        return new Books(names, labels);
    }

    /**
     * Normalises verse pins: «2:255», a verse that exists, de-duplicated, order kept, three
     * at most. Every pinned verse must be linked to the narration, as with narrators.
     */
    public Verses resolveVerses(List<String> raw) {
        if (!enabled || quran == null || raw == null || raw.isEmpty()) {
            return Verses.none();
        }
        Set<String> keys = new LinkedHashSet<>();
        int seen = 0;
        for (String value : raw) {
            if (value == null || value.isBlank()) {
                continue;
            }
            if (++seen > MAX_RAW || keys.size() >= MAX_VERSES) {
                break;
            }
            quran.verseKey(value).ifPresent(keys::add);
        }
        List<Map<String, Object>> labels = new ArrayList<>();
        for (String key : keys) {
            labels.add(verseLabel(key));
        }
        return new Verses(new ArrayList<>(keys), labels);
    }

    /** Verse counts as labelled facets, in count order. */
    public List<Map<String, Object>> verseFacets(Map<String, Long> counts) {
        List<Map<String, Object>> facets = new ArrayList<>();
        if (!enabled || quran == null || counts == null) {
            return facets;
        }
        try {
            for (Map.Entry<String, Long> entry : counts.entrySet()) {
                if (quran.verseKey(entry.getKey()).isEmpty()) {
                    continue;
                }
                Map<String, Object> facet = verseLabel(entry.getKey());
                facet.put("count", entry.getValue());
                facets.add(facet);
            }
        } catch (RuntimeException e) {
            LOGGER.warn("Could not label the verse facets: {}", e.getMessage());
            return new ArrayList<>();
        }
        return facets;
    }

    private Map<String, Object> verseLabel(String key) {
        Map<String, Object> label = new LinkedHashMap<>();
        String[] parts = key.split(":");
        int surah = Integer.parseInt(parts[0]);
        label.put("key", key);
        label.put("surah", surah);
        label.put("ayah", Integer.parseInt(parts[1]));
        quran.surah(surah).ifPresent(s -> {
            label.put("surahEn", s.nameEn());
            label.put("surahAr", s.nameAr());
        });
        return label;
    }

    /**
     * Labels for the narrators counted in the results, in count order. An id with no
     * document, or a merged one, is left out. A failed lookup yields an empty list, never an
     * error: the search results still render without their narrator pills.
     */
    public List<Map<String, Object>> narratorFacets(Map<String, Long> counts) {
        List<Map<String, Object>> facets = new ArrayList<>();
        if (!enabled || counts == null || counts.isEmpty()) {
            return facets;
        }
        try {
            Map<String, Map<String, Object>> docs = narrators.names(counts.keySet());
            for (Map.Entry<String, Long> entry : counts.entrySet()) {
                Map<String, Object> doc = docs.get(entry.getKey());
                if (doc == null || text(doc.get("moved_to")) != null) {
                    continue;
                }
                Map<String, Object> facet = narratorLabel(entry.getKey(), doc);
                facet.put("count", entry.getValue());
                facets.add(facet);
            }
        } catch (RuntimeException e) {
            LOGGER.warn("Could not label the narrator facets: {}", e.getMessage());
            return new ArrayList<>();
        }
        return facets;
    }

    /** Book counts as labelled facets; a name the catalog does not know is left out. */
    public List<Map<String, Object>> bookFacets(Map<String, Long> counts) {
        List<Map<String, Object>> facets = new ArrayList<>();
        if (!enabled || counts == null) {
            return facets;
        }
        try {
            for (Map.Entry<String, Long> entry : counts.entrySet()) {
                Optional<BookCatalog.Book> book = catalog.bookByName(entry.getKey());
                if (book.isEmpty()) {
                    continue;
                }
                Map<String, Object> facet = bookLabel(book.get());
                facet.put("count", entry.getValue());
                facets.add(facet);
            }
        } catch (RuntimeException e) {
            LOGGER.warn("Could not label the book facets: {}", e.getMessage());
            return new ArrayList<>();
        }
        return facets;
    }

    private static Map<String, Object> narratorLabel(String id, Map<String, Object> doc) {
        Map<String, Object> label = new LinkedHashMap<>();
        label.put("id", id);
        label.put("display_ar", doc.get("display_ar"));
        label.put("display_en", doc.get("display_en"));
        label.put("slug", doc.get("slug"));
        return Honorifics.dressed(label);
    }

    private static Map<String, Object> bookLabel(BookCatalog.Book book) {
        Map<String, Object> label = new LinkedHashMap<>();
        label.put("slug", book.slug());
        label.put("name", book.name());
        label.put("nameAr", book.nameAr());
        return label;
    }

    private static String text(Object value) {
        if (value == null) {
            return null;
        }
        String s = String.valueOf(value).trim();
        return s.isEmpty() ? null : s;
    }
}
