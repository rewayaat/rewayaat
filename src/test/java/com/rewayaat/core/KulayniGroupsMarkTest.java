package com.rewayaat.core;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class KulayniGroupsMarkTest {

    private static final List<?> NAMED = List.of(Map.of("t", "عدة من أصحابنا", KulayniGroups.MEMBERS, List.of()));

    @Test
    void theWordsOfANamedGroupAreMarkedInBothLanguages() {
        assertEquals("4. <span class=\"chain-group\">عدة من أصحابنا</span> عن", KulayniGroups.mark("4. عدة من أصحابنا عن", NAMED));
        assertEquals("4. <span class=\"chain-group\">A number of our people</span> has narrated",
                KulayniGroups.mark("4. A number of our people has narrated", NAMED));
    }

    @Test
    void aGroupNobodyNamedIsLeftAlone() {
        assertEquals("عدة من أصحابنا عن", KulayniGroups.mark("عدة من أصحابنا عن", List.of(Map.of("t", "عدة من أصحابنا"))));
    }
}
