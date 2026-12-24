package com.rewayaat.service;

import com.rewayaat.service.FamilyChains.Step;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;

/** When one of the Fourteen beside another in a chain is narrating from him, and when not. */
class FamilyChainsTest {

    /** The steps of a text, its names given in order as id, name, id, name. */
    private static Set<Step> steps(String text, String... names) {
        List<Map<String, Object>> chain = new ArrayList<>();
        int at = 0;
        for (int i = 0; i < names.length; i += 2) {
            int start = text.indexOf(names[i + 1], at);
            at = start + names[i + 1].length();
            chain.add(Map.of("p", names[i], "s", start, "e", at));
        }
        return FamilyChains.stepsIn(text, chain);
    }

    @Test
    void aSonNarratingFromHisFatherCounts() {
        assertEquals(Set.of(new Step("i06", "i05"), new Step("i05", "i01")),
                steps("عن السكوني عن جعفر (عليه السلام)، عن أبيه عليهما السلام عن أمير المؤمنين قال",
                        "i06", "جعفر", "i05", "أبيه", "i01", "أمير المؤمنين"));
        assertEquals(Set.of(new Step("i08", "i07")),
                steps("عَنِ الرِّضَا عَلَيْهِ السَّلاَمُ قَالَ: حَدَّثَنِي أَبِي مُوسَى بْنُ جَعْفَرٍ",
                        "i08", "الرِّضَا", "i07", "أَبِي مُوسَى بْنُ جَعْفَرٍ"));
    }

    @Test
    void twoHeardTogetherDoNotNarrateFromEachOther() {
        assertEquals(Set.of(), steps("عن زرارة عن أبي جعفر وأبي عبد الله عليهما السلام قالا",
                "i05", "أبي جعفر", "i06", "أبي عبد الله"));
        assertEquals(Set.of(), steps("عن أبي عبد الله وأبي جعفر عليهما السلام قالا",
                "i06", "أبي عبد الله", "i05", "أبي جعفر"));
    }

    @Test
    void wordsReportedCountAndDeedsDoNot() {
        assertEquals(Set.of(new Step("i01", "i00")),
                steps("عن علي عليه السلام أن النبي صلى الله عليه وآله قال: سألت ربي",
                        "i01", "علي", "i00", "النبي"));
        assertEquals(Set.of(), steps("عن أبي عبد الله (عليه السلام) أن أمير المؤمنين (عليه السلام) أتي بعبد",
                "i06", "أبي عبد الله", "i01", "أمير المؤمنين"));
    }

    @Test
    void aQuestionAboutHimIsNotANarrationFromHim() {
        assertEquals(Set.of(), steps("سئل أبو عبد الله عن رسول الله",
                "i06", "أبو عبد الله", "i00", "رسول الله"));
        assertEquals(Set.of(), steps("عن أبي محمد عن أبي عبد الله ( عليه السلام ) قال سألته عن قول",
                "i11", "أبي محمد", "i06", "أبي عبد الله"));
    }

    @Test
    void anUnnamedGrandfatherIsLeftOutUntilTheChainNamesSomeone() {
        assertEquals(Set.of(new Step("i06", "i05")),
                steps("عن جعفر عن أبيه عن جده عن أبيه عن علي",
                        "i06", "جعفر", "i05", "أبيه", "i03", "جده", "i01", "أبيه", "i01", "علي"));
        assertEquals(Set.of(new Step("i04", "i03")),
                steps("عن أبيه عن جده عن علي بن الحسين عن أبيه",
                        "i07", "أبيه", "i05", "جده", "i04", "علي بن الحسين", "i03", "أبيه"));
    }

    @Test
    void aManBetweenThemBreaksTheStep() {
        assertEquals(Set.of(), steps("عن علي بن الحسين عن ابن عباس عن النبي قال",
                "i04", "علي بن الحسين", "n002660", "ابن عباس", "i00", "النبي"));
    }
}
