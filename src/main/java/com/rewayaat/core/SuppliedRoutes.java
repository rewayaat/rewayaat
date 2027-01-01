package com.rewayaat.core;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.IntStream;

/**
 * The part of an isnād the compiler left out and gave elsewhere.
 *
 * <p>Al-Ṣadūq opens a narration of <i>al-Faqīh</i> with the man whose book he took it from, and
 * lists his own way to each of those men once, in the <i>mashyakha</i> at the end of the book.
 * {@code chain_supplied} carries that way to the narration: {@code [{entry, number, at, people, to,
 * same?, alt?}]}, where {@code at} is the step of the printed chain it leads to, and a {@code to}
 * of {@code people.size()} means that step.
 *
 * <p>It is never part of the printed chain: what shows it must say where it comes from.
 */
public final class SuppliedRoutes {

    public static final String FIELD = "chain_supplied";

    private SuppliedRoutes() {
    }

    /** The routes stored for a narration, without any that does not fit its chain. */
    public static List<Map<?, ?>> of(Map<String, Object> source) {
        List<Map<?, ?>> out = new ArrayList<>();
        if (source.get(FIELD) instanceof List<?> stored) {
            int steps = source.get("chain_people") instanceof List<?> people ? people.size() : 0;
            for (Object item : stored) {
                if (item instanceof Map<?, ?> route && route.get("people") instanceof List<?> men && !men.isEmpty()
                        && route.get("to") instanceof List<?> to && to.size() == men.size()
                        && route.get("at") instanceof Number at && at.intValue() >= 0 && at.intValue() < steps) {
                    out.add(route);
                }
            }
        }
        return out;
    }

    /**
     * One shape for the routes and the printed chain together, the routes' steps first. Its offsets
     * are only the steps' own numbers, {@link #offsets}.
     *
     * @param shape   the printed chain's {@code chain_shape}, or null where it does not split
     * @param printed how many steps the printed chain has
     */
    public static Map<String, Object> joined(List<Map<?, ?>> routes, Object shape, int printed) {
        int before = routes.stream().mapToInt(r -> ((List<?>) r.get("people")).size()).sum();
        List<List<Integer>> to = new ArrayList<>();
        List<List<Integer>> same = new ArrayList<>();
        List<List<Integer>> alt = new ArrayList<>();
        for (Map<?, ?> route : routes) {
            int start = to.size();
            int men = ((List<?>) route.get("people")).size();
            int joint = before + ((Number) route.get("at")).intValue();
            for (Object next : (List<?>) route.get("to")) {
                to.add(numbers(next).stream().map(n -> n == men ? joint : start + n).toList());
            }
            groups(route.get("same")).forEach(g -> same.add(g.stream().map(n -> start + n).toList()));
            groups(route.get("alt")).forEach(g -> alt.add(g.stream().map(n -> start + n).toList()));
        }
        Map<?, ?> own = shape instanceof Map<?, ?> map ? map : Map.of();
        List<List<Integer>> after = groups(own.get("to"));
        for (int i = 0; i < printed; i++) {
            List<Integer> next = !own.isEmpty() ? (i < after.size() ? after.get(i) : List.of())
                    : i + 1 < printed ? List.of(i + 1) : List.of();
            to.add(next.stream().map(n -> before + n).toList());
        }
        groups(own.get("same")).forEach(g -> same.add(g.stream().map(n -> before + n).toList()));
        groups(own.get("alt")).forEach(g -> alt.add(g.stream().map(n -> before + n).toList()));
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("at", offsets(before + printed));
        out.put("to", to);
        out.put("same", same);
        out.put("alt", alt);
        return out;
    }

    public static List<Integer> offsets(int steps) {
        return IntStream.range(0, steps).boxed().toList();
    }

    private static List<List<Integer>> groups(Object stored) {
        return stored instanceof List<?> items ? items.stream().map(SuppliedRoutes::numbers).toList() : List.of();
    }

    private static List<Integer> numbers(Object stored) {
        return stored instanceof List<?> items ? items.stream().filter(Number.class::isInstance)
                .map(n -> ((Number) n).intValue()).toList() : List.of();
    }
}
