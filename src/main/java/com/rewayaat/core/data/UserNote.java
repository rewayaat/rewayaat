package com.rewayaat.core.data;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;

/**
 * One reader's private note on one narration.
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
        @JsonProperty("created_at") Long createdAt,
        @JsonProperty("updated_at") Long updatedAt) {
}
