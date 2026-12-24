package com.rewayaat.controllers.rest;

import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The narrations two men share, as the Teachers &amp; students tab opens them. */
class NarratorPairExcerptTest {

    private static Map<String, Object> span(String person, int start, int end) {
        return Map.of("p", person, "s", start, "e", end);
    }

    @Test
    void onlyTheTwoMenOfTheRowAreMarked() {
        String english = "Ali from his father from Zurara that he said";
        var excerpt = NarratorController.excerpt(english,
                List.of(span("n1", 0, 3), span("n2", 9, 19), span("n3", 25, 31)), "n3", "n1");

        assertEquals(english, excerpt.text());
        assertEquals(List.of(List.of(0, 3), List.of(25, 31)), excerpt.marks());
    }

    @Test
    void aLongChainIsCutPastTheLaterMan() {
        String chain = "from someone ".repeat(30);
        var excerpt = NarratorController.excerpt(chain + "Zurara who said " + "word ".repeat(100),
                List.of(span("n3", chain.length(), chain.length() + 6)), "n3", "n1");

        assertTrue(excerpt.text().endsWith(" …"));
        assertEquals("Zurara", excerpt.text().substring(excerpt.marks().get(0).get(0), excerpt.marks().get(0).get(1)));
    }

    @Test
    void offsetsThatCountFromTheTrimmedTextStillLandOnTheName() {
        var excerpt = NarratorController.excerpt(" 2. Ali from Zurara",
                List.of(Map.of("p", "n3", "s", 12, "e", 18, "t", "Zurara"),
                        Map.of("p", "n1", "s", 0, "e", 3, "t", "Umar")), "n3", "n1");

        assertEquals(List.of(List.of(13, 19)), excerpt.marks());
    }

    @Test
    void aTextWithNoPlacedNamesIsStillShown() {
        var excerpt = NarratorController.excerpt("He said", null, "n1", "n2");

        assertEquals("He said", excerpt.text());
        assertTrue(excerpt.marks().isEmpty());
    }
}
