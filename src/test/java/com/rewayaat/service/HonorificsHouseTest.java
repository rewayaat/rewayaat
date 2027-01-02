package com.rewayaat.service;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

/**
 * Which of the Fourteen an id names.
 *
 * <p>The index files all fourteen under {@code kind: "imam"}, and every page that read that
 * one field printed «Imam The Prophet Muḥammad (a.s.)». Twelve of them are Imams; the
 * Prophet and Fāṭima are not, and the ids are the only place the three are distinguishable.
 */
class HonorificsHouseTest {

    private final Honorifics honorifics = new Honorifics();

    @Test
    @DisplayName("The Prophet is not an Imam")
    void prophetIsNotAnImam() {
        assertEquals("prophet", honorifics.houseOf("i00"));
    }

    @Test
    @DisplayName("Fāṭima is not an Imam")
    void ladyIsNotAnImam() {
        assertEquals("lady", honorifics.houseOf("i13"));
    }

    @Test
    @DisplayName("The twelve are")
    void theTwelveAre() {
        for (int ordinal = 1; ordinal <= 12; ordinal++) {
            String id = String.format("i%02d", ordinal);
            assertEquals("imam", honorifics.houseOf(id), id + " should be an Imam");
        }
    }

    @Test
    @DisplayName("A narrator belongs to none of the three, however his id is shaped")
    void narratorsAreNotOfTheHouse() {
        assertNull(honorifics.houseOf("n000515"));
        assertNull(honorifics.houseOf("n014921"));
        assertNull(honorifics.houseOf(null));
        assertNull(honorifics.houseOf(""));
        // Ids past the roster are nobody, rather than quietly reading as an Imam.
        assertNull(honorifics.houseOf("i14"));
        assertNull(honorifics.houseOf("i99"));
        assertNull(honorifics.houseOf("i0"));
        assertNull(honorifics.houseOf("iXY"));
    }

    @Test
    @DisplayName("The Prophet's salutation is not the Imams'")
    void salutationsAreUnchanged() {
        assertEquals("the Prophet (s.a.w.)", honorifics.of("the Prophet", false));
        assertEquals("Imam al-Ṣādiq (a.s.)", honorifics.of("al-Ṣādiq", false));
        assertEquals("السيدة فاطمة عليها السلام", honorifics.of("فاطمة", true));
    }

    @Test
    @DisplayName("The Prophet's own heading takes his salutation; nobody else's does")
    void theProphetsHeadingIsSaluted() {
        assertEquals("The Prophet Muḥammad (s.a.w.)", honorifics.titled("The Prophet Muḥammad", "i00", false));
        assertEquals("The Prophet Muḥammad (s.a.w.)", honorifics.titled("The Prophet Muḥammad (s.a.w.)", "i00", false));
        assertEquals("Zurarah ibn A'yan", honorifics.titled("Zurarah ibn A'yan", "n000001", false));
        assertEquals("", honorifics.titled(null, "i00", false));
        assertEquals("Imam ʿAlī ibn Abī Ṭālib (a.s.)", honorifics.titled("ʿAlī ibn Abī Ṭālib", "i01", false));
        assertEquals("السيدة فاطمة الزهراء عليها السلام", honorifics.titled("فاطمة الزهراء", "i13", true));
        assertEquals("محمد بن عبد الله صلى الله عليه وآله",
                honorifics.titled("محمد بن عبد الله صلى الله عليه وآله", "i00", true));
    }

    @Test
    @DisplayName("A record given to the browser carries the title and the salutation, once")
    void aRecordIsDressedOnce() {
        Map<String, Object> man = Map.of("person_id", "i08", "display_en", "ʿAlī al-Riḍā",
                "display_ar", "علي بن موسى الرضا", "life", Map.of("imams", List.of("al-Ṣādiq", "the Mahdī")));
        Map<String, Object> dressed = Honorifics.dressed(Honorifics.dressed(man));
        assertEquals("Imam ʿAlī al-Riḍā (a.s.)", dressed.get("display_en"));
        assertEquals("الإمام علي بن موسى الرضا عليه السلام", dressed.get("display_ar"));
        assertEquals(Map.of("imams", List.of("Imam al-Ṣādiq (a.s.)", "Imam al-Mahdī (a.s.)")), dressed.get("life"));
    }

    @Test
    @DisplayName("In a sentence the title goes before the Imam and never into the middle of his name")
    void aSentenceIsSaluted() {
        assertEquals("a companion of Imam al-Ṣādiq (a.s.)", Honorifics.salute("a companion of al-Ṣādiq", false));
        assertEquals("heard Jaʿfar al-Ṣādiq (a.s.)", Honorifics.salute("heard Jaʿfar al-Ṣādiq", false));
        assertEquals("من أصحاب الإمام الباقر عليه السلام والإمام الصادق عليه السلام",
                Honorifics.salute("من أصحاب الباقر والصادق", true));
    }
}
