package com.rewayaat.core;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class ChainShapeTest {

    /** «0 (1|2) 3»: a split in brackets, its arms parted by «|», «?» for "or". */
    private static String drawn(List<ChainShape.Block> blocks) {
        return blocks.stream().map(b -> b.isMan() ? String.valueOf(b.step())
                : b.woven() != null ? b.woven().steps().stream().map(String::valueOf).collect(Collectors.joining(" ", "{", "}"))
                : (b.style().equals("either") ? "?" : "") + "(" + b.arms().stream()
                .map(ChainShapeTest::drawn).collect(Collectors.joining("|")) + ")" + (b.meets() ? "" : "."))
                .collect(Collectors.joining(" "));
    }

    private static String shape(List<List<Integer>> to, Map<String, Object> more) {
        List<Integer> at = IntStream.range(0, to.size()).map(i -> i * 10).boxed().toList();
        Map<String, Object> stored = new java.util.HashMap<>(more);
        stored.put("at", at);
        stored.put("to", to);
        List<ChainShape.Block> blocks = ChainShape.blocks(stored, at);
        return blocks == null ? null : drawn(blocks);
    }

    private static List<Integer> l(Integer... n) {
        return List.of(n);
    }

    @Test
    void twoRoutesThatMeet() {      // al-Kafi 2:12
        assertEquals("(0 1|2 3) 4 5 6", shape(List.of(l(1), l(4), l(3), l(4), l(5), l(6), l()), Map.of()));
    }

    @Test
    void pairsThatEachTookFromBothOfTheNextPair() {      // al-Khisal 718
        assertEquals("0 (1|2) (3|4) 5", shape(List.of(l(1, 2), l(3, 4), l(3, 4), l(5), l(5), l()), Map.of()));
    }

    @Test
    void routesThatMeetAtDifferentMen() {
        assertEquals("0 ((1|2) 3|4) 5", shape(List.of(l(1, 2, 4), l(3), l(3), l(5), l(5), l()), Map.of()));
    }

    @Test
    void routesThatNeverMeet() {
        assertEquals("0 (1 2|3).", shape(List.of(l(1, 3), l(2), l(), l()), Map.of()));
    }

    @Test
    void orIsItsOwnKind() {
        assertEquals("0 ?(1|2).", shape(List.of(l(1, 2), l(), l()), Map.of("alt", List.of(l(1, 2)))));
    }

    @Test
    void aChainTheTextLeavesOpenIsNotDrawn() {
        assertNull(shape(List.of(l(1, 2), l(), l(3), l()), Map.of("unclear", l(1))));
    }

    @Test
    void aManPrintedTwiceIsDrawnOnce() {
        assertEquals("(0|2) 1 4", shape(List.of(l(1), l(4), l(3), l(4), l()), Map.of("same", List.of(l(1, 3)))));
    }

    @Test
    void whereRoutesCrossEveryManIsDrawnOnce() {
        // al-Kafi 3:382: the group's Ahmad took from both Muhammads, Ali's father from only one
        assertEquals("{0 1 2 3 4 6} 5", shape(
                List.of(l(1), l(4), l(3), l(4, 6), l(5), l(), l(7), l()), Map.of("same", List.of(l(5, 7)))));
    }

    @Test
    void aShapeMadeForOtherStepsIsRefused() {
        assertNull(ChainShape.blocks(Map.of("at", l(0, 9), "to", List.of(l(1), l())), l(0, 10)));
        assertNull(shape(List.of(l(1), l(0)), Map.of()));
    }

    private static List<ChainShape.Block> blocks(List<List<Integer>> to, Map<String, Object> more) {
        List<Integer> at = IntStream.range(0, to.size()).map(i -> i * 10).boxed().toList();
        Map<String, Object> stored = new java.util.HashMap<>(more);
        stored.put("at", at);
        stored.put("to", to);
        return ChainShape.blocks(stored, at);
    }

    @Test
    void routesAreCountedOnlyWhereTheTextGivesTheNumber() {
        List<ChainShape.Block> two = blocks(List.of(l(1), l(4), l(3), l(4), l(5), l(6), l()), Map.of());
        assertEquals(2, ChainShape.routes(two));
        assertEquals(4, ChainShape.source(two));
        assertEquals(0, ChainShape.routes(blocks(List.of(l(1, 2), l(3, 4), l(3, 4), l(5), l(5), l()), Map.of())));
        assertEquals(0, ChainShape.routes(blocks(List.of(l(1, 2), l(), l()), Map.of("alt", List.of(l(1, 2))))));
        assertEquals(-1, ChainShape.source(blocks(List.of(l(1, 3), l(2), l(), l()), Map.of())));
        assertEquals(0, ChainShape.routes(ChainShape.line(4)));
    }

    @Test
    void theCompilerIsReadFromTheIdAndNotTheTitle() {
        assertEquals("al-Kulaynī", Compilers.of("Al-Kafi-Volume-2-Kulayni:12").en());
        assertEquals("al-Mufīd", Compilers.of("Al-Amali-Mufid:4").en());
        assertEquals("al-Ṣadūq", Compilers.of("Al-Amali-Saduq:4").en());
        assertEquals("Ibn Qūlawayh", Compilers.of("Kamil-al-Ziyarat-Qummi:4").en());
        assertNull(Compilers.of("Some-Book:4"));
    }
}
