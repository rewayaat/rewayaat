package com.rewayaat.service;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

/** What the finder says of two men, from what their two pages hold. */
class NarratorFinderTest {

    private final NarratorService narrators = mock(NarratorService.class);
    private final NarratorFinder finder = new NarratorFinder(narrators, mock(FamilyChains.class));

    private static Map<String, Object> man(String id, String name) {
        Map<String, Object> man = new HashMap<>();
        man.put("person_id", id);
        man.put("display_en", name);
        return man;
    }

    private static Map<String, Object> row(String id, String... narrations) {
        Map<String, Object> row = man(id, "man " + id);
        row.put("narration_ids", List.of(narrations));
        return row;
    }

    private void answers(List<Map<String, Object>> among, List<Map<String, Object>> everyone) {
        when(narrators.search(anyString(), anyInt(), anyInt(), any()))
                .thenReturn(Map.of("total", among.size(), "named", true, "narrators", among));
        when(narrators.search(anyString(), anyInt(), anyInt()))
                .thenReturn(Map.of("total", everyone.size(), "named", true, "narrators", everyone));
    }

    private static List<?> list(Map<String, Object> found, String key) {
        return (List<?>) found.get(key);
    }

    private final Map<String, Object> sahl = man("n1", "Sahl ibn Ziyad");
    private final Map<String, Object> basir = man("n2", "Abu Basir");

    @BeforeEach
    void theTwoOfThem() {
        when(narrators.getNarrator("n1")).thenReturn(sahl);
        when(narrators.getNarrator("n2")).thenReturn(basir);
    }

    @Test
    void aPairRecordedOnlyOnTheOthersPageIsStillALink() {
        basir.put("chain_to", List.of(row("n1", "a", "b")));
        answers(List.of(), List.of(basir));
        Map<?, ?> link = (Map<?, ?>) list(finder.find("n1", "Abu Basir"), "linked").get(0);
        assertEquals(true, link.get("from"));
        assertEquals(false, link.get("to"));
        assertEquals(2, link.get("narrations"));
    }

    @Test
    void aNarrationHeldInTwoRowsIsCountedOnce() {
        basir.put("chain_to", List.of(row("n1", "b", "c")));
        basir.put("narrated_to", List.of(row("n1", "a", "b")));
        answers(List.of(), List.of(basir));
        Map<String, Object> found = finder.find("n1", "Abu Basir");
        assertEquals(1, list(found, "linked").size());
        assertEquals(3, ((Map<?, ?>) list(found, "linked").get(0)).get("narrations"));
    }

    @Test
    void everyRowOfHisListsThatAnswersIsKept() {
        List<Map<String, Object>> many = java.util.stream.IntStream.range(10, 70)
                .mapToObj(i -> man("n" + i, "Muhammad " + i)).toList();
        sahl.put("chain_from", many);
        answers(many, List.of());
        Map<String, Object> found = finder.find("n1", "Muhammad");
        assertEquals(60, list(found, "matches").size());
        assertTrue(list(found, "linked").isEmpty());
    }

    @Test
    void aLooseMatchInHisListsGivesWayToTheManNamed() {
        sahl.put("chain_from", List.of(row("n3", "a")));
        answers(List.of(man("n3", "Ahmad ibn Abi Nasr")), List.of(basir));
        Map<String, Object> found = finder.find("n1", "Abu Basir");
        assertTrue(list(found, "linked").isEmpty());
        assertEquals("n2", ((Map<?, ?>) list(found, "others").get(0)).get("person_id"));
    }

    @Test
    void theManBetweenThemIsNamedOnlyWhereBothStepsAreWellAttested() {
        sahl.put("chain_from", List.of(row("n3", "a", "b", "c"), row("n4", "a", "b", "c"), row("i06", "a", "b", "c")));
        basir.put("chain_to", List.of(row("n3", "x", "y", "z"), row("n4", "x"), row("i06", "x", "y", "z")));
        answers(List.of(), List.of(basir));
        Map<?, ?> other = (Map<?, ?>) list(finder.find("n1", "Abu Basir"), "others").get(0);
        Map<?, ?> between = (Map<?, ?>) other.get("between");
        assertEquals(1, between.get("total"));
        assertEquals("n3", ((Map<?, ?>) ((List<?>) between.get("men")).get(0)).get("person_id"));
    }

    @Test
    void aNameNobodyWasIdentifiedForIsOfferedAsThat() {
        sahl.put("narrated_from", List.of(Map.of("name", "أبو بصير", "books", List.of("Al-Fihrist"))));
        answers(List.of(), List.of());
        Map<String, Object> found = finder.find("n1", "ابا بصير");
        assertEquals(java.util.Set.of("أبو بصير"), found.get("unidentified"));
    }

    @Test
    void punctuationKeepsNobody() {
        sahl.put("chain_from", List.of(row("n2", "a")));
        answers(List.of(basir), List.of(basir));
        assertTrue(list(finder.find("n1", "(*"), "matches").isEmpty());
    }

    @Test
    void aFailedSearchIsNotNobody() {
        sahl.put("chain_from", List.of(row("n2", "a")));
        when(narrators.search(anyString(), anyInt(), anyInt(), any())).thenReturn(Map.of("total", 0));
        when(narrators.search(anyString(), anyInt(), anyInt())).thenReturn(Map.of("total", 0));
        org.junit.jupiter.api.Assertions.assertThrows(IllegalStateException.class,
                () -> finder.find("n1", "Abu Basir"));
    }

    @Test
    void noSuchNarrator() {
        when(narrators.getNarrator("n999")).thenReturn(null);
        assertNull(finder.find("n999", "Abu Basir"));
    }
}
