package com.rewayaat.controllers;

import com.rewayaat.service.PageLocale;
import org.junit.jupiter.api.Test;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;

/** Men who share a name are told apart in the title, in the page's own language. */
class NarratorTitleNoteTest {

    private static final Map<String, Object> NOTED = Map.of(
            "title_note_en", "listed among the companions of al-Hadi", "title_note_ar", "من أصحاب الهادي");

    @Test
    void theNoteOfThePagesLanguageFollowsTheName() {
        assertEquals("Muhammad ibn Yahya (listed among the companions of al-Hadi)",
                NarratorPageController.titleName(PageLocale.ENGLISH, "Muhammad ibn Yahya", NOTED));
        assertEquals("محمد بن يحيى (من أصحاب الهادي)",
                NarratorPageController.titleName(PageLocale.ARABIC, "محمد بن يحيى", NOTED));
    }

    @Test
    void withoutANoteInThatLanguageTheNameStandsAlone() {
        assertEquals("Qays", NarratorPageController.titleName(PageLocale.ENGLISH, "Qays", Map.of()));
        assertEquals("قيس", NarratorPageController.titleName(PageLocale.ARABIC, "قيس",
                Map.of("title_note_en", "al-Kufi")));
    }
}
