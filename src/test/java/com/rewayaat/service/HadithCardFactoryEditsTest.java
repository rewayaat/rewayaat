package com.rewayaat.service;

import org.junit.jupiter.api.Test;
import org.springframework.context.support.StaticMessageSource;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;

/** When a card is labelled «Edited»: only where we changed a publisher's words. */
class HadithCardFactoryEditsTest {

    private final HadithCardFactory factory = new HadithCardFactory(
            mock(BookCatalog.class), mock(TopicLabelSource.class), new StaticMessageSource());

    private static Map<String, Object> narration(Object edits) {
        Map<String, Object> source = new LinkedHashMap<>();
        source.put("book", "Man Lā Yaḥḍuruh al-Faqīh");
        source.put("number", "1");
        source.put("english", "He was asked. He said: Our words.");
        source.put("arabic", "سئل فقال");
        source.put("publisher", "A Publisher");
        if (edits != null) {
            source.put("publisher_edits", edits);
        }
        return source;
    }

    private static List<Map<String, String>> edits() {
        return List.of(Map.of("field", "english", "before", "He said:", "removed", "", "added", "Our words.", "after", ""));
    }

    private Map<String, Object> card(Map<String, Object> source) {
        return factory.build("id1", source, "/book/x", "https://example.test");
    }

    @Test
    void anEditedHadithCarriesItsChanges() {
        assertTrue(String.valueOf(card(narration(edits())).get("edits")).contains("Our words."));
    }

    @Test
    void anUntouchedHadithIsNotLabelled() {
        assertNull(card(narration(null)).get("edits"));
        assertNull(card(narration(List.of())).get("edits"));
    }

    @Test
    void theAiTranslationLabelStandsAlone() {
        Map<String, Object> source = narration(edits());
        source.put("ai_generated", true);
        assertNull(card(source).get("edits"));
    }
}
