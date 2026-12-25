package com.rewayaat.service;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import co.elastic.clients.elasticsearch._types.OpType;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.elasticsearch.core.IndexResponse;
import co.elastic.clients.elasticsearch.core.MgetResponse;
import co.elastic.clients.elasticsearch.core.get.GetResult;
import com.rewayaat.config.ESClientProvider;
import com.rewayaat.core.data.UserNote;
import com.rewayaat.core.data.UserNote.Highlight;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Readers' private notes: at most one per reader per narration.
 *
 * <p>The document id is derived from the owner and the narration. That makes "one each" a
 * property of the index rather than a rule to enforce, and it means a note can only be
 * addressed by somebody who is signed in as its owner: there is no id to guess.
 */
@Service
public class UserNoteService {

    public static final int MAX_BODY_CHARS = 20_000;
    public static final int MAX_LOOKUP = 500;
    public static final int MAX_HIGHLIGHTS = 100;
    public static final int MAX_HIGHLIGHTED_CHARS = 60_000;

    private static final Pattern VERSION = Pattern.compile("(\\d{1,18})-(\\d{1,18})");

    @Value("${rewayaat.notes-index:rewayaat_user_notes}")
    private String notesIndex;

    /** A note as stored, with the version a later save has to quote. */
    public record Stored(UserNote note, String version) {
    }

    /** The note changed after the reader loaded it; carries what is there now, or null. */
    public static class ConflictException extends Exception {
        private final transient Stored current;

        ConflictException(Stored current) {
            super("The note changed since it was loaded.");
            this.current = current;
        }

        public Stored current() {
            return current;
        }
    }

    public List<Stored> find(String ownerEmail, Collection<String> hadithIds) throws IOException {
        List<String> ids = hadithIds.stream()
                .filter(id -> id != null && !id.isBlank())
                .distinct()
                .limit(MAX_LOOKUP)
                .map(id -> documentId(ownerEmail, id))
                .toList();
        List<Stored> found = new ArrayList<>();
        if (ids.isEmpty()) {
            return found;
        }
        MgetResponse<UserNote> response = client().mget(m -> m.index(notesIndex).ids(ids), UserNote.class);
        // A missing index comes back as a per-item failure here, not as an exception.
        for (var item : response.docs()) {
            if (item.isFailure()) {
                String type = item.failure().error().type();
                if (!"index_not_found_exception".equals(type)) {
                    throw new IOException("Could not read notes: " + type);
                }
                continue;
            }
            Stored stored = stored(item.result());
            if (stored != null) {
                found.add(stored);
            }
        }
        return found;
    }

    public Stored get(String ownerEmail, String hadithId) throws IOException {
        try {
            GetResponse<UserNote> response = client().get(g -> g
                    .index(notesIndex)
                    .id(documentId(ownerEmail, hadithId)), UserNote.class);
            return stored(response);
        } catch (ElasticsearchException ex) {
            if (isMissingIndex(ex)) {
                return null;
            }
            throw ex;
        }
    }

    /**
     * Creates the note, or replaces the version the reader was looking at.
     *
     * @param version the version last read, or blank to create
     * @return the saved note, or null when there is no such narration
     * @throws ConflictException when the note is no longer at that version
     */
    public Stored save(String ownerEmail, String hadithId, String body, String version)
            throws IOException, ConflictException {
        Stored existing = get(ownerEmail, hadithId);
        String quoted = version == null ? "" : version.trim();
        if (!quoted.equals(existing == null ? "" : existing.version())) {
            throw new ConflictException(existing);
        }

        try {
            return write(ownerEmail, hadithId, existing, body, existing == null ? List.of() : existing.note().highlights());
        } catch (ElasticsearchException ex) {
            if (ex.status() == 409) {
                throw new ConflictException(get(ownerEmail, hadithId));
            }
            throw ex;
        }
    }

    /**
     * Deletes what the reader wrote. Anything they highlighted stays; returns what is left, or null.
     *
     * @throws ConflictException when the note is no longer the one the reader was looking at
     */
    public Stored deleteBody(String ownerEmail, String hadithId, String version)
            throws IOException, ConflictException {
        Stored existing = get(ownerEmail, hadithId);
        if (existing == null) {
            return null;
        }
        if (!existing.version().equals(version)) {
            throw new ConflictException(existing);
        }
        try {
            return write(ownerEmail, hadithId, existing, "", existing.note().highlights());
        } catch (ElasticsearchException ex) {
            if (ex.status() == 409) {
                throw new ConflictException(get(ownerEmail, hadithId));
            }
            throw ex;
        }
    }

    /**
     * Highlights some words, in place of any earlier highlights they overlap.
     *
     * @return the note as it now is, or null when there is no such narration
     * @throws IllegalArgumentException when the reader has highlighted too much of this narration
     */
    public Stored highlight(String ownerEmail, String hadithId, Highlight added, Collection<String> replaces)
            throws IOException {
        return change(ownerEmail, hadithId, note -> {
            List<Highlight> all = new ArrayList<>(note == null ? List.of() : note.highlights());
            all.removeIf(old -> replaces.contains(old.id()));
            all.add(added);
            if (all.size() > MAX_HIGHLIGHTS
                    || all.stream().mapToInt(one -> one.quote().length()).sum() > MAX_HIGHLIGHTED_CHARS) {
                throw new IllegalArgumentException("Too many highlights");
            }
            return all;
        }, note -> note == null ? "" : note.body());
    }

    public Stored removeHighlight(String ownerEmail, String hadithId, String highlightId) throws IOException {
        return change(ownerEmail, hadithId, note -> note == null ? List.of()
                : note.highlights().stream().filter(one -> !one.id().equals(highlightId)).toList(),
                note -> note == null ? "" : note.body());
    }

    /** Applies a change that makes sense whatever else has been saved meanwhile, so it retries. */
    private Stored change(String ownerEmail, String hadithId, Function<UserNote, List<Highlight>> highlights,
                          Function<UserNote, String> body) throws IOException {
        for (int attempt = 1; ; attempt++) {
            Stored existing = get(ownerEmail, hadithId);
            UserNote note = existing == null ? null : existing.note();
            try {
                return write(ownerEmail, hadithId, existing, body.apply(note), highlights.apply(note));
            } catch (ElasticsearchException ex) {
                if (ex.status() != 409 || attempt == 4) {
                    throw ex;
                }
            }
        }
    }

    /** Replaces exactly the version given; a note with nothing left in it is deleted. */
    private Stored write(String ownerEmail, String hadithId, Stored existing, String body,
                         List<Highlight> highlights) throws IOException {
        long now = System.currentTimeMillis();
        String id = documentId(ownerEmail, hadithId);
        if (existing == null) {
            if (body.isBlank() && highlights.isEmpty()) {
                return null;
            }
            Map<?, ?> hadith = hadith(hadithId);
            if (hadith == null) {
                return null;
            }
            ensureIndex();
            UserNote note = new UserNote(ownerEmail, hadithId, text(hadith.get("book")),
                    text(hadith.get("number")), body, highlights, now, now);
            IndexResponse created = client().index(i -> i.index(notesIndex).id(id).document(note)
                    .opType(OpType.Create).refresh(Refresh.WaitFor));
            return new Stored(note, version(created.seqNo(), created.primaryTerm()));
        }

        UserNote old = existing.note();
        UserNote note = new UserNote(ownerEmail, hadithId, old.book(), old.number(), body, highlights,
                old.createdAt(), now);
        Matcher at = VERSION.matcher(existing.version());
        if (!at.matches()) {
            throw new IllegalStateException("Unreadable note version " + existing.version());
        }
        long seqNo = Long.parseLong(at.group(1));
        long primaryTerm = Long.parseLong(at.group(2));
        if (note.isBlank()) {
            client().delete(d -> d.index(notesIndex).id(id).ifSeqNo(seqNo).ifPrimaryTerm(primaryTerm)
                    .refresh(Refresh.WaitFor));
            return null;
        }
        IndexResponse saved = client().index(i -> i.index(notesIndex).id(id).document(note)
                .ifSeqNo(seqNo).ifPrimaryTerm(primaryTerm).refresh(Refresh.WaitFor));
        return new Stored(note, version(saved.seqNo(), saved.primaryTerm()));
    }

    private Map<?, ?> hadith(String hadithId) throws IOException {
        GetResponse<Map> response = client().get(g -> g
                .index(ESClientProvider.INDEX)
                .id(hadithId)
                .sourceIncludes("book", "number"), Map.class);
        return response.found() && response.source() != null ? response.source() : null;
    }

    /**
     * Created explicitly, because the mapping Elasticsearch would guess analyses the
     * owner's address and every field a later version adds.
     */
    private void ensureIndex() throws IOException {
        if (client().indices().exists(e -> e.index(notesIndex)).value()) {
            return;
        }
        try {
            // One server: a replica could never be placed, and would hold the cluster at yellow.
            client().indices().create(c -> c.index(notesIndex).settings(s -> s.numberOfReplicas("0")).mappings(m -> m
                    .dynamic(co.elastic.clients.elasticsearch._types.mapping.DynamicMapping.False)
                    .properties("owner_email", p -> p.keyword(k -> k))
                    .properties("hadith_id", p -> p.keyword(k -> k))
                    .properties("book", p -> p.keyword(k -> k))
                    .properties("number", p -> p.keyword(k -> k))
                    .properties("body", p -> p.text(t -> t))
                    .properties("highlights", p -> p.object(o -> o
                            .properties("quote", q -> q.text(t -> t))))
                    .properties("created_at", p -> p.date(d -> d.format("epoch_millis")))
                    .properties("updated_at", p -> p.date(d -> d.format("epoch_millis")))));
        } catch (ElasticsearchException ex) {
            // The other pod got there first.
            if (!"resource_already_exists_exception".equals(ex.error().type())) {
                throw ex;
            }
        }
    }

    private static Stored stored(GetResult<UserNote> result) {
        if (!result.found() || result.source() == null) {
            return null;
        }
        return new Stored(result.source(), version(result.seqNo(), result.primaryTerm()));
    }

    private static String version(Long seqNo, Long primaryTerm) {
        return seqNo + "-" + primaryTerm;
    }

    private static String text(Object value) {
        return value == null ? null : String.valueOf(value);
    }

    static String documentId(String ownerEmail, String hadithId) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest((ownerEmail + "\n" + hadithId).getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(ex);
        }
    }

    private static boolean isMissingIndex(ElasticsearchException ex) {
        return "index_not_found_exception".equals(ex.error().type());
    }

    private static ElasticsearchClient client() {
        return new ESClientProvider().client();
    }
}
