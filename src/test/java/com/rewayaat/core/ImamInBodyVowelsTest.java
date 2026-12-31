package com.rewayaat.core;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.Test;

class ImamInBodyVowelsTest {

    @Test
    void aBlessingWithItsVowelsIsStillABlessing() {
        assertEquals("i06", ImamInBody.inOpening("سَأَلْتُ أَبَا عَبْدِ اللَّهِ (عَلَيهِ السَّلام) عَنْ").id());
    }

    @Test
    void aNameTwoImamsShareSaysNoMoreThanItself() {      // al-Kafi 2:12
        String heard = "سَمِعْتُ أَبَا جَعْفَرٍ (عَلَيهِ السَّلام) يَقُولُ قَالَ رَسُولُ اللَّهِ صَلَّى اللَّهُ عَلَيْهِ وَآلِهِ";
        assertEquals("Abu Ja'far", ImamInBody.kunyaInOpening(heard).en());
        assertNull(ImamInBody.inOpening(heard));
        assertNull(ImamInBody.kunyaInOpening("سألت أبا جعفر علي بن محمد عن"));
        assertNull(ImamInBody.kunyaInOpening("سألت أبا الحسن الرضا عليه السلام"));
    }

    @Test
    void namingHimIsNotHearingHim() {
        assertNull(ImamInBody.inOpening("قال ذكرنا خاتم رسول الله ( صلى الله عليه وآله ) فقال تحب أن أريكه"));
        assertEquals("i00", ImamInBody.inOpening("رفعه قال قال رسول الله (صلى الله عليه وآله) الحياء حياءان").id());
        assertEquals("i00", ImamInBody.inOpening("قال: بينا انا جالس عند رسول الله صلى الله عليه وآله").id());
        assertEquals("i06", ImamInBody.inOpening("قال قلت لأبي عبد الله (عليه السلام) إني جعلت").id());
    }

    @Test
    void twoHeardTogetherAreNotOne() {                  // al-Kafi 6:1445
        String both = "قال سمعت أبا جعفر و أبا عبد الله ( عليه السلام ) يقولان";
        assertNull(ImamInBody.inOpening("قال سمعت أبا عبد الله (عليه السلام) وأبا جعفر (عليه السلام) يقولان"));
        assertNull(ImamInBody.kunyaInOpening(both));
    }

    @Test
    void aChainThatHasNotEndedYetIsNotGivenAnImam() {   // al-Kafi 1:364
        assertNull(ImamInBody.inOpening("(عَلَيْهِما السَّلام) قَالَ مَا عُبِدَ اللَّهُ. وَفِي رِوَايَةٍ عَنْ أَبِي عَبْدِ اللَّهِ (عَلَيْهِ السَّلام)"));
    }
}
