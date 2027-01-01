package com.rewayaat.service;

import org.junit.jupiter.api.Test;

import java.util.Arrays;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** What counts as near to a quotation. */
class ClosestWordingTest {

    private static ClosestWording.Alignment align(String phrase, String text) {
        List<String> words = List.of(phrase.split(" "));
        double[] weights = new double[words.size()];
        Arrays.fill(weights, 1);
        return ClosestWording.align(words, weights, List.of(text.split(" ")));
    }

    @Test
    void aWordLeftOutOrPutInCostsLittle() {
        assertEquals(1, align("ا ب ج د", "س ا ب ج د ص").score(), 1e-9);
        assertEquals(0.75, align("ا ب ج د", "ا ب د").score(), 1e-9);
        assertTrue(align("ا ب ج د", "ا ب س ج د").score() > 0.95);
        assertEquals(List.of(1, 2, 4), align("ا ب ج", "س ا ب س ج").matched());
    }

    /** The same words in another order, or scattered over a page, are not the same wording. */
    @Test
    void wordsHaveToComeInOrderAndTogether() {
        assertTrue(align("ا ب ج د", "د ج ب ا").score() < ClosestWording.ENOUGH);
        assertTrue(align("ا ب ج د", "ا" + " س".repeat(30) + " ب" + " س".repeat(30) + " ج د").score()
                < ClosestWording.ENOUGH);
    }

    @Test
    void formsOfAWordAreAlikeAndOtherWordsAreNot() {
        assertEquals(0.95, ClosestWording.alike("حسن", "الحسن"));
        assertEquals(0.95, ClosestWording.alike("الرضا", "بالرضا"));
        assertEquals(0.7, ClosestWording.alike("قلع", "قلعت"));
        assertEquals(0.7, ClosestWording.alike("يجمع", "يجتمع"));
        assertEquals(0, ClosestWording.alike("علم", "عمل"));
        assertEquals(0, ClosestWording.alike("من", "عن"));
    }

    @Test
    void onlyASearchThatIsOneArabicQuotationIsLookedInto() {
        assertEquals(List.of("قلع", "باب", "خيبر"), ClosestWording.wordsOfQuotation(" \"قَلَعَ بابَ خيبر\" "));
        assertEquals(List.of("قال", "النبي", "انا"),
                ClosestWording.wordsOfQuotation("\"قال النبي (صلى الله عليه وآله) و أنا\""));
        for (String other : new String[]{null, "", "قلع باب خيبر", "\"fear of God\"", "\"قلع باب\" خيبر",
                "\"قلع باب\" \"خيبر\"", "-\"قلع باب خيبر\""}) {
            assertEquals(List.of(), ClosestWording.wordsOfQuotation(other));
        }
    }
}
