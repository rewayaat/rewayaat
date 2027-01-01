package com.rewayaat.core;

import java.util.ArrayList;
import java.util.Collection;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/**
 * Lays out an isnād that splits as nested blocks the page can draw.
 *
 * <p>{@code chain_shape.to} says, for each man, whom he took from. A chain drawn from that is
 * a graph; a reader wants "these two, side by side, both from him". This turns the one into
 * the other: a list of blocks, each a man or a split, and each split a list of arms that are
 * themselves lists of blocks.
 *
 * <p>A shape that does not fit the steps it is drawn over, or that cannot be laid out without
 * saying something the text does not, gives {@code null}, and the caller must not draw lines.
 */
public final class ChainShape {

    public static final String FIELD = "chain_shape";
    /** Chains an entry prints besides its own: {@code [{kind, people, shape}]}. */
    /** The kind of a step that stands for names the book says it left out, «رفعه» or «بإسناده». */
    public static final String GAP = "gap";

    public static final String MORE = "chain_more";
    /** The {@code kind} of a chain in {@link #MORE} that carries a report of its own, not another route. */
    public static final String SEPARATE = "other";

    /** Every arm is one man: the text names them together. */
    public static final String TOGETHER = "together";
    /** At least one arm runs through several men before it meets the others. */
    public static final String ROUTES = "routes";
    /** The routes cross: one man had two students who did not go on together. Drawn by {@link Weave}. */
    public static final String WOVEN = "woven";
    /** «أو»: the narrator was not sure which. */
    public static final String EITHER = "either";

    /** One man, or one split. For a man {@code arms} is empty; for a split {@code step} is -1. */
    public record Block(int step, String style, List<List<Block>> arms, boolean meets, Woven woven) {
        static Block man(int step) {
            return new Block(step, "man", List.of(), false, null);
        }

        public boolean isMan() {
            return step >= 0;
        }
    }

    /**
     * The part of a chain whose routes cross.
     *
     * @param steps its men
     * @param to    whom each took from among them, by place in {@code steps}
     * @param out   those who took from the man, or men, the routes come back together at
     * @param heads those the man below took from, who may have taken from one another
     * @param open  the text leaves open which of them it was
     */
    public record Woven(List<Integer> steps, List<Set<Integer>> to, Set<Integer> out, Set<Integer> heads,
                        boolean open) {
        /** How many ways there are through it. */
        int routes() {
            int[] ways = new int[to.size()];
            for (int i = to.size() - 1; i >= 0; i--) {
                ways(i, ways);
            }
            return heads.stream().mapToInt(i -> ways[i]).sum();
        }

        private int ways(int i, int[] ways) {
            if (ways[i] == 0) {
                ways[i] = (out.contains(i) || to.get(i).isEmpty() ? 1 : 0)
                        + to.get(i).stream().mapToInt(j -> ways(j, ways)).sum();
            }
            return ways[i];
        }
    }

    private final List<Set<Integer>> to;
    private final List<Set<Integer>> either;

    private ChainShape(List<Set<Integer>> to, List<Set<Integer>> either) {
        this.to = to;
        this.either = either;
    }

    /**
     * The blocks for a stored shape, or null.
     *
     * @param stored  the {@code chain_shape} object
     * @param offsets where each drawn step starts, which must be the offsets the shape was made for
     */
    public static List<Block> blocks(Object stored, List<Integer> offsets) {
        List<Set<Integer>> to = takesFrom(stored, offsets);
        if (to == null) {
            return null;
        }
        List<Set<Integer>> either = alternatives(stored);
        List<Set<Integer>> pairs = printedTwice(stored);

        // A man the text prints twice is drawn once where that leaves a chain that can be
        // drawn, and in both places where it does not.
        List<Block> once = pairs.isEmpty() ? null : lay(merged(to, pairs), dropped(pairs), either);
        return once != null ? once : lay(to, Set.of(), either);
    }

    /** Steps joined by «أو»: one of each group, and the text does not know which. */
    public static List<Set<Integer>> alternatives(Object stored) {
        return stored instanceof Map<?, ?> shape ? groups(shape.get("alt")) : List.of();
    }

    /** Steps that are one man the text prints more than once. */
    public static List<Set<Integer>> printedTwice(Object stored) {
        return stored instanceof Map<?, ?> shape ? groups(shape.get("same")) : List.of();
    }

    /**
     * For each step, the steps he took from; or null where the shape was not made for these
     * steps, or the text leaves a joint open.
     */
    public static List<Set<Integer>> takesFrom(Object stored, List<Integer> offsets) {
        if (!(stored instanceof Map<?, ?> shape) || !offsets.equals(numbers(shape.get("at")))
                || unsettled(shape)
                || !(shape.get("to") instanceof List<?> edges) || edges.size() != offsets.size()) {
            return null;
        }
        List<Set<Integer>> to = new ArrayList<>();
        for (int i = 0; i < edges.size(); i++) {
            Set<Integer> next = new TreeSet<>(numbers(edges.get(i)));
            for (int n : next) {
                if (n <= i || n >= edges.size()) {
                    return null;
                }
            }
            to.add(next);
        }
        return to;
    }

    /**
     * How many routes a chain that splits once came by, or 0: where it splits twice the routes
     * multiply on paper and the text claims no such number, and «one or the other» is one route.
     */
    public static int routes(List<Block> blocks) {
        if (splits(blocks) != 1) {
            return 0;
        }
        Block fork = blocks.stream().filter(b -> !b.isMan()).findFirst().orElseThrow();
        return EITHER.equals(fork.style()) || fork.woven() != null && fork.woven().open() ? 0
                : fork.woven() != null ? fork.woven().routes() : fork.arms().size();
    }

    /** The man those routes all go back to, or -1. */
    public static int source(List<Block> blocks) {
        for (int i = 0; i + 1 < blocks.size(); i++) {
            if (!blocks.get(i).isMan() && blocks.get(i + 1).isMan()) {
                return blocks.get(i + 1).step();
            }
        }
        return -1;
    }

    /** A chain that never splits: each man from the next. */
    public static List<Block> line(int men) {
        List<Block> out = new ArrayList<>();
        for (int i = 0; i < men; i++) {
            out.add(Block.man(i));
        }
        return out;
    }

    /** Whether the text itself leaves open how the routes join. Nothing is drawn then, not even the sure part. */
    public static boolean unsettled(Object stored) {
        return stored instanceof Map<?, ?> shape && !numbers(shape.get("unclear")).isEmpty();
    }

    /** Whom each step took from, for the steps whose joint to the next man is drawn. */
    private static List<Block> lay(List<Set<Integer>> to, Set<Integer> gone,
                                   List<Set<Integer>> either) {
        Set<Integer> first = new TreeSet<>();
        for (int i = 0; i < to.size(); i++) {
            if (!gone.contains(i)) {
                first.add(i);
            }
        }
        int men = first.size();
        to.forEach(first::removeAll);
        ChainShape shape = new ChainShape(to, either);
        List<Block> out = shape.walk(first, Set.of());
        // A layout that lost a man is not this chain.
        Set<Integer> drawn = new HashSet<>();
        if (out != null) {
            steps(out, drawn);
        }
        return drawn.size() == men && men > 0 ? out : null;
    }

    private static void steps(List<Block> blocks, Set<Integer> into) {
        for (Block b : blocks) {
            if (b.isMan()) {
                into.add(b.step());
            } else if (b.woven() != null) {
                into.addAll(b.woven().steps());
            } else {
                b.arms().forEach(arm -> steps(arm, into));
            }
        }
    }

    private static List<Set<Integer>> merged(List<Set<Integer>> to, List<Set<Integer>> pairs) {
        List<Set<Integer>> out = new ArrayList<>();
        to.forEach(t -> out.add(new TreeSet<>(t)));
        for (Set<Integer> pair : pairs) {
            int kept = pair.iterator().next();
            for (int later : pair) {
                if (later != kept) {
                    out.get(kept).addAll(out.get(later));
                    out.get(later).clear();
                    out.forEach(t -> {
                        if (t.remove(later)) {
                            t.add(kept);
                        }
                    });
                    out.get(kept).remove(kept);
                }
            }
        }
        return out;
    }

    private static Set<Integer> dropped(List<Set<Integer>> pairs) {
        Set<Integer> gone = new HashSet<>();
        for (Set<Integer> pair : pairs) {
            pair.stream().skip(1).forEach(gone::add);
        }
        return gone;
    }

    /** Draws from the men in {@code at} down to, and not including, those in {@code stop}. */
    private List<Block> walk(Set<Integer> at, Set<Integer> stop) {
        List<Block> out = new ArrayList<>();
        Set<Integer> now = new TreeSet<>(at);
        for (int guard = 0; guard <= to.size(); guard++) {
            if (now.isEmpty() || now.equals(stop)) {
                return out;
            }
            if (now.size() == 1) {
                int step = now.iterator().next();
                out.add(Block.man(step));
                now = to.get(step);
                continue;
            }
            Set<Integer> meet = meeting(now, stop, true);
            Set<Integer> region = below(now, meet);
            List<Set<Integer>> parts = parts(region);
            if (parts.size() < 2) {
                // The routes cross: one man took from two, and another from only one of them.
                meet = meeting(now, stop, false);
                out.add(new Block(-1, WOVEN, List.of(), !meet.isEmpty(), woven(now, meet)));
                now = meet;
                continue;
            }
            List<List<Block>> arms = new ArrayList<>();
            for (Set<Integer> part : parts) {
                Set<Integer> heads = new TreeSet<>(now);
                heads.retainAll(part);
                List<Block> arm = heads.isEmpty() ? null : walk(heads, meet);
                if (arm == null) {
                    return null;
                }
                arms.add(arm);
            }
            boolean single = arms.stream().allMatch(a -> a.size() == 1 && a.get(0).isMan());
            Set<Integer> heads = now;
            String style = either.stream().anyMatch(e -> e.containsAll(heads)) ? EITHER
                    : single ? TOGETHER : ROUTES;
            out.add(new Block(-1, style, arms, !meet.isEmpty(), null));
            now = meet;
        }
        return null;
    }

    private Woven woven(Set<Integer> from, Set<Integer> meet) {
        List<Integer> steps = List.copyOf(below(from, meet));
        List<Set<Integer>> inside = new ArrayList<>();
        Set<Integer> out = new TreeSet<>();
        for (int i = 0; i < steps.size(); i++) {
            Set<Integer> next = new TreeSet<>();
            for (int n : to.get(steps.get(i))) {
                if (meet.contains(n)) {
                    out.add(i);
                } else {
                    next.add(steps.indexOf(n));
                }
            }
            inside.add(next);
        }
        Set<Integer> heads = new TreeSet<>();
        from.forEach(i -> heads.add(steps.indexOf(i)));
        return new Woven(steps, inside, out, heads, either.stream().anyMatch(e -> e.containsAll(from)));
    }

    /**
     * Where the routes from {@code from} come back together: the nearest set of men that every
     * route passes through and that every route enters whole. Usually one man; two where both
     * of one pair took from both of the next. Empty where they never meet.
     */
    private Set<Integer> meeting(Set<Integer> from, Set<Integer> stop, boolean apart) {
        List<Set<Integer>> candidates = new ArrayList<>();
        for (int i = 0; i < to.size(); i++) {
            candidates.add(Set.of(i));
        }
        to.stream().filter(t -> t.size() > 1).forEach(candidates::add);
        if (!stop.isEmpty()) {
            candidates.add(stop);
        }
        Set<Integer> best = Set.of();
        int fewest = Integer.MAX_VALUE;
        for (Set<Integer> c : candidates) {
            if (c.stream().anyMatch(from::contains)) {
                continue;
            }
            Set<Integer> region = below(from, c);
            boolean whole = region.stream().allMatch(i -> {
                Set<Integer> next = to.get(i);
                boolean enters = next.stream().anyMatch(c::contains);
                return enters ? next.equals(c) : !next.isEmpty();
            });
            if (whole && region.size() < fewest && (!apart || parts(region).size() > 1)) {
                best = c;
                fewest = region.size();
            }
        }
        return best;
    }

    private Set<Integer> below(Set<Integer> from, Set<Integer> stop) {
        Set<Integer> seen = new TreeSet<>();
        List<Integer> queue = new ArrayList<>(from);
        while (!queue.isEmpty()) {
            int i = queue.remove(queue.size() - 1);
            if (!stop.contains(i) && seen.add(i)) {
                queue.addAll(to.get(i));
            }
        }
        return seen;
    }

    /** The region split into the pieces no edge joins, in printed order. */
    private List<Set<Integer>> parts(Set<Integer> region) {
        List<Set<Integer>> parts = new ArrayList<>();
        for (int i : region) {
            Set<Integer> mine = new TreeSet<>(to.get(i));
            mine.retainAll(region);
            mine.add(i);
            for (Set<Integer> part : List.copyOf(parts)) {
                if (part.stream().anyMatch(mine::contains)) {
                    mine.addAll(part);
                    parts.remove(part);
                }
            }
            parts.add(mine);
        }
        parts.sort((a, b) -> Integer.compare(a.iterator().next(), b.iterator().next()));
        return parts;
    }

    private static List<Set<Integer>> groups(Object stored) {
        List<Set<Integer>> out = new ArrayList<>();
        if (stored instanceof Collection<?> items) {
            items.forEach(i -> out.add(new TreeSet<>(numbers(i))));
        }
        out.removeIf(g -> g.size() < 2);
        return out;
    }

    private static List<Integer> numbers(Object stored) {
        List<Integer> out = new ArrayList<>();
        if (stored instanceof Collection<?> items) {
            for (Object i : items) {
                if (i instanceof Number n) {
                    out.add(n.intValue());
                }
            }
        }
        return out;
    }

    /** How many men stand beside each other at the widest place. */
    public static int width(List<Block> blocks) {
        return blocks.stream().mapToInt(b -> b.isMan() ? 1
                : b.woven() != null ? Weave.width(Weave.draw(b.woven(), null))
                : b.arms().stream().mapToInt(ChainShape::width).sum()).max().orElse(0);
    }

    /** How many times the chain splits, counting splits inside splits. */
    public static int splits(List<Block> blocks) {
        int n = 0;
        for (Block b : blocks) {
            if (!b.isMan()) {
                n += 1 + b.arms().stream().mapToInt(ChainShape::splits).sum();
            }
        }
        return n;
    }

    /**
     * The blocks as the template reads them, with each man's own link in place of his number.
     *
     * <p>Turned over: the text runs from the book's own teacher up to the Imam, and the tree is
     * drawn the way the report came down, the Imam first and the book last. So a fork that
     * "meets" is one whose branches leave a man above it.
     */
    public static List<Map<String, Object>> draw(List<Block> blocks, List<Map<String, Object>> links) {
        List<Map<String, Object>> out = new ArrayList<>();
        for (Block b : blocks) {
            Map<String, Object> one = new LinkedHashMap<>();
            if (b.isMan()) {
                one.put("link", links.get(b.step()));
                one.put("index", b.step());
            } else if (b.woven() != null) {
                one.put("weave", Weave.draw(b.woven(), links));
                one.put("meets", b.meets());
                one.put("open", b.woven().open());
            } else {
                one.put("style", b.style());
                one.put("meets", b.meets());
                one.put("arms", b.arms().stream().map(a -> draw(a, links)).toList());
                // How many stand side by side in each branch, so that it is given the room for them.
                one.put("across", b.arms().stream().map(ChainShape::width).toList());
            }
            out.add(0, one);
        }
        return out;
    }
}
