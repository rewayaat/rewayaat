package com.rewayaat.core.data;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;

import java.util.List;

/**
 * One reader's private note on one narration, and the words of it they have highlighted.
 * Either may be missing, but not both.
 *
 * <p>Not to be confused with {@link HadithObject}'s {@code notes}, which are the
 * footnotes printed with the narration and are the same for everyone.
 *
 * <p>The book and number are copied from the narration when the note is first written, so
 * that a note can still say what it was about if a re-import ever changes the narration's id.
 */
@JsonInclude(JsonInclude.Include.NON_NULL)
@JsonIgnoreProperties(ignoreUnknown = true)
public record UserNote(
        @JsonProperty("owner_email") String ownerEmail,
        @JsonProperty("hadith_id") String hadithId,
        @JsonProperty("book") String book,
        @JsonProperty("number") String number,
        @JsonProperty("body") String body,
        @JsonProperty("highlights") List<Highlight> highlights,
        @JsonProperty("created_at") Long createdAt,
        @JsonProperty("updated_at") Long updatedAt) {

    /**
     * Highlighted words, found again by what they say and what stands either side of them.
     * A position would point at the wrong words as soon as the text was corrected.
     */
    @JsonIgnoreProperties(ignoreUnknown = true)
    public record Highlight(
            @JsonProperty("id") String id,
            @JsonProperty("quote") String quote,
            @JsonProperty("prefix") String prefix,
            @JsonProperty("suffix") String suffix) {
    }

    public UserNote {
        body = body == null ? "" : body;
        highlights = highlights == null ? List.of() : List.copyOf(highlights);
    }

    public boolean isBlank() {
        return body.isBlank() && highlights.isEmpty();
    }
}
