package com.rewayaat.core;

import co.elastic.clients.elasticsearch._types.query_dsl.Query;

/**
 * Documents in the hadith index that are part of a book but are not narrations.
 *
 * <p>Al-Ṣadūq ends <i>Man Lā Yaḥḍuruh al-Faqīh</i> with his <i>mashyakha</i>: his route to each
 * man he quotes. Our copy holds its 385 entries as documents in volume 5, each marked
 * {@code kind: "mashyakha"}. They stay readable in the book's contents and are linked from the
 * Rijal tab's supplied steps, but they are not counted, searched, or offered as similar
 * narrations as if they were narrations.
 */
public final class CorpusKinds {

    public static final String FIELD = "kind";
    public static final String MASHYAKHA = "mashyakha";

    private CorpusKinds() {
    }

    /** Matches the documents that are not narrations; use it in a {@code mustNot}. */
    public static Query notANarration() {
        return Query.of(q -> q.term(t -> t.field(FIELD).value(MASHYAKHA)));
    }
}
