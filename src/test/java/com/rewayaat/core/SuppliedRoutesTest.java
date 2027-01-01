package com.rewayaat.core;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

/** Al-Ṣadūq's route from his mashyakha, joined to the chain printed with the narration. */
class SuppliedRoutesTest {

    private static Map<String, Object> man(String name) {
        return Map.of("t", name);
    }

    private static Map<String, Object> narration(Object route) {
        return Map.of("chain_people", List.of(man("زرارة"), man("أبي جعفر")), SuppliedRoutes.FIELD, List.of(route));
    }

    @Test
    void theRouteLeadsToTheManTheNarrationOpensWith() {
        // «أبي، ومحمد بن الحسن، عن سعد»: two teachers, one man above them, then Zurara.
        Map<String, Object> source = narration(Map.of("at", 0, "people", List.of(man("أبي"), man("محمد"), man("سعد")),
                "to", List.of(List.of(2), List.of(2), List.of(3))));
        Map<String, Object> shape = SuppliedRoutes.joined(SuppliedRoutes.of(source), null, 2);

        assertThat(shape.get("to")).isEqualTo(List.of(List.of(2), List.of(2), List.of(3), List.of(4), List.of()));
        List<ChainShape.Block> blocks = ChainShape.blocks(shape, SuppliedRoutes.offsets(5));
        assertThat(blocks).hasSize(4);
        assertThat(blocks.get(0).arms()).hasSize(2);
        assertThat(blocks.stream().skip(1).map(ChainShape.Block::step)).containsExactly(2, 3, 4);
    }

    @Test
    void aSplitInThePrintedChainIsKept() {
        // Two men open the narration and the route is to the second.
        Map<String, Object> source = Map.of("chain_people", List.of(man("زرارة"), man("محمد بن مسلم"), man("أبي جعفر")),
                SuppliedRoutes.FIELD, List.of(Map.of("at", 1, "people", List.of(man("أبي")), "to", List.of(List.of(1)))));
        Map<String, Object> shape = SuppliedRoutes.joined(SuppliedRoutes.of(source),
                Map.of("to", List.of(List.of(2), List.of(2), List.of())), 3);

        assertThat(shape.get("to")).isEqualTo(List.of(List.of(2), List.of(3), List.of(3), List.of()));
    }

    @Test
    void aRouteThatDoesNotFitItsChainIsNotShown() {
        assertThat(SuppliedRoutes.of(narration(Map.of("at", 7, "people", List.of(man("أبي")),
                "to", List.of(List.of(1)))))).isEmpty();
        assertThat(SuppliedRoutes.of(narration(Map.of("at", 0, "people", List.of(man("أبي")),
                "to", List.of())))).isEmpty();
    }

    @Test
    void eachBranchIsGivenRoomForTheMenSideBySideInIt() {
        // One branch of one man, and one that itself splits in two.
        List<ChainShape.Block> blocks = ChainShape.blocks(Map.of("at", List.of(0, 1, 2, 3, 4),
                "to", List.of(List.of(4), List.of(3), List.of(3), List.of(4), List.of())), List.of(0, 1, 2, 3, 4));
        List<Map<String, Object>> drawn = ChainShape.draw(blocks, List.of(man("أ"), man("ب"), man("ج"), man("د"), man("ه")));

        assertThat(drawn.get(1).get("across")).isEqualTo(List.of(1, 2));
    }
}
