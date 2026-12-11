package com.rewayaat.service;

import org.junit.jupiter.api.Test;

import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** A chain span counts toward a namesake's pointer only when it prints one of his names. */
class NameLinkedToTest {

    private static final Set<String> IBN_ABI_UMAYR = Set.of("محمد بن ابي عمير");

    @Test
    void theNameWithOrWithoutItsHamzaIsHis() {
        assertTrue(NarratorService.namesHim("محمد بن أبي عمير", IBN_ABI_UMAYR));
        assertTrue(NarratorService.namesHim("مُحَمَّدِ بْنِ أَبِي عُمَيْرٍ", IBN_ABI_UMAYR));
    }

    @Test
    void aLeadingWawIsTheChainsNotHis() {
        assertTrue(NarratorService.namesHim("ومحمد بن أبي عمير", IBN_ABI_UMAYR));
    }

    @Test
    void aSpanReachingHimByAnotherNameDoesNotCount() {
        assertFalse(NarratorService.namesHim("ابن أبي عمير", IBN_ABI_UMAYR));
        assertFalse(NarratorService.namesHim("عنه", IBN_ABI_UMAYR));
        assertFalse(NarratorService.namesHim(null, IBN_ABI_UMAYR));
    }
}
