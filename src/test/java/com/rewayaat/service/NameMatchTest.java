package com.rewayaat.service;

import org.junit.jupiter.api.Test;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** A result says which of the man's names the reader's words were. */
class NameMatchTest {

    private static Map<String, Object> name(String en, String ar) {
        Map<String, Object> name = new HashMap<>();
        name.put("en", en);
        name.put("ar", ar);
        return name;
    }

    private static Map<String, Object> bazanti() {
        Map<String, Object> man = new HashMap<>();
        man.put("display_en", "Ahmad ibn Muhammad ibn Abi Nasr Zayd");
        man.put("display_ar", "أحمد بن محمد بن أبي نصر زيد");
        man.put("also_named", Map.of(
                "names", List.of(name("Ibn Abi Nasr", "ابن أبي نصر"), name("al-Bazanti", "البزنطي"),
                        name("Ahmad ibn Muhammad al-Bazanti", "أحمد بن محمد البزنطي")),
                "variant", List.of(),
                "conjecture", List.of(name("Ibn Zayd al-Kufi", "ابن زيد الكوفي"))));
        man.put("titles", List.of("Sahib al-Anzal", "صاحب الأنزال", "al-Barqi"));
        man.put("names_ar", List.of("رجل آخر"));
        return man;
    }

    private static Object by(String query) {
        Map<String, Object> why = NameMatch.why(bazanti(), query);
        return why == null ? null : why.get("en");
    }

    @Test
    void theShortestNameThatHoldsTheWordsIsTheOneSaid() {
        for (String query : List.of("Bazanti", "al-Bazanti", "al-Bazantī", "Bazan", "bizanti", "البزنطي", "بزنطي")) {
            assertEquals("al-Bazanti", by(query), query);
        }
    }

    @Test
    void theNameHeIsHeadedByNeedsNoExplaining() {
        assertNull(by("Ahmad b. Muhammad"));
        assertNull(by("Ahmad bin Muhammad bin Abi Nasr"));
        assertNull(by("احمد بن محمد"));
    }

    @Test
    void aTitleOutsideTheListStillExplains() {
        assertEquals("Sahib al-Anzal", by("Sahib al-Anzal"));
    }

    @Test
    void aLatinTitleNoArabicNameBearsOutIsNotHis() {
        assertEquals(NameMatch.NONE, NameMatch.nearest(bazanti(), "Barqi"));
    }

    @Test
    void aConjectureIsSaidToBeOne() {
        assertEquals("conjecture", NameMatch.why(bazanti(), "Ibn Zayd al-Kufi").get("kind"));
    }

    @Test
    void aNameTheReviewTookOutIsNeverGivenAsHis() {
        assertNull(NameMatch.why(bazanti(), "رجل آخر"));
        assertEquals(NameMatch.NONE, NameMatch.nearest(bazanti(), "رجل آخر"));
    }

    @Test
    void hasanIsNotHusayn() {
        assertFalse(NameMatch.holds("al-Husayn ibn Ali", "Hasan"));
        assertTrue(NameMatch.holds("al-Husayn ibn Ali", "Hussain"));
        assertFalse(NameMatch.holds("الحسين بن علي", "الحسن بن علي"));
    }

    @Test
    void spellingsOfOneNameAreOne() {
        assertTrue(NameMatch.holds("Zurarah ibn A'yan", "Zorara"));
        assertTrue(NameMatch.holds("Ibn Abi 'Umayr", "ibn abu umair"));
        assertTrue(NameMatch.holds("عبد الله بن مسكان", "عبدالله"));
        assertTrue(NameMatch.holds("Abd Allah ibn Muskan", "Abdullah b. Muskan"));
        assertTrue(NameMatch.same("أبا بصير", "ابو بصير"));
    }

    @Test
    void aRespellingAnswersOnlyWhereNobodyHoldsTheWordsAsTyped() {
        Map<String, Object> saduq = Map.of("display_en", "Ibn Babawayh al-Saduq");
        Map<String, Object> sadiq = Map.of("display_en", "Ja'far al-Sadiq");
        assertEquals(List.of(saduq), NameMatch.plainly(List.of(sadiq, saduq), "Saduq"));
        assertEquals(List.of(sadiq), NameMatch.plainly(List.of(sadiq), "Saduq"));
    }

    @Test
    void khulaniIsNotKulayni() {
        assertFalse(NameMatch.holds("Yazid al-Khulani", "Kulayni"));
    }
}
