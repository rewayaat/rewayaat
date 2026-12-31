package com.rewayaat.core;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class ChainLinksBodyTest {

    private static final String RAW = "3. Ali ibn Ibrahim has narrated from Sama'ah who has said the following:"
            + " “I once asked abu Ja'far (a.s.),<br>about the man.”";

    private static Object imam() {
        int start = RAW.indexOf("abu Ja'far");
        return List.of(Map.of("s", start, "e", start + 10, "t", "abu Ja'far", "p", "i05",
                "g", "muhammad-al-baqir"));
    }

    @Test
    void linksTheImamTheReportNames() {
        String body = RAW.substring(RAW.indexOf(":") + 1);
        String linked = ChainLinks.linkBody(body, RAW, imam(), "");
        assertEquals(body.replace("abu Ja'far",
                "<a class=\"chain-name\" href=\"/narrator/i05/muhammad-al-baqir\">abu Ja'far</a>"), linked);
    }

    @Test
    void leavesTheBreakAndStepsAroundAHighlightElsewhere() {
        String body = RAW.replace("the man", "the <span class=\"highlight\">man</span>");
        String linked = ChainLinks.linkBody(body, RAW, imam(), "/ar");
        assertEquals(body.replace("abu Ja'far",
                "<a class=\"chain-name\" href=\"/ar/narrator/i05/muhammad-al-baqir\">abu Ja'far</a>"), linked);
    }

    @Test
    void aHighlightInsideTheNameLeavesItUnlinked() {
        String body = RAW.replace("Ja'far", "<span class=\"highlight\">Ja'far</span>");
        assertEquals(body, ChainLinks.linkBody(body, RAW, imam(), ""));
    }

    @Test
    void offsetsCountFromTheTrimmedTextAsTheChainsDo() {
        String stored = "  " + RAW;
        String linked = ChainLinks.linkBody(stored, stored, imam(), "");
        assertEquals(stored.replace("abu Ja'far",
                "<a class=\"chain-name\" href=\"/narrator/i05/muhammad-al-baqir\">abu Ja'far</a>"), linked);
    }

    @Test
    void linksTheMenWhoseChainRunsOnIntoTheArabicBody() {
        String raw = "حدثني محمد عن الصفار قال حدثني أحمد بن إسحاق عن بكر بن محمد قال تجلسون";
        int start = raw.indexOf("بكر بن محمد");
        Map<String, Object> narration = new java.util.HashMap<>(Map.of(
                "arabicContent", raw.substring(raw.indexOf("حدثني أحمد")),
                "chain_links", List.of(Map.of("s", start, "e", start + 11, "t", "بكر بن محمد",
                        "p", "n1", "g", "bakr"))));
        ChainLinks.linkArabicBody(narration, raw, "/ar");
        assertEquals("حدثني أحمد بن إسحاق عن <a class=\"chain-name\" href=\"/ar/narrator/n1/bakr\">"
                + "بكر بن محمد</a> قال تجلسون", narration.get("arabicContent"));
    }

    @Test
    void aChainThatOpensPartwayIntoTheTextKeepsItsLinks() {
        String chain = "عن أبي عن سعد بن عبد الله";
        String raw = "و ما كان فيه عن أبي الورد فقد رويته " + chain;
        int start = raw.indexOf("سعد");
        Object links = List.of(Map.of("s", start, "e", raw.length(), "t", "سعد بن عبد الله",
                "p", "n1", "g", "sad"));
        assertEquals("عن أبي عن <a class=\"chain-name\" href=\"/narrator/n1/sad\">سعد بن عبد الله</a>",
                ChainLinks.render(chain, raw, links, ""));
    }

    @Test
    void aSpanWhoseTextMovedIsDropped() {
        String raw = RAW.replace("abu Ja'far", "abu Jafar!");
        assertEquals(raw, ChainLinks.linkBody(raw, raw, imam(), ""));
    }
}
