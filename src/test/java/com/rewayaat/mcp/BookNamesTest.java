package com.rewayaat.mcp;

import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class BookNamesTest {

    private static final Set<String> BOOKS = new LinkedHashSet<>(List.of("Al-Kāfi", "Tahdhīb al-Aḥkām",
            "Man Lā Yaḥḍuruh al-Faqīh", "Kitāb al-Ghayba", "Kitāb al-Zuhd", "Faḍaʾil al-Shīʿa", "Ṣifāt al-Shīʿa"));

    @Test
    void aNameThatCanOnlyMeanOneBookIsThatBook() {
        for (String said : List.of("Al-Kāfi", "Kafi", "al-Kafi", "AL KAFI", "الكافي")) {
            assertEquals("Al-Kāfi", BookNames.match(said, BOOKS), said);
        }
        assertEquals("Tahdhīb al-Aḥkām", BookNames.match("Tahdhib", BOOKS));
        assertEquals("Man Lā Yaḥḍuruh al-Faqīh", BookNames.match("al-Faqih", BOOKS));
        assertEquals("Kitāb al-Ghayba", BookNames.match("Kitab al-Ghayba", BOOKS));
    }

    @Test
    void anUnknownOrSharedNameIsAnErrorAndNotAnEmptyResult() {
        String unknown = assertThrows(IllegalArgumentException.class,
                () -> BookNames.match("Bihar al-Anwar", BOOKS)).getMessage();
        assertTrue(unknown.contains("says nothing about what the corpus holds"));
        assertTrue(unknown.contains("Al-Kāfi"));
        assertTrue(assertThrows(IllegalArgumentException.class,
                () -> BookNames.match("al-Shia", BOOKS)).getMessage().contains("Ṣifāt al-Shīʿa"));
    }
}
