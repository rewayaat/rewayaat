package com.rewayaat.service;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import co.elastic.clients.elasticsearch._types.OpType;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch._types.Result;
import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.elasticsearch.core.IndexResponse;
import co.elastic.clients.elasticsearch.core.MgetResponse;
import co.elastic.clients.elasticsearch.core.get.GetResult;
import com.rewayaat.config.ESClientProvider;
import com.rewayaat.core.data.UserNote;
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

        long now = System.currentTimeMillis();
        UserNote note;
        if (existing == null) {
            Map<?, ?> hadith = hadith(hadithId);
            if (hadith == null) {
                return null;
            }
            ensureIndex();
            note = new UserNote(ownerEmail, hadithId, text(hadith.get("book")),
                    text(hadith.get("number")), body, now, now);
        } else {
            UserNote old = existing.note();
            note = new UserNote(ownerEmail, hadithId, old.book(), old.number(), body, old.createdAt(), now);
        }

        try {
            IndexResponse response = client().index(i -> {
                i.index(notesIndex).id(documentId(ownerEmail, hadithId)).document(note).refresh(Refresh.WaitFor);
                Matcher at = VERSION.matcher(quoted);
                if (at.matches()) {
                    i.ifSeqNo(Long.parseLong(at.group(1))).ifPrimaryTerm(Long.parseLong(at.group(2)));
                } else {
                    i.opType(OpType.Create);
                }
                return i;
            });
            return new Stored(note, version(response.seqNo(), response.primaryTerm()));
        } catch (ElasticsearchException ex) {
            if (ex.status() == 409) {
                throw new ConflictException(get(ownerEmail, hadithId));
            }
            throw ex;
        }
    }

    public boolean delete(String ownerEmail, String hadithId) throws IOException {
        try {
            return client().delete(d -> d
                    .index(notesIndex)
                    .id(documentId(ownerEmail, hadithId))
                    .refresh(Refresh.WaitFor)).result() == Result.Deleted;
        } catch (ElasticsearchException ex) {
            if (isMissingIndex(ex)) {
                return false;
            }
            throw ex;
        }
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
            client().indices().create(c -> c.index(notesIndex).mappings(m -> m
                    .dynamic(co.elastic.clients.elasticsearch._types.mapping.DynamicMapping.False)
                    .properties("owner_email", p -> p.keyword(k -> k))
                    .properties("hadith_id", p -> p.keyword(k -> k))
                    .properties("book", p -> p.keyword(k -> k))
                    .properties("number", p -> p.keyword(k -> k))
                    .properties("body", p -> p.text(t -> t))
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
