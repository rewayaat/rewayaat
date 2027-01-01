package com.rewayaat.core;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/**
 * Draws an isnād in which one man had two students who did not go on together.
 *
 * <p>{@link ChainShape} nests branches inside branches, and has to write such a man out in each
 * branch. Here every man has one box, the boxes stand in rows, and the lines between two rows
 * say who took from whom. A line that passes a row without stopping has a narrow place of its
 * own in it, so no line runs behind a box.
 */
public final class Weave {

    /** How many columns of the grid a box takes, and a line passing by. */
    static final int BOX = 4;
    static final int LINE = 1;
    private static final int NOBODY = -1;

    /** One place in a row: a box where {@code step} is a man, or the line from {@code low} up to {@code high}. */
    private static final class Place {
        final int step;
        final int low;
        final int high;
        double at;

        Place(int step, int low, int high) {
            this.step = step;
            this.low = low;
            this.high = high;
        }

        int room() {
            return step == NOBODY ? LINE : BOX;
        }
    }

    private final List<List<Place>> rows = new ArrayList<>();
    /** From a place in one row to places in the next one up, as pairs. */
    private final List<List<Place[]>> joints = new ArrayList<>();
    private int columns;

    private Weave() {
    }

    /** One man for one box, wherever that adds no route the book did not give. */
    public record Merged(List<Integer> steps, List<Set<Integer>> to) {
    }

    /**
     * Puts two boxes of one man together where both took from the same men, or where the same men
     * took from both. Anywhere else the two are left apart: joined, they would say that what came
     * down to him by one way went on by the other.
     *
     * @param who a key for each step that two steps share only where they are one man
     */
    public static Merged merge(List<String> who, List<? extends Set<Integer>> to) {
        int n = who.size();
        List<Set<Integer>> up = new ArrayList<>();
        List<Set<Integer>> down = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            up.add(new TreeSet<>(to.get(i)));
            down.add(new TreeSet<>());
        }
        for (int i = 0; i < n; i++) {
            for (int j : up.get(i)) {
                down.get(j).add(i);
            }
        }
        boolean[] gone = new boolean[n];
        boolean again = true;
        while (again) {
            again = false;
            for (int a = 0; a < n; a++) {
                for (int b = a + 1; b < n; b++) {
                    if (gone[a] || gone[b] || !who.get(a).equals(who.get(b))
                            || !(up.get(a).equals(up.get(b)) || down.get(a).equals(down.get(b)))) {
                        continue;
                    }
                    for (int x : up.get(b)) {
                        down.get(x).remove(b);
                        down.get(x).add(a);
                    }
                    for (int x : down.get(b)) {
                        up.get(x).remove(b);
                        up.get(x).add(a);
                    }
                    up.get(a).addAll(up.get(b));
                    down.get(a).addAll(down.get(b));
                    gone[b] = true;
                    again = true;
                }
            }
        }
        // The steps left, numbered from the book's side up, so that each takes from a later one.
        List<Integer> left = new ArrayList<>();
        boolean[] done = new boolean[n];
        for (boolean found = true; found;) {
            found = false;
            for (int i = 0; i < n; i++) {
                if (!gone[i] && !done[i] && down.get(i).stream().allMatch(x -> done[x])) {
                    done[i] = true;
                    left.add(i);
                    found = true;
                    break;
                }
            }
        }
        List<Set<Integer>> out = new ArrayList<>();
        for (int i : left) {
            Set<Integer> next = new TreeSet<>();
            up.get(i).forEach(x -> next.add(left.indexOf(x)));
            out.add(next);
        }
        return new Merged(left, out);
    }

    /**
     * The rows as the template reads them, the top one first.
     *
     * @param links the whole chain's links, or null where only the size is wanted
     */
    public static Map<String, Object> draw(ChainShape.Woven part, List<Map<String, Object>> links) {
        Weave w = new Weave();
        w.place(part.to(), part.out(), part.heads());
        w.order();
        w.spread();
        return w.shown(part, links);
    }

    /** How many boxes wide a drawing is. */
    public static int width(Map<String, Object> drawn) {
        return (int) Math.ceil(((Number) drawn.get("columns")).doubleValue() / BOX);
    }

    private void place(List<Set<Integer>> to, Set<Integer> out, Set<Integer> heads) {
        int n = to.size();
        int[] row = new int[n];
        // The printed order is not always from the book up, so this goes round until nothing moves.
        for (int round = 0; round < n; round++) {
            for (int i = 0; i < n; i++) {
                for (int j : to.get(i)) {
                    row[j] = Math.max(row[j], row[i] + 1);
                }
            }
        }
        int last = Arrays.stream(row).max().orElse(0);
        Place[] man = new Place[n];
        for (int r = 0; r <= last; r++) {
            rows.add(new ArrayList<>());
            joints.add(new ArrayList<>());
        }
        for (int i = 0; i < n; i++) {
            man[i] = new Place(i, i, i);
            rows.get(row[i]).add(man[i]);
        }
        for (int i = 0; i < n; i++) {
            for (int j : to.get(i)) {
                line(man[i], row[i], man[j], row[j], j);
            }
            if (out.contains(i) && row[i] < last) {
                line(man[i], row[i], null, last + 1, n);
            }
        }
        // The man below took from one who stands higher up: his line starts under the first row.
        for (int i : heads) {
            if (row[i] > 0) {
                line(null, -1, man[i], row[i], i);
            }
        }
    }

    private void line(Place from, int low, Place end, int high, int endStep) {
        Place before = from;
        for (int r = low + 1; r < high; r++) {
            Place pass = new Place(NOBODY, from == null ? NOBODY : from.step, endStep);
            rows.get(r).add(pass);
            if (before != null) {
                joints.get(r - 1).add(new Place[] {before, pass});
            }
            before = pass;
        }
        if (end != null) {
            joints.get(high - 1).add(new Place[] {before, end});
        }
    }

    /** Puts each row in the order that makes the fewest lines cross. */
    private void order() {
        List<List<Place>> best = copy();
        int fewest = crossings();
        for (int round = 0; round < 24 && fewest > 0; round++) {
            boolean up = round % 2 == 0;
            for (int k = 1; k < rows.size(); k++) {
                int r = up ? k : rows.size() - 1 - k;
                sortBy(r, up);
            }
            swap();
            int now = crossings();
            if (now < fewest) {
                fewest = now;
                best = copy();
            }
        }
        for (int r = 0; r < rows.size(); r++) {
            rows.get(r).clear();
            rows.get(r).addAll(best.get(r));
        }
    }

    private List<List<Place>> copy() {
        List<List<Place>> out = new ArrayList<>();
        rows.forEach(r -> out.add(new ArrayList<>(r)));
        return out;
    }

    private void sortBy(int r, boolean up) {
        List<Place> next = rows.get(up ? r - 1 : r + 1);
        Map<Place, Double> middle = new HashMap<>();
        for (Place p : rows.get(r)) {
            middle.put(p, joints.get(up ? r - 1 : r).stream().filter(j -> j[up ? 1 : 0] == p)
                    .mapToInt(j -> next.indexOf(j[up ? 0 : 1])).average().orElse(rows.get(r).indexOf(p)));
        }
        rows.get(r).sort(Comparator.comparing(middle::get));
    }

    /** Changes neighbours about while that helps. */
    private void swap() {
        int now = crossings();
        boolean better = true;
        while (better && now > 0) {
            better = false;
            for (List<Place> row : rows) {
                for (int i = 0; i + 1 < row.size(); i++) {
                    row.add(i, row.remove(i + 1));
                    int then = crossings();
                    if (then < now) {
                        now = then;
                        better = true;
                    } else {
                        row.add(i, row.remove(i + 1));
                    }
                }
            }
        }
    }

    private int crossings() {
        int n = 0;
        for (int r = 0; r + 1 < rows.size(); r++) {
            List<Place[]> lines = joints.get(r);
            List<Place> low = rows.get(r);
            List<Place> high = rows.get(r + 1);
            for (int a = 0; a < lines.size(); a++) {
                for (int b = a + 1; b < lines.size(); b++) {
                    int x = low.indexOf(lines.get(a)[0]) - low.indexOf(lines.get(b)[0]);
                    int y = high.indexOf(lines.get(a)[1]) - high.indexOf(lines.get(b)[1]);
                    n += x * y < 0 ? 1 : 0;
                }
            }
        }
        return n;
    }

    /** Sets every place as near as its row allows to the middle of those it is joined to. */
    private void spread() {
        columns = rows.stream().mapToInt(r -> r.stream().mapToInt(Place::room).sum()).max().orElse(BOX);
        for (List<Place> row : rows) {
            double at = (columns - row.stream().mapToInt(Place::room).sum()) / 2.0;
            for (Place p : row) {
                p.at = at + p.room() / 2.0;
                at += p.room();
            }
        }
        for (int round = 0; round < 16; round++) {
            for (int k = 0; k < rows.size(); k++) {
                settle(round % 2 == 0 ? k : rows.size() - 1 - k);
            }
        }
        for (List<Place> row : rows) {
            for (Place p : row) {
                p.at = Math.floor(p.at - p.room() / 2.0 + 0.5) + p.room() / 2.0;
            }
        }
    }

    private void settle(int r) {
        List<Place> row = rows.get(r);
        int n = row.size();
        double[] before = new double[n];
        double[] wish = new double[n];
        double used = 0;
        for (int i = 0; i < n; i++) {
            Place p = row.get(i);
            List<Double> near = new ArrayList<>();
            if (r > 0) {
                joints.get(r - 1).stream().filter(j -> j[1] == p).forEach(j -> near.add(j[0].at));
            }
            joints.get(r).stream().filter(j -> j[0] == p).forEach(j -> near.add(j[1].at));
            before[i] = used + p.room() / 2.0;
            used += p.room();
            wish[i] = near.stream().mapToDouble(Double::doubleValue).average().orElse(columns / 2.0) - before[i];
        }
        // What is left of a wish once the room of those before is taken off may not fall from one to
        // the next: neighbours who want to pass each other share the middle of their wishes.
        List<double[]> blocks = new ArrayList<>();
        for (double w : wish) {
            blocks.add(new double[] {w, 1});
            while (blocks.size() > 1 && blocks.get(blocks.size() - 2)[0] > blocks.get(blocks.size() - 1)[0]) {
                double[] b = blocks.remove(blocks.size() - 1);
                double[] a = blocks.get(blocks.size() - 1);
                a[0] = (a[0] * a[1] + b[0] * b[1]) / (a[1] + b[1]);
                a[1] += b[1];
            }
        }
        int i = 0;
        for (double[] b : blocks) {
            for (int k = 0; k < b[1]; k++, i++) {
                row.get(i).at = Math.min(Math.max(b[0], 0), columns - used) + before[i];
            }
        }
    }

    private Map<String, Object> shown(ChainShape.Woven part, List<Map<String, Object>> links) {
        int n = part.to().size();
        List<Map<String, Object>> out = new ArrayList<>();
        for (int r = rows.size() - 1; r >= 0; r--) {
            List<Map<String, Object>> lines = new ArrayList<>();
            if (r == rows.size() - 1) {
                rows.get(r).stream().filter(p -> p.step == NOBODY || part.out().contains(p.step))
                        .forEach(p -> lines.add(line(columns / 2.0, p.at, p.low, n)));
            } else {
                for (Place[] j : joints.get(r)) {
                    lines.add(line(j[1].at, j[0].at, j[0].low, j[1].high));
                }
            }
            List<Map<String, Object>> cells = new ArrayList<>();
            for (Place p : rows.get(r)) {
                Map<String, Object> cell = new LinkedHashMap<>();
                cell.put("place", (int) (p.at - p.room() / 2.0 + 1) + " / span " + p.room());
                cell.put("step", p.step);
                cell.put("link", p.step == NOBODY || links == null ? null : links.get(part.steps().get(p.step)));
                // Nobody stands over him: no line comes down to him, and no arrowhead is to be drawn.
                cell.put("first", p.step != NOBODY && part.to().get(p.step).isEmpty() && !part.out().contains(p.step));
                cell.put("low", p.low);
                cell.put("high", p.high);
                cells.add(cell);
            }
            out.add(Map.of("lines", lines, "cells", cells));
        }
        List<Map<String, Object>> floor = new ArrayList<>();
        rows.get(0).forEach(p -> floor.add(line(p.at, columns / 2.0, NOBODY, p.high)));
        Map<String, Object> drawn = new LinkedHashMap<>();
        drawn.put("columns", columns);
        drawn.put("abreast", (int) Math.ceil(columns / (double) BOX));
        drawn.put("rows", out);
        drawn.put("floor", floor);
        return drawn;
    }

    /** A line down from {@code top} to {@code bottom}, drawn in a box ten high. */
    private static Map<String, Object> line(double top, double bottom, int low, int high) {
        return Map.of("path", top == bottom ? "M" + top + " 0V10"
                : "M" + top + " 0C" + top + " 6 " + bottom + " 4 " + bottom + " 10", "low", low, "high", high);
    }
}
