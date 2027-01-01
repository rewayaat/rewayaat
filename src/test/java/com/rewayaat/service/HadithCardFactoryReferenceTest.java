package com.rewayaat.service;

import org.junit.jupiter.api.Test;
import org.springframework.context.support.ResourceBundleMessageSource;

import java.util.LinkedHashMap;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;

/** The line a card is headed by on a phone, in each language's own way of writing it. */
class HadithCardFactoryReferenceTest {

    private static Object reference(String volume, PageLocale locale) {
        ResourceBundleMessageSource messages = new ResourceBundleMessageSource();
        messages.setBasename("messages");
        messages.setDefaultEncoding("UTF-8");
        Map<String, Object> source = new LinkedHashMap<>();
        source.put("book", "Al-Kāfi");
        source.put("book_ar", "الكافي");
        source.put("volume", volume);
        source.put("number", "829");
        return new HadithCardFactory(mock(BookCatalog.class), mock(TopicLabelSource.class), messages)
                .build("id1", source, "/book/x", "https://example.test", locale).get("reference");
    }

    @Test
    void namesTheBookTheVolumeAndTheNumber() {
        assertEquals("Al-Kāfi · Vol. 2 · #829", reference("2", PageLocale.ENGLISH));
    }

    @Test
    void writesItsNumbersInArabicWithoutAHash() {
        assertEquals("الكافي · ج ٢ · ٨٢٩", reference("2", PageLocale.ARABIC));
    }

    @Test
    void leavesOutAVolumeABookHasNot() {
        assertEquals("Al-Kāfi · #829", reference(null, PageLocale.ENGLISH));
    }
}
