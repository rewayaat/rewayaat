package com.rewayaat.service;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.anyCollection;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

/** Pin validation and labels: issue #170, sections 3.1, 4.2 and 10.2. */
class SearchFacetsTest {

    private NarratorService narrators;
    private BookCatalog catalog;
    private SearchFacets facets;

    private final Map<String, Map<String, Object>> docs = new LinkedHashMap<>();

    @BeforeEach
    void setUp() {
        narrators = mock(NarratorService.class);
        catalog = mock(BookCatalog.class);
        docs.clear();
        // The real service leaves an unknown id out of its answer.
        when(narrators.names(anyCollection())).thenAnswer(inv -> {
            Map<String, Map<String, Object>> found = new LinkedHashMap<>();
            for (Object id : (Collection<?>) inv.getArgument(0)) {
                if (docs.containsKey(id)) {
                    found.put((String) id, docs.get(id));
                }
            }
            return found;
        });
        doc("n000394", "حماد بن عيسى", "Hammad ibn Isa", "hammad-ibn-isa", null);
        doc("n000012", "زرارة بن أعين", "Zurara ibn A'yan", "zurara", null);
        doc("n000123", "محمد بن يحيى", "Muhammad ibn Yahya", "m-y", null);
        doc("n000500", "اسم", "Name", "name", null);
        doc("n000777", "قديم", "Old", "old", "n000394"); // merged into Hammad
        doc("n000778", "ضائع", "Lost", "lost", "n999998"); // moved to nobody
        book("al-kafi", "Al-Kāfi");
        book("al-amali", "Al-Amālī");
        book("al-khisal", "Al-Khiṣāl");
        book("nahj-al-balagha", "Nahj al-Balāgha");
        book("al-tawhid", "Al-Tawḥīd");
        book("al-ghayba", "Kitāb al-Ghayba");
        facets = new SearchFacets(narrators, catalog, true);
    }

    @Test
    void anIdIsTrimmedLowercasedAndKept() {
        var r = facets.resolveNarrators(List.of("  N000394 "));
        assertEquals(List.of("n000394"), r.ids());
        assertEquals("hammad-ibn-isa", r.labels().get(0).get("slug"));
        assertTrue(r.dropped().isEmpty());
    }

    @Test
    void duplicatesAreDroppedAndOrderIsKept() {
        var r = facets.resolveNarrators(List.of("n000012", "n000394", "N000012", "n000012"));
        assertEquals(List.of("n000012", "n000394"), r.ids());
    }

    @Test
    void onlyThreeNarratorsAreKept() {
        var r = facets.resolveNarrators(List.of("n000012", "n000394", "n000123", "n000500"));
        assertEquals(List.of("n000012", "n000394", "n000123"), r.ids());
    }

    @Test
    void aBadIdIsDroppedAndReported() {
        var r = facets.resolveNarrators(List.of("abc", "n12", "n000394", "n000394,n000012"));
        assertEquals(List.of("n000394"), r.ids());
        assertEquals(List.of("abc", "n12", "n000394,n000012"), r.dropped());
    }

    @Test
    void anImamIdIsNotAPin() {
        var r = facets.resolveNarrators(List.of("i000001"));
        assertTrue(r.ids().isEmpty());
        assertEquals(List.of("i000001"), r.dropped());
    }

    @Test
    void anIdWithNoDocumentIsDropped() {
        var r = facets.resolveNarrators(List.of("n999999", "n000012"));
        assertEquals(List.of("n000012"), r.ids());
        assertEquals(List.of("n999999"), r.dropped());
    }

    @Test
    void aMergedNarratorIsReplacedByTheOneHeMovedToAndNotReported() {
        var r = facets.resolveNarrators(List.of("n000777"));
        assertEquals(List.of("n000394"), r.ids());
        assertEquals("Hammad ibn Isa", r.labels().get(0).get("display_en"));
        assertTrue(r.dropped().isEmpty());
    }

    @Test
    void aMergedNarratorAndHisTargetPinOnce() {
        var r = facets.resolveNarrators(List.of("n000777", "n000394"));
        assertEquals(List.of("n000394"), r.ids());
    }

    @Test
    void aMoveToNobodyIsDropped() {
        var r = facets.resolveNarrators(List.of("n000778"));
        assertTrue(r.ids().isEmpty());
        assertEquals(List.of("n000778"), r.dropped());
    }

    @Test
    void blankValuesAreIgnoredNotReported() {
        var r = facets.resolveNarrators(Arrays.asList("", "  ", null));
        assertTrue(r.ids().isEmpty());
        assertTrue(r.dropped().isEmpty());
    }

    @Test
    void aHostileUrlIsBoundedBeforeAnyLookup() {
        List<String> many = new ArrayList<>();
        for (int i = 0; i < 50; i++) {
            many.add(String.format("n%06d", 900000 + i));
        }
        var r = facets.resolveNarrators(many);
        assertTrue(r.ids().isEmpty());
        assertTrue(r.dropped().size() <= 10, "looked at " + r.dropped().size());
    }

    @Test
    void booksAreNormalisedCappedAndDeduped() {
        var r = facets.resolveBooks(List.of("AL-KAFI", "al-kafi", " al-amali", "unknown", "al-khisal",
                "nahj-al-balagha", "al-tawhid", "al-ghayba"));
        assertEquals(List.of("Al-Kāfi", "Al-Amālī", "Al-Khiṣāl", "Nahj al-Balāgha", "Al-Tawḥīd"), r.names());
        assertEquals("al-kafi", r.labels().get(0).get("slug"));
        assertEquals(5, r.labels().size());
    }

    @Test
    void anUnknownSlugIsDroppedWithoutComment() {
        var r = facets.resolveBooks(List.of("nope", "", "al-kafi"));
        assertEquals(List.of("Al-Kāfi"), r.names());
    }

    @Test
    void narratorFacetsKeepCountOrderAndLeaveOutMissingAndMerged() {
        Map<String, Long> counts = new LinkedHashMap<>();
        counts.put("n000012", 90L);
        counts.put("n999999", 80L);
        counts.put("n000777", 70L);
        counts.put("n000394", 60L);
        var out = facets.narratorFacets(counts);
        assertEquals(2, out.size());
        assertEquals("n000012", out.get(0).get("id"));
        assertEquals(90L, out.get(0).get("count"));
        assertEquals("n000394", out.get(1).get("id"));
    }

    @Test
    void aFailedLabelLookupGivesNoFacetsNotAnError() {
        when(narrators.names(anyCollection())).thenThrow(new RuntimeException("es down"));
        Map<String, Long> counts = new LinkedHashMap<>();
        counts.put("n000012", 90L);
        assertTrue(facets.narratorFacets(counts).isEmpty());
    }

    @Test
    void bookFacetsMapNamesToSlugsAndLeaveOutUnknownBooks() {
        when(catalog.bookByName("Al-Kāfi")).thenReturn(Optional.of(new BookCatalog.Book("Al-Kāfi", "al-kafi", 1, List.of())));
        when(catalog.bookByName("Ghost")).thenReturn(Optional.empty());
        Map<String, Long> counts = new LinkedHashMap<>();
        counts.put("Ghost", 5L);
        counts.put("Al-Kāfi", 4L);
        var out = facets.bookFacets(counts);
        assertEquals(1, out.size());
        assertEquals("al-kafi", out.get(0).get("slug"));
        assertEquals("Al-Kāfi", out.get(0).get("name"));
        assertEquals("الكافي", out.get(0).get("nameAr"));
        assertEquals(4L, out.get(0).get("count"));
    }

    @Test
    void theKillSwitchIgnoresEveryPin() {
        SearchFacets off = new SearchFacets(narrators, catalog, false);
        assertTrue(off.resolveNarrators(List.of("n000394")).ids().isEmpty());
        assertTrue(off.resolveNarrators(List.of("n000394")).dropped().isEmpty());
        assertTrue(off.resolveBooks(List.of("al-kafi")).names().isEmpty());
        assertTrue(off.narratorFacets(Map.of("n000394", 1L)).isEmpty());
    }

    /** The real catalog's rules over a short Qur'an: al-Fatiha (7), al-Baqara (286), Ali Imran (200). */
    private SearchFacets withQuran() {
        QuranCatalog quran = spy(new QuranCatalog());
        List<QuranCatalog.Surah> surahs = new ArrayList<>(List.of(
                new QuranCatalog.Surah(1, "Al-Fatiha", "الفاتحة", "The Opening", 7, "Meccan"),
                new QuranCatalog.Surah(2, "Al-Baqara", "البقرة", "The Cow", 286, "Medinan"),
                new QuranCatalog.Surah(3, "Ali 'Imran", "آل عمران", "Family of Imran", 200, "Medinan")));
        doReturn(surahs).when(quran).surahs();
        return new SearchFacets(narrators, catalog, quran, true);
    }

    @Test
    void aVersePinMustNameAVerseThatExists() {
        var r = withQuran().resolveVerses(List.of(" 2:255 ", "2:287", "4:1", "02:007", "2:0", "255", "a:b"));
        assertEquals(List.of("2:255", "2:7"), r.keys());
        assertEquals("Al-Baqara", r.labels().get(0).get("surahEn"));
        assertEquals("البقرة", r.labels().get(0).get("surahAr"));
        assertEquals(255, r.labels().get(0).get("ayah"));
    }

    @Test
    void versePinsAreDeduplicatedAndCappedAtThree() {
        var r = withQuran().resolveVerses(List.of("1:1", "1:1", "1:2", "1:3", "1:4"));
        assertEquals(List.of("1:1", "1:2", "1:3"), r.keys());
    }

    @Test
    void verseCountsAreLabelledAndAStrayKeyIsLeftOut() {
        Map<String, Long> counts = new LinkedHashMap<>();
        counts.put("2:255", 121L);
        counts.put("9:999", 3L);
        var out = withQuran().verseFacets(counts);
        assertEquals(1, out.size());
        assertEquals("2:255", out.get(0).get("key"));
        assertEquals(121L, out.get(0).get("count"));
    }

    @Test
    void withoutTheQuranCatalogThereAreNoVersePins() {
        assertTrue(facets.resolveVerses(List.of("2:255")).keys().isEmpty());
        assertTrue(facets.verseFacets(Map.of("2:255", 1L)).isEmpty());
    }

    private void doc(String id, String ar, String en, String slug, String movedTo) {
        Map<String, Object> d = new LinkedHashMap<>();
        d.put("person_id", id);
        d.put("display_ar", ar);
        d.put("display_en", en);
        d.put("slug", slug);
        if (movedTo != null) {
            d.put("moved_to", movedTo);
        }
        docs.put(id, d);
    }

    private void book(String slug, String name) {
        when(catalog.book(slug)).thenReturn(Optional.of(new BookCatalog.Book(name, slug, 1, List.of())));
    }
}
