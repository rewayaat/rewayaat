package com.rewayaat.core;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** The chain of a narration, as shown, ends with its last narrator and not with the answer to his question. */
class ChainEndTest {

    private static Map<String, Object> step(String text, String name, String id) {
        int at = text.lastIndexOf(name);
        return Map.of("s", at, "e", at + name.length(), "t", name, "p", id);
    }

    private static Map<String, Object> split(String arabic, String english, List<?> people, List<?> linksEn) {
        Map<String, Object> source = new HashMap<>();
        source.put("arabic", arabic);
        source.put("english", english);
        source.put("chain_people", people);
        source.put("chain_links_en", linksEn);
        HadithDisplaySegmenter.enrich(source);
        return source;
    }

    @Test
    void theQuestionIsNotPartOfTheChain() {
        String arabic = "1327 - و سأل علي بن جعفر أخاه موسى بن جعفر عليهما السلام عن الرجل يكون في السفينة هل يجوز له أن "
                + "يضع الحصير على المتاع أو القت و التبن و الحنطة و الشعير و غير ذلك ثم يصلي عليه فقال لا بأس";
        Map<String, Object> out = split(arabic, null,
                List.of(step(arabic, "علي بن جعفر", "n1"), step(arabic, "موسى بن جعفر", "i07")), null);
        assertEquals("1327 - و سأل علي بن جعفر أخاه موسى بن جعفر عليهما السلام", out.get("arabicChain"));
        assertTrue(out.get("arabicContent").toString().startsWith("عن الرجل يكون في السفينة"));
    }

    @Test
    void theVerbThatFollowsTheNameStays() {
        String arabic = "محمد بن يحيى عن أحمد بن محمد عن ابن محبوب عن أبي حمزة عن أبي جعفر (عليه السلام) قال من زار أخاه في الله قال الله له طبت";
        Map<String, Object> out = split(arabic, null, List.of(step(arabic, "محمد بن يحيى", "n1"), step(arabic, "أحمد بن محمد", "n2"),
                step(arabic, "أبي جعفر", "i05")), null);
        assertTrue(out.get("arabicChain").toString().endsWith("(عليه السلام) قال"));
    }

    @Test
    void namesAfterTheLastKnownManKeepTheChainGoing() {
        String arabic = "حدثنا أبي قال حدثنا سعد بن عبد الله عن أبي الصلت عبد السلام بن صالح الهروي قال سمعت الرضا عليه السلام يقول الإيمان قول وعمل";
        Map<String, Object> out = split(arabic, null, List.of(step(arabic, "سعد بن عبد الله", "n1"), step(arabic, "أبي الصلت", "n2")), null);
        assertTrue(out.get("arabicChain").toString().contains("الهروي"));
    }

    @Test
    void theCompilersOwnProseIsNotAChain() {
        String arabic = "2116 - و إنما صار مقام إبراهيم عليه السلام عن يساره لأن لإبراهيم عليه السلام مقاما في القيامة و لمحمد صلى الله عليه و آله "
                + "مقاما فمقام محمد صلى الله عليه و آله عن يمين العرش و مقام إبراهيم عليه السلام عن شمال العرش فمقام إبراهيم في مقامه يوم "
                + "القيامة و عرش ربنا مقبل غير مدبر و صار الركن الشامي متحركا في الشتاء و الصيف و سأل الحجاج الناس عن ذلك فقال لهم مروا الناس أن يردوا ما أخذوا";
        assertFalse(split(arabic, null, null, null).containsKey("arabicChain"));
    }

    @Test
    void theEnglishEndsOnTheSameMan() {
        String arabic = "وروى جميل عن أبي عبد الله عليه السلام في الأضحية يكسر قرنها قال إن كان القرن الداخل صحيحا فهو يجزي";
        String english = "Hadith.3062 - Jameel narrated from Abu Abdullah (as) regarding a sacrificial animal whose horn is broken, "
                + "and it is the outer one of the two. Imam (as) said: \"If the inner horn is intact, it is sufficient.\"";
        int at = english.indexOf("Abu Abdullah");
        Map<String, Object> out = split(arabic, english, List.of(step(arabic, "جميل", "n1"), step(arabic, "أبي عبد الله", "i06")),
                List.of(Map.of("s", at, "e", at + 12, "p", "i06")));
        assertEquals("Hadith.3062 - Jameel narrated from Abu Abdullah (as)", out.get("englishChain"));
        assertTrue(out.get("englishContent").toString().startsWith("regarding a sacrificial animal"));
    }
}
