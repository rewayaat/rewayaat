package com.rewayaat.controllers;

import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * The narrators a chapter page lets a reader filter by (issue #170) are read from a
 * narration's {@code chain_links}, the field the search page's narrator filter counts, so
 * the two agree. Imams ({@code i…}), unresolved spans and repeats are left out.
 */
class ChapterFilterNarratorIdsTest {

    @Test
    void narratorsAreTheLinkedMenOnceEachWithoutTheImams() {
        Object links = List.of(
                Map.of("p", "n000339", "s", 0, "e", 5),
                Map.of("p", "i006", "s", 6, "e", 9),
                Map.of("s", 10, "e", 12),
                Map.of("p", "n000024", "s", 13, "e", 20),
                Map.of("p", "n000339", "s", 21, "e", 25),
                Map.of("p", "N000001x", "s", 26, "e", 30));
        assertEquals(List.of("n000339", "n000024"), BookPageController.narratorIdsIn(links));
    }

    @Test
    void noChainNoNarrators() {
        assertEquals(List.of(), BookPageController.narratorIdsIn(null));
        assertEquals(List.of(), BookPageController.narratorIdsIn("not a list"));
    }
}
