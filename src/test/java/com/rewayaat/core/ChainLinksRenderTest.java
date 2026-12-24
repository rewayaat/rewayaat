package com.rewayaat.core;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class ChainLinksRenderTest {

    // al-Kāfī 1:1152: the stored Arabic begins with a space, the links count from it,
    // and the chain on the page is trimmed.
    private static final String CHAIN = "72ـ الْحُسَيْنُ بْنُ مُحَمَّدٍ عَنْ مُعَلَّى بْنِ مُحَمَّدٍ عَمَّنْ أَخْبَرَهُ";

    private static Map<String, Object> link(String name, int shift, String person) {
        int start = CHAIN.indexOf(name) + shift;
        return Map.of("s", start, "e", start + name.length(), "t", name, "p", person);
    }

    @Test
    void namesMeasuredOneCharacterOffStillLink() {
        String html = ChainLinks.render(CHAIN, List.of(
                link("الْحُسَيْنُ بْنُ مُحَمَّدٍ", 1, "n000170"),
                link("مُعَلَّى بْنِ مُحَمَّدٍ", 1, "n001142")), "");
        assertEquals(2, html.split("class=\"chain-name\"", -1).length - 1);
    }

    @Test
    void exactOffsetsAreUnchanged() {
        String html = ChainLinks.render(CHAIN, List.of(link("مُعَلَّى بْنِ مُحَمَّدٍ", 0, "n001142")), "");
        assertEquals(CHAIN.replace("مُعَلَّى بْنِ مُحَمَّدٍ",
                "<a class=\"chain-name\" href=\"/narrator/n001142\">مُعَلَّى بْنِ مُحَمَّدٍ</a>"), html);
    }

    @Test
    void aNameThatMovedFurtherStaysUnlinked() {
        String html = ChainLinks.render(CHAIN, List.of(link("مُعَلَّى بْنِ مُحَمَّدٍ", 6, "n001142")), "");
        assertEquals(CHAIN, html);
    }
}
