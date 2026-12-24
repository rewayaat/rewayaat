
package com.rewayaat.core.data;

import com.fasterxml.jackson.annotation.JsonAnyGetter;
import com.fasterxml.jackson.annotation.JsonAnySetter;
import com.fasterxml.jackson.annotation.JsonIgnore;
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonPropertyOrder;
import io.swagger.v3.oas.annotations.media.Schema;
import org.apache.commons.lang3.builder.ToStringBuilder;

import java.io.Serializable;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

@JsonInclude(JsonInclude.Include.NON_NULL)
@JsonIgnoreProperties(ignoreUnknown = true)
@JsonPropertyOrder({"_id", "book", "number", "part", "chapter", "section", "volume", "tags", "topic_tags", "notes", "arabic",
        "english", "source", "gradings", "related"})
public class HadithObject implements Serializable {

    @Schema(description = "The unique id of the narration")
    @JsonProperty("_id")
    private String id;
    @Schema(description = "Primary source of the narration if applicable")
    @JsonProperty("source")
    private String source;
    @Schema(description = "The book containing the narration")
    @JsonProperty("book")
    private String book;
    @Schema(description = "The number of the narration")
    @JsonProperty("number")
    private String number;
    @Schema(description = "The part of the book associated with the narration")
    @JsonProperty("part")
    private String part;
    @Schema(description = "The edition of the book associated with the narration")
    @JsonProperty("edition")
    private String edition;
    @Schema(description = "The chapter of the book associated with the narration")
    @JsonProperty("chapter")
    private String chapter;
    @Schema(description = "The publisher of the book associated with the narration")
    @JsonProperty("publisher")
    private String publisher;
    @Schema(description = "True when the English translation was made by AI; the Arabic narration is the book's own")
    @JsonProperty("ai_generated")
    private Boolean aiGenerated;
    @Schema(description = "The section of the book associated with the narration")
    @JsonProperty("section")
    private String section;
    @Schema(description = "The volume of the book associated with the narration")
    @JsonProperty("volume")
    private String volume;
    @Schema(description = "Relevant tags describing the narration's contents")
    @JsonProperty("tags")
    private List<Object> tags = new ArrayList<Object>();
    @Schema(description = "Controlled topic taxonomy slugs for filtering and concept mapping")
    @JsonProperty("topic_tags")
    private List<String> topicTags = new ArrayList<String>();
    @Schema(description = "Relevant notes helpful in understanding the narration")
    @JsonProperty("notes")
    private String notes;
    @Schema(description = "Arabic text of the narration")
    @JsonProperty("arabic")
    private String arabic;
    @Schema(description = "English text of the narration")
    @JsonProperty("english")
    private String english;
    @Schema(description = "Gradings of the narration")
    @JsonProperty("gradings")
    private List<Grading> gradings = new ArrayList<Grading>();
    @Schema(description = "Further resources that are related to the narration")
    @JsonProperty("related")
    private List<Related> related = new ArrayList<Related>();
    @JsonProperty("history")
    private List<String> history = new ArrayList<String>();
    @JsonIgnore
    private Map<String, Object> additionalProperties = new HashMap<String, Object>();
    private final static long serialVersionUID = 5990321989725337516L;

    @JsonProperty("history")
    public List<String> getHistory() {
        return history;
    }

    @JsonProperty("_id")
    public String getId() {
        return id;
    }

    @JsonProperty("_id")
    public void setId(String id) {
        this.id = id;
    }

    public void insertHistoryNote(String note) {
        this.history.add(note);
    }

    @JsonProperty("history")
    public void setHistory(List<String> history) {
        this.history = history;
    }

    @JsonProperty("publisher")
    public String getPublisher() {
        return publisher;
    }

    @JsonProperty("ai_generated")
    public Boolean getAiGenerated() {
        return aiGenerated;
    }

    @JsonProperty("ai_generated")
    public void setAiGenerated(Boolean aiGenerated) {
        this.aiGenerated = aiGenerated;
    }

    @JsonProperty("publisher")
    public void setPublisher(String publisher) {
        this.publisher = publisher;
    }

    @JsonProperty("edition")
    public String getEdition() {
        return edition;
    }

    @JsonProperty("edition")
    public void setEdition(String edition) {
        this.edition = edition;
    }

    public void setAdditionalProperties(Map<String, Object> additionalProperties) {
        this.additionalProperties = additionalProperties;
    }

    @JsonProperty("source")
    public String getSource() {
        return source;
    }

    @JsonProperty("source")
    public void setSource(String source) {
        this.source = source;
    }

    @JsonProperty("book")
    public String getBook() {
        return book;
    }

    @JsonProperty("book")
    public void setBook(String book) {
        this.book = book;
    }

    @JsonProperty("number")
    public String getNumber() {
        return number;
    }

    public void insertEnglishText(String text) {
        if (this.english == null) {
            this.english = "";
        }
        this.english += text;
    }

    public void insertArabicText(String text) {
        if (this.arabic == null) {
            this.arabic = "";
        }
        this.arabic = this.arabic + " " + text;
    }

    @JsonProperty("number")
    public void setNumber(String number) {
        this.number = number;
    }

    @JsonProperty("section")
    public String getSection() {
        return section;
    }

    @JsonProperty("section")
    public void setSection(String section) {
        this.section = section;
    }

    @JsonProperty("part")
    public String getPart() {
        return part;
    }

    @JsonProperty("part")
    public void setPart(String part) {
        this.part = part;
    }

    @JsonProperty("chapter")
    public String getChapter() {
        return chapter;
    }

    @JsonProperty("chapter")
    public void setChapter(String chapter) {
        this.chapter = chapter;
    }

    @JsonProperty("volume")
    public String getVolume() {
        return volume;
    }

    @JsonProperty("volume")
    public void setVolume(String volume) {
        this.volume = volume;
    }

    @JsonProperty("tags")
    public List<Object> getTags() {
        return tags;
    }

    @JsonProperty("tags")
    public void setTags(List<Object> tags) {
        this.tags = tags;
    }

    @JsonProperty("topic_tags")
    public List<String> getTopicTags() {
        return topicTags;
    }

    @JsonProperty("topic_tags")
    public void setTopicTags(List<String> topicTags) {
        this.topicTags = topicTags == null ? new ArrayList<>() : topicTags;
    }

    @JsonProperty("notes")
    public String getNotes() {
        return notes;
    }

    @JsonProperty("notes")
    public void setNotes(String notes) {
        this.notes = notes;
    }

    @JsonProperty("arabic")
    public String getArabic() {
        return arabic;
    }

    @JsonProperty("arabic")
    public void setArabic(String arabic) {
        this.arabic = arabic;
    }

    @JsonProperty("english")
    public String getEnglish() {
        return english;
    }

    @JsonProperty("english")
    public void setEnglish(String english) {
        this.english = english;
    }

    @JsonProperty("gradings")
    public List<Grading> getGradings() {
        return gradings;
    }

    @JsonProperty("gradings")
    public void setGradings(List<Grading> gradings) {
        this.gradings = gradings;
    }

    @JsonProperty("related")
    public List<Related> getRelated() {
        return related;
    }

    @JsonProperty("related")
    public void setRelated(List<Related> related) {
        this.related = related;
    }

    @Override
    public String toString() {
        return ToStringBuilder.reflectionToString(this);
    }

    @JsonAnyGetter
    public Map<String, Object> getAdditionalProperties() {
        return this.additionalProperties;
    }

    @JsonAnySetter
    public void setAdditionalProperty(String name, Object value) {
        this.additionalProperties.put(name, value);
    }


    @Override
    public int hashCode() {
        return Objects.hash(number, book, chapter, section, source, english, volume, part, arabic);
    }

    @Override
    public boolean equals(Object o) {
        HadithObject hadith = (HadithObject) o;
        return Objects.equals(hadith.number, this.number) &&
                Objects.equals(hadith.book, this.book) &&
                Objects.equals(hadith.chapter, this.chapter) &&
                Objects.equals(hadith.section, this.section) &&
                Objects.equals(hadith.source, this.source) &&
                Objects.equals(hadith.english, this.english) &&
                Objects.equals(hadith.volume, this.volume) &&
                Objects.equals(hadith.part, this.part) &&
                Objects.equals(hadith.arabic, this.arabic);
    }

}
