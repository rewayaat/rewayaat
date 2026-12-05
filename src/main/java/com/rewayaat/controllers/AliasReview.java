package com.rewayaat.controllers;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.InputStream;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/**
 * The names on narrator pages that two blind readings agreed are not plainly his
 * (data/narrator_alias_review.json, 2026-12-06): which to hide, which to show as a reading the
 * book corrects, which as the book's conjecture. Keyed by the same fold the page uses, so a
 * spelling variant of a reviewed name is sorted with it. Read once; display only.
 */
final class AliasReview {

    private static final Map<String, Map<String, Set<String>>> BY_NARRATOR = load();

    private AliasReview() {
    }

    static Map<String, Set<String>> of(String narratorId) {
        return BY_NARRATOR.getOrDefault(narratorId, Map.of());
    }

    private static Map<String, Map<String, Set<String>>> load() {
        Map<String, Map<String, Set<String>>> out = new HashMap<>();
        try (InputStream in = AliasReview.class.getResourceAsStream("/data/narrator_alias_review.json")) {
            if (in == null) {
                return out;
            }
            JsonNode narrators = new ObjectMapper().readTree(in).path("narrators");
            narrators.fields().forEachRemaining(entry -> {
                Map<String, Set<String>> kinds = new HashMap<>();
                for (String kind : new String[]{"hide", "variant", "conjecture"}) {
                    Set<String> keys = new HashSet<>();
                    entry.getValue().path(kind).forEach(n -> keys.add(
                            NarratorPageController.foldName(n.path("name").asText(""))));
                    kinds.put(kind, keys);
                }
                out.put(entry.getKey(), kinds);
            });
        } catch (Exception unreadable) {
            // No review file is the page as it was: every name a chip.
        }
        return out;
    }
}
