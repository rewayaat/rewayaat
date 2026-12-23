package com.rewayaat.core;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class KulayniGroupsTest {

    private static final String KAFI = "Al-Kāfi";
    private static final String GROUP = "عِدَّةٌ مِنْ أَصْحَابِنَا";

    private static Map<String, Object> step(String words, String person, String kind, String text) {
        return Map.of("t", words, "p", person, "k", kind, "s", text.indexOf(words));
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> group(String text, String book, int at, String prefix, Map<String, Object>... steps) {
        return (Map<String, Object>) ((List<?>) KulayniGroups.name(List.of(steps), book, text, prefix)).get(at);
    }

    @Test
    @SuppressWarnings("unchecked")
    void theManAfterTheGroupSaysWhoTheyAre() {
        String text = "1- " + GROUP + " عَنْ سَهْلِ بْنِ زِيَادٍ";
        Map<String, Object> group = group(text, KAFI, 0, "/ar", step(GROUP, "", "collective", text),
                step("سَهْلِ بْنِ زِيَادٍ", "n000515", "name", text));
        List<Map<String, String>> men = (List<Map<String, String>>) group.get(KulayniGroups.MEMBERS);
        assertEquals(4, men.size());
        assertEquals("/ar/narrator/n000708/ali-ibn-muhammad-ibn-ibrahim", men.get(0).get("href"));
        assertEquals("علي بن محمد بن علان", men.get(0).get("name"));
        assertTrue(men.get(2).get("href").isEmpty(), "scholars differ on this Muḥammad b. al-Ḥasan");
    }

    @Test
    void anUndecidedAhmadLeavesTheListOpen() {
        String text = GROUP + " عن أحمد بن محمد عن فلان";
        Map<String, Object> group = group(text, KAFI, 0, "", step(GROUP, "", "collective", text),
                step("أحمد بن محمد", "", "name", text));
        assertEquals(true, group.get(KulayniGroups.EITHER));
        assertNull(group.get(KulayniGroups.MEMBERS));
    }

    @Test
    void anotherMansGroupIsNotHis() {
        String text = "علي عن " + GROUP + " عن سهل بن زياد";
        assertNull(group(text, KAFI, 1, "", step("علي", "n1", "name", text), step(GROUP, "", "collective", text),
                step("سهل بن زياد", "n000515", "name", text)).get(KulayniGroups.MEMBERS));
        String other = GROUP + " عن سهل بن زياد";
        assertNull(group(other, "Al-Khiṣāl", 0, "", step(GROUP, "", "collective", other),
                step("سهل بن زياد", "n000515", "name", other)).get(KulayniGroups.MEMBERS));
    }

    @Test
    void tusisAndFromHimIsAlKulayni() {
        String text = "و عنه عن " + GROUP + " عن سهل بن زياد";
        assertTrue(group(text, "Tahdhīb al-Aḥkām", 0, "", step(GROUP, "", "collective", text),
                step("سهل بن زياد", "n000515", "name", text)).containsKey(KulayniGroups.MEMBERS));
    }

    @Test
    void aSecondSourceJoinedToHisChainIsHis() {
        String text = "محمد بن يعقوب عن الحسين و " + GROUP + " عن سهل بن زياد";
        assertTrue(group(text, "Tahdhīb al-Aḥkām", 2, "", step("محمد بن يعقوب", "n001052", "name", text),
                step("الحسين", "", "name", text), step(GROUP, "", "collective", text),
                step("سهل بن زياد", "n000515", "name", text)).containsKey(KulayniGroups.MEMBERS));
    }

    @Test
    void aBookQuotingHimKeepsHisList() {
        String text = "محمد بن يعقوب عن " + GROUP + " عن سهل بن زياد";
        assertTrue(group(text, "Tahdhīb al-Aḥkām", 1, "", step("محمد بن يعقوب", "n001052", "name", text),
                step(GROUP, "", "collective", text), step("سهل بن زياد", "n000515", "name", text))
                .containsKey(KulayniGroups.MEMBERS));
    }
}
