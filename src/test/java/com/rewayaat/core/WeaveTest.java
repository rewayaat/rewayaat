package com.rewayaat.core;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

/** A chain in which a man had two students who did not go on together. */
class WeaveTest {

    @Test
    void oneManIsOneBoxWhereThatAddsNoRoute() {
        // al-Mufid < Ibn Qulawayh < al-Kulayni, and al-Ghada'iri < Ibn Qulawayh and another < al-Kulayni.
        Weave.Merged once = Weave.merge(List.of("mufid", "ibnQ", "ghada", "ibnQ", "other", "kulayni"),
                List.of(Set.of(1), Set.of(5), Set.of(3, 4), Set.of(5), Set.of(5), Set.of()));

        assertThat(once.steps()).containsExactly(0, 2, 1, 4, 5);
        assertThat(once.to()).isEqualTo(List.of(Set.of(2), Set.of(2, 3), Set.of(4), Set.of(4), Set.of()));
    }

    @Test
    void oneManIsTwoBoxesWhereJoiningThemWouldAddARoute() {
        // A < Ali < B, and C < Ali < D: joined, they would say that A had it from D.
        Weave.Merged kept = Weave.merge(List.of("A", "Ali", "C", "Ali", "B", "D"),
                List.of(Set.of(1), Set.of(4), Set.of(3), Set.of(5), Set.of(), Set.of()));

        assertThat(kept.steps()).hasSize(6);
    }

    @Test
    void everyLineEndsOnItsMenAndNoBoxesOverlap() {
        for (int n = 1; n <= 46; n++) {
            for (Map<?, ?> route : SuppliedRoutes.of(Map.of("chain_people", List.of(Map.of("t", "x")),
                    SuppliedRoutes.FIELD, List.of(Map.of("list", "tusi", "number", String.valueOf(n), "at", 0))))) {
                List<?> people = (List<?>) route.get("people");
                List<String> who = new ArrayList<>();
                people.forEach(p -> who.add(String.valueOf(((Map<?, ?>) p).get("t")) + ((Map<?, ?>) p).get("p")));
                who.add("him");
                Map<String, Object> shape = SuppliedRoutes.joined(List.of(route), null, 1);
                Weave.Merged once = Weave.merge(who, ChainShape.takesFrom(shape, SuppliedRoutes.offsets(who.size())));
                int men = once.steps().size() - 1;
                List<Set<Integer>> under = new ArrayList<>();
                Set<Integer> out = new HashSet<>();
                for (int i = 0; i < men; i++) {
                    Set<Integer> next = new HashSet<>(once.to().get(i));
                    if (next.remove(men)) {
                        out.add(i);
                    }
                    under.add(next);
                }
                check(n, new ChainShape.Woven(SuppliedRoutes.offsets(men), under, out, heads(under), false));
            }
        }
    }

    @Test
    void aManWhoTookStraightAndThroughAnotherHasBothLines() {
        // The man below took from 0 and from 1, and 0 from 1.
        Map<String, Object> drawn = Weave.draw(new ChainShape.Woven(List.of(0, 1), List.of(Set.of(1), Set.of()),
                Set.of(), Set.of(0, 1), false), null);

        assertThat((List<?>) drawn.get("floor")).extracting(l -> cast(l).get("high")).containsExactlyInAnyOrder(0, 1);
        assertThat((List<?>) cast(((List<?>) drawn.get("rows")).get(1)).get("lines")).hasSize(2);
    }

    private static Set<Integer> heads(List<Set<Integer>> to) {
        Set<Integer> heads = new HashSet<>(SuppliedRoutes.offsets(to.size()));
        to.forEach(heads::removeAll);
        return heads;
    }

    private static void check(int entry, ChainShape.Woven part) {
        Map<String, Object> drawn = Weave.draw(part, null);
        int columns = (int) drawn.get("columns");
        List<Double> above = List.of(columns / 2.0);
        List<Map<String, Object>> rows = new ArrayList<>();
        ((List<?>) drawn.get("rows")).forEach(r -> rows.add(cast(r)));
        int boxes = 0;
        for (Map<String, Object> row : rows) {
            List<Double> middles = new ArrayList<>();
            int end = 1;
            for (Object c : (List<?>) row.get("cells")) {
                String[] place = String.valueOf(cast(c).get("place")).split(" / span ");
                int start = Integer.parseInt(place[0]);
                int span = Integer.parseInt(place[1]);
                assertThat(start).as("entry " + entry).isGreaterThanOrEqualTo(end);
                end = start + span;
                middles.add(start - 1 + span / 2.0);
                boxes += span == Weave.BOX ? 1 : 0;
            }
            assertThat(end).isLessThanOrEqualTo(columns + 1);
            for (Object l : (List<?>) row.get("lines")) {
                String[] path = String.valueOf(cast(l).get("path")).substring(1).split("[ CV]+");
                double top = Double.parseDouble(path[0]);
                double bottom = path.length > 3 ? Double.parseDouble(path[path.length - 2]) : top;
                assertThat(above).as("entry " + entry).contains(top);
                assertThat(middles).as("entry " + entry).contains(bottom);
            }
            above = middles;
        }
        assertThat(boxes).isEqualTo(part.to().size());
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> cast(Object o) {
        return (Map<String, Object>) o;
    }
}
