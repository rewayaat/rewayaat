package com.rewayaat.core;

import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DatabaseTopTermsTest {

    private static final List<String> TEXTS = List.of(
            "قَالَ: الصَّلَاةُ عَمُودُ الدِّينِ، وَالصَّلَاةُ قُرْبَانُ كُلِّ تَقِيٍّ",
            "مَنْ تَرَكَ الصَّلَاةَ مُتَعَمِّدًا، الصلاة في وقتها",
            "صَلَاتُكَ ثُمَّ صَلَاتُهُ");

    @Test
    @DisplayName("a vowelled, an unvowelled and a hamza-less prefix find the same word")
    void marksAreIgnored() {
        assertEquals(List.of("الصلاة"), DatabaseTopTerms.suggestions(TEXTS, "الصلاة", 5));
        assertEquals(List.of("الصلاة"), DatabaseTopTerms.suggestions(TEXTS, "الصَّلَاة", 5));
        assertEquals(List.of("الصلاة"), DatabaseTopTerms.suggestions(TEXTS, "الصلاه", 5));
    }

    @Test
    @DisplayName("a word is offered whole, not cut at its harakat")
    void wordsAreWhole() {
        List<String> got = DatabaseTopTerms.suggestions(TEXTS, "صل", 5);
        assertTrue(got.contains("صلاتك") && got.contains("صلاته"), got.toString());
        assertTrue(got.stream().noneMatch(w -> w.length() < 3), got.toString());
    }

    @Test
    @DisplayName("two words the text runs together are not offered as one")
    void gluedWordsAreDropped() {
        List<String> texts = List.of("الصلاة الصلاة الصلاةالمفروضة");
        assertEquals(List.of("الصلاة"), DatabaseTopTerms.suggestions(texts, "الصل", 5));
    }

    @Test
    @DisplayName("a word joined to the next by «و» is not offered, nor one carrying an invisible mark")
    void joinedAndMarkedWords() {
        List<String> texts = List.of("القراءة القراءة القراءةوالصلاة الجنة الجنةومن القرآن\u200c﴾ القرآن",
                "the Prophet’s word, the Prophet");
        assertEquals(List.of("القراءة"), DatabaseTopTerms.suggestions(texts, "القراء", 5));
        assertEquals(List.of("الجنة"), DatabaseTopTerms.suggestions(texts, "الجن", 5));
        List<String> quran = DatabaseTopTerms.suggestions(texts, "القرآ", 5);
        assertTrue(quran.contains("القرآن") && quran.stream().noneMatch(w -> w.contains("\u200c")), quran.toString());
        assertEquals(List.of("Prophet"), DatabaseTopTerms.suggestions(texts, "proph", 5));
    }

    @Test
    @DisplayName("the commoner word comes first")
    void frequencyOrders() {
        assertEquals("الصلاة", DatabaseTopTerms.suggestions(TEXTS, "ال", 5).get(0));
    }
}
