package com.rewayaat.core;

import com.rewayaat.core.data.HadithObject;

import com.fasterxml.jackson.annotation.JsonIgnore;
import com.fasterxml.jackson.annotation.JsonInclude;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Represents a collection of hadith results.
 */
public class HadithObjectCollection {

    private List<HadithObject> collection;
    private long totalResultSetSize;
    private long baseResultSetSize;
    private Map<String, Long> topicTagFacets = new LinkedHashMap<>();

    /** Raw counts from the aggregations; the controller turns them into labelled facets. */
    @JsonIgnore
    private Map<String, Long> bookCounts = new LinkedHashMap<>();
    @JsonIgnore
    private Map<String, Long> narratorCounts = new LinkedHashMap<>();
    @JsonIgnore
    private Map<String, Long> verseCounts = new LinkedHashMap<>();
    @JsonInclude(JsonInclude.Include.NON_NULL)
    private List<Map<String, Object>> verseFacets;
    @JsonInclude(JsonInclude.Include.NON_NULL)
    private List<Map<String, Object>> bookFacets;
    @JsonInclude(JsonInclude.Include.NON_NULL)
    private List<Map<String, Object>> narratorFacets;
    @JsonInclude(JsonInclude.Include.NON_NULL)
    private Map<String, Object> appliedFilters;
    /** Passages near the words of a quotation nothing holds. Not results, and not counted as any. */
    @JsonInclude(JsonInclude.Include.NON_EMPTY)
    private List<Map<String, Object>> closestWording;

    public HadithObjectCollection(List<HadithObject> collection, long totalResultSize) {
        this.setCollection(collection);
        this.setTotalResultSetSize(totalResultSize);
        this.baseResultSetSize = totalResultSize;
    }

    public HadithObjectCollection(List<HadithObject> collection, long totalResultSize, long baseResultSize) {
        this.setCollection(collection);
        this.setTotalResultSetSize(totalResultSize);
        this.setBaseResultSetSize(baseResultSize);
    }

    public long getTotalResultSetSize() {
        return totalResultSetSize;
    }

    public void setTotalResultSetSize(long totalResultSetSize) {
        this.totalResultSetSize = totalResultSetSize;
    }

    public long getBaseResultSetSize() {
        return baseResultSetSize;
    }

    public void setBaseResultSetSize(long baseResultSetSize) {
        this.baseResultSetSize = baseResultSetSize;
    }

    public List<HadithObject> getCollection() {
        return collection;
    }

    public void setCollection(List<HadithObject> collection) {
        this.collection = collection;
    }

    public Map<String, Long> getTopicTagFacets() {
        return topicTagFacets;
    }

    public void setTopicTagFacets(Map<String, Long> topicTagFacets) {
        this.topicTagFacets = topicTagFacets == null ? new LinkedHashMap<>() : topicTagFacets;
    }

    @JsonIgnore
    public Map<String, Long> getBookCounts() {
        return bookCounts;
    }

    public void setBookCounts(Map<String, Long> bookCounts) {
        this.bookCounts = bookCounts == null ? new LinkedHashMap<>() : bookCounts;
    }

    @JsonIgnore
    public Map<String, Long> getNarratorCounts() {
        return narratorCounts;
    }

    public void setNarratorCounts(Map<String, Long> narratorCounts) {
        this.narratorCounts = narratorCounts == null ? new LinkedHashMap<>() : narratorCounts;
    }

    public List<Map<String, Object>> getBookFacets() {
        return bookFacets;
    }

    public void setBookFacets(List<Map<String, Object>> bookFacets) {
        this.bookFacets = bookFacets;
    }

    public List<Map<String, Object>> getNarratorFacets() {
        return narratorFacets;
    }

    public void setNarratorFacets(List<Map<String, Object>> narratorFacets) {
        this.narratorFacets = narratorFacets;
    }

    @JsonIgnore
    public Map<String, Long> getVerseCounts() {
        return verseCounts;
    }

    public void setVerseCounts(Map<String, Long> verseCounts) {
        this.verseCounts = verseCounts == null ? new LinkedHashMap<>() : verseCounts;
    }

    public List<Map<String, Object>> getVerseFacets() {
        return verseFacets;
    }

    public void setVerseFacets(List<Map<String, Object>> verseFacets) {
        this.verseFacets = verseFacets;
    }

    public List<Map<String, Object>> getClosestWording() {
        return closestWording;
    }

    public void setClosestWording(List<Map<String, Object>> closestWording) {
        this.closestWording = closestWording;
    }

    public Map<String, Object> getAppliedFilters() {
        return appliedFilters;
    }

    public void setAppliedFilters(Map<String, Object> appliedFilters) {
        this.appliedFilters = appliedFilters;
    }
}
